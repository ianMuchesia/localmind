import json
import sys
import urllib.parse
import urllib.request

SEARXNG = "http://127.0.0.1:8890/search"


class SearchError(Exception):
    """The search did not work. This is different from: it worked, but found nothing."""


def ask_searxng(question: str) -> list[dict]:
    """Send the question to our SearXNG and return its raw results."""
    address = SEARXNG + "?" + urllib.parse.urlencode({"q": question, "format": "json"})
    try:
        with urllib.request.urlopen(address, timeout=20) as reply:
            data = json.load(reply)
    except (OSError, ValueError) as problem:
        raise SearchError(f"SearXNG did not answer: {problem}") from problem
    if not data["results"] and data["unresponsive_engines"]:
        raise SearchError(f"no search engine answered: {data['unresponsive_engines']}")
    return data["results"]

def clean(raw: dict) -> dict:
    """Keep only the things our agent needs."""
    return {
        "title": raw.get("title") or "",
        "url": raw["url"],
        "text": raw.get("content") or "",
        "found_by": raw.get("engines") or [],
        "site": urllib.parse.urlparse(raw["url"]).netloc.removeprefix("www."),
    }
    
    
    
def for_the_model(results: list[dict]) -> str:
    """The text we give the model. Each result has a number, so the model can write [1] after a fact."""
    return "\n\n".join(f"[{n}] {r['title']} ({r['site']})\n{r['text']}" for n, r in enumerate(results, 1))


def for_the_user(results: list[dict]) -> str:
    """The list under the answer. The same numbers, with the link to open."""
    return "\n".join(f"[{n}] {r['site']} - {r['url']}" for n, r in enumerate(results, 1))


def search(question: str, limit: int = 5) -> list[dict]:
    """The one function our agent will call."""
    return [clean(raw) for raw in ask_searxng(question)[:limit]]


if __name__ == "__main__":
    try:
        best = search(sys.argv[1])
    except SearchError as problem:
        sys.exit(f"SEARCH FAILED: {problem}")
    print("--- FOR THE MODEL ---\n" + for_the_model(best))
    print("\n--- FOR THE USER ---\n" + for_the_user(best))