"""MVP baseline: 16 bảng cốt lõi + FORCE RLS + Ledger partial unique index + append-only audit_logs.

Revision ID: 0001_mvp_16_tables_rls
Revises:
Create Date: 2026-12-26
"""

from __future__ import annotations

from alembic import op

from db.models import MVP_TABLES, Base
from db.rls import build_grants_statements, build_rls_statements

revision: str = "0001_mvp_16_tables_rls"
down_revision: str | None = None
branch_labels: tuple[str, ...] | None = None
depends_on: tuple[str, ...] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, checkfirst=True)
    for stmt in build_rls_statements(MVP_TABLES):
        op.execute(stmt)
    for stmt in build_grants_statements("app_user", MVP_TABLES):
        op.execute(stmt)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind, checkfirst=True)
