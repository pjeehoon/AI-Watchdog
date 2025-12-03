"""Test popup closing on Seoul facility page."""

import time
from DrissionPage import ChromiumPage, ChromiumOptions


def test_popup():
    """Test closing the popup."""

    url = "https://yeyak.seoul.go.kr/web/reservation/selectReservView.do?rsv_svc_id=S251106141716382049"

    options = ChromiumOptions()
    options.set_argument('--lang=ko-KR')
    options.set_argument('--window-size=1280,800')

    page = ChromiumPage(options)

    try:
        print(f"Navigating to: {url}")
        page.get(url)
        time.sleep(3)

        print(f"URL: {page.url}")

        # Check for popup
        print("\n--- Looking for popup elements ---")

        # Check if there's a visible popup
        popup = page.ele('.layer_pop, .popup, [class*="pop"]', timeout=2)
        print(f"Popup element found: {popup is not None}")

        # Look for the close button with text "팝업닫기"
        print("\n--- Looking for close button ---")
        close_btn = page.ele('@@text():팝업닫기', timeout=2)
        print(f"'팝업닫기' button found: {close_btn is not None}")

        if close_btn:
            print("Clicking close button...")
            close_btn.click()
            time.sleep(1)
            print("Clicked!")

        # Check again for any remaining popups
        time.sleep(1)
        close_btn2 = page.ele('@@text():팝업닫기', timeout=2)
        if close_btn2:
            print("Second popup found, clicking...")
            close_btn2.click()
            time.sleep(1)

        # Wait for popups to fully close
        print("Waiting for calendar to load...")
        time.sleep(3)

        # Now check if calendar is visible
        print("\n--- Checking calendar ---")
        calendar = page.ele('#calendar', timeout=5)
        print(f"Calendar found: {calendar is not None}")

        # Try multiple selectors for calendar cells
        print("\n--- Trying different selectors for calendar cells ---")
        selectors = [
            '.tbl_cal td',
            '#calendar td',
            '.cal_wrap td',
            'table td',
            '.tbl_cal tbody td',
        ]

        for sel in selectors:
            cells = page.eles(sel)
            if cells:
                print(f"  {sel}: {len(cells)} cells")
                # Show first few
                for cell in cells[:3]:
                    cid = cell.attr('id') or 'no-id'
                    cclass = cell.attr('class') or 'no-class'
                    text = cell.text[:15] if cell.text else ''
                    print(f"    id={cid}, class={cclass}, text={text}")
                break
        else:
            print("  No cells found with any selector")

        # Show some page HTML
        print("\n--- Calendar HTML snippet ---")
        cal_html = calendar.html if calendar else "No calendar"
        print(cal_html[:1000] if len(cal_html) > 1000 else cal_html)

        print("\n\nBrowser stays open for 30 seconds...")
        time.sleep(30)

    finally:
        page.quit()


if __name__ == "__main__":
    test_popup()
