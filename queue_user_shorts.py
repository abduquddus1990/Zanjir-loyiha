import os
import sys
import re
import time

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

base_dir = r"C:\Zanjir-loyiha"
sys.path.append(base_dir)
os.chdir(base_dir)

from modules.database import VideoDatabase
from modules.shorts_uniquifier import ShortsUniquifier

def extract_video_id(url: str) -> str:
    patterns = [
        r'shorts/([a-zA-Z0-9_-]+)',
        r'v=([a-zA-Z0-9_-]+)',
        r'youtu\.be/([a-zA-Z0-9_-]+)'
    ]
    for p in patterns:
        match = re.search(p, url)
        if match:
            return match.group(1)
    return url

URLS = [
    "https://youtube.com/shorts/BkAYVbN3wik?si=QT-ANJxqFWTLFfmS",
    "https://youtube.com/shorts/YSVp0UTZW0U?si=LVs12AE5fMQBjyOr",
    "https://youtube.com/shorts/8yO7A1JrS8U?si=VdJDvubIapUuf3IS",
    "https://youtube.com/shorts/YHoe3J5vtpQ?si=27AdtOx1rae9WoSA",
    "https://youtube.com/shorts/sIL20V5eGXE?si=e5ElSDjT7--wXtCd",
    "https://youtube.com/shorts/CHsZ_gXawAQ?si=kZGTeXnKKSNKYLtf",
    "https://youtube.com/shorts/WJhFZjYmijw?si=2SjYwbxrkC7W0s0H",
    "https://youtube.com/shorts/3kpNhKltIjg?si=cIxwhYIA1fY_pobn",
    "https://youtube.com/shorts/uyMx8b_fG-4?si=CTlaooMY6E3SO4od",
    "https://youtube.com/shorts/RM9RdoY50C8?si=0UARc-jA-NCIAXI3",
    "https://youtube.com/shorts/X3byF_2v2ZQ?si=Agh5xg4CyPIf0B5F",
    "https://youtube.com/shorts/iXt8TiSTJ8s?si=nCDbpFNmYxZAuosd",
    "https://youtube.com/shorts/-Q_QLguFGU0?si=3u_6YEmiPROXjR6l",
    "https://youtube.com/shorts/myztrobTpq4?si=zJ7IM7TBHbFfxpyZ",
    "https://youtube.com/shorts/hS8KaDNGlbg?si=W5MVxgtw6Ke1zN6B",
    "https://youtube.com/shorts/6IgQLn-l-rE?si=2dO0-WnAqxmWh8kV",
    "https://youtube.com/shorts/7dGAlDe5bVU?si=wa3s9vqL499a-IrM"
]

def process_all_to_queue():
    print("=" * 70)
    print(f"🚀 {len(URLS)} TA YANGI SHORTSNI ZAXIRA NAVBATIGA QO'SHISH BOSHLANDI")
    print("=" * 70)

    db = VideoDatabase()
    uniquifier = ShortsUniquifier()

    success = 0
    for idx, url in enumerate(URLS, 1):
        vid_id = extract_video_id(url)
        print(f"\n▶️ [{idx}/{len(URLS)}] Ishlanmoqda: {url} (ID: {vid_id})")

        if db.is_processed(vid_id):
            print(f"⏩ [Bazada mavjud] Bu video allaqachon qayta ishlangan.")
            continue

        try:
            raw_path, title = uniquifier.download_short(url)
            print(f"📥 Yuklab olindi: {title}")
            
            final_path, cover_path = uniquifier.process_and_uniquify(raw_path, title)
            print(f"⚡ Tahrirlandi: {final_path}")

            db.add_processed_video(vid_id, title, url, final_path)
            success += 1
            print(f"✅ Zaxiraga muvaffaqiyatli saqlandi! (Jami tayyor: {success})")
        except Exception as e:
            print(f"⚠️ Xatolik: {e}")

        time.sleep(1)

    stats = db.get_stats()
    print("\n" + "=" * 70)
    print(f"🎉 BARCHA {len(URLS)} TA VIDEO ZAXIRAGA TAYYORLANDI!")
    print(f"📊 Baza holati: Jami {stats['total']} ta, Navbatda {stats['ready_in_queue']} ta, Joylangan {stats['uploaded']} ta")
    print("=" * 70)

if __name__ == "__main__":
    process_all_to_queue()
