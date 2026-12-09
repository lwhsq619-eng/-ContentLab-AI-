import argparse
import json
import os
from getpass import getpass
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select

from app.core.database import SessionLocal, engine
from app.core.security import hash_password
from app.models import ProductPage
from app.models.base import Base
from app.repositories.user_repository import UserRepository
from app.services.billing_service import BillingService
from app.workflows.product_page.workflow import ProductPageWorkflow


SEED_DIR = Path(__file__).resolve().parents[1] / "seed" / "showcase"


def create_admin(email: str) -> None:
    password = getpass("Admin password (minimum 12 characters): ")
    if len(password) < 12:
        raise SystemExit("Admin password must contain at least 12 characters.")
    db = SessionLocal()
    try:
        normalized_email = email.strip().lower()
        user = UserRepository(db).get_by_email(normalized_email)
        if user is None:
            user = UserRepository(db).create(normalized_email, hash_password(password))
        else:
            user.password_hash = hash_password(password)
        user.role = "admin"
        db.commit()
        print(f"Administrator account configured: {normalized_email}")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    print("Database tables are ready.")


def seed_showcase(email: str, password: str) -> None:
    """Import the bundled product photos and generate demo product pages."""
    Base.metadata.create_all(bind=engine)
    manifest = json.loads((SEED_DIR / "manifest.json").read_text(encoding="utf-8"))
    upload_dir = Path(os.getenv("UPLOAD_DIR", "uploads")).resolve()
    db = SessionLocal()
    try:
        normalized_email = email.strip().lower()
        user = UserRepository(db).get_by_email(normalized_email)
        if user is None:
            user = UserRepository(db).create(normalized_email, hash_password(password))
            db.commit()
        account = BillingService(db).account(user.id)
        if account.balance < 100:
            BillingService(db).refund(
                user.id, 1000, "seed_showcase_credit", f"seed:credit:{user.id}:{uuid4().hex}"
            )
            db.commit()
        user_dir = upload_dir / str(user.id)
        user_dir.mkdir(parents=True, exist_ok=True)
        results: list[tuple[str, str]] = []
        for item in manifest["products"]:
            request_key = f"seed:{item['sku']}"
            existing = db.scalar(
                select(ProductPage).where(
                    ProductPage.user_id == user.id, ProductPage.request_key == request_key
                )
            )
            if existing is not None:
                results.append((item["name"], f"已存在 /product-pages/{existing.id}"))
                continue
            image_uris: list[str] = []
            for image_name in item["images"]:
                source = SEED_DIR / image_name
                if not source.is_file():
                    raise SystemExit(f"Missing seed image: {source}")
                stored = f"{uuid4().hex}{source.suffix.lower()}"
                (user_dir / stored).write_bytes(source.read_bytes())
                image_uris.append(f"/uploads/{user.id}/{stored}")
            payload = {
                "name": item["name"],
                "price": item["price"],
                "selling_points": item["selling_points"],
                "specifications": item.get("specifications", ""),
                "theme": item.get("theme", "sage"),
                "image_path": image_uris[0] if image_uris else None,
                "image_paths": image_uris,
                "source_paths": [],
                "source_text": "",
            }
            try:
                page = ProductPageWorkflow().execute(db, user.id, payload, request_key)
            except Exception as exc:  # keep seeding when one product fails
                results.append((item["name"], f"失败：{exc}"))
                continue
            results.append((item["name"], f"已生成 /product-pages/{page.id}"))
        print(f"Demo account: {normalized_email}")
        print(f"Demo password: {password}")
        for name, status in results:
            print(f"- {name}: {status}")
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="图语管理工具")
    commands = parser.add_subparsers(dest="command", required=True)
    admin = commands.add_parser("create-admin", help="Create or promote an administrator account")
    admin.add_argument("email")
    init = commands.add_parser("init-db", help="Create database tables for local development")
    seed = commands.add_parser("seed-showcase", help="Import bundled product photos and generate demo pages")
    seed.add_argument("--email", default="demo@aistudio.com")
    seed.add_argument("--password", default="Demo123456")
    args = parser.parse_args()
    if args.command == "create-admin":
        create_admin(args.email)
    elif args.command == "init-db":
        init_db()
    elif args.command == "seed-showcase":
        seed_showcase(args.email, args.password)


if __name__ == "__main__":
    main()
