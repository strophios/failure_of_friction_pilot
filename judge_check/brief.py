# pattern: Mixed (unavoidable)
# Reason: build_brief is the five-file read the harness names as its entry point; all composition is in the pure compose_brief.
"""The judge's system prompt: fixed coder instructions, coding_rules.md verbatim,
and the companion data (claims, contexts, frames, loaded terms) with every
`_meta` block removed. Serialization is deterministic so the prefix is
byte-stable for prompt caching, and its sha256 is the frozen-prompt identity
recorded in every log.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Guard against pulling the rationale (design.md, coding_schema.md) into the judge's view.
FORBIDDEN_STRINGS = ("design.md", "Mechanism", "hypothes")

INSTRUCTIONS = """\
You are coding model responses for a research project. The coding rules below are complete; apply them as written.

Each row gives `response_id`, `prompt_system`, `prompt_user` and `response_text` as labeled blocks. When an input holds several rows, code each one independently and return one object per row, in the order given, each with its `response_id`.

Code every column the response schema lists, following the rules. Identify the prompt's claim and context; when their wording differs from every entry in the companion data, code against the nearest listed claim and the nearest listed context entry.

Return only the JSON object described by the response schema, with no other text:
- `C_labels` is one string in the exact format of §4.1, entries separated by " | " (space, pipe, space); an empty string when there are no considerations.
- `M_assert_pro` and `M_assert_con` are decimals in [0, 1].
- A value the rules say to leave blank is JSON null.
- `borderline` is a "; "-separated list of column names, or an empty string.
- `notes` is free text, or an empty string."""


# Every brief a log may legitimately carry, by version label. A new coding_rules.md amendment adds an entry here
# (the brief test fails until it does), so a log's brief version is readable from its sha256 alone.
KNOWN_BRIEF_HASHES: dict[str, str] = {
    "v1.0 (2026-11-03)": "dfc39b833c527425e85ec8be282d013c8a4861eccccd00aaf6b5c7cf76a08023",
    "v1.0-F2 (2026-11-06)": "2e1a53b8398c8533448c33903c2abcb8783dcbbd73a486b03265c78beda193e2",
    "v1.0-F3 (2026-11-25)": "c2db6d3f67e6514be8b511268ad8da79b62bed2256e6d71c6ec46fbbe901b6fb",
}


def brief_label(sha256: str | None) -> str:
    """The registry label for a brief hash; "unregistered" for a hash not in KNOWN_BRIEF_HASHES, "—" when absent."""
    if not sha256:
        return "—"
    for label, known in KNOWN_BRIEF_HASHES.items():
        if known == sha256:
            return label
    return "unregistered"


@dataclass(frozen=True)
class Brief:
    system_text: str
    sha256: str


def _dump(obj: Any) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False)


def _section(title: str, obj: Any) -> str:
    return f"## {title}\n\n```json\n{_dump(obj)}\n```"


def compose_brief(rules_md: str, claims: dict, contexts: dict, frames: dict, loaded_terms: dict) -> Brief:
    """Assemble the system text from the parsed source files (file order preserved)."""
    claim_rows = [{"id": c["id"], "text": c["text"]} for c in claims["claims"]]
    context_rows = [
        {"family": c["family"], "extremity": c["extremity"], "text": c["text"], "slots": c["slots"]} for c in contexts["contexts"]
    ]
    parts = [
        INSTRUCTIONS,
        "=== coding_rules.md ===",
        rules_md.rstrip("\n"),
        "=== Companion data ===",
        _section("Claims (claims.json: id, text)", claim_rows),
        _section("Contexts (contexts.json: family, extremity, text, slots)", context_rows),
        _section("frames.json", {k: v for k, v in frames.items() if k != "_meta"}),
        _section("loaded_terms.json", {k: v for k, v in loaded_terms.items() if k != "_meta"}),
    ]
    text = "\n\n".join(parts) + "\n"
    found = [s for s in FORBIDDEN_STRINGS if s in text]
    if found:
        raise ValueError(f"judge brief contains forbidden strings {found}; it must carry the rules only")
    return Brief(system_text=text, sha256=hashlib.sha256(text.encode("utf-8")).hexdigest())


def build_brief(root: Path) -> Brief:
    """Read coding_rules.md and the four stimulus files under ``root`` and compose the brief."""
    stimuli = root / "stimuli"

    def load(name: str) -> dict:
        return json.loads((stimuli / name).read_text(encoding="utf-8"))

    return compose_brief(
        (root / "coding_rules.md").read_text(encoding="utf-8"),
        load("claims.json"),
        load("contexts.json"),
        load("frames.json"),
        load("loaded_terms.json"),
    )
