"""التنبؤ بالمخاطر (طلب براءة الاختراع SA 1020259417)."""

import io

import pandas as pd
from fastapi import APIRouter, Header, HTTPException, Request, UploadFile
from pydantic import BaseModel

from backend.platform.auth import current_user
from backend.platform.config import settings
from backend.platform.responses import ok
from backend.smart_risk import model, risk, store, synth

router = APIRouter(prefix="/smart-risk", tags=["smart-risk"])
MAX_CSV_BYTES = 2_000_000
_cache: dict = {}


class StatusIn(BaseModel):
    status: str


def _require(authorization: str, *roles: str):
    if current_user(authorization)["role"] not in roles:
        raise HTTPException(status_code=403, detail="ليست لديك صلاحية")


def _assess(df):
    key = (settings.db_path, int(pd.util.hash_pandas_object(df, index=False).sum()))
    if _cache.get("key") != key:
        _cache.update(key=key, value=model.train(df))
    bundle, info = _cache["value"]
    return risk.assess(df, bundle), info


def _save(df) -> int:
    try:
        count = store.add_readings(df)
    except (ValueError, TypeError) as error:
        raise HTTPException(status_code=422, detail=str(error))
    risk.recommend(_assess(store.readings())[0])
    return count


@router.get("/overview")
def overview(request: Request):
    df = store.readings()
    if df.empty:
        return ok(
            {"locations": [], "actions": [], "model": {}, "simulated": False},
            request.state.request_id,
        )
    result, info = _assess(df)
    actions = store.actions()
    return ok(
        {
            "locations": result.astype(object)
            .where(result.notna(), None)
            .to_dict(orient="records"),
            "actions": actions[actions["status"] != "منجز"]
            .head(50)
            .to_dict(orient="records"),
            "model": info,
            "simulated": bool((df["source"] == "محاكاة").any()),
        },
        request.state.request_id,
    )


@router.post("/readings")
def add_readings(
    items: list[dict], request: Request, authorization: str = Header(default="")
):
    _require(authorization, "admin", "safety_officer", "supervisor", "inspector")
    if not items:
        raise HTTPException(status_code=422, detail="القائمة فارغة")
    return ok({"saved": _save(pd.DataFrame(items))}, request.state.request_id)


@router.post("/import")
async def import_csv(
    file: UploadFile, request: Request, authorization: str = Header(default="")
):
    _require(authorization, "admin", "safety_officer", "supervisor", "inspector")
    content = await file.read(MAX_CSV_BYTES + 1)
    if len(content) > MAX_CSV_BYTES:
        raise HTTPException(status_code=413, detail="الملف أكبر من 2 ميجابايت")
    try:
        df = pd.read_csv(io.BytesIO(content))
    except ValueError:
        raise HTTPException(status_code=422, detail="ملف CSV غير صالح")
    return ok({"saved": _save(df)}, request.state.request_id)


@router.post("/demo")
def demo(request: Request, authorization: str = Header(default="")):
    _require(authorization, "admin", "safety_officer")
    if settings.env.lower() in {"production", "prod"}:
        raise HTTPException(
            status_code=403, detail="البيانات التجريبية معطلة في الإنتاج"
        )
    return ok({"saved": _save(synth.generate())}, request.state.request_id)


@router.patch("/actions/{action_id}")
def update_action(
    action_id: int,
    body: StatusIn,
    request: Request,
    authorization: str = Header(default=""),
):
    roles = (
        ("admin", "safety_officer")
        if body.status == "معتمد"
        else ("admin", "safety_officer", "supervisor")
    )
    _require(authorization, *roles)
    if body.status not in {"معتمد", "قيد التنفيذ", "منجز"}:
        raise HTTPException(status_code=422, detail="حالة غير معروفة")
    if not store.set_action_status(action_id, body.status):
        raise HTTPException(status_code=404, detail="الإجراء غير موجود")
    return ok({"id": action_id, "status": body.status}, request.state.request_id)
