#!/usr/bin/env python3
"""Generate the client-side search index (assets/search-index.json).

GitHub Pages does not allow custom Jekyll plugins, so the index is built here
from the Markdown sources and committed. CI re-runs this with --check to fail
if the committed index is stale.

Each entry contains a title, topic, URL, body and code identifiers.
  * url is a document-relative path (".md" -> ".html"; README -> index.html)
    so it resolves from /search.html regardless of the site's baseurl.
  * Index sections and code identifiers separately for literal matching.

Usage:
    python scripts/build_search_index.py            # write the index
    python scripts/build_search_index.py --check     # fail if stale (CI)
"""

from __future__ import annotations

import glob
import json
import os
import re
import sys

OUT = "assets/search-index.json"
FENCE = re.compile(r"```.*?```", re.DOTALL)
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
HEADING = re.compile(r"^#{1,6}\s+(.*)$", re.MULTILINE)


def sources() -> list[str]:
    files = sorted(glob.glob("chapters/**/*.md", recursive=True))
    if os.path.exists("README.md"):
        files[:0] = ["README.md", "start.md"]
    return files


def to_url(path: str) -> str:
    path = path.replace(os.sep, "/")
    if path == "README.md":
        return "index.html"
    if path.endswith("/README.md"):
        return path.removesuffix("README.md")
    return path[:-3] + ".html" if path.endswith(".md") else path


def clean_body(text: str) -> str:
    text = FENCE.sub(" ", text)  # drop code samples
    text = LINK.sub(r"\1", text)  # links -> link text
    text = re.sub(r"^\[Back to .*$", " ", text, flags=re.MULTILINE)  # nav line
    text = re.sub(r"[#>*`|]", " ", text)  # markdown punctuation
    text = re.sub(r"\s+", " ", text)  # collapse whitespace
    return text.strip()


def title_of(text: str, path: str) -> str:
    m = HEADING.search(text)
    return m.group(1).strip() if m else os.path.basename(path)


def build() -> str:
    index = []
    for path in sources():
        with open(path, encoding="utf-8") as fh:
            raw = fh.read()
        title = title_of(raw, path)
        counts = {}
        # Hide code before finding headings. Preserve offsets for slicing.
        prose = FENCE.sub(lambda m: " " * len(m[0]), raw)
        headings = list(re.finditer(r"^#{2,3} (.+)$", prose, re.MULTILINE))
        for i, heading in enumerate([None, *headings]):
            start = heading.end() if heading else 0
            end = headings[i].start() if i < len(headings) else len(raw)
            section = raw[start:end]
            url = to_url(path)
            topic = ""
            if heading:
                topic = LINK.sub(r"\1", heading[1]).replace("`", "").strip()
                slug = re.sub(r"[^\w -]", "", topic.lower().replace("--", "")).replace(
                    " ", "-"
                )
                count = counts.get(slug, 0)
                counts[slug] = count + 1
                if slug:
                    url += "#" + slug + (f"-{count}" if count else "")
            identifiers = set()
            for block in FENCE.findall(section):
                identifiers.update(re.findall(r"\b[A-Za-z_]\w*(?:\.\w+)*", block))
            index.append(
                {
                    "title": title,
                    "topic": topic,
                    "url": url,
                    "body": clean_body(section),
                    "code": " ".join(sorted(identifiers)),
                }
            )
    return json.dumps(index, ensure_ascii=False, separators=(",", ":")) + "\n"


def main() -> int:
    data = build()
    if "--check" in sys.argv[1:]:
        current = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
        if current != data:
            print(f"{OUT} is stale. Run: python scripts/build_search_index.py")
            return 1
        print(f"{OUT} is up to date ({len(json.loads(data))} entries).")
        return 0
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(data)
    print(f"Wrote {OUT} with {len(json.loads(data))} entries.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
