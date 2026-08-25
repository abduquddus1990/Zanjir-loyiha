import os
import sys
import time
import json
import requests

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

class InstagramMetaUploader:
    def __init__(self, config_path=None):
        if config_path is None:
            config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.json")
        self.config_path = config_path
        self.config = self._load_config()
        self.ig_account_id = self.config.get("instagram_account_id", "")
        self.access_token = self.config.get("instagram_access_token", "")
        self.bot_token = self.config.get("telegram_bot_token", "")

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def get_public_video_url_from_telegram(self, file_id: str) -> str | None:
        """Telegram Bot API orqali videoning to'g'ridan-to'g'ri ochiq HTTPS yuklab olish havolasini oladi"""
        try:
            url = f"https://api.telegram.org/bot{self.bot_token}/getFile?file_id={file_id}"
            res = requests.get(url, timeout=20).json()
            if res.get("ok"):
                file_path = res["result"]["file_path"]
                direct_url = f"https://api.telegram.org/file/bot{self.bot_token}/{file_path}"
                return direct_url
        except Exception as e:
            print(f"⚠️ Telegram fayl havolasini olishda xatolik: {e}")
        return None

    def upload_reels(self, video_public_url: str, caption: str, cover_public_url: str = "") -> str | None:
        """
        Rasmiy Meta Graph API orqali Instagram Reels yuklash:
        1. Media Container yaratish (media_type=REELS)
        2. Qayta ishlash holatini tekshirish (FINISHED)
        3. Kanalga e'lon qilish (media_publish)
        """
        if not self.ig_account_id or not self.access_token:
            print("⚠️ Instagram API sozlamalari (instagram_account_id yoki instagram_access_token) kiritilmagan!")
            return None

        print("📸 [Meta Graph API] Instagram Reels yuklash boshlandi...")
        base_api = "https://graph.facebook.com/v20.0"

        # 1. Media Container yaratish
        container_url = f"{base_api}/{self.ig_account_id}/media"
        params = {
            "media_type": "REELS",
            "video_url": video_public_url,
            "caption": caption[:2200],
            "access_token": self.access_token
        }
        if cover_public_url:
            params["cover_url"] = cover_public_url

        try:
            res = requests.post(container_url, data=params, timeout=30).json()
            container_id = res.get("id")
            if not container_id:
                print(f"⚠️ Instagram Container xatoligi: {res}")
                return None

            print(f"⏳ Video Instagram serveriga yuklandi (Container ID: {container_id}). Qayta ishlanmoqda...")

            # 2. Status tekshirish
            status_url = f"{base_api}/{container_id}"
            for attempt in range(25):
                time.sleep(6)
                status_res = requests.get(status_url, params={"fields": "status_code", "access_token": self.access_token}, timeout=20).json()
                status = status_res.get("status_code", "")
                
                if status == "FINISHED":
                    print("✅ Video Instagram tomonidan muvaffaqiyatli qabul qilindi!")
                    break
                elif status == "ERROR":
                    print(f"❌ Instagram videoni qayta ishlashda xatolik berdi: {status_res}")
                    return None
                else:
                    print(f"⏳ Qayta ishlash holati: {status} (kutilmoqda...)")

            # 3. E'lon qilish
            publish_url = f"{base_api}/{self.ig_account_id}/media_publish"
            publish_res = requests.post(publish_url, data={"creation_id": container_id, "access_token": self.access_token}, timeout=30).json()
            media_id = publish_res.get("id")

            if media_id:
                print(f"🎉 REELS INSTAGRAMGA E'LON QILINDI! (Media ID: {media_id})")
                return media_id
            else:
                print(f"⚠️ E'lon qilishda xatolik: {publish_res}")
                return None

        except Exception as e:
            print(f"⚠️ Instagram yuklashda xatolik: {e}")
            return None
