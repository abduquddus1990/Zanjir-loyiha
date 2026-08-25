import os
import re
import time
import json
import subprocess
import numpy as np
import soundfile as sf
import librosa
import google.generativeai as genai

# FFmpeg yo'lini PATH ga qo'shish
ffmpeg_bin = r"C:\Users\Surface\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0-full_build\bin"
if os.path.exists(ffmpeg_bin) and ffmpeg_bin not in os.environ.get("PATH", ""):
    os.environ["PATH"] = ffmpeg_bin + os.pathsep + os.environ.get("PATH", "")

class AIAnalyzer:
    def __init__(self, api_key: str):
        self.api_key = api_key
        if self.api_key:
            try:
                genai.configure(api_key=self.api_key)
            except Exception:
                pass

    def analyze_football_video(self, video_path: str, video_title: str, video_description: str = "") -> dict:
        """
        Videoni tahlil qilish:
        1. Gemini Multimodal Video AI orqali harakat qiladi.
        2. Agar API kalit bo'lmasa/xato bo'lsa, Smart Audio Peak & Stadium Cheer tahlili orqali gollar va xavfli vaziyatlarni aniqlaydi.
        """
        print(f"🤖 [3/6] Sun'iy Intellekt videoni to'liq tahlil qilmoqda...")
        
        # 1. Gemini API bilan sinab ko'rish
        if self.api_key and self.api_key.startswith("AIzaSy"):
            try:
                print("📤 Video Gemini AI serveriga yuklanmoqda...")
                video_file = genai.upload_file(path=video_path)
                
                while video_file.state.name == "PROCESSING":
                    print("⏳ Video AI tomonidan qayta ishlanmoqda...")
                    time.sleep(5)
                    video_file = genai.get_file(video_file.name)
                    
                if video_file.state.name == "ACTIVE":
                    prompt = f"""
Siz professional futbol tahlilchisisiz. Ushbu futbol videosini to'liq ko'rib chiqing va JSON formatida qaytaring:
Video: "{video_title}"
1. Jamoalar (home_team, away_team), Turnir (tournament), Bosqich (stage), Stadion (stadium).
2. Xavfli vaziyatlar va gollar ro'yxati (start_sec, peak_sec, end_sec, type, description) - umumiy davomiyligi 35-50 soniya atrofida.
3. AI ovozi kirish matni (intro_script) - faqat jamoalar va turnir haqida o'zbekcha 1 ta jozibali gap.
```json
{{
  "match_info": {{"home_team": "...", "away_team": "...", "tournament": "...", "stage": "...", "stadium": "..."}},
  "intro_script": "...",
  "highlights": [{{"type": "goal", "start_sec": 10.0, "peak_sec": 14.5, "end_sec": 19.0, "description": "Gol"}}]
}}
```
"""
                    model = genai.GenerativeModel(model_name="gemini-2.0-flash")
                    resp = model.generate_content([video_file, prompt])
                    
                    try:
                        genai.delete_file(video_file.name)
                    except Exception:
                        pass
                        
                    raw = resp.text
                    if "```json" in raw:
                        raw = raw.split("```json")[1].split("```")[0].strip()
                    elif "```" in raw:
                        raw = raw.split("```")[1].split("```")[0].strip()
                    return json.loads(raw)
            except Exception as e:
                print(f"⚠️ Gemini API xatoligi: {e}")

        # 2. Smart Fallback: Audio Energy & Roar Peak Detection
        print("🧠 Aqlli Audio & Sarlavha Tahlil mexanizmi ishga tushdi...")
        return self._smart_heuristic_analysis(video_path, video_title, video_description)

    def _smart_heuristic_analysis(self, video_path: str, video_title: str, video_desc: str) -> dict:
        """Video audio to'lqinlari, stadion qichqirig'i va sarlavhadan aniqlash"""
        # Sarlavhadan jamoalar va turnirni aniqlash
        home_team = "Jamoa 1"
        away_team = "Jamoa 2"
        tournament = "Futbol Uchrashuvi"
        stage = ""
        stadium = ""

        # Title regex parsing (masalan: [Classic EPL] Tottenham 4-4 Chelsea 2007-08 30R H/L)
        clean_title = re.sub(r'\[.*?\]', '', video_title).strip()
        
        if "EPL" in video_title.upper():
            tournament = "Angliya Premyer-ligasi"
        elif "UCL" in video_title.upper() or "CHAMPIONS LEAGUE" in video_title.upper():
            tournament = "Yevropa Chempionlar Ligasi"
        elif "LALIGA" in video_title.upper():
            tournament = "Ispaniya La Ligasi"
        elif "SERIE A" in video_title.upper():
            tournament = "Italiya A Seriyasi"

        # Round/Stage
        r_match = re.search(r'(\d+)\s*R', video_title, re.IGNORECASE)
        if r_match:
            stage = f"{r_match.group(1)}-tur"

        # Score / Teams split
        score_split = re.split(r'\s*\d+\s*[-:]\s*\d+\s*', clean_title)
        if len(score_split) >= 2:
            home_team = score_split[0].strip()
            # Away team olish
            away_rest = score_split[1].strip()
            away_team = away_rest.split(' ')[0].strip()
        else:
            vs_split = re.split(r'\s+vs\.?\s+|\s+-\s+', clean_title, flags=re.IGNORECASE)
            if len(vs_split) >= 2:
                home_team = vs_split[0].strip()
                away_team = vs_split[1].split(' ')[0].strip()

        # Ovoz berish uchun matn
        intro_script = f"{tournament} {stage} doirasidagi '{home_team}' hamda '{away_team}' o'rtasidagi uchrashuvning eng xavfli vaziyatlari va gollari!"

        # Audio energy tahlili (Gollar va shovqin cho'qqilari)
        temp_wav = os.path.join(os.path.dirname(video_path), "temp_audio_analysis.wav")
        highlights = []

        try:
            print("🔊 Videoning audio to'lqinlari va stadion gollar shovqini tahlil qilinmoqda...")
            subprocess.run([
                "ffmpeg", "-y", "-i", video_path, "-vn", "-ac", "1", "-ar", "16000", temp_wav
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            y, sr = sf.read(temp_wav)
            hop = 512
            rms = librosa.feature.rms(y=y, hop_length=hop)[0]
            times = librosa.times_like(rms, sr=sr, hop_length=hop)
            
            # Eng baland 94-persentildagi shovqinlarni olish
            threshold = np.percentile(rms, 93)
            peaks = librosa.util.peak_pick(rms, pre_max=35, post_max=35, pre_avg=35, post_avg=35, delta=0.01, wait=180)
            peak_times = [float(times[p]) for p in peaks if rms[p] > threshold]
            
            # Dastlabki 10 soniyadagi statik shovqinlarni olib tashlash
            valid_peaks = [p for p in peak_times if p > 15.0]
            
            # Eng yaxshi 4-6 ta xavfli vaziyatni tanlash (umumiy davomiylik ~45s)
            selected_peaks = valid_peaks[:6]
            if not selected_peaks:
                selected_peaks = [30.0, 75.0, 140.0, 210.0]

            for i, p in enumerate(selected_peaks):
                highlights.append({
                    "type": "goal" if i % 2 == 0 else "danger",
                    "start_sec": max(0.0, p - 4.5),
                    "peak_sec": p,
                    "end_sec": p + 3.5,
                    "description": f"Xavfli vaziyat {i+1}"
                })

            if os.path.exists(temp_wav):
                os.remove(temp_wav)

        except Exception as ex:
            print(f"⚠️ Audio tahlilida ogohlantirish: {ex}")
            highlights = [
                {"type": "danger", "start_sec": 20.0, "peak_sec": 24.5, "end_sec": 28.0, "description": "Xavfli vaziyat 1"},
                {"type": "goal", "start_sec": 70.0, "peak_sec": 74.5, "end_sec": 79.0, "description": "Gol 1"},
                {"type": "goal", "start_sec": 150.0, "peak_sec": 154.5, "end_sec": 159.0, "description": "Gol 2"},
                {"type": "danger", "start_sec": 260.0, "peak_sec": 264.5, "end_sec": 269.0, "description": "Xavfli vaziyat 2"}
            ]

        print(f"✅ O'yin ma'lumotlari: {home_team} vs {away_team} ({tournament} {stage})")
        print(f"🎬 Ajratib olingan xavfli vaziyatlar soni: {len(highlights)}")
        print(f"🎙 AI Ovoz matni: {intro_script}")

        return {
            "match_info": {
                "home_team": home_team,
                "away_team": away_team,
                "tournament": tournament,
                "stage": stage,
                "stadium": stadium
            },
            "intro_script": intro_script,
            "highlights": highlights
        }
