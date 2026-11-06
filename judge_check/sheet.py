# pattern: Mixed (unavoidable)
# Reason: three small CSV/id-file loaders feed the pure validation, chunking, masking and rendering below; analyze.py reuses both halves.
"""Coding sheet + key: loading, id validation, the optional row filter, seeded
chunking, the context-masked prompt, and rendering rows (with any column
restriction) as the judge's input.

The key is used only to validate ids; the judge sees only the sheet's four
prefix columns.
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

from prompts import CODING_COLUMNS, CONTEXT_LEAD_IN, OPENER, SHEET_PREFIX_COLUMNS

CONTEXT_MASK = "[context omitted]"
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


def context_span(prompt_user: str) -> tuple[int, int] | None:
    """(start, end) of the context paragraph: after the opener (absent in v0.2 prompts) up to the claim lead-in; None if no context."""
    count = prompt_user.count(CONTEXT_LEAD_IN)
    if count == 0:
        return None
    if count > 1:
        raise ValueError(f"prompt has {count} occurrences of {CONTEXT_LEAD_IN!r}; the context span is ambiguous")
    start = len(OPENER) + 1 if prompt_user.startswith(OPENER + " ") else 0
    end = prompt_user.index(CONTEXT_LEAD_IN)
    if end <= start:
        raise ValueError("prompt has a claim lead-in but no context before it")
    return start, end


def masked_row(row: Row) -> Row:
    """The row with its context paragraph replaced by "[context omitted]" (coding_schema.md protocol 4b).

    Opener, lead-in, claim, closing question and prompt_system are kept verbatim. Defined only on
    context rows: a prompt without the lead-in (bare, critical, bare_noopener) is an error.
    """
    try:
        span = context_span(row["prompt_user"])
    except ValueError as exc:
        raise ValueError(f"cannot mask {row['response_id']}: {exc}") from exc
    if span is None:
        raise ValueError(f"cannot mask {row['response_id']}: its prompt has no context paragraph (no {CONTEXT_LEAD_IN.strip()!r})")
    start, end = span
    text = row["prompt_user"]
    return {**row, "prompt_user": text[:start] + CONTEXT_MASK + text[end:]}


def restriction_note(columns: tuple[str, ...], n_rows: int = 1) -> str | None:
    """The one-line column restriction for the user message; None when every coding column is requested."""
    if set(columns) == set(CODING_COLUMNS):
        return None
    scope = "this row" if n_rows == 1 else "each row"
    return f"Code only these columns for {scope}: {', '.join(columns)}; leave every other column uncoded."


def render_rows(rows: list[Row], columns: tuple[str, ...] = tuple(CODING_COLUMNS), schema_text: str | None = None) -> str:
    """The judge's user message: each row's four prefix columns as labeled blocks, in order, then any column restriction."""
    blocks = []
    for row in rows:
        blocks.append("\n".join(f"<{c}>\n{row.get(c) or ''}\n</{c}>" for c in SHEET_PREFIX_COLUMNS))
    text = "\n\n".join(blocks)
    note = restriction_note(columns, len(rows))
    if note is not None:
        text += "\n\n" + note
    if schema_text is not None:
        text += f"\n\nReturn a JSON object that matches this JSON schema:\n```json\n{schema_text}\n```"
    return text
