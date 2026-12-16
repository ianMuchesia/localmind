"""The real workers with FAKE tools (no Ollama, no RAG index): checks the path each kind of request takes."""

import pytest

from state_machine.engine import Engine
from state_machine.handlers import CLASSIFY_PROMPT, DONT_KNOW, SPECIFIC_PROMPT, Tools, make_handlers
from state_machine.states import Run, State

REDIS = [("RUN-017", 0.81, "Drain traffic, then restart Redis one node at a time.")]


class FakeLLM:
    """Answers CLASSIFY with a fixed word, "names a system?" with yes/no, everything else with a fixed answer."""

    def __init__(self, task: str = "question", answer: str = "Restart one node at a time [RUN-017].",
                 specific: str = "Yes.") -> None:
        self.task, self.answer, self.specific, self.calls = task, answer, specific, []

    def __call__(self, system: str, user: str) -> str:
        self.calls.append(system)
        if system == CLASSIFY_PROMPT:
            return self.task
        return self.specific if system == SPECIFIC_PROMPT else self.answer


def states(run: Run) -> list[str]:
    return [s.to_state.value for s in run.trace]


def go(tools: Tools, request: str = "How do I restart Redis?") -> Run:
    return Engine(make_handlers(tools), timeout_s=5).run(request)


def test_question_with_good_docs_is_answered_with_citations():
    llm = FakeLLM()
    run = go(Tools(llm, lambda q: (0.81, REDIS)))
    assert states(run) == ["CLASSIFY", "PLAN", "RETRIEVE", "VERIFY", "SYNTHESIZE", "DONE"]
    assert run.data["task"] == "question"
    assert run.data["allowed_tools"] == ["retrieve"]
    assert run.data["cited"] == ["RUN-017"] and run.data["fake_citations"] == []
    assert len(llm.calls) == 2                       # classify + answer, nothing else


def test_odd_classify_reply_falls_back_to_question():
    run = go(Tools(FakeLLM(task="Sure! Let me think about it..."), lambda q: (0.81, REDIS)))
    assert run.data["task"] == "question"


def test_off_topic_question_says_dont_know_without_a_second_llm_call():
    llm = FakeLLM()
    run = go(Tools(llm, lambda q: (0.60, REDIS)), "Do you have dark mode?")
    assert run.state == State.DONE
    assert run.data["answer"] == DONT_KNOW
    assert len(llm.calls) == 1                       # only classify
    assert "SEARCH" not in states(run)               # a question may not search


def test_investigation_without_docs_tries_web_search_then_answers():
    web = [("WEB-1", 1.0, "Provider status page: card API outage since 09:00.")]
    llm = FakeLLM(task="investigation", answer="Summary: provider outage [WEB-1].")
    run = go(Tools(llm, lambda q: (0.50, REDIS), search=lambda q: web), "Investigate failing payments")
    assert states(run) == ["CLASSIFY", "PLAN", "RETRIEVE", "VERIFY", "SEARCH", "VERIFY", "SYNTHESIZE", "DONE"]
    assert run.data["evidence"] == web               # off-topic docs were dropped, web kept
    assert run.data["cited"] == ["WEB-1"]
    assert "Likely cause" in llm.calls[-1]           # investigation gets the report format


def test_investigation_cannot_search_while_search_is_not_built():
    run = go(Tools(FakeLLM(task="investigation"), lambda q: (0.50, REDIS)), "Investigate failing payments")
    assert run.data["allowed_tools"] == ["retrieve"]
    assert "SEARCH" not in states(run)
    assert run.data["answer"] == DONT_KNOW


def test_made_up_citation_is_flagged():
    run = go(Tools(FakeLLM(answer="Restart it [RUN-017][POL-999]."), lambda q: (0.81, REDIS)))
    assert run.data["fake_citations"] == ["POL-999"]
    assert "MADE-UP" in run.trace[-1].reason


def test_answer_with_no_citations_is_not_grounded():
    run = go(Tools(FakeLLM(answer="Summary: the replica was slow."), lambda q: (0.70, REDIS)))
    assert run.state == State.DONE
    assert run.data["grounded"] is False
    assert "NOT GROUNDED" in run.trace[-1].reason


def test_made_up_citation_is_not_grounded_either():
    run = go(Tools(FakeLLM(answer="Restart it [POL-999]."), lambda q: (0.81, REDIS)))
    assert run.data["grounded"] is False


def test_good_answer_and_dont_know_are_grounded():
    assert go(Tools(FakeLLM(), lambda q: (0.81, REDIS))).data["grounded"] is True
    assert go(Tools(FakeLLM(answer=DONT_KNOW), lambda q: (0.81, REDIS))).data["grounded"] is True
    assert go(Tools(FakeLLM(), lambda q: (0.50, REDIS))).data["grounded"] is True   # gate said don't know


def test_retrieve_trace_lists_the_doc_ids():
    found = REDIS + [("INC-002", 0.75, "..."), ("RUN-017", 0.70, "second chunk, same doc")]
    run = go(Tools(FakeLLM(), lambda q: (0.81, found)))
    retrieve_step = next(s for s in run.trace if s.from_state == State.RETRIEVE)
    assert "3 chunks from RUN-017, INC-002," in retrieve_step.reason


def test_vague_request_asks_back_and_stops():
    llm = FakeLLM(task="vague")
    calls_to_rag = []
    run = go(Tools(llm, lambda q: calls_to_rag.append(q) or (0.81, REDIS)), "Investigate failing payments")
    assert states(run) == ["CLASSIFY", "NEEDS_INPUT"]
    assert run.finished
    assert "which system" in run.data["ask_back"]
    assert "answer" not in run.data
    assert len(llm.calls) == 1 and calls_to_rag == []   # no RAG, no answer call: nothing guessed


def test_investigation_that_names_nothing_becomes_vague():
    llm = FakeLLM(task="investigation", specific="No.")
    run = go(Tools(llm, lambda q: (0.81, REDIS)), "Something is broken, fix it")
    assert states(run) == ["CLASSIFY", "NEEDS_INPUT"]
    assert run.data["task"] == "vague"
    assert llm.calls == [CLASSIFY_PROMPT, SPECIFIC_PROMPT]      # 2 short calls, no report


def test_investigation_that_names_a_system_goes_on():
    run = go(Tools(FakeLLM(task="investigation", specific="Yes, PartnerNet."), lambda q: (0.81, REDIS)))
    assert run.data["task"] == "investigation" and run.state == State.DONE


def test_odd_yes_no_reply_does_not_block_the_investigation():
    run = go(Tools(FakeLLM(task="investigation", specific="It mentions callbacks"), lambda q: (0.81, REDIS)))
    assert run.data["task"] == "investigation"


def test_questions_skip_the_yes_no_check():
    llm = FakeLLM()
    go(Tools(llm, lambda q: (0.81, REDIS)))
    assert SPECIFIC_PROMPT not in llm.calls


def test_search_without_permission_is_refused():
    handlers = make_handlers(Tools(FakeLLM(), lambda q: (0.81, REDIS), search=lambda q: []))
    run = Run("How do I restart Redis?")
    run.data["allowed_tools"] = ["retrieve"]
    with pytest.raises(PermissionError):
        handlers[State.SEARCH](run)


def test_rag_down_fails_the_run_with_the_reason():
    def down(q):
        raise ConnectionError("Ollama not reachable")

    run = go(Tools(FakeLLM(), down))
    assert run.state == State.FAILED
    assert "RETRIEVE raised ConnectionError: Ollama not reachable" in run.trace[-1].reason
