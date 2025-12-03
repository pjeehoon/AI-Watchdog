"""Test Seoul site access using undetected-chromedriver on Windows."""

import undetected_chromedriver as uc
import time
import random


def human_delay(min_sec=1, max_sec=3):
    """Random delay to simulate human behavior."""
    time.sleep(random.uniform(min_sec, max_sec))


def test_seoul_access():
    """Test accessing Seoul reservation site with undetected-chromedriver."""

    target_url = "https://yeyak.seoul.go.kr/web/search/selectPageListDetailSearchImg.do?code=T100&dCode=T108"
    home_url = "https://yeyak.seoul.go.kr/"

    print(f"Target: {target_url}\n")

    # Configure Chrome options
    options = uc.ChromeOptions()
    options.add_argument("--lang=ko-KR")
    options.add_argument("--window-size=1280,800")
    # Disable automation flags
    options.add_argument("--disable-blink-features=AutomationControlled")

    print("Launching Chrome browser (non-headless)...")

    driver = uc.Chrome(options=options, use_subprocess=True, version_main=142)

    try:
        # Step 1: Go to homepage first (more natural)
        print("Step 1: Going to homepage first...")
        driver.get(home_url)
        human_delay(3, 5)

        print(f"  Homepage URL: {driver.current_url}")
        print(f"  Homepage title: {driver.title}")

        # Check if blocked on homepage
        if "ipRedirect" in driver.current_url or "threat" in driver.current_url.lower():
            print("\n[BLOCKED] Even homepage is blocked!")
        else:
            print("  Homepage loaded OK")

            # Step 2: Navigate to tennis courts via link or direct URL
            print("\nStep 2: Navigating to tennis courts page...")
            human_delay(2, 4)
            driver.get(target_url)
            human_delay(4, 6)

        # Wait for page to load
        time.sleep(2)

        # Check current URL
        current_url = driver.current_url
        print(f"Current URL: {current_url}")

        # Get page title
        title = driver.title
        print(f"Page title: {title}")

        # Check for blocking message
        page_source = driver.page_source
        if "비정상 접근" in page_source or "차단" in page_source:
            print("\n[BLOCKED] Site detected bot access")
        elif "THREAT_CODE" in page_source:
            print("\n[BLOCKED] Threat code detected")
        else:
            print("\n[SUCCESS] Page loaded successfully!")

            # Check for tennis court list
            if "테니스장" in page_source or "tennis" in page_source.lower():
                print("[SUCCESS] Found tennis court content on page")

            # Count any list items that might be facilities
            from selenium.webdriver.common.by import By
            items = driver.find_elements(By.CSS_SELECTOR, ".img_item, .card_item, [class*='item']")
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
