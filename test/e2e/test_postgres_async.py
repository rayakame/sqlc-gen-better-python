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
"""Parameterized E2E tests for async PostgreSQL drivers (asyncpg, psycopg_async)."""

from __future__ import annotations

import collections
import collections.abc
import dataclasses
import datetime
import decimal
import json
import math
import pathlib
import typing
import uuid

import asyncpg
import psycopg
import psycopg.rows
import pytest
import pytest_asyncio

from test.converters import Preferences
from test.e2e.harness import ALL_MODELS
from test.e2e.harness import ALL_STYLES
from test.e2e.harness import AsyncpgNoRowConn
from test.e2e.harness import PsycopgAsyncNoRowConn
from test.e2e.harness import SuiteTarget
from test.e2e.harness import load_module
from test.e2e.harness import make_target
from test.e2e.harness import next_id

_THIRD_PARTY_TOTAL: typing.Final[int] = 7


@dataclasses.dataclass(frozen=True)
class _PgAsyncCaps:
    conn_type: type[typing.Any]
    ddl_execrows: int
    result_is_str: bool
    no_row_factory: collections.abc.Callable[[], typing.Any]


_CAPS: typing.Final[dict[str, _PgAsyncCaps]] = {
    "asyncpg": _PgAsyncCaps(
        conn_type=asyncpg.Connection,
        ddl_execrows=0,
        result_is_str=True,
        no_row_factory=AsyncpgNoRowConn,
    ),
    "psycopg_async": _PgAsyncCaps(
        conn_type=psycopg.AsyncConnection,
        ddl_execrows=-1,
        result_is_str=False,
        no_row_factory=PsycopgAsyncNoRowConn,
    ),
}

_ASYNC_DRIVERS: typing.Final[tuple[str, ...]] = ("asyncpg", "psycopg_async")
_MATRIX: typing.Final[list[tuple[str, str, str]]] = [(drv, model, style) for drv in _ASYNC_DRIVERS for model in ALL_MODELS for style in ALL_STYLES]


def _make_sample_model(target: SuiteTarget, row_id: int) -> typing.Any:
    return target.models.TestPostgresType(
        id_=row_id,
        serial_test=1,
        serial4_test=2,
        bigserial_test=3,
        smallserial_test=4,
        int_test=123,
        bigint_test=123_456_789_012_345,
        smallint_test=12,
        float_test=math.pi,
        double_precision_test=math.e,
        real_test=3.25,
        numeric_test=decimal.Decimal("12345.6789"),
        money_test="$99.99",
        bool_test=True,
        json_test='{"foo": "bar"}',
        jsonb_test='{"foo": "bar", "active": true}',
        bytea_test=memoryview(b"\x00\x01\x02hello"),
        date_test=datetime.date(2025, 1, 1),
        time_test=datetime.time(14, 30, 0),
        timetz_test=datetime.time(14, 30, 0, tzinfo=datetime.UTC),
        timestamp_test=datetime.datetime(2025, 1, 1, 14, 30, 0),
        timestamptz_test=datetime.datetime(2025, 1, 1, 14, 30, 0, tzinfo=datetime.UTC),
        interval_test=datetime.timedelta(days=1, hours=2, minutes=30),
        text_test="Lorem ipsum",
        varchar_test="Example varchar",
        bpchar_test="ABCDEFGHIJ",
        char_test="X",
        citext_test="CaseInsensitive",
        uuid_test=uuid.UUID("12345678-1234-5678-1234-567812345678"),
        inet_test="192.168.1.1",
        cidr_test="192.168.100.0/24",
        macaddr_test="08:00:2b:01:02:03",
        macaddr8_test="08:00:2b:ff:fe:01:02:03",
        ltree_test="Top.Science.Astronomy",
        lquery_test="*.Astronomy.*",
        ltxtquery_test="Astro* & Stars",
    )


