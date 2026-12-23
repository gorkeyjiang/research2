from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from ..db.base import init_db
from ..settings import get_settings
from .auth import AuthMiddleware, SecurityHeadersMiddleware, build_auth_guard
from .routes import auth, meta, mistakes, quizzes, weakness


def create_app() -> FastAPI:
    settings = get_settings()
    # 公网模式：PUBLIC_ACCESS=true 时必须设置 ACCESS_PASSWORD，否则这里直接抛错拒绝启动
    guard = build_auth_guard(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings.uploads_path.mkdir(parents=True, exist_ok=True)
        init_db()
        yield

    app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
    app.state.auth = guard

    # 注意顺序：后添加的中间件在外层。最终顺序为 安全头 → CORS → 登录校验 → 路由
    if guard is not None:
        app.add_middleware(AuthMiddleware, guard=guard)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(SecurityHeadersMiddleware)

    app.include_router(meta.router)
    app.include_router(auth.router)
    app.include_router(mistakes.router)
    app.include_router(weakness.router)
    app.include_router(quizzes.router)

    uploads = settings.uploads_path
    uploads.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(uploads)), name="uploads")

    dist = settings.static_path
    assets_dir = dist / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        dist_resolved = dist.resolve()
        if full_path:
            candidate = (dist / full_path).resolve()
            if candidate.is_file() and str(candidate).startswith(str(dist_resolved)):
                return FileResponse(candidate)
        index = dist / "index.html"
        if index.is_file():
            return FileResponse(index)
        return JSONResponse(
            {"detail": "前端尚未构建：请在 frontend 目录执行 npm.cmd run build"},
            status_code=404,
        )

    return app


app = create_app()
