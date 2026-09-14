import sqlite3
import os

db_path = os.path.expanduser("~/Zanjir-loyiha/data/shorts_database.db")
conn = sqlite3.connect(db_path)
cur = conn.cursor()
rows = cur.execute("SELECT post_id, raw_text, translated_text, posted_at FROM telegram_mirrored_posts ORDER BY rowid DESC LIMIT 5").fetchall()
for r in rows:
    print("--- POST ---")
    print("ID:", r[0])
    print("RAW:", repr(r[1]))
    print("TRANS:", repr(r[2]))
    print("DATE:", r[3])
