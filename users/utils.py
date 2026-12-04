"""Генерация аватара по умолчанию.

При создании пользователя аватар генерируется автоматически: первая буква
имени на однотонном фоне. Цвет фона выбирается из набора приглушённых
оттенков, чтобы буква оставалась читаемой и не выглядела слишком контрастно.
"""

import io
import random
import uuid

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageDraw, ImageFont

AVATAR_SIZE = 256

# Приглушённые фоны: белая буква на них читается, но фон не «кричит».
BACKGROUND_COLORS = (
    (76, 110, 145),
    (94, 118, 92),
    (134, 100, 96),
    (110, 96, 134),
    (96, 122, 124),
    (150, 122, 84),
    (112, 112, 112),
    (86, 106, 130),
    (127, 104, 127),
    (100, 116, 96),
)

FONT_PATH = settings.BASE_DIR / "static" / "fonts" / "Neue_Haas_Grotesk_Display_Pro_75_Bold.otf"


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    """Загрузить шрифт проекта, при неудаче — встроенный шрифт Pillow."""
    try:
        return ImageFont.truetype(str(FONT_PATH), size)
    except OSError:
        return ImageFont.load_default(size)


def generate_avatar(name: str) -> tuple[ContentFile, str]:
    """Сгенерировать PNG-аватар с первой буквой имени.

    Возвращает кортеж ``(содержимое файла, имя файла)``.
    """
    letter = (name or "?").strip()[:1].upper() or "?"

    background = random.choice(BACKGROUND_COLORS)
    image = Image.new("RGB", (AVATAR_SIZE, AVATAR_SIZE), background)
    draw = ImageDraw.Draw(image)

    font = _load_font(int(AVATAR_SIZE * 0.5))

    # Центрируем букву по фактическим границам глифа.
    left, top, right, bottom = draw.textbbox((0, 0), letter, font=font)
    position = (
        (AVATAR_SIZE - (right - left)) / 2 - left,
        (AVATAR_SIZE - (bottom - top)) / 2 - top,
    )
    draw.text(position, letter, font=font, fill=(255, 255, 255))

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")

    filename = f"avatar_{uuid.uuid4().hex}.png"
    return ContentFile(buffer.getvalue()), filename
