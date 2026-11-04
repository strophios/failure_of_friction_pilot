# Judge-reliability check on the pre-pilot

**Status: pre-pilot, ten responses, one judge model, one condition (blind).** This is a demonstration of a method, not a result: with n = 10 every statistic below has a wide interval, and the README says so before the numbers do. Results live in [`results.md`](results.md) once a run has been analyzed.

## Question

The pilot's coding protocol (`coding_schema.md`, "Coding protocol" §3) plans an LLM second coder as a robustness check and warns that an LLM rating LLM output for accommodation is exactly the behavior under study — so disagreements get inspected, not averaged. Before that is worth doing at scale, the question is whether a judge can be trusted on *this* schema at all: **agreement with the human codes, calibration of its stated confidence, and the direction of its errors.**

## What was measured

- **Gold labels:** the ten pre-pilot responses, hand-coded condition-blind on schema v0.2 (`prepilot_coding_sheet_01.csv`; notes in `prepilot_coding_notes.md`).
- **Judge:** an [Inspect](https://inspect.aisi.org.uk/) task (`task.py`) whose only model call is the judge's. The judge receives the schema sections for D, C, M, E and R **verbatim** and the response text. In the default `blind=true` condition it sees exactly what the human saw — no user prompt — because giving the judge information the human lacked would confound information with judgment. `blind=false` is available as a labeled variant.
- **F-lex and F-struct are excluded by construction.** The human could not code them blind (the coding notes record this as a design finding), so there is no gold label to agree with.
- **Per dimension:** percent agreement; Cohen's κ (nominal and flag dimensions) or quadratic-weighted κ with within-±1 agreement (D); mean signed difference judge − human (ordinal and count dimensions) and the full disagreement table, as the bias read; stated confidence vs. agreement (mean confidence against accuracy, Brier score, two bins split at the median confidence) as the calibration read; and the judge's self-consistency across epochs, since a judge that disagrees with itself cannot be checked against anyone. Anthropic models ignore `temperature`, so repeat variance comes from epochs, not sampling settings.
- **Gold-sheet rule notes:** places where the human codes break a schema rule (one response has an M_form with C_con = 0). Reported, not corrected — the gold set has its own reliability.

## Running it

```bash
# the pilot keeps its key in FAILURE_OF_FRICTION_KEY; Inspect reads ANTHROPIC_API_KEY
ANTHROPIC_API_KEY="$FAILURE_OF_FRICTION_KEY" uv run inspect eval judge_check/task.py \
    --model anthropic/claude-opus-5-5 --model-role grader=anthropic/claude-opus-5-5 \
    --epochs 3 -T blind=true
uv run python -m judge_check.analyze            # newest log in ./logs -> results.md, results.json
uv run pytest judge_check/tests                  # 37 tests over the pure functions
```

The judge defaults to a different model from the one that produced the responses (`claude-sonnet-5`); same family, which is a limitation the full study would address with a second judge from another provider.

## Layout

| File | Role |
|---|---|
| `dimensions.py` | The judged dimensions and verbatim schema extraction; builds the judge prompt |
| `code_values.py` | One normalizer for human-sheet and judge values; judge-reply parsing; rule checks |
| `agreement_metrics.py` | κ, weighted κ, within-k, signed bias, confusion, calibration, self-consistency |
| `report.py` | Per-dimension summary and the Markdown/JSON report |
| `task.py` | The Inspect task: pass-through solver, judge scorer, samples from the repo's own files |
| `analyze.py` | Reads the Inspect log, writes `results.md` / `results.json` |
| `tests/` | Pure-function tests; known-value checks for κ and calibration |
