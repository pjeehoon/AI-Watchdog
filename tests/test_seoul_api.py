"""Test script for Seoul Reservation site API discovery."""

import asyncio
import json
from datetime import date, datetime
from playwright.async_api import async_playwright


async def capture_ajax_responses():
    """Capture AJAX responses from Seoul reservation site."""

    # Test service ID (tennis court)
    service_id = "S241119091923635348"

    print(f"\n{'='*60}")
    print("Seoul Reservation Site - AJAX Response Capture")
    print(f"Service ID: {service_id}")
    print(f"{'='*60}\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox"]
        )
        context = await browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            locale="ko-KR",
        )

        # Capture network responses
        ajax_responses = []

        async def handle_response(response):
            url = response.url
            if "Ajax.do" in url or "ajax" in url.lower():
                try:
                    body = await response.text()
                    ajax_responses.append({
                        "url": url,
                        "status": response.status,
                        "body": body[:2000] if len(body) > 2000 else body
                    })
                    print(f"Captured: {url[:80]}...")
                except Exception as e:
                    print(f"Error capturing {url}: {e}")

        page = await context.new_page()
        page.on("response", handle_response)

        # Navigate to reservation page
        url = f"https://yeyak.seoul.go.kr/web/reservation/selectReservView.do?rsv_svc_id={service_id}"
        print(f"Navigating to: {url}\n")

        await page.goto(url)
        await page.wait_for_load_state("networkidle")
        await page.wait_for_timeout(3000)

        print(f"\nCaptured {len(ajax_responses)} AJAX responses\n")

        # Print captured responses
        for i, resp in enumerate(ajax_responses):
            print(f"\n--- Response {i+1}: {resp['url'][:80]} ---")
            print(f"Status: {resp['status']}")
            try:
                data = json.loads(resp['body'])
                print(f"JSON Response (truncated):")
                print(json.dumps(data, indent=2, ensure_ascii=False)[:1500])
            except:
                print(f"Raw Response: {resp['body'][:500]}")

        # Now try clicking on a date to trigger time slot loading
        print("\n\n--- Clicking on available date ---")

        # Find a clickable date
        date_cells = await page.query_selector_all('.able')
        if date_cells:
            print(f"Found {len(date_cells)} available dates")
            # Click on first available date
            await date_cells[0].click()
            await page.wait_for_timeout(2000)

            print(f"\nTotal AJAX responses after clicking: {len(ajax_responses)}")

            # Check for new responses
            for i, resp in enumerate(ajax_responses):
                if "Time" in resp['url'] or "time" in resp['url'].lower():
                    print(f"\n--- TIME Response: {resp['url'][:80]} ---")
                    try:
                        data = json.loads(resp['body'])
                        print(json.dumps(data, indent=2, ensure_ascii=False)[:2000])
                    except:
                        print(f"Raw: {resp['body'][:1000]}")
        else:
            print("No available dates found")

            # Let's look at the calendar HTML structure
            calendar_html = await page.inner_html('#calendar') if await page.query_selector('#calendar') else "No calendar found"
            print(f"\nCalendar HTML snippet:\n{calendar_html[:1000]}")

        await browser.close()

        return ajax_responses


async def test_open_api():
    """Test the official Seoul Open Data API."""
    import aiohttp

    api_key = "5055477955706a65383548537a774f"

    # Get tennis facilities
    url = f"http://openAPI.seoul.go.kr:8088/{api_key}/json/ListPublicReservationSport/1/5/"

    print(f"\n{'='*60}")
    print("Seoul Open Data API Test")
    print(f"{'='*60}\n")

    async with aiohttp.ClientSession() as session:
        async with session.get(url) as resp:
            data = await resp.json()
            print(json.dumps(data, indent=2, ensure_ascii=False)[:2000])


if __name__ == "__main__":
    # Run Playwright test
    asyncio.run(capture_ajax_responses())
