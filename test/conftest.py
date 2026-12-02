# Copyright (c) 2025-present Rayakame

# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:

# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.

# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""Pytest fixtures and database lifecycle management for E2E suites."""

from __future__ import annotations

import asyncio
import pathlib
import sqlite3
import sys
import typing
import urllib.parse

import aiosqlite
import asyncmy
import asyncpg
import psycopg
import psycopg.rows
import pymysql
import pytest
import pytest_asyncio
import turso
import turso.aio

from test.e2e.harness import load_module

if typing.TYPE_CHECKING:
    import collections.abc

ASYNCPG_PATH = pathlib.Path(__file__).parent / "driver_asyncpg"
PSYCOPG_ASYNC_PATH = pathlib.Path(__file__).parent / "driver_psycopg_async"
PSYCOPG_SYNC_PATH = pathlib.Path(__file__).parent / "driver_psycopg_sync"
AIOSQLITE_PATH = pathlib.Path(__file__).parent / "driver_aiosqlite"
SQLITE3_PATH = pathlib.Path(__file__).parent / "driver_sqlite3"
TURSO_SYNC_PATH = pathlib.Path(__file__).parent / "driver_turso_sync"
TURSO_ASYNC_PATH = pathlib.Path(__file__).parent / "driver_turso_async"
PYMYSQL_PATH = pathlib.Path(__file__).parent / "driver_pymysql"
ASYNCMY_PATH = pathlib.Path(__file__).parent / "driver_asyncmy"

_used_engines: set[str] = set()

# All postgres suites share the same tables, so their session teardowns must
# clean the same list; a single constant keeps them from diverging.
_POSTGRES_CLEANUP: typing.Final = """
    DELETE FROM test_postgres_types;
    DELETE FROM test_inner_postgres_types;
    DELETE FROM test_type_override;
    DELETE FROM test_copy_from;
    DELETE FROM test_copy_override;
    DELETE FROM test_converters;
    DELETE FROM test_converter_array;
    DELETE FROM test_field_namings;
    DELETE FROM test_invalid_identifiers;
    DELETE FROM test_enum_types;
    DELETE FROM test_enum_override;
    DELETE FROM "3rd_party_stats";
"""


# Both MySQL suites share the same tables, so their session teardowns must
# clean the same list; DELETE keeps the AUTO_INCREMENT counters, which the
# suites therefore never assert on.
_MYSQL_CLEANUP: typing.Final = (
    "DELETE FROM test_mysql_types",
    "DELETE FROM test_inner_mysql_types",
    "DELETE FROM test_type_override",
    "DELETE FROM test_enum_override",
    "DELETE FROM test_case_sensitivity",
    "DELETE FROM test_reserved_args",
    "DELETE FROM test_execlastid",
    "DELETE FROM test_field_namings",
    "DELETE FROM test_invalid_identifiers",
    "DELETE FROM `3rd_party_stats`",
    "DELETE FROM test_slice",
    "DELETE FROM test_converters",
    "DELETE FROM test_dbtype_override",
)


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--db",
        action="store",
        default="postgresql://root:187187@localhost:5432/root",
        help="the PostgreSQL URI used by postgres E2E suites",
    )
    parser.addoption(
        "--sqlite-db",
        action="store",
        default=":memory:",
        help="the SQLite database path or ':memory:' for sqlite3/aiosqlite suites",
    )
    parser.addoption(
        "--mysql-db",
        action="store",
        default="mysql://root:187187@localhost:3306/root",
        help="the MySQL URI used by mysql E2E suites",
    )


def get_dsn(config: pytest.Config) -> str:
    dsn = config.getoption("--db")
    if dsn is None or not isinstance(dsn, str):
        msg = "--db option is missing"
        raise ValueError(msg)
    return dsn


def get_mysql_kwargs(config: pytest.Config) -> dict[str, typing.Any]:
    dsn = config.getoption("--mysql-db")
    if dsn is None or not isinstance(dsn, str):
        msg = "--mysql-db option is missing"
        raise ValueError(msg)
    parsed = urllib.parse.urlsplit(dsn)
    return {
        "host": parsed.hostname or "localhost",
        "port": parsed.port or 3306,
        "user": urllib.parse.unquote(parsed.username or "root"),
        "password": urllib.parse.unquote(parsed.password or ""),
        "database": urllib.parse.unquote(parsed.path.lstrip("/")) or "root",
    }


