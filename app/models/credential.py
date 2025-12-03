"""Encrypted credential storage."""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, LargeBinary
from sqlalchemy.orm import relationship
from cryptography.fernet import Fernet

from app.database import Base
from app.config import get_settings


class NaverCredential(Base):
    """Encrypted Naver login credentials."""

    __tablename__ = "naver_credentials"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)

    # Encrypted fields (stored as bytes)
    encrypted_username = Column(LargeBinary, nullable=False)
    encrypted_password = Column(LargeBinary, nullable=False)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="naver_credential")

    @staticmethod
    def _get_cipher() -> Fernet:
        """Get Fernet cipher for encryption/decryption."""
        settings = get_settings()
        # Ensure key is 32 url-safe base64-encoded bytes
        key = settings.encryption_key.encode()
        # Pad or hash to get valid Fernet key
        import base64
        import hashlib
        key_hash = hashlib.sha256(key).digest()
        fernet_key = base64.urlsafe_b64encode(key_hash)
        return Fernet(fernet_key)

    @classmethod
    def encrypt(cls, plaintext: str) -> bytes:
        """Encrypt a string."""
        cipher = cls._get_cipher()
        return cipher.encrypt(plaintext.encode())

    @classmethod
    def decrypt(cls, ciphertext: bytes) -> str:
        """Decrypt to string."""
        cipher = cls._get_cipher()
        return cipher.decrypt(ciphertext).decode()

    def set_credentials(self, username: str, password: str):
        """Set encrypted credentials."""
        self.encrypted_username = self.encrypt(username)
        self.encrypted_password = self.encrypt(password)

    def get_username(self) -> str:
        """Get decrypted username."""
        return self.decrypt(self.encrypted_username)

    def get_password(self) -> str:
        """Get decrypted password."""
        return self.decrypt(self.encrypted_password)
