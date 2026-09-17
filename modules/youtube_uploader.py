import os
import sys
import json
import time
import pickle
from datetime import datetime

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

class YouTubeUploader:
    def __init__(self, config_path=None):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.base_dir = base_dir
        self.config_path = config_path or os.path.join(base_dir, "config.json")
        self.config = self._load_config()
        self.token_pickle = os.path.join(base_dir, "token.pickle")
        self.client_secret = os.path.join(base_dir, "client_secret.json")
        self.youtube = None
        self.authenticate()

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def authenticate(self) -> bool:
        """token.pickle orqali YouTube Data API ga avtorizatsiya qilish"""
        if os.path.exists(self.token_pickle):
            try:
                from googleapiclient.discovery import build
                from google.auth.transport.requests import Request

                with open(self.token_pickle, "rb") as token:
                    creds = pickle.load(token)

                if creds and creds.expired and creds.refresh_token:
                    creds.refresh(Request())
                    with open(self.token_pickle, "wb") as token:
                        pickle.dump(creds, token)

                self.youtube = build("youtube", "v3", credentials=creds)
                print("✅ YouTube Data API ga muvaffaqiyatli ulandi!")
                return True
            except Exception as e:
                print(f"⚠️ YouTube autentifikatsiya xatoligi: {e}")
                self.youtube = None
                return False
        else:
            print("⚠️ token.pickle topilmadi! YouTube ga yuklash uchun avtorizatsiya kerak.")
            return False

    def upload_short(self, video_path: str, title: str, description: str = "", tags: list = None) -> str | None:
        """Shorts videosini YouTube kanalga yuklaydi"""
        if not self.youtube:
            if not self.authenticate():
                print(f"📁 Video YouTube ga tayyor, lekin avtorizatsiya yakunlanmadi: {video_path}")
                return None

        from googleapiclient.http import MediaFileUpload

        if isinstance(tags, str):
            try:
                tags = json.loads(tags)
            except Exception:
                tags = []
        # Har video uchun Gemini teglari; umumiy "ronaldo/viral" kabi mos kelmaydigan teglar qo'yilmaydi
        tags = list(dict.fromkeys((tags or []) + ["futbol", "football", "retrofootball"]))[:15]

        import html
        clean_title = html.unescape(title).replace("#shorts", "").strip()[:90]
        if "#shorts" not in clean_title.lower():
            clean_title += " #shorts"

        tg_channel = self.config.get("telegram_channel", "@retrofootball_official").lstrip("@")
        channel_links = (
            f"\n\nBizni kuzatib boring:\n"
            f"📸 Instagram: {self.config.get('instagram_account', 'https://instagram.com/retrofootball_official')}\n"
            f"✈️ Telegram: https://t.me/{tg_channel}\n"
            f"📘 Facebook: {self.config.get('facebook_page', 'https://facebook.com/retrofootballofficial')}\n\n"
            f"#shorts #futbol #football #retrofootball"
        )

        if description and len(description.strip()) > 5:
            clean_desc = html.unescape(description).strip()
            full_desc = f"{clean_desc}{channel_links}"
        else:
            full_desc = (
                f"{clean_title}\n\n"
                f"🔥 Futbol tarixidagi eng mashhur va afsonaviy lahzalarni qayta his eting!\n"
                f"🔥 Relive the greatest and most iconic moments in football history!"
                f"{channel_links}"
            )

        body = {
            "snippet": {
                "title": clean_title,
                "description": full_desc,
                "tags": tags,
                "categoryId": "17",  # 17 = Sports
                "defaultLanguage": "uz",
                "defaultAudioLanguage": "uz"
            },
            "status": {
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False
            }
        }

        print(f"📤 [YouTube Upload] Video YouTube kanalga yuklanmoqda: {clean_title}...", flush=True)
        # Resumable chunk upload (2MB chunks)
        media = MediaFileUpload(video_path, chunksize=2*1024*1024, resumable=True, mimetype="video/mp4")
        
        try:
            request = self.youtube.videos().insert(
                part="snippet,status",
                body=body,
                media_body=media
            )
            response = None
            retry_count = 0
            while response is None:
                try:
                    status, response = request.next_chunk()
                    if status:
                        progress = int(status.progress() * 100)
                        print(f"   ⏳ YouTube yuklanmoqda: {progress}%", flush=True)
                        retry_count = 0  # Reset retry count on successful chunk
                except Exception as chunk_err:
                    retry_count += 1
                    if retry_count > 10:
                        raise chunk_err
                    sleep_time = min(3 * retry_count, 30)
                    print(f"   ⚠️ Yuklash qayta urinilmoqda ({retry_count}/10, {sleep_time}s kutilmoqda): {chunk_err}...", flush=True)
                    time.sleep(sleep_time)
            
            video_id = response.get("id")
            video_url = f"https://youtube.com/shorts/{video_id}"
            print(f"🎉 VIDEO YOUTUBE KANALINGIZGA YUKLANDI! Havola: {video_url}", flush=True)
            return video_id
        except Exception as e:
            print(f"⚠️ YouTube ga yuklashda xatolik: {e}", flush=True)
            return None