def _make_inner_model(target: SuiteTarget, main: typing.Any) -> typing.Any:
    return target.models.TestInnerPostgresType(
        table_id=main.id_,
        serial_test=main.serial_test,
        serial4_test=main.serial4_test,
        bigserial_test=main.bigserial_test,
        smallserial_test=main.smallserial_test,
        int_test=None,
        bigint_test=None,
        smallint_test=None,
        float_test=None,
        double_precision_test=None,
        real_test=None,
        numeric_test=None,
        money_test=None,
        bool_test=None,
        json_test=None,
        jsonb_test=None,
        bytea_test=None,
        date_test=None,
        time_test=None,
        timetz_test=None,
        timestamp_test=None,
        timestamptz_test=None,
        interval_test=None,
        text_test=None,
        varchar_test=None,
        bpchar_test=None,
        char_test=None,
        citext_test=None,
        uuid_test=None,
        inet_test=None,
        cidr_test=None,
        macaddr_test=None,
        macaddr8_test=None,
        ltree_test=None,
        lquery_test=None,
        ltxtquery_test=None,
    )


def _insert_kwargs(model: typing.Any, *, id_key: str = "id_") -> dict[str, typing.Any]:
    return {
        id_key: getattr(model, id_key),
        "serial_test": model.serial_test,
        "serial4_test": model.serial4_test,
        "bigserial_test": model.bigserial_test,
        "smallserial_test": model.smallserial_test,
        "int_test": model.int_test,
        "bigint_test": model.bigint_test,
        "smallint_test": model.smallint_test,
        "float_test": model.float_test,
        "double_precision_test": model.double_precision_test,
        "real_test": model.real_test,
        "numeric_test": model.numeric_test,
        "money_test": model.money_test,
        "bool_test": model.bool_test,
        "json_test": model.json_test,
        "jsonb_test": model.jsonb_test,
        "bytea_test": model.bytea_test,
        "date_test": model.date_test,
        "time_test": model.time_test,
        "timetz_test": model.timetz_test,
        "timestamp_test": model.timestamp_test,
        "timestamptz_test": model.timestamptz_test,
        "interval_test": model.interval_test,
        "text_test": model.text_test,
        "varchar_test": model.varchar_test,
        "bpchar_test": model.bpchar_test,
        "char_test": model.char_test,
        "citext_test": model.citext_test,
        "uuid_test": model.uuid_test,
        "inet_test": model.inet_test,
        "cidr_test": model.cidr_test,
        "macaddr_test": model.macaddr_test,
        "macaddr8_test": model.macaddr8_test,
        "ltree_test": model.ltree_test,
        "lquery_test": model.lquery_test,
        "ltxtquery_test": model.ltxtquery_test,
    }


async def _exec_raw(target: SuiteTarget, asyncpg_sql: str, psycopg_sql: str, *args: typing.Any) -> None:
    if target.driver == "asyncpg":
        await target.conn.execute(asyncpg_sql, *args)
    else:
        await target.conn.execute(psycopg_sql, args)


@pytest.fixture(params=_MATRIX, ids=[f"{d}-{m}-{s}" for d, m, s in _MATRIX])
def target(
    request: pytest.FixtureRequest,
    asyncpg_conn: asyncpg.Connection[asyncpg.Record],
    psycopg_async_conn: psycopg.AsyncConnection[psycopg.rows.TupleRow],
) -> SuiteTarget:
    driver, model_type, style = request.param
    conn = asyncpg_conn if driver == "asyncpg" else psycopg_async_conn
    return make_target(driver, model_type, style, conn, has_enums=True)


@pytest_asyncio.fixture(loop_scope="session")
async def seeded(
    target: SuiteTarget,
) -> collections.abc.AsyncGenerator[tuple[SuiteTarget, typing.Any, typing.Any], None]:
    q = target.queries()
    main = _make_sample_model(target, next_id())
    inner = _make_inner_model(target, main)
    await q.create_one_test_postgres_type(**_insert_kwargs(main))
    await q.create_one_test_postgres_inner_type(**_insert_kwargs(inner, id_key="table_id"))
    try:
        yield target, main, inner
    finally:
        await q.delete_one_test_postgres_type(id_=main.id_)
        await q.delete_one_test_postgres_inner_type(table_id=inner.table_id)


def test_conn_property(target: SuiteTarget) -> None:
    q = target.queries()
    assert isinstance(q.conn, _CAPS[target.driver].conn_type)


