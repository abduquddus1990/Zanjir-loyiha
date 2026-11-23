import sqlite3
import re
import sys
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

db_path = "/home/ubuntu/Zanjir-loyiha/data/shorts_database.db"
conn = sqlite3.connect(db_path)
cur = conn.cursor()

cur.execute("SELECT count(*) FROM telegram_mirrored_posts WHERE status='posted';")
print(f"Total posted records in db: {cur.fetchone()[0]}")

cur.execute("SELECT post_id, raw_text, translated_text, posted_at FROM telegram_mirrored_posts WHERE status='posted' ORDER BY posted_at DESC;")
rows = cur.fetchall()

flagged = []
for post_id, raw, trans, dt in rows:
    r_lower = (raw or "").lower()
    t_lower = (trans or "").lower()
    
    # Ad patterns in Russian / Uzbek
    ad_words = [
        "1xbet", "1win", "melbet", "mostbet", "parimatch", "linebet", 
        "ставка", "ставки", "stavka", "розыгрыш", "конкурс", "подпишись", 
        "канальчик", "канал", "реклама", "промокод", "бонус", "casino", 
        "казино", "фембой", "участвовать", "giveaway", "hamkor", "sponsor",
        "yutuqli", "sovrin"
    ]
    is_ad = any(w in r_lower for w in ad_words) or any(w in t_lower for w in ["tanlovimiz", "ishtirok eti", "obuna bo'ling", "kanalimizga xush kelibsiz", "femboy", "reklama", "stavka"])
    
    # Score patterns: digits like 2:1 or 2-0 with match context
    score_digits = re.search(r'\b\d+\s*[-:]\s*\d+\b', r_lower)
    score_words = any(w in r_lower for w in ["счет", "счёт", "гол", "гооол", "матч", "тайм", "ft:", "ht:", "live", "финал", "итог матча", "окончен", "счетом", "счётом"])
    uz_score_words = any(w in t_lower for w in ["hisob", "o'yin tugadi", "o'yin yakunlandi", "durang", "taym", "schet"])
    
    is_score = bool(score_digits and (score_words or uz_score_words))
    
    if is_ad or is_score:
        flagged.append((post_id, dt, raw, trans, is_ad, is_score))

print(f"Total flagged across all db: {len(flagged)}")
for post_id, dt, raw, trans, is_ad, is_score in flagged:
    tag = "AD" if is_ad else ""
    if is_score:
        tag += (" + " if tag else "") + "SCORE"
    print(f"\n[{tag}] {post_id} ({dt})")
    print(f"RAW: {raw[:100]}")
    print(f"UZ : {trans[:100]}")

conn.close()
