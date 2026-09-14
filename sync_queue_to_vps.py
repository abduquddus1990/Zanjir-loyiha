import os
import sys
import sqlite3
import subprocess
import json

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

base_dir = r"C:\Zanjir-loyiha"
sys.path.append(base_dir)

SSH_KEY = os.path.expandvars(r"%USERPROFILE%\Downloads\ssh-key-2026-08-19.key")
VPS_HOST = "ubuntu@193.123.67.7"
VPS_DIR = "/home/ubuntu/Zanjir-loyiha"

def main():
    print("==================================================")
    print("🚀 SINXRONLASH VA NAVBATNI TO'LDIRISH")
    print("==================================================")

    # 1. VPS dagi bazadan mavjud video_id larni olish
    cmd = [
        "ssh", "-n", "-o", "StrictHostKeyChecking=no",
        "-i", SSH_KEY,
        VPS_HOST,
        f"cd {VPS_DIR} && venv/bin/python3 -c \"import sqlite3, json; conn=sqlite3.connect('data/shorts_database.db'); c=conn.cursor(); print(json.dumps([r[0] for r in c.execute('SELECT video_id FROM processed_videos').fetchall()]))\""
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    vps_video_ids = set(json.loads(res.stdout.strip()))
    print(f"📊 Serverda mavjud videolar soni: {len(vps_video_ids)}")

    # 2. Mahalliy kompyuterdagi tayyor (ready) videolarni tekshirish
    local_db_path = os.path.join(base_dir, "data", "shorts_database.db")
    conn = sqlite3.connect(local_db_path)
    c = conn.cursor()
    local_rows = c.execute("SELECT video_id, title, original_url, processed_file FROM processed_videos WHERE status='ready'").fetchall()

    fresh_videos = []
    for vid_id, title, url, proc_file in local_rows:
        if vid_id not in vps_video_ids and os.path.exists(proc_file):
            fresh_videos.append({
                "video_id": vid_id,
                "title": title,
                "original_url": url,
                "local_file": proc_file,
                "filename": os.path.basename(proc_file),
                "server_file": f"{VPS_DIR}/output/{os.path.basename(proc_file)}"
            })

    print(f"✨ Serverga yuklanmagan yangi tayyor videolar: {len(fresh_videos)} ta")

    # 3. Dastlabki 10 ta yangi videoni serverga yuklash
    upload_batch = fresh_videos[:10]
    sync_payload = []

    for idx, item in enumerate(upload_batch, 1):
        l_file = item["local_file"]
        c_file = l_file.replace(".mp4", "_cover.jpg")
        print(f"\n📤 [{idx}/{len(upload_batch)}] Serverga yuborilmoqda: {item['title'][:40]} ({os.path.basename(l_file)})")
        
        # SCP video
        cmd_v = ["scp", "-i", SSH_KEY, l_file, f"{VPS_HOST}:{VPS_DIR}/output/"]
        subprocess.run(cmd_v, check=True)
        
        # SCP cover if exists
        if os.path.exists(c_file):
            cmd_c = ["scp", "-i", SSH_KEY, c_file, f"{VPS_HOST}:{VPS_DIR}/output/"]
            subprocess.run(cmd_c, check=True)

        sync_payload.append({
            "video_id": item["video_id"],
            "title": item["title"],
            "url": item["original_url"],
            "processed_file": item["server_file"]
        })

    # 4. Server bazasiga yangi videolarni 'ready' maqomi bilan kiritish
    temp_json = os.path.join(base_dir, "data", "temp_sync.json")
    with open(temp_json, "w", encoding="utf-8") as f:
        json.dump(sync_payload, f, ensure_ascii=False, indent=2)

    subprocess.run(["scp", "-i", SSH_KEY, temp_json, f"{VPS_HOST}:{VPS_DIR}/data/temp_sync.json"], check=True)
    subprocess.run(["scp", "-i", SSH_KEY, os.path.join(base_dir, "import_synced_queue.py"), f"{VPS_HOST}:{VPS_DIR}/import_synced_queue.py"], check=True)

    cmd_import = [
        "ssh", "-n", "-o", "StrictHostKeyChecking=no",
        "-i", SSH_KEY,
        VPS_HOST,
        f"cd {VPS_DIR} && venv/bin/python3 import_synced_queue.py"
    ]
    res_import = subprocess.run(cmd_import, capture_output=True, text=True, check=True)
    print(res_import.stdout)

    print("🎉 Barcha yangi videolar server navbatiga muvaffaqiyatli qo'shildi!")

if __name__ == "__main__":
    main()
