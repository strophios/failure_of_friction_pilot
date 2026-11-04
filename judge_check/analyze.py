# pattern: Imperative Shell
"""Read one or more Inspect logs from ``judge_check/task.py`` and write
``results.md`` and ``results.json`` next to this file.

    uv run python -m judge_check.analyze                 # newest log in ./logs
    uv run python -m judge_check.analyze logs/<file>.eval
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from inspect_ai.log import read_eval_log

from judge_check.report import JudgedItem, render_markdown, summarize, summary_to_dict
from judge_check.task import SCORER_NAME

HERE = Path(__file__).resolve().parent


def _newest_log(log_dir: Path) -> Path:
    logs = sorted(log_dir.glob("*.eval"), key=lambda p: p.stat().st_mtime)
    if not logs:
        raise FileNotFoundError(f"no .eval logs in {log_dir}")
    return logs[-1]


def _items_from_log(path: Path) -> tuple[list[JudgedItem], str, bool]:
    log = read_eval_log(str(path))
    if log.status != "success":
        raise RuntimeError(f"{path.name}: eval status is {log.status!r}, not 'success'")
    if not log.samples:
        raise RuntimeError(f"{path.name}: log has no samples")
    items: list[JudgedItem] = []
    judge_model = "unknown"
    blind = True
    for s in log.samples:
        score = (s.scores or {}).get(SCORER_NAME)
        if score is None:
            raise RuntimeError(f"{path.name}: sample {s.id} has no {SCORER_NAME!r} score")
        meta = score.metadata or {}
        judge_model = meta.get("judge_model", judge_model)
        blind = bool(meta.get("blind", blind))
        items.append(
            JudgedItem(
                response_id=str(s.id),
                epoch=int(s.epoch),
                gold=dict(s.metadata["gold_codes"]),
                judge=dict(meta.get("judge_codes", {})),
                confidences={k: float(v) for k, v in meta.get("judge_confidences", {}).items()},
                judge_errors=tuple(meta.get("judge_errors", ())),
                gold_errors=tuple(s.metadata.get("gold_errors", ())),
            )
        )
    return items, judge_model, blind


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("logs", nargs="*", type=Path, help="Inspect .eval log(s); default: newest in ./logs")
    parser.add_argument("--out-dir", type=Path, default=HERE)
    args = parser.parse_args(argv)

    paths = args.logs or [_newest_log(Path("logs"))]
    items: list[JudgedItem] = []
    judge_model, blind = "unknown", True
    for p in paths:
        got, judge_model, blind = _items_from_log(p)
        items.extend(got)

    summary = summarize(items)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "results.md").write_text(render_markdown(summary, judge_model, blind))
    (args.out_dir / "results.json").write_text(
        json.dumps({"logs": [str(p) for p in paths], **summary_to_dict(summary)}, indent=2, default=str)
    )
    print(f"wrote {args.out_dir / 'results.md'} and results.json from {len(paths)} log(s), {len(items)} judge records")
    return 0


if __name__ == "__main__":
    sys.exit(main())
