import re

from src.config import PREFIX_SPLIT_PATTERN

ARABIC_TO_WESTERN_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
TRAILING_REPLACEMENTS = {
    "ي": "ى",
    "ة": "ه",
}


def normalize_digits(text: str | None) -> str:
    """Convert Arabic-Indic digits (٠-٩) to Western digits (0-9)."""
    return (text or "").translate(ARABIC_TO_WESTERN_DIGITS)


def digits_only(raw_text: str | None) -> str:
    """Extract only Western digits from text after normalizing Arabic digits."""
    converted = normalize_digits(raw_text)
    return "".join(re.findall(r"\d+", converted))


def clean_general_arabic(text: str | None) -> str:
    """Normalize Alef variants, collapse whitespace, and trim punctuation/pipes."""
    normalized = re.sub(r"[أإآٱ]", "ا", text or "")
    normalized = re.sub(r"\s+", " ", normalized).strip(" :-–—|")
    return normalized


def normalize_arabic_name_style(text: str | None) -> str:
    """
    Apply custom Arabic name formatting rules:
    1) Normalize Alef variants to 'ا'
    2) Split attached prefixes ('ابو', 'عبد', etc.)
    3) Convert trailing 'ي' -> 'ى' and trailing 'ة' -> 'ه'
    """
    if not text:
        return ""

    formatted = re.sub(r"[أإآٱ]", "ا", text)
    formatted = PREFIX_SPLIT_PATTERN.sub(r"\1 ", formatted)
    formatted = re.sub(r"\s+", " ", formatted).strip()

    normalized_words = []
    for word in formatted.split(" "):
        if not word:
            continue
        last_char = word[-1]
        if last_char in TRAILING_REPLACEMENTS:
            word = word[:-1] + TRAILING_REPLACEMENTS[last_char]
        normalized_words.append(word)

    return " ".join(normalized_words)