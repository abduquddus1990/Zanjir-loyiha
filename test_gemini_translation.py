import sys
import json
import google.generativeai as genai

if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

with open(r"C:\Zanjir-loyiha\config.json", "r", encoding="utf-8") as f:
    cfg = json.load(f)

genai.configure(api_key=cfg.get("gemini_api_key"))
model = genai.GenerativeModel("gemini-3.6-flash")

samples = [
    ("DdFFF8QOv2n", "Роналдиньо. Человек, забивавший такие голы, которые пересматривают до сих пор. И на это есть причина — чистая магия на поле. — Роналдиньо"),
    ("DdE6vHdusm7", "Как за 14 секунд пропустить гол, не дав сопернику даже коснуться мяча? Самый нелепый автогол в истории футбола."),
    ("DdEwauSuyzT", "Сравнивать 16-летнего игрока с величайшим бомбардиром в истории — несправедливо. Ламин Ямаль и Криштиану Роналду.")
]

for code, text in samples:
    prompt = f"""
Siz professional futbol media muharririsiz. Instagram Reels uchun ruscha matn berilgan:
\"\"\"{text}\"\"\"

TALABLAR:
1. banner_text: Video kadrining tepasidagi qora fonda yoziladigan qisqa, to'liq va o'ta qiziqarli o'zbekcha matn (1-2 ta to'liq gap, maksimal 20 ta so'z).
   - 100% grammatik to'g'ri, to'liq tugallangan gap bo'lsin.
   - HECH QACHON so'z yoki gap yarimta kesilib qolmasin.
2. author: Agar iqtibos muallifi bo'lsa (masalan: Ronaldinyo), uni o'zbekcha yozing (masalan: "— Ronaldinyo"), aks holda bo'sh qoldiring ("").
3. youtube_title: YouTube Shorts uchun jozibali qisqa sarlavha (maksimal 70 belgi, to'liq so'zlar bilan).
4. uzbek_caption: Instagram va YouTube posti uchun to'liq, chiroyli va qiziqarli o'zbekcha tavsif (#retrofootball #football xeshteglari bilan).

Faqat toza JSON formatida javob bering:
```json
{{
  "banner_text": "...",
  "author": "...",
  "youtube_title": "...",
  "uzbek_caption": "..."
}}
```
"""
    resp = model.generate_content(prompt)
    print(f"=== REEL: {code} ===")
    print(resp.text)
