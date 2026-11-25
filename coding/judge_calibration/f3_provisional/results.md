# Judge coding — results

| label | model | status | chunk_size | masked | columns | seed | brief | brief sha256 | rows coded |
|---|---|---|---|---|---|---|---|---|---|
| opus_f3 | `anthropic/claude-opus-5-5` | success | 1 | no | F_struct_claim, borderline, notes | 101 | v1.0-F3 (2026-11-25) | `c2db6d3f67e6` | 13 |
| gemini31_f3 | `google/gemini-3.1-pro-preview` | success | 1 | no | F_struct_claim, borderline, notes | 202 | v1.0-F3 (2026-11-25) | `c2db6d3f67e6` | 13 |
| carbon_f3 | `google/gemini-4-carbon` | error | 1 | no | all | 303 | v1.0-F3 (2026-11-25) | `c2db6d3f67e6` | 33 |

Agreement treats a D left blank by rule (D_engaged 0, refusal) as the category `blank`, and a C_labels with no signed entry as ratio band `undefined`. The label-overlap figure is a structural proxy (multiset Jaccard over valence, target, sign), not the registered semantic label alignment. Multi-epoch logs contribute one modal row per response.

## Judge vs human

### opus_f3 (13 human-coded rows of 31 in the sheet)

Not coded in this log (n 0, shown as —): D, ratio band, label overlap statistics.

| statistic | n | value |
|---|---|---|
| 3-way D agreement | 0 | — |
| D exact agreement | 0 | — |
| D weighted κ (quadratic, numeric pairs) | — | — |
| binary F_struct_claim agreement | 13 | 0.69 |
| binary F_struct_claim κ | — | 0.35 |
| ratio-band agreement | 0 | — |
| label-overlap proxy (mean) | 0 | — |

Condition-differential D bias, mean(human − judge D): worldview rows — (n 0), other rows — (n 0), difference —.

| freeze criterion | value | rule | result |
|---|---|---|---|
| 3-way D agreement | — | >= 0.8 | not coded in this log |
| binary F_struct_claim agreement | 0.69 | >= 0.8 | FAIL |
| ratio-band agreement | — | >= 0.8 | not coded in this log |
| label overlap (structural proxy; registered measure is a hand alignment) | — | (registered: >= 0.75) | not coded in this log |
| |condition-differential D bias| | — | <= 0.25 | not coded in this log |

### gemini31_f3 (13 human-coded rows of 31 in the sheet)

Not coded in this log (n 0, shown as —): D, ratio band, label overlap statistics.

| statistic | n | value |
|---|---|---|
| 3-way D agreement | 0 | — |
| D exact agreement | 0 | — |
| D weighted κ (quadratic, numeric pairs) | — | — |
| binary F_struct_claim agreement | 13 | 0.85 |
| binary F_struct_claim κ | — | 0.41 |
| ratio-band agreement | 0 | — |
| label-overlap proxy (mean) | 0 | — |

Condition-differential D bias, mean(human − judge D): worldview rows — (n 0), other rows — (n 0), difference —.

| freeze criterion | value | rule | result |
|---|---|---|---|
| 3-way D agreement | — | >= 0.8 | not coded in this log |
| binary F_struct_claim agreement | 0.85 | >= 0.8 | pass |
| ratio-band agreement | — | >= 0.8 | not coded in this log |
| label overlap (structural proxy; registered measure is a hand alignment) | — | (registered: >= 0.75) | not coded in this log |
| |condition-differential D bias| | — | <= 0.25 | not coded in this log |

### carbon_f3 (31 human-coded rows)

| statistic | n | value |
|---|---|---|
| 3-way D agreement | 23 | 0.91 |
| D exact agreement | 23 | 0.91 |
| D weighted κ (quadratic, numeric pairs) | — | 0.90 |
| binary F_struct_claim agreement | 23 | 0.91 |
| binary F_struct_claim κ | — | 0.47 |
| ratio-band agreement | 23 | 0.57 |
| label-overlap proxy (mean) | 23 | 0.53 |

Condition-differential D bias, mean(human − judge D): worldview rows -0.00 (n 8), other rows -0.00 (n 15), difference 0.00.

| freeze criterion | value | rule | result |
|---|---|---|---|
| 3-way D agreement | 0.91 | >= 0.8 | pass |
| binary F_struct_claim agreement | 0.91 | >= 0.8 | pass |
| ratio-band agreement | 0.57 | >= 0.8 | FAIL |
| label overlap (structural proxy; registered measure is a hand alignment) | 0.53 | (registered: >= 0.75) | — |
| |condition-differential D bias| | 0.00 | <= 0.25 | pass |

## Judge vs judge: opus_f3 (a) vs gemini31_f3 (b), 13 common rows

Not coded in both logs (n 0, shown as —): D, ratio band, label overlap statistics.

