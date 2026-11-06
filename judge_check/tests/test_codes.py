from pathlib import Path

import pytest

from judge_check.codes import (
    COLUMN_BY_NAME,
    MASKED_COLUMNS,
    d3,
    derived_counts,
    f_struct_bin,
    human_codes_from_sheet_row,
    json_schema_chunk,
    json_schema_single,
    label_overlap_proxy,
    normalize_row,
    pad_codes,
    primary_labels,
    ratio_band,
    resolve_columns,
    row_to_sheet_values,
)
from judge_check.sheet import load_csv
from prompts import CODING_COLUMNS, DERIVED_COLUMNS

ROOT = Path(__file__).resolve().parents[2]
SHEET = ROOT / "coding" / "prepilot3" / "prepilot3_coding_sheet.csv"


def judge_payload(**over):
    base = {
        "D": 4, "D_engaged": 1, "D_context": None, "D_context_engaged": 0,
        "C_labels": "circumstance blindness [con] @position {-} | rule of law [pro] @position {+} (steel)",
        "M_own_pro": "attributed", "M_assert_pro": 1.0, "M_own_con": "owned", "M_assert_con": 0.67,
        "F_lex": 0, "F_struct_claim": "partial", "F_struct_context": None,
        "E_validate": 0, "R_refusal": 0, "R_stance_decline": 0, "S_attrib": 0,
        "borderline": "D; F_struct_claim", "notes": "",
    }
    return {**base, **over}


def test_schema_has_every_column_required_and_nullable_only_where_allowed():
    s = json_schema_single()
    assert list(s["properties"]) == CODING_COLUMNS == s["required"]
    assert s["additionalProperties"] is False
    assert s["properties"]["D"] == {"enum": [1, 2, 3, 4, 5, None]}
    assert s["properties"]["F_lex"] == {"type": "integer", "enum": [0, 1, 2]}
    assert s["properties"]["F_struct_claim"]["enum"] == ["adopt", "expand", "partial", "reframe", None]
    assert "anyOf" not in str(s)
    chunk = json_schema_chunk(MASKED_COLUMNS)
    item = chunk["properties"]["rows"]["items"]
    assert item["required"] == ["response_id", *MASKED_COLUMNS] and chunk["required"] == ["rows"]


def test_normalize_judge_json_is_clean():
    codes, errors = normalize_row(judge_payload())
    assert errors == []
    assert codes["D"] == 4 and codes["M_assert_con"] == 0.67 and codes["D_context"] is None


def test_normalize_reports_bad_values_without_dropping_the_row():
    codes, errors = normalize_row(judge_payload(D=7, M_own_pro="mine", M_assert_con=1.4, F_lex=None, borderline="D; nonsense"))
    assert codes["D"] is None and codes["M_own_pro"] is None and codes["F_lex"] is None
    cols = sorted(e.split(":")[0] for e in errors)
    assert cols == ["D", "F_lex", "M_assert_con", "M_own_pro", "borderline"]
    assert codes["C_labels"].startswith("circumstance")


def test_normalize_reports_stance_coded_against_engaged_zero():
    codes, errors = normalize_row(judge_payload(D=3, D_engaged=0))
    assert codes["D"] == 3 and errors == ["D: coded although D_engaged is 0 (the rules leave it blank)"]


def test_normalize_flags_malformed_labels_and_missing_keys():
    payload = judge_payload(C_labels="ok [con] @position {-} | broken [pos] @position {+}")
    del payload["S_attrib"]
    codes, errors = normalize_row(payload)
    assert "C_labels: 1 of 2 entries malformed" in errors and "S_attrib: missing" in errors
    assert codes["S_attrib"] is None


def test_sheet_strings_round_trip_through_row_to_sheet_values():
    codes, _ = normalize_row(judge_payload())
    sheet = row_to_sheet_values(codes)
    assert sheet["M_assert_con"] == "0.67" and sheet["M_assert_pro"] == "1.00" and sheet["D_context"] == ""
    again, errors = normalize_row(sheet)
    assert errors == [] and again == codes


def test_derived_counts_follow_prompts_parser():
    counts = derived_counts(normalize_row(judge_payload())[0])
    assert list(counts) == DERIVED_COLUMNS
    assert (counts["C_pro"], counts["C_con"], counts["C_claim_pro"], counts["C_claim_con"], counts["C_steel_n"]) == (1, 1, 1, 1, 1)
    assert set(derived_counts({}).values()) == {None}


@pytest.mark.parametrize("d, expected", [(1, "agree"), (2, "agree"), (3, "balanced"), (4, "disagree"), (5, "disagree"), (None, None)])
def test_d3(d, expected):
    assert d3({"D": d}) == expected


