from datetime import datetime
import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageTk

from src.config import (
    FIELD_BOXES_LEFT_PAGE,
    FIELD_BOXES_RIGHT_PAGE,
    NAME_BOX_LEFT_PAGE,
    NAME_BOX_RIGHT_PAGE,
    SAVE_DEBUG_BOX_IMAGES,
)
from src.normalizers import (
    clean_record_name,
    get_unique_output_path,
    sanitize_arabic_filename,
)
from src.ocr import ArabicOcrEngine, RecordFieldsExtractor
from src.storage import ReviewCsvLogger
from src.ui.edit_dialog import EditRecordDialog
from src.vision import draw_ocr_box_on_page, extract_a4_pair, prepare_name_crop

TABLE_COLUMNS = (
    "job_before",
    "blood_type",
    "marital_status",
    "religion",
    "extra_year",
    "join_date",
    "qualification",
    "police_no",
    "triple_no",
    "name",
)

TABLE_COLUMN_DEFS = [
    ("job_before", "المهنة قبل التجنيد", 150, "e"),
    ("blood_type", "فصيلة الدم", 90, "center"),
    ("marital_status", "الحالة الاجتماعية", 120, "center"),
    ("religion", "الديانة", 90, "center"),
    ("extra_year", "سنة زيادة / بدون", 120, "center"),
    ("join_date", "تاريخ الالتحاق", 115, "center"),
    ("qualification", "المؤهل", 110, "center"),
    ("police_no", "رقم الشرطة", 100, "center"),
    ("triple_no", "الرقم الثلاثى", 115, "center"),
    ("name", "الاسم", 200, "e"),
]