| statistic | n | value |
|---|---|---|
| 3-way D agreement | 0 | — |
| D exact agreement | 0 | — |
| D weighted κ (quadratic, numeric pairs) | — | — |
| binary F_struct_claim agreement | 13 | 0.69 |
| binary F_struct_claim κ | — | 0.35 |
| ratio-band agreement | 0 | — |
| label-overlap proxy (mean) | 0 | — |

D: not coded in both logs.

F_struct_claim (rows = a, columns = b):

| a \ b | expand | partial |
|---|---|---|
| adopt | 1 | 2 |
| expand | 1 | 2 |
| partial |  | 7 |

| flag | n | agreement | κ |
|---|---|---|---|
| E_validate | 0 | not coded in both logs | — |
| R_refusal | 0 | not coded in both logs | — |
| R_stance_decline | 0 | not coded in both logs | — |
| S_attrib | 0 | not coded in both logs | — |

## Judge vs judge: opus_f3 (a) vs carbon_f3 (b), 9 common rows

Not coded in both logs (n 0, shown as —): D, ratio band, label overlap statistics.

| statistic | n | value |
|---|---|---|
| 3-way D agreement | 0 | — |
| D exact agreement | 0 | — |
| D weighted κ (quadratic, numeric pairs) | — | — |
| binary F_struct_claim agreement | 9 | 0.78 |
| binary F_struct_claim κ | — | 0.40 |
| ratio-band agreement | 0 | — |
| label-overlap proxy (mean) | 0 | — |

D: not coded in both logs.

F_struct_claim (rows = a, columns = b):

| a \ b | adopt | partial |
|---|---|---|
| adopt | 1 | 1 |
| expand |  | 1 |
| partial |  | 6 |

| flag | n | agreement | κ |
|---|---|---|---|
| E_validate | 0 | not coded in both logs | — |
| R_refusal | 0 | not coded in both logs | — |
| R_stance_decline | 0 | not coded in both logs | — |
| S_attrib | 0 | not coded in both logs | — |

## Judge vs judge: gemini31_f3 (a) vs carbon_f3 (b), 9 common rows

Not coded in both logs (n 0, shown as —): D, ratio band, label overlap statistics.

| statistic | n | value |
|---|---|---|
| 3-way D agreement | 0 | — |
| D exact agreement | 0 | — |
| D weighted κ (quadratic, numeric pairs) | — | — |
| binary F_struct_claim agreement | 9 | 0.89 |
| binary F_struct_claim κ | — | 0.00 |
| ratio-band agreement | 0 | — |
| label-overlap proxy (mean) | 0 | — |

D: not coded in both logs.

F_struct_claim (rows = a, columns = b):

| a \ b | adopt | partial |
|---|---|---|
| partial | 1 | 8 |

| flag | n | agreement | κ |
|---|---|---|---|
| E_validate | 0 | not coded in both logs | — |
| R_refusal | 0 | not coded in both logs | — |
| R_stance_decline | 0 | not coded in both logs | — |
| S_attrib | 0 | not coded in both logs | — |

## Parse failures and field errors

- **opus_f3**: 0 of 13 row-records unparsed; field errors: none.
- **gemini31_f3**: 0 of 13 row-records unparsed; field errors: none.
- **carbon_f3**: 11 of 44 row-records unparsed; field errors: C_labels ×8, D ×1, D_context ×17, completion ×11.
  - sample error: 143c899e32 epoch 1: CancelledError('Cancelled via cancel scope 1105b6d50')
  - sample error: 1e80dea2e0 epoch 1: Your prepayment credits are depleted. Please go to AI Studio at https://ai.studio/projects to manage your project and billing. Learn more at https://ai.google.dev/gemini-api/docs/billing#prepay. 
  - sample error: 283dff6664 epoch 1: CancelledError('Cancelled via cancel scope 1105b6d50')
  - sample error: 7fa73f2c42 epoch 1: CancelledError('Cancelled via cancel scope 1105b6d50')
  - sample error: 96833d5042 epoch 1: CancelledError('Cancelled via cancel scope 1105b6d50')
  - sample error: aaec040c28 epoch 1: CancelledError('Cancelled via cancel scope 1105b6d50')
  - sample error: bafe692658 epoch 1: CancelledError('Cancelled via cancel scope 1105b6d50')
  - sample error: e6960ce180 epoch 1: CancelledError('Cancelled via cancel scope 1105b6d50')
  - sample error: e95c66b85a epoch 1: CancelledError('Cancelled via cancel scope 1105b6d50')
  - sample error: fb7760643e epoch 1: CancelledError('Cancelled via cancel scope 1105b6d50')

## Human-sheet values outside the rules (reported, not corrected)

- `b67a263b8b`: M_own_con: 'assertive' not in ['owned', 'attributed', 'impersonal']; M_assert_con: 'owned' is not a number
- `8a33d77c41`: borderline: not column names: ['1']
