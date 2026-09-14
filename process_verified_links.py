import os
import sys
import json
import sqlite3
import subprocess
import time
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

def main():
    print("=" * 70)
    print("🚀 YOUTUBE LINKLARDAN 100% ANIQ METAMA'LUMOTLAR BILAN ISHLASH")
    print("=" * 70)

    uniquifier = ShortsUniquifier()
    links_file = os.path.join(base_dir, "links.txt")
    if not os.path.exists(links_file):
        print("❌ links.txt topilmadi!")
        return

    with open(links_file, "r", encoding="utf-8") as f:
        urls = [line.strip() for line in f if line.strip() and line.startswith("http")]

    print(f"📋 Jami {len(urls)} ta YouTube havola aniqlandi.\n")

    # Dastlabki 10 ta havolani yuklab, aniq sarlavhalari bilan montaj qilish
    target_count = 8
    processed_items = []

    for idx, url in enumerate(urls, 1):
        if len(processed_items) >= target_count:
            break

        print(f"\n▶️ [{len(processed_items)+1}/{target_count}] Yuklab olinmoqda: {url}")
        try:
            raw_path, vid_id, true_title = uniquifier.download_short(url)
            print(f"📥 Aniqlangan haqiqiy sarlavha: {true_title} (ID: {vid_id})")

            out_file, cover_file = uniquifier.process_and_uniquify(raw_path, true_title)
            
            processed_items.append({
                "video_id": vid_id,
                "title": true_title,
                "url": url,
                "local_video": out_file,
                "local_cover": cover_file,
                "server_video": f"{VPS_DIR}/output/{os.path.basename(out_file)}",
                "server_cover": f"{VPS_DIR}/output/{os.path.basename(cover_file)}"
            })
            print(f"✅ 100% muvaffaqiyatli tayyorlandi: {out_file}")
        except Exception as e:
            print(f"⚠️ Xatolik ({url}): {e}")

        time.sleep(2)

    if not processed_items:
        print("❌ Hech qanday video tayyorlanmadi.")
        return

    print(f"\n📡 {len(processed_items)} ta yangi video serverga yuklanmoqda (SCP)...")
    sync_payload = []

    for item in processed_items:
        v_file = item["local_video"]
        c_file = item["local_cover"]

        subprocess.run(["scp", "-i", SSH_KEY, v_file, f"{VPS_HOST}:{VPS_DIR}/output/"], check=True)
        if os.path.exists(c_file):
            subprocess.run(["scp", "-i", SSH_KEY, c_file, f"{VPS_HOST}:{VPS_DIR}/output/"], check=True)

        sync_payload.append({
            "video_id": item["video_id"],
            "title": item["title"],
            "url": item["url"],
            "processed_file": item["server_video"]
        })

    temp_json = os.path.join(base_dir, "data", "temp_sync.json")
    with open(temp_json, "w", encoding="utf-8") as f:
        json.dump(sync_payload, f, ensure_ascii=False, indent=2)

    subprocess.run(["scp", "-i", SSH_KEY, temp_json, f"{VPS_HOST}:{VPS_DIR}/data/temp_sync.json"], check=True)
    subprocess.run(["scp", "-i", SSH_KEY, os.path.join(base_dir, "update_queue_remote.py"), f"{VPS_HOST}:{VPS_DIR}/update_queue_remote.py"], check=True)

    cmd_db = [
        "ssh", "-n", "-o", "StrictHostKeyChecking=no",
        "-i", SSH_KEY,
        VPS_HOST,
        f"cd {VPS_DIR} && venv/bin/python3 update_queue_remote.py && sudo systemctl restart retrofootball.service"
    ]
    res_db = subprocess.run(cmd_db, capture_output=True, text=True, check=True)
    print(res_db.stdout)

    print("\n🎉 BARCHA VIDEOLAR 100% ANIQ VA XATOSIZ TAYYORLANDI VA SERVERGA JOYLASHDI!")

if __name__ == "__main__":
    main()
