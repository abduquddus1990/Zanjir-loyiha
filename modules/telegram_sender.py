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

    def send_video(self, video_path: str, caption: str = "", thumb_path: str = "") -> bool:
        """Tayyor Shorts videosini oblozkasi bilan Telegramga yuboradi"""
        if not self.chat_id:
            self.auto_detect_chat_id()

        if not self.chat_id:
            print("⚠️ Telegram Chat ID topilmadi!")
            return False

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
