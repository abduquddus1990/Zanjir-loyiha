import os
import sys
from pathlib import Path
from instagrapi import Client

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

base_dir = r"C:\Zanjir-loyiha"
session_file = os.path.join(base_dir, "instagram_session.json")
carousel_dir = os.path.join(base_dir, "output", "instagram_carousels", "inflation_2026")

slides = [
    Path(os.path.join(carousel_dir, f"slide_{i}.jpg"))
    for i in range(1, 7)
]

for s in slides:
    if not s.exists():
        print(f"❌ Fayl topilmadi: {s}")
        sys.exit(1)

print(f"✅ Barcha 6 ta slayd tekshirildi:")
for s in slides:
    print(f"  - {s.name} ({s.stat().st_size} bytes)")

caption = (
    "Futbol olamidagi inflyatsiya aqldan ozdirmoqda! 📈💰\n\n"
    "2013-yilda Neymar jahonning eng yorqin iste'dodi sifatida 88 million yevroga «Barselona»ga o‘tgan edi. Oradan yillar o‘tib, 2026-yilda xuddi shu 88 million yevroga oddiy markaziy himoyachini xarid qilish mumkin.\n\n"
    "Turli pozitsiyalar. Turli davrlar. Bir xil narx — lekin butunlay boshqa transfer bozori! 😳\n\n"
    "Agar Neymar ayni paytda (prime davrida) bo‘lganida, 2026-yilgi bozorda uning narxi qancha bo‘lardi deb o‘ylaysiz? Izohlarda fikringizni qoldiring! 👇\n\n"
    "🔥 Eng sara futbol faktlari va afsonaviy lahzalar bizda!\n\n"
    "#retrofootball #football #transfermarket #neymar #bale #ronaldo #ucl #epl #soccer"
)

cl = Client()
cl.delay_range = [2, 5]

if os.path.exists(session_file):
    print("🔄 Instagram sessiyasi yuklanmoqda...")
    cl.load_settings(session_file)
    print("✅ Instagram sessiyasi yuklandi.")
else:
    print("❌ instagram_session.json topilmadi!")
    sys.exit(1)

print("🚀 Instagramga 6 ta slayddan iborat Karusel (Albom) yuklanmoqda...")
try:
    media = cl.album_upload(
        paths=slides,
        caption=caption
    )
    media_pk = getattr(media, "pk", getattr(media, "id", None))
    media_code = getattr(media, "code", "")
    print("=" * 60)
    print(f"🎉 INSTAGRAM KARUSEL MUVAFFAQIYATLI YUKLANDI!")
    print(f"📌 Media PK: {media_pk}")
    print(f"📌 Shortcode: {media_code}")
    if media_code:
        print(f"🔗 Post havolasi: https://www.instagram.com/p/{media_code}/")
    print("=" * 60)
except Exception as e:
    print(f"❌ Yuklashda xatolik yuz berdi: {e}")
    sys.exit(1)
