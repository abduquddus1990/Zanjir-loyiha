#!/usr/bin/env bash
# 2026-10-09: koinot kadr tozalash tuzatishi + navbatdagi eski renderlarni qayta tayyorlash.
#   1) yangi detektor (sayyora halqasi / alohida rasm footage deb tan olinadi) + yakuniy AI kadr tekshiruvi;
#   2) hali joylanmagan barcha koinot/veritas videolari qayta render qilinadi (eski renderlarda turkcha yozuv chala yopilgan);
#   3) bugun qo'lda joylash uchun yuborilgan #57 ning tuzatilgan versiyasi botga qayta yuboriladi.
#
# Ishlatilishi (Git Bash / MINGW64 oynasida):
#   cd /c/Zanjir-loyiha && bash deploy/fix_koinot_queue.sh /c/Users/Surface/Downloads/ssh-key-2026-08-19.key
set -euo pipefail

KEY="${1:?SSH kalit fayli berilmadi}"
HOST="${2:-ubuntu@193.123.67.7}"
LOCAL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SSH="ssh -i $KEY -o StrictHostKeyChecking=accept-new"
SCP="scp -q -i $KEY -o StrictHostKeyChecking=accept-new"
FILES="modules/koinot_pipeline.py modules/claude_client.py"

echo "==> 1/4 Zaxira nusxa (.bak-20261009) va baza nusxasi"
$SSH "$HOST" "cd ~/Zanjir-loyiha && for f in $FILES data/koinot_queue.db; do [ -f \"\$f.bak-20261009\" ] || cp -p \"\$f\" \"\$f.bak-20261009\"; done && echo '    ok'"

echo "==> 2/4 Kod yuborilmoqda"
for f in $FILES deploy/rerender_koinot_queue.py; do
  $SCP "$LOCAL_DIR/$f" "$HOST:Zanjir-loyiha/$f"
  echo "    + $f"
done

echo "==> 3/4 Scheduler qayta ishga tushirilmoqda (yangi videolar endi yangi kod + yakuniy tekshiruv bilan)"
$SSH "$HOST" 'cd ~/Zanjir-loyiha && ./venv/bin/python -c "import modules.scheduler" && sudo systemctl restart zanjir-scheduler && sleep 4 && systemctl is-active zanjir-scheduler'

echo "==> 4/4 Navbatdagi eski renderlar qayta tayyorlanmoqda (fonda, ~1 soat; shu vaqtda koinot nashrlari pauzada)"
$SSH "$HOST" 'cd ~/Zanjir-loyiha && nohup ./venv/bin/python deploy/rerender_koinot_queue.py --resend 57 > logs/rerender_koinot.log 2>&1 &
sleep 25; head -n 12 logs/rerender_koinot.log'

echo
echo "✅ Ishga tushdi. Jarayonni kuzatish:"
echo "   ssh -i $KEY $HOST 'grep -E \"^---|✅ Yangilandi|❌|NATIJA|▶️\" ~/Zanjir-loyiha/logs/rerender_koinot.log'"
echo "Tugagach #57 ning tuzatilgan versiyasi botga keladi va koinot nashrlari avtomatik qayta yoqiladi."
echo "Orqaga qaytarish: ssh -i $KEY $HOST 'cd ~/Zanjir-loyiha && for f in $FILES data/koinot_queue.db; do cp \$f.bak-20261009 \$f; done && sudo systemctl restart zanjir-scheduler'"
