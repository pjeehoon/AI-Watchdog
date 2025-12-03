"""Debug the Seoul facility page structure."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from DrissionPage import ChromiumPage, ChromiumOptions


def debug_facility_page():
    """Debug the page structure of a facility."""

    test_svc_id = "S251106141716382049"
    url = f"https://yeyak.seoul.go.kr/web/reservation/selectReservView.do?rsv_svc_id={test_svc_id}"

    print(f"\nDebug: {url}\n")

    options = ChromiumOptions()
    options.set_argument('--lang=ko-KR')
    options.set_argument('--window-size=1280,800')
    options.set_argument('--user-data-dir', 'D:\\Git\\Personal\\AI-Watchdog\\chrome_profile')
    options.auto_port()

    page = ChromiumPage(options)

    try:
        # Start network listening
        page.listen.start('Ajax')

        page.get(url)
        time.sleep(3)

        print(f"Current URL: {page.url}")
        print(f"Title: {page.title}")

        # Check for blocking
        if "ipRedirect" in page.url:
            print("\n[BLOCKED!]")
            return

        print("\n--- Checking for calendar element ---")
        cal = page.ele('#calendar', timeout=3)
        print(f"#calendar found: {cal is not None}")

        # Look for date cells
        print("\n--- Looking for date cells ---")
        selectors = [
            '.fc-day',
            '.cal_day',
            '[id^="calendar_"]',
            '.fc-daygrid-day',
            'td[data-date]',
            '.rsv_cal td',
        ]

        for sel in selectors:
            elements = page.eles(sel)
            if elements:
                print(f"  {sel}: {len(elements)} elements")
                # Show first element details
                first = elements[0]
                print(f"    First: id={first.attr('id')}, class={first.attr('class')[:50] if first.attr('class') else 'None'}...")

        # Check captured AJAX
        print("\n--- Captured AJAX responses ---")
        try:
            for i in range(5):  # Try to get up to 5 packets
                packet = page.listen.wait(timeout=2)
                if packet:
                    print(f"  URL: {packet.url[:80]}...")
                    if packet.response.body:
                        body = packet.response.body[:200]
                        print(f"  Body preview: {body}...")
        except:
            pass
        finally:
            page.listen.stop()

        # Look at calendar table cells
        print("\n--- Calendar table cells ---")
        cells = page.eles('.tbl_cal td')
        print(f"Found {len(cells)} td cells")
        for i, cell in enumerate(cells[:15]):
            cell_id = cell.attr('id') or 'no-id'
            cell_class = cell.attr('class') or 'no-class'
            text = cell.text.strip()[:30] if cell.text else ''
            print(f"  [{i}] id={cell_id}, class={cell_class}, text={text}")

        # Look for clickable dates
        print("\n--- Looking for clickable date cells ---")
        clickable = page.eles('.tbl_cal td.able, .tbl_cal td[onclick]')
        print(f"Found {len(clickable)} clickable cells")
        for cell in clickable[:5]:
            print(f"  id={cell.attr('id')}, onclick={cell.attr('onclick')[:50] if cell.attr('onclick') else 'None'}")

        # Print some of the page HTML around calendar
        print("\n--- Page HTML snippet (calendar table) ---")
        html = page.html
        if 'tbl_cal' in html:
            idx = html.find('tbl_cal')
            print(html[idx:idx+1500])

        print("\n\nKeeping browser open for 30 seconds...")
        time.sleep(30)

    finally:
        page.quit()


if __name__ == "__main__":
    debug_facility_page()
