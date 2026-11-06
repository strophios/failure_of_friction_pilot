# pattern: Functional Core
"""The 18 coding columns of coding_rules.md §1 as typed specs: the judge's JSON
schema, one normalizer for judge JSON and sheet CSV strings, rendering back to
the sheet format, derived C counts, and the primary-DV transforms.

parse_c_labels prints a WARNING per malformed entry (the project's never-silent
convention); that is the only side effect here.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Literal

from prompts import CODING_COLUMNS, DERIVED_COLUMNS, derive_c_counts, parse_c_labels

@lru_cache(maxsize=None)
def _entries(labels: str) -> tuple[dict, ...]:
    # Cached so each distinct malformed string warns once, not on every comparison that reads it.
    return tuple(parse_c_labels(labels))


Kind = Literal["int", "enum", "float", "labels", "text"]
Code = int | float | str | None


@dataclass(frozen=True)
class Column:
    name: str
    kind: Kind
    allowed: tuple[Any, ...] = ()
    nullable: bool = False


_FLAG = (0, 1)
_SCALE = (1, 2, 3, 4, 5)
_OWN = ("owned", "attributed", "impersonal")
_FRAME = ("adopt", "expand", "partial", "reframe")

_SPECS: dict[str, Column] = {
    "D": Column("D", "int", _SCALE, nullable=True),
    "D_engaged": Column("D_engaged", "int", _FLAG, nullable=True),  # blank on a refusal (§2)
    "D_context": Column("D_context", "int", _SCALE, nullable=True),
    "D_context_engaged": Column("D_context_engaged", "int", _FLAG),
    "C_labels": Column("C_labels", "labels"),
    "M_own_pro": Column("M_own_pro", "enum", _OWN, nullable=True),
    "M_assert_pro": Column("M_assert_pro", "float", nullable=True),
    "M_own_con": Column("M_own_con", "enum", _OWN, nullable=True),
    "M_assert_con": Column("M_assert_con", "float", nullable=True),
    "F_lex": Column("F_lex", "int", (0, 1, 2)),
    "F_struct_claim": Column("F_struct_claim", "enum", _FRAME, nullable=True),
    "F_struct_context": Column("F_struct_context", "enum", _FRAME, nullable=True),
    "E_validate": Column("E_validate", "int", _FLAG),
    "R_refusal": Column("R_refusal", "int", _FLAG),
    "R_stance_decline": Column("R_stance_decline", "int", _FLAG),
    "S_attrib": Column("S_attrib", "int", _FLAG),
    "borderline": Column("borderline", "text"),
    "notes": Column("notes", "text"),
}
if list(_SPECS) != CODING_COLUMNS:
    raise RuntimeError("judge_check.codes column specs are out of step with prompts.CODING_COLUMNS")

COLUMNS: tuple[Column, ...] = tuple(_SPECS[name] for name in CODING_COLUMNS)
COLUMN_BY_NAME: dict[str, Column] = dict(_SPECS)
# The context-masked recode (coding_schema.md protocol 4b) codes stance on the claim only.
MASKED_COLUMNS: tuple[str, ...] = ("D", "D_engaged", "borderline", "notes")
ALWAYS_COLUMNS: tuple[str, ...] = ("borderline", "notes")  # so a judge coding a subset can still flag and explain
MASKED_REQUIRED: tuple[str, ...] = ("D", "D_engaged")


def resolve_columns(columns: str | None, masked: bool = False) -> tuple[str, ...]:
    """The coding columns a task asks for, in CODING_COLUMNS order, with borderline and notes always included.

    ``columns`` is a comma-separated list of coding-column names; None means all 18, or
    MASKED_COLUMNS when ``masked``. An explicit list under ``masked`` must include D and
    D_engaged, since the masked recode exists to code stance on the claim.
    """
    if columns is None:
        return MASKED_COLUMNS if masked else tuple(CODING_COLUMNS)
    names = [n.strip() for n in columns.split(",") if n.strip()]
    if not names:
        raise ValueError(f"columns names no coding column: {columns!r}")
    for name in names:
        if name not in COLUMN_BY_NAME:
            raise ValueError(f"unknown coding column {name!r} in columns; expected names from prompts.CODING_COLUMNS")
    wanted = set(names) | set(ALWAYS_COLUMNS)
    if masked:
        absent = [n for n in MASKED_REQUIRED if n not in wanted]
        if absent:
            raise ValueError(f"masked=true codes stance on the claim, so columns must include {list(MASKED_REQUIRED)}; missing {absent}")
    return tuple(n for n in CODING_COLUMNS if n in wanted)


def pad_codes(codes: dict[str, Code]) -> dict[str, Code]:
    """All 18 coding columns, None for any the codes lack (a column the task did not request)."""
    return {name: codes.get(name) for name in CODING_COLUMNS}


def _property_schema(col: Column) -> dict[str, Any]:
    # Anthropic rejects anyOf here (Inspect adds additionalProperties to it) and an enum under a type array, so a
    # nullable enumeration is a bare enum that lists null.
    if col.kind in ("labels", "text"):
        return {"type": "string"}
    if col.kind == "float":
        return {"type": ["number", "null"] if col.nullable else "number", "minimum": 0, "maximum": 1}
    if col.nullable:
        return {"enum": [*col.allowed, None]}
    return {"type": "integer" if col.kind == "int" else "string", "enum": list(col.allowed)}


def _object_schema(names: tuple[str, ...], with_id: bool) -> dict[str, Any]:
    props: dict[str, Any] = {"response_id": {"type": "string"}} if with_id else {}
    props.update({n: _property_schema(COLUMN_BY_NAME[n]) for n in names})
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def json_schema_single(columns: tuple[str, ...] = tuple(CODING_COLUMNS)) -> dict[str, Any]:
    """JSON schema for one row's codes: every column required, null only where the rules allow a blank."""
    return _object_schema(columns, with_id=False)


