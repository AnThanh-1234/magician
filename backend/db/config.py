"""Cấu hình kết nối PostgreSQL tách 3 role: app_user (FORCE RLS), migrator_user (DDL), dbos_sys (schema dbos)."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class DbSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://app_user:app_dev_only@localhost:5432/sad_mvp"
    migrator_database_url: str = "postgresql+psycopg://migrator_user:migrator_dev_only@localhost:5432/sad_mvp"
    dbos_database_url: str = "postgresql+psycopg://dbos_sys:dbos_dev_only@localhost:5432/sad_mvp"
    sql_echo: bool = False
