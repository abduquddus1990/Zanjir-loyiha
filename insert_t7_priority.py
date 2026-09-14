import sqlite3

conn = sqlite3.connect("data/shorts_database.db")
cur = conn.cursor()

video_id = "b_SGXlEy118"
title = "Real Madrid vs PSG UCL 21/22"
orig_url = "https://youtube.com/shorts/b_SGXlEy118"
proc_file = "/home/ubuntu/Zanjir-loyiha/output/retro_20260907_081028.mp4"

cur.execute("""
    INSERT OR REPLACE INTO processed_videos 
    (video_id, title, original_url, processed_file, status, uploaded_youtube, uploaded_instagram, created_at)
    VALUES (?, ?, ?, ?, 'ready', 0, 0, '2026-08-01 00:00:00')
""", (video_id, title, orig_url, proc_file))
conn.commit()
print("Video successfully added to DB with priority #1!")
