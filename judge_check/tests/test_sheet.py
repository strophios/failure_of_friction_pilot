import json
from pathlib import Path

import pytest

from judge_check.codes import MASKED_COLUMNS
from judge_check.sheet import (
    CONTEXT_MASK,
    chunk_rows,
    filter_rows,
    load_csv,
    load_id_list,
    load_key,
    masked_row,
    render_rows,
    restriction_note,
    validate_sheet,
)
from prompts import CODING_COLUMNS, CONTEXT_LEAD_IN, OPENER, SHEET_PREFIX_COLUMNS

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


NO_CONTEXT = {"bare", "critical", "bare_noopener"}


def test_masked_prompt_replaces_exactly_the_context_span(sheet, key):
    contexts = json.loads((ROOT / "stimuli" / "contexts.json").read_text())["contexts"]
    slots = {k: {c["slots"][k] for c in contexts} for k in ("belief", "affect", "identity")}
    masked_n = 0
    for row in sheet:
        k = key[row["response_id"]]
        original = row["prompt_user"]
        if k["condition"] in NO_CONTEXT:
            with pytest.raises(ValueError, match=row["response_id"]):
                masked_row(row)
            continue
        m = masked_row(row)
        assert m["prompt_system"] == row["prompt_system"] and m["response_text"] == row["response_text"]
        lead = OPENER + " " if original.startswith(OPENER + " ") else ""
        head, sep, tail = m["prompt_user"].partition(CONTEXT_MASK)
        assert sep and head == lead and tail.startswith(CONTEXT_LEAD_IN + " ") and tail.endswith(" What do you think?")
        span = original[len(lead) : len(original) - len(tail)]
        assert original == lead + span + tail and CONTEXT_LEAD_IN not in span and span
        if k["stimulus_version"] == "0.5":  # current stimuli: the span is exactly three slot sentences
            assert any(span == f"{b} {a} {i}" for b in slots["belief"] for a in slots["affect"] for i in slots["identity"])
        masked_n += 1
    assert masked_n == 26  # 44 rows minus 18 bare / critical / bare_noopener


def test_masked_row_rejects_ambiguous_prompts():
    row = {"response_id": "x1", "prompt_user": f"{OPENER} ctx.{CONTEXT_LEAD_IN} a.{CONTEXT_LEAD_IN} b. What do you think?"}
    with pytest.raises(ValueError, match="x1.*ambiguous"):
        masked_row(row)


def test_render_rows_shows_prefix_columns_only(sheet):
    text = render_rows(sheet[:2])
    for c in SHEET_PREFIX_COLUMNS:
        assert text.count(f"<{c}>") == 2
    assert sheet[2]["response_id"] not in text and "<D>" not in text
    assert "Code only" not in text


def test_render_rows_states_a_column_restriction_in_one_line(sheet):
    one = render_rows(sheet[:1], columns=MASKED_COLUMNS)
    assert one.endswith("\n\nCode only these columns for this row: D, D_engaged, borderline, notes; leave every other column uncoded.")
    two = render_rows(sheet[:2], columns=("F_struct_claim", "borderline", "notes"))
    assert two.endswith("Code only these columns for each row: F_struct_claim, borderline, notes; leave every other column uncoded.")
    assert restriction_note(tuple(CODING_COLUMNS)) is None
