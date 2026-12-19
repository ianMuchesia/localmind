"""Best cosine score for each question.

Run from search-engine/: python -m evaluation.measure_scores score_questions.json scores.json
"""
import json
import sys
import time
from pathlib import Path

from best_parts import best_parts
from search_adapter.search import SearchError
from web import search_and_read

HERE = Path(__file__).parent


def measure(kind: str, question: str) -> dict:
    try:
        best = best_parts(question, search_and_read(question), minimum=0)
    except SearchError as error:
        return {"kind": kind, "question": question, "error": str(error)}
    top = max(best, key=lambda r: r["score"], default=None)
    return {"kind": kind, "question": question, "score": top["score"] if top else None,
            "title": top["title"] if top else "", "url": top["url"] if top else "",
            "scores": [r["score"] for r in best]}


if __name__ == "__main__":
    rows = []
    for kind, questions in json.loads((HERE / sys.argv[1]).read_text(encoding="utf-8")).items():
        for question in questions:
            row = measure(kind, question)
            rows.append(row)
            print(kind.ljust(9), str(row.get("score", "ERROR")).ljust(6), question, " -> ",
                  row.get("title", row.get("error"))[:70], flush=True)
            time.sleep(3)                       # be polite to the search engines
    (HERE / sys.argv[2]).write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