def _mysql_statements(schema: str) -> list[str]:
    return [stmt for stmt in schema.split(";") if stmt.strip()]


def get_sqlite_dsn(config: pytest.Config) -> str:
    dsn = config.getoption("--sqlite-db")
    if dsn is None or not isinstance(dsn, str):
        msg = "--sqlite-db option is missing"
        raise ValueError(msg)
    return dsn


if sys.platform == "win32":

    @pytest.fixture(scope="session")
    def event_loop_policy() -> asyncio.AbstractEventLoopPolicy:
        return asyncio.WindowsSelectorEventLoopPolicy()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def asyncpg_conn(
    request: pytest.FixtureRequest,
) -> collections.abc.AsyncGenerator[asyncpg.Connection[asyncpg.Record], typing.Any]:
    _used_engines.add("postgres")
    dsn = get_dsn(request.config)
    conn = await asyncpg.connect(dsn)
    await conn.execute((ASYNCPG_PATH / "schema.sql").read_text())
    yield conn
    await conn.execute(_POSTGRES_CLEANUP)
    await conn.close()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def psycopg_async_conn(
    request: pytest.FixtureRequest,
) -> collections.abc.AsyncGenerator[psycopg.AsyncConnection[psycopg.rows.TupleRow], typing.Any]:
    # psycopg snapshots the global adapters registry at connect() time; import a
    # generated module first so its raw-text json/jsonb loader is registered.
    load_module("psycopg_async", "dataclass", "functions", "queries")
    _used_engines.add("postgres")
    dsn = get_dsn(request.config)
    conn = await psycopg.AsyncConnection.connect(dsn, autocommit=True)
    schema = typing.cast("typing.LiteralString", (PSYCOPG_ASYNC_PATH / "schema.sql").read_text())
    await conn.execute(schema)
    yield conn
    await conn.execute(_POSTGRES_CLEANUP)
    await conn.close()


@pytest.fixture(scope="session")
def psycopg_sync_conn(
    request: pytest.FixtureRequest,
) -> collections.abc.Generator[psycopg.Connection[psycopg.rows.TupleRow], typing.Any]:
    # psycopg snapshots the global adapters registry at connect() time; import a
    # generated module first so its raw-text json/jsonb loader is registered.
    load_module("psycopg_sync", "dataclass", "functions", "queries")
    _used_engines.add("postgres")
    dsn = get_dsn(request.config)
    conn = psycopg.connect(dsn, autocommit=True)
    schema = typing.cast("typing.LiteralString", (PSYCOPG_SYNC_PATH / "schema.sql").read_text())
    conn.execute(schema)
    yield conn
    conn.execute(_POSTGRES_CLEANUP)
    conn.close()


