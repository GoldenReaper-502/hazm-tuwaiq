"""كل المسارات تتطلب تسجيل دخول، والمطّلع والمدقق للقراءة فقط."""

from fastapi import Header, HTTPException, Request

from backend.platform.auth import current_user

READ_ONLY_ROLES = {"viewer", "auditor"}


def require_access(request: Request, authorization: str = Header(default="")) -> None:
    role = current_user(authorization)["role"]
    if role in READ_ONLY_ROLES and request.method not in {"GET", "HEAD", "OPTIONS"}:
        raise HTTPException(status_code=403, detail="Read-only account")
