"""تقييم الخطورة والتنبيهات والإجراءات (عناصر الحماية 2 و 3 و 5)."""

import pandas as pd

from . import model as ml
from . import store
from .config import CFG

LEVEL_NAMES = {"critical": "حرج", "high": "مرتفع", "medium": "متوسط", "low": "منخفض"}


def level_of(score: float) -> str:
    for key in ("critical", "high", "medium"):
        if score >= CFG["levels"][key]:
            return key
    return "low"


def breaches(row) -> list[tuple[str, float]]:
    """المؤشرات المتجاوزة للحد، مرتبة حسب نسبة التجاوز."""
    out = [
        (k, row[k] / v["limit"])
        for k, v in CFG["indicators"].items()
        if row[k] > v["limit"]
    ]
    return sorted(out, key=lambda x: -x[1])


def assess(df: pd.DataFrame, bundle) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    probs = ml.predict(bundle, df)
    w = CFG["risk_formula"]
    rows = []
    for _, r in df.sort_values("date").groupby("location").tail(1).iterrows():
        found = breaches(r)
        severity = min(1.0, len(found) / 4)
        impact = CFG["sectors"][r["sector"]]["impact"]
        p = probs[r["location"]]
        parts = w["w_breach"] * severity + w["w_impact"] * impact / 5
        if pd.notna(p):
            score = 100 * (w["w_probability"] * p + parts)
        else:  # بدون نموذج: نعيد توزيع الأوزان المتاحة
            score = 100 * parts / (w["w_breach"] + w["w_impact"])
        main = found[0][0] if found else None
        rows.append(
            {
                "location": r["location"],
                "sector": r["sector"],
                "date": r["date"],
                "score": round(float(score), 1),
                "level": level_of(score),
                "probability": float(p) if pd.notna(p) else None,
                "impact": impact,
                "hazard": (
                    CFG["indicators"][main]["category"] if main else "خطر تنبؤي عام"
                ),
                "breaches": [k for k, _ in found],
            }
        )
    return (
        pd.DataFrame(rows).sort_values("score", ascending=False).reset_index(drop=True)
    )


def alerts(assessment: pd.DataFrame) -> pd.DataFrame:
    if assessment.empty:
        return assessment
    mask = assessment["level"].isin(["critical", "high"]) | (
        assessment["breaches"].str.len() > 0
    )
    return assessment[mask]


def recommend(assessment: pd.DataFrame):
    """يسجل الإجراءات المقترحة (شبه تلقائي: تنتظر اعتماد المدير)."""
    rows = []
    for _, a in alerts(assessment).iterrows():
        for ind in a["breaches"] or ["general"]:
            rows += [
                (a["date"], a["location"], ind, text) for text in CFG["actions"][ind]
            ]
    store.save_actions(rows)
