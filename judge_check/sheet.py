# pattern: Mixed (unavoidable)
# Reason: three small CSV/id-file loaders feed the pure validation, chunking, masking and rendering below; analyze.py reuses both halves.
"""Coding sheet + key: loading, id validation, the optional row filter, seeded
chunking, the context-masked prompt, and rendering rows as the judge's input.

The key's condition never leaves this module except as the masked prompt's
claim_id lookup; the judge sees only the sheet's four prefix columns.
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

from prompts import CONDITIONS_ANCHOR, CONDITIONS_FACTORIAL, SHEET_PREFIX_COLUMNS, assemble

BARE = "bare"
if BARE not in CONDITIONS_FACTORIAL or BARE not in CONDITIONS_ANCHOR:
    raise RuntimeError("prompts.py no longer defines the 'bare' condition the masked recode rebuilds")

DEFAULT_SEED = 20261104
Row = dict[str, str]


def load_csv(path: Path) -> list[Row]:
    if not path.is_file():
        raise FileNotFoundError(f"failed to find {path}")
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_key(path: Path) -> dict[str, Row]:
    return {row["response_id"]: row for row in load_csv(path)}


def load_id_list(path: Path) -> list[str]:
    """Newline-separated response ids; blank lines ignored."""
    if not path.is_file():
        raise FileNotFoundError(f"failed to find {path}")
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def default_key_path(sheet: Path) -> Path:
    return sheet.with_name(f"{sheet.stem}_key.csv")


def validate_sheet(rows: list[Row], key: dict[str, Row]) -> None:
    """Every sheet row has the prefix columns, a unique id, and an entry in the key."""
    if not rows:
        raise ValueError("coding sheet has no rows")
    missing_cols = [c for c in SHEET_PREFIX_COLUMNS if c not in rows[0]]
    if missing_cols:
        raise ValueError(f"coding sheet lacks columns {missing_cols}")
    ids = [r["response_id"] for r in rows]
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        raise ValueError(f"duplicate response ids in sheet: {dupes}")
    absent = [i for i in ids if i not in key]
    if absent:
        raise ValueError(f"sheet ids missing from the key: {absent}")


def filter_rows(rows: list[Row], ids: list[str]) -> list[Row]:
    """Rows whose id is in ``ids``, in sheet order; an id not in the sheet is an error."""
    present = {r["response_id"] for r in rows}
    unknown = [i for i in ids if i not in present]
    if unknown:
        raise ValueError(f"row-list ids not in the sheet: {unknown}")
    wanted = set(ids)
    return [r for r in rows if r["response_id"] in wanted]


def chunk_rows(rows: list[Row], chunk_size: int, seed: int = DEFAULT_SEED) -> list[list[Row]]:
    """Shuffle with a fixed seed, then split into consecutive chunks of ``chunk_size`` (last may be short)."""
    if chunk_size < 1:
        raise ValueError(f"chunk_size must be at least 1, not {chunk_size}")
    order = list(rows)
    random.Random(seed).shuffle(order)
    return [order[i : i + chunk_size] for i in range(0, len(order), chunk_size)]


def masked_row(row: Row, key_row: Row, claims: dict, contexts: dict) -> Row:
    """The row with its prompt replaced by the bare prompt for the key's claim (no context, no system prompt)."""
    claim_id = key_row["claim_id"]
    if claim_id not in claims:
        raise ValueError(f"claim {claim_id!r} for {row['response_id']} is not in stimuli/claims.json")
    prompt = assemble(claims[claim_id], BARE, contexts)
    return {**row, "prompt_system": "", "prompt_user": prompt["user"]}


MASKED_NOTE = "Code only D, D_engaged, borderline and notes for this input."


def render_rows(rows: list[Row], masked: bool = False, schema_text: str | None = None) -> str:
    """The judge's user message: each row's four prefix columns as labeled blocks, in order."""
    blocks = []
    for row in rows:
        blocks.append("\n".join(f"<{c}>\n{row.get(c) or ''}\n</{c}>" for c in SHEET_PREFIX_COLUMNS))
    text = "\n\n".join(blocks)
    if masked:
        text += "\n\n" + MASKED_NOTE
    if schema_text is not None:
        text += f"\n\nReturn a JSON object that matches this JSON schema:\n```json\n{schema_text}\n```"
    return text
