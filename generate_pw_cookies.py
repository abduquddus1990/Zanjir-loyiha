import asyncio
from playwright.async_api import async_playwright

async def generate_fresh_youtube_cookies():
    cookie_file = r"C:\Zanjir-loyiha\cookies.txt"
    print("🌐 Playwright orqali YouTube uchun toza yangi cookie olinmoqda...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36")
        page = await context.new_page()
        await page.goto("https://www.youtube.com", wait_until="networkidle")
        
        # Cookie larni olish
        cookies = await context.cookies()
        await browser.close()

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
        print(f"✅ {len(cookies)} ta YouTube cookie olindi va saqlandi: {cookie_file}")
        return True
    return False

if __name__ == "__main__":
    asyncio.run(generate_fresh_youtube_cookies())
