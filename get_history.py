import sqlite3
conn = sqlite3.connect('data/shorts_database.db')
c = conn.cursor()
rows = c.execute('SELECT post_id, media_type, raw_text, posted_at FROM telegram_mirrored_posts ORDER BY posted_at DESC LIMIT 30').fetchall()
print(f'Total mirrored posts found: {len(rows)}')
for r in rows:
    print(f'[{r[3]}] {r[0]} ({r[1]}): {r[2][:70]}...')
