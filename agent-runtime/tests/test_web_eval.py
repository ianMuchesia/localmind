"""Unit tests for the Phase 5.6 full-path evaluator (no LLM, no SearXNG)."""

from evaluation.web_eval import grade, load_exam, summarise
from state_machine.handlers import DONT_KNOW, WEB_DOWN, WEB_WARNING


def _out(**overrides):
    base = {"state": "DONE", "task": "investigation", "answer": "Summary: ok [RUN-006]",
            "grounded": True, "cited": ["RUN-006"], "seconds": 10.0, "top_cosine": 0.80,
            "path": ["CLASSIFY", "PLAN", "RETRIEVE", "VERIFY", "SYNTHESIZE", "DONE"]}
    return {**base, **overrides}


def test_exam_file_loads_all_11_items_with_valid_groups():
    items = load_exam()
    assert len(items) == 11
    assert len({i["id"] for i in items}) == 11


def test_internal_passes_without_web_and_fails_if_web_was_used():
    item = {"id": "w01", "group": "internal", "expect": "internal", "docs": [], "request": "r"}
    assert grade(item, _out())["passed"] is True
    web_path = ["CLASSIFY", "PLAN", "RETRIEVE", "VERIFY", "SEARCH", "VERIFY", "SYNTHESIZE", "DONE"]
    assert grade(item, _out(path=web_path))["passed"] is False


def test_web_requires_search_citation_warning_and_links():
    item = {"id": "w03", "group": "web", "expect": "web", "docs": [], "request": "r"}
    web_path = ["CLASSIFY", "PLAN", "RETRIEVE", "VERIFY", "SEARCH", "VERIFY", "SYNTHESIZE", "DONE"]
    good = _out(path=web_path, cited=["WEB-1"],
                answer=f"{WEB_WARNING}\n\nSummary: 502 [WEB-1]\n\nWeb sources:\n[WEB-1] https://a.example")
    assert grade(item, good)["passed"] is True
    assert grade(item, {**good, "answer": "Summary: 502 [WEB-1]"})["passed"] is False   # missing warning + links
    assert grade(item, {**good, "cited": ["INC-001"]})["passed"] is False               # cited internal, not web


def test_dont_know_and_blocked_plain_question():
    refuse = {"id": "w09", "group": "refuse", "expect": "dont_know", "docs": [], "request": "r"}
    blocked = {"id": "w10", "group": "blocked", "expect": "dont_know_no_web", "docs": [], "request": "r"}
    web_path = ["CLASSIFY", "PLAN", "RETRIEVE", "VERIFY", "SEARCH", "VERIFY", "SYNTHESIZE", "DONE"]
    assert grade(refuse, _out(path=web_path, answer=DONT_KNOW, cited=[]))["passed"] is True
    assert grade(blocked, _out(answer=DONT_KNOW, cited=[]))["passed"] is True
    assert grade(blocked, _out(path=web_path, answer=DONT_KNOW, cited=[]))["passed"] is False


def test_web_down_passes_when_note_is_present():
    item = {"id": "w11", "group": "web_down", "expect": "web_down", "docs": [], "request": "r"}
    web_path = ["CLASSIFY", "PLAN", "RETRIEVE", "VERIFY", "SEARCH", "VERIFY", "SYNTHESIZE", "DONE"]
    assert grade(item, _out(path=web_path, answer=f"{DONT_KNOW}\n\n{WEB_DOWN}", cited=[]))["passed"] is True
    assert grade(item, _out(path=web_path, answer=DONT_KNOW, cited=[]))["passed"] is False


def test_summarise_counts_groups_and_all():
    rows = [
        {"id": "w01", "group": "internal", "passed": True, "used_web": False, "seconds": 20.0},
        {"id": "w03", "group": "web", "passed": True, "used_web": True, "seconds": 100.0},
        {"id": "w06", "group": "trap", "passed": False, "used_web": False, "seconds": 40.0},
    ]
    s = summarise(rows)
    assert s["ALL"] == {"n": 3, "passed": 2, "used_web": 1, "median_s": 40.0}
    assert s["trap"]["passed"] == 0
