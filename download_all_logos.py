import os
import requests

logos_dir = r"C:\Zanjir-loyiha\assets\logos"
os.makedirs(logos_dir, exist_ok=True)

# football-data.org CDN official crest IDs
crest_map = {
    "barcelona.png": 81,
    "real_madrid.png": 86,
    "atletico_madrid.png": 78,
    "valencia.png": 95,
    "sevilla.png": 559,
    "manchester_united.png": 66,
    "manchester_city.png": 65,
    "arsenal.png": 57,
    "chelsea.png": 61,
    "liverpool.png": 64,
    "tottenham.png": 73,
    "juventus.png": 109,
    "milan.png": 98,
    "inter.png": 108,
    "roma.png": 100,
    "napoli.png": 113,
    "bayern.png": 5,
    "dortmund.png": 4,
    "psg.png": 524,
    "ajax.png": 678,
    "benfica.png": 1903,
    "porto.png": 503,
    "default_crest.png": 81 # fallback
}

headers = {"User-Agent": "Mozilla/5.0"}

for name, cid in crest_map.items():
    try:
        url = f"https://crests.football-data.org/{cid}.png"
        r = requests.get(url, headers=headers, timeout=15)
        if r.status_code == 200 and len(r.content) > 1000:
            with open(os.path.join(logos_dir, name), "wb") as f:
                f.write(r.content)
            print(f"Downloaded: {name} ({len(r.content)} bytes)")
    except Exception as e:
        print(f"Error {name}: {e}")
