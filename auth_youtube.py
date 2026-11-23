import os
import sys
import pickle
import subprocess
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

base_dir = r"C:\Zanjir-loyiha"
client_secrets_file = os.path.join(base_dir, "client_secret.json")
token_pickle = os.path.join(base_dir, "token.pickle")
key_path = r"C:\Users\Surface\Downloads\ssh-key-2026-08-19.key"

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube"
]

def sync_to_vps():
    if not os.path.exists(key_path) or not os.path.exists(token_pickle):
        print(f"⚠️ VPS kaliti yoki token fayli topilmadi: {key_path}")
        return
    print("\n🚀 Token VPS ga nusxalanmoqda...", flush=True)
    cmd_scp = [
        "scp", "-i", key_path, "-o", "StrictHostKeyChecking=no",
        token_pickle, "ubuntu@193.123.67.7:/home/ubuntu/Zanjir-loyiha/token.pickle"
    ]
    res = subprocess.run(cmd_scp, capture_output=True, text=True)
    if res.returncode == 0:
        print("✅ token.pickle VPS ga muvaffaqiyatli yuklandi!", flush=True)
    else:
        print(f"⚠️ Tokenni VPS ga yuklashda xatolik: {res.stderr}", flush=True)

print("=" * 60)
print("🔑 YOUTUBE OAUTH AVTORIZATSIYA (RETROFOOTBALL)")
print("=" * 60)
print("Brauzerda Google hisobingiz bilan kirish oynasi ochilmoqda...")
print("Iltimos, o'z kanalingiz bog'langan Google hisobni tanlang va 'Allow' / 'Continue' ni bosing.\n")

flow = InstalledAppFlow.from_client_secrets_file(client_secrets_file, SCOPES)
creds = flow.run_local_server(port=0)

with open(token_pickle, "wb") as token:
    pickle.dump(creds, token)

print("\n✅ YANGI TOKEN TAYYOR BO'LDI VA SAQLANDI: token.pickle")

try:
    youtube = build("youtube", "v3", credentials=creds)
    req = youtube.channels().list(mine=True, part="snippet,statistics")
    res = req.execute()
    items = res.get("items", [])
    if items:
        ch = items[0]
        print(f"🎉 Kanal muvaffaqiyatli ulandi: {ch['snippet']['title']} (Subscribers: {ch['statistics'].get('subscriberCount', 'Yashirin')})")
except Exception as e:
    print(f"Kanal ma'lumotlarini olishda xatolik: {e}")

sync_to_vps()

