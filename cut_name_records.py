import csv
from datetime import datetime
import os
import re
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageDraw, ImageEnhance, ImageOps, ImageTk

import easyocr

A4_RATIO = 210.0 / 297.0  # Portrait A4: width / height (~0.7071)

# إحداثيات المربع (x1, y1, x2, y2) كنسب مئوية من الصفحة بعد القص (0.0 إلى 1.0)
NAME_BOX_RIGHT_PAGE = (0.42, 0.285, 0.92, 0.335)
NAME_BOX_LEFT_PAGE = (0.42, 0.285, 0.92, 0.335)

# إزاحة أفقية لتقليل المسافات الزائدة على الجوانب
RIGHT_PAGE_X_SHIFT = 0.0
LEFT_PAGE_X_SHIFT = 0.02

# نسبة قص الحواف العلوية والسفلية
TOP_BOTTOM_TRIM_RATIO = 0.015

# حفظ صور المربعات للمعاينة والتأكد من الدقة
SAVE_DEBUG_BOX_IMAGES = True

INVALID_FILENAME_CHARS = re.compile(r'[\\/:*?"<>|\r\n\t]+')

# كلمات/بادئات يُفصل ما بعدها بمسافة إذا جاءت متصلة بالكلمة التالية
SPLIT_PREFIXES = (
    "ابو",
    "ابى",
    "عبد",
    "ذو",
    "ذي",
    "بن",
    "بنت",
)
PREFIX_SPLIT_PATTERN = re.compile(
    rf"(?<!\S)({'|'.join(SPLIT_PREFIXES)})(?=\S)"
)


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

    # 4) توحيد أشكال الألف إلى "ا"
    text = re.sub(r"[أإآٱ]", "ا", text)

    # 3) إضافة مسافة بعد "ابو" و "عبد" وما يشبهها إذا كانت ملتصقة
    text = PREFIX_SPLIT_PATTERN.sub(r"\1 ", text)

    # تنظيف المسافات الزائدة قبل تطبيق قواعد نهاية الكلمات
    text = re.sub(r"\s+", " ", text).strip()

    # 1 & 2) تحويل "ي" في نهاية الكلمة إلى "ى" و "ة" في نهاية الكلمة إلى "ه"
    words = text.split(" ")
    normalized_words = []
    for word in words:
        if not word:
            continue
        if word.endswith("ي"):
            word = word[:-1] + "ى"
        elif word.endswith("ة"):
            word = word[:-1] + "ه"
        normalized_words.append(word)

    return " ".join(normalized_words)


