"""Telegram admin bot va scheduler o'rtasida ishlaydigan vaqtida (runtime) holat fayli.

config.json scheduler ishga tushganda BIR MARTA o'qiladi - shuning uchun pauza/davom
kabi "hozir, qayta ishga tushirmasdan" ta'sir qilishi kerak bo'lgan tugmalar alohida,
kichik JSON faylda saqlanadi va scheduler har tsiklda uni qayta o'qiydi.
"""
import json
import os

CONTROLS_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "bot_controls.json")

DEFAULTS = {
    "koinot_instagram_enabled": True,
    "koinot_instagram_manual": False,  # True: video adminga yuboriladi, admin qo'lda joylaydi
    "koinot_youtube_enabled": True,
    "koinot_carousel_enabled": True,
    "veritas_youtube_enabled": True,
    "retrofootball_enabled": True,
    "retrofootball_youtube_enabled": True,
    "retrofootball_telegram_enabled": True,
    "retrofootball_instagram_enabled": True,
    "retro_photo_enabled": True,
    "telegram_mirror_enabled": True,
    "ig_repost_youtube_enabled": True,  # Instagram reels -> RetroFootball YouTube (tarjimasiz)
    "ufc_enabled": False,  # 2026-10-09: @ufc_hlights to'xtatilgan (nashr ham, montaj ham); qayta yoqish: /resume ufc
}


def read_controls() -> dict:
    if not os.path.exists(CONTROLS_PATH):
        return dict(DEFAULTS)
    try:
        with open(CONTROLS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        merged = dict(DEFAULTS)
        merged.update(data)
        return merged
    except Exception:
        return dict(DEFAULTS)


def write_controls(updates: dict) -> dict:
    data = read_controls()
    data.update(updates)
    os.makedirs(os.path.dirname(CONTROLS_PATH), exist_ok=True)
    with open(CONTROLS_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return data
