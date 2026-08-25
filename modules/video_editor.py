import os
import subprocess
import json

# FFmpeg yo'lini PATH ga qo'shish
ffmpeg_bin = r"C:\Users\Surface\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0-full_build\bin"
if os.path.exists(ffmpeg_bin) and ffmpeg_bin not in os.environ.get("PATH", ""):
    os.environ["PATH"] = ffmpeg_bin + os.pathsep + os.environ.get("PATH", "")

class VideoEditor:
    def __init__(self, output_dir="output", temp_dir="downloads"):
        self.output_dir = output_dir
        self.temp_dir = temp_dir
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(self.temp_dir, exist_ok=True)

    def assemble_and_render_shorts(
        self,
        source_video: str,
        highlights: list,
        intro_audio: str,
        intro_duration: float,
        intro_text: str,
        music_path: str,
        music_offset_sec: float,
        output_filename: str = "final_shorts.mp4"
    ) -> str:
        """
        Barcha segmentlarni xronologik qirqib, yuqori tezlikdagi 9:16 montaj,
        musiqiy zarba va AI ovozini sinxronlashtirib yakuniy Shorts videosini render qiladi.
        """
        print("🎬 [6/6] FFmpeg: 9:16 Montaj, Beat-Sync va Render jarayoni boshlandi...")
        output_path = os.path.join(self.output_dir, output_filename)
        
        # 1. Har bir xavfli vaziyat segmentini alohida qirqib olish
        segment_files = []
        concat_list_file = os.path.join(self.temp_dir, "concat_list.txt")
        
        for idx, h in enumerate(highlights):
            start = max(0, float(h.get("start_sec", 0)))
            end = float(h.get("end_sec", start + 7))
            duration = end - start
            if duration <= 1:
                duration = 6.0
                
            seg_name = os.path.join(self.temp_dir, f"seg_{idx:02d}.mp4")
            cut_cmd = [
                "ffmpeg", "-y",
                "-ss", str(start),
                "-i", source_video,
                "-t", str(duration),
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20",
                "-c:a", "aac", "-b:a", "192k",
                seg_name
            ]
            subprocess.run(cut_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if os.path.exists(seg_name) and os.path.getsize(seg_name) > 1000:
                segment_files.append(seg_name)

        if not segment_files:
            raise RuntimeError("Hech qanday video segmenti qirqilmadi!")

        # 2. Segmentlarni ketma-ket ulash (Concat)
        with open(concat_list_file, "w", encoding="utf-8") as f:
            for seg in segment_files:
                f.write(f"file '{os.path.abspath(seg).replace(chr(92), '/')}'\n")

        joined_raw_video = os.path.join(self.temp_dir, "highlights_joined.mp4")
        concat_cmd = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", concat_list_file,
            "-c", "copy",
            joined_raw_video
        ]
        subprocess.run(concat_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        # 3. Matnni xavfsiz tozalash
        clean_text = (
            intro_text.replace("'", "")
            .replace('"', "")
            .replace(":", " -")
            .replace("\\", "")
            .replace("%", "")
        )

        music_start_ss = max(0.0, music_offset_sec)
        intro_end = intro_duration + 0.5
        
        # Windows shrift fayli
        font_path = r"C\:/Windows/Fonts/arialbd.ttf"
        font_filter = f":fontfile='{font_path}'" if os.path.exists(r"C:\Windows\Fonts\arialbd.ttf") else ""

        # Tezlashtirilgan blur filtri (scale=270:480 -> blur -> upscale 1080x1920)
        filter_complex_str = (
            f"[0:v]scale=270:480:force_original_aspect_ratio=increase,boxblur=5:5,scale=1080:1920,crop=1080:1920[bg];"
            f"[0:v]scale=1080:1920:force_original_aspect_ratio=decrease[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,"
            f"drawtext=text='{clean_text}'{font_filter}:fontcolor=yellow:fontsize=40:x=(w-text_w)/2:y=h-480:"
            f"enable='between(t,0,{intro_end + 1.0})':box=1:boxcolor=black@0.75:boxborderw=12[v_out];"
            f"[0:a]volume=0.35[stadium_a];"
            f"[1:a]volume=1.7[intro_a];"
            f"[2:a]volume=0.55[music_a];"
            f"[stadium_a][intro_a][music_a]amix=inputs=3:duration=first:dropout_transition=2[a_out]"
        )

        ffmpeg_cmd = [
            "ffmpeg", "-y",
            "-i", joined_raw_video,
            "-i", intro_audio,
            "-ss", str(music_start_ss),
            "-i", music_path,
            "-filter_complex", filter_complex_str,
            "-map", "[v_out]",
            "-map", "[a_out]",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "22",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            output_path
        ]

        print("⚙️ FFmpeg tezkor render boshlandi...")
        subprocess.run(ffmpeg_cmd, check=True)
        print(f"🎉 SHORTS TAYYOR BO'LDI: {output_path}")
        return output_path
