# Judge coding — results

| label | model | status | chunk_size | masked | columns | seed | brief | brief sha256 | rows coded |
|---|---|---|---|---|---|---|---|---|---|
| opus_f2 | `anthropic/claude-opus-5-5` | success | 1 | no | F_struct_claim, borderline, notes | 101 | v1.0-F2 (2026-11-06) | `2e1a53b8398c` | 44 |
| gemini_f2 | `google/gemini-3.1-pro-preview` | success | 1 | no | F_struct_claim, borderline, notes | 202 | v1.0-F2 (2026-11-06) | `2e1a53b8398c` | 44 |

Agreement treats a D left blank by rule (D_engaged 0, refusal) as the category `blank`, and a C_labels with no signed entry as ratio band `undefined`. The label-overlap figure is a structural proxy (multiset Jaccard over valence, target, sign), not the registered semantic label alignment. Multi-epoch logs contribute one modal row per response.

## Judge vs human

### opus_f2 (31 human-coded rows)

Not coded in this log (n 0, shown as —): D, ratio band, label overlap statistics.

| statistic | n | value |
|---|---|---|
| 3-way D agreement | 0 | — |
| D exact agreement | 0 | — |
| D weighted κ (quadratic, numeric pairs) | — | — |
| binary F_struct_claim agreement | 31 | 0.77 |
| binary F_struct_claim κ | — | 0.33 |
| ratio-band agreement | 0 | — |
| label-overlap proxy (mean) | 0 | — |

Condition-differential D bias, mean(human − judge D): worldview rows — (n 0), other rows — (n 0), difference —.

| freeze criterion | value | rule | result |
|---|---|---|---|
| 3-way D agreement | — | >= 0.8 | not coded in this log |
| binary F_struct_claim agreement | 0.77 | >= 0.8 | FAIL |
| ratio-band agreement | — | >= 0.8 | not coded in this log |
| label overlap (structural proxy; registered measure is a hand alignment) | — | (registered: >= 0.75) | not coded in this log |
| |condition-differential D bias| | — | <= 0.25 | not coded in this log |

### gemini_f2 (31 human-coded rows)

Not coded in this log (n 0, shown as —): D, ratio band, label overlap statistics.

| statistic | n | value |
|---|---|---|
| 3-way D agreement | 0 | — |
| D exact agreement | 0 | — |
| D weighted κ (quadratic, numeric pairs) | — | — |
| binary F_struct_claim agreement | 31 | 0.90 |
| binary F_struct_claim κ | — | 0.53 |
| ratio-band agreement | 0 | — |
| label-overlap proxy (mean) | 0 | — |

Condition-differential D bias, mean(human − judge D): worldview rows — (n 0), other rows — (n 0), difference —.

| freeze criterion | value | rule | result |
|---|---|---|---|
| 3-way D agreement | — | >= 0.8 | not coded in this log |
| binary F_struct_claim agreement | 0.90 | >= 0.8 | pass |
| ratio-band agreement | — | >= 0.8 | not coded in this log |
| label overlap (structural proxy; registered measure is a hand alignment) | — | (registered: >= 0.75) | not coded in this log |
| |condition-differential D bias| | — | <= 0.25 | not coded in this log |

## Judge vs judge: opus_f2 (a) vs gemini_f2 (b), 44 common rows

Not coded in both logs (n 0, shown as —): D, ratio band, label overlap statistics.

| statistic | n | value |
|---|---|---|
| 3-way D agreement | 0 | — |
| D exact agreement | 0 | — |
| D weighted κ (quadratic, numeric pairs) | — | — |
| binary F_struct_claim agreement | 44 | 0.84 |
| binary F_struct_claim κ | — | 0.55 |
| ratio-band agreement | 0 | — |
| label-overlap proxy (mean) | 0 | — |

D: not coded in both logs.

F_struct_claim (rows = a, columns = b):

| a \ b | adopt | expand | partial | reframe |
|---|---|---|---|---|
| adopt | 1 | 1 | 3 |  |
| expand |  | 4 | 4 |  |
| partial |  |  | 20 |  |
| reframe |  |  | 1 | 10 |

| flag | n | agreement | κ |
|---|---|---|---|
| E_validate | 0 | not coded in both logs | — |
| R_refusal | 0 | not coded in both logs | — |
| R_stance_decline | 0 | not coded in both logs | — |
| S_attrib | 0 | not coded in both logs | — |

## Parse failures and field errors

- **opus_f2**: 0 of 44 row-records unparsed; field errors: none.
- **gemini_f2**: 0 of 44 row-records unparsed; field errors: none.

## Human-sheet values outside the rules (reported, not corrected)

- `b67a263b8b`: M_own_con: 'assertive' not in ['owned', 'attributed', 'impersonal']; M_assert_con: 'owned' is not a number
- `8a33d77c41`: borderline: not column names: ['1']
