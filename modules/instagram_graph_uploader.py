"""Instagram rasmiy Graph API orqali Reels yuklash (login/parol/cookie'siz).

Token config.json -> koinot_instagram.graph_access_token da turadi:
  * IGAA... - "Instagram Login" tokeni (graph.instagram.com), har 7 kunda avtomatik yangilanadi;
  * EAA...  - "Facebook Login" tokeni (graph.facebook.com), IG akkaunt FB sahifaga ulangan bo'lishi kerak.
ig_user_id berilmasa tokendan o'zi aniqlanadi.

Video ochiq havolasiz, "resumable upload" bilan to'g'ridan-to'g'ri fayldan yuboriladi.

Tekshirish:  python -m modules.instagram_graph_uploader --check
"""
import os
import sys
import json
import time

import requests

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API_VERSION = "v21.0"
REFRESH_EVERY_DAYS = 7


class GraphAPIError(RuntimeError):
    pass


class InstagramGraphUploader:
    def __init__(self, config_path=None, account_key="koinot_instagram"):
        self.config_path = config_path or os.path.join(BASE_DIR, "config.json")
        self.account_key = account_key
        self.state_path = os.path.join(BASE_DIR, "data", f"{account_key}_graph_state.json")
        acc = self._load_json(self.config_path).get(account_key, {})
        self.config_token = (acc.get("graph_access_token") or "").strip()
        self.ig_user_id = str(acc.get("graph_ig_user_id") or "").strip()
        state = self._load_json(self.state_path)
        # Avtomatik yangilangan token config'dagidan yangiroq - lekin config'ga yangi token qo'yilsa o'sha ustun.
        if state.get("token") and state.get("source_token") == self.config_token:
            self.token = state["token"]
        else:
            self.token = self.config_token
        self.state = state
        if self.token.startswith("IGAA") or self.token.startswith("IG"):
            self.host = f"https://graph.instagram.com/{API_VERSION}"
        else:
            self.host = f"https://graph.facebook.com/{API_VERSION}"

    # ---------- yordamchilar ----------
    @staticmethod
    def _load_json(path) -> dict:
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    @property
    def configured(self) -> bool:
        return bool(self.token)

    def _call(self, method, path, **params):
        url = path if path.startswith("http") else f"{self.host}/{path.lstrip('/')}"
        params["access_token"] = self.token
        r = requests.request(method, url, params=params if method == "GET" else None,
                             data=params if method != "GET" else None, timeout=60)
        try:
            data = r.json()
        except ValueError:
            raise GraphAPIError(f"HTTP {r.status_code}: {r.text[:300]}")
        if r.status_code >= 400 or "error" in data:
            err = data.get("error", {})
            raise GraphAPIError(f"{err.get('code')}/{err.get('error_subcode')}: {err.get('message') or r.text[:300]}")
        return data

    # ---------- token ----------
    def maybe_refresh_token(self) -> None:
        """IGAA tokenni har 7 kunda yangilaydi (60 kunlik muddat qayta boshlanadi)."""
        if not self.host.startswith("https://graph.instagram.com"):
            return
        last = self.state.get("refreshed_at", 0) if self.state.get("source_token") == self.config_token else 0
        if last and time.time() - last < REFRESH_EVERY_DAYS * 86400:
            return
        if not last:
            # Birinchi ishga tushish: hisobni hozirdan boshlaymiz (yangi token 24 soatdan oldin yangilanmaydi).
            self._save_state(self.token, time.time() - (REFRESH_EVERY_DAYS - 1) * 86400)
            return
        try:
            r = requests.get("https://graph.instagram.com/refresh_access_token",
                             params={"grant_type": "ig_refresh_token", "access_token": self.token}, timeout=30)
            data = r.json()
            if data.get("access_token"):
                self.token = data["access_token"]
                self._save_state(self.token, time.time())
                print(f"🔁 Instagram Graph token yangilandi ({int(data.get('expires_in', 0)) // 86400} kun amal qiladi)", flush=True)
            else:
                print(f"⚠️ Instagram Graph token yangilanmadi: {str(data)[:200]}", flush=True)
        except Exception as e:
            print(f"⚠️ Instagram Graph token yangilashda xato: {e}", flush=True)

    def _save_state(self, token, refreshed_at):
        self.state = {"token": token, "source_token": self.config_token, "refreshed_at": refreshed_at}
        os.makedirs(os.path.dirname(self.state_path), exist_ok=True)
        tmp = self.state_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.state, f)
        os.replace(tmp, self.state_path)
        try:
            os.chmod(self.state_path, 0o600)
        except Exception:
            pass

    # ---------- akkaunt ----------
    def resolve_user(self) -> dict:
        """IG akkaunt ID va username'ini qaytaradi."""
        if self.host.startswith("https://graph.instagram.com"):
            me = self._call("GET", "me", fields="user_id,username,account_type")
            self.ig_user_id = self.ig_user_id or str(me.get("user_id") or me.get("id"))
            return {"id": self.ig_user_id, "username": me.get("username"), "type": me.get("account_type")}
        if not self.ig_user_id:
            pages = self._call("GET", "me/accounts", fields="name,instagram_business_account{id,username}")
            for p in pages.get("data", []):
                iba = p.get("instagram_business_account")
                if iba:
                    self.ig_user_id = iba["id"]
                    break
            if not self.ig_user_id:
                raise GraphAPIError("Tokenga ulangan FB sahifada Instagram Business akkaunt topilmadi")
        info = self._call("GET", self.ig_user_id, fields="id,username")
        return {"id": info["id"], "username": info.get("username"), "type": "BUSINESS"}

    # ---------- yuklash ----------
    def upload_reel(self, video_path: str, caption: str, thumb_path: str = "") -> str | None:
        if not self.configured:
            print("⚠️ Instagram Graph token sozlanmagan", flush=True)
            return None
        try:
            self.maybe_refresh_token()
            if not self.ig_user_id:
                self.resolve_user()
            size = os.path.getsize(video_path)
            print(f"📤 [Graph API] Reels konteyneri yaratilmoqda ({size / 1e6:.1f} MB)...", flush=True)
            cont = self._call("POST", f"{self.ig_user_id}/media", media_type="REELS", upload_type="resumable",
                              caption=(caption or "")[:2200], share_to_feed="true")
            cid = cont["id"]
            upload_uri = cont.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{API_VERSION}/{cid}"
            with open(video_path, "rb") as f:
                r = requests.post(upload_uri, data=f, timeout=600, headers={
                    "Authorization": f"OAuth {self.token}", "offset": "0", "file_size": str(size)})
            if r.status_code >= 400:
                raise GraphAPIError(f"Video yuborilmadi: HTTP {r.status_code} {r.text[:300]}")

            # Instagram videoni qayta ishlaguncha kutish (odatda 30 s - 3 daqiqa)
            status = ""
            for _ in range(60):
                time.sleep(10)
                st = self._call("GET", cid, fields="status_code,status")
                status = st.get("status_code", "")
                if status == "FINISHED":
                    break
                if status in ("ERROR", "EXPIRED"):
                    raise GraphAPIError(f"Instagram videoni qabul qilmadi: {st.get('status')}")
            if status != "FINISHED":
                raise GraphAPIError(f"Video 10 daqiqada qayta ishlanmadi (status={status})")

            pub = self._call("POST", f"{self.ig_user_id}/media_publish", creation_id=cid)
            media_id = pub.get("id")
            print(f"🎉 [Graph API] Reels nashr etildi! (Media ID: {media_id})", flush=True)
            return str(media_id)
        except Exception as e:
            print(f"⚠️ [Graph API] Reels yuklash xatosi: {e}", flush=True)
            self.last_error = str(e)
            return None


if __name__ == "__main__":
    if sys.stdout.encoding != "utf-8":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    up = InstagramGraphUploader()
    if not up.configured:
        sys.exit("❌ config.json da koinot_instagram.graph_access_token yo'q")
    try:
        u = up.resolve_user()
        print(f"✅ Token ishlayapti: @{u['username']} (id {u['id']}, {u['type']}, {up.host.split('/')[2]})")
        lim = up._call("GET", f"{u['id']}/content_publishing_limit", fields="quota_usage,config")
        print(f"   Kunlik nashr limiti: {lim.get('data', [{}])[0]}")
    except Exception as e:
        sys.exit(f"❌ Token ishlamadi: {e}")
