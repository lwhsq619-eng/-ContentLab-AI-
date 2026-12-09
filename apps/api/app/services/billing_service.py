from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.billing import CreditAccount, CreditLedger, Order

PACKAGES = {
    "starter": {"amount_cents": 499, "credits": 100},
    "creator": {"amount_cents": 1999, "credits": 500},
    "studio": {"amount_cents": 4999, "credits": 1500},
}


class BillingService:
    def __init__(self, db: Session):
        self.db = db

    def account(self, user_id: int) -> CreditAccount:
        account = self.db.scalar(
            select(CreditAccount).where(CreditAccount.user_id == user_id).with_for_update()
        )
        if account is None:
            account = CreditAccount(user_id=user_id, balance=0)
            self.db.add(account)
            self.db.flush()
        return account

    def create_order(self, user_id: int, package_id: str) -> Order:
        package = PACKAGES.get(package_id)
        if not package:
            raise AppError(422, "invalid_package", "Choose a valid credit package.")
        order = Order(
            user_id=user_id,
            package_id=package_id,
            amount_cents=package["amount_cents"],
            credits=package["credits"],
            status="pending",
            created_at=datetime.now(timezone.utc),
        )
        self.db.add(order)
        self.db.commit()
        self.db.refresh(order)
        return order

    def settle_mock_payment(self, user_id: int, order_id: int, outcome: str) -> Order:
        order = self.db.scalar(
            select(Order).where(Order.id == order_id, Order.user_id == user_id).with_for_update()
        )
        if order is None:
            raise AppError(404, "order_not_found", "Order not found.")
        if order.status != "pending":
            raise AppError(409, "order_already_processed", "This order has already been processed.")
        if outcome not in {"success", "failure"}:
            raise AppError(422, "invalid_payment_outcome", "Outcome must be success or failure.")
        if outcome == "failure":
            order.status = "failed"
            self.db.commit()
            return order

        order.status = "paid"
        order.paid_at = datetime.now(timezone.utc)
        account = self.account(user_id)
        account.balance += order.credits
        self.db.add(
            CreditLedger(
                user_id=user_id,
                delta=order.credits,
                reason="purchase",
                idempotency_key=f"order:{order.id}:purchase",
                order_id=order.id,
                created_at=datetime.now(timezone.utc),
            )
        )
        self.db.commit()
        return order

    def _already_recorded(self, key: str) -> bool:
        return (
            self.db.scalar(select(CreditLedger.id).where(CreditLedger.idempotency_key == key))
            is not None
        )

    def spend(self, user_id: int, amount: int, reason: str, key: str) -> None:
        if self._already_recorded(key):
            return
        account = self.account(user_id)
        if account.balance < amount:
            raise AppError(402, "insufficient_credits", "Not enough credits. Please choose a package.")
        account.balance -= amount
        self.db.add(
            CreditLedger(
                user_id=user_id, delta=-amount, reason=reason,
                idempotency_key=key, created_at=datetime.now(timezone.utc),
            )
        )

    def refund(self, user_id: int, amount: int, reason: str, key: str) -> None:
        if self._already_recorded(key):
            return
        account = self.account(user_id)
        account.balance += amount
        self.db.add(
            CreditLedger(
                user_id=user_id, delta=amount, reason=reason,
                idempotency_key=key, created_at=datetime.now(timezone.utc),
            )
        )