@pytest.fixture(scope="session")
def sqlite3_conn(
    request: pytest.FixtureRequest,
) -> collections.abc.Generator[sqlite3.Connection, typing.Any]:
    dsn = get_sqlite_dsn(request.config)
    if dsn != ":memory:":
        _used_engines.add("sqlite_file")
    conn = sqlite3.connect(dsn, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.executescript((SQLITE3_PATH / "schema.sql").read_text())
    conn.commit()
    yield conn
    conn.executescript(
        "DELETE FROM test_sqlite_types;DELETE FROM test_inner_sqlite_types;DELETE FROM test_override_conversion;DELETE FROM test_type_override;DELETE FROM test_case_sensitivity;DELETE FROM test_reserved_args;DELETE FROM test_unknown_override;DELETE FROM test_any_param;DELETE FROM test_slice;",
    )
    conn.commit()
    conn.close()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def aiosqlite_conn(
    request: pytest.FixtureRequest,
) -> collections.abc.AsyncGenerator[aiosqlite.Connection, typing.Any]:
    dsn = get_sqlite_dsn(request.config)
    if dsn != ":memory:":
        _used_engines.add("sqlite_file")
    conn = await aiosqlite.connect(dsn, detect_types=sqlite3.PARSE_DECLTYPES)
    await conn.executescript((AIOSQLITE_PATH / "schema.sql").read_text())
    await conn.commit()
    yield conn
    await conn.executescript("DELETE FROM test_sqlite_types;DELETE FROM test_inner_sqlite_types;DELETE FROM test_type_override;DELETE FROM test_slice;")
    await conn.commit()
    await conn.close()


@pytest.fixture(scope="session")
def turso_sync_conn() -> collections.abc.Generator[turso.Connection, typing.Any]:
    conn = turso.connect(":memory:")
    conn.executescript((TURSO_SYNC_PATH / "schema.sql").read_text())
    conn.commit()
    yield conn
    conn.close()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def turso_async_conn() -> collections.abc.AsyncGenerator[turso.aio.Connection, typing.Any]:
    conn = await turso.aio.connect(":memory:")
    await conn.executescript((TURSO_ASYNC_PATH / "schema.sql").read_text())
    await conn.commit()
    yield conn
    await conn.close()


@pytest.fixture(scope="session")
def pymysql_conn(
    request: pytest.FixtureRequest,
) -> collections.abc.Generator[pymysql.Connection, typing.Any]:
    _used_engines.add("mysql")
    conn = pymysql.connect(autocommit=True, **get_mysql_kwargs(request.config))
    with conn.cursor() as cur:
        for stmt in _mysql_statements((PYMYSQL_PATH / "schema.sql").read_text()):
            cur.execute(stmt)
    yield conn
    with conn.cursor() as cur:
        for stmt in _MYSQL_CLEANUP:
            cur.execute(stmt)
    conn.close()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def asyncmy_conn(
    request: pytest.FixtureRequest,
) -> collections.abc.AsyncGenerator[asyncmy.Connection, typing.Any]:
    _used_engines.add("mysql")
    conn = await asyncmy.connect(autocommit=True, **get_mysql_kwargs(request.config))  # pyright: ignore[reportUnknownMemberType]
    async with conn.cursor() as cur:
        for stmt in _mysql_statements((ASYNCMY_PATH / "schema.sql").read_text()):
            await cur.execute(stmt)  # pyright: ignore[reportUnknownMemberType]
    yield conn
    async with conn.cursor() as cur:
        for stmt in _MYSQL_CLEANUP:
            await cur.execute(stmt)  # pyright: ignore[reportUnknownMemberType]
    await conn.ensure_closed()


def _pymysql_delete_all(config: pytest.Config) -> None:
    conn = pymysql.connect(autocommit=True, **get_mysql_kwargs(config))
    with conn.cursor() as cur:
        for stmt in _mysql_statements((PYMYSQL_PATH / "schema.sql").read_text()):
            cur.execute(stmt)
        for stmt in _MYSQL_CLEANUP:
            cur.execute(stmt)
    conn.close()


async def _asyncpg_delete_all(dsn: str) -> None:
    conn = await asyncpg.connect(dsn)
    await conn.execute(
        """
        DELETE FROM test_postgres_types;
        DELETE FROM test_inner_postgres_types;
        DELETE FROM test_type_override;
        DELETE FROM test_copy_from;
        DROP TABLE IF EXISTS test_copy_override;
        DROP TABLE IF EXISTS test_invalid_identifiers;
        DROP TABLE IF EXISTS "3rd_party_stats";
        """,
    )
    await conn.close()


async def _aiosqlite_delete_all(dsn: str) -> None:
    conn = await aiosqlite.connect(dsn, detect_types=sqlite3.PARSE_DECLTYPES)
    await conn.executescript(
        """
        DELETE FROM test_sqlite_types;
        DELETE FROM test_inner_sqlite_types;
        DELETE FROM test_type_override;
        DROP TABLE IF EXISTS test_slice;
        DROP TABLE IF EXISTS test_override_conversion;
        DROP TABLE IF EXISTS test_case_sensitivity;
        DROP TABLE IF EXISTS test_reserved_args;
        DROP TABLE IF EXISTS test_unknown_override;
        DROP TABLE IF EXISTS test_any_param;
        """,
    )
    await conn.commit()
    await conn.close()


def pytest_sessionfinish(session: pytest.Session, exitstatus: pytest.ExitCode) -> None:  # ruff:ignore[unused-function-argument]
    """Clean up only the database engines whose fixtures actually ran."""

    async def _cleanup_async() -> None:
        if "postgres" in _used_engines:
            await _asyncpg_delete_all(get_dsn(session.config))
        if "sqlite_file" in _used_engines:
            await _aiosqlite_delete_all(get_sqlite_dsn(session.config))

    if "postgres" in _used_engines or "sqlite_file" in _used_engines:
        asyncio.run(_cleanup_async())
    if "mysql" in _used_engines:
        _pymysql_delete_all(session.config)
