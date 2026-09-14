import os
import sys
import json
import re
import time
import sqlite3
import subprocess
from PIL import Image, ImageDraw, ImageFont

project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_dir and project_dir not in sys.path:
    sys.path.insert(0, project_dir)
os.chdir(project_dir)

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# Add FFmpeg to PATH
ffmpeg_bin = r"C:\Users\Surface\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0-full_build\bin"
if os.path.exists(ffmpeg_bin) and ffmpeg_bin not in os.environ.get("PATH", ""):
    os.environ["PATH"] = ffmpeg_bin + os.pathsep + os.environ.get("PATH", "")

class CleanFootballPipeline:
    def __init__(self, base_dir=None):
        self.base_dir = base_dir or project_dir
        self.config_path = os.path.join(self.base_dir, "config.json")
        self.db_path = os.path.join(self.base_dir, "data", "shorts_database.db")
        self.downloads_dir = os.path.join(self.base_dir, "downloads", "clean_football")
        self.output_dir = os.path.join(self.base_dir, "output", "clean_football")
        self.assets_dir = os.path.join(self.base_dir, "assets", "fonts")
        
        os.makedirs(self.downloads_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(self.assets_dir, exist_ok=True)
        
        self.config = self._load_config()
        self.font_righteous = os.path.join(self.assets_dir, "Righteous.ttf")
        if not os.path.exists(self.font_righteous):
            self.font_righteous = r"C:\Windows\Fonts\seguisb.ttf"
            
        self._init_db()

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def _init_db(self):
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            c = conn.cursor()
            c.execute("""
                CREATE TABLE IF NOT EXISTS clean_football_posts (
                    video_id TEXT PRIMARY KEY,
                    source_channel TEXT,
                    raw_title TEXT,
                    uzbek_title TEXT,
                    caption TEXT,
                    raw_video_path TEXT,
                    stamped_video_path TEXT,
                    cover_image_path TEXT,
                    status TEXT DEFAULT 'ready',
                    tg_posted_at TIMESTAMP,
                    yt_posted_at TIMESTAMP,
                    ig_posted_at TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()

    def is_processed(self, video_id: str) -> bool:
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            c = conn.cursor()
            c.execute("SELECT status FROM clean_football_posts WHERE video_id = ?", (video_id,))
            row = c.fetchone()
            return bool(row and row[0] == 'posted')

    def fetch_latest_shorts(self, channels=None, limit_per_channel=5) -> list[dict]:
        if not channels:
            channels = self.config.get("source_channels", [
                "https://youtube.com/@epicfoot_us/shorts",
                "https://www.youtube.com/@LaPasionx/shorts"
            ])
            
        results = []
        for ch_url in channels:
            try:
                cmd = ["yt-dlp", "--flat-playlist", "-J", "--playlist-end", str(limit_per_channel), ch_url]
                out = subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL)
                data = json.loads(out)
                entries = data.get("entries", [])
                for entry in entries:
                    v_id = entry.get("id")
                    if v_id and not self.is_processed(v_id):
                        results.append({
                            "video_id": v_id,
                            "title": entry.get("title", ""),
                            "url": f"https://www.youtube.com/shorts/{v_id}",
                            "channel": ch_url
                        })
            except Exception as e:
                print(f"⚠️ Kanal xatoligi ({ch_url}): {e}", flush=True)
                
        return results

    def create_variant5_watermark(self, output_path: str, size=(160, 65)) -> str:
        """Variant 5: Floating Pure 3D Wordmark (ReF) - No Box, Soft Milky White with Drop Shadow"""
        scale = 4
        w, h = size[0] * scale, size[1] * scale
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        font = ImageFont.truetype(self.font_righteous, 42 * scale)

        text = "ReF"
        bbox = draw.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        tx, ty = (w - tw) // 2, (h - th) // 2 - int(4 * scale)

        # Deep soft shadow
        for offset in range(1, 6):
            draw.text((tx + offset * scale, ty + offset * scale), text, font=font, fill=(0, 0, 0, 110))
            
        # Pure soft milky white (#FFFCF5)
        draw.text((tx, ty), text, font=font, fill=(255, 252, 245, 245))

        final_watermark = img.resize(size, Image.Resampling.LANCZOS)
        final_watermark.save(output_path, "PNG")
        return output_path

    def download_short(self, url: str, video_id: str) -> str:
        target_path = os.path.join(self.downloads_dir, f"{video_id}.mp4")
        if os.path.exists(target_path) and os.path.getsize(target_path) > 100000:
            return target_path

        cmd = [
            "yt-dlp",
            "-f", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
            "--no-playlist",
            "-o", target_path,
            url
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return target_path

    def sanitize_text(self, text: str) -> str:
        """HTML kodlar, nomaqbul entitilar va smaylik qoldiqlarini tozalaydi"""
        import html
        if not text:
            return ""
        # 1. HTML entitilarni dekodlash (masalan &#39; -> ', &#10; -> newline, &quot; -> ")
        for _ in range(2):
            text = html.unescape(text)
        # 2. Xom raqamli entitilarni qidirib tozalash (agar unescape o'tkazib yuborgan bo'lsa)
        text = re.sub(r'&#(\d+);', lambda m: chr(int(m.group(1))), text)
        text = re.sub(r'&#x([0-9a-fA-F]+);', lambda m: chr(int(m.group(1), 16)), text)
        # 3. Unicode taglari
        text = re.sub(r'[\U000E0020-\U000E007F]', '', text)
        text = text.replace("&quot;", '"').replace("&amp;", '&').replace("&lt;", '<').replace("&gt;", '>')
        return text.strip()

    def generate_uzbek_metadata(self, raw_title: str) -> dict:
        """Gemini AI orqali O'zbekcha va Inglizcha mukammal ikki tilli sarlavha va tavsiflar yaratish"""
        api_key = self.config.get("gemini_api_key")
        clean_title = re.sub(r'[🔥⚽️✨]+', '', raw_title).strip()
        
        if api_key:
            models_to_try = ["gemini-3.6-flash", "gemini-3.5-flash", "gemini-flash-latest"]
            for model_name in models_to_try:
                try:
                    import google.generativeai as genai
                    genai.configure(api_key=api_key)
                    model = genai.GenerativeModel(model_name)

                    prompt = f"""
Siz professional xalqaro futbol media muharririsiz.
Futbol videosi sarlavhasi / mavzusi: "{clean_title}"

Vazifa:
1. uzbek_title: O'zbek tilida qisqa, jozibador, 100% to'liq va grammatik tugallangan sarlavha (maksimal 60 belgi).
2. english_title: English catchy, short, and engaging title (max 60 chars).
3. uzbek_caption: Instagram va Telegram uchun o'zbek tilida to'liq, mazmunli va qiziqarli hikoya/tavsif (oxirida savol bilan). HECH QANDAY HTML kodlari (&#39;, &#10;) bo'lmasin.
4. english_caption: Short engaging English description.
5. youtube_description: YouTube Shorts uchun IKKI TILLI (Bilingual - English + Uzbek) to'liq va chiroyli tavsif.

JSON formatida javob bering:
```json
{{
  "uzbek_title": "...",
  "english_title": "...",
  "uzbek_caption": "...",
  "english_caption": "...",
  "youtube_description": "..."
}}
```
"""
                    resp = model.generate_content(prompt)
                    raw = resp.text
                    if "```json" in raw:
                        raw = raw.split("```json")[1].split("```")[0].strip()
                    elif "```" in raw:
                        raw = raw.split("```")[1].split("```")[0].strip()
                    data = json.loads(raw)
                    for k in data:
                        if isinstance(data[k], str):
                            data[k] = self.sanitize_text(data[k])
                    if data.get("uzbek_title"):
                        return data
                except Exception as e:
                    print(f"⚠️ Gemini ({model_name}) sarlavha ogohlantirish: {e}", flush=True)

        # Fallback agar AI ishlamasa
        uz_title = f"{clean_title} | Afsonaviy to'qnashuv"
        en_title = f"{clean_title} | Legendary Match"
        uz_caption = f"⚽ {clean_title} | Futbol tarixidagi unutilmas bahs!\n\nBizni kuzatib boring: @retrofootball_official\n\n#retrofootball #football #soccer"
        en_caption = f"⚽ {clean_title} | Legendary moment in football history!\n\nFollow us: @retrofootball_official\n\n#shorts #football #soccer"
        yt_desc = f"{en_title}\n\n{en_caption}\n\n---\n🇺🇿 {uz_title}\n\n{uz_caption}"
        return {
            "uzbek_title": uz_title,
            "english_title": en_title,
            "uzbek_caption": uz_caption,
            "english_caption": en_caption,
            "youtube_description": yt_desc
        }

    def get_video_dimensions(self, video_path: str) -> tuple[int, int]:
        try:
            import cv2
            cap = cv2.VideoCapture(video_path)
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            cap.release()
            if w > 0 and h > 0:
                return w, h
        except Exception:
            pass
        return 1080, 1440

    def detect_watermarks_ai(self, raw_video_path: str, channel_url: str = "") -> list[str]:
        """Video kadrini tahlil qilib, efooty yoki boshqa kanal begona logotiplarini topadi va FFmpeg delogo filtrlarini tuzadi"""
        w, h = self.get_video_dimensions(raw_video_path)
        delogo_filters = []
        sample_frame = os.path.join(self.downloads_dir, f"temp_sample_{os.path.basename(raw_video_path)}.jpg")

        # Kadrni ajratib olish
        try:
            subprocess.run([
                "ffmpeg", "-y", "-ss", "00:00:03", "-i", raw_video_path,
                "-vframes", "1", sample_frame
            ], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

        # 1. Agar kanal epicfooty bo'lsa yoki default badge orasi bo'lsa
        is_epicfooty = "epicfoot" in channel_url.lower() or "epicfoot" in raw_video_path.lower()
        if is_epicfooty:
            scale_x = w / 1080.0
            scale_y = h / 1440.0
            efooty_x = max(0, int(420 * scale_x))
            efooty_y = max(0, int(1160 * scale_y))
            efooty_w = min(w - efooty_x, int(220 * scale_x))
            efooty_h = min(h - efooty_y, int(55 * scale_y))
            delogo_filters.append(f"delogo=x={efooty_x}:y={efooty_y}:w={efooty_w}:h={efooty_h}")

        # 2. AI (Gemini Vision) orqali boshqa barcha begona suv belgilarini skanerlash
        api_key = self.config.get("gemini_api_key")
        if api_key and os.path.exists(sample_frame):
            try:
                import google.generativeai as genai
                from PIL import Image
                genai.configure(api_key=api_key)
                model = genai.GenerativeModel("gemini-3.6-flash")

                prompt = """
Scan this football video frame carefully for any third-party channel watermark, channel name, handle, or creator logo (e.g. "efooty", @username, watermark text).
Do not flag official club crests, match score, or standard football elements.
If found, return JSON with normalized box_2d [ymin, xmin, ymax, xmax] on a scale of 0 to 1000:
```json
{
  "has_watermark": true,
  "watermarks": [
    {"label": "watermark_name", "box_2d": [ymin, xmin, ymax, xmax]}
  ]
}
```
If no third-party watermark exists:
```json
{
  "has_watermark": false,
  "watermarks": []
}
```
"""
                img = Image.open(sample_frame)
                resp = model.generate_content([prompt, img])
                raw = resp.text
                if "```json" in raw:
                    raw = raw.split("```json")[1].split("```")[0].strip()
                elif "```" in raw:
                    raw = raw.split("```")[1].split("```")[0].strip()
                data = json.loads(raw)
                
                if data.get("has_watermark") and data.get("watermarks"):
                    for item in data["watermarks"]:
                        box = item.get("box_2d", [])
                        if len(box) == 4:
                            ymin, xmin, ymax, xmax = box
                            # 0-1000 shkaladan piksellarga o'girish
                            bx = max(0, int((xmin / 1000.0) * w) - 5)
                            by = max(0, int((ymin / 1000.0) * h) - 5)
                            bw = min(w - bx, int(((xmax - xmin) / 1000.0) * w) + 10)
                            bh = min(h - by, int(((ymax - ymin) / 1000.0) * h) + 10)
                            
                            # Dublikat bo'lmasligini tekshirish
                            filter_item = f"delogo=x={bx}:y={by}:w={bw}:h={bh}"
                            if not any(f"x={bx}" in f for f in delogo_filters):
                                delogo_filters.append(filter_item)
                                print(f"🔍 AI begona logotipni aniqladi va o'chiradi ({item.get('label', 'watermark')}): {filter_item}", flush=True)
            except Exception as e:
                print(f"⚠️ AI logotip skanerlash ogohlantirish: {e}", flush=True)

        if os.path.exists(sample_frame):
            try:
                os.remove(sample_frame)
            except Exception:
                pass

        return delogo_filters

    def process_video_with_watermark(self, raw_video_path: str, video_id: str, channel_url: str = "") -> tuple[str, str]:
        """Video sifatini buzmasdan, begona logolarni (efooty va boshqalar) o'chirib, o'ng yuqori qismiga Variant 5 ReF logotipini joylash"""
        stamped_video = os.path.join(self.output_dir, f"ref_{video_id}.mp4")
        cover_image = os.path.join(self.output_dir, f"ref_{video_id}_cover.jpg")
        watermark_png = os.path.join(self.downloads_dir, f"watermark_ref.png")

        self.create_variant5_watermark(watermark_png, size=(160, 65))

        # 1. AI orqali begona logolarni topish va delogo filtrlarini tuzish
        delogo_filters = self.detect_watermarks_ai(raw_video_path, channel_url=channel_url)
        
        if delogo_filters:
            delogo_str = ",".join(delogo_filters)
            filter_str = f"[0:v]{delogo_str}[cleaned];[cleaned][1:v]overlay=W-w-35:55[v]"
            print(f"✨ Begona yozuvlar ({len(delogo_filters)} ta) tozalanmoqda...", flush=True)
        else:
            filter_str = "[0:v][1:v]overlay=W-w-35:55[v]"

        cmd = [
            "ffmpeg", "-y",
            "-i", raw_video_path,
            "-i", watermark_png,
            "-filter_complex", filter_str,
            "-map", "[v]",
            "-map", "0:a?",
            "-c:v", "libx264",
            "-preset", "faster",
            "-crf", "22",
            "-pix_fmt", "yuv420p",
            "-c:a", "copy",
            stamped_video
        ]

        print(f"🎬 Video ReF logotipi bilan montaj qilinmoqda: {stamped_video}...", flush=True)
        subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        # Cover yaratish
        thumb_cmd = [
            "ffmpeg", "-y",
            "-ss", "00:00:02",
            "-i", stamped_video,
            "-vframes", "1",
            "-q:v", "2",
            cover_image
        ]
        subprocess.run(thumb_cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        return stamped_video, cover_image

    def prepare_single_video(self, video_info: dict) -> dict:
        v_id = video_info["video_id"]
        raw_title = video_info.get("title", "")
        url = video_info["url"]
        channel = video_info.get("channel", "")

        print(f"\n⚡ Yangi toza video tayyorlanmoqda: {v_id} ({raw_title})", flush=True)

        # 1. Yuklab olish
        raw_path = self.download_short(url, v_id)

        # 2. Begona logolarni o'chirib, ReF logotipi bilan mualliflik belgisini qo'yish
        stamped_path, cover_path = self.process_video_with_watermark(raw_path, v_id, channel_url=channel)

        # 3. O'zbekcha va inglizcha metadata
        meta = self.generate_uzbek_metadata(raw_title)
        uz_title = meta.get("uzbek_title", raw_title)
        en_title = meta.get("english_title", raw_title)
        uz_caption = meta.get("uzbek_caption", raw_title)
        yt_desc = meta.get("youtube_description", uz_caption)

        # 4. Bazaga yozish
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            c = conn.cursor()
            c.execute("""
                INSERT OR REPLACE INTO clean_football_posts 
                (video_id, source_channel, raw_title, uzbek_title, caption, raw_video_path, stamped_video_path, cover_image_path, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ready')
            """, (v_id, channel, raw_title, uz_title, uz_caption, raw_path, stamped_path, cover_path))
            conn.commit()

        print(f"✅ Video muvaffaqiyatli tayyorlandi: {uz_title}", flush=True)
        return {
            "video_id": v_id,
            "uzbek_title": uz_title,
            "english_title": en_title,
            "uzbek_caption": uz_caption,
            "youtube_description": yt_desc,
            "video_path": stamped_path,
            "cover_path": cover_path
        }

    def process_and_upload_single(self, video_info: dict) -> bool:
        data = self.prepare_single_video(video_info)
        v_id = data["video_id"]
        video_path = data["video_path"]
        cover_path = data["cover_path"]
        uz_title = data["uzbek_title"]
        uz_caption = data["uzbek_caption"]
        yt_desc = data["youtube_description"]

        # 1. Instagram Reels'ga yuklash
        ig_id = None
        try:
            from modules.instagram_direct_uploader import InstagramDirectUploader
            ig = InstagramDirectUploader(config_path=self.config_path)
            if ig.login():
                ig_id = ig.upload_reel(video_path, uz_caption, cover_path)
                if ig_id:
                    print(f"✅ Instagram Reels'ga yuklandi! ID: {ig_id}", flush=True)
        except Exception as e:
            print(f"⚠️ Instagram yuklash xatoligi: {e}", flush=True)

        # 2. YouTube Shorts'ga yuklash (Ikki tilli tavsif bilan)
        yt_id = None
        try:
            from modules.youtube_uploader import YouTubeUploader
            yt = YouTubeUploader(config_path=self.config_path)
            yt_id = yt.upload_short(video_path, uz_title, yt_desc)
            if yt_id:
                print(f"✅ YouTube Shorts'ga yuklandi! ID: {yt_id}", flush=True)
        except Exception as e:
            print(f"⚠️ YouTube yuklash xatoligi: {e}", flush=True)

        # 3. Bazaga statusni 'posted' qilib saqlash
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            c = conn.cursor()
            c.execute("""
                UPDATE clean_football_posts 
                SET status = 'posted',
                    ig_posted_at = CASE WHEN ? IS NOT NULL THEN CURRENT_TIMESTAMP ELSE ig_posted_at END,
                    yt_posted_at = CASE WHEN ? IS NOT NULL THEN CURRENT_TIMESTAMP ELSE yt_posted_at END
                WHERE video_id = ?
            """, (ig_id, yt_id, v_id))
            conn.commit()

        return bool(ig_id or yt_id)

    def process_and_upload_all_new(self, max_count=2):
        shorts = self.fetch_latest_shorts(limit_per_channel=5)
        print(f"🔍 Jami {len(shorts)} ta yangi toza video aniqlandi.")
        uploaded = 0
        for s in shorts:
            if uploaded >= max_count:
                break
            ok = self.process_and_upload_single(s)
            if ok:
                uploaded += 1
                if uploaded < max_count:
                    print("⏳ Xavfsizlik uchun 15 soniya kutilmoqda...", flush=True)
                    time.sleep(15)
        print(f"\n🎉 JAMI {uploaded} TA YANGI TOZA (RAMKASIZ VA YOZUVLARSIZ) VIDEO INSTAGRAM VA YOUTUBEGA JOYLANDI!")
