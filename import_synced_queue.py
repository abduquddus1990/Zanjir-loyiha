import os
import json
import sqlite3

base_dir = os.path.dirname(os.path.abspath(__file__))
json_file = os.path.join(base_dir, "data", "temp_sync.json")
db_file = os.path.join(base_dir, "data", "shorts_database.db")

if os.path.exists(json_file):
    with open(json_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    conn = sqlite3.connect(db_file)
    c = conn.cursor()
    inserted = 0
    for item in data:
        c.execute("""
            INSERT OR REPLACE INTO processed_videos 
            (video_id, title, original_url, processed_file, status, created_at, uploaded_youtube, uploaded_instagram)
            VALUES (?, ?, ?, ?, 'ready', CURRENT_TIMESTAMP, 0, 0)
        """, (item["video_id"], item["title"], item["url"], item["processed_file"]))
        inserted += 1

    conn.commit()
    conn.close()
    print(f"🎉 SERVER BAZASIGA QO'SHILDI: {inserted} ta 1080p video navbatga muvaffaqiyatli kiritildi!")
else:
    print("❌ temp_sync.json fayli topilmadi!")
