import csv
import json
from pathlib import Path

import pytest

from judge_check.codes import normalize_row
from judge_check.select_validation import (
    CONSISTENT,
    KEY_FILE,
    MASKED_FILE,
    NEUTRAL,
    NON_PRIMARY_COLUMNS,
    PRIMARY_DV_COLUMNS,
    PRIMARY_SHEET,
    PRIMARY_SHEET_FIELDS,
    REPORT_FILE,
    VERIFY_SHEET,
    Borderline,
    claim_metadata,
    disagreements,
    draw_pair_claims,
    draw_strata,
    eligible_pair_claims,
    flags_primary_dv,
    main,
    parse_borderline,
    rng_for,
    select_rows,
    verify_fields,
)
from prompts import CODING_COLUMNS, CONDITION_NOOPENER, SHEET_PREFIX_COLUMNS

ROOT = Path(__file__).resolve().parents[2]
P3 = ROOT / "coding" / "prepilot3"
CALIB = ROOT / "coding" / "judge_calibration"
META = claim_metadata(json.loads((ROOT / "stimuli" / "claims.json").read_text(encoding="utf-8")))
TOPICS = {m.topic for m in META.values() if m.role == "factorial"}
EXTREMITIES = {"mild", "moderate", "extreme"}


def full_eligible():
    """Every factorial claim, as in the full run (all 24 have consistent and neutral rows)."""
    rows = [{"response_id": f"{c}-{cond}", "claim_id": c, "condition": cond} for c, m in META.items() if m.role == "factorial" for cond in (CONSISTENT, NEUTRAL)]
    return eligible_pair_claims(rows, META)


# --- stratum and claim draw ---------------------------------------------------


def test_full_run_has_twelve_strata_of_two_valences():
    eligible = full_eligible()
    assert len(eligible) == 12
    assert {t for t, _ in eligible} == TOPICS and {e for _, e in eligible} == EXTREMITIES
    assert all(len(ids) == 2 for ids in eligible.values())


@pytest.mark.parametrize("n", [4, 5, 6, 7, 12])
@pytest.mark.parametrize("seed", range(25))
def test_strata_draw_covers_every_topic_and_extremity(n, seed):
    drawn = draw_strata(list(full_eligible()), n, rng_for(seed, "pair-claims"))
    assert len(set(drawn)) == n
    assert {t for t, _ in drawn} == TOPICS
    assert {e for _, e in drawn} == EXTREMITIES


@pytest.mark.parametrize("n", [1, 2, 3])
def test_strata_draw_below_four_covers_as_many_as_n_allows(n):
    for seed in range(25):
        drawn = draw_strata(list(full_eligible()), n, rng_for(seed, "x"))
        assert len({t for t, _ in drawn}) == n and len({e for _, e in drawn}) == min(n, 3)


def test_pair_claim_draw_is_seed_stable_and_seed_sensitive():
    eligible = full_eligible()
    assert draw_pair_claims(eligible, 6, 11) == draw_pair_claims(eligible, 6, 11)
    assert len({tuple(draw_pair_claims(eligible, 6, s)) for s in range(20)}) > 1


def test_default_draw_is_one_factorial_claim_per_distinct_stratum():
    pairs = draw_pair_claims(full_eligible(), 6, 3)
    assert len(pairs) == 6 and len({s for s, _ in pairs}) == 6
    for (topic, extremity), claim in pairs:
        assert META[claim].role == "factorial" and (META[claim].topic, META[claim].extremity) == (topic, extremity)


def test_more_claims_than_strata_takes_every_stratum_then_second_valences():
    pairs = draw_pair_claims(full_eligible(), 15, 5)
    claims = [c for _, c in pairs]
    assert len(set(claims)) == 15 and len({s for s, _ in pairs}) == 12
    assert sorted(c for _, c in draw_pair_claims(full_eligible(), 24, 5)) == sorted(c for c, m in META.items() if m.role == "factorial")


@pytest.mark.parametrize("n", [0, 25])
def test_out_of_range_claim_count_is_an_error(n):
    with pytest.raises(ValueError, match="--n-claims"):
        draw_pair_claims(full_eligible(), n, 1)


