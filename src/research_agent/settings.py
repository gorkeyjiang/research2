from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "错题学习智能体"
    data_dir: str = "data"

    llm_provider: str = "auto"  # auto | openai | fake
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    model_main: str = "gpt-4o-mini"
    model_fast: str = "gpt-4o-mini"
    model_vision: str = "gpt-4o-mini"
    llm_timeout_sec: float = 120.0

    student_name: str = "小朋友"
    student_grade: str = ""

    max_upload_mb: int = 15
    static_dir: str = ""

    # 公网访问保护：默认关闭，本机/局域网用法不变；公网暴露前务必打开并设置 ACCESS_PASSWORD
    public_access: bool = False
    access_password: str = ""
    session_ttl_days: int = 30
    # 留空时用 ACCESS_PASSWORD 派生签名密钥（改密码即让所有已登录设备失效）
    session_secret: str = ""

    @property
    def auth_required(self) -> bool:
        return bool(self.public_access and self.access_password.strip())

    @property
    def data_path(self) -> Path:
        p = Path(self.data_dir)
        if not p.is_absolute():
            p = PROJECT_ROOT / p
        return p

    @property
    def uploads_path(self) -> Path:
        return self.data_path / "uploads"

    @property
    def db_path(self) -> Path:
        return self.data_path / "app.db"

    @property
    def static_path(self) -> Path:
        if self.static_dir:
            p = Path(self.static_dir)
            if not p.is_absolute():
                p = PROJECT_ROOT / p
            return p
        return PROJECT_ROOT / "frontend" / "dist"

    @property
    def llm_provider_resolved(self) -> str:
        provider = (self.llm_provider or "auto").strip().lower()
        if provider in {"fake", "openai"}:
            return provider
        return "openai" if self.openai_api_key else "fake"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    """测试用：清除配置缓存，让新的环境变量生效。"""
    get_settings.cache_clear()
