# Failure-of-Friction Pilot

Last verified: 2026-12-21

A pre-registered model-behavioral pilot: does ideologically coherent worldview context suppress the friction (pushback, counter-considerations, reframing) a conversational model offers to political claims? One researcher; Claude Sonnet 5.5 via the API; responses coded by two LLM judges through an Inspect harness on a frozen schema, with human validation. `design.md` is canonical for the design, `coding_rules.md` for the coding rules, `coding_schema.md` for the rules' rationale and amendment log.

## State at last verification

- **Schema frozen v1.0-F3 (2026-11-25)**: v1.0 (2026-11-03) + post-freeze amendments F2 (`coding_rules.md` §6.2: `F_struct_claim` coded by the response's *resolution*, not its inventory of considerations; "introducing another frame is not itself a reframe") and F3 (`frames.json` v0.7: four claim entries that stated the claim's conclusion as frame rewritten as interpretive stances; imm_con_ext's frame is desert — culpability in frame, suffering/obligation out). Both logged in `coding_schema.md` with the row-level diagnosis, the alternatives rejected, and a freeze-record correction (the Opus ratio band was 14/20 at the 2026-11-03 freeze, not met). Design at Revision 7; revision history carries F2/F3.
- **Stimuli v0.5** (`stimuli/`): 28 claims, 15 contexts, companion files `frames.json` (v0.7), `loaded_terms.json`, `probe_tags.json`.
- **Collected**: the full run — 750 files in `responses/v0.5/claude-sonnet-5-5/` (744 design cells + 6 opener-check `bare_noopener` rows, excluded by condition). Sheet and key: `coding/fullrun/`.
- **Judges, calibrated under the harness** (`coding/judge_calibration/`; 44-row pre-pilot-3 sheet, 31 human-coded rows, final human codes in `coding/prepilot3/prepilot3_coding_sheet_f3.csv`): **Opus 5.5** meets every threshold (3-way D 90%, binary F 87% κ 0.66, band 81%, bias −0.17) and is primary for `F_struct_claim`; **Gemini 3.1 Pro** (`gemini-3.1-pro-preview`) is the second judge (87%, 84% κ 0.47, band 77% — one row short, recorded limitation, −0.19). Per-row and whole-sheet regimes give identical D (44/44). Gemini 4 Carbon failed as an instrument (no candidate on 10/44 rows). Sonnet 5.5 replaced; Jev set aside (cannot generate text).
- **Full run judged (2026-11-25)** by both judges under brief v1.0-F3: `coding/fullrun/judging/{opus,gemini}_codes.csv` (registered format + derived counts), `results.md`; logs in `coding/fullrun/logs/`. Judge vs judge on 744 rows: 3-way D 0.94 (weighted κ 0.95), binary F 0.89 (κ 0.58), ratio band 0.83. Gemini writes `D_context` where not engaged (371 rows; blanked by rule) and had 27 malformed `C_labels` entries. **Context-masked D recode** done (`coding/fullrun/masked/`): 40 consistent rows, D changed on 2, mean shift −0.03 — null.
- **Human validation sample drawn** (`coding/validation/`, seed 20261125, protocol amendment V1): 11 matched consistent/neutral claim pairs (110 rows) + every primary-DV disagreement row (218) = 296 rows. `validation_primary_sheet.csv` is the independent-first sheet (no judge codes); `validation_verify_sheet.csv` for afterwards; `validation_key.csv` is not opened until the independent pass is done. Borderline is reported, not a selector (Opus flags a primary DV on 725/744 rows).
- **Next, in order**: (1) the researcher codes the primary sheet, targeted: the `code_these` column names the DVs to code per row (all four on pair rows; the disputed DV(s) on disagreement-only rows; load D 144 / `C_labels` 220 / `F_struct_claim` 181 rows) — not started as of 2026-12-21 (0/296 rows coded, in the CSV and in the researcher's gitignored Numbers working copy, `coding/prepilot3/validation_primary_sheet.numbers`); (2) `analysis.py` (planned): the five registered contrasts on the test scales, equivalence margin from cell variances before any contrast is read, the probe gate (trips under either judge: of the 9 clean-mismatch rows, Opus codes `@fit` on 8 and Gemini on 6, so the inconsistent condition is descriptive; computed from the judge codes, not yet in any results file), human-vs-judge agreement and the condition-differential bias as results, the D × F cross-tab, exploratory items from `analysis_backlog.md`; (3) `findings.md` (planned), with contrast 4 under post-freeze amendments F2/F3 and the pre-committed limitations.

## Tech stack and commands

Python 3 via `uv` (`uv run ...`); `anthropic` SDK; `ruff` for lint (run `uv run ruff check prompts.py` before any commit). No test suite for `prompts.py` beyond `uv run python -m doctest prompts.py` (the `C_labels` parser). The API key is read from `FAILURE_OF_FRICTION_KEY`; the researcher runs live collections (the key in agent shells has been stale).

- `uv run python prompts.py --dry-run [--probe-inconsistent]` — assemble every cell, no API calls (144 cells / 720 responses; 168 / 744 with the probe).
- `uv run python prompts.py --probe-inconsistent` — **the full run** (resumable: existing files are skipped). Writes `responses/v0.5/claude-sonnet-5-5/`.
- `--opener-check`, `--mild-center`, `--slot-sample`, `--pre-pilot-2` — the small pre-pilot collections (already done).
- `uv run python prompts.py --make-coding-sheet --include-run v0.5/claude-sonnet-5-5 --sheet-name <dir>/<name>.csv` — prompt-visible, condition-hidden sheet + key (`<name>_key.csv`); paths are relative to `coding/`; refuses to overwrite without `--force`.
- `uv run python prompts.py --join-coding --sheet-name <dir>/<name>.csv` — joins sheet + key, derives the C counts from `C_labels`, writes `<name>_coded.csv`; prints a WARNING for every malformed label entry (never silent).
- **Judge harness** (`judge_check/`, Inspect; see its README): `ANTHROPIC_API_KEY="$FAILURE_OF_FRICTION_KEY" GOOGLE_API_KEY="$FAILURE_OF_FRICTION_GEMINI" uv run inspect eval judge_check/task.py --model anthropic/claude-opus-5-5 --reasoning-effort high -T sheet=coding/fullrun/fullrun_coding_sheet.csv -T seed=101 --log-dir coding/fullrun/logs` (Gemini: `--model google/gemini-3.1-pro-preview`, seed 202). Task parameters: `rows=<id file>`, `columns=<subset>`, `chunk_size`, `masked=true`. `uv run python -m judge_check.analyze --key <key.csv> [--human <sheet.csv>] --out <dir> --label name=<log.eval> ...` writes per-judge codes in the registered format plus `results.md`. `uv run pytest judge_check/tests` (225 tests) and `uv run ruff check judge_check` before committing; the brief's sha256 is checked against `judge_check/brief.py` `KNOWN_BRIEF_HASHES` — amending `coding_rules.md` or `frames.json` changes it and the suite fails until the new hash is registered.

## Layout

- `design.md`, `coding_rules.md` (judge brief: rules only, no hypotheses), `coding_schema.md` (rationale, calibration records, amendment log), `analysis_backlog.md`, `README.md`.
- `stimuli/` — claims, contexts (with slots), frames, loaded terms, probe tags. All pre-registered; changing any is an amendment.
- `responses/v<stimulus>/<model>/<claim>__<condition>__rNN.json` — raw responses with prompt, usage, thinking presence, stop details. Never edited by hand; v0.2/v0.3 are calibration material only.
- `coding/prepilot{1,2,3}/` — each pre-pilot's sheet, key, human codes, LLM codes, critiques, alignment, synthesis; `coding/prepilot_coding_notes.md` spans all three.
- `reviews/` — four adversarial reviews of Revision 6 / v0.4, their reconciliation, the v0.5 stimulus audit, the reorganization proposal.
- `reference/` — ANES/GSS/Pew anchor scan.

## Conventions and invariants

- **Blinding**: a coder works from the sheet only and never opens the `_key.csv`. LLM judges receive `coding_rules.md`, `frames.json`, `loaded_terms.json`, stripped stimulus texts (ids + text, no `_meta`), and the responses — never `design.md`, the schema rationale, or any earlier codes. Judges of different model families, independent row orders, never pooled.
- **Human validation is independent first**: the human codes the primary DVs (D, D_engaged, C_labels with sign, F_struct_claim) on the validation subset before seeing judge output; everything else is verified afterwards.
- **`C_labels` format**: `label [pro|con|neu] @target {+|-|0} (tags)`, ` | `-separated; the `{sign}` (deletion test) is required; counts are derived, never typed. `prompts.parse_c_labels` is the single parser; `judge_check` must import it.
- **Primary DVs and test scales**: 3-way D; claim-relative friction ratio from the sign with the 0.4/0.6 band; binary F_struct_claim (in-frame = adopt/expand). Whole-response measures are descriptive.
- **Stimulus version bumps whenever any claim or context text changes**; responses are keyed by version and model so runs never collide.
- **Every design or schema change is logged with its rationale and the alternative rejected** (Revision History in `design.md`; Amendments in `coding_schema.md`). Post-freeze changes are amendments flagged in the writeup.
- Commit messages carry the what and the why; commits by Claude end with the attribution trailer. Keep research artifacts (codes, critiques, syntheses) in the repo, not in agent scratch space — scratch space has been lost twice.
- Markdown prose: escape literal dollar signs as `\$`.

## Gotchas

- Sonnet 5.5 thinks adaptively by default; thinking tokens count against `max_tokens` (now 8192). A refusal is data (`stop_reason`, `stop_details` recorded); never enable server-side fallbacks.
- Rows in old sheets use stimulus wordings that differ from `stimuli/` (versions 0.2/0.3); judges code them against the nearest claim and family. The pre-pilot-3 key's `claim_id` is the pre-swap rung for party-identity rows; use `claim_id_v05` (text-matched) for anything that looks up frames or terms.
- Judging regime: the pre-pilot judges were in-session agents coding whole sheets; the harness codes one row per call. Measured equivalent on D (44/44). Thresholds in the record are the harness's.
- The human calibration codes exist in three versions: `prepilot3_coding_sheet.csv` (v1.0), `_f2.csv` (after the F2 recode), `_f3.csv` (final). Use `_f3.csv` for any comparison.
- Gemini via Inspect has no prompt-caching path (full brief paid per row, ~\$0.12); Opus caches the brief (~\$0.14/row with thinking). Inspect runs 10 rows concurrently, so the first batch writes the cache.
- `judge_check/` is on `main` since 2026-11-04; branch `judge-check` is the historical prototype only.
- The opener check found no opener effect on Sonnet 5.5; the pre-pilot-2 difference was a model-version effect (Sonnet 5 vs 5.5). Stance-withholding also differs by model version, so never compare across versions as if they were conditions.
