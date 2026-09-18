"""Berilgan YouTube havolalaridagi videolarni HECH QANDAY o'zgarishsiz Telegram kanalga joylaydi.

Video montaj qilinmaydi: yuklab olinadi va shu holicha yuboriladi. Faqat izoh (caption) Gemini orqali
o'zbek tilida tayyorlanadi; Gemini ishlamasa post tashlanmaydi (Fail-Safe).

Foydalanish:
    python post_youtube_links_to_telegram.py                 # links.txt dagi barcha havolalar
    python post_youtube_links_to_telegram.py URL1 URL2 ...   # bevosita havolalar
    python post_youtube_links_to_telegram.py --file my.txt --limit 3
"""
import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from modules.ytdlp import cmd as ytdlp_cmd
if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "data", "shorts_database.db")
DOWNLOADS = os.path.join(BASE, "downloads", "tg_raw")


def load_config() -> dict:
    with open(os.path.join(BASE, "config.json"), "r", encoding="utf-8") as f:
        return json.load(f)


def init_db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    with sqlite3.connect(DB, timeout=30.0) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS telegram_raw_posts (
                video_id TEXT PRIMARY KEY,
                url TEXT,
                title TEXT,
                caption TEXT,
                file_path TEXT,
                posted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()


def is_posted(video_id: str) -> bool:
    with sqlite3.connect(DB, timeout=30.0) as conn:
        return conn.execute("SELECT 1 FROM telegram_raw_posts WHERE video_id = ?", (video_id,)).fetchone() is not None


def video_id_of(url: str) -> str:
    m = re.search(r"(?:shorts/|v=|youtu\.be/|embed/)([\w-]{11})", url)
    return m.group(1) if m else ""


def fetch_info(url: str) -> dict:
    out = subprocess.check_output(ytdlp_cmd("-J", url), text=True,
                                  encoding="utf-8", stderr=subprocess.DEVNULL)
    data = json.loads(out)
    return {"id": data.get("id", ""), "title": data.get("title", ""), "description": (data.get("description") or "")[:800]}


def download(url: str, video_id: str) -> str:
    os.makedirs(DOWNLOADS, exist_ok=True)
    target = os.path.join(DOWNLOADS, f"{video_id}.mp4")
    if os.path.exists(target) and os.path.getsize(target) > 100_000:
        return target
    subprocess.run(ytdlp_cmd("-f", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                             "--merge-output-format", "mp4", "-o", target, url),
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return target


def build_caption(config: dict, info: dict) -> str:
    """Video o'zgarmaydi - faqat izoh o'zbek tilida tayyorlanadi (Gemini, Fail-Safe)."""
    from modules.gemini_client import GeminiClient

    g = GeminiClient(config.get("gemini_api_key", ""), config.get("gemini_models"))
    prompt = f"""
Siz o'zbek futbol kanali @retrofootball_official uchun muharrirsiz. Telegram posti izohini tayyorlang.
Video sarlavhasi: "{info['title']}"
Video tavsifi: "{info['description']}"

JSON qaytaring: {{"uzbek_caption": "..."}}
Talablar: 2-3 qisqa abzas o'zbek tilida, oxirida muxlislarga savol, emojilar mumkin.
Sarlavhada yozilmagan hisob, gol muallifi, daqiqa yoki statistikani YOZMANG.
"""
    data = g.json([prompt])
    caption = (data.get("uzbek_caption") or "").strip()
    if not caption:
        raise RuntimeError("Gemini izoh bermadi (Fail-Safe)")
    return caption


def post(config: dict, path: str, caption: str) -> bool:
    import requests

    channel = config.get("telegram_channel", "@retrofootball_official")
    footer = (
        "\n\n🔥 <b>Futbol olamining eng sara lahzalari!</b>\n"
        f"📺 <a href=\"{config.get('youtube_channel')}\">YouTube</a> | "
        f"📸 <a href=\"{config.get('instagram_account')}\">Instagram</a> | "
        f"✈️ <a href=\"https://t.me/{channel.lstrip('@')}\">Telegram</a>"
    )
    import html as html_mod

    text = f"{html_mod.escape(caption, quote=False)}{footer}"[:1024]
    with open(path, "rb") as f:
        res = requests.post(f"https://api.telegram.org/bot{config['telegram_bot_token']}/sendVideo",
                            data={"chat_id": channel, "caption": text, "parse_mode": "HTML",
                                  "supports_streaming": True},
                            files={"video": f}, timeout=600).json()
    if not res.get("ok"):
        print(f"⚠️ Telegram xatoligi: {res.get('description')}", flush=True)
    return res.get("ok", False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("urls", nargs="*", default=[])
    ap.add_argument("--file", default="links.txt")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    urls = args.urls
    if not urls and os.path.exists(os.path.join(BASE, args.file)):
        with open(os.path.join(BASE, args.file), "r", encoding="utf-8") as f:
            urls = [ln.strip() for ln in f if ln.strip() and not ln.startswith("#")]
    if not urls:
        print("❌ Havola berilmadi (links.txt bo'sh).")
        return

    config = load_config()
    init_db()
    done = 0
    for url in urls:
        if args.limit and done >= args.limit:
            break
        vid = video_id_of(url)
        if vid and is_posted(vid):
            print(f"⏩ Avval joylangan: {vid}", flush=True)
            continue
        try:
            info = fetch_info(url)
            vid = vid or info["id"]
            if is_posted(vid):
                continue
            path = download(url, vid)
            caption = build_caption(config, info)
            if post(config, path, caption):
                with sqlite3.connect(DB, timeout=30.0) as conn:
                    conn.execute("""INSERT OR REPLACE INTO telegram_raw_posts (video_id, url, title, caption, file_path)
                                    VALUES (?, ?, ?, ?, ?)""", (vid, url, info["title"], caption, path))
                    conn.commit()
                done += 1
                print(f"✅ Kanalga o'zgarishsiz joylandi: {info['title']}", flush=True)
        except Exception as e:
            print(f"❌ {url}: {e}", flush=True)

    print(f"🏁 Jami joylandi: {done}", flush=True)


if __name__ == "__main__":
    main()
