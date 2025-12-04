# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

AI-Watchdog is a monitoring and notification platform for Seoul Public Reservation System (yeyak.seoul.go.kr). The primary use case is monitoring tennis court availability and sending push notifications.

**Core Features**:
1. **Facility Database Sync** - Mirror Seoul Open API facility data (337 tennis courts)
2. **Continuous Availability Scraping** - Scrape all courts in infinite loop with DrissionPage
3. **User Preference Matching** - Match user preferences (district, hours, days) to available slots
4. **Push Notifications** - Firebase FCM alerts when new slots match preferences
5. **Auto-booking** - Future feature (requires login)

## Current Implementation Status

### Completed
- FastAPI server with SQLite database (aiosqlite)
- Database models: `SeoulFacility`, `SeoulTimeSlot`, `UserPreference`
- Seoul Open API sync service (`seoul_sync.py`) - 337 tennis courts
- **Bot detection bypass using DrissionPage** - Works on Windows with GUI
- **Continuous scraper** (`scripts/scrape_all_tennis.py`) - Runs forever
- **Kakao OAuth Login** - JavaScript SDK with 간편로그인
- **User Preference UI** - Select districts, hours, days
- **Firebase Push Notifications** - FCM configured
- **Async notification matching** - Runs in background without blocking scraper

### Pending
- Time-slot level scraping (requires login)
- PWA with notification handling
- Auto-booking with WebView

## Continuous Scraper Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                 CONTINUOUS SCRAPER                          │
│                 scripts/scrape_all_tennis.py                │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  STARTUP (once)                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  1. Initialize database                              │   │
│  │  2. Sync facilities from Seoul API                   │   │
│  │  3. Start browser (DrissionPage) - NEVER CLOSES     │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  INFINITE LOOP                                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  while True:                                         │   │
│  │    1. Scrape all active courts (upsert to DB)       │   │
│  │    2. asyncio.create_task(match_and_notify())       │   │
│  │       └─ Runs in BACKGROUND (async)                 │   │
│  │    3. Wait 60 seconds                               │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### Key Design Decisions

**Single Browser Instance**
- Browser starts once at startup, never closes
- Reused across all scrape cycles
- Avoids bot detection from repeated browser launches

**Upsert Logic (not delete+insert)**
- Existing slots are updated, new slots are inserted
- Preserves `notified_at` timestamp for existing slots
- When slot becomes available again (was booked), `notified_at` resets to NULL

**Notification Deduplication**
- `SeoulTimeSlot.notified_at` tracks when user was notified
- Only notify for slots where `notified_at IS NULL` and `is_available = True`
- After notifying, set `notified_at = now`
- Prevents spam - same slot won't trigger repeated notifications

**Async Notifications**
- `match_and_notify()` runs via `asyncio.create_task()`
- Scraper continues to next cycle without waiting
- Notifications happen in background

## Architecture

```
app/
├── main.py              # FastAPI app entry point
├── config.py            # Settings (Seoul API key, etc.)
├── database.py          # SQLite async database setup
├── models/
│   ├── seoul_facility.py  # SeoulFacility, SeoulTimeSlot, UserPreference
│   ├── user.py            # User model with OAuth
│   └── ...
├── services/
│   ├── seoul_sync.py      # Seoul Open API sync
│   ├── seoul_scraper.py   # DrissionPage scraper
│   ├── notifier.py        # Firebase push notifications
│   └── ...
└── api/
    └── ...

scripts/
└── scrape_all_tennis.py   # Continuous scraper (run forever)
```

## Running the Scraper

```bash
python scripts/scrape_all_tennis.py
```

- Runs forever in infinite loop
- Requires Windows with GUI (DrissionPage needs display)
- Chrome browser will open and stay open
- Logs to console with timestamps

## Seoul Reservation System

### URLs
- Main site: `https://yeyak.seoul.go.kr/`
- Tennis court list: `https://yeyak.seoul.go.kr/web/search/selectPageListDetailSearchImg.do?code=T100&dCode=T108`
- Individual facility: `https://yeyak.seoul.go.kr/web/reservation/selectReservView.do?rsv_svc_id={SVC_ID}`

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

## Database Schema

### SeoulTimeSlot
```python
id              # Primary key
facility_id     # FK to SeoulFacility
slot_date       # Date of the slot
slot_hour       # Hour (0-23)
slot_minute     # Minute (0, 30)
is_available    # Boolean
total_capacity  # Total slots
remaining_capacity  # Remaining
last_checked    # When scraped
created_at      # First seen
notified_at     # When user was notified (NULL = not notified yet)
```

## Dependencies

```
fastapi
uvicorn
sqlalchemy
aiosqlite
aiohttp
DrissionPage        # Main browser automation (bypasses bot detection)
firebase-admin      # Push notifications
python-dotenv
```

## Kakao OAuth Configuration

Required settings in Kakao Developer Console (https://developers.kakao.com/console/app):

| Setting | Location | Value |
|---------|----------|-------|
| 카카오 로그인 활성화 | 카카오 로그인 | ON |
| Redirect URI | 카카오 로그인 > Redirect URI | `http://localhost:8000/api/auth/kakao/callback` |
| Web 플랫폼 | 플랫폼 > Web | `http://localhost:8000` |

## Legal Considerations

- Notification-only features are generally safe
- Auto-booking requires user to accept responsibility
- Must comply with Seoul reservation system ToS
