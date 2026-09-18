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
    args = ["--no-playlist", "--retries", "5", "--fragment-retries", "5",
            "--extractor-args", "youtube:player_client=default,web_safari"]
    if os.path.exists(COOKIES) and os.path.getsize(COOKIES) > 50:
        args += ["--cookies", COOKIES]
    js = shutil.which("deno") or shutil.which("node") or shutil.which("bun")
    if js:
        args += ["--js-runtimes", f"{os.path.basename(js)}:{js}"]
    return args


def cmd(*extra) -> list:
    """To'liq yt-dlp buyrug'i: yt-dlp + umumiy argumentlar + berilganlari."""
    return ["yt-dlp", *base_args(), *[str(a) for a in extra]]
