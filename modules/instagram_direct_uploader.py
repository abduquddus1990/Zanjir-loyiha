import os
import sys
import json
import time

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# FFmpeg (instagrapi uchun ham) - Windows va Linux
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from modules.platform_paths import ensure_ffmpeg

ensure_ffmpeg()

class InstagramDirectUploader:
    def __init__(self, config_path=None, account_key="retrofootball"):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.config_path = config_path or os.path.join(base_dir, "config.json")
        self.config = self._load_config()
        self.account_key = account_key

        if account_key == "koinot_instagram":
            acc = self.config.get("koinot_instagram", {})
            self.session_file = os.path.join(base_dir, acc.get("session_file", "koinot_instagram_session.json"))
            self.storage_file = os.path.join(base_dir, acc.get("storage_file", "koinot_pw_storage.json"))
            self.username = acc.get("username", "koinotsari")
            self.password = acc.get("password", "")
            self.sessionid = acc.get("sessionid", "")
        elif account_key == "history_instagram":
            acc = self.config.get("history_instagram", {})
            self.session_file = os.path.join(base_dir, acc.get("session_file", "history_instagram_session.json"))
            self.username = acc.get("username", "yashirin_tarixdan")
            self.password = acc.get("password", "")
            self.sessionid = acc.get("sessionid", "")
        elif account_key == "ufc_instagram":
            acc = self.config.get("ufc_instagram", {})
            self.session_file = os.path.join(base_dir, acc.get("session_file", "ufc_instagram_session.json"))
            self.storage_file = os.path.join(base_dir, acc.get("storage_file", "ufc_pw_storage.json"))
            self.username = acc.get("username", "ufc_hlights")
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
        has_storage = hasattr(self, "storage_file") and os.path.exists(self.storage_file)
        if has_storage or (self.sessionid and not self.password):
            print(f"🌐 [Playwright Web] Browser storage/sessionid orqali Reel yuklanmoqda: {video_path}...", flush=True)
            return self.upload_reel_playwright(video_path, caption)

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
            print(f"⚠️ Instagram Reels (instagrapi) xatoligi: {e}")
            if self.sessionid or has_storage:
                print("🌐 [Playwright Web] Browser sessionid orqali Instagram Web'dan Reel yuklanmoqda...", flush=True)
                return self.upload_reel_playwright(video_path, caption)
            return None

    def upload_reel_playwright(self, video_path: str, caption: str) -> str | None:
        """Web browser sessionid orqali www.instagram.com da Reel yuklaydi."""
        import re
        from playwright.sync_api import sync_playwright

        has_storage = hasattr(self, "storage_file") and os.path.exists(self.storage_file)
        if (not self.sessionid and not has_storage) or not os.path.exists(video_path):
            return None

        m = re.match(r"^(\d+)", self.sessionid)
        ds_user_id = m.group(1) if m else ""

        try:
            with sync_playwright() as p:
                if sys.platform.startswith("linux"):
                    try:
                        browser = p.firefox.launch(headless=True)
                    except Exception:
                        browser = p.chromium.launch(headless=True)
                else:
                    browser = p.chromium.launch(headless=True)

                storage_kwargs = {}
                if hasattr(self, "storage_file") and os.path.exists(self.storage_file):
                    storage_kwargs["storage_state"] = self.storage_file

                context = browser.new_context(
                    viewport={"width": 1280, "height": 900},
                    locale="en-US",
                    **storage_kwargs
                )
                if not storage_kwargs and self.sessionid:
                    cookies = [
                        {
                            "name": "sessionid",
                            "value": self.sessionid,
                            "domain": ".instagram.com",
                            "path": "/",
                            "httpOnly": True,
                            "secure": True,
                            "sameSite": "None",
                        }
                    ]
                    if ds_user_id:
                        cookies.append({
                            "name": "ds_user_id",
                            "value": ds_user_id,
                            "domain": ".instagram.com",
                            "path": "/",
                            "secure": True,
                            "sameSite": "None",
                        })
                    context.add_cookies(cookies)

                page = context.new_page()
                page.goto("https://www.instagram.com/", wait_until="domcontentloaded", timeout=45000)
                page.wait_for_timeout(4000)

                if "/accounts/login" in page.url:
                    print("⚠️ [Playwright Web] Instagram sessionid muddati tugagan (login sahifasiga yo'naltirildi).", flush=True)
                    browser.close()
                    return None

                # Modal oyna chiqsa ("Not Now" / "Save info") yopish
                for _ in range(3):
                    for btn_txt in ("Not Now", "Not now", "Cancel", "Не сейчас", "Отмена"):
                        try:
                            btn = page.locator(f'button:has-text("{btn_txt}")').first
                            if btn.is_visible(timeout=1000):
                                btn.click()
                                page.wait_for_timeout(1000)
                        except Exception:
                            pass

                # "New post" / "Create" tugmasini bosish
                create_btn = page.locator('svg[aria-label="New post"], svg[aria-label="Create"], a:has-text("Create"), span:has-text("Create")').first
                create_btn.wait_for(state="visible", timeout=10000)
                create_btn.click(force=True)
                page.wait_for_timeout(2000)

                # Post menyusini bosish
                post_locators = [
                    'span:text-is("Post")',
                    'div[role="menuitem"]:has-text("Post")',
                    'a:has-text("Post")',
                    'div:text-is("Post")'
                ]
                clicked_post = False
                for pl in post_locators:
                    try:
                        p_item = page.locator(pl).first
                        if p_item.is_visible(timeout=2500):
                            p_item.click(force=True)
                            page.wait_for_timeout(2000)
                            clicked_post = True
                            break
                    except Exception:
                        pass
                
                if not clicked_post:
                    try:
                        p_item = page.locator('span:text-is("Post"), div[role="menuitem"]:has-text("Post")').first
                        p_item.wait_for(state="visible", timeout=5000)
                        p_item.click(force=True)
                        page.wait_for_timeout(2000)
                    except Exception:
                        pass

                # Video faylni yuklash
                file_input = page.locator('input[type="file"]').first
                file_input.wait_for(state="attached", timeout=15000)
                file_input.set_input_files(video_path)
                print("📤 [Playwright Web] Video fayl tanlandi, qayta ishlanmoqda...", flush=True)
                page.wait_for_timeout(6000)

                # "Video posts are now shared as reels" -> OK
                for ok_sel in ('button:has-text("OK")', 'button:has-text("Ok")', 'button:has-text("ОК")', 'div[role="button"]:has-text("OK")'):
                    try:
                        ok_btn = page.locator(ok_sel).first
                        if ok_btn.is_visible(timeout=2000):
                            ok_btn.click()
                            page.wait_for_timeout(1500)
                            break
                    except Exception:
                        pass

                # 9:16 / Original crop tanlash
                try:
                    crop_btn = page.locator('svg[aria-label="Select crop"]').first
                    if crop_btn.is_visible(timeout=3000):
                        crop_btn.click()
                        page.wait_for_timeout(1000)
                        for ratio_txt in ("9:16", "Original"):
                            r_loc = page.locator(f'span:text-is("{ratio_txt}")').first
                            if r_loc.is_visible(timeout=1500):
                                r_loc.click()
                                page.wait_for_timeout(1000)
                                break
                except Exception:
                    pass

                # 1-Next (Crop -> Edit)
                for _ in range(2):
                    next_btn = page.locator('div[role="button"]:has-text("Next"), button:has-text("Next"), div:text-is("Next")').first
                    next_btn.wait_for(state="visible", timeout=20000)
                    next_btn.click(force=True)
                    page.wait_for_timeout(2500)

                # Caption yozish
                try:
                    textbox = page.locator('div[role="textbox"][contenteditable="true"]').first
                    textbox.wait_for(state="visible", timeout=15000)
                    textbox.click()
                    textbox.fill(caption[:2200])
                    page.wait_for_timeout(1500)
                except Exception as ce:
                    print(f"⚠️ [Playwright Web] Caption kiritishda ogohlantirish: {ce}", flush=True)

                # Share bosish (aniq "Share" sarlavha tugmasi tanlanadi, "Share to" akkordeoni emas)
                for el in page.locator('*:text-is("Share")').all():
                    tag = el.evaluate("e => e.tagName")
                    if el.is_visible() and tag in ("DIV", "BUTTON"):
                        el.click(force=True)
                        break

                print("🚀 [Playwright Web] Share bosildi, Instagram yakunlashini kutmoqda...", flush=True)

                # "Your reel has been shared." yoki "Reel shared" kutish
                shared = False
                for _ in range(60):
                    page.wait_for_timeout(2000)
                    body_txt = page.content()
                    if (
                        "Your reel has been shared" in body_txt
                        or "Reel shared" in body_txt
                        or "Your post has been shared" in body_txt
                    ):
                        shared = True
                        break

                browser.close()
                if shared:
                    media_id = f"pw_{int(time.time())}"
                    print(f"🎉 [Playwright Web] REEL MUVAFFAQIYATLI YUKLANDI! ({media_id})", flush=True)
                    return media_id
                print("⚠️ [Playwright Web] Share tasdiqlanmadi (timeout).", flush=True)
                return None
        except Exception as err:
            print(f"⚠️ [Playwright Web] Xatolik: {err}", flush=True)
            return None

