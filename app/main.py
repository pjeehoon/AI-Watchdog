"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import get_settings, TEMPLATES_DIR, STATIC_DIR
from app.database import init_db
from app.services.scheduler import start_scheduler, stop_scheduler
from app.api import auth, watches, tennis

settings = get_settings()

# Jinja2 templates
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    await init_db()
    await start_scheduler()
    yield
    # Shutdown
    await stop_scheduler()


app = FastAPI(
    title=settings.app_name,
    description="AI-powered Naver Booking monitor",
    version="0.1.0",
    lifespan=lifespan,
)

# Mount static files
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Include API routers
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(watches.router, prefix="/api/watches", tags=["watches"])
app.include_router(tennis.router)  # Tennis API at /api/tennis


# Web UI routes
@app.get("/")
async def home(request: Request):
    """Home page."""
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/login")
async def login_page(request: Request):
    """Login page."""
    return templates.TemplateResponse("login.html", {"request": request})


@app.get("/register")
async def register_page(request: Request):
    """Registration page."""
    return templates.TemplateResponse("register.html", {"request": request})


@app.get("/dashboard")
async def dashboard(request: Request):
    """User dashboard."""
    return templates.TemplateResponse("dashboard.html", {"request": request})


@app.get("/watches/new")
async def new_watch_page(request: Request):
    """Create new watch page."""
    return templates.TemplateResponse("watch_form.html", {"request": request})


@app.get("/tennis")
async def tennis_page(request: Request):
    """Tennis court availability page."""
    return templates.TemplateResponse("tennis.html", {"request": request})


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "app": settings.app_name}
