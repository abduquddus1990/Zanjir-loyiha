"""
@ufc_hlights Instagram Reels pipeline.

Manba: https://www.youtube.com/@ko.libray/shorts (KO.Library)
- Kanaldagi videolarni eng ko'p layk/ko'rishlar soni bo'yicha saralab oladi;
- Manba videodagi KO.Library logotipini to'liq yopib, 3D Variant 1 (UFC HIGHLIGHTS)
  logotipini pastki chegara chizig'idan biroz yuqoriga chiqib turadigan qilib o'rnatadi;
- Inglizcha opisanie (title + description)ni o'zbek tiliga tarjima qiladi;
- Kuniga 2 mahal (07:00 va 20:00) @ufc_hlights Instagram kanaliga yuklaydi.
"""
import os
import re
import sys
import json
import sqlite3
import argparse
import subprocess
from datetime import datetime, timedelta

import cv2
import numpy as np
from PIL import Image, ImageFilter

project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_dir not in sys.path:
    sys.path.insert(0, project_dir)

if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from modules.platform_paths import ensure_ffmpeg
from modules.ytdlp import cmd as ytdlp_cmd

ensure_ffmpeg()

CANVAS_W, CANVAS_H = 1080, 1920


class UFCPipeline:
    def __init__(self, base_dir=None):
        self.base_dir = base_dir or project_dir
        self.config = self._load_config()
        self.db_path = os.path.join(self.base_dir, "data", "ufc_queue.db")
        self.downloads_dir = os.path.join(self.base_dir, "downloads", "ufc")
        self.output_dir = os.path.join(self.base_dir, "output", "ufc")
        self.logo_dir = os.path.join(self.base_dir, "assets", "ufc_logos_3d")
        self.logo_jpg = os.path.join(self.logo_dir, "3D_1_fist_neon_arch.jpg")
        self.logo_transparent = os.path.join(self.logo_dir, "ufc_3d_variant1_triangle.png")
        self.overlay_cache = os.path.join(self.logo_dir, "ufc_overlay_triangle_1080x1920.png")
        self.models = self.config.get("gemini_models")
        os.makedirs(self.downloads_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    def _load_config(self) -> dict:
        path = os.path.join(self.base_dir, "config.json")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS ufc_posts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    video_id TEXT UNIQUE,
                    video_title TEXT,
                    video_path TEXT,
                    caption TEXT,
                    like_count INTEGER DEFAULT 0,
                    view_count INTEGER DEFAULT 0,
                    scheduled_for TIMESTAMP,
                    status TEXT DEFAULT 'queued',
                    uploaded_at TIMESTAMP
                )
            """)
            conn.commit()

    # ------------------------------------------------------------------ 3D Logo Overlay
    def ensure_transparent_logo(self) -> str:
        """Logoni uchburchak chegarasi bo'yicha qirqadi: neon uchburchak (ichi bilan) + "UFC HIGHLIGHTS" yozuvi qoladi,
        tashqaridagi qora fon va yoyilgan nur to'liq shaffof bo'ladi."""
        if os.path.exists(self.logo_transparent) and os.path.getsize(self.logo_transparent) > 10_000:
            return self.logo_transparent
        if not os.path.exists(self.logo_jpg):
            raise FileNotFoundError(f"3D UFC logo topilmadi: {self.logo_jpg}")

        img = cv2.imread(self.logo_jpg)
        b, g, r = [img[:, :, i].astype(int) for i in range(3)]
        h_l = img.shape[0]

        # 1. Uchburchak: qizil neon chiziqlarining qavariq qobig'i (convex hull)
        neon = ((r > 170) & (r - g > 60) & (r - b > 60)).astype(np.uint8) * 255
        neon = cv2.morphologyEx(neon, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        n, labels, stats, _ = cv2.connectedComponentsWithStats(neon)
        neon_big = np.zeros_like(neon)
        for i in range(1, n):
            if stats[i, cv2.CC_STAT_AREA] > 800:  # mayda uchqunlar emas, faqat ramka chiziqlari
                neon_big[labels == i] = 255
        triangle = np.zeros_like(neon)
        cv2.fillConvexPoly(triangle, cv2.convexHull(cv2.findNonZero(neon_big)), 255)

        # 2. "UFC HIGHLIGHTS" yozuv bloki: logoning pastki yarmidagi eng katta yorqin qism (ichki teshiklari to'ldiriladi)
        body = (img.max(axis=2) > 40).astype(np.uint8) * 255
        body = cv2.morphologyEx(body, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        body[: int(h_l * 0.53)] = 0
        n, labels, stats, _ = cv2.connectedComponentsWithStats(body)
        text = np.zeros_like(body)
        if n > 1:
            text[labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))] = 255
        text = cv2.morphologyEx(text, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
        contours, _ = cv2.findContours(text, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(text, contours, -1, 255, -1)

        alpha = cv2.GaussianBlur(np.maximum(triangle, text), (5, 5), 0)
        rgba = cv2.cvtColor(img, cv2.COLOR_BGR2RGBA)
        rgba[:, :, 3] = alpha
        clean_logo = Image.fromarray(rgba, "RGBA")
        bbox = clean_logo.getbbox()
        if bbox:
            clean_logo = clean_logo.crop(bbox)
        os.makedirs(self.logo_dir, exist_ok=True)
        clean_logo.save(self.logo_transparent, "PNG")
        return self.logo_transparent

    def get_overlay_png(self) -> str:
        """
        1080x1920 o'lchamli tayyor overlay: faqat uchburchak 3D (UFC HIGHLIGHTS) logotipi, atrofida qora fon yoki soya yo'q.
        Logo pastki qismdagi (xiralashtirilgan) KO.Library logotipi ustiga, proporsiyasi buzilmagan holda qo'yiladi.
        """
        if os.path.exists(self.overlay_cache) and os.path.getsize(self.overlay_cache) > 20_000:
            return self.overlay_cache

        clean_logo = Image.open(self.ensure_transparent_logo()).convert("RGBA")
        canvas = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
        target_w = 460
        target_h = int(clean_logo.height * target_w / clean_logo.width)
        logo_resized = clean_logo.resize((target_w, target_h), Image.Resampling.LANCZOS)
        pos_x = (CANVAS_W - target_w) // 2
        pos_y = CANVAS_H - target_h - 25
        canvas.paste(logo_resized, (pos_x, pos_y), logo_resized)
        canvas.save(self.overlay_cache, "PNG")
        return self.overlay_cache

    def blur_boxes(self) -> list[list[int]]:
        """1080x1920 kadrdagi begona kanal (KO.Library) yozuvlari joylari: [x, y, w, h]. Ular qora bilan emas, xiralashtirib yopiladi.
        - footage ichidagi kichik "Ko.Library" suv belgisi;
        - pastki qismdagi katta KO.Library logotipi (ustiga bizning logo tushadi)."""
        return self.config.get("ufc_blur_boxes", [[450, 1245, 180, 80], [220, 1480, 640, 410]])

    # ------------------------------------------------------------------ Yuklab olish va Meta
    def download_and_meta(self, video_id: str, url: str = "") -> tuple[str, dict]:
        url = url or f"https://www.youtube.com/shorts/{video_id}"
        raw_path = os.path.join(self.downloads_dir, f"raw_{video_id}.mp4")
        meta_path = os.path.join(self.downloads_dir, f"meta_{video_id}.json")

        meta = {}
        if os.path.exists(meta_path):
            try:
                with open(meta_path, "r", encoding="utf-8") as f:
                    meta = json.load(f)
            except Exception:
                meta = {}

        if not meta:
            try:
                out = subprocess.check_output(
                    ytdlp_cmd("--dump-json", "--no-download", url),
                    text=True, encoding="utf-8", stderr=subprocess.DEVNULL
                )
                meta = json.loads(out)
                with open(meta_path, "w", encoding="utf-8") as f:
                    json.dump(meta, f, ensure_ascii=False, indent=2)
            except Exception as e:
                print(f"⚠️ Meta olinmadi ({video_id}): {e}", flush=True)

        if not os.path.exists(raw_path) or os.path.getsize(raw_path) < 100_000:
            fmt = "bestvideo[height<=1920][ext=mp4]+bestaudio[ext=m4a]/best[height<=1920][ext=mp4]/best"
            subprocess.run(
                ytdlp_cmd("-f", fmt, "--merge-output-format", "mp4", "-o", raw_path, url),
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )

        return raw_path, meta

    # ------------------------------------------------------------------ O'zbekcha Opisanie Tarjimasi
    def translate_caption(self, title: str, description: str) -> str:
        from modules.gemini_client import GeminiClient
        clean_title = re.sub(r"#\S+", "", title or "").strip()
        clean_desc = (description or "").strip()[:1500]

        prompt = f"""Quyidagi UFC jangi videosining inglizcha sarlavhasi va tavsifini (opisaniesini) o'zbek tiliga professional, qiziqarli va jonli sport uslubida tarjima qil.

