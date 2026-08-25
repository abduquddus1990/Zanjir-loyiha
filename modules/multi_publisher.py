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
from modules.instagram_uploader import InstagramMetaUploader
from modules.facebook_uploader import FacebookPageUploader

class MultiPlatformPublisher:
    def __init__(self, config_path=None):
        if config_path is None:
            config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.json")
        self.config_path = config_path
        self.config = self._load_config()
        self.bot_token = self.config.get("telegram_bot_token")
        self.telegram_channel = self.config.get("telegram_channel", "@retrofootball_official")
        self.youtube_channel = self.config.get("youtube_channel", "https://youtube.com/@retrofootball_official")
        self.instagram_account = self.config.get("instagram_account", "https://instagram.com/retrofootball_official")
        self.facebook_page = self.config.get("facebook_page", "https://facebook.com/retrofootball_official")
        
        self.youtube_uploader = YouTubeUploader()
        self.instagram_uploader = InstagramMetaUploader(config_path=self.config_path)
        self.facebook_uploader = FacebookPageUploader(config_path=self.config_path)

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def generate_english_caption(self, title: str) -> str:
        """Barcha 4 ta platforma uchun Ingliz tilidagi yagona tavsif (Unified English Caption)"""
        clean_title = title.replace("#shorts", "").strip()
        caption = (
            f"⚽ <b>{clean_title}</b>\n\n"
            f"🔥 Relive the most iconic and legendary football moments!\n\n"
            f"<b>Follow us for more:</b>\n"
            f"📺 YouTube: {self.youtube_channel}\n"
            f"📸 Instagram: {self.instagram_account}\n"
            f"✈️ Telegram: https://t.me/{self.telegram_channel.lstrip('@')}\n"
            f"📘 Facebook: {self.facebook_page}\n\n"
            f"#shorts #reels #football #retrofootball #soccer #epl #ucl #goals #legendary"
        )
        return caption

    def post_to_telegram_channel(self, video_path: str, title: str, thumb_path: str = "") -> tuple[bool, str]:
        """Telegram kanaliga (@retrofootball_official) videoni e'lon qilish va file_id qaytarish"""
        print(f"✈️ [Telegram Channel] Video kanalga joylanmoqda: {self.telegram_channel}...")
        url = f"https://api.telegram.org/bot{self.bot_token}/sendVideo"
        caption = self.generate_english_caption(title)
        file_id = ""

        try:
            files = {'video': open(video_path, 'rb')}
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
        3. 📸 Instagram Reels ga joylaydi
        4. 📘 Facebook Reels ga joylaydi
        """
        results = {"youtube": None, "telegram": False, "instagram": None, "facebook": None}
        caption = self.generate_english_caption(title)

        # 1. YouTube Shorts
        try:
            yt_id = self.youtube_uploader.upload_short(video_path, title)
            results["youtube"] = yt_id
        except Exception as e:
            print(f"⚠️ YouTube upload error: {e}")

        # 2. Telegram Channel
        try:
            tg_ok, file_id = self.post_to_telegram_channel(video_path, title, thumb_path=thumb_path)
            results["telegram"] = tg_ok
        except Exception as e:
            print(f"⚠️ Telegram post error: {e}")
            file_id = ""

        # 3. Instagram Reels & Facebook Reels (ochiq yuklab olish havolasi orqali)
        if file_id:
            public_url = self.instagram_uploader.get_public_video_url_from_telegram(file_id)
            if public_url:
                # 3. Instagram Reels
                if self.instagram_uploader.ig_account_id:
                    try:
                        ig_id = self.instagram_uploader.upload_reels(public_url, caption)
                        results["instagram"] = ig_id
                    except Exception as e:
                        print(f"⚠️ Instagram upload error: {e}")

                # 4. Facebook Reels
                if self.facebook_uploader.page_id:
                    try:
                        fb_id = self.facebook_uploader.upload_reel(public_url, caption)
                        results["facebook"] = fb_id
                    except Exception as e:
                        print(f"⚠️ Facebook upload error: {e}")

        return results
