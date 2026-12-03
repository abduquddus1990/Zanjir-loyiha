"""Manba audiodan diktor ovozini ajratib tashlash (Demucs htdemucs) - ALOHIDA JARAYONDA ishlatiladi.

Scheduler ichida emas, subprocess sifatida chaqiriladi: RAM yetmay OOM bo'lsa yoki torch qulasa,
faqat shu jarayon o'ladi, scheduler esa ishlashda davom etadi (pipeline zaxira musiqaga o'tadi).

  python -m modules.voice_strip <kirish_video> <chiqish.wav>
Muvaffaqiyatda 0 qaytaradi va chiqish WAV'da faqat fon (musiqa/effektlar) bo'ladi.
"""
import os
import subprocess
import sys


def strip(src: str, out: str) -> None:
    import torch
    import soundfile as sf
    from demucs.pretrained import get_model
    from demucs.apply import apply_model

    tmp_in = out + ".src.wav"
    try:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-vn", "-ac", "2", "-ar", "44100", tmp_in],
                       check=True, stdin=subprocess.DEVNULL)
        data, sr = sf.read(tmp_in, dtype="float32")
        model = get_model("htdemucs").eval()
        x = torch.from_numpy(data.T.copy()).unsqueeze(0)
        ref = x.mean(1)
        mu, sd = ref.mean(), ref.std() + 1e-8
        with torch.no_grad():
            # segment'lab ishlash (split=True) - uzun klipda ham RAM cheklangan bo'ladi
            stems = apply_model(model, (x - mu) / sd, device="cpu", shifts=1, split=True,
                                overlap=0.25, progress=False)[0] * sd + mu
        vi = model.sources.index("vocals")
        bg = sum(stems[i] for i in range(len(model.sources)) if i != vi)
        part = out + ".part.wav"
        sf.write(part, bg.T.numpy(), sr)
        os.replace(part, out)  # chala fayl hech qachon tayyor deb olinmasin
    finally:
        if os.path.exists(tmp_in):
            os.remove(tmp_in)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("ishlatilishi: python -m modules.voice_strip <kirish_video> <chiqish.wav>")
    strip(sys.argv[1], sys.argv[2])
