"""Session factory và context manager `with_tenant()` bắt buộc SET LOCAL app.tenant_id cho mọi truy vấn."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from .config import DbSettings


def create_app_engine(url: str | None = None, *, echo: bool | None = None) -> Engine:
    settings = DbSettings()
    return create_engine(
        url or settings.database_url,
        echo=settings.sql_echo if echo is None else echo,
        pool_pre_ping=True,
        future=True,
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


@contextmanager
def with_tenant(session: Session, tenant_id: str | UUID) -> Iterator[Session]:
    """Mở giao dịch gắn `SET LOCAL app.tenant_id` để PostgreSQL FORCE RLS tự động cô lập dữ liệu.

    Mọi thao tác trên 16 bảng nghiệp vụ bắt buộc đi qua helper này.
    `SET LOCAL` tự động hết hiệu lực khi transaction COMMIT hoặc ROLLBACK, tránh rò rỉ tenant giữa các connection trong pool.
    """
    normalized = str(UUID(str(tenant_id)))
    with session.begin():
        session.execute(text("SELECT set_config('app.tenant_id', :tid, true)"), {"tid": normalized})
        yield session
