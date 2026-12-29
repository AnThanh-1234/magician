-- Khởi tạo 3 role tách quyền & 2 schema tách biệt cho MVP (PostgreSQL 16)
-- 1. migrator_user : chủ sở hữu schema public, chỉ dùng chạy Alembic migration
-- 2. app_user      : NOBYPASSRLS, bị ép FORCE ROW LEVEL SECURITY và không được UPDATE/DELETE audit_logs
-- 3. dbos_sys      : chủ sở hữu schema dbos cho dbos-transact-py, KHÔNG có quyền đọc bảng nghiệp vụ/pii_vault

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'migrator_user') THEN
        CREATE ROLE migrator_user LOGIN PASSWORD 'migrator_dev_only' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_user') THEN
        CREATE ROLE app_user LOGIN PASSWORD 'app_dev_only' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dbos_sys') THEN
        CREATE ROLE dbos_sys LOGIN PASSWORD 'dbos_dev_only' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
    END IF;
END
$$;

-- Cấp quyền trên schema public cho migrator_user (chạy DDL) và USAGE cho app_user (chạy DML có FORCE RLS)
ALTER SCHEMA public OWNER TO migrator_user;
GRANT USAGE ON SCHEMA public TO app_user;
REVOKE ALL ON SCHEMA public FROM PUBLIC;

-- Tách riêng schema dbos cho DBOS durable execution (0 quyền truy cập bảng nghiệp vụ public)
CREATE SCHEMA IF NOT EXISTS dbos AUTHORIZATION dbos_sys;
REVOKE ALL ON SCHEMA dbos FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM dbos_sys;

-- Tạo DB riêng cho Nango OAuth Proxy để không trộn bảng với schema nghiệp vụ
SELECT 'CREATE DATABASE nango'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'nango')\gexec
