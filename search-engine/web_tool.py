"""Web search for our agent: search, read 2 pages, keep the best parts. The model gets text, the user gets links."""
import sys

from best_parts import best_parts
from web import search_and_read


def web_search(request: str) -> tuple[list[tuple[str, float, str]], dict[str, str]]:
    """(id, score, text) for the model, and id -> link for the user. Both empty = nothing useful on the web.

    Raises SearchError when the search itself did not work."""
    found, links = [], {}
    for n, r in enumerate(best_parts(request, search_and_read(request)), 1):
        web_id = f"WEB-{n}"
        found.append((web_id, r["score"], f"{r['title']} ({r['site']})\n{r['text']}"))
        links[web_id] = r["url"]
    return found, links


if __name__ == "__main__":
    found, links = web_search(sys.argv[1])
    for web_id, score, text in found:
        print(web_id, score, len(text), "characters", links[web_id])
