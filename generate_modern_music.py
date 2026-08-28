import os
import sys
import numpy as np
import subprocess

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

music_dir = r"C:\Zanjir-loyiha\music"
os.makedirs(music_dir, exist_ok=True)
sr = 44100
duration = 65  # 65 seconds

def save_wav_to_mp3(wav_path, mp3_path):
    subprocess.run(f'ffmpeg -y -i "{wav_path}" -b:a 192k "{mp3_path}"', shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if os.path.exists(wav_path):
        os.remove(wav_path)

def generate_track(name, bpm, chord_freqs, lead_pattern, bass_type="soft"):
    print(f"🎵 Yaratilmoqda: {name} (BPM: {bpm}, Bass: {bass_type})...")
    t = np.linspace(0, duration, int(sr * duration), False)
    audio = np.zeros_like(t)

    beat_duration = 60.0 / bpm
    bar_duration = beat_duration * 4

    # 1. Chords (Pads / Synthesizer)
    for i, freq_chord in enumerate(chord_freqs):
        chord_start = i * bar_duration
        while chord_start < duration:
            chord_end = min(chord_start + bar_duration, duration)
            idx_start = int(chord_start * sr)
            idx_end = int(chord_end * sr)
            t_chunk = t[idx_start:idx_end] - chord_start

            # Smooth envelope
            env = np.sin(np.pi * np.linspace(0, 1, idx_end - idx_start)) ** 0.5
            
            chord_sound = np.zeros(idx_end - idx_start)
            for f in freq_chord:
                # Soft harmonics
                chord_sound += 0.25 * np.sin(2 * np.pi * f * t_chunk)
                chord_sound += 0.12 * np.sin(2 * np.pi * f * 2 * t_chunk)
                chord_sound += 0.05 * np.sin(2 * np.pi * f * 3 * t_chunk)

            audio[idx_start:idx_end] += chord_sound * env * 0.4
            chord_start += len(chord_freqs) * bar_duration

    # 2. Melodic Lead Arpeggio
    note_duration = beat_duration / 2
    total_notes = int(duration / note_duration)
    for n in range(total_notes):
        n_start = n * note_duration
        n_end = min(n_start + note_duration, duration)
        idx_s = int(n_start * sr)
        idx_e = int(n_end * sr)
        t_note = t[idx_s:idx_e] - n_start

        freq = lead_pattern[n % len(lead_pattern)]
        if freq > 0:
            env = np.exp(-4 * (t_note / note_duration))
            lead_wave = (
                0.20 * np.sin(2 * np.pi * freq * t_note) +
                0.10 * np.sin(2 * np.pi * freq * 2 * t_note) +
                0.05 * np.sin(2 * np.pi * freq * 1.5 * t_note)
            )
            audio[idx_s:idx_e] += lead_wave * env * 0.35

    # 3. Soft Balanced Rhythm & Bass
    total_beats = int(duration / beat_duration)
    for b in range(total_beats):
        b_start = b * beat_duration
        b_end = min(b_start + beat_duration, duration)
        idx_s = int(b_start * sr)
        idx_e = int(b_end * sr)
        t_beat = t[idx_s:idx_e] - b_start

        # Soft Kick (not punchy, smooth sub 60-80Hz)
        if b % 2 == 0:
            kick_env = np.exp(-14 * t_beat)
            kick = 0.30 * np.sin(2 * np.pi * (65 - 20 * (t_beat / beat_duration)) * t_beat) * kick_env
            audio[idx_s:idx_e] += kick

        # Soft Snare / Hi-Hat
        if b % 2 == 1:
            snare_env = np.exp(-18 * t_beat)
            noise = np.random.uniform(-0.15, 0.15, len(t_beat)) * snare_env
            audio[idx_s:idx_e] += noise

        # Gentle Hi-Hat every beat
        hat_len = min(int(0.05 * sr), len(t_beat))
        hat_noise = np.random.uniform(-0.06, 0.06, hat_len) * np.linspace(1, 0, hat_len)
        audio[idx_s:idx_s + hat_len] += hat_noise

    # Normalization & Master Limiter
    max_val = np.max(np.abs(audio))
    if max_val > 0:
        audio = audio / max_val * 0.85

    wav_path = os.path.join(music_dir, f"{name}.wav")
    mp3_path = os.path.join(music_dir, f"{name}.mp3")

    from scipy.io import wavfile
    wavfile.write(wav_path, sr, (audio * 32767).astype(np.int16))
    save_wav_to_mp3(wav_path, mp3_path)
    print(f"✅ Tayyorlandi: {mp3_path}")

TRACKS = [
    {
        "name": "01_modern_chill_trap",
        "bpm": 128,
        "chords": [[220, 261, 329], [196, 246, 293], [174, 220, 261], [164, 207, 246]],
        "lead": [440, 523, 659, 523, 392, 493, 587, 493]
    },
    {
        "name": "02_smooth_synthwave",
        "bpm": 120,
        "chords": [[261, 329, 392], [220, 261, 329], [174, 220, 261], [196, 246, 293]],
        "lead": [523, 659, 783, 659, 440, 523, 659, 523]
    },
    {
        "name": "03_emotional_piano_flow",
        "bpm": 115,
        "chords": [[174, 220, 261], [196, 246, 293], [220, 261, 329], [130, 164, 196]],
        "lead": [349, 440, 523, 440, 392, 493, 587, 493]
    },
    {
        "name": "04_stadium_ambient_anthem",
        "bpm": 124,
        "chords": [[130, 196, 261], [146, 220, 293], [164, 246, 329], [174, 261, 349]],
        "lead": [523, 587, 659, 783, 659, 587, 523, 440]
    },
    {
        "name": "05_retro_football_nostalgia",
        "bpm": 118,
        "chords": [[220, 277, 329], [174, 220, 261], [196, 246, 293], [146, 185, 220]],
        "lead": [440, 554, 659, 554, 349, 440, 523, 440]
    },
    {
        "name": "06_deep_house_gentle",
        "bpm": 125,
        "chords": [[196, 246, 293], [164, 207, 246], [220, 261, 329], [174, 220, 261]],
        "lead": [392, 493, 587, 493, 329, 415, 493, 415]
    },
    {
        "name": "07_lofi_hiphop_vibes",
        "bpm": 92,
        "chords": [[261, 329, 392], [174, 220, 261], [220, 261, 329], [196, 246, 293]],
        "lead": [523, 659, 783, 659, 349, 440, 523, 440]
    },
    {
        "name": "08_cinematic_soft_drill",
        "bpm": 135,
        "chords": [[220, 261, 329], [174, 220, 261], [196, 246, 293], [164, 207, 246]],
        "lead": [440, 523, 659, 783, 659, 523, 440, 392]
    },
    {
        "name": "09_melodic_future_bass_soft",
        "bpm": 126,
        "chords": [[261, 329, 392], [196, 246, 293], [220, 261, 329], [174, 220, 261]],
        "lead": [523, 659, 783, 880, 783, 659, 523, 392]
    },
    {
        "name": "10_latin_groove_acoustic",
        "bpm": 116,
        "chords": [[174, 220, 261], [196, 246, 293], [146, 185, 220], [220, 261, 329]],
        "lead": [349, 440, 523, 587, 523, 440, 349, 293]
    }
]

if __name__ == "__main__":
    for t in TRACKS:
        generate_track(t["name"], t["bpm"], t["chords"], t["lead"])
    print("\n🎉 JAMI 10 TA ZAMONAVIY VA YUMSHOQ BASSLI MUSIQALAR YARATILDI!")
