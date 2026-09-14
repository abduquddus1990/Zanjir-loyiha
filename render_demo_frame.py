import os, cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont

base_dir = r"C:\Zanjir-loyiha"
in_frame = os.path.join(base_dir, "downloads", "instagram_reels", "frame_2s.jpg")
frame = cv2.imread(in_frame)

# 1. Crop original video footage (y=848..1920, x=0..1080)
footage = frame[848:1920, 0:1080] # shape (1072, 1080, 3)

# 2. Create new canvas 1080x1920 (black background)
canvas = np.zeros((1920, 1080, 3), dtype=np.uint8)

# 3. Place footage centered vertically (y=424..1496)
target_y = (1920 - 1072) // 2 # 424
canvas[target_y:target_y+1072, 0:1080] = footage

# 4. Convert to PIL for typography
img_pil = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
draw = ImageDraw.Draw(img_pil)

# Fonts
font_title = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 46)
font_sub = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 40)
font_brand = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 28)

# Molochniy oq rang: (250, 246, 238)
milky_white = (250, 246, 238)
gold_accent = (255, 215, 0)

# O'zbekcha sarlavha:
lines = [
    ("Kichik bola o'yin oldidan to'pni olib qochdi,", milky_white),
    ("bo'sh darvozaga gol urdi va", milky_white),
    ("butun stadion olqishladi! 👏", gold_accent)
]

start_y = 150
for line_text, color in lines:
    bbox = draw.textbbox((0, 0), line_text, font=font_title)
    text_w = bbox[2] - bbox[0]
    draw.text(((1080 - text_w) / 2, start_y), line_text, font=font_title, fill=color)
    start_y += 72

# Brand bottom
draw.text((1080/2, 1600), "@retrofootball_official", font=font_brand, fill=(180, 180, 180), anchor="mm")

# Save test remastered frame
out_file = os.path.join(base_dir, "downloads", "instagram_reels", "test_remastered_frame.jpg")
img_pil.save(out_file, quality=95)
print('Saved test remastered frame to:', out_file)
