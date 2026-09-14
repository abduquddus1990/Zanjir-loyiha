import os
import sys
import re
import json
import random
import subprocess
from datetime import datetime

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

class ShortsUniquifier:
    def __init__(self, downloads_dir="downloads", output_dir="output", music_dir="music", watermark="retrofootball_official"):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.base_dir = base_dir
        self.downloads_dir = downloads_dir if os.path.isabs(downloads_dir) else os.path.join(base_dir, downloads_dir)
        self.output_dir = output_dir if os.path.isabs(output_dir) else os.path.join(base_dir, output_dir)
        self.music_dir = music_dir if os.path.isabs(music_dir) else os.path.join(base_dir, music_dir)
        self.watermark = watermark

        os.makedirs(self.downloads_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(self.music_dir, exist_ok=True)

    def download_short(self, url: str) -> tuple[str, str, str]:
        """yt-dlp orqali videoni yuklab olib, fayl yo'li, video_id va haqiqiy YouTube sarlavhasini qaytaradi"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        downloaded = os.path.join(self.downloads_dir, f"raw_{timestamp}.mp4")
        
        # 1. Asl sarlavha va ID ni olish
        cmd_info = [
            "yt-dlp",
            "--print", "id",
            "--print", "title",
            "--no-playlist",
            url
        ]
        res_info = subprocess.run(cmd_info, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
        lines = [line.strip() for line in res_info.stdout.strip().split("\n") if line.strip()]
        vid_id = lines[0] if len(lines) > 0 else f"vid_{timestamp}"
        title = lines[1] if len(lines) > 1 else "Retro Football Match"

        # 2. Videoni 1080p Full HD formatda yuklab olish
        cmd_dl = [
            "yt-dlp",
            "-f", "bestvideo[height>=1080]+bestaudio/bestvideo[height>=720]+bestaudio/bestvideo+bestaudio/best",
            "--merge-output-format", "mp4",
            "-o", downloaded,
            "--no-playlist",
            url
        ]
        subprocess.run(cmd_dl, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)

        if not os.path.exists(downloaded):
            matches = [os.path.join(self.downloads_dir, f) for f in os.listdir(self.downloads_dir) if f.startswith(f"raw_{timestamp}")]
            if matches:
                downloaded = matches[0]

        return downloaded, vid_id, title

    def process_and_uniquify(self, raw_video_path: str, video_title: str) -> tuple[str, str]:
        """
        Original Tabiiy Format Montaj Pipeline:
        1. Asl video hajmi va formatiga tegilmaydi (tepa va pastki ambient qismlar tabiiy holida saqlanadi).
        2. Faqat begona kanal suvbelgilari va linklari delogo qilinadi.
        3. Asosiy maydon ekranining chap pastki burchagiga 'retrofootball_official' shaffof oq yozuvi qo'yiladi.
        4. Jo'shqin 808-bass musiqa + jonli sharhlovchi ovozi birlashtiriladi.
        """
        print(f"⚡ [2/3] Tabiiy kadr, suvbelgilarini tozalash va shaffof brending: {video_title}...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_filename = f"retro_{timestamp}.mp4"
        output_path = os.path.join(self.output_dir, output_filename)

        # Musiqa tanlash
        music_files = [os.path.join(self.music_dir, f) for f in os.listdir(self.music_dir) if f.endswith(('.mp3', '.wav'))]
        chosen_music = random.choice(music_files) if music_files else None

        # Windows va Linux shriftlari
        if os.name == 'nt':
            font_path = r"C\:/Windows/Fonts/arialbd.ttf"
            if not os.path.exists(r"C:\Windows\Fonts\arialbd.ttf"):
                font_path = r"C\:/Windows/Fonts/seguisb.ttf"
        else:
            font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
            if not os.path.exists(font_path):
                font_path = "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"

        speed = 1.025

        # Asl formatni buzmasdan, faqat begona suvbelgilarini o'chirish va chap pastki burchakka shaffof brend qo'yish
        filter_complex = (
            f"[0:v]scale=1080:1920,"
            f"delogo=x=820:y=410:w=210:h=60:show=0,"
            f"delogo=x=620:y=1475:w=330:h=75:show=0,"
            f"delogo=x=440:y=1440:w=200:h=75:show=0,"
            f"delogo=x=600:y=1810:w=380:h=95:show=0,"
            f"delogo=x=2:y=440:w=75:h=85:show=0,"
            f"setpts=PTS/{speed},"
            f"drawtext=text='retrofootball_official':fontfile='{font_path}':fontcolor=white@0.65:fontsize=30:"
            f"x=35:y=1490:shadowcolor=black@0.45:shadowx=2:shadowy=2[v_out]"
        )

        inputs = ["-i", raw_video_path]

        if chosen_music:
            print(f"🎵 [3/3] Fon musiqasi qo'shilmoqda (Musiqa: 0.25x, Sharhlovchi: 0.85x): {os.path.basename(chosen_music)}")
            audio_filter = (
                f"[0:a]atempo={speed},volume=0.85[orig_a];"
                f"[1:a]volume=0.25[music_a];"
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
                "-preset", "faster",
                "-crf", "18",
                "-b:v", "5500k",
                "-maxrate", "7000k",
                "-bufsize", "9000k",
                "-c:a", "aac",
                "-b:a", "192k",
                "-shortest",
                output_path
            ]
        else:
            audio_filter = f"[0:a]atempo={speed}[a_out]"
            ffmpeg_cmd = [
                "ffmpeg", "-y",
                *inputs,
                "-filter_complex", f"{filter_complex};{audio_filter}",
                "-map", "[v_out]",
                "-map", "[a_out]",
                "-c:v", "libx264",
                "-preset", "faster",
                "-crf", "18",
                "-b:v", "5500k",
                "-maxrate", "7000k",
                "-bufsize", "9000k",
                "-c:a", "aac",
                "-b:a", "192k",
                "-shortest",
                output_path
            ]

        print("⚙️ Video render qilinmoqda...")
        subprocess.run(ffmpeg_cmd, check=True)

        # Jozibador oblozka (cover thumbnail)
        cover_path = output_path.replace(".mp4", "_cover.jpg")
        try:
            cover_cmd = [
                "ffmpeg", "-y",
                "-ss", "00:00:08",
                "-i", output_path,
                "-vframes", "1",
                "-q:v", "2",
                cover_path
            ]
            subprocess.run(cover_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(f"🖼 [Oblozka] Cover rasm tayyorlandi: {cover_path}")
        except Exception:
            cover_path = ""

        print(f"🎉 TAYYOR BO'LDI: {output_path}")
        return output_path, cover_path
