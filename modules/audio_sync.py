import os
import numpy as np
import librosa
import soundfile as sf

class AudioSyncEngine:
    def __init__(self, music_dir="music"):
        self.music_dir = music_dir
        os.makedirs(self.music_dir, exist_ok=True)

    def analyze_music_beat_drop(self, music_path: str) -> dict:
        """
        Musiqani (audio) tahlil qilib:
        1. BPM (tempo) ni aniqlaydi.
        2. Eng kuchli zarba (Bass Drop / Climax peak) soniyasini topadi.
        3. Ritm nuqtalarini (beats timestamps) qaytaradi.
        """
        print(f"🎵 [4/6] Musiqa ritmi va bass udar (beat drop) tahlil qilinmoqda: {os.path.basename(music_path)}")
        try:
            # 22050Hz da yuklab olish
            y, sr = librosa.load(music_path, sr=22050)
            
            # Onset envelope (tovush energiyasi o'zgarishi)
            onset_env = librosa.onset.onset_strength(y=y, sr=sr)
            
            # Tempo va beatlar
            tempo, beats = librosa.beat.beat_track(onset_envelope=onset_env, sr=sr)
            beat_times = librosa.frames_to_time(beats, sr=sr)
            
            # 3-20 soniyalar oralig'idagi eng katta kulminatsiya/bass zarbasini topish
            # (Odatda treklarning 'drop' qismi dastlabki 5-15 soniyalarda ro'y beradi)
            valid_frames = [b for b in beats if 3.0 <= librosa.frames_to_time(b, sr=sr) <= 25.0]
            if not valid_frames:
                valid_frames = beats[:10] if len(beats) > 0 else [0]
                
            drop_frame = max(valid_frames, key=lambda f: onset_env[f] if f < len(onset_env) else 0)
            drop_time = float(librosa.frames_to_time(drop_frame, sr=sr))
            
            tempo_val = float(tempo[0] if isinstance(tempo, (list, np.ndarray)) else tempo)
            print(f"🥁 Musiqa Tempi: {tempo_val:.1f} BPM | Asosiy zarba (Drop) vaqti: {drop_time:.2f}s")
            
            return {
                "tempo": tempo_val,
                "drop_time_sec": drop_time,
                "beat_times": beat_times.tolist(),
                "duration_sec": float(librosa.get_duration(y=y, sr=sr))
            }
        except Exception as e:
            print(f"⚠️ Audio tahlilida xatolik: {e}, standart 6.0s drop belgilandi.")
            return {"tempo": 120.0, "drop_time_sec": 6.0, "beat_times": [6.0, 12.0], "duration_sec": 60.0}

    def calculate_sync_alignment(self, music_drop_sec: float, video_climax_sec: float) -> float:
        """
        Videodagi gol/zarba soniyasi bilan musiqaning bass drop soniyasini
        bir-biriga to'liq sinxron (0.00s farq bilan) keltirish uchun musiqaning boshlanish siljishini hisoblaydi.
        """
        # Musiqa qancha vaqtdan boshlab kesilishi yoki kechiktirilishi kerak
        offset = music_drop_sec - video_climax_sec
        print(f"🎯 Sinxronizatsiya: Video zarbasi ({video_climax_sec:.2f}s) <---> Musiqa zarbasi ({music_drop_sec:.2f}s)")
        print(f"⏱ Musiqa vaqtini to'g'rilash (Offset): {offset:+.2f} soniya")
        return offset
