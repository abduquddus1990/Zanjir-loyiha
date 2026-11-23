import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from modules.koinot_pipeline import KoinotPipeline

kp = KoinotPipeline()
print("Fetching candidates from sources...")
cands = kp.fetch_candidates(limit_per_channel=5)
print(f"Total new candidates found: {len(cands)}")
for c in cands[:10]:
    print(" -", c["video_id"], "|", c["title"])
