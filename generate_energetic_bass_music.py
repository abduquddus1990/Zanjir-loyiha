import os
import sys
import numpy as np
import scipy.io.wavfile as wavfile
import subprocess

music_dir = r"C:\Zanjir-loyiha\music"
os.makedirs(music_dir, exist_ok=True)
sr = 44100
duration = 65.0  # 65 soniya

def create_kick(t_sample, freq_start=150, freq_end=45, decay=0.18):
    """Juda kuchli, zarbali Bass Kick"""
    t = np.linspace(0, decay, int(sr * decay), endpoint=False)
    freq = np.logspace(np.log10(freq_start), np.log10(freq_end), len(t))
    phase = 2 * np.pi * np.cumsum(freq) / sr
    env = np.exp(-t * 22)
    kick = np.sin(phase) * env
    # Saturation
    kick = np.tanh(kick * 2.2)
    return kick

def create_808_sub(note_freq, duration_sec, glide_to=None):
    """Chuqur, tebranishli 808 Sub-Bass"""
    num_samples = int(sr * duration_sec)
    t = np.linspace(0, duration_sec, num_samples, endpoint=False)
    if glide_to:
        freq = np.linspace(note_freq, glide_to, num_samples)
    else:
        freq = np.full(num_samples, note_freq)
    phase = 2 * np.pi * np.cumsum(freq) / sr
    # 808 harmonic saturation
    sub = np.sin(phase) + 0.35 * np.sin(2 * phase) + 0.15 * np.sin(3 * phase)
    env = np.ones(num_samples)
    attack = int(sr * 0.01)
    decay = int(sr * 0.05)
    env[:attack] = np.linspace(0, 1, attack)
    env[-decay:] = np.linspace(1, 0, decay)
    return np.tanh(sub * 1.8) * env

def create_snare(duration_sec=0.22):
    """Sho'x, jarangdor Snare / Clap"""
    num_samples = int(sr * duration_sec)
    t = np.linspace(0, duration_sec, num_samples, endpoint=False)
    noise = np.random.uniform(-1, 1, num_samples)
    noise_env = np.exp(-t * 25)
    body = np.sin(2 * np.pi * 220 * t) * np.exp(-t * 35)
    snare = 0.7 * (noise * noise_env) + 0.5 * body
    return snare

def create_hihat(duration_sec=0.06, open_hat=False):
    """Tezkor Hi-Hat"""
    dur = 0.25 if open_hat else 0.06
    num_samples = int(sr * dur)
    t = np.linspace(0, dur, num_samples, endpoint=False)
    noise = np.random.uniform(-1, 1, num_samples)
    env = np.exp(-t * (12 if open_hat else 70))
    return noise * env * 0.4

def create_cowbell(freq=587, duration_sec=0.18):
    """Phonk uslubidagi jarangdor Cowbell"""
    num_samples = int(sr * duration_sec)
    t = np.linspace(0, duration_sec, num_samples, endpoint=False)
    f1 = freq
    f2 = freq * 1.48
    s1 = np.sin(2 * np.pi * f1 * t)
    s2 = np.sin(2 * np.pi * f2 * t)
    cb = (s1 + 0.6 * s2)
    cb = np.sign(cb) * (np.abs(cb) ** 0.65)  # Metallic distortion
    env = np.exp(-t * 18)
    return cb * env * 0.6

