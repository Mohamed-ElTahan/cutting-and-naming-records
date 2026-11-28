import re

A4_RATIO = 210.0 / 297.0  # Portrait A4: width / height (~0.7071)

# إحداثيات المربع (x1, y1, x2, y2) كنسب مئوية من الصفحة بعد القص (0.0 إلى 1.0)
NAME_BOX_RIGHT_PAGE = (0.42, 0.285, 0.93, 0.335)
NAME_BOX_LEFT_PAGE = (0.42, 0.285, 0.93, 0.335)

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
    rf"(?<!\S)({'|'.join(SPLIT_PREFIX_ES := SPLIT_PREFIXES)})(?=\S)"
)