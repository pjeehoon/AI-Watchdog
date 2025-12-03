"""Test the full reservation page flow."""

import asyncio
import json
from playwright.async_api import async_playwright


async def test_full_flow():
    """Test the complete flow: page load -> calendar -> date click -> time slots."""

    svc_id = "S241119091923635348"

    print(f"Testing full flow for: {svc_id}\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 800},
            locale="ko-KR",
        )

        # Capture all AJAX responses
        ajax_responses = {}

        async def capture_response(response):
            url = response.url
            if "Ajax" in url or ".do" in url:
                try:
                    text = await response.text()
                    if text.strip().startswith("{"):
                        data = json.loads(text)
                        endpoint = url.split("/")[-1].split("?")[0]
                        ajax_responses[endpoint] = data
                        print(f"📥 Captured {endpoint}: {list(data.keys())}")
                except:
                    pass

        page = await context.new_page()
        page.on("response", capture_response)

        # Step 1: Load the service page
        url = f"https://yeyak.seoul.go.kr/web/reservation/selectReservView.do?rsv_svc_id={svc_id}"
        print(f"1. Loading: {url}")

        await page.goto(url, wait_until="networkidle")
        await page.wait_for_timeout(3000)

        # Check page loaded
        title = await page.title()
        print(f"   Page title: {title}")

        # Get page content length
        content = await page.content()
        print(f"   Content length: {len(content)}")

        # Check for calendar
        calendar = await page.query_selector('#calendar, .calendar_wrap, [id*="calendar"]')
        if calendar:
            print("   ✅ Calendar found")

            # Get calendar HTML
            cal_html = await calendar.inner_html()
            print(f"   Calendar HTML length: {len(cal_html)}")

            # Find clickable dates
            able_dates = await page.query_selector_all('.able, [class*="able"]')
            print(f"   Clickable dates: {len(able_dates)}")

            if able_dates:
                # Click first available date
                first_date = able_dates[0]
                date_id = await first_date.get_attribute("id")
                date_text = await first_date.text_content()
                print(f"\n2. Clicking date: {date_id} ({date_text.strip()[:20]})")

                await first_date.click()
                await page.wait_for_timeout(2000)

                # Check for time slots
                print("\n3. Looking for time slots...")

                # Try different selectors
                slot_selectors = [
                    '.turn_list li',
                    '.turn_item',
                    '.time_item',
                    '.slot_item',
                    '.tbl_turn tbody tr',
                    '[class*="turn"]',
                    '[class*="slot"]',
                ]

                for sel in slot_selectors:
                    slots = await page.query_selector_all(sel)
                    if slots:
                        print(f"   ✅ Found {len(slots)} items with selector: {sel}")

                        # Print first few slots
                        for slot in slots[:5]:
                            text = await slot.text_content()
                            cls = await slot.get_attribute("class")
                            print(f"      - {text.strip()[:50]} [class: {cls}]")
                        break
                else:
                    print("   ❌ No time slots found with any selector")

                    # Check turn area
                    turn_area = await page.query_selector('#turn_wrap, .turn_wrap, #turnArea')
                    if turn_area:
                        turn_html = await turn_area.inner_html()
                        print(f"   Turn area HTML ({len(turn_html)} chars):\n{turn_html[:500]}")

        else:
            print("   ❌ Calendar not found")

            # Try to find what's on the page
            print("\n   Searching page structure...")

            # Look for any reservation-related elements
            elements = await page.query_selector_all('[class*="rsv"], [class*="reserv"], [id*="rsv"]')
            print(f"   Found {len(elements)} reservation-related elements")

            for el in elements[:5]:
                tag = await el.evaluate("el => el.tagName")
                cls = await el.get_attribute("class")
                print(f"      <{tag}> class='{cls}'")

        # Print all captured AJAX responses
        print("\n" + "=" * 60)
        print("Captured AJAX responses:")
        for endpoint, data in ajax_responses.items():
            print(f"\n  {endpoint}:")
            for key, val in data.items():
                if isinstance(val, list):
                    print(f"    {key}: list[{len(val)}]")
                elif isinstance(val, dict):
                    print(f"    {key}: dict with {len(val)} keys")
                else:
                    print(f"    {key}: {str(val)[:50]}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(test_full_flow())
