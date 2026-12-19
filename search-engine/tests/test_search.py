"""The search adapter, with a fake SearXNG (no Docker, no internet)."""

import io
import json
import urllib.error

import pytest

from search_adapter import search as s

RAW = {"title": "Replication lag", "url": "https://www.percona.com/blog/lag/", "content": "Causes of lag",
       "engines": ["duckduckgo"], "score": 4.0, "template": "default.html"}


@pytest.fixture
def searxng(monkeypatch):
    """Call it with the reply SearXNG should give, or with an error. It returns the addresses that were opened."""
    def fake(results=(), failed=(), error=None, body=None):
        opened = []

        def urlopen(address, timeout):
            opened.append(address)
            if error:
                raise error
            return io.BytesIO(body or json.dumps({"results": list(results),
                                                  "unresponsive_engines": list(failed)}).encode())
        monkeypatch.setattr(s.urllib.request, "urlopen", urlopen)
        return opened
    return fake


def test_a_result_keeps_only_what_we_need(searxng):
    opened = searxng([RAW])
    assert s.search("lag & causes?") == [{"title": "Replication lag", "url": "https://www.percona.com/blog/lag/",
                                          "site": "percona.com", "text": "Causes of lag", "found_by": ["duckduckgo"]}]
    assert "q=lag+%26+causes%3F&format=json" in opened[0]          # & and ? must not break the address


def test_a_result_without_text_does_not_crash(searxng):
    searxng([{"url": "https://redis.io/x", "title": None, "content": None}])
    assert s.search("x")[0]["text"] == ""


def test_the_limit(searxng):
    searxng([RAW] * 9)
    assert len(s.search("x")) == 5 and len(s.search("x", limit=2)) == 2


def test_model_and_user_see_the_same_numbers():
    results = [s.clean(RAW), s.clean({**RAW, "url": "https://redis.io/docs"})]
    assert "[2] Replication lag (redis.io)" in s.for_the_model(results)
    assert "https://" not in s.for_the_model(results)              # the model never gets links, so it cannot copy them wrong
    assert s.for_the_user(results).splitlines()[1] == "[2] redis.io - https://redis.io/docs"


def test_found_nothing_is_not_an_error(searxng):
    searxng([])
    assert s.search("x") == []


@pytest.mark.parametrize("problem", [
    {"error": urllib.error.URLError("refused")},                   # SearXNG is off
    {"error": TimeoutError()},                                     # too slow
    {"body": b"<html>not json</html>"},
    {"failed": [["duckduckgo", "timeout"]]},                       # SearXNG is on, but nobody answered it
])
def test_could_not_search_is_an_error(searxng, problem):
    searxng(**problem)
    with pytest.raises(s.SearchError):
        s.search("x")


def test_one_slow_engine_is_fine_when_others_answer(searxng):
    searxng([RAW], failed=[["google cse", "timeout"]])
    assert len(s.search("x")) == 1
