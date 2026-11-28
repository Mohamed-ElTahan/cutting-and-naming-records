from PIL import Image
import easyocr
import numpy as np


class ArabicOcrEngine:
    """Thread-safe wrapper around EasyOCR for Arabic/English text and digits."""

    def __init__(self):
        self.reader: easyocr.Reader | None = None

    @staticmethod
    def _has_cuda() -> bool:
        try:
            import torch

            return bool(torch.cuda.is_available())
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

    def read_crop(
        self,
        crop_img: Image.Image,
        allowlist: str | None = None,
        mag_ratio: float = 1.4,
    ) -> str:
        if self.reader is None:
            raise RuntimeError("OCR reader is not loaded. Call ensure_loaded() first.")

        arr = np.array(crop_img)
        if arr.size == 0:
            return ""

        kwargs: dict = {
            "detail": 0,
            "paragraph": True,
            "mag_ratio": mag_ratio,
            "contrast_ths": 0.1,
            "adjust_contrast": 0.5,
        }
        if allowlist:
            kwargs["allowlist"] = allowlist

        try:
            results = self.reader.readtext(arr, **kwargs)
        except Exception:
            return ""

        if not results:
            return ""
        return " ".join(str(item) for item in results if item).strip()

    def read_text(self, crop_img: Image.Image) -> str:
        return self.read_crop(crop_img, allowlist=None, mag_ratio=1.4)


# اسم بديل متوافق مع الإصدار السابق
ArabicNameExtractor = ArabicOcrEngine