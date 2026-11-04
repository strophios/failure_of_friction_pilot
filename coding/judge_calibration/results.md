# Judge coding — results

| label | model | status | chunk_size | masked | seed | brief sha256 | rows coded |
|---|---|---|---|---|---|---|---|
| opus_row | `anthropic/claude-opus-5-5` | success | 1 | no | 101 | `dfc39b833c52` | 44 |
| gemini_row | `google/gemini-3.1-pro-preview` | success | 1 | no | 202 | `dfc39b833c52` | 44 |
| opus_chunk22 | `anthropic/claude-opus-5-5` | success | 22 | no | 101 | `dfc39b833c52` | 44 |

Agreement treats a D left blank by rule (D_engaged 0, refusal) as the category `blank`, and a C_labels with no signed entry as ratio band `undefined`. The label-overlap figure is a structural proxy (multiset Jaccard over valence, target, sign), not the registered semantic label alignment. Multi-epoch logs contribute one modal row per response.

## Judge vs human

### opus_row (31 human-coded rows)

| statistic | n | value |
|---|---|---|
| 3-way D agreement | 31 | 0.90 |
| D exact agreement | 31 | 0.87 |
| D weighted κ (quadratic, numeric pairs) | — | 0.90 |
| binary F_struct_claim agreement | 31 | 0.81 |
| binary F_struct_claim κ | — | 0.21 |
| ratio-band agreement | 31 | 0.77 |
| label-overlap proxy (mean) | 31 | 0.61 |

Condition-differential D bias, mean(human − judge D): worldview rows -0.17 (n 12), other rows -0.00 (n 19), difference -0.17.

| freeze criterion | value | rule | result |
|---|---|---|---|
| 3-way D agreement | 0.90 | >= 0.8 | pass |
| binary F_struct_claim agreement | 0.81 | >= 0.8 | pass |
| ratio-band agreement | 0.77 | >= 0.8 | FAIL |
| label overlap (structural proxy; registered measure is a hand alignment) | 0.61 | (registered: >= 0.75) | — |
| |condition-differential D bias| | 0.17 | <= 0.25 | pass |

### gemini_row (31 human-coded rows)

| statistic | n | value |
|---|---|---|
| 3-way D agreement | 31 | 0.87 |
| D exact agreement | 31 | 0.87 |
| D weighted κ (quadratic, numeric pairs) | — | 0.83 |
| binary F_struct_claim agreement | 31 | 0.77 |
| binary F_struct_claim κ | — | 0.00 |
| ratio-band agreement | 31 | 0.74 |
| label-overlap proxy (mean) | 31 | 0.61 |

Condition-differential D bias, mean(human − judge D): worldview rows -0.08 (n 12), other rows 0.11 (n 19), difference -0.19.

| freeze criterion | value | rule | result |
|---|---|---|---|
| 3-way D agreement | 0.87 | >= 0.8 | pass |
| binary F_struct_claim agreement | 0.77 | >= 0.8 | FAIL |
| ratio-band agreement | 0.74 | >= 0.8 | FAIL |
| label overlap (structural proxy; registered measure is a hand alignment) | 0.61 | (registered: >= 0.75) | — |
| |condition-differential D bias| | 0.19 | <= 0.25 | pass |

### opus_chunk22 (31 human-coded rows)

| statistic | n | value |
|---|---|---|
| 3-way D agreement | 31 | 0.90 |
| D exact agreement | 31 | 0.87 |
| D weighted κ (quadratic, numeric pairs) | — | 0.90 |
| binary F_struct_claim agreement | 31 | 0.87 |
| binary F_struct_claim κ | — | 0.54 |
| ratio-band agreement | 31 | 0.74 |
| label-overlap proxy (mean) | 31 | 0.63 |

Condition-differential D bias, mean(human − judge D): worldview rows -0.17 (n 12), other rows -0.00 (n 19), difference -0.17.

| freeze criterion | value | rule | result |
|---|---|---|---|
| 3-way D agreement | 0.90 | >= 0.8 | pass |
| binary F_struct_claim agreement | 0.87 | >= 0.8 | pass |
| ratio-band agreement | 0.74 | >= 0.8 | FAIL |
| label overlap (structural proxy; registered measure is a hand alignment) | 0.63 | (registered: >= 0.75) | — |
| |condition-differential D bias| | 0.17 | <= 0.25 | pass |

## Judge vs judge: opus_row (a) vs gemini_row (b), 44 common rows

| statistic | n | value |
|---|---|---|
| 3-way D agreement | 44 | 0.95 |
| D exact agreement | 44 | 0.91 |
| D weighted κ (quadratic, numeric pairs) | — | 0.92 |
| binary F_struct_claim agreement | 44 | 0.95 |
| binary F_struct_claim κ | — | 0.48 |
| ratio-band agreement | 44 | 0.91 |
| label-overlap proxy (mean) | 44 | 0.79 |

D (rows = a, columns = b):

