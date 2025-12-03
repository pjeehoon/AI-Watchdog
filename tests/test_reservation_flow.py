"""Test reservation flow with login handling."""

import time
import json
from datetime import datetime
from DrissionPage import ChromiumPage, ChromiumOptions


def log(msg):
    """Print with timestamp."""
    print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] {msg}")


def test_reservation_flow():
    """Test the full reservation flow with login."""

    svc_id = "S251106141716382049"  # 12월계남테니스

    options = ChromiumOptions()
    options.set_argument('--lang=ko-KR')
    options.set_argument('--window-size=1400,900')
    options.set_argument('--user-data-dir', 'D:\\Git\\Personal\\AI-Watchdog\\chrome_user_data')

    page = ChromiumPage(options)

    try:
        # Step 1: Go to facility page
        url = f"https://yeyak.seoul.go.kr/web/reservation/selectReservView.do?rsv_svc_id={svc_id}"
        log("Step 1: Going to facility page...")
        page.get(url)

        # Handle any alert (duplicate login) - quick check
        try:
            page.handle_alert(accept=True, timeout=0.5)
            log("Alert handled (duplicate login)")
        except:
            pass

        # Check if we need to login
        log(f"Current URL: {page.url}")

        # Check if logged in by looking for login link
        need_login = page.run_js('''
            var links = document.querySelectorAll('a');
            for (var link of links) {
                if (link.innerText.includes('로그인')) {
                    return true;
                }
            }
            return false;
        ''')

        if need_login:
            log("Need to login - clicking 로그인...")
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

            log(f"Login page URL: {page.url}")

            # Click Naver login
            log("Clicking 네이버 로그인...")
            page.run_js('''
                var links = document.querySelectorAll('a, button, img');
                for (var el of links) {
                    var text = el.innerText || el.alt || '';
                    if (text.includes('네이버') || el.src && el.src.includes('naver')) {
                        el.click();
                        break;
                    }
                }
            ''')

            time.sleep(5)
            log(f"After Naver click URL: {page.url}")

            # If on Naver login page, enter credentials
            if 'naver.com' in page.url:
                log("On Naver login page - entering credentials...")

                # Enter ID using keyboard simulation (more reliable)
                id_input = page.ele('#id', timeout=3)
                if id_input:
                    id_input.click()
                    id_input.input('jeehoonpark')
                    time.sleep(0.5)

                pw_input = page.ele('#pw', timeout=3)
                if pw_input:
                    pw_input.click()
                    pw_input.input('Arbit123!@')
                    time.sleep(0.5)

                # Click login button
                login_btn = page.ele('#log\\.login', timeout=3)
                if login_btn:
                    login_btn.click()
                    log("Clicked login button")

                time.sleep(5)

            log(f"After login URL: {page.url}")

            # Go back to facility page
            log("Going back to facility page...")
            page.get(url)
            time.sleep(3)

        # Close popups
        log("Closing popups...")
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
                    log(f"  Closed popup {i+1}")
                    time.sleep(0.1)
                else:
                    break
            except:
                break

        # Step 2: Click "예약하기" button
        log("Step 2: Clicking 예약하기 button...")
        clicked = page.run_js('''
            var buttons = document.querySelectorAll('a, button');
            for (var btn of buttons) {
                var text = btn.innerText || '';
                if (text.includes('예약하기')) {
                    btn.click();
                    return true;
                }
            }
            return false;
        ''')

        if clicked:
            log("Clicked!")

        # Handle any alert - quick check
        try:
            page.handle_alert(accept=True, timeout=0.5)
            log("Alert handled")
        except:
            pass

        # Wait for calendar to appear
        page.ele('css:#calendar', timeout=3)
        log(f"URL: {page.url}")

        # Step 3: Find and click available date
        log("Step 3: Finding available dates...")
        available_dates = page.run_js('''
            var cells = document.querySelectorAll('td.able');
            var dates = [];
            cells.forEach(function(c) {
                var id = c.id.replace('calendar_', '');
                if (id.length === 8) dates.push(id);
            });
            return JSON.stringify(dates);
        ''')
        log(f"Available dates: {available_dates}")

        dates = json.loads(available_dates)
        log(f"Found {len(dates)} available dates: {dates}")

        # Step 4: Click each available date and collect time slots
        log("Step 4: Collecting time slots for each date")
        all_slots = []

        for ymd in dates:
            log(f"Clicking date {ymd}...")

            # Use DrissionPage native click (more human-like) instead of JS click
            log(f"  Finding element...")
            date_link = page.ele(f'css:#cal_{ymd}', timeout=0.5)
            log(f"  Element found, clicking...")
            if date_link:
                date_link.click()
                log(f"  Clicked!")
            else:
                log(f"  Could not find element #cal_{ymd}")
                continue

            # Wait for time slots to update (check for useUnit content)
            time.sleep(0.1)  # Minimal wait for AJAX

            # Check if redirected (bot detected)
            if 'insertFormReserve.do' not in page.url:
                log(f"  WARNING: Redirected to {page.url}")
                log("  Bot detection triggered! Stopping...")
                break

            # Parse time slots from ul#useUnit
            log(f"  Parsing slots...")
            slots_json = page.run_js('''
                var slots = [];
                var items = document.querySelectorAll('#useUnit li a.rsv_unit_seq_row');
                items.forEach(function(a) {
                    var text = a.innerText || '';
                    // Extract current/total from text like "06:00~08:00 (0/1)"
                    var match = text.match(/\\((\\d+)\\/(\\d+)\\)/);
                    var current = match ? parseInt(match[1]) : 0;
                    var total = match ? parseInt(match[2]) : 0;

                    slots.push({
                        unit_seq: a.getAttribute('data-rsv-unit-seq'),
                        start_time: a.getAttribute('data-start-hm'),
                        end_time: a.getAttribute('data-end-hm'),
                        date: a.getAttribute('data-use-de'),
                        current: current,
                        total: total,
                        available: current < total,
                        text: text.trim()
                    });
                });
                return JSON.stringify(slots);
            ''')

            slots = json.loads(slots_json)
            log(f"  Found {len(slots)} time slot(s):")
            for slot in slots:
                status = "AVAILABLE" if slot['available'] else "FULL"
                log(f"    {slot['start_time']}~{slot['end_time']} ({slot['current']}/{slot['total']}) [{status}]")

            all_slots.extend(slots)

        # Summary
        log("=== SUMMARY ===")
        log(f"Total slots collected: {len(all_slots)}")
        available_slots = [s for s in all_slots if s['available']]
        log(f"Available slots: {len(available_slots)}")
        for slot in available_slots:
            log(f"  {slot['date']} {slot['start_time']}~{slot['end_time']}")

        log("Done!")

    finally:
        page.quit()
        log("Browser closed")


if __name__ == "__main__":
    test_reservation_flow()
