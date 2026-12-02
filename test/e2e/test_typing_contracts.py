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
"""Static pyright strict typing contracts for generated code across drivers and models."""

from __future__ import annotations

import typing

if typing.TYPE_CHECKING:
    import collections
    import collections.abc
    import datetime
    import pathlib
    import sqlite3

    import aiosqlite
    import asyncmy
    import asyncpg
    import psycopg
    import psycopg.rows
    import pymysql
    import turso
    import turso.aio

    from test._generated.driver_aiosqlite.attrs.classes import models as aiosqlite_attrs_models
    from test._generated.driver_aiosqlite.attrs.classes import queries as aiosqlite_attrs_queries
    from test._generated.driver_asyncmy.pydantic.classes import models as asyncmy_pydantic_models
    from test._generated.driver_asyncmy.pydantic.classes import queries as asyncmy_pydantic_queries
    from test._generated.driver_asyncpg.dataclass.functions import enums as pg_enums
    from test._generated.driver_asyncpg.dataclass.functions import models as pg_dc_models
    from test._generated.driver_asyncpg.dataclass.functions import queries as pg_dc_queries
    from test._generated.driver_asyncpg.dataclass.functions import queries_converters as pg_dc_conv
    from test._generated.driver_asyncpg.msgspec.classes import models as pg_ms_models
    from test._generated.driver_asyncpg.msgspec.classes import queries as pg_ms_queries
    from test._generated.driver_asyncpg.omit_tc.classes import queries_enum_override as pg_omit_tc_cls
    from test._generated.driver_psycopg_async.dataclass.classes import queries as psycopg_async_queries
    from test._generated.driver_psycopg_sync.dataclass.functions import models as psycopg_sync_models
    from test._generated.driver_psycopg_sync.dataclass.functions import queries as psycopg_sync_queries
    from test._generated.driver_pymysql.dataclass.classes import models as pymysql_cls_models
    from test._generated.driver_pymysql.dataclass.classes import queries as pymysql_cls_queries
    from test._generated.driver_pymysql.dataclass.functions import models as pymysql_fn_models
    from test._generated.driver_pymysql.dataclass.functions import queries as pymysql_fn_queries
    from test._generated.driver_sqlite3.dataclass.functions import models as sqlite3_models
    from test._generated.driver_sqlite3.dataclass.functions import queries as sqlite3_queries
    from test._generated.driver_turso_async.dataclass.functions import queries as turso_async_queries
    from test._generated.driver_turso_sync.dataclass.classes import queries as turso_sync_queries
    from test.converters import Preferences

    async def check_asyncpg_contracts(conn: asyncpg.Connection[asyncpg.Record]) -> None:
        one = await pg_dc_queries.get_one_test_postgres_type(conn=conn, id_=1)
        typing.assert_type(one, pg_dc_models.TestPostgresType | None)

        many_res = pg_dc_queries.get_many_test_postgres_type(conn=conn, id_=1)
        typing.assert_type(many_res, pg_dc_queries.QueryResults[pg_dc_models.TestPostgresType])
        many = await many_res
        typing.assert_type(many, collections.abc.Sequence[pg_dc_models.TestPostgresType])
        async for item in many_res:
            typing.assert_type(item, pg_dc_models.TestPostgresType)

        embedded = await pg_dc_queries.get_all_embedded_test_postgres_type(conn=conn, id_=1)
        typing.assert_type(embedded, pg_dc_queries.GetAllEmbeddedTestPostgresTypeRow | None)

        enum_val = await pg_dc_queries.get_one_test_enum_value(conn=conn, id_=1)
        typing.assert_type(enum_val, pg_enums.TestMood | None)

        override_val = await pg_dc_queries.get_one_text_type_override(conn=conn, id_=1)
        typing.assert_type(override_val, collections.UserString | None)

        converted = await pg_dc_conv.get_converted(conn=conn, id_=1)
        if converted is not None:
            typing.assert_type(converted.prefs, Preferences)
            typing.assert_type(converted.maybe_prefs, Preferences | None)
            typing.assert_type(converted.tags, frozenset[str])

        label = await pg_dc_conv.get_converter_array_label(conn=conn, id_=1)
        typing.assert_type(label, pathlib.PurePosixPath | None)

        copied = await pg_dc_queries.test_copy_from(conn=conn, params=[])
        typing.assert_type(copied, int)

        ms_q = pg_ms_queries.Queries(conn=conn)
        typing.assert_type(await ms_q.get_one_test_postgres_type(id_=1), pg_ms_models.TestPostgresType | None)

        omit_q = pg_omit_tc_cls.QueriesEnumOverride(conn=conn)
        typing.assert_type(await omit_q.get_enum_override_mood(id_=1), str | None)

    async def check_psycopg_contracts(
        async_conn: psycopg.AsyncConnection[psycopg.rows.TupleRow],
        sync_conn: psycopg.Connection[psycopg.rows.TupleRow],
    ) -> None:
        aq = psycopg_async_queries.Queries(conn=async_conn)
        typing.assert_type(await aq.update_rows_test_postgres_type(id_=1), int)

        sync_one = psycopg_sync_queries.get_one_test_postgres_type(conn=sync_conn, id_=1)
        typing.assert_type(sync_one, psycopg_sync_models.TestPostgresType | None)
        sync_many = psycopg_sync_queries.get_many_test_postgres_type(conn=sync_conn, id_=1)
        typing.assert_type(sync_many(), collections.abc.Sequence[psycopg_sync_models.TestPostgresType])
        for row in sync_many:
            typing.assert_type(row, psycopg_sync_models.TestPostgresType)

    async def check_sqlite_and_turso_contracts(
        sync_conn: sqlite3.Connection,
        async_conn: aiosqlite.Connection,
        turso_sync_conn: turso.Connection,
        turso_async_conn: turso.aio.Connection,
    ) -> None:
        one = sqlite3_queries.get_one_sqlite_type(conn=sync_conn, id_=1)
        typing.assert_type(one, sqlite3_models.TestSqliteType | None)
        dt = sqlite3_queries.get_one_datetime(conn=sync_conn, id_=1, datetime_test=typing.cast("datetime.datetime", None))
        typing.assert_type(dt, datetime.datetime | None)
        last_id = sqlite3_queries.update_last_id_one_sqlite_type(conn=sync_conn, id_=1)
        typing.assert_type(last_id, int | None)

        aq = aiosqlite_attrs_queries.Queries(conn=async_conn)
        # omit_kwargs_limit=1 allows positional call for 1-arg methods
        typing.assert_type(await aq.get_one_sqlite_type(1), aiosqlite_attrs_models.TestSqliteType | None)

        tsq = turso_sync_queries.Queries(conn=turso_sync_conn)
        typing.assert_type(tsq.update_rows_one_sqlite_type(id_=1), int)

        ta_last = await turso_async_queries.update_last_id_one_sqlite_type(conn=turso_async_conn, id_=1)
        typing.assert_type(ta_last, int | None)

    async def check_mysql_contracts(
        sync_conn: pymysql.Connection,
        async_conn: asyncmy.Connection,
    ) -> None:
        cls_q = pymysql_cls_queries.Queries(conn=sync_conn)
        typing.assert_type(cls_q.get_one_mysql_type(id_=1), pymysql_cls_models.TestMysqlType | None)
        typing.assert_type(cls_q.get_reserved_arg(conn="x"), pymysql_cls_models.TestReservedArg | None)
        typing.assert_type(pymysql_fn_queries.get_reserved_arg(conn=sync_conn, conn_2="x"), pymysql_fn_models.TestReservedArg | None)

        aq = asyncmy_pydantic_queries.Queries(conn=async_conn)
        typing.assert_type(await aq.get_one_mysql_type(id_=1), asyncmy_pydantic_models.TestMysqlType | None)


def test_typing_contracts_typechecked() -> None:
    assert typing.TYPE_CHECKING is False
