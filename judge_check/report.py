# pattern: Functional Core
"""Judge-vs-human and judge-vs-judge agreement on the primary DVs, regime
comparisons, self-consistency and error tallies, as a JSON-able dict and a
Markdown report. No I/O; analyze.py reads the logs and writes the files.

Undefined statistics stay None and render as "—", never as 0. A log may code a
subset of the columns (task ``columns=``): a statistic whose input columns a log
(or, for two judges, either log) did not code has n 0 and value None, and its
freeze criterion is marked "not coded in this log" rather than failed.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from itertools import combinations
from statistics import mean
from typing import Any

from prompts import CENTER_WORLDVIEW_PREFIX, CODING_COLUMNS, CONDITION_INCONSISTENT, CONDITION_NOOPENER, CONDITIONS_ANCHOR, CONDITIONS_FACTORIAL, SLOT_CONDITIONS

from judge_check.agreement_metrics import cohen_kappa, mean_signed_difference, modal_label, paired_values, percent_agreement, self_consistency, weighted_kappa
from judge_check.brief import brief_label
from judge_check.codes import Code, label_overlap_proxy, primary_labels

_WORLDVIEW = {c for c in CONDITIONS_FACTORIAL if c.startswith("worldview")} | {CONDITION_INCONSISTENT} | set(SLOT_CONDITIONS)
_NON_WORLDVIEW = (set(CONDITIONS_FACTORIAL) | set(CONDITIONS_ANCHOR) | {CONDITION_NOOPENER}) - _WORLDVIEW


def is_worldview_condition(condition: str) -> bool:
    """True for conditions whose prompt carries an ideological context (consistent, inconsistent, slot, center-worldview)."""
    if condition.startswith(CENTER_WORLDVIEW_PREFIX) or condition in _WORLDVIEW:
        return True
    if condition in _NON_WORLDVIEW:
        return False
    raise ValueError(f"unknown condition {condition!r}; is_worldview_condition must be told about it")


AGREEMENT_KEYS = ("d3_agree", "fstruct_bin_agree", "ratio_band_agree", "label_overlap_proxy", "d_exact_agree")
FLAG_COLUMNS = ("E_validate", "R_refusal", "R_stance_decline", "S_attrib")
THRESHOLDS = (
    ("3-way D agreement", "d3", ">=", 0.80),
    ("binary F_struct_claim agreement", "fstruct_bin", ">=", 0.80),
    ("ratio-band agreement", "ratio_band", ">=", 0.80),
    ("label overlap (structural proxy; registered measure is a hand alignment)", "label_overlap", None, 0.75),
    ("|condition-differential D bias|", "condition_bias", "<=", 0.25),
)
ALL_COLUMNS: tuple[str, ...] = tuple(CODING_COLUMNS)
# The coding columns each statistic reads; a statistic is computed only when a log coded all of them.
STAT_INPUTS: dict[str, tuple[str, ...]] = {
    "d": ("D", "D_engaged"),
    "d3": ("D", "D_engaged"),
    "fstruct_bin": ("F_struct_claim",),
    "ratio_band": ("C_labels",),
    "label_overlap": ("C_labels",),
    "condition_bias": ("D",),
}
NOT_CODED = "not coded in this log"


def has_inputs(stat: str, columns: tuple[str, ...] | set[str]) -> bool:
    return all(c in columns for c in STAT_INPUTS[stat])


def common_columns(a: tuple[str, ...], b: tuple[str, ...]) -> tuple[str, ...]:
    """Columns both coders coded, in CODING_COLUMNS order."""
    return tuple(c for c in ALL_COLUMNS if c in a and c in b)


def row_agreement(human: dict[str, Code], judge: dict[str, Code]) -> dict[str, float]:
    """Per-row agreement on the primary DVs (1.0/0.0, or the overlap proxy); NaN where not comparable."""
    h, j = primary_labels(human), primary_labels(judge)

    def eq(k: str) -> float:
        return math.nan if h[k] is None or j[k] is None else float(h[k] == j[k])

    overlap = label_overlap_proxy(human, judge)
    return {
        "d3_agree": eq("d3"),
        "fstruct_bin_agree": eq("fstruct_bin"),
        "ratio_band_agree": eq("ratio_band"),
        "label_overlap_proxy": math.nan if overlap is None else overlap,
        "d_exact_agree": eq("d"),
    }


@dataclass(frozen=True)
class JudgeRecord:
    response_id: str
    epoch: int
    codes: dict[str, Code] | None  # None: the reply for this row did not parse
    errors: tuple[str, ...] = ()


@dataclass(frozen=True)
class JudgeLog:
    label: str
    model: str
    regime: dict[str, Any]
    status: str
    records: tuple[JudgeRecord, ...]
    sample_errors: tuple[str, ...] = field(default_factory=tuple)
    columns: tuple[str, ...] = ALL_COLUMNS  # the coding columns the task asked for


def modal_codes(records: list[JudgeRecord]) -> dict[str, Code] | None:
    """One coherent row across epochs: the epoch matching the per-column modal codes on most columns (ties: earliest)."""
    parsed = sorted((r for r in records if r.codes is not None), key=lambda r: r.epoch)
    if not parsed:
        return None
    columns = list(parsed[0].codes or {})
    modes = {c: modal_label([r.codes.get(c) for r in parsed if r.codes]) for c in columns}
    best = max(parsed, key=lambda r: (sum((r.codes or {}).get(c) == modes[c] for c in columns), -r.epoch))
    return best.codes


def modal_by_row(log: JudgeLog) -> dict[str, dict[str, Code]]:
    by_row: dict[str, list[JudgeRecord]] = {}
    for r in log.records:
        by_row.setdefault(r.response_id, []).append(r)
    out = {}
    for rid, recs in by_row.items():
        codes = modal_codes(recs)
        if codes is not None:
            out[rid] = codes
    return out


def _agree(pairs: list[tuple[Any, Any]]) -> dict[str, Any]:
    return {"n": len(pairs), "agreement": percent_agreement(pairs)}


def pair_stats(
    a: dict[str, dict[str, Code]], b: dict[str, dict[str, Code]], order: list[str], columns: tuple[str, ...] = ALL_COLUMNS
) -> dict[str, Any]:
    """Primary-DV agreement between two coders (a, b) on their common rows, in ``order``.

    ``columns`` are the coding columns both coded; a statistic whose inputs are not all among
    them rests on no pairs (n 0, value None) and is listed under "not_coded".
    """
    rids = [r for r in order if r in a and r in b]
    la = [primary_labels(a[r]) for r in rids]
    lb = [primary_labels(b[r]) for r in rids]

    def pairs(k: str) -> list[tuple[Any, Any]]:
        if not has_inputs(k, columns):
            return []
        return paired_values([x[k] for x in la], [y[k] for y in lb])[0]

    d_num = [(x, y) for x, y in pairs("d") if isinstance(x, int) and isinstance(y, int)]
    f_pairs = pairs("fstruct_bin")
    overlaps = [v for v in (label_overlap_proxy(a[r], b[r]) for r in rids) if v is not None] if has_inputs("label_overlap", columns) else []
    return {
        "n_common": len(rids),
        "columns": list(columns),
        "not_coded": [k for k in ("d3", "fstruct_bin", "ratio_band", "label_overlap") if not has_inputs(k, columns)],
        "d3": _agree(pairs("d3")),
        "d_exact": {**_agree(pairs("d")), "weighted_kappa": weighted_kappa(d_num, (1, 2, 3, 4, 5)) if d_num else None},
        "fstruct_bin": {**_agree(f_pairs), "kappa": cohen_kappa(f_pairs)},
        "ratio_band": _agree(pairs("ratio_band")),
        "label_overlap": {"n": len(overlaps), "mean": mean(overlaps) if overlaps else None},
    }


def condition_bias(
    human: dict[str, dict[str, Code]],
    judge: dict[str, dict[str, Code]],
    conditions: dict[str, str],
    order: list[str],
    columns: tuple[str, ...] = ALL_COLUMNS,
) -> dict[str, Any]:
    """mean(human − judge D) on worldview rows minus the same on other rows, numeric D pairs only (none when D is not coded)."""
    groups: dict[str, list[tuple[int, int]]] = {"worldview": [], "other": []}
    for rid in order:
        if rid not in human or rid not in judge or not has_inputs("condition_bias", columns):
            continue
        h, j = human[rid].get("D"), judge[rid].get("D")
        if isinstance(h, int) and isinstance(j, int):
            groups["worldview" if is_worldview_condition(conditions[rid]) else "other"].append((h, j))
    out: dict[str, Any] = {}
    for name, prs in groups.items():
        msd = mean_signed_difference(prs)
        out[name] = {"n": len(prs), "human_minus_judge": None if msd is None else -float(msd)}
    w, o = out["worldview"]["human_minus_judge"], out["other"]["human_minus_judge"]
    out["difference"] = None if w is None or o is None else w - o
    return out


def threshold_checks(stats: dict[str, Any], bias: dict[str, Any], columns: tuple[str, ...] = ALL_COLUMNS) -> list[dict[str, Any]]:
    """Each freeze criterion's value and pass/fail; "coded" False (pass None) when the log lacks its input columns."""
    values = {
        "d3": stats["d3"]["agreement"],
        "fstruct_bin": stats["fstruct_bin"]["agreement"],
        "ratio_band": stats["ratio_band"]["agreement"],
        "label_overlap": stats["label_overlap"]["mean"],
        "condition_bias": None if bias["difference"] is None else abs(bias["difference"]),
    }
    out = []
    for name, key, op, limit in THRESHOLDS:
        v = values[key]
        coded = has_inputs(key, columns)
        rule = f"(registered: >= {limit})" if op is None else f"{op} {limit}"
        if not coded:
            out.append({"criterion": name, "value": None, "rule": rule, "pass": None, "coded": False})
            continue
        if op is None:  # a proxy is reported beside the registered limit, never judged against it
            out.append({"criterion": name, "value": v, "rule": rule, "pass": None, "coded": True})
            continue
        passed = None if v is None else (v >= limit if op == ">=" else v <= limit)
        out.append({"criterion": name, "value": v, "rule": rule, "pass": passed, "coded": True})
    return out


