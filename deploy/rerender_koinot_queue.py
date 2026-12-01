"""Navbatdagi (hali biror platformada joylanmagan) koinot videolarini yangi kod bilan qayta tayyorlash.

Eski renderlarda manbaning turkcha yozuvi chala yopilgan, ayrim sarlavhalar esa MyMemory zaxirasidan (uzilib) kelgan.
- MyMemory zaxirasi matnli yozuvlar: Claude bilan to'liq qayta tahlil (~$0.06) + render;
- qolganlari (matni sifatli): faqat yangi detektor bilan qayta render (~$0.003 tekshiruv).
Har bir render yakuniy kadr tekshiruvidan o'tadi; o'tmagani hech qaysi kanalga chiqmaydi.
Yangi fayllar *_v2.mp4 nomi bilan yoziladi va baza oxirida yangilanadi (scheduler eski faylni yuklayotgan bo'lsa ham buzilmaydi).

Ishlatilishi (loyiha papkasida):
  ./venv/bin/python deploy/rerender_koinot_queue.py                 # hammasi
  ./venv/bin/python deploy/rerender_koinot_queue.py --ids 57 58      # faqat shular
  ./venv/bin/python deploy/rerender_koinot_queue.py --dry-run        # faqat ro'yxat
  ./venv/bin/python deploy/rerender_koinot_queue.py --resend 57      # tuzatilganini adminga qayta yuborish (qo'lda IG uchun)
"""
import os
import sys
import glob
import json
import sqlite3
import argparse

base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, base_dir)
os.chdir(base_dir)

from modules.koinot_pipeline import KoinotPipeline, CANVAS_W, CANVAS_H

FALLBACK_MARK = "Koinot sirlari va hayratlanarli kashfiyotlar haqida nima deb o'ylaysiz"


def source_titles() -> dict:
    """Instagram manba izohlari keshdan (ig_source_*.json): kod -> izoh."""
    titles = {}
    for path in glob.glob(os.path.join(base_dir, "data", "ig_source_*.json")):
        try:
            for it in json.load(open(path, encoding="utf-8")):
                titles[f"ig_{it['code']}"] = it.get("title", "")
        except Exception:
            pass
    return titles


def pending_rows(conn, ids):
    conn.row_factory = sqlite3.Row
    rows = conn.execute("""SELECT * FROM koinot_posts
             WHERE status != 'rejected' AND IFNULL(video_path, '') != ''
               AND (status = 'queued' OR youtube_status = 'pending' OR youtube_status IS NULL OR veritas_status = 'pending')
             ORDER BY id DESC""").fetchall()
    return [dict(r) for r in rows if not ids or r["id"] in ids]


def v2_path(path: str, fallback_dir: str, name: str) -> str:
    folder = os.path.dirname(path) if path else fallback_dir
    stem = os.path.splitext(os.path.basename(path))[0] if path else name
    return os.path.join(folder, stem.replace("_v2", "") + "_v2.mp4")


def rerender_only(pipe: KoinotPipeline, row: dict, raw: str) -> dict:
    """Matnlar o'zgarmaydi - faqat yangi to'siq bilan qayta render + tekshiruv."""
    w, h = pipe.probe_size(raw)
    top_src, bottom_src = pipe.cover_regions(raw, [])
    s = min(CANVAS_W / w, CANVAS_H / h)
    pad = (CANVAS_H - h * s) / 2
    top = int(top_src * s + pad) if top_src else 0
    bot = int(bottom_src * s + pad) if bottom_src < h else CANVAS_H
    vid = row["video_id"]
    out = {"video_path": v2_path(row["video_path"], pipe.output_dir, f"koinot_{vid}"),
           "headline": row["video_title"], "caption": row["caption"],
           "veritas_video_path": row.get("veritas_video_path") or "",
           "veritas_headline": row.get("veritas_video_title") or "", "veritas_caption": row.get("veritas_caption") or ""}
    overlay = os.path.join(pipe.output_dir, f"overlay_{vid}_v2.png")
    pipe.create_overlay(overlay, row["video_title"], top, bot)
    bg_audio, loop_bg, out["caption"] = pipe.voice_free_audio(raw, vid, row["caption"])
    pipe.render(raw, overlay, out["video_path"], bg_audio=bg_audio, loop_bg=loop_bg)
    leftover = pipe.verify_clean(out["video_path"], row["video_title"])
    if leftover:
        raise ValueError(f"Kadrda begona yozuv qoldi: {leftover[:120]}")
    if out["veritas_headline"]:
        out["veritas_video_path"] = v2_path(row.get("veritas_video_path") or "", pipe.output_dir, f"veritas_{vid}")
        v_overlay = os.path.join(pipe.output_dir, f"veritas_overlay_{vid}_v2.png")
        pipe.create_overlay(v_overlay, out["veritas_headline"], top, bot, brand_name="Veritas Cosmica",
                            brand_handle="@veritascosmica", badge_path=pipe.veritas_badge_path)
        # Veritas'ning inglizcha TTS ovozi saqlanadi (process() uni output_dir'ga yozgan)
        en_audio = os.path.join(pipe.output_dir, f"audio_en_{vid}.mp3")
        pipe.render(raw, v_overlay, out["veritas_video_path"],
                    audio_path=en_audio if os.path.exists(en_audio) else "")
    return out


