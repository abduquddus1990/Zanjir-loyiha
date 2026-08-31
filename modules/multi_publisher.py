import os
import sys
import json
import requests
from datetime import datetime

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

from modules.youtube_uploader import YouTubeUploader
from modules.instagram_direct_uploader import InstagramDirectUploader

class MultiPlatformPublisher:
    def __init__(self, config_path=None):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.config_path = config_path or os.path.join(base_dir, "config.json")
        self.config = self._load_config()
        self.bot_token = self.config.get("telegram_bot_token")
        self.telegram_channel = self.config.get("telegram_channel", "@retrofootball_official")
        self.youtube_channel = self.config.get("youtube_channel", "https://youtube.com/@retrofootball_official")
        self.instagram_account = self.config.get("instagram_account", "https://instagram.com/retrofootball_official")
        self.facebook_page = self.config.get("facebook_page", "https://facebook.com/retrofootball")
        
        self.youtube_uploader = YouTubeUploader()
        self.instagram_uploader = InstagramDirectUploader(config_path=self.config_path)

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def generate_english_caption(self, title: str) -> str:
        """Telegram uchun xeshtegsiz, so'z ichiga link yashirilgan toza shablon"""
        clean_title = title.replace("#shorts", "").strip()
        caption = (
            f"⚽ <b>{clean_title}</b>\n\n"
            f"🔥 Futbol tarixidagi eng mashhur va afsonaviy lahzalarni qayta his eting!\n\n"
            f"<b>Follow us:</b>\n"
            f'📺 <a href="{self.youtube_channel}">YouTube</a>\n'
            f'📸 <a href="{self.instagram_account}">Instagram</a>\n'
            f'📘 <a href="{self.facebook_page}">Facebook</a>\n'
            f'✈️ <a href="https://t.me/{self.telegram_channel.lstrip("@")}">Telegram</a>'
        )
        return caption

    def post_to_telegram_channel(self, video_path: str, title: str, thumb_path: str = "") -> tuple[bool, str]:
        """Telegram kanaliga (@retrofootball_official) videoni e'lon qilish"""
        print(f"✈️ [Telegram Channel] Video kanalga joylanmoqda: {self.telegram_channel}...")
        url = f"https://api.telegram.org/bot{self.bot_token}/sendVideo"
        caption = self.generate_english_caption(title)

        actual_video_path = video_path
        # Telegram 50MB limitidan oshmaslik uchun avto-siqish
        if os.path.exists(video_path) and os.path.getsize(video_path) > 40 * 1024 * 1024:
            compressed_path = video_path.replace(".mp4", "_tg.mp4")
            import subprocess
            subprocess.run([
                "ffmpeg", "-y", "-i", video_path,
                "-c:v", "libx264", "-b:v", "2200k", "-maxrate", "2500k", "-bufsize", "3000k",
                "-preset", "faster", "-c:a", "aac", "-b:a", "128k",
                compressed_path
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if os.path.exists(compressed_path) and os.path.getsize(compressed_path) > 0:
                actual_video_path = compressed_path

        try:
            files = {'video': open(actual_video_path, 'rb')}
            if thumb_path and os.path.exists(thumb_path):
                files['thumb'] = open(thumb_path, 'rb')

            data = {
                'chat_id': self.telegram_channel,
                'caption': caption[:1024],
                'parse_mode': 'HTML',
                'supports_streaming': True
            }
            res = requests.post(url, data=data, files=files, timeout=360).json()
            
            for f in files.values():
                f.close()

            if res.get("ok"):
                msg_id = res.get("result", {}).get("message_id")
                video_obj = res.get("result", {}).get("video", {})
                file_id = video_obj.get("file_id", "")
                print(f"✅ [Telegram Channel] Video muvaffaqiyatli kanalga e'lon qilindi! (Post ID: {msg_id})")
                return True, file_id
            else:
                print(f"⚠️ Telegram kanal xatoligi: {res.get('description')}")
                return False, ""
        except Exception as e:
            print(f"⚠️ Telegram kanalga yuklashda xatolik: {e}")
            return False, ""

    def publish_to_all_platforms(self, video_path: str, title: str, thumb_path: str = "") -> dict:
        """
        Videoni bir vaqtning o'zida:
        1. 📺 YouTube Shorts ga yuklaydi
        2. ✈️ Telegram kanalga e'lon qiladi
        3. 📸 Instagram Reels ga yuklaydi (va u orqali Facebook'ka ham e'lon qiladi)
        """
        results = {"youtube": None, "telegram": False, "instagram": None}
        clean_caption = (
            f"⚽ {title.replace('#shorts', '').strip()}\n\n"
            f"🔥 Relive the most iconic and legendary football moments!\n\n"
            f"Follow us for more:\n"
            f"📺 YouTube: {self.youtube_channel}\n"
            f"📸 Instagram: {self.instagram_account}\n"
            f"✈️ Telegram: https://t.me/{self.telegram_channel.lstrip('@')}\n"
            f"📘 Facebook: {self.facebook_page}\n\n"
            f"#shorts #reels #football #retrofootball #soccer #epl #ucl #goals #legendary"
        )

        # 1. YouTube Shorts
        try:
            yt_id = self.youtube_uploader.upload_short(video_path, title)
            results["youtube"] = yt_id
        except Exception as e:
            print(f"⚠️ YouTube upload error: {e}")

        # 2. Telegram Channel
        try:
            tg_ok, _ = self.post_to_telegram_channel(video_path, title, thumb_path=thumb_path)
            results["telegram"] = tg_ok
        except Exception as e:
            print(f"⚠️ Telegram post error: {e}")

        # 3. Instagram Reels
        try:
            ig_id = self.instagram_uploader.upload_reel(video_path, clean_caption, thumb_path=thumb_path)
            results["instagram"] = ig_id
        except Exception as e:
            print(f"⚠️ Instagram upload error: {e}")

        return results
