import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LLM_PROVIDER", "fake")

    from fastapi.testclient import TestClient

    from research_agent.db import base as db_base
    from research_agent.settings import reset_settings_cache

    reset_settings_cache()
    db_base.reset_engine()

    from research_agent.api.main import create_app

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client

    db_base.reset_engine()
    reset_settings_cache()
