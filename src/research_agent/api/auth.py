"""公网访问保护：单密码登录 + HMAC 签名会话 cookie。

设计要点：
- 只有 PUBLIC_ACCESS=true 时才启用；默认关闭，本机/局域网用法与以前完全一致。
- 会话 token 不落库：`base64(签发时间.过期时间.密码指纹).base64(HMAC-SHA256)`，
  服务重启后仍然有效；改 ACCESS_PASSWORD 或 SESSION_SECRET 会让全部旧会话立刻失效。
- 中间件是纯 ASGI 实现（不用 BaseHTTPMiddleware），不会影响 SSE 流式讲解/追问。
- 只保护 /api/*（健康检查与 /api/auth/* 除外）、/uploads/* 与文档页；
  前端静态壳（index.html / assets / manifest / sw.js / 图标 / katex）保持可访问，
  否则浏览器拿不到登录页。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import time

from starlette.datastructures import MutableHeaders
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from ..settings import Settings

COOKIE_NAME = "mt_session"
SESSION_VERSION = b"mistake-tutor-session-v1"

# 同一个 IP 在窗口期内最多允许的密码错误次数
MAX_FAILURES = 5
FAILURE_WINDOW_SEC = 10 * 60

# 不需要登录即可访问的接口
PUBLIC_PATHS = frozenset({"/api/health", "/api/auth/status", "/api/auth/login", "/api/auth/logout"})
# 需要登录才能访问的前缀 / 精确路径
PROTECTED_PREFIXES = ("/api/", "/uploads/")
PROTECTED_EXACT = frozenset({"/api", "/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"})

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "SAMEORIGIN",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(self), microphone=(self), geolocation=()",
}


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


class AuthGuard:
    """密码校验、会话 token 签发/验证、登录失败限流。"""

    def __init__(self, password: str, secret: str = "", ttl_days: int = 30) -> None:
        self.password = password
        self.ttl_seconds = max(1, int(ttl_days)) * 86400
        material = (secret.strip() or password).encode("utf-8")
        self.signing_key = hmac.new(material, SESSION_VERSION, hashlib.sha256).digest()
        # 把密码指纹写进 token：改密码后旧 cookie 自动失效
        self.fingerprint = hmac.new(
            self.signing_key, b"pw:" + password.encode("utf-8"), hashlib.sha256
        ).hexdigest()[:16]
        self._failures: dict[str, list[float]] = {}

    # ---- 密码 ----
    def check_password(self, candidate: str | None) -> bool:
        return hmac.compare_digest(candidate or "", self.password)

    # ---- 会话 token ----
    def issue_token(self, now: float | None = None) -> str:
        issued = int(now if now is not None else time.time())
        payload = _b64encode(f"{issued}.{issued + self.ttl_seconds}.{self.fingerprint}".encode("ascii"))
        signature = _b64encode(hmac.new(self.signing_key, payload.encode("ascii"), hashlib.sha256).digest())
        return f"{payload}.{signature}"

    def verify_token(self, token: str | None, now: float | None = None) -> bool:
        if not token or "." not in token:
            return False
        payload, _, signature = token.partition(".")
        expected = _b64encode(hmac.new(self.signing_key, payload.encode("ascii", "ignore"), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            return False
        try:
            issued_text, expires_text, fingerprint = _b64decode(payload).decode("ascii").split(".", 2)
            int(issued_text)
            expires = int(expires_text)
        except (ValueError, UnicodeDecodeError):
            return False
        if not hmac.compare_digest(fingerprint, self.fingerprint):
            return False
        return (now if now is not None else time.time()) < expires

    # ---- 登录失败限流 ----
    def _recent_failures(self, ip: str, now: float) -> list[float]:
        cutoff = now - FAILURE_WINDOW_SEC
        recent = [stamp for stamp in self._failures.get(ip, []) if stamp > cutoff]
        if recent:
            self._failures[ip] = recent
        else:
            self._failures.pop(ip, None)
        return recent

    def is_limited(self, ip: str) -> bool:
        return len(self._recent_failures(ip, time.time())) >= MAX_FAILURES

    def retry_after(self, ip: str) -> int:
        """距离可以再次尝试还需要多少秒（0 表示没有限制）。"""
        now = time.time()
        recent = self._recent_failures(ip, now)
        if len(recent) < MAX_FAILURES:
            return 0
        return max(1, int(recent[0] + FAILURE_WINDOW_SEC - now) + 1)

    def record_failure(self, ip: str) -> None:
        now = time.time()
        self._recent_failures(ip, now)
        self._failures.setdefault(ip, []).append(now)

    def clear_failures(self, ip: str) -> None:
        self._failures.pop(ip, None)


def build_auth_guard(settings: Settings) -> AuthGuard | None:
    """根据配置创建 AuthGuard；公网模式缺密码时直接拒绝启动。"""
    if not settings.public_access:
        return None
    password = (settings.access_password or "").strip()
    if not password:
        raise RuntimeError(
            "PUBLIC_ACCESS=true 但没有设置 ACCESS_PASSWORD：公网模式必须要有登录密码。\n"
            "请把 ACCESS_PASSWORD 写进 .env（建议 8 位以上），或运行 "
            "scripts/enable-public.ps1 / scripts/enable-public.sh 自动生成。"
        )
    return AuthGuard(password=password, secret=settings.session_secret, ttl_days=settings.session_ttl_days)


def is_protected_path(path: str) -> bool:
    if path in PUBLIC_PATHS:
        return False
    if path in PROTECTED_EXACT:
        return True
    return path.startswith(PROTECTED_PREFIXES)


def is_https(request: HTTPConnection) -> bool:
    """反向代理（Caddy / Cloudflare Tunnel）后的协议判断，用于决定 cookie 是否加 Secure。"""
    forwarded = request.headers.get("x-forwarded-proto", "")
    if forwarded:
        return forwarded.split(",")[0].strip().lower() == "https"
    visitor = request.headers.get("cf-visitor", "")
    if visitor:
        return '"https"' in visitor
    return request.url.scheme == "https"


def client_ip(request: HTTPConnection) -> str:
    """登录限流用的客户端 IP：优先反向代理给的真实 IP，取不到再退回直连地址。"""
    cf_ip = request.headers.get("cf-connecting-ip", "").strip()
    if cf_ip:
        return cf_ip
    forwarded_for = request.headers.get("x-forwarded-for", "")
    if forwarded_for:
        first = forwarded_for.split(",")[0].strip()
        if first:
            return first
    if request.client is not None:
        return request.client.host
    return "unknown"


class AuthMiddleware:
    """纯 ASGI 中间件：未登录访问受保护路径时返回 401 JSON。"""

    def __init__(self, app: ASGIApp, guard: AuthGuard) -> None:
        self.app = app
        self.guard = guard

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        if not is_protected_path(path) or self._authorized(scope):
            await self.app(scope, receive, send)
            return
        response = JSONResponse({"detail": "需要先登录"}, status_code=401)
        await response(scope, receive, send)

    def _authorized(self, scope: Scope) -> bool:
        token: str | None = None
        for key, value in scope.get("headers", []):
            if key == b"cookie":
                for part in value.decode("latin-1").split(";"):
                    name, _, raw = part.strip().partition("=")
                    if name == COOKIE_NAME:
                        token = raw
                        break
                break
        return self.guard.verify_token(token)


class SecurityHeadersMiddleware:
    """给所有响应补上基础安全响应头（纯 ASGI，流式响应同样生效）。"""

    def __init__(self, app: ASGIApp, headers: dict[str, str] | None = None) -> None:
        self.app = app
        self.headers = headers or SECURITY_HEADERS

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for key, value in self.headers.items():
                    headers.setdefault(key, value)
            await send(message)

        await self.app(scope, receive, send_with_headers)

