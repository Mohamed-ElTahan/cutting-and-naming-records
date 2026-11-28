import csv
import json
import os
import threading

CSV_HEADERS = [
    "source_file",
    "side",
    "output_file",
    "raw_ocr_text",
    "raw_fields_json",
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


def build_csv_row(entry: dict) -> list[str]:
    """Build a single CSV row dictionary-to-list mapping from a record entry."""
    fields = entry.get("fields") or {}
    raw_fields = entry.get("raw_fields") or {}
    raw_payload = json.dumps(
        {"name": entry.get("raw_ocr", ""), **raw_fields},
        ensure_ascii=False,
    )
    return [
        entry.get("source_file", ""),
        entry.get("side_label", ""),
        entry.get("output_file", ""),
        entry.get("raw_ocr", ""),
        raw_payload,
        entry.get("detected_name", ""),
        fields.get("triple_number", ""),
        fields.get("police_number_hand", ""),
        fields.get("qualification", ""),
        fields.get("join_date", ""),
        fields.get("extra_year", ""),
        fields.get("religion", ""),
        fields.get("marital_status", ""),
        fields.get("blood_type", ""),
        fields.get("job_before_conscription", ""),
        entry.get("dimensions", ""),
    ]


class ReviewCsvLogger:
    """Thread-safe CSV writer/updater for OCR review logs."""

    def __init__(self, csv_path: str):
        self.csv_path = csv_path
        self._lock = threading.Lock()

    def initialize(self):
        parent = os.path.dirname(self.csv_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with self._lock:
            with open(self.csv_path, "w", newline="", encoding="utf-8-sig") as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(CSV_HEADERS)

    def append_entry(self, entry: dict):
        row = build_csv_row(entry)
        with self._lock:
            with open(self.csv_path, "a", newline="", encoding="utf-8-sig") as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(row)

    def rewrite_entries(self, entries: list[dict]):
        with self._lock:
            with open(self.csv_path, "w", newline="", encoding="utf-8-sig") as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(CSV_HEADERS)
                for entry in entries:
                    writer.writerow(build_csv_row(entry))