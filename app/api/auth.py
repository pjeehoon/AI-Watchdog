"""Authentication API endpoints."""

import secrets
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from jose import JWTError, jwt
from passlib.context import CryptContext
import httpx

from app.database import get_db
from app.models import User, NaverCredential, UserPreference
from app.config import get_settings

router = APIRouter()
settings = get_settings()
security = HTTPBearer(auto_error=False)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# JWT settings
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_DAYS = 30


# Pydantic models
class UserRegister(BaseModel):
    email: EmailStr
    password: str
    name: str | None = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class NaverCredentialInput(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: int
    email: str
    name: str | None
    has_naver_credential: bool

    class Config:
        from_attributes = True


# Helper functions
def create_access_token(user_id: int) -> str:
    """Create JWT access token."""
    expire = datetime.utcnow() + timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS)
    payload = {"sub": str(user_id), "exp": expire}
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


def hash_password(password: str) -> str:
    """Hash a password."""
    return pwd_context.hash(password)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Get current authenticated user from JWT token."""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )

    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.secret_key,
            algorithms=[ALGORITHM],
        )
        user_id = int(payload.get("sub"))
    except (JWTError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    return user


# Endpoints
@router.post("/register", response_model=Token)
async def register(data: UserRegister, db: AsyncSession = Depends(get_db)):
    """Register a new user."""
    # Check if email already exists
    result = await db.execute(select(User).where(User.email == data.email))
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    # Create user
    user = User(
        email=data.email,
        hashed_password=hash_password(data.password),
        name=data.name,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    # Generate token
    token = create_access_token(user.id)
    return Token(access_token=token)


@router.post("/login", response_model=Token)
async def login(data: UserLogin, db: AsyncSession = Depends(get_db)):
    """Login and get access token."""
    result = await db.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token = create_access_token(user.id)
    return Token(access_token=token)


@router.get("/me", response_model=UserResponse)
async def get_me(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Get current user info."""
    # Check if user has Naver credentials
    result = await db.execute(
        select(NaverCredential).where(NaverCredential.user_id == user.id)
    )
    has_naver = result.scalar_one_or_none() is not None

    return UserResponse(
        id=user.id,
        email=user.email,
        name=user.name,
        has_naver_credential=has_naver,
    )


