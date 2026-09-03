import os
import sys
import re
import json
import random
import subprocess
from datetime import datetime

class ShortsUniquifier:
    def __init__(self, downloads_dir="downloads", output_dir="output", music_dir="music", watermark="RF"):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.base_dir = base_dir
        self.downloads_dir = downloads_dir if os.path.isabs(downloads_dir) else os.path.join(base_dir, downloads_dir)
        self.output_dir = output_dir if os.path.isabs(output_dir) else os.path.join(base_dir, output_dir)
        self.music_dir = music_dir if os.path.isabs(music_dir) else os.path.join(base_dir, music_dir)
        self.logos_dir = os.path.join(base_dir, "assets", "logos")
        self.watermark = watermark

        os.makedirs(self.downloads_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(self.music_dir, exist_ok=True)
        os.makedirs(self.logos_dir, exist_ok=True)

        self._init_club_mapping()

    def _init_club_mapping(self):
        """Klub nomlari va ularning logolari bog'lanmasi"""
        self.club_aliases = {
            "barcelona": ["barca", "barsa", "barcelona", "fcb", "blaugrana"],
            "real_madrid": ["real", "madrid", "real madrid", "rmcf", "merengues"],
            "atletico_madrid": ["atletico", "atletico madrid", "atm", "atleti"],
            "valencia": ["valencia"],
            "sevilla": ["sevilla"],
            "manchester_united": ["manchester united", "man utd", "man united", "mufc", "united", "myu"],
            "manchester_city": ["manchester city", "man city", "mcfc", "city"],
            "arsenal": ["arsenal", "gunners"],
            "chelsea": ["chelsea", "blues"],
            "liverpool": ["liverpool", "lfc", "reds"],
            "tottenham": ["tottenham", "spurs"],
            "juventus": ["juventus", "juve", "bianconeri"],
            "milan": ["ac milan", "milan", "rossoneri"],
            "inter": ["inter", "inter milan", "nerazzurri"],
            "roma": ["as roma", "roma"],
            "napoli": ["napoli"],
            "bayern": ["bayern", "bayern munich", "bayern munchen"],
            "dortmund": ["dortmund", "borussia dortmund", "bvb"],
            "psg": ["psg", "paris saint-germain", "paris"],
            "ajax": ["ajax"],
            "benfica": ["benfica"],
            "porto": ["porto"]
        }

    def detect_teams(self, title: str) -> tuple[str, str]:
        """Sarlavhadan ikkala jamoani aniqlab, ularning logolarini qaytaradi"""
        t_lower = title.lower()
        found_clubs = []

        for club_key, aliases in self.club_aliases.items():
            for alias in aliases:
                if re.search(r'\b' + re.escape(alias) + r'\b', t_lower):
                    if club_key not in found_clubs:
                        found_clubs.append(club_key)
                    break

        left_club = found_clubs[0] if len(found_clubs) > 0 else "barcelona"
        right_club = found_clubs[1] if len(found_clubs) > 1 else ("real_madrid" if left_club != "real_madrid" else "manchester_united")

        left_logo = os.path.join(self.logos_dir, f"{left_club}.png")
        right_logo = os.path.join(self.logos_dir, f"{right_club}.png")

        if not os.path.exists(left_logo):
            left_logo = os.path.join(self.logos_dir, "barcelona.png")
        if not os.path.exists(right_logo):
            right_logo = os.path.join(self.logos_dir, "real_madrid.png")

        return left_logo, right_logo

    def _get_video_duration(self, video_path: str) -> float:
        try:
            cmd = [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                video_path
            ]
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
            return float(res.stdout.strip())
        except Exception:
            return 30.0

    def process_and_uniquify(self, raw_video_path: str, video_title: str) -> tuple[str, str]:
        """
        Universal Premium 1080p Video Montaj Pipeline:
        1. Tepadagi va pastdagi begona sarlavhalar va xiraliklarni qirqib tashlash (Pure clean match footage)
        2. Barcha kanallardagi begona logolarni (RR, @FT2005xc, @GolazoGoal616, @ronaldoreacts) to'liq yo'qotish (delogo)
        3. Maydon markaziga HD shaffof klub logolari + 'VS' + toza o'yin sarlavhasini joylash
        4. O'ng yuqori burchakda estetik shaffof 'RF' logotipi
        5. Dinamik 808-bass musiqa + jonli sharhlovchi ovozi
        6. Telegram 50MB limitiga to'liq mos 1080p yuqori sifat
        """
        print(f"⚡ [2/4] Mukammal kadr, HD klub logolari va brending qo'llanilmoqda: {video_title}...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_filename = f"retro_{timestamp}.mp4"
        output_path = os.path.join(self.output_dir, output_filename)

        # Jamoalar logolarini aniqlash
        logo_left, logo_right = self.detect_teams(video_title)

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

        speed = 1.035
        clean_title = re.sub(r'[#@|].*', '', video_title).strip()
        if len(clean_title) > 42:
            clean_title = clean_title[:40] + "..."

        # Universal Filter Graph
        filter_complex = (
            f"[0:v]crop=1080:1280:0:430,scale=1080:1920,"
            f"delogo=x=600:y=1600:w=360:h=85:show=0,"
            f"delogo=x=300:y=990:w=480:h=60:show=0,"
            f"delogo=x=640:y=1350:w=240:h=75:show=0,"
            f"setpts=PTS/{speed},eq=contrast=1.06:brightness=0.01:saturation=1.08[main];"
            f"[1:v]scale=210:210[logo_left];"
            f"[2:v]scale=210:210[logo_right];"
            f"[main][logo_left]overlay=160:1440[s1];"
            f"[s1][logo_right]overlay=710:1440[s2];"
            f"[s2]drawtext=text='VS':fontfile='{font_path}':fontcolor=white:fontsize=52:"
            f"x=(w-text_w)/2:y=1520:shadowcolor=black@0.8:shadowx=3:shadowy=3,"
            f"drawtext=text='{clean_title}':fontfile='{font_path}':fontcolor=#FFE600:fontsize=36:"
            f"x=(w-text_w)/2:y=1730:shadowcolor=black@0.8:shadowx=2:shadowy=2,"
            f"drawtext=text='RF':fontfile='{font_path}':fontcolor=white@0.45:fontsize=44:"
            f"x=w-110:y=60:shadowcolor=black@0.4:shadowx=2:shadowy=2[v_out]"
        )

        inputs = ["-i", raw_video_path, "-i", logo_left, "-i", logo_right]

        if chosen_music:
            print(f"🎵 [3/4] Fon musiqasi qo'shilmoqda (Musiqa: 0.30x, Sharhlovchi: 0.80x): {os.path.basename(chosen_music)}")
            audio_filter = (
                f"[0:a]atempo={speed},volume=0.80[orig_a];"
                f"[3:a]volume=0.30[music_a];"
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
                "-b:v", "1850k",
                "-maxrate", "2200k",
                "-bufsize", "3000k",
                "-c:a", "aac",
                "-b:a", "128k",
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
                "-preset", "veryfast",
                "-b:v", "1850k",
                "-maxrate", "2200k",
                "-bufsize", "3000k",
                "-c:a", "aac",
                "-b:a", "128k",
                "-shortest",
                output_path
            ]

        print("⚙️ Video render qilinmoqda (Full HD 1080p)...")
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
