import sqlite3
import os
import json
from datetime import datetime

base_dir = os.path.expanduser("~/Zanjir-loyiha")
db_path = os.path.join(base_dir, "data", "shorts_database.db")
config_path = os.path.join(base_dir, "config.json")
token_path = os.path.join(base_dir, "data", "youtube_token.json")

print("=== CONFIG CHECK ===")
if os.path.exists(config_path):
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    print("Schedule:", cfg.get("daily_video_schedule"))
    print("Auto publish:", cfg.get("auto_publish"))
    print("Channels in config:", list(cfg.get("auto_publish", {}).keys()))
else:
    print("config.json not found!")

print("\n=== YOUTUBE TOKEN CHECK ===")
if os.path.exists(token_path):
    print("Token file exists:", os.path.getsize(token_path), "bytes")
    try:
        with open(token_path, "r", encoding="utf-8") as f:
            t = json.load(f)
        print("Token keys:", list(t.keys()))
        print("Expiry:", t.get("expiry"))
    except Exception as e:
        print("Token read error:", e)
else:
    print("youtube_token.json NOT FOUND!")

print("\n=== DATABASE CHECK ===")
if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    print("\n--- Processed Videos (Last 10) ---")
    try:
        rows = cur.execute("SELECT video_id, title, status, processed_at, youtube_id FROM processed_videos ORDER BY rowid DESC LIMIT 10").fetchall()
        for r in rows:
            print(f"ID: {r[0]} | Title: {r[1][:30]} | Status: {r[2]} | At: {r[3]} | YT_ID: {r[4]}")
    except Exception as e:
        print("Error reading processed_videos:", e)

    print("\n--- Publication Queue / Pending ---")
    try:
        rows = cur.execute("SELECT video_id, title, status FROM processed_videos WHERE status = 'pending'").fetchall()
        print(f"Pending videos count: {len(rows)}")
    except Exception as e:
        print("Error checking pending:", e)

    print("\n--- Daily Published Slots Today ---")
    try:
        today = datetime.now().strftime("%Y-%m-%d")
        rows = cur.execute("SELECT * FROM daily_published_slots WHERE publish_date = ?", (today,)).fetchall()
        print("Today slots:", rows)
    except Exception as e:
        print("Error checking slots:", e)
else:
    print("Database NOT FOUND!")
