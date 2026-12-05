# 📡 IIEST Monitor

A "world monitor"-style dashboard for **IIEST Shibpur**. Every 30 minutes it checks:

| Category | What it watches |
|---|---|
| **IIEST Website** | Homepage, Notices, Tenders, Careers pages — reports every *new* link (notice, PDF, announcement) |
| **News** | Google News for "IIEST", "IIEST Shibpur", BESU / BE College (English + Bengali) |
| **NIRF** | nirfindia.org for new links (data submission windows, rankings), NIRF news |
| **MoE / Govt** | PIB Ministry of Education releases, education.gov.in, UGC, AICTE, Parliament questions — kept only when they mention a watched keyword |
| **Admissions** | JoSAA site |
| **Reddit** | New posts on r/IIEST, and IIEST mentions anywhere on Reddit |

Each item gets a relevance level:
- 🔴 **high**: names IIEST directly (IIEST, Shibpur, BESU …) or comes from an IIEST source
- 🟠 **medium**: something that can affect IIEST (NIRF, INI / NIT Act, JoSAA, UGC, AICTE, funding …)

Edit the keyword lists and sources in [`sources.toml`](sources.toml); no code changes needed.

## How it works

```
sources.toml ──► monitor (Python) ──► data/monitor.db (SQLite, remembers what was seen)
                                  ├─► site/data.json ──► site/index.html (dashboard, GitHub Pages)
                                  └─► Telegram / Discord alerts for new items (optional)
```

The first time a web page is scraped, everything on it is saved as a baseline, so you only get alerts for links added after that.

## Run locally

```bash
pip install -r requirements.txt
python -m monitor --no-notify      # fetch everything
python -m http.server -d site 8000 # open http://localhost:8000
python -m pytest -q tests
```

`python -m monitor --only reddit` runs only the sources whose name contains "reddit".

## Run it automatically on GitHub

1. **Settings → Pages → Build and deployment → Source: GitHub Actions**.
   (Pages on a *private* repo needs a paid GitHub plan. Otherwise make the repo public, or just read `site/data.json`.)
2. **Actions → monitor → Run workflow** once. After that it runs every 30 minutes and commits the updated database.
3. Optional alerts, under **Settings → Secrets and variables → Actions**:
   - Telegram: `TELEGRAM_BOT_TOKEN` (from @BotFather) and `TELEGRAM_CHAT_ID`
   - Discord: `DISCORD_WEBHOOK_URL`

## Adding a source

```toml
[[source]]
name = "IIEST — Examination notices"
type = "links"            # rss | reddit | links
category = "IIEST Website"
url = "https://www.iiests.ac.in/..."
relevance = "high"        # optional: force relevance
require_match = false     # true = keep only items matching keywords
include = "\\.pdf"        # optional regex on link URL/text
```
