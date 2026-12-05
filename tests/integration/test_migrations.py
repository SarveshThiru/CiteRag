"""Alembic migrations must round-trip on a real Postgres+pgvector database (G4)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import asyncpg
import pytest
from sqlalchemy.engine import make_url

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]


def _alembic(database_url: str, *command: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "CITERAG_DATABASE_URL": database_url}
    return subprocess.run(
        [sys.executable, "-m", "alembic", *command],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


async def _connect(url: object, database: str) -> asyncpg.Connection:
    parsed = make_url(str(url))
    return await asyncpg.connect(
        user=parsed.username,
        password=parsed.password,
        host=parsed.host,
        port=parsed.port,
        database=database,
    )


async def test_migrations_upgrade_downgrade_upgrade(database_url: str) -> None:
    name = f"citerag_mig_{uuid4().hex[:8]}"
    admin = await _connect(database_url, "postgres")
    try:
        await admin.execute(f'CREATE DATABASE "{name}"')
    finally:
        await admin.close()

    target = make_url(database_url).set(database=name).render_as_string(hide_password=False)
    try:
        for command in (("upgrade", "head"), ("downgrade", "base"), ("upgrade", "head")):
            completed = _alembic(target, *command)
            assert completed.returncode == 0, completed.stderr
        connection = await _connect(target, name)
        try:
            assert await connection.fetchval("SELECT to_regclass('public.chunks')") is not None
            assert await connection.fetchval("SELECT to_regclass('public.documents')") is not None
        finally:
            await connection.close()
    finally:
        admin = await _connect(database_url, "postgres")
        try:
            await admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        finally:
            await admin.close()
