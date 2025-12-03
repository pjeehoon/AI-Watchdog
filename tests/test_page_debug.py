"""Debug page loading."""

import asyncio
from playwright.async_api import async_playwright


async def debug_page():
    """Debug page loading."""

    svc_id = "S241119091923635348"
    url = f"https://yeyak.seoul.go.kr/web/reservation/selectReservView.do?rsv_svc_id={svc_id}"

    print(f"Loading: {url}\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 800},
            locale="ko-KR",
        )
        page = await context.new_page()

        # Track console messages
        page.on("console", lambda msg: print(f"CONSOLE: {msg.type}: {msg.text}"))

        # Track page errors
        page.on("pageerror", lambda err: print(f"PAGE ERROR: {err}"))

        print("Navigating...")
        response = await page.goto(url, wait_until="domcontentloaded")
        print(f"Response status: {response.status}")
        print(f"Response URL: {response.url}")

        await page.wait_for_timeout(2000)

        # Check current URL (might have redirected)
        current_url = page.url
        print(f"Current URL: {current_url}")

        # Get full page content
        content = await page.content()
        print(f"\nPage content length: {len(content)}")
        print(f"\nFirst 1000 chars:\n{content[:1000]}")

        # Check if there's a login redirect or error
        if "login" in content.lower():
            print("\n⚠️ Page might require login!")

        if "error" in content.lower() or "오류" in content:
            print("\n⚠️ Page might have an error!")

        # Wait more and check again
        print("\n\nWaiting 5 more seconds...")
        await page.wait_for_timeout(5000)

        content2 = await page.content()
        print(f"Content length after wait: {len(content2)}")

        if len(content2) > len(content):
            print("Content grew! JS might be loading...")
            print(f"New content snippet:\n{content2[len(content):len(content)+500]}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(debug_page())
