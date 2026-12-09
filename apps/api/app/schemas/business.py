from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MAX_PRODUCT_IMAGES = 9
MAX_VIDEO_BYTES = 100 * 1024 * 1024
MIN_VIDEO_MS = 2000
MAX_VIDEO_MS = 60_000

TEMPLATE_PATTERN = r"^(sage|amber|midnight|linen|journal|aplus)$"


class OrderCreate(BaseModel):
    package_id: str = Field(min_length=1, max_length=40)


class MockPaymentInput(BaseModel):
    outcome: str


class AvatarJobInput(BaseModel):
    """真人视频 + 音频/文案 → 口型对齐成片。视频与授权是必填项。"""

    video_path: str = Field(min_length=1, max_length=500)
    mode: Literal["script", "audio"] = "script"
    script: str | None = Field(default=None, max_length=2000)
    audio_path: str | None = Field(default=None, max_length=500)
    audio_name: str | None = Field(default=None, max_length=200)
    aspect_ratio: str = Field(pattern=r"^(16:9|9:16|1:1)$")
    consent: bool = False
    video_duration_ms: int | None = Field(default=None, ge=0, le=10 * 60 * 1000)


class AIAppRunInput(BaseModel):
    """AI App 的输入：values 的 key 必须和目录里声明的字段一致。"""

    values: dict[str, str] = Field(default_factory=dict)
    consent: bool = False


class DetailListingInput(BaseModel):
    """详情页成品上架信息：价格、库存、颜色规格，存在任务里供预览器使用。"""

    title: str = Field(default="", max_length=120)
    brand: str = Field(default="", max_length=60)
    price: float = Field(default=0, ge=0, le=10_000_000)
    original_price: float | None = Field(default=None, ge=0, le=10_000_000)
    stock: int = Field(default=999, ge=0, le=1_000_000)
    sold: int = Field(default=0, ge=0, le=100_000_000)
    colors: list[dict[str, str]] = Field(default_factory=list, max_length=12)
    tags: list[str] = Field(default_factory=list, max_length=8)
    hidden_images: list[str] = Field(default_factory=list, max_length=20)


class ShopOrderItemInput(BaseModel):
    job_id: int = Field(ge=1)
    color: str = Field(default="", max_length=40)
    qty: int = Field(default=1, ge=1, le=99)


class ShopAddressInput(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    phone: str = Field(min_length=5, max_length=30)
    detail: str = Field(min_length=4, max_length=200)


class ShopOrderCreate(BaseModel):
    items: list[ShopOrderItemInput] = Field(min_length=1, max_length=20)
    address: ShopAddressInput
    coupon: str | None = Field(default=None, max_length=40)


class ProductInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    price: str = Field(min_length=1, max_length=50)
    selling_points: list[str] = Field(min_length=1, max_length=10)
    specifications: str = Field(default="", max_length=2000)
    theme: str = Field(default="sage", pattern=TEMPLATE_PATTERN)
    image_path: str | None = None
    image_paths: list[str] = Field(default_factory=list, max_length=MAX_PRODUCT_IMAGES)
    source_paths: list[str] = Field(default_factory=list, max_length=10)
    source_text: str = Field(default="", max_length=10000)

    def all_image_paths(self) -> list[str]:
        paths = [path for path in self.image_paths if path]
        if self.image_path and self.image_path not in paths:
            paths.insert(0, self.image_path)
        return paths[:MAX_PRODUCT_IMAGES]


class ProductImageAnalyzeInput(BaseModel):
    image_paths: list[str] = Field(min_length=1, max_length=MAX_PRODUCT_IMAGES)


class ProductSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: str
    title: str
    body: str


class ProductHighlight(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    body: str


class ProductSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str
    value: str


class ProductFaq(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str
    answer: str


class ProductPageOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: str
    provider: str
    title: str
    subtitle: str = ""
    badge: str = ""
    description: str
    price: str
    product_facts: dict[str, str]
    positioning: str
    target_audience: str
    selling_points: list[str]
    highlights: list[ProductHighlight] = Field(default_factory=list)
    specs: list[ProductSpec] = Field(default_factory=list)
    faq: list[ProductFaq] = Field(default_factory=list)
    inferences: list[str]
    source_notes: list[str]
    sections: list[ProductSection]
    notice: str


class ProductPageSchema(ProductPageOutput):
    """Validated machine output; unverified positioning remains explicitly labeled."""


class ProductPageUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    data: ProductPageSchema
    theme: str = Field(pattern=TEMPLATE_PATTERN)


class ProductLibraryInput(BaseModel):
    """商品库：把一次性的商品资料存下来，下次直接复用生成详情页。"""

    name: str = Field(min_length=1, max_length=200)
    price: str = Field(default="", max_length=50)
    brand: str = Field(default="", max_length=100)
    category: str = Field(default="", max_length=100)
    selling_points: list[str] = Field(default_factory=list, max_length=10)
    specifications: str = Field(default="", max_length=2000)
    notes: str = Field(default="", max_length=2000)
    theme: str = Field(default="sage", pattern=TEMPLATE_PATTERN)
    image_paths: list[str] = Field(default_factory=list, max_length=MAX_PRODUCT_IMAGES)
    status: Literal["draft", "ready", "archived"] = "ready"
