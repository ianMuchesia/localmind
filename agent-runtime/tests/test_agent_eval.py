"""The exam grader: checks the grading rules with hand-made outcomes (no agent, no LLM)."""

from evaluation.agent_eval import grade, load_exam, summarise

Q = {"id": "a01", "request": "restart Redis?", "task": "question", "expect": "answer", "docs": ["RUN-017"]}
V = {"id": "c01", "request": "something broke", "task": "vague", "expect": "ask_back", "docs": []}
D = {"id": "d01", "request": "dark mode?", "task": "question", "expect": "dont_know", "docs": []}


def out(**kw):
    base = {"state": "DONE", "task": "question", "answer": "Do X [RUN-017].", "grounded": True,
            "cited": ["RUN-017"], "seconds": 1.0}
    return {**base, **kw}


def test_exam_file_is_valid():
    items = load_exam()
    assert len(items) == 31
    assert len({i["id"] for i in items}) == 31
    for i in items:
        assert i["expect"] in ("answer", "ask_back", "dont_know")
        assert bool(i["docs"]) == (i["expect"] == "answer")


def test_good_answer_passes():
    assert grade(Q, out())["passed"]


def test_answer_citing_the_wrong_doc_fails():
    r = grade(Q, out(cited=["INC-002"]))
    assert not r["passed"] and not r["right_doc"]


def test_not_grounded_answer_fails_even_with_right_doc():
    assert not grade(Q, out(grounded=False))["passed"]


def test_dont_know_on_an_answerable_question_fails():
    assert not grade(Q, out(answer="I don't know based on the documents.", cited=[]))["passed"]


def test_vague_passes_only_when_it_asks_back():
    assert grade(V, out(state="NEEDS_INPUT", task="vague", answer="", cited=[]))["passed"]
    r = grade(V, out(task="investigation"))
    assert not r["passed"] and not r["task_ok"]
    assert r["want_task"] == "vague" and r["task"] == "investigation"   # report shows both


def test_not_in_docs_passes_with_dont_know_whatever_the_task():
    r = grade(D, out(task="investigation", answer="I don't know based on the documents.", cited=[]))
    assert r["passed"] and r["task_ok"]
    assert not grade(D, out())["passed"]


def test_summary_counts_per_group():
    rows = [grade(Q, out()), grade(V, out(task="investigation")), grade(D, out(answer="I don't know."))]
    s = summarise(rows)
    assert s["ALL"]["n"] == 3 and s["ALL"]["passed"] == 2
    assert s["vague"]["passed"] == 0 and s["questions"]["task_ok"] == 1
