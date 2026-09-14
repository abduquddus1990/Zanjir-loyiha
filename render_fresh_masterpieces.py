import os
import sys
import json
import sqlite3
import subprocess
from datetime import datetime

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

base_dir = r"C:\Zanjir-loyiha"
sys.path.append(base_dir)

from modules.shorts_uniquifier import ShortsUniquifier

SSH_KEY = os.path.expandvars(r"%USERPROFILE%\Downloads\ssh-key-2026-08-19.key")
VPS_HOST = "ubuntu@193.123.67.7"
VPS_DIR = "/home/ubuntu/Zanjir-loyiha"

MATCHES = [
    {
        "video_id": "barca_real_2011",
        "title": "Barcelona vs Real Madrid | 2011 El Clasico",
        "raw_file": os.path.join(base_dir, "downloads", "short_raw_20260824_103011.mp4"),
        "url": "https://youtube.com/shorts/4elCxpmJFqQ"
    },
    {
        "video_id": "barca_manutd_2019",
        "title": "Barcelona vs Manchester United | UCL 2019",
        "raw_file": os.path.join(base_dir, "downloads", "test_ft2005.mp4"),
        "url": "https://youtube.com/shorts/F757FErzw2M"
    },
    {
        "video_id": "manutd_chelsea_2008",
        "title": "Manchester United vs Chelsea | UCL 2008 Final",
        "raw_file": os.path.join(base_dir, "downloads", "short_raw_20260824_103207.mp4"),
        "url": "https://youtube.com/shorts/G6xFCK09iQY"
    },
    {
        "video_id": "real_dortmund_ucl",
        "title": "Real Madrid vs Borussia Dortmund | UCL",
        "raw_file": os.path.join(base_dir, "downloads", "short_raw_20260824_103532.mp4"),
        "url": "https://youtube.com/shorts/-gdRh31cE6E"
    },
    {
        "video_id": "liverpool_chelsea_ucl",
        "title": "Liverpool vs Chelsea | UCL Semifinal",
        "raw_file": os.path.join(base_dir, "downloads", "short_raw_20260824_104019.mp4"),
        "url": "https://youtube.com/shorts/NmC29epLY_8"
    },
    {
        "video_id": "milan_inter_derby",
        "title": "AC Milan vs Inter Milan | Derby della Madonnina",
        "raw_file": os.path.join(base_dir, "downloads", "short_raw_20260824_104353.mp4"),
        "url": "https://youtube.com/shorts/X3byF_2v2ZQ"
    },
    {
        "video_id": "juve_real_ucl",
        "title": "Juventus vs Real Madrid | UCL Legend Match",
        "raw_file": os.path.join(base_dir, "downloads", "short_raw_20260824_104656.mp4"),
        "url": "https://youtube.com/shorts/yH9DnB5Udko"
    },
    {
        "video_id": "arsenal_manutd_epl",
        "title": "Arsenal vs Manchester United | EPL Epic Clash",
        "raw_file": os.path.join(base_dir, "downloads", "short_raw_20260824_105211.mp4"),
        "url": "https://youtube.com/shorts/5OVRCpuxR98"
    },
    {
        "video_id": "bayern_psg_ucl",
        "title": "Bayern Munich vs Paris Saint-Germain | UCL Final",
        "raw_file": os.path.join(base_dir, "downloads", "short_raw_20260824_105714.mp4"),
        "url": "https://youtube.com/shorts/E_zD1e9qg0g"
    }
]

def main():
    print("=" * 70)
    print("🚀 TABIIY FORMATDAGI VIDEOLARNI MONTAJ QILISH VA SERVERGA YUKLASH")
    print("=" * 70)

    uniquifier = ShortsUniquifier()
    rendered_list = []

    for idx, m in enumerate(MATCHES, 1):
        raw_p = m["raw_file"]
        title = m["title"]
        vid_id = m["video_id"]
        url = m["url"]

        if not os.path.exists(raw_p):
            print(f"⚠️ Raw fayl topilmadi: {raw_p}")
            continue

        print(f"\n🎬 [{idx}/{len(MATCHES)}] Render qilinmoqda: {title}")
        try:
            out_file, cover_file = uniquifier.process_and_uniquify(raw_p, title)
            rendered_list.append({
                "video_id": vid_id,
                "title": title,
                "url": url,
                "local_video": out_file,
                "local_cover": cover_file,
                "server_video": f"{VPS_DIR}/output/{os.path.basename(out_file)}",
                "server_cover": f"{VPS_DIR}/output/{os.path.basename(cover_file)}"
            })
            print(f"✅ Render tayyor: {out_file}")
        except Exception as e:
            print(f"⚠️ Montaj xatoligi ({title}): {e}")

    print(f"\n📡 Jami {len(rendered_list)} ta video serverga yuklanmoqda...")
    sync_payload = []

    for item in rendered_list:
        v_file = item["local_video"]
        c_file = item["local_cover"]
        
        # SCP video and cover
        subprocess.run(["scp", "-i", SSH_KEY, v_file, f"{VPS_HOST}:{VPS_DIR}/output/"], check=True)
        if os.path.exists(c_file):
            subprocess.run(["scp", "-i", SSH_KEY, c_file, f"{VPS_HOST}:{VPS_DIR}/output/"], check=True)

        sync_payload.append({
            "video_id": item["video_id"],
            "title": item["title"],
            "url": item["url"],
            "processed_file": item["server_video"]
        })

    # Serverdagi bazaga faqat ushbu yangi videolarni navbatga kiritish
    temp_json = os.path.join(base_dir, "data", "temp_sync.json")
    with open(temp_json, "w", encoding="utf-8") as f:
        json.dump(sync_payload, f, ensure_ascii=False, indent=2)

    subprocess.run(["scp", "-i", SSH_KEY, temp_json, f"{VPS_HOST}:{VPS_DIR}/data/temp_sync.json"], check=True)

    # Serverda bazani yangilash
    subprocess.run(["scp", "-i", SSH_KEY, os.path.join(base_dir, "update_queue_remote.py"), f"{VPS_HOST}:{VPS_DIR}/update_queue_remote.py"], check=True)
    res = subprocess.run(["ssh", "-n", "-o", "StrictHostKeyChecking=no", "-i", SSH_KEY, VPS_HOST, f"cd {VPS_DIR} && venv/bin/python3 update_queue_remote.py"], capture_output=True, text=True, check=True)
    print(res.stdout)
    print("🎉 BARCHA YUKLASH VA YANGILASH ISHLARI YAKUNLANDI!")

if __name__ == "__main__":
    main()
