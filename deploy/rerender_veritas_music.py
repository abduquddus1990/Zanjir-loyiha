"""@veritascosmica navbatidagi videolarni qayta tayyorlash: diktorsiz, asl audiosiz, faqat music/veritas (CC0) musiqa.
Kadr (inglizcha overlay) qayta kodlanmaydi - faqat audio almashtiriladi (bir video ~5 s).
Keyin hammasi yangi veritas_schedule (config.json) bo'yicha ketma-ket slotlarga qayta joylanadi.

  ./venv/bin/python deploy/rerender_veritas_music.py --dry-run     # ro'yxat va xom fayllar bormi
  nohup nice -n 15 ./venv/bin/python deploy/rerender_veritas_music.py --enable > logs/rerender_veritas.log 2>&1 &
--enable: oxirida veritas_youtube_enabled=true qilib, adminga hisobot yuboradi.
Yangi fayl: output/koinot/veritas_<id>_m.mp4 (eskisi o'chirilmaydi).
"""
import os, sys, json, sqlite3, argparse
from datetime import datetime

base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, base_dir)
os.chdir(base_dir)
from modules.koinot_pipeline import KoinotPipeline  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--enable", action="store_true")
    a = ap.parse_args()
    kp = KoinotPipeline(base_dir=base_dir)
    conn = sqlite3.connect(kp.db_path, timeout=30.0)
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute("""SELECT id, video_id, veritas_video_path FROM koinot_posts
             WHERE veritas_status = 'pending' ORDER BY id ASC""")]
    out_dir = os.path.dirname(rows[0]["veritas_video_path"]) if rows else kp.output_dir
    ok, missing = [], []
    for r in rows:
        vid = r["video_id"]
        src = r["veritas_video_path"] or ""
        if not os.path.exists(src):
            missing.append((r["id"], vid, "video yo'q", src))
            continue
        if a.dry_run:
            ok.append(r["id"])
            continue
        new = os.path.join(out_dir, f"veritas_{vid}_m.mp4")
        try:
            if not (os.path.exists(new) and os.path.getsize(new) > 100_000):
                kp.swap_audio_veritas(src, new, vid)       # kadr o'zgarmaydi, faqat audio CC0 musiqaga
            conn.execute("UPDATE koinot_posts SET veritas_video_path = ? WHERE id = ?", (new, r["id"]))
            conn.commit()
            ok.append(r["id"])
            print(f"✓ {r['id']} {vid}", flush=True)
        except Exception as e:
            missing.append((r["id"], vid, "render xato", str(e)[:120]))
            print(f"⛔ {r['id']} {vid}: {e}", flush=True)
    print(f"Tayyor: {len(ok)} | Xom fayl yo'q / xato: {len(missing)}")
    for m in missing:
        print("   ", m)
    if a.dry_run:
        return
    # xom fayli yo'qlari asl audio bilan chiqib ketmasin
    for m in missing:
        conn.execute("UPDATE koinot_posts SET veritas_status = 'skipped_audio' WHERE id = ?", (m[0],))
    # yangi jadval bo'yicha ketma-ket slotlar
    conn.execute("UPDATE koinot_posts SET veritas_scheduled_for = NULL WHERE veritas_status = 'pending'")
    conn.commit()
    first = None
    for rid in ok:
        slot = kp.next_free_slot(conn, "veritas_scheduled_for")
        conn.execute("UPDATE koinot_posts SET veritas_scheduled_for = ? WHERE id = ?", (slot, rid))
        conn.commit()
        first = first or slot
    print(f"Slotlar: {first} dan boshlab, {kp.config.get('veritas_schedule')}")
    if a.enable:
        from modules.bot_controls import read_controls
        p = os.path.join(base_dir, "data", "bot_controls.json")
        c = read_controls()
        c["veritas_youtube_enabled"] = True
        json.dump(c, open(p, "w"), indent=2)
        try:
            import requests
            cfg = kp.config
            requests.post(f"https://api.telegram.org/bot{cfg['telegram_bot_token']}/sendMessage", timeout=30, data={
                "chat_id": cfg.get("telegram_chat_id"),
                "text": f"🪐 Veritas navbati qayta tayyorlandi: {len(ok)} ta video CC0 musiqa bilan (diktorsiz).\n"
                        f"Chetlatildi: {len(missing)}. Birinchi chiqish: {first}. Jadval: {cfg.get('veritas_schedule')}"})
        except Exception as e:
            print("Telegram xabar xatosi:", e)


if __name__ == "__main__":
    main()
