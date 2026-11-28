# إحداثيات المربعات (x1, y1, x2, y2) داخل صفحة A4 (0.0 إلى 1.0)
NAME_BOX_RIGHT_PAGE: tuple[float, float, float, float] = (0.42, 0.285, 0.83, 0.335)
NAME_BOX_LEFT_PAGE: tuple[float, float, float, float] = (*NAME_BOX_RIGHT_PAGE,)

FIELD_BOXES_RIGHT_PAGE: dict[str, tuple[float, float, float, float]] = {
    "qualification": (0.215, 0.198, 0.445, 0.224),
    "triple_number": (0.055, 0.26, 0.32, 0.292),
    "police_number_hand": (0.46, 0.225, 0.68, 0.285),
    "join_date": (0.785, 0.362, 0.952, 0.392),
    "extra_year": (0.630, 0.196, 0.915, 0.220),
    "religion": (0.75, 0.518, 0.8, 0.55),
    "marital_status": (0.75, 0.542, 0.8, 0.57),
    "blood_type": (0.28, 0.524, 0.32, 0.545),
    "job_before_conscription": (0.185, 0.500, 0.340, 0.522),
}

FIELD_BOXES_LEFT_PAGE: dict[str, tuple[float, float, float, float]] = {
    **FIELD_BOXES_RIGHT_PAGE,
}

EXTRA_BOX_COLORS: dict[str, tuple[int, int, int]] = {
    "qualification": (190, 120, 10),          # برتقالي - المؤهل
    "triple_number": (20, 110, 220),          # أزرق - الرقم الثلاثى
    "police_number_hand": (20, 165, 80),      # أخضر - رقم الشرطة اليدوي
    "join_date": (140, 40, 190),              # بنفسجي - تاريخ الالتحاق
    "extra_year": (0, 135, 155),              # تركوازي - سنة زيادة / بدون
    "religion": (175, 50, 120),               # وردي داكن - الديانة
    "marital_status": (90, 110, 200),         # نيلي - الحالة الاجتماعية
    "blood_type": (200, 35, 75),              # قرمزي - فصيلة الدم
    "job_before_conscription": (60, 125, 60), # أخضر غابي - المهنة قبل التجنيد
}