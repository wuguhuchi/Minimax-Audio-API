import json
import asyncio
from pathlib import Path
from camoufox import AsyncCamoufox

async def inject():
    cookie_file = Path("cookies.json")
    if not cookie_file.exists():
        print("Error: cookies.json not found")
        return
    with open(cookie_file, "r", encoding="utf-8") as f:
        cookie_data = json.load(f)
    
    formatted_cookies = []
    if isinstance(cookie_data, list):
        for c in cookie_data:
            cookie = {
                "name": c["name"],
                "value": c["value"],
                "domain": c.get("domain", ".minimax.io"),
                "path": c.get("path", "/"),
            }
            if "secure" in c:
                cookie["secure"] = c["secure"]
            if "httpOnly" in c:
                cookie["httpOnly"] = c["httpOnly"]
            if "sameSite" in c and c["sameSite"] in ["Strict", "Lax", "None"]:
                cookie["sameSite"] = c["sameSite"]
            formatted_cookies.append(cookie)
    elif isinstance(cookie_data, dict):
        for k, v in cookie_data.items():
            formatted_cookies.append({
                "name": k,
                "value": str(v),
                "domain": ".minimax.io",
                "path": "/"
            })

    profile_dir = Path("browser_profiles/account1")
    profile_dir.mkdir(parents=True, exist_ok=True)

    print(f"Injecting {len(formatted_cookies)} cookies into {profile_dir}...")
    async with AsyncCamoufox(
        headless=True,
        persistent_context=True,
        user_data_dir=str(profile_dir.absolute()),
        os="macos",
        humanize=True,
        locale="zh-CN,en-US",
        disable_coop=True,
        i_know_what_im_doing=True,
        enable_cache=True
    ) as browser:
        await browser.add_cookies(formatted_cookies)
        page = await browser.new_page()
        print("Navigating to Minimax TTS with injected cookies...")
        try:
            await page.goto("https://www.minimax.io/audio/text-to-speech", wait_until="networkidle", timeout=60000)
            from utils.cloudflare import check_and_wait_cloudflare
            await check_and_wait_cloudflare(page, timeout=30)
            from utils.page_utils import CHECK_LOGIN_STATUS_SCRIPT, CHECK_CREDITS_SCRIPT
            login_info = await page.evaluate(CHECK_LOGIN_STATUS_SCRIPT)
            print("Login status:", login_info)
            credits = await page.evaluate(CHECK_CREDITS_SCRIPT)
            print("Credits:", credits)
        except Exception as e:
            print("Navigation error:", e)
        finally:
            await page.close()
        print("Injected and browser profile saved successfully!")

if __name__ == "__main__":
    asyncio.run(inject())
