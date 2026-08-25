import os
import sys
import pickle
import webbrowser
from google_auth_oauthlib.flow import InstalledAppFlow

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

project_dir = os.path.dirname(os.path.abspath(__file__))
if project_dir:
    os.chdir(project_dir)

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube"
]

def main():
    client_secret_file = "client_secret.json"
    token_file = "token.pickle"

    if not os.path.exists(client_secret_file):
        print(f"❌ {client_secret_file} topilmadi!")
        return

    print("=" * 70, flush=True)
    print("🔑 YOUTUBE DATA API - AVTORIZATSIYA (LOGIN)", flush=True)
    print("=" * 70, flush=True)

    flow = InstalledAppFlow.from_client_secrets_file(client_secret_file, SCOPES)
    
    print("🌐 Brauzerda avtorizatsiya oynasi ochilmoqda...", flush=True)
    creds = flow.run_local_server(port=0, open_browser=True, prompt="consent", access_type="offline")

    with open(token_file, "wb") as f:
        pickle.dump(creds, f)

    print("\n" + "=" * 70, flush=True)
    print("🎉 TABRIKLAYMIZ! YouTube kanalingiz muvaffaqiyatli ulandi!", flush=True)
    print(f"📁 Sessiya tokeni saqlandi: {token_file}", flush=True)
    print("🚀 Endi barcha videolar avtomatik ravishda YouTube kanalingizga yuklanadi!", flush=True)
    print("=" * 70, flush=True)

if __name__ == "__main__":
    main()
