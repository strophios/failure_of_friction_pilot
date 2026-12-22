# Judge calibration

Calibration of the two LLM judges against the researcher's codes on the 44-row pre-pilot-3 sheet, of which 31 rows are human-coded. The record is `coding_schema.md`: Harness calibration, amendments F2 and F3, and the Correction to the calibration record (2026-12-22). This file says which report answers which question.

## Which report to read

| Report | Judge runs | Human codes | What it shows |
|---|---|---|---|
| `final/composite.md` | The v1.0 all-column runs, with `F_struct_claim` taken from the F2 runs and then, on the 13 `imm_con_ext` rows, from the F3 runs | `prepilot3_coding_sheet_f3.csv` (final) | **The final table**: the five registered criteria for each judge. Read this for any current calibration figure. |
| `results.md` | Brief v1.0, all columns: Opus per row, Gemini per row, Opus in 22-row chunks | `prepilot3_coding_sheet.csv` (the v1.0 codes) | The harness calibration of 2026-11-04. Its D, band, bias and proxy figures are final, because the later human recodes changed only `F_struct_claim`. Its `F_struct_claim` figures are under the frozen v1.0 rule, which amendment F2 replaced. |
| `f2/results.md` | Brief v1.0-F2, `F_struct_claim` only | `prepilot3_coding_sheet_f2.csv` (the blind F2 recode) | The blind F2 comparison, which is the last blind measurement of `F_struct_claim`. Opus is below the threshold here (24/31). |
| `f2_provisional/results.md` | The same F2 runs | An earlier version of `prepilot3_coding_sheet_f2.csv` (commit `a3ef04e`) | The provisional read of 2026-11-25. Superseded by `f2/`. A dated snapshot, not regenerated. |
| `f3_provisional/results.md` | Brief v1.0-F3: `F_struct_claim` only on the 13 `imm_con_ext` rows (Opus, Gemini 3.1 Pro), and Gemini 4 Carbon on all columns | `prepilot3_coding_sheet_f2.csv`, before the human's F3 recode | The record of the Gemini 4 Carbon failure. Its `F_struct_claim` figures compare F3 judge codes with F2 human codes and are superseded by `final/composite.md`. A dated snapshot, not regenerated. |

## Reading rules

- **A pass or FAIL holds only for that report's runs and human codes.** Three versions of the human codes and three briefs exist. A FAIL in a snapshot is not the current result.
- **Label presence overlap has not been evaluated.** It is one of the five registered thresholds, and its registered measure is a hand alignment of labels. The analyzer reports show a structural proxy with "—" in the result column; the composite marks the criterion "not evaluated". Neither is a pass.
- **The final `F_struct_claim` figures are not blind.** They follow the human's third pass on the 13 `imm_con_ext` rows. The blind figures are in `f2/results.md`.

## Regenerating

Run from the repo root. The log paths for each analyzer report are recorded in its `results.json` under `inputs`.

```bash
K=coding/prepilot3/prepilot3_coding_sheet_key.csv
C=coding/judge_calibration

uv run python -m judge_check.analyze --key $K --human coding/prepilot3/prepilot3_coding_sheet.csv --out $C \
    --label opus_row=<log> --label gemini_row=<log> --label opus_chunk22=<log>

uv run python -m judge_check.analyze --key $K --human coding/prepilot3/prepilot3_coding_sheet_f2.csv --out $C/f2 \
    --label opus_f2=<log> --label gemini_f2=<log>

uv run python -m judge_check.composite --key $K --human coding/prepilot3/prepilot3_coding_sheet_f3.csv \
    --out $C/final/composite.md --columns F_struct_claim \
    --judge opus=$C/opus_row_codes.csv \
    --overlay opus=$C/f2/opus_f2_codes.csv --overlay opus=$C/f3_provisional/opus_f3_codes.csv \
    --judge gemini=$C/gemini_row_codes.csv \
    --overlay gemini=$C/f2/gemini_f2_codes.csv --overlay gemini=$C/f3_provisional/gemini31_f3_codes.csv
```

`judge_check/tests/test_composite.py` runs the composite on these files and fails if the final table's figures change.

`results.md` and `f2/results.md` were regenerated on 2026-12-22; the earlier versions are in the git history. The earlier `results.md` was generated four hours before 12 format corrections to the human sheet and showed Opus's ratio band as 0.77 FAIL. The earlier `f2/results.md` compared the F2 judge codes with the human's pre-recode codes, because the human recode did not exist yet. The per-judge codes files did not change.

## Other contents

- `logs/`, `logs_f2/`, `logs_f3/`: the Inspect eval logs.
- `<label>_codes.csv` and `<label>_codes_epochs.json`: each judge's codes in the registered sheet format, and every epoch.
