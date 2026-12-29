"""تخزين البيانات التاريخية والإجراءات (عنصر الحماية 7)."""

import sqlite3
from contextlib import closing
from datetime import date

import pandas as pd

from backend.platform.config import settings

from .config import CFG, FIELDS

KEYS = ["date", "sector", "location", "source"]


def db_path() -> str:
    return settings.db_path


def connect():
    con = sqlite3.connect(db_path(), timeout=15)
    cols = ", ".join(f"{f} REAL NOT NULL" for f in FIELDS)
    con.execute(
        f"CREATE TABLE IF NOT EXISTS sr_readings (date TEXT, sector TEXT, location TEXT, "
        f"source TEXT, {cols}, PRIMARY KEY (date, location))"
    )
    con.execute(
        "CREATE TABLE IF NOT EXISTS sr_actions (id INTEGER PRIMARY KEY, date TEXT, location TEXT, "
        "indicator TEXT, action TEXT, status TEXT DEFAULT 'مقترح', UNIQUE(date, location, action))"
    )
    return con


def validate(df: pd.DataFrame) -> pd.DataFrame:
    missing = [c for c in KEYS + FIELDS if c not in df.columns]
    if missing:
        raise ValueError(f"أعمدة ناقصة: {', '.join(missing)}")
    df = df[KEYS + FIELDS].copy()
    if (
        df[KEYS].isna().any().any()
        or (df["location"].astype(str).str.strip() == "").any()
    ):
        raise ValueError("التاريخ والقطاع والموقع والمصدر مطلوبة")
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d").dt.strftime("%Y-%m-%d")
    if (df["date"] > date.today().isoformat()).any():
        raise ValueError("لا يمكن إدخال تاريخ مستقبلي")
    if not df["sector"].isin(CFG["sectors"]).all():
        raise ValueError(f"القطاع يجب أن يكون أحد: {', '.join(CFG['sectors'])}")
    df[FIELDS] = df[FIELDS].apply(pd.to_numeric)
    if (
        df[FIELDS].isna().any().any()
        or (df[[f for f in FIELDS if f != "temperature_c"]] < 0).any().any()
    ):
        raise ValueError("القيم الرقمية مطلوبة ولا تقبل السالب")
    return df


def add_readings(df: pd.DataFrame) -> int:
    df = validate(df)
    marks = ",".join("?" * len(df.columns))
    with closing(connect()) as con, con:
        con.executemany(
            f"INSERT OR REPLACE INTO sr_readings ({','.join(df.columns)}) VALUES ({marks})",
            df.itertuples(index=False, name=None),
        )
    return len(df)


def readings() -> pd.DataFrame:
    with closing(connect()) as con:
        return pd.read_sql("SELECT * FROM sr_readings ORDER BY location, date", con)


def save_actions(rows: list[tuple]):
    with closing(connect()) as con, con:
        con.executemany(
            "INSERT OR IGNORE INTO sr_actions (date, location, indicator, action) VALUES (?,?,?,?)",
            rows,
        )


def actions() -> pd.DataFrame:
    with closing(connect()) as con:
        return pd.read_sql("SELECT * FROM sr_actions ORDER BY date DESC, id", con)


def set_action_status(action_id: int, status: str) -> bool:
    with closing(connect()) as con, con:
        return (
            con.execute(
                "UPDATE sr_actions SET status=? WHERE id=?", (status, action_id)
            ).rowcount
            > 0
        )
