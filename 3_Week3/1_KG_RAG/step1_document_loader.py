"""STEP 1 - DOCUMENT LOADER
Downloads the scheme list page and every scheme's detail page, cleans them,
and saves one document per scheme (LangChain Document format: page_content + metadata).

    python step1_document_loader.py              # all schemes
    python step1_document_loader.py --limit 5    # first 5 only, for a quick test

Output: data/documents.json   and raw pages in data/raw/
"""
import argparse
import json
import re
import time
from collections import Counter
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from common import DATA

LIST_URL = "https://www.tn.gov.in/scheme_list.php?dep_id=Mg=="
DOCS_FILE = DATA / "documents.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (student learning project; contact via GitHub KavithaPandiyan)"}


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def fetch(session: requests.Session, url: str) -> str:
    for attempt in range(3):
        try:
            r = session.get(url, headers=HEADERS, timeout=40)
            r.raise_for_status()
            if not r.encoding or r.encoding.lower() == "iso-8859-1":
                r.encoding = "utf-8"
            return r.text
        except requests.RequestException as err:
            if attempt == 2:
                raise
            print(f"  retry {attempt + 1} for {url}: {err}")
            time.sleep(3 * (attempt + 1))


def find_scheme_links(html: str, list_url: str, pattern: str | None = None) -> list[dict]:
    """Scheme detail links all share one page path (for example /scheme_detail.php?id=...).
    We pick the path that the most 'scheme' links use, which ignores the menu links."""
    soup = BeautifulSoup(html, "html.parser")
    list_path = urlparse(list_url).path
    by_url: dict[str, str] = {}
    for a in soup.find_all("a", href=True):
        url = urljoin(list_url, a["href"].strip())
        parsed = urlparse(url)
        if parsed.path == list_path or not parsed.scheme.startswith("http"):
            continue
        if pattern:
            if pattern not in url:
                continue
        elif "scheme" not in url.lower():
            continue
        name = clean(a.get_text(" "))
        if len(name) > len(by_url.get(url, "")):  # icon link + text link: keep the text
            by_url[url] = name
        else:
            by_url.setdefault(url, name)

    if not pattern and by_url:
        top_path, _ = Counter(urlparse(u).path for u in by_url).most_common(1)[0]
        by_url = {u: n for u, n in by_url.items() if urlparse(u).path == top_path}

    links, seen_names = [], Counter()
    for url, name in by_url.items():
        if len(name) < 4:
            continue
        seen_names[name] += 1
        if seen_names[name] > 1:  # two schemes with the same title
            name = f"{name} ({seen_names[name]})"
        links.append({"name": name, "url": url})
    return links


def page_lines(html: str) -> tuple[list[str], list[str]]:
    """Readable lines of a page as (fact_lines, text_lines). Two-cell table rows become 'Label: value'."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "header", "footer", "form", "iframe", "select"]):
        tag.decompose()
    table_lines = []
    for tr in soup.find_all("tr"):
        if tr.find("table"):  # layout row that holds another table: handled by the inner rows
            continue
        cells = [clean(c.get_text(" ")) for c in tr.find_all(["td", "th"])]
        cells = [c for c in cells if c]
        if len(cells) == 2:  # "Label | value" rows hold the facts
            table_lines.append(": ".join(cells))
            tr.decompose()
    # Everything else (menus, paragraphs, wide rows) is plain text and goes through the boilerplate filter.
    text_lines = [clean(line) for line in soup.get_text("\n").split("\n")]
    return table_lines, [line for line in text_lines if len(line) > 1]


def load_documents():
    """Read the saved documents as LangChain Document objects (used by step 2)."""
    from langchain_core.documents import Document

    if not DOCS_FILE.exists():
        raise SystemExit("data/documents.json not found. Run: python step1_document_loader.py")
    return [Document(**d) for d in json.loads(DOCS_FILE.read_text(encoding="utf-8"))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=LIST_URL, help="scheme list page")
    ap.add_argument("--limit", type=int, default=0, help="only the first N schemes (0 = all)")
    ap.add_argument("--pattern", default=None, help="text every detail link contains, if auto-detect fails")
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between requests (be polite)")
    args = ap.parse_args()

    raw = DATA / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    session = requests.Session()

    print(f"Reading list page: {args.url}")
    list_html = fetch(session, args.url)
    (raw / "scheme_list.html").write_text(list_html, encoding="utf-8")
    links = find_scheme_links(list_html, args.url, args.pattern)
    if not links:
        raise SystemExit("No scheme links found. Open data/raw/scheme_list.html and pass --pattern "
                         "with text that every scheme link contains.")
    print(f"Found {len(links)} scheme links, for example {links[0]['url']}")
    if args.limit:
        links = links[: args.limit]

    pages = []
    for i, link in enumerate(links, 1):
        print(f"[{i}/{len(links)}] {link['name']}")
        try:
            html = fetch(session, link["url"])
        except requests.RequestException as err:
            print(f"  skipped: {err}")
            continue
        (raw / f"scheme_{i:03d}.html").write_text(html, encoding="utf-8")
        table_lines, text_lines = page_lines(html)
        pages.append({**link, "table": table_lines, "lines": text_lines})
        time.sleep(args.delay)

    # Remove menus and footers: text lines on the list page, or on most scheme pages, are boilerplate.
    # Table rows ("Department: ...") are kept even when every page has them, because they are facts.
    boiler = set(sum(page_lines(list_html), []))
    if len(pages) >= 3:
        counts = Counter(line for p in pages for line in set(p["lines"]))
        boiler |= {line for line, c in counts.items() if c >= max(3, 0.4 * len(pages))}

    documents = []
    for p in pages:
        body = p["table"] + [line for line in p["lines"] if line not in boiler]
        text = "\n".join(dict.fromkeys(body))[:8000]  # drop repeated lines, keep order
        if len(text) < 30:
            print(f"  warning: little text on {p['url']}")
        documents.append({"page_content": text,
                          "metadata": {"scheme": p["name"], "url": p["url"], "source": "tn.gov.in"}})

    DOCS_FILE.write_text(json.dumps(documents, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {len(documents)} documents to {DOCS_FILE}")


if __name__ == "__main__":
    main()
