import sys
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

import requests
import bs4

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
}

def check_range(channel, start_id, end_id):
    print(f"\n=== Channel @{channel} (IDs {start_id}..{end_id}) ===")
    url = f"https://t.me/s/{channel}?before={end_id + 1}"
    r = requests.get(url, headers=headers)
    soup = bs4.BeautifulSoup(r.text, 'html.parser')
    for m in soup.find_all('div', class_='tgme_widget_message'):
        post_id = m.get('data-post', '')
        if not post_id:
            continue
        num = int(post_id.split('/')[-1])
        if start_id <= num <= end_id:
            time_elem = m.find('time')
            dt = time_elem.get('datetime', '') if time_elem else ''
            text_elem = m.find('div', class_=lambda c: c and 'tgme_widget_message_text' in c)
            text = text_elem.text.strip().replace('\n', ' ') if text_elem else ''
            print(f"[{num}] ({dt}) {text[:140]}")

check_range("romanouzb", 1085, 1115)
check_range("retrofootball_official", 670, 705)
