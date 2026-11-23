"""Zanjir-loyiha Telegram admin boti.

Faqat config.json'dagi telegram_chat_id egasiga javob beradi. Imkoniyatlar:
  /status                    - har bir kanal holati, navbat, keyingi vaqt
  /last <kanal> [N]          - so'nggi N ta post (havolalari bilan)
  /costs                     - bugungi taxminiy Gemini chaqiruvlari soni
  /errors [N]                - jurnaldagi so'nggi N ta ogohlantirish
  /pause <kanal>              - avtomatik yuklashni to'xtatish
  /resume <kanal>             - avtomatik yuklashni davom ettirish
  /post_now <kanal>          - navbatdagi videoni darhol yuklash (slotni kutmasdan)
  /schedule <kanal> HH:MM...  - jadval vaqtlarini o'zgartirish (servis qayta ishga tushadi)

  kanal: koinot_ig, koinot_yt, veritas, football (schedule uchun: koinot, veritas, football)

Video havolasi yuborilsa - qaysi kanal(lar) uchun qayta ishlansin, tugmalar orqali so'raydi.

Ishga tushirish: python telegram_admin_bot.py
"""
import os
import sys
import json
import re
import time
import sqlite3
import subprocess
import threading
from datetime import datetime, timedelta

if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

project_dir = os.path.dirname(os.path.abspath(__file__))
if project_dir:
    os.chdir(project_dir)
if project_dir not in sys.path:
    sys.path.insert(0, project_dir)

import requests
from modules.bot_controls import read_controls, write_controls

CLAUDE_SYSTEM_PROMPT = (
    "Siz Zanjir-loyiha (ko'p kanalli video avtomatizatsiya tizimi) egasiga Telegram orqali "
    "yordam beruvchi yordamchisiz. Loyiha quyidagilarni avtomatik boshqaradi: "
    "@retrofootball_official (futbol qisqa videolari - YouTube/Telegram/Instagram/Facebook), "
    "@koinot_sari (fazo/astronomiya, o'zbekcha, Instagram+YouTube), "
    "@veritascosmica (xuddi shu fazo videolari ingliz tilida, faqat YouTube). "
    "Kontent Gemini API orqali avtomatik tarjima/render qilinadi, YouTube/Instagram'ga "
    "avtomatik yuklanadi, hammasi VPS serverda 24/7 ishlaydi. "
    "Siz FAQAT savolga javob berasiz va maslahat berasiz - hech qanday amalni o'zingiz bajara "
    "olmaysiz (fayl o'zgartira olmaysiz, deploy qila olmaysiz, buyruq ishga tushira olmaysiz). "
    "Amaliy ishlar uchun foydalanuvchiga botning / buyruqlaridan foydalanishni yoki Claude Code "
    "sessiyasiga murojaat qilishni maslahat bering. Javoblaringiz qisqa va aniq bo'lsin - bu "
    "Telegram chat, uzun insho emas. O'zbek tilida (lotin yozuvida) javob bering."
)
CLAUDE_HISTORY_LIMIT = 12  # oxirgi shuncha xabar (savol+javob juftlari) xotirada saqlanadi

CONFIG_PATH = "config.json"
KOINOT_DB = "data/koinot_queue.db"
FOOTBALL_DB = "data/shorts_database.db"
LOG_PATH = "logs/scheduler.log"

CHANNEL_ENABLE_KEY = {
    "koinot_ig": "koinot_instagram_enabled",
    "koinot_manual": "koinot_instagram_manual",
    "koinot_yt": "koinot_youtube_enabled",
    "carousel": "koinot_carousel_enabled",
    "veritas": "veritas_youtube_enabled",
    "football": "retrofootball_enabled",
    "football_yt": "retrofootball_youtube_enabled",
    "football_tg": "retrofootball_telegram_enabled",
    "football_ig": "retrofootball_instagram_enabled",
    "retro_photo": "retro_photo_enabled",
    "mirror": "telegram_mirror_enabled",
    "repost": "ig_repost_youtube_enabled",
    "ufc": "ufc_enabled",
}
SCHEDULE_CONFIG_KEY = {
    "koinot": "koinot_schedule",
    "veritas": "veritas_schedule",
    "football": "daily_video_schedule",
}

