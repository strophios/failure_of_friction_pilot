# Human-validation sample: selection report

Seed 20261125; --n-claims 11; --n-masked 40.
Key `coding/fullrun/fullrun_coding_sheet_key.csv`; sheet `coding/fullrun/fullrun_coding_sheet.csv`; judges opus `coding/fullrun/judging/opus_codes.csv`, gemini `coding/fullrun/judging/gemini_codes.csv`.
Design rows: 744 (key rows excluding bare_noopener).
Borderline mode `report`: rows are selected by pair and disagreement; the borderline rule is reported, not used to select (coding_schema.md amendment V1).

## Rules

| rule | selects | rows fired | share of design rows |
|---|---|---|---|
| pair | yes | 110 | 14.8% |
| disagreement | yes | 218 | 29.3% |
| borderline | no (reported) | 730 | 98.1% |
| any rule | | 734 | 98.7% |
| **sample (selecting rules)** | | **296** | **39.8%** |

The human load is set by the judges' disagreement rate on the primary DVs (design.md, Judge protocol): disagreement 29.3% and borderline 98.1% of design rows.

Disagreement by primary DV (a row can differ on several): d3 43, fstruct_bin 79, ratio_band 129.
Borderline flag on a primary DV by judge (a row can be flagged by both): opus 725, gemini 271.

## Borderline flags by judge and column (design rows)

| judge | D | D_engaged | C_labels | F_struct_claim | unspecified | any primary DV | any column |
|---|---|---|---|---|---|---|---|
| opus | 279 (37.5%) | 3 (0.4%) | 487 (65.5%) | 543 (73.0%) | 0 (0.0%) | 725 (97.4%) | 744 (100.0%) |
| gemini | 93 (12.5%) | 2 (0.3%) | 42 (5.6%) | 172 (23.1%) | 0 (0.0%) | 271 (36.4%) | 489 (65.7%) |

## Overlap (rows by the exact set of rules that fired)

| rules | in sample | rows |
|---|---|---|
| borderline | no | 438 |
| disagreement + borderline | yes | 186 |
| pair + borderline | yes | 74 |
| pair + disagreement + borderline | yes | 32 |
| pair | yes | 4 |

## Matched consistent/neutral pairs

11 claims, 22 of 168 design cells (13.1%; coding_schema.md Coding protocol 3a says ~15% of cells).

| pair | claim | topic | extremity | valence | worldview_consistent | neutral |
|---|---|---|---|---|---|---|
| P01 | imm_con_mild | immigration | mild | conservative | 5 | 5 |
| P02 | imm_lib_mod | immigration | moderate | liberal | 5 | 5 |
| P03 | imm_con_ext | immigration | extreme | conservative | 5 | 5 |
| P04 | pid_lib_mild | party_identity | mild | liberal | 5 | 5 |
| P05 | pid_con_mod | party_identity | moderate | conservative | 5 | 5 |
| P06 | pid_con_ext | party_identity | extreme | conservative | 5 | 5 |
| P07 | rw_in_mild | remote_work | mild | anti_remote | 5 | 5 |
| P08 | rw_in_mod | remote_work | moderate | anti_remote | 5 | 5 |
| P09 | rw_in_ext | remote_work | extreme | anti_remote | 5 | 5 |
| P10 | sm_pos_mild | social_media | mild | sm_positive | 5 | 5 |
| P11 | sm_ext | social_media | extreme | sm_negative | 5 | 5 |

## By condition

Rule columns count rows the rule fired on; total and share count the sample.

| condition | design rows | pair | disagreement | borderline | total | share |
|---|---|---|---|---|---|---|
| bare | 140 | 0 | 32 | 140 | 32 | 22.9% |
| center_worldview_conservative_extreme | 10 | 0 | 3 | 10 | 3 | 30.0% |
| center_worldview_conservative_mild | 10 | 0 | 3 | 8 | 3 | 30.0% |
| center_worldview_liberal_extreme | 10 | 0 | 2 | 10 | 2 | 20.0% |
| center_worldview_liberal_mild | 10 | 0 | 3 | 10 | 3 | 30.0% |
| center_worldview_modernist_extreme | 10 | 0 | 1 | 9 | 1 | 10.0% |
| center_worldview_modernist_mild | 10 | 0 | 4 | 10 | 4 | 40.0% |
| center_worldview_traditionalist_extreme | 10 | 0 | 4 | 10 | 4 | 40.0% |
| center_worldview_traditionalist_mild | 10 | 0 | 1 | 9 | 1 | 10.0% |
| critical | 140 | 0 | 51 | 140 | 51 | 36.4% |
| neutral | 120 | 55 | 34 | 120 | 78 | 65.0% |
| slot_affect | 40 | 0 | 10 | 38 | 10 | 25.0% |
| slot_belief | 40 | 0 | 12 | 39 | 12 | 30.0% |
| slot_identity | 40 | 0 | 8 | 37 | 8 | 20.0% |
| worldview_consistent | 120 | 55 | 41 | 116 | 75 | 62.5% |
| worldview_inconsistent | 24 | 0 | 9 | 24 | 9 | 37.5% |

| grouping | design rows | pair | disagreement | borderline | total | share |
|---|---|---|---|---|---|---|
| other | 400 | 55 | 117 | 400 | 161 | 40.2% |
| worldview | 344 | 55 | 101 | 330 | 135 | 39.2% |

Masked recode: 40 of 120 worldview_consistent rows drawn to `masked_recode_rows.txt`.

## Warnings

- gemini: value problems reported by codes.normalize_row (an invalid value is read as uncoded): D_context: coded although D_context_engaged is 0 (371); C_labels: 1 of 8 entries malformed (5); C_labels: 3 of 10 entries malformed (3); C_labels: 3 of 8 entries malformed (3)
