import os
import sys
import re
import json
import asyncio

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

from playwright.async_api import async_playwright

async def create_storage(sessionid: str):
    base_dir = r"C:\Zanjir-loyiha"
    config_file = os.path.join(base_dir, "config.json")
    storage_file = os.path.join(base_dir, "koinot_pw_storage.json")
    
    # 1. Update config.json
    with open(config_file, "r", encoding="utf-8") as f:
        config = json.load(f)
    
    if "koinot_instagram" not in config:
        config["koinot_instagram"] = {}
    config["koinot_instagram"]["sessionid"] = sessionid
    config["koinot_instagram"]["storage_file"] = "koinot_pw_storage.json"
    
    with open(config_file, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    print("✅ config.json yangilandi!")
    
    # 2. Extract ds_user_id
    m = re.match(r"^(\d+)", sessionid)
    ds_user_id = m.group(1) if m else ""
    
    # 3. Test Playwright and save storage_state
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 900},
            locale="en-US",
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        )
        cookies = [
            {
                "name": "sessionid",
                "value": sessionid,
                "domain": ".instagram.com",
                "path": "/",
                "httpOnly": True,
                "secure": True,
                "sameSite": "None",
            }
        ]
        if ds_user_id:
            cookies.append({
                "name": "ds_user_id",
                "value": ds_user_id,
                "domain": ".instagram.com",
                "path": "/",
                "secure": True,
                "sameSite": "None",
            })
        await context.add_cookies(cookies)
        
        page = await context.new_page()
        print("🌐 Instagram sahifasi ochilmoqda...")
        await page.goto("https://www.instagram.com/koinotsari/", wait_until="domcontentloaded", timeout=45000)
        await page.wait_for_timeout(3000)
        
        # Check if logged in
        cnt = await page.content()
        logged_in = "koinotsari" in cnt and "/accounts/login" not in page.url
        print(f"✅ @koinotsari profiliga muvaffaqiyatli ulandi: {logged_in} (URL: {page.url})")
        
        await context.storage_state(path=storage_file)
        print(f"✅ {storage_file} saqlandi!")
        await browser.close()
        return logged_in

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Foydalanish: python create_koinot_storage.py <sessionid>")
        sys.exit(1)
    sess = sys.argv[1].strip()
    res = asyncio.run(create_storage(sess))
    print("Natija:", res)
