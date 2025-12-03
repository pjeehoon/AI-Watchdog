"""Test Seoul site access using DrissionPage (alternative to Selenium)."""

from DrissionPage import ChromiumPage, ChromiumOptions
import time


def test_seoul_access():
    """Test accessing Seoul reservation site with DrissionPage."""

    target_url = "https://yeyak.seoul.go.kr/web/search/selectPageListDetailSearchImg.do?code=T100&dCode=T108"
    home_url = "https://yeyak.seoul.go.kr/"

    print(f"Target: {target_url}\n")

    # Configure options - use existing Chrome with user profile
    options = ChromiumOptions()
    options.set_argument('--lang=ko-KR')
    options.set_argument('--window-size=1280,800')
    # Use a fresh user data directory (not your main profile to avoid conflicts)
    options.set_argument('--user-data-dir', 'D:\\Git\\Personal\\AI-Watchdog\\chrome_profile')
    options.auto_port()  # Auto find available port

    print("Launching Chrome browser with DrissionPage (fresh profile)...")

    page = ChromiumPage(options)

    try:
        # Step 1: Go to homepage first
        print("Step 1: Going to homepage first...")
        page.get(home_url)
        time.sleep(3)

        current_url = page.url
        title = page.title
        print(f"  URL: {current_url}")
        print(f"  Title: {title}")

        # Check if blocked
        if "ipRedirect" in current_url or "threat" in current_url.lower():
            print("\n[BLOCKED] Homepage blocked!")
        else:
            print("  Homepage loaded OK!")

            # Step 2: Navigate to tennis courts
            print("\nStep 2: Navigating to tennis courts page...")
            time.sleep(2)
            page.get(target_url)
            time.sleep(5)

            current_url = page.url
            print(f"  URL: {current_url}")

            if "ipRedirect" in current_url:
                print("\n[BLOCKED] Tennis page blocked!")
            else:
                print("\n[SUCCESS] Page loaded!")

                # Check for tennis content
                html = page.html
                if "테니스장" in html or "tennis" in html.lower():
                    print("[SUCCESS] Found tennis court content!")

        print("\nKeeping browser open for 30 seconds...")
        time.sleep(30)

    finally:
        page.quit()
        print("\nBrowser closed.")


if __name__ == "__main__":
    test_seoul_access()
