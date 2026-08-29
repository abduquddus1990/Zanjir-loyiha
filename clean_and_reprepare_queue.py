import sqlite3
import os
import sys

base_dir = r"C:\Zanjir-loyiha"
sys.path.append(base_dir)
os.chdir(base_dir)

db_path = os.path.join(base_dir, "data", "shorts_database.db")
conn = sqlite3.connect(db_path)
c = conn.cursor()

# 1. Eski (24-25 avgustdagi) musiqasiz yoki eski fayllarni bazadan 'uploaded' deb belgilab tozalash
c.execute("UPDATE processed_videos SET status = 'uploaded' WHERE processed_file LIKE '%20260824%' OR processed_file LIKE '%20260825%'")
conn.commit()

# 2. Mavjud bo'lmagan fayllarni ham 'uploaded' qilish
c.execute("SELECT video_id, processed_file FROM processed_videos WHERE status = 'ready'")
rows = c.fetchall()
removed = 0
for vid_id, f_path in rows:
    if not os.path.exists(f_path):
        c.execute("UPDATE processed_videos SET status = 'uploaded' WHERE video_id = ?", (vid_id,))
        removed += 1
conn.commit()

c.execute("SELECT video_id, title, processed_file FROM processed_videos WHERE status = 'ready' ORDER BY created_at ASC")
ready_rows = c.fetchall()

print("=" * 70)
print(f"🧹 BAZA TOZALANDI! (Eski musiqasiz fayllar olib tashlandi: {removed})")
print(f"📊 Navbatdagi haqiqiy yangi va yangi musiqali videolar soni: {len(ready_rows)} ta")
print("=" * 70)
for idx, r in enumerate(ready_rows[:10], 1):
    print(f"{idx}. [{r[0]}] {r[1]} -> {os.path.basename(r[2])}")

conn.close()
