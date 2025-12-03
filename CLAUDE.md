# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

AI-Watchdog is an AI-powered monitoring and automation platform for Seoul Public Reservation System (yeyak.seoul.go.kr). The primary use case is monitoring tennis court availability and auto-booking.

**Core Features**:
1. **Facility Database Sync** - Mirror Seoul Open API facility data (337 tennis courts)
2. **Day-level Availability Scraping** - Check which days have open slots (no login required)
3. **User Preference Matching** - Match user preferences (district, days) to available slots
4. **Notification System** - Alert users when preferred slots become available
5. **Auto-booking** - Automatic reservation (future feature, requires login)

## Current Implementation Status

### Completed
- FastAPI server with SQLite database (aiosqlite)
- Database models: `SeoulFacility`, `SeoulTimeSlot`, `UserPreference`
- Seoul Open API sync service (`seoul_sync.py`) - Successfully syncs 337 tennis courts
- **Bot detection bypass using DrissionPage** - Works on Windows with GUI
- **Calendar availability scraping** - Can detect which days have open slots (e.g., "0/1" = available)
- **Kakao OAuth Login** - JavaScript SDK with 간편로그인 (auto Kakao Talk app on mobile)
- **User Preference UI** - Select districts, hours, days for notification preferences
- **Preference API** - GET/POST/DELETE endpoints for user preferences

### Important Discovery: Two-Level Availability

**Without Login (Current Capability):**
- View facility page: `selectReservView.do?rsv_svc_id={SVC_ID}`
- See calendar with day-level availability:
  - `0/1` = slot available
  - `1/1` = fully booked
- Close popup notices with `button.pop_x`
- Parse calendar using JavaScript (DrissionPage element selection unreliable after popup close)

**With Login (Future):**
- Click "예약하기" button → goes to `insertFormReserve.do`
- Click available (white) day in calendar
- See actual time slots on the right side of calendar
- Book specific time slots

### Pending
- User preference matching system
- Notification when preferences match availability
- Login integration for time slot details

## Implementation Roadmap: Notification & Auto-booking System

### System Architecture
```
┌─────────────────────────────────────────────────────────────────┐
│                        FULL SYSTEM                               │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  SERVER SIDE                                                    │
│  ┌────────────────────────────────────────────────────────┐     │
│  │  1. BACKGROUND SCHEDULER                                │     │
│  │     └─ Check slots every 5 min                         │     │
│  │     └─ Match against user preferences                  │     │
│  │                                                         │     │
│  │  2. PUSH NOTIFICATION SERVICE (FCM)                    │     │
│  │     └─ Send to iOS (APNs) / Android                    │     │
│  └────────────────────────────────────────────────────────┘     │
│                                                                  │
│  CLIENT SIDE (User's Phone)                                     │
│  ┌────────────────────────────────────────────────────────┐     │
│  │  3. MOBILE APP (PWA or Native)                          │     │
│  │     └─ Receive push notification                        │     │
│  │     └─ Show alarm details                               │     │
│  │     └─ Store credentials LOCALLY (encrypted)           │     │
│  │                                                         │     │
│  │  4. AUTO-BOOKING (WebView + JS Injection)              │     │
│  │     └─ Open yeyak.seoul.go.kr                          │     │
│  │     └─ Auto-fill login & reservation forms             │     │
│  │     └─ User handles CAPTCHA/SMS                        │     │
│  │     └─ User confirms final submission                  │     │
│  └────────────────────────────────────────────────────────┘     │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### Phase 1: Background Scheduler + Preference Matching
- APScheduler job runs every 5 minutes
- Query available slots from database
- Match against each user's preferences (districts, hours, days)
- Create notification records for matches

### Phase 2: Firebase Push Notifications
- Setup Firebase project with FCM
- Store user FCM tokens in database
- Send push notifications when matches found
- Support both iOS (APNs) and Android

### Phase 3: PWA with Notification Handling
- Service Worker for background notifications
- Deep linking to show alarm details
- "예약하기" confirmation button
- Store notification history

### Phase 4: Client-side Auto-booking (WebView)
- **Credentials stored locally on user's device** (not on server)
- App stores encrypted: ID/Password, Name, Phone number
- On user confirmation, trigger booking flow in WebView:
  1. Open yeyak.seoul.go.kr in WebView
  2. JavaScript injection auto-fills login form
  3. Navigate to specific facility/slot
  4. Auto-fill reservation form
  5. **User handles CAPTCHA/SMS verification** (interactive)
  6. User confirms final submission
- Benefits: Secure (no server credentials), handles interactive challenges

### User Flow
1. User sets preferences (districts, hours, days) in app
2. User saves booking credentials locally (encrypted on device)
3. Background job on server finds matching available slot
4. Push notification sent to user's phone
5. User taps notification → app opens with slot details
6. User confirms "예약하기"
7. **WebView opens with auto-fill** (credentials from local storage)
8. User solves CAPTCHA/SMS if needed
9. Booking completes

## Architecture

```
app/
├── main.py              # FastAPI app entry point
├── config.py            # Settings (Seoul API key, etc.)
├── database.py          # SQLite async database setup
├── models/
│   ├── seoul_facility.py  # SeoulFacility, SeoulTimeSlot, UserPreference models
│   ├── user.py            # User model with Naver OAuth
│   └── ...
├── services/
│   ├── seoul_sync.py      # Seoul Open API sync (facility-level data)
│   ├── seoul_scraper.py   # DrissionPage scraper for calendar availability
│   └── ...
└── api/
    └── ...
