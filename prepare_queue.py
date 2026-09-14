import os
import sys
import json
import sqlite3
import subprocess
import glob
from datetime import datetime

base_dir = r"C:\Zanjir-loyiha"
sys.path.append(base_dir)
os.chdir(base_dir)

from modules.database import VideoDatabase
from modules.channel_scraper import ChannelScraper
from modules.shorts_uniquifier import ShortsUniquifier

SSH_KEY = os.path.expandvars(r"%USERPROFILE%\Downloads\ssh-key-2026-08-19.key")
VPS_HOST = "ubuntu@193.123.67.7"
VPS_DIR = "/home/ubuntu/Zanjir-loyiha"

def prepare_and_sync_queue(target_count=10):
    print(f"\n=======================================================")
    print(f"🚀 [PREPARE QUEUE] {target_count} ta yangi 1080p video tayyorlash va serverga sinxronlash...")
    print(f"=======================================================\n")

    db = VideoDatabase()
    scraper = ChannelScraper(db=db)
    uniquifier = ShortsUniquifier()

    source_channels = [
        "https://youtube.com/@FT2005xc/shorts",
        "https://youtube.com/@golazogoal616/shorts",
        "https://youtube.com/@ronaldoreacts/shorts"
    ]

    print(f"🔍 [1/3] Manba kanallaridan yangi (ishlanmagan) linklar qidirilmoqda...")
    new_shorts = scraper.fetch_multiple_channels_shorts(source_channels, limit_per_channel=target_count)

    prepared_items = []
    print(f"⚡ [2/3] Topilgan {len(new_shorts)} ta rolik 1080p Full HD sifatda tahrirlanmoqda...")
    for item in new_shorts:
        if len(prepared_items) >= target_count:
            break

        vid_id = item["id"]
        url = item["url"]
        title = item["title"]

        if db.is_processed(vid_id):
            continue

        print(f"\n🎬 [{len(prepared_items)+1}/{target_count}] Yuklab olinmoqda va tahrirlanmoqda: {title}")
        try:
            raw_path, v_title = uniquifier.download_short(url)
            final_path, cover_img = uniquifier.process_and_uniquify(raw_path, v_title)
            
            # Lokal bazaga saqlash
            db.add_processed_video(vid_id, v_title, url, final_path)
            
            filename = os.path.basename(final_path)
            cover_filename = os.path.basename(cover_img)
            server_video_path = f"{VPS_DIR}/output/{filename}"
            server_cover_path = f"{VPS_DIR}/output/{cover_filename}"

            prepared_items.append({
                "video_id": vid_id,
                "title": v_title,
                "url": url,
                "local_video": final_path,
                "local_cover": cover_img,
                "server_video": server_video_path,
                "server_cover": server_cover_path
            })
            print(f"✅ Tayyorlandi: {final_path}")
        except Exception as e:
            print(f"⚠️ Xatolik ({title}): {e}")

    if not prepared_items:
        print("\nℹ️ Hozircha yangi ishlanmagan video topilmadi!")
        return

    print(f"\n📡 [3/3] {len(prepared_items)} ta tayyor video fayl va muqova serverga yuklanmoqda (SCP)...")
    sync_payload = []
    for item in prepared_items:
        local_v = item["local_video"]
        local_c = item["local_cover"]
        
        # SCP orqali serverning output jildiga nusxalash
        cmd_scp_v = f'scp -i "{SSH_KEY}" "{local_v}" {VPS_HOST}:{VPS_DIR}/output/'
        cmd_scp_c = f'scp -i "{SSH_KEY}" "{local_c}" {VPS_HOST}:{VPS_DIR}/output/'
        subprocess.run(cmd_scp_v, shell=True, check=True)
        subprocess.run(cmd_scp_c, shell=True, check=True)
        
        sync_payload.append({
            "video_id": item["video_id"],
            "title": item["title"],
            "url": item["url"],
            "processed_file": item["server_video"]
        })

    # Serverga JSON orqali bazaga kiritish buyrug'i
    payload_file = os.path.join(base_dir, "data", "temp_sync.json")
    os.makedirs(os.path.dirname(payload_file), exist_ok=True)
    with open(payload_file, "w", encoding="utf-8") as f:
        json.dump(sync_payload, f, ensure_ascii=False, indent=2)

    cmd_scp_json = f'scp -i "{SSH_KEY}" "{payload_file}" {VPS_HOST}:{VPS_DIR}/data/temp_sync.json'
    subprocess.run(cmd_scp_json, shell=True, check=True)

    cmd_scp_importer = f'scp -i "{SSH_KEY}" "{base_dir}\\import_synced_queue.py" {VPS_HOST}:{VPS_DIR}/import_synced_queue.py'
    subprocess.run(cmd_scp_importer, shell=True, check=True)
    cmd_ssh_db = f'ssh -i "{SSH_KEY}" {VPS_HOST} "cd {VPS_DIR} && source venv/bin/activate && python3 import_synced_queue.py"'
    subprocess.run(cmd_ssh_db, shell=True, check=True)

    print(f"\n🎉 TABRIKLAYMIZ! {len(prepared_items)} ta video server navbatiga 100% muvaffaqiyatli yuklandi!")
    print(f"⏰ Serverdagi 24/7 avtopilot endi ushbu videolarni har kuni 08:00, 18:00, 21:00, 23:30 da avtomatik barcha kanallaringizga chiqaradi!")

if __name__ == "__main__":
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    prepare_and_sync_queue(target_count=count)
