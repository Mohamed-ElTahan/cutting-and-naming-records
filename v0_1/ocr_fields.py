import re
from PIL import Image
import numpy as np

from image_tools import prepare_name_crop

# إحداثيات المربعات (x1, y1, x2, y2) داخل صفحة A4 (0.0 إلى 1.0)
# مربع الاسم (الأحمر) محفوظ في config.py بدون تغيير
FIELD_BOXES_RIGHT_PAGE: dict[str, tuple[float, float, float, float]] = {
    "qualification": (0.215, 0.198, 0.455, 0.224),          # المؤهل (برتقالي)
    "triple_number": (0.045, 0.25, 0.345, 0.3),          # الرقم الثلاثى (أزرق)
    "police_number_hand": (0.4, 0.2, 0.76, 0.3),     # رقم الشرطة اليدوي (أخضر)
    "join_date": (0.78, 0.35, 0.960, 0.394),              # تاريخ الالتحاق (بنفسجي)
    "extra_year": (0.630, 0.196, 0.915, 0.220),             # سنة زيادة / بدون (تركوازي)
    "religion": (0.7, 0.516, 0.9, 0.55),               # الديانة: مسلم / مسيحى (داخل القيمة)
    "marital_status": (0.7, 0.538, 0.9, 0.57),         # الحالة الاجتماعية: اعزب / متزوج (داخل القيمة)
    "blood_type": (0.2, 0.522, 0.4, 0.546),             # فصيلة الدم (داخل القيمة)
    "job_before_conscription": (0.180, 0.498, 0.345, 0.522),# المهنة قبل التجنيد (يسار عنوان الحقل)
}

FIELD_BOXES_LEFT_PAGE: dict[str, tuple[float, float, float, float]] = {
    "qualification": (0.215, 0.198, 0.455, 0.224),
    "triple_number": (0.045, 0.25, 0.345, 0.3),
    "police_number_hand": (0.4, 0.2, 0.76, 0.3),
    "join_date": (0.78, 0.35, 0.960, 0.394),
    "extra_year": (0.630, 0.196, 0.915, 0.220),
    "religion": (0.7, 0.516, 0.9, 0.55),
    "marital_status": (0.7, 0.538, 0.9, 0.57),
    "blood_type": (0.2, 0.522, 0.4, 0.546),
    "job_before_conscription": (0.180, 0.498, 0.345, 0.522),
}

QUALIFICATION_CHOICES = ("عالى", "فوق متوسط", "متوسط", "امى")
EXTRA_YEAR_CHOICES = ("سنة زيادة", "بدون")
RELIGION_CHOICES = ("مسلم", "مسيحى")
MARITAL_STATUS_CHOICES = ("اعزب", "متزوج")

ARABIC_TO_WESTERN_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _normalize_digits(text: str) -> str:
    return (text or "").translate(ARABIC_TO_WESTERN_DIGITS)


def _digits_only(raw_text: str) -> str:
    converted = _normalize_digits(raw_text)
    return "".join(re.findall(r"\d+", converted))


def _clean_general(text: str) -> str:
    text = re.sub(r"[أإآٱ]", "ا", text or "")
    text = re.sub(r"\s+", " ", text).strip(" :-–—|")
    return text


def clean_triple_number(raw_text: str) -> str:
    """Clean triple number parts separated by slashes."""
    if not raw_text:
        return ""
    converted = _normalize_digits(raw_text)
    parts = [p for p in re.findall(r"\d+", converted) if p]
    return " / ".join(parts)


def clean_police_handwritten_number(raw_text: str) -> str:
    """Return digits only for handwritten police number."""
    return _digits_only(raw_text)


def clean_qualification(raw_text: str) -> str:
    """Normalize qualification to: عالى, فوق متوسط, متوسط, امى."""
    if not raw_text:
        return ""
    cleaned = _clean_general(raw_text)
    cleaned = re.sub(r"^(المؤهل(\s*المدن[ىي])?|المستوى\s*الثقاف[ىي])\s*[:：\-]*\s*", "", cleaned)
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

    return cleaned


def clean_join_date(raw_text: str) -> str:
    """Format join date with '/' slashes (e.g., 2026/07/09)."""
    if not raw_text:
        return ""
    converted = _normalize_digits(raw_text)
    nums = re.findall(r"\d+", converted)
    if len(nums) >= 3:
        year = nums[0][:4]
        month = nums[1].zfill(2)[:2]
        day = nums[2].zfill(2)[:2]
        return f"{year}/{month}/{day}"
    joined = "/".join(nums)
    return re.sub(r"/+", "/", joined).strip("/")


def clean_extra_year(raw_text: str) -> str:
    """Normalize 'سنة زيادة' vs 'بدون'."""
    if not raw_text:
        return ""
    cleaned = _clean_general(raw_text)
    if "بدون" in cleaned:
        return "بدون"
    if "سنه" in cleaned or "سنة" in cleaned or "زياد" in cleaned:
        return "سنة زيادة"
    return cleaned


def clean_religion(raw_text: str) -> str:
    """Normalize religion to: مسلم or مسيحى."""
    if not raw_text:
        return ""
    cleaned = _clean_general(raw_text)
    cleaned = re.sub(r"^الديانة\s*[:：\-]*\s*", "", cleaned)
    if "مسلم" in cleaned:
        return "مسلم"
    if any(tok in cleaned for tok in ("مسيح", "قبط", "نصران")):
        return "مسيحى"
    return ""


