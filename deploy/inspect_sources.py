import os
import sys
import json
import sqlite3

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
config_path = os.path.join(BASE_DIR, "config.json")
db_path = os.path.join(BASE_DIR, "data", "koinot_queue.db")

cfg = json.load(open(config_path, encoding="utf-8"))
print("Current koinot_sources:")
for s in cfg.get("koinot_sources", []):
    print(" -", s)

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    print("\nkoinot_posts stats:")
    for status, count in cur.execute("SELECT status, COUNT(*) FROM koinot_posts GROUP BY status").fetchall():
        print(f" status: {status} -> {count}")
    print("\nveritas_status stats:")
    for status, count in cur.execute("SELECT veritas_status, COUNT(*) FROM koinot_posts GROUP BY veritas_status").fetchall():
        print(f" veritas_status: {status} -> {count}")
    print("\nRecent 5 posts in queue:")
    for r in cur.execute("SELECT id, video_id, status, veritas_status, scheduled_for, veritas_scheduled_for, video_title FROM koinot_posts ORDER BY id DESC LIMIT 5").fetchall():
        print(f" #{r[0]}: {r[1]} | insta:{r[2]} | veritas:{r[3]} | sched:{r[4]} | v_sched:{r[5]} | {r[6][:30] if r[6] else ''}")
