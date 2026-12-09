from datetime import datetime, timedelta, timezone
import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import (
    AdminRequired,
    AuthenticationRequired,
    EmailAlreadyRegistered,
    InvalidCredentials,
)
from app.core.security import create_session_token, hash_password, hash_session_token, verify_password
from app.models.user import User
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository

logger = logging.getLogger(__name__)


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.sessions = SessionRepository(db)

    def register(self, email: str, password: str) -> tuple[User, str]:
        return self._create_session_user(email, password, role="user")

    def register_admin(self, email: str, password: str) -> tuple[User, str]:
        return self._create_session_user(email, password, role="admin")

    def _create_session_user(self, email: str, password: str, role: str) -> tuple[User, str]:
        normalized_email = email.strip().lower()
        token = create_session_token()
        try:
            user = self.users.create(normalized_email, hash_password(password), role=role)
            self.sessions.create(
                user.id,
                hash_session_token(token),
                datetime.now(timezone.utc) + timedelta(hours=settings.session_ttl_hours),
            )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise EmailAlreadyRegistered() from exc
        self.db.refresh(user)
        return user, token

    def login(self, email: str, password: str) -> tuple[User, str]:
        user = self._authenticate(email, password)
        return user, self._issue_session(user)

    def login_admin(self, email: str, password: str) -> tuple[User, str]:
        user = self._authenticate(email, password)
        if user.role != "admin":
            raise AdminRequired()
        return user, self._issue_session(user)

    def _authenticate(self, email: str, password: str) -> User:
        user = self.users.get_by_email(email.strip().lower())
        if user is None or not verify_password(password, user.password_hash):
            logger.warning("Authentication event=login result=failure")
            raise InvalidCredentials()
        return user

    def _issue_session(self, user: User) -> str:
        token = create_session_token()
        self.sessions.create(
            user.id,
            hash_session_token(token),
            datetime.now(timezone.utc) + timedelta(hours=settings.session_ttl_hours),
        )
        self.db.commit()
        return token

    def get_current_user(self, token: str | None) -> User:
        if not token:
            raise AuthenticationRequired()
        user = self.sessions.get_active_user(
            hash_session_token(token), datetime.now(timezone.utc)
        )
        if user is None:
            raise AuthenticationRequired()
        return user

    def logout(self, token: str | None) -> None:
        if token:
            self.sessions.delete_by_token_hash(hash_session_token(token))
            self.db.commit()

