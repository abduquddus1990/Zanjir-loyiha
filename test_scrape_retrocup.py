import requests
import bs4
import json
import re
from deep_translator import GoogleTranslator

translator = GoogleTranslator(source='auto', target='uz')

url = "https://t.me/s/retrocupfootball"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
}

res = requests.get(url, headers=headers)
soup = bs4.BeautifulSoup(res.text, 'html.parser')
messages = soup.find_all('div', class_='tgme_widget_message')
print(f"Jami topilgan xabarlar soni: {len(messages)}")

parsed_posts = []
for m in messages[-10:]:
    post_id = m.get('data-post', '')
    if not post_id:
        continue
    
    # Matn
    text_elem = m.find('div', class_='tgme_widget_message_text')
    raw_text = text_elem.text.strip() if text_elem else ""
    
    # Rasmlar (Single yoki Media Group / Album)
    photos = []
    photo_wrap = m.find_all('a', class_='tgme_widget_message_photo_wrap')
    for p in photo_wrap:
        style = p.get('style', '')
        match = re.search(r"background-image:url\('([^']+)'\)", style)
        if match:
            photos.append(match.group(1))

    # Videolar
    videos = []
    video_elem = m.find_all('video', class_='tgme_widget_message_video')
    for v in video_elem:
        src = v.get('src')
        if src:
            videos.append(src)

    # Ruschadan O'zbekchaga tarjima
    translated_text = ""
    if raw_text:
        try:
            # Agar ortiqcha kanal reklamasi bo'lsa tozalash
            clean_raw = re.sub(r'https://t\.me/\S+', '', raw_text)
            clean_raw = re.sub(r'@\w+', '', clean_raw).strip()
            if clean_raw:
                translated_text = translator.translate(clean_raw)
        except Exception as e:
            translated_text = raw_text

    parsed_posts.append({
        "post_id": post_id,
        "raw_text": raw_text[:80],
        "translated_text": translated_text[:80],
        "photos_count": len(photos),
        "photos": photos,
        "videos_count": len(videos),
        "videos": videos
    })

print(json.dumps(parsed_posts, indent=2, ensure_ascii=False))
