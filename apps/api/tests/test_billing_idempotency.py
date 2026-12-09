from collections.abc import Generator
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.models.base import Base
from app.models.billing import CreditAccount, CreditLedger
from app.services.billing_service import BillingService


@pytest.fixture()
def session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    db = factory()
    db.add(CreditAccount(user_id=1, balance=100))
    db.commit()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


def balance(db: Session) -> int:
    account = db.scalar(select(CreditAccount).where(CreditAccount.user_id == 1))
    assert account is not None
    return account.balance


def ledger_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(CreditLedger)) or 0


def test_spend_is_idempotent_for_the_same_key(session: Session) -> None:
    billing = BillingService(session)

    billing.spend(1, 10, "product_page_generation", "job:13:product:abcdef:spend")
    session.commit()
    billing.spend(1, 10, "product_page_generation", "job:13:product:abcdef:spend")
    session.commit()

    assert balance(session) == 90
    assert ledger_count(session) == 1


def test_refund_is_idempotent_for_the_same_key(session: Session) -> None:
    billing = BillingService(session)

    billing.refund(1, 10, "product_page_failure_refund", "job:13:product:abcdef:refund")
    session.commit()
    billing.refund(1, 10, "product_page_failure_refund", "job:13:product:abcdef:refund")
    session.commit()

    assert balance(session) == 110
    assert ledger_count(session) == 1


def test_recycled_job_id_does_not_collide_with_historical_ledger(session: Session) -> None:
    """自增 id 被回收复用时，旧流水不应再阻塞新的扣点。"""

    session.add(
        CreditLedger(
            user_id=1,
            delta=-20,
            reason="avatar_generation",
            idempotency_key="job:13:spend",
            created_at=datetime.now(timezone.utc),
        )
    )
    session.commit()

    BillingService(session).spend(
        1, 10, "product_page_generation", "job:13:product:abcdef:spend"
    )
    session.commit()

    assert balance(session) == 90
    assert ledger_count(session) == 2
