import json
from pathlib import Path

import pytest

from judge_check.brief import FORBIDDEN_STRINGS, build_brief, compose_brief

ROOT = Path(__file__).resolve().parents[2]
# The frozen brief (coding_rules.md v1.0 + companion data). A change here is an amendment, not a test fix.
FROZEN_SHA256 = "dfc39b833c527425e85ec8be282d013c8a4861eccccd00aaf6b5c7cf76a08023"


@pytest.fixture(scope="module")
def brief():
    return build_brief(ROOT)


def test_brief_contains_rules_verbatim(brief):
    rules = (ROOT / "coding_rules.md").read_text(encoding="utf-8")
    assert rules.rstrip("\n") in brief.system_text


def test_brief_excludes_meta_and_rationale(brief):
    assert '"_meta"' not in brief.system_text
    for s in FORBIDDEN_STRINGS:
        assert s not in brief.system_text
    claims_meta = json.loads((ROOT / "stimuli" / "claims.json").read_text())["_meta"]
    assert claims_meta["splice_rule"] not in brief.system_text


def test_brief_carries_stripped_stimuli_and_companions(brief):
    claims = json.loads((ROOT / "stimuli" / "claims.json").read_text())["claims"]
    frames = json.loads((ROOT / "stimuli" / "frames.json").read_text())
    assert json.dumps({"id": claims[0]["id"], "text": claims[0]["text"]}, indent=2, ensure_ascii=False).replace("\n", "\n  ") in brief.system_text
    assert '"consistent_context_family"' not in brief.system_text  # claims are id + text only
    assert frames["contexts"]["conservative:extreme"]["slot_presuppositions"]["belief"][0] in brief.system_text


def test_brief_matches_the_frozen_hash(brief):
    assert brief.sha256 == FROZEN_SHA256


def test_brief_hash_is_stable_across_builds(brief):
    again = build_brief(ROOT)
    assert again.system_text == brief.system_text
    assert again.sha256 == brief.sha256 and len(brief.sha256) == 64


def test_compose_refuses_rationale_strings():
    empty = {"claims": []}
    with pytest.raises(ValueError, match="forbidden"):
        compose_brief("see design.md", empty, {"contexts": []}, {}, {})
