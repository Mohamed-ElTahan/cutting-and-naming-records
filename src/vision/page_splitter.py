from PIL import Image, ImageOps

from src.config import (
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
    if im is None:
        raise ValueError("Input image is None.")

    normalized = ImageOps.exif_transpose(im).convert("RGB")
    w, h = normalized.size
    if w < 20 or h < 20:
        raise ValueError(f"Input image dimensions are too small ({w}x{h}).")

    half_w = max(1, w // 2)
    top_trim = int(h * TOP_BOTTOM_TRIM_RATIO)
    bottom_trim = int(h * TOP_BOTTOM_TRIM_RATIO)
    usable_h = max(100, h - top_trim - bottom_trim)

    a4_w = max(1, int(round(usable_h * A4_RATIO)))
    a4_h = usable_h
    if a4_w > half_w:
        a4_w = half_w
        a4_h = max(1, int(round(a4_w / A4_RATIO)))

    y1 = max(0, (h - a4_h) // 2)
    y2 = min(h, y1 + a4_h)
    target_size = (a4_w, a4_h)

    def _crop_one_half(zone_x1: int, zone_x2: int, x_shift: float) -> Image.Image:
        zone_w = max(1, zone_x2 - zone_x1)
        center_x = zone_x1 + (zone_w // 2) + int(zone_w * x_shift)
        crop_x1 = center_x - (a4_w // 2)
        crop_x2 = crop_x1 + a4_w

        if crop_x1 < 0:
            crop_x1 = 0
            crop_x2 = min(w, a4_w)
        elif crop_x2 > w:
            crop_x2 = w
            crop_x1 = max(0, w - a4_w)

        cropped = normalized.crop((crop_x1, y1, crop_x2, y2))
        if cropped.size != target_size:
            cropped = cropped.resize(target_size, Image.Resampling.LANCZOS)
        return cropped

    right_page = _crop_one_half(half_w, w, RIGHT_PAGE_X_SHIFT)
    left_page = _crop_one_half(0, half_w, LEFT_PAGE_X_SHIFT)

    return target_size, right_page, left_page


def box_to_pixels(
    page_size: tuple[int, int], norm_box: tuple[float, float, float, float]
) -> tuple[int, int, int, int]:
    """Convert normalized (0.0..1.0) box coordinates to safe pixel bounds."""
    w, h = page_size
    if w <= 1 or h <= 1:
        return (0, 0, max(1, w), max(1, h))

    nx1, ny1, nx2, ny2 = norm_box
    x1 = max(0, min(w - 1, int(w * min(nx1, nx2))))
    y1 = max(0, min(h - 1, int(h * min(ny1, ny2))))
    x2 = max(x1 + 1, min(w, int(w * max(nx1, nx2))))
    y2 = max(y1 + 1, min(h, int(h * max(ny1, ny2))))
    return (x1, y1, x2, y2)