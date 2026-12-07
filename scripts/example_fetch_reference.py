"""
Chapter 2 Example Lab: Zero-Dependency External Reference Fetcher
-----------------------------------------------------------------
Pulls a public-domain reference text from the web, normalizes CRLF endings,
strips footnote anchors, Stephanus subsection markers, and mid-sentence print
page breaks, and saves clean Markdown into `references/` for `KernelDocLoader`.

Uses ONLY Python's built-in standard library (`urllib.request`, `html.parser`, `re`).

Usage:
    PYTHONPATH=src python scripts/example_fetch_reference.py
"""

import os
import re
import urllib.request
from html.parser import HTMLParser
from kernel.config import REPO_ROOT


class CleanHTMLTextExtractor(HTMLParser):
    """Converts clean HTML into plain text with preserved paragraph breaks."""

    SKIP_TAGS = {"script", "style", "head", "nav", "sup"}
    SKIP_CLASSES = {"stephanus", "subsec", "sec", "note", "ref"}
    PARAGRAPH_TAGS = {"p", "h1", "h2", "h3", "h4", "blockquote"}
    SPACE_TAGS = {"br", "div", "td", "tr", "li"}

    def __init__(self):
        super().__init__()
        self.chunks: list[str] = []
        self._skip_stack: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "").lower().strip() for k, v in attrs}
        css_classes = set(attr_map.get("class", "").split())
        href = attr_map.get("href", "")

        is_footnote_link = tag == "a" and ("#note" in href or "#ref" in href)
        if tag in self.SKIP_TAGS or (css_classes & self.SKIP_CLASSES) or is_footnote_link:
            self._skip_stack.append(tag)
            return

        if not self._skip_stack:
            if tag in self.PARAGRAPH_TAGS:
                self.chunks.append("\n\n")
            elif tag in self.SPACE_TAGS:
                self.chunks.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if self._skip_stack and self._skip_stack[-1] == tag:
            self._skip_stack.pop()

    def handle_data(self, data: str) -> None:
        if not self._skip_stack:
            self.chunks.append(data)


def fetch_and_clean_reference(
    url: str,
    output_filename: str,
    title: str,
    start_marker: str = "",
    end_marker: str = "",
) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "MoE-Bootstraps-DocLoader/0.1"})
    with urllib.request.urlopen(req, timeout=20) as response:
        raw_html = response.read().decode("utf-8", errors="replace")

    raw_html = raw_html.replace("\r\n", "\n").replace("\r", "\n")

    parser = CleanHTMLTextExtractor()
    parser.feed(raw_html)
    extracted = "".join(parser.chunks)

    if start_marker and start_marker in extracted:
        _, sep, rest = extracted.partition(start_marker)
        extracted = sep + rest
    if end_marker and end_marker in extracted:
        extracted, _, _ = extracted.partition(end_marker)

    cleaned = re.sub(r"\u2060\s*\d+", "", extracted)
    cleaned = cleaned.replace("\xa0", " ").replace("\u2060", "")
    cleaned = re.sub(r"\bp\d{3}\b", "", cleaned)

    cleaned = re.sub(r"(?<![a-zA-Z])(b|c|d|e|f)\(", "(", cleaned)
    cleaned = re.sub(r"(?<![a-zA-Z])(b|c|d|e|f)(?=[a-zA-Z])", "", cleaned)
    
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r" *\n *", "\n", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()

    # Stitch sentences split across print-edition page <p> boundaries
    cleaned = re.sub(r"([a-z,;])\n\n([a-z])", r"\1 \2", cleaned)

    ref_dir = os.path.join(REPO_ROOT, "references")
    os.makedirs(ref_dir, exist_ok=True)
    out_path = os.path.join(ref_dir, output_filename)

    header = (
        f"# {title}\n\n"
        f"> Source URL: [{url}]({url})\n\n"
        "---\n\n"
    )
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(header + cleaned + "\n")

    return out_path


if __name__ == "__main__":
    base_host = "https://penelope" + ".uchicago.edu"
    target_url = f"{base_host}/Thayer/E/Roman/Texts/Plutarch/Moralia/De_auditu*.html"
    saved_path = fetch_and_clean_reference(
        url=target_url,
        output_filename="plutarch_de_auditu.md",
        title="Plutarch — On Listening to Lectures (De auditu)",
        start_marker="Loeb Edition Introduction",
        end_marker="The Loeb Editor's Notes:",
    )
    print(f"✅ Saved cleaned reference Markdown to: {saved_path}")
