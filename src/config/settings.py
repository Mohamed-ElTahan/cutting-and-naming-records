import re

A4_RATIO = 210.0 / 297.0  # Portrait A4: width / height (~0.7071)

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

# القيم المعتمدة والمحصورة للحقول
QUALIFICATION_CHOICES = ("عالى", "فوق متوسط", "متوسط", "امى")
EXTRA_YEAR_CHOICES = ("سنة زيادة", "بدون")
RELIGION_CHOICES = ("مسلم", "مسيحى")
MARITAL_STATUS_CHOICES = ("اعزب", "متزوج")
BLOOD_TYPE_CHOICES = ("+A", "-A", "+B", "-B", "+AB", "-AB", "+O", "-O")

# ضوضاء شائعة في قراءة خانة المهنة قبل التجنيد
JOB_NOISE_VALUES = frozenset(
    {
        "",
        "المهنة قبل التجنيد",
        "الهنة قبل التجنيد",
        "الهنة قبل التجنير",
        "الهنة قبل التجنظي",
    }
)