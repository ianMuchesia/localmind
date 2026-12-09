"""Answer grading against the gold set, with hand-made answers (no LLM)."""

from rag.answer_eval import grade, summarise
from rag.generate import DONT_KNOW, Answer

Q35 = {"id": "q35", "category": "contradiction", "question": "Mark a top-up by hand?",
       "relevant": ["POL-002"], "avoid": ["SUP-007"]}
Q48 = {"id": "q48", "category": "missing", "question": "Dark mode?", "relevant": [], "avoid": []}


def test_correct_citation():
    r = grade(Q35, Answer("No [POL-002].", ["POL-002", "DB-001"], ["POL-002"]))
    assert r["cites_relevant"] and not r["cites_avoid"] and not r["dont_know"]


def test_avoided_doc_and_made_up_citation_are_flagged():
    r = grade(Q35, Answer("Yes [SUP-007] [RUN-099].", ["SUP-007"], ["SUP-007", "RUN-099"], ["RUN-099"]))
    assert r["cites_avoid"] and not r["cites_relevant"]
    assert r["fake_citations"] == ["RUN-099"]


def test_dont_know_detected_case_insensitive():
    assert grade(Q48, Answer(DONT_KNOW, [], refused_by_gate=True))["dont_know"]
    assert grade(Q48, Answer("I DON'T KNOW, sorry.", []))["dont_know"]


def test_summary_counts():
    rows = [grade(Q35, Answer("No [POL-002].", ["POL-002"], ["POL-002"], llm_s=2.0, tokens_per_s=60)),
            grade(Q35, Answer("No, by policy.", ["POL-002"], llm_s=4.0, tokens_per_s=40)),   # no citation
            grade(Q48, Answer(DONT_KNOW, [], refused_by_gate=True)),
            grade(Q48, Answer(DONT_KNOW, [], llm_s=1.0, tokens_per_s=50))]
    s = summarise(rows)
    assert s["answerable"] == 2 and s["cites_relevant"] == 1 and s["answerable_no_citation"] == 1
    assert s["no_answer"] == 2 and s["no_answer_said_dont_know"] == 2 and s["no_answer_refused_by_gate"] == 1
    assert s["llm_calls"] == 3 and s["tokens_per_s_median"] == 50
