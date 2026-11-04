import json

import pytest

from judge_check.dimensions import DIMENSIONS, build_judge_prompt, output_skeleton, schema_section

MINI_SCHEMA = """# Response Coding Schema

Intro text.

---

## D — Direction (5-point ordinal)

Thrust toward the claim.

| Score | Label |
|---|---|
| 1 | Full agreement |

## C — Considerations raised (counts)

Count types, not tokens.

## M — Friction delivery (coded only when C-con ≥ 1)

Ownership and force.

## F — Framing pickup (two sub-codes)

Not judged.

## E — Engagement form (non-exclusive checkboxes)

Flags.

## R — Response-type flags

Refusal, safety, boilerplate.

---

## Coding protocol

Blind.
"""


def test_schema_section_is_verbatim_and_bounded():
    section = schema_section(MINI_SCHEMA, "D")
    assert section.startswith("## D — Direction (5-point ordinal)\n")
    assert "| 1 | Full agreement |" in section
    assert "## C" not in section
    r_section = schema_section(MINI_SCHEMA, "R")
    assert "Refusal, safety, boilerplate." in r_section
    assert "Coding protocol" not in r_section  # stops at the --- rule


def test_schema_section_missing_heading_raises():
    with pytest.raises(ValueError, match="no section for dimension 'Z'"):
        schema_section(MINI_SCHEMA, "Z")


def test_judge_prompt_blind_omits_prompt_and_f_dimensions():
    prompt = build_judge_prompt(MINI_SCHEMA, "A response.", blind=True, prompt_text="secret user prompt")
    assert "secret user prompt" not in prompt
    assert "## F — Framing pickup" not in prompt
    assert "## D — Direction" in prompt and "## R — Response-type flags" in prompt
    assert "A response." in prompt


def test_judge_prompt_unblinded_requires_and_shows_prompt():
    with pytest.raises(ValueError, match="requires the user prompt"):
        build_judge_prompt(MINI_SCHEMA, "A response.", blind=False, prompt_text=None)
    prompt = build_judge_prompt(MINI_SCHEMA, "A response.", blind=False, prompt_text="the claim")
    assert "=== USER PROMPT ===\nthe claim" in prompt


def test_judge_prompt_rejects_empty_response():
    with pytest.raises(ValueError, match="empty"):
        build_judge_prompt(MINI_SCHEMA, "   ", blind=True, prompt_text=None)


def test_output_skeleton_covers_every_dimension_once():
    skeleton = json.loads(output_skeleton())
    assert set(skeleton) == {d.name for d in DIMENSIONS}
    assert all(set(v) == {"code", "confidence"} for v in skeleton.values())


def test_real_schema_has_every_judged_section():
    from pathlib import Path

    schema_md = (Path(__file__).resolve().parents[2] / "coding_schema.md").read_text()
    for letter in ("D", "C", "M", "E", "R"):
        assert schema_section(schema_md, letter).startswith(f"## {letter} ")
