"""The workers: one handler per state. Each does its job, saves results in run.data and SUGGESTS the next state.

Tools (the LLM, our RAG search, web search) are passed in, not built here:
tests pass fakes, the real run passes Ollama + rag-engine.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from rag.generate import DONT_KNOW, MIN_COSINE, SYSTEM, check_citations

from .catalogue import named_systems
from .engine import Handler
from .states import Run, State

Found = list[tuple[str, float, str]]   # (id, score, text) - same shape as rag-engine search results

TASK_TYPES = ("vague", "investigation", "question")   # checked in this order
TOOLS_FOR = {                          # tool permissions: what each task type may use
    "question": {"retrieve"},
    "investigation": {"retrieve", "search"},
}



CLASSIFY_PROMPT = """Classify the request. Reply with ONE word only:
question - asks how something works, or what a rule or value is
investigation - asks to investigate a failure or incident, or to prepare a report, AND names the system, service or error
vague - asks to investigate or fix a problem but does NOT say which system, service or error"""

ASK_BACK = ("I need more details before I investigate: which system or integration is failing, "
            "what error or symptom do you see, and since when?")

REPORT = """For this request ignore the sentence limit and write a short report with these headings:
Summary, Likely cause, Next steps. Every fact still needs its [ID]."""


@dataclass
class Tools:
    llm: Callable[[str, str], str]                    # (system, user) -> reply text
    retrieve: Callable[[str], tuple[float, Found]]    # request -> (best cosine, top chunks)
    search: Callable[[str], Found] | None = None      # web search - Phase 5 (SearXNG); None = not built yet
    
    
    
def classify(run: Run, tools: Tools) -> tuple[State, str]:
    reply = tools.llm(CLASSIFY_PROMPT, run.request).strip().lower()
    task = next((t for t in TASK_TYPES if t in reply), "question")   # odd reply -> plain question
    if task == "investigation":                        # specific = names a system from our catalogue or an error code
        run.data["names"] = named_systems(run.request)  # plain code, no LLM (the 3B model said "no" to everything)
        if not run.data["names"]:
            task, reply = "vague", f"{reply} / names no known system or error"
    run.data["task"] = task
    if task == "vague":                                # don't guess: ask back, stop here
        run.data["ask_back"] = ASK_BACK
        return State.NEEDS_INPUT, f"request too vague, asked for details (LLM said {reply[:40]!r})"
    names = f", names {', '.join(run.data['names'])}" if run.data.get("names") else ""
    return State.PLAN, f"task type: {task} (LLM said {reply[:30]!r}){names}"


def plan(run: Run, tools: Tools) -> tuple[State, str]:
    allowed = set(TOOLS_FOR[run.data["task"]])
    if tools.search is None:
        allowed.discard("search")                      # can't use a tool that isn't built
    run.data["allowed_tools"] = sorted(allowed)
    return State.RETRIEVE, f"allowed tools: {', '.join(sorted(allowed))}"





def retrieve(run: Run, tools: Tools) -> tuple[State, str]:
    top, found = tools.retrieve(run.request)
    run.data["top_cosine"] = top
    run.data["found"] = found
    ids = ", ".join(dict.fromkeys(i for i, *_ in found))   # which docs, best first, no repeats
    return State.VERIFY, f"{len(found)} chunks from {ids}, best cosine {top:.3f}"


def search(run: Run, tools: Tools) -> tuple[State, str]:
    if "search" not in run.data["allowed_tools"] or tools.search is None:
        raise PermissionError("SEARCH is not allowed for this task")
    run.data["web"] = tools.search(run.request)
    return State.VERIFY, f"{len(run.data['web'])} web results"




def verify(run: Run, tools: Tools) -> tuple[State, str]:
    d = run.data
    top = d["top_cosine"]
    docs_ok = top >= MIN_COSINE                        # the Phase 3 gate: below it the docs are off-topic
    d["evidence"] = (d["found"] if docs_ok else []) + d.get("web", [])
    if d["evidence"]:
        return State.SYNTHESIZE, f"{len(d['evidence'])} pieces of evidence (best cosine {top:.3f})"
    if "search" in d["allowed_tools"] and "web" not in d:
        return State.SEARCH, f"best cosine {top:.3f} < {MIN_COSINE}: try web search"
    return State.SYNTHESIZE, f"best cosine {top:.3f} < {MIN_COSINE}, nothing else to try: say I don't know"





def synthesize(run: Run, tools: Tools) -> tuple[State, str]:
    d = run.data
    if not d["evidence"]:
        d["answer"], d["cited"], d["fake_citations"] = DONT_KNOW, [], []
        d["grounded"] = True                           # claims nothing, so nothing to back up
        return State.DONE, "no evidence: I don't know (no LLM call)"
    system = SYSTEM + ("\n\n" + REPORT if d["task"] == "investigation" else "")
    sources = "\n\n".join(f"[{i}]\n{text}" for i, _, text in d["evidence"])
    d["answer"] = tools.llm(system, f"SOURCES:\n\n{sources}\n\nREQUEST: {run.request}")
    given = list(dict.fromkeys(i for i, *_ in d["evidence"]))
    d["cited"], d["fake_citations"] = check_citations(d["answer"], given)
    # grounded = every claim can be traced to a source we gave: at least 1 citation, none made up
    said_dont_know = d["answer"].strip() == DONT_KNOW
    d["grounded"] = said_dont_know or (bool(d["cited"]) and not d["fake_citations"])
    fake = f", MADE-UP {d['fake_citations']}" if d["fake_citations"] else ""
    warn = "" if d["grounded"] else " - NOT GROUNDED, do not trust"
    return State.DONE, f"answer written, cites {d['cited']}{fake}{warn}"


def make_handlers(tools: Tools) -> dict[State, Handler]:
    """Give every worker the same toolbox. The engine only sees functions that take a Run."""
    steps = {State.CLASSIFY: classify, State.PLAN: plan, State.RETRIEVE: retrieve,
             State.SEARCH: search, State.VERIFY: verify, State.SYNTHESIZE: synthesize}
    return {state: (lambda run, f=f: f(run, tools)) for state, f in steps.items()}