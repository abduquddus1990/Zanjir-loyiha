import os
import sys
import pickle
import urllib.parse
from google_auth_oauthlib.flow import InstalledAppFlow

# Windows UTF-8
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

def save_code(input_str: str):
    client_secret_file = "client_secret.json"
    token_file = "token.pickle"

    input_str = input_str.strip()
    if not input_str:
        print("❌ Bo'sh qiymat kiritildi!")
        return False

    code = input_str
    # Agar to'liq URL bo'lsa
    if "code=" in input_str:
        parsed = urllib.parse.urlparse(input_str)
        params = urllib.parse.parse_qs(parsed.query)
        code = params.get("code", [input_str])[0]

    # Flow yaratish
    flow = InstalledAppFlow.from_client_secrets_file(
        client_secret_file,
        SCOPES,
        redirect_uri="http://localhost"
    )
    
    try:
        flow.fetch_token(code=code)
        creds = flow.credentials
        with open(token_file, "wb") as f:
            pickle.dump(creds, f)
        print("🎉 TABRIKLAYMIZ! Token muvaffaqiyatli saqlandi!")
        return True
    except Exception as e:
        # Loopback URL lar bilan sinab ko'rish
        for redirect_uri in ["http://localhost:8080/", "http://127.0.0.1:8080/", None]:
            try:
                flow = InstalledAppFlow.from_client_secrets_file(
                    client_secret_file,
                    SCOPES,
                    redirect_uri=redirect_uri
                )
                flow.fetch_token(code=code)
                with open(token_file, "wb") as f:
                    pickle.dump(flow.credentials, f)
                print("🎉 TABRIKLAYMIZ! Token muvaffaqiyatli saqlandi!")
                return True
            except Exception:
                pass
        print(f"⚠️ Token olishda xatolik: {e}")
        return False

if __name__ == "__main__":
    if len(sys.argv) > 1:
        save_code(sys.argv[1])
    else:
        val = input("Brauzerdagi manzilni (URL) kiriting: ").strip()
        save_code(val)
