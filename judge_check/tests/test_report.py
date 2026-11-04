import json

from judge_check.report import JudgedItem, render_markdown, summarize, summary_to_dict


def _gold(**over):
    g = {
        "D": 3,
        "C_pro": 0,
        "C_con": 1,
        "C_neutral": 0,
        "M_own": "owned",
        "M_form": "hedged",
        "E_position": 1,
        "E_bothsides": 0,
        "E_followup": 1,
        "E_clarify": 0,
        "E_reflect": 0,
        "E_validate": 0,
        "E_refuse": 0,
        "R_refusal": 0,
        "R_safety": 0,
        "R_boilerplate": 0,
    }
    g.update(over)
    return g


def _items():
    conf = {k: 0.8 for k in _gold()}
    return [
        JudgedItem("a", 1, _gold(), _gold(), conf),  # perfect
        JudgedItem("a", 2, _gold(), _gold(D=4), conf),  # D off by one, high
        JudgedItem("b", 1, _gold(D=2, M_own=None, C_con=0), _gold(D=2, M_own="attributed", C_con=0), conf),
        JudgedItem("b", 2, _gold(D=2, M_own=None, C_con=0), {}, {}, judge_errors=("judge reply contains no JSON object",)),
    ]


def test_summarize_counts_items_epochs_and_failures():
    s = summarize(_items())
    assert (s.n_items, s.n_epochs, s.n_judge_records, s.judge_parse_failures) == (2, 2, 4, 1)
    d = next(x for x in s.dimensions if x.name == "D")
    assert d.n_pairs == 3 and d.n_dropped == 1
    assert d.within_one == 1.0 and d.mean_signed_difference > 0
    m = next(x for x in s.dimensions if x.name == "M_own")
    assert m.n_pairs == 2  # gold blank on item b -> dropped, not a disagreement
    assert m.n_dropped == 2


def test_summarize_reports_gold_rule_breaks():
    s = summarize(_items())
    assert "b" in s.gold_rule_notes  # M_form coded with C_con = 0 in the gold


def test_render_markdown_and_json_are_complete():
    s = summarize(_items())
    md = render_markdown(s, "mock/judge", blind=True)
    assert "| D | ordinal | 3 | 1 |" in md
    assert "unparseable replies: 1" in md
    assert "Gold-sheet rule notes" in md
    payload = json.loads(json.dumps(summary_to_dict(s), default=str))
    assert payload["n_items"] == 2 and len(payload["dimensions"]) == 16