def full_redo(pipe: KoinotPipeline, row: dict, raw: str, title: str) -> dict:
    """MyMemory zaxirasi matnlari: Claude bilan to'liq qayta tahlil + render (+ tekshiruv process() ichida)."""
    r = pipe.process(row["video_id"], local_file=raw, source_title=title, queue=False)
    for key in ("video_path", "veritas_video_path"):
        new = v2_path(r[key], pipe.output_dir, os.path.basename(r[key]))
        os.replace(r[key], new)
        r[key] = new
    return r


def send_admin(pipe: KoinotPipeline, row_id: int) -> None:
    import requests

    with sqlite3.connect(pipe.db_path, timeout=30.0) as conn:
        path, title, caption = conn.execute("SELECT video_path, video_title, caption FROM koinot_posts WHERE id = ?",
                                            (row_id,)).fetchone()
    token, chat = pipe.config["telegram_bot_token"], pipe.config["telegram_chat_id"]
    with open(path, "rb") as f:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendVideo",
                          data={"chat_id": chat, "supports_streaming": "true",
                                "caption": f"♻️ TUZATILGAN versiya (@koinotsari, qo'lda joylash uchun):\n📌 {title}"},
                          files={"video": f}, timeout=180).json()
    requests.post(f"https://api.telegram.org/bot{token}/sendMessage", data={"chat_id": chat, "text": caption}, timeout=30)
    print(f"📲 #{row_id} adminga qayta yuborildi: {r.get('ok')}", flush=True)


def process_rows(pipe: KoinotPipeline, rows: list, titles: dict, dry_run: bool) -> None:
    ok = bad = skipped = 0
    for row in rows:
        row_id, vid = row["id"], row["video_id"]
        raw = os.path.join(pipe.downloads_dir, f"raw_{vid}.mp4")
        mode = "to'liq (Claude)" if FALLBACK_MARK in (row["caption"] or "") else "faqat render"
        print(f"\n--- #{row_id} {vid} [{mode}] ig={row['status']} yt={row['youtube_status']} veritas={row['veritas_status']}",
              flush=True)
        if dry_run:
            continue
        if not os.path.exists(raw):
            skipped += 1
            print("   ⚠️ raw fayl yo'q - o'tkazib yuborildi", flush=True)
            continue
        try:
            if mode == "faqat render":
                r = rerender_only(pipe, row, raw)
            else:
                r = full_redo(pipe, row, raw, titles.get(vid, ""))
        except Exception as e:
            print(f"   ❌ Tayyorlanmadi: {str(e)[:300]}", flush=True)
            if "begona yozuv qoldi" not in str(e):
                # Texnik xato yoki AI vaqtincha javob bermadi - bazaga tegilmaydi, keyinroq qayta ishga tushirish mumkin
                skipped += 1
                print("   (yozuv o'zgartirilmadi - keyinroq qayta ishga tushiring)", flush=True)
                continue
            bad += 1
            # Toza chiqmagan video hech qaysi kanalga chiqmasin
            with sqlite3.connect(pipe.db_path, timeout=30.0) as conn:
                conn.execute("""UPDATE koinot_posts SET
                                status = CASE WHEN status = 'queued' THEN 'rejected' ELSE status END,
                                youtube_status = CASE WHEN youtube_status = 'pending' OR youtube_status IS NULL THEN 'skipped' ELSE youtube_status END,
                                veritas_status = CASE WHEN veritas_status = 'pending' THEN 'skipped' ELSE veritas_status END
                                WHERE id = ?""", (row_id,))
                conn.commit()
            continue
        with sqlite3.connect(pipe.db_path, timeout=30.0) as conn:
            conn.execute("""UPDATE koinot_posts SET video_path = ?, video_title = ?, caption = ?,
                            veritas_video_path = ?, veritas_video_title = ?, veritas_caption = ? WHERE id = ?""",
                         (r["video_path"], r["headline"], r["caption"],
                          r["veritas_video_path"], r["veritas_headline"], r["veritas_caption"], row_id))
            conn.commit()
        ok += 1
        print(f"   ✅ Yangilandi: {r['headline']}", flush=True)
    print(f"\nNATIJA: {ok} ta tuzatildi, {bad} ta kanallarga chiqarilmaydi, {skipped} ta o'tkazib yuborildi", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", type=int, nargs="*", default=[])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--resend", type=int, nargs="*", default=[])
    args = ap.parse_args()

    from modules.bot_controls import read_controls, write_controls

    pipe = KoinotPipeline(base_dir=base_dir)
    titles = source_titles()
    with sqlite3.connect(pipe.db_path, timeout=30.0) as conn:
        rows = pending_rows(conn, set(args.ids))
    redo = sum(1 for r in rows if FALLBACK_MARK in (r["caption"] or ""))
    print(f"Qayta tayyorlanadigan videolar: {len(rows)} ta ({redo} tasi Claude bilan to'liq, qolgani faqat render)", flush=True)

    pause_keys = ("koinot_instagram_enabled", "koinot_youtube_enabled", "veritas_youtube_enabled")
    saved = {k: read_controls().get(k, True) for k in pause_keys}
    if not args.dry_run:
        # Qayta render davomida eski (chala yopilgan) fayl hech qaysi kanalga chiqib ketmasin
        write_controls({k: False for k in pause_keys})
        print(f"⏸ Koinot nashrlari vaqtincha pauzada (oxirida tiklanadi: {saved})", flush=True)
    try:
        process_rows(pipe, rows, titles, args.dry_run)
    finally:
        if not args.dry_run:
            write_controls(saved)
            print(f"▶️ Koinot nashrlari avvalgi holatiga qaytarildi: {saved}", flush=True)
    for row_id in args.resend:
        send_admin(pipe, row_id)


if __name__ == "__main__":
    main()
