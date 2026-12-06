#!/usr/bin/env bash
# 2026-12-06: Koinot Sari Instagram videolaridan inglizcha diktor ovozini olib tashlash - SERVERGA MOS (torch'siz).
# Asl audio umuman ishlatilmaydi, o'rniga music/licensed dagi Kevin MacLeod (CC BY) musiqasi, credit izohga qo'shiladi.
# Demucs 1 GB RAM'ga sig'maydi, shuning uchun o'rnatilmaydi.
#
#   1) zaxira nusxa (kod + navbat bazasi)   2) server va yangi kod farqi -> koinot_server_diff.txt
#   3) musiqa va kod yuboriladi             4) scheduler to'xtatilib, haqiqiy video bilan TO'LIQ sinov
#      (o'tmasa - hammasi eski holatga qaytadi)
#   5) navbatda turgan diktorli videolarning audiosi almashtiriladi   6) scheduler qayta ishga tushadi
#
# Ishlatilishi (Git Bash):
#   cd /c/Zanjir-loyiha && bash deploy/deploy_koinot_music.sh /c/Users/Surface/Downloads/ssh-key-2026-10-30.key 2>&1 | tee koinot_music.txt
set -euo pipefail

KEY="${1:?SSH kalit fayli berilmadi}"
HOST="${2:-ubuntu@139.185.57.0}"
LOCAL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SSH="ssh -i $KEY -o StrictHostKeyChecking=accept-new"
SCP="scp -q -i $KEY -o StrictHostKeyChecking=accept-new"
TAG="bak-20261206m"
TEST_URL="https://www.youtube.com/shorts/V9wqhobkC-M"

echo "==> 1/6 Zaxira nusxa"
$SSH "$HOST" "cd ~/Zanjir-loyiha && for f in modules/koinot_pipeline.py data/koinot_queue.db; do [ -f \"\$f.$TAG\" ] || cp -p \"\$f\" \"\$f.$TAG\"; done; echo '    ok'"

echo "==> 2/6 Server kodi bilan farq -> koinot_server_diff.txt"
$SCP "$HOST:Zanjir-loyiha/modules/koinot_pipeline.py.$TAG" "$LOCAL_DIR/koinot_pipeline.server.py"
diff -u "$LOCAL_DIR/koinot_pipeline.server.py" "$LOCAL_DIR/modules/koinot_pipeline.py" > "$LOCAL_DIR/koinot_server_diff.txt" || true
echo "    farq qatorlari: $(grep -c '^[-+][^-+]' "$LOCAL_DIR/koinot_server_diff.txt" || true)"

echo "==> 3/6 Musiqa va kod yuborilmoqda"
$SSH "$HOST" "mkdir -p ~/Zanjir-loyiha/music/licensed"
$SCP "$LOCAL_DIR"/music/licensed/* "$HOST:Zanjir-loyiha/music/licensed/"
for f in modules/koinot_pipeline.py modules/voice_strip.py deploy/koinot_music_tools.py; do
  $SCP "$LOCAL_DIR/$f" "$HOST:Zanjir-loyiha/$f"; echo "    + $f"
done

rollback() {
  echo "    ❌ Sinov o'tmadi - eski kod qaytarilmoqda"
  $SSH "$HOST" "cd ~/Zanjir-loyiha && cp -p modules/koinot_pipeline.py.$TAG modules/koinot_pipeline.py && sudo systemctl start zanjir-scheduler && systemctl is-active zanjir-scheduler"
  exit 1
}

echo "==> 4/6 Sinov: scheduler vaqtincha to'xtatiladi (RAM), haqiqiy video to'liq tayyorlanadi (5-15 daqiqa)"
$SSH "$HOST" "sudo systemctl stop zanjir-scheduler"
$SSH "$HOST" "cd ~/Zanjir-loyiha && ./venv/bin/python -c 'import modules.scheduler, telegram_admin_bot' \
  && timeout 1500 ./venv/bin/python deploy/koinot_music_tools.py test $TEST_URL 2>&1 | tail -n 25; exit \${PIPESTATUS[0]}" || rollback

echo "==> 5/6 Navbatdagi diktorli videolar: audio litsenziyali musiqaga almashtirilmoqda"
$SSH "$HOST" "cd ~/Zanjir-loyiha && ./venv/bin/python deploy/koinot_music_tools.py requeue"

echo "==> 6/6 Xizmatlar qayta ishga tushirilmoqda"
$SSH "$HOST" 'sudo systemctl restart zanjir-scheduler zanjir-telegram-bot && sleep 5 && systemctl is-active zanjir-scheduler zanjir-telegram-bot'

echo
echo "✅ Tayyor. Orqaga qaytarish kerak bo'lsa:"
echo "   $SSH $HOST 'cd ~/Zanjir-loyiha && cp modules/koinot_pipeline.py.$TAG modules/koinot_pipeline.py && sudo systemctl restart zanjir-scheduler'"