@pytest.mark.asyncio(loop_scope="session")
async def test_get_one_embedded_and_missing(seeded: tuple[SuiteTarget, typing.Any, typing.Any]) -> None:
    target, main, inner = seeded
    q = target.queries()

    got_main = await q.get_one_test_postgres_type(id_=main.id_)
    assert isinstance(got_main, target.models.TestPostgresType)
    assert got_main == main
    assert await q.get_one_test_postgres_type(id_=0) is None

    got_inner = await q.get_one_inner_test_postgres_type(table_id=inner.table_id)
    assert isinstance(got_inner, target.models.TestInnerPostgresType)
    assert got_inner == inner
    assert await q.get_one_inner_test_postgres_type(table_id=0) is None

    got_ts = await q.get_one_test_timestamp_postgres_type(id_=main.id_)
    assert isinstance(got_ts, datetime.datetime)
    assert got_ts == main.timestamp_test
    assert await q.get_one_test_timestamp_postgres_type(id_=0) is None

    got_bytea = await q.get_one_test_bytea_postgres_type(id_=main.id_)
    assert isinstance(got_bytea, memoryview)
    assert got_bytea == main.bytea_test
    assert await q.get_one_test_bytea_postgres_type(id_=0) is None

    embedded = await q.get_embedded_test_postgres_type(id_=main.id_)
    assert isinstance(embedded, q.module.GetEmbeddedTestPostgresTypeRow)
    assert embedded.id_ == main.id_
    assert embedded.uuid_test == main.uuid_test
    assert embedded.test_inner_postgres_type == inner
    assert await q.get_embedded_test_postgres_type(id_=0) is None

    all_embedded = await q.get_all_embedded_test_postgres_type(id_=main.id_)
    assert isinstance(all_embedded, q.module.GetAllEmbeddedTestPostgresTypeRow)
    assert all_embedded.test_postgres_type == main
    assert all_embedded.test_inner_postgres_type == inner
    assert await q.get_all_embedded_test_postgres_type(id_=0) is None


@pytest.mark.asyncio(loop_scope="session")
async def test_many_and_iterator(seeded: tuple[SuiteTarget, typing.Any, typing.Any]) -> None:
    target, main, _inner = seeded
    q = target.queries()

    assert list(await q.get_many_test_postgres_type(id_=main.id_)) == [main]
    assert list(await q.get_many_test_timestamp_postgres_type(id_=main.id_)) == [main.timestamp_test]
    assert list(await q.get_many_test_bytea_postgres_type(id_=main.id_)) == [main.bytea_test]

    async with q.conn.transaction():
        seen = [row async for row in q.get_many_test_iterator_postgres_type(id_=main.id_)]
    assert seen == [main]


@pytest.mark.asyncio(loop_scope="session")
async def test_execresult_execrows_and_copyfrom(target: SuiteTarget) -> None:
    caps = _CAPS[target.driver]
    q = target.queries()

    res_model = _make_sample_model(target, next_id())
    ins = await q.create_result_one_test_postgres_type(**_insert_kwargs(res_model))
    upd = await q.update_result_test_postgres_type(id_=res_model.id_)
    dl = await q.delete_one_result_test_postgres_type(id_=res_model.id_)
    if caps.result_is_str:
        assert ins == "INSERT 0 1"
        assert upd == "UPDATE 1"
        assert dl == "DELETE 1"
    else:
        assert ins.statusmessage == "INSERT 0 1"
        assert upd.statusmessage == "UPDATE 1"
        assert dl.statusmessage == "DELETE 1"

    rows_model = _make_sample_model(target, next_id())
    assert await q.create_rows_one_test_postgres_type(**_insert_kwargs(rows_model)) == 1
    assert await q.update_rows_test_postgres_type(id_=rows_model.id_) == 1
    assert await q.delete_one_rows_test_postgres_type(id_=rows_model.id_) == 1

    ddl_rows = await q.create_rows_table()
    await target.conn.execute("DROP TABLE test_create_rows_table;")
    assert ddl_rows == caps.ddl_execrows

    copy_ids = [next_id(), next_id(), next_id()]
    copy_rows = [q.module.TestCopyFromParams(id_=cid, int_test=123, float_test=math.pi) for cid in copy_ids]
    try:
        assert await q.test_copy_from(params=copy_rows) == len(copy_rows)
    finally:
        await _exec_raw(
            target,
            "DELETE FROM test_copy_from WHERE id = ANY($1::int[])",
            "DELETE FROM test_copy_from WHERE id = ANY(%s)",
            copy_ids,
        )


