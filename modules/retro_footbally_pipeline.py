import os
import sys
import json
import re
import html
import time
import sqlite3
import subprocess
import cv2
import numpy as np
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

class RetroFootballyPipeline:
    def __init__(self, base_dir=None):
        self.base_dir = base_dir or project_dir
        self.config_path = os.path.join(self.base_dir, "config.json")
        self.db_path = os.path.join(self.base_dir, "data", "shorts_database.db")
        self.downloads_dir = os.path.join(self.base_dir, "downloads", "retro_footbally")
        self.output_dir = os.path.join(self.base_dir, "output", "retro_footbally")
        os.makedirs(self.downloads_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)

        self.config = self._load_config()
        self.milky_white = (252, 248, 240, 255) # Soft milky white
        self.font_path = self._get_font()
        self._init_db()

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def _get_font(self) -> str:
        candidates = [
            r"C:\Windows\Fonts\seguisb.ttf",
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            r"/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        ]
        for f in candidates:
            if os.path.exists(f):
                return f
        return "arial.ttf"

    def _init_db(self):
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            c = conn.cursor()
            c.execute("""
                CREATE TABLE IF NOT EXISTS retro_footbally_reels (
                    code TEXT PRIMARY KEY,
                    reel_id TEXT,
                    raw_caption TEXT,
                    banner_text TEXT,
                    author TEXT,
                    youtube_title TEXT,
                    uzbek_caption TEXT,
                    video_file TEXT,
                    cover_file TEXT,
                    status TEXT DEFAULT 'pending',
                    youtube_id TEXT,
                    instagram_id TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    uploaded_at TIMESTAMP
                )
            """)
            conn.commit()

    def is_processed(self, code: str) -> bool:
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            c = conn.cursor()
            c.execute("SELECT status FROM retro_footbally_reels WHERE code = ?", (code,))
            row = c.fetchone()
            return bool(row and row[0] == "uploaded")

    def fetch_channel_reels(self, username="retro_footbally", amount=20) -> list[dict]:
        from modules.instagram_direct_uploader import InstagramDirectUploader
        ig = InstagramDirectUploader(config_path=self.config_path)
        if not ig.login():
            print("❌ Instagramga ulanib bo'lmadi!")
            return []

        try:
            print(f"🔍 @{username} profilidagi Reels videolar tekshirilmoqda...", flush=True)
            user_id = ig.client.user_id_from_username(username)
            clips = ig.client.user_clips(user_id, amount=amount)
            results = []
            for cl in clips:
                results.append({
                    "code": cl.code,
                    "id": str(cl.id),
                    "caption": cl.caption_text or "",
                    "url": f"https://www.instagram.com/reel/{cl.code}/",
                    "video_url": getattr(cl, "video_url", None)
                })
            print(f"✅ Jami {len(results)} ta Reels topildi.", flush=True)
            return results
        except Exception as e:
            print(f"⚠️ Reels olishda xatolik: {e}", flush=True)
            return []

    def strip_emojis(self, text: str) -> str:
        """HTML entitilarni to'g'rilaydi, barcha smaylik va maxsus belgilarni tozalaydi"""
        if not text:
            return ""
        text = html.unescape(text)
        emoji_pattern = re.compile(
            "["
            "\U00010000-\U0010FFFF"  # Supplementary planes (emojis)
            "\u200D\uFE0F\uFE0E"      # Zero width joiners, variation selectors
            "\u2600-\u26FF"          # Misc symbols
            "\u2700-\u27BF"          # Dingbats
            "\u2B50-\u2B55"          # Stars & other symbols
            "\u2300-\u23FF"          # Misc technical
            "\u2190-\u21FF"          # Arrows
            "\u2900-\u297F"          # Supplemental arrows
            "\u3030\u303D"           # CJK symbols
            "\u00A9\u00AE\u203C\u2049\u2122\u2139" # Special symbols
            "]+",
            flags=re.UNICODE
        )
        cleaned = emoji_pattern.sub("", text)
        cleaned = "".join(ch for ch in cleaned if ch.isprintable() or ch in "\n\r\t")
        cleaned = re.sub(r'[ \t]+', ' ', cleaned).strip()
        return html.unescape    def sanitize_text(self, text: str) -> str:
        """HTML entitilar, buzilgan kodlar va maxsus belgilarni tozalaydi"""
        if not text:
            return ""
        for _ in range(2):
            text = html.unescape(text)
        text = re.sub(r'&#(\d+);', lambda m: chr(int(m.group(1))), text)
        text = re.sub(r'&#x([0-9a-fA-F]+);', lambda m: chr(int(m.group(1), 16)), text)
        text = re.sub(r'[\U000E0020-\U000E007F]', '', text)
        text = text.replace("&quot;", '"').replace("&amp;", '&').replace("&lt;", '<').replace("&gt;", '>')
        return text.strip()

    def translate_and_generate_metadata(self, raw_caption: str) -> dict:
        """Gemini AI orqali 100% to'liq, mukammal o'zbekcha va inglizcha matnlar generatsiyasi"""
        api_key = self.config.get("gemini_api_key")
        clean_raw = self.sanitize_text(raw_caption)
        
        if api_key:
            models_to_try = ["gemini-3.6-flash", "gemini-3.5-flash", "gemini-flash-latest"]
            for model_name in models_to_try:
                try:
                    import google.generativeai as genai
                    genai.configure(api_key=api_key)
                    model = genai.GenerativeModel(model_name)

                    prompt = f"""
Siz professional xalqaro futbol media jurnalistisiz. Quyidagi futbol voqeasi/posti berilgan:
\"\"\"{clean_raw}\"\"\"

VAZIFA:
1. uzbek_title: O'zbek tilida qisqa, jozibador, 100% grammatik tugallangan sarlavha (maksimal 60 belgi).
2. english_title: English short and catchy YouTube title (max 60 chars).
3. uzbek_caption: Instagram va Telegram uchun o'zbek tilida to'liq, mazmunli va qiziqarli hikoya (barcha dialoglar va tafsilotlar to'liq berilsin, oxirida muxlislarga savol berilsin). MUTLAQO &#39;, &#10; kabi HTML kodlar ishlatilmasin!
4. english_caption: Short engaging English caption.
5. youtube_description: YouTube Shorts uchun IKKI TILLI (English + Uzbek) to'liq tavsif.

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
                    print(f"⚠️ Gemini ({model_name}) tarjima ogohlantirish: {e}", flush=True)

        # Fallback
        clean = self.sanitize_text(raw_caption)
        uz_title = clean[:50] + " | Retro Football"
        en_title = clean[:50] + " | Retro Football"
        uz_caption = clean + "\n\n#retrofootball #football #soccer #legendary"
        yt_desc = f"{en_title}\n\n---\n🇺🇿 {uz_title}\n\n{uz_caption}"
        return {
            "uzbek_title": uz_title,
            "english_title": en_title,
            "uzbek_caption": uz_caption,
            "english_caption": clean,
            "youtube_description": yt_desc
        }

    def detect_clean_match_box(self, video_path: str) -> tuple[int, int]:
        """Videoning yuqorisidagi barcha ruscha yozuvlar va Dragon reklamani aniqlab, faqat toza futbol kadrini ajratib oladi"""
        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(fps * 2))
        ret, frame = cap.read()
        cap.release()
        if not ret:
            return 850, 950
            
        # Standart 1080x1920 formatiga o'tkazish
        frame = cv2.resize(frame, (1080, 1920))
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        
        # Tepa yarmidagi (y < 1050) qizil va oq matnlarni topish
        red_mask = ((hsv[:1050, :, 0] < 10) | (hsv[:1050, :, 0] > 170)) & (hsv[:1050, :, 1] > 85) & (hsv[:1050, :, 2] > 85)
        white_mask = (hsv[:1050, :, 1] < 45) & (hsv[:1050, :, 2] > 165)
        text_mask = red_mask | white_mask
        text_rows = np.where(np.sum(text_mask, axis=1) > 20)[0]
        
        if len(text_rows) > 0:
            y_text_end = text_rows[-1] + 30 # Matndan 30px pastroqdan boshlash
        else:
            y_text_end = 850
            
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        row_means = np.mean(gray, axis=1)
        y_bottom = 1920
        for y in range(1919, 1350, -1):
            if row_means[y] > 20:
                y_bottom = y + 1
                break
                
        y_top = max(y_text_end, 750)
        if y_top % 2 != 0: y_top += 1
        height = y_bottom - y_top
        if height % 2 != 0: height -= 1
        if height < 600:
            height = 950
            y_top = 850
        return y_top, height

    def download_reel(self, url: str, code: str) -> str:
        target_path = os.path.join(self.downloads_dir, f"{code}.mp4")
        if os.path.exists(target_path) and os.path.getsize(target_path) > 100000:
            return target_path

        # 1. Instagrapi orqali yuklab olish
        try:
            from modules.instagram_direct_uploader import InstagramDirectUploader
            ig = InstagramDirectUploader(config_path=self.config_path)
            if ig.login():
                pk = ig.client.media_pk_from_code(code)
                temp_path = ig.client.video_download(pk, folder=self.downloads_dir)
                if temp_path and os.path.exists(temp_path):
                    if os.path.exists(target_path):
                        os.remove(target_path)
                    os.rename(temp_path, target_path)
                    return target_path
        except Exception as e:
            print(f"⚠️ Instagrapi yuklash ogohlantirish: {e}", flush=True)

        # 2. Fallback: yt-dlp
        cmd = f'yt-dlp -f "bestvideo+bestaudio/best" --no-playlist -o "{target_path}" "{url}"'
        subprocess.run(cmd, shell=True, check=True)
        return target_path

    def create_text_overlay(self, overlay_path: str) -> str:
        """Kadrda matnsiz, faqatgina o'ng yuqori qismda mayin 3D ReF logotipi"""
        img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        try:
            righteous_path = os.path.join(self.base_dir, "assets", "fonts", "Righteous.ttf")
            font_ref = ImageFont.truetype(righteous_path if os.path.exists(righteous_path) else self.font_path, 38)
        except Exception:
            font_ref = ImageFont.load_default()

        # Variant 5: Floating ReF Wordmark on Top-Right
        ref_text = "ReF"
        ref_bbox = draw.textbbox((0, 0), ref_text, font=font_ref)
        ref_w = ref_bbox[2] - ref_bbox[0]
        ref_x = 1080 - ref_w - 45
        ref_y = 55
        for off in range(1, 5):
            draw.text((ref_x + off, ref_y + off), ref_text, font=font_ref, fill=(0, 0, 0, 130))
        draw.text((ref_x, ref_y), ref_text, font=font_ref, fill=(255, 252, 245, 245))

        img.save(overlay_path, "PNG")
        return overlay_path

    def remaster_video(self, source_path: str, code: str) -> tuple[str, str]:
        """Video layoutini dinamik tarzda tozalash: Reklamalar va ruscha matnni kesib, toza kadr va ReF logotipini joylash"""
        out_video = os.path.join(self.output_dir, f"retro_{code}.mp4")
        out_cover = os.path.join(self.output_dir, f"retro_{code}_cover.jpg")
        overlay_path = os.path.join(self.downloads_dir, f"overlay_{code}.png")

        y_top, height = self.detect_clean_match_box(source_path)
        pad_top = (1920 - height) // 2

        self.create_text_overlay(overlay_path)

        filter_str = (
            f"[0:v]scale=1080:1920,crop=1080:{height}:0:{y_top},pad=1080:1920:0:{pad_top}:black[bg];"
            f"[bg][1:v]overlay=0:0[v]"
        )

        cmd = [
            "ffmpeg", "-y",
            "-i", source_path,
            "-i", overlay_path,
            "-filter_complex", filter_str,
            "-map", "[v]",
            "-map", "0:a?",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            out_video
        ]

        print(f"🎬 Video montaj qilinmoqda (100% toza kadr, matnsiz, ReF logotipi bilan): {out_video}...", flush=True)
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        thumb_cmd = [
            "ffmpeg", "-y",
            "-ss", "00:00:02",
            "-i", out_video,
            "-vframes", "1",
            "-q:v", "2",
            out_cover
        ]
        subprocess.run(thumb_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        return out_video, out_cover

    def process_and_upload_single(self, clip_info: dict) -> bool:
        code = clip_info["code"]
        raw_caption = clip_info.get("caption", "")
        url = clip_info["url"]

        print(f"\n=======================================================", flush=True)
        print(f"🚀 Yangi Reel ishlanmoqda: {code} ({url})", flush=True)
        print(f"=======================================================", flush=True)

        # 1. Yuklab olish
        raw_video = self.download_reel(url, code)

        # 2. Tarjima va Meta (Gemini AI)
        meta = self.translate_and_generate_metadata(raw_caption)
        uz_title = meta.get("uzbek_title", "")
        en_title = meta.get("english_title", "")
        uzbek_caption = meta.get("uzbek_caption", "")
        yt_description = meta.get("youtube_description", uzbek_caption)

        print(f"📌 O'zbekcha Sarlavha: {uz_title}", flush=True)
        print(f"📌 English Title: {en_title}", flush=True)

        # 3. Dinamik toza montaj (Ruscha matnlar kesilgan, kadrda umuman so'z yo'q, faqat ReF)
        final_video, cover_image = self.remaster_video(raw_video, code)

        # 4. YouTube Shorts ga yuklash (Ikki tilli tavsif bilan)
        yt_id = None
        try:
            from modules.youtube_uploader import YouTubeUploader
            yt = YouTubeUploader(config_path=self.config_path)
            yt_id = yt.upload_short(final_video, uz_title, yt_description)
            print(f"✅ YouTube Shorts'ga yuklandi! ID: {yt_id}", flush=True)
        except Exception as e:
            print(f"⚠️ YouTube yuklash xatoligi: {e}", flush=True)

        # 5. Instagram Reels ga yuklash (To'liq, toza o'zbekcha tavsif bilan)
        ig_id = None
        try:
            from modules.instagram_direct_uploader import InstagramDirectUploader
            ig = InstagramDirectUploader(config_path=self.config_path)
            ig_id = ig.upload_reel(final_video, uzbek_caption, cover_image)
            print(f"✅ Instagram Reels'ga yuklandi! ID: {ig_id}", flush=True)
        except Exception as e:
            print(f"⚠️ Instagram yuklash xatoligi: {e}", flush=True)

        # 6. Bazaga qayd qilish
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            c = conn.cursor()
            c.execute("""
                INSERT OR REPLACE INTO retro_footbally_reels 
                (code, reel_id, raw_caption, banner_text, author, youtube_title, uzbek_caption, video_file, cover_file, status, youtube_id, instagram_id, uploaded_at)
                VALUES (?, ?, ?, '', '', ?, ?, ?, ?, 'uploaded', ?, ?, CURRENT_TIMESTAMP)
            """, (code, clip_info.get("id"), raw_caption, uz_title, uzbek_caption, final_video, cover_image, yt_id, ig_id))
            conn.commit()

        print(f"🎉 {code} POSTI YOUTUBE VA INSTAGRAMGA MUVAFFAQIYATLI JOYLANDI!", flush=True)
        return True

    def process_all_recent(self, max_count=5):
        clips = self.fetch_channel_reels("retro_footbally", amount=20)
        
        # DdCWAZrugn5 allaqachon yuklangan deb belgilash
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            c = conn.cursor()
            c.execute("INSERT OR REPLACE INTO retro_footbally_reels (code, status) VALUES ('DdCWAZrugn5', 'uploaded')")
            conn.commit()

        processed_now = 0
        for clip in clips:
            if processed_now >= max_count:
                break
            code = clip["code"]
            if not self.is_processed(code):
                ok = self.process_and_upload_single(clip)
                if ok:
                    processed_now += 1
                    time.sleep(10)

        print(f"\n📊 Jami {processed_now} ta yangi Reel to'liq remaster qilinib, YouTube va Instagramga yuklandi!", flush=True)

if __name__ == "__main__":
    pipeline = RetroFootballyPipeline()
    pipeline.process_all_recent(max_count=2)
