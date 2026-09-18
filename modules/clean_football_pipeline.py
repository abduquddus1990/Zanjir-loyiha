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
            if "english_title" not in cols:
                c.execute("ALTER TABLE clean_football_posts ADD COLUMN english_title TEXT")
            if "fb_posted_at" not in cols:
                c.execute("ALTER TABLE clean_football_posts ADD COLUMN fb_posted_at TIMESTAMP")
            if "narration" not in cols:
                c.execute("ALTER TABLE clean_football_posts ADD COLUMN narration TEXT")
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

    # ================================================================== V3: to'liq uzunlik + inglizcha sharh
    # Video KESILMAYDI va qayta kadrlanmaydi. Faqat: begona logo delogo, ReF belgisi,
    # ovoz butunlay almashtiriladi (litsenziyali musiqa + inglizcha AI sharhi) -> musiqa Content ID xavfi yo'qoladi.
    EMOJI_RE = re.compile("[\U00010000-\U0010FFFF☀-➿⬀-⯿⌀-⏿←-⇿️︎‍⃣]+")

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
        """Gemini videoni to'liq ko'rib: inglizcha sharh matni (vaqt belgilari bilan), inglizcha metadata,
        o'zbekcha izoh (TG/IG uchun), asl ovoz turi va begona suv belgilari."""
        prompt = f"""
You are an English-speaking football content editor and commentator for the YouTube channel @retrofootball_official.
The channel is published in ENGLISH for a US/UK/EU audience. Source video title: "{raw_title}". Duration: {duration:.1f} seconds.

Watch the whole video (scoreboard, on-screen text, every goal and key action) and return JSON:

- "english_title": YouTube Shorts title in English, max 70 chars, no emojis. Real club names, e.g. "Levante vs Real Madrid".
- "english_description": 3-5 line English description ending with a question to viewers.
- "tags": 8-12 English tags (clubs, competition, season, players you actually see on screen).
- "uzbek_title": short Uzbek title for Telegram/Instagram, max 70 chars.
- "uzbek_caption": 2-4 short Uzbek paragraphs for Telegram/Instagram, ending with a question.
- "narration": 2-5 English voice-over lines placed over the video. Each item:
    {{"start": seconds (number), "text": "spoken English line"}}
  Rules: first line starts between 0.5 and 2.0 s and sets the scene (teams, competition, season).
  Other lines land 1-2 s BEFORE or right ON the key actions (goals, saves, skills) you saw - they must explain what happens.
  Speaking rate is ~2.6 words/second: a line of N words needs N/2.6 seconds and must finish before the next line starts.
  Leave the last 1.5 s silent. Total speech must cover no more than 70% of the video.
  Commentary style, energetic but factual.
- "key_moments": [{{"time": seconds, "label": "what happens", "score_before": "0-1 as shown on screen",
   "score_after": "1-1", "scorer_shown_on_screen": true/false}}] for every goal/major action.
- "original_audio": one of "music_only" (only background music), "commentary" (real match commentary),
  "crowd" (stadium ambience), "silent". Be precise - if the original has real commentary or crowd noise, say so.
- "watermarks": other creators' watermarks/handles as [ymin, xmin, ymax, xmax] on a 0-1000 scale. Club badges,
  scoreboards, stadium ad boards are NOT watermarks.
- "confidence": 0-1.

FACT RULES (critical):
- Never invent a final score, scorer, minute, record or statistic.
- Name a scorer ONLY if their name is displayed on screen (graphic/caption) or written in the source title.
  Otherwise say "goal for <team>" / "the hosts double their lead" - no player name.
- Every line must match the scoreboard visible AT THAT TIMESTAMP. Before writing a line, read the scoreboard in that
  exact moment and check which side leads. Never say "levels the score" or "equalizer" unless the scoreboard shows it.
- For each key moment also record the scoreboard you saw: "score_before" and "score_after" as they appear on screen.
- If unsure about anything, describe the action ("brilliant save", "shot from distance") instead of naming facts.
"""
        g = self._gemini()
        data = g.json([g.video_part(raw_path), prompt], temperature=0.4)
        for key in ("english_title", "narration", "uzbek_caption"):
            if not data.get(key):
                raise RuntimeError(f"Gemini javobida '{key}' yo'q (Fail-Safe)")
        if float(data.get("confidence", 0)) < 0.6:
            raise RuntimeError(f"Gemini matnlariga ishonch past ({data.get('confidence')})")
        return data

    def verify_football(self, raw_title: str, data: dict) -> dict:
        """Mustaqil faktcheker: uydirma faktlarni olib tashlaydi, inglizcha matn sifatini tekshiradi."""
        prompt = f"""
You are a strict football fact-checker and English copy editor. Source title: "{raw_title}".
Visible key moments reported by the editor: {json.dumps(data.get("key_moments", []), ensure_ascii=False)}
Texts to check:
english_title: {json.dumps(data["english_title"], ensure_ascii=False)}
narration: {json.dumps(data["narration"], ensure_ascii=False)}
uzbek_title: {json.dumps(data.get("uzbek_title", ""), ensure_ascii=False)}
uzbek_caption: {json.dumps(data["uzbek_caption"], ensure_ascii=False)}

Remove any final score, score progression, scorer name, minute, record or statistic that is not written in the source
title and not listed in the visible key moments - even if it sounds right.
Check each narration line against the key moment at that timestamp: the described situation must match "score_before"
and "score_after" (no "equalizer" when the team goes ahead, no "levels the score" when they were already level).
If "scorer_shown_on_screen" is false, replace the player's name with the team ("goal for Levante").
Keep the narration natural, spoken English,
keep each item's "start" unchanged, keep club names in their real spelling. Fix grammar in English and Uzbek.
Return JSON: {{"ok": bool, "issues": ["..."], "english_title": "...", "narration": [{{"start": n, "text": "..."}}],
"uzbek_title": "...", "uzbek_caption": "..."}}
"""
        res = self._gemini().json([prompt])
        if res.get("issues"):
            print(f"🛠 Faktcheker: {res['issues']}", flush=True)
        if res.get("narration"):
            data["narration"] = res["narration"]
        for key in ("english_title", "uzbek_title", "uzbek_caption"):
            if res.get(key):
                data[key] = self.sanitize_text(res[key])
        data["english_title"] = self.strip_emojis(data["english_title"])[:90]
        if not data.get("uzbek_title"):
            data["uzbek_title"] = data["english_title"]
        return data

    def build_narration_track(self, segments: list, total_duration: float, video_id: str) -> tuple[str, list]:
        """Har bir sharh bo'lagini inglizcha AI ovozida yaratib, bitta vaqt bo'yicha joylashtirilgan yo'lakka yig'adi."""
        import asyncio
        import edge_tts

        voice = self.config.get("football_tts_voice_en", "en-US-AndrewNeural")
        parts, placed = [], []
        prev_end = 0.0
        for idx, seg in enumerate(sorted(segments, key=lambda s: float(s.get("start", 0)))):
            text = self.strip_emojis(str(seg.get("text", "")))
            if not text:
                continue
            start = max(prev_end + 0.25, float(seg.get("start", 0)))
            if start >= total_duration - 1.0:
                break
            path = os.path.join(self.downloads_dir, f"nar_{video_id}_{idx}.mp3")

            async def _tts(p=path, t=text):
                await edge_tts.Communicate(t, voice, rate="+4%").save(p)

            asyncio.run(_tts())
            dur = self.probe(path)["duration"]
            room = total_duration - 1.0 - start
            if dur > room:
                tempo = min(1.2, dur / room) if room > 0.5 else 0
                if tempo == 0:
                    break
                sped = path.replace(".mp3", "_f.mp3")
                subprocess.run(["ffmpeg", "-y", "-i", path, "-filter:a", f"atempo={tempo:.3f}", sped],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if os.path.exists(sped):
                    path, dur = sped, dur / tempo
                if dur > room:
                    break
            parts.append((start, path))
            placed.append({"start": round(start, 1), "text": text})
            prev_end = start + dur

        if not parts:
            raise RuntimeError("Inglizcha sharh yo'lagi yaratilmadi (Fail-Safe)")

        track = os.path.join(self.downloads_dir, f"narration_{video_id}.m4a")
        inputs, filters, labels = [], [], []
        for i, (start, path) in enumerate(parts):
            inputs += ["-i", path]
            filters.append(f"[{i}:a]aresample=48000,adelay={int(start * 1000)}|{int(start * 1000)}[n{i}]")
            labels.append(f"[n{i}]")
        filters.append(f"{''.join(labels)}amix=inputs={len(parts)}:duration=longest:normalize=0,"
                       f"apad=whole_dur={total_duration:.2f},atrim=0:{total_duration:.2f}[out]")
        subprocess.run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[out]",
                        "-c:a", "aac", "-b:a", "192k", track],
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        return track, placed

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

    def create_watermark_overlay(self, path: str, width: int, height: int) -> str:
        """Faqat ReF belgisi - kadr o'lchamiga mos shaffof qatlam (kadr mazmuni o'zgarmaydi)."""
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        wm_w = max(110, int(width * 0.15))
        wm_h = int(wm_w * 65 / 160)
        wm_path = os.path.join(self.downloads_dir, "watermark_ref.png")
        self.create_variant5_watermark(wm_path, size=(wm_w, wm_h))
        wm = Image.open(wm_path).convert("RGBA")
        img.paste(wm, (width - wm.width - int(width * 0.03), int(height * 0.03)), wm)
        img.save(path, "PNG")
        return path

    def render_full(self, raw_path: str, video_id: str, info: dict, delogo: list[str], narration_track: str,
                    music_path: str | None, original_audio: str) -> tuple[str, str]:
        """Videoni to'liq uzunligida qoldirib, ovozini almashtiradi."""
        out_video = os.path.join(self.output_dir, f"ref_{video_id}.mp4")
        cover = os.path.join(self.output_dir, f"ref_{video_id}_cover.jpg")
        overlay = self.create_watermark_overlay(os.path.join(self.downloads_dir, f"overlay_{video_id}.png"),
                                                info["width"], info["height"])
        dur = info["duration"]

        clean = (",".join(delogo) + ",") if delogo else ""
        vf = f"[0:v]{clean}setsar=1[vc];[vc][1:v]overlay=0:0,format=yuv420p[v]"

        # Asl ovoz: mualliflik musiqasi bo'lsa butunlay olib tashlanadi, jonli sharh/stadion shovqini saqlanadi
        keep_original = info["has_audio"] and original_audio in ("commentary", "crowd")
        orig_vol = 0.5 if original_audio == "commentary" else 0.35
        af = "[2:a]asplit=3[nar][sc1][sc2];"
        if keep_original:
            af += f"[0:a]volume={orig_vol}[orig];[orig][sc1]sidechaincompress=threshold=0.02:ratio=10:attack=15:release=450[origd];"
            mix, n_mix = "[origd][nar]", 2
        else:
            af += "[sc1]anullsink;"
            mix, n_mix = "[nar]", 1

        inputs = ["-i", raw_path, "-i", overlay, "-i", narration_track]
        if music_path:
            inputs += ["-stream_loop", "-1", "-i", music_path]
            af += (f"[3:a]volume=0.20,afade=t=in:d=1.5,afade=t=out:st={max(0, dur - 2.5):.2f}:d=2.5[mus];"
                   f"[mus][sc2]sidechaincompress=threshold=0.02:ratio=6:attack=15:release=700[musd];")
            mix += "[musd]"
            n_mix += 1
        else:
            af += "[sc2]anullsink;"
        af += f"{mix}amix=inputs={n_mix}:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,atrim=0:{dur:.2f}[aout]"

        cmd = ["ffmpeg", "-y", *inputs, "-filter_complex", f"{vf};{af}", "-map", "[v]", "-map", "[aout]",
               "-t", f"{dur:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-profile:v", "high",
               "-maxrate", "6000k", "-bufsize", "12000k",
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

        print(f"\n⚡ [V3] Video tayyorlanmoqda: {v_id} ({raw_title})", flush=True)
        raw_path = self.download_short(video_info["url"], v_id)
        info = self.probe(raw_path)
        if info["duration"] > 180:
            raise ValueError(f"Video {info['duration']:.0f}s - Shorts uchun 180s dan uzun")

        data = self.analyze_football(raw_path, raw_title, info["duration"])
        data = self.verify_football(raw_title, data)

        narration_track, placed = self.build_narration_track(data["narration"], info["duration"], v_id)
        delogo = self.boxes_to_delogo(data.get("watermarks"), info["width"], info["height"])
        if not delogo:
            delogo = self.epicfooty_delogo(channel, raw_path, info["width"], info["height"])
        music_path, music_credit = self.pick_music(v_id)

        print(f"🎬 To'liq {info['duration']:.0f}s | asl ovoz: {data.get('original_audio')} | "
              f"sharh: {len(placed)} ta | musiqa: {os.path.basename(music_path) if music_path else 'yo`q'}", flush=True)
        stamped_path, cover_path = self.render_full(raw_path, v_id, info, delogo, narration_track, music_path,
                                                    str(data.get("original_audio", "music_only")))

        en_title = data["english_title"]
        en_desc = self.sanitize_text(data.get("english_description") or en_title)
        uz_title = self.sanitize_text(data.get("uzbek_title") or en_title)
        uz_caption = self.sanitize_text(data["uzbek_caption"])
        if music_credit:
            en_desc = f"{en_desc}\n\n🎵 {music_credit}"
            uz_caption = f"{uz_caption}\n\n🎵 Music: Kevin MacLeod (incompetech.com), CC BY 4.0"
        tags = [self.strip_emojis(t)[:30] for t in (data.get("tags") or []) if self.strip_emojis(t)][:12]

        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            conn.execute("""
                INSERT INTO clean_football_posts
                (video_id, source_channel, raw_title, english_title, uzbek_title, caption, youtube_description, tags,
                 narration, raw_video_path, stamped_video_path, cover_image_path, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ready')
                ON CONFLICT(video_id) DO UPDATE SET
                    english_title = excluded.english_title, uzbek_title = excluded.uzbek_title,
                    caption = excluded.caption, youtube_description = excluded.youtube_description,
                    tags = excluded.tags, narration = excluded.narration, raw_video_path = excluded.raw_video_path,
                    stamped_video_path = excluded.stamped_video_path, cover_image_path = excluded.cover_image_path
                WHERE clean_football_posts.status IN ('ready', 'review', 'hold')
            """, (v_id, channel, raw_title, en_title, uz_title, uz_caption, en_desc,
                  json.dumps(tags, ensure_ascii=False), json.dumps(placed, ensure_ascii=False),
                  raw_path, stamped_path, cover_path))
            conn.commit()

        print(f"✅ Tayyor: {en_title} ({info['duration']:.0f}s)", flush=True)
        return {
            "video_id": v_id, "english_title": en_title, "uzbek_title": uz_title, "uzbek_caption": uz_caption,
            "youtube_description": en_desc, "tags": tags, "video_path": stamped_path, "raw_path": raw_path,
            "cover_path": cover_path, "narration": placed, "duration": info["duration"],
        }

    def process_and_upload_single(self, video_info: dict) -> bool:
        data = self.prepare_single_video(video_info)
        v_id = data["video_id"]
        video_path = data["video_path"]
        cover_path = data["cover_path"]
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
            yt_id = yt.upload_short(video_path, data["english_title"], yt_desc, tags=data.get("tags"))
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