```

## Seoul Reservation System

### URLs
- Main site: `https://yeyak.seoul.go.kr/`
- Tennis court list: `https://yeyak.seoul.go.kr/web/search/selectPageListDetailSearchImg.do?code=T100&dCode=T108`
- Individual facility (no login): `https://yeyak.seoul.go.kr/web/reservation/selectReservView.do?rsv_svc_id={SVC_ID}`
- Reservation form (login required): `https://yeyak.seoul.go.kr/web/reservation/insertFormReserve.do`

### Page Structure
- **Popup notices**: Close with `button.pop_x` (may appear multiple times)
- **Calendar**: `#calendar` div with `table.tbl_cal`
- **Date cells**: `td#calendar_YYYYMMDD` with class `able` for available days
- **Availability text**: `span.num` inside cell shows "0/1" or "1/1"

### Bot Detection
- Site uses aggressive bot detection (DNP_D threat code)
- Blocks: Playwright, Selenium, undetected-chromedriver
- **Works**: DrissionPage (uses CDP protocol differently)
- Also detects DevTools (F12) and blocks

### Seoul Open API
- Endpoint: `http://openAPI.seoul.go.kr:8088/{API_KEY}/json/ListPublicReservationSport/{start}/{end}/`
- API Key: `5055477955706a65383548537a774f`
- Provides: Facility info, status (접수중/예약마감), location, hours
- Does NOT provide: Individual time slot availability

## Scraper Implementation Notes

### DrissionPage Quirks
- Element selection (`page.eles()`) unreliable after popup closes
- **Solution**: Use JavaScript for DOM queries via `page.run_js()`
- Calendar parsing: Use JS `document.querySelectorAll('td[id^="calendar_"]')`
- Popup closing: Use JS `document.querySelector('button.pop_x').click()`

### Test Scripts
- `tests/test_drission.py` - Basic DrissionPage access test
- `tests/test_scraper_drission.py` - Full scraper test
- `tests/test_timeslots.py` - Time slot detection (requires login)
- `tests/test_click_popup.py` - Popup handling test

## Dependencies

```
fastapi
uvicorn
sqlalchemy
aiosqlite
aiohttp
DrissionPage        # Main browser automation (bypasses bot detection)
apscheduler
python-dotenv
```

## Kakao OAuth Configuration

Required settings in Kakao Developer Console (https://developers.kakao.com/console/app):

| Setting | Location | Value |
|---------|----------|-------|
| 카카오 로그인 활성화 | 카카오 로그인 | ON |
| Redirect URI | 카카오 로그인 > Redirect URI | `http://localhost:8000/api/auth/kakao/callback` |
| Web 플랫폼 | 플랫폼 > Web | `http://localhost:8000` |
| JavaScript SDK 도메인 | 앱 키 설정 | `http://localhost:8000` |

Keys used:
- **JavaScript Key**: For frontend `Kakao.Auth.authorize()` (간편로그인)
- **REST API Key**: For backend token exchange
- **Client Secret**: Optional but enabled for added security

## Legal Considerations

- Notification-only features are generally safe
- Auto-booking requires user to accept responsibility
- Must comply with Seoul reservation system ToS
