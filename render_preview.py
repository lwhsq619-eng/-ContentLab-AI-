"""把数据库里已有的详情页分别用三套版式重新渲染，输出到 workspace\\preview 供目视检查。"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "apps" / "api"))
os.environ["DATABASE_URL"] = f"sqlite:///{(ROOT / 'apps' / 'api' / 'ai_studio.db').as_posix()}"
os.chdir(ROOT / "apps" / "api")

from sqlalchemy import select  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.models import ProductPage  # noqa: E402
from app.schemas.business import ProductPageOutput  # noqa: E402
from app.services.product_page_renderer import ProductPageRenderer  # noqa: E402
from app.services.storage.source import LocalSourceStorageService  # noqa: E402

OUT = Path(__file__).resolve().parent / "preview"
OUT.mkdir(exist_ok=True)
storage = LocalSourceStorageService()
db = SessionLocal()
pages = db.scalars(select(ProductPage).order_by(ProductPage.id.desc())).all()
print("pages:", [(p.id, p.title, p.theme, len(p.image_paths or [])) for p in pages])
if not pages:
    raise SystemExit("no product page in db")

page = next((p for p in pages if p.image_paths), pages[0])
data = ProductPageOutput.model_validate(page.data)
images = [str(p) for uri in (page.image_paths or []) if (p := storage.resolve(page.user_id, uri))]
print("using page", page.id, "images", len(images))
for theme in ("linen", "aplus", "journal", "sage"):
    html = ProductPageRenderer().render_html(data, theme, images=images, embed_images=True)
    (OUT / f"{theme}.html").write_text(html, encoding="utf-8")
    print(theme, len(html))
db.close()
