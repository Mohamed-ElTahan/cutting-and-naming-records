import os
import sys
import tkinter as tk
from tkinter import messagebox

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


def verify_project_files() -> list[str]:
    """Return a list of any missing module files required by the app."""
    required_files = ["config.py", "image_tools.py", "ocr_naming.py", "gui_app.py"]
    return [fname for fname in required_files if not os.path.exists(os.path.join(BASE_DIR, fname))]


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

    from gui_app import ScanSplitterApp

    ScanSplitterApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()