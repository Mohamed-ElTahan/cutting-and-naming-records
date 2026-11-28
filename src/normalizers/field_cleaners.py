import re

from src.config import (
    BLOOD_TYPE_CHOICES,
    EXTRA_YEAR_CHOICES,
    JOB_NOISE_VALUES,
    MARITAL_STATUS_CHOICES,
    QUALIFICATION_CHOICES,
    RELIGION_CHOICES,
)
from src.normalizers.file_naming import sanitize_arabic_filename
from src.normalizers.text_normalizer import (
    clean_general_arabic,
    digits_only,
    normalize_digits,
)


def clean_record_name(raw_text: str | None, fallback: str) -> str:
    """Clean record holder name and strip leading field labels or single-letter prefixes."""
    cleaned_raw = re.sub(
        r"^(?:الاسم|الإسم|الرقم\s*العسكر[ىي]|رقم\s*الشرطة|م\s+|ن\s+|ح\s+)\s*[:：\-]*\s*",
        "",
        (raw_text or "").strip(),
    )
    name = sanitize_arabic_filename(cleaned_raw, fallback)
    name = re.sub(r"^(?:م|ن|ح)\s+(?=\S)", "", name).strip()
    return name if len(name) >= 2 else fallback


def clean_triple_number(raw_text: str | None) -> str:
    """Clean triple number parts separated by slashes."""
    if not raw_text:
        return ""
    converted = normalize_digits(raw_text)
    parts = [p for p in re.findall(r"\d+", converted) if p]
    return " / ".join(parts)


def clean_police_handwritten_number(raw_text: str | None) -> str:
    """Return digits only for handwritten police number."""
    return digits_only(raw_text)


def clean_qualification(raw_text: str | None) -> str:
    """Strictly normalize qualification to one of: عالى, فوق متوسط, متوسط, امى."""
    if not raw_text:
        return ""
    cleaned = clean_general_arabic(raw_text)
    cleaned = re.sub(
        r"^(المؤهل(\s*المدن[ىي])?|المستوى\s*الثقاف[ىي])\s*[:：\-]*\s*",
        "",
        cleaned,
    )
    cleaned = re.sub(r"[ىي](?=\s|$)", "ى", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    if ("فوق" in cleaned or "فو" in cleaned) and ("متوسط" in cleaned or "متوس" in cleaned):
        return "فوق متوسط"
    if "متوسط" in cleaned or "متوس" in cleaned:
        return "متوسط"
    if any(tok in cleaned for tok in ("عال", "غالج", "عالج", "غالى", "جامع", "بكالوريوس", "ليسانس")):
        return "عالى"
    if "ام" in cleaned or "بدون مؤهل" in cleaned or "محو ام" in cleaned:
        return "امى"

    return cleaned if cleaned in QUALIFICATION_CHOICES else ""


def clean_join_date(raw_text: str | None) -> str:
    """Format join date as DD/MM/YYYY (اليوم رقمين / الشهر رقمين / السنة 4 أرقام)."""
    if not raw_text:
        return ""
    converted = normalize_digits(raw_text)
    nums = re.findall(r"\d+", converted)
    if len(nums) >= 3:
        # تحديد الجزء المكون من 4 أرقام كسنة إن وُجد
        four_digit_idx = next((i for i, n in enumerate(nums) if len(n) == 4), None)
        if four_digit_idx == 0:
            year = nums[0][:4]
            month = nums[1].zfill(2)[:2]
            day = nums[2].zfill(2)[:2]
        elif four_digit_idx == 2:
            day = nums[0].zfill(2)[:2]
            month = nums[1].zfill(2)[:2]
            year = nums[2][:4]
        else:
            day = nums[0].zfill(2)[:2]
            month = nums[1].zfill(2)[:2]
            year = nums[2][:4]
        return f"{day}/{month}/{year}"
    joined = "/".join(nums)
    return re.sub(r"/+", "/", joined).strip("/")


def clean_extra_year(raw_text: str | None) -> str:
    """Normalize 'سنة زيادة' vs 'بدون'."""
    if not raw_text:
        return ""
    cleaned = clean_general_arabic(raw_text)
    if "بدون" in cleaned:
        return "بدون"
    if "سنه" in cleaned or "سنة" in cleaned or "زياد" in cleaned:
        return "سنة زيادة"
    return cleaned if cleaned in EXTRA_YEAR_CHOICES else cleaned


def clean_religion(raw_text: str | None) -> str:
    """Strictly normalize religion to: مسلم or مسيحى."""
    if not raw_text:
        return ""
    cleaned = clean_general_arabic(raw_text)
    cleaned = re.sub(r"^الديانة\s*[:：\-]*\s*", "", cleaned)
    if "مسلم" in cleaned:
        return "مسلم"
    if any(tok in cleaned for tok in ("مسيح", "قبط", "نصران")):
        return "مسيحى"
    return cleaned if cleaned in RELIGION_CHOICES else ""


def clean_marital_status(raw_text: str | None) -> str:
    """Strictly normalize marital status to: اعزب or متزوج."""
    if not raw_text:
        return ""
    cleaned = clean_general_arabic(raw_text)
    cleaned = re.sub(
        r"^(الحالة\s*الاجتماعية|الحالة\s*الاجتماع[ىي])\s*[:：\-]*\s*",
        "",
        cleaned,
    )
    if "متزوج" in cleaned or "متجوز" in cleaned:
        return "متزوج"
    if "اعزب" in cleaned or "عازب" in cleaned or "انسة" in cleaned or "انسه" in cleaned:
        return "اعزب"
    return cleaned if cleaned in MARITAL_STATUS_CHOICES else ""


def clean_blood_type(raw_text: str | None) -> str:
    """Strictly normalize blood type (e.g. +A, -O, +AB, +B)."""
    if not raw_text:
        return ""
    cleaned = clean_general_arabic(raw_text).upper()
    cleaned = re.sub(r"^(فصيلة\s*الدم|الدم)\s*[:：\-]*\s*", "", cleaned)
    cleaned = cleaned.replace("0", "O")

    sign = ""
    if "+" in cleaned:
        sign = "+"
    elif "-" in cleaned:
        sign = "-"

    match = re.search(r"(AB|A|B|O)", cleaned)
    if match:
        group = match.group(1)
        result = f"{sign}{group}" if sign else group
        return result if result in BLOOD_TYPE_CHOICES else ""
    return ""


def clean_job_before_conscription(raw_text: str | None) -> str:
    """Clean 'المهنة قبل التجنيد' and discard field label noise."""
    if not raw_text:
        return ""
    cleaned = clean_general_arabic(raw_text)
    cleaned = re.sub(r"^(المهنة|الهنة)\s*قبل\s*التجنيد\s*[:：\-]*\s*", "", cleaned)
    cleaned = re.sub(r"\s+([ىه])$", r"\1", cleaned).strip()
    if cleaned in JOB_NOISE_VALUES:
        return ""
    return cleaned