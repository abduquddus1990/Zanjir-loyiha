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
    def __init__(self, config_path=None, token_file="token.pickle", channel_type="football"):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.base_dir = base_dir
        self.config_path = config_path or os.path.join(base_dir, "config.json")
        self.config = self._load_config()
        self.token_file = token_file
        self.channel_type = channel_type
        self.token_pickle = os.path.join(base_dir, token_file)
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

    def upload_short(self, video_path: str, title: str, description: str = "", tags: list = None, channel_type: str = None) -> str | None:
        """Shorts videosini YouTube kanalga yuklaydi"""
        if not self.youtube:
            if not self.authenticate():
                print(f"📁 Video YouTube ga tayyor, lekin avtorizatsiya yakunlanmadi: {video_path}")
                return None

        from googleapiclient.http import MediaFileUpload

        ctype = channel_type or self.channel_type
        if isinstance(tags, str):
            try:
                tags = json.loads(tags)
            except Exception:
                tags = []

        import html
        clean_title = html.unescape(title).replace("#shorts", "").strip()[:90]
        if "#shorts" not in clean_title.lower():
            clean_title += " #shorts"

        if ctype == "koinot":
            tags = list(dict.fromkeys((tags or []) + ["koinot", "kosmos", "astronomiya", "fazo", "ilm", "koinotsari", "space"]))[:15]
            channel_links = (
                f"\n\nBizni kuzatib boring / Follow us:\n"
                f"📸 Instagram: https://instagram.com/koinotsari\n"
                f"📺 YouTube: https://youtube.com/@koinot_sari\n\n"
                f"#shorts #koinot #kosmos #astronomiya #fazo #ilm #koinotsari #uzbekistan"
            )
            cat_id = "28"  # 28 = Science & Technology
            lang = "uz"
        elif ctype == "veritas":
            tags = list(dict.fromkeys((tags or []) + ["space", "cosmos", "astronomy", "science", "veritascosmica"]))[:15]
            channel_links = (
                f"\n\nFollow us:\n"
                f"📺 YouTube: https://youtube.com/@veritascosmica\n\n"
                f"#shorts #space #cosmos #astronomy #science #veritascosmica"
            )
            cat_id = "28"  # 28 = Science & Technology
            lang = "en"
        elif ctype == "repost":
            # Boshqa akkauntdan o'zgarishsiz qayta joylash: futbol teglari qo'shilmaydi, manba opisanieda ko'rsatilgan
            tags = list(dict.fromkeys((tags or []) + ["shorts"]))[:15]
            channel_links = "\n\n#shorts"
            cat_id = "24"  # 24 = Entertainment
            lang = "en"
        else:
            tags = list(dict.fromkeys((tags or []) + ["football", "soccer", "retrofootball"]))[:15]
            tg_channel = self.config.get("telegram_channel", "@retrofootball_official").lstrip("@")
            channel_links = (
                f"\n\nFollow us:\n"
                f"📸 Instagram: {self.config.get('instagram_account', 'https://instagram.com/retrofootball_official')}\n"
                f"✈️ Telegram: https://t.me/{tg_channel}\n"
                f"📘 Facebook: {self.config.get('facebook_page', 'https://facebook.com/retrofootballofficial')}\n\n"
                f"#shorts #football #soccer #retrofootball"
            )
            cat_id = "17"  # 17 = Sports
            lang = "en"

        if description and len(description.strip()) > 5:
            clean_desc = html.unescape(description).strip()
            full_desc = f"{clean_desc}{channel_links}"
        else:
            full_desc = f"{clean_title}{channel_links}"

        body = {
            "snippet": {
                "title": clean_title,
                "description": full_desc,
                "tags": tags,
                "categoryId": cat_id,
                "defaultLanguage": lang,
                "defaultAudioLanguage": lang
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

    def add_comment(self, video_id: str, comment_text: str) -> str | None:
        """Video ostiga avtomatik sharh (top-level comment) qoldiradi"""
        if not self.youtube or not video_id or not comment_text:
            return None
        try:
            body = {
                "snippet": {
                    "videoId": video_id,
                    "topLevelComment": {
                        "snippet": {
                            "textOriginal": comment_text.strip()
                        }
                    }
                }
            }
            res = self.youtube.commentThreads().insert(part="snippet", body=body).execute()
            comment_id = res.get("id")
            print(f"💬 [YouTube Comment] Video ostiga sharh qoldirildi (ID: {comment_id}): {comment_text[:60]}...", flush=True)
            return comment_id
        except Exception as e:
            print(f"⚠️ YouTube sharh qoldirishda xatolik: {e}", flush=True)
            return None
