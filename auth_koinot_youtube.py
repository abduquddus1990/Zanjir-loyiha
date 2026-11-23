"""@koinot_sari YouTube kanali uchun bir martalik OAuth avtorizatsiya.

Ishlatilishi (shu noutbukda, brauzer ochiladi):
    python auth_koinot_youtube.py

Google hisobingizga kirganingizda Koinot Sari kanalini tanlang.
Natija koinot_youtube_token.pickle fayliga saqlanadi va avtomatik VPS ga yuklanadi.
"""
import os
import sys

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
if sys.stderr.encoding != 'utf-8':
    try:
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

import pickle
import subprocess
import webbrowser
from google_auth_oauthlib.flow import InstalledAppFlow
import wsgiref.simple_server
from google_auth_oauthlib.flow import _RedirectWSGIApp, _WSGIRequestHandler

base_dir = r"C:\Zanjir-loyiha"
client_secrets_file = os.path.join(base_dir, "client_secret.json")
token_pickle = os.path.join(base_dir, "koinot_youtube_token.pickle")
key_path = r"C:\Users\Surface\Downloads\ssh-key-2026-08-19.key"

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
]


def sync_to_vps():
    if not os.path.exists(key_path) or not os.path.exists(token_pickle):
        print(f"⚠️ VPS kaliti yoki token fayli topilmadi: {key_path}")
        return
    print("\n🚀 Token VPS ga nusxalanmoqda...", flush=True)
    cmd_scp = [
        "scp", "-i", key_path, "-o", "StrictHostKeyChecking=no",
        token_pickle, "ubuntu@193.123.67.7:/home/ubuntu/Zanjir-loyiha/koinot_youtube_token.pickle"
    ]
    try:
        res = subprocess.run(cmd_scp, capture_output=True, text=True, timeout=10)
    except Exception as e:
        print(f"⚠️ VPS ga ulanish vaqti tugadi (server o'chiq bo'lishi mumkin): {e}", flush=True)
        return
    if res.returncode == 0:
        print("✅ koinot_youtube_token.pickle VPS ga muvaffaqiyatli yuklandi!", flush=True)
        remote_py = (
            "import json; "
            "p = '/home/ubuntu/Zanjir-loyiha/data/bot_controls.json'; "
            "d = json.load(open(p)); "
            "d['koinot_youtube_enabled'] = True; "
            "json.dump(d, open(p, 'w'), indent=2)"
        )
        cmd_ssh = [
            "ssh", "-i", key_path, "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=5",
            "ubuntu@193.123.67.7",
            f"python3 -c \"{remote_py}\" && sudo systemctl restart zanjir-scheduler.service"
        ]
        try:
            sub_res = subprocess.run(cmd_ssh, capture_output=True, text=True, timeout=10)
            if sub_res.returncode == 0:
                print("🎉 VPS da koinot_youtube_enabled=True yoqildi va zanjir-scheduler qayta ishga tushirildi!", flush=True)
            else:
                print(f"⚠️ VPS sozlamasini yangilashda xatolik: {sub_res.stderr}", flush=True)
        except Exception as e:
            print(f"⚠️ VPS ga ulanishda xatolik: {e}", flush=True)
    else:
        print(f"⚠️ Tokenni VPS ga yuklashda xatolik: {res.stderr}", flush=True)


def authenticate_koinot_youtube():
    flow = InstalledAppFlow.from_client_secrets_file(client_secrets_file, SCOPES)

    port = 8085
    host = "localhost"
    flow.redirect_uri = f"http://{host}:{port}/"

    auth_url, _ = flow.authorization_url(prompt="consent", access_type="offline")

    success_html = """
    <html>
    <head><title>Koinot Sari YouTube Avtorizatsiya Muvaffaqiyatli</title></head>
    <body style="font-family: Arial, sans-serif; text-align: center; padding-top: 50px;">
        <h1 style="color: #27ae60;">Avtorizatsiya muvaffaqiyatli yakunlandi!</h1>
        <p style="font-size: 18px;">Ushbu sahifani yopishingiz mumkin. Token avtomatik serverga yuklanadi.</p>
    </body>
    </html>
    """
    wsgi_app = _RedirectWSGIApp(success_html)
    local_server = wsgiref.simple_server.make_server(host, port, wsgi_app, handler_class=_WSGIRequestHandler)

    print("=" * 70, flush=True)
    print("KOINOT SARI YOUTUBE AVTORIZATSIYA HAVOLASI:", flush=True)
    print(auth_url, flush=True)
    print("=" * 70, flush=True)
    print("Google hisobingizga kiring va aynan 'Koinot Sari' kanalini tanlang.", flush=True)
    print("Brauzer ochilmoqda...", flush=True)
    try:
        webbrowser.open(auth_url, new=1, autoraise=True)
    except Exception as e:
        print(f"Brauzerni avtomatik ochib bo'lmadi: {e}", flush=True)

    print(f"Google ruxsatini kutmoqda (localhost:{port})...", flush=True)
    while not wsgi_app.last_request_uri or "code=" not in wsgi_app.last_request_uri:
        local_server.handle_request()

    authorization_response = wsgi_app.last_request_uri.replace("http://", "https://")
    local_server.server_close()

    print("Token yuklab olinmoqda...", flush=True)
    flow.fetch_token(authorization_response=authorization_response)
    creds = flow.credentials

    with open(token_pickle, "wb") as token:
        pickle.dump(creds, token)
    print(f"SUCCESS_TOKEN_SAVED: {token_pickle}", flush=True)

    try:
        from googleapiclient.discovery import build

        youtube = build("youtube", "v3", credentials=creds)
        res = youtube.channels().list(mine=True, part="snippet,statistics").execute()
        items = res.get("items", [])
        if items:
            ch = items[0]
            print(f"🎉 Ulangan kanal: {ch['snippet']['title']} (ID: {ch['id']})", flush=True)
    except Exception as e:
        print(f"Kanal ma'lumotlarini olishda xatolik: {e}", flush=True)

    sync_to_vps()
    return True


if __name__ == "__main__":
    authenticate_koinot_youtube()
