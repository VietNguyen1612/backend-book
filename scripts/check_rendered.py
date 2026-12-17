"""Check the output from the GitHub Pages image, including search results."""

import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = set()
        self.links = []
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag in ("a", "link", "script", "img"):
            self.links.append(attrs.get("href") or attrs.get("src") or "")


def main():
    root = Path(sys.argv[1]).resolve()
    prefix = "/backend-book/"
    pages = {
        path.relative_to(root).as_posix(): Page(path) for path in root.rglob("*.html")
    }
    docs = json.loads((root / "assets/search-index.json").read_text())
    for required in ("index.html", "start.html", "search.html"):
        if required not in pages:
            raise ValueError(f"Missing {required}")
    if not docs:
        raise ValueError("Empty search index")
    pages["search.html"].links.extend(item["url"] for item in docs)
    errors = set()
    for name, page in pages.items():
        for link in page.links:
            url = urlsplit(urljoin(prefix + name, link))
            if url.netloc or url.scheme or not url.path.startswith(prefix):
                continue
            target = unquote(url.path[len(prefix) :])
            if not target or target.endswith("/"):
                target += "index.html"
            if target.endswith(".md") or not (root / target).is_file():
                errors.add(f"{name} -> {link}")
            elif (
                url.fragment
                and target in pages
                and unquote(url.fragment) not in pages[target].ids
            ):
                errors.add(f"{name} -> {link}")
    for error in sorted(errors):
        print(error)
    print(
        f"{len(pages)} pages, {len(docs)} search results, {len(errors)} broken targets"
    )
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main())
