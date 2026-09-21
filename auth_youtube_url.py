import os
import sys
import pickle
import webbrowser
from google_auth_oauthlib.flow import InstalledAppFlow
import wsgiref.simple_server
from google_auth_oauthlib.flow import _RedirectWSGIApp, _WSGIRequestHandler

base_dir = r"C:\Zanjir-loyiha"
client_secrets_file = os.path.join(base_dir, "client_secret.json")
token_pickle = os.path.join(base_dir, "token.pickle")

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube"
]

def authenticate_youtube():
    flow = InstalledAppFlow.from_client_secrets_file(
        client_secrets_file,
        SCOPES
    )
    
    port = 8080
    host = "localhost"
    redirect_uri = f"http://{host}:{port}/"
    flow.redirect_uri = redirect_uri
    
    auth_url, _ = flow.authorization_url(
        prompt='consent',
        access_type='offline'
    )
    
    success_html = """
    <html>
    <head><title>YouTube Avtorizatsiya Muvaffaqiyatli</title></head>
    <body style="font-family: Arial, sans-serif; text-align: center; padding-top: 50px;">
        <h1 style="color: #27ae60;">Avtorizatsiya muvaffaqiyatli yakunlandi!</h1>
        <p style="font-size: 18px;">Ushbu sahifani yopishingiz mumkin. Bot YouTube yuklashlarini davom ettiradi.</p>
    </body>
    </html>
    """
    
    wsgi_app = _RedirectWSGIApp(success_html)
    local_server = wsgiref.simple_server.make_server(
        host,
        port,
        wsgi_app,
        handler_class=_WSGIRequestHandler,
    )
    
    print("=" * 70, flush=True)
    print("YOUTUBE AVTORIZATSIYA HAVOLASI:", flush=True)
    print(auth_url, flush=True)
    print("=" * 70, flush=True)
    print("Brauzer ochilmoqda...", flush=True)
    
    try:
        webbrowser.open(auth_url, new=1, autoraise=True)
    except Exception as e:
        print(f"Brauzerni avtomatik ochib bo'lmadi: {e}", flush=True)
        
    print("Google ruxsatini kutmoqda (localhost:8080)...", flush=True)
    
    # Wait for the actual authorization response containing 'code='
    while not wsgi_app.last_request_uri or "code=" not in wsgi_app.last_request_uri:
        local_server.handle_request()
        
    authorization_response = wsgi_app.last_request_uri.replace("http://", "https://")
    local_server.server_close()
    
    print("Token yuklab olinmoqda...", flush=True)
    flow.fetch_token(authorization_response=authorization_response)
    creds = flow.credentials
    
    with open(token_pickle, "wb") as token:
        pickle.dump(creds, token)
    koinot_pickle = os.path.join(base_dir, "koinot_youtube_token.pickle")
    with open(koinot_pickle, "wb") as token:
        pickle.dump(creds, token)
        
    print("SUCCESS_TOKEN_SAVED: token.pickle va koinot_youtube_token.pickle muvaffaqiyatli saqlandi!", flush=True)

    try:
        from googleapiclient.discovery import build
        youtube = build("youtube", "v3", credentials=creds)
        req = youtube.channels().list(mine=True, part="snippet,statistics")
        res = req.execute()
        items = res.get("items", [])
        if items:
            ch = items[0]
            print(f"🎉 Kanal muvaffaqiyatli ulandi: {ch['snippet']['title']} (ID: {ch['id']})", flush=True)
    except Exception as e:
        print(f"Kanal ma'lumotlarini olishda xatolik: {e}", flush=True)

    return True

if __name__ == "__main__":
    authenticate_youtube()
