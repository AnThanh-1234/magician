"""Sinh câu lệnh SQL chuẩn hóa bật FORCE RLS và phân quyền append-only cho 16 bảng MVP."""

from __future__ import annotations

from .models import MVP_TABLES

TENANT_PREDICATE_EXPR = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def build_rls_statements(tables: tuple[str, ...] = MVP_TABLES) -> list[str]:
    """Bật ENABLE + FORCE ROW LEVEL SECURITY và chính sách cô lập fail-closed trên mọi bảng MVP."""
    stmts: list[str] = []
    for table in tables:
        col = "id" if table == "tenants" else "tenant_id"
        stmts.append(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        stmts.append(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;")
        stmts.append(f"DROP POLICY IF EXISTS tenant_isolation_{table} ON {table};")
        stmts.append(
            f"CREATE POLICY tenant_isolation_{table} ON {table} "
            f"USING ({col} = {TENANT_PREDICATE_EXPR}) "
            f"WITH CHECK ({col} = {TENANT_PREDICATE_EXPR});"
        )
    return stmts


def build_grants_statements(app_role: str = "app_user", tables: tuple[str, ...] = MVP_TABLES) -> list[str]:
    """Cấp quyền DML cho `app_user` và khóa append-only (`REVOKE UPDATE, DELETE`) trên `audit_logs`."""
    mutable_tables = ", ".join(t for t in tables if t != "audit_logs")
    return [
        f"""DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{app_role}') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON {mutable_tables} TO {app_role};
        GRANT SELECT, INSERT ON audit_logs TO {app_role};
        REVOKE UPDATE, DELETE ON audit_logs FROM {app_role};
    END IF;
END
$$;"""
    ]
