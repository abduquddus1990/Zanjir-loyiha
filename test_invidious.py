import requests

instances = [
    'https://inv.tux.pizza',
    'https://vid.puffyan.us',
    'https://invidious.nerdvpn.de',
    'https://invidious.projectsegfau.lt',
    'https://invidious.einfachzocken.eu',
    'https://invidious.lunar.icu'
]

vid_id = '8GGEASm5lIk'
for inst in instances:
    try:
        r = requests.get(f'{inst}/api/v1/videos/{vid_id}', timeout=8)
        if r.status_code == 200:
            data = r.json()
            title = data.get("title")
            print(f"Worked: {inst} | Title: {title}")
            formats = data.get('formatStreams', [])
            if formats:
                stream_url = formats[0].get('url')
                print(f"Stream URL: {stream_url[:80]}...")
                # Test downloading 100kb
                resp = requests.get(stream_url, headers={'User-Agent': 'Mozilla/5.0'}, stream=True, timeout=10)
                print("Download status:", resp.status_code)
                break
    except Exception as e:
        print(f"Instance {inst} error: {e}")
