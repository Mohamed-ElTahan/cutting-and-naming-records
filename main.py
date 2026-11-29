import os
import sys
import warnings

# كتم التحذيرات الصادرة من PyTorch و EasyOCR
warnings.filterwarnings("ignore", category=UserWarning)

# ضبط جذر المشروع
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# إجبار تحميل وتجهيز C++ libraries لـ torchvision و torch لتفادي أخطاء PyInstaller
try:
    import torch
    import torchvision
    _ = torchvision.ops.nms
except Exception:
    pass

import tkinter as tk
from src.ui import ScanSplitterApp


def main():
    root = tk.Tk()
    ScanSplitterApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
