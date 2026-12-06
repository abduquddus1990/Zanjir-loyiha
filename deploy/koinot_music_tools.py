"""Koinot Sari: diktorsiz (litsenziyali musiqali) audio - serverda sinov va navbatdagi eski videolarni tuzatish.

  ./venv/bin/python deploy/koinot_music_tools.py test <youtube_url>   # to'liq jarayon, navbatga QO'SHMAYDI
  ./venv/bin/python deploy/koinot_music_tools.py requeue              # navbatdagi (queued) videolarning audiosini almashtirish

requeue: video kadri qayta render qilinmaydi (-c:v copy, bir necha soniya), faqat asl audio (inglizcha diktor)
litsenziyali musiqa bilan almashtiriladi va credit izohga qo'shiladi. Yangi fayl *_m.mp4, baza oxirida yangilanadi.
"""
import os
import sys
import sqlite3
import subprocess

base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, base_dir)
os.chdir(base_dir)

from modules.koinot_pipeline import KoinotPipeline  # noqa: E402

CREDIT_MARK = "Kevin MacLeod"


def duration(path: str) -> float:
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                   "-of", "default=nw=1:nk=1", path]).decode().strip()
    return float(out or 0)


def test(url: str) -> int:
    pipe = KoinotPipeline()
    vid = "musictest_" + url.rstrip("/").split("/")[-1]
    out_dir = "/tmp/koinot_music_test"
    os.makedirs(out_dir, exist_ok=True)
    raw = pipe.download(url, vid)
    r = pipe.process(vid, local_file=raw, queue=False, out_dir=out_dir)
    path, caption = r["video_path"], r["caption"]
    ok = os.path.exists(path) and pipe.has_audio(path) and CREDIT_MARK in caption
    print(f"    video: {path} ({duration(path):.1f}s), audio: {pipe.has_audio(path)}")
    print(f"    izoh oxiri: ...{caption[-160:]!r}")
    print("    natija:", "✅ diktorsiz, musiqali" if ok else "❌ kutilgan natija emas")
    return 0 if ok else 1


def requeue() -> int:
    pipe = KoinotPipeline()
    with sqlite3.connect(pipe.db_path, timeout=30.0) as conn:
        rows = conn.execute("SELECT id, video_id, video_path, caption FROM koinot_posts "
                            "WHERE status = 'queued' AND IFNULL(video_path, '') != ''").fetchall()
    fixed = 0
    for row_id, vid, path, caption in rows:
        caption = caption or ""
        if CREDIT_MARK in caption or not os.path.exists(path):
            continue
        track, credit = pipe.pick_music(vid)
        if not track:
            print("    ❌ music/licensed topilmadi")
            return 1
        dur = duration(path)
        stem = os.path.splitext(path)[0]
        new_path = (stem[:-2] if stem.endswith("_m") else stem) + "_m.mp4"
        af = f"volume=0.6,afade=t=out:st={max(dur - 1.5, 0):.2f}:d=1.5,loudnorm=I=-16:TP=-1.5:LRA=11"
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", path, "-stream_loop", "-1", "-i", track,
               "-map", "0:v:0", "-map", "1:a:0", "-af", af, "-t", f"{dur:.3f}",
               "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", new_path]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0 or not os.path.exists(new_path):
            print(f"    ⚠️ #{row_id} {vid}: {res.stderr.strip()[-200:]}")
            continue
        with sqlite3.connect(pipe.db_path, timeout=30.0) as conn:
            conn.execute("UPDATE koinot_posts SET video_path = ?, caption = ? WHERE id = ? AND status = 'queued'",
                         (new_path, f"{caption}\n\n🎵 {credit}", row_id))
            conn.commit()
        fixed += 1
        print(f"    ✅ #{row_id} {vid} -> {os.path.basename(track)}")
    print(f"    navbatda tuzatildi: {fixed} ta")
    return 0


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "test":
        sys.exit(test(sys.argv[2]))
    if len(sys.argv) >= 2 and sys.argv[1] == "requeue":
        sys.exit(requeue())
    print(__doc__)
    sys.exit(2)
