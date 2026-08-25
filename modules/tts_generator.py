import os
import asyncio
import edge_tts
import subprocess

# FFmpeg yo'lini PATH ga qo'shish
ffmpeg_bin = r"C:\Users\Surface\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0-full_build\bin"
if os.path.exists(ffmpeg_bin) and ffmpeg_bin not in os.environ.get("PATH", ""):
    os.environ["PATH"] = ffmpeg_bin + os.pathsep + os.environ.get("PATH", "")

class TTSGenerator:
    def __init__(self, voice="uz-UZ-MadinaNeural", output_dir="downloads"):
        self.voice = voice
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    async def generate_intro_speech(self, text: str, output_name="intro_voice.mp3") -> tuple[str, float]:
        """
        AI ovozini (Edge-TTS) hosil qiladi va uning davomiyligini (soniyalarda) qaytaradi.
        """
        output_path = os.path.join(self.output_dir, output_name)
        print(f"🎙 [5/6] AI Ovoz generatsiya qilinmoqda: '{text}' (Ovoz: {self.voice})")
        
        communicate = edge_tts.Communicate(text, self.voice)
        await communicate.save(output_path)
        
        # Audio davomiyligini aniqlash
        duration = self._get_audio_duration(output_path)
        print(f"✅ AI Ovoz tayyor ({duration:.2f} soniya): {output_path}")
        return output_path, duration

    def _get_audio_duration(self, audio_path: str) -> float:
        """FFprobe orqali audio davomiyligini soniyalarda oladi"""
        cmd = f'ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "{audio_path}"'
        try:
            res = subprocess.check_output(cmd, shell=True).decode('utf-8').strip()
            return float(res)
        except Exception:
            return 5.0
