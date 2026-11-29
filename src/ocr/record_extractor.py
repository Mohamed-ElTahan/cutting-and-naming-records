from PIL import Image

from src.config import FIELD_BOXES_LEFT_PAGE, FIELD_BOXES_RIGHT_PAGE
from src.normalizers import (
    clean_blood_type,
    clean_extra_year,
    clean_job_before_conscription,
    clean_join_date,
    clean_marital_status,
    clean_police_handwritten_number,
    clean_qualification,
    clean_religion,
    clean_triple_number,
    digits_only,
)
from src.ocr.engine import ArabicOcrEngine
from src.vision.crop_preprocessor import prepare_crop_for_field


class RecordFieldsExtractor:
    """Extracts all record fields and their raw OCR outputs from A4 pages."""

    def __init__(self, reader_or_engine):
        if isinstance(reader_or_engine, ArabicOcrEngine):
            self.engine = reader_or_engine
        else:
            engine = ArabicOcrEngine()
            engine.reader = reader_or_engine
            self.engine = engine

    @property
    def reader(self):
        return self.engine.reader

    def _extract_triple_parts(
        self, page_img: Image.Image, triple_box: tuple[float, float, float, float]
    ) -> tuple[str, str]:
        full_crop = prepare_crop_for_field(
            page_img,
            triple_box,
            upscale=3.2,
            contrast=1.35,
            sharpness=1.2,
            pad_ratio=0.02,
        )
        full_raw = self.engine.read_crop(
            full_crop,
            allowlist="0123456789٠١٢٣٤٥٦٧٨٩/ -",
            mag_ratio=1.6,
        )
        full_val = clean_triple_number(full_raw)
        if len(full_val.split(" / ")) == 3:
            return full_val, full_raw

        x1, y1, x2, y2 = triple_box
        span_w = x2 - x1
        sub_w = span_w / 3.0
        parts: list[str] = []
        raw_parts: list[str] = []

        # قراءة الأجزاء من اليسار لليمين بالتسلسل الطبيعي للرقم (سنة / مركز / مسلسل)
        for i in (0, 1, 2):
            sub_box = (x1 + i * sub_w, y1, x1 + (i + 1) * sub_w, y2)
            crop = prepare_crop_for_field(
                page_img,
                sub_box,
                upscale=3.5,
                contrast=1.35,
                sharpness=1.15,
                pad_ratio=0.02,
            )
            txt = self.engine.read_crop(
                crop,
                allowlist="0123456789٠١٢٣٤٥٦٧٨٩",
                mag_ratio=1.6,
            )
            if txt:
                raw_parts.append(f"[{i}]: {txt}")
            num_digits = digits_only(txt)
            if num_digits:
                parts.append(num_digits)

        combined_raw = " | ".join(raw_parts) if raw_parts else full_raw
        if parts:
            return " / ".join(parts), combined_raw
        return full_val, combined_raw

    def extract_fields_with_raw(
        self, page_img: Image.Image, side_label: str
    ) -> tuple[dict[str, str], dict[str, str]]:
        boxes = FIELD_BOXES_RIGHT_PAGE if side_label == "right" else FIELD_BOXES_LEFT_PAGE

        triple_val, triple_raw = self._extract_triple_parts(page_img, boxes["triple_number"])

        police_raw = self.engine.read_crop(
            prepare_crop_for_field(
                page_img,
                boxes["police_number_hand"],
                upscale=3.5,
                contrast=1.35,
                sharpness=1.15,
                pad_ratio=0.02,
            ),
            allowlist="0123456789٠١٢٣٤٥٦٧٨٩",
            mag_ratio=1.6,
        )

        qual_raw = self.engine.read_crop(
            prepare_crop_for_field(
                page_img,
                boxes["qualification"],
                upscale=2.4,
                contrast=1.7,
                sharpness=1.4,
            )
        )

        date_raw = self.engine.read_crop(
            prepare_crop_for_field(
                page_img,
                boxes["join_date"],
                upscale=3.2,
                contrast=1.4,
                sharpness=1.2,
                pad_ratio=0.02,
            ),
            allowlist="0123456789٠١٢٣٤٥٦٧٨٩/",
            mag_ratio=1.6,
        )

        extra_year_raw = self.engine.read_crop(
            prepare_crop_for_field(
                page_img,
                boxes["extra_year"],
                upscale=2.4,
                contrast=1.7,
                sharpness=1.4,
            )
        )

        religion_raw = self.engine.read_crop(
            prepare_crop_for_field(
                page_img,
                boxes["religion"],
                upscale=2.4,
                contrast=1.7,
                sharpness=1.4,
            )
        )

        marital_raw = self.engine.read_crop(
            prepare_crop_for_field(
                page_img,
                boxes["marital_status"],
                upscale=2.4,
                contrast=1.7,
                sharpness=1.4,
            )
        )

        blood_raw = self.engine.read_crop(
            prepare_crop_for_field(
                page_img,
                boxes["blood_type"],
                upscale=3.0,
                contrast=1.5,
                sharpness=1.25,
            ),
            allowlist="ABOabo+-",
            mag_ratio=1.6,
        )

        job_raw = self.engine.read_crop(
            prepare_crop_for_field(
                page_img,
                boxes["job_before_conscription"],
                upscale=2.4,
                contrast=1.7,
                sharpness=1.4,
            )
        )

        raw_fields = {
            "triple_number": triple_raw,
            "police_number_hand": police_raw,
            "qualification": qual_raw,
            "join_date": date_raw,
            "extra_year": extra_year_raw,
            "religion": religion_raw,
            "marital_status": marital_raw,
            "blood_type": blood_raw,
            "job_before_conscription": job_raw,
        }

        cleaned_fields = {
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

        return cleaned_fields, raw_fields

    def extract_fields(self, page_img: Image.Image, side_label: str) -> dict[str, str]:
        cleaned_fields, _ = self.extract_fields_with_raw(page_img, side_label)
        return cleaned_fields