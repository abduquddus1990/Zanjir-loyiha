import os
import sys
import re
import random
import subprocess
from datetime import datetime

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# FFmpeg va Python yo'llarini sozlash
ffmpeg_bin = r"C:\Users\Surface\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0-full_build\bin"
py_scripts = r"C:\Users\Surface\AppData\Local\Programs\Python\Python311\Scripts"
for p in [ffmpeg_bin, py_scripts]:
    if os.path.exists(p) and p not in os.environ.get("PATH", ""):
        os.environ["PATH"] = p + os.pathsep + os.environ.get("PATH", "")

class ShortsUniquifier:
    def __init__(self, downloads_dir="downloads", output_dir="output", music_dir="music", watermark="@retrofootball_official"):
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.downloads_dir = os.path.join(self.base_dir, downloads_dir) if not os.path.isabs(downloads_dir) else downloads_dir
        self.output_dir = os.path.join(self.base_dir, output_dir) if not os.path.isabs(output_dir) else output_dir
        self.music_dir = os.path.join(self.base_dir, music_dir) if not os.path.isabs(music_dir) else music_dir
        self.watermark = watermark
        
        os.makedirs(self.downloads_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(self.music_dir, exist_ok=True)

    def _get_video_duration(self, video_path: str) -> float:
        cmd = f'ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "{video_path}"'
        try:
            res = subprocess.check_output(cmd, shell=True).decode('utf-8').strip()
            return float(res)
        except Exception:
            return 45.0

    def download_short(self, url: str) -> tuple[str, str]:
        """YouTube Shorts videosini eng yuqori sifatda (Full HD 1080x1920) yuklab oladi"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_name = f"short_raw_{timestamp}.mp4"
        output_path = os.path.join(self.downloads_dir, output_name)
        
        print(f"📥 [1/4] YouTube Shorts yuklab olinmoqda: {url}")
        
        cmd_meta = f'yt-dlp --extractor-args "youtube:player_client=android,ios" --dump-json --no-playlist "{url}"'
        video_title = "Retro Football Highlight"
        try:
            res = subprocess.check_output(cmd_meta, shell=True, stderr=subprocess.DEVNULL).decode('utf-8', errors='ignore')
            import json
            data = json.loads(res)
            video_title = data.get("title", "Retro Football Highlight")
        except Exception:
            pass

        cmd_download = (
            f'yt-dlp --format-sort "res:1080,vcodec:h264,fps:60" '
            f'-f "bestvideo+bestaudio/best" --merge-output-format mp4 '
            f'--force-overwrites --no-playlist -o "{output_path}" "{url}"'
        )
        subprocess.run(cmd_download, shell=True, check=True)
        print(f"✅ Video 1080p Full HD sifatda yuklab olindi: {video_title}")
        return output_path, video_title

    def generate_cover_thumbnail(self, video_path: str, output_base: str) -> str:
        """Videoning eng jo'shqin va qiziq daqiqasidan avtomatik chiroyli oblozka (thumbnail) hosil qiladi"""
        thumb_path = output_base.replace(".mp4", "_cover.jpg")
        duration = self._get_video_duration(video_path)
        # Videoning 20-30% vaqtidagi eng qizg'in kadrni olish
        sample_time = min(duration * 0.25, 4.0)
        
        cmd = [
            "ffmpeg", "-y",
            "-ss", str(sample_time),
            "-i", video_path,
            "-vf", "eq=contrast=1.1:saturation=1.15,unsharp=5:5:1.0",
            "-vframes", "1",
            "-q:v", "2",
            thumb_path
        ]
        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(f"🖼 [Oblozka] Jozibador cover rasm tayyorlandi: {thumb_path}")
            return thumb_path
        except Exception as e:
            print(f"⚠️ Oblozka olishda ogohlantirish: {e}")
            return ""

    def process_and_uniquify(self, raw_video_path: str, video_title: str) -> tuple[str, str]:
        """
        Anti-Copyright & Uniquification Pipeline:
        1. Delogo (RR va boshqa dastlabki logolarni tozalash)
        2. Mikro-Tezlik (1.035x) + Mikro-Masshtab (2.5% zoom) + Ranglar
        3. Zamonaviy Neon sariq @retrofootball_official brendingi
        4. Orqa fonga yangi yuqori sifatli Phonk/Bass musiqa mikser qilinadi (0.85x volume)
        5. Avtomatik chiroyli oblozka (cover thumbnail)
        6. Telegram 50MB limitiga mos dinamik bitrate
        """
        print("⚡ [2/4] Algoritmga qarshi o'zgartirishlar, logo tozalash va brending qo'llanilmoqda...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_filename = f"retro_{timestamp}.mp4"
        output_path = os.path.join(self.output_dir, output_filename)

        duration = self._get_video_duration(raw_video_path)
        target_bitrate_kbps = min(4500, int((38 * 8192) / max(1, duration)))
        maxrate_kbps = int(target_bitrate_kbps * 1.2)
        bufsize_kbps = int(target_bitrate_kbps * 1.8)

        # Musiqa faylini tanlash
        music_files = [os.path.join(self.music_dir, f) for f in os.listdir(self.music_dir) if f.endswith(('.mp3', '.wav'))]
        chosen_music = random.choice(music_files) if music_files else None

        # Zamonaviy UEFA Chempionlar Ligasi stadion foni
        stadium_bg = os.path.join(self.base_dir, "assets", "stadium_bg.jpg")

        # Windows va Linux shriftlarini tanlash
        if os.name == 'nt':
            font_path = r"C\:/Windows/Fonts/arialbd.ttf"
            if not os.path.exists(r"C:\Windows\Fonts\arialbd.ttf"):
                font_path = r"C\:/Windows/Fonts/seguisb.ttf"
        else:
            font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
            if not os.path.exists(font_path):
                font_path = "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"

        speed = 1.035

        if os.path.exists(stadium_bg):
            filter_complex = (
                f"[1:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920:0:150,"
                f"eq=brightness=-0.12:contrast=1.12[bg];"
                f"[0:v]setpts=PTS/{speed},scale=1080:-2,"
                f"eq=contrast=1.06:brightness=0.01:saturation=1.08[fg];"
                f"[bg][fg]overlay=(W-w)/2:(H-h)/2[comp];"
                f"[comp]delogo=x=640:y=1350:w=240:h=75:show=0,"
                f"drawtext=text='{self.watermark}':fontfile='{font_path}':fontcolor=#FFE600:fontsize=36:"
                f"x=(w-text_w)/2:y=h-180:box=1:boxcolor=black@0.65:boxborderw=12:shadowcolor=black@0.7:shadowx=2:shadowy=2[v_out]"
            )
            inputs = ["-i", raw_video_path, "-loop", "1", "-i", stadium_bg]
        else:
            filter_complex = (
                f"[0:v]delogo=x=465:y=1435:w=150:h=70:show=0,"
                f"setpts=PTS/{speed},"
                f"scale=1.03*iw:1.03*ih,"
                f"crop=iw/1.03:ih/1.03,"
                f"eq=contrast=1.06:brightness=0.01:saturation=1.08,"
                f"drawtext=text='{self.watermark}':fontfile='{font_path}':fontcolor=#FFE600:fontsize=34:"
                f"x=45:y=h-220:box=1:boxcolor=black@0.65:boxborderw=10:shadowcolor=black@0.7:shadowx=2:shadowy=2[v_out]"
            )
            inputs = ["-i", raw_video_path]

        if chosen_music:
            print(f"🎵 [3/4] Fon musiqasi qo'shilmoqda (Musiqa: 0.30x, Sharhlovchi: 0.80x): {os.path.basename(chosen_music)}")
            music_input_idx = 2 if os.path.exists(stadium_bg) else 1
            audio_filter = (
                f"[0:a]atempo={speed},volume=0.80[orig_a];"
                f"[{music_input_idx}:a]volume=0.30[music_a];"
                f"[orig_a][music_a]amix=inputs=2:duration=first:dropout_transition=2[a_out]"
            )
            ffmpeg_cmd = [
                "ffmpeg", "-y",
                *inputs,
                "-stream_loop", "-1", "-i", chosen_music,
                "-filter_complex", f"{filter_complex};{audio_filter}",
                "-map", "[v_out]",
                "-map", "[a_out]",
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-b:v", f"{target_bitrate_kbps}k",
                "-maxrate", f"{maxrate_kbps}k",
                "-bufsize", f"{bufsize_kbps}k",
                "-c:a", "aac",
                "-b:a", "128k",
                "-shortest",
                output_path
            ]
        else:
            ffmpeg_cmd = [
                "ffmpeg", "-y",
                "-i", raw_video_path,
                "-filter_complex", f"[0:v]{video_filters}[v_out];[0:a]atempo={speed}[a_out]",
                "-map", "[v_out]",
                "-map", "[a_out]",
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-b:v", f"{target_bitrate_kbps}k",
                "-maxrate", f"{maxrate_kbps}k",
                "-bufsize", f"{bufsize_kbps}k",
                "-c:a", "aac",
                "-b:a", "128k",
                output_path
            ]

        print(f"⚙️ Video render qilinmoqda (Bitrate: {target_bitrate_kbps} kbps)...")
        subprocess.run(ffmpeg_cmd, check=True)
        
        # Oblozka hosil qilish
        cover_image = self.generate_cover_thumbnail(output_path, output_path)
        
        print(f"🎉 TAYYOR BO'LDI: {output_path}")
        return output_path, cover_image
