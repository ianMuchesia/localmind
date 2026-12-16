"""The workers: one handler per state. Each does its job, saves results in run.data and SUGGESTS the next state.

Tools (the LLM, our RAG search, web search) are passed in, not built here:
tests pass fakes, the real run passes Ollama + rag-engine.
"""

from __future__ import annotations

import re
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

EXTRACT_PROMPT = """Copy details from this request. Use only words that appear in the request; never guess.
Reply as JSON with these keys:
system: the specific service, integration, component, endpoint or platform that has the problem (null if none;
        the company name, "the app" or "the system" alone do not count)
error: an error code or quoted error message that is happening now (null if none)
symptom: what is going wrong right now (null if nothing is reported as wrong, e.g. a how-to question)
scope: who or how many are affected, or since when (null if not said)"""
DETAIL_KEYS = ("system", "error", "symptom", "scope")
EXTRACT_SCHEMA = {"type": "object", "required": list(DETAIL_KEYS),
                  "properties": {k: {"type": ["string", "null"]} for k in DETAIL_KEYS}}

REPORT = """For this request ignore the sentence limit and write a short report with these headings:
Summary, Likely cause, Next steps. Every fact still needs its [ID]."""


@dataclass
class Tools:
    llm: Callable[[str, str], str]                    # (system, user) -> reply text
    retrieve: Callable[[str], tuple[float, Found]]    # request -> (best cosine, top chunks)
    search: Callable[[str], Found] | None = None      # web search - Phase 5 (SearXNG); None = not built yet
    llm_json: Callable[[str, str, dict], dict] | None = None   # (system, user, schema) -> parsed JSON; None = use catalogue
    
    
    
def classify(run: Run, tools: Tools) -> tuple[State, str]:
    if tools.llm_json is not None:
        task, why = _classify_by_details(run, tools)
    else:
        task, why = _classify_by_word(run, tools)
    run.data["task"] = task
    if task == "vague":                                # don't guess: ask back, stop here
        run.data["ask_back"] = ASK_BACK
        return State.NEEDS_INPUT, f"request too vague, asked for details ({why})"
    return State.PLAN, f"task type: {task} ({why})"


def _classify_by_details(run: Run, tools: Tools) -> tuple[str, str]:
    """The model only COPIES details into JSON; code decides everything:
    nothing wrong (no symptom, no error) -> question;  wrong + enough detail -> investigation;  else vague."""
    got = tools.llm_json(EXTRACT_PROMPT, run.request, EXTRACT_SCHEMA)
    details = {k: v for k in DETAIL_KEYS if (v := _value(got.get(k)))}
    run.data["invented"] = {k: v for k, v in details.items() if not copied(v, run.request)}
    details = {k: v for k, v in details.items() if copied(v, run.request)}   # copied, not invented
    run.data["details"] = details
    if not (details.get("symptom") or details.get("error")):
        return "question", f"nothing reported as wrong, details {details}"
    return ("investigation" if is_specific(details) else "vague"), f"details {details}"


def _classify_by_word(run: Run, tools: Tools) -> tuple[str, str]:
    """Old way (kept for comparison): the LLM picks one word, the catalogue decides specific vs vague."""
    reply = tools.llm(CLASSIFY_PROMPT, run.request).strip().lower()
    task = next((t for t in TASK_TYPES if t in reply), "question")   # odd reply -> plain question
    if task == "investigation":
        run.data["names"] = named_systems(run.request)
        if not run.data["names"]:
            return "vague", f"LLM said {reply[:30]!r}, names no known system or error"
        return task, f"LLM said {reply[:30]!r}, names {', '.join(run.data['names'])}"
    return task, f"LLM said {reply[:30]!r}"


def _value(v: object) -> str:
    """The model sometimes writes null as a word: treat 'null', 'none', 'n/a' and '' as empty."""
    text = str(v or "").strip()
    return "" if text.lower() in ("", "null", "none", "n/a", "unknown") else text


_WORDS = re.compile(r"[a-z0-9_]+")
COPY_SHARE = 0.7   # at least 70% of a value's words must be in the request


def copied(value: str, request: str) -> bool:
    """Did the model copy this from the request? Word by word, so a shortened phrase still counts.
    'cashouts from west region stuck at pending' -> 7/7 words in the request -> copied.
    'the app' -> 'app' is not in the request -> 1/2 -> invented."""
    words = _WORDS.findall(value.lower())
    in_request = set(_WORDS.findall(request.lower()))
    return bool(words) and sum(w in in_request for w in words) / len(words) >= COPY_SHARE


def is_specific(details: dict[str, str]) -> bool:
    """We must know WHAT is wrong: an error, or a symptom with a where (system) or a who/when (scope).
    A system alone ('a problem on KopaSwitch') is not enough -> ask back."""
    symptom = details.get("symptom")
    return bool(details.get("error") or (symptom and (details.get("system") or details.get("scope"))))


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