import os
import sys
import time
import json
import sqlite3
from datetime import datetime

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

project_dir = os.path.dirname(os.path.abspath(__file__))
if project_dir:
    os.chdir(project_dir)

from modules.instagram_direct_uploader import InstagramDirectUploader
from modules.multi_publisher import MultiPlatformPublisher

TITLES_MAP = {
    "retro_20260824_103039.mp4": "Manchester United vs Manchester City EPL 2023/24",
    "retro_20260824_103248.mp4": "Cristiano Ronaldo vs Sweden World Cup Playoff 2013",
    "retro_20260824_103631.mp4": "Chelsea vs Barcelona UCL 2011/12 Semifinal",
    "retro_20260824_104104.mp4": "Real Madrid vs Juventus UCL 2017 Final",
    "retro_20260824_104448.mp4": "Lionel Messi vs Bayern Munich UCL 2014/15",
    "retro_20260824_104748.mp4": "AC Milan vs Liverpool UCL 2005 Istanbul Final",
    "retro_20260824_105257.mp4": "Liverpool vs Chelsea UCL 2008/09",
    "retro_20260824_105818.mp4": "Inter Milan vs Arsenal UCL 2003/04",
    "retro_20260824_110121.mp4": "Italy vs Argentina Finalissima 2022",
    "retro_20260824_110352.mp4": "Manchester United vs Chelsea UCL 2007/08 Final",
    "retro_20260824_110942.mp4": "Germany vs Italy Euro 2012",
    "retro_20260824_111354.mp4": "Manchester United vs Bayern Munich UCL 2013/14",
    "retro_20260824_111658.mp4": "Real Madrid vs Manchester City UCL 2023/24",
    "retro_20260824_112037.mp4": "Barcelona vs Real Madrid La Liga 2024/25",
    "retro_20260824_112513.mp4": "Argentina vs Mexico World Cup 2010",
    "retro_20260824_114049.mp4": "Chelsea vs Manchester United EPL 2011/12"
}

def publish_all_instagram_and_telegram():
    print("=" * 70, flush=True)
    print("🚀 BARCHA 16 TA VIDEONI INSTAGRAM REELS VA TELEGRAM KANALGA YUKLASH", flush=True)
    print("=" * 70, flush=True)

    output_dir = "output"
    ig_uploader = InstagramDirectUploader()
    multi_pub = MultiPlatformPublisher()

    # Instagramga bir marta ulanish
    if not ig_uploader.login():
        print("❌ Instagramga ulanib bo'lmadi!", flush=True)
        return

    video_files = sorted([
        f for f in os.listdir(output_dir) 
        if f.startswith("retro_20260824_1") and f.endswith(".mp4")
    ])

    total = len(video_files)
    print(f"📁 Jami {total} ta video topildi.\n", flush=True)

    success_ig = 0
    success_tg = 0

    for i, v_file in enumerate(video_files, 1):
        v_path = os.path.join(output_dir, v_file)
        c_path = v_path.replace(".mp4", "_cover.jpg")
        if not os.path.exists(c_path):
            c_path = ""

        title = TITLES_MAP.get(v_file, "Retro Football Iconic Moment")

        clean_caption = (
            f"⚽ {title}\n\n"
            f"🔥 Relive the most iconic and legendary football moments!\n\n"
            f"Follow us for more:\n"
            f"📺 YouTube: https://youtube.com/@retrofootball_official\n"
            f"📸 Instagram: https://instagram.com/retrofootball_official\n"
            f"✈️ Telegram: https://t.me/retrofootball_official\n"
            f"📘 Facebook: https://facebook.com/retrofootball\n\n"
            f"#shorts #reels #football #retrofootball #soccer #epl #ucl #goals #legendary"
        )

        print(f"\n▶️ [{i}/{total}] Ishlanmoqda: {title}", flush=True)
        print(f"📁 Fayl: {v_file}", flush=True)

        # 1. Instagram Reels ga yuklash (retro_20260824_112037.mp4 allaqachon yuklangan bo'lsa ham)
        try:
            print(f"📸 [{i}/{total}] Instagram Reels'ga yuklanmoqda...", flush=True)
            ig_id = ig_uploader.upload_reel(v_path, clean_caption, thumb_path=c_path)
            if ig_id:
                success_ig += 1
                print(f"✅ Instagramga joylandi! (Media ID: {ig_id})", flush=True)
        except Exception as e:
            print(f"⚠️ Instagram yuklashda xatolik: {e}", flush=True)

        # 2. Telegram kanalga (@retrofootball_official) joylash
        try:
            print(f"✈️ [{i}/{total}] Telegram kanalga joylanmoqda...", flush=True)
            tg_ok, msg_id = multi_pub.post_to_telegram_channel(v_path, title, thumb_path=c_path)
            if tg_ok:
                success_tg += 1
                print(f"✅ Telegram kanalga joylandi!", flush=True)
        except Exception as e:
            print(f"⚠️ Telegram kanalga joylashda xatolik: {e}", flush=True)

        print(f"🏁 [{i}/{total}] Video yakunlandi.", flush=True)

        # Instagram xavfsizligi va spam cheklovlariga tushmaslik uchun 15 soniya oraliq
        if i < total:
            print("⏳ Instagram xavfsizligi uchun 15 soniya kutilmoqda...", flush=True)
            time.sleep(15)

    print("\n" + "=" * 70, flush=True)
    print("🎉 BARCHA YUKLASHLAR YAKUNLANDI!", flush=True)
    print(f"📸 Instagram Reels ga yuklandi: {success_ig}/{total}")
    print(f"✈️ Telegram kanalga yuklandi: {success_tg}/{total}")
    print("=" * 70, flush=True)

if __name__ == "__main__":
    publish_all_instagram_and_telegram()