MANBA SARLAVHA: {clean_title}
MANBA TAVSIF:
{clean_desc}

QAT'IY QOIDALAR:
1. Jangchilarning ism-shariflari to'g'ri yozilsin (masalan: Israel Adesanya vs. Jared Cannonier).
2. Manba tavsifda berilgan haqiqiy faktlargina tarjima qilinsin, o'zingdan uydirma qo'shma.
3. Matn tuzilishi:
   - Birinchi qatorda: 🥊 [Jangchilar va qisqa kuchli sarlavha]
   - Keyingi abzasda: 🔥 Jang tafsiloti va vaziyatning o'zbekcha tarjimasi (2-4 gap).
   - Oxirida savol: Sizningcha, bu jangda kim ustunlik qildi? Fikringizni izohlarda qoldiring! 👇
   - Kanalga chaqiriq: 👉 Eng sara UFC janglari va nokautlar uchun obuna bo'ling: @ufc_hlights
   - Xeshteglar: #ufc #mma #ufcuzbekistan #mmauzbekistan #jang #nokaut #sport #ufchlights #reelsuzb

Javobni FAQAT JSON formatida qaytar: {{"caption": "..."}}"""

        try:
            g = GeminiClient(self.config.get("gemini_api_key", ""), self.models)
            res = g.json([prompt], lite=True, tag="ufc")
            uz_text = (res.get("caption") or "").strip()
            if uz_text and len(uz_text) > 40:
                if "@ufc_hlights" not in uz_text:
                    uz_text += "\n\n👉 @ufc_hlights\n#ufc #mma #ufcuzbekistan #ufchlights"
                return uz_text
        except Exception as e:
            print(f"⚠️ Gemini tarjima xatosi, zaxira shablon ishlatiladi: {e}", flush=True)

        return (
            f"🥊 {clean_title or 'UFC Octagon Battle'} — Oktagondagi eng unutilmas va keskin to'qnashuv!\n\n"
            f"🔥 UFC jangchilarining aqlbovar qilmas mahorati va haqiqiy xarakter jangi.\n\n"
            f"Sizningcha, ushbu to'qnashuvda kim g'alabaga munosib edi? Fikringizni izohlarda qoldiring! 👇\n\n"
            f"👉 Eng sara UFC janglari va nokautlar uchun obuna bo'ling: @ufc_hlights\n\n"
            f"#ufc #mma #ufcuzbekistan #mmauzbekistan #jang #nokaut #sport #ufchlights #reelsuzb"
        )

    # ------------------------------------------------------------------ Render (9:16 + 3D Logo)
    @staticmethod
    def probe_info(video_path: str) -> tuple[int, int, float]:
        out = subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height:format=duration", "-of", "json", video_path
        ], text=True)
        data = json.loads(out)
        s = data["streams"][0]
        dur = float((data.get("format") or {}).get("duration") or 60.0)
        return int(s["width"]), int(s["height"]), dur

    def render(self, raw_path: str, out_path: str) -> None:
        overlay_path = self.get_overlay_png()
        w, h, dur = self.probe_info(raw_path)
        max_kbps = min(4000, max(1400, int(310_000 / max(dur, 10.0)) - 160))

        if w > h:
            # Agar manba 16:9 gorizontal video bo'lsa -> Smart Blur Frame 9:16 (sifatni yo'qotmasdan!)
            vf = (
                f"[0:v]split=2[bg_in][fg_in];"
                f"[bg_in]scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=increase,"
                f"crop={CANVAS_W}:{CANVAS_H},boxblur=25:5,eq=brightness=-0.18[bg];"
                f"[fg_in]scale={CANVAS_W}:-2:force_original_aspect_ratio=decrease[fg];"
                f"[bg][fg]overlay=(W-w)/2:(H-h)/2[framed];"
                f"[framed][1:v]overlay=0:0[v]"
            )
        else:
            # Manba 9:16 vertikal Short -> 1080x1920 ga moslab, pastki chegara ustiga 3D logo qo'yish
            # Begona kanal yozuvlari xiralashtiriladi (crop -> boxblur -> joyiga qaytarish), keyin logo qo'yiladi
            boxes = self.blur_boxes()
            labels = "".join(f"[c{i}]" for i in range(len(boxes)))
            vf = (
                f"[0:v]scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=decrease,"
                f"pad={CANVAS_W}:{CANVAS_H}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,split={len(boxes) + 1}[b0]{labels};"
            )
            for i, (x, y, bw, bh) in enumerate(boxes):
                radius = max(2, min(20, bh // 4 - 1))
                vf += f"[c{i}]crop={bw}:{bh}:{x}:{y},boxblur={radius}:3[bl{i}];"
                vf += f"[b{i}][bl{i}]overlay={x}:{y}[b{i + 1}];"
            vf += f"[b{len(boxes)}][1:v]overlay=0:0[v]"

        subprocess.run([
            "ffmpeg", "-y", "-i", raw_path, "-i", overlay_path,
            "-filter_complex", vf, "-map", "[v]", "-map", "0:a?",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-maxrate", f"{max_kbps}k", "-bufsize", f"{max_kbps * 2}k",
            "-pix_fmt", "yuv420p", "-r", "30",
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
            "-movflags", "+faststart", out_path
        ], check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # ------------------------------------------------------------------ Navbat va Saralash
    def is_known(self, video_id: str) -> bool:
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            return conn.execute("SELECT 1 FROM ufc_posts WHERE video_id = ?", (video_id,)).fetchone() is not None

    def fetch_top_candidates(self, limit: int = 50) -> list[dict]:
        """Manba kanaldagi videolarni eng ko'p ko'rilgan / layk yiqqanlaridan boshlab saralab qaytaradi."""
        sources = self.config.get("ufc_sources", [
            "https://www.youtube.com/@ko.libray/shorts",
        ])
        found = []
        for src in sources:
            try:
                out = subprocess.check_output(
                    ytdlp_cmd("--flat-playlist", "-J", "--playlist-end", str(limit), src),
                    text=True, encoding="utf-8", stderr=subprocess.DEVNULL
                )
                for e in json.loads(out).get("entries", []):
                    vid = e.get("id")
                    if vid and not self.is_known(vid):
                        views = int(e.get("view_count") or 0)
                        likes = int(e.get("like_count") or 0)
                        found.append({
                            "video_id": vid,
                            "title": e.get("title", ""),
                            "views": views,
                            "likes": likes,
                            "url": f"https://www.youtube.com/shorts/{vid}"
                        })
            except Exception as err:
                print(f"⚠️ UFC manbasi o'qilmadi ({src}): {err}", flush=True)

        # Eng ko'p layk va prasmotr yiqqanlari birinchi!
        found.sort(key=lambda x: (x["likes"], x["views"]), reverse=True)
        return found

    def next_free_slot(self, conn) -> str:
        slots = self.config.get("ufc_schedule", ["07:00", "20:00"])
        row = conn.execute("SELECT MAX(scheduled_for) FROM ufc_posts WHERE status = 'queued'").fetchone()
        base = datetime.now()
        if row and row[0]:
            try:
                base = max(base, datetime.strptime(row[0], "%Y-%m-%d %H:%M:%S"))
            except Exception:
                pass
        day = base.date()
        for _ in range(60):
            for s in sorted(slots):
                cand = datetime.strptime(f"{day} {s}", "%Y-%m-%d %H:%M")
                if cand > base:
                    return cand.strftime("%Y-%m-%d %H:%M:%S")
            day += timedelta(days=1)
        raise RuntimeError("Bo'sh slot topilmadi")

    def enqueue(self, video_id: str, title: str, video_path: str, caption: str, likes: int = 0, views: int = 0) -> str:
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            slot = self.next_free_slot(conn)
            conn.execute("""
                INSERT OR REPLACE INTO ufc_posts
                (video_id, video_title, video_path, caption, like_count, view_count, scheduled_for, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'queued')
            """, (video_id, title, video_path, caption, likes, views, slot))
            conn.commit()
        return slot

    def process(self, video_id: str, url: str = "", queue: bool = True) -> dict:
        print(f"🥊 [UFC Pipeline] Video tayyorlanmoqda: {video_id}...", flush=True)
        raw_path, meta = self.download_and_meta(video_id, url=url)
        title = meta.get("title") or f"UFC Highlight {video_id}"
        desc = meta.get("description") or ""
        likes = int(meta.get("like_count") or 0)
        views = int(meta.get("view_count") or 0)

        caption = self.translate_caption(title, desc)
        final_path = os.path.join(self.output_dir, f"ufc_{video_id}.mp4")
        self.render(raw_path, final_path)
        print(f"🎬 [UFC Pipeline] Render tayyor: {final_path}", flush=True)

        result = {
            "video_id": video_id,
            "title": title,
            "caption": caption,
            "video_path": final_path,
            "likes": likes,
            "views": views,
        }
        if queue:
            result["scheduled_for"] = self.enqueue(video_id, title, final_path, caption, likes, views)
            print(f"🗓 [UFC Pipeline] Navbatga qo'shildi: {result['scheduled_for']} (Views: {views:,}, Likes: {likes:,})", flush=True)
        return result

    def ensure_queue(self, min_queued: int = 4, max_new: int = 2) -> int:
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            queued = conn.execute("SELECT COUNT(*) FROM ufc_posts WHERE status = 'queued'").fetchone()[0]
        if queued >= min_queued:
            return 0

        added = 0
        trials = 0
        for cand in self.fetch_top_candidates(limit=50):
            if added >= max_new or trials >= max_new * 3:
                break
            trials += 1
            try:
                self.process(cand["video_id"], url=cand["url"], queue=True)
                added += 1
            except Exception as e:
                print(f"⚠️ UFC {cand['video_id']} tayyorlanmadi: {e}", flush=True)
        return added


def main():
    ap = argparse.ArgumentParser(description="@ufc_hlights video pipeline")
    ap.add_argument("url", nargs="?", default="")
    ap.add_argument("--video-id", default="")
    ap.add_argument("--no-queue", action="store_true")
    args = ap.parse_args()

    p = UFCPipeline()
    vid = args.video_id
    if not vid and args.url:
        m = re.search(r"(?:shorts/|v=|youtu\.be/)([A-Za-z0-9_-]{6,20})", args.url)
        vid = m.group(1) if m else args.url
    if not vid:
        p.ensure_queue(min_queued=4, max_new=2)
    else:
        p.process(vid, url=args.url, queue=not args.no_queue)


if __name__ == "__main__":
    main()
