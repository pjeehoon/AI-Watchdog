"""Debug page structure for Seoul reservation."""

import asyncio
from playwright.async_api import async_playwright


async def inspect_page():
    """Inspect the page structure."""

    svc_id = "S241119091923635348"
    url = f"https://yeyak.seoul.go.kr/web/reservation/selectReservView.do?rsv_svc_id={svc_id}"

    print(f"Inspecting: {url}\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        await page.goto(url, wait_until="networkidle")
        await page.wait_for_timeout(3000)

        # Get page title
        title = await page.title()
        print(f"Page title: {title}")

        # Check for various calendar selectors
        selectors_to_check = [
            "#calendar",
            ".calendar",
            ".calendar_wrap",
            ".calendar_body",
            "#cal_wrap",
            ".cal_wrap",
            "[class*='calendar']",
            "[id*='calendar']",
            ".rsv_calendar",
            "#reserv_calendar",
        ]

        print("\nChecking calendar selectors:")
        for sel in selectors_to_check:
            el = await page.query_selector(sel)
            if el:
                tag = await el.evaluate("el => el.tagName")
                cls = await el.get_attribute("class")
                print(f"  ✅ {sel} -> <{tag}> class='{cls}'")
            else:
                print(f"  ❌ {sel}")

        # Get all main content divs
        print("\nMain content structure:")
        content_divs = await page.query_selector_all('.content > *, .container > *, main > *')
        for div in content_divs[:10]:
            tag = await div.evaluate("el => el.tagName")
            cls = await div.get_attribute("class") or ""
            id_attr = await div.get_attribute("id") or ""
            text = (await div.text_content() or "")[:50].strip()
            print(f"  <{tag}> id='{id_attr}' class='{cls[:50]}' text='{text}'")

        # Check for form elements that indicate what type of reservation this is
        print("\nForm elements:")
        forms = await page.query_selector_all('input[type="hidden"]')
        for form in forms[:15]:
            name = await form.get_attribute("name") or ""
            value = await form.get_attribute("value") or ""
            if name:
                print(f"  {name} = {value[:50]}")

        # Get page HTML snippet around reservation area
        print("\nLooking for reservation content...")
        rsv_area = await page.query_selector('.rsv_wrap, .reserv_wrap, .reserve_wrap, [class*="reserv"]')
        if rsv_area:
            html = await rsv_area.inner_html()
            print(f"Found reservation area, HTML length: {len(html)}")
            print(f"First 500 chars:\n{html[:500]}")
        else:
            # Get body content
            body = await page.query_selector('body')
            html = await body.inner_html()
            print(f"Body HTML length: {len(html)}")

            # Search for calendar-related content
            if "calendar" in html.lower():
                idx = html.lower().find("calendar")
                print(f"\nFound 'calendar' at position {idx}")
                print(f"Context: ...{html[max(0,idx-100):idx+200]}...")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(inspect_page())
