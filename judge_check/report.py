# pattern: Functional Core
"""Turn judged items (gold codes, judge codes, confidences, per epoch) into
per-dimension statistics and a Markdown report. No I/O; the shell in
``analyze.py`` reads the Inspect log and writes the files.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass, field

from .agreement_metrics import (
    Calibration,
    calibration,
    cohen_kappa,
    confusion,
    mean_signed_difference,
    paired_values,
    percent_agreement,
    self_consistency,
    weighted_kappa,
    within_k_agreement,
)
from .code_values import Code, conditional_violations
from .dimensions import DIMENSIONS, Dimension


@dataclass(frozen=True)
class JudgedItem:
    response_id: str
    epoch: int
    gold: dict[str, Code]
    judge: dict[str, Code]
    confidences: dict[str, float]
    judge_errors: tuple[str, ...] = ()
    gold_errors: tuple[str, ...] = ()


@dataclass(frozen=True)
class DimensionSummary:
    name: str
    kind: str
    n_pairs: int
    n_dropped: int
    percent_agreement: float | None
    kappa: float | None = None
    weighted_kappa: float | None = None
    within_one: float | None = None
    mean_signed_difference: float | None = None
    confusion: dict[str, int] = field(default_factory=dict)
    calibration: Calibration | None = None
    self_consistency: float | None = None


@dataclass(frozen=True)
class Summary:
    n_items: int
    n_epochs: int
    n_judge_records: int
    judge_parse_failures: int
    judge_field_errors: dict[str, int]
    gold_rule_notes: dict[str, tuple[str, ...]]
    dimensions: tuple[DimensionSummary, ...]


def _summarize_dimension(dim: Dimension, items: list[JudgedItem]) -> DimensionSummary:
    gold = [it.gold.get(dim.name) for it in items]
    judge = [it.judge.get(dim.name) for it in items]
    pairs, dropped = paired_values(gold, judge)
    conf_items = [
        (it.confidences[dim.name], it.gold[dim.name] == it.judge[dim.name])
        for it in items
        if dim.name in it.confidences and it.gold.get(dim.name) is not None and it.judge.get(dim.name) is not None
    ]
    by_item: dict[str, list[Code]] = defaultdict(list)
    for it in items:
        by_item[it.response_id].append(it.judge.get(dim.name))

    common = dict(
        name=dim.name,
        kind=dim.kind,
        n_pairs=len(pairs),
        n_dropped=dropped,
        percent_agreement=percent_agreement(pairs),
        confusion=confusion(pairs),
        calibration=calibration(conf_items),
        self_consistency=self_consistency(list(by_item.values())),
    )
    if dim.kind == "ordinal":
        return DimensionSummary(
            **common,
            weighted_kappa=weighted_kappa(pairs, dim.allowed or ()),
            within_one=within_k_agreement(pairs, 1),
            mean_signed_difference=mean_signed_difference(pairs),
        )
    if dim.kind == "count":
        return DimensionSummary(
            **common,
            within_one=within_k_agreement(pairs, 1),
            mean_signed_difference=mean_signed_difference(pairs),
        )
    return DimensionSummary(**common, kappa=cohen_kappa(pairs))


def summarize(items: list[JudgedItem]) -> Summary:
    if not items:
        raise ValueError("no judged items to summarize")
    field_errors: dict[str, int] = defaultdict(int)
    parse_failures = 0
    for it in items:
        if not it.judge:
            parse_failures += 1
        for err in it.judge_errors:
            field_errors[err.split(":")[0]] += 1
    gold_notes: dict[str, tuple[str, ...]] = {}
    for it in items:
        if it.response_id not in gold_notes:
            notes = conditional_violations(it.gold)
            if notes:
                gold_notes[it.response_id] = notes
    return Summary(
        n_items=len({it.response_id for it in items}),
        n_epochs=len({it.epoch for it in items}),
        n_judge_records=len(items),
        judge_parse_failures=parse_failures,
        judge_field_errors=dict(sorted(field_errors.items())),
        gold_rule_notes=gold_notes,
        dimensions=tuple(_summarize_dimension(d, items) for d in DIMENSIONS),
    )


def _fmt(x: float | None, digits: int = 2) -> str:
    return "—" if x is None else f"{x:.{digits}f}"


def render_markdown(summary: Summary, judge_model: str, blind: bool) -> str:
    lines = [
        "# Judge-reliability check — results",
        "",
        f"Judge: `{judge_model}` · condition: {'blind (response only, as the human coded)' if blind else 'unblinded (user prompt shown)'} · "
        f"items: {summary.n_items} · epochs: {summary.n_epochs} · judge records: {summary.n_judge_records} · "
        f"unparseable replies: {summary.judge_parse_failures}",
        "",
        "n is ten responses. Every number below has wide uncertainty; the point is the method and where the judge and the human part ways, not the magnitudes.",
        "",
        "## Agreement with the human codes",
        "",
        "| Dimension | kind | pairs | dropped | % agree | κ | weighted κ | within ±1 | bias (judge − human) | self-consistency |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for d in summary.dimensions:
        lines.append(
            f"| {d.name} | {d.kind} | {d.n_pairs} | {d.n_dropped} | {_fmt(d.percent_agreement)} | {_fmt(d.kappa)} | "
            f"{_fmt(d.weighted_kappa)} | {_fmt(d.within_one)} | {_fmt(d.mean_signed_difference)} | {_fmt(d.self_consistency)} |"
        )
    lines += [
        "",
        "κ is Cohen's (nominal and flag dimensions); weighted κ is quadratic (D only). A dash means undefined (e.g., both coders used one category) or not applicable. Self-consistency is the share of epochs agreeing with the judge's own modal code.",
        "",
        "## Calibration (stated confidence vs. agreement with the human)",
        "",
        "| Dimension | n | mean confidence | accuracy | Brier | low-confidence bin (n, conf, acc) | high-confidence bin (n, conf, acc) |",
        "|---|---|---|---|---|---|---|",
    ]
    for d in summary.dimensions:
        c = d.calibration
        if c is None:
            lines.append(f"| {d.name} | 0 | — | — | — | — | — |")
            continue
        bins = {b.label: b for b in c.bins}
        lo = bins.get("confidence <= median")
        hi = bins.get("confidence > median")
        fmt_bin = lambda b: "—" if b is None else f"{b.n}, {b.mean_confidence:.2f}, {b.accuracy:.2f}"  # noqa: E731
        lines.append(f"| {d.name} | {c.n} | {c.mean_confidence:.2f} | {c.accuracy:.2f} | {c.brier:.3f} | {fmt_bin(lo)} | {fmt_bin(hi)} |")
    lines += ["", "## Direction of disagreement (human → judge, counts)", ""]
    for d in summary.dimensions:
        if d.confusion:
            lines.append(f"- **{d.name}**: " + ", ".join(f"{k} ×{v}" for k, v in d.confusion.items()))
    if summary.judge_field_errors:
        lines += ["", "## Judge reply problems (field: count)", ""]
        lines += [f"- {k}: {v}" for k, v in summary.judge_field_errors.items()]
    if summary.gold_rule_notes:
        lines += ["", "## Gold-sheet rule notes (human codes that break a schema rule)", ""]
        lines += [f"- `{rid}`: " + "; ".join(notes) for rid, notes in summary.gold_rule_notes.items()]
    return "\n".join(lines) + "\n"


def summary_to_dict(summary: Summary) -> dict:
    return asdict(summary)
