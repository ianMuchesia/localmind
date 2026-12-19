import sys
from pathlib import Path

from search_adapter.search import for_the_model, for_the_user
from web import search_and_read

sys.path.insert(0, str(Path(__file__).parents[1] / "rag-engine"))   # our Phase 3 code
from rag.embeddings import embed  # noqa: E402

PIECE = 800        # characters in one piece
ROOM = 5000        # characters the model may get from the web
MIN_SCORE = 0.72   # below this, nothing on the web is about the question (measured: evaluation/scores.json)


def cut(text: str) -> list[str]:
    """Cut a page into pieces of whole lines. A code block is never cut, and it stays with the line before it."""
    blocks, in_code = [], False
    for line in text.splitlines():
        is_fence = line == "```"
        if blocks and (in_code or is_fence):
            blocks[-1] += "\n" + line
        else:
            blocks.append(line)
        if is_fence:
            in_code = not in_code
    pieces, piece = [], ""
    for block in blocks:
        if piece and len(piece) + len(block) > PIECE:
            pieces.append(piece)
            piece = ""
        piece += ("\n" if piece else "") + block
    return pieces + [piece] if piece else pieces


def best_parts(question: str, results: list[dict], minimum: float = MIN_SCORE) -> list[dict]:
    """Keep the pieces closest to the question, until the room is full. [] = nothing useful on the web."""
    pieces = [(n, text) for n, r in enumerate(results) for text in cut(r["text"])]
    if not pieces:
        return []
    scores = embed([text for _, text in pieces], "document") @ embed([question], "query")[0]
    if scores.max() < minimum:
        return []
    chosen, used = [], 0
    for i in scores.argsort()[::-1]:                       # best score first
        if used + len(pieces[i][1]) <= ROOM:
            chosen.append(int(i))
            used += len(pieces[i][1])
    kept = []
    for n, r in enumerate(results):
        mine = [i for i in sorted(chosen) if pieces[i][0] == n]        # back in the order of the page
        if mine:
            kept.append({**r, "text": "\n...\n".join(pieces[i][1] for i in mine),
                         "score": round(float(max(scores[i] for i in mine)), 3)})
    return kept


if __name__ == "__main__":
    question = sys.argv[1]
    results = search_and_read(question)
    best = best_parts(question, results)
    if not best:
        sys.exit("I found nothing useful on the web.")
    print("before:", len(for_the_model(results)), "characters,  after:", len(for_the_model(best)), "\n")
    print(for_the_model(best))
    print("\n" + for_the_user(best))
