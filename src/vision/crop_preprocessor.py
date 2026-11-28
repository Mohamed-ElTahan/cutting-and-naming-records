from PIL import Image, ImageEnhance

from src.vision.page_splitter import box_to_pixels


def prepare_crop_for_field(
    page_img: Image.Image,
    norm_box: tuple[float, float, float, float],
    upscale: float = 2.4,
    contrast: float = 1.5,
    sharpness: float = 1.3,
    pad_ratio: float = 0.015,
) -> Image.Image:
    """Crop a normalized box with optional padding, upscale, and tune contrast/sharpness."""
    w, h = page_img.size
    x1, y1, x2, y2 = norm_box
    pad_w = (x2 - x1) * pad_ratio
    pad_h = (y2 - y1) * pad_ratio
    padded_box = (
        max(0.0, x1 - pad_w),
        max(0.0, y1 - pad_h),
        min(1.0, x2 + pad_w),
        min(1.0, y2 + pad_h),
    )
    box_px = box_to_pixels((w, h), padded_box)
    crop = page_img.crop(box_px).convert("L")

    if upscale > 1.0:
        new_w = max(1, int(round(crop.width * upscale)))
        new_h = max(1, int(round(crop.height * upscale)))
        crop = crop.resize((new_w, new_h), Image.Resampling.LANCZOS)

    if contrast != 1.0:
        crop = ImageEnhance.Contrast(crop).enhance(contrast)

    if sharpness != 1.0:
        crop = ImageEnhance.Sharpness(crop).enhance(sharpness)

    return crop


def prepare_name_crop(
    page_img: Image.Image,
    norm_box: tuple[float, float, float, float],
    upscale: float = 2.2,
) -> Image.Image:
    """Backward-compatible helper for Arabic text crops."""
    return prepare_crop_for_field(
        page_img,
        norm_box,
        upscale=upscale,
        contrast=1.85,
        sharpness=1.65,
        pad_ratio=0.015,
    )