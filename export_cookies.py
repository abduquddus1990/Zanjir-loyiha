import os
import rookiepy

def export_youtube_cookies():
    cookie_file = r"C:\Zanjir-loyiha\cookies.txt"
    cookies = []
    try:
        cookies = rookiepy.chrome([".youtube.com", "youtube.com", ".google.com"])
    except Exception as e:
        print(f"Chrome cookie xatoligi: {e}")
        try:
            cookies = rookiepy.edge([".youtube.com", "youtube.com", ".google.com"])
        except Exception as e2:
            print(f"Edge cookie xatoligi: {e2}")

    if cookies:
        with open(cookie_file, "w", encoding="utf-8") as f:
            f.write("# Netscape HTTP Cookie File\n")
            for c in cookies:
                domain = c.get('domain', '')
                flag = "TRUE" if domain.startswith('.') else "FALSE"
                path = c.get('path', '/')
                secure = "TRUE" if c.get('secure', False) else "FALSE"
                expires = str(int(c.get('expires', 0) or 2147483647))
                name = c.get('name', '')
                value = c.get('value', '')
                f.write(f"{domain}\t{flag}\t{path}\t{secure}\t{expires}\t{name}\t{value}\n")
        print(f"✅ {len(cookies)} ta YouTube cookie muvaffaqiyatli saqlandi: {cookie_file}")
        return True
    else:
        print("❌ Cookie topilmadi!")
        return False

if __name__ == "__main__":
    export_youtube_cookies()