@pytest.mark.asyncio(loop_scope="session")
async def test_type_override_roundtrip(target: SuiteTarget) -> None:
    q = target.queries()
    row_id = next_id()
    override = target.models.TestTypeOverride(id_=row_id, text_test=collections.UserString("Test"))
    await q.insert_type_override(id_=override.id_, text_test=override.text_test)
    try:
        assert await q.get_one_type_override(id_=row_id) == override
        assert await q.get_one_type_override(id_=0) is None
        assert list(await q.get_many_type_override(id_=row_id)) == [override]

        assert await q.get_one_text_type_override(id_=row_id) == override.text_test
        assert await q.get_one_text_type_override(id_=0) is None
        assert list(await q.get_many_text_type_override(id_=row_id)) == [override.text_test]
    finally:
        await q.delete_type_override(id_=row_id)


@pytest.mark.asyncio(loop_scope="session")
async def test_enums_and_enum_override(target: SuiteTarget) -> None:
    caps = _CAPS[target.driver]
    q = target.queries()
    eo_q = target.queries("queries_enum_override", "QueriesEnumOverride")
    assert isinstance(eo_q.conn, caps.conn_type)

    assert target.enums.TestMood.VALUE_24H.value == "24h"
    assert target.enums.TestMood("24h") is target.enums.TestMood.VALUE_24H
    assert target.enums.TestMood.VALUE__HIDDEN.value == "_hidden"

    enum_id = next_id()
    await q.insert_one_test_enum_type(id_=enum_id, mood=target.enums.TestMood.HAPPY, maybe_mood=None)
    try:
        got = await q.get_one_test_enum_type(id_=enum_id)
        assert got is not None
        assert got.mood is target.enums.TestMood.HAPPY
        assert got.maybe_mood is None
        assert await q.get_one_test_enum_value(id_=enum_id) is target.enums.TestMood.HAPPY
        assert await q.get_one_test_enum_type(id_=0) is None
        assert await q.get_one_test_enum_value(id_=0) is None
        many = await q.get_many_test_enum_types()
        assert any(row.id_ == enum_id and row.mood is target.enums.TestMood.HAPPY for row in many)
    finally:
        assert await q.delete_one_test_enum_type(id_=enum_id) == 1

    eo_id = next_id()
    await eo_q.insert_enum_override(id_=eo_id, mood_test="happy")
    try:
        mood = await eo_q.get_enum_override_mood(id_=eo_id)
        assert isinstance(mood, str)
        assert mood == "happy"
        assert await eo_q.get_enum_override_mood(id_=0) is None

        rows = await eo_q.list_enum_override_by_ids(dollar_1=[eo_id])
        assert len(rows) == 1
        assert rows[0].mood_test == "happy"
        assert list(await eo_q.list_enum_override_by_ids(dollar_1=[0])) == []

        async with eo_q.conn.transaction():
            seen = {row.id_: row.mood_test async for row in eo_q.list_enum_override_by_ids(dollar_1=[eo_id])}
        assert seen == {eo_id: "happy"}

        count = await eo_q.count_enum_override_by_moods(dollar_1=[target.enums.TestMood.HAPPY, target.enums.TestMood.SAD])
        assert count == 1
        assert await eo_q.with_conn(caps.no_row_factory()).count_enum_override_by_moods(dollar_1=[target.enums.TestMood.HAPPY]) is None
    finally:
        await _exec_raw(
            target,
            "DELETE FROM test_enum_override WHERE id = $1",
            "DELETE FROM test_enum_override WHERE id = %s",
            eo_id,
        )


