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
            c.execute("PRAGMA table_info(clean_football_posts)")
            cols = [col[1] for col in c.fetchall()]
            if "youtube_description" not in cols:
                c.execute("ALTER TABLE clean_football_posts ADD COLUMN youtube_description TEXT")
            if "tags" not in cols:
                c.execute("ALTER TABLE clean_football_posts ADD COLUMN tags TEXT")
            conn.commit()

    def is_processed(self, video_id: str) -> bool:
        """Bazada har qanday statusda (ready / in_rotation / completed / posted) bo'lsa - qayta tayyorlanmaydi.
        Avval faqat 'posted' tekshirilardi, scheduler esa 'completed' qo'yardi -> bir xil video qayta navbatga tushib, YouTube'ga takror yuklanardi."""
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            c = conn.cursor()
            c.execute("SELECT 1 FROM clean_football_posts WHERE video_id = ?", (video_id,))
            return c.fetchone() is not None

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

    # ================================================================== V2: qisqa, ovozli, 9:16 Shorts
    CANVAS_W, CANVAS_H, TOP_BAND = 1080, 1920, 300
    EMOJI_RE = re.compile("[\U00010000-\U0010FFFF\u2600-\u27BF\u2B00-\u2BFF\u2300-\u23FF\u2190-\u21FF\uFE0F\uFE0E\u200D\u20E3]+")

    def strip_emojis(self, text: str) -> str:
        return re.sub(r"\s{2,}", " ", self.EMOJI_RE.sub("", self.sanitize_text(text or ""))).strip()

    def _gemini(self):
        from modules.gemini_client import GeminiClient

        if not hasattr(self, "_gemini_client"):
            self._gemini_client = GeminiClient(self.config.get("gemini_api_key", ""), self.config.get("gemini_models"))
        return self._gemini_client

    @staticmethod
    def probe(video_path: str) -> dict:
        out = subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
            "-of", "json", video_path], text=True)
        data = json.loads(out)
        v = next((s for s in data["streams"] if s.get("codec_type") == "video"), {})
        return {
            "width": int(v.get("width", 0)), "height": int(v.get("height", 0)),
            "duration": float(data.get("format", {}).get("duration", 0)),
            "has_audio": any(s.get("codec_type") == "audio" for s in data["streams"]),
        }

    def analyze_football(self, raw_path: str, raw_title: str, duration: float) -> dict:
        """Gemini videoni ko'rib: eng yaxshi lahza, hook, o'zbekcha hikoya, sarlavha, tavsif, teglar va begona logolar."""
        prompt = f"""
Siz o'zbek futbol Shorts kanali (@retrofootball_official) uchun tajribali muharrir va sport sharhlovchisisiz.
Video manbasi sarlavhasi: "{raw_title}". Video uzunligi: {duration:.1f} soniya.

Videoni DIQQAT bilan ko'ring (tablo, ko'rinadigan yozuvlar, voqealar) va quyidagilarni JSON'da qaytaring:
- "highlight_start", "highlight_end": eng qiziqarli 25-45 soniyalik bo'lak (sekundlarda, son). Asosiy lahza (gol, sejv,
  mahorat) bo'lak ichida bo'lsin, boshlanishi darhol qiziqarli bo'lsin.
- "hook_uz": kadr tepasiga yoziladigan o'zbekcha qisqa hook, 45 belgigacha, emojisiz. Tomoshabinni to'xtatsin, lekin yolg'on bo'lmasin.
- "narration_uz": shu bo'lak uchun o'zbekcha ovozli hikoya matni. Uzunligi bo'lak davomiyligiga mos: har soniyaga ~2 so'z,
  eng ko'pi (bo'lak_soniyasi - 2) * 2 so'z. Jonli sharhlovchi uslubida: bo'lakda KO'RINAYOTGAN harakat, atmosfera, jamoalar,
  turnir va yil. QAT'IY TAQIQ: yakuniy hisob, hisob qaysi jamoa foydasiga ekanini talqin qilish, gol muallifi, daqiqa, rekord,
  statistika - agar ular sarlavhada so'zma-so'z yozilmagan bo'lsa. Tablodagi raqamni qaysi jamoaniki ekanini aniq bilmasangiz, tilga olmang.
  Aniq bo'lmagan narsani aytgandan ko'ra umumiyroq gapirish afzal.
- "uzbek_title": YouTube sarlavhasi, 70 belgigacha, o'zbekcha. Jamoa va futbolchi nomlari ASL lotin yozuvida
  (Manchester United, Real Madrid, Tottenham - "Yunayted", "Tottenxem" EMAS).
- "uzbek_caption": Instagram/Telegram uchun 2-4 qisqa abzas, oxirida savol, emojilar mumkin.
- "youtube_description": YouTube tavsifi (o'zbekcha, 3-5 qator, savol bilan).
- "tags": 8-12 ta aniq teg (jamoalar, turnir, yil, futbolchilar, "futbol", "football").
- "watermarks": boshqa kanal suv belgilari/nomlari (masalan "efooty", @handle) - [ymin, xmin, ymax, xmax] 0-1000 shkalada.
  Klub gerblari, tablo, reklama bannerlari suv belgisi EMAS.
- "known_facts": hikoyada ishlatilgan faktlar ro'yxati va har birining manbasi ("tablo", "sarlavha", "video", "umum ma'lum").
- "confidence": 0-1, matnlar to'g'riligiga ishonch.
"""
        g = self._gemini()
        data = g.json([g.video_part(raw_path), prompt], temperature=0.4)
        for key in ("highlight_start", "highlight_end", "hook_uz", "narration_uz", "uzbek_title", "uzbek_caption"):
            if data.get(key) in (None, ""):
                raise RuntimeError(f"Gemini javobida '{key}' yo'q (Fail-Safe)")
        if float(data.get("confidence", 0)) < 0.6:
            raise RuntimeError(f"Gemini matnlariga ishonch past ({data.get('confidence')})")
        return data

    def verify_football(self, raw_title: str, data: dict) -> dict:
        """Mustaqil faktcheker: uydirma faktlar, noto'g'ri nomlar va grammatikani tekshiradi va tuzatadi."""
        prompt = f"""
Siz qat'iy futbol faktcheker-muharririsiz. Manba sarlavhasi: "{raw_title}".
Muharrir ishlatgan faktlar: {json.dumps(data.get("known_facts", []), ensure_ascii=False)}
Tekshiriladigan matnlar:
hook_uz: {json.dumps(data["hook_uz"], ensure_ascii=False)}
uzbek_title: {json.dumps(data["uzbek_title"], ensure_ascii=False)}
narration_uz: {json.dumps(data["narration_uz"], ensure_ascii=False)}

Tekshiring: (1) sarlavhada so'zma-so'z yozilmagan har qanday yakuniy hisob, hisob ketma-ketligi, qaysi jamoa oldinda ekani,
gol muallifi, daqiqa, rekord yoki statistika - TO'LIQ olib tashlang (ular to'g'ri ko'rinsa ham), matnni umumiyroq qiling;
(2) jamoa/futbolchi nomlari asl lotin yozuvida; (3) tabiiy, grammatik o'zbek tili; (4) hook 45 belgigacha, sarlavha 70 gacha, emojisiz.
JSON qaytaring: {{"ok": true/false, "issues": ["..."], "hook_uz": "...", "uzbek_title": "...", "narration_uz": "..."}}
Maydonlarda yakuniy (kerak bo'lsa tuzatilgan) matnni bering.
"""
        res = self._gemini().json([prompt])
        if res.get("issues"):
            print(f"🛠 Faktcheker izohlari: {res['issues']}", flush=True)
        for key in ("hook_uz", "uzbek_title", "narration_uz"):
            val = self.strip_emojis(res.get(key) or "")
            if not val:
                raise RuntimeError(f"Faktcheker '{key}' ni tasdiqlamadi (Fail-Safe)")
            data[key] = val
        return data

    def synthesize_narration(self, text: str, out_path: str) -> float:
        import asyncio
        import edge_tts

        voice = self.config.get("football_tts_voice", "uz-UZ-SardorNeural")

        async def _run():
            await edge_tts.Communicate(text, voice, rate="+6%").save(out_path)

        asyncio.run(_run())
        return self.probe(out_path)["duration"]

    def pick_music(self, video_id: str) -> tuple[str, str] | tuple[None, None]:
        """music/licensed ichidan (credits.json bilan) video_id bo'yicha barqaror tanlov."""
        lic_dir = os.path.join(self.base_dir, "music", "licensed")
        credits_path = os.path.join(lic_dir, "credits.json")
        if not os.path.exists(credits_path):
            return None, None
        with open(credits_path, "r", encoding="utf-8") as f:
            credits = json.load(f)
        tracks = sorted(t for t in credits if os.path.exists(os.path.join(lic_dir, t)))
        if not tracks:
            return None, None
        track = tracks[sum(map(ord, video_id)) % len(tracks)]
        return os.path.join(lic_dir, track), credits[track]["credit"]

    def create_short_overlay(self, path: str, hook: str, fg_y: int, fg_h: int) -> None:
        img = Image.new("RGBA", (self.CANVAS_W, self.CANVAS_H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        bold = r"C:\Windows\Fonts\segoeuib.ttf" if os.path.exists(r"C:\Windows\Fonts\segoeuib.ttf") else self.font_righteous
        band_h = fg_y
        pad = 60
        for size in (76, 68, 60, 54, 48):
            font = ImageFont.truetype(bold, size)
            words, lines, cur = hook.split(), [], ""
            for w in words:
                trial = f"{cur} {w}".strip()
                if draw.textlength(trial, font=font) <= self.CANVAS_W - 2 * pad:
                    cur = trial
                else:
                    lines.append(cur)
                    cur = w
            lines.append(cur)
            line_h = int(size * 1.22)
            if len(lines) <= 3 and len(lines) * line_h <= band_h - 60:
                break
        y = max(40, (band_h - len(lines) * line_h) // 2)
        for line in lines:
            tw = draw.textlength(line, font=font)
            x = (self.CANVAS_W - tw) / 2
            for off in range(1, 5):
                draw.text((x + off, y + off), line, font=font, fill=(0, 0, 0, 150))
            draw.text((x, y), line, font=font, fill=(255, 255, 255, 255))
            y += line_h

        wm_path = os.path.join(self.downloads_dir, "watermark_ref.png")
        self.create_variant5_watermark(wm_path, size=(160, 65))
        wm = Image.open(wm_path).convert("RGBA")
        img.paste(wm, (self.CANVAS_W - wm.width - 35, fg_y + 25), wm)
        img.save(path, "PNG")

    def render_short(self, raw_path: str, video_id: str, info: dict, start: float, dur: float,
                     delogo: list[str], hook: str, narration_path: str, narration_dur: float,
                     music_path: str | None) -> tuple[str, str]:
        out_video = os.path.join(self.output_dir, f"ref_{video_id}.mp4")
        cover = os.path.join(self.output_dir, f"ref_{video_id}_cover.jpg")
        overlay = os.path.join(self.downloads_dir, f"overlay_{video_id}.png")

        box_h = self.CANVAS_H - self.TOP_BAND
        scale = min(self.CANVAS_W / info["width"], box_h / info["height"])
        fg_w = int(info["width"] * scale) // 2 * 2
        fg_h = int(info["height"] * scale) // 2 * 2
        fg_y = self.TOP_BAND + (box_h - fg_h) // 2
        self.create_short_overlay(overlay, hook, fg_y, fg_h)

        tempo = 1.0
        speech_room = dur - 1.0
        if narration_dur > speech_room:
            tempo = min(1.15, narration_dur / speech_room)

        clean = (",".join(delogo) + ",") if delogo else ""
        vf = (
            f"[0:v]{clean}split=2[a][b];"
            f"[a]scale={self.CANVAS_W}:{self.CANVAS_H}:force_original_aspect_ratio=increase,crop={self.CANVAS_W}:{self.CANVAS_H},"
            f"boxblur=30:2,eq=brightness=-0.22:saturation=0.8[bg];"
            f"[b]scale={fg_w}:{fg_h}[fg];"
            f"[bg][fg]overlay=(W-w)/2:{fg_y}[base];[base][1:v]overlay=0:0,fps=30,format=yuv420p[v]"
        )
        orig = "[0:a]volume=0.55[orig]" if info["has_audio"] else f"anullsrc=r=48000:cl=stereo,atrim=0:{dur}[orig]"
        n_in = "[2:a]"
        af = f"{orig};{n_in}atempo={tempo:.3f},adelay=500|500,apad,asplit=3[nar][sc1][sc2];" \
             f"[orig][sc1]sidechaincompress=threshold=0.02:ratio=10:attack=15:release=450[origd];"
        mix_inputs = "[origd][nar]"
        n_mix = 2
        inputs = ["-ss", f"{start:.2f}", "-t", f"{dur:.2f}", "-i", raw_path, "-i", overlay, "-i", narration_path]
        if music_path:
            inputs += ["-stream_loop", "-1", "-i", music_path]
            af += (f"[3:a]volume=0.22,afade=t=in:d=1.2,afade=t=out:st={max(0, dur - 2):.2f}:d=2[mus];"
                   f"[mus][sc2]sidechaincompress=threshold=0.02:ratio=6:attack=15:release=600[musd];")
            mix_inputs += "[musd]"
            n_mix = 3
        else:
            af += "[sc2]anullsink;"
        af += f"{mix_inputs}amix=inputs={n_mix}:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,atrim=0:{dur:.2f}[aout]"

        cmd = ["ffmpeg", "-y", *inputs, "-filter_complex", f"{vf};{af}",
               "-map", "[v]", "-map", "[aout]", "-t", f"{dur:.2f}",
               "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-profile:v", "high",
               "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", out_video]
        res = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                             text=True, encoding="utf-8", errors="replace")
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg render xatoligi: {res.stderr[-800:]}")

        subprocess.run(["ffmpeg", "-y", "-ss", "1.0", "-i", out_video, "-vframes", "1", "-q:v", "2", cover],
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return out_video, cover

    def epicfooty_delogo(self, channel_url: str, raw_path: str, w: int, h: int) -> list[str]:
        if "epicfoot" not in (channel_url or "").lower():
            return []
        sx, sy = w / 1080.0, h / 1440.0
        x, y = int(420 * sx), int(1160 * sy)
        return [f"delogo=x={x}:y={y}:w={min(w - x - 1, int(220 * sx))}:h={min(h - y - 1, int(55 * sy))}"]

    def boxes_to_delogo(self, boxes: list, w: int, h: int) -> list[str]:
        filters = []
        for item in boxes or []:
            box = item.get("box_2d") if isinstance(item, dict) else item
            if not isinstance(box, (list, tuple)) or len(box) != 4:
                continue
            ymin, xmin, ymax, xmax = [float(v) for v in box]
            bx = max(1, int(xmin / 1000 * w) - 6)
            by = max(1, int(ymin / 1000 * h) - 6)
            bw = min(w - bx - 1, int((xmax - xmin) / 1000 * w) + 12)
            bh = min(h - by - 1, int((ymax - ymin) / 1000 * h) + 12)
            if bw > 4 and bh > 4 and bw < w * 0.6 and bh < h * 0.25:
                f = f"delogo=x={bx}:y={by}:w={bw}:h={bh}"
                if f not in filters:
                    filters.append(f)
        return filters

    def prepare_single_video(self, video_info: dict, force: bool = False) -> dict:
        v_id = video_info["video_id"]
        raw_title = video_info.get("title", "")
        channel = video_info.get("channel", "")

        if self.is_processed(v_id) and not force:
            raise RuntimeError(f"{v_id} allaqachon bazada bor - qayta tayyorlanmaydi (dublikatdan himoya)")

        print(f"\n⚡ [V2] Video tayyorlanmoqda: {v_id} ({raw_title})", flush=True)
        raw_path = self.download_short(video_info["url"], v_id)
        info = self.probe(raw_path)

        data = self.analyze_football(raw_path, raw_title, info["duration"])
        data = self.verify_football(raw_title, data)

        start = max(0.0, float(data["highlight_start"]))
        end = min(info["duration"], float(data["highlight_end"]))
        dur = end - start
        if dur < 20:
            end = min(info["duration"], start + 30)
            start = max(0.0, end - 30)
        elif dur > 50:
            end = start + 45
        dur = end - start

        narration_path = os.path.join(self.downloads_dir, f"narration_{v_id}.mp3")
        n_dur = self.synthesize_narration(data["narration_uz"], narration_path)
        if n_dur * (1 / 1.15) > dur - 1.0:
            dur = min(58.0, info["duration"] - start, n_dur / 1.15 + 1.5)
            if n_dur / 1.15 > dur - 1.0:
                raise RuntimeError(f"Hikoya ({n_dur:.1f}s) video bo'lagiga ({dur:.1f}s) sig'madi")

        # Gemini aniq joyni topgan bo'lsa qattiq koordinata ishlatilmaydi (u tablodagi hisobni xiralashtirishi mumkin)
        delogo = self.boxes_to_delogo(data.get("watermarks"), info["width"], info["height"])
        if not delogo:
            delogo = self.epicfooty_delogo(channel, raw_path, info["width"], info["height"])
        music_path, music_credit = self.pick_music(v_id)

        print(f"🎬 Bo'lak {start:.1f}-{start + dur:.1f}s | hook: {data['hook_uz']} | musiqa: {os.path.basename(music_path) if music_path else 'yo`q'}", flush=True)
        stamped_path, cover_path = self.render_short(raw_path, v_id, info, start, dur, delogo, data["hook_uz"],
                                                     narration_path, n_dur, music_path)

        uz_title = data["uzbek_title"]
        uz_caption = self.sanitize_text(data["uzbek_caption"])
        yt_desc = self.sanitize_text(data.get("youtube_description") or uz_caption)
        if music_credit:
            yt_desc = f"{yt_desc}\n\n🎵 {music_credit}"
            uz_caption = f"{uz_caption}\n\n🎵 Music: Kevin MacLeod (incompetech.com), CC BY 4.0"
        tags = [self.strip_emojis(t)[:30] for t in (data.get("tags") or []) if self.strip_emojis(t)][:12]

        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            conn.execute("""
                INSERT INTO clean_football_posts
                (video_id, source_channel, raw_title, uzbek_title, caption, youtube_description, tags,
                 raw_video_path, stamped_video_path, cover_image_path, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ready')
                ON CONFLICT(video_id) DO UPDATE SET
                    uzbek_title = excluded.uzbek_title, caption = excluded.caption,
                    youtube_description = excluded.youtube_description, tags = excluded.tags,
                    stamped_video_path = excluded.stamped_video_path, cover_image_path = excluded.cover_image_path
                WHERE clean_football_posts.status = 'ready'
            """, (v_id, channel, raw_title, uz_title, uz_caption, yt_desc, json.dumps(tags, ensure_ascii=False),
                  raw_path, stamped_path, cover_path))
            conn.commit()

        print(f"✅ Tayyor: {uz_title} ({dur:.0f}s)", flush=True)
        return {
            "video_id": v_id, "uzbek_title": uz_title, "uzbek_caption": uz_caption,
            "youtube_description": yt_desc, "tags": tags, "video_path": stamped_path, "cover_path": cover_path,
            "narration": data["narration_uz"], "hook": data["hook_uz"],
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
            yt_id = yt.upload_short(video_path, uz_title, yt_desc, tags=data.get("tags"))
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
            try:
                ok = self.process_and_upload_single(s)
            except Exception as e:
                print(f"⚠️ {s.get('video_id')} o'tkazib yuborildi: {e}", flush=True)
                continue
            if ok:
                uploaded += 1
                if uploaded < max_count:
                    print("⏳ Xavfsizlik uchun 15 soniya kutilmoqda...", flush=True)
                    time.sleep(15)
        print(f"\n🎉 JAMI {uploaded} TA YANGI TOZA (RAMKASIZ VA YOZUVLARSIZ) VIDEO INSTAGRAM VA YOUTUBEGA JOYLANDI!")
