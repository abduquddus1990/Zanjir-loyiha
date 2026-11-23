import sys
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

import requests
import bs4
import re
import json

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
}

SCORE_PATTERNS = [
    r'\b\d+\s*[-:]\s*\d+\b',   # 2-1, 3:0, etc.
    r'(?i)\b(hisob|schet|счет|hisob:|счет:|ft:|ht:|live|taym|тайм|перерыв|матч окончен|o[\'"]yin tugadi|durang|g[\'"]alaba|mag[\'"]lubiyat)\b',
    r'(?i)(o[\'"]yin yakunlandi|final hushtagi|uchrashuv yakunlandi|penaltilar seriyasi)'
]

AD_PATTERNS = [
    r'(?i)\b(konkurs|giveaway|rozigrish|розыгрыш|futbolka.*yutib|yutuq|sovrin|oqshomgi konkurs)\b',
    r'(?i)\b(1xbet|1win|melbet|mostbet|parimatch|linebet|stavka|stavkalar|stavkasi|bonus|promokod|promo code|promo|prognoz|koeffitsient|pul tikish|depozit|kazino|casino)\b',
    r'(?i)\b(reklama|hamkor|sponsor|homiy|obuna bo[\'"]ling|kanalga o[\'"]ting|kanalga kiring|ro[\'"]yxatdan o[\'"]t)\b',
    r'(?i)\b(kripto|crypto|investitsiya|daromad|pul ishlash)\b'
]

def fetch_channel_messages(channel_name, max_count=200):
    all_msgs = []
    before = ""
    while len(all_msgs) < max_count:
        url = f"https://t.me/s/{channel_name}"
        if before:
            url += f"?before={before}"
        try:
            r = requests.get(url, headers=headers, timeout=15)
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
            text_elem = m.find('div', class_=lambda c: c and 'tgme_widget_message_text' in c)
            text = text_elem.text.strip() if text_elem else ""
            batch.append({"id": msg_num, "post_id": post_id_str, "text": text})
        
        if not batch:
            break
        
        new_items = [b for b in batch if b["id"] not in {m["id"] for m in all_msgs}]
        if not new_items:
            break
        all_msgs.extend(new_items)
        before = str(min(b["id"] for b in batch))
        if len(new_items) < 5:
            break

    all_msgs.sort(key=lambda x: x["id"])
    return all_msgs

for ch in ["romanouzb", "retrofootball_official"]:
    print(f"\n==================== Channel: @{ch} ====================")
    msgs = fetch_channel_messages(ch, 200)
    print(f"Total fetched messages: {len(msgs)}")
    
    suspects = []
    for m in msgs:
        t = m["text"]
        if not t:
            continue
        
        # Check ad
        reasons = []
        for pat in AD_PATTERNS:
            if re.search(pat, t):
                reasons.append(f"AD ({pat})")
                
        # Check score
        # Note: scores usually have digits like 2:1 or 2-0 plus score words or match indication
        has_digits_score = re.search(r'\b\d+\s*[-:]\s*\d+\b', t)
        has_score_word = re.search(r'(?i)\b(hisob|schet|счет|ft:|ht:|live|taym|тайм|перерыв|матч окончен|o[\'"]yin tugadi|durang)\b', t)
        if has_digits_score and has_score_word:
            reasons.append("SCORE (digits+keyword)")
        elif has_score_word and re.search(r'(?i)\b(vs|qarshi|o[\'"]yinda|o[\'"]yinida|uchrashuvda)\b', t):
            reasons.append("SCORE (keyword+match)")
            
        if reasons:
            suspects.append((m, reasons))
            
    print(f"Found {len(suspects)} suspect posts in @{ch}:")
    for m, reasons in suspects:
        print(f"ID: {m['id']} | Reasons: {', '.join(reasons)}")
        clean = m['text'].replace('\n', ' ')
        print(f"Text: {clean[:150]}\n")