@pytest.mark.asyncio(loop_scope="session")
async def test_copy_override_field_namings_and_invalid_identifiers(target: SuiteTarget) -> None:
    caps = _CAPS[target.driver]

    # queries_copy_override
    co_q = target.queries("queries_copy_override", "QueriesCopyOverride")
    assert isinstance(co_q.conn, caps.conn_type)
    await co_q.delete_copy_override_rows()
    try:
        params = [
            co_q.module.CopyOverrideRowsParams(id_=1, amount=12.5, co_l="a"),
            co_q.module.CopyOverrideRowsParams(id_=2, amount=0.25, co_l="b"),
        ]
        assert await co_q.copy_override_rows(params=params) == len(params)
        assert await co_q.count_copy_override_rows() == len(params)
        assert await co_q.with_conn(caps.no_row_factory()).count_copy_override_rows() is None
    finally:
        await co_q.delete_copy_override_rows()
    assert await co_q.count_copy_override_rows() == 0

    # queries_field_namings
    fn_q = target.queries("queries_field_namings", "QueriesFieldNamings")
    assert isinstance(fn_q.conn, caps.conn_type)
    fn_id = next_id()
    await _exec_raw(
        target,
        "INSERT INTO test_field_namings (id, outputs) VALUES ($1, $2::jsonb)",
        "INSERT INTO test_field_namings (id, outputs) VALUES (%s, %s::jsonb)",
        fn_id,
        '{"a": 1}',
    )
    try:
        got_fn = await fn_q.get_field_naming(id_=fn_id)
        assert got_fn is not None
        assert json.loads(got_fn.outputs) == {"a": 1}
        assert await fn_q.get_field_naming(id_=0) is None

        joined = await fn_q.get_joined_field_namings(id_=fn_id)
        assert joined is not None
        assert json.loads(joined.outputs) == {"a": 1}
        assert json.loads(joined.outputs_2) == {"a": 1}
        assert await fn_q.get_joined_field_namings(id_=0) is None

        await fn_q.set_field_naming_outputs(id_=fn_id, outputs='{"a": 2}', outputs_2='{"a": 2}')
        updated_fn = await fn_q.get_field_naming(id_=fn_id)
        assert updated_fn is not None
        assert json.loads(updated_fn.outputs) == {"a": 2}
    finally:
        await _exec_raw(
            target,
            "DELETE FROM test_field_namings WHERE id = $1",
            "DELETE FROM test_field_namings WHERE id = %s",
            fn_id,
        )

    # queries_invalid_identifiers
    inv_q = target.queries("queries_invalid_identifiers", "QueriesInvalidIdentifiers")
    assert isinstance(inv_q.conn, caps.conn_type)
    inv_id = next_id()
    await inv_q.insert_invalid_identifiers(id_=inv_id, column_3p_="3%", new_notes="hello")
    await inv_q.insert_third_party_stat(id_=inv_id, total=_THIRD_PARTY_TOTAL)
    try:
        inv_row = await inv_q.get_invalid_identifiers(id_=inv_id)
        assert inv_row is not None
        assert inv_row.column_3p_ == "3%"
        assert inv_row.new_notes == "hello"
        assert inv_row.column__pct is None
        assert await inv_q.get_invalid_identifiers(id_=0) is None

        stat = await inv_q.get_third_party_stat(id_=inv_id)
        assert isinstance(stat, target.models.Model3RdPartyStat)
        assert stat.total == _THIRD_PARTY_TOTAL
        assert await inv_q.get_third_party_stat(id_=0) is None
    finally:
        await _exec_raw(
            target,
            "DELETE FROM test_invalid_identifiers WHERE id = $1",
            "DELETE FROM test_invalid_identifiers WHERE id = %s",
            inv_id,
        )
        await _exec_raw(
            target,
            'DELETE FROM "3rd_party_stats" WHERE id = $1',
            'DELETE FROM "3rd_party_stats" WHERE id = %s',
            inv_id,
        )


