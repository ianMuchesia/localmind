import codecs
import http.client
import sys
import urllib.request

from extraction.safe import opener

MAX_BYTES = 2_000_000      # about 2 MB
TIMEOUT = 10               # seconds


class PageError(Exception):
    """We could not read this page."""


def download(url: str) -> str:
    """Download one web page and return its HTML."""
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "localmind-reader/0.1"})
        with opener.open(request, timeout=TIMEOUT) as reply:
            kind = reply.headers.get_content_type()
            if kind != "text/html":
                raise PageError(f"not a web page: {kind}")
            body = reply.read(MAX_BYTES + 1)
            letters = codecs.lookup(reply.headers.get_content_charset() or "utf-8").name
    except (OSError, ValueError, LookupError, http.client.HTTPException) as problem:
        raise PageError(f"could not download: {problem}") from problem
    if len(body) > MAX_BYTES:
        raise PageError("the page is too big")
    return body.decode(letters, errors="replace")


if __name__ == "__main__":
    try:
        html = download(sys.argv[1])
    except PageError as problem:
        sys.exit(f"PAGE FAILED: {problem}")
    print(len(html), "characters of HTML\n")
    print(html[:600])
