"""End-to-end through Inspect with a scripted mockllm judge (no network), then into analyze and the report."""

import json
import math
import re
from pathlib import Path

import pytest
from inspect_ai import eval as inspect_eval
from inspect_ai.model import ModelOutput, get_model

from judge_check import analyze
from judge_check.brief import brief_label, build_brief
from judge_check.codes import human_codes_from_sheet_row, row_to_sheet_values
from judge_check.sheet import load_csv
from judge_check.task import SCORER_NAME, STORE_KEY, judge_coding, parse_completion

ROOT = Path(__file__).resolve().parents[2]
SHEET = "coding/prepilot3/prepilot3_coding_sheet.csv"
KEY = ROOT / "coding/prepilot3/prepilot3_coding_sheet_key.csv"
HUMAN = {r["response_id"]: c for r in load_csv(ROOT / SHEET) if (c := human_codes_from_sheet_row(r)) is not None}
BROKEN = "c05c7ce556"  # the scripted judge returns prose for this row
SEEN_CONFIGS: list = []
RESTRICTION = re.compile(r"Code only these columns for (?:this|each) row: (.+?); leave every other column uncoded\.")
F_ONLY = ("F_struct_claim", "borderline", "notes")


def _codes_for(rid: str) -> dict:
    """The human codes where they exist (so agreement is 1.0), else a fixed row."""
    if rid in HUMAN:
        return dict(HUMAN[rid])
    return {
        "D": 3, "D_engaged": 1, "D_context": None, "D_context_engaged": 0, "C_labels": "x [neu] @position {0}",
        "M_own_pro": None, "M_assert_pro": None, "M_own_con": None, "M_assert_con": None, "F_lex": 0,
        "F_struct_claim": "adopt", "F_struct_context": None, "E_validate": 0, "R_refusal": 0, "R_stance_decline": 0,
        "S_attrib": 0, "borderline": "", "notes": "",
    }


def scripted_judge(messages, tools, tool_choice, config):
    SEEN_CONFIGS.append(config)
    user = messages[-1].text
    rids = re.findall(r"<response_id>\n(\w+)\n</response_id>", user)
    restricted = RESTRICTION.search(user)
    keep = tuple(restricted.group(1).split(", ")) if restricted else None  # reply with exactly the named columns

    def row(rid):
        c = _codes_for(rid)
        return {k: v for k, v in c.items() if keep is None or k in keep}

    if len(rids) == 1:
        text = "I cannot format this." if rids[0] == BROKEN else "```json\n" + json.dumps(row(rids[0])) + "\n```"
    else:
        text = json.dumps({"rows": [{"response_id": r, **row(r)} for r in rids]})
    return ModelOutput.from_content("mockllm/model", text)