@router.post("/naver-credential")
async def set_naver_credential(
    data: NaverCredentialInput,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Set or update Naver login credentials."""
    # Get existing or create new
    result = await db.execute(
        select(NaverCredential).where(NaverCredential.user_id == user.id)
    )
    credential = result.scalar_one_or_none()

    if credential:
        credential.set_credentials(data.username, data.password)
    else:
        credential = NaverCredential(user_id=user.id)
        credential.set_credentials(data.username, data.password)
        db.add(credential)

    await db.commit()
    return {"message": "Naver credentials saved"}


@router.delete("/naver-credential")
async def delete_naver_credential(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete Naver login credentials."""
    result = await db.execute(
        select(NaverCredential).where(NaverCredential.user_id == user.id)
    )
    credential = result.scalar_one_or_none()

    if credential:
        await db.delete(credential)
        await db.commit()

    return {"message": "Naver credentials deleted"}


# ============ Naver OAuth ============

# Store state tokens temporarily (in production, use Redis)
_oauth_states: dict[str, datetime] = {}


@router.get("/naver/login")
async def naver_login():
    """Redirect to Naver OAuth login page."""
    if not settings.naver_client_id:
        raise HTTPException(status_code=500, detail="Naver OAuth not configured")

    # Generate state for CSRF protection
    state = secrets.token_urlsafe(32)
    _oauth_states[state] = datetime.utcnow()

    # Clean old states (older than 10 minutes)
    cutoff = datetime.utcnow() - timedelta(minutes=10)
    for s, t in list(_oauth_states.items()):
        if t < cutoff:
            del _oauth_states[s]

    # Naver OAuth authorize URL
    auth_url = (
        "https://nid.naver.com/oauth2.0/authorize"
        f"?response_type=code"
        f"&client_id={settings.naver_client_id}"
        f"&redirect_uri={settings.naver_redirect_uri}"
        f"&state={state}"
    )

    return RedirectResponse(url=auth_url)


@router.get("/naver/callback")
async def naver_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    error_description: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Handle Naver OAuth callback."""
    if error:
        raise HTTPException(status_code=400, detail=f"OAuth error: {error_description}")

    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing code or state")

    # Verify state
    if state not in _oauth_states:
        raise HTTPException(status_code=400, detail="Invalid state")
    del _oauth_states[state]

    # Exchange code for access token
    async with httpx.AsyncClient() as client:
        token_response = await client.post(
            "https://nid.naver.com/oauth2.0/token",
            data={
                "grant_type": "authorization_code",
                "client_id": settings.naver_client_id,
                "client_secret": settings.naver_client_secret,
                "code": code,
                "state": state,
            },
        )

        if token_response.status_code != 200:
            raise HTTPException(status_code=400, detail="Failed to get access token")

        token_data = token_response.json()
        access_token = token_data.get("access_token")

        if not access_token:
            raise HTTPException(status_code=400, detail="No access token received")

        # Get user profile from Naver
        profile_response = await client.get(
            "https://openapi.naver.com/v1/nid/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )

        if profile_response.status_code != 200:
            raise HTTPException(status_code=400, detail="Failed to get user profile")

        profile_data = profile_response.json()
        naver_user = profile_data.get("response", {})

        naver_id = naver_user.get("id")
        email = naver_user.get("email")
        name = naver_user.get("name") or naver_user.get("nickname")

        if not naver_id:
            raise HTTPException(status_code=400, detail="Failed to get Naver user ID")

    # Find or create user
    # Use naver:{naver_id} as email if no email provided
    user_email = email or f"naver:{naver_id}@naver.oauth"

    result = await db.execute(select(User).where(User.email == user_email))
    user = result.scalar_one_or_none()

    if not user:
        # Create new user
        user = User(
            email=user_email,
            hashed_password="",  # No password for OAuth users
            name=name,
            is_verified=True,  # OAuth users are verified
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

    # Generate JWT token
    token = create_access_token(user.id)

    # Redirect to frontend with token
    # Frontend will store this token
    return RedirectResponse(url=f"/login?token={token}")


# ============ Kakao OAuth ============

_kakao_oauth_states: dict[str, datetime] = {}


@router.get("/kakao/login")
async def kakao_login(redirect: str | None = None):
    """Redirect to Kakao OAuth login page."""
    if not settings.kakao_client_id:
        raise HTTPException(status_code=500, detail="Kakao OAuth not configured")

    # Generate state for CSRF protection
    state = secrets.token_urlsafe(32)
    _kakao_oauth_states[state] = datetime.utcnow()

    # Clean old states (older than 10 minutes)
    cutoff = datetime.utcnow() - timedelta(minutes=10)
    for s, t in list(_kakao_oauth_states.items()):
        if t < cutoff:
            del _kakao_oauth_states[s]

    # Kakao OAuth authorize URL
    auth_url = (
        "https://kauth.kakao.com/oauth/authorize"
        f"?response_type=code"
        f"&client_id={settings.kakao_client_id}"
        f"&redirect_uri={settings.kakao_redirect_uri}"
        f"&state={state}"
    )

    return RedirectResponse(url=auth_url)


@router.get("/kakao/callback")
async def kakao_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    error_description: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Handle Kakao OAuth callback."""
    if error:
        raise HTTPException(status_code=400, detail=f"OAuth error: {error_description}")

    if not code:
        raise HTTPException(status_code=400, detail="Missing code")

    # Verify state if provided (JS SDK may not send state)
    if state and state in _kakao_oauth_states:
        del _kakao_oauth_states[state]

    # Exchange code for access token
    async with httpx.AsyncClient() as client:
        token_data = {
            "grant_type": "authorization_code",
            "client_id": settings.kakao_client_id,
            "redirect_uri": settings.kakao_redirect_uri,
            "code": code,
        }
        if settings.kakao_client_secret:
            token_data["client_secret"] = settings.kakao_client_secret

        token_response = await client.post(
            "https://kauth.kakao.com/oauth/token",
            data=token_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )

        if token_response.status_code != 200:
            error_detail = token_response.json() if token_response.text else {}
            print(f"Kakao token error: {token_response.status_code} - {error_detail}")
            raise HTTPException(status_code=400, detail=f"Failed to get access token: {error_detail.get('error_description', error_detail)}")

        token_result = token_response.json()
        access_token = token_result.get("access_token")

        if not access_token:
            raise HTTPException(status_code=400, detail="No access token received")

        # Get user profile from Kakao
        profile_response = await client.get(
            "https://kapi.kakao.com/v2/user/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )

        if profile_response.status_code != 200:
            raise HTTPException(status_code=400, detail="Failed to get user profile")

        profile_data = profile_response.json()
        kakao_id = profile_data.get("id")
        kakao_account = profile_data.get("kakao_account", {})
        profile = kakao_account.get("profile", {})

        email = kakao_account.get("email")
        nickname = profile.get("nickname")

        if not kakao_id:
            raise HTTPException(status_code=400, detail="Failed to get Kakao user ID")

    # Find or create user
    user_email = email or f"kakao:{kakao_id}@kakao.oauth"

    result = await db.execute(select(User).where(User.email == user_email))
    user = result.scalar_one_or_none()

    if not user:
        # Create new user
        user = User(
            email=user_email,
            hashed_password="",  # No password for OAuth users
            name=nickname,
            is_verified=True,  # OAuth users are verified
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

    # Generate JWT token
    token = create_access_token(user.id)

    # Redirect to tennis page with token
    return RedirectResponse(url=f"/tennis?token={token}")


# ============ User Preferences ============

class PreferenceInput(BaseModel):
    districts: list[str] = []
    preferred_hours: list[int] = []
    preferred_days: list[int] = []  # 0=Mon, 6=Sun
    notify_on_available: bool = True


class PreferenceResponse(BaseModel):
    id: int
    districts: list[str]
    preferred_hours: list[int]
    preferred_days: list[int]
    notify_on_available: bool
    is_active: bool

    class Config:
        from_attributes = True


@router.get("/preferences", response_model=PreferenceResponse | None)
async def get_preferences(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get user's notification preferences."""
    result = await db.execute(
        select(UserPreference).where(UserPreference.user_id == user.id)
    )
    pref = result.scalar_one_or_none()

    if not pref:
        return None

    return PreferenceResponse(
        id=pref.id,
        districts=pref.districts.split(",") if pref.districts else [],
        preferred_hours=[int(h) for h in pref.preferred_hours.split(",")] if pref.preferred_hours else [],
        preferred_days=[int(d) for d in pref.preferred_days.split(",")] if pref.preferred_days else [],
        notify_on_available=pref.notify_on_available,
        is_active=pref.is_active,
    )


@router.post("/preferences", response_model=PreferenceResponse)
async def set_preferences(
    data: PreferenceInput,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Set or update user's notification preferences."""
    result = await db.execute(
        select(UserPreference).where(UserPreference.user_id == user.id)
    )
    pref = result.scalar_one_or_none()

    districts_str = ",".join(data.districts) if data.districts else ""
    hours_str = ",".join(str(h) for h in data.preferred_hours) if data.preferred_hours else ""
    days_str = ",".join(str(d) for d in data.preferred_days) if data.preferred_days else ""

    if pref:
        pref.districts = districts_str
        pref.preferred_hours = hours_str
        pref.preferred_days = days_str
        pref.notify_on_available = data.notify_on_available
    else:
        pref = UserPreference(
            user_id=user.id,
            districts=districts_str,
            preferred_hours=hours_str,
            preferred_days=days_str,
            notify_on_available=data.notify_on_available,
        )
        db.add(pref)

    await db.commit()
    await db.refresh(pref)

    return PreferenceResponse(
        id=pref.id,
        districts=data.districts,
        preferred_hours=data.preferred_hours,
        preferred_days=data.preferred_days,
        notify_on_available=pref.notify_on_available,
        is_active=pref.is_active,
    )


@router.delete("/preferences")
async def delete_preferences(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete user's notification preferences."""
    result = await db.execute(
        select(UserPreference).where(UserPreference.user_id == user.id)
    )
    pref = result.scalar_one_or_none()

    if pref:
        await db.delete(pref)
        await db.commit()

    return {"message": "Preferences deleted"}
