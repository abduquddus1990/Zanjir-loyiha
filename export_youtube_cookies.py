"""YouTube cookie'larini olish (server yuklab olishlari uchun).

Nega kerak: server (data-markaz IP) YouTube'dan "Sign in to confirm you're not a bot" javobini oladi.
Cookie bilan yt-dlp odatdagidek ishlaydi.

Nega brauzerdan to'g'ridan-to'g'ri olinmaydi: Chrome 127+ da cookie'lar "app-bound" shifrlash bilan
himoyalangan, yt-dlp ularni ocha olmaydi. Shuning uchun alohida Playwright brauzeri ishlatiladi:
profil `data/yt_profile` papkasida saqlanadi, ya'ni keyingi safar qayta kirish shart emas.

Ishlatilishi:
    python export_youtube_cookies.py            # brauzer ochiladi, YouTube'ga kirasiz
    python export_youtube_cookies.py --check    # mavjud cookie ishlayaptimi, tekshiradi

Maslahat: asosiy Google akkauntingiz emas, ikkinchi darajali akkaunt bilan kiring -
cookie serverga ko'chiriladi va o'sha akkauntga kirish huquqini beradi.
"""
import argparse
import os
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
PROFILE_DIR = os.path.join(BASE, "data", "yt_profile")
COOKIE_FILE = os.path.join(BASE, "cookies.txt")
TEST_URL = "https://www.youtube.com/shorts/E5wilxdAYcE"

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def write_netscape(cookies: list, path: str) -> int:
    lines = ["# Netscape HTTP Cookie File", "# Zanjir-loyiha tomonidan yaratilgan", ""]
    count = 0
    for c in cookies:
        domain = c.get("domain", "")
        if "youtube" not in domain and "google" not in domain:
            continue
        include_sub = "TRUE" if domain.startswith(".") else "FALSE"
        secure = "TRUE" if c.get("secure") else "FALSE"
        expires = int(c.get("expires") or 0)
        if expires <= 0:
            expires = int(time.time()) + 180 * 24 * 3600
        lines.append("\t".join([domain, include_sub, c.get("path", "/"), secure,
                                str(expires), c.get("name", ""), c.get("value", "")]))
        count += 1
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return count


def check() -> bool:
    if not os.path.exists(COOKIE_FILE):
        print("❌ cookies.txt yo'q")
        return False
    res = subprocess.run(["yt-dlp", "--cookies", COOKIE_FILE, "--no-playlist", "--skip-download",
                          "--print", "%(title)s", TEST_URL],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode == 0 and res.stdout.strip():
        print(f"✅ Cookie ishlayapti. Sinov videosi: {res.stdout.strip().splitlines()[-1]}")
        return True
    print(f"❌ Cookie ishlamadi: {(res.stderr or '').strip().splitlines()[-1][:160] if res.stderr else 'nomalum'}")
    return False


def export() -> bool:
    from playwright.sync_api import sync_playwright

    os.makedirs(PROFILE_DIR, exist_ok=True)
    print("🌐 Brauzer ochilmoqda. YouTube'ga kiring (Sign in), keyin shu oynani yopmang.")
    print("   Kirganingizdan so'ng skript cookie'ni o'zi oladi (5 daqiqagacha kutadi).")
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(PROFILE_DIR, headless=False,
                                                    args=["--disable-blink-features=AutomationControlled"])
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://www.youtube.com/", timeout=60000)

        logged_in = False
        for _ in range(60):  # 5 daqiqa
            names = {c["name"] for c in ctx.cookies()}
            if {"SAPISID", "__Secure-3PAPISID"} & names:
                logged_in = True
                break
            time.sleep(5)

        cookies = ctx.cookies()
        saved = write_netscape(cookies, COOKIE_FILE)
        ctx.close()

    if not logged_in:
        print("⚠️ Kirish aniqlanmadi - cookie baribir saqlandi, lekin ishlamasligi mumkin.")
    print(f"💾 {saved} ta cookie saqlandi: {COOKIE_FILE}")
    return check()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    ok = check() if args.check else export()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