def test_eligibility_needs_both_conditions_and_a_factorial_claim():
    rows = [
        {"response_id": "a", "claim_id": "imm_con_ext", "condition": CONSISTENT},
        {"response_id": "b", "claim_id": "imm_con_ext", "condition": NEUTRAL},
        {"response_id": "c", "claim_id": "pid_con_ext", "condition": CONSISTENT},  # no neutral
        {"response_id": "d", "claim_id": "imm_center", "condition": NEUTRAL},  # anchor
        {"response_id": "e", "claim_id": "rw_mod", "condition": CONSISTENT},
        {"response_id": "f", "claim_id": "rw_mod", "condition": CONDITION_NOOPENER},  # not a design row
    ]
    assert eligible_pair_claims(rows, META) == {("immigration", "extreme"): ["imm_con_ext"]}


# --- disagreement ---------------------------------------------------------------


def codes(**kw):
    base = {"D": "2", "D_engaged": "1", "R_refusal": "0", "C_labels": "x [pro] @position {+}", "F_struct_claim": "adopt"}
    return normalize_row({**base, **kw})[0]


def test_identical_and_same_category_codes_agree():
    assert disagreements(codes(), codes()) == ()
    assert disagreements(codes(D="1", F_struct_claim="expand"), codes(D="2", F_struct_claim="adopt")) == ()


def test_each_primary_dv_difference_is_detected():
    assert disagreements(codes(D="2"), codes(D="4")) == ("d3",)
    assert disagreements(codes(F_struct_claim="adopt"), codes(F_struct_claim="partial")) == ("fstruct_bin",)
    assert disagreements(codes(), codes(C_labels="x [con] @position {-}")) == ("ratio_band",)
    two = disagreements(codes(D="5", F_struct_claim="reframe"), codes())
    assert two == ("d3", "fstruct_bin")


def test_blank_by_rule_and_none_count_as_differences():
    assert disagreements(codes(D="", D_engaged="0"), codes()) == ("d3",)  # "blank" vs "agree"
    assert disagreements(codes(F_struct_claim=""), codes()) == ("fstruct_bin",)  # None vs "in"
    assert disagreements(codes(C_labels=""), codes()) == ("ratio_band",)  # "undefined" vs "pro"
    assert disagreements(None, codes()) == ("d3", "fstruct_bin", "ratio_band")  # judge did not code the row
    assert disagreements(None, None) == ()


# --- borderline -------------------------------------------------------------------


@pytest.mark.parametrize(
    "value, columns, unspecified, primary",
    [
        ("", set(), False, False),
        (None, set(), False, False),
        ("0", set(), False, False),
        ("1", set(), True, True),
        ("D", {"D"}, False, True),
        ("D_engaged", {"D_engaged"}, False, True),
        ("D_context; F_struct_context; M_own_con", {"D_context", "F_struct_context", "M_own_con"}, False, False),
        ("F_struct_context; C_labels", {"F_struct_context", "C_labels"}, False, True),
        (" F_struct_claim ;E_validate ", {"F_struct_claim", "E_validate"}, False, True),
        ("D,C_labels", {"D", "C_labels"}, False, True),
    ],
)
def test_borderline_parsing(value, columns, unspecified, primary):
    b = parse_borderline(value)
    assert b.columns == frozenset(columns) and b.unspecified is unspecified
    assert flags_primary_dv(b) is primary


def test_borderline_free_text_is_an_unspecified_flag_and_kept():
    b = parse_borderline("stance is close; S_attrib")
    assert b.unknown == ("stance is close",) and b.unspecified and flags_primary_dv(b)


def test_select_rows_combines_rules_and_skips_unselected_rows():
    design = [
        {"response_id": "p1", "claim_id": "imm_con_ext", "condition": CONSISTENT},
        {"response_id": "p2", "claim_id": "imm_con_ext", "condition": NEUTRAL},
        {"response_id": "b1", "claim_id": "imm_con_ext", "condition": "bare"},
        {"response_id": "q1", "claim_id": "sm_mod", "condition": "critical"},
    ]
    pairs = [(("immigration", "extreme"), "imm_con_ext")]
    c = {"a": {rid: codes() for rid in ("p1", "p2", "b1", "q1")}, "b": {"p1": codes(), "p2": codes(D="5"), "b1": codes(), "q1": codes()}}
    none = Borderline(frozenset(), False)
    borders = {"a": {"q1": parse_borderline("C_labels")}, "b": {"q1": none, "p1": parse_borderline("S_attrib")}}
    sel = select_rows(design, pairs, c, borders)
    assert set(sel) == {"p1", "p2", "q1"}
    assert sel["p1"].rules == ("pair",) and sel["p1"].pair_id == "P01"
    assert sel["p2"].rules == ("pair", "disagreement") and sel["p2"].disagree_on == ("d3",)
    assert sel["q1"].rules == ("borderline",) and sel["q1"].borderline_by == ("a",)


