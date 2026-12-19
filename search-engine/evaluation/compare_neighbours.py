"""Do the commands reach the model? Same saved pages, different ways to choose the pieces.

Run from search-engine/: python -m evaluation.compare_neighbours     (needs SearXNG the first time, and Ollama)
"""
import json
import urllib.request
from pathlib import Path

import best_parts as b
from search_adapter.search import for_the_model
from web import search_and_read

PAGES = Path(__file__).parent / "pages.json"        # not in git: text of other people's websites

QUESTIONS = [
    "how to check postgresql replication lag query",
    "how to find which process uses a port on linux",
    "how to see kubernetes pod logs of a crashed container",
    "git undo last commit but keep changes",
    "kafka consumer lag how to check",
    "linux disk full how to find large files",
    "how to rollback a helm release",
    "postgres find long running queries and stop them",
]


def code_blocks(text: str) -> list[str]:
    return [part.strip() for part in text.split("```")[1::2] if part.strip()]


def tokens(text: str) -> int:
    """How many tokens the model really reads (Ollama counts them)."""
    body = json.dumps({"model": "qwen2.5:3b", "prompt": text, "raw": True, "stream": False,
                       "options": {"num_predict": 1, "num_ctx": 8192}}).encode()
    with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11434/api/generate", data=body), timeout=300) as r:
        return json.loads(r.read())["prompt_eval_count"]


def near_the_best(question: str, results: list[dict]) -> set[str]:
    """The commands that belong to the 5 best pieces: inside them, or in the piece right before or after."""
    pieces = [(n, t) for n, r in enumerate(results) for t in b.cut(r["text"])]
    scores = b.embed([t for _, t in pieces], "document") @ b.embed([question], "query")[0]
    near = {j for i in scores.argsort()[::-1][:5] for j in b.with_neighbours(int(i), pieces, "code")}
    return {c for j in near for c in code_blocks(pieces[j][1])}


def embed_once(real_embed):
    """The same texts are embedded once: the pages do not change between the versions."""
    done = {}

    def embed(texts, kind):
        key = (kind, *texts)
        if key not in done:
            done[key] = real_embed(texts, kind)
        return done[key]
    return embed


if __name__ == "__main__":
    b.embed = embed_once(b.embed)
    if not PAGES.exists():
        PAGES.write_text(json.dumps({q: search_and_read(q) for q in QUESTIONS}, ensure_ascii=False), encoding="utf-8")
    saved = json.loads(PAGES.read_text(encoding="utf-8"))
    wanted = {q: near_the_best(q, saved[q]) for q in QUESTIONS}
    print("commands wanted:", {q[:30]: len(w) for q, w in wanted.items()})
    table = []
    for room in (5000, 7000):
        for which in ("none", "all", "code"):
            got = sites = 0
            texts, per_question = [], {}
            for q in QUESTIONS:
                kept = b.best_parts(q, saved[q], room=room, neighbours=which)
                text = for_the_model(kept)
                here = sum(c in text for c in wanted[q])
                per_question[q] = [here, len(wanted[q])]
                got, sites = got + here, sites + len(kept)
                texts.append(text)
            row = {"room": room, "neighbours": which, "commands": got, "of": sum(map(len, wanted.values())),
                   "sites": sites, "most_characters": max(map(len, texts)), "each": per_question}
            if which == "code":
                row["tokens_of_longest"] = tokens(max(texts, key=len))
            table.append(row)
            print({k: v for k, v in row.items() if k != "each"}, [v[0] for v in per_question.values()], flush=True)
    (Path(__file__).parent / "neighbours.json").write_text(json.dumps(table, indent=1), encoding="utf-8")
