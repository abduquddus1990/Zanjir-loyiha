import browser_cookie3
import http.cookiejar

cookie_file = r"C:\Zanjir-loyiha\cookies.txt"

def export_cookies():
    cj = None
    # 1. Chrome
    try:
        cj = browser_cookie3.chrome(domain_name="youtube.com")
        print("✅ Extracted YouTube cookies from Chrome!")
    except Exception as e:
        print(f"Chrome extract failed: {e}")

    # 2. Edge
    if not cj:
        try:
            cj = browser_cookie3.edge(domain_name="youtube.com")
            print("✅ Extracted YouTube cookies from Edge!")
        except Exception as e:
            print(f"Edge extract failed: {e}")

    if cj:
        with open(cookie_file, "w", encoding="utf-8") as f:
            f.write("# Netscape HTTP Cookie File\n")
            for c in cj:
                if "youtube.com" in c.domain or "google.com" in c.domain:
                    domain = c.domain
                    flag = "TRUE" if domain.startswith(".") else "FALSE"
                    path = c.path
                    secure = "TRUE" if c.secure else "FALSE"
                    expires = str(c.expires) if c.expires else "0"
                    name = c.name
                    value = c.value
                    f.write(f"{domain}\t{flag}\t{path}\t{secure}\t{expires}\t{name}\t{value}\n")
        print(f"🎉 Saved cookies to: {cookie_file}")
        return True
    return False

if __name__ == "__main__":
    export_cookies()
