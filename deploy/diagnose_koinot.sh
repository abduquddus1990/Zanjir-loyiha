#!/usr/bin/env bash
# Koinot Sari videolari nega adminga (@YoutubeZanjirBot) kelmayotganini aniqlash. FAQAT O'QIYDI - hech narsani o'zgartirmaydi.
#
# Ishlatilishi (Git Bash):
#   cd /c/Zanjir-loyiha && bash deploy/diagnose_koinot.sh /c/Users/Surface/Downloads/ssh-key-2026-10-30.key > koinot_diag.txt 2>&1
set -uo pipefail
KEY="${1:?SSH kalit fayli berilmadi}"
HOST="${2:-ubuntu@193.123.67.7}"

ssh -i "$KEY" -o StrictHostKeyChecking=accept-new "$HOST" 'bash -s' <<'EOF'
cd ~/Zanjir-loyiha || exit 1
echo "### Server";      date; uname -m; free -h | sed -n 2p; df -h ~ | tail -1
echo "### Kod";         git log --oneline -1 2>/dev/null; ls -la modules/koinot_pipeline.py modules/voice_strip.py 2>&1
echo "### Xizmatlar";   systemctl is-active zanjir-scheduler zanjir-telegram-bot
systemctl show zanjir-scheduler -p NRestarts -p ActiveEnterTimestamp
echo "### OOM (RAM yetmay o'ldirilgan jarayonlar)"
journalctl -k --since "7 days ago" --no-pager 2>/dev/null | grep -iE "out of memory|oom-kill|killed process" | tail -5
echo "### torch/demucs"; ./venv/bin/python -c "import torch, demucs; print(torch.__version__, demucs.__version__)" 2>&1 | tail -1
echo "### Boshqaruv bayroqlari"; cat data/bot_controls.json; echo
echo "### Jadval";      ./venv/bin/python -c "import json;c=json.load(open('config.json'));print('koinot_schedule', c.get('koinot_schedule'))"
echo "### Navbat (koinot_posts)"
./venv/bin/python - <<'PY'
import sqlite3
c = sqlite3.connect("data/koinot_queue.db")
print(c.execute("SELECT status, COUNT(*) FROM koinot_posts GROUP BY status").fetchall())
for r in c.execute("SELECT id, status, scheduled_for, uploaded_at, video_title FROM koinot_posts ORDER BY id DESC LIMIT 6"):
    print(r)
PY
echo "### Qayta render jarayoni"; pgrep -af rerender_koinot || echo "(ishlamayapti)"
tail -n 5 logs/rerender_koinot_voice.log 2>/dev/null
echo "### Scheduler jurnali (koinot, so'nggi 40)"
grep -aE "koinot|Koinot|Adminga|Diktor|OOM|Traceback|Error|ISHGA TUSHDI" logs/scheduler.log | tail -n 40
EOF
