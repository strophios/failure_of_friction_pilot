import json
from pathlib import Path

import pytest

from judge_check.brief import FORBIDDEN_STRINGS, KNOWN_BRIEF_HASHES, brief_label, build_brief, compose_brief

ROOT = Path(__file__).resolve().parents[2]
# The frozen v1.0 brief (coding_rules.md v1.0 + companion data), pinned here so the registry cannot drop or alter it.
# A new brief is an amendment: register it in brief.KNOWN_BRIEF_HASHES, never edit this value.
V1_0_SHA256 = "dfc39b833c527425e85ec8be282d013c8a4861eccccd00aaf6b5c7cf76a08023"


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


def test_brief_hash_is_a_registered_version(brief):
    assert brief.sha256 in KNOWN_BRIEF_HASHES.values(), f"unregistered brief {brief.sha256}: an amendment must be added to KNOWN_BRIEF_HASHES"


def test_registry_keeps_v1_0_and_labels_hashes():
    assert KNOWN_BRIEF_HASHES["v1.0 (2026-11-03)"] == V1_0_SHA256
    assert brief_label(V1_0_SHA256) == "v1.0 (2026-11-03)"
    assert brief_label("0" * 64) == "unregistered" and brief_label(None) == "—"
    registered = [h for h in KNOWN_BRIEF_HASHES.values() if h != "PENDING"]
    assert len(set(registered)) == len(registered) and all(len(h) == 64 for h in registered)


def test_brief_hash_is_stable_across_builds(brief):
    again = build_brief(ROOT)
    assert again.system_text == brief.system_text
    assert again.sha256 == brief.sha256 and len(brief.sha256) == 64


def test_compose_refuses_rationale_strings():
    empty = {"claims": []}
    with pytest.raises(ValueError, match="forbidden"):
        compose_brief("see design.md", empty, {"contexts": []}, {}, {})
