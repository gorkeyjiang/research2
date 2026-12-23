import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


def _run_app(monkeypatch, data_dir, extra_env=None):
    """创建使用假模型 + 临时数据目录的 TestClient 上下文。"""
    from contextlib import contextmanager

    from fastapi.testclient import TestClient

    from research_agent.db import base as db_base
    from research_agent.settings import reset_settings_cache

    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    for key, value in (extra_env or {}).items():
        monkeypatch.setenv(key, value)

    reset_settings_cache()
    db_base.reset_engine()

    from research_agent.api.main import create_app

    @contextmanager
    def _open():
        app = create_app()
        try:
            with TestClient(app) as test_client:
                yield test_client
        finally:
            db_base.reset_engine()
            reset_settings_cache()

    return _open()


@pytest.fixture()
def client(tmp_path, monkeypatch):
    with _run_app(monkeypatch, tmp_path / "data") as test_client:
        yield test_client


@pytest.fixture()
def public_client(tmp_path, monkeypatch):
    """公网模式（PUBLIC_ACCESS=true + 已设置 ACCESS_PASSWORD）的客户端。"""
    extra = {
        "PUBLIC_ACCESS": "true",
        "ACCESS_PASSWORD": "test-pass-123",
        "SESSION_TTL_DAYS": "7",
    }
    with _run_app(monkeypatch, tmp_path / "data-public", extra_env=extra) as test_client:
        yield test_client
