from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.billing import CreditAccount


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email))

    def create(self, email: str, password_hash: str, role: str = "user") -> User:
        user = User(email=email, password_hash=password_hash, role=role)
        self.db.add(user)
        self.db.flush()
        self.db.add(CreditAccount(user_id=user.id, balance=0))
        return user

