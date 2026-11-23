from PIL import Image, ImageDraw, ImageEnhance, ImageOps

from config import (
    A4_RATIO,
    LEFT_PAGE_X_SHIFT,
    RIGHT_PAGE_X_SHIFT,
    TOP_BOTTOM_TRIM_RATIO,
)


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


def draw_ocr_box_on_page(
    page_img: Image.Image, norm_box: tuple[float, float, float, float]
) -> Image.Image:
    """Return a copy of page_img with a clear red rectangle drawn around the OCR target area."""
    boxed = page_img.copy()
    draw = ImageDraw.Draw(boxed)
    x1, y1, x2, y2 = box_to_pixels(boxed.size, norm_box)
    thickness = max(4, min(boxed.size) // 250)
    for offset in range(thickness):
        draw.rectangle(
            [x1 - offset, y1 - offset, x2 + offset, y2 + offset],
            outline=(220, 20, 20),
        )
    return boxed


def prepare_name_crop(
    page_img: Image.Image, norm_box: tuple[float, float, float, float]
) -> Image.Image:
    """Crop the الاسم region and enhance contrast for OCR."""
    box_px = box_to_pixels(page_img.size, norm_box)
    crop = page_img.crop(box_px).convert("L")
    crop = ImageEnhance.Contrast(crop).enhance(1.7)
    crop = ImageEnhance.Sharpness(crop).enhance(1.5)
    return crop