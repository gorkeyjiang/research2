from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from ..settings import get_settings


class Base(DeclarativeBase):
    pass


_engine: Engine | None = None
_engine_url: str | None = None
_session_factory: sessionmaker[Session] | None = None


def _sqlite_url() -> str:
    return f"sqlite:///{get_settings().db_path.as_posix()}"


def get_engine() -> Engine:
    global _engine, _engine_url, _session_factory
    url = _sqlite_url()
    if _engine is None or _engine_url != url:
        get_settings().db_path.parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(url, connect_args={"check_same_thread": False}, future=True)
        _engine_url = url
        _session_factory = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False)
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    get_engine()
    assert _session_factory is not None
    return _session_factory


def reset_engine() -> None:
    """测试用：释放旧引擎（数据目录变化时调用）。"""
    global _engine, _engine_url, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _engine_url = None
    _session_factory = None


@contextmanager
def session_scope() -> Iterator[Session]:
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_db() -> Iterator[Session]:
    """FastAPI 依赖：请求级会话（service 内显式 commit）。"""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def init_db() -> None:
    from . import models  # noqa: F401  确保模型注册到 metadata
    from .seed import seed_all

    Base.metadata.create_all(bind=get_engine())
    session = get_session_factory()()
    try:
        seed_all(session)
        session.commit()
    finally:
        session.close()
