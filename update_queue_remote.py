import json
import sqlite3

with open('data/temp_sync.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

conn = sqlite3.connect('data/shorts_database.db')
c = conn.cursor()

# Faqat hali hech qaysi tarmoqqa chiqmagan eski videolarni yangi navbat bilan almashtirish
c.execute("DELETE FROM processed_videos WHERE (uploaded_youtube = 0 OR uploaded_youtube IS NULL) AND (uploaded_instagram = 0 OR uploaded_instagram IS NULL)")

for item in data:
    c.execute('''
        INSERT OR REPLACE INTO processed_videos 
        (video_id, title, original_url, processed_file, status, created_at, uploaded_youtube, uploaded_instagram)
        VALUES (?, ?, ?, ?, 'ready', CURRENT_TIMESTAMP, 0, 0)
    ''', (item['video_id'], item['title'], item['url'], item['processed_file']))

conn.commit()
conn.close()
print(f"🎉 SERVER NAVBATI YANGILANDI: {len(data)} ta 100% aniq sarlavhali video jadvalga joylashtirildi!")
