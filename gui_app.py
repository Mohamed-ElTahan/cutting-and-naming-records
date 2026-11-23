import csv
from datetime import datetime
import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageTk

from config import (
    NAME_BOX_LEFT_PAGE,
    NAME_BOX_RIGHT_PAGE,
    SAVE_DEBUG_BOX_IMAGES,
)
from image_tools import (
    draw_ocr_box_on_page,
    extract_a4_pair,
    prepare_name_crop,
)
from ocr_naming import (
    ArabicNameExtractor,
    get_unique_output_path,
    sanitize_arabic_filename,
)


class ScanSplitterApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Offline A4 Scan Splitter & Arabic Name Tagger")

        # make zoomed
        try:
            self.root.state("zoomed")
        except tk.TclError:
            self.root.attributes("-zoomed", True)

        self.selected_files: list[str] = []
        self.output_dir: str = os.path.abspath("output_a4_pages")
        self.extractor = ArabicNameExtractor()
        self.is_running = False
        self._preview_photo: ImageTk.PhotoImage | None = None

        # سجل المعاينات للتنقل يمين وشمال ومراجعة الـ OCR
        self.review_items: list[dict] = []
        self.review_index: int = -1

        self._build_ui()

    def _build_ui(self):
        pad = {"padx": 14, "pady": 8}

        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(fill="x", **pad)

        self.btn_select = ttk.Button(
            btn_frame, text="Select Input Images", command=self.select_images
        )
        self.btn_select.pack(side="left", padx=(0, 8))

        self.btn_output = ttk.Button(
            btn_frame, text="Change Output Folder", command=self.select_output_dir
        )
        self.btn_output.pack(side="left", padx=(0, 8))

        self.btn_start = ttk.Button(
            btn_frame, text="Start A4 Split & OCR", command=self.start_processing
        )
        self.btn_start.pack(side="right")

        out_frame = ttk.LabelFrame(
            self.root, text="Base Output Directory (A dated subfolder is created per run)"
        )
        out_frame.pack(fill="x", **pad)

        self.lbl_output = ttk.Label(out_frame, text=self.output_dir, wraplength=1400)
        self.lbl_output.pack(anchor="w", padx=10, pady=6)

        mid_frame = ttk.Frame(self.root)
        mid_frame.pack(fill="both", expand=True, **pad)

        left_col = ttk.Frame(mid_frame)
        left_col.pack(side="left", fill="both", expand=True, padx=(0, 10))

        files_frame = ttk.LabelFrame(left_col, text="Selected Input Images (0)")
        files_frame.pack(fill="both", expand=True, pady=(0, 8))
        self.files_frame = files_frame

        self.listbox = tk.Listbox(files_frame, selectmode=tk.EXTENDED, height=8)
        self.listbox.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=8)

        scrollbar = ttk.Scrollbar(files_frame, orient="vertical", command=self.listbox.yview)
        scrollbar.pack(side="right", fill="y", padx=(0, 10), pady=8)
        self.listbox.config(yscrollcommand=scrollbar.set)

        log_frame = ttk.LabelFrame(left_col, text="Activity Log")
        log_frame.pack(fill="both", expand=True)

        self.log_text = tk.Text(log_frame, height=10, state="disabled", wrap="word")
        self.log_text.pack(fill="both", expand=True, padx=8, pady=6)

        preview_frame = ttk.LabelFrame(mid_frame, text="OCR Box Preview", width=420)
        preview_frame.pack(side="right", fill="both")
        preview_frame.pack_propagate(False)

        self.lbl_preview = ttk.Label(
            preview_frame,
            text="الصور ستظهر هنا",
            anchor="center",
            justify="center",
        )
        self.lbl_preview.pack(fill="both", expand=True, padx=10, pady=(10, 4))

        self.lbl_detected_name = ttk.Label(
            preview_frame,
            text="الاسم: —",
            anchor="center",
            justify="center",
            wraplength=390,
            font=("Segoe UI", 12, "bold"),
        )
        self.lbl_detected_name.pack(fill="x", padx=10, pady=(0, 6))

        nav_frame = ttk.Frame(preview_frame)
        nav_frame.pack(fill="x", padx=10, pady=(0, 10))

        self.btn_prev = ttk.Button(
            nav_frame, text="◀ شمال (السابق)", command=self.show_prev_review, state="disabled"
        )
        self.btn_prev.pack(side="left")

        self.lbl_review_counter = ttk.Label(nav_frame, text="0 / 0", anchor="center")
        self.lbl_review_counter.pack(side="left", expand=True)

        self.btn_next = ttk.Button(
            nav_frame, text="يمين (التالي) ▶", command=self.show_next_review, state="disabled"
        )
        self.btn_next.pack(side="right")

        prog_frame = ttk.Frame(self.root)
        prog_frame.pack(fill="x", **pad)

        self.progress = ttk.Progressbar(prog_frame, mode="determinate")
        self.progress.pack(fill="x")

        self.lbl_status = ttk.Label(prog_frame, text="Ready.")
        self.lbl_status.pack(anchor="w", pady=(4, 0))

    def _update_nav_buttons(self):
        total = len(self.review_items)
        if total == 0 or self.review_index < 0:
            self.lbl_review_counter.config(text="0 / 0")
            self.btn_prev.config(state="disabled")
            self.btn_next.config(state="disabled")
            return

        self.lbl_review_counter.config(text=f"{self.review_index + 1} / {total}")
        self.btn_prev.config(state="normal" if self.review_index > 0 else "disabled")
        self.btn_next.config(state="normal" if self.review_index < total - 1 else "disabled")

    def _render_review_item(self, index: int):
        if not (0 <= index < len(self.review_items)):
            return
        self.review_index = index
        item = self.review_items[index]

        thumb = item["image"].copy()
        thumb.thumbnail((310, 370), Image.Resampling.LANCZOS)
        self._preview_photo = ImageTk.PhotoImage(thumb)
        self.lbl_preview.config(image=self._preview_photo, text="")

        ocr_note = item["raw_ocr"] if item["raw_ocr"] else "—"
        self.lbl_detected_name.config(
            text=f"{item['source_label']}\nالاسم: {item['detected_name']}\n(OCR: {ocr_note})"
        )
        self._update_nav_buttons()

    def show_prev_review(self):
        if self.review_index > 0:
            self._render_review_item(self.review_index - 1)

    def show_next_review(self):
        if self.review_index < len(self.review_items) - 1:
            self._render_review_item(self.review_index + 1)

    def append_log(self, msg: str):
        def _update():
            self.log_text.config(state="normal")
            self.log_text.insert("end", msg + "\n")
            self.log_text.see("end")
            self.log_text.config(state="disabled")
        self.root.after(0, _update)

    def set_status(self, text: str):
        self.root.after(0, lambda: self.lbl_status.config(text=text))

    def record_review_item(
        self, boxed_page: Image.Image, source_label: str, detected_name: str, raw_ocr: str
    ):
        entry = {
            "image": boxed_page.copy(),
            "source_label": source_label,
            "detected_name": detected_name,
            "raw_ocr": raw_ocr,
        }

        def _update():
            self.review_items.append(entry)
            self._render_review_item(len(self.review_items) - 1)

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
            self.selected_files = list(files)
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

    def _set_controls_enabled(self, enabled: bool):
        state = "normal" if enabled else "disabled"
        self.btn_select.config(state=state)
        self.btn_output.config(state=state)
        self.btn_start.config(state=state)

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

        self.review_items = []
        self.review_index = -1
        self._update_nav_buttons()

        self.is_running = True
        self._set_controls_enabled(False)
        self.progress["value"] = 0
        self.progress["maximum"] = len(self.selected_files)

        threading.Thread(
            target=self._process_batch,
            args=(run_output_dir,),
            daemon=True,
        ).start()

    def _process_batch(self, run_output_dir: str):
        log_csv_path = os.path.join(run_output_dir, "ocr_review_log.csv")
        debug_dir = os.path.join(run_output_dir, "debug_boxes")
        if SAVE_DEBUG_BOX_IMAGES:
            os.makedirs(debug_dir, exist_ok=True)

        try:
            self.extractor.ensure_loaded(on_status=self.set_status, on_log=self.append_log)

            with open(log_csv_path, "w", newline="", encoding="utf-8-sig") as csvfile:
                writer = csv.writer(csvfile)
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
                            (a4_w, a4_h), right_page, left_page = extract_a4_pair(im)

                            pages = [
                                ("right", right_page, NAME_BOX_RIGHT_PAGE, f"{stem}_right_unnamed"),
                                ("left", left_page, NAME_BOX_LEFT_PAGE, f"{stem}_left_unnamed"),
                            ]

                            for side_label, page_img, norm_box, fallback_name in pages:
                                boxed_page = draw_ocr_box_on_page(page_img, norm_box)
                                crop_img = prepare_name_crop(page_img, norm_box)
                                raw_ocr = self.extractor.read_text(crop_img)
                                clean_name = sanitize_arabic_filename(raw_ocr, fallback_name)
                                out_path = get_unique_output_path(run_output_dir, clean_name, ".jpg")

                                page_img.save(out_path, "JPEG", quality=96, subsampling=0)
                                out_name = os.path.basename(out_path)

                                if SAVE_DEBUG_BOX_IMAGES:
                                    box_save_path = os.path.join(debug_dir, f"{stem}_{side_label}_box.jpg")
                                    boxed_page.save(box_save_path, "JPEG", quality=90)

                                self.record_review_item(
                                    boxed_page,
                                    f"{base_src} ({side_label})",
                                    clean_name,
                                    raw_ocr,
                                )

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
                self._set_controls_enabled(True)
            self.root.after(0, _reset_ui)