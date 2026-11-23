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
    """yt-dlp binary yo'lini aniqlaydi: PATH -> venv/bin -> python -m yt_dlp."""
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
    # EJS challenge solver faqat deno bilan ishlaydi (node qo'llab-quvvatlanmaydi)
    deno = shutil.which("deno")
    if deno:
        args += ["--js-runtimes", f"deno:{deno}"]
    return args


def cmd(*extra) -> list:
    """To'liq yt-dlp buyrug'i: yt-dlp + umumiy argumentlar + berilganlari."""
    return [*get_ytdlp_binary(), *base_args(), *[str(a) for a in extra]]

