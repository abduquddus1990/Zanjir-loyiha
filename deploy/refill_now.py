import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from modules.koinot_pipeline import KoinotPipeline

print("🚀 Starting queue refill test...")
kp = KoinotPipeline()
added = kp.ensure_queue(min_queued=4, max_new=3)
print(f"🎉 Refill completed! Newly added to queue: {added}")
