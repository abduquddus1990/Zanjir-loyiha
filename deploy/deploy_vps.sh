#!/usr/bin/env bash
# Zanjir-loyihani VPS ga joylashtirish (noutbuk o'chiq bo'lganda ham ishlashi uchun).
#
# Ishlatilishi (Git Bash yoki WSL):
#   bash deploy/deploy_vps.sh <ssh-kalit-fayli> [ubuntu@193.123.67.7] [branch]
#
# Skript:
#   1. serverga kerakli paketlarni o'rnatadi (python venv, ffmpeg, shriftlar);
#   2. repozitoriyani klonlaydi/yangilaydi;
#   3. sirlarni (config.json, token.pickle, sessiya fayllari va bazalar) noutbukdan ko'chiradi - ular git'da yo'q;
#   4. systemd xizmatini o'rnatadi va yoqadi (server qayta yonsa ham o'zi ishga tushadi).
set -euo pipefail

KEY="${1:?SSH kalit fayli berilmadi: bash deploy/deploy_vps.sh <kalit>}"
HOST="${2:-ubuntu@193.123.67.7}"
BRANCH="${3:-v2-shorts-pipeline}"
REMOTE_DIR="/home/ubuntu/Zanjir-loyiha"
LOCAL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SSH="ssh -i $KEY -o StrictHostKeyChecking=accept-new"
SCP="scp -i $KEY -o StrictHostKeyChecking=accept-new"

echo "==> 1/5 Server tayyorlanmoqda ($HOST)"
$SSH "$HOST" bash -s <<'REMOTE'
set -e
# Avtomatik yangilanishlar apt'ni band qilgan bo'lishi mumkin - bo'shashini kutamiz
for i in $(seq 1 60); do
  if sudo fuser /var/lib/apt/lists/lock /var/lib/dpkg/lock-frontend >/dev/null 2>&1; then
    echo "    apt band, kutilmoqda ($i)..."; sleep 10
  else
    break
  fi
done
sudo apt-get update -qq
sudo apt-get install -y -qq python3 python3-venv python3-pip ffmpeg fonts-dejavu-core git unzip curl
# Jadval vaqtlari (07:00 / 11:00 / 19:00) Toshkent vaqtida bo'lishi uchun
sudo timedatectl set-timezone Asia/Tashkent
mkdir -p /home/ubuntu/Zanjir-loyiha/logs
date
REMOTE

echo "==> 2/5 Kod yuklanmoqda (branch: $BRANCH, to'g'ridan-to'g'ri noutbukdan)"
# Repozitoriya yopiq bo'lgani uchun server GitHub'dan klonlay olmaydi:
# git'dagi fayllarni arxivlab, SSH orqali uzatamiz (sirlar bu arxivda yo'q).
git -C "$LOCAL_DIR" archive --format=tar "$BRANCH" | \
  $SSH "$HOST" "mkdir -p $REMOTE_DIR && tar -x -C $REMOTE_DIR && echo '    kod ko-chirildi'"

echo "==> 3/5 Sirlar va bazalar ko'chirilmoqda (git'da saqlanmaydi)"
for f in config.json token.pickle koinot_youtube_token.pickle veritas_youtube_token.pickle client_secret.json cookies.txt instagram_session.json koinot_instagram_session.json history_instagram_session.json; do
  [ -f "$LOCAL_DIR/$f" ] && $SCP "$LOCAL_DIR/$f" "$HOST:$REMOTE_DIR/$f" && echo "    + $f"
done
$SSH "$HOST" "mkdir -p $REMOTE_DIR/data $REMOTE_DIR/music/licensed"
# Bazalar: server ishga tushgandan keyin ASOSIY nusxa serverda bo'ladi (nashr tarixi u yerda yoziladi).
# Shuning uchun faqat serverda baza yo'q bo'lsa ko'chiramiz; majburan yuborish uchun: WITH_DB=1
for f in data/shorts_database.db data/koinot_queue.db; do
  if [ -f "$LOCAL_DIR/$f" ]; then
    if [ "${WITH_DB:-0}" = "1" ] || ! $SSH "$HOST" "test -f $REMOTE_DIR/$f"; then
      $SCP "$LOCAL_DIR/$f" "$HOST:$REMOTE_DIR/$f" && echo "    + $f"
    else
      echo "    = $f (serverdagi baza saqlandi)"
    fi
  fi
