"""Bazadagi fayl yo'llarini shu kompyuterga moslaydi (Windows <-> Linux ko'chirishdan keyin).

Noutbukdagi baza ichida `C:\\Zanjir-loyiha\\output\\...` ko'rinishidagi yo'llar bo'ladi; serverda ular
`/home/ubuntu/Zanjir-loyiha/output/...` bo'lishi kerak. Skript loyiha papkasidan keyingi qismni saqlab qoladi.

Ishlatilishi (server yoki noutbukda):
    python deploy/fix_db_paths.py
"""
import json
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
    ("data/koinot_queue.db", "koinot_posts", ["video_path", "veritas_video_path"]),
    ("data/ufc_queue.db", "ufc_posts", ["video_path"]),
    ("data/space_carousel.db", "carousel_posts", ["video_path", "slides"]),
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


def localize_value(val: str):
    if not val:
        return val
    # Agar JSON ro'yxat bo'lsa (masalan space_carousel slides)
    if isinstance(val, str) and val.strip().startswith("[") and val.strip().endswith("]"):
        try:
            items = json.loads(val)
            if isinstance(items, list):
                new_items = [localize(item) if isinstance(item, str) else item for item in items]
                return json.dumps(new_items)
        except Exception:
            pass
    return localize(val)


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
            try:
                rows = conn.execute(f"SELECT rowid AS _rid, {', '.join(columns)} FROM {table}").fetchall()
            except Exception as e:
                print(f"⚠️ {table} o'qishda xatolik: {e}")
                continue
            table_updated = 0
            for row in rows:
                updates = {}
                for col in columns:
                    old = row[col]
                    new = localize_value(old) if old else old
                    if new and new != old:
                        updates[col] = new
                    if new:
                        # Agar JSON ro'yxat bo'lsa har birini tekshiramiz
                        check_paths = []
                        if isinstance(new, str) and new.strip().startswith("["):
                            try:
                                check_paths = json.loads(new)
                            except Exception:
                                check_paths = [new]
                        else:
                            check_paths = [new]
                        for cp in check_paths:
                            if isinstance(cp, str) and not os.path.exists(cp):
                                missing.append(cp)
                if updates:
                    sets = ", ".join(f"{c} = ?" for c in updates)
                    conn.execute(f"UPDATE {table} SET {sets} WHERE rowid = ?",
                                 (*updates.values(), row["_rid"]))
                    table_updated += 1
            conn.commit()
            total += table_updated
        print(f"✅ {db_rel} ({table}): {table_updated} ta yozuv yangilandi")

    if missing:
        print(f"\n⚠️ {len(missing)} ta fayl topilmadi (ko'chirish kerak):")
        for m in sorted(set(missing))[:20]:
            print(f"   - {m}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
