"""Kiểm chứng hạ tầng DB MVP: 16 bảng lõi, Ledger partial unique index, FORCE RLS và cô lập chéo tenant."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.schema import CreateIndex, CreateTable

from db.models import MVP_TABLES, Artifact, Base, Tenant, ToolExecutionLedger, User
from db.rls import build_grants_statements, build_rls_statements
from db.session import create_session_factory, with_tenant


def test_mvp_has_exact_16_tables() -> None:
    assert len(MVP_TABLES) == 16
    assert set(Base.metadata.tables.keys()) == set(MVP_TABLES)


def test_every_non_tenant_table_has_non_nullable_tenant_id() -> None:
    for table_name in MVP_TABLES:
        table = Base.metadata.tables[table_name]
        if table_name == "tenants":
            assert "id" in table.c
            continue
        assert "tenant_id" in table.c, f"Bảng '{table_name}' thiếu cột tenant_id"
        assert table.c.tenant_id.nullable is False, f"Cột tenant_id của '{table_name}' phải NOT NULL"


def test_artifacts_composite_primary_key() -> None:
    pk_cols = [c.name for c in Artifact.__table__.primary_key.columns]
    assert pk_cols == ["tenant_id", "artifact_id", "version"]


def test_ledger_partial_unique_index_ddl() -> None:
    indexes = {idx.name: idx for idx in ToolExecutionLedger.__table__.indexes}
    assert "uniq_effective_logical_op" in indexes
    ddl = str(CreateIndex(indexes["uniq_effective_logical_op"]).compile(dialect=postgresql.dialect()))
    assert "CREATE UNIQUE INDEX uniq_effective_logical_op ON tool_execution_ledger" in ddl
    for status in ("PENDING", "DISPATCHING", "UNKNOWN", "SUCCEEDED"):
        assert f"'{status}'" in ddl


def test_all_16_tables_compile_valid_postgresql_ddl() -> None:
    dialect = postgresql.dialect()
    for table_name in MVP_TABLES:
        ddl = str(CreateTable(Base.metadata.tables[table_name]).compile(dialect=dialect))
        assert f"CREATE TABLE {table_name}" in ddl


def test_rls_and_append_only_audit_statements_cover_all_16_tables() -> None:
    rls_sql = "\n".join(build_rls_statements())
    for table_name in MVP_TABLES:
        assert f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY;" in rls_sql
        assert f"ALTER TABLE {table_name} FORCE ROW LEVEL SECURITY;" in rls_sql
        assert f"CREATE POLICY tenant_isolation_{table_name} ON {table_name}" in rls_sql
    grants_sql = "\n".join(build_grants_statements())
    assert "REVOKE UPDATE, DELETE ON audit_logs FROM app_user;" in grants_sql
    assert "GRANT SELECT, INSERT ON audit_logs TO app_user;" in grants_sql


def test_with_tenant_rejects_invalid_uuid() -> None:
    class _DummySession:
        def begin(self):
            raise AssertionError("Không được mở transaction khi tenant_id không hợp lệ")

    with pytest.raises(ValueError), with_tenant(_DummySession(), "not-a-uuid"):  # type: ignore[arg-type]
        pass


@pytest.mark.skipif(
    not (os.getenv("DATABASE_URL") and os.getenv("MIGRATOR_DATABASE_URL")),
    reason="Cần PostgreSQL thật (DATABASE_URL + MIGRATOR_DATABASE_URL) để test FORCE RLS trực tiếp",
)
def test_live_postgres_force_rls_isolation_and_audit_immutability() -> None:
    """Chạy trong Docker hoặc CI có PostgreSQL 16: chứng minh Tenant A không thấy dữ liệu Tenant B."""
    migrator_engine = create_engine(os.environ["MIGRATOR_DATABASE_URL"], future=True)
    app_engine = create_engine(os.environ["DATABASE_URL"], future=True)

    with migrator_engine.begin() as conn:
        Base.metadata.create_all(bind=conn, checkfirst=True)
        for stmt in build_rls_statements():
            conn.execute(text(stmt))
        for stmt in build_grants_statements():
            conn.execute(text(stmt))

    t1, t2 = uuid4(), uuid4()
    u1, u2 = uuid4(), uuid4()
    audit_id = uuid4()
    with migrator_engine.begin() as conn:
        conn.execute(text("INSERT INTO tenants (id, name, plan) VALUES (:id, 'Shop A', 'lite')"), {"id": t1})
        conn.execute(text("INSERT INTO tenants (id, name, plan) VALUES (:id, 'Shop B', 'enterprise')"), {"id": t2})
        conn.execute(
            text("INSERT INTO users (id, tenant_id, email, display_name, role) VALUES (:id, :tid, 'a@a.vn', 'A', 'tenant_admin')"),
            {"id": u1, "tid": t1},
        )
        conn.execute(
            text("INSERT INTO users (id, tenant_id, email, display_name, role) VALUES (:id, :tid, 'b@b.vn', 'B', 'tenant_admin')"),
            {"id": u2, "tid": t2},
        )

    SessionLocal = create_session_factory(app_engine)

    # 1. Fail-closed: không set app.tenant_id -> 0 dòng
    with SessionLocal() as s:
        assert s.query(User).count() == 0

    # 2. Cô lập chéo tenant: Tenant A chỉ thấy đúng user của Tenant A
    with SessionLocal() as s, with_tenant(s, t1):
        emails = [row.email for row in s.query(User).all()]
        assert emails == ["a@a.vn"]
        # Ghi nhật ký append-only hợp lệ
        s.execute(
            text(
                "INSERT INTO audit_logs (id, tenant_id, action, target_type, target_id, details_no_pii, prev_hash, row_hash) "
                "VALUES (:id, :tid, 'test.rls', 'tenant', :tid_s, '{}'::jsonb, '0', '1')"
            ),
            {"id": audit_id, "tid": t1, "tid_s": str(t1)},
        )

    # 3. Cấm UPDATE/DELETE trên audit_logs với app_user
    with pytest.raises(ProgrammingError), SessionLocal() as s, with_tenant(s, t1):
        s.execute(text("DELETE FROM audit_logs WHERE id = :id"), {"id": audit_id})

    # 4. Chặn ghi trùng Ledger ngay lúc INSERT
    wf_id, ver_id, run_id = uuid4(), uuid4(), uuid4()
    with migrator_engine.begin() as conn:
        conn.execute(
            text("INSERT INTO workflows (id, tenant_id, workflow_key, execution_profile) VALUES (:id, :tid, 'wf_1', 'lite')"),
            {"id": wf_id, "tid": t1},
        )
        conn.execute(
            text(
                "INSERT INTO workflow_versions (id, tenant_id, workflow_id, version, graph_ir, resolved_hash) "
                "VALUES (:id, :tid, :wid, 1, '{}'::jsonb, 'abc')"
            ),
            {"id": ver_id, "tid": t1, "wid": wf_id},
        )
        conn.execute(
            text(
                "INSERT INTO workflow_runs (id, tenant_id, workflow_version_id, mode, config_snapshot) "
                "VALUES (:id, :tid, :vid, 'live', '{}'::jsonb)"
            ),
            {"id": run_id, "tid": t1, "vid": ver_id},
        )

    with SessionLocal() as s, with_tenant(s, t1):
        s.add(
            ToolExecutionLedger(
                tenant_id=t1,
                run_id=run_id,
                node_id="send_email",
                item_index=0,
                logical_operation_id="op_1",
                idempotency_key="idem_1",
                capability="email.send",
                status="DISPATCHING",
            )
        )

    with pytest.raises(IntegrityError), SessionLocal() as s, with_tenant(s, t1):
        s.add(
            ToolExecutionLedger(
                tenant_id=t1,
                run_id=run_id,
                node_id="send_email",
                item_index=0,
                logical_operation_id="op_1",
                idempotency_key="idem_1_dup",
                capability="email.send",
                status="PENDING",
            )
        )

    # Dọn dữ liệu test
    with migrator_engine.begin() as conn:
        conn.execute(text("DELETE FROM tenants WHERE id IN (:t1, :t2)"), {"t1": t1, "t2": t2})
        # Kiểm tra Tenant model import không thừa
        assert Tenant.__tablename__ == "tenants"
