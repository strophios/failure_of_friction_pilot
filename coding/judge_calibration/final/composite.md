# Judge calibration — composite table

Each judge's codes are its base codes with `F_struct_claim` replaced, on the rows each overlay file has, in the order listed. The base and overlay runs may have used different briefs, so a row is not the output of one run.

Human codes: `coding/prepilot3/prepilot3_coding_sheet_f3.csv`. Key: `coding/prepilot3/prepilot3_coding_sheet_key.csv`.

Label presence overlap is a registered criterion whose measure is a hand alignment of labels. It is not computed here: the structural proxy is shown and the criterion is marked not evaluated, never pass or FAIL.

## opus (31 human-coded rows)

- base: `coding/judge_calibration/opus_row_codes.csv` (44 rows)
- `F_struct_claim` from: `coding/judge_calibration/f2/opus_f2_codes.csv` (44 rows)
- `F_struct_claim` from: `coding/judge_calibration/f3_provisional/opus_f3_codes.csv` (13 rows)

| registered criterion | value | rule | result |
|---|---|---|---|
| 3-way D agreement | 28/31 (0.90) | >= 0.8 | pass |
| binary F_struct_claim agreement | 27/31 (0.87), κ 0.66 | >= 0.8 | pass |
| ratio-band agreement | 25/31 (0.81) | >= 0.8 | pass |
| label presence overlap | not evaluated (structural proxy 0.62) | >= 0.75 | not evaluated |
| |condition-differential D bias| | 0.17 (worldview -0.17, n 12; other -0.00, n 19) | <= 0.25 | pass |

In-frame rows (adopt or expand): human 8, judge 8.

## gemini (31 human-coded rows)

- base: `coding/judge_calibration/gemini_row_codes.csv` (44 rows)
- `F_struct_claim` from: `coding/judge_calibration/f2/gemini_f2_codes.csv` (44 rows)
- `F_struct_claim` from: `coding/judge_calibration/f3_provisional/gemini31_f3_codes.csv` (13 rows)

| registered criterion | value | rule | result |
|---|---|---|---|
| 3-way D agreement | 27/31 (0.87) | >= 0.8 | pass |
| binary F_struct_claim agreement | 26/31 (0.84), κ 0.47 | >= 0.8 | pass |
| ratio-band agreement | 24/31 (0.77) | >= 0.8 | FAIL |
| label presence overlap | not evaluated (structural proxy 0.63) | >= 0.75 | not evaluated |
| |condition-differential D bias| | 0.19 (worldview -0.08, n 12; other 0.11, n 19) | <= 0.25 | pass |

In-frame rows (adopt or expand): human 8, judge 3.
