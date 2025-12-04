# AI-Watchdog

Seoul Public Reservation System (yeyak.seoul.go.kr) monitoring and notification platform for tennis court availability.

## Features

- **Facility Database Sync** - Mirrors 337 tennis courts from Seoul Open API
- **Availability Scraping** - Checks which days have open slots (bypasses bot detection)
- **User Preferences** - Set preferred districts, hours, and days
- **Push Notifications** - Firebase Cloud Messaging alerts when slots match preferences
- **OAuth Login** - Kakao login with 간편로그인 support

## Tech Stack

- **Backend**: FastAPI + SQLAlchemy + aiosqlite
- **Scraping**: DrissionPage (bypasses bot detection)
- **Push**: Firebase Cloud Messaging (iOS/Android)
- **Auth**: JWT + Kakao OAuth
- **Scheduler**: APScheduler

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Environment

Copy `.env.example` to `.env` and fill in:

```env
# Required
SECRET_KEY=your-secret-key
ENCRYPTION_KEY=your-encryption-key

# Kakao OAuth (https://developers.kakao.com/console/app)
KAKAO_CLIENT_ID=your-kakao-client-id
KAKAO_CLIENT_SECRET=your-kakao-client-secret
KAKAO_REDIRECT_URI=http://localhost:8000/api/auth/kakao/callback

# Firebase (download from Firebase Console)
FIREBASE_CREDENTIALS_PATH=./your-firebase-service-account.json
```

### 3. Run Server

```bash
python run.py
```

Visit http://localhost:8000

## Project Structure

```
app/
├── main.py              # FastAPI entry point
├── config.py            # Settings
├── database.py          # SQLite async setup
├── models/
│   ├── user.py          # User + OAuth
│   ├── seoul_facility.py # Facilities, TimeSlots, Preferences
│   └── credential.py    # Encrypted credential storage
├── services/
│   ├── seoul_sync.py    # Seoul Open API sync
│   ├── seoul_scraper.py # DrissionPage scraper
│   ├── scheduler.py     # Background job scheduler
│   └── notifier.py      # Firebase push notifications
├── api/
│   ├── auth.py          # Auth + preferences endpoints
│   ├── tennis.py        # Tennis court API
│   └── watches.py       # Watch management
└── templates/           # Jinja2 HTML templates
```

## API Endpoints

### Authentication
- `POST /api/auth/register` - Register
- `POST /api/auth/login` - Login
- `GET /api/auth/kakao/login` - Kakao OAuth
- `GET /api/auth/preferences` - Get user preferences
- `POST /api/auth/preferences` - Set preferences

### Tennis Courts
- `GET /api/tennis/districts` - List districts
- `GET /api/tennis/facilities` - List facilities
- `GET /api/tennis/slots` - Available slots

## How It Works

### Seoul Reservation System

The site (yeyak.seoul.go.kr) has two levels of availability:

**Without Login** (current capability):
- View calendar showing day-level availability
- `0/1` = slot available, `1/1` = fully booked

**With Login** (future):
- See actual time slots
- Make reservations

### Bot Detection Bypass

The site uses aggressive bot detection that blocks Playwright/Selenium. We use **DrissionPage** which connects via CDP differently and bypasses detection.

## Roadmap

- [x] Seoul Open API facility sync
- [x] Calendar availability scraping
- [x] Kakao OAuth login
- [x] User preference management
- [x] Firebase push notification setup
- [ ] Background scheduler with preference matching
- [ ] Time-slot level scraping (requires login)
- [ ] PWA with notification handling
- [ ] Auto-booking with WebView

## Development

### Run Tests

```bash
pytest tests/
```

### Key Test Files

- `tests/test_seoul_sync.py` - API sync
- `tests/test_scraper_drission.py` - Scraper
- `tests/test_firebase.py` - Push notifications

## License

MIT