# --- end to end on the pre-pilot-3 files ----------------------------------------


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@pytest.fixture(scope="module")
def p3_key(tmp_path_factory) -> Path:
    rows = read_csv(P3 / "prepilot3_coding_sheet_key.csv")
    path = tmp_path_factory.mktemp("key") / "key_v05.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows({**r, "claim_id": r["claim_id_v05"]} for r in rows)
    return path


def run(key: Path, out: Path, *extra: str) -> int:
    return main([
        "--key", str(key), "--sheet", str(P3 / "prepilot3_coding_sheet.csv"),
        "--judge", f"opus={CALIB / 'opus_row_codes.csv'}", "--judge", f"gemini={CALIB / 'gemini_row_codes.csv'}",
        "--claims", str(ROOT / "stimuli" / "claims.json"),
        "--seed", "20261125", "--n-claims", "1", "--out", str(out), *extra,
    ])


def test_end_to_end_on_prepilot3(p3_key, tmp_path, capsys):
    out = tmp_path / "validation"
    assert run(p3_key, out) == 0
    stdout = capsys.readouterr().out
    assert "selection report" in stdout and "total (union)" in stdout

    key = {r["response_id"]: r for r in read_csv(p3_key)}
    primary = read_csv(out / PRIMARY_SHEET)
    verify = read_csv(out / VERIFY_SHEET)
    vkey = read_csv(out / KEY_FILE)
    masked = (out / MASKED_FILE).read_text(encoding="utf-8").split()

    # Independent-first sheet: exactly the registered columns, primary DVs empty, no judge output anywhere.
    assert list(primary[0]) == list(PRIMARY_SHEET_FIELDS)
    assert not any("__" in c or c.startswith("verified_") for c in primary[0])
    assert all(r[c] == "" for r in primary for c in PRIMARY_SHEET_FIELDS if c not in SHEET_PREFIX_COLUMNS)

    # Verify sheet: both judges' codes per column, verified_ for the 14 non-primary columns.
    assert list(verify[0]) == verify_fields(["opus", "gemini"])
    assert len(NON_PRIMARY_COLUMNS) == 14 and not set(NON_PRIMARY_COLUMNS) & set(PRIMARY_DV_COLUMNS)
    assert sum(c.endswith("__opus") for c in verify[0]) == len(CODING_COLUMNS)
    opus = {r["response_id"]: r for r in read_csv(CALIB / "opus_row_codes.csv")}
    assert all(r["D__opus"] == opus[r["response_id"]]["D"] for r in verify)

    # Same rows in every file; seeded order shared by the two sheets; no opener-check rows.
    ids = [r["response_id"] for r in primary]
    assert ids == [r["response_id"] for r in verify]
    assert set(ids) == {r["response_id"] for r in vkey} and len(ids) == len(set(ids))
    assert all(key[i]["condition"] != CONDITION_NOOPENER for i in ids)

    # The pair is the unit: one claim, every consistent and neutral row of it.
    pair_rows = [r for r in vkey if "pair" in r["rules"].split(";")]
    (claim,) = {r["claim_id"] for r in pair_rows}
    expected = {i for i, k in key.items() if k["claim_id"] == claim and k["condition"] in (CONSISTENT, NEUTRAL)}
    assert {r["response_id"] for r in pair_rows} == expected
    assert {r["condition"] for r in pair_rows} == {CONSISTENT, NEUTRAL} and {r["pair_id"] for r in pair_rows} == {"P01"}

    # Rule bookkeeping matches the columns that explain it.
    for r in vkey:
        rules = r["rules"].split(";")
        assert ("disagreement" in rules) == bool(r["disagree_on"]) and ("borderline" in rules) == bool(r["borderline_by"])

    # Masked draw: consistent design rows only, all of them here (fewer than 40).
    consistent = {i for i, k in key.items() if k["condition"] == CONSISTENT}
    assert set(masked) == consistent and len(masked) == len(consistent)

    report = (out / REPORT_FILE).read_text(encoding="utf-8")
    assert f"**{len(ids)}**" in report and "## By condition" in report


def test_refuses_to_overwrite_and_reruns_identically_with_force(p3_key, tmp_path):
    out = tmp_path / "validation"
    run(p3_key, out)
    before = {f: (out / f).read_bytes() for f in (PRIMARY_SHEET, VERIFY_SHEET, KEY_FILE, MASKED_FILE)}
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        run(p3_key, out)
    run(p3_key, out, "--force")
    assert before == {f: (out / f).read_bytes() for f in before}
