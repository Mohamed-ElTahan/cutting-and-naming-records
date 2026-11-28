from PIL import Image, ImageDraw, ImageFont

try:
    import arabic_reshaper
    from bidi.algorithm import get_display
except ImportError:
    arabic_reshaper = None
    get_display = None

from src.config import EXTRA_BOX_COLORS
from src.vision.page_splitter import box_to_pixels

FONT_CANDIDATES = (
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/tahoma.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)


def _shape_arabic_for_draw(text: str) -> str:
    """Reshape Arabic letters and apply BiDi so text renders properly on PIL images."""
    if not text:
        return ""
    if arabic_reshaper is not None and get_display is not None:
        try:
            reshaped = arabic_reshaper.reshape(text)
            return get_display(reshaped)
        except Exception:
            return text
    return text


def _load_label_font(size: int) -> ImageFont.ImageFont:
    for path in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _draw_label_above_box(
    draw: ImageDraw.ImageDraw,
    page_size: tuple[int, int],
    box_px: tuple[int, int, int, int],
    label_text: str,
    bg_color: tuple[int, int, int],
    font: ImageFont.ImageFont,
):
    if not label_text:
        return
    rendered_text = _shape_arabic_for_draw(label_text)
    w, _ = page_size
    x1, y1, _, _ = box_px
    bbox = draw.textbbox((0, 0), rendered_text, font=font)
    text_w = max(1, bbox[2] - bbox[0])
    text_h = max(1, bbox[3] - bbox[1])
    pad_x = 7
    pad_y = 3

    max_x1 = max(2, w - text_w - pad_x * 2 - 2)
    rect_x1 = max(2, min(max_x1, x1))
    rect_y2 = max(text_h + pad_y * 2 + 2, y1 - 2)
    rect_y1 = max(2, rect_y2 - text_h - pad_y * 2)
    rect_x2 = rect_x1 + text_w + pad_x * 2

    draw.rectangle([rect_x1, rect_y1, rect_x2, rect_y2], fill=bg_color)
    draw.text(
        (rect_x1 + pad_x, rect_y1 + pad_y),
        rendered_text,
        fill=(255, 255, 255),
        font=font,
    )


def _draw_single_rect(
    draw: ImageDraw.ImageDraw,
    page_size: tuple[int, int],
    norm_box: tuple[float, float, float, float],
    color: tuple[int, int, int],
    thickness: int,
    label_text: str = "",
    font: ImageFont.ImageFont | None = None,
):
    box_px = box_to_pixels(page_size, norm_box)
    x1, y1, x2, y2 = box_px
    for offset in range(max(1, thickness)):
        draw.rectangle(
            [x1 - offset, y1 - offset, x2 + offset, y2 + offset],
            outline=color,
        )
    if label_text and font is not None:
        _draw_label_above_box(draw, page_size, box_px, label_text, color, font)


def draw_ocr_box_on_page(
    page_img: Image.Image,
    name_box: tuple[float, float, float, float],
    extra_boxes: dict[str, tuple[float, float, float, float]] | None = None,
    name_label: str = "",
    field_labels: dict[str, str] | None = None,
) -> Image.Image:
    """Return a copy of page_img with boxes and labels drawn above each box."""
    boxed = page_img.copy()
    draw = ImageDraw.Draw(boxed)
    min_dim = min(boxed.size)
    thickness = max(4, min_dim // 250)
    font = _load_label_font(max(18, min_dim // 78))

    if extra_boxes:
        for field_key, norm_box in extra_boxes.items():
            color = EXTRA_BOX_COLORS.get(field_key, (30, 144, 255))
            val_text = (field_labels or {}).get(field_key, "")
            _draw_single_rect(
                draw,
                boxed.size,
                norm_box,
                color,
                max(3, thickness - 1),
                label_text=val_text,
                font=font,
            )

    _draw_single_rect(
        draw,
        boxed.size,
        name_box,
        (220, 20, 20),
        thickness,
        label_text=name_label,
        font=font,
    )
    return boxed