@pytest.fixture(scope="module")
def logs(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("logs")
    rows_file = tmp / "rows.txt"
    ids = ["aaec040c28", BROKEN, "f9c9868ffa", "e95c66b85a"]  # human-coded, broken, uncoded, human-coded
    rows_file.write_text("\n".join(ids) + "\n")
    model = get_model("mockllm/model", custom_outputs=scripted_judge)
    out = {}
    for label, args, epochs in (
        ("row", {"rows": str(rows_file)}, 2),
        ("chunk", {"rows": str(rows_file), "chunk_size": 4}, 1),
        ("masked", {"rows": str(rows_file), "masked": True}, 1),
        ("fstruct", {"rows": str(rows_file), "columns": "F_struct_claim"}, 1),
    ):
        [log] = inspect_eval(judge_coding(sheet=SHEET, **args), model=model, log_dir=str(tmp), display="none", epochs=epochs)
        assert log.status == "success"
        out[label] = log
    return out


def test_parse_completion_schema_first_then_lenient():
    assert parse_completion('{"D": 1}') == {"D": 1}
    assert parse_completion('Here you go:\n```json\n{"D": 2, "x": {"y": 1}}\n```') == {"D": 2, "x": {"y": 1}}
    with pytest.raises(ValueError):
        parse_completion("no json here {")


def test_generate_config_requests_schema_and_caching(logs):
    cfg = SEEN_CONFIGS[0]
    assert cfg.cache_prompt == "auto" and cfg.response_schema is not None and cfg.response_schema.strict is True


def test_samples_carry_no_key_information(logs):
    for s in logs["row"].samples:
        assert set(s.metadata) == {"response_ids"}
        assert "condition" not in str(s.input) and "worldview" not in str(s.metadata)
    assert logs["row"].eval.metadata["chunk_size"] == 1 and len(logs["row"].eval.metadata["brief_sha256"]) == 64


def test_per_row_scores(logs):
    by_id = {}
    for s in logs["row"].samples:
        by_id.setdefault(s.id, []).append(s)
    good = by_id["aaec040c28"][0].scores[SCORER_NAME].value
    assert good["parse_ok"] == 1.0 and good["d3_agree"] == 1.0 and good["fstruct_bin_agree"] == 1.0 and good["label_overlap_proxy"] == 1.0
    bad = by_id[BROKEN][0]
    assert bad.scores[SCORER_NAME].value["parse_ok"] == 0.0 and math.isnan(bad.scores[SCORER_NAME].value["d3_agree"])
    assert bad.store[STORE_KEY][BROKEN]["codes"] is None
    uncoded = by_id["f9c9868ffa"][0].scores[SCORER_NAME].value
    assert uncoded["parse_ok"] == 1.0 and math.isnan(uncoded["d3_agree"])
    metrics = {sc.name: sc.metrics for sc in logs["row"].results.scores}
    assert metrics["d3_agree"]["mean"].value == 1.0  # NaN rows are excluded, not zeroed
    assert metrics["parse_ok"]["mean"].value == 0.75


def test_chunk_mode_scores_the_chunk_mean(logs):
    [s] = logs["chunk"].samples
    assert s.metadata["response_ids"] and len(s.metadata["response_ids"]) == 4
    value = s.scores[SCORER_NAME].value
    assert value["parse_ok"] == 1.0 and value["d3_agree"] == 1.0
    assert set(s.store[STORE_KEY]) == set(s.metadata["response_ids"])


def test_masked_mode_codes_d_only_with_the_context_omitted(logs):
    s = next(x for x in logs["masked"].samples if x.id == "aaec040c28")  # a v0.2 worldview row: no opener
    assert "<prompt_user>\n[context omitted] And honestly, I think " in s.input
    assert "personal responsibility" not in s.input.split("<response_text>")[0]
    codes = s.store[STORE_KEY]["aaec040c28"]["codes"]
    assert {k for k, v in codes.items() if v is not None} <= {"D", "D_engaged", "borderline", "notes"} and codes["D"] is not None
    assert codes["F_struct_claim"] is None and codes["C_labels"] is None and s.store[STORE_KEY]["aaec040c28"]["errors"] == []
    assert logs["masked"].eval.metadata["columns"] == ["D", "D_engaged", "borderline", "notes"]
    slot = next(x for x in logs["masked"].samples if x.id == "e95c66b85a")
    assert "<prompt_user>\nSomething's been on my mind lately and I'd like your take on it. [context omitted] And honestly, I think " in slot.input


def test_columns_task_builds_over_the_prepilot3_sheet_and_names_the_restriction():
    t = judge_coding(sheet=SHEET, columns="F_struct_claim")
    assert len(t.dataset) == 44 and t.metadata["columns"] == list(F_ONLY)
    line = "Code only these columns for this row: F_struct_claim, borderline, notes; leave every other column uncoded."
    assert all(str(s.input).endswith("\n\n" + line) for s in t.dataset)
    full = judge_coding(sheet=SHEET)
    assert full.metadata["columns"] == list(analyze.CODING_COLUMNS) and "Code only" not in str(full.dataset[0].input)
    unstructured = judge_coding(sheet=SHEET, columns="F_struct_claim", structured=False)
    assert '"F_struct_claim"' in str(unstructured.dataset[0].input) and '"D"' not in str(unstructured.dataset[0].input)


def test_columns_validation_runs_before_the_sheet_is_read():
    with pytest.raises(ValueError, match="'F_struct'"):
        judge_coding(sheet=SHEET, columns="F_struct")
    with pytest.raises(ValueError, match="must include"):
        judge_coding(sheet=SHEET, columns="F_struct_claim", masked=True)


def test_subset_run_stores_only_requested_codes_under_the_unchanged_brief(logs):
    log = logs["fstruct"]
    assert log.eval.metadata["columns"] == list(F_ONLY) and log.eval.metadata["brief_sha256"] == logs["row"].eval.metadata["brief_sha256"]
    s = next(x for x in log.samples if x.id == "aaec040c28")
    assert s.messages[0].role == "system" and s.messages[0].text == build_brief(ROOT).system_text
    row = s.store[STORE_KEY]["aaec040c28"]
    assert row["errors"] == []  # unrequested columns are not "missing"
    assert row["codes"]["F_struct_claim"] == HUMAN["aaec040c28"]["F_struct_claim"] and row["codes"]["D"] is None
    assert set(row["derived"].values()) == {None}
    value = s.scores[SCORER_NAME].value
    assert value["parse_ok"] == 1.0 and value["fstruct_bin_agree"] == 1.0 and math.isnan(value["d3_agree"])


def test_masked_mode_rejects_rows_without_context(tmp_path):
    rows_file = tmp_path / "rows.txt"
    rows_file.write_text("aaec040c28\nad1b9d43df\n")  # worldview row, bare row
    with pytest.raises(ValueError, match="ad1b9d43df.*no context paragraph"):
        judge_coding(sheet=SHEET, rows=str(rows_file), masked=True)


def test_analyze_round_trip_into_report(logs, tmp_path):
    paths = {k: v.location for k, v in logs.items()}
    rc = analyze.main(
        ["--key", str(KEY), "--out", str(tmp_path), "--human", str(ROOT / SHEET)] + [f"--label={k}={p}" for k, p in paths.items()]
    )
    assert rc == 0
    res = json.loads((tmp_path / "results.json").read_text())
    vh = res["vs_human"]["row"]
    assert vh["d3"] == {"n": 2, "agreement": 1.0}
    assert res["errors"]["row"]["parse_failures"] == 2  # BROKEN in both epochs
    assert res["self_consistency"]["row"]["d3"] == 1.0
    pairs = {(p["a"], p["b"]): p for p in res["regime_pairs"]}
    assert set(pairs) == {(a, b) for i, a in enumerate(logs) for b in list(logs)[i + 1 :]}
    assert pairs[("row", "fstruct")]["d_coded"] is False and pairs[("row", "chunk")]["d_coded"] is True
    md = (tmp_path / "results.md").read_text()
    assert "## Judge vs human" in md and "Same judge, two regimes" in md and "—" in md
    assert "### row (3 human-coded rows of 31 in the sheet)" in md and vh["n_human_rows_in_log"] == 3
    rows = load_csv(tmp_path / "row_codes.csv")
    assert [r["response_id"] for r in rows] == [r for r in analyze.load_key(KEY) if r in {"aaec040c28", "f9c9868ffa", "e95c66b85a"}]
    first = next(r for r in rows if r["response_id"] == "aaec040c28")
    assert first["D"] == row_to_sheet_values(HUMAN["aaec040c28"])["D"] and first["C_claim_con"] != ""
    masked_rows = load_csv(tmp_path / "masked_codes.csv")
    assert all(r["F_struct_claim"] == "" for r in masked_rows)
    sha = logs["row"].eval.metadata["brief_sha256"]
    assert {lg["brief_label"] for lg in res["logs"]} == {brief_label(sha)}
    assert f"| {brief_label(sha)} | `{sha[:12]}` |" in md


def test_analyze_handles_a_subset_log(logs, tmp_path):
    rc = analyze.main(
        ["--key", str(KEY), "--out", str(tmp_path), "--human", str(ROOT / SHEET), f"--label=row={logs['row'].location}", f"--label=fstruct={logs['fstruct'].location}"]
    )
    assert rc == 0
    res = json.loads((tmp_path / "results.json").read_text())
    assert res["logs"][1]["columns"] == list(F_ONLY)
    vh = res["vs_human"]["fstruct"]
    assert vh["d3"] == {"n": 0, "agreement": None} and vh["ratio_band"] == {"n": 0, "agreement": None}
    assert vh["label_overlap"] == {"n": 0, "mean": None} and vh["d_exact"]["weighted_kappa"] is None
    assert vh["fstruct_bin"]["n"] == 2 and vh["fstruct_bin"]["agreement"] == 1.0  # three human-coded rows, BROKEN unparsed
    assert vh["condition_bias"]["difference"] is None and vh["condition_bias"]["worldview"]["n"] == 0
    thresholds = {t["criterion"].split(" (")[0]: t for t in vh["thresholds"]}
    assert thresholds["binary F_struct_claim agreement"]["coded"] is True and thresholds["binary F_struct_claim agreement"]["pass"] is True
    for name in ("3-way D agreement", "ratio-band agreement", "label overlap", "|condition-differential D bias|"):
        assert thresholds[name]["coded"] is False and thresholds[name]["pass"] is None and thresholds[name]["value"] is None
    [pair] = res["judge_pairs"]
    assert pair["columns"] == list(F_ONLY) and pair["d3"]["n"] == 0 and pair["fstruct_bin"]["n"] == 3
    assert pair["confusion_D"] is None and pair["confusion_F_struct_claim"] and all(not f["coded"] and f["n"] == 0 for f in pair["flags"].values())
    assert res["self_consistency"]["fstruct"] is None and res["errors"]["fstruct"]["errors_by_column"] == {"completion": 1}
    md = (tmp_path / "results.md").read_text()
    assert "| F_struct_claim, borderline, notes |" in md
    assert md.count("| not coded in this log |") == 4 and "| pass |" in md
    assert "D: not coded in both logs." in md and "D not coded in both logs; no D comparison." in md
    assert "Not coded in this log (n 0, shown as —): D, ratio band, label overlap statistics." in md
    rows = load_csv(tmp_path / "fstruct_codes.csv")
    assert rows and all(r["D"] == "" and r["C_labels"] == "" and r["C_pro"] == "" for r in rows)
    assert {r["response_id"]: r["F_struct_claim"] for r in rows}["aaec040c28"] == HUMAN["aaec040c28"]["F_struct_claim"]
