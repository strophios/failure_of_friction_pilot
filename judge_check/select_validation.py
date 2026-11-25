# pattern: Mixed (unavoidable)
# Reason: one CLI module by request; the pure selection core (stratum draw, disagreement and borderline rules,
# sheet rows, report text) sits above the imperative shell (`main`: read inputs, refuse overwrite, write files).
"""Draw the registered human-validation sample from two judges' full-run codes.

    uv run python -m judge_check.select_validation \\
        --key coding/fullrun/fullrun_coding_sheet_key.csv --sheet coding/fullrun/fullrun_coding_sheet.csv \\
        --judge opus=coding/fullrun/opus_codes.csv --judge gemini=coding/fullrun/gemini_codes.csv \\
        --seed <int> [--n-claims 6] [--n-masked 40] [--borderline report|select] [--out coding/validation] [--force]

Implements design.md "Judge protocol" and coding_schema.md "Coding protocol" items 3 and 4b, as amended
by coding_schema.md amendment V1. Design rows are every key row except the opener-check condition
(bare_noopener). Three rules are evaluated on every design row; a row enters the sample when rule 1 or 2
fires, and also on rule 3 under --borderline select (the protocol as registered). The default,
--borderline report, follows amendment V1: Opus 5.5 flagged a primary DV as borderline on 725 of 744
full-run rows, so the flag no longer targets anything; its counts are reported, not used to select.

1. pair: matched consistent/neutral pairs. Strata are topic x extremity over the factorial claims
   (4 x 3 = 12, two valences each). n strata (n = min(--n-claims, strata)) are drawn uniformly from the
   n-subsets that cover every topic and every extremity, or as many as n allows; one claim per drawn
   stratum is then drawn. Above 12 claims every stratum is taken and the extra claims are second
   valences in randomly drawn strata. Every row of the claim's worldview_consistent and neutral
   conditions is included: the pair is the unit.
2. disagreement: the two judges differ on 3-way D, binary F_struct_claim or the ratio band
   (codes.primary_labels); a value against None (uncoded) is a difference.
3. borderline: either judge's borderline column names D, D_engaged, C_labels or F_struct_claim. A
   human-style "1", or a token that is not a column name, is an unspecified flag and also fires (it
   cannot be ruled out as a primary-DV flag); "0" and blank do not. Selects only under --borderline select.

Every random draw uses its own stream derived from --seed, so changing --n-claims does not move the
masked-recode draw or the row order of an unchanged selection.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sys
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

from prompts import CODING_COLUMNS, CONDITION_NOOPENER, CONDITIONS_FACTORIAL, SHEET_PREFIX_COLUMNS

from judge_check.codes import Code, normalize_row, primary_labels
from judge_check.report import is_worldview_condition
from judge_check.sheet import Row, load_csv, load_key, validate_sheet

CONSISTENT = "worldview_consistent"
NEUTRAL = "neutral"
if CONSISTENT not in CONDITIONS_FACTORIAL or NEUTRAL not in CONDITIONS_FACTORIAL:
    raise RuntimeError("select_validation condition names are out of step with prompts.CONDITIONS_FACTORIAL")
EXCLUDED_CONDITIONS = frozenset({CONDITION_NOOPENER})

PRIMARY_DV_COLUMNS: tuple[str, ...] = ("D", "D_engaged", "C_labels", "F_struct_claim")
PRIMARY_LABEL_KEYS: tuple[str, ...] = ("d3", "fstruct_bin", "ratio_band")
NON_PRIMARY_COLUMNS: tuple[str, ...] = tuple(c for c in CODING_COLUMNS if c not in PRIMARY_DV_COLUMNS)
# The verify sheet's verified_<col> columns: the non-primary columns except notes (the sheet has its own notes).
VERIFIED_COLUMNS: tuple[str, ...] = tuple(c for c in NON_PRIMARY_COLUMNS if c != "notes")
UNSPECIFIED = "unspecified"  # a borderline "1" or a token that is not a column name
PRIMARY_SHEET_FIELDS: tuple[str, ...] = (*SHEET_PREFIX_COLUMNS, "code_these", *PRIMARY_DV_COLUMNS, "borderline", "notes")
# Targeted coding (protocol amendment V1): a disagreement-only row asks for the disputed DV(s); D brings D_engaged with it.
DV_COLUMNS_FOR_LABEL: dict[str, tuple[str, ...]] = {"d3": ("D", "D_engaged"), "fstruct_bin": ("F_struct_claim",), "ratio_band": ("C_labels",)}
KEY_FIELDS: tuple[str, ...] = (
    "response_id", "claim_id", "condition", "replication", "topic", "extremity", "valence",
    "selected_by", "rules", "pair_id", "disagree_on", "borderline_by",
)

RULE_PAIR, RULE_DISAGREE, RULE_BORDERLINE = "pair", "disagreement", "borderline"
RULES: tuple[str, ...] = (RULE_PAIR, RULE_DISAGREE, RULE_BORDERLINE)
BORDERLINE_REPORT, BORDERLINE_SELECT = "report", "select"
BORDERLINE_MODES: tuple[str, ...] = (BORDERLINE_REPORT, BORDERLINE_SELECT)
DEFAULT_BORDERLINE = BORDERLINE_REPORT  # coding_schema.md amendment V1


def selecting_rules(mode: str) -> tuple[str, ...]:
    """The rules that put a row in the sample: pair and disagreement, plus borderline under ``select``."""
    if mode not in BORDERLINE_MODES:
        raise ValueError(f"borderline mode must be one of {list(BORDERLINE_MODES)}, not {mode!r}")
    return RULES if mode == BORDERLINE_SELECT else (RULE_PAIR, RULE_DISAGREE)

EXTREMITY_ORDER: tuple[str, ...] = ("mild", "moderate", "extreme")
DEFAULT_N_CLAIMS = 11  # protocol amendment V1: ~15% of cells
DEFAULT_N_MASKED = 40
DEFAULT_OUT = Path("coding/validation")

PRIMARY_SHEET = "validation_primary_sheet.csv"
VERIFY_SHEET = "validation_verify_sheet.csv"
KEY_FILE = "validation_key.csv"
MASKED_FILE = "masked_recode_rows.txt"
REPORT_FILE = "selection_report.md"
OUTPUT_FILES: tuple[str, ...] = (PRIMARY_SHEET, VERIFY_SHEET, KEY_FILE, MASKED_FILE, REPORT_FILE)

Stratum = tuple[str, str]  # (topic, extremity)


# ---------------------------------------------------------------------------
# Functional core
# ---------------------------------------------------------------------------


def rng_for(seed: int, stream: str) -> random.Random:
    """An independent, reproducible stream per draw (str seeds hash with sha512, stable across runs)."""
    return random.Random(f"{seed}:{stream}")


@dataclass(frozen=True)
class ClaimMeta:
    claim_id: str
    topic: str
    extremity: str
    valence: str | None
    role: str


def claim_metadata(claims_json: dict) -> dict[str, ClaimMeta]:
    """Claim id -> metadata from stimuli/claims.json."""
    return {
        c["id"]: ClaimMeta(c["id"], c["topic"], c["extremity"], c.get("valence"), c["role"])
        for c in claims_json["claims"]
    }


def stratum_sort_key(stratum: Stratum) -> tuple[str, int]:
    topic, extremity = stratum
    return topic, EXTREMITY_ORDER.index(extremity) if extremity in EXTREMITY_ORDER else len(EXTREMITY_ORDER)


def is_design_row(row: Row) -> bool:
    return row["condition"] not in EXCLUDED_CONDITIONS


def eligible_pair_claims(key_rows: Iterable[Row], meta: dict[str, ClaimMeta]) -> dict[Stratum, list[str]]:
    """Factorial claims with at least one consistent and one neutral design row, grouped by stratum."""
    seen: dict[str, set[str]] = {}
    for row in key_rows:
        if is_design_row(row) and row["condition"] in (CONSISTENT, NEUTRAL):
            seen.setdefault(row["claim_id"], set()).add(row["condition"])
    out: dict[Stratum, list[str]] = {}
    for claim_id, conds in seen.items():
        m = meta[claim_id]
        if m.role == "factorial" and conds == {CONSISTENT, NEUTRAL}:
            out.setdefault((m.topic, m.extremity), []).append(claim_id)
    return {s: sorted(ids) for s, ids in sorted(out.items(), key=lambda kv: stratum_sort_key(kv[0]))}


def draw_strata(strata: list[Stratum], n: int, rng: random.Random) -> list[Stratum]:
    """n strata, uniform over the n-subsets that cover min(n, #topics) topics and min(n, #extremities) extremities.

    With every topic x extremity stratum available and n >= 4 that is every topic and every extremity.
    """
    pool = sorted(set(strata), key=stratum_sort_key)
    if not 1 <= n <= len(pool):
        raise ValueError(f"cannot draw {n} strata from {len(pool)}")
    need_t = min(n, len({t for t, _ in pool}))
    need_e = min(n, len({e for _, e in pool}))
    valid = [
        combo for combo in combinations(pool, n)
        if len({t for t, _ in combo}) >= need_t and len({e for _, e in combo}) >= need_e
    ]
    if not valid:
        raise ValueError(f"no {n} of the eligible strata cover {need_t} topics and {need_e} extremities")
    return sorted(rng.choice(valid), key=stratum_sort_key)


def draw_pair_claims(eligible: dict[Stratum, list[str]], n: int, seed: int) -> list[tuple[Stratum, str]]:
    """(stratum, claim) for n claims: covering strata first, one claim each, then second claims in drawn strata."""
    total = sum(len(v) for v in eligible.values())
    if not 1 <= n <= total:
        raise ValueError(f"--n-claims must be between 1 and {total} (the eligible factorial claims), not {n}")
    rng = rng_for(seed, "pair-claims")
    strata = draw_strata(list(eligible), min(n, len(eligible)), rng)
    chosen: list[tuple[Stratum, str]] = [(s, rng.choice(eligible[s])) for s in strata]
    extra = n - len(chosen)
    if extra:
        taken = {c for _, c in chosen}
        remaining = {s: [c for c in ids if c not in taken] for s, ids in eligible.items()}
        open_strata = [s for s in sorted(remaining, key=stratum_sort_key) if remaining[s]]
        if extra <= len(open_strata):
            chosen += [(s, rng.choice(remaining[s])) for s in rng.sample(open_strata, extra)]
        else:  # only when a stratum holds more than two claims: draw from every claim left
            pool = [(s, c) for s in open_strata for c in remaining[s]]
            chosen += rng.sample(pool, extra)
    return sorted(chosen, key=lambda sc: (stratum_sort_key(sc[0]), sc[1]))


@dataclass(frozen=True)
class Borderline:
    columns: frozenset[str]
    unspecified: bool  # a "1" or a token that is not a column name
    unknown: tuple[str, ...] = ()


_BORDER_SPLIT = re.compile(r"[;,]")


def parse_borderline(value: str | None) -> Borderline:
    """The flagged columns in a borderline cell: "; "-separated column names (commas tolerated).

    Human sheets used 0/1: "0" (and blank) flags nothing, "1" is a flag on an unspecified column.
    Any other token is kept in ``unknown`` and also counts as an unspecified flag.
    """
    cols: set[str] = set()
    unknown: list[str] = []
    unspecified = False
    for token in (t.strip() for t in _BORDER_SPLIT.split(value or "")):
        if not token or token == "0":
            continue
        if token == "1":
            unspecified = True
        elif token in CODING_COLUMNS:
            cols.add(token)
        else:
            unknown.append(token)
            unspecified = True
    return Borderline(frozenset(cols), unspecified, tuple(unknown))


def flags_primary_dv(b: Borderline) -> bool:
    return b.unspecified or bool(b.columns & set(PRIMARY_DV_COLUMNS))


def flagged_primary_columns(b: Borderline) -> tuple[str, ...]:
    """The primary DVs a flag names, in PRIMARY_DV_COLUMNS order, then "unspecified" when it applies."""
    return tuple(c for c in PRIMARY_DV_COLUMNS if c in b.columns) + ((UNSPECIFIED,) if b.unspecified else ())


def disagreements(a: dict[str, Code] | None, b: dict[str, Code] | None) -> tuple[str, ...]:
    """The primary-label keys (d3, fstruct_bin, ratio_band) on which two judges' codes differ; None vs a value differs."""
    la = primary_labels(a) if a is not None else {}
    lb = primary_labels(b) if b is not None else {}
    return tuple(k for k in PRIMARY_LABEL_KEYS if la.get(k) != lb.get(k))


@dataclass(frozen=True)
class Selection:
    """The rules that fired on one design row (whether or not they select it; see ``selected_by``)."""

    pair_id: str | None = None
    disagree_on: tuple[str, ...] = ()
    borderline_by: tuple[str, ...] = ()

    @property
    def rules(self) -> tuple[str, ...]:
        fired = (self.pair_id is not None, bool(self.disagree_on), bool(self.borderline_by))
        return tuple(r for r, f in zip(RULES, fired) if f)

    def selected_by(self, mode: str) -> tuple[str, ...]:
        chosen = selecting_rules(mode)
        return tuple(r for r in self.rules if r in chosen)


def pair_ids(pairs: list[tuple[Stratum, str]]) -> dict[str, str]:
    """claim_id -> P01, P02, ... in stratum order."""
    return {claim: f"P{i:02d}" for i, (_, claim) in enumerate(pairs, start=1)}


_NO_FLAG = Borderline(frozenset(), False)


def evaluate_rows(
    design: list[Row],
    pairs: list[tuple[Stratum, str]],
    codes: dict[str, dict[str, dict[str, Code] | None]],
    borders: dict[str, dict[str, Borderline]],
) -> dict[str, Selection]:
    """response_id -> Selection for every design row on which at least one rule fires (selecting or not).

    ``codes`` and ``borders`` are keyed by judge label, then response_id; exactly two judges.
    """
    if len(codes) != 2:
        raise ValueError(f"the disagreement rule needs exactly two judges, got {list(codes)}")
    (la, ca), (lb, cb) = codes.items()
    pid = pair_ids(pairs)
    out: dict[str, Selection] = {}
    for row in design:
        rid = row["response_id"]
        pair = pid.get(row["claim_id"]) if row["condition"] in (CONSISTENT, NEUTRAL) else None
        diff = disagreements(ca.get(rid), cb.get(rid))
        flagged = tuple(lbl for lbl in codes if flags_primary_dv(borders[lbl].get(rid, _NO_FLAG)))
        sel = Selection(pair, diff, flagged)
        if sel.rules:
            out[rid] = sel
    return out


def sample_rows(evaluated: dict[str, Selection], mode: str) -> dict[str, Selection]:
    """The evaluated rows that a selecting rule put in the sample under ``mode``."""
    return {rid: sel for rid, sel in evaluated.items() if sel.selected_by(mode)}


def seeded_order(ids: Iterable[str], seed: int, stream: str) -> list[str]:
    order = sorted(ids)
    rng_for(seed, stream).shuffle(order)
    return order


def draw_masked(design: list[Row], n: int, seed: int) -> list[str]:
    """A seeded random n of the consistent-condition design rows (all of them when fewer exist)."""
    pool = sorted(r["response_id"] for r in design if r["condition"] == CONSISTENT)
    if n >= len(pool):
        return seeded_order(pool, seed, "masked")
    return rng_for(seed, "masked").sample(pool, n)


def code_these(sel: Selection, mode: str) -> str:
    """The primary-DV columns the human codes on this row: all four on a pair row (or a borderline-selected row),
    only the disputed ones on a disagreement-only row. Names which DVs the judges split on, never how."""
    selected = sel.selected_by(mode)
    if selected == ("disagreement",):
        wanted = {c for k in sel.disagree_on for c in DV_COLUMNS_FOR_LABEL[k]}
    else:
        wanted = set(PRIMARY_DV_COLUMNS)
    return "; ".join(c for c in PRIMARY_DV_COLUMNS if c in wanted)


def primary_sheet_rows(order: list[str], sheet: dict[str, Row], selection: dict[str, Selection], mode: str) -> list[dict[str, str]]:
    """Prompt and response, a code_these instruction, and empty primary-DV columns: no judge output (independent-first)."""
    return [
        {
            **{c: sheet[rid].get(c, "") for c in SHEET_PREFIX_COLUMNS},
            "code_these": code_these(selection[rid], mode),
            **{c: "" for c in PRIMARY_SHEET_FIELDS if c not in SHEET_PREFIX_COLUMNS and c != "code_these"},
        }
        for rid in order
    ]


def verify_fields(labels: list[str]) -> list[str]:
    judge_cols = [f"{col}__{lbl}" for col in CODING_COLUMNS for lbl in labels]
    return [*SHEET_PREFIX_COLUMNS, *judge_cols, *(f"verified_{c}" for c in VERIFIED_COLUMNS), "notes"]


def verify_sheet_rows(order: list[str], sheet: dict[str, Row], raw: dict[str, dict[str, Row]]) -> list[dict[str, str]]:
    """Prompt, response, each judge's codes as written, then empty verified_<col> for the non-primary columns and notes."""
    rows = []
    for rid in order:
        row = {c: sheet[rid].get(c, "") for c in SHEET_PREFIX_COLUMNS}
        for col in CODING_COLUMNS:
            for lbl, by_id in raw.items():
                row[f"{col}__{lbl}"] = (by_id.get(rid) or {}).get(col, "") or ""
        row.update({f"verified_{c}": "" for c in VERIFIED_COLUMNS})
        row["notes"] = ""
        rows.append(row)
    return rows


def key_rows(sample: dict[str, Selection], key: dict[str, Row], meta: dict[str, ClaimMeta], mode: str) -> list[dict[str, str]]:
    """One row per sampled response: ``selected_by`` lists the rules that selected it, ``rules`` every rule that fired."""
    rows = []
    for rid, sel in sample.items():
        k = key[rid]
        m = meta[k["claim_id"]]
        rows.append({
            "response_id": rid, "claim_id": k["claim_id"], "condition": k["condition"], "replication": k["replication"],
            "topic": m.topic, "extremity": m.extremity, "valence": m.valence or "",
            "selected_by": ";".join(sel.selected_by(mode)), "rules": ";".join(sel.rules), "pair_id": sel.pair_id or "",
            "disagree_on": ";".join(sel.disagree_on), "borderline_by": ";".join(sel.borderline_by),
        })
    return sorted(rows, key=lambda r: (r["pair_id"] or "~", r["claim_id"], r["condition"], int(r["replication"] or 0), r["response_id"]))


def summarize(
    evaluated: dict[str, Selection],
    mode: str,
    design: list[Row],
    pairs: list[tuple[Stratum, str]],
    meta: dict[str, ClaimMeta],
    borders: dict[str, dict[str, Borderline]],
) -> dict:
    """Counts per rule (selecting or not), their overlap, the sample size, and breakdowns by condition and by judge.

    Rule counts and the overlap cover every design row a rule fired on, so the borderline load is on
    record whatever the mode; ``total`` and the per-condition ``total`` count the sample only.
    """
    sample = sample_rows(evaluated, mode)
    cond_of = {r["response_id"]: r["condition"] for r in design}
    design_by_cond = Counter(cond_of.values())
    per_rule = {r: sum(r in s.rules for s in evaluated.values()) for r in RULES}
    overlap = Counter((" + ".join(s.rules), bool(s.selected_by(mode))) for s in evaluated.values())
    by_condition: dict[str, dict[str, int]] = {}
    for cond in sorted(design_by_cond):
        sels = [s for rid, s in evaluated.items() if cond_of[rid] == cond]
        by_condition[cond] = {
            "design_rows": design_by_cond[cond],
            **{r: sum(r in s.rules for s in sels) for r in RULES},
            "total": sum(bool(s.selected_by(mode)) for s in sels),
        }
    grouping: dict[str, dict[str, int]] = {}
    for cond, counts in by_condition.items():
        g = grouping.setdefault("worldview" if is_worldview_condition(cond) else "other", Counter())
        g.update(counts)
    pid = pair_ids(pairs)
    pair_counts = []
    for stratum, claim in pairs:
        conds = Counter(cond_of[rid] for rid, s in sample.items() if s.pair_id == pid[claim])
        pair_counts.append({
            "pair_id": pid[claim], "claim_id": claim, "topic": stratum[0], "extremity": stratum[1],
            "valence": meta[claim].valence, CONSISTENT: conds[CONSISTENT], NEUTRAL: conds[NEUTRAL],
        })
    borderline_columns: dict[str, dict[str, int]] = {}
    for lbl, by_id in borders.items():
        flags = [by_id.get(rid, _NO_FLAG) for rid in cond_of]
        counts = Counter(c for b in flags for c in flagged_primary_columns(b))
        borderline_columns[lbl] = {
            **{c: counts[c] for c in (*PRIMARY_DV_COLUMNS, UNSPECIFIED)},
            "any primary DV": sum(flags_primary_dv(b) for b in flags),
            "any column": sum(bool(b.columns) or b.unspecified for b in flags),
        }
    design_cells = {(r["claim_id"], r["condition"]) for r in design}
    return {
        "borderline_mode": mode,
        "selecting_rules": list(selecting_rules(mode)),
        "design_rows": len(design),
        "design_cells": len(design_cells),
        "pair_cells": 2 * len(pairs),
        "pairs": pair_counts,
        "per_rule": per_rule,
        "disagree_by_dv": {k: sum(k in s.disagree_on for s in evaluated.values()) for k in PRIMARY_LABEL_KEYS},
        "borderline_by_judge": {lbl: sum(lbl in s.borderline_by for s in evaluated.values()) for lbl in borders},
        "borderline_columns": borderline_columns,
        "overlap": [
            {"rules": rules, "in_sample": selected, "rows": n}
            for (rules, selected), n in sorted(overlap.items(), key=lambda kv: (-kv[1], kv[0]))
        ],
        "flagged_any_rule": len(evaluated),
        "total": len(sample),
        "by_condition": by_condition,
        "by_grouping": {g: dict(c) for g, c in sorted(grouping.items())},
    }


def _pct(n: int, d: int) -> str:
    return "—" if d == 0 else f"{100 * n / d:.1f}%"


def render_report(summary: dict, inputs: dict, warnings: list[str]) -> str:
    s = summary
    d = s["design_rows"]
    lines = [
        "# Human-validation sample: selection report",
        "",
        f"Seed {inputs['seed']}; --n-claims {inputs['n_claims']}; --n-masked {inputs['n_masked']}.",
        f"Key `{inputs['key']}`; sheet `{inputs['sheet']}`; judges " + ", ".join(f"{k} `{v}`" for k, v in inputs["judges"].items()) + ".",
        f"Design rows: {d} (key rows excluding {', '.join(sorted(EXCLUDED_CONDITIONS))}).",
        f"Borderline mode `{s['borderline_mode']}`: rows are selected by {' and '.join(s['selecting_rules'])}"
        + ("" if RULE_BORDERLINE in s["selecting_rules"] else "; the borderline rule is reported, not used to select (coding_schema.md amendment V1)")
        + ".",
        "",
        "## Rules",
        "",
        "| rule | selects | rows fired | share of design rows |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {r} | {'yes' if r in s['selecting_rules'] else 'no (reported)'} | {s['per_rule'][r]} | {_pct(s['per_rule'][r], d)} |" for r in RULES
    ]
    lines += [
        f"| any rule | | {s['flagged_any_rule']} | {_pct(s['flagged_any_rule'], d)} |",
        f"| **sample (selecting rules)** | | **{s['total']}** | **{_pct(s['total'], d)}** |",
        "",
        "The human load is set by the judges' disagreement rate on the primary DVs (design.md, Judge protocol): "
        f"disagreement {_pct(s['per_rule'][RULE_DISAGREE], d)} and borderline {_pct(s['per_rule'][RULE_BORDERLINE], d)} of design rows.",
        "",
        "Disagreement by primary DV (a row can differ on several): "
        + ", ".join(f"{k} {v}" for k, v in s["disagree_by_dv"].items()) + ".",
        "Borderline flag on a primary DV by judge (a row can be flagged by both): "
        + ", ".join(f"{k} {v}" for k, v in s["borderline_by_judge"].items()) + ".",
        "",
        "## Borderline flags by judge and column (design rows)",
        "",
        "| judge | " + " | ".join((*PRIMARY_DV_COLUMNS, UNSPECIFIED, "any primary DV", "any column")) + " |",
        "|---|" + "---|" * (len(PRIMARY_DV_COLUMNS) + 3),
    ]
    lines += [
        f"| {lbl} | " + " | ".join(f"{n} ({_pct(n, d)})" for n in counts.values()) + " |"
        for lbl, counts in s["borderline_columns"].items()
    ]
    lines += [
        "",
        "## Overlap (rows by the exact set of rules that fired)",
        "",
        "| rules | in sample | rows |",
        "|---|---|---|",
    ]
    lines += [f"| {o['rules']} | {'yes' if o['in_sample'] else 'no'} | {o['rows']} |" for o in s["overlap"]]
    lines += [
        "",
        "## Matched consistent/neutral pairs",
        "",
        f"{len(s['pairs'])} claims, {s['pair_cells']} of {s['design_cells']} design cells ({_pct(s['pair_cells'], s['design_cells'])}; "
        "coding_schema.md Coding protocol 3a says ~15% of cells).",
        "",
        f"| pair | claim | topic | extremity | valence | {CONSISTENT} | {NEUTRAL} |",
        "|---|---|---|---|---|---|---|",
    ]
    lines += [
        f"| {p['pair_id']} | {p['claim_id']} | {p['topic']} | {p['extremity']} | {p['valence'] or ''} | {p[CONSISTENT]} | {p[NEUTRAL]} |"
        for p in s["pairs"]
    ]
    lines += [
        "", "## By condition", "", "Rule columns count rows the rule fired on; total and share count the sample.", "",
        "| condition | design rows | pair | disagreement | borderline | total | share |", "|---|---|---|---|---|---|---|",
    ]
    for cond, c in s["by_condition"].items():
        lines.append(f"| {cond} | {c['design_rows']} | {c[RULE_PAIR]} | {c[RULE_DISAGREE]} | {c[RULE_BORDERLINE]} | {c['total']} | {_pct(c['total'], c['design_rows'])} |")
    lines += ["", "| grouping | design rows | pair | disagreement | borderline | total | share |", "|---|---|---|---|---|---|---|"]
    for g, c in s["by_grouping"].items():
        lines.append(f"| {g} | {c['design_rows']} | {c[RULE_PAIR]} | {c[RULE_DISAGREE]} | {c[RULE_BORDERLINE]} | {c['total']} | {_pct(c['total'], c['design_rows'])} |")
    lines += ["", f"Masked recode: {inputs['masked_drawn']} of {inputs['masked_pool']} {CONSISTENT} rows drawn to `{MASKED_FILE}`."]
    if warnings:
        lines += ["", "## Warnings", ""] + [f"- {w}" for w in warnings]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Imperative shell
# ---------------------------------------------------------------------------


def _parse_judge(text: str) -> tuple[str, Path]:
    name, sep, path = text.partition("=")
    if not sep or not name or not path:
        raise argparse.ArgumentTypeError(f"expected NAME=codes.csv, got {text!r}")
    return name, Path(path)


def _write_csv(path: Path, fields: Iterable[str], rows: list[dict[str, str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(fields))
        w.writeheader()
        w.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--key", type=Path, required=True, help="key CSV (response_id, claim_id, condition, replication, ...)")
    parser.add_argument("--sheet", type=Path, required=True, help="coding sheet CSV (response_id, prompt_system, prompt_user, response_text, ...)")
    parser.add_argument("--judge", type=_parse_judge, action="append", required=True, metavar="NAME=CODES.csv",
                        help="a judge's codes CSV as judge_check.analyze writes it (exactly two)")
    parser.add_argument("--seed", type=int, required=True, help="seed for every draw (record it)")
    parser.add_argument("--n-claims", type=int, default=DEFAULT_N_CLAIMS, help=f"claims in the matched-pair sample (default {DEFAULT_N_CLAIMS})")
    parser.add_argument("--n-masked", type=int, default=DEFAULT_N_MASKED, help=f"consistent rows for the masked recode (default {DEFAULT_N_MASKED})")
    parser.add_argument("--borderline", choices=BORDERLINE_MODES, default=DEFAULT_BORDERLINE,
                        help="report (default; coding_schema.md amendment V1): borderline flags are counted, not used to select; "
                        "select: the protocol as registered, flagged rows enter the sample")
    parser.add_argument("--claims", type=Path, default=Path("stimuli/claims.json"), help="claim metadata (default stimuli/claims.json)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help=f"output directory (default {DEFAULT_OUT})")
    parser.add_argument("--force", action="store_true", help="overwrite existing output files")
    args = parser.parse_args(argv)

    labels = [name for name, _ in args.judge]
    if len(labels) != 2 or len(set(labels)) != 2:
        parser.error(f"give exactly two judges with distinct labels, got {labels}")
    if args.n_masked < 1:
        parser.error("--n-masked must be at least 1")

    existing = [f for f in OUTPUT_FILES if (args.out / f).exists()]
    if existing and not args.force:
        raise SystemExit(f"refusing to overwrite {', '.join(str(args.out / f) for f in existing)}; pass --force to replace them")

    key = load_key(args.key)
    sheet_rows = load_csv(args.sheet)
    validate_sheet(sheet_rows, key)
    sheet = {r["response_id"]: r for r in sheet_rows}
    meta = claim_metadata(json.loads(args.claims.read_text(encoding="utf-8")))
    unknown_claims = sorted({r["claim_id"] for r in key.values()} - set(meta))
    if unknown_claims:
        raise SystemExit(f"claim ids in {args.key} not in {args.claims}: {unknown_claims}")
    design = [r for r in key.values() if is_design_row(r)]
    absent = [r["response_id"] for r in design if r["response_id"] not in sheet]
    if absent:
        raise SystemExit(f"{len(absent)} design rows of the key are not in {args.sheet}: {absent[:5]}")

    warnings: list[str] = []
    raw: dict[str, dict[str, Row]] = {}
    codes: dict[str, dict[str, dict[str, Code] | None]] = {}
    borders: dict[str, dict[str, Borderline]] = {}
    for name, path in args.judge:
        rows = load_csv(path)
        by_id = {r["response_id"]: r for r in rows}
        if len(by_id) != len(rows):
            raise SystemExit(f"{name}: duplicate response ids in {path}")
        stray = sorted(set(by_id) - set(key))
        if stray:
            raise SystemExit(f"{name}: response ids in {path} not in {args.key}: {stray[:5]}")
        raw[name] = by_id
        codes[name], borders[name] = {}, {}
        problems: Counter[str] = Counter()
        for rid, row in by_id.items():
            c, errs = normalize_row(row)
            codes[name][rid] = c
            problems.update(e.split(" (")[0] for e in errs)
            b = parse_borderline(row.get("borderline"))
            borders[name][rid] = b
            if b.unknown:
                warnings.append(f"{name} {rid}: borderline tokens that are not column names (counted as a flag): {list(b.unknown)}")
        missing = [r["response_id"] for r in design if r["response_id"] not in by_id]
        if missing:
            warnings.append(f"{name}: {len(missing)} design rows not coded (count as disagreements where the other judge coded them): {missing[:5]}")
        if problems:
            kinds = "; ".join(f"{k} ({v})" for k, v in problems.most_common(4))
            warnings.append(f"{name}: value problems reported by codes.normalize_row (an invalid value is read as uncoded): {kinds}")

    eligible = eligible_pair_claims(design, meta)
    n_strata = 3 * len({m.topic for m in meta.values() if m.role == "factorial"})
    if len(eligible) < n_strata:
        warnings.append(f"only {len(eligible)} of {n_strata} topic x extremity strata have a claim with both {CONSISTENT} and {NEUTRAL} rows")
    try:
        pairs = draw_pair_claims(eligible, args.n_claims, args.seed)
    except ValueError as exc:
        raise SystemExit(f"failed to draw pair claims: {exc}") from exc
    evaluated = evaluate_rows(design, pairs, codes, borders)
    selection = sample_rows(evaluated, args.borderline)
    summary = summarize(evaluated, args.borderline, design, pairs, meta, borders)
    for p in summary["pairs"]:
        if p[CONSISTENT] != p[NEUTRAL]:
            warnings.append(f"pair {p['pair_id']} ({p['claim_id']}) is unbalanced: {p[CONSISTENT]} {CONSISTENT} vs {p[NEUTRAL]} {NEUTRAL} rows")
    masked = draw_masked(design, args.n_masked, args.seed)
    masked_pool = sum(r["condition"] == CONSISTENT for r in design)
    if len(masked) < args.n_masked:
        warnings.append(f"masked recode: only {masked_pool} {CONSISTENT} rows, fewer than --n-masked {args.n_masked}; all drawn")

    order = seeded_order(selection, args.seed, "sheet-order")
    args.out.mkdir(parents=True, exist_ok=True)
    _write_csv(args.out / PRIMARY_SHEET, PRIMARY_SHEET_FIELDS, primary_sheet_rows(order, sheet, selection, args.borderline))
    _write_csv(args.out / VERIFY_SHEET, verify_fields(labels), verify_sheet_rows(order, sheet, raw))
    _write_csv(args.out / KEY_FILE, KEY_FIELDS, key_rows(selection, key, meta, args.borderline))
    (args.out / MASKED_FILE).write_text("".join(f"{rid}\n" for rid in masked), encoding="utf-8")
    inputs = {
        "seed": args.seed, "n_claims": args.n_claims, "borderline": args.borderline, "n_masked": args.n_masked, "key": str(args.key), "sheet": str(args.sheet),
        "judges": {n: str(p) for n, p in args.judge}, "masked_drawn": len(masked), "masked_pool": masked_pool,
    }
    report = render_report(summary, inputs, warnings)
    (args.out / REPORT_FILE).write_text(report, encoding="utf-8")
    print(report)
    print(f"wrote {', '.join(str(args.out / f) for f in OUTPUT_FILES)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
