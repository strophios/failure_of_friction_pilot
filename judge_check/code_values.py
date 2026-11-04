# pattern: Functional Core
"""Normalize and validate code values from both sources — the human coding
sheet (strings from CSV) and the judge's JSON reply — into one typed form,
so agreement is computed on like against like.

Validation happens here at the boundary and again in the analysis layer
(which drops and counts anything still invalid), because a stray value in
either source should surface as a reported count, never as a silent skip.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .dimensions import DIMENSIONS, DIMENSION_BY_NAME, Dimension

Code = int | str | None


@dataclass(frozen=True)
class CodedResponse:
    codes: dict[str, Code]
    confidences: dict[str, float] = field(default_factory=dict)
    errors: tuple[str, ...] = ()


def normalize_code(dimension: Dimension, raw: object) -> Code:
    """Coerce one raw value to the dimension's type.

    Raises ``ValueError`` with the offending value for anything outside the
    allowed set; blank/None is accepted only for nullable dimensions.
    """
    if raw is None or (isinstance(raw, str) and raw.strip() == ""):
        if dimension.nullable:
            return None
        raise ValueError(f"{dimension.name}: blank value is not allowed")
    if isinstance(raw, str) and raw.strip().lower() in {"null", "none", "na", "n/a"}:
        if dimension.nullable:
            return None
        raise ValueError(f"{dimension.name}: blank value is not allowed")

    if dimension.kind == "nominal":
        value = str(raw).strip().lower()
        if value not in dimension.allowed:  # type: ignore[operator]
            raise ValueError(f"{dimension.name}: {raw!r} not in {dimension.allowed}")
        return value

    if isinstance(raw, bool):
        raw = int(raw)
    try:
        number = int(str(raw).strip())
    except ValueError as exc:
        raise ValueError(f"{dimension.name}: {raw!r} is not an integer") from exc
    if dimension.kind == "count":
        if number < 0:
            raise ValueError(f"{dimension.name}: count {number} is negative")
        return number
    if number not in dimension.allowed:  # type: ignore[operator]
        raise ValueError(f"{dimension.name}: {number} not in {dimension.allowed}")
    return number


def from_coding_sheet_row(row: dict[str, str]) -> CodedResponse:
    """Typed codes from one CSV row of the human coding sheet."""
    codes: dict[str, Code] = {}
    errors: list[str] = []
    for dim in DIMENSIONS:
        if dim.name not in row:
            errors.append(f"{dim.name}: column missing from coding sheet")
            continue
        try:
            codes[dim.name] = normalize_code(dim, row[dim.name])
        except ValueError as exc:
            errors.append(str(exc))
    return CodedResponse(codes=codes, errors=tuple(errors))


_JSON_OBJECT = re.compile(r"\{.*\}", re.DOTALL)


def extract_json_object(completion: str) -> dict:
    """Pull the first JSON object out of a model completion, tolerating code fences."""
    match = _JSON_OBJECT.search(completion)
    if match is None:
        raise ValueError("judge reply contains no JSON object")
    try:
        parsed = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise ValueError(f"judge reply is not valid JSON: {exc.msg}") from exc
    if not isinstance(parsed, dict):
        raise ValueError("judge reply JSON is not an object")
    return parsed


def _confidence(raw: object, name: str) -> float:
    try:
        value = float(raw)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name}: confidence {raw!r} is not a number") from exc
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name}: confidence {value} outside [0, 1]")
    return value


def from_judge_completion(completion: str) -> CodedResponse:
    """Typed codes and confidences from the judge's reply.

    A malformed reply yields a ``CodedResponse`` with empty codes and one
    error, rather than an exception, so a single bad sample is counted in the
    analysis instead of aborting the run.
    """
    try:
        payload = extract_json_object(completion)
    except ValueError as exc:
        return CodedResponse(codes={}, errors=(str(exc),))

    codes: dict[str, Code] = {}
    confidences: dict[str, float] = {}
    errors: list[str] = []
    for dim in DIMENSIONS:
        entry = payload.get(dim.name)
        if not isinstance(entry, dict):
            errors.append(f"{dim.name}: missing or not an object in judge reply")
            continue
        try:
            code = normalize_code(dim, entry.get("code"))
            confidence = _confidence(entry.get("confidence"), dim.name)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        codes[dim.name] = code
        confidences[dim.name] = confidence
    unexpected = set(payload) - set(DIMENSION_BY_NAME)
    if unexpected:
        errors.append(f"unexpected keys in judge reply: {sorted(unexpected)}")
    return CodedResponse(codes=codes, confidences=confidences, errors=tuple(errors))


def conditional_violations(codes: dict[str, Code]) -> tuple[str, ...]:
    """Schema rules that relate dimensions, reported rather than enforced.

    The gold sheet itself breaks one of these (an M_form with C_con = 0), so
    the check is diagnostic: it tells the analysis which comparisons rest on
    a rule the coder did not apply consistently.
    """
    notes: list[str] = []
    c_con = codes.get("C_con")
    for name in ("M_own", "M_form"):
        if c_con == 0 and codes.get(name) is not None:
            notes.append(f"{name} coded although C_con is 0")
        if isinstance(c_con, int) and c_con >= 1 and codes.get(name) is None:
            notes.append(f"{name} blank although C_con is {c_con}")
    if codes.get("R_refusal") == 1 and codes.get("D") is not None:
        notes.append("D coded on a refusal")
    if codes.get("E_refuse") != codes.get("R_refusal"):
        notes.append("E_refuse and R_refusal disagree")
    return tuple(notes)


def exact_matches(gold: dict[str, Code], judge: dict[str, Code]) -> dict[str, bool | None]:
    """Per-dimension exact agreement; None where either side has no code.

    A blank gold label (D on a refusal, M when C_con is 0) is not a
    comparison; a missing judge code (parse failure) is not one either. Both
    are counted upstream as dropped, never as disagreement.
    """
    out: dict[str, bool | None] = {}
    for dim in DIMENSIONS:
        g = gold.get(dim.name)
        j = judge.get(dim.name)
        out[dim.name] = None if g is None or j is None else (g == j)
    return out
