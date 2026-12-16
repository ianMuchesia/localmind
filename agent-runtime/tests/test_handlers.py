"""The real workers with FAKE tools (no Ollama, no RAG index): checks the path each kind of request takes."""

import pytest

from state_machine.engine import Engine
from state_machine.handlers import CLASSIFY_PROMPT, DONT_KNOW, Tools, make_handlers
from state_machine.states import Run, State

REDIS = [("RUN-017", 0.81, "Drain traffic, then restart Redis one node at a time.")]


class FakeLLM:
    """Answers CLASSIFY with a fixed word, everything else with a fixed answer. Remembers every call."""

    def __init__(self, task: str = "question", answer: str = "Restart one node at a time [RUN-017].") -> None:
        self.task, self.answer, self.calls = task, answer, []

    def __call__(self, system: str, user: str) -> str:
        self.calls.append(system)
        return self.task if system == CLASSIFY_PROMPT else self.answer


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
    run = go(Tools(llm, lambda q: (0.50, REDIS), search=lambda q: web), "Investigate failing PartnerNet top-ups")
    assert states(run) == ["CLASSIFY", "PLAN", "RETRIEVE", "VERIFY", "SEARCH", "VERIFY", "SYNTHESIZE", "DONE"]
    assert run.data["evidence"] == web               # off-topic docs were dropped, web kept
    assert run.data["cited"] == ["WEB-1"]
    assert "Likely cause" in llm.calls[-1]           # investigation gets the report format


def test_investigation_cannot_search_while_search_is_not_built():
    run = go(Tools(FakeLLM(task="investigation"), lambda q: (0.50, REDIS)), "Investigate failing PartnerNet top-ups")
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
    llm = FakeLLM(task="investigation")
    run = go(Tools(llm, lambda q: (0.81, REDIS)), "Something is broken, fix it")
    assert states(run) == ["CLASSIFY", "NEEDS_INPUT"]
    assert run.data["task"] == "vague" and run.data["names"] == []
    assert llm.calls == [CLASSIFY_PROMPT]                          # catalogue check is code: no extra LLM call


def test_investigation_that_names_a_system_goes_on():
    run = go(Tools(FakeLLM(task="investigation", answer="Secret rotated [RUN-017]."), lambda q: (0.81, REDIS)),
             "Investigate why PartnerNet callbacks fail with KP-4012")
    assert run.data["task"] == "investigation" and run.state == State.DONE
    assert run.data["names"] == ["PartnerNet", "KP-4012"]
    assert "names PartnerNet, KP-4012" in run.trace[0 + 1].reason   # CLASSIFY -> PLAN line


def test_questions_skip_the_catalogue_check():
    run = go(Tools(FakeLLM(), lambda q: (0.81, REDIS)))
    assert "names" not in run.data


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


# --- extract-then-decide: the model copies details into JSON, code decides specific vs vague ---

def json_llm(details: dict):
    seen = []

    def call(system, user, schema):
        seen.append(schema)
        return details
    call.seen = seen
    return call


def test_extracted_component_makes_it_specific():
    tools = Tools(FakeLLM(task="investigation", answer="Fix it [RUN-017]."), lambda q: (0.81, REDIS),
                  llm_json=json_llm({"system": "TillBridge callback", "error": None, "symptom": "duplicates", "scope": None}))
    run = go(tools, "duplicates from the TillBridge callback")
    assert run.data["task"] == "investigation"
    assert run.data["details"] == {"system": "TillBridge callback", "symptom": "duplicates"}


def test_symptom_with_scope_is_specific_but_symptom_alone_is_vague():
    scoped = {"system": None, "error": None, "symptom": "can't withdraw", "scope": "26 users since 16:00"}
    run = go(Tools(FakeLLM(task="investigation"), lambda q: (0.81, REDIS), llm_json=json_llm(scoped)),
             "we can't withdraw, 26 users since 16:00")
    assert run.data["task"] == "investigation"
    alone = {"system": "null", "error": "None", "symptom": "not working", "scope": ""}   # null written as words
    run = go(Tools(FakeLLM(task="investigation"), lambda q: (0.81, REDIS), llm_json=json_llm(alone)),
             "it is not working")
    assert run.state == State.NEEDS_INPUT and run.data["details"] == {"symptom": "not working"}


def test_every_request_is_extracted_and_no_one_word_call():
    llm, fake = FakeLLM(), json_llm({})
    run = go(Tools(llm, lambda q: (0.81, REDIS), llm_json=fake))
    assert fake.seen[0]["required"] == ["system", "error", "symptom", "scope"]
    assert CLASSIFY_PROMPT not in llm.calls                         # qwen no longer picks a word
    assert run.data["task"] == "question"                           # nothing wrong -> question


def test_problem_without_detail_is_vague_and_how_to_is_a_question():
    vague = {"system": None, "error": None, "symptom": "not working", "scope": None}
    run = go(Tools(FakeLLM(), lambda q: (0.81, REDIS), llm_json=json_llm(vague)), "cashout not working")
    assert run.state == State.NEEDS_INPUT
    how_to = {"system": None, "error": None, "symptom": None, "scope": None}
    run = go(Tools(FakeLLM(), lambda q: (0.81, REDIS), llm_json=json_llm(how_to)), "How do I restart Redis?")
    assert run.data["task"] == "question"


def test_invented_details_do_not_count():
    made_up = {"system": "the app", "error": None, "symptom": "Something is broken", "scope": None}
    run = go(Tools(FakeLLM(task="investigation"), lambda q: (0.81, REDIS), llm_json=json_llm(made_up)),
             "Something is broken, fix it")
    assert run.state == State.NEEDS_INPUT
    assert run.data["invented"] == {"system": "the app"}           # not in the request -> dropped
    assert run.data["details"] == {"symptom": "Something is broken"}


def test_copied_counts_words_not_one_exact_piece():
    from state_machine.handlers import copied
    req = "all requests from the west region have been stuck at pending since lunch"
    assert copied("west region stuck at pending", req)                 # shortened, all words there
    assert not copied("the app", "Something is broken, fix it")         # 'app' not in the request
    assert not copied("happy", "what happened")                         # whole words only


def test_system_alone_is_not_an_investigation():
    """Known weakness: with no symptom extracted, 'a problem on KopaSwitch' counts as 'nothing wrong' -> question.
    It goes to RETRIEVE (the gate decides) instead of asking back."""
    only_system = {"system": "KopaSwitch", "error": None, "symptom": None, "scope": None}
    run = go(Tools(FakeLLM(), lambda q: (0.81, REDIS), llm_json=json_llm(only_system)),
             "we have a problem on KopaSwitch, please look into it")
    assert run.data["task"] == "question"


def test_error_alone_or_symptom_with_system_is_specific():
    from state_machine.handlers import is_specific
    assert is_specific({"error": "WLT-409"})
    assert is_specific({"system": "PesaLinker", "symptom": "acting weird"})
    assert is_specific({"symptom": "can't withdraw", "scope": "26 users"})
    assert not is_specific({"system": "KopaSwitch"})
    assert not is_specific({"symptom": "not working"})
