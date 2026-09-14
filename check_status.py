import sqlite3

conn = sqlite3.connect("data/shorts_database.db")
c = conn.cursor()
c.execute("SELECT status, COUNT(*) FROM processed_videos GROUP BY status")
rows = c.fetchall()
print("📊 BAZA HOLATI:")
for r in rows:
    print(f" - Status: {r[0]} -> {r[1]} ta video")
conn.close()