@pytest.mark.asyncio(loop_scope="session")
@pytest.mark.parametrize("driver", _ASYNC_DRIVERS)
async def test_converters(
    driver: str,
    asyncpg_conn: asyncpg.Connection[asyncpg.Record],
    psycopg_async_conn: psycopg.AsyncConnection[psycopg.rows.TupleRow],
) -> None:
    conn = asyncpg_conn if driver == "asyncpg" else psycopg_async_conn
    target = make_target(driver, "dataclass", "functions", conn, has_enums=True)
    q = target.queries("queries_converters")

    row_id = next_id()
    row_id_2 = next_id()
    arr_id = next_id()
    dark_prefs = Preferences(theme="dark", notifications=True)
    light_prefs = Preferences(theme="light", notifications=False)
    sepia_prefs = Preferences(theme="sepia", notifications=True)
    await q.insert_converted(id_=row_id, prefs=dark_prefs, maybe_prefs=None, tags=frozenset({"b", "a"}))
    await q.insert_converted(id_=row_id_2, prefs=light_prefs, maybe_prefs=sepia_prefs, tags=frozenset())
    await q.insert_converter_array_row(id_=arr_id, label=pathlib.PurePosixPath("a/b"))
    try:
        got = await q.get_converted(id_=row_id)
        assert got is not None
        assert got.prefs == dark_prefs
        assert got.maybe_prefs is None
        assert got.tags == frozenset({"a", "b"})
        assert await q.get_converted(id_=0) is None

        got2 = await q.get_converted(id_=row_id_2)
        assert got2 is not None
        assert got2.maybe_prefs == sepia_prefs
        assert got2.tags == frozenset()

        assert list(await q.list_converted_by_tags(tags=frozenset({"a", "b"}))) == [row_id]
        async with conn.transaction():
            seen = [item async for item in q.list_converted_by_tags(tags=frozenset({"a", "b"}))]
        assert seen == [row_id]

        assert await q.get_converter_array_label(id_=arr_id) == pathlib.PurePosixPath("a/b")
        assert await q.get_converter_array_label(id_=0) is None
        assert list(await q.find_converter_array_by_labels(dollar_1=[pathlib.PurePosixPath("a/b"), pathlib.PurePosixPath("c/d")])) == [arr_id]
    finally:
        await q.delete_converted(id_=row_id)
        await q.delete_converted(id_=row_id_2)
        await _exec_raw(
            target,
            "DELETE FROM test_converter_array WHERE id = $1",
            "DELETE FROM test_converter_array WHERE id = %s",
            arr_id,
        )
    assert await q.get_converted(id_=row_id) is None


@pytest.mark.asyncio(loop_scope="session")
@pytest.mark.parametrize("driver", _ASYNC_DRIVERS)
@pytest.mark.parametrize("style", ALL_STYLES)
async def test_omit_typechecking_block(
    driver: str,
    style: str,
    asyncpg_conn: asyncpg.Connection[asyncpg.Record],
    psycopg_async_conn: psycopg.AsyncConnection[psycopg.rows.TupleRow],
) -> None:
    caps = _CAPS[driver]
    conn = asyncpg_conn if driver == "asyncpg" else psycopg_async_conn
    mod = load_module(driver, "omit_tc", style, "queries_enum_override")
    assert mod.INSERT_ENUM_OVERRIDE

    target = make_target(driver, "omit_tc", style, conn, has_enums=True)
    q = target.queries("queries_enum_override", "QueriesEnumOverride")
    assert q.conn is conn

    id1, id2 = next_id(), next_id()
    await q.insert_enum_override(id_=id1, mood_test="happy")
    await q.insert_enum_override(id_=id2, mood_test="sad")
    try:
        assert await q.get_enum_override_mood(id_=id1) == "happy"
        assert await q.get_enum_override_mood(id_=0) is None

        rows = await q.list_enum_override_by_ids(dollar_1=[id1, id2])
        assert {r.id_: r.mood_test for r in rows} == {id1: "happy", id2: "sad"}

        async with q.conn.transaction():
            seen = {r.id_: r.mood_test async for r in q.list_enum_override_by_ids(dollar_1=[id1, id2])}
        assert seen == {id1: "happy", id2: "sad"}

        ids = [id1, id2]
        assert await q.count_enum_override_by_moods(dollar_1=[target.enums.TestMood.HAPPY, target.enums.TestMood.SAD]) == len(ids)
        assert await q.count_enum_override_by_moods(dollar_1=[target.enums.TestMood.VALUE_24H]) == 0
        assert await q.with_conn(caps.no_row_factory()).count_enum_override_by_moods(dollar_1=[target.enums.TestMood.HAPPY]) is None
    finally:
        await _exec_raw(
            target,
            "DELETE FROM test_enum_override WHERE id = ANY($1::int[])",
            "DELETE FROM test_enum_override WHERE id = ANY(%s)",
            [id1, id2],
        )
