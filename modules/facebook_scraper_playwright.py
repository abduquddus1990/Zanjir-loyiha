import os
import sys
import re
import json
import time
import requests
from datetime import datetime
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

class FacebookCronicasScraper:
    def __init__(self, page_url="https://www.facebook.com/Cronicasdel10"):
        self.page_url = page_url
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.base_dir = base_dir
        self.output_dir = os.path.join(base_dir, "output")
        self.downloads_dir = os.path.join(base_dir, "downloads")
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(self.downloads_dir, exist_ok=True)

    def scrape_latest_post(self) -> dict | None:
        """Playwright orqali Facebook sahifasidan eng so'nggi rasm va ispancha matnni oladi"""
        print(f"🌐 [Facebook Scraper] Sahifa ochilmoqda: {self.page_url}...")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                viewport={"width": 1280, "height": 900},
                locale="es-ES"
            )
            page = context.new_page()
            try:
                page.goto(self.page_url, timeout=45000, wait_until="domcontentloaded")
                time.sleep(5)

                # Modal / cookie yopish agar bo'lsa
                try:
                    close_btn = page.query_selector('div[aria-label="Cerrar"], div[aria-label="Close"], [data-testid="cookie-policy-manage-dialog-accept-button"]')
                    if close_btn:
                        close_btn.click()
                except Exception:
                    pass

                # Post matnlarini qidirish
                posts = page.query_selector_all('div[dir="auto"]')
                extracted_text = ""
                for p_el in posts:
                    txt = p_el.inner_text().strip()
                    if len(txt) > 60 and not "¡BIENVENIDOS" in txt and not "Seguir" in txt:
                        extracted_text = txt
                        break

                # Post rasmini qidirish
                img_elements = page.query_selector_all('img[src*="scontent"], img[src*="fbcdn"]')
                img_url = None
                for img in img_elements:
                    src = img.get_attribute("src")
                    # Profil rasmi bo'lmagan, asosiy katta rasmni olish
                    if src and ("scontent" in src) and ("_n." in src or "dst-jpg" in src or "p720x720" in src or "p1080x1080" in src or "t39" in src):
                        img_url = src
                        break

                if not img_url and img_elements:
                    img_url = img_elements[0].get_attribute("src")

                print(f"📝 Topilgan ispancha matn: {extracted_text[:100]}...")
                print(f"🖼 Topilgan rasm: {img_url}")

                browser.close()
                if img_url:
                    return {
                        "text": extracted_text,
                        "image_url": img_url
                    }
            except Exception as e:
                print(f"⚠️ Playwright xatoligi: {e}")
                browser.close()
        return None

    def translate_to_english_and_format(self, spanish_text: str) -> str:
        """Ispancha hikoyani ta'sirchan inglizcha formatga tarjima qiladi"""
        if not spanish_text or len(spanish_text) < 20:
            return (
                "⚽ <b>The Art of Legendary Football</b>\n\n"
                "🔥 In the golden era of the beautiful game, passion ran deeper than glory. "
                "Every match was an epic duel written in the stars.\n\n"
                "<b>Follow us:</b>\n"
                '📺 <a href="https://youtube.com/@retrofootball_official">YouTube</a>\n'
                '📸 <a href="https://instagram.com/retrofootball_official">Instagram</a>\n'
                '📘 <a href="https://www.facebook.com/share/18ksBCaQxR/">Facebook</a>\n'
                '✈️ <a href="https://t.me/retrofootball_official">Telegram</a>'
            )

        # Matnni ingliz tiliga Google Translate API orqali tarjima qilish
        try:
            url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=es&tl=en&dt=t&q={requests.utils.quote(spanish_text)}"
            res = requests.get(url, timeout=10).json()
            translated_lines = [item[0] for item in res[0] if item and item[0]]
            english_text = "".join(translated_lines)
        except Exception:
            english_text = spanish_text

        caption = (
            f"⚽ <b>Iconic Football Chronicles</b>\n\n"
            f"🔥 {english_text}\n\n"
            f"<b>Follow us:</b>\n"
            f'📺 <a href="https://youtube.com/@retrofootball_official">YouTube</a>\n'
            f'📸 <a href="https://instagram.com/retrofootball_official">Instagram</a>\n'
            f'📘 <a href="https://www.facebook.com/share/18ksBCaQxR/">Facebook</a>\n'
            f'✈️ <a href="https://t.me/retrofootball_official">Telegram</a>'
        )
        return caption

    def download_and_watermark_image(self, image_url: str) -> str:
        """Rasmni yuklab oladi va @retrofootball_official brendingini o'rnatadi"""
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        raw_img = os.path.join(self.downloads_dir, f"fb_raw_{ts}.jpg")
        final_img = os.path.join(self.output_dir, f"fb_post_{ts}.jpg")

        r = requests.get(image_url, timeout=20)
        with open(raw_img, "wb") as f:
            f.write(r.content)

        from modules.facebook_photo_scraper import FacebookPhotoPoster
        poster = FacebookPhotoPoster()
        return poster.add_watermark_to_image(raw_img, final_img)
