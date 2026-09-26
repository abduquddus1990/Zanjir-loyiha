"""Rus tilidagi kosmik Instagram karusellarini o'zbekchaga o'girib, musiqali Reel slayd-shouga aylantiradi.

Jarayon:
  1. Post rasmlari, asl musiqasi va izohi yuklab olinadi (instagrapi sessiyasi orqali).
  2. Gemini barcha rasmlarni bitta chaqiruvda o'qiydi: matn bloklari joyi, ruscha matn, o'zbekcha tarjima.
  3. Ruscha matn rasmdan o'chiriladi (inpaint) va o'rniga o'xshash shriftda o'zbekchasi yoziladi.
  4. Rasmlar karuseldagidek chapga surilib almashadigan 1080x1920 videoga yig'iladi,
     asl musiqa butun video davomida uzilmay chaladi.

Ishlatish:
  python -m modules.space_carousel prepare https://www.instagram.com/p/XXXX/ ...   # navbatga qo'shish
  python -m modules.space_carousel render XXXX                                      # bitta postni tayyorlash
  python -m modules.space_carousel publish-next                                     # navbatdagisini @koinot_sari'ga
"""
import os
import re
import sys
import json
import sqlite3
import argparse
import subprocess
from datetime import datetime

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.platform_paths import ensure_ffmpeg

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS_DIR = os.path.join(BASE_DIR, "assets", "fonts")
SERIF_FONT = os.path.join(FONTS_DIR, "PT_Serif-Web-Regular.ttf")
SERIF_BOLD_FONT = os.path.join(FONTS_DIR, "PT_Serif-Web-Bold.ttf")
SANS_FONT = os.path.join(FONTS_DIR, "Inter.ttf")  # variable font: Regular/Medium/SemiBold/Bold
CANVAS_W, CANVAS_H = 1080, 1920
FPS = 30
TRANSITION = 0.6  # soniya, slayd almashish (karusel "swipe")
BRAND_HANDLE = "@koinot_sari"

SLIDE_PROMPT = """
You are an editor for the Uzbek astronomy Instagram page @koinot_sari. These {n} images are the slides of one
Russian-language Instagram carousel, in order (slide 1 = first image). Post caption (Russian): {caption}

For EVERY slide return every block of overlaid text (not text that is part of a photo, e.g. a label on a spacecraft).
A block is one visually uniform paragraph: same font, size and colour. Title and body are separate blocks.
For each block give:
- "box": [ymin, xmin, ymax, xmax] tight around the text, integers on a 0-1000 scale of the full image.
- "ru": the exact text as written (keep line breaks as \\n).
- "lines": number of text lines in the image.
- "font": "serif" or "sans"; "weight": "regular" or "bold"; "color": text colour as #RRGGBB; "align": "left"|"center".
- "role": "title", "body", or "handle" (a watermark / @username / logo text of the source page).
- "uz": natural Uzbek (Latin script) translation, faithful, same facts and numbers, no emojis. Keep it about as
  short as the Russian. Use the ‘ character in o‘ and g‘. For "handle" blocks "uz" is "".
Set "is_cta": true for a slide whose text only invites people to follow the page (usually the last one). For such a
slide write "uz" as an invitation to follow @koinot_sari instead of the source page, e.g.
"Koinot va astronomiyani sevsangiz — bu sahifa siz uchun".

Also return "uz_caption": the post caption translated into natural Uzbek (Latin script), faithful, 2-4 short
paragraphs, emojis allowed, ending with a question to the audience, then a new line "👉 {handle}" and
"#koinot #kosmos #astronomiya #fazo #ilm #koinotsari".

Return JSON: {{"slides": [{{"index": 1, "is_cta": false, "blocks": [...]}}, ...], "uz_caption": "..."}}
"""


def uz_text(text: str) -> str:
    """PT Serif'da U+02BB (ʻ) yo'q - hamma shriftda bor bo'lgan ‘ ga almashtiramiz."""
    return (text or "").replace("ʻ", "‘").replace("'", "’").strip()


def load_font(kind: str, weight: str, size: int) -> ImageFont.FreeTypeFont:
    if kind == "serif":
        return ImageFont.truetype(SERIF_BOLD_FONT if weight == "bold" else SERIF_FONT, size)
    font = ImageFont.truetype(SANS_FONT, size)
    try:
        font.set_variation_by_name("Bold" if weight == "bold" else "Regular")
    except Exception:
        pass
    return font


