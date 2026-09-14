import os
import sys
import json
import time

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# Add FFmpeg to PATH and set IMAGEIO_FFMPEG_EXE for instagrapi
ffmpeg_bin = r"C:\Users\Surface\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0-full_build\bin"
if os.path.exists(ffmpeg_bin) and ffmpeg_bin not in os.environ.get("PATH", ""):
    os.environ["PATH"] = ffmpeg_bin + os.pathsep + os.environ.get("PATH", "")
if os.path.exists(os.path.join(ffmpeg_bin, "ffmpeg.exe")):
    os.environ["IMAGEIO_FFMPEG_EXE"] = os.path.join(ffmpeg_bin, "ffmpeg.exe")

class InstagramDirectUploader:
    def __init__(self, config_path=None, account_key="retrofootball"):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.config_path = config_path or os.path.join(base_dir, "config.json")
        self.config = self._load_config()
        self.account_key = account_key

        if account_key == "koinot_instagram":
            acc = self.config.get("koinot_instagram", {})
            self.session_file = os.path.join(base_dir, acc.get("session_file", "koinot_instagram_session.json"))
            self.username = acc.get("username", "koinot_sari")
            self.password = acc.get("password", "")
            self.sessionid = acc.get("sessionid", "")
        elif account_key == "history_instagram":
            acc = self.config.get("history_instagram", {})
            self.session_file = os.path.join(base_dir, acc.get("session_file", "history_instagram_session.json"))
            self.username = acc.get("username", "yashirin_tarixdan")
            self.password = acc.get("password", "")
            self.sessionid = acc.get("sessionid", "")
        else:
            self.session_file = os.path.join(base_dir, "instagram_session.json")
            self.username = self.config.get("instagram_username", "")
            self.password = self.config.get("instagram_password", "")
            self.sessionid = self.config.get("instagram_sessionid", "")

        self.client = None

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def login(self) -> bool:
        """Instagram sessiyasini tiklaydi, sessionid yoki to'g'ridan-to'g'ri login qiladi"""
        try:
            from instagrapi import Client
            
            # Instagram tomonidan bekor qilingan /v1/qe/expose/ 404 xatoligini chetlab o'tish
            Client.expose = lambda self, *args, **kwargs: {}
            
            self.client = Client()
            self.client.delay_range = [2, 5]

            # 1. Agar avval saqlangan sessiya fayli bo'lsa
            if os.path.exists(self.session_file):
                try:
                    print("🔄 Instagram sessiyasi yuklanmoqda...")
                    self.client.load_settings(self.session_file)
                    print("✅ Instagram sessiyasi orqali muvaffaqiyatli ulandi!")
                    return True
                except Exception as e:
                    print(f"⚠️ Eski sessiya muddati o'tgan ({e})...")

            # 2. Agar sessionid ko'rsatilgan bo'lsa (Eng xavfsiz va tezkor usul)
            if self.sessionid:
                print("🔑 Instagramga sessionid orqali ulanmoqda...")
                self.client.login_by_sessionid(self.sessionid)
                self.client.dump_settings(self.session_file)
                print("✅ Instagramga muvaffaqiyatli ulandi va sessiya saqlandi!")
                return True

            # 3. Login va parol orqali
            if self.username and self.password:
                print(f"🔑 Instagramga login qilinmoqda: @{self.username}...")
                self.client.login(self.username, self.password)
                self.client.dump_settings(self.session_file)
                print("✅ Instagramga muvaffaqiyatli ulandi va sessiya saqlandi!")
                return True

            print("⚠️ Instagram ulanish ma'lumotlari topilmadi!")
            return False
        except Exception as e:
            print(f"⚠️ Instagram login xatoligi: {e}")
            return False

    def upload_reel(self, video_path: str, caption: str, thumb_path: str = "") -> str | None:
        """To'g'ridan-to'g'ri Instagram Reels'ga yuklaydi"""
        if not self.client:
            if not self.login():
                return None

        print(f"📸 [Instagram Direct] Reel yuklanmoqda: {video_path}...")
        try:
            # Agar thumbnail berilmagan bo'lsa yoki mavjud bo'lmasa, ffmpeg bilan darhol tayyorlash
            thumbnail = thumb_path
            if not thumbnail or not os.path.exists(thumbnail):
                auto_thumb = video_path + ".jpg"
                import subprocess
                subprocess.run(["ffmpeg", "-y", "-ss", "00:00:02", "-i", video_path, "-vframes", "1", "-q:v", "2", auto_thumb], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if os.path.exists(auto_thumb):
                    thumbnail = auto_thumb
            
            media = self.client.clip_upload(
                path=video_path,
                caption=caption[:2200],
                thumbnail=thumbnail
            )
            media_id = getattr(media, "id", None) or getattr(media, "pk", "OK")
            print(f"🎉 INSTAGRAM REELS'GA MUVAFFAQIYATLI YUKLANDI! (Media ID: {media_id})")
            return str(media_id)
        except Exception as e:
            print(f"⚠️ Instagram Reels yuklashda xatolik: {e}")
            return None