HELP_TEXT = (
    "<b>Zanjir-loyiha boshqaruv boti</b>\n\n"
    "/status - barcha kanallar holati\n"
    "/last &lt;kanal&gt; [N] - so'nggi postlar\n"
    "/costs - bugungi Gemini chaqiruvlari\n"
    "/errors [N] - so'nggi xatolar\n"
    "/pause &lt;kanal&gt; - avtomatik yuklashni to'xtatish\n"
    "/resume &lt;kanal&gt; - davom ettirish\n"
    "/post_now &lt;kanal&gt; - navbatdagini darhol yuklash\n"
    "/schedule &lt;kanal&gt; HH:MM HH:MM - jadval vaqtlarini o'zgartirish\n\n"
    "kanal: koinot_ig, koinot_yt, veritas, football, football_yt\n"
    "(schedule uchun: koinot, veritas, football)\n\n"
    "Video havolasi yuborsangiz - qaysi kanalga tayyorlansin, tanlab beraman.\n"
    "Oddiy savol yozsangiz - Claude javob beradi (faqat maslahat, amal bajarmaydi)."
)


def load_config() -> dict:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


class AdminBot:
    def __init__(self):
        self.config = load_config()
        self.token = self.config["telegram_bot_token"]
        self.admin_chat_id = str(self.config.get("telegram_chat_id", ""))
        self.api = f"https://api.telegram.org/bot{self.token}"
        self.last_update_id = None
        self.claude_history = []  # [{"role": "user"/"assistant", "content": "..."}]
        if not self.admin_chat_id:
            print("❌ config.json'da telegram_chat_id yo'q - bot hech kimga javob bermaydi!", flush=True)

    # ------------------------------------------------------------------ Telegram helpers
    def send(self, chat_id, text, reply_markup=None):
        data = {"chat_id": chat_id, "text": text[:4000], "parse_mode": "HTML"}
        if reply_markup:
            data["reply_markup"] = json.dumps(reply_markup)
        try:
            requests.post(f"{self.api}/sendMessage", data=data, timeout=20)
        except Exception as e:
            print(f"⚠️ Xabar yuborilmadi: {e}", flush=True)

    def answer_callback(self, callback_id, text=""):
        try:
            requests.post(f"{self.api}/answerCallbackQuery",
                           data={"callback_query_id": callback_id, "text": text}, timeout=10)
        except Exception:
            pass

    # ------------------------------------------------------------------ status
    def status_text(self) -> str:
        controls = read_controls()
        lines = ["<b>📊 Zanjir-loyiha holati</b>"]

        def flag(key):
            return "▶️ ishlayapti" if controls.get(key, True) else "⏸ pauzada"

        if os.path.exists(KOINOT_DB):
            with sqlite3.connect(KOINOT_DB) as conn:
                conn.row_factory = sqlite3.Row
                c = conn.cursor()
                ig_queued = c.execute("SELECT COUNT(*) FROM koinot_posts WHERE status='queued'").fetchone()[0]
                ig_next = c.execute("SELECT MIN(scheduled_for) FROM koinot_posts WHERE status='queued'").fetchone()[0]
                yt_pending = c.execute("""SELECT COUNT(*) FROM koinot_posts
                    WHERE (youtube_status='pending' OR youtube_status IS NULL) AND video_path != ''""").fetchone()[0]
                yt_next = c.execute("""SELECT MIN(youtube_scheduled_for) FROM koinot_posts
                    WHERE (youtube_status='pending' OR youtube_status IS NULL)""").fetchone()[0]
                v_pending = c.execute("""SELECT COUNT(*) FROM koinot_posts
                    WHERE veritas_status='pending' AND veritas_video_path IS NOT NULL AND veritas_video_path != ''""").fetchone()[0]
                v_next = c.execute("""SELECT MIN(veritas_scheduled_for) FROM koinot_posts
                    WHERE veritas_status='pending' AND veritas_video_path IS NOT NULL AND veritas_video_path != ''""").fetchone()[0]
            lines.append(f"\n🌌 <b>koinot_ig</b> ({flag('koinot_instagram_enabled')})\nNavbatda: {ig_queued} | Keyingi: {ig_next or '-'}")
            lines.append(f"\n📺 <b>koinot_yt</b> ({flag('koinot_youtube_enabled')})\nNavbatda: {yt_pending} | Keyingi: {yt_next or '-'}")
            lines.append(f"\n🪐 <b>veritas</b> ({flag('veritas_youtube_enabled')})\nNavbatda: {v_pending} | Keyingi: {v_next or '-'}")
        else:
            lines.append("\n⚠️ koinot_queue.db topilmadi")

        carousel_db = "data/space_carousel.db"
        if os.path.exists(carousel_db):
            with sqlite3.connect(carousel_db) as conn:
                left = conn.execute("SELECT COUNT(*) FROM carousel_posts WHERE status IN ('pending', 'ready')").fetchone()[0]
            lines.append(f"\n🖼 <b>carousel</b> ({flag('koinot_carousel_enabled')})\nNavbatda: {left} | Har kuni 12:00")

        if os.path.exists(FOOTBALL_DB):
            with sqlite3.connect(FOOTBALL_DB) as conn:
                c = conn.cursor()
                try:
                    fb_queued = c.execute("""SELECT COUNT(*) FROM clean_football_posts
                        WHERE yt_posted_at IS NULL OR tg_posted_at IS NULL OR ig_posted_at IS NULL""").fetchone()[0]
                    lines.append(f"\n⚽ <b>football</b> ({flag('retrofootball_enabled')})\nTugallanmagan: {fb_queued}")
                    lines.append(f"\n📺 <b>football_yt</b> ({flag('retrofootball_youtube_enabled')})")
                except Exception:
                    pass
        return "\n".join(lines)

    def last_posts_text(self, channel: str, n: int = 5) -> str:
        n = max(1, min(n, 20))
        if channel == "koinot_ig":
            q = "SELECT video_title, uploaded_at FROM koinot_posts WHERE status='posted' ORDER BY uploaded_at DESC LIMIT ?"
        elif channel == "koinot_yt":
            q = "SELECT video_title, youtube_uploaded_at, youtube_video_id FROM koinot_posts WHERE youtube_status='posted' ORDER BY youtube_uploaded_at DESC LIMIT ?"
        elif channel == "veritas":
            q = "SELECT veritas_video_title, veritas_uploaded_at, veritas_video_id FROM koinot_posts WHERE veritas_status='posted' ORDER BY veritas_uploaded_at DESC LIMIT ?"
        else:
            return "Bu kanal uchun /last qo'llab-quvvatlanmaydi (koinot_ig, koinot_yt, veritas)."
        if not os.path.exists(KOINOT_DB):
            return "Baza topilmadi."
        with sqlite3.connect(KOINOT_DB) as conn:
            rows = conn.execute(q, (n,)).fetchall()
        if not rows:
            return "Hali post yo'q."
        out = [f"<b>So'nggi {len(rows)} ta ({channel}):</b>"]
        for r in rows:
            title, ts = r[0], r[1]
            link = f"\nhttps://youtube.com/shorts/{r[2]}" if len(r) > 2 and r[2] else ""
            out.append(f"\n📌 {title}\n🕒 {ts}{link}")
        return "\n".join(out)

    def costs_text(self) -> str:
        usage_path = "data/gemini_usage.jsonl"
        if not os.path.exists(usage_path):
            return "Token jurnali hali yo'q (data/gemini_usage.jsonl birinchi Gemini chaqiruvidan keyin paydo bo'ladi)."
        today = datetime.now().strftime("%Y-%m-%d")
        week_ago = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
        totals = {"today": [0, 0, 0, 0], "week": [0, 0, 0, 0]}  # chaqiruv, prompt, output, thoughts
        by_tag = {}
        with open(usage_path, encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                day = r.get("ts", "")[:10]
                for key, ok in (("today", day == today), ("week", day >= week_ago)):
                    if ok:
                        t = totals[key]
                        t[0] += 1; t[1] += r.get("prompt", 0); t[2] += r.get("output", 0); t[3] += r.get("thoughts", 0)
                if day >= week_ago:
                    by_tag[r.get("tag", "?")] = by_tag.get(r.get("tag", "?"), 0) + r.get("prompt", 0) + r.get("output", 0) + r.get("thoughts", 0)

        def fmt(t):
            return f"{t[0]} ta chaqiruv | kirish {t[1]:,} | chiqish {t[2]:,} | o'ylash {t[3]:,} token"

        tags = "\n".join(f"  {k}: {v:,}" for k, v in sorted(by_tag.items(), key=lambda x: -x[1]))
        return (
            f"<b>💰 Gemini tokenlari</b>\n\n"
            f"Bugun: {fmt(totals['today'])}\n"
            f"7 kun: {fmt(totals['week'])}\n\n"
            f"7 kun, vazifa bo'yicha:\n{tags}\n\n"
            f"Aniq $ summasi: https://aistudio.google.com/usage"
        )

    def errors_text(self, n: int = 8) -> str:
        if not os.path.exists(LOG_PATH):
            return "Jurnal fayli topilmadi."
        n = max(1, min(n, 20))
        try:
            out = subprocess.run(["grep", "⚠️", LOG_PATH], capture_output=True, text=True).stdout
            lines = [l for l in out.splitlines() if l.strip()][-n:]
        except Exception as e:
            return f"O'qib bo'lmadi: {e}"
        if not lines:
            return "Xatolik yo'q 🎉"
        return "<b>So'nggi xatolar:</b>\n\n" + "\n".join(l[:200] for l in lines)

    # ------------------------------------------------------------------ pause/resume
    def set_enabled(self, args, value: bool, chat_id):
        if not args or args[0] not in CHANNEL_ENABLE_KEY:
            self.send(chat_id, "Kanal ko'rsating: koinot_ig, koinot_yt, veritas, football")
            return
        key = CHANNEL_ENABLE_KEY[args[0]]
        write_controls({key: value})
        self.send(chat_id, f"{'▶️ Davom ettirildi' if value else '⏸ Pauza qilindi'}: {args[0]}")

    def set_schedule(self, args, chat_id):
        if len(args) < 2 or args[0] not in SCHEDULE_CONFIG_KEY:
            self.send(chat_id, "Masalan: /schedule veritas 07:00 19:00\n(kanal: koinot, veritas, football)")
            return
        times = args[1:]
        for t in times:
            if not re.match(r"^\d{2}:\d{2}$", t):
                self.send(chat_id, f"Noto'g'ri vaqt: {t} (HH:MM kerak)")
                return
        config = load_config()
        config[SCHEDULE_CONFIG_KEY[args[0]]] = times
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
        self.send(chat_id, f"✅ {args[0]} jadvali: {', '.join(times)}\n🔄 Servis qayta ishga tushirilmoqda...")
        try:
            subprocess.run(["sudo", "systemctl", "restart", "zanjir-scheduler"], timeout=30)
            self.send(chat_id, "✅ Servis qayta ishga tushdi, yangi jadval kuchda.")
        except Exception as e:
            self.send(chat_id, f"⚠️ Servisni qayta ishga tushira olmadim, qo'lda qiling: {e}")

    # ------------------------------------------------------------------ post_now
    def post_now(self, args, chat_id):
        channel = args[0] if args else ""
        if channel not in ("koinot_ig", "koinot_yt", "veritas"):
            self.send(chat_id, "Hozircha /post_now faqat koinot_ig, koinot_yt, veritas uchun ishlaydi.")
            return
        self.send(chat_id, f"⏳ {channel} uchun navbatdagi video yuklanmoqda...")
        threading.Thread(target=self._post_now_worker, args=(channel, chat_id), daemon=True).start()

    def _post_now_worker(self, channel, chat_id):
        try:
            if channel == "koinot_ig":
                result = self._post_now_koinot_ig()
            elif channel == "koinot_yt":
                result = self._post_now_koinot_yt()
            else:
                result = self._post_now_veritas()
            self.send(chat_id, result)
        except Exception as e:
            self.send(chat_id, f"⚠️ Xatolik: {e}")

    def _post_now_koinot_ig(self) -> str:
        from modules.instagram_direct_uploader import InstagramDirectUploader
        manual = read_controls().get("koinot_instagram_manual", False)
        with sqlite3.connect(KOINOT_DB, timeout=30.0) as conn:
            conn.row_factory = sqlite3.Row
            c = conn.cursor()
            row = c.execute("SELECT * FROM koinot_posts WHERE status='queued' ORDER BY scheduled_for ASC, id ASC LIMIT 1").fetchone()
            if not row:
                return "Navbatda video yo'q."
            post = dict(row)
            if not os.path.exists(post["video_path"]):
                return f"Video fayli topilmadi: {post['video_path']}"
            if manual:
                token = self.config.get("telegram_bot_token")
                chat_id = self.config.get("telegram_chat_id")
                with open(post["video_path"], "rb") as f:
                    r = requests.post(f"https://api.telegram.org/bot{token}/sendVideo",
                                      data={"chat_id": chat_id, "caption": f"📲 @koinotsari uchun qo‘lda joylash:\n📌 {post['video_title']}", "supports_streaming": "true"},
                                      files={"video": (os.path.basename(post["video_path"]), f, "video/mp4")}, timeout=300).json()
                if not r.get("ok"):
                    return f"Video adminga yuborilmadi: {r.get('description')}"
                requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                              data={"chat_id": chat_id, "text": post["caption"]}, timeout=30)
                c.execute("UPDATE koinot_posts SET status='posted', uploaded_at=CURRENT_TIMESTAMP WHERE id=?", (post["id"],))
                conn.commit()
                return f"✅ @koinot_sari videosi adminga yuborildi: {post['video_title']}"
            uploader = InstagramDirectUploader(account_key="koinot_instagram")
            res = uploader.upload_reel(post["video_path"], post["caption"])
            if not res:
                return "Yuklash muvaffaqiyatsiz."
            c.execute("UPDATE koinot_posts SET status='posted', uploaded_at=CURRENT_TIMESTAMP WHERE id=?", (post["id"],))
            conn.commit()
            return f"✅ @koinot_sari Instagram'ga yuklandi: {post['video_title']}"

    def _post_now_koinot_yt(self) -> str:
        from modules.youtube_uploader import YouTubeUploader
        with sqlite3.connect(KOINOT_DB, timeout=30.0) as conn:
            conn.row_factory = sqlite3.Row
            c = conn.cursor()
            row = c.execute("""SELECT * FROM koinot_posts
                WHERE (youtube_status='pending' OR youtube_status IS NULL) AND video_path != '' ORDER BY id ASC LIMIT 1""").fetchone()
            if not row:
                return "Navbatda YouTube uchun video yo'q."
            post = dict(row)
            if not os.path.exists(post["video_path"]):
                return f"Video fayli topilmadi: {post['video_path']}"
            uploader = YouTubeUploader(token_file="koinot_youtube_token.pickle", channel_type="koinot")
            yt_id = uploader.upload_short(post["video_path"], post["video_title"], post["caption"], channel_type="koinot")
            if not yt_id:
                return "Yuklash muvaffaqiyatsiz."
            c.execute("UPDATE koinot_posts SET youtube_status='posted', youtube_uploaded_at=CURRENT_TIMESTAMP, youtube_video_id=? WHERE id=?",
                      (yt_id, post["id"]))
            conn.commit()
            return f"✅ @koinot_sari YouTube: https://youtube.com/shorts/{yt_id}"

    def _post_now_veritas(self) -> str:
        from modules.youtube_uploader import YouTubeUploader
        with sqlite3.connect(KOINOT_DB, timeout=30.0) as conn:
            conn.row_factory = sqlite3.Row
            c = conn.cursor()
            row = c.execute("""SELECT * FROM koinot_posts
                WHERE veritas_status='pending' AND veritas_video_path IS NOT NULL AND veritas_video_path != '' ORDER BY id ASC LIMIT 1""").fetchone()
            if not row:
                return "Navbatda Veritas uchun video yo'q."
            post = dict(row)
            if not os.path.exists(post["veritas_video_path"]):
                return f"Video fayli topilmadi: {post['veritas_video_path']}"
            uploader = YouTubeUploader(token_file="veritas_youtube_token.pickle", channel_type="veritas")
            yt_id = uploader.upload_short(post["veritas_video_path"], post["veritas_video_title"], post["veritas_caption"], channel_type="veritas")
            if not yt_id:
                return "Yuklash muvaffaqiyatsiz."
            c.execute("UPDATE koinot_posts SET veritas_status='posted', veritas_uploaded_at=CURRENT_TIMESTAMP, veritas_video_id=? WHERE id=?",
                      (yt_id, post["id"]))
            conn.commit()
            return f"✅ @veritascosmica YouTube: https://youtube.com/shorts/{yt_id}"

    # ------------------------------------------------------------------ Claude Q&A
    def handle_ai_question(self, chat_id, text):
        api_key = self.config.get("anthropic_api_key", "")
        if not api_key:
            self.send(chat_id, "⚠️ Claude bilan suhbat hali sozlanmagan (config.json'da anthropic_api_key yo'q).")
            return
        threading.Thread(target=self._ai_worker, args=(chat_id, text, api_key), daemon=True).start()

    def _ai_worker(self, chat_id, text, api_key):
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=api_key)
            self.claude_history.append({"role": "user", "content": text})
            self.claude_history = self.claude_history[-CLAUDE_HISTORY_LIMIT:]
            response = client.messages.create(
                model="claude-opus-5",
                max_tokens=1024,
                system=CLAUDE_SYSTEM_PROMPT,
                output_config={"effort": "low"},
                messages=self.claude_history,
            )
            answer = next((b.text for b in response.content if b.type == "text"), "").strip()
            if not answer:
                answer = "(javob bo'sh qaytdi)"
            self.claude_history.append({"role": "assistant", "content": answer})
            self.send(chat_id, answer)
        except Exception as e:
            self.send(chat_id, f"⚠️ Claude xatoligi: {e}")

    # ------------------------------------------------------------------ link processing
    def handle_link(self, chat_id, url):
        keyboard = {"inline_keyboard": [[
            {"text": "🪐 Koinot + Veritas", "callback_data": f"proc_koinot|{url}"},
            {"text": "⚽ Retrofootball", "callback_data": f"proc_football|{url}"},
        ]]}
        self.send(chat_id, f"Qaysi kanal(lar) uchun tayyorlansin?\n{url}", reply_markup=keyboard)

    def handle_callback(self, cq):
        chat_id = str(cq.get("message", {}).get("chat", {}).get("id", ""))
        if chat_id != self.admin_chat_id:
            return
        data = cq.get("data", "")
        self.answer_callback(cq["id"], "Boshlandi...")
        if "|" not in data:
            return
        action, url = data.split("|", 1)
        self.send(chat_id, f"⏳ Qayta ishlanmoqda ({action})... bu bir necha daqiqa olishi mumkin.")
        threading.Thread(target=self._process_link_worker, args=(action, url, chat_id), daemon=True).start()

    def _process_link_worker(self, action, url, chat_id):
        try:
            if action == "proc_koinot":
                from modules.koinot_pipeline import KoinotPipeline
                m = re.search(r"(?:shorts/|v=|youtu\.be/)([\w-]{11})", url)
                video_id = m.group(1) if m else None
                if not video_id:
                    self.send(chat_id, "⚠️ Video ID aniqlanmadi (YouTube havola bo'lishi kerak).")
                    return
                result = KoinotPipeline().process(video_id, url=url, queue=True)
                self.send(chat_id,
                          f"✅ Navbatga qo'shildi!\n"
                          f"🇺🇿 {result['headline']}\n🇬🇧 {result['veritas_headline']}\n"
                          f"🗓 Instagram/YouTube (koinot): {result['scheduled_for']}")
            elif action == "proc_football":
                import asyncio
                from main import process_shorts_pipeline
                asyncio.run(process_shorts_pipeline(url))
                self.send(chat_id, "✅ Retrofootball uchun tayyorlandi va navbatga qo'shildi.")
        except Exception as e:
            self.send(chat_id, f"⚠️ Xatolik: {e}")

    # ------------------------------------------------------------------ command routing
    def handle_command(self, chat_id, text):
        parts = text.strip().split()
        cmd, args = parts[0].lower(), parts[1:]
        if cmd in ("/start", "/help"):
            self.send(chat_id, HELP_TEXT)
        elif cmd == "/status":
            self.send(chat_id, self.status_text())
        elif cmd == "/last":
            channel = args[0] if args else ""
            n = int(args[1]) if len(args) > 1 and args[1].isdigit() else 5
            self.send(chat_id, self.last_posts_text(channel, n))
        elif cmd == "/costs":
            self.send(chat_id, self.costs_text())
        elif cmd == "/errors":
            n = int(args[0]) if args and args[0].isdigit() else 8
            self.send(chat_id, self.errors_text(n))
        elif cmd == "/pause":
            self.set_enabled(args, False, chat_id)
        elif cmd == "/resume":
            self.set_enabled(args, True, chat_id)
        elif cmd == "/post_now":
            self.post_now(args, chat_id)
        elif cmd == "/schedule":
            self.set_schedule(args, chat_id)
        else:
            self.send(chat_id, "Noma'lum buyruq. /help ni yozing.")

    # ------------------------------------------------------------------ polling loop
    def run(self):
        print("🤖 Zanjir-loyiha admin bot ishga tushdi...", flush=True)
        while True:
            try:
                params = {"timeout": 30}
                if self.last_update_id:
                    params["offset"] = self.last_update_id + 1
                res = requests.get(f"{self.api}/getUpdates", params=params, timeout=40).json()
                if not res.get("ok"):
                    time.sleep(3)
                    continue
                for update in res.get("result", []):
                    self.last_update_id = update["update_id"]
                    self._handle_update(update)
            except Exception as e:
                print(f"⚠️ Bot xatoligi: {e}", flush=True)
                time.sleep(3)

    def _handle_update(self, update):
        if "callback_query" in update:
            self.handle_callback(update["callback_query"])
            return
        msg = update.get("message", {})
        text = (msg.get("text") or "").strip()
        chat_id = str(msg.get("chat", {}).get("id", ""))
        if not text:
            return
        if chat_id != self.admin_chat_id:
            self.send(chat_id, "⛔ Bu bot faqat egasiga xizmat qiladi.")
            return
        if text.startswith("/"):
            self.handle_command(chat_id, text)
        elif "http://" in text or "https://" in text:
            self.handle_link(chat_id, text)
        else:
            self.handle_ai_question(chat_id, text)


if __name__ == "__main__":
    AdminBot().run()
