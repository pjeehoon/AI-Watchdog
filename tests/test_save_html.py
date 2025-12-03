"""Save page HTML to file for inspection (without triggering DevTools detection)."""

import time
from DrissionPage import ChromiumPage, ChromiumOptions


def save_html():
    """Save page HTML to file."""

    url = "https://yeyak.seoul.go.kr/web/reservation/selectReservView.do?rsv_svc_id=S251106141716382049"

    options = ChromiumOptions()
    options.set_argument('--lang=ko-KR')
    options.set_argument('--window-size=1280,800')

    page = ChromiumPage(options)

    try:
        print(f"Navigating to: {url}")
        page.get(url)
        time.sleep(5)  # Wait for popup to appear

        print(f"URL: {page.url}")

        if "ipRedirect" in page.url:
            print("[BLOCKED]")
            return

        # Save full HTML to file
        html = page.html
        with open("page_dump.html", "w", encoding="utf-8") as f:
            f.write(html)
        print(f"\nSaved {len(html)} bytes to page_dump.html")

        # Also print a snippet around popup elements
        if "layer_pop" in html or "popup" in html.lower():
            print("\n--- Found popup-related HTML ---")
            # Find popup section
            for keyword in ["layer_pop", "popup", "pop_wrap", "modal"]:
                idx = html.lower().find(keyword)
                if idx > 0:
                    snippet = html[max(0, idx-100):idx+500]
                    print(f"\nSnippet around '{keyword}':")
                    print(snippet[:600])
                    print("...")
                    break

        print("\n\nBrowser stays open for 30 seconds...")
        time.sleep(30)

    finally:
        page.quit()
        print("Done")


if __name__ == "__main__":
    save_html()
