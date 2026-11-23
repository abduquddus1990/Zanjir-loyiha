import os
import sys
import json

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from modules.gemini_client import GeminiClient

cfg = json.load(open(os.path.join(BASE_DIR, "config.json"), encoding="utf-8"))
api_key = cfg.get("gemini_api_key")
print(f"Testing Gemini with key: {api_key[:8]}...")
gc = GeminiClient(api_key)
res = gc.json(["Return JSON: {\"result\": \"success\", \"message\": \"Gemini is working perfectly!\"}"], lite=True)
print("Response:", res)
