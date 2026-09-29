"""
@koinot_sari video pipeline (repo ichidagi rasmiy versiya).

Avvalgi versiya (.gemini/antigravity scratch papkasida) quyidagi xatolarga ega edi:
  1. Gemini videoni ko'rmasdi - sarlavha faqat YouTube title'dan "taxmin" qilinardi, shuning uchun
     kadrdagi inglizcha yozuv bilan o'zbekcha sarlavha ma'nosi mos kelmasdi va uydirma faktlar chiqardi.
  2. Qora to'siq qattiq koordinatada (y=0..540) edi - yozuv pastroq bo'lsa inglizcha qoldiq ko'rinib qolardi.
  3. Emojilar Segoe UI shriftida "□□□" bo'lib kadrga chizilardi.
  4. 1000x1920 videoga 1080x1920 overlay qo'yilib, o'ng tomoni kesilardi.
  5. Soxta "verified" (ko'k belgi) chizilardi - platforma qoidalariga zid.

Bu modul:
  - Gemini'ga VIDEO'ning o'zini yuboradi: kadrdagi matn so'zma-so'z o'qiladi (OCR), keyin sodiq tarjima qilinadi;
  - ikkinchi Gemini chaqiruvi sarlavhani asl matn bilan solishtirib, qo'shilgan/uydirma da'volarni rad etadi (Fail-Safe);
  - begona yozuvlar joyini Gemini box'lari + statik matn skaneri orqali aniqlab, to'liq yopadi;
  - kadrga faqat emojisiz matn chiziladi, video 1080x1920 ga to'g'ri moslanadi, ovoz -14 LUFS ga normallashtiriladi.

Foydalanish:
  python -m modules.koinot_pipeline https://www.youtube.com/shorts/XXXX
  python -m modules.koinot_pipeline --local-file raw.mp4 --video-id XXXX --out-dir test_out --no-queue
"""
import os
import re
import sys
import json
import time
import sqlite3
import argparse
import subprocess
from datetime import datetime, timedelta

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_dir not in sys.path:
    sys.path.insert(0, project_dir)

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

from modules.platform_paths import ensure_ffmpeg, font_bold, font_regular
from modules.ytdlp import cmd as ytdlp_cmd

ensure_ffmpeg()

CANVAS_W, CANVAS_H = 1080, 1920
EMOJI_RE = re.compile(
    "[\U00010000-\U0010FFFF\u2600-\u27BF\u2B00-\u2BFF\u2300-\u23FF\u2190-\u21FF\uFE0F\uFE0E\u200D\u20E3]+",
    flags=re.UNICODE,
)


def strip_emojis(text: str) -> str:
    return re.sub(r"\s{2,}", " ", EMOJI_RE.sub("", text or "")).strip()


