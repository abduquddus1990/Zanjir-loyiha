"""yt-dlp chaqiruvlari uchun umumiy sozlamalar.

Serverdan (data-markaz IP) YouTube "Sign in to confirm you're not a bot" deb rad etadi.
Shuning uchun cookies.txt mavjud bo'lsa har bir chaqiruvga qo'shiladi.
"""
import os
import sys
import shutil

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COOKIES = os.path.join(BASE_DIR, "cookies.txt")


def get_ytdlp_binary() -> list:
    """yt-dlp binary yo'lini aniqlaydi: bin/yt-dlp (mustaqil) -> PATH -> venv/bin -> python -m yt_dlp."""
    # Serverda Python 3.10: pip orqali yt-dlp 2026.10.21 dan yangisi o'rnatilmaydi (>=3.11 talab qiladi),
    # eski versiya esa YouTube'dan videoni ololmaydi. Mustaqil binary o'z Python'i bilan keladi.
    standalone = os.path.join(BASE_DIR, "bin", "yt-dlp.exe" if os.name == "nt" else "yt-dlp")
    if os.path.exists(standalone) and os.access(standalone, os.X_OK):
        return [standalone]
    which = shutil.which("yt-dlp")
    if which:
        return [which]
    # venv ichidagi yt-dlp
    venv_bin = os.path.join(os.path.dirname(sys.executable), "yt-dlp" if os.name != "nt" else "yt-dlp.exe")
    if os.path.exists(venv_bin):
        return [venv_bin]
    # Oxirgi chora: to'g'ridan-to'g'ri Python moduli orqali
    return [sys.executable, "-m", "yt_dlp"]


def base_args() -> list:
    """Har bir yt-dlp chaqiruviga qo'shiladigan umumiy argumentlar."""
    args = ["--no-playlist", "--retries", "5", "--fragment-retries", "5"]
    # Cookie faqat serverda kerak: u yerda YouTube bot tekshiruvini qo'yadi.
    # Noutbukda (uy IP) cookie aksincha "The page needs to be reloaded" xatosini beradi.
    use_cookies = os.environ.get("ZANJIR_YTDLP_COOKIES", "auto")
    wanted = use_cookies == "1" or (use_cookies == "auto" and os.name != "nt")
    if wanted and os.path.exists(COOKIES) and os.path.getsize(COOKIES) > 200:
        args += ["--cookies", COOKIES]
    # YouTube JS challenge (EJS): runtime bo'lmasa faqat AUDIO formatlar qaytadi va video yuklanmaydi
    # ("Requested format is not available"). systemd PATH'i qisqa - deno'ning odatiy o'rni ham tekshiriladi.
    runtime = js_runtime()
    if runtime:
        args += ["--js-runtimes", runtime]
    else:
        print("⚠️ yt-dlp: deno/node topilmadi - YouTube videolari yuklanmasligi mumkin", flush=True)
    return args


def js_runtime() -> str:
    """'deno:/yo'l' yoki 'node:/yo'l'; topilmasa ''."""
    home = os.path.expanduser("~")
    venv_deno = os.path.join(os.path.dirname(sys.executable), "deno.exe" if os.name == "nt" else "deno")
    # venv'dagi deno birinchi: uni pip bilan aniq versiyada o'rnatamiz (tizimdagisi eski bo'lishi mumkin)
    deno = next((p for p in (venv_deno, shutil.which("deno"), os.path.join(home, ".deno", "bin", "deno"),
                             "/usr/local/bin/deno") if p and os.path.exists(p)), None)
    if deno:
        return f"deno:{deno}"
    node = shutil.which("node")
    if node:
        return f"node:{node}"
    return ""


def cmd(*extra) -> list:
    """To'liq yt-dlp buyrug'i: yt-dlp + umumiy argumentlar + berilganlari."""
    return [*get_ytdlp_binary(), *base_args(), *[str(a) for a in extra]]

