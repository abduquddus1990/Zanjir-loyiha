import os
import sys
from modules.youtube_uploader import YouTubeUploader

uploader = YouTubeUploader()
print("Testing YouTube Authentication...")
success = uploader.authenticate()
print(f"Auth Success: {success}")
if success and uploader.youtube:
    try:
        req = uploader.youtube.channels().list(mine=True, part="snippet,statistics")
        res = req.execute()
        items = res.get("items", [])
        if items:
            ch = items[0]
            print(f"Connected Channel: {ch['snippet']['title']} (Subscribers: {ch['statistics'].get('subscriberCount', 'Hidden')})")
        else:
            print("No channel found for authenticated account.")
    except Exception as e:
        print(f"API Call Error: {e}")
