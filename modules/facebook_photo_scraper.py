import os
import sys
import json
import requests
from PIL import Image, ImageDraw, ImageFont

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

class FacebookPhotoPoster:
    def __init__(self, config_path=None):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.config_path = config_path or os.path.join(base_dir, "config.json")
        self.base_dir = base_dir
        self.output_dir = os.path.join(base_dir, "output")
        self.config = self._load_config()
        self.bot_token = self.config.get("telegram_bot_token")
        self.telegram_channel = self.config.get("telegram_channel", "@retrofootball_official")
        self.watermark = self.config.get("watermark", "@retrofootball_official")

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def add_watermark_to_image(self, input_image_path: str, output_image_path: str = None) -> str:
        """Rasmning pastki qismiga zamonaviy @retrofootball_official brendingini o'rnatadi"""
        if not output_image_path:
            output_image_path = input_image_path.replace(".jpg", "_watermarked.jpg").replace(".png", "_watermarked.png")

        try:
            image = Image.open(input_image_path).convert("RGBA")
            width, height = image.size

            overlay = Image.new("RGBA", image.size, (255, 255, 255, 0))
            draw = ImageDraw.Draw(overlay)

            # Shrift o'lchami (rasm hajmiga moslashtirilgan)
            font_size = max(24, int(height * 0.035))
            font = None
            font_candidates = [
                r"C:\Windows\Fonts\seguisb.ttf",
                r"C:\Windows\Fonts\arialbd.ttf",
                r"C:\Windows\Fonts\arial.ttf"
            ]
            for f_path in font_candidates:
                if os.path.exists(f_path):
                    try:
                        font = ImageFont.truetype(f_path, font_size)
                        break
                    except Exception:
                        pass
            if not font:
                font = ImageFont.load_default()

            text = self.watermark
            
            # Matn koordinatalarini hisoblash (Pastki o'ng yoki chap burchak)
            bbox = draw.textbbox((0, 0), text, font=font)
            text_w = bbox[2] - bbox[0]
            text_h = bbox[3] - bbox[1]

            padding = int(font_size * 0.4)
            x = width - text_w - padding * 3
            y = height - text_h - padding * 3

            # Yarim shaffof qora fon (Pill box)
            box_coords = [
                x - padding,
                y - padding,
                x + text_w + padding,
                y + text_h + padding
            ]
            draw.rounded_rectangle(box_coords, radius=8, fill=(0, 0, 0, 160))

            # Neon Sariq matn (#FFE600)
            draw.text((x, y), text, font=font, fill=(255, 230, 0, 255))

            # Birlashtirish
            watermarked = Image.alpha_composite(image, overlay).convert("RGB")
            watermarked.save(output_image_path, "JPEG", quality=95)
            print(f"🖼 [Watermark] Rasmga brending o'rnatildi: {output_image_path}")
            return output_image_path
        except Exception as e:
            print(f"⚠️ Rasmga suv belgisi qo'yishda xatolik: {e}")
            return input_image_path

    def post_photo_to_telegram(self, image_path: str, caption: str) -> bool:
        """Telegram kanaliga rasmli post chiqarish"""
        url = f"https://api.telegram.org/bot{self.bot_token}/sendPhoto"
        try:
            with open(image_path, "rb") as f:
                data = {
                    "chat_id": self.telegram_channel,
                    "caption": caption[:1024],
                    "parse_mode": "HTML"
                }
                res = requests.post(url, data=data, files={"photo": f}, timeout=60).json()
                if res.get("ok"):
                    print("✅ [Telegram] Rasmli post muvaffaqiyatli kanalga e'lon qilindi!")
                    return True
                else:
                    print(f"⚠️ Telegram post xatoligi: {res}")
        except Exception as e:
            print(f"⚠️ Telegram rasm yuklashda xatolik: {e}")
        return False

    def post_photo_to_instagram(self, image_path: str, caption: str) -> str | None:
        """Instagram profiliga rasmli post chiqarish (instagrapi orqali)"""
        from modules.instagram_direct_uploader import InstagramDirectUploader
        ig = InstagramDirectUploader(config_path=self.config_path)
        if not ig.login():
            return None

        try:
            print(f"📸 [Instagram Photo] Rasm Instagramga e'lon qilinmoqda...")
            media = ig.client.photo_upload(image_path, caption=caption[:2200])
            media_id = getattr(media, "id", None) or getattr(media, "pk", "OK")
            print(f"🎉 INSTAGRAMGA RASMLI POST E'LON QILINDI! (Media ID: {media_id})")
            return str(media_id)
        except Exception as e:
            print(f"⚠️ Instagram rasmli post xatoligi: {e}")
            return None