def generate_track(filename, bpm, style_type):
    print(f"🎵 Yaratilmoqda: {filename} ({bpm} BPM - {style_type})...")
    total_samples = int(sr * duration)
    left = np.zeros(total_samples)
    right = np.zeros(total_samples)

    beat_len = 60.0 / bpm
    bar_len = beat_len * 4
    num_bars = int(duration / bar_len) + 1

    # Asosiy tonalliklar
    bass_notes = {
        'F': 43.65, 'F#': 46.25, 'G': 49.00, 'G#': 51.91,
        'A': 55.00, 'A#': 58.27, 'B': 61.74, 'C': 65.41,
        'D': 73.42, 'E': 82.41
    }

    kick_sample = create_kick(None)
    snare_sample = create_snare()
    hihat_sample = create_hihat()
    openhat_sample = create_hihat(open_hat=True)

    patterns = {
        'phonk': {'bass': ['F#', 'F#', 'A', 'G#'], 'cowbell': [587, 659, 784, 880, 784, 659]},
        'drill': {'bass': ['C', 'C', 'D#', 'A#'], 'glide': True},
        'trap': {'bass': ['G', 'D#', 'F', 'D'], 'fast_hats': True},
        'bounce': {'bass': ['A', 'F', 'G', 'E'], 'stabs': True},
        'hardbass': {'bass': ['F', 'F', 'G#', 'F'], 'offbeat': True}
    }

    style = patterns.get(style_type, patterns['phonk'])

    for bar in range(num_bars):
        bar_start_time = bar * bar_len
        bar_start_sample = int(bar_start_time * sr)
        if bar_start_sample >= total_samples:
            break

        root_note = style['bass'][bar % len(style['bass'])]
        root_freq = bass_notes.get(root_note, 55.0)

        # 1. KICK & 808 SUB BASS PATTERN
        if style_type in ['phonk', 'trap', 'drill']:
            # 808 Trap / Phonk pattern
            kick_beats = [0.0, 0.75, 1.5, 2.25, 3.0] if style_type == 'phonk' else [0.0, 1.75, 2.5]
            for kb in kick_beats:
                pos = bar_start_sample + int(kb * beat_len * sr)
                if pos + len(kick_sample) < total_samples:
                    left[pos:pos+len(kick_sample)] += kick_sample * 0.95
                    right[pos:pos+len(kick_sample)] += kick_sample * 0.95

            # 808 Sub
            sub_dur = beat_len * 1.5
            sub_sample = create_808_sub(root_freq, sub_dur, glide_to=root_freq*1.33 if style.get('glide') and bar%2==1 else None)
            if bar_start_sample + len(sub_sample) < total_samples:
                left[bar_start_sample:bar_start_sample+len(sub_sample)] += sub_sample * 1.1
                right[bar_start_sample:bar_start_sample+len(sub_sample)] += sub_sample * 1.1

        else: # 4-on-the-floor EDM / Bounce / Hardbass
            for b in range(4):
                pos = bar_start_sample + int(b * beat_len * sr)
                if pos + len(kick_sample) < total_samples:
                    left[pos:pos+len(kick_sample)] += kick_sample * 1.0
                    right[pos:pos+len(kick_sample)] += kick_sample * 1.0

                # Offbeat bass
                off_pos = pos + int(0.5 * beat_len * sr)
                sub_sample = create_808_sub(root_freq, beat_len * 0.45)
                if off_pos + len(sub_sample) < total_samples:
                    left[off_pos:off_pos+len(sub_sample)] += sub_sample * 1.15
                    right[off_pos:off_pos+len(sub_sample)] += sub_sample * 1.15

        # 2. SNARE / CLAP ON 2 AND 4
        for b in [1, 3] if style_type not in ['drill'] else [2]:
            pos = bar_start_sample + int(b * beat_len * sr)
            if pos + len(snare_sample) < total_samples:
                left[pos:pos+len(snare_sample)] += snare_sample * 0.85
                right[pos:pos+len(snare_sample)] += snare_sample * 0.85

        # 3. HI-HATS (Fast rolls & syncopation)
        subdiv = 8 if style.get('fast_hats') else 4
        for h in range(4 * subdiv):
            pos = bar_start_sample + int(h * (beat_len / subdiv) * sr)
            if pos + len(hihat_sample) < total_samples:
                pan_l = 0.7 if h % 2 == 0 else 0.4
                pan_r = 0.4 if h % 2 == 0 else 0.7
                left[pos:pos+len(hihat_sample)] += hihat_sample * pan_l * 0.5
                right[pos:pos+len(hihat_sample)] += hihat_sample * pan_r * 0.5

        # 4. MELODIC HOOK (Phonk Cowbell / Stabs / Lead)
        if 'cowbell' in style:
            cb_notes = style['cowbell']
            for idx, cbf in enumerate(cb_notes):
                pos = bar_start_sample + int(idx * (beat_len * 0.5) * sr)
                cb_samp = create_cowbell(cbf, duration_sec=0.2)
                if pos + len(cb_samp) < total_samples:
                    left[pos:pos+len(cb_samp)] += cb_samp * 0.55
                    right[pos:pos+len(cb_samp)] += cb_samp * 0.55
        else:
            # Driving Synth Chord Stabs
            for s_step in [0.0, 1.5, 2.5, 3.25]:
                pos = bar_start_sample + int(s_step * beat_len * sr)
                stab_dur = 0.25
                stab_len = int(sr * stab_dur)
                t_stab = np.linspace(0, stab_dur, stab_len, endpoint=False)
                stab_sig = np.sin(2 * np.pi * root_freq * 4 * t_stab) + 0.5 * np.sin(2 * np.pi * root_freq * 6 * t_stab)
                stab_sig = np.tanh(stab_sig * 2.0) * np.exp(-t_stab * 12) * 0.45
                if pos + stab_len < total_samples:
                    left[pos:pos+stab_len] += stab_sig * 0.6
                    right[pos:pos+stab_len] += stab_sig * 0.6

    # Master Limiting & Normalization
    max_val = max(np.max(np.abs(left)), np.max(np.abs(right)), 1.0)
    left = (left / max_val) * 0.92
    right = (right / max_val) * 0.92

    stereo = np.vstack([left, right]).T
    wav_temp = filename.replace('.mp3', '_raw.wav')
    wavfile.write(wav_temp, sr, (stereo * 32767).astype(np.int16))

    # FFmpeg orqali chuqur 808 BASS BOOST va dinamik mastering
    ffmpeg_cmd = [
        "ffmpeg", "-y", "-i", wav_temp,
        "-af", "bass=g=9:f=65:w=0.6,treble=g=3:f=4500,compand=attacks=0.02:decays=0.1:points=-80/-80|-24/-20|-10/-7|0/-1:soft-knee=6",
        "-c:a", "libmp3lame", "-b:a", "256k",
        filename
    ]
    subprocess.run(ffmpeg_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if os.path.exists(wav_temp):
        os.remove(wav_temp)
    print(f"✅ Tayyorlandi: {os.path.basename(filename)}")

def build_all_tracks():
    track_list = [
        ("01_brazilian_phonk_heavy_808.mp3", 140, 'phonk'),
        ("02_aggressive_drill_sliding_bass.mp3", 142, 'drill'),
        ("03_cyberpunk_hype_overdrive.mp3", 135, 'bounce'),
        ("04_trap_anthem_thunder_sub.mp3", 145, 'trap'),
        ("05_phonk_drift_adrenaline.mp3", 140, 'phonk'),
        ("06_epic_football_stadium_bounce.mp3", 132, 'bounce'),
        ("07_hard_bass_power_drive.mp3", 138, 'hardbass'),
        ("08_rage_trap_explosive_energy.mp3", 144, 'trap'),
        ("09_dark_matter_phonk_claps.mp3", 138, 'phonk'),
        ("10_deep_club_808_groove.mp3", 130, 'bounce')
    ]

    for fname, bpm, style in track_list:
        full_path = os.path.join(music_dir, fname)
        generate_track(full_path, bpm, style)

    print("\n🎉 BARCHA 10 TA SHO'X VA KUCHLI BASSLI MUSIQA YARATILDI!")

if __name__ == "__main__":
    build_all_tracks()
