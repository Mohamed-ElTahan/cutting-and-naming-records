import os
import sys
import tkinter as tk
from tkinter import messagebox

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

REQUIRED_RELATIVE_PATHS = (
    os.path.join("src", "config", "settings.py"),
    os.path.join("src", "config", "boxes.py"),
    os.path.join("src", "normalizers", "text_normalizer.py"),
    os.path.join("src", "normalizers", "field_cleaners.py"),
    os.path.join("src", "normalizers", "file_naming.py"),
    os.path.join("src", "vision", "page_splitter.py"),
    os.path.join("src", "vision", "crop_preprocessor.py"),
    os.path.join("src", "vision", "box_renderer.py"),
    os.path.join("src", "ocr", "engine.py"),
    os.path.join("src", "ocr", "record_extractor.py"),
    os.path.join("src", "storage", "csv_logger.py"),
    os.path.join("src", "ui", "edit_dialog.py"),
    os.path.join("src", "ui", "main_window.py"),
)


def verify_project_files() -> list[str]:
    """Return a list of any missing required files inside the project."""
    return [
        rel_path
        for rel_path in REQUIRED_RELATIVE_PATHS
        if not os.path.exists(os.path.join(PROJECT_ROOT, rel_path))
    ]


def main():
    missing = verify_project_files()
    root = tk.Tk()

    if missing:
        messagebox.showerror(
            "Missing Project Files",
            "الملفات التالية غير موجودة في مجلد المشروع:\n\n" + "\n".join(missing),
        )
        root.destroy()
        sys.exit(1)

    from src.ui import ScanSplitterApp

    ScanSplitterApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()