# pattern: Imperative Shell
"""Write the calibration table for judges whose codes come from several runs.

    uv run python -m judge_check.composite --key coding/prepilot3/prepilot3_coding_sheet_key.csv \\
        --human coding/prepilot3/prepilot3_coding_sheet_f3.csv --out coding/judge_calibration/final/composite.md \\
        --columns F_struct_claim \\
        --judge opus=coding/judge_calibration/opus_row_codes.csv \\
        --overlay opus=coding/judge_calibration/f2/opus_f2_codes.csv \\
        --overlay opus=coding/judge_calibration/f3_provisional/opus_f3_codes.csv

Each --judge names a codes CSV written by analyze from an all-column run. Each --overlay
replaces --columns in that judge's codes on the rows its file has, in command-line order.
analyze reports one log at a time, so it cannot show a table whose D comes from one run
and whose F_struct_claim comes from a later recode; this does, and marks the registered
label-overlap criterion "not evaluated" rather than leaving its result blank.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from prompts import CODING_COLUMNS

from judge_check.codes import Code, human_codes_from_sheet_row, normalize_row
from judge_check.report import composite_vs_human, overlay_codes, render_composite_markdown
from judge_check.sheet import load_csv, load_key


def load_codes(path: Path, columns: tuple[str, ...]) -> tuple[dict[str, dict[str, Code]], list[str]]:
    """Typed codes for ``columns`` from a codes CSV, plus its value problems as ``"<id>: <problem>"`` strings."""
    rows = load_csv(path)
    if not rows:
        raise ValueError(f"failed to read codes from {path}: no rows")
    missing = [c for c in ("response_id", *columns) if c not in rows[0]]
    if missing:
        raise ValueError(f"failed to read codes from {path}: missing columns {missing}")
    ids = [r["response_id"] for r in rows]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        raise ValueError(f"failed to read codes from {path}: duplicate response ids {duplicates[:5]}")
    codes: dict[str, dict[str, Code]] = {}
    problems: list[str] = []
    for row in rows:
        codes[row["response_id"]], errors = normalize_row(row, columns)
        problems += [f"{row['response_id']}: {e}" for e in errors]
    return codes, problems


def _parse_named(text: str) -> tuple[str, Path]:
    name, sep, path = text.partition("=")
    if not sep or not name or not path:
        raise argparse.ArgumentTypeError(f"expected NAME=codes.csv, got {text!r}")
    return name, Path(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--key", type=Path, required=True, help="key CSV (response_id -> condition, ...)")
    parser.add_argument("--human", type=Path, required=True, help="coding sheet with human codes")
    parser.add_argument("--out", type=Path, required=True, help="output Markdown file")
    parser.add_argument("--columns", required=True, help="comma-separated coding columns the overlays supply")
    parser.add_argument("--judge", type=_parse_named, action="append", required=True, metavar="NAME=CSV", help="a judge's base codes (repeatable)")
    parser.add_argument("--overlay", type=_parse_named, action="append", default=[], metavar="NAME=CSV", help="codes that replace --columns (repeatable, in order)")
    args = parser.parse_args(argv)

    columns = tuple(c.strip() for c in args.columns.split(",") if c.strip())
    names = [name for name, _ in args.judge]
    if len(set(names)) != len(names):
        parser.error(f"duplicate judge names: {names}")
    orphans = sorted({name for name, _ in args.overlay} - set(names))
    if orphans:
        parser.error(f"--overlay names with no --judge: {orphans}")

    key = load_key(args.key)
    order = list(key)
    conditions = {rid: row["condition"] for rid, row in key.items()}
    human = {r["response_id"]: c for r in load_csv(args.human) if (c := human_codes_from_sheet_row(r)) is not None}
    if not human:
        raise SystemExit(f"failed to build the table: {args.human} has no human-coded rows")

    judges = []
    for name, base_path in args.judge:
        try:
            codes, problems = load_codes(base_path, tuple(CODING_COLUMNS))
            overlays = []
            for _, path in (o for o in args.overlay if o[0] == name):
                overlay, overlay_problems = load_codes(path, columns)
                codes = overlay_codes(codes, overlay, columns)
                problems += overlay_problems
                overlays.append({"path": str(path), "rows": len(overlay)})
        except ValueError as exc:
            raise SystemExit(f"{name}: {exc}") from exc
        unknown = sorted(set(codes) - set(key))
        if unknown:
            raise SystemExit(f"{name}: response ids not in {args.key}: {unknown[:5]}")
        # A value problem is reported and never corrected or dropped: the table is computed on the codes as written.
        for problem in problems:
            print(f"WARNING: {name}: {problem}")
        judges.append({"label": name, "base": {"path": str(base_path), "rows": len(codes)}, "overlays": overlays, **composite_vs_human(human, codes, conditions, order)})

    res = {"inputs": {"key": str(args.key), "human": str(args.human)}, "columns": list(columns), "judges": judges}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render_composite_markdown(res), encoding="utf-8")
    print(f"wrote {args.out}: {len(judges)} judge(s), {len(human)} human-coded rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
