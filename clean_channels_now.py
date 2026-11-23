import requests
import bs4
import re
import time

BOT_TOKEN = "8831183905:AAEyY4zzSE-WNZiNv_oiEXJdySxbGsi41ak"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
}

def is_ad_text(text: str) -> tuple[bool, str]:
    t = text.lower()
    
    # 1. Gambling, bookmakers, crypto
    bet_keywords = [
        "1xbet", "1win", "melbet", "mostbet", "parimatch", "linebet", "fonbet", "betandreas",
        "stavka", "ставка", "ставки", "stavkalar", "stavkasi", "promokod", "промокод", "promo code",
        "pul tikish", "depozit", "kazino", "казино", "casino", "kripto", "крипта", "binance"
    ]
    for kw in bet_keywords:
        if re.search(r'\b' + re.escape(kw) + r'\b', t):
            return True, f"Bookmaker/Betting: {kw}"
            
    # 2. Contests, giveaways, розыгрыши
    giveaway_keywords = [
        "konkurs", "конкурс", "giveaway", "гивевей", "розыгрыш", "yutuqli o'yin", "yutuqli", 
        "sovrin", "tanlovimiz", "o'ynaladigan tanlov", "futbolka.*o'ynal", "futbolkasi o'ynal", 
        "futbolka.*yutib", "50 ta futbolka", "50 футболок", "итоги нашего конкурса", "участвовать"
    ]
    for kw in giveaway_keywords:
        if re.search(kw, t):
            return True, f"Giveaway/Contest: {kw}"

    # 3. Third-party channel promos
    promo_keywords = [
        "obuna bo'ling", "obuna bo’ling", "подпишись", "подписывайся", "yangi kanalimiz", 
        "yangi kanal", "новый канал", "kanalimizga xush kelibsiz", "shinamgina", "фембой", "femboy",
        "kanalga o'ting", "kanalga kiring", "pereydi v kanal", "перейти в канал", "homiy", "sponsor", "reklama"
    ]
    for kw in promo_keywords:
        if kw in t:
            # Check if it's just our own footer
            # If "reklama" is just "Raul FIFA'97 reklama qilmoqda" -> exception!
            if kw == "reklama" and ("fifa" in t or "butsa" in t or "rolik" in t or "reklamasi" in t):
                continue
            if kw in ["obuna bo'ling", "obuna bo’ling"] and "@romanouzb" in t and "boshqa" not in t:
                # check if it's an external channel promo
                if "t.me/+" in t or "✅" in t or "sahifasiga obuna" in t:
                    return True, f"External Promo: {kw}"
                continue
            return True, f"Third-party promo: {kw}"
            
    # 4. Invite links
    if "t.me/+" in text or "t.me/joinchat" in text:
        return True, "Invite link"
        
    return False, ""

def is_score_text(text: str) -> tuple[bool, str]:
    t = text.lower()
    
    # 1. Goal announcements (e.g. GOOOOOL, GOL! Liverpul 0-2 MC)
    if re.search(r'\b(го+л|go+l)\b', t):
        if re.search(r'\b\d+\s*[-:]\s*\d+\b', t) or re.search(r"\b\d+['’`]?\s*(daqiq|daqiqa|мин|минут)", t):
            return True, "Live Goal Alert"

    # 2. Starting lineups for live games
    if any(k in t for k in ["boshlang'ich tarkib", "boshlang’ich tarkib", "asosiy tarkiblar", "стартовые составы", "стартовый состав"]):
        if any(k in t for k in ["toshkent vaqti", "мск", "live", "vs", "–", "-"]):
            return True, "Match Starting Lineups"

    # 3. Match scores / Live scores
    # Must have score like 2:1, 0:0, 3-1, 1 - 0
    score_match = re.search(r'\b(\d+)\s*[-:]\s*(\d+)\b', t)
    if score_match:
        # Check if it's a match result
        score_indicators = [
            "hisob:", "hisob", "счет:", "счёт:", "счет", "счёт", "ft:", "ht:", 
            "live", "taym", "тайм", "o'yin tugadi", "o'yin yakunlandi", "o’yin tugadi",
            "матч окончен", "финальный свисток", "перерыв", "tanaffus", 
            "durang", "g'alaba qozondi", "mag'lub etdi", "mag'lubiyatga uchradi"
        ]
        # Avoid retro historical dates (e.g. "1994-yilda Albertini", "1989/1990", "1997/98")
        # Check if digits are reasonable football score digits (0 to 12)
        d1, d2 = int(score_match.group(1)), int(score_match.group(2))
        if d1 <= 15 and d2 <= 15:
            # If it has strong match score words
            for ind in score_indicators:
                if ind in t:
                    # Filter out if it's clearly a retro post with old years
                    if any(yr in t for yr in ["197", "198", "199", "200", "201", "afsonaviy", "retro", "tarixiy"]):
                        # In retro channel, retro scores might be part of history ("1999-yilda Myu 2:1 hisobida...")
                        # But in Romano, there should be NO match scores at all!
                        pass
                    return True, f"Match Score ({ind}: {d1}-{d2})"

    # 4. Romano specific: live match updates
    if any(k in t for k in ["barcha gollar rejimda", "все голы будут в режиме live", "barcha gollar live"]):
        return True, "Romano Live Match Promo"
        
    return False, ""

