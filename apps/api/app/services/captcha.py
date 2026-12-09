"""图形验证码：内存存储 + Pillow 渲染。

单进程部署（本项目 uvicorn 单 worker）下足够；若将来开多 worker，
需要把 _STORE 换成 Redis 之类的共享存储。
"""

import base64
import io
import random
import secrets
import time

from PIL import Image, ImageDraw, ImageFont

from app.core.config import settings

ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
CODE_LENGTH = 4
IMAGE_WIDTH = 132
IMAGE_HEIGHT = 44
SCALE = 2

_STORE: dict[str, tuple[str, float]] = {}


def _prune(now: float) -> None:
    expired = [key for key, (_, deadline) in _STORE.items() if deadline < now]
    for key in expired:
        _STORE.pop(key, None)


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    for name in ("arial.ttf", "segoeui.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def _render(code: str) -> str:
    width, height = IMAGE_WIDTH * SCALE, IMAGE_HEIGHT * SCALE
    image = Image.new("RGB", (width, height), "#eef4f0")
    draw = ImageDraw.Draw(image)

    for _ in range(int(width * height / 260)):
        draw.point(
            (random.randrange(width), random.randrange(height)),
            fill=random.choice(("#cfe0d8", "#dbe7e1", "#b9d0c6")),
        )

    for _ in range(3):
        draw.line(
            [
                (random.randrange(width), random.randrange(height)),
                (random.randrange(width), random.randrange(height)),
            ],
            fill="#c3d7cd",
            width=SCALE,
        )

    font = _load_font(int(26 * SCALE))
    step = width // (CODE_LENGTH + 1)
    for index, char in enumerate(code):
        glyph = Image.new("RGBA", (int(30 * SCALE), int(34 * SCALE)), (0, 0, 0, 0))
        ImageDraw.Draw(glyph).text(
            (int(2 * SCALE), 0),
            char,
            font=font,
            fill=random.choice(("#1f5b4c", "#14453a", "#2c7a63", "#265f4f")),
        )
        glyph = glyph.rotate(random.uniform(-16, 16), expand=1, resample=Image.BICUBIC)
        image.paste(
            glyph,
            (step // 2 + index * step, random.randrange(0, int(6 * SCALE))),
            glyph,
        )

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode()
    return f"data:image/png;base64,{encoded}"


def create_captcha() -> tuple[str, str, str]:
    """返回 (captcha_id, data_url, code)。code 仅用于测试与校验。"""
    now = time.time()
    _prune(now)
    code = "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))
    captcha_id = secrets.token_urlsafe(12)
    _STORE[captcha_id] = (code, now + settings.captcha_ttl_seconds)
    return captcha_id, _render(code), code


def verify_captcha(captcha_id: str | None, answer: str | None) -> bool:
    if not captcha_id or not answer:
        return False
    entry = _STORE.pop(captcha_id, None)
    if entry is None:
        return False
    code, deadline = entry
    if deadline < time.time():
        return False
    return secrets.compare_digest(code, answer.strip().upper())
