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

#: Доля размера аватара, которую занимает шрифт буквы.
AVATAR_FONT_RATIO = 0.5

#: Цвет буквы на аватаре.
AVATAR_TEXT_COLOR = (255, 255, 255)

#: Сине-серый фон.
BACKGROUND_COLOR_BLUE_GREY = (76, 110, 145)
#: Зелёно-серый фон.
BACKGROUND_COLOR_GREEN_GREY = (94, 118, 92)
#: Коричнево-серый фон.
BACKGROUND_COLOR_BROWN_GREY = (134, 100, 96)
#: Фиолетово-серый фон.
BACKGROUND_COLOR_PURPLE_GREY = (110, 96, 134)
#: Бирюзово-серый фон.
BACKGROUND_COLOR_TEAL_GREY = (96, 122, 124)
#: Песочный фон.
BACKGROUND_COLOR_SAND = (150, 122, 84)
#: Нейтральный серый фон.
BACKGROUND_COLOR_GREY = (112, 112, 112)
#: Тёмно-синий фон.
BACKGROUND_COLOR_NAVY = (86, 106, 130)
#: Розово-серый фон.
BACKGROUND_COLOR_MAUVE = (127, 104, 127)
#: Оливково-серый фон.
BACKGROUND_COLOR_OLIVE_GREY = (100, 116, 96)

BACKGROUND_COLORS = (
    BACKGROUND_COLOR_BLUE_GREY,
    BACKGROUND_COLOR_GREEN_GREY,
    BACKGROUND_COLOR_BROWN_GREY,
    BACKGROUND_COLOR_PURPLE_GREY,
    BACKGROUND_COLOR_TEAL_GREY,
    BACKGROUND_COLOR_SAND,
    BACKGROUND_COLOR_GREY,
    BACKGROUND_COLOR_NAVY,
    BACKGROUND_COLOR_MAUVE,
    BACKGROUND_COLOR_OLIVE_GREY,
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

    font = _load_font(int(AVATAR_SIZE * AVATAR_FONT_RATIO))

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
