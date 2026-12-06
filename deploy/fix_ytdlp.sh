#!/usr/bin/env bash
# 2026-12-06: Koinot navbati bo'sh - serverda YouTube videolari yuklanmayapti ("Requested format is not available").
# Sabab: serverda Python 3.10. yt-dlp >= 2026.11.23 va yt-dlp-ejs Python 3.11+ talab qiladi, shuning uchun pip
# yt-dlp'ni 2026.10.21 da qoldiradi va u YouTube'ning yangi JS tekshiruvini yecha olmaydi.
# Yechim: o'z Python'i bilan keladigan MUSTAQIL yt-dlp binary -> ~/Zanjir-loyiha/bin/yt-dlp (venv/systemd'ga tegilmaydi).
# Sinov o'tmasa - hammasi eski holatga qaytadi, scheduler qayta ishga tushirilmaydi.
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

echo "==> 3/5 Mustaqil yt-dlp binary yuklab olinmoqda (rasmiy GitHub release)"
$SSH "$HOST" 'cd ~/Zanjir-loyiha && mkdir -p bin \
  && curl -fsSL -o bin/yt-dlp.new https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_linux \
  && chmod +x bin/yt-dlp.new && bin/yt-dlp.new --version >/dev/null && mv bin/yt-dlp.new bin/yt-dlp \
  && echo "    yt-dlp: $(bin/yt-dlp --version)" \
  && echo "    deno (venv): $(./venv/bin/deno --version 2>/dev/null | head -1)" \
  && echo "    deno (tizim): $(/usr/local/bin/deno --version 2>/dev/null | head -1)"'

echo "==> 4/5 Sinov: avval rad etilgan manba videosini yuklab ko'rish"
if ! $SSH "$HOST" 'cd ~/Zanjir-loyiha && ./venv/bin/python - <<"EOF"
import subprocess, os, sys
import modules.scheduler  # import buzilmaganini ham tekshiradi
from modules.ytdlp import cmd, js_runtime
c = cmd("-q", "--no-warnings", "-f", "bestvideo[ext=mp4][vcodec^=avc1]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "--merge-output-format", "mp4", "-o", "/tmp/ytdlp_test.mp4", "https://www.youtube.com/shorts/V9wqhobkC-M")
print("    binary:", c[0], "| runtime:", js_runtime() or "YOQ", "| cookies:", "--cookies" in c)
out = "/tmp/ytdlp_test.mp4"
if os.path.exists(out): os.remove(out)
r = subprocess.run(c, capture_output=True, text=True, timeout=300)
ok = os.path.exists(out) and os.path.getsize(out) > 100_000
print("    natija:", "✅ yuklandi" if ok else "❌ yuklanmadi", (r.stderr or "").strip()[-300:])
if not ok:
    # Diagnostika: video formatlar bormi va yt-dlp JS tekshiruvi haqida nima deydi
    v = subprocess.run(cmd("-v", "-F", "https://www.youtube.com/shorts/V9wqhobkC-M"), capture_output=True, text=True, timeout=300)
    lines = (v.stdout + v.stderr).splitlines()
    print("    video formatlar soni:", sum(1 for l in lines if "video only" in l or "avc1" in l))
    for l in lines:
        if any(k in l for k in ("JS", "jsc", "EJS", "challenge", "WARNING", "ERROR", "Sign in", "runtime")):
            print("     |", l[:220])
else:
    os.remove(out)
sys.exit(0 if ok else 1)
EOF'; then
  echo "    ❌ Sinov o'tmadi - eski holat qaytarilmoqda (scheduler qayta ishga tushirilmaydi)"
  $SSH "$HOST" "cd ~/Zanjir-loyiha && cp -p modules/ytdlp.py.$TAG modules/ytdlp.py && rm -f bin/yt-dlp"
  exit 1
fi

echo "==> 5/5 Scheduler qayta ishga tushirilmoqda (ishga tushganda navbatni darhol to'ldiradi)"
$SSH "$HOST" 'sudo systemctl restart zanjir-scheduler zanjir-telegram-bot && sleep 5 && systemctl is-active zanjir-scheduler zanjir-telegram-bot'

echo
echo "✅ Tayyor. Navbat to'lishini kuzatish (5-10 daqiqadan keyin):"
echo "   $SSH $HOST 'grep -aE \"Koinot|koinot|navbat\" ~/Zanjir-loyiha/logs/scheduler.log | tail -20'"
