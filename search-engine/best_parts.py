import sys
from pathlib import Path

from search_adapter.search import for_the_model, for_the_user
from web import search_and_read

sys.path.insert(0, str(Path(__file__).parents[1] / "rag-engine"))   # our Phase 3 code
from rag.embeddings import embed  # noqa: E402

PIECE = 800        # characters in one piece
ROOM = 5000        # characters the model may get from the web
NEIGHBOURS = "code"   # an explanation and its command may be in 2 pieces (measured: evaluation/compare_neighbours.py)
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


def with_neighbours(i: int, pieces: list[tuple[int, str]], which: str) -> list[int]:
    """The piece itself, then the pieces next to it on the SAME page: an explanation and its command may be split."""
    near = [j for j in (i - 1, i + 1) if 0 <= j < len(pieces) and pieces[j][0] == pieces[i][0]]
    if which == "code":
        near = [j for j in near if "```" in pieces[j][1]]
    return [i] + (near if which != "none" else [])


def join(mine: list[int], pieces: list[tuple[int, str]]) -> str:
    """Put the chosen pieces of one page together. "..." shows where we left something out."""
    text = pieces[mine[0]][1]
    for before, i in zip(mine, mine[1:]):
        text += ("\n" if i == before + 1 else "\n...\n") + pieces[i][1]
    return text


def best_parts(question: str, results: list[dict], minimum: float = MIN_SCORE, room: int = ROOM,
               neighbours: str = NEIGHBOURS) -> list[dict]:
    """Keep the pieces closest to the question, until the room is full. [] = nothing useful on the web.

    neighbours: also take the piece before and after a chosen one: "none", "all", or "code" (only if it has code)."""
    pieces = [(n, text) for n, r in enumerate(results) for text in cut(r["text"])]
    if not pieces:
        return []
    scores = embed([text for _, text in pieces], "document") @ embed([question], "query")[0]
    if scores.max() < minimum:
        return []
    chosen, used = [], 0
    for i in scores.argsort()[::-1]:                       # best score first
        for j in with_neighbours(int(i), pieces, neighbours):
            if j not in chosen and used + len(pieces[j][1]) <= room:
                chosen.append(j)
                used += len(pieces[j][1])
    kept = []
    for n, r in enumerate(results):
        mine = [i for i in sorted(chosen) if pieces[i][0] == n]        # back in the order of the page
        if mine:
            kept.append({**r, "text": join(mine, pieces),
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
