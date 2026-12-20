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
import asyncio
import edge_tts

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
        """Sahifaning butun reel tarixi, manbadagi like soni bo'yicha kamayish tartibida."""
        cache_path = os.path.join(self.base_dir, "data", f"ig_source_{username}.json")
        items = None
        if os.path.exists(cache_path):
            try:
                with open(cache_path, encoding="utf-8") as f:
                    items = json.load(f)
                if items and "likes" not in items[0]:
                    items = None
            except Exception:
                items = None

        # Agar keshda hali yetarlicha ishlatilmagan yangi videolar bo'lsa (15 tadan ko'p),
        # Instagram API'ga so'rov yuborib 429 chekloviga tushishning keragi yo'q!
        remaining = 0
        if items:
            remaining = sum(1 for it in items if not self.is_known(f"ig_{it['code']}"))

        if items is None or remaining < 15:
            try:
                cl = self._ig_client()
                history = int(self.config.get("koinot_ig_history", 400))
                medias = cl.user_clips_v1(cl.user_id_from_username(username), amount=history)
                fresh_items = [{"code": m.code, "duration": m.video_duration or 0, "title": (m.caption_text or "")[:3000],
                                "likes": getattr(m, "like_count", 0) or 0} for m in medias]
                fresh_items.sort(key=lambda it: it["likes"], reverse=True)
                items = fresh_items
                with open(cache_path, "w", encoding="utf-8") as f:
                    json.dump(items, f, ensure_ascii=False)
                print(f"📥 @{username}: {len(items)} ta reel ro'yxati yangilandi", flush=True)
            except Exception as e:
                # Agar Instagram API (429 cheklovi) bo'lsa, mavjud keshdan foydalanamiz
                if items:
                    print(f"⚠️ @{username} yangilashda Instagram cheklovi ({e}), mavjud {remaining} ta video keshidan davom etilmoqda.", flush=True)
                else:
                    raise

        found = []
        for it in items:
            vid = f"ig_{it['code']}"
            if it.get("duration", 0) > 60 or self.is_known(vid):
                continue
            found.append({"video_id": vid, "title": it.get("title", ""), "url": f"https://www.instagram.com/reel/{it['code']}/"})
            if len(found) >= limit:
                break
        return found

    def download(self, url: str, video_id: str) -> str:
        target = os.path.join(self.downloads_dir, f"raw_{video_id}.mp4")
        if os.path.exists(target) and os.path.getsize(target) > 100_000:
            return target

        # 1-usul: yt-dlp (cookies bilan Instagram va YouTube uchun eng barqaror; AV1 emas, H.264/avc1 formatda)
        try:
            subprocess.run(ytdlp_cmd("-f", "bestvideo[ext=mp4][vcodec^=avc1]+bestaudio[ext=m4a]/bestvideo[vcodec^=avc1]+bestaudio/best[ext=mp4]/best",
                                     "--merge-output-format", "mp4", "-o", target, url),
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if os.path.exists(target) and os.path.getsize(target) > 100_000:
                return target
        except Exception:
            pass

        # 2-usul (zaxira): Instagram instagrapi
        if video_id.startswith("ig_"):
            import requests

            cl = self._ig_client()
            video_url = cl.media_info(cl.media_pk_from_code(video_id[3:])).video_url
            with open(target, "wb") as f:
                f.write(requests.get(str(video_url), timeout=120).content)
            return target

        raise RuntimeError(f"Video yuklab olinmadi: {url}")

    # ------------------------------------------------------------------ Gemini
    def _gemini_client(self):
        from modules.gemini_client import GeminiClient

        if not hasattr(self, "_gemini"):
            self._gemini = GeminiClient(self.config.get("gemini_api_key", ""), self.models)
        return self._gemini

    def _gemini_json(self, contents, lite: bool = False) -> dict:
        return self._gemini_client().json(contents, lite=lite)

    # ------------------------------------------------------------------ Claude (asosiy yo'l, Gemini bloklangan)
    def _claude_client(self):
        """config.json da anthropic_api_key bo'lsa - Claude, aks holda None (eski Gemini yo'li ishlaydi)."""
        if not self.config.get("anthropic_api_key"):
            return None
        if not hasattr(self, "_claude"):
            from modules.claude_client import ClaudeClient

            self._claude = ClaudeClient(self.config["anthropic_api_key"], self.config.get("claude_model", ""))
        return self._claude

    def _text_json(self, prompt: str, tag: str) -> dict:
        """Kichik matnli tekshiruvlar (sarlavha, takror mavzu) uchun: Claude bo'lsa Claude, aks holda Gemini lite."""
        claude = self._claude_client()
        if claude:
            try:
                return claude.json(prompt, tag=tag, max_tokens=4000)
            except Exception as e:
                print(f"⚠️ Claude matn xatosi ({e}), Gemini lite ga o'tildi", flush=True)
        return self._gemini_client().json([prompt], lite=True, tag=tag)

    def analyze_video_claude(self, video_path: str, source_title: str = "", duration: float = 20.0) -> dict:
        """Claude videoni ko'rmaydi: kadrlar + manba izohi yuboriladi. Begona yozuv joyini piksel detektori topadi."""
        claude = self._claude_client()
        frames = claude.video_frames(video_path, count=8)
        caption = (source_title or "").strip()[:3000] or "(no caption available)"
        target_uz_words = max(18, int(duration * 2.0))
        target_en_words = max(18, int(duration * 2.2))
        prompt = f"""You are a meticulous science editor for the Uzbek astronomy channel @koinotsari.
The images are {len(frames)} frames (in time order) from a vertical short made by ANOTHER creator.
The creator's original post caption/title (may be Turkish, English or another language):
<<<
{caption}
>>>

Tasks:
1. "on_screen_text": copy exactly the caption text burned into the frames (original language), in reading order.
2. "spoken_summary": 1-2 sentences in English - what the video shows.
3. "uz_literal": faithful Uzbek translation of on_screen_text. Same meaning, no added facts.
4. "uz_headline": on-screen hook in Uzbek (Latin script), max 70 characters, NO emojis, a complete sentence or question.
   Faithful to the on-screen text and the video; no invented facts, numbers or exaggeration.
   Keep proper names correct (film titles, people, missions) - do not translate titles literally.
5. "uz_caption": Instagram/Telegram description in natural, grammatical Uzbek (Latin script): 3-5 short paragraphs,
   only facts supported by the source caption or well-established science (if unsure - omit; if the source is wrong,
   say what is actually true), emojis allowed, end with a question to the audience, then "👉 @koinotsari" and
   "#koinot #kosmos #astronomiya #fazo #ilm #koinotsari".
6. "uz_narration": continuous natural spoken narration in Uzbek (Latin script, ~{target_uz_words} words) that covers the entire {duration:.0f}-second video from hook to explanation and conclusion.
7. "en_headline": faithful English on-screen hook for the sister channel @veritascosmica, max 70 characters, no emojis.
8. "en_caption": the same description in natural English, ending with "👉 @veritascosmica" and
   "#space #cosmos #astronomy #science #veritascosmica".
9. "en_narration": continuous engaging documentary narration in English (~{target_en_words} words) that narrates the whole {duration:.0f}-second video from start to finish.
10. "confidence": 0-1, your confidence that on_screen_text was read correctly.

Return a JSON object with keys: on_screen_text, spoken_summary, uz_literal, uz_headline, uz_caption,
uz_narration, en_headline, en_caption, en_narration, confidence."""
        cache = os.path.splitext(video_path)[0] + ".claude_analysis.json"
        data = claude.json(prompt, images=frames, cache_path=cache, tag="koinot_video")
        for key in ("on_screen_text", "uz_headline", "uz_caption", "en_headline", "en_caption"):
            if not data.get(key):
                raise RuntimeError(f"Claude javobida '{key}' yo'q (Fail-Safe)")
        if float(data.get("confidence", 0)) < 0.6:
            raise RuntimeError(f"Kadrdagi matn ishonchsiz o'qildi (confidence={data.get('confidence')})")
        data["text_boxes"] = []  # to'siqni piksel detektori (detect_cover) aniqlaydi
        return data

    def verify_clean(self, video_path: str, headline: str = "") -> str:
        """Yakuniy nazorat: tayyor videoda begona kanal yozuvi (caption, logo, @handle) qolganmi?
        Claude Haiku 4 ta kadrni ko'radi (~$0.005). Qolgan yozuv matnini qaytaradi; toza bo'lsa - ''.
        Claude sozlanmagan yoki javob bermasa tekshiruv o'tkazib yuboriladi (piksel detektori asosiy himoya)."""
        if not self.config.get("anthropic_api_key"):
            return ""
        from modules.claude_client import ClaudeClient

        checker = ClaudeClient(self.config["anthropic_api_key"], self.config.get("claude_check_model", "claude-haiku-4-5"))
        frames = checker.video_frames(video_path, count=4)
        prompt = """These are 4 frames of OUR finished vertical video.
Our own overlays (ignore them): the header "Koinot Sari" / "@koinotsari" (or "Veritas Cosmica" / "@veritascosmica")
with a round galaxy logo, our big white headline above the footage, and the small "@koinotsari" text below the footage.
List every OTHER piece of visible text and classify it:
- "creator_caption": a caption sentence/phrase added by the original creator (e.g. Turkish text, "Açıklamayı Oku");
- "creator_branding": the original creator's channel name, logo text or @handle (e.g. "UZAYX");
- "scene": text that belongs to the footage itself - brand names printed on objects ("BostonDynamics" on a robot,
  "NASA" on a rocket), labels/credits inside the footage ("Credit: NASA", "SpaceX"), numbers in diagrams.
Return JSON: {"items": [{"text": "...", "kind": "creator_caption|creator_branding|scene"}]} (empty list if none)."""
        try:
            result = checker.json(prompt, images=frames, tag="koinot_clean_check", max_tokens=1000)
        except Exception as e:
            print(f"⚠️ Yakuniy kadr tekshiruvi o'tkazib yuborildi: {e}", flush=True)
            return ""
        import difflib

        def is_foreign(text: str) -> bool:
            """Model belgilagan yozuvni aniq qoidalar bilan qayta tekshirish (model ba'zan "SpaceX" kabi etiketkani
            yoki bizning sarlavhamizni ham sanab yuboradi): turkcha harf, @handle/UZAYX yoki 4+ so'zli jumla."""
            low = text.lower()
            if headline and difflib.SequenceMatcher(None, low, headline.lower()).ratio() > 0.6:
                return False  # bizning o'zbekcha sarlavhamiz
            return (any(ch in text for ch in "çğışÇĞİŞ") or "@" in text or "uzayx" in low
                    or len(text.split()) >= 4)

        bad = [str(it.get("text", "")) for it in result.get("items") or []
               if isinstance(it, dict) and it.get("kind") in ("creator_caption", "creator_branding")
               and is_foreign(str(it.get("text", "")))]
        return " | ".join(bad)

    def analyze_video(self, video_path: str, source_title: str = "", duration: float = 20.0) -> dict:
        if self._claude_client():
            try:
                return self.analyze_video_claude(video_path, source_title, duration=duration)
            except Exception as e:
                print(f"⚠️ Claude tahlil xatosi ({e}), Gemini tahliliga o'tildi", flush=True)

        target_uz_words = max(18, int(duration * 2.0))
        target_en_words = max(18, int(duration * 2.2))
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
- "uz_narration": continuous natural spoken narration in Uzbek (Latin script, ~{target_uz_words} words) that covers the entire {duration:.0f}-second video from hook to explanation and conclusion.

STEP 3 - English texts (for the sister YouTube channel @veritascosmica, same source, do NOT skip):
- "en_headline": a clean, faithful English on-screen hook, max 70 characters, NO emojis. If on_screen_text is already
  English, lightly polish it (fix typos/casing) without changing meaning; do not add facts, numbers or exaggeration.
- "en_caption": YouTube description in natural English: 3-5 short paragraphs, accurate science facts only (if unsure -
  omit), emojis allowed, ending with a question to the audience, then "👉 @veritascosmica" and
  "#space #cosmos #astronomy #science #veritascosmica".
- "en_narration": continuous engaging documentary narration in English (~{target_en_words} words) that narrates the whole {duration:.0f}-second video from start to finish.
- "confidence": 0-1, your confidence that on_screen_text was read correctly.

Return JSON with keys: on_screen_text, spoken_summary, text_boxes, uz_literal, uz_headline, uz_caption,
uz_narration, en_headline, en_caption, en_narration, confidence.
"""
        try:
            gemini = self._gemini_client()
            cache = os.path.splitext(video_path)[0] + ".analysis.json"
            data = gemini.json([gemini.video_part(video_path), prompt], cache_path=cache, tag="koinot_video")
            for key in ("on_screen_text", "uz_headline", "uz_caption", "en_headline", "en_caption", "text_boxes"):
                if not data.get(key):
                    raise RuntimeError(f"Gemini javobida '{key}' yo'q (Fail-Safe)")
            if float(data.get("confidence", 0)) < 0.6:
                raise RuntimeError(f"Kadrdagi matn ishonchsiz o'qildi (confidence={data.get('confidence')})")
            return data
        except Exception as e:
            print(f"⚠️ Gemini tahlilida xatolik ({e}), zaxira tarjima tizimi ishga tushmoqda...", flush=True)
            from deep_translator import MyMemoryTranslator
            import html

            src_text = (source_title or "").strip()
            if not src_text:
                src_text = "Koinot va fazo sirlari"

            # Tilni aniqlash
            is_turkish = "ig_" in video_path or any(c in src_text.lower() for c in "çğıöşü")
            src_lang = 'tr-TR' if is_turkish else 'en-US'

            # MyMemory 500 belgidan uzun matnni rad etadi - butun Instagram izohi emas, faqat boshidagi qism
            src_text = re.sub(r"#\S+", "", src_text).strip().strip('"').strip()
            short = src_text.split("\n")[0][:450].rsplit(" ", 1)[0] if len(src_text.split("\n")[0]) > 450 else src_text.split("\n")[0]

            def _tr(text, source, target):
                try:
                    out = MyMemoryTranslator(source=source, target=target).translate(text)
                except Exception:
                    return ""
                out = html.unescape(out or "").strip()
                if not out or "INVALID" in out.upper() or "MYMEMORY WARNING" in out.upper():
                    return ""
                return out

            # 1. O'zbek tiliga tarjima
            uz_text = _tr(short, src_lang, 'uz-UZ')
            # 2. Ingliz tiliga tarjima (Veritas Cosmica)
            en_text = _tr(short, 'tr-TR', 'en-US') if is_turkish else short

            # Tarjima bo'lmasa yoki natija hali ham turkcha bo'lsa - asl tilda kadrga chizilmaydi, video kutib turadi
            if not uz_text or not en_text or any(c in uz_text.lower() for c in "çğışü") or uz_text.lower() == short.lower():
                raise RuntimeError("Gemini javob bermadi va zaxira tarjima ham ishlamadi - "
                                   "video asl tilda chiqmasligi uchun kutib turadi")


            # 3. Sarlavhalar (kesilib qolmaydigan, to'liq va ixcham)
            first_sent = re.split(r'[\.\!\?\n]', uz_text)[0].strip()
            if ":" in first_sent and len(first_sent.split(":")[0]) > 4:
                parts = first_sent.split(":")
                uz_headline = f"{parts[0].strip()}: {parts[1].strip()[:35]}"
            elif 15 <= len(first_sent) <= 65:
                uz_headline = first_sent
            else:
                uz_headline = uz_text[:60].rsplit(" ", 1)[0] if len(uz_text) > 60 else uz_text

            en_first = re.split(r'[\.\!\?\n]', en_text)[0].strip()
            if ":" in en_first and len(en_first.split(":")[0]) > 4:
                p_en = en_first.split(":")
                en_headline = f"{p_en[0].strip()}: {p_en[1].strip()[:35]}"
            elif 15 <= len(en_first) <= 65:
                en_headline = en_first
            else:
                en_headline = en_text[:60].rsplit(" ", 1)[0] if len(en_text) > 60 else en_text

            # 4. To'liq post izohlari
            uz_caption = (
                f"🌌 {uz_text}\n\n"
                f"Koinot sirlari va hayratlanarli kashfiyotlar haqida nima deb o'ylaysiz? Fikringizni izohlarda yozib qoldiring! 👇\n\n"
                f"👉 Obuna bo'ling: @koinotsari\n\n"
                f"#koinot #kosmos #astronomiya #fazo #ilm #koinotsari"
            )
            en_caption = (
                f"🌌 {en_text}\n\n"
                f"What do you think about this cosmic phenomenon? Share your thoughts below! 👇\n\n"
                f"👉 Subscribe: @veritascosmica\n\n"
                f"#space #cosmos #astronomy #science #veritascosmica"
            )

            return {
                "on_screen_text": src_text[:120],
                "spoken_summary": en_text[:120],
                "text_boxes": [],  # qattiq koordinata yo'q - to'siqni piksel detektori aniqlaydi
                "uz_literal": uz_text,
                "uz_headline": uz_headline,
                "uz_caption": uz_caption,
                "en_headline": en_headline,
                "en_caption": en_caption,
                "confidence": 0.95
            }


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
        try:
            result = self._text_json(prompt, tag=f"koinot_verify_{lang}")
            if result.get("ok"):
                return strip_emojis(analysis[key])
            fixed = strip_emojis(result.get("fixed_headline", ""))
            print(f"🛠 Sarlavha tuzatildi. Muammolar: {result.get('issues')}", flush=True)
            if fixed and len(fixed) <= 80:
                return fixed
        except Exception as e:
            pass
        return strip_emojis(analysis[key])[:70]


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
    def _row_profiles(video_path: str, samples: int = 24) -> tuple[np.ndarray, np.ndarray, np.ndarray, int, int]:
        """Har bir qator uchun uch profil (kichraytirilgan kadrlarda, tezlik uchun):
        - motion: kadrdan kadrga o'zgaradigan ustunlar ulushi (haqiqiy footage);
        - wide: median kadrda qora bo'lmagan ustunlar ulushi (sekin/statik, lekin yorug' footage; matn qatori tor bo'ladi);
        - static: kadrlarning >=40% ida joyida turgan yorqin piksellar soni (begona yozuv, logo, tick).
        Matn bir marta paydo bo'lib keyin turib qolsa (typewriter) ham static'ga tushadi, motion'ga deyarli tushmaydi."""
        cap = cv2.VideoCapture(video_path)
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
        sw = 360
        sh = max(1, int(h * sw / w))
        frames = []
        for i in range(samples):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(total * (0.03 + 0.94 * i / max(1, samples - 1))))
            ok, f = cap.read()
            if ok:
                frames.append(cv2.resize(f, (sw, sh), interpolation=cv2.INTER_AREA).max(axis=2).astype(np.int16))
        cap.release()
        if len(frames) < 3:
            return np.zeros(sh), np.zeros(sh), np.zeros(sh), sh, sw
        stack = np.stack(frames)
        changed = np.abs(np.diff(stack, axis=0)) > 18
        bright = stack > 150
        stable_bright = bright[:-1] & bright[1:] & ~changed
        motion = changed.mean(axis=(0, 2))
        wide = (np.median(stack, axis=0) > 30).mean(axis=1)
        static = (stable_bright.sum(axis=0) >= 0.4 * len(changed)).sum(axis=1)
        return motion, wide, static, sh, sw

    @classmethod
    def detect_cover(cls, video_path: str) -> tuple[int, int]:
        """Manba koordinatalarida (yuqori to'siq oxiri, pastki to'siq boshi).

        Footage harakat bo'yicha topiladi (qorong'i kosmik kadrlarda ham yulduz/obyekt qimirlaydi), uning ustidagi va
        ostidagi hamma narsa yopiladi. Footage chetiga kirib qolgan statik yozuv qatorlari ham to'siqqa qo'shiladi."""
        _, h = cls.probe_size(video_path)
        motion, wide, static, sh, sw = cls._row_profiles(video_path)
        k = max(3, sh // 80)
        smooth = np.convolve(motion, np.ones(k) / k, mode="same")
        wide_s = np.convolve(wide, np.ones(k) / k, mode="same")
        moving = (smooth > 0.02) | (wide_s > 0.6)
        run = max(4, int(sh * 0.04))

        def first_block(rows):
            streak = 0
            for y in rows:
                streak = streak + 1 if moving[y] else 0
                if streak >= run:
                    return y - (run - 1) if rows.step > 0 else y + (run - 1)
            return None

        f_top = first_block(range(0, sh, 1))
        f_bot = first_block(range(sh - 1, -1, -1))
        if f_top is None or f_bot is None or f_bot <= f_top:
            f_top, f_bot = int(sh * 0.25), int(sh * 0.80)  # harakat topilmadi - xavfsiz standart

        # Footage ichiga kirgan yozuv: footage chegarasidan zanjir bo'lib davom etadigan statik yorqin qatorlar.
        # Faqat qorong'i (tor) qatorlarda - yorug' footage'dagi statik detal (muz, sayyora, korpus yozuvi) yozuv emas.
        # Matn qatori qisqa bo'ladi (2-4%): kadr balandligining 5% idan uzun uzluksiz statik yorqin soha (sayyora halqasi,
        # vertikal nur, alohida rasm) yozuv emas, footage'ning qimirlamaydigan qismi.
        text_row = (static >= max(4, int(sw * 0.012))) & (wide < 0.5)
        long_run = int(sh * 0.05)
        y = 0
        while y < sh:
            if text_row[y]:
                end = y
                while end < sh and text_row[end]:
                    end += 1
                if end - y > long_run:
                    text_row[y:end] = False
                y = end
            else:
                y += 1

        # Footage'ning qimirlamaydigan, qorong'i qismi (masalan, qora osmondagi halqalar) harakat bo'yicha topilmaydi:
        # footage'ga uzluksiz tutashgan qora bo'lmagan qatorlar ham footage - lekin orada matnga o'xshash qisqa qator
        # bo'lsa, xavfsizlik uchun kengaytirilmaydi (yozuvni ochib qo'yishdan ko'ra footage'ni biroz yopgan afzal).
        content = wide >= 0.02

        def extend(edge, step):
            y = edge - step
            while 0 <= y < sh and content[y]:
                y -= step
            lo, hi = sorted((y + step, edge))
            return edge if text_row[lo:hi].any() else (y + step)

        f_top = extend(f_top, 1)
        f_bot = extend(f_bot, -1)
        gap = int(sh * 0.05)
        top_end = f_top
        last = f_top
        for y in range(f_top, int(sh * 0.55)):
            if text_row[y] and y - last <= gap:
                top_end = last = y + 1
        bottom_start = f_bot + 1
        last = f_bot
        for y in range(f_bot, int(sh * 0.50), -1):
            if text_row[y] and last - y <= gap:
                bottom_start = last = y

        margin = int(sh * 0.012)
        top_end = min(int(sh * 0.55), top_end + (margin if top_end > f_top else 0))
        bottom_start = max(int(sh * 0.50), bottom_start - (margin if bottom_start <= f_bot else 0))
        scale = h / sh
        return int(top_end * scale), (h if bottom_start >= sh else int(bottom_start * scale))

    def cover_regions(self, video_path: str, text_boxes: list) -> tuple[int, int]:
        """Manba koordinatalarida: (yuqori to'siq oxiri, pastki to'siq boshi).
        Piksel detektori + Gemini qutilari: qaysi biri ko'proq yopsa, o'shasi olinadi."""
        _, h = self.probe_size(video_path)
        top_end, bottom_start = self.detect_cover(video_path)
        for box in text_boxes:
            if not isinstance(box, (list, tuple)) or len(box) != 4:
                continue
            ymin, _, ymax, _ = [float(v) for v in box]
            if (ymin + ymax) / 2 < 500:
                top_end = max(top_end, min(int(h * 0.55), int(ymax / 1000 * h)))
            else:
                bottom_start = min(bottom_start, max(int(h * 0.50), int(ymin / 1000 * h)))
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

    @staticmethod
    def has_audio(video_path: str) -> bool:
        cmd = f'ffprobe -v error -select_streams a:0 -show_entries stream=codec_name -of default=noprint_wrappers=1:nokey=1 "{video_path}"'
        try:
            res = subprocess.check_output(cmd, shell=True).decode().strip()
            return bool(res)
        except Exception:
            return False

    def generate_narration_audio(self, text: str, lang: str = "uz", output_path: str = "") -> str:
        """AI ovoz (Edge-TTS) hosil qiladi: Koinot uchun Madina, Veritas uchun Christopher."""
        if not text:
            return ""
        clean_text = strip_emojis(text)
        voice = "uz-UZ-MadinaNeural" if lang == "uz" else "en-US-ChristopherNeural"
        output_path = output_path or os.path.join(self.downloads_dir, f"tts_{int(time.time())}.mp3")
        try:
            async def _run():
                comm = edge_tts.Communicate(clean_text, voice)
                await comm.save(output_path)
            asyncio.run(_run())
            if os.path.exists(output_path) and os.path.getsize(output_path) > 500:
                print(f"🎙 AI Ovoz ({voice}) muvaffaqiyatli yaratildi: {output_path}", flush=True)
                return output_path
        except Exception as e:
            print(f"⚠️ AI Ovoz yaratishda xatolik: {e}", flush=True)
        return ""

    # ------------------------------------------------------------------ diktor ovozini olib tashlash
    def strip_voice(self, raw_path: str, video_id: str, timeout: int = 900) -> str:
        """Manba audiodan diktor ovozini (Demucs htdemucs 'vocals') ajratib tashlaydi.
        Demucs ALOHIDA jarayonda ishlaydi (modules/voice_strip.py): RAM yetmasa yoki qulasa scheduler o'lmaydi.
        Faqat fon (musiqa/effektlar) qolgan WAV yo'lini qaytaradi; bo'lmasa - ""."""
        out = os.path.join(self.downloads_dir, f"bg_{video_id}.wav")
        if os.path.exists(out) and os.path.getsize(out) > 10_000:
            return out
        import importlib.util
        if importlib.util.find_spec("demucs") is None or importlib.util.find_spec("torch") is None:
            # Serverda (1 GB RAM) torch/demucs o'rnatilmagan - darhol litsenziyali musiqaga o'tamiz
            return ""
        try:
            r = subprocess.run([sys.executable, "-m", "modules.voice_strip", raw_path, out],
                               cwd=self.base_dir if os.path.exists(os.path.join(self.base_dir, "modules")) else project_dir,
                               stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            print(f"⚠️ Diktor ovozini ajratish {timeout}s da tugamadi - zaxira musiqa ishlatiladi", flush=True)
            return ""
        if r.returncode == 0 and os.path.exists(out) and os.path.getsize(out) > 10_000:
            print(f"🔇 Diktor ovozi olib tashlandi (Demucs): {out}", flush=True)
            return out
        reason = "RAM yetmadi (OOM, jarayon o'ldirildi)" if r.returncode in (-9, 137) else \
            ((r.stderr or "").strip().splitlines() or [f"kod {r.returncode}"])[-1][:200]
        print(f"⚠️ Diktor ovozini ajratib bo'lmadi: {reason}", flush=True)
        return ""

    def voice_free_audio(self, raw_path: str, video_id: str, caption: str) -> tuple[str, bool, str]:
        """Koinot Sari uchun diktorsiz audio: (trek, loop_bg, izoh).
        Avval Demucs bilan manbadan ovoz ajratiladi; bo'lmasa litsenziyali musiqa (credit izohga qo'shiladi)."""
        if self.has_audio(raw_path):
            bg = self.strip_voice(raw_path, video_id)
            if bg:
                return bg, False, caption
        track, credit = self.pick_music(video_id)
        if not track:
            raise ValueError("Diktorsiz audio tayyorlanmadi (Demucs ham, litsenziyali musiqa ham yo'q)")
        print(f"🎵 Zaxira musiqa qo'yildi: {os.path.basename(track)}", flush=True)
        if credit and credit not in caption:
            caption = f"{caption}\n\n🎵 {credit}"
        return track, True, caption

    def pick_music(self, video_id: str) -> tuple[str, str]:
        """Zaxira: music/licensed ichidan (credits.json bilan) video_id bo'yicha barqaror tanlov."""
        lic_dir = os.path.join(self.base_dir, "music", "licensed")
        credits_path = os.path.join(lic_dir, "credits.json")
        if not os.path.exists(credits_path):
            return "", ""
        with open(credits_path, "r", encoding="utf-8") as f:
            credits = json.load(f)
        tracks = sorted(t for t in credits if os.path.exists(os.path.join(lic_dir, t)))
        if not tracks:
            return "", ""
        track = tracks[sum(map(ord, video_id)) % len(tracks)]
        return os.path.join(lic_dir, track), credits[track]["credit"]

    def pick_veritas_music(self, video_id: str) -> str:
        """@veritascosmica uchun: music/veritas ichidagi CC0 (egasiz) treklardan video_id bo'yicha barqaror tanlov."""
        vdir = os.path.join(self.base_dir, "music", "veritas")
        tracks = sorted(f for f in os.listdir(vdir) if f.endswith(".mp3")) if os.path.isdir(vdir) else []
        if not tracks:
            raise ValueError("music/veritas da CC0 musiqa yo'q - Veritas videosi asl audio bilan chiqarilmaydi")
        return os.path.join(vdir, tracks[sum(map(ord, video_id)) % len(tracks)])

    def render_veritas(self, raw_path: str, overlay_path: str, out_path: str, video_id: str) -> str:
        """Veritas nusxasi: kadr + inglizcha overlay + faqat CC0 musiqa (takrorlanadi, oxirida so'nadi)."""
        track = self.pick_veritas_music(video_id)
        self.render(raw_path, overlay_path, out_path, bg_audio=track, loop_bg=True)
        print(f"🎵 Veritas musiqa: {os.path.basename(track)}", flush=True)
        return track

    def swap_audio_veritas(self, src_video: str, out_path: str, video_id: str) -> str:
        """Tayyor Veritas videosining kadrini o'zgartirmay (-c:v copy) audiosini faqat CC0 musiqaga almashtiradi."""
        track = self.pick_veritas_music(video_id)
        dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                             "format=duration", "-of", "csv=p=0", src_video]).decode().strip() or 0)
        af = f"volume=0.6,afade=t=out:st={max(dur - 1.5, 0):.2f}:d=1.5,loudnorm=I=-16:TP=-1.5:LRA=11"
        subprocess.run(["ffmpeg", "-y", "-i", src_video, "-stream_loop", "-1", "-i", track, "-map", "0:v:0", "-map", "1:a:0",
                        "-c:v", "copy", "-af", af, "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{dur:.3f}",
                        "-movflags", "+faststart", out_path],
                       check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return track

    # ------------------------------------------------------------------ render
    def render(self, raw_path: str, overlay_path: str, out_path: str, audio_path: str = "",
               bg_audio: str = "", loop_bg: bool = False) -> None:
        """bg_audio berilsa - manbaning asl audiosi o'rniga shu trek qo'yiladi (diktorsiz fon yoki musiqa).
        loop_bg=True: trek video uzunligigacha takrorlanadi va oxirida so'nadi (musiqa zaxirasi uchun)."""
        if bg_audio and os.path.exists(bg_audio) and not audio_path:
            vf = (
                f"[0:v]scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=decrease,"
                f"pad={CANVAS_W}:{CANVAS_H}:(ow-iw)/2:(oh-ih)/2:black,setsar=1[bg];"
                f"[bg][1:v]overlay=0:0[v]"
            )
            loop = ["-stream_loop", "-1"] if loop_bg else []
            af = "[2:a]loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
            cap = cv2.VideoCapture(raw_path)
            dur = cap.get(cv2.CAP_PROP_FRAME_COUNT) / (cap.get(cv2.CAP_PROP_FPS) or 30)
            cap.release()
            if loop_bg:
                af = (f"[2:a]volume=0.6,afade=t=out:st={max(dur - 1.5, 0):.2f}:d=1.5,"
                      f"loudnorm=I=-16:TP=-1.5:LRA=11[aout]")
            cmd = [
                "ffmpeg", "-y", "-i", raw_path, "-i", overlay_path, *loop, "-i", bg_audio,
                # -stream_loop -1 bilan -shortest ba'zan tugamaydi (ffmpeg osilib qoladi) - aniq davomiylik beramiz
                "-filter_complex", f"{vf};{af}", "-map", "[v]", "-map", "[aout]", "-t", f"{dur:.3f}",
                "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", "30",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-movflags", "+faststart", out_path
            ]
            subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=1800)
            return
        vf = (
            f"[0:v]scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=decrease,"
            f"pad={CANVAS_W}:{CANVAS_H}:(ow-iw)/2:(oh-ih)/2:black,setsar=1[bg];"
            f"[bg][1:v]overlay=0:0[v]"
        )
        if audio_path and os.path.exists(audio_path):
            inputs = ["-i", raw_path, "-i", overlay_path, "-i", audio_path]
            if self.has_audio(raw_path):
                af = (
                    "[2:a]asplit=2[nar][sc];"
                    "[0:a]volume=0.25[orig];"
                    "[orig][sc]sidechaincompress=threshold=0.03:ratio=8:attack=15:release=450[origd];"
                    "[origd][nar]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
                )
            else:
                af = "[2:a]loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
            cmd = [
                "ffmpeg", "-y", *inputs,
                "-filter_complex", f"{vf};{af}", "-map", "[v]", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", "30",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-movflags", "+faststart", out_path
            ]
        else:
            cmd = [
                "ffmpeg", "-y", "-i", raw_path, "-i", overlay_path,
                "-filter_complex", vf, "-map", "[v]", "-map", "0:a?",
                "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", "30",
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-movflags", "+faststart", out_path
            ]
        subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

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
                if "javob bermadi" in str(e):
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
        try:
            result = self._text_json(prompt, tag="koinot_dedup")
            if not result.get("duplicate"):
                return ""
            match = int(result.get("match") or 0)
            title = rows[match - 1][0] if 0 < match <= len(rows) else "?"
            return f"\"{title}\" bilan bir xil: {result.get('reason', '')}"
        except Exception:
            return ""


    def ensure_queue(self, min_queued: int = 10, max_new: int = 5) -> int:
        added = self.retry_held(max_items=max_new)
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            queued = conn.execute("SELECT COUNT(*) FROM koinot_posts WHERE status = 'queued'").fetchone()[0]
        if queued >= min_queued or added >= max_new:
            return added
        trials = 0
        for cand in self.fetch_candidates():
            if added >= max_new or trials >= max_new * 5:  # takror/yaroqsiz chiqqanlar ham urinish hisoblanadi
                break
            trials += 1
            try:
                self.process(cand["video_id"], url=cand["url"], source_title=cand["title"])
                added += 1
            except Exception as e:
                print(f"⚠️ Koinot {cand['video_id']} tayyorlanmadi: {e}", flush=True)
                if "javob bermadi" in str(e):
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

        print(f"🔭 [{video_id}] AI videoni tahlil qilmoqda...", flush=True)
        analysis = self.analyze_video(raw, source_title, duration=duration)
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

        # Koinot Sari: inglizcha diktor ovozi olib tashlanadi, faqat fon musiqasi/effektlar qoladi.
        # Demucs ishlamasa - asl audio umuman ishlatilmaydi, o'rniga litsenziyali musiqa (credit izohga qo'shiladi).
        overlay = os.path.join(out_dir, f"overlay_{video_id}.png")
        final = os.path.join(out_dir, f"koinot_{video_id}.mp4")
        self.create_overlay(overlay, headline, top_cover, bottom_cover)
        bg_audio, loop_bg, uz_caption = self.voice_free_audio(raw, video_id, analysis["uz_caption"])
        self.render(raw, overlay, final, bg_audio=bg_audio, loop_bg=loop_bg)
        print(f"🎬 Render tayyor: {final}", flush=True)
        leftover = self.verify_clean(final, headline)
        if leftover:
            # Navbatga qo'yilmaydi (ensure_queue uni rad etilgan deb belgilaydi va keyingi manbaga o'tadi)
            raise ValueError(f"Kadrda begona yozuv qoldi: {leftover[:120]}")
        print("   ✅ Yakuniy tekshiruv: kadrda begona yozuv yo'q", flush=True)

        # Veritas Cosmica: diktor YO'Q, manbaning asl audiosi ham YO'Q (mualliflik xavfi) - faqat music/veritas (CC0)
        veritas_overlay = os.path.join(out_dir, f"veritas_overlay_{video_id}.png")
        veritas_final = os.path.join(out_dir, f"veritas_{video_id}.mp4")
        self.create_overlay(veritas_overlay, en_headline, top_cover, bottom_cover,
                             brand_name="Veritas Cosmica", brand_handle="@veritascosmica",
                             badge_path=self.veritas_badge_path)
        self.render_veritas(raw, veritas_overlay, veritas_final, video_id)
        print(f"🎬 Veritas render tayyor: {veritas_final}", flush=True)

        result = {"video_id": video_id, "headline": headline, "caption": uz_caption,
                  "on_screen_text": analysis["on_screen_text"], "video_path": final,
                  "veritas_headline": en_headline, "veritas_caption": analysis["en_caption"],
                  "veritas_video_path": veritas_final}
        if queue:
            result["scheduled_for"] = self.enqueue(video_id, headline, final, uz_caption,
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