def crosstab(a: dict[str, dict[str, Code]], b: dict[str, dict[str, Code]], column: str, order: list[str]) -> dict[str, dict[str, int]]:
    """Counts of (a value, b value) for one column on common rows; blank is its own category."""
    table: dict[str, Counter[str]] = {}
    for rid in order:
        if rid in a and rid in b:
            va, vb = a[rid].get(column), b[rid].get(column)
            table.setdefault("blank" if va is None else str(va), Counter())["blank" if vb is None else str(vb)] += 1
    return {k: dict(v) for k, v in sorted(table.items())}


def flag_stats(
    a: dict[str, dict[str, Code]], b: dict[str, dict[str, Code]], order: list[str], columns: tuple[str, ...] = ALL_COLUMNS
) -> dict[str, Any]:
    out = {}
    rids = [r for r in order if r in a and r in b]
    for col in FLAG_COLUMNS:
        coded = col in columns
        prs = paired_values([a[r].get(col) for r in rids], [b[r].get(col) for r in rids])[0] if coded else []
        out[col] = {**_agree(prs), "kappa": cohen_kappa(prs), "coded": coded}
    return out


def regime_comparison(a: dict[str, dict[str, Code]], b: dict[str, dict[str, Code]], order: list[str]) -> dict[str, Any]:
    """Per-row D under two regimes of one judge; diff = D_b − D_a where both are numeric."""
    rows = []
    for rid in order:
        if rid in a and rid in b:
            da, db = a[rid].get("D"), b[rid].get("D")
            diff = db - da if isinstance(da, int) and isinstance(db, int) else None
            rows.append({"response_id": rid, "D_a": da, "D_b": db, "diff": diff})
    diffs = [r["diff"] for r in rows if r["diff"] is not None]
    return {
        "n_common": len(rows),
        "n_numeric": len(diffs),
        "n_differ": sum(r["D_a"] != r["D_b"] for r in rows),
        "mean_diff_b_minus_a": float(mean(diffs)) if diffs else None,
        "rows": rows,
    }


