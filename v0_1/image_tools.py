from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

try:
    import arabic_reshaper
    from bidi.algorithm import get_display
except ImportError:
    arabic_reshaper = None
    get_display = None

from config import (
    A4_RATIO,
    LEFT_PAGE_X_SHIFT,
    RIGHT_PAGE_X_SHIFT,
    TOP_BOTTOM_TRIM_RATIO,
)

EXTRA_BOX_COLORS: dict[str, tuple[int, int, int]] = {
    "qualification": (190, 120, 10),         # برتقالي - المؤهل
    "triple_number": (20, 110, 220),         # أزرق - الرقم الثلاثى
    "police_number_hand": (20, 165, 80),     # أخضر - رقم الشرطة اليدوي
    "join_date": (140, 40, 190),             # بنفسجي - تاريخ الالتحاق
    "extra_year": (0, 135, 155),             # تركوازي - سنة زيادة / بدون
    "religion": (175, 50, 120),              # وردي داكن - الديانة
    "marital_status": (90, 110, 200),        # نيلي - الحالة الاجتماعية
    "blood_type": (200, 35, 75),             # قرمزي - فصيلة الدم
    "job_before_conscription": (60, 125, 60), # أخضر غابي - المهنة قبل التجنيد
}


def _shape_arabic_for_draw(text: str) -> str:
    """Reshape Arabic letters and apply BiDi so text renders properly on PIL images."""
    if not text:
        return ""
    if arabic_reshaper is not None and get_display is not None:
        reshaped = arabic_reshaper.reshape(text)
        return get_display(reshaped)
    return text


def extract_a4_pair(im: Image.Image) -> tuple[tuple[int, int], Image.Image, Image.Image]:
    """
    Split a two-up scan into right and left halves, crop each to exact equal A4
    portrait dimensions while trimming unwanted side/top/bottom margins.
    """
    im = ImageOps.exif_transpose(im).convert("RGB")
    w, h = im.size
    half_w = w // 2

    top_trim = int(h * TOP_BOTTOM_TRIM_RATIO)
    bottom_trim = int(h * TOP_BOTTOM_TRIM_RATIO)
    usable_h = max(100, h - top_trim - bottom_trim)

    a4_w = int(round(usable_h * A4_RATIO))
    a4_h = usable_h
    if a4_w > half_w:
        a4_w = half_w
        a4_h = int(round(a4_w / A4_RATIO))

    y1 = (h - a4_h) // 2
    y2 = y1 + a4_h
    target_size = (a4_w, a4_h)

    def _crop_one_half(zone_x1: int, zone_x2: int, x_shift: float) -> Image.Image:
        zone_w = zone_x2 - zone_x1
        center_x = zone_x1 + (zone_w // 2) + int(zone_w * x_shift)
        x1 = center_x - (a4_w // 2)
        x2 = x1 + a4_w

        if x1 < 0:
            x1 = 0
            x2 = a4_w
        elif x2 > w:
            x2 = w
            x1 = w - a4_w

        return im.crop((x1, y1, x2, y2)).resize(target_size, Image.Resampling.LANCZOS)

    right_page = _crop_one_half(half_w, w, RIGHT_PAGE_X_SHIFT)
    left_page = _crop_one_half(0, half_w, LEFT_PAGE_X_SHIFT)

    return target_size, right_page, left_page


def box_to_pixels(
    page_size: tuple[int, int], norm_box: tuple[float, float, float, float]
) -> tuple[int, int, int, int]:
    w, h = page_size
    x1 = max(0, min(w - 1, int(w * norm_box[0])))
    y1 = max(0, min(h - 1, int(h * norm_box[1])))
    x2 = max(x1 + 1, min(w, int(w * norm_box[2])))
    y2 = max(y1 + 1, min(h, int(h * norm_box[3])))
    return (x1, y1, x2, y2)


def _load_label_font(size: int) -> ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/tahoma.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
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
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    pad_x = 7
    pad_y = 3

    rect_x1 = max(2, min(w - text_w - pad_x * 2 - 2, x1))
    rect_y2 = max(text_h + pad_y * 2 + 2, y1 - 2)
    rect_y1 = max(2, rect_y2 - text_h - pad_y * 2)
    rect_x2 = rect_x1 + text_w + pad_x * 2

    draw.rectangle([rect_x1, rect_y1, rect_x2, rect_y2], fill=bg_color)
    draw.text((rect_x1 + pad_x, rect_y1 + pad_y), rendered_text, fill=(255, 255, 255), font=font)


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
    for offset in range(thickness):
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
    """Return a copy of page_img with boxes and extracted values drawn above each box."""
    boxed = page_img.copy()
    draw = ImageDraw.Draw(boxed)
    thickness = max(4, min(boxed.size) // 250)
    font = _load_label_font(max(18, min(boxed.size) // 78))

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

    # مربع الاسم باللون الأحمر الواضح وكتابة الاسم فوقه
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


def prepare_name_crop(
    page_img: Image.Image,
    norm_box: tuple[float, float, float, float],
    upscale: float = 2.2,
) -> Image.Image:
    """Crop the target region, upscale for better OCR accuracy, and enhance contrast."""
    box_px = box_to_pixels(page_img.size, norm_box)
    crop = page_img.crop(box_px).convert("L")
    if upscale > 1.0:
        new_w = max(1, int(round(crop.width * upscale)))
        new_h = max(1, int(round(crop.height * upscale)))
        crop = crop.resize((new_w, new_h), Image.Resampling.LANCZOS)
    crop = ImageEnhance.Contrast(crop).enhance(1.85)
    crop = ImageEnhance.Sharpness(crop).enhance(1.65)
    return crop