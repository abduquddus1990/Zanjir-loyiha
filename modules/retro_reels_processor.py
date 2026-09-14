import os
import sys
import json
import re
import subprocess
from PIL import Image, ImageDraw, ImageFont

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

ffmpeg_bin = r"C:\Users\Surface\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0-full_build\bin"
if os.path.exists(ffmpeg_bin) and ffmpeg_bin not in os.environ.get("PATH", ""):
    os.environ["PATH"] = ffmpeg_bin + os.pathsep + os.environ.get("PATH", "")

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\seguisb.ttf",
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf"
]

class RetroReelsProcessor:
    def __init__(self, base_dir=None):
        self.base_dir = base_dir or r"C:\Zanjir-loyiha"
        self.downloads_dir = os.path.join(self.base_dir, "downloads", "instagram_reels")
        self.output_dir = os.path.join(self.base_dir, "output")
        os.makedirs(self.downloads_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)

        self.font_path = self._get_best_font()
        self.milky_white = (252, 248, 240, 255)

    def _get_best_font(self) -> str:
        for f in FONT_CANDIDATES:
            if os.path.exists(f):
                return f
        return "arial.ttf"

    def download_reel(self, url: str) -> tuple[str, dict]:
        print(f"📥 Instagram Reel yuklab olinmoqda: {url}...")
        meta_cmd = f'yt-dlp --dump-json --no-playlist "{url}"'
        info = {}
        try:
            res = subprocess.check_output(meta_cmd, shell=True, stderr=subprocess.DEVNULL).decode('utf-8', errors='ignore')
            info = json.loads(res)
        except Exception as e:
            print(f"⚠️ Meta olishda xatolik: {e}")

        clean_id = info.get("id", "reel_" + re.sub(r'[^a-zA-Z0-9]', '', url)[-12:])
        target_path = os.path.join(self.downloads_dir, f"{clean_id}.mp4")

        dl_cmd = f'yt-dlp -f "bestvideo+bestaudio/best" --no-playlist -o "{target_path}" "{url}"'
        subprocess.run(dl_cmd, shell=True, check=True)
        print(f"✅ Video yuklandi: {target_path}")
        return target_path, info

    def create_text_overlay(self, uzbek_text: str, output_overlay_path: str, branding="@retrofootball_official"):
        """Kadrda matnsiz, faqatgina o'ng yuqori qismda mayin 3D ReF logotipi"""
        img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        try:
            righteous_path = os.path.join(self.base_dir, "assets", "fonts", "Righteous.ttf")
            font_ref = ImageFont.truetype(righteous_path if os.path.exists(righteous_path) else self.font_path, 38)
        except Exception:
            font_ref = ImageFont.load_default()

        # Variant 5: Floating ReF Wordmark on Top-Right
        ref_text = "ReF"
        ref_bbox = draw.textbbox((0, 0), ref_text, font=font_ref)
        ref_w = ref_bbox[2] - ref_bbox[0]
        ref_x = 1080 - ref_w - 45
        ref_y = 55
        for off in range(1, 5):
            draw.text((ref_x + off, ref_y + off), ref_text, font=font_ref, fill=(0, 0, 0, 130))
        draw.text((ref_x, ref_y), ref_text, font=font_ref, fill=(255, 252, 245, 245))

        img.save(output_overlay_path, "PNG")
        print(f"🎨 ReF logotipi qoplamasi tayyorlandi: {output_overlay_path}")
        return output_overlay_path

    def remaster_video(self, source_video_path: str, overlay_png_path: str, output_name: str) -> tuple[str, str]:
        out_video = os.path.join(self.output_dir, f"{output_name}.mp4")
        out_cover = os.path.join(self.output_dir, f"{output_name}_cover.jpg")

        filter_str = (
            "[0:v]crop=1080:1072:0:848,pad=1080:1920:0:424:black[bg];"
            "[bg][1:v]overlay=0:0[v]"
        )

        cmd = [
            "ffmpeg", "-y",
            "-i", source_video_path,
            "-i", overlay_png_path,
            "-filter_complex", filter_str,
            "-map", "[v]",
            "-map", "0:a?",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            out_video
        ]

        print(f"🎬 Video qayta ishlanmoqda: {out_video}...")
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        thumb_cmd = [
            "ffmpeg", "-y",
            "-ss", "00:00:02",
            "-i", out_video,
            "-vframes", "1",
            "-q:v", "2",
            out_cover
        ]
        subprocess.run(thumb_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        print(f"✅ Tayyor video: {out_video}")
        print(f"✅ Tayyor muqova: {out_cover}")
        return out_video, out_cover

    def publish_to_platforms(self, video_path: str, cover_path: str, yt_title: str, caption: str,
                             to_instagram=True, to_youtube=True, to_telegram=False) -> dict:
        results = {"instagram": None, "youtube": None, "telegram": None}

        if to_instagram:
            try:
                from modules.instagram_direct_uploader import InstagramDirectUploader
                uploader = InstagramDirectUploader()
                res = uploader.upload_reel(video_path, caption, cover_path)
                results["instagram"] = res
            except Exception as e:
                print(f"⚠️ Instagram yuklash xatoligi: {e}")

        if to_youtube:
            try:
                from modules.youtube_uploader import YouTubeUploader
                uploader = YouTubeUploader()
                res = uploader.upload_short(video_path, yt_title, caption)
                results["youtube"] = res
            except Exception as e:
                print(f"⚠️ YouTube yuklash xatoligi: {e}")

        if to_telegram:
            try:
                from modules.multi_publisher import MultiPlatformPublisher
                pub = MultiPlatformPublisher()
                res = pub.post_to_telegram_channel(video_path, yt_title, cover_path)
                results["telegram"] = res
            except Exception as e:
                print(f"⚠️ Telegram yuklash xatoligi: {e}")

        return results
