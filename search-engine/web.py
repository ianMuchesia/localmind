import sys

from extraction.page import PageError, download
from extraction.text import to_text
from search_adapter.search import SearchError, for_the_model, for_the_user, search

PAGES_TO_OPEN = 2


def search_and_read(question: str) -> list[dict]:
    """Search, then open the first 2 pages that work. The others keep their preview."""
    results = search(question)
    opened = 0
    for r in results:
        r["opened"] = False
        if opened == PAGES_TO_OPEN:
            continue
        try:
            text = to_text(download(r["url"]))
        except PageError as problem:
            r["problem"] = str(problem)
            continue
        if text:
            r["text"], r["opened"] = text, True
            opened += 1
    return results


if __name__ == "__main__":
    try:
        results = search_and_read(sys.argv[1])
    except SearchError as problem:
        sys.exit(f"SEARCH FAILED: {problem}")
    for n, r in enumerate(results, 1):
        print(f"[{n}] {'PAGE   ' if r['opened'] else 'preview'} {len(r['text']):5} characters  {r['site']}  {r.get('problem', '')}")
    print("\nThe model gets", len(for_the_model(results)), "characters\n")
    print(for_the_user(results))
