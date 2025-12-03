"""Capture AJAX requests from Seoul reservation page."""

import asyncio
import json
from playwright.async_api import async_playwright


async def capture_ajax():
    """Visit reservation page and capture AJAX calls."""

    svc_id = "S241119091923635348"  # 응봉공원 테니스장

    print(f"Capturing AJAX for service: {svc_id}\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 800},
            locale="ko-KR",
        )

        captured = []

        async def handle_request(request):
            if "Ajax" in request.url or "ajax" in request.url.lower():
                print(f"REQUEST: {request.method} {request.url}")
                if request.post_data:
                    print(f"  POST data: {request.post_data[:200]}")
                captured.append({
                    "url": request.url,
                    "method": request.method,
                    "post_data": request.post_data,
                })

        async def handle_response(response):
            url = response.url
            if "Ajax" in url or "ajax" in url.lower():
                try:
                    body = await response.text()
                    print(f"\nRESPONSE: {url}")
                    print(f"  Status: {response.status}")
                    if body:
                        try:
                            data = json.loads(body)
                            print(f"  JSON keys: {list(data.keys())[:10]}")
                            # Print structure
                            for key, val in data.items():
                                if isinstance(val, list):
                                    print(f"    {key}: list of {len(val)} items")
                                    if val:
                                        print(f"      First item keys: {list(val[0].keys()) if isinstance(val[0], dict) else 'not dict'}")
                                elif isinstance(val, dict):
                                    print(f"    {key}: dict with keys {list(val.keys())[:5]}")
                                else:
                                    print(f"    {key}: {str(val)[:100]}")
                        except json.JSONDecodeError:
                            print(f"  Raw (not JSON): {body[:200]}")
                except Exception as e:
                    print(f"  Error reading response: {e}")

        page = await context.new_page()
        page.on("request", handle_request)
        page.on("response", handle_response)

        # Navigate to reservation page
        url = f"https://yeyak.seoul.go.kr/web/reservation/selectReservView.do?rsv_svc_id={svc_id}"
        print(f"Navigating to: {url}\n")
        print("=" * 60)

        await page.goto(url, wait_until="networkidle")
        await page.wait_for_timeout(3000)

        # Try clicking on a date if calendar is visible
        print("\n" + "=" * 60)
        print("Clicking on available date...")

        able_dates = await page.query_selector_all(".able")
        if able_dates:
            print(f"Found {len(able_dates)} available dates")
            await able_dates[0].click()
            await page.wait_for_timeout(2000)
        else:
            print("No available dates found")

        await browser.close()

        return captured


if __name__ == "__main__":
    asyncio.run(capture_ajax())
