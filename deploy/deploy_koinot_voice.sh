#!/usr/bin/env bash
# 2026-12-01: Koinot Sari videolaridan inglizcha diktor ovozini olib tashlash (Demucs) - VPS'ga yuklash.
#   1) bo'sh joy/RAM tekshiruvi; 2) zaxira nusxa; 3) kod; 4) torch (CPU) + demucs o'rnatish;
#   5) serverda haqiqiy sinov; 6) xizmatlarni qayta ishga tushirish; 7) navbatdagi videolarni qayta render (fonda).
#
# Ishlatilishi (Git Bash / MINGW64 oynasida):
#   cd /c/Zanjir-loyiha && bash deploy/deploy_koinot_voice.sh /c/Users/Surface/Downloads/ssh-key-2026-10-30.key
set -euo pipefail

KEY="${1:?SSH kalit fayli berilmadi}"
HOST="${2:-ubuntu@193.123.67.7}"
LOCAL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SSH="ssh -i $KEY -o StrictHostKeyChecking=accept-new"
SCP="scp -q -i $KEY -o StrictHostKeyChecking=accept-new"
TAG="bak-20261201"
CHANGED="modules/koinot_pipeline.py modules/scheduler.py modules/voice_strip.py deploy/rerender_koinot_queue.py requirements.txt"

echo "==> 1/7 Server resurslari"
$SSH "$HOST" 'uname -m; free -h | sed -n 2p; df -h ~ | tail -1
  avail=$(df --output=avail -k ~ | tail -1)
  [ "$avail" -gt 2500000 ] || { echo "❌ Bo'"'"'sh joy 2.5 GB dan kam - to'"'"'xtatildi"; exit 1; }'

echo "==> 2/7 Zaxira nusxa (.$TAG)"
$SSH "$HOST" "cd ~/Zanjir-loyiha && for f in $CHANGED; do [ -f \"\$f\" ] || continue; [ -f \"\$f.$TAG\" ] || cp -p \"\$f\" \"\$f.$TAG\"; done && echo '    ok'"

echo "==> 3/7 Kod yuborilmoqda"
for f in $CHANGED; do
  $SCP "$LOCAL_DIR/$f" "$HOST:Zanjir-loyiha/$f"
  echo "    + $f"
done

echo "==> 4/7 torch (CPU) + demucs o'rnatilmoqda (bir necha daqiqa)"
$SSH "$HOST" 'cd ~/Zanjir-loyiha && ./venv/bin/pip install -q torch torchaudio --index-url https://download.pytorch.org/whl/cpu \
  && ./venv/bin/pip install -q demucs soundfile \
  && ./venv/bin/python -c "import torch, demucs; print(\"    torch\", torch.__version__, \"| demucs\", demucs.__version__)"'

echo "==> 5/7 Serverda sinov: oxirgi manba videodan ovozni ajratish (model ham shu yerda yuklanadi)"
$SSH "$HOST" 'cd ~/Zanjir-loyiha && ./venv/bin/python - <<"EOF"
import glob, os, time
from modules.koinot_pipeline import KoinotPipeline
p = KoinotPipeline()
raws = sorted(glob.glob(os.path.join(p.downloads_dir, "raw_*.mp4")), key=os.path.getmtime)
raws = [r for r in raws if p.has_audio(r)]
if not raws:
    print("    (audioli manba video topilmadi - sinov o'\''tkazib yuborildi)")
else:
    vid = os.path.basename(raws[-1])[4:-4]
    t = time.time()
    out = p.strip_voice(raws[-1], vid)
    if not out:
        raise SystemExit("❌ Demucs serverda ishlamadi - yuqoridagi xatoni ko'\''ring")
    print(f"    ✅ {vid}: {time.time() - t:.0f}s")
EOF'

echo "==> 6/7 Xizmatlar qayta ishga tushirilmoqda"
$SSH "$HOST" 'sudo systemctl restart zanjir-scheduler zanjir-telegram-bot && sleep 6 && systemctl is-active zanjir-scheduler zanjir-telegram-bot'

echo "==> 7/7 Navbatdagi koinot videolari diktorsiz qayta render qilinmoqda (fonda)"
$SSH "$HOST" 'cd ~/Zanjir-loyiha && mkdir -p logs && nohup ./venv/bin/python deploy/rerender_koinot_queue.py > logs/rerender_koinot_voice.log 2>&1 &
  sleep 3; head -n 5 logs/rerender_koinot_voice.log'

echo
echo "✅ Tayyor. Qayta render jurnali:"
echo "   $SSH $HOST 'grep -E \"^---|✅|❌|🔇|🎵|NATIJA\" ~/Zanjir-loyiha/logs/rerender_koinot_voice.log'"
echo "Orqaga qaytarish:"
echo "   $SSH $HOST 'cd ~/Zanjir-loyiha && for f in $CHANGED; do cp \$f.$TAG \$f; done && sudo systemctl restart zanjir-scheduler zanjir-telegram-bot'"
