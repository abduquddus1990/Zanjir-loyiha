"""yt-dlp chaqiruvlari uchun umumiy sozlamalar.

Serverdan (data-markaz IP) YouTube "Sign in to confirm you're not a bot" deb rad etadi.
Shuning uchun cookies.txt mavjud bo'lsa har bir chaqiruvga qo'shiladi.
"""
import os
import shutil

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COOKIES = os.path.join(BASE_DIR, "cookies.txt")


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
    return ["yt-dlp", *base_args(), *[str(a) for a in extra]]
