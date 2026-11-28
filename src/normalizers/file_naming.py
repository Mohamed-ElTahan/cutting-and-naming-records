import os
import re

from src.config import INVALID_FILENAME_CHARS
from src.normalizers.text_normalizer import normalize_arabic_name_style


def sanitize_arabic_filename(raw_text: str | None, fallback: str) -> str:
    """Clean OCR output and apply Arabic name normalization rules safely."""
    safe_fallback = (fallback or "record").strip() or "record"
    if not raw_text:
        return safe_fallback

    text = re.sub(
        r"^(الاسم|الإسم|الرقم العسكرى|الرقم العسكري)\s*[:：\-]*\s*",
        "",
        raw_text.strip(),
    )
    text = INVALID_FILENAME_CHARS.sub(" ", text)

    cleaned = "".join(
        ch for ch in text if ch.isalnum() or ch.isspace() or ch in ("-", "_")
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ._-")
    cleaned = normalize_arabic_name_style(cleaned)

    return cleaned[:120] if len(cleaned) >= 2 else safe_fallback


def get_unique_output_path(output_dir: str, base_name: str, ext: str = ".jpg") -> str:
    """Return a non-colliding file path inside output_dir."""
    normalized_ext = ext if ext.startswith(".") else f".{ext}"
    safe_base = (base_name or "output").strip() or "output"
    candidate = os.path.join(output_dir, f"{safe_base}{normalized_ext}")
    if not os.path.exists(candidate):
        return candidate

    counter = 2
    while True:
        candidate = os.path.join(output_dir, f"{safe_base}_{counter}{normalized_ext}")
        if not os.path.exists(candidate):
            return candidate
        counter += 1