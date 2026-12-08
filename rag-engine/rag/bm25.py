"""Keyword search (BM25). 'KP-4021' -> words 'kp' + '4021'; '4021' is rare, so it weighs a lot.

Same maths as my kenya-tax-assistant bm25.py, shorter (Counter does the counting).
"""

from __future__ import annotations

import math
import re
from collections import Counter

K1 = 1.5    # how fast extra repeats of a word stop helping
B = 0.75    # how much long chunks are pushed down (0 = not at all, 1 = fully)
_WORD = re.compile(r"[a-z0-9]+")

# NLTK's standard English stop-word list (minus the apostrophe forms: our tokenizer splits on "'").
# Taken as-is, NOT tuned to our gold questions - that would be cheating the test.
STOPWORDS = frozenset("""
i me my myself we our ours ourselves you your yours yourself yourselves he him his himself
she her hers herself it its itself they them their theirs themselves what which who whom
this that these those am is are was were be been being have has had having do does did
doing a an the and but if or because as until while of at by for with about against
between into through during before after above below to from up down in out on off over
under again further then once here there when where why how all any both each few more
most other some such no nor not only own same so than too very s t can will just don
should now d ll m o re ve y ain aren couldn didn doesn hadn hasn haven isn ma mightn
mustn needn shan shouldn wasn weren won wouldn
""".split())


def tokenize(text: str) -> list[str]:
    """'What does error KP-4021 mean?' -> ['error', 'kp', '4021', 'mean']  (stop words dropped)"""
    return [w for w in _WORD.findall(text.lower()) if w not in STOPWORDS]


class BM25:
    def __init__(self, texts: list[str], k1: float = K1, b: float = B) -> None:
        self.k1, self.b = k1, b
        self.counts = [Counter(tokenize(t)) for t in texts]          # word -> times, per chunk
        self.lengths = [sum(c.values()) for c in self.counts]         # words per chunk
        self.avg_len = sum(self.lengths) / len(self.lengths) if self.lengths else 0.0
        in_chunks = Counter(w for c in self.counts for w in c)        # word -> how many chunks have it
        n = len(texts)
        self.idf = {w: math.log(1 + (n - d + 0.5) / (d + 0.5)) for w, d in in_chunks.items()}

    def score(self, words: list[str], i: int) -> float:
        """One chunk vs the question words: sum of rarity x (diminishing) repeats, long chunks pushed down."""
        counts = self.counts[i]
        norm = self.k1 * (1 - self.b + self.b * self.lengths[i] / self.avg_len)
        total = 0.0
        for w in words:
            tf = counts.get(w, 0)
            if tf:
                total += self.idf[w] * tf * (self.k1 + 1) / (tf + norm)
        return total

    def top_k(self, question: str, k: int) -> list[tuple[int, float]]:
        """(chunk index, score) of the best k chunks that share at least one word with the question."""
        words = tokenize(question)
        scored = [(i, self.score(words, i)) for i in range(len(self.counts))]
        scored = [s for s in scored if s[1] > 0]
        scored.sort(key=lambda s: s[1], reverse=True)
        return scored[:k]