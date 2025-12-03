"""Simple server for tennis court availability."""

import uvicorn
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path

import sys
sys.path.insert(0, 'D:\\Git\\Personal\\AI-Watchdog')

from app.database import init_db

# Import tennis module directly (bypass __init__.py which has other deps)
import importlib.util
spec = importlib.util.spec_from_file_location("tennis", "D:/Git/Personal/AI-Watchdog/app/api/tennis.py")
tennis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tennis)
tennis_router = tennis.router

# Import auth module
spec = importlib.util.spec_from_file_location("auth", "D:/Git/Personal/AI-Watchdog/app/api/auth.py")
auth = importlib.util.module_from_spec(spec)
spec.loader.exec_module(auth)
auth_router = auth.router

# Paths
BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "app" / "templates"
STATIC_DIR = BASE_DIR / "app" / "static"

# Create static dir if not exists
STATIC_DIR.mkdir(parents=True, exist_ok=True)

# Templates
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database on startup."""
    await init_db()
    yield


app = FastAPI(
    title="서울 테니스장 예약",
    description="Seoul Tennis Court Availability",
    lifespan=lifespan,
)

# Mount static files
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Include API routers
app.include_router(tennis_router)
app.include_router(auth_router, prefix="/api/auth", tags=["auth"])


@app.get("/")
async def home(request: Request):
    """Redirect to tennis page."""
    return templates.TemplateResponse("tennis.html", {"request": request})


@app.get("/tennis")
async def tennis_page(request: Request):
    """Tennis court availability page."""
    return templates.TemplateResponse("tennis.html", {"request": request})


@app.get("/preferences")
async def preferences_page(request: Request):
    """Notification preferences page."""
    return templates.TemplateResponse("preferences.html", {"request": request})


@app.get("/health")
async def health_check():
    """Health check."""
    return {"status": "healthy"}


if __name__ == "__main__":
    print("="*50)
    print("Starting Tennis Court Availability Server")
    print("Open http://localhost:8000 in your browser")
    print("="*50)
    uvicorn.run(app, host="0.0.0.0", port=8000)
