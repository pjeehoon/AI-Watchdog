"""Test Firebase initialization and push notification."""

import sys
sys.path.insert(0, ".")

from app.config import get_settings


def test_firebase_init():
    """Test that Firebase Admin SDK initializes correctly."""
    settings = get_settings()

    print(f"Firebase credentials path: {settings.firebase_credentials_path}")

    # Check if file exists
    from pathlib import Path
    cred_path = Path(settings.firebase_credentials_path)
    if not cred_path.exists():
        print(f"ERROR: Credentials file not found at {cred_path.absolute()}")
        return False

    print(f"Credentials file found: {cred_path.absolute()}")

    # Try to initialize Firebase
    try:
        import firebase_admin
        from firebase_admin import credentials

        # Clean up any existing app
        if firebase_admin._apps:
            firebase_admin.delete_app(firebase_admin.get_app())

        cred = credentials.Certificate(str(cred_path))
        app = firebase_admin.initialize_app(cred)

        print(f"Firebase initialized successfully!")
        print(f"Project ID: {app.project_id}")

        # Clean up
        firebase_admin.delete_app(app)
        return True

    except Exception as e:
        print(f"ERROR: Failed to initialize Firebase: {e}")
        return False


def test_send_dummy_notification():
    """Test sending a notification (will fail without valid token, but tests the flow)."""
    from app.services.notifier import NotificationService
    import asyncio

    async def send_test():
        notifier = NotificationService()

        # This will use console_notify since we don't have a real token
        result = await notifier._send_push(
            token="fake-token-for-testing",
            title="Test Notification",
            body="Firebase is configured correctly!"
        )
        return result

    result = asyncio.run(send_test())
    print(f"Notification test completed (expected to fail with fake token)")


if __name__ == "__main__":
    print("=" * 50)
    print("Firebase Configuration Test")
    print("=" * 50)

    if test_firebase_init():
        print("\n" + "=" * 50)
        print("Testing notification service...")
        print("=" * 50)
        test_send_dummy_notification()
    else:
        print("\nFix the configuration issues above before testing notifications.")
