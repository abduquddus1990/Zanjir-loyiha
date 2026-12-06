#!/usr/bin/env bash
# 2026-12-06: Koinot navbati bo'sh - serverda YouTube videolari yuklanmayapti.
# Sabab: yt-dlp'da JS runtime (deno) yo'q -> YouTube faqat audio beradi -> "Video yuklab olinmadi".
# Faqat modules/ytdlp.py almashtiriladi + venv'ga deno va yangi yt-dlp o'rnatiladi. Sinov o'tmasa - eski holatga qaytadi.
#
# Ishlatilishi (Git Bash):
#   cd /c/Zanjir-loyiha && bash deploy/fix_ytdlp.sh /c/Users/Surface/Downloads/ssh-key-2026-10-30.key 2>&1 | tee fix_ytdlp.txt
set -euo pipefail

KEY="${1:?SSH kalit fayli berilmadi}"
HOST="${2:-ubuntu@139.185.57.0}"
LOCAL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SSH="ssh -i $KEY -o StrictHostKeyChecking=accept-new"
SCP="scp -q -i $KEY -o StrictHostKeyChecking=accept-new"
TAG="bak-20261206"

echo "==> 1/5 Zaxira nusxa"
$SSH "$HOST" "cd ~/Zanjir-loyiha && [ -f modules/ytdlp.py.$TAG ] || cp -p modules/ytdlp.py modules/ytdlp.py.$TAG; echo '    ok'"

echo "==> 2/5 modules/ytdlp.py yuborilmoqda"
$SCP "$LOCAL_DIR/modules/ytdlp.py" "$HOST:Zanjir-loyiha/modules/ytdlp.py"

echo "==> 3/5 deno + yangi yt-dlp (venv ichiga, sudo kerak emas)"
$SSH "$HOST" 'cd ~/Zanjir-loyiha && ./venv/bin/pip install -q -U deno "yt-dlp[default]" yt-dlp-ejs 2>&1 | grep -v -i notice | tail -3
  ./venv/bin/deno --version | head -1; ./venv/bin/python -m yt_dlp --version'

echo "==> 4/5 Sinov: rad etilgan manba videosini yuklab ko'rish"
if ! $SSH "$HOST" 'cd ~/Zanjir-loyiha && ./venv/bin/python - <<"EOF"
import subprocess, os, sys
import modules.scheduler  # import buzilmaganini ham tekshiradi
from modules.ytdlp import cmd, js_runtime
print("    runtime:", js_runtime() or "YOQ")
out = "/tmp/ytdlp_test.mp4"
if os.path.exists(out): os.remove(out)
r = subprocess.run(cmd("-q", "--no-warnings", "-f", "bestvideo[ext=mp4][vcodec^=avc1]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                       "--merge-output-format", "mp4", "-o", out, "https://www.youtube.com/shorts/V9wqhobkC-M"),
                   capture_output=True, text=True, timeout=300)
ok = os.path.exists(out) and os.path.getsize(out) > 100_000
print("    natija:", "✅ yuklandi" if ok else "❌ yuklanmadi", (r.stderr or "").strip()[-400:])
if ok: os.remove(out)
sys.exit(0 if ok else 1)
EOF'; then
  echo "    ❌ Sinov o'tmadi - eski ytdlp.py qaytarilmoqda (scheduler qayta ishga tushirilmaydi)"
  $SSH "$HOST" "cd ~/Zanjir-loyiha && cp -p modules/ytdlp.py.$TAG modules/ytdlp.py"
  exit 1
fi

echo "==> 5/5 Scheduler qayta ishga tushirilmoqda (ishga tushganda navbatni darhol to'ldiradi)"
$SSH "$HOST" 'sudo systemctl restart zanjir-scheduler zanjir-telegram-bot && sleep 5 && systemctl is-active zanjir-scheduler zanjir-telegram-bot'

echo
echo "✅ Tayyor. Navbat to'lishini kuzatish (bir necha daqiqadan keyin):"
echo "   $SSH $HOST 'grep -aE \"Koinot|koinot|navbat\" ~/Zanjir-loyiha/logs/scheduler.log | tail -20'"