def hex_to_rgb(value: str, default=(255, 255, 255)) -> tuple:
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", (value or "").strip())
    if not m:
        return default
    h = m.group(1)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class SpaceCarousel:
    def __init__(self, base_dir: str = BASE_DIR):
        self.base_dir = base_dir
        self.config = json.load(open(os.path.join(base_dir, "config.json"), encoding="utf-8"))
        self.downloads_dir = os.path.join(base_dir, "downloads", "space_carousels")
        self.output_dir = os.path.join(base_dir, "output", "space_carousels")
        self.db_path = os.path.join(base_dir, "data", "space_carousel.db")
        os.makedirs(self.downloads_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS carousel_posts (
                    code TEXT PRIMARY KEY,
                    url TEXT,
                    source_user TEXT,
                    video_path TEXT,
                    caption TEXT,
                    status TEXT DEFAULT 'pending',   -- pending | ready | posted | failed
                    error TEXT,
                    added_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    ig_media_id TEXT,
                    posted_at TEXT
                )""")

    # ------------------------------------------------------------------ yuklab olish
    @staticmethod
    def code_from_url(url: str) -> str:
        m = re.search(r"instagram\.com/(?:p|reel|reels)/([A-Za-z0-9_-]+)", url)
        if not m:
            raise ValueError(f"Instagram havolasi emas: {url}")
        return m.group(1)

    def _client(self):
        from modules.instagram_direct_uploader import InstagramDirectUploader

        if not hasattr(self, "_uploader"):
            self._uploader = InstagramDirectUploader(config_path=os.path.join(self.base_dir, "config.json"),
                                                     account_key="koinot_instagram")
            if not self._uploader.login():
                raise RuntimeError("Instagram sessiyasi ochilmadi")
        return self._uploader.client

    def fetch(self, code: str) -> str:
        """Post rasmlari, musiqasi va izohini downloads/space_carousels/<code>/ ga yuklaydi."""
        import requests

        post_dir = os.path.join(self.downloads_dir, code)
        meta_path = os.path.join(post_dir, "meta.json")
        if os.path.exists(meta_path):
            return post_dir
        os.makedirs(post_dir, exist_ok=True)
        cl = self._client()
        raw = cl.private_request(f"media/{cl.media_pk_from_code(code)}/info/")["items"][0]
        items = raw.get("carousel_media") or [raw]
        slides = []
        for i, item in enumerate(items, 1):
            if item.get("media_type") != 1:
                raise RuntimeError(f"{code}: {i}-slayd rasm emas (video slaydlar hali qo'llanmaydi)")
            url = item["image_versions2"]["candidates"][0]["url"]
            path = os.path.join(post_dir, f"slide_{i:02d}.jpg")
            with open(path, "wb") as f:
                f.write(requests.get(url, timeout=60).content)
            slides.append(os.path.basename(path))

        music = (raw.get("music_metadata") or {}).get("music_info") or {}
        asset = music.get("music_asset_info") or {}
        audio_url = asset.get("progressive_download_url")
        if not audio_url:
            sound = (raw.get("music_metadata") or {}).get("original_sound_info") or {}
            audio_url = sound.get("progressive_download_url")
        if not audio_url:
            raise RuntimeError(f"{code}: postda musiqa topilmadi")
        with open(os.path.join(post_dir, "music.m4a"), "wb") as f:
            f.write(requests.get(audio_url, timeout=120).content)

        meta = {
            "code": code,
            "source_user": raw["user"]["username"],
            "caption": (raw.get("caption") or {}).get("text", ""),
            "slides": slides,
            "music_title": asset.get("title"),
            "music_artist": asset.get("display_artist"),
            "music_start_ms": (music.get("music_consumption_info") or {}).get("audio_asset_start_time_in_ms") or 0,
        }
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=1)
        return post_dir

    # ------------------------------------------------------------------ Gemini
    def analyze(self, post_dir: str, meta: dict) -> dict:
        from google.genai import types
        from modules.gemini_client import GeminiClient

        gemini = GeminiClient(self.config.get("gemini_api_key", ""), self.config.get("gemini_models"))
        parts = []
        for name in meta["slides"]:
            with open(os.path.join(post_dir, name), "rb") as f:
                parts.append(types.Part.from_bytes(data=f.read(), mime_type="image/jpeg"))
        prompt = SLIDE_PROMPT.format(n=len(parts), caption=json.dumps(meta["caption"], ensure_ascii=False),
                                     handle=BRAND_HANDLE)
        data = gemini.json(parts + [prompt], cache_path=os.path.join(post_dir, "analysis.json"),
                           tag="space_carousel")
        slides = data.get("slides") or []
        if len(slides) != len(meta["slides"]) or not data.get("uz_caption"):
            raise RuntimeError(f"Gemini javobi to'liq emas: {len(slides)} slayd, kutilgan {len(meta['slides'])}")
        return data

    # ------------------------------------------------------------------ rasmni tahrirlash
    @staticmethod
    def _text_mask(img: np.ndarray, box: tuple, color: tuple) -> np.ndarray:
        """Box ichida matn rangiga yaqin piksellar niqobi (inpaint uchun)."""
        x0, y0, x1, y1 = box
        region = img[y0:y1, x0:x1].astype(np.int16)
        target = np.array(color[::-1], dtype=np.int16)  # BGR
        dist = np.abs(region - target).sum(axis=2)
        mask = np.zeros(img.shape[:2], dtype=np.uint8)
        mask[y0:y1, x0:x1] = (dist < 220).astype(np.uint8) * 255
        return cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)), iterations=1)

    @staticmethod
    def _wrap(draw, text: str, font, max_w: int) -> list[str]:
        lines = []
        for para in text.split("\n"):
            cur = ""
            for word in para.split():
                test = f"{cur} {word}".strip()
                if draw.textlength(test, font=font) <= max_w or not cur:
                    cur = test
                else:
                    lines.append(cur)
                    cur = word
            if cur:
                lines.append(cur)
        return lines

    def localize_slide(self, src: str, slide: dict, out: str) -> None:
        img = cv2.imread(src)
        h, w = img.shape[:2]
        blocks = []
        for b in slide.get("blocks") or []:
            box = b.get("box")
            if not isinstance(box, list) or len(box) != 4:
                continue
            ymin, xmin, ymax, xmax = [float(v) for v in box]
            pad_x, pad_y = int(w * 0.015), int(h * 0.012)
            px = (max(0, int(xmin / 1000 * w) - pad_x), max(0, int(ymin / 1000 * h) - pad_y),
                  min(w, int(xmax / 1000 * w) + pad_x), min(h, int(ymax / 1000 * h) + pad_y))
            blocks.append((px, b))

        # 1. Ruscha matnni o'chirish
        mask = np.zeros((h, w), dtype=np.uint8)
        for px, b in blocks:
            mask |= self._text_mask(img, px, hex_to_rgb(b.get("color")))
        if mask.any():
            img = cv2.inpaint(img, mask, 7, cv2.INPAINT_TELEA)

        # 2. Matn zonasi ostiga silliq qoraytirish: inpaint izlarini yashiradi va o'qilishini yaxshilaydi
        pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)).convert("RGBA")
        text_blocks = [px for px, b in blocks if b.get("role") != "handle" and uz_text(b.get("uz"))]
        if text_blocks:
            top = min(p[1] for p in text_blocks)
            bottom = max(p[3] for p in text_blocks)
            fade = int(h * 0.08)
            alpha = np.zeros(h, dtype=np.float32)
            for y in range(max(0, top - fade), min(h, bottom + fade)):
                if y < top:
                    a = (y - (top - fade)) / fade
                elif y > bottom:
                    a = 1 - (y - bottom) / fade
                else:
                    a = 1.0
                alpha[y] = 0.6 * max(0.0, a) ** 1.5
            shade = np.zeros((h, w, 4), dtype=np.uint8)
            shade[:, :, 3] = (alpha[:, None] * 255).astype(np.uint8)
            pil = Image.alpha_composite(pil, Image.fromarray(shade, "RGBA"))

        # 3. O'zbekcha matnni asl joyiga yozish (bloklar yuqoridan pastga, bir-birini bosib ketmasdan)
        text_layer = Image.new("RGBA", pil.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(text_layer)
        margin_x = int(w * 0.07)
        prev_bottom, text_left = 0, margin_x
        for (x0, y0, x1, y1), b in sorted(blocks, key=lambda it: it[0][1]):
            text = uz_text(b.get("uz"))
            if b.get("role") == "handle" or not text:
                continue
            lines_src = max(1, int(b.get("lines") or 1))
            box_h = (y1 - y0) - 2 * int(h * 0.012)
            size = max(24, int(box_h / lines_src / 1.18))
            left = max(margin_x // 2, x0 + int(w * 0.015))
            max_w = w - left - margin_x
            font = load_font(b.get("font", "sans"), b.get("weight", "regular"), size)
            lines = self._wrap(draw, text, font, max_w)
            # Tarjima uzunroq bo'lib qolsa - shriftni biroz kichraytiramiz
            while len(lines) > lines_src + 1 and size > 24:
                size = int(size * 0.94)
                font = load_font(b.get("font", "sans"), b.get("weight", "regular"), size)
                lines = self._wrap(draw, text, font, max_w)
            line_h = int(size * 1.18)
            top = max(y0 + int(h * 0.012), prev_bottom + int(size * 0.35))
            if top + line_h * len(lines) > h - int(h * 0.03):
                top = h - int(h * 0.03) - line_h * len(lines)
            color = hex_to_rgb(b.get("color")) + (255,)
            for i, line in enumerate(lines):
                y = top + i * line_h
                x = (w - draw.textlength(line, font=font)) / 2 if b.get("align") == "center" else left
                draw.text((x + 2, y + 2), line, font=font, fill=(0, 0, 0, 150))  # yengil soya o'qilishi uchun
                draw.text((x, y), line, font=font, fill=color)
            prev_bottom = top + line_h * len(lines)
            text_left = left

        # CTA slaydida matn ostiga katta handle
        if slide.get("is_cta"):
            font = load_font("sans", "bold", int(w * 0.045))
            y = min(h - int(h * 0.08), prev_bottom + int(h * 0.03))
            draw.text((text_left, y), BRAND_HANDLE, font=font, fill=(120, 190, 255, 255))
        else:
            font = load_font("sans", "regular", int(w * 0.022))
            pos = (w - margin_x // 2, int(h * 0.03))
            draw.text((pos[0] + 2, pos[1] + 2), BRAND_HANDLE, font=font, fill=(0, 0, 0, 170), anchor="ra")
            draw.text(pos, BRAND_HANDLE, font=font, fill=(255, 255, 255, 190), anchor="ra")
        Image.alpha_composite(pil, text_layer).convert("RGB").save(out, quality=95)

    # ------------------------------------------------------------------ video
    @staticmethod
    def slide_duration(slide: dict) -> float:
        words = sum(len(uz_text(b.get("uz")).split()) for b in slide.get("blocks") or [])
        return float(min(9.0, max(4.0, 2.5 + words * 0.3)))

    def render_video(self, slide_paths: list, durations: list, music: str, music_start: float, out: str) -> float:
        ensure_ffmpeg()
        total = sum(durations) - TRANSITION * (len(durations) - 1)
        args = ["ffmpeg", "-y"]
        for path, dur in zip(slide_paths, durations):
            args += ["-loop", "1", "-t", f"{dur:.2f}", "-i", path]
        args += ["-ss", f"{music_start:.2f}", "-i", music]

        chains = []
        for i in range(len(slide_paths)):
            chains.append(
                f"[{i}:v]scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=decrease,"
                f"pad={CANVAS_W}:{CANVAS_H}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,fps={FPS},format=yuv420p[s{i}]")
        last, offset = "s0", 0.0
        for i in range(1, len(slide_paths)):
            offset += durations[i - 1] - TRANSITION
            chains.append(f"[{last}][s{i}]xfade=transition=slideleft:duration={TRANSITION}:offset={offset:.2f}[x{i}]")
            last = f"x{i}"
        n = len(slide_paths)
        chains.append(f"[{n}:a]atrim=0:{total:.2f},asetpts=PTS-STARTPTS,afade=t=in:d=0.5,"
                      f"afade=t=out:st={max(0.0, total - 2.0):.2f}:d=2[a]")
        args += ["-filter_complex", ";".join(chains), "-map", f"[{last}]", "-map", "[a]",
                 "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS),
                 "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{total:.2f}", "-movflags", "+faststart", out]
        subprocess.run(args, check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        return total

    # ------------------------------------------------------------------ to'liq jarayon
    def build(self, code: str) -> dict:
        post_dir = self.fetch(code)
        meta = json.load(open(os.path.join(post_dir, "meta.json"), encoding="utf-8"))
        analysis = self.analyze(post_dir, meta)
        out_dir = os.path.join(self.output_dir, code)
        os.makedirs(out_dir, exist_ok=True)
        slide_paths, durations = [], []
        for name, slide in zip(meta["slides"], analysis["slides"]):
            out = os.path.join(out_dir, name)
            self.localize_slide(os.path.join(post_dir, name), slide, out)
            slide_paths.append(out)
            durations.append(self.slide_duration(slide))
        video = os.path.join(out_dir, f"koinot_carousel_{code}.mp4")
        total = self.render_video(slide_paths, durations, os.path.join(post_dir, "music.m4a"),
                                  meta.get("music_start_ms", 0) / 1000, video)
        caption = analysis["uz_caption"].strip()
        print(f"🎬 {code}: {len(slide_paths)} slayd, {total:.0f}s -> {video}", flush=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""INSERT INTO carousel_posts (code, source_user, video_path, caption, status)
                            VALUES (?, ?, ?, ?, 'ready')
                            ON CONFLICT(code) DO UPDATE SET video_path = excluded.video_path,
                              caption = excluded.caption, source_user = excluded.source_user, status = 'ready'
                            WHERE carousel_posts.status != 'posted'""",
                         (code, meta["source_user"], video, caption))
        return {"code": code, "video_path": video, "caption": caption, "slides": slide_paths}

    def enqueue(self, urls: list) -> int:
        added = 0
        with sqlite3.connect(self.db_path) as conn:
            for url in urls:
                code = self.code_from_url(url)
                added += conn.execute("INSERT OR IGNORE INTO carousel_posts (code, url) VALUES (?, ?)",
                                      (code, url.split("?")[0])).rowcount
        return added

    def publish(self, code: str) -> str:
        from modules.instagram_direct_uploader import InstagramDirectUploader

        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute("SELECT video_path, caption, status FROM carousel_posts WHERE code = ?",
                               (code,)).fetchone()
        if not row or row[2] != "ready":
            raise RuntimeError(f"{code} nashrga tayyor emas (holat: {row[2] if row else 'yo`q'})")
        uploader = InstagramDirectUploader(config_path=os.path.join(self.base_dir, "config.json"),
                                           account_key="koinot_instagram")
        media_id = uploader.upload_reel(row[0], row[1])
        if not media_id:
            raise RuntimeError("upload_reel natija qaytarmadi")
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("UPDATE carousel_posts SET status = 'posted', ig_media_id = ?, posted_at = ? WHERE code = ?",
                         (str(media_id), datetime.now().strftime("%Y-%m-%d %H:%M:%S"), code))
        return str(media_id)

    def publish_next(self) -> str | None:
        """Navbatdagi eng eski postni tayyorlab @koinot_sari'ga joylaydi. Xato bo'lsa keyingisiga o'tadi."""
        with sqlite3.connect(self.db_path) as conn:
            codes = [r[0] for r in conn.execute(
                "SELECT code FROM carousel_posts WHERE status IN ('pending', 'ready') ORDER BY added_at, rowid")]
        for code in codes[:3]:
            try:
                self.build(code)
                return self.publish(code)
            except Exception as e:
                print(f"⚠️ Karusel {code} o'tkazib yuborildi: {e}", flush=True)
                with sqlite3.connect(self.db_path) as conn:
                    conn.execute("UPDATE carousel_posts SET status = 'failed', error = ? WHERE code = ?",
                                 (str(e)[:500], code))
        return None


def main():
    ap = argparse.ArgumentParser(description="Kosmik karusel -> o'zbekcha musiqali Reel")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("urls", nargs="+")
    r = sub.add_parser("render")
    r.add_argument("code")
    r.add_argument("--publish", action="store_true")
    sub.add_parser("publish-next")
    args = ap.parse_args()

    sc = SpaceCarousel()
    if args.cmd == "prepare":
        print(f"Navbatga qo'shildi: {sc.enqueue(args.urls)} ta")
    elif args.cmd == "render":
        res = sc.build(args.code)
        print(res["caption"])
        if args.publish:
            print("Media ID:", sc.publish(args.code))
    else:
        print("Media ID:", sc.publish_next())


if __name__ == "__main__":
    main()