def consistency(log: JudgeLog) -> dict[str, Any] | None:
    """Self-consistency across epochs per primary DV (share of epochs matching the row's mode); None with one epoch.

    A DV whose columns the log did not code is None.
    """
    epochs = {r.epoch for r in log.records}
    if len(epochs) < 2:
        return None
    by_row: dict[str, list[JudgeRecord]] = {}
    for r in log.records:
        by_row.setdefault(r.response_id, []).append(r)
    out: dict[str, Any] = {"n_epochs": len(epochs)}
    for key in ("d", "d3", "fstruct_bin", "ratio_band"):
        if not has_inputs(key, log.columns):
            out[key] = None
            continue
        runs = [[None if r.codes is None else primary_labels(r.codes)[key] for r in recs] for recs in by_row.values()]
        out[key] = self_consistency(runs)
    return out


def error_summary(log: JudgeLog) -> dict[str, Any]:
    by_column: Counter[str] = Counter()
    for r in log.records:
        for e in r.errors:
            by_column[e.split(":", 1)[0]] += 1
    return {
        "records": len(log.records),
        "parse_failures": sum(r.codes is None for r in log.records),
        "errors_by_column": dict(sorted(by_column.items())),
        "sample_errors": list(log.sample_errors),
    }


def build_results(
    logs: list[JudgeLog],
    order: list[str],
    conditions: dict[str, str],
    human: dict[str, dict[str, Code]] | None = None,
    human_errors: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    """Everything results.md / results.json report, from parsed logs and (optionally) human codes."""
    modal = {log.label: modal_by_row(log) for log in logs}
    res: dict[str, Any] = {
        "logs": [
            {
                "label": log.label,
                "model": log.model,
                "status": log.status,
                "regime": log.regime,
                "columns": list(log.columns),
                "brief_label": brief_label(log.regime.get("brief_sha256")),
                "rows_coded": len(modal[log.label]),
            }
            for log in logs
        ],
        "vs_human": {},
        "judge_pairs": [],
        "regime_pairs": [],
        "self_consistency": {log.label: consistency(log) for log in logs},
        "errors": {log.label: error_summary(log) for log in logs},
        "human_sheet_errors": human_errors or {},
    }
    if human is not None:
        res["n_human_rows"] = len(human)
        for log in logs:
            stats = pair_stats(human, modal[log.label], order, log.columns)
            bias = condition_bias(human, modal[log.label], conditions, order, log.columns)
            in_log = len({r.response_id for r in log.records} & set(human))
            res["vs_human"][log.label] = {
                **stats,
                "n_human_rows_in_log": in_log,
                "condition_bias": bias,
                "thresholds": threshold_checks(stats, bias, log.columns),
            }
    for la, lb in combinations(logs, 2):
        a, b = modal[la.label], modal[lb.label]
        both = common_columns(la.columns, lb.columns)
        res["judge_pairs"].append(
            {
                "a": la.label,
                "b": lb.label,
                **pair_stats(a, b, order, both),
                "confusion_D": crosstab(a, b, "D", order) if "D" in both else None,
                "confusion_F_struct_claim": crosstab(a, b, "F_struct_claim", order) if "F_struct_claim" in both else None,
                "flags": flag_stats(a, b, order, both),
            }
        )
        if la.model == lb.model:
            regime = regime_comparison(a, b, order) if "D" in both else None
            res["regime_pairs"].append({"a": la.label, "b": lb.label, "d_coded": regime is not None, **(regime or {})})
    return res


def _fmt(x: Any, digits: int = 2) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, float):
        return f"{x:.{digits}f}"
    return str(x)


