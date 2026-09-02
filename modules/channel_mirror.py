import os
import sys
import re
import time
import json
import sqlite3
import tempfile
import requests
import bs4
from deep_translator import GoogleTranslator

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

class ChannelMirror:
    def __init__(self, config_path="config.json", source_channel="retrocupfootball"):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.base_dir = base_dir
        self.config_path = config_path if os.path.isabs(config_path) else os.path.join(base_dir, config_path)
        self.source_channel = source_channel
        self.source_url = f"https://t.me/s/{source_channel}"
        self.db_path = os.path.join(base_dir, "data", "shorts_database.db")
        self.config = self._load_config()
        self.bot_token = self.config.get("telegram_bot_token", "")
        self.target_channel = self.config.get("telegram_channel", "@retrofootball_official")
        self.translator = GoogleTranslator(source='auto', target='uz')
        self.temp_dir = os.path.join(base_dir, "downloads", "temp_mirror")
        os.makedirs(self.temp_dir, exist_ok=True)
        self._init_db()

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def _init_db(self):
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS telegram_mirrored_posts (
                    post_id TEXT PRIMARY KEY,
                    raw_text TEXT,
                    translated_text TEXT,
                    media_type TEXT,
                    media_count INTEGER,
                    posted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    status TEXT DEFAULT 'posted'
                )
            """)
            conn.commit()

    def is_posted(self, post_id: str) -> bool:
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM telegram_mirrored_posts WHERE post_id = ?", (post_id,))
            return cursor.fetchone() is not None

    def mark_as_posted(self, post_id: str, raw_text: str, translated_text: str, media_type: str, media_count: int):
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO telegram_mirrored_posts 
                (post_id, raw_text, translated_text, media_type, media_count, posted_at, status)
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP, 'posted')
            """, (post_id, raw_text, translated_text, media_type, media_count))
            conn.commit()

    def clean_and_translate(self, text: str) -> str:
        """Ruscha matnni ortiqcha kanallar reklamalaridan tozalab, o'zbekchaga tarjima qiladi"""
        if not text:
            return ""
        # Reklama va boshqa kanallar linklarini tozalash
        cleaned = re.sub(r'https?://t\.me/\S+', '', text)
        cleaned = re.sub(r't\.me/\S+', '', cleaned)
        cleaned = re.sub(r'@\w+', '', cleaned)
        cleaned = re.sub(r'Ретро Футбол\s*\|\s*Retro Football', '', cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r'Ретро Футбол', '', cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r'Retro Football', '', cleaned, flags=re.IGNORECASE)
        cleaned = cleaned.strip()

        if not cleaned:
            return ""

        # O'zbek tiliga tarjima (4 marta qayta urinish)
        for attempt in range(4):
            try:
                translated = self.translator.translate(cleaned)
                if translated and "500" not in translated and "Error" not in translated and len(translated) > 2:
                    return translated.strip()
                time.sleep(1.5)
            except Exception:
                time.sleep(1.5)

        # Agar tarjima serveri javob bermasa, xom ruscha matn ketmasligi uchun bo'sh qaytaradi
        return ""

    def format_caption(self, translated_text: str) -> str:
        """Kanalimizning rasmiy dizayn footerini qo'shadi"""
        fb_page = self.config.get("facebook_page", "https://facebook.com/retrofootballofficial")
        yt_page = self.config.get("youtube_channel", "https://youtube.com/@retrofootball_official")
        ig_page = self.config.get("instagram_account", "https://instagram.com/retrofootball_official")
        tg_page = "https://t.me/retrofootball_official"

        footer = (
            f"\n\n🔥 <b>Futbol olamining eng sara va afsonaviy lahzalari!</b>\n\n"
            f"<b>Bizni kuzatib boring:</b>\n"
            f"📺 <a href=\"{yt_page}\">YouTube</a> | "
            f"📸 <a href=\"{ig_page}\">Instagram</a>\n"
            f"📘 <a href=\"{fb_page}\">Facebook</a> | "
            f"✈️ <a href=\"{tg_page}\">Telegram</a>"
        )

        full_caption = translated_text + footer if translated_text else footer.strip()
        return full_caption[:1024]

    def _download_file(self, url: str, ext: str = ".jpg") -> str | None:
        """Media faylni vaqtinchalik xotiraga yuklaydi"""
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        }
        try:
            r = requests.get(url, headers=headers, timeout=30, stream=True)
            if r.status_code == 200:
                tmp_path = os.path.join(self.temp_dir, f"mirror_{int(time.time()*1000)}_{os.getpid()}{ext}")
                with open(tmp_path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=65536):
                        f.write(chunk)
                return tmp_path
        except Exception as e:
            print(f"⚠️ Faylni yuklab olishda xatolik ({url[:50]}...): {e}")
        return None

    def fetch_latest_posts(self) -> list[dict]:
        """Manba kanalidan so'nggi postlarni parse qiladi"""
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        }
        try:
            res = requests.get(self.source_url, headers=headers, timeout=15)
            if res.status_code != 200:
                print(f"⚠️ Telegram kanaliga ulanishda xatolik: HTTP {res.status_code}")
                return []
            
            soup = bs4.BeautifulSoup(res.text, 'html.parser')
            messages = soup.find_all('div', class_='tgme_widget_message')
            posts = []

            for m in messages:
                post_id = m.get('data-post', '')
                if not post_id or self.is_posted(post_id):
                    continue

                text_elem = m.find('div', class_='tgme_widget_message_text')
                raw_text = text_elem.text.strip() if text_elem else ""

                # Rasmlar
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

                media_type = "text"
                if len(photos) > 1 or len(videos) > 1 or (photos and videos):
                    media_type = "media_group"
                elif photos:
                    media_type = "photo"
                elif videos:
                    media_type = "video"

                posts.append({
                    "post_id": post_id,
                    "raw_text": raw_text,
                    "photos": photos,
                    "videos": videos,
                    "media_type": media_type
                })

            return posts
        except Exception as e:
            print(f"⚠️ fetch_latest_posts xatoligi: {e}")
            return []

    def post_single_message(self, post_data: dict) -> bool:
        """Aynan 1 ta postni tarjima qilib Telegram kanalga chiqaradi"""
        post_id = post_data["post_id"]
        raw_text = post_data["raw_text"]
        photos = post_data["photos"]
        videos = post_data["videos"]
        media_type = post_data["media_type"]

        print(f"\n📥 Yangi post aniqlandi: {post_id} (Media: {media_type})...")
        translated_text = self.clean_and_translate(raw_text)
        caption = self.format_caption(translated_text)

        bot_url = f"https://api.telegram.org/bot{self.bot_token}"
        downloaded_temp_files = []

        try:
            # 1. BITTA RASM (Single Photo)
            if media_type == "photo" and len(photos) == 1:
                local_file = self._download_file(photos[0], ".jpg")
                if local_file and os.path.exists(local_file):
                    downloaded_temp_files.append(local_file)
                    with open(local_file, "rb") as f:
                        res = requests.post(f"{bot_url}/sendPhoto", data={
                            "chat_id": self.target_channel,
                            "caption": caption,
                            "parse_mode": "HTML"
                        }, files={"photo": f}, timeout=40)
                    if res.status_code == 200:
                        self.mark_as_posted(post_id, raw_text, translated_text, "photo", 1)
                        print(f"✅ Rasm muvaffaqiyatli kanalga e'lon qilindi: {post_id}")
                        return True
                    else:
                        print(f"⚠️ sendPhoto xatoligi: {res.text}")

            # 2. BITTA VIDEO (Single Video)
            elif media_type == "video" and len(videos) == 1:
                local_file = self._download_file(videos[0], ".mp4")
                if local_file and os.path.exists(local_file):
                    downloaded_temp_files.append(local_file)
                    with open(local_file, "rb") as f:
                        res = requests.post(f"{bot_url}/sendVideo", data={
                            "chat_id": self.target_channel,
                            "caption": caption,
                            "parse_mode": "HTML"
                        }, files={"video": f}, timeout=90)
                    if res.status_code == 200:
                        self.mark_as_posted(post_id, raw_text, translated_text, "video", 1)
                        print(f"✅ Video muvaffaqiyatli kanalga e'lon qilindi: {post_id}")
                        return True
                    else:
                        print(f"⚠️ sendVideo xatoligi: {res.text}")

            # 3. BIR NECHTA MEDIA (Media Group / Album)
            elif media_type == "media_group":
                media_json = []
                files_payload = {}
                file_handles = []

                for idx, ph_url in enumerate(photos[:10]):
                    loc = self._download_file(ph_url, ".jpg")
                    if loc:
                        downloaded_temp_files.append(loc)
                        attach_name = f"photo_{idx}"
                        fh = open(loc, "rb")
                        file_handles.append(fh)
                        files_payload[attach_name] = fh
                        item = {"type": "photo", "media": f"attach://{attach_name}"}
                        if idx == 0:
                            item["caption"] = caption
                            item["parse_mode"] = "HTML"
                        media_json.append(item)

                for idx, vd_url in enumerate(videos[:10 - len(media_json)]):
                    loc = self._download_file(vd_url, ".mp4")
                    if loc:
                        downloaded_temp_files.append(loc)
                        attach_name = f"video_{idx}"
                        fh = open(loc, "rb")
                        file_handles.append(fh)
                        files_payload[attach_name] = fh
                        item = {"type": "video", "media": f"attach://{attach_name}"}
                        if not media_json:
                            item["caption"] = caption
                            item["parse_mode"] = "HTML"
                        media_json.append(item)

                if media_json:
                    res = requests.post(
                        f"{bot_url}/sendMediaGroup",
                        data={"chat_id": self.target_channel, "media": json.dumps(media_json)},
                        files=files_payload,
                        timeout=120
                    )
                    # Fayl tutqichlarni yopish
                    for fh in file_handles:
                        try:
                            fh.close()
                        except Exception:
                            pass

                    if res.status_code == 200:
                        self.mark_as_posted(post_id, raw_text, translated_text, "media_group", len(media_json))
                        print(f"✅ Media Guruh ({len(media_json)} ta fayl) e'lon qilindi: {post_id}")
                        return True
                    else:
                        print(f"⚠️ sendMediaGroup xatoligi: {res.text}")

            # 4. FAQAT MATN (Text Only)
            elif media_type == "text" and translated_text:
                res = requests.post(f"{bot_url}/sendMessage", data={
                    "chat_id": self.target_channel,
                    "text": caption,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": False
                }, timeout=20)
                if res.status_code == 200:
                    self.mark_as_posted(post_id, raw_text, translated_text, "text", 0)
                    print(f"✅ Matnli xabar kanalga e'lon qilindi: {post_id}")
                    return True
                else:
                    print(f"⚠️ sendMessage xatoligi: {res.text}")

        except Exception as e:
            print(f"⚠️ post_single_message xatoligi: {e}")
        finally:
            # Tozalash
            for tmp in downloaded_temp_files:
                try:
                    if os.path.exists(tmp):
                        os.remove(tmp)
                except Exception:
                    pass

        return False

    def sync_new_posts(self, max_posts=3):
        """Yangi postlarni qidiradi va ketma-ket kanalga joylaydi"""
        new_posts = self.fetch_latest_posts()
        print(f"🔍 [Channel Mirror] {len(new_posts)} ta yangi post topildi.")
        count = 0
        for p in new_posts[-max_posts:]:
            success = self.post_single_message(p)
            if success:
                count += 1
                time.sleep(5)
        print(f"🎉 [Channel Mirror] Jami {count} ta yangi post kanalga o'tkazildi.")
        return count

if __name__ == "__main__":
    mirror = ChannelMirror()
    mirror.sync_new_posts(max_posts=1)
