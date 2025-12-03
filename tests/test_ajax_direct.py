"""Test calling Seoul AJAX endpoints directly with session."""

import asyncio
import aiohttp
import json
from datetime import date, timedelta


async def test_ajax_with_session():
    """Call AJAX endpoints using session from visiting the page first."""

    svc_id = "S241119091923635348"  # 응봉공원 테니스장

    print(f"Testing AJAX endpoints for: {svc_id}\n")

    async with aiohttp.ClientSession() as session:
        # First, visit the main page to get cookies/session
        main_url = f"https://yeyak.seoul.go.kr/web/reservation/selectReservView.do?rsv_svc_id={svc_id}"

        print(f"1. Getting session from: {main_url}")
        async with session.get(main_url) as resp:
            print(f"   Status: {resp.status}")
            cookies = session.cookie_jar.filter_cookies(main_url)
            print(f"   Cookies: {dict(cookies)}")

            # Parse the page to get hidden form values
            html = await resp.text()

            # Extract key form values
            import re

            use_time_unit = re.search(r'id="use_time_unit_code"[^>]*value="([^"]*)"', html)
            tme_ty_code = re.search(r'id="tme_ty_code"[^>]*value="([^"]*)"', html)
            slt_year = re.search(r'id="sltYear"[^>]*value="([^"]*)"', html)
            slt_month = re.search(r'id="sltMonth"[^>]*value="([^"]*)"', html)

            print(f"\n   Form values found:")
            print(f"   - use_time_unit_code: {use_time_unit.group(1) if use_time_unit else 'not found'}")
            print(f"   - tme_ty_code: {tme_ty_code.group(1) if tme_ty_code else 'not found'}")
            print(f"   - sltYear: {slt_year.group(1) if slt_year else 'not found'}")
            print(f"   - sltMonth: {slt_month.group(1) if slt_month else 'not found'}")

        # Now call the calendar AJAX
        print(f"\n2. Calling calendar AJAX...")

        ajax_url = "https://yeyak.seoul.go.kr/web/reservation/selectListReservCalAjax.do"

        # Use current date
        today = date.today()

        form_data = {
            "rsv_svc_id": svc_id,
            "use_time_unit_code": use_time_unit.group(1) if use_time_unit else "B402",
            "tme_ty_code": tme_ty_code.group(1) if tme_ty_code else "TM02",
            "yyyy": str(today.year),
            "mm": str(today.month).zfill(2),
        }

        print(f"   POST data: {form_data}")

        headers = {
            "X-Requested-With": "XMLHttpRequest",
            "Referer": main_url,
            "Content-Type": "application/x-www-form-urlencoded",
        }

        async with session.post(ajax_url, data=form_data, headers=headers) as resp:
            print(f"   Status: {resp.status}")
            text = await resp.text()

            if text:
                try:
                    data = json.loads(text)
                    print(f"   Response keys: {list(data.keys())}")

                    # Show calendar data
                    if "resultListDays" in data:
                        days = data["resultListDays"]
                        print(f"\n   Calendar days ({len(days)} total):")
                        for day in days[:10]:
                            print(f"      {day.get('YMD')}: reservable={day.get('SVC_RESVE_CODE')}")

                    if "resultListTm" in data:
                        times = data["resultListTm"]
                        print(f"\n   Time slots ({len(times)} dates with slots):")
                        for ymd, slots in list(times.items())[:5]:
                            print(f"      {ymd}: posbl={slots.get('RCEPT_POSBL_YN')}, cnt={slots.get('RESVE_POSBL_CNT')}/{slots.get('RCRIT_NMPR_CNT')}")

                except json.JSONDecodeError:
                    print(f"   Raw response: {text[:500]}")
            else:
                print("   Empty response")

        # Try time check AJAX for a specific date
        print(f"\n3. Calling time check AJAX...")

        # Find a reservable date from previous response
        test_date = (today + timedelta(days=7)).strftime("%Y%m%d")

        time_ajax_url = "https://yeyak.seoul.go.kr/web/reservation/selectAllTimeCheckAjax.do"

        time_form_data = {
            "rsv_svc_id": svc_id,
            "rsv_dt": test_date,
        }

        print(f"   POST data: {time_form_data}")

        async with session.post(time_ajax_url, data=time_form_data, headers=headers) as resp:
            print(f"   Status: {resp.status}")
            text = await resp.text()

            if text:
                try:
                    data = json.loads(text)
                    print(f"   Response: {json.dumps(data, indent=2, ensure_ascii=False)[:1000]}")
                except json.JSONDecodeError:
                    print(f"   Raw response: {text[:500]}")
            else:
                print("   Empty response")


if __name__ == "__main__":
    asyncio.run(test_ajax_with_session())
