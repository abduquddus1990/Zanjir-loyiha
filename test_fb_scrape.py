import os
import sys
import re
import json
import requests

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

url = "https://www.facebook.com/Cronicasdel10"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8"
}

r = requests.get(url, headers=headers)
print("Status:", r.status_code)
html = r.text

# Extract post text & image URLs
# Facebook stores raw JSON blobs inside script tags
scripts = re.findall(r'<script[^>]*>(.*?)</script>', html, re.DOTALL)
print("Scripts found:", len(scripts))

found_posts = []

# Search for scontent image links
scontent_urls = list(set(re.findall(r'https://scontent[^\s"\'\\]+', html)))
print("Found scontent URLs:", len(scontent_urls))
for u in scontent_urls[:5]:
    u_clean = u.replace("&amp;", "&").replace("\\/", "/")
    print("Img URL:", u_clean[:120])
