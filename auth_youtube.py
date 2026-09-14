import os
import sys
import pickle
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

base_dir = r"C:\Zanjir-loyiha"
client_secrets_file = os.path.join(base_dir, "client_secret.json")
token_pickle = os.path.join(base_dir, "token.pickle")

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube"
]

print("=" * 60)
print("🔑 YOUTUBE OAUTH AVTORIZATSIYA (YANGILASH)")
print("=" * 60)
print("Brauzerda Google hisobingiz bilan kirish oynasi ochilmoqda...")
print("Iltimos, o'z kanalingiz bog'langan Google hisobni tanlang va 'Allow' / 'Continue' ni bosing.\n")

flow = InstalledAppFlow.from_client_secrets_file(client_secrets_file, SCOPES)
creds = flow.run_local_server(port=0)

with open(token_pickle, "wb") as token:
    pickle.dump(creds, token)

print("\n✅ YANGI TOKEN TAYYOR BO'LDI VA SAQLANDI: token.pickle")

youtube = build("youtube", "v3", credentials=creds)
req = youtube.channels().list(mine=True, part="snippet,statistics")
res = req.execute()
items = res.get("items", [])
if items:
    ch = items[0]
    print(f"🎉 Kanal muvaffaqiyatli ulandi: {ch['snippet']['title']} (Subscribers: {ch['statistics'].get('subscriberCount', 'Yashirin')})")
