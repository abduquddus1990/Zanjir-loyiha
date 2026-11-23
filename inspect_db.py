import sqlite3
import json

db_path = "/home/ubuntu/Zanjir-loyiha/data/shorts_database.db"
conn = sqlite3.connect(db_path)
cur = conn.cursor()

print("--- Tables in DB ---")
cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
print(cur.fetchall())

print("\n--- Columns in telegram_mirrored_posts ---")
try:
    cur.execute("PRAGMA table_info(telegram_mirrored_posts);")
    for col in cur.fetchall():
        print(col)
except Exception as e:
    print(e)

print("\n--- Recent 20 posts in telegram_mirrored_posts ---")
try:
    cur.execute("SELECT post_id, status, media_type, posted_at, SUBSTR(raw_text, 1, 60), SUBSTR(translated_text, 1, 60) FROM telegram_mirrored_posts ORDER BY posted_at DESC LIMIT 20;")
    rows = cur.fetchall()
    for r in rows:
        print(r)
except Exception as e:
    print(e)

conn.close()