def clean_marital_status(raw_text: str) -> str:
    """Normalize marital status to: اعزب or متزوج."""
    if not raw_text:
        return ""
    cleaned = _clean_general(raw_text)
    cleaned = re.sub(r"^(الحالة\s*الاجتماعية|الحالة\s*الاجتماع[ىي])\s*[:：\-]*\s*", "", cleaned)
    if "متزوج" in cleaned or "متجوز" in cleaned:
        return "متزوج"
    if "اعزب" in cleaned or "عازب" in cleaned or "انسة" in cleaned or "انسه" in cleaned:
        return "اعزب"
    return ""


def clean_blood_type(raw_text: str) -> str:
    """Normalize blood type (e.g. +A, -O, +AB, +B)."""
    if not raw_text:
        return ""
    cleaned = _clean_general(raw_text).upper()
    cleaned = re.sub(r"^(فصيلة\s*الدم|الدم)\s*[:：\-]*\s*", "", cleaned)
    sign = ""
    if "+" in cleaned:
        sign = "+"
    elif "-" in cleaned:
        sign = "-"

    match = re.search(r"\b(AB|A|B|O)\b", cleaned)
    if not match:
        match = re.search(r"(AB|A|B|O)", cleaned)
    if match:
        group = match.group(1)
        return f"{sign}{group}" if sign else group
    return ""


def clean_job_before_conscription(raw_text: str) -> str:
    """Clean 'المهنة قبل التجنيد' and discard field label noise."""
    if not raw_text:
        return ""
    cleaned = _clean_general(raw_text)
    cleaned = re.sub(r"^(المهنة|الهنة)\s*قبل\s*التجنيد\s*[:：\-]*\s*", "", cleaned)
    cleaned = re.sub(r"\s+([ىه])$", r"\1", cleaned).strip()
    if cleaned in ("المهنة قبل التجنيد", "الهنة قبل التجنيد", "الهنة قبل التجنير", "الهنة قبل التجنظي", ""):
        return ""
    return cleaned


class RecordFieldsExtractor:
    """Extracts all record fields from A4 pages."""

    def __init__(self, reader):
        self.reader = reader

    def _ocr_crop(self, crop_img: Image.Image, allowlist: str | None = None) -> str:
        arr = np.array(crop_img)
        if allowlist:
            results = self.reader.readtext(
                arr,
                detail=0,
                paragraph=True,
                allowlist=allowlist,
                mag_ratio=1.5,
                contrast_ths=0.1,
                adjust_contrast=0.5,
            )
        else:
            results = self.reader.readtext(
                arr,
                detail=0,
                paragraph=True,
                mag_ratio=1.4,
                contrast_ths=0.1,
                adjust_contrast=0.5,
            )
        return " ".join(results).strip()

    def _extract_triple_parts(self, page_img: Image.Image, triple_box: tuple[float, float, float, float]) -> str:
        x1, y1, x2, y2 = triple_box
        span_w = x2 - x1
        sub_w = span_w / 3.0
        parts: list[str] = []

        for i in (2, 1, 0):
            sub_box = (x1 + i * sub_w, y1, x1 + (i + 1) * sub_w, y2)
            crop = prepare_name_crop(page_img, sub_box, upscale=3.0)
            txt = self._ocr_crop(crop, allowlist="0123456789٠١٢٣٤٥٦٧٨٩")
            digits = _digits_only(txt)
            if digits:
                parts.append(digits)

        if parts:
            return " / ".join(parts)

        full_crop = prepare_name_crop(page_img, triple_box, upscale=2.5)
        return clean_triple_number(
            self._ocr_crop(full_crop, allowlist="0123456789٠١٢٣٤٥٦٧٨٩/- ")
        )

    def extract_fields(self, page_img: Image.Image, side_label: str) -> dict[str, str]:
        boxes = FIELD_BOXES_RIGHT_PAGE if side_label == "right" else FIELD_BOXES_LEFT_PAGE

        triple_val = self._extract_triple_parts(page_img, boxes["triple_number"])

        police_crop = prepare_name_crop(page_img, boxes["police_number_hand"], upscale=3.0)
        police_raw = self._ocr_crop(police_crop, allowlist="0123456789٠١٢٣٤٥٦٧٨٩")

        qual_crop = prepare_name_crop(page_img, boxes["qualification"], upscale=2.4)
        qual_raw = self._ocr_crop(qual_crop)

        date_crop = prepare_name_crop(page_img, boxes["join_date"], upscale=2.8)
        date_raw = self._ocr_crop(date_crop, allowlist="0123456789٠١٢٣٤٥٦٧٨٩/")

        extra_year_raw = self._ocr_crop(prepare_name_crop(page_img, boxes["extra_year"], upscale=2.4))
        religion_raw = self._ocr_crop(prepare_name_crop(page_img, boxes["religion"], upscale=2.4))
        marital_raw = self._ocr_crop(prepare_name_crop(page_img, boxes["marital_status"], upscale=2.4))
        blood_raw = self._ocr_crop(
            prepare_name_crop(page_img, boxes["blood_type"], upscale=2.8),
            allowlist="ABOabo+-+",
        )
        job_raw = self._ocr_crop(prepare_name_crop(page_img, boxes["job_before_conscription"], upscale=2.4))

        return {
            "triple_number": triple_val,
            "police_number_hand": clean_police_handwritten_number(police_raw),
            "qualification": clean_qualification(qual_raw),
            "join_date": clean_join_date(date_raw),
            "extra_year": clean_extra_year(extra_year_raw),
            "religion": clean_religion(religion_raw),
            "marital_status": clean_marital_status(marital_raw),
            "blood_type": clean_blood_type(blood_raw),
            "job_before_conscription": clean_job_before_conscription(job_raw),
        }