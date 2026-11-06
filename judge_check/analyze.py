# pattern: Imperative Shell
"""Read judge_coding logs and write per-judge codes CSVs plus results.md / results.json.

    uv run python -m judge_check.analyze --key coding/prepilot3/prepilot3_coding_sheet_key.csv \\
        --out coding/prepilot3/harness --human coding/prepilot3/prepilot3_coding_sheet.csv \\
        --label opus=logs/<opus>.eval --label gemini=logs/<gemini>.eval

<label>_codes.csv has response_id, the 18 coding columns and the derived counts
(one modal row per response; columns the log's task did not request are blank);
<label>_codes_epochs.json keeps every epoch.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from inspect_ai.log import EvalLog, read_eval_log

from prompts import CODING_COLUMNS, DERIVED_COLUMNS

from judge_check.codes import MASKED_COLUMNS, derived_counts, human_codes_from_sheet_row, human_sheet_errors, pad_codes, row_to_sheet_values
from judge_check.report import JudgeLog, JudgeRecord, build_results, modal_by_row, render_markdown
from judge_check.sheet import load_csv, load_key
from judge_check.task import STORE_KEY


def log_columns(regime: dict) -> tuple[str, ...]:
    """The coding columns a log's task requested: its ``columns`` metadata, or (logs before columns=) the masked or full set."""
    recorded = regime.get("columns")
    if recorded is not None:
        unknown = [c for c in recorded if c not in CODING_COLUMNS]
        if unknown:
            raise ValueError(f"log metadata names unknown coding columns {unknown}")
        return tuple(c for c in CODING_COLUMNS if c in recorded)
    return MASKED_COLUMNS if regime.get("masked") else tuple(CODING_COLUMNS)


def judge_log_from_eval(label: str, log: EvalLog) -> JudgeLog:
    """Per-row, per-epoch records from a judge_coding log's sample stores; codes padded to all 18 columns."""
    if log.samples is None:
        raise ValueError(f"{label}: log has no samples (header-only read?)")
    records: list[JudgeRecord] = []
    sample_errors: list[str] = []
    for s in log.samples:
        rids = list((s.metadata or {}).get("response_ids", []))
        if not rids:
            raise ValueError(f"{label}: sample {s.id} has no response_ids; not a judge_coding log")
        stored = (s.store or {}).get(STORE_KEY, {})
        if s.error is not None:
            sample_errors.append(f"{s.id} epoch {s.epoch}: {s.error.message}")
        for rid in rids:
            row = stored.get(rid) or {"codes": None, "errors": ["completion: no stored result (sample error?)"]}
            codes = None if row["codes"] is None else pad_codes(row["codes"])
            records.append(JudgeRecord(rid, int(s.epoch), codes, tuple(row.get("errors") or ())))
    regime = dict(log.eval.metadata or {})
    return JudgeLog(label, log.eval.model, regime, str(log.status), tuple(records), tuple(sample_errors), log_columns(regime))


def write_codes_csv(path: Path, modal: dict[str, dict], order: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["response_id", *CODING_COLUMNS, *DERIVED_COLUMNS], restval="")
        w.writeheader()
        for rid in order:
            if rid in modal:
                derived = {k: "" if v is None else v for k, v in derived_counts(modal[rid]).items()}
                w.writerow({"response_id": rid, **row_to_sheet_values(modal[rid]), **derived})


def _parse_label(text: str) -> tuple[str, Path]:
    name, sep, path = text.partition("=")
    if not sep or not name or not path:
        raise argparse.ArgumentTypeError(f"expected NAME=log.eval, got {text!r}")
    return name, Path(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--key", type=Path, required=True, help="key CSV (response_id -> condition, ...)")
    parser.add_argument("--out", type=Path, required=True, help="output directory")
    parser.add_argument("--human", type=Path, help="coding sheet with human codes")
    parser.add_argument("--label", type=_parse_label, action="append", required=True, metavar="NAME=LOG", help="a judge log (repeatable)")
    args = parser.parse_args(argv)

    key = load_key(args.key)
    order = list(key)
    conditions = {rid: row["condition"] for rid, row in key.items()}
    labels = [name for name, _ in args.label]
    if len(set(labels)) != len(labels):
        parser.error(f"duplicate labels: {labels}")

    logs = []
    for name, path in args.label:
        jl = judge_log_from_eval(name, read_eval_log(str(path)))
        unknown = sorted({r.response_id for r in jl.records} - set(key))
        if unknown:
            raise SystemExit(f"{name}: response ids not in {args.key}: {unknown[:5]}")
        if jl.status != "success":
            print(f"WARNING: {name} ({path}) has status {jl.status!r}; analyzing the samples it has")
        logs.append(jl)

    human = human_errors = None
    if args.human:
        sheet = load_csv(args.human)
        human = {r["response_id"]: c for r in sheet if (c := human_codes_from_sheet_row(r)) is not None}
        human_errors = {r["response_id"]: e for r in sheet if (e := human_sheet_errors(r))}

    args.out.mkdir(parents=True, exist_ok=True)
    for jl in logs:
        write_codes_csv(args.out / f"{jl.label}_codes.csv", modal_by_row(jl), order)
        epochs = {}
        for r in jl.records:
            epochs.setdefault(r.response_id, []).append({"epoch": r.epoch, "codes": r.codes, "errors": list(r.errors)})
        (args.out / f"{jl.label}_codes_epochs.json").write_text(json.dumps(epochs, indent=2, ensure_ascii=False), encoding="utf-8")

    results = build_results(logs, order, conditions, human, human_errors)
    for lg in results["logs"]:
        cols = "all columns" if len(lg["columns"]) == len(CODING_COLUMNS) else "columns " + ", ".join(lg["columns"])
        print(f"{lg['label']}: brief {lg['brief_label']} ({str(lg['regime'].get('brief_sha256', '—'))[:12]}), {cols}")
    results["inputs"] = {"key": str(args.key), "human": str(args.human) if args.human else None, "logs": {n: str(p) for n, p in args.label}}
    (args.out / "results.md").write_text(render_markdown(results), encoding="utf-8")
    (args.out / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"wrote {args.out}/results.md, results.json and {len(logs)} codes CSV(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
