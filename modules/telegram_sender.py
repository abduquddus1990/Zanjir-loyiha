import os
import sys
import requests

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

class TelegramSender:
    def __init__(self, bot_token: str, chat_id: str = ""):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.api_url = f"https://api.telegram.org/bot{self.bot_token}"

    def auto_detect_chat_id(self) -> str:
        try:
            res = requests.get(f"{self.api_url}/getUpdates", timeout=10).json()
            if res.get("ok") and res.get("result"):
                last_update = res["result"][-1]
                chat = last_update.get("message", {}).get("chat", {})
                chat_id = str(chat.get("id", ""))
                if chat_id:
                    self.chat_id = chat_id
                    return self.chat_id
        except Exception:
            pass
        return self.chat_id

    def fit_bot_limit(self, video_path: str, max_mb: int = 45) -> str:
        """Bot API 50MB dan katta faylni yubora olmaydi - uzun videolarni ko'rik uchun siqadi."""
        import json
        import subprocess

        try:
            size_mb = os.path.getsize(video_path) / (1024 * 1024)
            if size_mb <= max_mb:
                return video_path
            out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                           "-of", "json", video_path], text=True)
            duration = float(json.loads(out)["format"]["duration"])
            target_kbps = max(900, int((max_mb * 8 * 1024) / duration) - 160)
            small = video_path.replace(".mp4", "_tg.mp4")
            print(f"🗜 [Telegram] {size_mb:.0f}MB video {target_kbps}k bitrate bilan siqilmoqda...", flush=True)
            subprocess.run(["ffmpeg", "-y", "-i", video_path, "-c:v", "libx264", "-preset", "faster",
                            "-b:v", f"{target_kbps}k", "-maxrate", f"{int(target_kbps * 1.3)}k",
                            "-bufsize", f"{target_kbps * 2}k", "-c:a", "aac", "-b:a", "128k", small],
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            if os.path.exists(small) and os.path.getsize(small) < os.path.getsize(video_path):
                return small
        except Exception as e:
            print(f"⚠️ Siqish xatoligi: {e}", flush=True)
        return video_path

    def send_video(self, video_path: str, caption: str = "", thumb_path: str = "") -> bool:
        """Tayyor Shorts videosini oblozkasi bilan Telegramga yuboradi"""
        if not self.chat_id:
            self.auto_detect_chat_id()

        if not self.chat_id:
            print("⚠️ Telegram Chat ID topilmadi!")
            return False

        video_path = self.fit_bot_limit(video_path)

        print(f"🚀 [Telegram] Video va Oblozka yuborilmoqda (Chat ID: {self.chat_id})...")
        url = f"{self.api_url}/sendVideo"

        try:
            files = {'video': open(video_path, 'rb')}
            if thumb_path and os.path.exists(thumb_path):
                files['thumb'] = open(thumb_path, 'rb')

            data = {
                'chat_id': self.chat_id,
                'caption': caption[:1024],
                'parse_mode': 'HTML',
                'supports_streaming': True
            }
            response = requests.post(url, data=data, files=files, timeout=360)
            res_json = response.json()
            
            for f in files.values():
                f.close()

            if res_json.get("ok"):
                print("✅ Video Telegram bot orqali muvaffaqiyatli yuborildi!")
                return True
            else:
                print(f"⚠️ Telegram xatoligi: {res_json.get('description')}")
                return False
        except Exception as e:
            print(f"⚠️ Telegramga yuborishda xatolik: {e}")
            return False
