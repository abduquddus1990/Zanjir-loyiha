import os
import sys
from modules.youtube_uploader import YouTubeUploader

channels = [
    ("koinot", "koinot_youtube_token.pickle"),
    ("veritas", "veritas_youtube_token.pickle")
]

for ch_type, token_file in channels:
    print(f"\n==============================")
    print(f"Testing {ch_type} ({token_file})...")
    uploader = YouTubeUploader(token_file=token_file, channel_type=ch_type)
    if uploader.youtube:
        try:
            req = uploader.youtube.channels().list(mine=True, part="snippet,statistics")
            res = req.execute()
            items = res.get("items", [])
            if items:
                ch = items[0]
                title = ch["snippet"]["title"]
                subs = ch["statistics"].get("subscriberCount", "Hidden")
                cid = ch["id"]
                print(f"SUCCESS: Channel '{title}' (ID: {cid}, Subscribers: {subs})")
            else:
                print("FAIL: No channel found for this account.")
        except Exception as e:
            print(f"FAIL: API Error: {e}")
    else:
        print("FAIL: YouTube uploader failed to authenticate.")
