import os
import sys

# Windows konsolida emojilar xatolik bermasligi uchun UTF-8
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr.encoding != 'utf-8':
    sys.stderr.reconfigure(encoding='utf-8')

# Har doim loyiha papkasida ishlashni ta'minlash
project_dir = os.path.dirname(os.path.abspath(__file__))
if project_dir:
    os.chdir(project_dir)

import json
import asyncio
import argparse
from datetime import datetime

from modules.database import VideoDatabase
from modules.channel_scraper import ChannelScraper
from modules.shorts_uniquifier import ShortsUniquifier
from modules.telegram_sender import TelegramSender
from modules.youtube_uploader import YouTubeUploader

def load_config(config_path="config.json") -> dict:
    if os.path.exists(config_path):
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

async def process_shorts_pipeline(target_url: str, db: VideoDatabase = None, auto_upload=False):
    config = load_config("config.json")
    telegram_token = config.get("telegram_bot_token")
    telegram_chat_id = config.get("telegram_chat_id", "358795989")
    watermark = config.get("watermark", "@retrofootball_official")

    downloads_dir = config.get("downloads_dir", "downloads")
    output_dir = config.get("output_dir", "output")
    music_dir = config.get("music_dir", "music")

    db = db or VideoDatabase()
    scraper = ChannelScraper(db=db)
    vid_id = scraper.extract_video_id(target_url)

    # 1. Takrorlanish tekshiruvi
    if db.is_processed(vid_id):
        print(f"⏩ [Baza] Ushbu video ilgari qayta ishlangan, o'tkazib yuborildi: {vid_id}")
        return None

    uniquifier = ShortsUniquifier(
        downloads_dir=downloads_dir,
        output_dir=output_dir,
        music_dir=music_dir,
        watermark=watermark
    )
    telegram_sender = TelegramSender(bot_token=telegram_token, chat_id=telegram_chat_id)
    uploader = YouTubeUploader()

    # 2. Yuklab olish
    raw_video_path, video_title = uniquifier.download_short(target_url)

    # 3. Delogo + 1.035x Speed + 2.5% Zoom + Ranglar + Fon Musiqasi + @retrofootball_official + Oblozka
    final_video_path, cover_image = uniquifier.process_and_uniquify(raw_video_path, video_title)

    # 4. Bazaga kiritish
    db.add_processed_video(vid_id, video_title, target_url, final_video_path)

    # 5. YouTube ga yuklash (agar yoqilgan bo'lsa)
    yt_id = None
    if auto_upload:
        yt_id = uploader.upload_short(final_video_path, video_title)
        if yt_id:
            db.mark_as_uploaded(vid_id)

    # 6. Telegramga yuborish
    print("🚀 [4/4] Telegramga yuborilmoqda...")
    caption = (
        f"⚽ <b>{video_title}</b>\n\n"
        f"✨ <i>Noyoblashtirildi, Fon musiqasi & @retrofootball_official brendi o'rnatildi!</i>\n"
        f"📁 Fayl: <code>{os.path.basename(final_video_path)}</code>"
    )
    telegram_sender.send_video(final_video_path, caption=caption, thumb_path=cover_image)
    print(f"🎉 ISH YAKUNLANDI! Fayl: {final_video_path}")
    return final_video_path

async def batch_process(urls: list[str], auto_upload=False):
    total = len(urls)
    print("=" * 70)
    print(f"⚡ OMMAVIY (BATCH) ISHGA TUSHDI: {total} ta video navbatda...")
    print("=" * 70)
    
    db = VideoDatabase()
    success_count = 0
    start_time = datetime.now()
    
    for i, url in enumerate(urls, 1):
        url = url.strip()
        if not url:
            continue
        print(f"\n▶️ [{i}/{total}] Ishlanmoqda: {url}")
        try:
            res = await process_shorts_pipeline(url, db=db, auto_upload=auto_upload)
            if res:
                success_count += 1
        except Exception as e:
            print(f"⚠️ [{i}/{total}] Xatolik: {e}")
            
    elapsed = (datetime.now() - start_time).total_seconds()
    print("=" * 70)
    print(f"🏁 BARCHA ISHLAR YAKUNLANDI: {success_count}/{total} ta yangi video tayyorlandi!")
    print(f"⏱ Jami ketgan vaqt: {int(elapsed // 60)} daqiqa {int(elapsed % 60)} soniya")
    print("=" * 70)

def main():
    parser = argparse.ArgumentParser(description="Retro Football Shorts Avtomatizatsiyasi")
    parser.add_argument("--url", type=str, help="Yakka YouTube Shorts havolasi", default="")
    parser.add_argument("--file", type=str, help="Linklar ro'yxati yozilgan fayl (links.txt)", default="")
    parser.add_argument("--scheduler", action="store_true", help="24/7 Kunlik rejali joylovchini ishga tushirish")
    args = parser.parse_args()

    if args.scheduler:
        from modules.scheduler import DailyScheduler
        DailyScheduler().run_scheduler_loop()
        return

    if args.file and os.path.exists(args.file):
        with open(args.file, "r", encoding="utf-8") as f:
            urls = [line.strip() for line in f if line.strip()]
        asyncio.run(batch_process(urls))
        return

    url = args.url.strip()
    if not url:
        print("👉 Havolalarni kiriting:")
        user_input = sys.stdin.read().strip() if not sys.stdin.isatty() else input("Havolalar: ").strip()
        urls = [u.strip() for u in user_input.replace(",", "\n").split("\n") if u.strip()]
    else:
        urls = [url]

    if not urls:
        print("❌ Video havolasi kiritilmadi!")
        sys.exit(1)

    if len(urls) == 1:
        asyncio.run(process_shorts_pipeline(urls[0]))
    else:
        asyncio.run(batch_process(urls))

if __name__ == "__main__":
    main()