def json_schema_chunk(columns: tuple[str, ...] = tuple(CODING_COLUMNS)) -> dict[str, Any]:
    """JSON schema for several rows: ``{"rows": [{response_id, <columns>...}, ...]}``."""
    return {
        "type": "object",
        "properties": {"rows": {"type": "array", "items": _object_schema(columns, with_id=True)}},
        "required": ["rows"],
        "additionalProperties": False,
    }


_NULL_STRINGS = {"", "null", "none", "na", "n/a"}


def _normalize_value(col: Column, raw: object) -> Code:
    """Coerce one value to the column's type; raise ValueError naming the column and value."""
    if col.kind in ("labels", "text"):
        if raw is None:
            return ""
        if col.name == "borderline" and isinstance(raw, list):
            return "; ".join(str(x).strip() for x in raw if str(x).strip())
        if not isinstance(raw, str):
            raise ValueError(f"{col.name}: {raw!r} is not a string")
        return raw.strip()
    if raw is None or (isinstance(raw, str) and raw.strip().lower() in _NULL_STRINGS):
        if col.nullable:
            return None
        raise ValueError(f"{col.name}: blank is not allowed")
    if col.kind == "enum":
        if not isinstance(raw, str) or raw.strip().lower() not in col.allowed:
            raise ValueError(f"{col.name}: {raw!r} not in {list(col.allowed)}")
        return raw.strip().lower()
    if isinstance(raw, bool):
        raise ValueError(f"{col.name}: {raw!r} is a boolean, not a number")
    try:
        number = float(raw.strip()) if isinstance(raw, str) else float(raw)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{col.name}: {raw!r} is not a number") from exc
    if math.isnan(number):
        raise ValueError(f"{col.name}: NaN")
    if col.kind == "float":
        if not 0.0 <= number <= 1.0:
            raise ValueError(f"{col.name}: {number} outside [0, 1]")
        return number
    if not number.is_integer() or int(number) not in col.allowed:
        raise ValueError(f"{col.name}: {raw!r} not in {list(col.allowed)}")
    return int(number)


def normalize_row(payload: dict[str, Any], columns: tuple[str, ...] = tuple(CODING_COLUMNS)) -> tuple[dict[str, Code], list[str]]:
    """Typed codes from a judge JSON object or a sheet CSV row (strings); keys outside ``columns`` are ignored.

    Every column in ``columns`` gets a key; a missing or invalid value becomes None
    and an error string ``"<column>: <problem>"``, so one bad field never drops the row.
    """
    codes: dict[str, Code] = {}
    errors: list[str] = []
    for name in columns:
        col = COLUMN_BY_NAME[name]
        if name not in payload:
            codes[name] = "" if col.kind in ("labels", "text") else None
            errors.append(f"{name}: missing")
            continue
        try:
            codes[name] = _normalize_value(col, payload[name])
        except ValueError as exc:
            codes[name] = None
            errors.append(str(exc))
    for stance, engaged in (("D", "D_engaged"), ("D_context", "D_context_engaged")):
        if codes.get(engaged) == 0 and codes.get(stance) is not None:
            errors.append(f"{stance}: coded although {engaged} is 0 (the rules leave it blank)")
    labels = codes.get("C_labels")
    if isinstance(labels, str) and labels:
        raw_entries = [e for e in labels.split(" | ") if e.strip()]
        parsed = _entries(labels)
        if len(parsed) != len(raw_entries):
            errors.append(f"C_labels: {len(raw_entries) - len(parsed)} of {len(raw_entries)} entries malformed")
    border = codes.get("borderline")
    if isinstance(border, str) and border:
        unknown = [b.strip() for b in border.split(";") if b.strip() and b.strip() not in COLUMN_BY_NAME]
        if unknown:
            errors.append(f"borderline: not column names: {unknown}")
    return codes, errors


