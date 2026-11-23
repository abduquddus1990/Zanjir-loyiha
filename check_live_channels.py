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

def fetch_recent_channel_messages(channel_name, max_count=60):
    all_msgs = []
    before = ""
    while len(all_msgs) < max_count:
        url = f"https://t.me/s/{channel_name}"
        if before:
            url += f"?before={before}"
        r = requests.get(url, headers=headers, timeout=15)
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
        
        # prepend or merge
        batch_ids = {b["id"] for b in batch}
        new_items = [b for b in batch if b["id"] not in {m["id"] for m in all_msgs}]
        if not new_items:
            break
        all_msgs.extend(new_items)
        before = str(min(batch_ids))
        if len(new_items) < 5:
            break

    # sort by id ascending
    all_msgs.sort(key=lambda x: x["id"])
    return all_msgs

for ch in ["romanouzb", "retrofootball_official"]:
    print(f"\n==================== Channel: @{ch} ====================")
    msgs = fetch_recent_channel_messages(ch, 50)
    print(f"Total fetched messages: {len(msgs)}")
    for m in msgs[-15:]:
        clean_text = m['text'].replace('\n', ' ')
        print(f"[{m['id']}] {clean_text[:120]}")

