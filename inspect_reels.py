import sqlite3
conn = sqlite3.connect('data/shorts_database.db')
c = conn.cursor()
rows = c.execute('SELECT code, banner_text, youtube_title, uzbek_caption, uploaded_at FROM retro_footbally_reels ORDER BY uploaded_at DESC').fetchall()
print(f"Total reels in database: {len(rows)}")
for r in rows:
    print("--- REEL ---")
    print("Code:", r[0])
    print("Banner:", repr(r[1]))
    print("Title:", repr(r[2]))
    print("Date:", r[4])
