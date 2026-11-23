#!/usr/bin/env bash
# 2026-10-08 o'zgarishlarini VPS'ga yuklash:
#   - koinot tahlili Claude (Sonnet 5.5) orqali + kadr tozalash tuzatishlari;
#   - UFC: uchburchak logo, qora fonsiz, KO.Library yozuvlari xiralashtirilgan;
#   - Instagram reels (@dark7755__) -> RetroFootball YouTube, tarjimasiz, manba ko'rsatilgan (11:00 va 19:00).
# Faqat quyidagi fayllar yuboriladi va VPS config.json'ga faqat anthropic_api_key qo'shiladi - qolgan sozlamalar saqlanadi.
#
# Ishlatilishi (Git Bash / MINGW64 oynasida):
#   cd /c/Zanjir-loyiha && bash deploy/deploy_claude_koinot.sh /c/Users/Surface/Downloads/ssh-key-2026-08-19.key
set -euo pipefail

KEY="${1:?SSH kalit fayli berilmadi}"
HOST="${2:-ubuntu@193.123.67.7}"
LOCAL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SSH="ssh -i $KEY -o StrictHostKeyChecking=accept-new"
SCP="scp -q -i $KEY -o StrictHostKeyChecking=accept-new"

# Serverda o'zgartiriladigan (mavjud) fayllar - zaxira nusxasi olinadi
CHANGED="modules/koinot_pipeline.py modules/ufc_pipeline.py modules/scheduler.py modules/youtube_uploader.py modules/bot_controls.py telegram_admin_bot.py config.json"
# Yangi fayllar
NEW="modules/claude_client.py modules/ig_repost.py deploy/set_anthropic_key.py"

echo "==> 1/5 Serverdagi fayllarning zaxira nusxasi (.bak-20261008)"
# Qayta ishga tushirilganda zaxira nusxa yangi kod bilan almashib ketmasligi uchun faqat bir marta olinadi
$SSH "$HOST" "cd ~/Zanjir-loyiha && for f in $CHANGED; do [ -f \"\$f.bak-20261008\" ] || cp -p \"\$f\" \"\$f.bak-20261008\"; done && echo '    ok'"

echo "==> 2/5 Kod yuborilmoqda"
for f in $CHANGED $NEW; do
  [ "$f" = "config.json" ] && continue
  $SCP "$LOCAL_DIR/$f" "$HOST:Zanjir-loyiha/$f"
  echo "    + $f"
done

echo "==> 3/5 VPS config.json ga anthropic_api_key qo'shilmoqda (boshqa sozlamalarga tegilmaydi)"
(cd "$LOCAL_DIR" && python -c "import json;print(json.load(open('config.json',encoding='utf-8'))['anthropic_api_key'])") | \
  $SSH "$HOST" 'cd ~/Zanjir-loyiha && ./venv/bin/python deploy/set_anthropic_key.py config.json'

echo "==> 4/5 Serverda sinov (import + Claude so'rovi)"
$SSH "$HOST" "cd ~/Zanjir-loyiha && ./venv/bin/python -c 'import modules.scheduler, telegram_admin_bot, modules.ig_repost; from modules.koinot_pipeline import KoinotPipeline; print(\"    Claude:\", KoinotPipeline()._claude_client().json(\"Reply with a JSON object with key ok set to true\", tag=\"deploy_test\", max_tokens=300))'"

echo "==> 5/5 Xizmatlar qayta ishga tushirilmoqda"
$SSH "$HOST" 'sudo systemctl restart zanjir-scheduler zanjir-telegram-bot && sleep 6 && systemctl is-active zanjir-scheduler zanjir-telegram-bot && tail -n 15 ~/Zanjir-loyiha/logs/scheduler.log'

echo
echo "✅ Tayyor. Orqaga qaytarish kerak bo'lsa:"
echo "   ssh -i $KEY $HOST 'cd ~/Zanjir-loyiha && for f in $CHANGED; do cp \$f.bak-20261008 \$f; done && sudo systemctl restart zanjir-scheduler zanjir-telegram-bot'"
