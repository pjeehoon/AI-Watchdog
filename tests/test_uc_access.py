"""Test Seoul site access using undetected-chromedriver."""

import undetected_chromedriver as uc
import time


def test_seoul_access():
    """Test accessing Seoul reservation site with undetected-chromedriver."""

    url = "https://yeyak.seoul.go.kr/web/search/selectPageListDetailSearchImg.do?code=T100&dCode=T108"

    print(f"Testing access to: {url}\n")

    # Configure Chrome options
    options = uc.ChromeOptions()
    options.add_argument("--lang=ko-KR")
    options.add_argument("--window-size=1280,800")

    # Set Windows Chrome binary location for WSL
    chrome_path = "/mnt/c/Program Files/Google/Chrome/Application/chrome.exe"
    options.binary_location = chrome_path

    print(f"Using Chrome at: {chrome_path}")
    print("Launching Chrome browser (non-headless)...")

    driver = uc.Chrome(options=options, use_subprocess=True)

    try:
        print("Navigating to Seoul reservation site...")
        driver.get(url)

        # Wait for page to load
        time.sleep(5)

        # Check current URL
        current_url = driver.current_url
        print(f"Current URL: {current_url}")

        # Get page title
        title = driver.title
        print(f"Page title: {title}")

        # Check for blocking message
        page_source = driver.page_source
        if "비정상 접근" in page_source or "차단" in page_source:
            print("\n❌ BLOCKED: Site detected bot access")
        elif "THREAT_CODE" in page_source:
            print("\n❌ BLOCKED: Threat code detected")
        else:
            print("\n✅ Page loaded successfully!")

            # Check for tennis court list
            if "테니스장" in page_source or "tennis" in page_source.lower():
                print("✅ Found tennis court content on page")

            # Count any list items that might be facilities
            from selenium.webdriver.common.by import By
            items = driver.find_elements(By.CSS_SELECTOR, ".list_item, .card_item, [class*='item']")
            print(f"Found {len(items)} list items on page")

        print("\n--- Page source snippet (first 2000 chars) ---")
        print(page_source[:2000])

        print("\n\nKeeping browser open for 30 seconds for manual inspection...")
        time.sleep(30)

    finally:
        driver.quit()
        print("\nBrowser closed.")


if __name__ == "__main__":
    test_seoul_access()
