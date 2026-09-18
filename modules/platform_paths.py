"""FFmpeg va shriftlarni platformadan qat'i nazar topish (Windows noutbuk va Linux VPS uchun).

Avval yo'llar faqat Windows uchun qattiq yozilgan edi, shuning uchun loyiha serverda ishlamasdi.
"""
import os
import shutil

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WINDOWS_FFMPEG_BIN = r"C:\Users\Surface\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0-full_build\bin"

BOLD_FONTS = [
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\seguisb.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    os.path.join(BASE_DIR, "assets", "fonts", "RussoOne.ttf"),
]

REGULAR_FONTS = [
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    os.path.join(BASE_DIR, "assets", "fonts", "RussoOne.ttf"),
]


def ensure_ffmpeg() -> str:
    """FFmpeg'ni PATH ga qo'shadi va ishga tushirish yo'lini qaytaradi."""
    if os.path.isdir(WINDOWS_FFMPEG_BIN) and WINDOWS_FFMPEG_BIN not in os.environ.get("PATH", ""):
        os.environ["PATH"] = WINDOWS_FFMPEG_BIN + os.pathsep + os.environ.get("PATH", "")
    exe = shutil.which("ffmpeg") or "ffmpeg"
    if exe and "IMAGEIO_FFMPEG_EXE" not in os.environ:
        os.environ["IMAGEIO_FFMPEG_EXE"] = exe
    return exe


def _first_existing(paths: list, what: str) -> str:
    for p in paths:
        if p and os.path.exists(p):
            return p
    raise FileNotFoundError(f"{what} topilmadi. Linux'da o'rnating: sudo apt install -y fonts-dejavu-core")


def font_bold() -> str:
    return _first_existing(BOLD_FONTS, "Qalin shrift")


def font_regular() -> str:
    return _first_existing(REGULAR_FONTS, "Oddiy shrift")
