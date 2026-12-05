"""Run:  python -m monitor            (fetch everything, update DB + dashboard data)
        python -m monitor --no-notify
        python -m monitor --only "r/IIEST"   (sources whose name contains the text)"""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor

from . import config, fetchers, notify, scoring
from .config import ROOT
from .store import Store, item_id, now

DB = ROOT / "data" / "monitor.db"
OUT = ROOT / "site" / "data.json"


def process(store: Store, cfg: config.Config, src: config.Source, raw: list[dict]) -> list[dict]:
    """Score and store raw items; return the newly seen ones."""
    # First successful scrape of a web page: everything on it is old news.
    baseline = src.type == "links" and not store.has_seen_source(src.name)
    new = []
    for it in raw:
        text = f"{it['title']} {it.get('summary', '')}"
        relevance, kws = scoring.score(text, cfg.primary, cfg.secondary)
        if src.require_match and relevance == "low":
            continue
        if src.relevance and relevance != "high":
            relevance = src.relevance
        row = {
            "id": item_id(src.name, it["url"], it["title"], use_title=src.type == "links"),
            "source": src.name, "category": src.category, "title": it["title"] or it["url"],
            "url": it["url"], "summary": it.get("summary", ""), "extra": it.get("extra"),
            "published": it.get("published"), "first_seen": now(), "relevance": relevance,
            "keywords": ", ".join(kws), "baseline": int(baseline),
        }
        if store.add(row) and not baseline:
            new.append(row)
    return new


def export(store: Store) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "generated": now(), "items": store.recent(), "sources": store.sources(),
    }, ensure_ascii=False, indent=1), encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="monitor")
    ap.add_argument("--no-notify", action="store_true")
    ap.add_argument("--only", help="run only sources whose name contains this text")
    args = ap.parse_args(argv)

    cfg = config.load()
    sources = [s for s in cfg.sources if not args.only or args.only.lower() in s.name.lower()]
    store = Store(DB)

    def run(src):
        try:
            return src, fetchers.fetch(src), None
        except Exception as e:  # one broken site must not stop the rest
            return src, [], e

    all_new = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for src, raw, err in pool.map(run, sources):
            if err:
                print(f"✗ {src.name}: {type(err).__name__}: {err}")
                store.source_status(src.name, src.category, src.url, ok=False, error=err)
                continue
            new = process(store, cfg, src, raw)
            store.source_status(src.name, src.category, src.url, ok=True, count=len(raw))
            print(f"✓ {src.name}: {len(raw)} fetched, {len(new)} new")
            all_new += new
    store.commit()
    export(store)
    print(f"\n{len(all_new)} new relevant items · dashboard data → {OUT.relative_to(ROOT)}")
    if not args.no_notify:
        notify.send(all_new)


if __name__ == "__main__":
    main()