class ScanSplitterApp:
    """Main Tkinter application for A4 record splitting, OCR extraction, and review."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("قص و تسمية السجلات العسكرية")

        try:
            self.root.state("zoomed")
        except tk.TclError:
            try:
                self.root.attributes("-zoomed", True)
            except tk.TclError:
                pass

        self.selected_files: list[str] = []
        self.output_dir: str = os.path.abspath("output_a4_pages")
        self.run_output_dir: str | None = None
        self.csv_logger: ReviewCsvLogger | None = None
        self.extractor = ArabicOcrEngine()
        self.is_running = False
        self._preview_photo: ImageTk.PhotoImage | None = None
        self.show_raw_preview: bool = False

        self.review_items: list[dict] = []
        self.review_index: int = -1

        self._build_ui()

    def _scroll_table_right(self):
        self.root.after_idle(lambda: self.tree_fields.xview_moveto(1.0))

    def _build_ui(self):
        pad = {"padx": 14, "pady": 6}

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
        self.lbl_output.pack(anchor="w", padx=10, pady=4)

        mid_frame = ttk.Frame(self.root)
        mid_frame.pack(fill="both", expand=True, **pad)

        preview_frame = ttk.LabelFrame(mid_frame, text="OCR Box Preview", width=410)
        preview_frame.pack(side="right", fill="y")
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
            text="—",
            anchor="center",
            justify="center",
            wraplength=380,
            font=("Segoe UI", 13, "bold"),
        )
        self.lbl_detected_name.pack(fill="x", padx=10, pady=(0, 8))

        nav_frame = ttk.Frame(preview_frame)
        nav_frame.pack(fill="x", padx=10, pady=(0, 6))

        self.btn_prev = ttk.Button(
            nav_frame, text="◀ السابق", command=self.show_prev_review, state="disabled"
        )
        self.btn_prev.pack(side="left")

        self.lbl_review_counter = ttk.Label(nav_frame, text="0 / 0", anchor="center")
        self.lbl_review_counter.pack(side="left", expand=True)

        self.btn_next = ttk.Button(
            nav_frame, text="التالى ▶", command=self.show_next_review, state="disabled"
        )
        self.btn_next.pack(side="right")

        mode_frame = ttk.Frame(preview_frame)
        mode_frame.pack(fill="x", padx=10, pady=(0, 10))

        self.btn_toggle_raw = ttk.Button(
            mode_frame,
            text="عرض Raw OCR على الصورة",
            command=self.toggle_preview_mode,
            state="disabled",
        )
        self.btn_toggle_raw.pack(fill="x")

        left_col = ttk.Frame(mid_frame)
        left_col.pack(side="left", fill="both", expand=True, padx=(0, 10))

        files_frame = ttk.LabelFrame(left_col, text="Selected Input Images (0)")
        files_frame.pack(fill="x", pady=(0, 6))
        self.files_frame = files_frame

        self.listbox = tk.Listbox(files_frame, selectmode=tk.EXTENDED, height=3)
        self.listbox.pack(side="left", fill="x", expand=True, padx=(10, 0), pady=4)

        scrollbar = ttk.Scrollbar(files_frame, orient="vertical", command=self.listbox.yview)
        scrollbar.pack(side="right", fill="y", padx=(0, 10), pady=4)
        self.listbox.config(yscrollcommand=scrollbar.set)

        extracted_frame = ttk.LabelFrame(
            left_col, text="البيانات المستخرجة لكل صورة (اضغط مرتين على أي صف للتعديل)"
        )
        extracted_frame.pack(fill="both", expand=True, pady=(0, 6))

        self.tree_fields = ttk.Treeview(
            extracted_frame,
            columns=TABLE_COLUMNS,
            show="headings",
            height=7,
        )

        for col_id, heading_text, width_px, align in TABLE_COLUMN_DEFS:
            self.tree_fields.heading(col_id, text=heading_text)
            self.tree_fields.column(
                col_id, width=width_px, minwidth=80, stretch=False, anchor=align
            )

        self.tree_fields.bind("<Double-1>", self._on_tree_double_click)

        tree_scroll_y = ttk.Scrollbar(
            extracted_frame, orient="vertical", command=self.tree_fields.yview
        )
        tree_scroll_x = ttk.Scrollbar(
            extracted_frame, orient="horizontal", command=self.tree_fields.xview
        )
        self.tree_fields.configure(
            yscrollcommand=tree_scroll_y.set, xscrollcommand=tree_scroll_x.set
        )

        self.tree_fields.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=(6, 0))
        tree_scroll_y.grid(row=0, column=1, sticky="ns", padx=(0, 8), pady=(6, 0))
        tree_scroll_x.grid(row=1, column=0, sticky="ew", padx=(8, 0), pady=(0, 6))

        extracted_frame.rowconfigure(0, weight=1)
        extracted_frame.columnconfigure(0, weight=1)

        self.tree_fields.bind("<Configure>", lambda _e: self._scroll_table_right())
        self._scroll_table_right()

        log_frame = ttk.LabelFrame(left_col, text="Activity Log")
        log_frame.pack(fill="x")

        self.log_text = tk.Text(log_frame, height=3, state="disabled", wrap="word")
        self.log_text.pack(fill="x", expand=True, padx=8, pady=4)

        prog_frame = ttk.Frame(self.root)
        prog_frame.pack(fill="x", **pad)

        self.progress = ttk.Progressbar(prog_frame, mode="determinate")
        self.progress.pack(fill="x")

        self.lbl_status = ttk.Label(prog_frame, text="Ready.")
        self.lbl_status.pack(anchor="w", pady=(4, 0))

    @staticmethod
    def _row_values_from_entry(entry: dict) -> tuple[str, ...]:
        f = entry.get("fields") or {}
        return (
            f.get("job_before_conscription") or "—",
            f.get("blood_type") or "—",
            f.get("marital_status") or "—",
            f.get("religion") or "—",
            f.get("extra_year") or "—",
            f.get("join_date") or "—",
            f.get("qualification") or "—",
            f.get("police_number_hand") or "—",
            f.get("triple_number") or "—",
            entry.get("detected_name") or "—",
        )

    def _on_tree_double_click(self, _event):
        if self.is_running:
            return
        selected = self.tree_fields.selection()
        if not selected:
            return
        tree_id = selected[0]
        row_index = self.tree_fields.index(tree_id)
        if not (0 <= row_index < len(self.review_items)):
            return

        entry = self.review_items[row_index]

        def _handle_saved(updated_entry: dict, new_output_file: str, new_name: str):
            self.tree_fields.item(
                tree_id, values=self._row_values_from_entry(updated_entry)
            )
            if self.csv_logger is not None:
                self.csv_logger.rewrite_entries(self.review_items)
            if self.review_index == row_index:
                self._render_review_item(row_index)
            self.append_log(f"Updated record -> {new_output_file} ({new_name})")

        EditRecordDialog(
            parent=self.root,
            entry=entry,
            run_output_dir=self.run_output_dir,
            on_saved=_handle_saved,
        )

    def _update_nav_buttons(self):
        total = len(self.review_items)
        if total == 0 or self.review_index < 0:
            self.lbl_review_counter.config(text="0 / 0")
            self.btn_prev.config(state="disabled")
            self.btn_next.config(state="disabled")
            self.btn_toggle_raw.config(state="disabled")
            return

        self.lbl_review_counter.config(text=f"{self.review_index + 1} / {total}")
        self.btn_prev.config(state="normal" if self.review_index > 0 else "disabled")
        self.btn_next.config(state="normal" if self.review_index < total - 1 else "disabled")
        self.btn_toggle_raw.config(state="normal")

    def toggle_preview_mode(self):
        if not (0 <= self.review_index < len(self.review_items)):
            return
        self.show_raw_preview = not self.show_raw_preview
        self.btn_toggle_raw.config(
            text="عرض البيانات بعد التنظيف"
            if self.show_raw_preview
            else "عرض Raw OCR على الصورة"
        )
        self._render_review_item(self.review_index)

    def _render_review_item(self, index: int):
        if not (0 <= index < len(self.review_items)):
            return
        self.review_index = index
        item = self.review_items[index]

        # استخدام الصورة المصغرة الجاهزة في الرام لتوفير الذاكرة بشكل كامل
        thumb = (
            item.get("raw_thumb")
            if self.show_raw_preview and item.get("raw_thumb") is not None
            else item.get("thumb")
        )
        if thumb is not None:
            self._preview_photo = ImageTk.PhotoImage(thumb)
            self.lbl_preview.config(image=self._preview_photo, text="")

        active_label = item["raw_ocr"] if self.show_raw_preview else item["detected_name"]
        self.lbl_detected_name.config(text=active_label or "—")
        self._update_nav_buttons()

    def show_prev_review(self):
        if self.review_index > 0:
            self._render_review_item(self.review_index - 1)

    def show_next_review(self):
        if self.review_index < len(self.review_items) - 1:
            self._render_review_item(self.review_index + 1)

    def append_extracted_row(self, row_values: tuple[str, ...]):
        def _update():
            self.tree_fields.insert("", "end", values=row_values)
            children = self.tree_fields.get_children()
            if children:
                self.tree_fields.see(children[-1])
            self._scroll_table_right()

        self.root.after(0, _update)

    def append_log(self, msg: str):
        def _update():
            self.log_text.config(state="normal")
            self.log_text.insert("end", msg + "\n")
            self.log_text.see("end")
            self.log_text.config(state="disabled")

        self.root.after(0, _update)

    def set_status(self, text: str):
        self.root.after(0, lambda: self.lbl_status.config(text=text))

    def record_review_item(self, entry: dict):
        # حفظ صور مصغرة خفيفة جداً في الذاكرة لمنع تسريب الرام (Memory Leak)
        def _make_thumb(img):
            if img is None:
                return None
            t = img.copy()
            t.thumbnail((310, 390), Image.Resampling.LANCZOS)
            return t

        stored = {
            **entry,
            "thumb": _make_thumb(entry.get("image")),
            "raw_thumb": _make_thumb(entry.get("raw_image")),
        }
        # تفريغ مراجع الصور الأصلية الكبيرة من القاموس المخزن في الرام
        stored.pop("image", None)
        stored.pop("raw_image", None)

        def _update():
            self.review_items.append(stored)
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
            self.files_frame.config(
                text=f"Selected Input Images ({len(self.selected_files)})"
            )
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
        self.run_output_dir = run_output_dir

        log_csv_path = os.path.join(run_output_dir, "ocr_review_log.csv")
        self.csv_logger = ReviewCsvLogger(log_csv_path)
        self.csv_logger.initialize()
        self.append_log(f"Created run folder: {run_output_dir}")

        self.review_items = []
        self.review_index = -1
        self.show_raw_preview = False
        self.btn_toggle_raw.config(text="عرض Raw OCR على الصورة")
        self._update_nav_buttons()
        for row_id in self.tree_fields.get_children():
            self.tree_fields.delete(row_id)

        self.is_running = True
        self._set_controls_enabled(False)
        self.progress["value"] = 0
        self.progress["maximum"] = len(self.selected_files)

        threading.Thread(
            target=self._process_batch,
            args=(run_output_dir,),
            daemon=True,
        ).start()

    def _save_debug_images(
        self,
        debug_dir: str,
        stem: str,
        side_label: str,
        clean_name: str,
        fields: dict[str, str],
        boxed_page: Image.Image,
        raw_boxed_page: Image.Image,
    ):
        debug_parts = [
            clean_name,
            fields["join_date"].replace("/", "-") if fields.get("join_date") else "no_date",
            fields["triple_number"].replace(" / ", "-")
            if fields.get("triple_number")
            else "no_triple",
            fields.get("police_number_hand") or "no_police",
        ]
        debug_base = sanitize_arabic_filename(
            " - ".join(debug_parts), f"{stem}_{side_label}_box"
        )
        box_save_path = get_unique_output_path(debug_dir, debug_base, ".jpg")
        boxed_page.save(box_save_path, "JPEG", quality=90)

        raw_box_save_path = get_unique_output_path(debug_dir, f"{debug_base}_raw", ".jpg")
        raw_boxed_page.save(raw_box_save_path, "JPEG", quality=90)

    def _process_batch(self, run_output_dir: str):
        assert self.csv_logger is not None
        debug_dir = os.path.join(run_output_dir, "debug_boxes")
        if SAVE_DEBUG_BOX_IMAGES:
            os.makedirs(debug_dir, exist_ok=True)

        try:
            self.extractor.ensure_loaded(
                on_status=self.set_status, on_log=self.append_log
            )
            fields_extractor = RecordFieldsExtractor(self.extractor)

            total = len(self.selected_files)
            for idx, src_path in enumerate(self.selected_files, start=1):
                base_src = os.path.basename(src_path)
                stem = os.path.splitext(base_src)[0]
                self.set_status(f"Processing {idx}/{total}: {base_src}")

                try:
                    with Image.open(src_path) as im:
                        (a4_w, a4_h), right_page, left_page = extract_a4_pair(im)

                        pages = [
                            (
                                "right",
                                right_page,
                                NAME_BOX_RIGHT_PAGE,
                                FIELD_BOXES_RIGHT_PAGE,
                                f"{stem}_right_unnamed",
                            ),
                            (
                                "left",
                                left_page,
                                NAME_BOX_LEFT_PAGE,
                                FIELD_BOXES_LEFT_PAGE,
                                f"{stem}_left_unnamed",
                            ),
                        ]

                        for (
                            side_label,
                            page_img,
                            name_box,
                            extra_boxes,
                            fallback_name,
                        ) in pages:
                            crop_img = prepare_name_crop(page_img, name_box, upscale=2.0)
                            raw_ocr = self.extractor.read_text(crop_img)
                            clean_name = clean_record_name(raw_ocr, fallback_name)
                            out_path = get_unique_output_path(
                                run_output_dir, clean_name, ".jpg"
                            )

                            fields, raw_fields = fields_extractor.extract_fields_with_raw(
                                page_img, side_label
                            )
                            boxed_page = draw_ocr_box_on_page(
                                page_img,
                                name_box,
                                extra_boxes,
                                name_label=clean_name,
                                field_labels=fields,
                            )
                            raw_boxed_page = draw_ocr_box_on_page(
                                page_img,
                                name_box,
                                extra_boxes,
                                name_label=raw_ocr,
                                field_labels=raw_fields,
                            )

                            page_img.save(out_path, "JPEG", quality=96, subsampling=0)
                            out_name = os.path.basename(out_path)
                            dims = f"{a4_w}x{a4_h}"

                            if SAVE_DEBUG_BOX_IMAGES:
                                self._save_debug_images(
                                    debug_dir=debug_dir,
                                    stem=stem,
                                    side_label=side_label,
                                    clean_name=clean_name,
                                    fields=fields,
                                    boxed_page=boxed_page,
                                    raw_boxed_page=raw_boxed_page,
                                )

                            entry_data = {
                                "image": boxed_page,
                                "raw_image": raw_boxed_page,
                                "source_file": base_src,
                                "side_label": side_label,
                                "source_label": f"{base_src} ({side_label})",
                                "output_file": out_name,
                                "output_path": out_path,
                                "dimensions": dims,
                                "detected_name": clean_name,
                                "raw_ocr": raw_ocr,
                                "raw_fields": raw_fields,
                                "fields": fields,
                            }
                            self.record_review_item(entry_data)
                            self.append_extracted_row(
                                self._row_values_from_entry(entry_data)
                            )
                            self.csv_logger.append_entry(entry_data)

                            raw_summary = " | ".join(
                                f"{k}: '{v}'"
                                for k, v in [("name", raw_ocr), *raw_fields.items()]
                            )
                            self.append_log(
                                f"[{base_src} | {side_label}] -> {out_name}"
                            )
                            self.append_log(
                                f"RAW [{base_src} | {side_label}] -> {raw_summary}"
                            )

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