"""Search + read: always open the first 2 pages that work (no internet)."""

import web
from extraction.page import PageError


def run(monkeypatch, pages: dict[str, str | None]) -> tuple[list[dict], list[str]]:
    """pages = {site: its HTML, or None if it does not open}."""
    tried = []

    def download(url):
        tried.append(url)
        if pages[url] is None:
            raise PageError("HTTP Error 403: Forbidden")
        return pages[url]
    monkeypatch.setattr(web, "search", lambda question: [{"url": u, "text": "preview"} for u in pages])
    monkeypatch.setattr(web, "download", download)
    return web.search_and_read("x"), tried


def test_stops_after_two_pages(monkeypatch):
    results, tried = run(monkeypatch, {"a": "<p>A</p>", "b": "<p>B</p>", "c": "<p>C</p>"})
    assert tried == ["a", "b"]
    assert [r["text"] for r in results] == ["A", "B", "preview"]


def test_a_broken_or_empty_page_keeps_its_preview_and_the_next_one_is_tried(monkeypatch):
    results, tried = run(monkeypatch, {"a": None, "b": "<script>only code</script>", "c": "<p>C</p>", "d": "<p>D</p>"})
    assert tried == ["a", "b", "c", "d"]
    assert [r["opened"] for r in results] == [False, False, True, True]
    assert results[0]["text"] == "preview" and "403" in results[0]["problem"]


def test_no_page_opens(monkeypatch):
    results, _ = run(monkeypatch, {"a": None, "b": None})
    assert [r["text"] for r in results] == ["preview", "preview"]
