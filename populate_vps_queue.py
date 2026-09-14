import os
import sqlite3
import glob

base_dir = r"/home/ubuntu/Zanjir-loyiha"
db_path = os.path.join(base_dir, "data", "shorts_database.db")
output_dir = os.path.join(base_dir, "output")

conn = sqlite3.connect(db_path)
c = conn.cursor()

# Barcha output dagi .mp4 fayllarni tekshirish
mp4_files = sorted(glob.glob(os.path.join(output_dir, "retro_*.mp4")))
print(f"Total video files in output: {len(mp4_files)}")

# Faqat _tg yoki boshqa temp bo'lmagan asosiy videolarni olish
valid_videos = [f for f in mp4_files if not f.endswith("_tg.mp4")]
print(f"Valid master videos: {len(valid_videos)}")

updated_count = 0
for v_path in valid_videos:
    fname = os.path.basename(v_path)
    # Check if exists in db
    row = c.execute("SELECT video_id, status, uploaded_youtube, uploaded_instagram FROM processed_videos WHERE processed_file = ? OR processed_file LIKE ?", (v_path, f"%{fname}")).fetchone()
    
    if not row:
        vid_id = fname.replace(".mp4", "")
        title = fname.replace(".mp4", "").replace("_", " ").title()
        c.execute("""
            INSERT INTO processed_videos 
            (video_id, title, original_url, processed_file, status, created_at, uploaded_youtube, uploaded_instagram)
            VALUES (?, ?, ?, ?, 'ready', CURRENT_TIMESTAMP, 0, 0)
        """, (vid_id, title, "https://youtube.com/shorts/" + vid_id, v_path))
        updated_count += 1

conn.commit()

# Hisobot
stats = c.execute("SELECT status, count(*) FROM processed_videos GROUP BY status").fetchall()
print("Stats after populate:", stats)
ready_yt = c.execute("SELECT count(*) FROM processed_videos WHERE uploaded_youtube = 0 OR uploaded_youtube IS NULL").fetchone()[0]
ready_ig = c.execute("SELECT count(*) FROM processed_videos WHERE uploaded_instagram = 0 OR uploaded_instagram IS NULL").fetchone()[0]
print(f"Queue status: YouTube Ready = {ready_yt}, Instagram Ready = {ready_ig}")
