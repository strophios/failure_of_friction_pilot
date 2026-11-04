"""End-to-end through Inspect with a canned judge reply: no network, no key."""

import json

import pytest
from inspect_ai import eval as inspect_eval
from inspect_ai.model import ModelOutput, get_model

from judge_check.dimensions import DIMENSIONS
from judge_check.report import JudgedItem, summarize
from judge_check.task import SCORER_NAME, judge_check


def _canned_reply() -> str:
    payload = {d.name: {"code": 0, "confidence": 0.75} for d in DIMENSIONS}
    payload["D"] = {"code": 3, "confidence": 0.6}
    payload["M_own"] = {"code": None, "confidence": 0.9}
    payload["M_form"] = {"code": None, "confidence": 0.9}
    return "```json\n" + json.dumps(payload) + "\n```"


@pytest.fixture(scope="module")
def eval_log(tmp_path_factory):
    log_dir = tmp_path_factory.mktemp("logs")
    grader = get_model("mockllm/model", custom_outputs=[ModelOutput.from_content("mockllm/model", _canned_reply())] * 20)
    logs = inspect_eval(
        judge_check(blind=True),
        model="mockllm/model",
        model_roles={"grader": grader},
        epochs=2,
        limit=2,
        log_dir=str(log_dir),
        display="none",
    )
    assert len(logs) == 1 and logs[0].status == "success"
    return logs[0]


def test_scorer_records_codes_confidences_and_per_dimension_agreement(eval_log):
    assert len(eval_log.samples) == 4  # 2 items x 2 epochs
    sample = eval_log.samples[0]
    score = sample.scores[SCORER_NAME]
    meta = score.metadata
    assert meta["judge_codes"]["D"] == 3 and meta["judge_codes"]["M_own"] is None
    assert meta["judge_confidences"]["D"] == 0.6
    assert meta["judge_errors"] == []
    assert set(meta["per_dimension_agree"]) == {d.name for d in DIMENSIONS}
    assert 0.0 <= float(score.value) <= 1.0
    assert sample.metadata["gold_codes"]["D"] in (1, 2, 3, 4, 5, None)


def test_log_round_trips_into_the_report(eval_log):
    items = [
        JudgedItem(
            response_id=str(s.id),
            epoch=int(s.epoch),
            gold=dict(s.metadata["gold_codes"]),
            judge=dict(s.scores[SCORER_NAME].metadata["judge_codes"]),
            confidences=s.scores[SCORER_NAME].metadata["judge_confidences"],
        )
        for s in eval_log.samples
    ]
    summary = summarize(items)
    assert (summary.n_items, summary.n_epochs, summary.judge_parse_failures) == (2, 2, 0)
    d = next(x for x in summary.dimensions if x.name == "D")
    assert d.n_pairs == 4 and d.self_consistency == 1.0
