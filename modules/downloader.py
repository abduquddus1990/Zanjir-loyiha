import os
import json
import subprocess

# Python Scripts va FFmpeg yo'lini PATH ga qo'shish
ffmpeg_bin = r"C:\Users\Surface\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0-full_build\bin"
py_scripts = r"C:\Users\Surface\AppData\Local\Programs\Python\Python311\Scripts"
for p in [ffmpeg_bin, py_scripts]:
    if os.path.exists(p) and p not in os.environ.get("PATH", ""):
        os.environ["PATH"] = p + os.pathsep + os.environ.get("PATH", "")

class VideoDownloader:
    def __init__(self, downloads_dir="downloads"):
        self.downloads_dir = downloads_dir
        os.makedirs(self.downloads_dir, exist_ok=True)

    def get_video_info(self, url: str) -> dict:
        """Videoning meta-ma'lumotlari (nomi, tavsifi, davomiyligi, bo'limlari)ni oladi"""
        print(f"🔍 [1/6] Video meta-ma'lumotlari tahlil qilinmoqda: {url}")
        cmd = f'yt-dlp --dump-json --no-playlist "{url}"'
        try:
            res = subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL).decode('utf-8', errors='ignore')
            data = json.loads(res)
            return {
                "title": data.get("title", "Football Match"),
                "description": data.get("description", ""),
                "duration": data.get("duration", 0),
                "uploader": data.get("uploader", "Football"),
                "chapters": data.get("chapters", [])
            }
        except Exception as e:
            print(f"⚠️ Meta olishda xatolik: {e}")
            return {"title": "Football Match Highlights", "description": "", "duration": 600, "uploader": "Sports", "chapters": []}

    def download_full_video(self, url: str, output_name="source_match.mp4") -> str:
        """To'liq videoni yuklab oladi (AI tahlili va yuqori sifatli montaj uchun)"""
        output_path = os.path.join(self.downloads_dir, output_name)
        
        if os.path.exists(output_path) and os.path.getsize(output_path) > 1000000:
            print(f"⏩ [2/6] Video allaqachon yuklab olingan: {output_path}")
            return output_path

        print(f"📥 [2/6] Video to'liq yuklab olinmoqda: {output_path}")
        cmd = (
            f'yt-dlp -f "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best" '
            f'--force-overwrites --no-playlist -o "{output_path}" "{url}"'
        )
        subprocess.run(cmd, shell=True, check=True)
        print(f"✅ Video muvaffaqiyatli yuklandi: {output_path}")
        return output_path
        
        # 1080p yoki 720p mp4 formatda yuklash
        cmd = (
            f'yt-dlp -f "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best" '
            f'--force-overwrites --no-playlist -o "{output_path}" "{url}"'
        )
        subprocess.run(cmd, shell=True, check=True)
        print(f"✅ Video muvaffaqiyatli yuklandi: {output_path}")
        return output_path
