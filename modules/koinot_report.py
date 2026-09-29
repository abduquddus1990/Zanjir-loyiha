"""@koinotsari Instagram'ining haftalik natija hisoboti (slotlar bo'yicha like/izoh).

Ma'lumot boshqa, ishlab turgan akkaunt sessiyasi orqali faqat o'qiladi (@koinotsari'ga login qilinmaydi).
Ishlatish: python -m modules.koinot_report   (hisobotni ekranga chiqaradi)
"""
import os
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TASHKENT = timezone(timedelta(hours=5))
BUCKETS = (("🌅 Ertalab (05-11)", 5, 11), ("☀️ Tush (11-17)", 11, 17), ("🌙 Kechqurun (17-24)", 17, 24))


def build_report(pipeline, username: str = "koinotsari", days: int = 7) -> str:
    cl = pipeline._ig_client()
    since = datetime.now(TASHKENT) - timedelta(days=days)
    medias = [m for m in cl.user_medias(cl.user_id_from_username(username), amount=40)
              if m.taken_at.astimezone(TASHKENT) >= since]
    if not medias:
        return f"📊 @{username}: oxirgi {days} kunda post topilmadi."

    groups = defaultdict(list)
    for m in medias:
        hour = m.taken_at.astimezone(TASHKENT).hour
        name = next((b[0] for b in BUCKETS if b[1] <= hour < b[2]), "🌃 Tun (00-05)")
        groups[name].append(m)

    lines = [f"📊 @{username} - oxirgi {days} kun: {len(medias)} ta post, "
             f"jami ❤ {sum(m.like_count or 0 for m in medias)} | 💬 {sum(m.comment_count or 0 for m in medias)}", ""]
    for name, *_ in BUCKETS + (("🌃 Tun (00-05)", 0, 5),):
        items = groups.get(name)
        if items:
            likes = sum(m.like_count or 0 for m in items) / len(items)
            comments = sum(m.comment_count or 0 for m in items) / len(items)
            lines.append(f"{name}: {len(items)} ta post, o'rtacha ❤ {likes:.0f} | 💬 {comments:.1f}")
    lines += ["", "🏆 Eng yaxshi 3 ta:"]
    for m in sorted(medias, key=lambda m: m.like_count or 0, reverse=True)[:3]:
        when = m.taken_at.astimezone(TASHKENT).strftime("%d.%m %H:%M")
        title = (m.caption_text or "").split("\n")[0][:60]
        lines.append(f"• {when} ❤ {m.like_count or 0} | 💬 {m.comment_count or 0} - {title}")
    return "\n".join(lines)


if __name__ == "__main__":
    from modules.koinot_pipeline import KoinotPipeline

    print(build_report(KoinotPipeline()))
