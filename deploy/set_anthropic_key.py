"""config.json ga anthropic_api_key ni qo'shadi (stdin'dan o'qiladi), qolgan sozlamalarga tegmaydi.

Ishlatilishi:  echo "<kalit>" | python deploy/set_anthropic_key.py [config.json]
"""
import re
import sys
import json

path = sys.argv[1] if len(sys.argv) > 1 else "config.json"
key = sys.stdin.readline().strip()
if not key.startswith("sk-ant-"):
    sys.exit("Kalit noto'g'ri formatda")

text = open(path, encoding="utf-8").read()
if json.loads(text).get("anthropic_api_key") == key:
    print("    kalit allaqachon bor")
    sys.exit(0)
value = json.dumps(key)
if '"anthropic_api_key"' in text:
    text = re.sub(r'("anthropic_api_key"\s*:\s*)"[^"]*"', lambda m: m.group(1) + value, text, count=1)
else:
    text = text.replace("{", '{\n  "anthropic_api_key": ' + value + ",", 1)
json.loads(text)
with open(path, "w", encoding="utf-8") as f:
    f.write(text)
print("    kalit qo'shildi")
