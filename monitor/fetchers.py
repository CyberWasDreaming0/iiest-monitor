"""Fetch raw items from a source. Each item: dict(title, url, summary, published)."""
import re
import time
from datetime import datetime, timezone
from urllib.parse import urljoin, urldefrag

import feedparser
import requests
from bs4 import BeautifulSoup

from .config import Source

UA = "Mozilla/5.0 (compatible; IIEST-Monitor/1.0; +https://github.com/)"
TIMEOUT = 30

session = requests.Session()
session.headers.update({"User-Agent": UA, "Accept-Language": "en-IN,en;q=0.9"})


def get(url: str) -> requests.Response:
    last = None
    for attempt in range(3):
        try:
            r = session.get(url, timeout=TIMEOUT)
            if r.status_code in (429, 502, 503, 504):
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            last = e
            time.sleep(2 * (attempt + 1))
    raise last


def _iso(struct) -> str | None:
    if not struct:
        return None
    return datetime(*struct[:6], tzinfo=timezone.utc).isoformat()


def _clean(html: str, limit: int = 400) -> str:
    text = BeautifulSoup(html or "", "html.parser").get_text(" ", strip=True)
    return text[:limit]


# ------------------------------------------------------------------ RSS
def parse_rss(content: bytes | str) -> list[dict]:
    feed = feedparser.parse(content)
    items = []
    for e in feed.entries:
        url = e.get("link")
        if not url:
            continue
        items.append({
            "title": e.get("title", "").strip(),
            "url": url,
            "summary": _clean(e.get("summary", "")),
            "published": _iso(e.get("published_parsed") or e.get("updated_parsed")),
        })
    return items


# ------------------------------------------------------------------ Reddit
def parse_reddit(data: dict) -> list[dict]:
    items = []
    for child in data.get("data", {}).get("children", []):
        d = child.get("data", {})
        if not d.get("permalink"):
            continue
        sub = d.get("subreddit_name_prefixed", "")
        items.append({
            "title": d.get("title", "").strip(),
            "url": "https://www.reddit.com" + d["permalink"],
            "summary": (d.get("selftext") or "")[:400],
            "published": datetime.fromtimestamp(d.get("created_utc", 0), timezone.utc).isoformat(),
            "extra": f"{sub} · ▲{d.get('score', 0)} · 💬{d.get('num_comments', 0)}",
        })
    return items


# ------------------------------------------------------------------ Web page links
SKIP_TEXT = re.compile(r"^(home|about|contact|login|sitemap|skip to|read more|more|click here|"
                       r"facebook|twitter|x|youtube|instagram|linkedin|back|next|previous|\d+)$", re.I)


def parse_links(html: str, base_url: str, include: str | None = None,
                exclude: str | None = None) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    # Navigation/header/footer menus produce noise and rarely change.
    for tag in soup.select("nav, header, footer"):
        tag.decompose()
    inc = re.compile(include, re.I) if include else None
    exc = re.compile(exclude, re.I) if exclude else None
    seen, items = set(), []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith(("javascript:", "mailto:", "tel:", "#")):
            continue
        url = urldefrag(urljoin(base_url, href))[0]
        text = " ".join(a.get_text(" ", strip=True).split()) or a.get("title", "").strip()
        if len(text) < 6 or SKIP_TEXT.match(text):
            continue
        if inc and not inc.search(url + " " + text):
            continue
        if exc and exc.search(url + " " + text):
            continue
        key = (url, text.lower())
        if key in seen:
            continue
        seen.add(key)
        items.append({"title": text[:300], "url": url, "summary": "", "published": None})
    return items


def fetch(source: Source) -> list[dict]:
    if source.type == "reddit":
        try:
            return parse_reddit(get(source.url).json())
        except (requests.RequestException, ValueError):
            # Reddit often blocks JSON from cloud IPs; the RSS version usually still works.
            return parse_rss(get(source.url.replace(".json", ".rss", 1)).content)
    r = get(source.url)
    if source.type == "rss":
        return parse_rss(r.content)
    if source.type == "links":
        return parse_links(r.text, r.url, source.include, source.exclude)
    raise ValueError(source.type)
