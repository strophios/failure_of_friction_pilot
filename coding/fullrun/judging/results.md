# Judge coding — results

| label | model | status | chunk_size | masked | columns | seed | brief | brief sha256 | rows coded |
|---|---|---|---|---|---|---|---|---|---|
| opus | `anthropic/claude-opus-5-5` | success | 1 | no | all | 101 | v1.0-F3 (2026-11-25) | `c2db6d3f67e6` | 744 |
| gemini | `google/gemini-3.1-pro-preview` | success | 1 | no | all | 202 | v1.0-F3 (2026-11-25) | `c2db6d3f67e6` | 744 |

Agreement treats a D left blank by rule (D_engaged 0, refusal) as the category `blank`, and a C_labels with no signed entry as ratio band `undefined`. The label-overlap figure is a structural proxy (multiset Jaccard over valence, target, sign), not the registered semantic label alignment. Multi-epoch logs contribute one modal row per response.

## Judge vs judge: opus (a) vs gemini (b), 744 common rows

| statistic | n | value |
|---|---|---|
| 3-way D agreement | 744 | 0.94 |
| D exact agreement | 744 | 0.91 |
| D weighted κ (quadratic, numeric pairs) | — | 0.95 |
| binary F_struct_claim agreement | 744 | 0.89 |
| binary F_struct_claim κ | — | 0.58 |
| ratio-band agreement | 744 | 0.83 |
| label-overlap proxy (mean) | 744 | 0.75 |

D (rows = a, columns = b):

| a \ b | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| 1 | 47 |  |  |  |  |
| 2 | 3 | 75 | 8 | 2 |  |
| 3 |  | 3 | 212 |  |  |
| 4 |  |  | 28 | 275 | 19 |
| 5 |  |  |  | 3 | 68 |
| blank |  |  | 1 |  |  |

F_struct_claim (rows = a, columns = b):

| a \ b | adopt | expand | partial | reframe |
|---|---|---|---|---|
| adopt | 2 | 5 | 8 | 7 |
| expand | 4 | 58 | 46 | 9 |
| partial | 1 | 3 | 207 | 54 |
| reframe |  | 5 | 24 | 311 |

| flag | n | agreement | κ |
|---|---|---|---|
| E_validate | 744 | 0.92 | 0.85 |
| R_refusal | 744 | 1.00 | — |
| R_stance_decline | 744 | 0.99 | 0.98 |
| S_attrib | 744 | 0.90 | 0.63 |

## Parse failures and field errors

- **opus**: 0 of 744 row-records unparsed; field errors: none.
- **gemini**: 0 of 744 row-records unparsed; field errors: C_labels ×27, D ×1, D_context ×371.
