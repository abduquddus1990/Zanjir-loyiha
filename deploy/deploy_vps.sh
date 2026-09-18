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
sudo apt-get update -qq
sudo apt-get install -y -qq python3 python3-venv python3-pip ffmpeg fonts-dejavu-core git
mkdir -p /home/ubuntu/Zanjir-loyiha/logs
REMOTE

echo "==> 2/5 Kod yuklanmoqda (branch: $BRANCH)"
$SSH "$HOST" "
  if [ -d $REMOTE_DIR/.git ]; then
    cd $REMOTE_DIR && git fetch origin && git checkout $BRANCH && git reset --hard origin/$BRANCH
  else
    git clone -b $BRANCH https://github.com/abduquddus1990/Zanjir-loyiha.git $REMOTE_DIR
  fi
"

echo "==> 3/5 Sirlar va bazalar ko'chirilmoqda (git'da saqlanmaydi)"
for f in config.json token.pickle client_secret.json instagram_session.json koinot_instagram_session.json history_instagram_session.json; do
  [ -f "$LOCAL_DIR/$f" ] && $SCP "$LOCAL_DIR/$f" "$HOST:$REMOTE_DIR/$f" && echo "    + $f"
done
$SSH "$HOST" "mkdir -p $REMOTE_DIR/data $REMOTE_DIR/music/licensed"
for f in data/shorts_database.db data/koinot_queue.db; do
  [ -f "$LOCAL_DIR/$f" ] && $SCP "$LOCAL_DIR/$f" "$HOST:$REMOTE_DIR/$f" && echo "    + $f"
done
$SCP "$LOCAL_DIR"/music/licensed/*.mp3 "$HOST:$REMOTE_DIR/music/licensed/" 2>/dev/null && echo "    + litsenziyali musiqa" || true

echo "==> 4/5 Python muhiti"
$SSH "$HOST" "
  cd $REMOTE_DIR
  python3 -m venv venv 2>/dev/null || true
  ./venv/bin/pip install -q --upgrade pip
  ./venv/bin/pip install -q -r requirements.txt
  ./venv/bin/python -c 'import modules.scheduler' && echo '    modullar yuklandi'
"

echo "==> 5/5 systemd xizmati"
$SCP "$LOCAL_DIR/deploy/zanjir-scheduler.service" "$HOST:/tmp/zanjir-scheduler.service"
$SSH "$HOST" "
  sudo mv /tmp/zanjir-scheduler.service /etc/systemd/system/zanjir-scheduler.service
  sudo systemctl daemon-reload
  sudo systemctl enable zanjir-scheduler
  sudo systemctl restart zanjir-scheduler
  sleep 5
  systemctl is-active zanjir-scheduler
"

echo
echo "✅ Tayyor. Jurnalni ko'rish:"
echo "   ssh -i $KEY $HOST 'tail -f $REMOTE_DIR/logs/scheduler.log'"
echo "⚠️  Endi noutbukdagi scheduler'ni to'xtating, aks holda postlar ikki marta chiqadi."
