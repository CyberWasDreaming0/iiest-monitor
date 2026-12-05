import json
from pathlib import Path

from monitor import config, fetchers, scoring
from monitor.__main__ import process
from monitor.store import Store

FIX = Path(__file__).parent / "fixtures"
PRIMARY = ["IIEST", "Shibpur", "BESU"]
SECONDARY = ["NIRF", "Ministry of Education", "UGC"]


def test_config_loads():
    cfg = config.load()
    assert cfg.sources and cfg.primary
    assert any(s.type == "reddit" for s in cfg.sources)


def test_scoring_word_boundaries():
    assert scoring.score("IIEST Shibpur news", PRIMARY, SECONDARY)[0] == "high"
    assert scoring.score("NIRF 2026 released", PRIMARY, SECONDARY)[0] == "medium"
    assert scoring.score("sugcane prices", PRIMARY, SECONDARY)[0] == "low"  # no 'UGC' inside words
    assert scoring.score("nothing", PRIMARY, SECONDARY) == ("low", [])


def test_parse_links_skips_nav_and_junk():
    items = fetchers.parse_links((FIX / "notices.html").read_text(), "https://www.iiests.ac.in/IIEST/Notices/")
    urls = [i["url"] for i in items]
    assert urls == ["https://www.iiests.ac.in/files/notice-1.pdf",
                    "https://www.iiests.ac.in/IIEST/Notices/files/notice-2.pdf"]


def test_parse_rss():
    items = fetchers.parse_rss((FIX / "feed.xml").read_bytes())
    assert len(items) == 3
    assert items[0]["summary"] == "Kolkata institute improves"
    assert items[0]["published"].startswith("2026-12-04")


def test_parse_reddit():
    data = {"data": {"children": [{"data": {"title": "Hostel allotment?", "permalink": "/r/IIEST/comments/x/",
             "created_utc": 1764900000, "subreddit_name_prefixed": "r/IIEST", "score": 5, "num_comments": 2}}]}}
    [it] = fetchers.parse_reddit(data)
    assert it["url"] == "https://www.reddit.com/r/IIEST/comments/x/"
    assert "r/IIEST" in it["extra"]


def test_process_baseline_then_new(tmp_path):
    cfg = config.Config([], PRIMARY, SECONDARY)
    store = Store(tmp_path / "t.db")
    page = config.Source("Notices", "links", "https://x/", "IIEST Website", relevance="high")
    raw = [{"title": "Old notice one", "url": "https://x/1"}]
    assert process(store, cfg, page, raw) == []          # first scrape = baseline
    store.source_status(page.name, page.category, page.url, ok=True, count=1)
    raw.append({"title": "Fresh notice two", "url": "https://x/2"})
    new = process(store, cfg, page, raw)
    assert [n["title"] for n in new] == ["Fresh notice two"]
    assert new[0]["relevance"] == "high"
    assert process(store, cfg, page, raw) == []          # no duplicates


def test_process_require_match_filters(tmp_path):
    cfg = config.Config([], PRIMARY, SECONDARY)
    store = Store(tmp_path / "t.db")
    pib = config.Source("PIB", "rss", "https://x/", "MoE / Govt", require_match=True)
    new = process(store, cfg, pib, fetchers.parse_rss((FIX / "feed.xml").read_bytes()))
    assert [n["relevance"] for n in new] == ["high", "medium"]   # cricket dropped
    assert len(store.recent()) == 2
