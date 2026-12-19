# search-engine

Phase 5 — SearXNG, controlled extraction, search adapter

**Status:** 5.1 SearXNG, 5.2 search adapter and 5.3 page reading work (`cd searxng`, put SEARXNG_SECRET in `.env`, `docker compose up -d`, open http://127.0.0.1:8890). Search: `python search_adapter/search.py "your question"`. Tests: `python -m pytest`. Read a page: `python -m extraction.text "https://..."`. Next: join search and reading. See [PROGRESS.md](../PROGRESS.md).