def fetch_all_channel_messages(channel_name, max_pages=15):
    all_msgs = []
    before = ""
    for _ in range(max_pages):
        url = f"https://t.me/s/{channel_name}"
        if before:
            url += f"?before={before}"
        try:
            r = requests.get(url, headers=HEADERS, timeout=15)
            if r.status_code != 200:
                break
        except Exception as e:
            print(f"Error fetching {url}: {e}")
            break
            
        soup = bs4.BeautifulSoup(r.text, 'html.parser')
        messages = soup.find_all('div', class_='tgme_widget_message')
        if not messages:
            break
            
        batch = []
        for m in messages:
            post_id_str = m.get('data-post', '')
            if not post_id_str:
                continue
            msg_num = int(post_id_str.split('/')[-1])
            time_elem = m.find('time')
            dt = time_elem.get('datetime', '') if time_elem else ''
            text_elem = m.find('div', class_=lambda c: c and 'tgme_widget_message_text' in c)
            text = text_elem.text.strip() if text_elem else ""
            batch.append({"id": msg_num, "post_id": post_id_str, "dt": dt, "text": text})
            
        if not batch:
            break
            
        new_items = [b for b in batch if b["id"] not in {m["id"] for m in all_msgs}]
        if not new_items:
            break
        all_msgs.extend(new_items)
        before = str(min(b["id"] for b in batch))
        
    all_msgs.sort(key=lambda x: x["id"])
    return all_msgs

def delete_telegram_message(channel, msg_id):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/deleteMessage"
    try:
        r = requests.post(url, data={"chat_id": f"@{channel}", "message_id": msg_id}, timeout=15)
        res = r.json()
        return res.get("ok", False), res.get("description", "")
    except Exception as e:
        return False, str(e)

print("--- STARTING TELEGRAM CHANNELS AUDIT AND CLEANUP ---")

# 1. ROMANOUZB
print("\n[1] Auditing @romanouzb...")
romano_msgs = fetch_all_channel_messages("romanouzb", max_pages=15)
print(f"Total messages fetched from @romanouzb: {len(romano_msgs)}")

deleted_romano = 0
for m in romano_msgs:
    text = m["text"]
    if not text:
        continue
    is_ad, ad_why = is_ad_text(text)
    is_score, score_why = is_score_text(text)
    
    if is_ad or is_score:
        reason = ad_why if is_ad else score_why
        print(f"\n❌ Flagged @romanouzb [{m['id']}] ({m['dt']}): {reason}")
        print(f"   Matn: {text.replace(chr(10), ' ')[:100]}...")
        ok, desc = delete_telegram_message("romanouzb", m["id"])
        if ok:
            print(f"   ✅ Muvaffaqiyatli o'chirildi! (Message ID: {m['id']})")
            deleted_romano += 1
        else:
            print(f"   ⚠️ O'chirish imkoni bo'lmadi: {desc}")
        time.sleep(0.5)

print(f"\nTotal deleted from @romanouzb: {deleted_romano}")

# 2. RETROFOOTBALL
print("\n[2] Auditing @retrofootball_official...")
retro_msgs = fetch_all_channel_messages("retrofootball_official", max_pages=15)
print(f"Total messages fetched from @retrofootball_official: {len(retro_msgs)}")

deleted_retro = 0
for m in retro_msgs:
    text = m["text"]
    if not text:
        continue
    is_ad, ad_why = is_ad_text(text)
    # In retro channel, historical retrospectives of great matches (e.g. 1995 Ajax, 2007 Milan) are normal content.
    # But modern live scores or adverts must be removed!
    is_live_score = False
    score_why = ""
    # Only remove live/modern match alerts or betting/contests
    if any(k in text.lower() for k in ["boshlang'ich tarkib", "boshlang’ich tarkib", "asosiy tarkiblar", "toshkent vaqti bilan", "jonli efir"]):
        is_live_score = True
        score_why = "Live Lineup / Match update"
        
    if is_ad or is_live_score:
        reason = ad_why if is_ad else score_why
        print(f"\n❌ Flagged @retrofootball_official [{m['id']}] ({m['dt']}): {reason}")
        print(f"   Matn: {text.replace(chr(10), ' ')[:100]}...")
        ok, desc = delete_telegram_message("retrofootball_official", m["id"])
        if ok:
            print(f"   ✅ Muvaffaqiyatli o'chirildi! (Message ID: {m['id']})")
            deleted_retro += 1
        else:
            print(f"   ⚠️ O'chirish imkoni bo'lmadi: {desc}")
        time.sleep(0.5)

print(f"\nTotal deleted from @retrofootball_official: {deleted_retro}")
print("\n=== CLEANUP COMPLETED ===")
