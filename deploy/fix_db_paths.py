"""Bazadagi fayl yo'llarini shu kompyuterga moslaydi (Windows <-> Linux ko'chirishdan keyin).

Noutbukdagi baza ichida `C:\\Zanjir-loyiha\\output\\...` ko'rinishidagi yo'llar bo'ladi; serverda ular
`/home/ubuntu/Zanjir-loyiha/output/...` bo'lishi kerak. Skript loyiha papkasidan keyingi qismni saqlab qoladi.

Ishlatilishi (server yoki noutbukda):
    python deploy/fix_db_paths.py
"""
import os
import re
import sqlite3
import sys

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGETS = [
    ("data/shorts_database.db", "clean_football_posts",
     ["raw_video_path", "stamped_video_path", "cover_image_path"]),
    ("data/koinot_queue.db", "koinot_posts", ["video_path"]),
]


def localize(path: str) -> str:
    if not path:
        return path
    normalized = path.replace("\\", "/")
    # Loyiha papkasidan keyingi nisbiy qismni ajratib olamiz
    m = re.search(r"(?:Zanjir-loyiha/|scratch/)(.*)$", normalized)
    rel = m.group(1) if m else os.path.basename(normalized)
    # scratch/koinot/koinot_X_final.mp4 -> output/koinot/koinot_X.mp4 kabi eski yo'llar uchun
    if rel.startswith("koinot/"):
        rel = "output/" + rel
    return os.path.join(BASE, *rel.split("/"))


def main() -> int:
    total = 0
    missing = []
    for db_rel, table, columns in TARGETS:
        db = os.path.join(BASE, db_rel)
        if not os.path.exists(db):
            print(f"ℹ️ {db_rel} topilmadi, o'tkazib yuborildi")
            continue
        with sqlite3.connect(db, timeout=30.0) as conn:
            conn.row_factory = sqlite3.Row
            key = "video_id" if table == "clean_football_posts" else "id"
            rows = conn.execute(f"SELECT {key}, {', '.join(columns)} FROM {table}").fetchall()
            for row in rows:
                updates = {}
                for col in columns:
                    old = row[col]
                    new = localize(old) if old else old
                    if new and new != old:
                        updates[col] = new
                    if new and not os.path.exists(new):
                        missing.append(new)
                if updates:
                    sets = ", ".join(f"{c} = ?" for c in updates)
                    conn.execute(f"UPDATE {table} SET {sets} WHERE {key} = ?",
                                 (*updates.values(), row[key]))
                    total += 1
            conn.commit()
        print(f"✅ {db_rel}: {total} ta yozuv yangilandi")

    if missing:
        print(f"\n⚠️ {len(missing)} ta fayl topilmadi (ko'chirish kerak):")
        for m in sorted(set(missing))[:20]:
            print(f"   - {m}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
