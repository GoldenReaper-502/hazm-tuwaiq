"""بيانات تجريبية مُحاكاة. ليست بيانات حقيقية ولا تُستخدم لاتخاذ قرارات."""

from datetime import date, timedelta

import numpy as np
import pandas as pd

LOCATIONS = [
    ("airport", "المطار - ساحة الطائرات"),
    ("port", "الميناء - رصيف الحاويات"),
    ("entertainment", "المشروع الترفيهي - منطقة الألعاب"),
    ("commercial", "المجمع التجاري - المستودع"),
    ("government", "المبنى الحكومي - غرفة الكهرباء"),
]


def generate(days: int = 540, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    start = date.today() - timedelta(days=days - 1)
    rows = []
    for sector, location in LOCATIONS:
        stress = 0.0  # ضغط تشغيلي خفي يتراكم ويرفع المؤشرات ثم الحوادث
        for i in range(days):
            day = start + timedelta(days=i)
            stress = float(np.clip(0.9 * stress + rng.normal(0, 0.35), 0, 3))
            season = np.sin((day.timetuple().tm_yday - 110) / 365 * 2 * np.pi)
            rows.append(
                dict(
                    date=day.isoformat(),
                    sector=sector,
                    location=location,
                    source="محاكاة",
                    near_misses=rng.poisson(0.5 + 1.2 * stress),
                    unsafe_behaviors=rng.poisson(2 + 2 * stress),
                    equipment_faults=rng.poisson(0.5 + 0.9 * stress),
                    temperature_c=round(34 + 11 * season + rng.normal(0, 2), 1),
                    noise_db=round(76 + 3 * stress + rng.normal(0, 3), 1),
                    overtime_hours=round(max(0, 1 + stress + rng.normal(0, 0.5)), 1),
                    overdue_inspections=rng.poisson(0.3 + 0.8 * stress),
                    sensor_alarms=rng.poisson(0.3 + 0.7 * stress),
                    incidents=rng.poisson(0.01 + 0.07 * stress**2),
                )
            )
    return pd.DataFrame(rows)
