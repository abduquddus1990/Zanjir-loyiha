"""Facebook Page uchun yuklovchi (Meta Graph API).

Avvalgi versiya `file_url` talab qilardi (ya'ni video internetda ochiq turishi kerak edi) va
`facebook_page_id` / `facebook_access_token` konfiguratsiyada yo'q edi - shuning uchun hech qachon ishlamagan.

Bu versiya:
  - Reels'ni rasmiy 3 bosqichli `video_reels` oqimi bilan (start -> binary upload -> finish) joylaydi;
  - oddiy video uchun `/videos` (multipart) zaxira yo'li bor;
  - fayl lokal diskdan yuboriladi, ommaviy URL kerak emas;
  - token sozlanmagan bo'lsa jim o'tkazib yuboradi (scheduler to'xtamaydi).

Token olish: `python setup_facebook.py <user_access_token>` (Graph API Explorer'dan olingan token),
skript sahifa ID va uzoq muddatli page tokenini o'zi topib config.json ga yozadi.
"""
import json
import os
import sys
import time

import requests

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

GRAPH = "https://graph.facebook.com/v21.0"


class FacebookPageUploader:
    def __init__(self, config_path=None):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.config_path = config_path or os.path.join(base_dir, "config.json")
        self.config = self._load_config()
        self.page_id = str(self.config.get("facebook_page_id", "") or "")
        self.access_token = (self.config.get("facebook_page_token", "")
                             or self.config.get("facebook_access_token", "")
                             or self.config.get("meta_access_token", ""))

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    @property
    def enabled(self) -> bool:
        return bool(self.page_id and self.access_token)

    def check(self) -> bool:
        """Token va sahifa haqiqiyligini tekshiradi."""
        if not self.enabled:
            print("ℹ️ Facebook sozlanmagan (facebook_page_id / facebook_page_token yo'q) - o'tkazib yuborildi.", flush=True)
            return False
        try:
            r = requests.get(f"{GRAPH}/{self.page_id}",
                             params={"fields": "name,fan_count", "access_token": self.access_token}, timeout=30).json()
            if r.get("error"):
                print(f"⚠️ Facebook token xatoligi: {r['error'].get('message')}", flush=True)
                return False
            print(f"✅ Facebook sahifa: {r.get('name')} ({r.get('fan_count', '?')} obunachi)", flush=True)
            return True
        except Exception as e:
            print(f"⚠️ Facebook tekshiruv xatoligi: {e}", flush=True)
            return False

    def upload_reel(self, video_path: str, caption: str) -> str | None:
        """Lokal videoni Facebook Page Reels sifatida joylaydi (start -> upload -> finish)."""
        if not self.enabled:
            print("ℹ️ Facebook sozlanmagan - o'tkazib yuborildi.", flush=True)
            return None
        if not os.path.exists(video_path):
            print(f"⚠️ Facebook: video topilmadi: {video_path}", flush=True)
            return None

        size = os.path.getsize(video_path)
        print(f"📘 [Facebook Reels] Yuklanmoqda ({size / 1048576:.0f}MB): {os.path.basename(video_path)}", flush=True)
        try:
            start = requests.post(f"{GRAPH}/{self.page_id}/video_reels",
                                  data={"upload_phase": "start", "access_token": self.access_token},
                                  timeout=60).json()
            if start.get("error") or not start.get("video_id"):
                print(f"⚠️ Facebook start xatoligi: {start.get('error', start)}", flush=True)
                return None
            video_id = start["video_id"]
            upload_url = start.get("upload_url") or f"https://rupload.facebook.com/video-upload/v21.0/{video_id}"

            with open(video_path, "rb") as f:
                up = requests.post(upload_url,
                                   headers={"Authorization": f"OAuth {self.access_token}",
                                            "offset": "0", "file_size": str(size)},
                                   data=f, timeout=1800)
            if up.status_code != 200:
                print(f"⚠️ Facebook upload xatoligi ({up.status_code}): {up.text[:200]}", flush=True)
                return None

            finish = requests.post(f"{GRAPH}/{self.page_id}/video_reels",
                                   data={"upload_phase": "finish", "video_id": video_id,
                                         "video_state": "PUBLISHED", "description": caption[:2000],
                                         "access_token": self.access_token}, timeout=120).json()
            if finish.get("error"):
                print(f"⚠️ Facebook finish xatoligi: {finish['error'].get('message')}", flush=True)
                return None

            # Reels bir necha soniyada qayta ishlanadi
            for _ in range(10):
                status = requests.get(f"{GRAPH}/{video_id}",
                                      params={"fields": "status", "access_token": self.access_token},
                                      timeout=30).json()
                phase = (status.get("status") or {}).get("video_status")
                if phase in ("ready", "published", None):
                    break
                if phase == "error":
                    print(f"⚠️ Facebook qayta ishlash xatoligi: {status}", flush=True)
                    return None
                time.sleep(6)

            print(f"🎉 FACEBOOK REELS E'LON QILINDI! (ID: {video_id})", flush=True)
            return str(video_id)
        except Exception as e:
            print(f"⚠️ Facebook API xatoligi: {e}", flush=True)
            return None

    def upload_video(self, video_path: str, caption: str) -> str | None:
        """Zaxira yo'l: oddiy sahifa videosi sifatida joylash (Reels bo'lmasa)."""
        if not self.enabled or not os.path.exists(video_path):
            return None
        try:
            with open(video_path, "rb") as f:
                res = requests.post(f"{GRAPH}/{self.page_id}/videos",
                                    data={"description": caption[:2000], "access_token": self.access_token},
                                    files={"source": f}, timeout=1800).json()
            if res.get("id"):
                print(f"🎉 Facebook videosi e'lon qilindi! (ID: {res['id']})", flush=True)
                return str(res["id"])
            print(f"⚠️ Facebook video xatoligi: {res.get('error', res)}", flush=True)
        except Exception as e:
            print(f"⚠️ Facebook API xatoligi: {e}", flush=True)
        return None


if __name__ == "__main__":
    FacebookPageUploader().check()
