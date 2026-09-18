"""Facebook Page tokenini sozlash (bir marta bajariladi).

Nima qiladi:
  1. Siz bergan foydalanuvchi tokenini uzoq muddatli (~60 kun) tokenga almashtiradi;
  2. `/me/accounts` orqali sizning sahifalaringizni topadi va config.json dagi `facebook_page`ga mosini tanlaydi;
  3. Sahifa ID va sahifa tokenini config.json ga yozadi (sahifa tokeni odatda muddatsiz bo'ladi);
  4. Yozgandan keyin tokenni tekshirib ko'radi.

Token qayerdan olinadi (bir marta, brauzerda):
  1. https://developers.facebook.com/apps - "Create App" -> "Business" turini tanlang;
  2. Ilovaga "Facebook Login" mahsulotini qo'shing;
  3. https://developers.facebook.com/tools/explorer - ilovangizni tanlang;
  4. "Permissions" ga qo'shing: pages_show_list, pages_read_engagement, pages_manage_posts,
     publish_video (Reels uchun);
  5. "Generate Access Token" -> sahifangizga ruxsat bering -> tokenni nusxalang.

Ishlatilishi:
    python setup_facebook.py <user_access_token>
    python setup_facebook.py <user_access_token> --app-id <id> --app-secret <secret>   # uzoq muddatli token uchun
"""
import argparse
import json
import os
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

GRAPH = "https://graph.facebook.com/v21.0"
CONFIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")


def load_config() -> dict:
    with open(CONFIG, "r", encoding="utf-8") as f:
        return json.load(f)


def save_config(cfg: dict) -> None:
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("user_token")
    ap.add_argument("--app-id", default="")
    ap.add_argument("--app-secret", default="")
    ap.add_argument("--page", default="", help="Sahifa nomi yoki ID (bir nechta sahifa bo'lsa)")
    args = ap.parse_args()

    cfg = load_config()
    token = args.user_token.strip()

    # 1. Uzoq muddatli foydalanuvchi tokeni (app-id/secret berilgan bo'lsa)
    if args.app_id and args.app_secret:
        r = requests.get(f"{GRAPH}/oauth/access_token", params={
            "grant_type": "fb_exchange_token", "client_id": args.app_id,
            "client_secret": args.app_secret, "fb_exchange_token": token}, timeout=60).json()
        if r.get("access_token"):
            token = r["access_token"]
            print("✅ Uzoq muddatli foydalanuvchi tokeni olindi (~60 kun)")
        else:
            print(f"⚠️ Almashtirib bo'lmadi: {r.get('error', {}).get('message')}")

    # 2. Sahifalar ro'yxati
    r = requests.get(f"{GRAPH}/me/accounts",
                     params={"fields": "id,name,access_token,tasks", "access_token": token}, timeout=60).json()
    if r.get("error"):
        print(f"❌ Xatolik: {r['error'].get('message')}")
        print("   Token muddati o'tgan yoki ruxsatlar (pages_show_list, pages_manage_posts) berilmagan.")
        return 1

    pages = r.get("data", [])
    if not pages:
        print("❌ Bu token orqali boshqariladigan sahifa topilmadi.")
        return 1

    print(f"🔎 Topilgan sahifalar ({len(pages)} ta):")
    for p in pages:
        print(f"   - {p['name']} (ID: {p['id']})")

    wanted = (args.page or cfg.get("facebook_page", "")).lower()
    chosen = None
    for p in pages:
        if wanted and (p["name"].lower() in wanted or p["id"] in wanted or wanted.endswith(p["name"].lower().replace(" ", ""))):
            chosen = p
            break
    chosen = chosen or pages[0]

    cfg["facebook_page_id"] = chosen["id"]
    cfg["facebook_page_token"] = chosen["access_token"]
    save_config(cfg)
    print(f"💾 config.json ga yozildi: {chosen['name']} (ID: {chosen['id']})")

    from modules.facebook_uploader import FacebookPageUploader
    ok = FacebookPageUploader().check()
    if ok:
        print("🎉 Facebook tayyor - scheduler keyingi seansdan boshlab sahifaga ham joylay boshlaydi.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
