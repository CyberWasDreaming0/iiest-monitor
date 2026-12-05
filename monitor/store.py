import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    summary TEXT,
    extra TEXT,
    published TEXT,
    first_seen TEXT NOT NULL,
    relevance TEXT NOT NULL,
    keywords TEXT,
    baseline INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS items_seen ON items(first_seen DESC);
CREATE TABLE IF NOT EXISTS sources (
    name TEXT PRIMARY KEY,
    category TEXT,
    url TEXT,
    last_run TEXT,
    last_ok TEXT,
    last_error TEXT,
    last_count INTEGER
);
"""


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def item_id(source: str, url: str, title: str, use_title: bool) -> str:
    key = f"{source}\n{url}\n{title.lower() if use_title else ''}"
    return hashlib.sha1(key.encode()).hexdigest()[:16]


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def has_seen_source(self, name: str) -> bool:
        r = self.db.execute("SELECT last_ok FROM sources WHERE name=?", (name,)).fetchone()
        return bool(r and r["last_ok"])

    def add(self, row: dict) -> bool:
        """Insert if new. Returns True when the item was not seen before."""
        cur = self.db.execute(
            "INSERT OR IGNORE INTO items (id, source, category, title, url, summary, extra,"
            " published, first_seen, relevance, keywords, baseline)"
            " VALUES (:id, :source, :category, :title, :url, :summary, :extra, :published,"
            " :first_seen, :relevance, :keywords, :baseline)", row)
        return cur.rowcount == 1

    def source_status(self, name, category, url, ok: bool, count=0, error=None):
        t = now()
        self.db.execute(
            "INSERT INTO sources (name, category, url, last_run, last_ok, last_error, last_count)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)"
            " ON CONFLICT(name) DO UPDATE SET category=excluded.category, url=excluded.url,"
            " last_run=excluded.last_run, last_error=excluded.last_error,"
            " last_ok=COALESCE(excluded.last_ok, sources.last_ok),"
            " last_count=COALESCE(excluded.last_count, sources.last_count)",
            (name, category, url, t, t if ok else None, None if ok else str(error)[:300],
             count if ok else None))

    def recent(self, limit=1500) -> list[dict]:
        rows = self.db.execute(
            "SELECT * FROM items WHERE baseline=0 AND relevance!='low'"
            " ORDER BY first_seen DESC, COALESCE(published, '') DESC LIMIT ?", (limit,))
        return [dict(r) for r in rows]

    def sources(self) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM sources ORDER BY category, name")]

    def commit(self):
        self.db.commit()
