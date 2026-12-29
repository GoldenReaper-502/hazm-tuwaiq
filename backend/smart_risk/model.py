"""التنبؤ باحتمال وقوع حادث خلال 7 أيام قادمة في كل موقع (عنصر الحماية 1)."""

import numpy as np
import pandas as pd

from .config import FIELDS

HORIZON = 7


def features(df: pd.DataFrame) -> pd.DataFrame:
    """متوسط آخر 7 و 28 يوماً تقويمياً لكل موقع، دون استخدام أي بيانات لاحقة."""
    parts = []
    for _, g in df.groupby("location"):
        s = g.set_index(pd.to_datetime(g["date"])).sort_index()
        x = s[FIELDS].copy()
        for w in (7, 28):
            x = x.join(s[FIELDS].rolling(f"{w}D").mean().add_suffix(f"_{w}d"))
        x["location"], x["date"] = s["location"], s["date"]
        parts.append(x.reset_index(drop=True))
    return pd.concat(parts, ignore_index=True)


def labels(df: pd.DataFrame) -> pd.DataFrame:
    """لا نعطي تصنيفاً إلا إذا اكتملت الأيام السبعة التالية."""
    out = []
    for loc, g in df.groupby("location"):
        s = g.set_index(pd.to_datetime(g["date"]))["incidents"].sort_index().asfreq("D")
        future = pd.concat([s.shift(-i) for i in range(1, HORIZON + 1)], axis=1)
        y = (future.sum(axis=1) > 0).astype(int)[future.notna().all(axis=1)]
        out.append(
            pd.DataFrame(
                {"location": loc, "date": y.index.strftime("%Y-%m-%d"), "y": y.values}
            )
        )
    return pd.concat(out, ignore_index=True)


class _Logistic:
    """انحدار لوجستي بمكتبة numpy فقط (ويندوز قد يحظر ملفات scikit-learn)."""

    def fit(self, x, y, l2: float = 10.0, steps: int = 25):
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float)
        self.mean = x.mean(axis=0)
        self.std = np.where(x.std(axis=0) > 0, x.std(axis=0), 1.0)
        z = self._design(x)
        penalty = np.eye(z.shape[1]) * l2
        penalty[0, 0] = 0.0
        self.weights = np.zeros(z.shape[1])
        for _ in range(steps):
            p = self._sigmoid(z @ self.weights)
            gradient = z.T @ (p - y) + penalty @ self.weights
            hessian = (z * (p * (1 - p))[:, None]).T @ z + penalty
            self.weights -= np.linalg.solve(hessian, gradient)
        return self

    def predict(self, x):
        return self._sigmoid(self._design(np.asarray(x, dtype=float)) @ self.weights)

    def _design(self, x):
        return np.column_stack([np.ones(len(x)), (x - self.mean) / self.std])

    @staticmethod
    def _sigmoid(v):
        return 1 / (1 + np.exp(-np.clip(v, -30, 30)))


def _auc(y, score) -> float:
    y = np.asarray(y)
    ranks = pd.Series(score).rank().to_numpy()
    positives = int(y.sum())
    negatives = len(y) - positives
    total = ranks[y == 1].sum() - positives * (positives + 1) / 2
    return float(total / (positives * negatives))


def train(df: pd.DataFrame):
    """يرجع (النموذج, معلومات التقييم). النموذج None إذا البيانات غير كافية."""
    data = features(df).merge(labels(df), on=["location", "date"]).sort_values("date")
    if len(data) < 100 or data["y"].nunique() < 2:
        return None, {
            "reason": "البيانات غير كافية للتدريب (أقل من 100 عينة أو بلا تنوع)"
        }
    cols = [c for c in data.columns if c not in ("location", "date", "y")]
    cut = data["date"].iloc[int(len(data) * 0.8)]
    gap = (pd.Timestamp(cut) - pd.Timedelta(days=HORIZON)).strftime("%Y-%m-%d")
    tr, te = data[data["date"] < gap], data[data["date"] >= cut]
    auc = None
    if tr["y"].nunique() == 2 and te["y"].nunique() == 2:
        auc = float(
            roc_auc_score(
                te["y"], _forest().fit(tr[cols], tr["y"]).predict_proba(te[cols])[:, 1]
            )
        )
    model = _Logistic().fit(data[cols], data["y"])
    return (model, cols), {"auc": auc, "samples": len(data)}


def predict(bundle, df: pd.DataFrame) -> pd.Series:
    """احتمال الحادث لأحدث قراءة في كل موقع."""
    latest = (
        features(df)
        .sort_values("date")
        .groupby("location")
        .tail(1)
        .set_index("location")
    )
    if bundle is None:
        return pd.Series(float("nan"), index=latest.index)
    model, cols = bundle
    return pd.Series(model.predict(latest[cols]), index=latest.index)
