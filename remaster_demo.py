from PIL import Image, ImageDraw, ImageFont
import os

img_path = 'downloads/instagram_albums/Dc-5mhtDp-w/slide_9.jpg'
img = Image.open(img_path).convert('RGB')
w, h = img.size # 1080 x 1350

# 1. Begona logotipni tozalash (top right)
sky_patch = img.crop((880, 0, 970, 90))
img.paste(sky_patch, (980, 0))

# 2. Pastki gradientni yangilash: y=600 dan 720 gacha silliq tushadi, y=720 dan pastga to'liq qop-qora bo'ladi
overlay = Image.new('RGBA', (w, h), (0, 0, 0, 0))
draw_ov = ImageDraw.Draw(overlay)
for y in range(600, 750):
    alpha = int(255 * ((y - 600) / 150) ** 1.2)
    draw_ov.line([(0, y), (w, y)], fill=(0, 0, 0, min(255, alpha)))
for y in range(750, h):
    draw_ov.line([(0, y), (w, y)], fill=(0, 0, 0, 255))

img = Image.alpha_composite(img.convert('RGBA'), overlay).convert('RGB')
draw = ImageDraw.Draw(img)

# 3. Yangi o'zbekcha matn va sarlavha yozish
font_title = ImageFont.truetype('C:/Windows/Fonts/impact.ttf', 78)
font_sub = ImageFont.truetype('C:/Windows/Fonts/impact.ttf', 52)
font_brand = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 24)

# Title: O'ZBEKISTON (qizil)
draw.text((w/2, 820), "O'ZBEKISTON", font=font_title, fill=(235, 60, 60), anchor='mm')

# Subtitle (oq)
draw.text((w/2, 940), "MDH DA ENG YOSH AHOLIGA EGA", font=font_sub, fill=(255, 255, 255), anchor='mm')
draw.text((w/2, 1010), "BO'LGAN MAMLAKAT", font=font_sub, fill=(255, 255, 255), anchor='mm')

# Swipe / Footer
draw.text((w/2, 1260), "SURISH UCHUN SURING ->", font=font_brand, fill=(160, 160, 160), anchor='mm')

out_path = 'remastered_uzbek_slide9_clean.jpg'
img.save(out_path, quality=95)
print('Clean Remastered Uzbek slide saved successfully!')