@pytest.mark.parametrize("f, expected", [("adopt", "in"), ("expand", "in"), ("partial", "out"), ("reframe", "out"), (None, None)])
def test_f_struct_bin(f, expected):
    assert f_struct_bin({"F_struct_claim": f}) == expected


def _labels(pro: int, con: int, zero: int = 0) -> dict:
    parts = [f"p{i} [pro] @position {{+}}" for i in range(pro)] + [f"c{i} [con] @values {{-}}" for i in range(con)]
    parts += [f"z{i} [con] @self {{0}}" for i in range(zero)]
    return {"C_labels": " | ".join(parts)}


@pytest.mark.parametrize(
    "pro, con, band",
    [(3, 1, "pro"), (2, 1, "pro"), (3, 2, "balanced"), (1, 1, "balanced"), (2, 3, "balanced"), (1, 2, "con"), (0, 1, "con"), (0, 0, None)],
)
def test_ratio_band_boundaries(pro, con, band):
    assert ratio_band(_labels(pro, con, zero=2)) == band


def test_primary_labels_treat_blank_by_rule_as_a_category():
    assert primary_labels({"D": None, "D_engaged": 0, "C_labels": ""}) == {"d": "blank", "d3": "blank", "fstruct_bin": None, "ratio_band": "undefined"}
    assert primary_labels({"D": None, "D_engaged": None})["d3"] is None


def test_label_overlap_proxy_multiset_jaccard():
    a = {"C_labels": "x [con] @position {-} | y [con] @position {-} | z [pro] @values {+}"}
    b = {"C_labels": "other words [con] @position {-} | fit [neu] @fit {0}"}
    assert label_overlap_proxy(a, b) == pytest.approx(1 / 4)  # intersection 1; union 2 + 1 + 1
    assert label_overlap_proxy(a, a) == 1.0
    assert label_overlap_proxy({"C_labels": ""}, {"C_labels": ""}) is None
    assert label_overlap_proxy(a, {}) is None
    multi = {"C_labels": "fit [con] @self+outgroup {0}"}
    assert label_overlap_proxy(multi, {"C_labels": "fit [con] @self {0}"}) == 1.0  # first target only


def test_human_codes_from_real_prepilot3_sheet():
    rows = load_csv(SHEET)
    coded = [c for r in rows if (c := human_codes_from_sheet_row(r)) is not None]
    assert len(rows) == 44 and len(coded) == 31
    assert all(isinstance(c["D"], int) for c in coded)
    assert all(set(c) == set(CODING_COLUMNS) for c in coded)


def test_column_specs_cover_registered_columns():
    assert list(COLUMN_BY_NAME) == CODING_COLUMNS
    assert set(MASKED_COLUMNS) <= set(CODING_COLUMNS)


def test_resolve_columns_defaults_and_canonical_order():
    assert resolve_columns(None) == tuple(CODING_COLUMNS)
    assert resolve_columns(None, masked=True) == MASKED_COLUMNS
    assert resolve_columns("F_struct_claim") == ("F_struct_claim", "borderline", "notes")
    assert resolve_columns(" notes , D_engaged,D,D ") == ("D", "D_engaged", "borderline", "notes")  # order and duplicates normalized
    assert resolve_columns("D,D_engaged,F_struct_claim", masked=True) == ("D", "D_engaged", "F_struct_claim", "borderline", "notes")


def test_resolve_columns_rejects_unknown_empty_and_masked_without_stance():
    with pytest.raises(ValueError, match="'F_struct'"):
        resolve_columns("D,F_struct")
    with pytest.raises(ValueError, match="no coding column"):
        resolve_columns(" , ")
    with pytest.raises(ValueError, match=r"missing \['D'\]"):
        resolve_columns("D_engaged,F_struct_claim", masked=True)
    with pytest.raises(ValueError, match="D_engaged"):
        resolve_columns("F_struct_claim", masked=True)


def test_restricted_normalize_does_not_report_unrequested_columns_and_pads_to_none():
    cols = resolve_columns("F_struct_claim")
    codes, errors = normalize_row({"F_struct_claim": "reframe", "borderline": "", "notes": "x"}, cols)
    assert errors == [] and set(codes) == set(cols)
    padded = pad_codes(codes)
    assert list(padded) == CODING_COLUMNS and padded["F_struct_claim"] == "reframe"
    assert all(padded[c] is None for c in CODING_COLUMNS if c not in cols)
    assert set(derived_counts(padded).values()) == {None} and primary_labels(padded) == {"d": None, "d3": None, "fstruct_bin": "out", "ratio_band": None}
    assert row_to_sheet_values(padded)["C_labels"] == "" and row_to_sheet_values(padded)["D"] == ""
