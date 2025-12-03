"""Test popup closing with JavaScript click."""

import time
from DrissionPage import ChromiumPage, ChromiumOptions


def test_popup():
    """Test closing the popup with various methods."""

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

        # Try to find and click the X button in the popup header
        print("\n--- Attempting to close popup ---")

        # Method 1: Look for the X/close button by various selectors
        close_selectors = [
            '.popup_header .close',
            '.layer_pop .btn_close',
            '.pop_close',
            'button.close',
            '.modal-header .close',
            '[class*="close"]',
            'a.close',
        ]

        for sel in close_selectors:
            try:
                btn = page.ele(sel, timeout=1)
                if btn:
                    print(f"Found button with selector: {sel}")
                    print(f"  Tag: {btn.tag}, Text: {btn.text[:30] if btn.text else 'none'}")
            except:
                pass

        # Method 2: Run JavaScript to close
        print("\nTrying JavaScript methods...")

        # Try to find close button and click via JS
        js_code = """
        // Find and click any close button
        var closeButtons = document.querySelectorAll('[class*="close"], [onclick*="close"], button');
        for (var btn of closeButtons) {
            var text = btn.innerText || btn.textContent || '';
            if (text.includes('닫기') || text.includes('close') || btn.className.includes('close')) {
                console.log('Found close button:', btn);
                btn.click();
                return 'clicked: ' + text;
            }
        }
        // Try to find popup and remove it
        var popups = document.querySelectorAll('.layer_pop, .popup, [class*="pop"]');
        if (popups.length > 0) {
            popups[0].style.display = 'none';
            return 'hidden popup';
        }
        return 'no button found';
        """

        result = page.run_js(js_code)
        print(f"JS result: {result}")

        time.sleep(2)

        # Check if popup is still there
        popup = page.ele('.layer_pop, .popup, [class*="pop"]', timeout=1)
        print(f"\nPopup still visible: {popup is not None}")

        # Now check calendar
        print("\n--- Checking calendar ---")
        time.sleep(2)

        cells = page.eles('.tbl_cal td')
        print(f"Calendar cells: {len(cells)}")

        if cells:
            for cell in cells[:5]:
                cid = cell.attr('id') or 'no-id'
                cclass = cell.attr('class') or ''
                text = cell.text[:20] if cell.text else ''
                print(f"  {cid}: class={cclass[:30]}, text={text}")

        print("\n\nBrowser stays open for 60 seconds - please close popup manually and observe...")
        time.sleep(60)

    finally:
        page.quit()


if __name__ == "__main__":
    test_popup()