class KoinotPipeline:
    def __init__(self, base_dir=None):
        self.base_dir = base_dir or project_dir
        self.config = self._load_config()
        self.db_path = os.path.join(self.base_dir, "data", "koinot_queue.db")
        self.downloads_dir = os.path.join(self.base_dir, "downloads", "koinot")
        self.output_dir = os.path.join(self.base_dir, "output", "koinot")
        self.badge_path = os.path.join(self.base_dir, "assets", "koinot", "koinot_fibonacci_badge.png")
        self.veritas_badge_path = os.path.join(self.base_dir, "assets", "veritas", "veritas_badge.png")
        self.models = self.config.get("gemini_models")
        self.font_bold = font_bold()
        self.font_regular = font_regular()
        os.makedirs(self.downloads_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)

    def _load_config(self) -> dict:
        path = os.path.join(self.base_dir, "config.json")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    @staticmethod
    def _first_existing(paths):
        for p in paths:
            if os.path.exists(p):
                return p
        raise FileNotFoundError(f"Shrift topilmadi: {paths}")

    # ------------------------------------------------------------------ yuklab olish
    def _ig_client(self):
        """Instagram manbalarini o'qish uchun klient (faqat o'qish; @koinotsari emas, ishlab turgan akkaunt sessiyasi)."""
        if not hasattr(self, "_ig"):
            from modules.instagram_direct_uploader import InstagramDirectUploader

            up = InstagramDirectUploader(config_path=os.path.join(self.base_dir, "config.json"),
                                         account_key=self.config.get("koinot_source_reader", "retrofootball"))
            if not up.login():
                raise RuntimeError("Instagram manbalarini o'qish uchun sessiya ochilmadi")
            self._ig = up.client
        return self._ig

    def _fetch_instagram(self, username: str, limit: int) -> list[dict]:
        """Sahifaning butun reel tarixi (koinot_ig_history tagacha), manbadagi like soni bo'yicha kamayish tartibida.

        Ro'yxat 12 soatga keshlanadi - har navbat tekshiruvida Instagram'ga o'nlab sahifalash so'rovi yuborilmaydi."""
        cache_path = os.path.join(self.base_dir, "data", f"ig_source_{username}.json")
        items = None
        if os.path.exists(cache_path) and time.time() - os.path.getmtime(cache_path) < 12 * 3600:
            with open(cache_path, encoding="utf-8") as f:
                items = json.load(f)
            if items and "likes" not in items[0]:
                items = None  # eski formatdagi kesh - like soni yo'q
        if items is None:
            cl = self._ig_client()
            history = int(self.config.get("koinot_ig_history", 400))
            medias = cl.user_clips_v1(cl.user_id_from_username(username), amount=history)
            items = [{"code": m.code, "duration": m.video_duration or 0, "title": (m.caption_text or "")[:300],
                      "likes": m.like_count or 0} for m in medias]
            # Manbada eng ko'p like olganlari birinchi: u yerda "o'q uzgan" video bizda ham yaxshi ishlash ehtimoli yuqori
            items.sort(key=lambda it: it["likes"], reverse=True)
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(items, f, ensure_ascii=False)
            print(f"📥 @{username}: {len(items)} ta reel ro'yxati yangilandi", flush=True)
        found = []
        for it in items:
            vid = f"ig_{it['code']}"
            if it["duration"] > 60 or self.is_known(vid):
                continue
            found.append({"video_id": vid, "title": it["title"], "url": f"https://www.instagram.com/reel/{it['code']}/"})
        return found

    def download(self, url: str, video_id: str) -> str:
        target = os.path.join(self.downloads_dir, f"raw_{video_id}.mp4")
        if os.path.exists(target) and os.path.getsize(target) > 100_000:
            return target
        if video_id.startswith("ig_"):
            # Instagram CDN havolalari tez eskiradi - yuklashdan oldin yangisini olamiz
            import requests

            cl = self._ig_client()
            video_url = cl.media_info(cl.media_pk_from_code(video_id[3:])).video_url
            with open(target, "wb") as f:
                f.write(requests.get(str(video_url), timeout=120).content)
            return target
        subprocess.run(ytdlp_cmd("-f", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                                 "--merge-output-format", "mp4", "-o", target, url),
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return target

    # ------------------------------------------------------------------ Gemini
    def _gemini_client(self):
        from modules.gemini_client import GeminiClient

        if not hasattr(self, "_gemini"):
            self._gemini = GeminiClient(self.config.get("gemini_api_key", ""), self.models)
        return self._gemini

    def _gemini_json(self, contents, lite: bool = False) -> dict:
        return self._gemini_client().json(contents, lite=lite)

    def analyze_video(self, video_path: str, source_title: str = "") -> dict:

        prompt = f"""
You are a meticulous science editor for the Uzbek astronomy channel @koinotsari.
The video is a vertical short made by ANOTHER creator. Its original title: "{source_title}".

STEP 1 - Read the video, do not guess:
- "on_screen_text": copy EXACTLY every caption/title text burned into the frames (keep original language), in reading order.
- "spoken_summary": 1-2 sentences, what is actually said/shown (English).
- "text_boxes": bounding boxes of ALL overlaid elements that belong to the other creator: caption text, channel name,
  avatar/logo, @handle, verified tick, watermark. Format [ymin, xmin, ymax, xmax], integers on a 0-1000 scale of the full frame.
  Do NOT include the actual footage area.

STEP 2 - Uzbek (Latin script) texts:
- "uz_literal": faithful Uzbek translation of on_screen_text. Same meaning, same person/tense, no added facts.
- "uz_headline": the on-screen hook in Uzbek, max 70 characters, NO emojis. It must stay faithful to on_screen_text and
  what the video shows. Curiosity is fine; exaggeration, invented numbers, invented consequences or claims are forbidden.
- "uz_caption": Instagram/Telegram description in natural Uzbek: 3-5 short paragraphs, accurate science facts only
  (if unsure - omit), emojis allowed, ending with a question to the audience, then "👉 @koinotsari" and
  "#koinot #kosmos #astronomiya #fazo #ilm #koinotsari".

STEP 3 - English texts (for the sister YouTube channel @veritascosmica, same source, do NOT skip):
- "en_headline": a clean, faithful English on-screen hook, max 70 characters, NO emojis. If on_screen_text is already
  English, lightly polish it (fix typos/casing) without changing meaning; do not add facts, numbers or exaggeration.
- "en_caption": YouTube description in natural English: 3-5 short paragraphs, accurate science facts only (if unsure -
  omit), emojis allowed, ending with a question to the audience, then "👉 @veritascosmica" and
  "#space #cosmos #astronomy #science #veritascosmica".
- "confidence": 0-1, your confidence that on_screen_text was read correctly.

Return JSON with keys: on_screen_text, spoken_summary, text_boxes, uz_literal, uz_headline, uz_caption,
en_headline, en_caption, confidence.
"""
        gemini = self._gemini_client()
        cache = os.path.splitext(video_path)[0] + ".analysis.json"
        data = gemini.json([gemini.video_part(video_path), prompt], cache_path=cache, tag="koinot_video")
        for key in ("on_screen_text", "uz_headline", "uz_caption", "en_headline", "en_caption", "text_boxes"):
            if not data.get(key):
                raise RuntimeError(f"Gemini javobida '{key}' yo'q (Fail-Safe)")
        if float(data.get("confidence", 0)) < 0.6:
            raise RuntimeError(f"Kadrdagi matn ishonchsiz o'qildi (confidence={data.get('confidence')})")
        return data

    def verify_headline(self, analysis: dict, lang: str = "uz") -> str:
        """Ikkinchi mustaqil tekshiruv: sarlavha asl matnga sodiqmi? Bo'lmasa tuzatilgan variant yoki xato."""
        key = "uz_headline" if lang == "uz" else "en_headline"
        lang_name = "UZBEK" if lang == "uz" else "ENGLISH"
        grammar_rule = "grammatical, natural Uzbek Latin" if lang == "uz" else "grammatical, natural English"
        prompt = f"""
You are a strict fact-checking editor. Compare a {lang_name} headline with its source.
SOURCE on-screen text: {json.dumps(analysis["on_screen_text"], ensure_ascii=False)}
SOURCE video summary: {json.dumps(analysis.get("spoken_summary", ""), ensure_ascii=False)}
{lang_name} headline: {json.dumps(analysis[key], ensure_ascii=False)}

Check: (1) meaning matches the source, (2) no added facts, numbers, consequences or exaggeration,
(3) {grammar_rule}, (4) max 70 characters, no emojis.
Return JSON: {{"ok": true/false, "issues": ["..."], "fixed_headline": "faithful corrected {lang_name} headline or empty"}}
"""
        result = self._gemini_client().json([prompt], lite=True, tag=f"koinot_verify_{lang}")
        if result.get("ok"):
            return strip_emojis(analysis[key])
        fixed = strip_emojis(result.get("fixed_headline", ""))
        print(f"🛠 Sarlavha tuzatildi. Muammolar: {result.get('issues')}", flush=True)
        if not fixed or len(fixed) > 80:
            raise RuntimeError(f"Sarlavha tekshiruvdan o'tmadi: {result.get('issues')}")
        return fixed

    # ------------------------------------------------------------------ geometriya
    @staticmethod
    def probe_size(video_path: str) -> tuple[int, int]:
        cap = cv2.VideoCapture(video_path)
        w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap.release()
        if w <= 0 or h <= 0:
            raise RuntimeError(f"Video o'lchami aniqlanmadi: {video_path}")
        return w, h

    @staticmethod
    def static_text_rows(video_path: str, samples: int = 6) -> np.ndarray:
        """Barcha namunaviy kadrlarda o'zgarmay turgan yorqin matn piksellari soni (har bir qator uchun)."""
        cap = cv2.VideoCapture(video_path)
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
        mask = None
        for i in range(samples):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(total * (i + 0.5) / samples))
            ok, frame = cap.read()
            if not ok:
                continue
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            bright = (hsv[:, :, 2] > 170) & (hsv[:, :, 1] < 60)
            mask = bright if mask is None else (mask & bright)
        cap.release()
        if mask is None:
            return np.zeros(1)
        return mask.sum(axis=1)

    def cover_regions(self, video_path: str, text_boxes: list) -> tuple[int, int]:
        """Manba koordinatalarida: (yuqori to'siq oxiri, pastki to'siq boshi)."""
        w, h = self.probe_size(video_path)
        top_end, bottom_start = 0, h
        for box in text_boxes:
            if not isinstance(box, (list, tuple)) or len(box) != 4:
                continue
            ymin, _, ymax, _ = [float(v) for v in box]
            if ymax <= 500:
                top_end = max(top_end, int(ymax / 1000 * h))
            elif ymin >= 500:
                bottom_start = min(bottom_start, int(ymin / 1000 * h))

        # Gemini box'i matnning oxirgi qatorini qisqa olgan bo'lsa - statik matn skaneri bilan kengaytirish
        rows = self.static_text_rows(video_path)
        threshold = max(12, int(w * 0.012))
        limit = min(int(h * 0.5), top_end + int(h * 0.06))
        y = top_end
        while y < limit and y < len(rows):
            if rows[y] > threshold:
                top_end = y + 1
            y += 1
        margin = int(h * 0.012)
        top_end = min(int(h * 0.5), top_end + margin) if top_end else 0
        bottom_start = max(int(h * 0.5), bottom_start - margin) if bottom_start < h else h
        return top_end, bottom_start

    # ------------------------------------------------------------------ overlay
    def _wrap(self, draw, text, font, max_w):
        lines, cur = [], ""
        for word in text.split():
            trial = f"{cur} {word}".strip()
            if draw.textlength(trial, font=font) <= max_w:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        return lines

    def create_overlay(self, path: str, headline: str, top_cover: int, bottom_cover: int,
                        brand_name: str = "Koinot Sari", brand_handle: str = "@koinotsari",
                        badge_path: str = "") -> None:
        badge_path = badge_path or self.badge_path
        img = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        pad_x = 60
        headline = strip_emojis(headline)

        # Headline shriftini joyga sig'adigan qilib tanlash (max 3 qator)
        header_bottom = 190
        for size in (66, 60, 54, 48, 44):
            font_head = ImageFont.truetype(self.font_bold, size)
            lines = self._wrap(draw, headline, font_head, CANVAS_W - 2 * pad_x)
            block_h = len(lines) * int(size * 1.25)
            if len(lines) <= 3:
                break
        needed = header_bottom + block_h + 40
        top_cover = max(top_cover, needed)

        draw.rectangle([(0, 0), (CANVAS_W, top_cover)], fill=(0, 0, 0, 255))
        for i in range(36):
            draw.line([(0, top_cover + i), (CANVAS_W, top_cover + i)], fill=(0, 0, 0, int(255 * (1 - i / 36))))
        if bottom_cover < CANVAS_H:
            draw.rectangle([(0, bottom_cover), (CANVAS_W, CANVAS_H)], fill=(0, 0, 0, 255))

        # Brend sarlavhasi (soxta verified belgisisiz)
        x, y = pad_x, 70
        if os.path.exists(badge_path):
            badge = Image.open(badge_path).convert("RGBA").resize((84, 84), Image.Resampling.LANCZOS)
            img.paste(badge, (x, y), badge)
        draw.text((x + 104, y + 4), brand_name, font=ImageFont.truetype(self.font_bold, 40), fill=(255, 255, 255, 255))
        draw.text((x + 104, y + 52), brand_handle, font=ImageFont.truetype(self.font_regular, 27), fill=(94, 234, 212, 255))

        # Headline: pastga, video boshlanishiga yaqin tekislanadi
        line_h = int(font_head.size * 1.25)
        y_text = max(header_bottom, top_cover - 30 - len(lines) * line_h)
        for line in lines:
            draw.text((pad_x, y_text), line, font=font_head, fill=(255, 255, 255, 255))
            y_text += line_h

        if bottom_cover < CANVAS_H - 60:
            f_bot = ImageFont.truetype(self.font_regular, 30)
            tw = draw.textlength(brand_handle, font=f_bot)
            draw.text(((CANVAS_W - tw) / 2, bottom_cover + 40), brand_handle, font=f_bot, fill=(156, 163, 175, 230))
        img.save(path, "PNG")

    # ------------------------------------------------------------------ render
    def render(self, raw_path: str, overlay_path: str, out_path: str) -> None:
        vf = (
            f"[0:v]scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=decrease,"
            f"pad={CANVAS_W}:{CANVAS_H}:(ow-iw)/2:(oh-ih)/2:black,setsar=1[bg];"
            f"[bg][1:v]overlay=0:0[v]"
        )
        subprocess.run([
            "ffmpeg", "-y", "-i", raw_path, "-i", overlay_path,
            "-filter_complex", vf, "-map", "[v]", "-map", "0:a?",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", "30",
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart", out_path
        ], check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # ------------------------------------------------------------------ navbat
    def next_free_slot(self, conn, column: str = "scheduled_for") -> str:
        """Berilgan ustunda navbatdagi bo'sh slotni topadi (mavjud yozuvlar orasidagi eng kattasidan keyin)."""
        config_key = "veritas_schedule" if column == "veritas_scheduled_for" else "koinot_schedule"
        slots = self.config.get(config_key, ["07:00", "19:00"])
        # Rad etilgan (masalan, takror deb chetlatilgan) yozuvlar slotni band qilmaydi, aks holda navbatda teshik qoladi.
        where = " WHERE status != 'rejected'" if column == "scheduled_for" else ""
        row = conn.execute(f"SELECT MAX({column}) FROM koinot_posts{where}").fetchone()
        base = datetime.now()
        if row and row[0]:
            base = max(base, datetime.strptime(row[0], "%Y-%m-%d %H:%M:%S"))
        day = base.date()
        for _ in range(60):
            for s in sorted(slots):
                cand = datetime.strptime(f"{day} {s}", "%Y-%m-%d %H:%M")
                if cand > base:
                    return cand.strftime("%Y-%m-%d %H:%M:%S")
            day += timedelta(days=1)
        raise RuntimeError("Bo'sh slot topilmadi")

    def enqueue(self, video_id: str, title: str, video_path: str, caption: str,
                veritas_path: str = "", veritas_title: str = "", veritas_caption: str = "") -> str:
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            slot = self.next_free_slot(conn, "scheduled_for")
            veritas_slot = self.next_free_slot(conn, "veritas_scheduled_for") if veritas_path else None
            conn.execute("""
                INSERT INTO koinot_posts
                    (video_id, video_title, video_path, caption, scheduled_for, status,
                     veritas_video_path, veritas_video_title, veritas_caption, veritas_scheduled_for, veritas_status)
                VALUES (?, ?, ?, ?, ?, 'queued', ?, ?, ?, ?, ?)
            """, (video_id, title, video_path, caption, slot,
                  veritas_path, veritas_title, veritas_caption, veritas_slot,
                  'pending' if veritas_path else None))
            conn.commit()
        return slot

    def is_known(self, video_id: str) -> bool:
        if not os.path.exists(self.db_path):
            return False
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            return conn.execute("SELECT 1 FROM koinot_posts WHERE video_id = ?", (video_id,)).fetchone() is not None

    def fetch_candidates(self, limit_per_channel: int = 15) -> list[dict]:
        sources = self.config.get("koinot_sources", [
            "https://www.youtube.com/@BeyondEarthNova/shorts",
            "https://www.youtube.com/@universiauni/shorts",
        ])
        found = []
        for src in sources:
            ig = re.match(r"https?://(?:www\.)?instagram\.com/([A-Za-z0-9_.]+)/?$", src)
            if ig:
                try:
                    found += self._fetch_instagram(ig.group(1), limit_per_channel)
                except Exception as err:
                    print(f"⚠️ Koinot Instagram manbasi o'qilmadi ({src}): {err}", flush=True)
                continue
            try:
                out = subprocess.check_output(
                    ytdlp_cmd("--flat-playlist", "-J", "--playlist-end", str(limit_per_channel), src),
                    text=True, encoding="utf-8", stderr=subprocess.DEVNULL)
                for e in json.loads(out).get("entries", []):
                    vid = e.get("id")
                    if vid and not self.is_known(vid):
                        found.append({"video_id": vid, "title": e.get("title", ""),
                                      "url": f"https://www.youtube.com/shorts/{vid}"})
            except Exception as err:
                print(f"⚠️ Koinot manbasi o'qilmadi ({src}): {err}", flush=True)
        return found

    def mark_rejected(self, video_id: str, reason: str) -> None:
        """Mazmunan yaroqsiz video qayta-qayta tahlil qilinib Gemini kvotasi sarflanmasligi uchun."""
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            conn.execute("""
                INSERT OR IGNORE INTO koinot_posts (video_id, video_title, video_path, caption, scheduled_for, status)
                VALUES (?, ?, '', '', NULL, 'rejected')
            """, (video_id, reason[:200]))
            conn.commit()

    def retry_held(self, max_items: int = 2) -> int:
        """Gemini kvotasi tufayli to'xtab qolgan ('hold') videolarni qayta tayyorlab navbatga qaytaradi."""
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            held = conn.execute("SELECT id, video_id FROM koinot_posts WHERE status = 'hold' ORDER BY id LIMIT ?",
                                (max_items,)).fetchall()
        done = 0
        for row_id, vid in held:
            raw = os.path.join(self.downloads_dir, f"raw_{vid}.mp4")
            try:
                r = self.process(vid, local_file=raw if os.path.exists(raw) else "",
                                 url=f"https://www.youtube.com/shorts/{vid}", queue=False)
            except Exception as e:
                print(f"⚠️ Koinot hold {vid} hali tayyor emas: {e}", flush=True)
                if "Gemini javob bermadi" in str(e):
                    break
                with sqlite3.connect(self.db_path, timeout=30.0) as conn:
                    conn.execute("UPDATE koinot_posts SET status = 'rejected' WHERE id = ?", (row_id,))
                    conn.commit()
                continue
            with sqlite3.connect(self.db_path, timeout=30.0) as conn:
                slot = self.next_free_slot(conn, "scheduled_for")
                veritas_slot = self.next_free_slot(conn, "veritas_scheduled_for")
                conn.execute("""UPDATE koinot_posts SET video_path = ?, video_title = ?, caption = ?, status = 'queued',
                                scheduled_for = ?, veritas_video_path = ?, veritas_video_title = ?, veritas_caption = ?,
                                veritas_scheduled_for = ?, veritas_status = 'pending' WHERE id = ?""",
                             (r["video_path"], r["headline"], r["caption"], slot,
                              r["veritas_video_path"], r["veritas_headline"], r["veritas_caption"], veritas_slot,
                              row_id))
                conn.commit()
            done += 1
        return done

    def duplicate_topic(self, analysis: dict) -> str:
        """Yangi video oxirgi 40 ta post bilan aynan bir xil voqea/obyekt/kadr haqidami? Ha bo'lsa sababini qaytaradi."""
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            rows = conn.execute("""SELECT video_title, substr(caption, 1, 160) FROM koinot_posts
                                   WHERE status IN ('queued', 'posted') AND video_path != ''
                                   ORDER BY id DESC LIMIT 40""").fetchall()
        if not rows:
            return ""
        previous = "\n".join(f"{i + 1}. {title} - {(cap or '').replace(chr(10), ' ')}" for i, (title, cap) in enumerate(rows))
        prompt = f"""
You check an Uzbek astronomy channel for repeated topics.
NEW video:
- headline: {json.dumps(analysis.get("uz_headline", ""), ensure_ascii=False)}
- on-screen text: {json.dumps(analysis.get("on_screen_text", ""), ensure_ascii=False)}
- what it shows: {json.dumps(analysis.get("spoken_summary", ""), ensure_ascii=False)}

PREVIOUS posts (title - start of caption):
{previous}

Is the NEW video about the SAME specific event, object, experiment or footage as one of the previous posts
(e.g. the same SuitSat spacesuit release, the same star being torn apart by a black hole, the same S2 orbit test)?
Sharing only a broad field (two different black hole stories, two different Mars missions) is NOT a duplicate.
Return JSON: {{"duplicate": true/false, "match": <number of the previous post or 0>, "reason": "short reason"}}
"""
        result = self._gemini_client().json([prompt], lite=True, tag="koinot_dedup")
        if not result.get("duplicate"):
            return ""
        match = int(result.get("match") or 0)
        title = rows[match - 1][0] if 0 < match <= len(rows) else "?"
        return f"\"{title}\" bilan bir xil: {result.get('reason', '')}"

    def ensure_queue(self, min_queued: int = 4, max_new: int = 2) -> int:
        added = self.retry_held(max_items=max_new)
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            queued = conn.execute("SELECT COUNT(*) FROM koinot_posts WHERE status = 'queued'").fetchone()[0]
        if queued >= min_queued or added >= max_new:
            return added
        trials = 0
        for cand in self.fetch_candidates():
            if added >= max_new or trials >= max_new * 2:  # takror/yaroqsiz chiqqanlar ham urinish hisoblanadi
                break
            trials += 1
            try:
                self.process(cand["video_id"], url=cand["url"], source_title=cand["title"])
                added += 1
            except Exception as e:
                print(f"⚠️ Koinot {cand['video_id']} tayyorlanmadi: {e}", flush=True)
                if "Gemini javob bermadi" in str(e):
                    break  # API vaqtincha ishlamayapti - keyingi urinishda davom etamiz
                self.mark_rejected(cand["video_id"], str(e))
        return added

    # ------------------------------------------------------------------ to'liq jarayon
    def process(self, video_id: str, url: str = "", source_title: str = "", local_file: str = "",
                out_dir: str = "", queue: bool = True) -> dict:
        if queue and self.is_known(video_id):
            raise RuntimeError(f"{video_id} allaqachon navbatda/nashr etilgan")
        raw = local_file or self.download(url, video_id)
        cap = cv2.VideoCapture(raw)
        duration = cap.get(cv2.CAP_PROP_FRAME_COUNT) / (cap.get(cv2.CAP_PROP_FPS) or 30)
        cap.release()
        if duration > 60:
            raise ValueError(f"Video juda uzun ({duration:.0f}s) - Shorts/Reels uchun 60s gacha olinadi")
        out_dir = out_dir or self.output_dir
        os.makedirs(out_dir, exist_ok=True)

        print(f"🔭 [{video_id}] Gemini videoni tahlil qilmoqda...", flush=True)
        analysis = self.analyze_video(raw, source_title)
        if queue:
            duplicate = self.duplicate_topic(analysis)
            if duplicate:
                raise ValueError(f"Mavzu takrori - {duplicate}")
        print(f"   Kadrdagi asl matn: {analysis['on_screen_text']}", flush=True)
        print(f"   So'zma-so'z tarjima: {analysis.get('uz_literal')}", flush=True)
        headline = self.verify_headline(analysis, lang="uz")
        print(f"   ✅ Tasdiqlangan sarlavha: {headline}", flush=True)
        en_headline = self.verify_headline(analysis, lang="en")
        print(f"   ✅ Confirmed English headline: {en_headline}", flush=True)

        w, h = self.probe_size(raw)
        top_src, bottom_src = self.cover_regions(raw, analysis["text_boxes"])
        scale = min(CANVAS_W / w, CANVAS_H / h)
        pad_y = (CANVAS_H - h * scale) / 2
        top_cover = int(top_src * scale + pad_y) if top_src else 0
        bottom_cover = int(bottom_src * scale + pad_y) if bottom_src < h else CANVAS_H

        overlay = os.path.join(out_dir, f"overlay_{video_id}.png")
        final = os.path.join(out_dir, f"koinot_{video_id}.mp4")
        self.create_overlay(overlay, headline, top_cover, bottom_cover)
        self.render(raw, overlay, final)
        print(f"🎬 Render tayyor: {final}", flush=True)

        veritas_overlay = os.path.join(out_dir, f"veritas_overlay_{video_id}.png")
        veritas_final = os.path.join(out_dir, f"veritas_{video_id}.mp4")
        self.create_overlay(veritas_overlay, en_headline, top_cover, bottom_cover,
                             brand_name="Veritas Cosmica", brand_handle="@veritascosmica",
                             badge_path=self.veritas_badge_path)
        self.render(raw, veritas_overlay, veritas_final)
        print(f"🎬 Veritas render tayyor: {veritas_final}", flush=True)

        result = {"video_id": video_id, "headline": headline, "caption": analysis["uz_caption"],
                  "on_screen_text": analysis["on_screen_text"], "video_path": final,
                  "veritas_headline": en_headline, "veritas_caption": analysis["en_caption"],
                  "veritas_video_path": veritas_final}
        if queue:
            result["scheduled_for"] = self.enqueue(video_id, headline, final, analysis["uz_caption"],
                                                     veritas_path=veritas_final, veritas_title=en_headline,
                                                     veritas_caption=analysis["en_caption"])
            print(f"🗓 Navbatga qo'shildi: {result['scheduled_for']}", flush=True)
        return result


def main():
    ap = argparse.ArgumentParser(description="@koinot_sari video pipeline")
    ap.add_argument("url", nargs="?", default="")
    ap.add_argument("--local-file", default="")
    ap.add_argument("--video-id", default="")
    ap.add_argument("--title", default="")
    ap.add_argument("--out-dir", default="")
    ap.add_argument("--no-queue", action="store_true")
    args = ap.parse_args()

    video_id = args.video_id
    if not video_id and args.url:
        m = re.search(r"(?:shorts/|v=|youtu\.be/)([\w-]{11})", args.url)
        video_id = m.group(1) if m else ""
    if not video_id:
        ap.error("video_id aniqlanmadi")
    KoinotPipeline().process(video_id, url=args.url, source_title=args.title, local_file=args.local_file,
                             out_dir=args.out_dir, queue=not args.no_queue)


if __name__ == "__main__":
    main()
