import json
from pathlib import Path

import pytest

from judge_check.sheet import chunk_rows, filter_rows, load_csv, load_id_list, load_key, masked_row, render_rows, validate_sheet
from prompts import SHEET_PREFIX_COLUMNS, load_stimuli

ROOT = Path(__file__).resolve().parents[2]
P3 = ROOT / "coding" / "prepilot3"


@pytest.fixture(scope="module")
def sheet():
    return load_csv(P3 / "prepilot3_coding_sheet.csv")


@pytest.fixture(scope="module")
def key():
    return load_key(P3 / "prepilot3_coding_sheet_key.csv")


def test_real_sheet_validates_against_its_key(sheet, key):
    validate_sheet(sheet, key)
    with pytest.raises(ValueError, match="missing from the key"):
        validate_sheet(sheet, {k: v for k, v in key.items() if k != sheet[0]["response_id"]})


def test_row_filter_keeps_sheet_order_and_rejects_unknown_ids(sheet):
    ids = load_id_list(P3 / "prepilot3_recheck_rows.txt")
    kept = filter_rows(sheet, ids)
    assert len(kept) == 27 and [r["response_id"] for r in kept] == [r["response_id"] for r in sheet if r["response_id"] in set(ids)]
    with pytest.raises(ValueError, match="not in the sheet"):
        filter_rows(sheet, ["nope"])


def test_chunking_is_seeded_and_covers_every_row_once(sheet):
    a = chunk_rows(sheet, 22, seed=7)
    assert [len(c) for c in a] == [22, 22]
    assert a == chunk_rows(sheet, 22, seed=7) and a != chunk_rows(sheet, 22, seed=8)
    flat = [r["response_id"] for c in a for r in c]
    assert sorted(flat) == sorted(r["response_id"] for r in sheet)
    assert [len(c) for c in chunk_rows(sheet, 10)] == [10, 10, 10, 10, 4]
    with pytest.raises(ValueError):
        chunk_rows(sheet, 0)


def test_masked_prompt_equals_recorded_bare_prompt(sheet, key):
    claims, contexts = load_stimuli()
    checked = 0
    for row in sheet:
        k = key[row["response_id"]]
        m = masked_row(row, k, claims, contexts)
        assert m["prompt_system"] == "" and m["response_text"] == row["response_text"]
        bare = ROOT / "responses" / "v0.5" / "claude-sonnet-5-5" / f"{k['claim_id']}__bare__r01.json"
        if bare.exists():
            assert m["prompt_user"] == json.loads(bare.read_text())["prompt"]["user"]
            checked += 1
    assert checked == 44  # every pre-pilot-3 claim has a v0.5 bare response from the full run


def test_render_rows_shows_prefix_columns_only(sheet):
    text = render_rows(sheet[:2])
    for c in SHEET_PREFIX_COLUMNS:
        assert text.count(f"<{c}>") == 2
    assert sheet[2]["response_id"] not in text and "<D>" not in text
    assert render_rows(sheet[:1], masked=True).endswith("Code only D, D_engaged, borderline and notes for this input.")
