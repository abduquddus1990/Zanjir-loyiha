import os
import sys
import requests

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

logos_dir = r"C:\Zanjir-loyiha\assets\logos"
os.makedirs(logos_dir, exist_ok=True)

headers = {"User-Agent": "RetroFootballApp/1.0 (https://retrofootball.com; info@retrofootball.com)"}

logos = {
    "barcelona.png": "https://upload.wikimedia.org/wikipedia/en/thumb/4/47/FC_Barcelona_%28crest%29.svg/300px-FC_Barcelona_%28crest%29.svg.png",
    "manchester_united.png": "https://upload.wikimedia.org/wikipedia/en/thumb/7/7a/Manchester_United_FC_crest.svg/300px-Manchester_United_FC_crest.svg.png",
    "real_madrid.png": "https://upload.wikimedia.org/wikipedia/en/thumb/5/56/Real_Madrid_CF.svg/300px-Real_Madrid_CF.svg.png",
    "arsenal.png": "https://upload.wikimedia.org/wikipedia/en/thumb/5/53/Arsenal_FC.svg/300px-Arsenal_FC.svg.png",
    "chelsea.png": "https://upload.wikimedia.org/wikipedia/en/thumb/c/cc/Chelsea_FC.svg/300px-Chelsea_FC.svg.png",
    "liverpool.png": "https://upload.wikimedia.org/wikipedia/en/thumb/0/0c/Liverpool_FC.svg/300px-Liverpool_FC.svg.png",
    "milan.png": "https://upload.wikimedia.org/wikipedia/commons/thumb/d/d0/Logo_of_AC_Milan.svg/300px-Logo_of_AC_Milan.svg.png",
    "juventus.png": "https://upload.wikimedia.org/wikipedia/commons/thumb/1/15/Juventus_FC_2017_logo.svg/300px-Juventus_FC_2017_logo.svg.png"
}

for name, url in logos.items():
    try:
        r = requests.get(url, headers=headers, timeout=20)
        file_path = os.path.join(logos_dir, name)
        with open(file_path, "wb") as f:
            f.write(r.content)
        print(f"Downloaded: {name} ({len(r.content)} bytes)")
    except Exception as e:
        print(f"Error {name}: {e}")
