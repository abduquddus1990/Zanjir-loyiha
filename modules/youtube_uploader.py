import os
import sys
import json
import pickle
import subprocess

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

class YouTubeUploader:
    def __init__(self, client_secrets_file=None, token_pickle=None):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.client_secrets_file = client_secrets_file or os.path.join(base_dir, "client_secret.json")
        self.token_pickle = token_pickle or os.path.join(base_dir, "token.pickle")
        self.youtube = None

    def authenticate(self) -> bool:
        """YouTube OAuth 2.0 orqali kanalga ulanish (Bir martalik brauzer avtorizatsiyasi)"""
        if not os.path.exists(self.client_secrets_file) and not os.path.exists(self.token_pickle):
            print("⚠️ 'client_secret.json' fayli topilmadi!")
            return False

        try:
            from google_auth_oauthlib.flow import InstalledAppFlow
            from google.auth.transport.requests import Request
            from googleapiclient.discovery import build

            SCOPES = [
                "https://www.googleapis.com/auth/youtube.upload",
                "https://www.googleapis.com/auth/youtube"
            ]
            creds = None

            if os.path.exists(self.token_pickle):
                with open(self.token_pickle, "rb") as token:
                    creds = pickle.load(token)

            if not creds or not creds.valid:
                if creds and creds.expired and creds.refresh_token:
                    print("🔄 YouTube sessiyasi yangilanmoqda (Token refresh)...")
                    creds.refresh(Request())
                else:
                    print("\n🌐 Brauzerda Google avtorizatsiya oynasi ochilmoqda...")
                    print("👉 Google hisobingizni tanlang va ruxsat bering ('Allow' / 'Continue').")
                    flow = InstalledAppFlow.from_client_secrets_file(self.client_secrets_file, SCOPES)
                    creds = flow.run_local_server(port=0)
                    
                with open(self.token_pickle, "wb") as token:
                    pickle.dump(creds, token)

            self.youtube = build("youtube", "v3", credentials=creds)
            print("✅ YouTube Data API ga muvaffaqiyatli ulandi!")
            return True
        except Exception as e:
            print(f"⚠️ YouTube ga ulanishda xatolik: {e}")
            return False

    def upload_short(self, video_path: str, title: str, description: str = "", tags: list = None) -> str | None:
        """Shorts videosini YouTube kanalga yuklaydi"""
        if not self.youtube:
            if not self.authenticate():
                print(f"📁 Video YouTube ga tayyor, lekin avtorizatsiya yakunlanmadi: {video_path}")
                return None

        from googleapiclient.http import MediaFileUpload

        if not tags:
            tags = ["shorts", "football", "retrofootball", "ronaldo", "viral", "soccer", "goals"]

        clean_title = title.replace("#shorts", "").strip()[:90]
        if "#shorts" not in clean_title.lower():
            clean_title += " #shorts"

        full_desc = (
            f"{clean_title}\n\n"
            f"🔥 Futbol tarixidagi eng mashhur va afsonaviy lahzalarni qayta his eting!\n\n"
            f"Follow us for more:\n"
            f"📺 YouTube: https://youtube.com/@retrofootball_official\n"
            f"📸 Instagram: https://instagram.com/retrofootball_official\n"
            f"✈️ Telegram: https://t.me/retrofootball_official\n"
            f"📘 Facebook: https://facebook.com/retrofootball\n\n"
            f"#shorts #reels #football #retrofootball #epl #ucl #soccer #goals"
        )

        body = {
            "snippet": {
                "title": clean_title,
                "description": full_desc,
                "tags": tags,
                "categoryId": "17"  # 17 = Sports
            },
            "status": {
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False
            }
        }

        print(f"📤 [YouTube Upload] Video YouTube kanalga yuklanmoqda: {clean_title}...")
        media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
        
        try:
            request = self.youtube.videos().insert(
                part="snippet,status",
                body=body,
                media_body=media
            )
            response = request.execute()
            video_id = response.get("id")
            print(f"🎉 VIDEO YOUTUBE KANALINGIZGA YUKLANDI! Havola: https://youtube.com/shorts/{video_id}")
            return video_id
        except Exception as e:
            print(f"⚠️ YouTube yuklashda xatolik: {e}")
            return None