done
$SCP "$LOCAL_DIR"/music/licensed/*.mp3 "$HOST:$REMOTE_DIR/music/licensed/" 2>/dev/null && echo "    + litsenziyali musiqa" || true

echo "==> 3.5/5 Tayyor videolar ko'chirilmoqda (bir necha yuz MB bo'lishi mumkin)"
$SSH "$HOST" "mkdir -p $REMOTE_DIR/output/koinot $REMOTE_DIR/output/clean_football $REMOTE_DIR/downloads/koinot $REMOTE_DIR/downloads/clean_football"
for d in output/koinot output/clean_football downloads/koinot downloads/clean_football; do
  if ls "$LOCAL_DIR/$d"/*.mp4 >/dev/null 2>&1; then
    $SCP -C "$LOCAL_DIR/$d"/*.mp4 "$HOST:$REMOTE_DIR/$d/" && echo "    + $d"
  fi
done
if ls "$LOCAL_DIR"/output/clean_football/*.jpg >/dev/null 2>&1; then
  $SCP -C "$LOCAL_DIR"/output/clean_football/*.jpg "$HOST:$REMOTE_DIR/output/clean_football/" >/dev/null && echo "    + oblozkalar"
fi

echo "==> 4/5 Python muhiti"
$SSH "$HOST" "
  cd $REMOTE_DIR
  python3 -m venv venv 2>/dev/null || true
  ./venv/bin/pip install -q --upgrade pip
  ./venv/bin/pip install -q --upgrade -r requirements.txt
  ./venv/bin/python -c 'import modules.scheduler' && echo '    modullar yuklandi'
"

echo "==> 4.5/5 JS runtime (yt-dlp YouTube uchun) va baza yo'llari"
$SSH "$HOST" "
  if ! command -v deno >/dev/null 2>&1; then
    curl -fsSL https://deno.land/install.sh | sh -s -- -y >/dev/null 2>&1 || true
    sudo ln -sf /home/ubuntu/.deno/bin/deno /usr/local/bin/deno 2>/dev/null || true
  fi
  command -v deno >/dev/null 2>&1 && echo '    deno o-rnatildi' || echo '    deno o-rnatilmadi (yt-dlp sekinroq ishlaydi)'
  cd $REMOTE_DIR && ./venv/bin/python deploy/fix_db_paths.py
"

echo "==> 5/5 systemd xizmatlari"
$SCP "$LOCAL_DIR/deploy/zanjir-scheduler.service" "$HOST:/tmp/zanjir-scheduler.service"
$SCP "$LOCAL_DIR/deploy/zanjir-telegram-bot.service" "$HOST:/tmp/zanjir-telegram-bot.service"
$SSH "$HOST" "
  sudo mv /tmp/zanjir-scheduler.service /etc/systemd/system/zanjir-scheduler.service
  sudo mv /tmp/zanjir-telegram-bot.service /etc/systemd/system/zanjir-telegram-bot.service
  sudo systemctl daemon-reload
  sudo systemctl enable zanjir-scheduler zanjir-telegram-bot
  sudo systemctl restart zanjir-scheduler zanjir-telegram-bot
  sleep 5
  systemctl is-active zanjir-scheduler
  systemctl is-active zanjir-telegram-bot
"

echo
echo "✅ Tayyor. Jurnalni ko'rish:"
echo "   ssh -i $KEY $HOST 'tail -f $REMOTE_DIR/logs/scheduler.log'"
echo "   ssh -i $KEY $HOST 'tail -f $REMOTE_DIR/logs/telegram_bot.log'"
echo "⚠️  Endi noutbukdagi scheduler'ni to'xtating, aks holda postlar ikki marta chiqadi."
