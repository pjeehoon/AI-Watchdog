"""Test Naver login on Seoul reservation site."""

import time
from DrissionPage import ChromiumPage, ChromiumOptions


def test_naver_login():
    """Login with Naver and navigate to tennis courts."""

    options = ChromiumOptions()
    options.set_argument('--lang=ko-KR')
    options.set_argument('--window-size=1400,900')

    page = ChromiumPage(options)

    try:
        # Step 1: Go to login page
        print("Step 1: Going to login page...")
        page.get("https://yeyak.seoul.go.kr/web/loginForm.do")
        time.sleep(3)

        print(f"URL: {page.url}")

        # Step 2: Click "네이버 아이디로 로그인"
        print("\nStep 2: Clicking 네이버 로그인...")
        page.run_js('''
            var links = document.querySelectorAll('a, button');
            for (var el of links) {
                var text = el.innerText || '';
                if (text.includes('네이버')) {
                    el.click();
                    break;
                }
            }
        ''')

        time.sleep(3)
        print(f"URL after Naver click: {page.url}")

        # Check if we need to login to Naver
        if 'naver.com' in page.url:
            print("\nStep 3: Naver login page detected")
            print("Entering credentials...")

            # Enter ID
            page.run_js('''
                var idInput = document.querySelector('#id');
                if (idInput) {
                    idInput.value = 'jeehoonpark';
                    idInput.dispatchEvent(new Event('input', { bubbles: true }));
                }
            ''')
            time.sleep(0.5)

            # Enter password
            page.run_js('''
                var pwInput = document.querySelector('#pw');
                if (pwInput) {
                    pwInput.value = 'Arbit123!@';
                    pwInput.dispatchEvent(new Event('input', { bubbles: true }));
                }
            ''')
            time.sleep(0.5)

            # Click login button
            print("Clicking login button...")
            page.run_js('''
                var loginBtn = document.querySelector('#log\\.login, .btn_login, button[type="submit"]');
                if (loginBtn) loginBtn.click();
            ''')

            time.sleep(5)
            print(f"URL after login: {page.url}")

        # Check if already logged in or redirected back
        print(f"\nCurrent URL: {page.url}")

        # Wait for user to observe
        print("\n=== BROWSER PAUSED ===")
        print("Check if login was successful.")
        print("If needed, complete any additional verification manually.")
        print("Browser open for 120 seconds...")
        time.sleep(120)

    finally:
        page.quit()
        print("Done")


if __name__ == "__main__":
    test_naver_login()
