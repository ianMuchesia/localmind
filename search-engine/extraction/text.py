import re
import sys
from html.parser import HTMLParser

from extraction.page import download

NOISE = {"head", "script", "style", "noscript", "svg", "button", "nav", "header", "footer", "aside", "template"}
NEW_LINE = {"p", "div", "li", "tr", "br", "h1", "h2", "h3", "h4"}
NO_END = {"br", "img", "input", "hr", "meta", "link", "source", "wbr", "col", "area", "embed", "track"}   # no closing tag
HIDDEN_STYLE = re.compile(r"display:none|visibility:hidden|opacity:0(\.0+)?(;|$)|font-size:0(\.0+)?(px|pt|em|rem|%)?(;|$)")


def is_hidden(attrs: list) -> bool:
    """Does the page hide this from people? Hidden text can carry instructions for an AI."""
    values = dict(attrs)
    style = re.sub(r"\s|!important", "", (values.get("style") or "").lower())
    return "hidden" in values or bool(HIDDEN_STYLE.search(style))


class Cleaner(HTMLParser):
    """Walks through the HTML and keeps only the text a person would read."""

    def __init__(self):
        super().__init__()
        self.kept = []
        self.inside_noise = 0
        self.inside_pre = False
        self.hidden_tag, self.hidden_depth = "", 0      # the hidden element we are in, and how deep

    def handle_starttag(self, tag, attrs):
        if self.hidden_depth:
            self.hidden_depth += tag == self.hidden_tag
            return
        if tag not in NO_END and is_hidden(attrs):
            self.hidden_tag, self.hidden_depth = tag, 1
            return
        if tag in NOISE:
            self.inside_noise += 1
        elif tag in NEW_LINE:
            self.kept.append("\n")
        elif tag == "pre":
            self.inside_pre = True
            self.kept.append("\n```\n")
        elif tag == "code" and not self.inside_pre:
            self.kept.append("`")

    def handle_endtag(self, tag):
        if self.hidden_depth:
            self.hidden_depth -= tag == self.hidden_tag
            return
        if tag in NOISE and self.inside_noise:
            self.inside_noise -= 1
        elif tag == "pre":
            self.inside_pre = False
            self.kept.append("\n```\n")
        elif tag == "code" and not self.inside_pre:
            self.kept.append("`")

    def handle_data(self, text):
        if not self.inside_noise and not self.hidden_depth:
            self.kept.append(text)


def to_text(html: str) -> str:
    """HTML in, readable text out. Code blocks keep their spaces, because YAML and Python need them."""
    cleaner = Cleaner()
    cleaner.feed(html)
    lines, in_code = [], False
    for line in "".join(cleaner.kept).splitlines():
        if line.strip() == "```":
            in_code = not in_code
        line = line.rstrip() if in_code else line.strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


if __name__ == "__main__":
    html = download(sys.argv[1])
    text = to_text(html)
    print(len(html), "characters of HTML ->", len(text), "characters of text\n")
    print(text[:1500])