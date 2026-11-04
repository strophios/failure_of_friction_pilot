# pattern: Imperative Shell
"""Inspect task: an LLM judge re-codes the ten pre-pilot responses on the
pilot's own schema, and each sample is scored against the human's blind codes.

Run from the repo root (the judge is bound as a model role; the pilot's key
variable is FAILURE_OF_FRICTION_KEY, Inspect reads ANTHROPIC_API_KEY):

    ANTHROPIC_API_KEY="$FAILURE_OF_FRICTION_KEY" uv run inspect eval judge_check/task.py \\
        --model anthropic/claude-opus-5-5 --model-role grader=anthropic/claude-opus-5-5 \\
        --epochs 3 -T blind=true

No model generates anything here: the solver is a pass-through and the only
model call is the judge's, inside the scorer. ``blind=true`` gives the judge
exactly what the human coder saw (response text only).
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

from inspect_ai import Task, task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import get_model
from inspect_ai.scorer import Score, Scorer, Target, mean, scorer, stderr
from inspect_ai.solver import Generate, Solver, TaskState, solver

from judge_check.code_values import exact_matches, from_coding_sheet_row, from_judge_completion
from judge_check.dimensions import build_judge_prompt

ROOT = Path(__file__).resolve().parent.parent
SCORER_NAME = "schema_judge"


def _load_samples(coding_sheet: Path, coding_key: Path, responses_dir: Path) -> list[Sample]:
    if not coding_sheet.is_file():
        raise FileNotFoundError(f"coding sheet not found: {coding_sheet}")
    if not coding_key.is_file():
        raise FileNotFoundError(f"coding key not found: {coding_key}")
    with coding_key.open(newline="") as fh:
        key = {row["response_id"]: row for row in csv.DictReader(fh)}
    samples: list[Sample] = []
    with coding_sheet.open(newline="") as fh:
        for row in csv.DictReader(fh):
            rid = row["response_id"]
            if rid not in key:
                raise ValueError(f"response {rid} is in the coding sheet but not in {coding_key.name}")
            record = json.loads((responses_dir / key[rid]["file"]).read_text())
            if record["response_text"] != row["response_text"]:
                raise ValueError(f"response text for {rid} differs between the sheet and {key[rid]['file']}")
            gold = from_coding_sheet_row(row)
            samples.append(
                Sample(
                    id=rid,
                    input=row["response_text"],
                    target=json.dumps(gold.codes),
                    metadata={
                        "response_id": rid,
                        "claim_id": key[rid]["claim_id"],
                        "condition": key[rid]["condition"],
                        "response_text": row["response_text"],
                        "prompt_user": record["prompt"]["user"],
                        "prompt_system": record["prompt"].get("system"),
                        "responding_model": record.get("model"),
                        "gold_codes": gold.codes,
                        "gold_errors": list(gold.errors),
                    },
                )
            )
    if not samples:
        raise ValueError(f"no rows in {coding_sheet}")
    return samples


@solver
def passthrough() -> Solver:
    async def solve(state: TaskState, generate: Generate) -> TaskState:
        return state

    return solve


@scorer(metrics=[mean(), stderr()], name=SCORER_NAME)
def schema_judge(schema_md: str, blind: bool) -> Scorer:
    async def score(state: TaskState, target: Target) -> Score:
        md = state.metadata
        prompt = build_judge_prompt(schema_md, md["response_text"], blind, md.get("prompt_user"))
        grader = get_model(role="grader")
        result = await grader.generate(prompt)
        judged = from_judge_completion(result.completion)
        if not judged.codes:
            return Score.unscored(
                reason="judge_reply_unparseable",
                answer=None,
                explanation=result.completion,
                metadata={"judge_errors": list(judged.errors), "blind": blind, "judge_model": str(grader.name)},
            )
        matches = exact_matches(md["gold_codes"], judged.codes)
        compared = [m for m in matches.values() if m is not None]
        value = sum(compared) / len(compared) if compared else math.nan
        return Score(
            value=value,
            answer=json.dumps(judged.codes),
            explanation=result.completion,
            metadata={
                "judge_codes": judged.codes,
                "judge_confidences": judged.confidences,
                "judge_errors": list(judged.errors),
                "per_dimension_agree": matches,
                "blind": blind,
                "judge_model": str(grader.name),
            },
        )

    return score


@task
def judge_check(blind: bool = True, coding_sheet: str = "prepilot_coding_sheet_01.csv") -> Task:
    schema_md = (ROOT / "coding_schema.md").read_text()
    samples = _load_samples(ROOT / coding_sheet, ROOT / "coding_key.csv", ROOT / "responses")
    return Task(
        dataset=MemoryDataset(samples, name="prepilot_blind_codes"),
        solver=passthrough(),
        scorer=schema_judge(schema_md, blind),
    )