def sanitize_arabic_filename(raw_text: str, fallback: str) -> str:
    """Clean OCR output and apply Arabic name normalization rules."""
    if not raw_text:
        return fallback

    text = raw_text.strip()
    text = re.sub(r"^(الاسم|الإسم|الرقم العسكرى|الرقم العسكري)\s*[:：\-]*\s*", "", text)
    text = INVALID_FILENAME_CHARS.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip(" ._-")

    cleaned = "".join(
        ch for ch in text
        if ch.isalnum() or ch.isspace() or ch in ("-", "_")
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ._-")
    cleaned = normalize_arabic_name_style(cleaned)

    if len(cleaned) < 2:
        return fallback
    return cleaned[:120]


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


def rotate_clockwise(img: Image.Image, degrees: int) -> Image.Image:
    """Rotate PIL image clockwise by 0, 90, 180, or 270 degrees."""
    degrees = degrees % 360
    if degrees == 0:
        return img
    return img.rotate(-degrees, expand=True)


def extract_a4_pair(
    im: Image.Image, rotate_deg: int
) -> tuple[tuple[int, int], Image.Image, Image.Image]:
    """
    Split a two-up scan into right and left halves, crop each to exact equal A4
    portrait dimensions while trimming unwanted side/top/bottom margins, and
    apply rotation so text is upright.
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

        cropped = im.crop((x1, y1, x2, y2)).resize((a4_w, a4_h), Image.Resampling.LANCZOS)
        return rotate_clockwise(cropped, rotate_deg)

    right_page = _crop_one_half(half_w, w, RIGHT_PAGE_X_SHIFT)
    left_page = _crop_one_half(0, half_w, LEFT_PAGE_X_SHIFT)

    final_w, final_h = right_page.size
    left_page = left_page.resize((final_w, final_h), Image.Resampling.LANCZOS)

    return (final_w, final_h), right_page, left_page


def box_to_pixels(page_size: tuple[int, int], norm_box: tuple[float, float, float, float]) -> tuple[int, int, int, int]:
    w, h = page_size
    x1 = max(0, min(w - 1, int(w * norm_box[0])))
    y1 = max(0, min(h - 1, int(h * norm_box[1])))
    x2 = max(x1 + 1, min(w, int(w * norm_box[2])))
    y2 = max(y1 + 1, min(h, int(h * norm_box[3])))
    return (x1, y1, x2, y2)


def draw_ocr_box_on_page(page_img: Image.Image, norm_box: tuple[float, float, float, float]) -> Image.Image:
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


def prepare_name_crop(page_img: Image.Image, norm_box: tuple[float, float, float, float]) -> Image.Image:
    """Crop the الاسم region and enhance contrast for OCR."""
    box_px = box_to_pixels(page_img.size, norm_box)
    crop = page_img.crop(box_px).convert("L")
    crop = ImageEnhance.Contrast(crop).enhance(1.7)
    crop = ImageEnhance.Sharpness(crop).enhance(1.5)
    return crop


class ScanSplitterApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Offline A4 Scan Splitter & Arabic Name Tagger")
        self.root.geometry("980x620")
        self.root.minsize(820, 520)

        self.selected_files: list[str] = []
        self.output_dir: str = os.path.abspath("output_a4_pages")
        self.reader: easyocr.Reader | None = None
        self.is_running = False
        self._preview_photo: ImageTk.PhotoImage | None = None

        self._build_ui()

    def _build_ui(self):
        pad = {"padx": 12, "pady": 6}

        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(fill="x", **pad)

        self.btn_select = ttk.Button(
            btn_frame, text="Select Input Images", command=self.select_images
        )
        self.btn_select.pack(side="left", padx=(0, 8))

        self.btn_output = ttk.Button(
            btn_frame, text="Change Output Folder", command=self.select_output_dir
        )
        self.btn_output.pack(side="left", padx=(0, 12))

        ttk.Label(btn_frame, text="Rotate:").pack(side="left", padx=(0, 4))
        self.rotate_var = tk.StringVar(value="0")
        self.cmb_rotate = ttk.Combobox(
            btn_frame,
            textvariable=self.rotate_var,
            values=["0", "90", "180", "270"],
            width=5,
            state="readonly",
        )
        self.cmb_rotate.pack(side="left")

        self.btn_start = ttk.Button(
            btn_frame, text="Start A4 Split & OCR", command=self.start_processing
        )
        self.btn_start.pack(side="right")

        out_frame = ttk.LabelFrame(self.root, text="Base Output Directory (A dated subfolder is created per run)")
        out_frame.pack(fill="x", **pad)

        self.lbl_output = ttk.Label(out_frame, text=self.output_dir, wraplength=920)
        self.lbl_output.pack(anchor="w", padx=10, pady=6)

        mid_frame = ttk.Frame(self.root)
        mid_frame.pack(fill="both", expand=True, **pad)

        left_col = ttk.Frame(mid_frame)
        left_col.pack(side="left", fill="both", expand=True, padx=(0, 8))

        files_frame = ttk.LabelFrame(left_col, text="Selected Input Images (0)")
        files_frame.pack(fill="both", expand=True, pady=(0, 6))
        self.files_frame = files_frame

        self.listbox = tk.Listbox(files_frame, selectmode=tk.EXTENDED, height=6)
        self.listbox.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=8)

        scrollbar = ttk.Scrollbar(files_frame, orient="vertical", command=self.listbox.yview)
        scrollbar.pack(side="right", fill="y", padx=(0, 10), pady=8)
        self.listbox.config(yscrollcommand=scrollbar.set)

        log_frame = ttk.LabelFrame(left_col, text="Activity Log")
        log_frame.pack(fill="both", expand=True)

        self.log_text = tk.Text(log_frame, height=8, state="disabled", wrap="word")
        self.log_text.pack(fill="both", expand=True, padx=8, pady=6)

        preview_frame = ttk.LabelFrame(mid_frame, text="OCR Box Preview", width=330)
        preview_frame.pack(side="right", fill="both")
        preview_frame.pack_propagate(False)

        self.lbl_preview = ttk.Label(
            preview_frame,
            text="الصور ستظهر هنا",
            anchor="center",
            justify="center",
        )
        self.lbl_preview.pack(fill="both", expand=True, padx=8, pady=8)

        prog_frame = ttk.Frame(self.root)
        prog_frame.pack(fill="x", **pad)

        self.progress = ttk.Progressbar(prog_frame, mode="determinate")
        self.progress.pack(fill="x")

        self.lbl_status = ttk.Label(prog_frame, text="Ready.")
        self.lbl_status.pack(anchor="w", pady=(4, 0))

    def append_log(self, msg: str):
        def _update():
            self.log_text.config(state="normal")
            self.log_text.insert("end", msg + "\n")
            self.log_text.see("end")
            self.log_text.config(state="disabled")
        self.root.after(0, _update)

    def set_status(self, text: str):
        self.root.after(0, lambda: self.lbl_status.config(text=text))

    def update_preview(self, boxed_page: Image.Image, caption: str):
        def _update():
            thumb = boxed_page.copy()
            thumb.thumbnail((300, 390), Image.Resampling.LANCZOS)
            self._preview_photo = ImageTk.PhotoImage(thumb)
            self.lbl_preview.config(image=self._preview_photo, text=caption, compound="top")
        self.root.after(0, _update)

    def select_images(self):
        if self.is_running:
            return
        files = filedialog.askopenfilenames(
            title="Select Scanned Images",
            filetypes=[
                ("Image Files", "*.jpg *.jpeg *.png *.tif *.tiff *.bmp *.webp"),
                ("All Files", "*.*"),
            ],
        )
        if files:
            self.selected_files = sorted(list(files))
            self.listbox.delete(0, "end")
            for f in self.selected_files:
                self.listbox.insert("end", f)
            self.files_frame.config(text=f"Selected Input Images ({len(self.selected_files)})")
            self.append_log(f"Selected {len(self.selected_files)} image(s).")

    def select_output_dir(self):
        if self.is_running:
            return
        folder = filedialog.askdirectory(
            title="Select Output Folder",
            initialdir=self.output_dir if os.path.exists(self.output_dir) else os.getcwd(),
        )
        if folder:
            self.output_dir = os.path.abspath(folder)
            self.lbl_output.config(text=self.output_dir)
            self.append_log(f"Base output directory set to: {self.output_dir}")

    def _ensure_reader(self):
        if self.reader is None:
            self.set_status("Loading offline Arabic OCR model...")
            self.append_log("Initializing EasyOCR (ar, en)...")
            self.reader = easyocr.Reader(["ar", "en"], gpu=self._has_cuda())
            self.append_log("OCR model ready.")

    @staticmethod
    def _has_cuda() -> bool:
        try:
            import torch
            return torch.cuda.is_available()
        except Exception:
            return False

    def _ocr_name(self, crop_img: Image.Image) -> str:
        assert self.reader is not None
        import numpy as np
        arr = np.array(crop_img)
        results = self.reader.readtext(arr, detail=0, paragraph=True)
        return " ".join(results).strip()

    def start_processing(self):
        if self.is_running:
            return
        if not self.selected_files:
            messagebox.showwarning("No Images", "Please click 'Select Input Images' first.")
            return

        timestamp_folder = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        run_output_dir = os.path.join(self.output_dir, timestamp_folder)
        os.makedirs(run_output_dir, exist_ok=True)

        self.append_log(f"Created run folder: {run_output_dir}")

        rotate_deg = int(self.rotate_var.get())
        self.is_running = True
        self.btn_select.config(state="disabled")
        self.btn_output.config(state="disabled")
        self.cmb_rotate.config(state="disabled")
        self.btn_start.config(state="disabled")
        self.progress["value"] = 0
        self.progress["maximum"] = len(self.selected_files)

        threading.Thread(
            target=self._process_batch,
            args=(rotate_deg, run_output_dir),
            daemon=True,
        ).start()

    def _process_batch(self, rotate_deg: int, run_output_dir: str):
        log_csv_path = os.path.join(run_output_dir, "ocr_review_log.csv")
        debug_dir = os.path.join(run_output_dir, "debug_boxes")
        if SAVE_DEBUG_BOX_IMAGES:
            os.makedirs(debug_dir, exist_ok=True)

        file_exists = os.path.exists(log_csv_path)

        try:
            self._ensure_reader()

            with open(log_csv_path, "a", newline="", encoding="utf-8-sig") as csvfile:
                writer = csv.writer(csvfile)
                if not file_exists:
                    writer.writerow([
                        "source_file",
                        "side",
                        "output_file",
                        "raw_ocr_text",
                        "a4_dimensions",
                    ])

                total = len(self.selected_files)
                for idx, src_path in enumerate(self.selected_files, start=1):
                    base_src = os.path.basename(src_path)
                    stem = os.path.splitext(base_src)[0]
                    self.set_status(f"Processing {idx}/{total}: {base_src}")

                    try:
                        with Image.open(src_path) as im:
                            (a4_w, a4_h), right_page, left_page = extract_a4_pair(im, rotate_deg)

                            pages = [
                                ("right", right_page, NAME_BOX_RIGHT_PAGE, f"{stem}_right_unnamed"),
                                ("left", left_page, NAME_BOX_LEFT_PAGE, f"{stem}_left_unnamed"),
                            ]

                            for side_label, page_img, norm_box, fallback_name in pages:
                                boxed_page = draw_ocr_box_on_page(page_img, norm_box)
                                crop_img = prepare_name_crop(page_img, norm_box)
                                raw_ocr = self._ocr_name(crop_img)
                                clean_name = sanitize_arabic_filename(raw_ocr, fallback_name)
                                out_path = get_unique_output_path(run_output_dir, clean_name, ".jpg")

                                page_img.save(out_path, "JPEG", quality=96, subsampling=0)
                                out_name = os.path.basename(out_path)

                                if SAVE_DEBUG_BOX_IMAGES:
                                    box_save_path = os.path.join(debug_dir, f"{stem}_{side_label}_box.jpg")
                                    boxed_page.save(box_save_path, "JPEG", quality=90)

                                self.update_preview(boxed_page, f"{base_src} ({side_label})\nOCR: {raw_ocr}")

                                writer.writerow([
                                    base_src,
                                    side_label,
                                    out_name,
                                    raw_ocr,
                                    f"{a4_w}x{a4_h}",
                                ])
                                self.append_log(f"[{base_src} | {side_label}] -> {out_name} (OCR: '{raw_ocr}')")

                    except Exception as item_err:
                        self.append_log(f"ERROR processing {base_src}: {item_err}")

                    self.root.after(0, lambda val=idx: self.progress.configure(value=val))

            self.set_status("Done! Check dated run folder and ocr_review_log.csv.")
            self.append_log(f"Finished batch. Saved in: {run_output_dir}")
            self.root.after(
                0,
                lambda: messagebox.showinfo(
                    "Completed",
                    f"Finished processing {len(self.selected_files)} image(s).\n\nSaved to:\n{run_output_dir}",
                ),
            )

        finally:
            def _reset_ui():
                self.is_running = False
                self.btn_select.config(state="normal")
                self.btn_output.config(state="normal")
                self.cmb_rotate.config(state="readonly")
                self.btn_start.config(state="normal")
            self.root.after(0, _reset_ui)


if __name__ == "__main__":
    root = tk.Tk()
    app = ScanSplitterApp(root)
    root.mainloop()