import os
import re
from PIL import Image
import easyocr
import numpy as np

from config import INVALID_FILENAME_CHARS, PREFIX_SPLIT_PATTERN

TRAILING_REPLACEMENTS = {
    "ي": "ى",
    "ة": "ه",
}


class ArabicNameExtractor:
    def __init__(self):
        self.reader: easyocr.Reader | None = None

    @staticmethod
    def _has_cuda() -> bool:
        try:
            import torch
            return torch.cuda.is_available()
        except Exception:
            return False

    def ensure_loaded(self, on_status=None, on_log=None):
        if self.reader is None:
            if on_status:
                on_status("Loading offline Arabic OCR model...")
            if on_log:
                on_log("Initializing EasyOCR (ar, en)...")
            self.reader = easyocr.Reader(["ar", "en"], gpu=self._has_cuda())
            if on_log:
                on_log("OCR model ready.")

    def read_text(self, crop_img: Image.Image) -> str:
        assert self.reader is not None
        arr = np.array(crop_img)
        results = self.reader.readtext(arr, detail=0, paragraph=True)
        return " ".join(results).strip()


def normalize_arabic_name_style(text: str) -> str:
    """
    Apply custom Arabic name formatting rules:
    1) Trailing 'ي' -> 'ى' at the end of words
    2) Trailing 'ة' -> 'ه' at the end of words
    3) Space after prefixes like 'ابو', 'عبد', etc. when attached
    4) 'أ', 'إ', 'آ', 'ٱ' -> 'ا'
    """
    if not text:
        return text

    text = re.sub(r"[أإآٱ]", "ا", text)
    text = PREFIX_SPLIT_PATTERN.sub(r"\1 ", text)
    text = re.sub(r"\s+", " ", text).strip()

    normalized_words = []
    for word in text.split(" "):
        if not word:
            continue
        last_char = word[-1]
        if last_char in TRAILING_REPLACEMENTS:
            word = word[:-1] + TRAILING_REPLACEMENTS[last_char]
        normalized_words.append(word)

    return " ".join(normalized_words)


def sanitize_arabic_filename(raw_text: str, fallback: str) -> str:
    """Clean OCR output and apply Arabic name normalization rules."""
    if not raw_text:
        return fallback

    text = re.sub(r"^(الاسم|الإسم|الرقم العسكرى|الرقم العسكري)\s*[:：\-]*\s*", "", raw_text.strip())
    text = INVALID_FILENAME_CHARS.sub(" ", text)

    cleaned = "".join(
        ch for ch in text
        if ch.isalnum() or ch.isspace() or ch in ("-", "_")
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ._-")
    cleaned = normalize_arabic_name_style(cleaned)

    return cleaned[:120] if len(cleaned) >= 2 else fallback


def get_unique_output_path(output_dir: str, base_name: str, ext: str = ".jpg") -> str:
    """Return a non-colliding file path inside output_dir."""
    candidate = os.path.join(output_dir, f"{base_name}{ext}")
    if not os.path.exists(candidate):
        return candidate

    counter = 2
    while True:
        candidate = os.path.join(output_dir, f"{base_name}_{counter}{ext}")
        if not os.path.exists(candidate):
            return candidate
        counter += 1