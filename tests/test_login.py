"""Test login page on Seoul reservation site."""

import time
from DrissionPage import ChromiumPage, ChromiumOptions


def test_login():
    """Explore the login page structure."""

    url = "https://yeyak.seoul.go.kr/web/main.do"

    options = ChromiumOptions()
    options.set_argument('--lang=ko-KR')
    options.set_argument('--window-size=1400,900')

    page = ChromiumPage(options)

    try:
        print(f"Navigating to: {url}")
        page.get(url)
        time.sleep(3)

        print(f"URL: {page.url}")

        # Click on "로그인" button
        print("\n--- Clicking 로그인 button ---")
        page.run_js('''
            var links = document.querySelectorAll('a');
            for (var link of links) {
                if (link.innerText.includes('로그인')) {
                    link.click();
                    break;
                }
            }
        ''')

        time.sleep(3)
        print(f"Login page URL: {page.url}")

        # Save login page HTML
        html = page.html
        with open("login_page.html", "w", encoding="utf-8") as f:
            f.write(html)
        print(f"Saved login page HTML ({len(html)} bytes)")

        print("\n=== BROWSER PAUSED - Login page should be visible ===")
        print("Take a screenshot as login_page.png")
        print("Browser open for 120 seconds...")
        time.sleep(120)

    finally:
        page.quit()
        print("Done")


if __name__ == "__main__":
    test_login()
