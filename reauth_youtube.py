import os
import sys
import pickle
import subprocess
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube"
]

base_dir = r"C:\Zanjir-loyiha"
token_file = os.path.join(base_dir, "token.pickle")
secret_file = os.path.join(base_dir, "client_secret.json")

if os.path.exists(token_file):
    try:
        os.remove(token_file)
    except Exception:
        pass

print("🌐 Brauzerda Google hisobingiz bilan avtorizatsiyadan o'tish oynasi ochilmoqda...")
print("👉 Brauzerda @retrofootball_official ulangan Google hisobingizni tanlang va 'Continue' / 'Allow' tugmasini bosing.")

flow = InstalledAppFlow.from_client_secrets_file(secret_file, SCOPES)
creds = flow.run_local_server(port=0)

with open(token_file, "wb") as token:
    pickle.dump(creds, token)

print("✅ Yangi token.pickle muvaffaqiyatli saqlandi!")

# Serverga darhol yuklash
ssh_key = os.path.expandvars(r"$USERPROFILE\Downloads\ssh-key-2026-08-19.key")
scp_cmd = f'scp -i "{ssh_key}" "{token_file}" ubuntu@193.123.67.7:/home/ubuntu/Zanjir-loyiha/token.pickle'
print("📡 Yangi token serverga yuklanmoqda...")
subprocess.run(scp_cmd, shell=True)

restart_cmd = f'ssh -i "{ssh_key}" ubuntu@193.123.67.7 "sudo systemctl restart retrofootball"'
subprocess.run(restart_cmd, shell=True)
print("🎉 YouTube sessiyasi serverda to'liq tiklandi va yangilandi!")
