import os
import sys
import pickle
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
    flow = InstalledAppFlow.from_client_secrets_file(
        "client_secret.json",
        SCOPES,
        redirect_uri="http://localhost:8080/"
    )
    auth_url, _ = flow.authorization_url(prompt="consent", access_type="offline")

    print("=" * 70, flush=True)
    print("🔑 YOUTUBE DATA API - AVTORIZATSIYA (LOGIN)", flush=True)
    print("=" * 70, flush=True)
    print("\n👉 Yangi havola: Quyidagini brauzerda oching va ruxsat bering:", flush=True)
    print(auth_url, flush=True)
    print("\n" + "=" * 70, flush=True)
    print("Brauzer localhost:8080 ga o'tgach, qatordagi to'liq manzilni yoki kodni shu yerga kiriting:", flush=True)

    code_input = input().strip()
    if "code=" in code_input:
        import urllib.parse
        parsed = urllib.parse.urlparse(code_input)
        params = urllib.parse.parse_qs(parsed.query)
        code = params.get("code", [code_input])[0]
    else:
        code = code_input

    flow.fetch_token(code=code)
    creds = flow.credentials

    with open("token.pickle", "wb") as f:
        pickle.dump(creds, f)

    print("\n🎉 TABRIKLAYMIZ! YouTube kanalingiz muvaffaqiyatli ulandi!", flush=True)
    print("📁 Sessiya token.pickle faylida saqlandi.", flush=True)

if __name__ == "__main__":
    main()