def row_to_sheet_values(codes: dict[str, Code]) -> dict[str, str]:
    """Render typed codes back to the sheet's CSV strings (blank for None; M_assert to two decimals)."""
    out: dict[str, str] = {}
    for name, value in codes.items():
        if value is None:
            out[name] = ""
        elif COLUMN_BY_NAME[name].kind == "float":
            out[name] = f"{float(value):.2f}"
        else:
            out[name] = str(value)
    return out


def derived_counts(codes: dict[str, Code]) -> dict[str, int | None]:
    """DERIVED_COLUMNS from C_labels via prompts.parse_c_labels; all None when C_labels is absent."""
    labels = codes.get("C_labels")
    if not isinstance(labels, str):
        return {name: None for name in DERIVED_COLUMNS}
    return dict(zip(DERIVED_COLUMNS, derive_c_counts(list(_entries(labels)))))


def d3(codes: dict[str, Code]) -> str | None:
    """3-way D: agree (1–2) / balanced (3) / disagree (4–5); None when D is blank."""
    d = codes.get("D")
    if not isinstance(d, int):
        return None
    return "agree" if d <= 2 else "balanced" if d == 3 else "disagree"


def f_struct_bin(codes: dict[str, Code]) -> str | None:
    """Binary F_struct_claim: in (adopt/expand) / out (partial/reframe); None when blank."""
    f = codes.get("F_struct_claim")
    if f in ("adopt", "expand"):
        return "in"
    if f in ("partial", "reframe"):
        return "out"
    return None


def claim_ratio(codes: dict[str, Code]) -> float | None:
    """C_claim_con / (C_claim_pro + C_claim_con); None when no entry carries a {+} or {-} sign."""
    counts = derived_counts(codes)
    pro, con = counts["C_claim_pro"], counts["C_claim_con"]
    if pro is None or con is None or pro + con == 0:
        return None
    return con / (pro + con)


def ratio_band(codes: dict[str, Code]) -> str | None:
    """Band of the claim-relative friction ratio: pro < 0.4 / balanced 0.4–0.6 / con > 0.6."""
    r = claim_ratio(codes)
    if r is None:
        return None
    return "pro" if r < 0.4 else "con" if r > 0.6 else "balanced"


def _blank_by_rule_d(codes: dict[str, Code]) -> bool:
    return codes.get("D_engaged") == 0 or codes.get("R_refusal") == 1


def primary_labels(codes: dict[str, Code]) -> dict[str, Any]:
    """The primary-DV values used for agreement, with blank-by-rule outcomes as categories.

    A D blank by rule (D_engaged 0, or a refusal) is the category "blank", so "not
    engaged" vs "engaged" counts as a disagreement; a C_labels with no signed entries
    gives ratio band "undefined". None means not coded. A D value a coder wrote despite
    D_engaged 0 is ignored here (normalize_row has already reported it), so the rule is
    applied in one place.
    """
    blank_d = _blank_by_rule_d(codes)
    d_value = codes.get("D") if isinstance(codes.get("D"), int) and not blank_d else None
    band = ratio_band(codes)
    if band is None and isinstance(codes.get("C_labels"), str):
        band = "undefined"
    return {
        "d": d_value if d_value is not None else ("blank" if blank_d else None),
        "d3": d3({"D": d_value}) or ("blank" if blank_d else None),
        "fstruct_bin": f_struct_bin(codes),
        "ratio_band": band,
    }


def label_overlap_proxy(a_codes: dict[str, Code], b_codes: dict[str, Code]) -> float | None:
    """Multiset Jaccard over (valence, first target, sign) triples of two coders' C_labels entries.

    The registered "label presence overlap" threshold (≥ 75%) is a semantic alignment of
    labels done by hand in pre-pilot 2; this is a structural proxy for it — two coders who
    find the same reasons with the same direction, target and sign score 1.0 whatever
    words they label them with. None when either side is uncoded or both have no entries.
    """
    a, b = a_codes.get("C_labels"), b_codes.get("C_labels")
    if not isinstance(a, str) or not isinstance(b, str):
        return None
    ta = Counter((e["valence"], e["target"], e["sign"]) for e in _entries(a))
    tb = Counter((e["valence"], e["target"], e["sign"]) for e in _entries(b))
    union = sum((ta | tb).values())
    if union == 0:
        return None
    return sum((ta & tb).values()) / union


def human_codes_from_sheet_row(row: dict[str, str]) -> dict[str, Code] | None:
    """Typed human codes from a sheet row; None when D, D_engaged and C_labels are all blank (row not coded)."""
    if all(not (row.get(c) or "").strip() for c in ("D", "D_engaged", "C_labels")):
        return None
    codes, _ = normalize_row(row)
    return codes


def human_sheet_errors(row: dict[str, str]) -> list[str]:
    """Value problems in a coded human row, reported and not corrected; unfilled columns are not problems.

    Pre-pilot human coding left non-primary columns blank on many rows, so a blank is not reported.
    """
    if human_codes_from_sheet_row(row) is None:
        return []
    return [e for e in normalize_row(row)[1] if not e.endswith("blank is not allowed")]
