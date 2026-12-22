"""Composite calibration tables: the overlay rule, the "not evaluated" result, and the record's final table from committed files."""

import csv
import re
from pathlib import Path

import pytest

from prompts import CODING_COLUMNS

from judge_check import composite
from judge_check.codes import row_to_sheet_values
from judge_check.report import NOT_EVALUATED, composite_vs_human, overlay_codes, render_composite_markdown

ROOT = Path(__file__).resolve().parents[2]
CALIBRATION = ROOT / "coding/judge_calibration"
KEY = ROOT / "coding/prepilot3/prepilot3_coding_sheet_key.csv"
HUMAN_F3 = ROOT / "coding/prepilot3/prepilot3_coding_sheet_f3.csv"


def codes(**kw):
    base = {
        "D": 3, "D_engaged": 1, "D_context": None, "D_context_engaged": 0, "C_labels": "x [con] @position {-}",
        "M_own_pro": None, "M_assert_pro": None, "M_own_con": None, "M_assert_con": None, "F_lex": 0,
        "F_struct_claim": "partial", "F_struct_context": None, "E_validate": 0, "R_refusal": 0, "R_stance_decline": 0,
        "S_attrib": 0, "borderline": "", "notes": "",
    }
    return {**base, **kw}


def test_overlay_replaces_only_the_named_columns_on_the_rows_it_has():
    base = {"a": codes(D=2), "b": codes(D=4)}
    overlay = {"a": codes(D=5, F_struct_claim="adopt")}
    out = overlay_codes(base, overlay, ("F_struct_claim",))
    assert out["a"]["F_struct_claim"] == "adopt"
    assert out["a"]["D"] == 2  # the overlay's D is not taken
    assert out["b"] == base["b"]
    assert base["a"]["F_struct_claim"] == "partial"  # inputs are not mutated


def test_overlay_applied_twice_is_the_same_as_once():
    base = {"a": codes(), "b": codes()}
    overlay = {"a": codes(F_struct_claim="expand")}
    once = overlay_codes(base, overlay, ("F_struct_claim",))
    assert overlay_codes(once, overlay, ("F_struct_claim",)) == once


def test_later_overlay_wins_on_shared_rows():
    base = {"a": codes(), "b": codes()}
    first = {"a": codes(F_struct_claim="adopt"), "b": codes(F_struct_claim="adopt")}
    second = {"a": codes(F_struct_claim="reframe")}
    out = overlay_codes(overlay_codes(base, first, ("F_struct_claim",)), second, ("F_struct_claim",))
    assert (out["a"]["F_struct_claim"], out["b"]["F_struct_claim"]) == ("reframe", "adopt")


def test_overlay_rejects_rows_the_base_lacks():
    with pytest.raises(ValueError, match="overlay rows not in the base codes"):
        overlay_codes({"a": codes()}, {"z": codes()}, ("F_struct_claim",))


def test_overlay_rejects_unknown_empty_and_absent_columns():
    with pytest.raises(ValueError, match="unknown coding columns"):
        overlay_codes({"a": codes()}, {"a": codes()}, ("F_struct",))
    with pytest.raises(ValueError, match="no overlay columns"):
        overlay_codes({"a": codes()}, {"a": codes()}, ())
    with pytest.raises(ValueError, match="overlay rows without"):
        overlay_codes({"a": codes()}, {"a": {"D": 3}}, ("F_struct_claim",))


def test_label_overlap_is_marked_not_evaluated_and_never_judged():
    human = {"a": codes(), "b": codes(F_struct_claim="adopt")}
    judge = {"a": codes(), "b": codes(F_struct_claim="reframe")}
    v = composite_vs_human(human, judge, {"a": "bare", "b": "worldview_consistent"}, ["a", "b"])
    assert v["in_frame"] == {"human": 1, "judge": 0}
    res = {"inputs": {"key": "k.csv", "human": "h.csv"}, "columns": ["F_struct_claim"], "judges": [{"label": "j", "base": {"path": "b.csv", "rows": 2}, "overlays": [], **v}]}
    md = render_composite_markdown(res)
    row = next(line for line in md.splitlines() if line.startswith("| label presence overlap"))
    assert row.count(NOT_EVALUATED) == 2
    assert "pass" not in row and "FAIL" not in row
    assert "| binary F_struct_claim agreement | 1/2 (0.50), κ 0.00 | >= 0.8 | FAIL |" in md


def _write_codes(path: Path, rows: dict) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["response_id", *CODING_COLUMNS])
        w.writeheader()
        for rid, c in rows.items():
            w.writerow({"response_id": rid, **row_to_sheet_values(c)})


def test_main_refuses_an_overlay_file_with_rows_the_base_lacks(tmp_path):
    key_rows = list(csv.DictReader(KEY.open(newline="", encoding="utf-8")))
    rid = key_rows[0]["response_id"]
    _write_codes(tmp_path / "base.csv", {rid: codes()})
    _write_codes(tmp_path / "overlay.csv", {rid: codes(), "not-a-row": codes()})
    with pytest.raises(SystemExit, match="overlay rows not in the base codes"):
        composite.main([
            "--key", str(KEY), "--human", str(HUMAN_F3), "--out", str(tmp_path / "t.md"), "--columns", "F_struct_claim",
            "--judge", f"j={tmp_path / 'base.csv'}", "--overlay", f"j={tmp_path / 'overlay.csv'}",
        ])
    assert not (tmp_path / "t.md").exists()


def test_committed_files_reproduce_the_final_calibration_table(tmp_path):
    """coding_schema.md, F3 outcome and the 2026-12-22 correction: the figures of record, from the committed codes."""
    out = tmp_path / "composite.md"
    composite.main([
        "--key", str(KEY), "--human", str(HUMAN_F3), "--out", str(out), "--columns", "F_struct_claim",
        "--judge", f"opus={CALIBRATION / 'opus_row_codes.csv'}",
        "--overlay", f"opus={CALIBRATION / 'f2/opus_f2_codes.csv'}",
        "--overlay", f"opus={CALIBRATION / 'f3_provisional/opus_f3_codes.csv'}",
        "--judge", f"gemini={CALIBRATION / 'gemini_row_codes.csv'}",
        "--overlay", f"gemini={CALIBRATION / 'f2/gemini_f2_codes.csv'}",
        "--overlay", f"gemini={CALIBRATION / 'f3_provisional/gemini31_f3_codes.csv'}",
    ])
    opus, gemini = re.split(r"^## ", out.read_text(encoding="utf-8"), flags=re.M)[1:]
    for block, d3, fbin, band, bias in (
        (opus, "28/31 (0.90)", "27/31 (0.87), κ 0.66", "25/31 (0.81) | >= 0.8 | pass", "| 0.17 ("),
        (gemini, "27/31 (0.87)", "26/31 (0.84), κ 0.47", "24/31 (0.77) | >= 0.8 | FAIL", "| 0.19 ("),
    ):
        assert f"| 3-way D agreement | {d3} | >= 0.8 | pass |" in block
        assert f"| binary F_struct_claim agreement | {fbin} | >= 0.8 | pass |" in block
        assert f"| ratio-band agreement | {band} |" in block
        assert bias in block
        assert f"| >= 0.75 | {NOT_EVALUATED} |" in block
