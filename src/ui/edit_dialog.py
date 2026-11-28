import os
import tkinter as tk
from tkinter import ttk

from src.config import (
    EXTRA_YEAR_CHOICES,
    MARITAL_STATUS_CHOICES,
    QUALIFICATION_CHOICES,
    RELIGION_CHOICES,
)
from src.normalizers import (
    clean_blood_type,
    clean_extra_year,
    clean_job_before_conscription,
    clean_join_date,
    clean_marital_status,
    clean_police_handwritten_number,
    clean_qualification,
    clean_record_name,
    clean_religion,
    clean_triple_number,
    get_unique_output_path,
)


class EditRecordDialog:
    """Modal dialog to edit extracted fields and optionally rename the saved image."""

    def __init__(
        self,
        parent: tk.Misc,
        entry: dict,
        run_output_dir: str | None,
        on_saved,
    ):
        self.parent = parent
        self.entry = entry
        self.run_output_dir = run_output_dir
        self.on_saved = on_saved

        self.win = tk.Toplevel(parent)
        self.win.title("تعديل البيانات المستخرجة")
        self.win.geometry("460x450")
        self.win.transient(parent)
        self.win.grab_set()

        self._build_form()

    def _build_form(self):
        fields = self.entry.get("fields") or {}

        self.vars_map = {
            "name": tk.StringVar(value=self.entry.get("detected_name", "")),
            "triple_number": tk.StringVar(value=fields.get("triple_number", "")),
            "police_number_hand": tk.StringVar(value=fields.get("police_number_hand", "")),
            "qualification": tk.StringVar(
                value=fields.get("qualification")
                if fields.get("qualification") in QUALIFICATION_CHOICES
                else QUALIFICATION_CHOICES[0]
            ),
            "join_date": tk.StringVar(value=fields.get("join_date", "")),
            "extra_year": tk.StringVar(
                value=fields.get("extra_year")
                if fields.get("extra_year") in EXTRA_YEAR_CHOICES
                else EXTRA_YEAR_CHOICES[1]
            ),
            "religion": tk.StringVar(
                value=fields.get("religion")
                if fields.get("religion") in RELIGION_CHOICES
                else RELIGION_CHOICES[0]
            ),
            "marital_status": tk.StringVar(
                value=fields.get("marital_status")
                if fields.get("marital_status") in MARITAL_STATUS_CHOICES
                else MARITAL_STATUS_CHOICES[0]
            ),
            "blood_type": tk.StringVar(value=fields.get("blood_type", "")),
            "job_before_conscription": tk.StringVar(
                value=fields.get("job_before_conscription", "")
            ),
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

        form = ttk.Frame(self.win, padding=14)
        form.pack(fill="both", expand=True)

        for r_idx, (lbl_text, key, choices) in enumerate(labels):
            ttk.Label(form, text=lbl_text).grid(row=r_idx, column=0, sticky="w", pady=4)
            if choices is not None:
                widget = ttk.Combobox(
                    form,
                    textvariable=self.vars_map[key],
                    values=list(choices),
                    state="readonly",
                    width=28,
                )
            else:
                widget = ttk.Entry(form, textvariable=self.vars_map[key], width=31)
            widget.grid(row=r_idx, column=1, sticky="ew", padx=(10, 0), pady=4)

        form.columnconfigure(1, weight=1)

        btn_row = ttk.Frame(form)
        btn_row.grid(row=len(labels), column=0, columnspan=2, pady=(12, 0))
        ttk.Button(btn_row, text="حفظ التعديل", command=self._save_changes).pack(
            side="left", padx=6
        )
        ttk.Button(btn_row, text="إلغاء", command=self.win.destroy).pack(
            side="left", padx=6
        )

    def _save_changes(self):
        old_name = self.entry.get("detected_name", "")
        new_name = clean_record_name(self.vars_map["name"].get(), old_name)
        new_fields = {
            "triple_number": clean_triple_number(self.vars_map["triple_number"].get()),
            "police_number_hand": clean_police_handwritten_number(
                self.vars_map["police_number_hand"].get()
            ),
            "qualification": clean_qualification(self.vars_map["qualification"].get()),
            "join_date": clean_join_date(self.vars_map["join_date"].get()),
            "extra_year": clean_extra_year(self.vars_map["extra_year"].get()),
            "religion": clean_religion(self.vars_map["religion"].get()),
            "marital_status": clean_marital_status(self.vars_map["marital_status"].get()),
            "blood_type": clean_blood_type(self.vars_map["blood_type"].get()),
            "job_before_conscription": clean_job_before_conscription(
                self.vars_map["job_before_conscription"].get()
            ),
        }

        old_path = self.entry.get("output_path", "")
        new_output_file = self.entry.get("output_file", "")

        if (
            new_name != old_name
            and self.run_output_dir
            and old_path
            and os.path.exists(old_path)
        ):
            ext = os.path.splitext(old_path)[1] or ".jpg"
            target_path = os.path.join(self.run_output_dir, f"{new_name}{ext}")
            if target_path != old_path:
                if os.path.exists(target_path):
                    target_path = get_unique_output_path(self.run_output_dir, new_name, ext)
                os.replace(old_path, target_path)
                self.entry["output_path"] = target_path
                new_output_file = os.path.basename(target_path)
                self.entry["output_file"] = new_output_file

        self.entry["detected_name"] = new_name
        self.entry["fields"] = new_fields

        if callable(self.on_saved):
            self.on_saved(self.entry, new_output_file, new_name)

        self.win.destroy()