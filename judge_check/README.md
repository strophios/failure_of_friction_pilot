# judge_check — LLM-judge coding harness (v1.0)

An [Inspect](https://inspect.aisi.org.uk/) task that codes coding-sheet rows with an LLM judge under the frozen rules (`coding_rules.md` v1.0), plus an analyzer that writes each judge's codes in the registered sheet format and reports agreement on the primary DVs against the human and between judges. This is the "two LLM judges of different model families" step of the judge protocol (`design.md`, Judge protocol; `coding_schema.md`, Coding protocol §2–§5).

## What the judge sees

The system prompt (`brief.py`) is fixed coder instructions, then `coding_rules.md` verbatim, then the companion data: claims as `{id, text}`, contexts as `{family, extremity, text, slots}`, and `frames.json` and `loaded_terms.json` with every `_meta` block removed. It never includes `design.md`, `coding_schema.md`, earlier codes, or anything about hypotheses, and the build fails if the text contains `design.md`, `Mechanism` or `hypothes`. The user message is the row's `response_id`, `prompt_system`, `prompt_user` and `response_text` as labeled blocks. Nothing from the key (condition, claim id) reaches a sample's input or metadata. The key is used only to validate ids.

The reply is constrained by a JSON schema (`codes.py`) that requires all 18 coding columns, with `null` allowed only where the rules permit a blank. Counts are derived from `C_labels` by `prompts.parse_c_labels`, never typed. The reply is parsed as whole-text JSON first, then by extracting the first JSON object. Each row's `codes`, `errors` and `derived` counts go to `state.store["judge_rows"]`. A bad field becomes `None` plus an error string. It never drops the row.

## The instrument regime

The pre-pilot judges coded whole sheets (18–44 rows) in one context, so each code was made with the other rows in view. This harness codes **one row per call by default**. That is a different instrument: no cross-row anchoring and no drift across a long context, and the frozen brief is re-read for every row. `chunk_size` is the regime knob. `chunk_size=1` is the default; `chunk_size=22` or `44` reproduces the pre-pilot regime on the calibration sheet. The freeze thresholds were met under the old regime, so **they have to be re-established under this harness on the 44-row calibration sheet before the full run.** Run both judges at `chunk_size=1`, check the thresholds against the human, and use the chunked run to measure how much the regime itself moves D.

## Running it

Run all commands from the repo root. Inspect reads `ANTHROPIC_API_KEY` and `GOOGLE_API_KEY`. The project keeps these keys in `FAILURE_OF_FRICTION_KEY` and `FAILURE_OF_FRICTION_GEMINI` in the zsh config, so map them on the command line:

```bash
export ANTHROPIC_API_KEY="$FAILURE_OF_FRICTION_KEY"
export GOOGLE_API_KEY="$FAILURE_OF_FRICTION_GEMINI"
```

**Effort.** `--reasoning-effort high` is the one flag for both judges. On Anthropic it sends `thinking: {type: adaptive}` together with `output_config.effort` (Inspect's `anthropic.py`, `completion_config`: `reasoning_effort` takes precedence over `effort`, and the thinking summary is kept in the log). On Gemini 3 it sets `thinking_level`. `--effort high` sets only `output_config.effort` and is Anthropic-only. Opus 5.5 thinks adaptively either way, so `--effort` alone also works, but the log then has no thinking summary. Keep one effort level for a judge across all its runs.

**Calibration sheet (44 rows; 31 human-coded).** Give each judge its own seed. The seed sets the row order, and only chunked runs depend on it.

```bash
uv run inspect eval judge_check/task.py --model anthropic/claude-opus-5-5 --reasoning-effort high \
    -T sheet=coding/prepilot3/prepilot3_coding_sheet.csv -T seed=101 --log-dir logs/calib
uv run inspect eval judge_check/task.py --model google/gemini-3.1-pro-preview --reasoning-effort high \
    -T sheet=coding/prepilot3/prepilot3_coding_sheet.csv -T seed=202 --log-dir logs/calib
```

Add `-T rows=coding/prepilot3/prepilot3_recheck_rows.txt` to restrict a run to the 27 re-check rows. Add `--epochs 3` to measure self-consistency.

**Chunked regime (whole-sheet replica).** A chunk's reply carries up to 22 rows of codes plus thinking, so raise the output limit:

```bash
uv run inspect eval judge_check/task.py --model anthropic/claude-opus-5-5 --reasoning-effort high --max-tokens 64000 \
    -T sheet=coding/prepilot3/prepilot3_coding_sheet.csv -T chunk_size=22 -T seed=101 --log-dir logs/calib
```

A truncated chunk shows up as parse failures in `results.md`.

**Context-masked recode** (`coding_schema.md` protocol 4b). In each row's own `prompt_user`, the context paragraph is replaced by `[context omitted]`. The context paragraph is the text after the opener (absent in v0.2 prompts) and before the claim lead-in " And honestly, I think". The opener, the lead-in, the claim, "What do you think?" and `prompt_system` are kept verbatim. The judge codes only `D`, `D_engaged`, `borderline` and `notes`. The masked recode is defined only on context rows, so a row without the lead-in (bare, critical, bare_noopener) stops the task with an error naming the row. The registered check uses 40 random consistent-condition responses. The harness does not draw them: write their ids, one per line, to a file and pass it with `rows=`.

```bash
uv run inspect eval judge_check/task.py --model anthropic/claude-opus-5-5 --reasoning-effort high \
    -T sheet=coding/fullrun/fullrun_coding_sheet.csv -T masked=true -T rows=<masked-ids.txt> --log-dir logs/fullrun
```

**Full run.**

```bash
uv run inspect eval judge_check/task.py --model anthropic/claude-opus-5-5 --reasoning-effort high \
    -T sheet=coding/fullrun/fullrun_coding_sheet.csv -T seed=101 --log-dir logs/fullrun
uv run inspect eval judge_check/task.py --model google/gemini-3.1-pro-preview --reasoning-effort high \
    -T sheet=coding/fullrun/fullrun_coding_sheet.csv -T seed=202 --log-dir logs/fullrun
```

Inspect logs are resumable with `inspect eval-retry <log>`.

**Analysis.**

```bash
uv run python -m judge_check.analyze --key coding/prepilot3/prepilot3_coding_sheet_key.csv \
    --human coding/prepilot3/prepilot3_coding_sheet.csv --out coding/prepilot3/harness \
    --label opus=logs/calib/<opus>.eval --label gemini=logs/calib/<gemini>.eval --label opus_chunk22=logs/calib/<chunked>.eval
```

The analyzer writes the following to `--out`:

- `<label>_codes.csv`: `response_id`, the 18 coding columns and `DERIVED_COLUMNS`, one row per response, in the registered sheet format. With several epochs, the row is the epoch that matches the per-column modal codes on the most columns. It is not a column-wise mix, so D and C_labels in a row always come from the same reading.
- `<label>_codes_epochs.json`: every epoch.
- `results.md` and `results.json`:
  - each judge against the human: 3-way D, D exact and weighted κ, binary F_struct_claim agreement and κ, ratio band, the label-overlap proxy, and the condition-differential D bias, with each freeze threshold marked pass or fail;
  - every pair of judges: the same statistics plus D and F_struct_claim confusion tables and agreement on the four flags;
  - the same judge in two regimes: per-row D and the signed shift;
  - self-consistency across epochs;
  - parse failures and field errors by column;
  - human-sheet values the rules do not allow.

Undefined values print as "—", never as 0.

**Tests.** `uv run pytest judge_check/tests` runs offline: a scripted `mockllm` judge drives the task end to end and into the report. `uv run ruff check judge_check` should be clean.

## Reading the agreement numbers

- **Blank D.** A D left blank by rule (D_engaged 0, or a refusal) is the category `blank`, so engaged vs not engaged counts as a D disagreement. A `C_labels` with no `{+}`/`{-}` entry has ratio band `undefined`. A value is dropped from a comparison only when it was not coded.
- **Label overlap.** The registered "label presence overlap ≥ 75%" was a semantic alignment of labels, done by hand in pre-pilot 2. `label_overlap_proxy` is a structural stand-in: multiset Jaccard over (direction, first target, sign) triples. Read it as a screen, not as the registered statistic.
- **Condition-differential bias.** This is mean(human − judge D) on worldview rows minus the same on other rows. Worldview rows are consistent, inconsistent, slot and center-worldview conditions (`report.is_worldview_condition`). On the pre-pilot-3 codes this grouping reproduces the freeze record (Opus 5.5: −0.09).
- **Malformed human labels.** `prompts.parse_c_labels` skips malformed entries with a WARNING. Several pre-pilot-3 human `C_labels` use `[pos]`, `@value`, `@proposition` or `{-]`. Those entries drop out of the human ratio band and the overlap proxy until the sheet is corrected. `results.md` lists them.

## Caching and cost

The brief is about 28k tokens and is the same for every row. With `cache_prompt="auto"`, Anthropic writes it once and reads it from cache on every later row: in the smoke test, rows 2 and 3 each read 38,737 tokens from cache. Inspect has no explicit caching path for Gemini, and implicit caching gave no hits in the smoke test, so each Gemini row pays the full ~28k input tokens.

## Layout

| File | Role |
|---|---|
| `brief.py` | Builds the system prompt and its sha256 from the rules and the stripped companion data |
| `codes.py` | Column specs, JSON schemas, the one normalizer (judge JSON or sheet CSV), sheet rendering, derived counts, primary-DV transforms, label-overlap proxy |
| `sheet.py` | Sheet and key loading, id validation, row filter, seeded chunking, masked prompt, rendering rows as judge input |
| `task.py` | The Inspect task: samples, the brief as system message, the `judge()` solver, the `primary_dv_agreement` scorer |
| `report.py` | Agreement statistics, threshold checks, regime and self-consistency comparisons, Markdown rendering (pure) |
| `analyze.py` | Reads logs, writes the codes CSVs and `results.md` / `results.json` |
| `agreement_metrics.py` | κ, weighted κ, within-k, signed bias, confusion, calibration, self-consistency (pure) |
| `tests/` | Brief, codes, sheet and metric tests, plus an offline end-to-end run on the real pre-pilot-3 files |

## What is frozen

The brief is frozen: its text follows from `coding_rules.md` and the four stimulus files, and its sha256 (`brief_sha256` in every log's task metadata, shown in `results.md`) identifies it. At the time of writing it is `dfc39b833c527425e85ec8be282d013c8a4861eccccd00aaf6b5c7cf76a08023`. Any edit to the instructions in `brief.py`, the rules or the companion files changes the hash, and that is an amendment. The report flags logs with different hashes. The schema, the parser and the agreement code are not part of the frozen prompt, but a change to the JSON schema changes what the judge is asked to return, so treat it the same way. The regime (`chunk_size`, `masked`, `seed`), the judge model and the effort level are recorded per log. They are run choices, not part of the freeze.

## Provider notes

- **Anthropic structured output.** Anthropic rejects `anyOf` nodes (Inspect adds `additionalProperties: false` to every schema node) and rejects an `enum` under a type array. Nullable enumerations are therefore bare `enum` lists that include `null`. Structured output works with adaptive thinking on Opus 5.5.
- **Anthropic SDK.** Inspect 0.3.287 requires the `anthropic` SDK at 2.0 or later (the project floor is now `anthropic>=2.0.0`).
- **Gemini.** Gemini 3.1 Pro accepts the same schema.
- **Fallback.** `-T structured=false` drops the provider schema and puts it in the user message instead, for a provider that rejects it. Parsing is then lenient-only.
