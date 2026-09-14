import sqlite3

conn = sqlite3.connect('data/shorts_database.db')
c = conn.cursor()

print("=== READY (PENDING) VIDEOS IN QUEUE ===")
ready_rows = c.execute("SELECT video_id, title, status, uploaded_youtube, uploaded_instagram, processed_file FROM processed_videos WHERE uploaded_youtube = 0 OR uploaded_instagram = 0").fetchall()
for r in ready_rows:
    print(f"ID: {r[0]} | Title: {r[1]} | Status: {r[2]} | YT: {r[3]} | IG: {r[4]}")
    print(f"  File: {r[5]}")

print(f"\nTotal pending: {len(ready_rows)}")
