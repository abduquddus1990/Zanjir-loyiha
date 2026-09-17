# 📋 YAGONA MUKAMMAL TEXNIK VAZIFA (MASTER TZ v4.0)
## Loyiha: "Zanjir-Loyiha: Multi-Platform Media & Automation Ecosystem"

**Hujjat versiyasi:** 4.0 (To'liq Yangilangan Bosh Texnik Topshiriq)  
**Loyiha joylashuvi:** `C:\Zanjir-loyiha\`  
**Asosiy GitHub repozitoriyasi:** `https://github.com/abduquddus1990/Zanjir-loyiha.git`  
**Sana:** 2026-yil sentyabr  
**Holati:** Tasdiqlangan va To'liq Ishchi Holatda  

---

## 📌 1. LOYIHANING UMUMIY MAQSADI VA KANALLAR STRUKTURASI

Ushbu loyiha bir nechta yo'nalishdagi media kanallarni yuqori sifatli, mualliflik huquqidan himoyalangan va to'liq avtomatlashtirilgan kontent bilan 24/7 ta'minlovchi ekotizimdir.

### 🌐 Boshqarilayotgan Kanallar:
1. **⚽ @retrofootball_official**:
   - *Platformalar*: YouTube Shorts, Instagram Reels, Facebook Reels, Telegram kanal.
   - *Yo'nalishi*: Jahon futboli tarixi, afsonaviy gollar, buyuk to'qnashuvlar.
   - *Kadr standarti*: **Mutlaqo toza kadr (matnsiz)** + o'ng yuqorida 3D `ReF` logotipi.
2. **🪐 @koinot_sari**:
   - *Platformalar*: Instagram Reels, YouTube Shorts, Telegram `@YoutubeZanjirBot`.
   - *Yo'nalishi*: Astronomiya, kosmos sirlari, NASA/Hubble/Webb kashfiyotlari.
   - *Brending*: **"Fibonachchi Galaktikasi"** rasmiy logotipi + `Koinot Sari ✔` sarlavha paneli.
   - *Jadval*: Har kuni **07:00** va **19:00** da (kuniga 2 ta video).
3. **🏛️ @yashirin_tarixdan**:
   - *Platformalar*: Instagram Reels, Telegram.
   - *Yo'nalishi*: Qadimiy sirlar, arxeologik kashfiyotlar va unutilgan tarixiy faktlar.
4. **📢 @romanouzb**:
   - *Platformalar*: Telegram kanal.
   - *Yo'nalishi*: Fabritsio Romano va jahon futbol transferlarining tezkor o'zbekcha tarjimalari.

---

## 🛑 2. MANBALAR SIYOSATI VA QAT'IY XAVFSIZLIK QOIDALARI

### ❌ Taqiqlangan va Bloklangan Manbalar:
* **Instagram Scraperlar**: `https://www.instagram.com/retro_footbally/` va shunga o'xshash Instagram sahifalaridan video ko'chirish **BUTUNLAY TO'XTATILGAN VA BLOKLANGAN**. 
  * *Sababi*: Ushbu videolarda begona ruscha yozuvlar mavjudligi va avtomatik tarjimalarda mazmunsiz, chala matnlar paydo bo'lishi aniqlangan.
* **Masofaviy VPS (`193.123.67.7`) Nazorati**:
  * Serverdagi eski `retrofootball.service` tizim xizmati to'xtatilgan (`inactive`) va avtomatik yonishi o'chirilgan (`disabled`). Serverdan nazoratsiz postlar chiqishi bartaraf etilgan.

### ✅ Ruxsat Etilgan Rasmiy Manbalar:
1. **Futbol (RetroFootball)**:
   - `https://youtube.com/@epicfoot_us/shorts`
   - `https://www.youtube.com/@LaPasionx/shorts`
2. **Koinot (@koinot_sari)**:
   - `https://www.youtube.com/@BeyondEarthNova/shorts`
   - `https://www.youtube.com/@universiauni/shorts`
3. **Telegram Mirror**:
   - `https://t.me/oldschool_football`
   - `https://t.me/retrocupfootball`
   - `https://t.me/romano_tg`

---

## ⚽ 3. RETROFOOTBALL PIPELINE (V2: Qisqa, Ovozli, 9:16 Shorts)

Boshqa kanal videosini 1:1 qayta yuklash YouTube'da "reused content" deb baholanadi va tavsiyaga chiqmaydi.
Shuning uchun har bir video `modules/clean_football_pipeline.py` (V2) orqali qo'shilgan qiymatga ega original Shorts'ga aylantiriladi:

* **⏱ Qisqa bo'lak:** Gemini videoni ko'rib eng qiziqarli **25–45 soniyalik** lahzani tanlaydi (maksimum 58s).
* **📐 Format:** 1080×1920 (9:16). Asosiy kadr xiralashtirilgan fon ustida, tepada hook zonasi.
* **🪝 Hook yozuvi:** Kadr tepasida qisqa o'zbekcha hook (45 belgigacha, emojisiz). *Eski "Zero In-Video Text" qoidasi bekor qilindi —
  birinchi soniyadagi hook Shorts'da tomoshabinni ushlab qolishning asosiy vositasi.* Kadr ichiga banner/subtitr qo'yilmaydi.
* **🎙 O'zbekcha hikoya:** `uz-UZ-SardorNeural` (edge-tts) ovozida jonli sharh. O'yin sharhlovchisi ovozi hikoya paytida avtomatik pasayadi (sidechain).
* **🎵 Musiqa:** Faqat `music/licensed/` (Kevin MacLeod, CC BY 4.0) — YouTube tavsifida muallif ko'rsatiladi.
  Sintez qilingan `music/*.mp3` va mashhur tijoriy treklar ishlatilmaydi (Content ID xavfi).
* **🔊 Ovoz balandligi:** -14 LUFS.
* **🛡️ ReF belgisi** o'ng yuqorida; begona suv belgilari Gemini aniqlagan joylar bo'yicha delogo qilinadi.
* **🏷 Metadata:** Jamoa/futbolchi nomlari ASL yozuvda ("Manchester United", "Yunayted" emas), har video uchun alohida teglar,
  `defaultLanguage=uz`.
* **✅ Faktcheker:** Sarlavhada yozilmagan hisob, gol muallifi, daqiqa, statistika hikoyadan olib tashlanadi.
* **👀 Admin preview:** Navbatga qo'shilgan har video nashrdan oldin admin Telegram chatiga yuboriladi.

---

## 🪐 4. @KOINOT_SARI KOSMIK TIZIMI STANDARTLARI (`modules/koinot_pipeline.py`)

* **🔭 Kadrdagi matn tarjimasi:** Gemini'ga video'ning o'zi yuboriladi, kadrdagi matn so'zma-so'z o'qiladi (OCR) va sodiq tarjima qilinadi.
  YouTube sarlavhasidan "taxmin" qilish taqiqlanadi.
* **✅ Ikki bosqichli tekshiruv:** Ikkinchi Gemini chaqiruvi sarlavhada qo'shilgan/uydirma da'vo yo'qligini tekshiradi; o'tmasa — nashr yo'q.
* **📐 Yozuvlarni yopish:** Begona yozuvlar joyi Gemini box'lari + statik matn skaneri bilan aniqlanadi (qattiq koordinata yo'q).
* **🎨 Brending:** "Fibonachchi Galaktikasi" logotipi (`assets/koinot/`), `Koinot Sari` va `@koinot_sari`. **Soxta verified belgisi qo'yilmaydi.**
* **🚫 Emojilar kadrga chizilmaydi** (shriftda "□" bo'lib chiqadi); emojilar faqat tavsifda.
* **🎬 Render:** 1080×1920 ga to'g'ri moslash (pad), -14 LUFS, faststart. 60 soniyadan uzun manbalar olinmaydi.
* **🗓 Navbat:** Scheduler har 3 soatda navbatni (kamida 4 ta) to'ldiradi; post faqat `scheduled_for` vaqti kelganda chiqadi.
* **📝 Tavsif:** Aniq ilmiy faktlar, savol, `👉 @koinot_sari` va xeshteglar.

---

## 🛡️ 5. GEMINI AI VA QAT'IY FAIL-SAFE XAVFSIZLIK TO'SIG'I

Tarjimalar va matnlarni generatsiya qilishda quyidagi xavfsizlik kafolati joriy etilgan:

* **Gemini 3.x modellari** (`modules/gemini_client.py`, `google.genai`):
  - `gemini-3.8-flash` → `gemini-3.6-flash` → `gemini-3.5-flash` ketma-ketligi, vaqtinchalik 503/429 xatolarida qayta urinish.
* **Qat'iy To'xtash To'sig'i (Strict Fail-Safe)**:
  - Agar Gemini API tokeni tugasa, limitga uchrasa (429/503) yoki xatolik yuz bersa, **POST TASHLASH SHU ZAHOTI TO'XTATILADI**.
  - Tizimdan barcha Google Translate yoki xom matnli zaxiralar butunlay chiqarib tashlangan.
  - Kanallarga hech qachon xomaki, ruscha yoki sifatsiz matnlar chiqmasligi 100% kafolatlangan.

---

## ⚙️ 6. KO'P AKKAUNTLI NASHR TIZIMI VA ARXITEKTURA

Loyiha quyidagi mustaqil modullardan tashkil topgan:

| Modul Fayli | Vazifasi va Mas'uliyati |
|---|---|
| `modules/instagram_direct_uploader.py` | Ko'p akkauntli Instagram yuklovchisi (`account_key="koinot_instagram"`, `"retrofootball"`, `"history_instagram"`). |
| `modules/clean_football_pipeline.py` | Retrofootball V2: qisqa, 9:16, hook + o'zbekcha ovoz + litsenziyali musiqa. |
| `modules/koinot_pipeline.py` | @koinot_sari: video OCR, sodiq tarjima, faktcheker, dinamik yopish, navbat. |
| `modules/gemini_client.py` | Umumiy Gemini klienti (retry, Files API, Fail-Safe). |
| `modules/scheduler.py` | 24/7 avtomatik rejalashtiruvchi (11:00 va 19:00 futbol, 07:00 va 19:00 koinot). |
| `modules/channel_mirror.py` | Telegram kanallaridan sifatli postlarni ko'chirish va moslashtirish. |
| `modules/youtube_uploader.py` | YouTube Data API orqali Shorts premyeralarini avtomatik yuklash. |
| `modules/telegram_sender.py` | Telegram bot orqali videolarni admin tekshiruviga yuborish. |

---

## 🗄️ 7. MA'LUMOTLAR BAZASI VA NAVBAT TIZIMI

1. **`data/shorts_database.db`**:
   - `clean_football_posts`: Toza futbol roliklari navbati (YouTube, Instagram va Telegram rotatsiyasi uchun).
   - `telegram_mirrored_posts`: Telegram mirror postlari tarixi va dublikatdan himoya.
2. **`data/koinot_queue.db`**:
   - `koinot_posts`: `@koinot_sari` videolari navbati, rejalashtirilgan vaqtlari (`scheduled_for`) va yuklanish holati (`status = 'queued' / 'posted'`).

---

## ⏰ 8. POSTLAR JADVALI (Daily Schedule)

* **07:00** — 🪐 `@koinot_sari` Instagram Reels (Kosmik video)
* **11:00** — ⚽ `@retrofootball_official` Dual-Seans (YouTube/TG: Video A | Instagram: Video B)
* **14:30** — 📸 Retro Football Kunlik Tarixiy Surat (Telegram)
* **19:00** — 🪐 `@koinot_sari` Instagram Reels (Kosmik video)
* **19:00** — ⚽ `@retrofootball_official` Dual-Seans (YouTube/TG: Video B | Instagram: Video A)
* **Har 105 daqiqada** — 🔄 Telegram kanallariga yangi moslashtirilgan xabarlar (Mirror)

---

## 🚀 9. GITHUB REPOZITORIYASI VA JOYLASHTIRISH
* Barcha yangilanishlar GitHub `master` tarmog'iga muntazam ravishda push qilib boriladi.
* Har qanday yangi manba yoki modul ushbu Master TZ qoidalariga 100% muvofiq ravishda ulanadi.
