"""登录 / 退出 / 登录状态（仅公网模式启用；未启用时永远视为已登录）。"""

from __future__ import annotations

import math

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from ..auth import COOKIE_NAME, AuthGuard, client_ip, is_https

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginPayload(BaseModel):
    password: str = ""


def _guard(request: Request) -> AuthGuard | None:
    return getattr(request.app.state, "auth", None)


@router.get("/status")
def auth_status(request: Request) -> dict:
    guard = _guard(request)
    if guard is None:
        return {"auth_required": False, "authenticated": True, "session_ttl_days": 0}
    return {
        "auth_required": True,
        "authenticated": guard.verify_token(request.cookies.get(COOKIE_NAME)),
        "session_ttl_days": guard.ttl_seconds // 86400,
    }


@router.post("/login")
def login(payload: LoginPayload, request: Request, response: Response) -> dict:
    guard = _guard(request)
    if guard is None:
        return {"ok": True, "auth_required": False}

    ip = client_ip(request)
    if guard.is_limited(ip):
        minutes = max(1, math.ceil(guard.retry_after(ip) / 60))
        raise HTTPException(status_code=429, detail=f"密码错误次数过多，请约 {minutes} 分钟后再试")

    if not guard.check_password(payload.password):
        guard.record_failure(ip)
        raise HTTPException(status_code=401, detail="密码不正确")

    guard.clear_failures(ip)
    response.set_cookie(
        COOKIE_NAME,
        guard.issue_token(),
        max_age=guard.ttl_seconds,
        httponly=True,
        samesite="lax",
        secure=is_https(request),
        path="/",
    )
    return {"ok": True, "auth_required": True}


@router.post("/logout")
def logout(request: Request, response: Response) -> dict:
    if _guard(request) is not None:
        response.delete_cookie(COOKIE_NAME, path="/")
    return {"ok": True}
