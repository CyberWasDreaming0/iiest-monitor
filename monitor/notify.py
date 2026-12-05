"""Optional push alerts. Configure with env vars (GitHub Actions secrets):
TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID, and/or DISCORD_WEBHOOK_URL."""
import os

import requests

MAX_PER_RUN = 15
ICON = {"high": "🔴", "medium": "🟠"}


def _lines(items):
    for it in items[:MAX_PER_RUN]:
        yield f"{ICON.get(it['relevance'], '•')} [{it['category']}] {it['title']}\n{it['url']}"
    if len(items) > MAX_PER_RUN:
        yield f"…and {len(items) - MAX_PER_RUN} more on the dashboard."


def send(items: list[dict]) -> None:
    items = [i for i in items if i["relevance"] in ("high", "medium")]
    if not items:
        return
    items.sort(key=lambda i: i["relevance"] != "high")
    text = "📡 IIEST Monitor — new items\n\n" + "\n\n".join(_lines(items))

    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if token and chat:
        for chunk in _chunks(text, 4000):
            _post(f"https://api.telegram.org/bot{token}/sendMessage",
                  {"chat_id": chat, "text": chunk, "disable_web_page_preview": True})

    hook = os.getenv("DISCORD_WEBHOOK_URL")
    if hook:
        for chunk in _chunks(text, 1900):
            _post(hook, {"content": chunk})


def _chunks(text, n):
    while text:
        cut = text.rfind("\n\n", 0, n) if len(text) > n else len(text)
        cut = cut if cut > 0 else n
        yield text[:cut]
        text = text[cut:].lstrip()


def _post(url, payload):
    try:
        requests.post(url, json=payload, timeout=20).raise_for_status()
    except requests.RequestException as e:
        print(f"  ! notification failed: {type(e).__name__}")
