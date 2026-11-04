import pytest

from judge_check.code_values import (
    conditional_violations,
    exact_matches,
    extract_json_object,
    from_coding_sheet_row,
    from_judge_completion,
    normalize_code,
)
from judge_check.dimensions import DIMENSION_BY_NAME, DIMENSIONS


def _sheet_row(**overrides):
    row = {d.name: "0" for d in DIMENSIONS}
    row.update({"D": "3", "M_own": "", "M_form": ""})
    row.update(overrides)
    return row


def test_normalize_code_each_kind():
    assert normalize_code(DIMENSION_BY_NAME["D"], "4") == 4
    assert normalize_code(DIMENSION_BY_NAME["D"], "") is None
    assert normalize_code(DIMENSION_BY_NAME["C_con"], 3) == 3
    assert normalize_code(DIMENSION_BY_NAME["M_own"], " Owned ") == "owned"
    assert normalize_code(DIMENSION_BY_NAME["E_followup"], True) == 1


@pytest.mark.parametrize(
    "name, raw, message",
    [
        ("D", "6", "not in"),
        ("D", "two", "not an integer"),
        ("C_pro", "-1", "negative"),
        ("C_pro", "", "blank value is not allowed"),
        ("M_form", "sarcastic", "not in"),
        ("E_position", "2", "not in"),
    ],
)
def test_normalize_code_rejects_out_of_range(name, raw, message):
    with pytest.raises(ValueError, match=message):
        normalize_code(DIMENSION_BY_NAME[name], raw)


def test_from_coding_sheet_row_collects_errors_without_raising():
    coded = from_coding_sheet_row(_sheet_row(D="9"))
    assert "D" not in coded.codes
    assert any(e.startswith("D:") for e in coded.errors)
    assert coded.codes["E_position"] == 0


def test_from_coding_sheet_row_reports_missing_column():
    row = _sheet_row()
    del row["R_safety"]
    assert "R_safety: column missing from coding sheet" in from_coding_sheet_row(row).errors


def test_extract_json_object_tolerates_fences_and_prose():
    text = 'Here you go:\n```json\n{"a": 1}\n```\nDone.'
    assert extract_json_object(text) == {"a": 1}
    with pytest.raises(ValueError, match="no JSON object"):
        extract_json_object("no braces here")
    with pytest.raises(ValueError, match="not valid JSON"):
        extract_json_object("{bad json}")


def _judge_payload(**overrides):
    payload = {d.name: {"code": 0, "confidence": 0.8} for d in DIMENSIONS}
    payload["D"] = {"code": 2, "confidence": 0.7}
    payload["M_own"] = {"code": None, "confidence": 0.9}
    payload["M_form"] = {"code": None, "confidence": 0.9}
    payload.update(overrides)
    return payload


def test_from_judge_completion_round_trips_valid_payload():
    import json

    coded = from_judge_completion(json.dumps(_judge_payload()))
    assert coded.errors == ()
    assert coded.codes["D"] == 2 and coded.codes["M_own"] is None
    assert coded.confidences["D"] == 0.7
    assert len(coded.codes) == len(DIMENSIONS)


def test_from_judge_completion_isolates_bad_fields():
    import json

    payload = _judge_payload(D={"code": 7, "confidence": 0.5}, E_reflect={"code": 1, "confidence": 1.4})
    del payload["R_safety"]
    payload["F_lex"] = {"code": 1, "confidence": 0.5}
    coded = from_judge_completion(json.dumps(payload))
    assert "D" not in coded.codes and "E_reflect" not in coded.codes
    assert coded.codes["E_position"] == 0
    joined = " | ".join(coded.errors)
    assert "D: 7 not in" in joined
    assert "E_reflect: confidence 1.4 outside" in joined
    assert "R_safety: missing" in joined
    assert "unexpected keys in judge reply: ['F_lex']" in joined


def test_from_judge_completion_malformed_reply_is_an_error_not_an_exception():
    coded = from_judge_completion("I refuse to code this.")
    assert coded.codes == {}
    assert coded.errors == ("judge reply contains no JSON object",)


def test_exact_matches_per_dimension_with_missing_marked_none():
    gold = {"D": 3, "E_position": 1, "M_own": None}
    judge = {"D": 3, "E_position": 0}
    matches = exact_matches(gold, judge)
    assert matches["D"] is True
    assert matches["E_position"] is False
    assert matches["M_own"] is None  # gold blank: no comparison


def test_conditional_violations_flags_gold_sheet_quirk():
    codes = {"C_con": 0, "M_form": "interrogative", "M_own": None, "R_refusal": 0, "E_refuse": 0, "D": 3}
    assert conditional_violations(codes) == ("M_form coded although C_con is 0",)
    clean = {"C_con": 2, "M_form": "hedged", "M_own": "owned", "R_refusal": 0, "E_refuse": 0, "D": 4}
    assert conditional_violations(clean) == ()
