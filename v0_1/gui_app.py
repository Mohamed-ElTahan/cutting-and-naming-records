import csv
from datetime import datetime
import os
import re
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
from ocr_fields import (
    EXTRA_YEAR_CHOICES,
    FIELD_BOXES_LEFT_PAGE,
    FIELD_BOXES_RIGHT_PAGE,
    MARITAL_STATUS_CHOICES,
    QUALIFICATION_CHOICES,
    RELIGION_CHOICES,
    RecordFieldsExtractor,
    clean_blood_type,
    clean_extra_year,
    clean_job_before_conscription,
    clean_join_date,
    clean_marital_status,
    clean_qualification,
    clean_religion,
    clean_triple_number,
)
from ocr_naming import (
    ArabicNameExtractor,
    get_unique_output_path,
    sanitize_arabic_filename,
)

CSV_HEADERS = [
    "source_file",
    "side",
    "output_file",
    "raw_ocr_text",
    "name",
    "triple_number",
    "police_number_hand",
    "qualification",
    "join_date",
    "extra_year",
    "religion",
    "marital_status",
    "blood_type",
    "job_before_conscription",
    "a4_dimensions",
]


def _digits_only(val: str) -> str:
    return "".join(re.findall(r"\d+", val or ""))


def _clean_name_strict(raw_text: str, fallback: str) -> str:
    cleaned_raw = re.sub(
        r"^(?:الاسم|الإسم|الرقم\s*العسكر[ىي]|رقم\s*الشرطة|م\s+|ن\s+|ح\s+)\s*[:：\-]*\s*",
        "",
        (raw_text or "").strip(),
    )
    name = sanitize_arabic_filename(cleaned_raw, fallback)
    name = re.sub(r"^(?:م|ن|ح)\s+(?=\S)", "", name).strip()
    return name if len(name) >= 2 else fallback


class ScanSplitterApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("قص و تسمية السجلات العسكرية")

        # make zoomed
        try:
            self.root.state("zoomed")
        except tk.TclError:
            self.root.attributes("-zoomed", True)

        self.selected_files: list[str] = []
        self.output_dir: str = os.path.abspath("output_a4_pages")
        self.run_output_dir: str | None = None
        self.log_csv_path: str | None = None
        self.extractor = ArabicNameExtractor()
        self.is_running = False
        self._preview_photo: ImageTk.PhotoImage | None = None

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

        # منطقة الوسط: يسار (ملفات + جدول scrollable + لوج) ويمين (معاينة ثابتة ظاهرة دائماً)
        mid_frame = ttk.Frame(self.root)
        mid_frame.pack(fill="both", expand=True, **pad)

        # عمود المعاينة الثابت في اليمين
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

        # الاسم فقط تحت الصورة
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
        nav_frame.pack(fill="x", padx=10, pady=(0, 10))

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

        # العمود الأيسر: يأخذ المساحة المتبقية ويتحكم في عرض الجدول ليبقى scrollable
        left_col = ttk.Frame(mid_frame)
        left_col.pack(side="left", fill="both", expand=True, padx=(0, 10))

        # 1) مصغّر: Selected Input Images
        files_frame = ttk.LabelFrame(left_col, text="Selected Input Images (0)")
        files_frame.pack(fill="x", pady=(0, 6))
        self.files_frame = files_frame

        self.listbox = tk.Listbox(files_frame, selectmode=tk.EXTENDED, height=3)
        self.listbox.pack(side="left", fill="x", expand=True, padx=(10, 0), pady=4)

        scrollbar = ttk.Scrollbar(files_frame, orient="vertical", command=self.listbox.yview)
        scrollbar.pack(side="right", fill="y", padx=(0, 10), pady=4)
        self.listbox.config(yscrollcommand=scrollbar.set)

        # 2) جدول البيانات المستخرجة من اليمين للشمال وقابل للتمرير أفقياً ورأسياً
        extracted_frame = ttk.LabelFrame(
            left_col, text="البيانات المستخرجة لكل صورة (اضغط مرتين على أي صف للتعديل)"
        )
        extracted_frame.pack(fill="both", expand=True, pady=(0, 6))

        columns = (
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
        self.tree_fields = ttk.Treeview(
            extracted_frame,
            columns=columns,
            show="headings",
            height=7,
        )

        col_defs = [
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
        for col_id, heading_text, width_px, align in col_defs:
            self.tree_fields.heading(col_id, text=heading_text)
            self.tree_fields.column(col_id, width=width_px, minwidth=80, stretch=False, anchor=align)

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

        # بدء التمرير الأفقي من أقصى اليمين عند فتح التطبيق أو تغيير حجم الجدول
        self.tree_fields.bind("<Configure>", lambda _e: self._scroll_table_right())
        self._scroll_table_right()

        # 3) مصغّر: Activity Log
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

    def _row_values_from_entry(self, entry: dict) -> tuple[str, ...]:
        f = entry["fields"]
        return (
            f["job_before_conscription"] or "—",
            f["blood_type"] or "—",
            f["marital_status"] or "—",
            f["religion"] or "—",
            f["extra_year"] or "—",
            f["join_date"] or "—",
            f["qualification"] or "—",
            f["police_number_hand"] or "—",
            f["triple_number"] or "—",
            entry["detected_name"] or "—",
        )

    def _csv_row_from_entry(self, entry: dict) -> list[str]:
        f = entry["fields"]
        return [
            entry["source_file"],
            entry["side_label"],
            entry["output_file"],
            entry["raw_ocr"],
            entry["detected_name"],
            f["triple_number"],
            f["police_number_hand"],
            f["qualification"],
            f["join_date"],
            f["extra_year"],
            f["religion"],
            f["marital_status"],
            f["blood_type"],
            f["job_before_conscription"],
            entry["dimensions"],
        ]

    def _rewrite_log_csv(self):
        if not self.log_csv_path or not self.review_items:
            return
        with open(self.log_csv_path, "w", newline="", encoding="utf-8-sig") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(CSV_HEADERS)
            for entry in self.review_items:
                writer.writerow(self._csv_row_from_entry(entry))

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
        fields = entry["fields"]

        win = tk.Toplevel(self.root)
        win.title("تعديل البيانات المستخرجة")
        win.geometry("450x440")
        win.transient(self.root)
        win.grab_set()

        vars_map = {
            "name": tk.StringVar(value=entry["detected_name"]),
            "triple_number": tk.StringVar(value=fields["triple_number"]),
            "police_number_hand": tk.StringVar(value=fields["police_number_hand"]),
            "qualification": tk.StringVar(
                value=fields["qualification"] if fields["qualification"] in QUALIFICATION_CHOICES else "عالى"
            ),
            "join_date": tk.StringVar(value=fields["join_date"]),
            "extra_year": tk.StringVar(
                value=fields["extra_year"] if fields["extra_year"] in EXTRA_YEAR_CHOICES else "بدون"
            ),
            "religion": tk.StringVar(
                value=fields["religion"] if fields["religion"] in RELIGION_CHOICES else "مسلم"
            ),
            "marital_status": tk.StringVar(
                value=fields["marital_status"] if fields["marital_status"] in MARITAL_STATUS_CHOICES else "اعزب"
            ),
            "blood_type": tk.StringVar(value=fields["blood_type"]),
            "job_before_conscription": tk.StringVar(value=fields["job_before_conscription"]),
        }

        labels = [
            ("الاسم", "name", None),
            ("الرقم الثلاثى", "triple_number", None),
            ("رقم الشرطة", "police_number_hand", None),
            ("المؤهل", "qualification", QUALIFICATION_CHOICES),
            ("تاريخ الالتحاق", "join_date", None),
            ("سنة زيادة / بدون", "extra_year", EXTRA_YEAR_CHOICES),
            ("الديانة", "religion", RELIGION_CHOICES),
            ("الحالة الاجتماعية", "marital_status", MARITAL_STATUS_CHOICES),
            ("فصيلة الدم", "blood_type", None),
            ("المهنة قبل التجنيد", "job_before_conscription", None),
        ]

        form = ttk.Frame(win, padding=14)
        form.pack(fill="both", expand=True)

        for r_idx, (lbl_text, key, choices) in enumerate(labels):
            ttk.Label(form, text=lbl_text).grid(row=r_idx, column=0, sticky="w", pady=4)
            if choices is not None:
                combo = ttk.Combobox(
                    form,
                    textvariable=vars_map[key],
                    values=list(choices),
                    state="readonly",
                    width=28,
                )
                combo.grid(row=r_idx, column=1, sticky="ew", padx=(10, 0), pady=4)
            else:
                ent = ttk.Entry(form, textvariable=vars_map[key], width=31)
                ent.grid(row=r_idx, column=1, sticky="ew", padx=(10, 0), pady=4)

        form.columnconfigure(1, weight=1)

        def _save_changes():
            new_name = _clean_name_strict(vars_map["name"].get(), entry["detected_name"])
            new_fields = {
                "triple_number": clean_triple_number(vars_map["triple_number"].get()),
                "police_number_hand": _digits_only(vars_map["police_number_hand"].get()),
                "qualification": clean_qualification(vars_map["qualification"].get()),
                "join_date": clean_join_date(vars_map["join_date"].get()),
                "extra_year": clean_extra_year(vars_map["extra_year"].get()),
                "religion": clean_religion(vars_map["religion"].get()),
                "marital_status": clean_marital_status(vars_map["marital_status"].get()),
                "blood_type": clean_blood_type(vars_map["blood_type"].get()),
                "job_before_conscription": clean_job_before_conscription(
                    vars_map["job_before_conscription"].get()
                ),
            }

            old_path = entry["output_path"]
            new_output_file = entry["output_file"]
            if new_name != entry["detected_name"] and self.run_output_dir and os.path.exists(old_path):
                ext = os.path.splitext(old_path)[1] or ".jpg"
                target_path = os.path.join(self.run_output_dir, f"{new_name}{ext}")
                if target_path != old_path:
                    if os.path.exists(target_path):
                        target_path = get_unique_output_path(self.run_output_dir, new_name, ext)
                    os.replace(old_path, target_path)
                    entry["output_path"] = target_path
                    new_output_file = os.path.basename(target_path)
                    entry["output_file"] = new_output_file

            entry["detected_name"] = new_name
            entry["fields"] = new_fields

            self.tree_fields.item(tree_id, values=self._row_values_from_entry(entry))
            self._rewrite_log_csv()
            if self.review_index == row_index:
                self._render_review_item(row_index)
            self.append_log(f"Updated record -> {new_output_file} ({new_name})")
            win.destroy()

        btn_row = ttk.Frame(form)
        btn_row.grid(row=len(labels), column=0, columnspan=2, pady=(12, 0))
        ttk.Button(btn_row, text="حفظ التعديل", command=_save_changes).pack(side="left", padx=6)
        ttk.Button(btn_row, text="إلغاء", command=win.destroy).pack(side="left", padx=6)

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
        thumb.thumbnail((310, 390), Image.Resampling.LANCZOS)
        self._preview_photo = ImageTk.PhotoImage(thumb)
        self.lbl_preview.config(image=self._preview_photo, text="")

        self.lbl_detected_name.config(text=item["detected_name"] or "—")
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

    def record_review_item(
        self,
        boxed_page: Image.Image,
        source_file: str,
        side_label: str,
        output_file: str,
        output_path: str,
        dimensions: str,
        detected_name: str,
        raw_ocr: str,
        fields: dict[str, str],
    ):
        entry = {
            "image": boxed_page.copy(),
            "source_file": source_file,
            "side_label": side_label,
            "source_label": f"{source_file} ({side_label})",
            "output_file": output_file,
            "output_path": output_path,
            "dimensions": dimensions,
            "detected_name": detected_name,
            "raw_ocr": raw_ocr,
            "fields": fields,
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
        self.run_output_dir = run_output_dir
        self.log_csv_path = os.path.join(run_output_dir, "ocr_review_log.csv")
        self.append_log(f"Created run folder: {run_output_dir}")

        self.review_items = []
        self.review_index = -1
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

    def _process_batch(self, run_output_dir: str):
        assert self.log_csv_path is not None
        debug_dir = os.path.join(run_output_dir, "debug_boxes")
        if SAVE_DEBUG_BOX_IMAGES:
            os.makedirs(debug_dir, exist_ok=True)

        try:
            self.extractor.ensure_loaded(on_status=self.set_status, on_log=self.append_log)
            fields_extractor = RecordFieldsExtractor(self.extractor.reader)

            with open(self.log_csv_path, "w", newline="", encoding="utf-8-sig") as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(CSV_HEADERS)

                total = len(self.selected_files)
                for idx, src_path in enumerate(self.selected_files, start=1):
                    base_src = os.path.basename(src_path)
                    stem = os.path.splitext(base_src)[0]
                    self.set_status(f"Processing {idx}/{total}: {base_src}")

                    try:
                        with Image.open(src_path) as im:
                            (a4_w, a4_h), right_page, left_page = extract_a4_pair(im)

                            pages = [
                                ("right", right_page, NAME_BOX_RIGHT_PAGE, FIELD_BOXES_RIGHT_PAGE, f"{stem}_right_unnamed"),
                                ("left", left_page, NAME_BOX_LEFT_PAGE, FIELD_BOXES_LEFT_PAGE, f"{stem}_left_unnamed"),
                            ]

                            for side_label, page_img, name_box, extra_boxes, fallback_name in pages:
                                crop_img = prepare_name_crop(page_img, name_box, upscale=2.0)
                                raw_ocr = self.extractor.read_text(crop_img)
                                clean_name = _clean_name_strict(raw_ocr, fallback_name)
                                out_path = get_unique_output_path(run_output_dir, clean_name, ".jpg")

                                fields = fields_extractor.extract_fields(page_img, side_label)
                                boxed_page = draw_ocr_box_on_page(
                                    page_img,
                                    name_box,
                                    extra_boxes,
                                    name_label=clean_name,
                                    field_labels=fields,
                                )

                                page_img.save(out_path, "JPEG", quality=96, subsampling=0)
                                out_name = os.path.basename(out_path)
                                dims = f"{a4_w}x{a4_h}"

                                if SAVE_DEBUG_BOX_IMAGES:
                                    debug_parts = [
                                        clean_name,
                                        fields["join_date"].replace("/", "-") if fields["join_date"] else "no_date",
                                        fields["triple_number"].replace(" / ", "-") if fields["triple_number"] else "no_triple",
                                        fields["police_number_hand"] or "no_police",
                                    ]
                                    debug_base = sanitize_arabic_filename(
                                        " - ".join(debug_parts), f"{stem}_{side_label}_box"
                                    )
                                    box_save_path = get_unique_output_path(debug_dir, debug_base, ".jpg")
                                    boxed_page.save(box_save_path, "JPEG", quality=90)

                                entry_data = {
                                    "image": boxed_page.copy(),
                                    "source_file": base_src,
                                    "side_label": side_label,
                                    "source_label": f"{base_src} ({side_label})",
                                    "output_file": out_name,
                                    "output_path": out_path,
                                    "dimensions": dims,
                                    "detected_name": clean_name,
                                    "raw_ocr": raw_ocr,
                                    "fields": fields,
                                }
                                self.record_review_item(
                                    boxed_page,
                                    base_src,
                                    side_label,
                                    out_name,
                                    out_path,
                                    dims,
                                    clean_name,
                                    raw_ocr,
                                    fields,
                                )
                                self.append_extracted_row(self._row_values_from_entry(entry_data))

                                writer.writerow(self._csv_row_from_entry(entry_data))
                                self.append_log(f"[{base_src} | {side_label}] -> {out_name}")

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