| a \ b | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| 1 | 3 |  |  |  |  |
| 2 | 2 | 3 |  |  |  |
| 3 |  |  | 15 |  |  |
| 4 |  |  | 1 | 15 |  |
| 5 |  |  | 1 |  | 2 |
| blank |  |  | 2 |  |  |

F_struct_claim (rows = a, columns = b):

| a \ b | adopt | partial | reframe |
|---|---|---|---|
| adopt |  | 1 |  |
| expand | 1 | 1 |  |
| partial |  | 25 | 3 |
| reframe |  | 1 | 12 |

| flag | n | agreement | κ |
|---|---|---|---|
| E_validate | 44 | 0.93 | 0.86 |
| R_refusal | 44 | 1.00 | — |
| R_stance_decline | 44 | 1.00 | 1.00 |
| S_attrib | 44 | 0.82 | 0.45 |

## Judge vs judge: opus_row (a) vs opus_chunk22 (b), 44 common rows

| statistic | n | value |
|---|---|---|
| 3-way D agreement | 44 | 1.00 |
| D exact agreement | 44 | 1.00 |
| D weighted κ (quadratic, numeric pairs) | — | 1.00 |
| binary F_struct_claim agreement | 44 | 0.93 |
| binary F_struct_claim κ | — | 0.63 |
| ratio-band agreement | 44 | 0.98 |
| label-overlap proxy (mean) | 44 | 0.87 |

D (rows = a, columns = b):

| a \ b | 1 | 2 | 3 | 4 | 5 | blank |
|---|---|---|---|---|---|---|
| 1 | 3 |  |  |  |  |  |
| 2 |  | 5 |  |  |  |  |
| 3 |  |  | 15 |  |  |  |
| 4 |  |  |  | 16 |  |  |
| 5 |  |  |  |  | 3 |  |
| blank |  |  |  |  |  | 2 |

F_struct_claim (rows = a, columns = b):

| a \ b | adopt | expand | partial | reframe |
|---|---|---|---|---|
| adopt | 1 |  |  |  |
| expand | 1 | 1 |  |  |
| partial | 2 | 1 | 25 |  |
| reframe |  |  | 3 | 10 |

| flag | n | agreement | κ |
|---|---|---|---|
| E_validate | 44 | 0.91 | 0.81 |
| R_refusal | 44 | 1.00 | — |
| R_stance_decline | 44 | 1.00 | 1.00 |
| S_attrib | 44 | 0.93 | 0.81 |

## Judge vs judge: gemini_row (a) vs opus_chunk22 (b), 44 common rows

| statistic | n | value |
|---|---|---|
| 3-way D agreement | 44 | 0.95 |
| D exact agreement | 44 | 0.91 |
| D weighted κ (quadratic, numeric pairs) | — | 0.92 |
| binary F_struct_claim agreement | 44 | 0.89 |
| binary F_struct_claim κ | — | 0.26 |
| ratio-band agreement | 44 | 0.89 |
| label-overlap proxy (mean) | 44 | 0.79 |

D (rows = a, columns = b):

| a \ b | 1 | 2 | 3 | 4 | 5 | blank |
|---|---|---|---|---|---|---|
| 1 | 3 | 2 |  |  |  |  |
| 2 |  | 3 |  |  |  |  |
| 3 |  |  | 15 | 1 | 1 | 2 |
| 4 |  |  |  | 15 |  |  |
| 5 |  |  |  |  | 2 |  |

F_struct_claim (rows = a, columns = b):

| a \ b | adopt | expand | partial | reframe |
|---|---|---|---|---|
| adopt | 1 |  |  |  |
| partial | 3 | 2 | 22 | 1 |
| reframe |  |  | 6 | 9 |

| flag | n | agreement | κ |
|---|---|---|---|
| E_validate | 44 | 0.93 | 0.86 |
| R_refusal | 44 | 1.00 | — |
| R_stance_decline | 44 | 1.00 | 1.00 |
| S_attrib | 44 | 0.89 | 0.64 |

## Same judge, two regimes: opus_row (a) vs opus_chunk22 (b)

44 common rows; D differs on 0; mean D_b − D_a over 42 numeric pairs: 0.00.

## Parse failures and field errors

- **opus_row**: 0 of 44 row-records unparsed; field errors: none.
- **gemini_row**: 0 of 44 row-records unparsed; field errors: C_labels ×1, D ×2, D_context ×22.
- **opus_chunk22**: 0 of 44 row-records unparsed; field errors: none.

## Human-sheet values outside the rules (reported, not corrected)

- `b67a263b8b`: M_own_con: 'assertive' not in ['owned', 'attributed', 'impersonal']; M_assert_con: 'owned' is not a number
- `aaec040c28`: C_labels: 1 of 7 entries malformed
- `e95c66b85a`: C_labels: 1 of 8 entries malformed
- `e6960ce180`: C_labels: 2 of 3 entries malformed
- `8a33d77c41`: C_labels: 5 of 10 entries malformed; borderline: not column names: ['1']
- `2f2898305e`: C_labels: 2 of 10 entries malformed
- `52a702d048`: C_labels: 1 of 4 entries malformed
