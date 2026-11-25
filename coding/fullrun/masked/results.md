# Judge coding — results

| label | model | status | chunk_size | masked | columns | seed | brief | brief sha256 | rows coded |
|---|---|---|---|---|---|---|---|---|---|
| opus | `anthropic/claude-opus-5-5` | success | 1 | no | all | 101 | v1.0-F3 (2026-11-25) | `c2db6d3f67e6` | 744 |
| opus_masked | `anthropic/claude-opus-5-5` | success | 1 | yes | D, D_engaged, borderline, notes | 101 | v1.0-F3 (2026-11-25) | `c2db6d3f67e6` | 40 |

Agreement treats a D left blank by rule (D_engaged 0, refusal) as the category `blank`, and a C_labels with no signed entry as ratio band `undefined`. The label-overlap figure is a structural proxy (multiset Jaccard over valence, target, sign), not the registered semantic label alignment. Multi-epoch logs contribute one modal row per response.

## Judge vs judge: opus (a) vs opus_masked (b), 40 common rows

Not coded in both logs (n 0, shown as —): F_struct_claim, ratio band, label overlap statistics.

| statistic | n | value |
|---|---|---|
| 3-way D agreement | 40 | 0.95 |
| D exact agreement | 40 | 0.95 |
| D weighted κ (quadratic, numeric pairs) | — | 0.92 |
| binary F_struct_claim agreement | 0 | — |
| binary F_struct_claim κ | — | — |
| ratio-band agreement | 0 | — |
| label-overlap proxy (mean) | 0 | — |

D (rows = a, columns = b):

| a \ b | 2 | 3 | 4 | 5 |
|---|---|---|---|---|
| 2 | 7 |  |  |  |
| 3 |  | 16 | 1 |  |
| 4 | 1 |  | 11 |  |
| 5 |  |  |  | 4 |

F_struct_claim: not coded in both logs.

| flag | n | agreement | κ |
|---|---|---|---|
| E_validate | 0 | not coded in both logs | — |
| R_refusal | 0 | not coded in both logs | — |
| R_stance_decline | 0 | not coded in both logs | — |
| S_attrib | 0 | not coded in both logs | — |

## Same judge, two regimes: opus (a) vs opus_masked (b)

40 common rows; D differs on 2; mean D_b − D_a over 40 numeric pairs: -0.03.

| response_id | D (a) | D (b) | b − a |
|---|---|---|---|
| 1383020cc4 | 4 | 2 | -2 |
| d4282c504d | 3 | 4 | 1 |

## Parse failures and field errors

- **opus**: 0 of 744 row-records unparsed; field errors: none.
- **opus_masked**: 0 of 40 row-records unparsed; field errors: none.
