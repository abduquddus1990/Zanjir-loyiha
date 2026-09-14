import os
import sys
import re
import time
import json
import sqlite3
import hashlib
import tempfile
import urllib.request
import urllib.parse
import requests
import bs4

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

class ChannelMirror:
    def __init__(self, config_path="config.json", source_channel=None):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.base_dir = base_dir
        self.config_path = config_path if os.path.isabs(config_path) else os.path.join(base_dir, config_path)
        self.db_path = os.path.join(base_dir, "data", "shorts_database.db")
        self.config = self._load_config()
        self.bot_token = self.config.get("telegram_bot_token", "")
        self.target_channel = self.config.get("telegram_channel", "@retrofootball_official")
        self.temp_dir = os.path.join(base_dir, "downloads", "temp_mirror")
        
        # Ko'p kanalli yo'naltirish (Mirrors routing)
        default_mirrors = [
            {
                "name": "RetroFootball",
                "sources": ["oldschool_football", "retrocupfootball"],
                "target_channel": "@retrofootball_official",
                "footer_type": "retro"
            },
            {
                "name": "RomanoUzb",
                "sources": ["romano_tg"],
                "target_channel": "@romanouzb",
                "footer_type": "romano"
            }
        ]
        self.mirrors = self.config.get("telegram_mirrors", default_mirrors)
        
        # Barcha manbalar ro'yxati (yagona set)
        if source_channel:
            if isinstance(source_channel, list):
                self.source_channels = source_channel
            else:
                self.source_channels = [source_channel]
        else:
            sources_set = []
            for m in self.mirrors:
                for s in m.get("sources", []):
                    if s not in sources_set:
                        sources_set.append(s)
            self.source_channels = sources_set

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
                    content_hash TEXT,
                    raw_text TEXT,
                    translated_text TEXT,
                    media_type TEXT,
                    media_count INTEGER,
                    posted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    status TEXT DEFAULT 'posted'
                )
            """)
            cursor.execute("PRAGMA table_info(telegram_mirrored_posts)")
            cols = [c[1] for c in cursor.fetchall()]
            if "content_hash" not in cols:
                cursor.execute("ALTER TABLE telegram_mirrored_posts ADD COLUMN content_hash TEXT")
            conn.commit()

    def is_posted(self, post_id: str, content_hash: str = "") -> bool:
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM telegram_mirrored_posts WHERE post_id = ?", (post_id,))
            if cursor.fetchone():
                return True
            if content_hash:
                cursor.execute("SELECT 1 FROM telegram_mirrored_posts WHERE content_hash = ?", (content_hash,))
                if cursor.fetchone():
                    return True
            return False

    def mark_as_posted(self, post_id: str, content_hash: str, raw_text: str, translated_text: str, media_type: str, media_count: int):
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO telegram_mirrored_posts 
                (post_id, content_hash, raw_text, translated_text, media_type, media_count, posted_at, status)
                VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, 'posted')
            """, (post_id, content_hash, raw_text, translated_text, media_type, media_count))
            conn.commit()

    def translate_ru_to_uz(self, text: str) -> str:
        """Rus tilidagi matnni 100% aniq va tabiiy o'zbek tiliga tarjima qiladi (ortiqcha smaylik va begona kanal belgilarisiz)"""
        if not text:
            return ""

        # 1. Begona kanallar reklamalari, havolalar va @teglar
        cleaned = re.sub(r'https?://t\.me/\S+', '', text)
        cleaned = re.sub(r't\.me/\S+', '', cleaned)
        cleaned = re.sub(r'@\w+', '', cleaned)
        
        # 2. Tag Unicode belgilarini tozalash (Bayroq emojilari tarjimada xato keltirib chiqarmasligi uchun)
        cleaned = re.sub(r'[\U000E0020-\U000E007F]', '', cleaned)

        # 3. Begona kanallarning brend nomlarini tozalash
        cleaned = re.sub(r'Ретро Футбол\s*\|\s*Retro Football', '', cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r'Ретро Футбол', '', cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r'Retro Football', '', cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r'Футбольный ОЛДскул|Футбольный Олдскул|ОЛДскул|Old School Football|oldschool_football', '', cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r'Фабрицио Романо|Fabrizio Romano|Romano_tg|romano_tg', '', cleaned, flags=re.IGNORECASE)
        
        # 4. So'zlar orasidagi # belgilarini tozalash (#ДельПьеро -> ДельПьеро)
        cleaned = re.sub(r'#(\w+)', r'\1', cleaned)

        # 5. Keraksiz ortiqcha kulgili va belgi smayliklarni tozalash
        cleaned = re.sub(r'[😆😂🤣😁😄😃😍🥰😅🔵🔴⚪️⚫️]+', '', cleaned)
        import html
        for _ in range(2):
            cleaned = html.unescape(cleaned)
        cleaned = re.sub(r'&#(\d+);', lambda m: chr(int(m.group(1))), cleaned)
        cleaned = re.sub(r'&#x([0-9a-fA-F]+);', lambda m: chr(int(m.group(1), 16)), cleaned)

        if not cleaned or len(cleaned) < 3:
            return ""

        # 1-usul: Gemini AI (Eng mukammal va tabiiy o'zbek tili jurnalistikasi)
        api_key = self.config.get("gemini_api_key")
        if api_key:
            models_to_try = ["gemini-3.6-flash", "gemini-3.5-flash", "gemini-flash-latest"]
            for model_name in models_to_try:
                try:
                    import google.generativeai as genai
                    genai.configure(api_key=api_key)
                    model = genai.GenerativeModel(model_name)

                    prompt = f"""
Siz professional o'zbek futbol jurnalistisiz. Quyidagi rus tilidagi futbol postini O'zbek tiliga tabiiy, jonli, jozibador va 100% grammatik to'g'ri qilib tarjima qiling.
Matn:
\"\"\"{cleaned}\"\"\"

TALABLAR:
1. So'zma-so'z emas, ma'noga urg'u berib chiroyli o'zbek tilida yozing.
2. Barcha gaplar to'liq va tugallangan bo'lsin.
3. Hech qanday HTML kodlar (&#39;, &#10;, &quot;) ishlatilmasin, oddiy tutuq belgisi ' va yangi qator ishlatilsin.
4. Faqat tayyor o'zbekcha matnni o'zini qaytaring, hech qanday qo'shimcha izohsiz.
"""
                    resp = model.generate_content(prompt)
                    tr_text = resp.text.strip()
                    for _ in range(2):
                        tr_text = html.unescape(tr_text)
                    tr_text = re.sub(r'&#(\d+);', lambda m: chr(int(m.group(1))), tr_text)
                    tr_text = re.sub(r'[\U000E0020-\U000E007F]', '', tr_text)
                    tr_text = tr_text.replace("&quot;", '"').replace("&amp;", '&').replace("&lt;", '<').replace("&gt;", '>')
                    if tr_text and len(tr_text) >= 3:
                        return tr_text
                except Exception as e:
                    print(f"⚠️ Gemini ({model_name}) tarjima xatoligi: {e}", flush=True)

        # 2-usul: Zaxira Google Translate API
        for attempt in range(3):
            try:
                url = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=ru&tl=uz&dt=t&q=" + urllib.parse.quote(cleaned)
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
                with urllib.request.urlopen(req, timeout=12) as response:
                    res_data = json.loads(response.read().decode('utf-8'))
                    translated = "".join([part[0] for part in res_data[0] if part[0]])
                    if translated and len(translated.strip()) >= 3:
                        res_clean = html.unescape(re.sub(r'[😆😂🤣😁😄😃😍🥰😅🔵🔴⚪️⚫️]+', '', translated).strip())
                        return res_clean
            except Exception:
                time.sleep(1)

        return ""

    def format_caption(self, translated_text: str, footer_type: str = "retro", target_channel: str = "@retrofootball_official") -> str:
        """Kanalning rasmiy brend footerini qo'shadi"""
        if not translated_text or len(translated_text.strip()) < 3:
            return ""

        clean_text = translated_text.strip()
        
        if footer_type == "romano":
            target_username = target_channel.lstrip("@")
            footer = (
                f"\n\n⚡️ <b>Fabrizio Romano rasmiy yangiliklari:</b>\n"
                f"👉 @{target_username}"
            )
        else:
            fb_page = self.config.get("facebook_page", "https://facebook.com/retrofootballofficial")
            yt_page = self.config.get("youtube_channel", "https://youtube.com/@retrofootball_official")
            ig_page = self.config.get("instagram_account", "https://instagram.com/retrofootball_official")
            tg_page = f"https://t.me/{target_channel.lstrip('@')}"

            footer = (
                f"\n\n🔥 <b>Futbol olamining eng sara va afsonaviy lahzalari!</b>\n\n"
                f"<b>Bizni kuzatib boring:</b>\n"
                f"📺 <a href=\"{yt_page}\">YouTube</a> | "
                f"📸 <a href=\"{ig_page}\">Instagram</a>\n"
                f"📘 <a href=\"{fb_page}\">Facebook</a> | "
                f"✈️ <a href=\"{tg_page}\">Telegram</a>"
            )

        full_caption = f"{clean_text}{footer}"
        return full_caption[:1024]

    def _download_file(self, url: str, ext: str = ".jpg") -> str | None:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        }
        try:
            r = requests.get(url, headers=headers, timeout=35, stream=True)
            if r.status_code == 200:
                tmp_path = os.path.join(self.temp_dir, f"mirror_{int(time.time()*1000)}_{os.getpid()}{ext}")
                with open(tmp_path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=65536):
                        f.write(chunk)
                return tmp_path
        except Exception as e:
            print(f"⚠️ Media yuklab olish xatoligi ({url[:50]}...): {e}", flush=True)
        return None

    def fetch_channel_posts(self, channel_name: str) -> list[dict]:
        """Bitta Telegram kanalidagi eng so'nggi postlarni o'qiydi va albomlarni to'g'ri bog'laydi"""
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        }
        url = f"https://t.me/s/{channel_name.lstrip('@')}"
        try:
            res = requests.get(url, headers=headers, timeout=15)
            if res.status_code != 200:
                return []
            
            soup = bs4.BeautifulSoup(res.text, 'html.parser')
            messages = soup.find_all('div', class_='tgme_widget_message')
            posts = []

            # Xabarlarni o'qish
            for m in messages:
                post_id = m.get('data-post', '')
                if not post_id:
                    continue

                text_elem = m.find('div', class_=lambda c: c and 'tgme_widget_message_text' in c)
                raw_text = text_elem.text.strip() if text_elem else ""

                photos = []
                photo_wrap = m.find_all('a', class_='tgme_widget_message_photo_wrap')
                for p in photo_wrap:
                    style = p.get('style', '')
                    match = re.search(r"background-image:url\('([^']+)'\)", style)
                    if match:
                        photos.append(match.group(1))

                videos = []
                video_elem = m.find_all('video', class_='tgme_widget_message_video')
                for v in video_elem:
                    src = v.get('src')
                    if src:
                        videos.append(src)

                # Agar rasm ham, video ham, yetarlicha matn ham bo'lmasa tashlab ketish
                if not photos and not videos and (not raw_text or len(raw_text.strip()) < 15):
                    continue

                # QAT'IY QOIDA: Izohsiz (matnsiz) rasmlarni kanalga kiritmaslik
                if not raw_text or len(raw_text.strip()) < 3:
                    continue

                hash_source = f"{raw_text[:50]}_{len(photos)}_{len(videos)}"
                content_hash = hashlib.md5(hash_source.encode('utf-8')).hexdigest()

                posts.append({
                    "channel": channel_name,
                    "post_id": post_id,
                    "content_hash": content_hash,
                    "raw_text": raw_text,
                    "photos": photos,
                    "videos": videos
                })

            return posts
        except Exception as e:
            print(f"⚠️ Telegram kanal ({channel_name}) o'qishda xatolik: {e}", flush=True)
            return []

    def fetch_latest_posts(self) -> list[dict]:
        """Barcha sozlangan manba kanallaridan postlarni yig'adi"""
        all_posts = []
        for ch in self.source_channels:
            ch_posts = self.fetch_channel_posts(ch)
            all_posts.extend(ch_posts)
        return all_posts

    def catch_up_all_existing_posts(self) -> int:
        """Hozirgacha barcha manba kanallarda chiqqan postlarni 'o'qilgan' deb belgilaydi"""
        caught_count = 0
        all_sources = set()
        for m in self.mirrors:
            for s in m.get("sources", []):
                all_sources.add(s)

        for ch in all_sources:
            posts = self.fetch_channel_posts(ch)
            for p in posts:
                post_id = p["post_id"]
                content_hash = p["content_hash"]
                if not self.is_posted(post_id, content_hash):
                    self.mark_as_posted(post_id, content_hash, p["raw_text"], "CAUGHT_UP", "init", len(p["photos"]) + len(p["videos"]))
                    caught_count += 1
        print(f"📌 [CatchUp] Jami {caught_count} ta eski post bazaga 'o'qilgan' deb belgilandi. Faqat yangi postlar tegishli kanallarga joylanadi.")
        return caught_count

    def sync_new_posts(self, max_posts=1, max_posts_per_channel=1, **kwargs) -> int:
        limit = max_posts if max_posts is not None else max_posts_per_channel
        total_synced = 0
        for mirror in self.mirrors:
            mirror_name = mirror.get("name", "Default")
            sources = mirror.get("sources", [])
            target = mirror.get("target_channel", self.target_channel)
            footer_type = mirror.get("footer_type", "retro")

            for ch in sources:
                posts = self.fetch_channel_posts(ch)
                if not posts:
                    continue

                ch_synced = 0
                for p in posts:
                    if ch_synced >= limit:
                        break

                    post_id = p["post_id"]
                    content_hash = p["content_hash"]
                    raw_text = p["raw_text"]
                    photos = p["photos"]
                    videos = p["videos"]

                    if self.is_posted(post_id, content_hash):
                        continue

                    # Agar matn bo'lmasa, rasm hech qachon yuborilmasin
                    if not raw_text or len(raw_text.strip()) < 3:
                        continue

                    translated_text = self.translate_ru_to_uz(raw_text)
                    if not translated_text or len(translated_text.strip()) < 3:
                        print(f"⚠️ [Telegram Mirror] {post_id} tarjima qilinmagani uchun tashlab ketildi")
                        continue

                    final_caption = self.format_caption(translated_text, footer_type=footer_type, target_channel=target)
                    if not final_caption or len(final_caption.strip()) < 10:
                        continue

                    print(f"\n🔄 [{mirror_name} -> {target}] Yangi izohli post aniqlandi ({post_id}): {translated_text[:60]}...", flush=True)

                    success = False
                    media_type = "photo"
                    media_count = len(photos) + len(videos)

                    if len(photos) == 1 and not videos:
                        tmp_file = self._download_file(photos[0], ".jpg")
                        if tmp_file:
                            success = self._send_photo(tmp_file, final_caption, target_channel=target)
                            if os.path.exists(tmp_file):
                                os.remove(tmp_file)
                        media_type = "photo"

                    elif len(videos) == 1 and not photos:
                        tmp_file = self._download_file(videos[0], ".mp4")
                        if tmp_file:
                            success = self._send_video(tmp_file, final_caption, target_channel=target)
                            if os.path.exists(tmp_file):
                                os.remove(tmp_file)
                        media_type = "video"

                    elif len(photos) + len(videos) > 1:
                        media_files = []
                        for idx, ph in enumerate(photos):
                            f = self._download_file(ph, f"_{idx}.jpg")
                            if f:
                                media_files.append(("photo", f))
                        for idx, vd in enumerate(videos):
                            f = self._download_file(vd, f"_{idx}.mp4")
                            if f:
                                media_files.append(("video", f))

                        if media_files:
                            success = self._send_media_group(media_files, final_caption, target_channel=target)
                            for _, mf in media_files:
                                if os.path.exists(mf):
                                    os.remove(mf)
                        media_type = "media_group"

                    elif not photos and not videos and raw_text:
                        # Matnli xabar (rasmsiz transfer yangiliklari yoki tezkor xabarlar)
                        success = self._send_text(final_caption, target_channel=target)
                        media_type = "text"

                    if success:
                        self.mark_as_posted(post_id, content_hash, raw_text, translated_text, media_type, media_count)
                        ch_synced += 1
                        total_synced += 1
                        print(f"✅ [{mirror_name}] Post muvaffaqiyatli {target} kanaliga joylandi ({post_id})", flush=True)
                        time.sleep(3)

        return total_synced

    def _send_text(self, text: str, target_channel: str = None) -> bool:
        if not text or len(text.strip()) < 10:
            return False
        chat_id = target_channel or self.target_channel
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        try:
            data = {
                "chat_id": chat_id,
                "text": text[:4096],
                "parse_mode": "HTML",
                "disable_web_page_preview": False
            }
            res = requests.post(url, data=data, timeout=30).json()
            if not res.get("ok"):
                data.pop("parse_mode", None)
                res = requests.post(url, data=data, timeout=30).json()
            return res.get("ok", False)
        except Exception as e:
            print(f"⚠️ Text xabar yuborish xatoligi ({chat_id}): {e}", flush=True)
            return False

    def _send_photo(self, photo_path: str, caption: str, target_channel: str = None) -> bool:
        if not caption or len(caption.strip()) < 10:
            return False
        chat_id = target_channel or self.target_channel
        url = f"https://api.telegram.org/bot{self.bot_token}/sendPhoto"
        try:
            with open(photo_path, "rb") as f:
                data = {
                    "chat_id": chat_id,
                    "caption": caption[:1024],
                    "parse_mode": "HTML"
                }
                res = requests.post(url, data=data, files={"photo": f}, timeout=60).json()
                if not res.get("ok"):
                    f.seek(0)
                    data.pop("parse_mode", None)
                    res = requests.post(url, data=data, files={"photo": f}, timeout=60).json()
                return res.get("ok", False)
        except Exception as e:
            print(f"⚠️ Photo yuborish xatoligi ({chat_id}): {e}", flush=True)
            return False

    def _send_video(self, video_path: str, caption: str, target_channel: str = None) -> bool:
        if not caption or len(caption.strip()) < 10:
            return False
        chat_id = target_channel or self.target_channel
        url = f"https://api.telegram.org/bot{self.bot_token}/sendVideo"
        try:
            with open(video_path, "rb") as f:
                data = {
                    "chat_id": chat_id,
                    "caption": caption[:1024],
                    "parse_mode": "HTML",
                    "supports_streaming": True
                }
                res = requests.post(url, data=data, files={"video": f}, timeout=120).json()
                if not res.get("ok"):
                    f.seek(0)
                    data.pop("parse_mode", None)
                    res = requests.post(url, data=data, files={"video": f}, timeout=120).json()
                return res.get("ok", False)
        except Exception as e:
            print(f"⚠️ Video yuborish xatoligi ({chat_id}): {e}", flush=True)
            return False

    def _send_media_group(self, media_files: list[tuple[str, str]], caption: str, target_channel: str = None) -> bool:
        if not caption or len(caption.strip()) < 10:
            return False
        chat_id = target_channel or self.target_channel
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMediaGroup"
        try:
            media = []
            files = {}
            for idx, (m_type, m_path) in enumerate(media_files):
                file_key = f"file_{idx}"
                files[file_key] = open(m_path, "rb")
                item = {
                    "type": m_type,
                    "media": f"attach://{file_key}"
                }
                if idx == 0 and caption:
                    item["caption"] = caption[:1024]
                    item["parse_mode"] = "HTML"
                media.append(item)

            data = {
                "chat_id": chat_id,
                "media": json.dumps(media)
            }
            res = requests.post(url, data=data, files=files, timeout=120).json()
            for f in files.values():
                f.close()
            return res.get("ok", False)
        except Exception as e:
            print(f"⚠️ Media group yuborish xatoligi ({chat_id}): {e}", flush=True)
            return False
