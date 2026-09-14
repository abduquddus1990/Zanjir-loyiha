import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import os

in_dir = "downloads/instagram_albums/Dc8wfzIjSGB"
out_dir = "output/instagram_carousels/inflation_2026"
os.makedirs(out_dir, exist_ok=True)

font_impact_huge = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 92)
font_impact_large = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 74)
font_brand = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 34)
font_brand_top = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 26)

for idx in range(1, 7):
    p = os.path.join(in_dir, f"slide_{idx}.jpg")
    img_cv = cv2.imread(p)
    
    # 1. OpenCV Inpainting for top-left logo (x=50..130, y=40..100)
    mask = np.zeros(img_cv.shape[:2], dtype=np.uint8)
    mask[40:105, 50:135] = 255
    inpainted = cv2.inpaint(img_cv, mask, 5, cv2.INPAINT_TELEA)
    
    # Convert to PIL
    img_rgb = cv2.cvtColor(inpainted, cv2.COLOR_BGR2RGB)
    img = Image.fromarray(img_rgb)
    w, h = img.size # 1200 x 1500
    
    draw = ImageDraw.Draw(img)
    # Shaffof oq brend (top right)
    draw.text((w - 50, 60), "@retrofootball_official", font=font_brand_top, fill=(255, 255, 255, 170), anchor="rt")
    
    # 2. Slide 6 (Call to Action) ni to'liq o'zbekchaga o'girish
    if idx == 6:
        # y=850..1500 oralig'ida silliq qora gradient berish
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw_ov = ImageDraw.Draw(overlay)
        for y in range(850, 1060):
            alpha = int(255 * ((y - 850) / 210) ** 1.3)
            draw_ov.line([(0, y), (w, y)], fill=(0, 0, 0, min(255, alpha)))
        for y in range(1060, h):
            draw_ov.line([(0, y), (w, y)], fill=(0, 0, 0, 255))
            
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(img)
        
        # O'zbekcha Call to Action
        draw.text((w/2, 1130), "SHUNDAY SARA FAKTLAR VA", font=font_impact_large, fill=(0, 255, 60), anchor="mm")
        draw.text((w/2, 1225), "RETRO TARIX UCHUN", font=font_impact_huge, fill=(255, 255, 255), anchor="mm")
        draw.text((w/2, 1320), "BIZGA OBUNA BO'LING!", font=font_impact_large, fill=(0, 255, 60), anchor="mm")
        draw.text((w/2, 1420), "@retrofootball_official", font=font_brand, fill=(220, 220, 220), anchor="mm")
        
    out_file = os.path.join(out_dir, f"slide_{idx}.jpg")
    img.save(out_file, quality=95)
    print(f"Slide {idx} remastered -> {out_file}")

print("ALL_6_SLIDES_PERFECTLY_REMASTERED")
