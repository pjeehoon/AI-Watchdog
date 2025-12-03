"""Test clicking a date and capturing time slot HTML."""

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

        # Close popups
        print("Closing popups...")
        for i in range(5):
            try:
                result = page.run_js('''
                    var btn = document.querySelector('button.pop_x');
                    if (btn && btn.offsetParent !== null) {
                        btn.click();
                        return true;
                    }
                    return false;
                ''')
                if result:
                    print(f"  Closed popup {i+1}")
                    time.sleep(0.5)
                else:
                    break
            except:
                break

        time.sleep(2)

        # Find an available (white) day using JavaScript
        print("\n--- Finding available dates ---")
        available_dates = page.run_js('''
            var cells = document.querySelectorAll('td.able');
            var dates = [];
            cells.forEach(function(c) {
                var id = c.id.replace('calendar_', '');
                dates.push(id);
            });
            return JSON.stringify(dates);
        ''')
        print(f"Available dates: {available_dates}")

        import json
        dates = json.loads(available_dates)

        if dates:
            ymd = dates[0]  # Click the first available date
            print(f"\n--- Clicking available date {ymd} ---")

            page.run_js(f'''
                var link = document.getElementById('cal_{ymd}');
                if (link) link.click();
            ''')

            print("Clicked! Waiting 5 seconds for time slots to load...")
            time.sleep(5)

            # Save HTML after clicking
            html = page.html
            with open("after_click_date.html", "w", encoding="utf-8") as f:
                f.write(html)
            print(f"Saved HTML ({len(html)} bytes) to after_click_date.html")

            print("\n=== BROWSER PAUSED - Please observe the time slot area ===")
            print("Take a screenshot if you see time slots!")
            print("Browser will stay open for 120 seconds...")
            time.sleep(120)
        else:
            print("No available dates found!")

    finally:
        page.quit()


if __name__ == "__main__":
    test()
