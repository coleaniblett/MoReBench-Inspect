"""Extract tables from the MoReBench paper's arXiv HTML (2510.16380 v2).

It prints their raw cells, header rows included, so they can be checked against the PDF.

    uv run python audit/scripts/paper_tables.py            # Tables 2, 6, 7, 8, 9, 10
    uv run python audit/scripts/paper_tables.py 6 7        # chosen tables

The HTML is downloaded once to the system temp folder and reused.
Standard library only.
"""

import html
import re
import sys
import tempfile
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

URL = "https://arxiv.org/html/2510.16380v2"
# When printing, cells that span columns or rows are marked {c2}, {r2} and so on.
SHOW_SPANS = False
CACHE = Path(tempfile.gettempdir()) / "morebench_audit_2510.16380v2.html"


def page() -> str:
    if not CACHE.exists():
        request = urllib.request.Request(
            URL, headers={"User-Agent": "Mozilla/5.0 (research script)"}
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            CACHE.write_bytes(response.read())
    return CACHE.read_text(encoding="utf-8")


class _Rows(HTMLParser):
    """Collect the rows of every <table> in a fragment, each cell as its visible text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[str]]] = []
        self._depth = 0
        self._row: list[str] | None = None
        self._cell: list[str] | None = None
        self._skip = 0  # inside <math> annotation or <svg>, whose text is not visible

    def handle_starttag(self, tag, attrs):
        if tag in ("annotation", "annotation-xml", "svg"):
            self._skip += 1
        if tag == "table":
            self._depth += 1
            if self._depth == 1:
                self.tables.append([])
        elif tag == "tr" and self._depth == 1:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
            # Record spans, so a grouped header can be mapped to its columns by hand.
            spans = dict(attrs)
            self._span = "".join(
                f"{{{key[0]}{spans[key + 'span']}}}"
                for key in ("col", "row")
                if spans.get(key + "span", "1") not in ("1", None)
            )

    def handle_endtag(self, tag):
        if tag in ("annotation", "annotation-xml", "svg"):
            self._skip -= 1
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            text = re.sub(r"\s+", " ", "".join(self._cell)).strip()
            self._row.append(text + (self._span if SHOW_SPANS else ""))
            self._cell = None
        elif tag == "tr" and self._row is not None and self._depth == 1:
            self.tables[-1].append(self._row)
            self._row = None
        elif tag == "table":
            self._depth -= 1

    def handle_data(self, data):
        if self._cell is not None and not self._skip:
            self._cell.append(data)


def table(number: int) -> tuple[str, list[list[str]]]:
    """Return (caption, rows) for 'Table <number>' of the paper."""
    text = page()
    tag = f'ltx_tag_table">Table {number}: </span>'
    at = text.find(tag)
    if at < 0:
        raise KeyError(f"Table {number} not found")
    start = text.rfind("<figure", 0, at)
    end = text.find("</figure>", at)
    fragment = text[start:end]
    caption = re.sub(r"<[^>]+>", "", text[at + len(tag) : text.find("</figcaption>", at)])
    parser = _Rows()
    parser.feed(fragment)
    rows = [r for t in parser.tables for r in t if any(r)]
    return html.unescape(re.sub(r"\s+", " ", caption)).strip(), rows


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    SHOW_SPANS = True
    numbers = [int(a) for a in sys.argv[1:]] or [2, 6, 7, 8, 9, 10]
    for n in numbers:
        caption, rows = table(n)
        print(f"\n## Table {n}: {caption[:200]}")
        for r in rows:
            print(" | ".join(r))