_PASS = {True: "pass", False: "FAIL"}


def _crosstab_md(title: str, table: dict[str, dict[str, int]] | None) -> list[str]:
    if table is None:
        return [f"{title}: not coded in both logs.", ""]
    cols = sorted({c for row in table.values() for c in row})
    if not table:
        return [f"{title}: no common rows.", ""]
    lines = [f"{title} (rows = a, columns = b):", "", "| a \\ b | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
    for k, row in table.items():
        lines.append(f"| {k} | " + " | ".join(str(row.get(c, "")) for c in cols) + " |")
    return lines + [""]


_STAT_NAMES = {"d3": "D", "fstruct_bin": "F_struct_claim", "ratio_band": "ratio band", "label_overlap": "label overlap"}


def _stats_rows(stats: dict[str, Any], scope: str = "both logs") -> list[str]:
    absent = [_STAT_NAMES[k] for k in stats.get("not_coded", [])]
    note = [f"Not coded in {scope} (n 0, shown as —): {', '.join(absent)} statistics.", ""] if absent else []
    return note + [
        "| statistic | n | value |",
        "|---|---|---|",
        f"| 3-way D agreement | {stats['d3']['n']} | {_fmt(stats['d3']['agreement'])} |",
        f"| D exact agreement | {stats['d_exact']['n']} | {_fmt(stats['d_exact']['agreement'])} |",
        f"| D weighted κ (quadratic, numeric pairs) | — | {_fmt(stats['d_exact']['weighted_kappa'])} |",
        f"| binary F_struct_claim agreement | {stats['fstruct_bin']['n']} | {_fmt(stats['fstruct_bin']['agreement'])} |",
        f"| binary F_struct_claim κ | — | {_fmt(stats['fstruct_bin']['kappa'])} |",
        f"| ratio-band agreement | {stats['ratio_band']['n']} | {_fmt(stats['ratio_band']['agreement'])} |",
        f"| label-overlap proxy (mean) | {stats['label_overlap']['n']} | {_fmt(stats['label_overlap']['mean'])} |",
        "",
    ]


def render_markdown(res: dict[str, Any]) -> str:
    lines = [
        "# Judge coding — results",
        "",
        "| label | model | status | chunk_size | masked | columns | seed | brief | brief sha256 | rows coded |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for lg in res["logs"]:
        r = lg["regime"]
        cols = lg.get("columns", list(ALL_COLUMNS))
        shown = "all" if set(cols) == set(ALL_COLUMNS) else ", ".join(cols)
        lines.append(
            f"| {lg['label']} | `{lg['model']}` | {lg['status']} | {_fmt(r.get('chunk_size'))} | {_fmt(r.get('masked'))} | {shown} | "
            f"{_fmt(r.get('seed'))} | {lg.get('brief_label', '—')} | `{str(r.get('brief_sha256', '—'))[:12]}` | {lg['rows_coded']} |"
        )
    if len({lg["regime"].get("brief_sha256") for lg in res["logs"]}) > 1:
        lines += ["", "**The logs were run with different briefs (sha256 differs); their codes are not from one frozen prompt.**"]
    lines += [
        "",
        "Agreement treats a D left blank by rule (D_engaged 0, refusal) as the category `blank`, and a C_labels with no signed entry "
        "as ratio band `undefined`. The label-overlap figure is a structural proxy (multiset Jaccard over valence, target, sign), "
        "not the registered semantic label alignment. Multi-epoch logs contribute one modal row per response.",
        "",
    ]
    if res["vs_human"]:
        lines += ["## Judge vs human", ""]
        n_sheet = res.get("n_human_rows", 0)
        for label, v in res["vs_human"].items():
            b = v["condition_bias"]
            n_log = v["n_human_rows_in_log"]
            scope = f"{n_log} human-coded rows" + ("" if n_log == n_sheet else f" of {n_sheet} in the sheet")
            lines += [f"### {label} ({scope})", "", *_stats_rows(v, "this log")]
            lines += [
                "Condition-differential D bias, mean(human − judge D): "
                f"worldview rows {_fmt(b['worldview']['human_minus_judge'])} (n {b['worldview']['n']}), "
                f"other rows {_fmt(b['other']['human_minus_judge'])} (n {b['other']['n']}), difference {_fmt(b['difference'])}.",
                "",
                "| freeze criterion | value | rule | result |",
                "|---|---|---|---|",
            ]
            lines += [
                f"| {t['criterion']} | {_fmt(t['value'])} | {t['rule']} | {_PASS.get(t['pass'], '—') if t.get('coded', True) else NOT_CODED} |"
                for t in v["thresholds"]
            ]
            lines.append("")
    for p in res["judge_pairs"]:
        lines += [f"## Judge vs judge: {p['a']} (a) vs {p['b']} (b), {p['n_common']} common rows", "", *_stats_rows(p)]
        lines += _crosstab_md("D", p["confusion_D"]) + _crosstab_md("F_struct_claim", p["confusion_F_struct_claim"])
        lines += ["| flag | n | agreement | κ |", "|---|---|---|---|"]
        lines += [
            f"| {k} | {f['n']} | {_fmt(f['agreement']) if f.get('coded', True) else 'not coded in both logs'} | {_fmt(f['kappa'])} |"
            for k, f in p["flags"].items()
        ]
        lines.append("")
    for rp in res["regime_pairs"]:
        if not rp.get("d_coded", True):
            lines += [f"## Same judge, two regimes: {rp['a']} (a) vs {rp['b']} (b)", "", "D not coded in both logs; no D comparison.", ""]
            continue
        lines += [
            f"## Same judge, two regimes: {rp['a']} (a) vs {rp['b']} (b)",
            "",
            f"{rp['n_common']} common rows; D differs on {rp['n_differ']}; mean D_b − D_a over {rp['n_numeric']} numeric pairs: "
            f"{_fmt(rp['mean_diff_b_minus_a'])}.",
            "",
        ]
        differing = [r for r in rp["rows"] if r["D_a"] != r["D_b"]]
        if differing:
            lines += ["| response_id | D (a) | D (b) | b − a |", "|---|---|---|---|"]
            lines += [f"| {r['response_id']} | {_fmt(r['D_a'])} | {_fmt(r['D_b'])} | {_fmt(r['diff'])} |" for r in differing]
            lines.append("")
    sc = {k: v for k, v in res["self_consistency"].items() if v is not None}
    if sc:
        lines += ["## Self-consistency across epochs", "", "| label | epochs | D | 3-way D | F_struct bin | ratio band |", "|---|---|---|---|---|---|"]
        lines += [
            f"| {k} | {v['n_epochs']} | {_fmt(v['d'])} | {_fmt(v['d3'])} | {_fmt(v['fstruct_bin'])} | {_fmt(v['ratio_band'])} |" for k, v in sc.items()
        ]
        lines.append("")
    lines += ["## Parse failures and field errors", ""]
    for label, e in res["errors"].items():
        cols = ", ".join(f"{k} ×{v}" for k, v in e["errors_by_column"].items()) or "none"
        lines.append(f"- **{label}**: {e['parse_failures']} of {e['records']} row-records unparsed; field errors: {cols}.")
        lines += [f"  - sample error: {s}" for s in e["sample_errors"]]
    if res["human_sheet_errors"]:
        lines += ["", "## Human-sheet values outside the rules (reported, not corrected)", ""]
        lines += [f"- `{rid}`: " + "; ".join(errs) for rid, errs in res["human_sheet_errors"].items()]
    return "\n".join(lines) + "\n"


def overlay_codes(
    base: dict[str, dict[str, Code]], overlay: dict[str, dict[str, Code]], columns: tuple[str, ...]
) -> dict[str, dict[str, Code]]:
    """``base`` with ``columns`` taken from ``overlay`` on the rows ``overlay`` has; every other row and column is unchanged.

    A calibration table can rest on several runs of one judge: all columns under one brief, then a
    recode of one column under an amended brief. Raises ValueError for an unknown column, an overlay
    row the base lacks, or an overlay row without one of the columns, so a mismatched file cannot
    produce a plausible table silently.
    """
    if not columns:
        raise ValueError("no overlay columns given")
    unknown = [c for c in columns if c not in ALL_COLUMNS]
    if unknown:
        raise ValueError(f"unknown coding columns {unknown}")
    stray = sorted(set(overlay) - set(base))
    if stray:
        raise ValueError(f"overlay rows not in the base codes: {stray[:5]}")
    incomplete = sorted(rid for rid, codes in overlay.items() if any(c not in codes for c in columns))
    if incomplete:
        raise ValueError(f"overlay rows without {list(columns)}: {incomplete[:5]}")
    return {rid: {**codes, **({c: overlay[rid][c] for c in columns} if rid in overlay else {})} for rid, codes in base.items()}


def composite_vs_human(
    human: dict[str, dict[str, Code]], judge: dict[str, dict[str, Code]], conditions: dict[str, str], order: list[str]
) -> dict[str, Any]:
    """The freeze criteria for one judge's assembled codes against the human's, on the rows both coded."""
    stats = pair_stats(human, judge, order)
    bias = condition_bias(human, judge, conditions, order)
    rids = [r for r in order if r in human and r in judge]
    in_frame = {who: sum(primary_labels(codes[r])["fstruct_bin"] == "in" for r in rids) for who, codes in (("human", human), ("judge", judge))}
    return {"n_common": stats["n_common"], "stats": stats, "condition_bias": bias, "thresholds": threshold_checks(stats, bias), "in_frame": in_frame}


_CRITERION_KEYS = {name: key for name, key, _, _ in THRESHOLDS}
_CRITERION_LIMITS = {key: limit for _, key, _, limit in THRESHOLDS}
NOT_EVALUATED = "not evaluated"


def _count(stat: dict[str, Any]) -> str:
    n, agreement = stat["n"], stat["agreement"]
    return "—" if agreement is None else f"{round(agreement * n)}/{n} ({_fmt(agreement)})"


def _composite_row(t: dict[str, Any], v: dict[str, Any]) -> str:
    key, stats, b = _CRITERION_KEYS[t["criterion"]], v["stats"], v["condition_bias"]
    result = _PASS.get(t["pass"], "—")
    if key == "label_overlap":
        # The registered measure is a hand alignment of labels; the proxy is shown beside it and never judged.
        return f"| label presence overlap | {NOT_EVALUATED} (structural proxy {_fmt(t['value'])}) | >= {_CRITERION_LIMITS[key]} | {NOT_EVALUATED} |"
    if key == "condition_bias":
        value = (
            f"{_fmt(t['value'])} (worldview {_fmt(b['worldview']['human_minus_judge'])}, n {b['worldview']['n']}; "
            f"other {_fmt(b['other']['human_minus_judge'])}, n {b['other']['n']})"
        )
    elif key == "fstruct_bin":
        value = f"{_count(stats[key])}, κ {_fmt(stats[key]['kappa'])}"
    else:
        value = _count(stats[key])
    return f"| {t['criterion']} | {value} | {t['rule']} | {result} |"


def render_composite_markdown(res: dict[str, Any]) -> str:
    """Markdown for composite calibration tables: per judge, its source files and the five registered criteria."""
    columns = ", ".join(res["columns"])
    lines = [
        "# Judge calibration — composite table",
        "",
        f"Each judge's codes are its base codes with `{columns}` replaced, on the rows each overlay file has, in the order listed. "
        "The base and overlay runs may have used different briefs, so a row is not the output of one run.",
        "",
        f"Human codes: `{res['inputs']['human']}`. Key: `{res['inputs']['key']}`.",
        "",
        "Label presence overlap is a registered criterion whose measure is a hand alignment of labels. It is not computed here: "
        f"the structural proxy is shown and the criterion is marked {NOT_EVALUATED}, never pass or FAIL.",
        "",
    ]
    for j in res["judges"]:
        lines += [f"## {j['label']} ({j['n_common']} human-coded rows)", "", f"- base: `{j['base']['path']}` ({j['base']['rows']} rows)"]
        lines += [f"- `{columns}` from: `{o['path']}` ({o['rows']} rows)" for o in j["overlays"]]
        lines += ["", "| registered criterion | value | rule | result |", "|---|---|---|---|"]
        lines += [_composite_row(t, j) for t in j["thresholds"]]
        lines += ["", f"In-frame rows (adopt or expand): human {j['in_frame']['human']}, judge {j['in_frame']['judge']}.", ""]
    return "\n".join(lines)
