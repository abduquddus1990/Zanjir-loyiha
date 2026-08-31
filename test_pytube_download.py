from pytubefix import YouTube

url = "https://www.youtube.com/shorts/5OVRCpuxR98"
for client_name in ['MWEB', 'WEB', 'IOS', 'TV', 'TV_EMBEDDED']:
    try:
        print(f"\n--- Sinov: {client_name} ---")
        yt = YouTube(url, client=client_name)
        print(f"✅ Video sarlavhasi: {yt.title}")
        stream = yt.streams.get_highest_resolution()
        if stream:
            out = stream.download(output_path="downloads", filename=f"test_{client_name}.mp4")
            print(f"🎉 MUVAFFAQIYATLI ({client_name})! Fayl: {out}")
            break
    except Exception as e:
        print(f"❌ Xatolik ({client_name}): {e}")
