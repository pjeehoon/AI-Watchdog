"""Test clicking the popup close button."""

import time
from DrissionPage import ChromiumPage, ChromiumOptions


def test():
    url = "https://yeyak.seoul.go.kr/web/reservation/selectReservView.do?rsv_svc_id=S251106141716382049"

    options = ChromiumOptions()
    options.set_argument('--lang=ko-KR')

    page = ChromiumPage(options)

    try:
        print(f"Navigating to: {url}")
        page.get(url)
        time.sleep(4)

        print(f"URL: {page.url}")

        # Close popups
        print("\n--- Closing popups ---")
        for i in range(5):
            try:
                btn = page.ele('.pop_x', timeout=2)
                if btn:
                    print(f"Closing popup {i+1}...")
                    btn.click()
                    time.sleep(1)
                else:
                    print(f"No more popups after {i}")
                    break
            except Exception as e:
                print(f"Popup {i+1} click failed (probably not visible): {type(e).__name__}")
                break

        print("\n--- Popup closed, checking calendar ---")
        time.sleep(3)

        # Debug: save current HTML
        html = page.html
        with open("after_popup.html", "w", encoding="utf-8") as f:
            f.write(html)
        print(f"Saved HTML ({len(html)} bytes) to after_popup.html")

        # Check if calendar div exists
        cal_div = page.ele('#calendar')
        print(f"#calendar div found: {bool(cal_div)}")

        # Find calendar cells
        cells = page.eles('.tbl_cal td[id^="calendar_"]')
        print(f"Calendar cells found: {len(cells)}")

        # Try different selector
        cells2 = page.eles('td[id^="calendar_"]')
        print(f"td[id^=calendar_] found: {len(cells2)}")

        # Try using JavaScript
        print("\n--- Trying JavaScript ---")
        js_result = page.run_js('''
            var cells = document.querySelectorAll('td[id^="calendar_"]');
            var result = [];
            cells.forEach(function(c) {
                result.push({
                    id: c.id,
                    className: c.className,
                    text: c.innerText.substring(0, 20)
                });
            });
            return JSON.stringify(result.slice(0, 10));
        ''')
        print(f"JS found: {js_result}")

        # Show available dates
        available = []
        for cell in cells:
            cell_id = cell.attr('id') or ''
            cell_class = cell.attr('class') or ''
            if 'able' in cell_class:
                ymd = cell_id.replace('calendar_', '')
                available.append(ymd)
                print(f"  Available: {ymd}")

        # Try clicking on an available date
        if available:
            ymd = available[0]
            print(f"\n--- Clicking date {ymd} to see time slots ---")
            date_link = page.ele(f'#cal_{ymd}')
            if date_link:
                date_link.click()
                time.sleep(2)

                # Look for time slot elements
                print("Looking for time slot elements...")

                # Try various selectors
                selectors = [
                    '.turn_list li',
                    '.time_list li',
                    '.tbl_turn tr',
                    '[class*="turn"]',
                    '[class*="time"]',
                ]

                for sel in selectors:
                    items = page.eles(sel)
                    if items:
                        print(f"  {sel}: {len(items)} items")
                        for item in items[:5]:
                            print(f"    - {item.text[:50] if item.text else 'no text'}")

        print("\nBrowser open for 30 seconds...")
        time.sleep(30)

    finally:
        page.quit()


if __name__ == "__main__":
    test()
