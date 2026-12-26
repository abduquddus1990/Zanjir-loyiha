"""config.json -> koinot_instagram ga Instagram Graph API tokenini qo'shadi (stdin'dan o'qiladi), qolganiga tegmaydi.

Ishlatilishi:  echo "<token>" | python deploy/set_ig_graph_token.py [config.json] [ig_user_id]
"""
import sys
import json

path = sys.argv[1] if len(sys.argv) > 1 else "config.json"
user_id = sys.argv[2] if len(sys.argv) > 2 else ""
token = sys.stdin.readline().strip()
if not (token.startswith("IG") or token.startswith("EAA")) or len(token) < 50:
    sys.exit("Token noto'g'ri formatda (IGAA... yoki EAA... bo'lishi kerak)")

with open(path, encoding="utf-8") as f:
    cfg = json.load(f)
acc = cfg.setdefault("koinot_instagram", {})
acc["graph_access_token"] = token
if user_id:
    acc["graph_ig_user_id"] = user_id
with open(path + ".tmp", "w", encoding="utf-8") as f:
    json.dump(cfg, f, ensure_ascii=False, indent=2)
import os
os.replace(path + ".tmp", path)
print("    token qo'shildi")
