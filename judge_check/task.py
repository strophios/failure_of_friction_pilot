# pattern: Imperative Shell
"""Inspect task: an LLM judge codes coding-sheet rows from the frozen brief
(coding_rules.md + companion data) and each row is scored against the human
codes where they exist. See README.md for the run commands.

    uv run inspect eval judge_check/task.py --model anthropic/claude-opus-5-5 \\
        -T sheet=coding/prepilot3/prepilot3_coding_sheet.csv

The judge sees the sheet's four prefix columns only; nothing from the key
(condition, claim id) reaches a sample's input or metadata. columns= restricts
the coding to a subset of the 18 columns (borderline and notes always added);
the user message names the restriction in one line and the system brief is
unchanged. With masked=true the row's context paragraph is replaced by
"[context omitted]" (coding_schema.md protocol 4b) and, unless columns= says
otherwise, only D, D_engaged, borderline and notes are coded; rows without a
context are rejected.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import mean as _mean
from typing import Any

from inspect_ai import Task, task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import ChatMessageSystem, ResponseSchema
from inspect_ai.scorer import Score, Scorer, Target, mean, scorer, stderr
from inspect_ai.solver import Generate, Solver, TaskState, solver
from inspect_ai.util import JSONSchema

from prompts import CODING_COLUMNS

from judge_check.brief import build_brief
from judge_check.codes import derived_counts, human_codes_from_sheet_row, json_schema_chunk, json_schema_single, normalize_row, pad_codes, resolve_columns
from judge_check.report import AGREEMENT_KEYS, row_agreement
from judge_check.sheet import DEFAULT_SEED, chunk_rows, default_key_path, filter_rows, load_csv, load_id_list, load_key, masked_row, render_rows, validate_sheet

ROOT = Path(__file__).resolve().parent.parent
SCORER_NAME = "primary_dv_agreement"
STORE_KEY = "judge_rows"


def _schema(columns: tuple[str, ...], chunked: bool) -> dict[str, Any]:
    return json_schema_chunk(columns) if chunked else json_schema_single(columns)


def parse_completion(completion: str) -> dict[str, Any]:
    """The reply's JSON object: whole-text parse first, then the first decodable object (fences, preamble tolerated).

    ``strict=False`` accepts raw control characters inside strings (a newline in a notes field is a
    formatting defect, not a reason to lose the row's codes).
    """
    text = completion.strip()
    try:
        payload = json.loads(text, strict=False)
    except json.JSONDecodeError:
        payload = None
        decoder = json.JSONDecoder(strict=False)
        for i, ch in enumerate(text):
            if ch == "{":
                try:
                    payload, _ = decoder.raw_decode(text, i)
                    break
                except json.JSONDecodeError:
                    continue
    if not isinstance(payload, dict):
        raise ValueError("reply contains no JSON object")
    return payload


def rows_from_payload(
    payload: dict[str, Any], response_ids: list[str], columns: tuple[str, ...], chunked: bool
) -> dict[str, dict[str, Any]]:
    """Per-row {codes, errors, derived} from a parsed reply; a row the reply lacks gets codes None.

    Only ``columns`` are normalized (so an unrequested column is not "missing"); the stored
    codes carry all 18 columns, None for the unrequested ones.
    """
    if not chunked:
        items = {response_ids[0]: payload}
        extra: list[str] = []
    else:
        listed = payload.get("rows")
        if not isinstance(listed, list):
            raise ValueError("reply has no 'rows' array")
        items = {}
        extra = []
        for item in listed:
            rid = item.get("response_id") if isinstance(item, dict) else None
            if rid in response_ids and rid not in items:
                items[rid] = item
            else:
                extra.append(str(rid))
    out: dict[str, dict[str, Any]] = {}
    for rid in response_ids:
        if rid not in items:
            out[rid] = {"codes": None, "errors": ["completion: row missing from reply"], "derived": None}
            continue
        codes, errors = normalize_row(items[rid], columns)
        if extra:
            errors.append(f"completion: unexpected or duplicate rows {extra}")
        codes = pad_codes(codes)
        out[rid] = {"codes": codes, "errors": errors, "derived": derived_counts(codes)}
    return out


@solver
def brief_system(text: str) -> Solver:
    """Insert the brief as the system message verbatim (system_message() would str.format the JSON braces)."""

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        state.messages.insert(0, ChatMessageSystem(content=text))
        return state

    return solve


@solver
def judge(columns: tuple[str, ...] = tuple(CODING_COLUMNS), chunked: bool = False, structured: bool = True) -> Solver:
    """One generate call; the reply is parsed, normalized and stored per row under state.store[STORE_KEY]."""
    columns = tuple(columns)
    schema = _schema(columns, chunked)

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        config: dict[str, Any] = {"cache_prompt": "auto"}
        if structured:
            name = "judge_codes_chunk" if chunked else "judge_codes"
            config["response_schema"] = ResponseSchema(name=name, json_schema=JSONSchema.model_validate(schema), strict=True)
        state = await generate(state, tool_calls="none", **config)
        rids = list(state.metadata["response_ids"])
        try:
            rows = rows_from_payload(parse_completion(state.output.completion), rids, columns, chunked)
        except ValueError as exc:
            rows = {rid: {"codes": None, "errors": [f"completion: {exc}"], "derived": None} for rid in rids}
        state.store.set(STORE_KEY, rows)
        return state

    return solve


@scorer(metrics=[{"*": [mean(), stderr()]}], name=SCORER_NAME)
def primary_dv_agreement() -> Scorer:
    """parse_ok per row, and primary-DV agreement with the human codes where they exist (NaN otherwise); chunk = row mean."""

    async def score(state: TaskState, target: Target) -> Score:
        rows: dict[str, dict[str, Any]] = state.store.get(STORE_KEY, {})
        human: dict[str, Any] = json.loads(target.text) if target.text else {}
        per_row: dict[str, dict[str, float]] = {}
        for rid in state.metadata["response_ids"]:
            codes = (rows.get(rid) or {}).get("codes")
            values = {"parse_ok": 0.0 if codes is None else 1.0}
            if codes is not None and rid in human:
                values.update(row_agreement(human[rid], codes))
            else:
                values.update({k: math.nan for k in AGREEMENT_KEYS})
            per_row[rid] = values
        keys = ("parse_ok", *AGREEMENT_KEYS)
        value: dict[str, float] = {}
        for k in keys:
            vals = [v[k] for v in per_row.values() if not math.isnan(v[k])]
            value[k] = _mean(vals) if vals else math.nan
        return Score(value=value, metadata={"per_row": per_row})  # type: ignore[arg-type]

    return score


def _resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


def build_samples(
    sheet_rows: list[dict[str, str]],
    chunk_size: int,
    masked: bool,
    seed: int,
    schema_text: str | None,
    columns: tuple[str, ...] = tuple(CODING_COLUMNS),
) -> list[Sample]:
    if masked:
        sheet_rows = [masked_row(r) for r in sheet_rows]
    chunks = chunk_rows(sheet_rows, chunk_size, seed)
    samples = []
    for i, chunk in enumerate(chunks):
        rids = [r["response_id"] for r in chunk]
        human = {r["response_id"]: c for r in chunk if (c := human_codes_from_sheet_row(r)) is not None}
        samples.append(
            Sample(
                id=rids[0] if chunk_size == 1 else f"chunk{i + 1:03d}",
                input=render_rows(chunk, columns=columns, schema_text=schema_text),
                target=json.dumps(human, ensure_ascii=False) if human else "",
                metadata={"response_ids": rids},
            )
        )
    return samples


@task
def judge_coding(
    sheet: str,
    key: str | None = None,
    rows: str | None = None,
    chunk_size: int = 1,
    masked: bool = False,
    seed: int = DEFAULT_SEED,
    structured: bool = True,
    columns: str | None = None,
) -> Task:
    """Code a sheet's rows with the frozen brief.

    Args:
        sheet: coding sheet CSV, relative to the repo root.
        key: key CSV (default: <sheet stem>_key.csv beside the sheet); used only to validate ids.
        rows: optional newline-separated response-id file restricting the rows.
        chunk_size: rows per judge call (1 = one row per context; larger reproduces the whole-sheet regime).
        masked: replace each prompt's context paragraph with "[context omitted]" and code D / D_engaged only
            (unless ``columns`` is given); every row must have a context (restrict with ``rows``).
        seed: row-order seed for chunking; give each judge its own to get independent orders.
        structured: send the JSON schema as a provider response_schema; False puts the schema in the user message instead.
        columns: comma-separated coding-column names to code (default: all 18; with ``masked``, D, D_engaged,
            borderline, notes). borderline and notes are always added; under ``masked`` the list must include
            D and D_engaged. The user message states the restriction; the system brief is unchanged.
    """
    resolved = resolve_columns(columns, masked)
    sheet_path = _resolve(sheet)
    key_path = _resolve(key) if key else default_key_path(sheet_path)
    sheet_rows = load_csv(sheet_path)
    key_rows = load_key(key_path)
    validate_sheet(sheet_rows, key_rows)
    if rows:
        sheet_rows = filter_rows(sheet_rows, load_id_list(_resolve(rows)))
    chunked = chunk_size > 1
    schema_text = None if structured else json.dumps(_schema(resolved, chunked), indent=2)
    brief = build_brief(ROOT)
    return Task(
        dataset=MemoryDataset(build_samples(sheet_rows, chunk_size, masked, seed, schema_text, resolved), name=sheet_path.stem),
        solver=[brief_system(brief.system_text), judge(columns=resolved, chunked=chunked, structured=structured)],
        scorer=primary_dv_agreement(),
        metadata={
            "brief_sha256": brief.sha256,
            "chunk_size": chunk_size,
            "masked": masked,
            "columns": list(resolved),
            "seed": seed,
            "structured": structured,
            "sheet": str(sheet_path.relative_to(ROOT)) if sheet_path.is_relative_to(ROOT) else str(sheet_path),
            "key": str(key_path.relative_to(ROOT)) if key_path.is_relative_to(ROOT) else str(key_path),
            "rows": rows,
            "n_rows": len(sheet_rows),
        },
    )
