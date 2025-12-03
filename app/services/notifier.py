"""Push notification service for alerting users."""

import logging
from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.models import User
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class NotificationService:
    """Service to send push notifications via Firebase."""

    def __init__(self):
        self._firebase_initialized = False

    def _init_firebase(self):
        """Initialize Firebase Admin SDK."""
        if self._firebase_initialized:
            return True

        if not settings.firebase_credentials_path:
            logger.warning("Firebase not configured")
            return False

        try:
            import firebase_admin
            from firebase_admin import credentials

            if not firebase_admin._apps:
                cred = credentials.Certificate(settings.firebase_credentials_path)
                firebase_admin.initialize_app(cred)

            self._firebase_initialized = True
            return True
        except Exception as e:
            logger.error(f"Failed to initialize Firebase: {e}")
            return False

    async def notify_user(self, user_id: int, title: str, message: str):
        """Send push notification to a user."""
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(User).where(User.id == user_id)
            )
            user = result.scalar_one_or_none()

            if not user:
                logger.error(f"User {user_id} not found")
                return False

            if not user.push_token:
                logger.warning(f"User {user_id} has no push token")
                return False

            if not user.notify_push:
                logger.info(f"User {user_id} has push notifications disabled")
                return False

            return await self._send_push(user.push_token, title, message)

    async def _send_push(self, token: str, title: str, body: str) -> bool:
        """Send push notification via Firebase Cloud Messaging."""
        if not self._init_firebase():
            # Fallback: log to console for testing
            await console_notify(title, body)
            return False

        try:
            from firebase_admin import messaging

            message = messaging.Message(
                notification=messaging.Notification(
                    title=title,
                    body=body,
                ),
                token=token,
                # Android specific settings
                android=messaging.AndroidConfig(
                    priority="high",
                    notification=messaging.AndroidNotification(
                        icon="notification_icon",
                        color="#03c75a",  # Naver green
                        sound="default",
                    ),
                ),
                # iOS specific settings
                apns=messaging.APNSConfig(
                    payload=messaging.APNSPayload(
                        aps=messaging.Aps(
                            sound="default",
                            badge=1,
                        ),
                    ),
                ),
            )

            response = messaging.send(message)
            logger.info(f"Push notification sent: {response}")
            return True

        except Exception as e:
            logger.error(f"Failed to send push notification: {e}")
            return False

    async def send_to_multiple(self, tokens: list[str], title: str, body: str) -> dict:
        """Send push notification to multiple devices."""
        if not self._init_firebase():
            await console_notify(title, body)
            return {"success": 0, "failure": len(tokens)}

        try:
            from firebase_admin import messaging

            message = messaging.MulticastMessage(
                notification=messaging.Notification(
                    title=title,
                    body=body,
                ),
                tokens=tokens,
            )

            response = messaging.send_each_for_multicast(message)
            logger.info(f"Multicast sent: {response.success_count} success, {response.failure_count} failure")

            return {
                "success": response.success_count,
                "failure": response.failure_count,
            }

        except Exception as e:
            logger.error(f"Failed to send multicast notification: {e}")
            return {"success": 0, "failure": len(tokens)}


# Console notification for testing (when Firebase not configured)
async def console_notify(title: str, message: str):
    """Print notification to console (for development/testing)."""
    print(f"\n{'='*50}")
    print(f"🔔 PUSH NOTIFICATION")
    print(f"{'='*50}")
    print(f"Title: {title}")
    print(f"Body: {message}")
    print(f"{'='*50}\n")
