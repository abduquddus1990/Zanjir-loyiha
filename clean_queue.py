import sqlite3
import os

db_path = r"C:\Zanjir-loyiha\data\shorts_database.db"
conn = sqlite3.connect(db_path)
c = conn.cursor()

# Mark all Argentina vs Mexico and other previously processed duplicates as uploaded
c.execute("UPDATE processed_videos SET status = 'uploaded' WHERE title LIKE '%Argentina vs Mexico%'")
conn.commit()

c.execute("SELECT video_id, title, status, processed_file FROM processed_videos WHERE status = 'ready' ORDER BY created_at ASC LIMIT 10")
rows = c.fetchall()

print("=" * 70)
print("📋 NAVBATDAGI 10 TA ENG YANGI VA TAKRORLANMAS VIDEOLAR:")
print("=" * 70)
for idx, r in enumerate(rows, 1):
    exists = os.path.exists(r[3])
    print(f"{idx}. [{r[0]}] {r[1]} (Fayl mavjud: {exists})")

c.execute("SELECT COUNT(*) FROM processed_videos WHERE status = 'ready'")
ready_count = c.fetchone()[0]
print(f"\n📊 Jami navbatda turgan unikal videolar soni: {ready_count} ta")
conn.close()
