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
"""Parameterized E2E tests for async SQLite-family drivers (aiosqlite, turso_async)."""

from __future__ import annotations

import collections
import collections.abc
import dataclasses
import datetime
import decimal
import json
import math
import typing

import aiosqlite
import pytest
import pytest_asyncio
import turso.aio

from test.e2e.harness import ALL_MODELS
from test.e2e.harness import ALL_STYLES
from test.e2e.harness import SuiteTarget
from test.e2e.harness import make_target
from test.e2e.harness import next_id


@dataclasses.dataclass(frozen=True)
class _DriverCaps:
    conn_type: type[typing.Any]
    cursor_type: type[typing.Any]
    ddl_execrows: int
    dml_lastid_is_none: bool
    nvarchar_sample: str


_CAPS: typing.Final[dict[str, _DriverCaps]] = {
    "aiosqlite": _DriverCaps(
        conn_type=aiosqlite.Connection,
        cursor_type=aiosqlite.Cursor,
        ddl_execrows=-1,
        dml_lastid_is_none=False,
        nvarchar_sample="Ol\u00e1 mundo",
    ),
    "turso_async": _DriverCaps(
        conn_type=turso.aio.Connection,
        cursor_type=turso.aio.Cursor,
        ddl_execrows=0,
        dml_lastid_is_none=True,
        nvarchar_sample="Ola mundo",
    ),
}

_ASYNC_DRIVERS: typing.Final[tuple[str, ...]] = ("aiosqlite", "turso_async")
_MATRIX: typing.Final[list[tuple[str, str, str]]] = [(drv, model, style) for drv in _ASYNC_DRIVERS for model in ALL_MODELS for style in ALL_STYLES]


def _make_sample_model(target: SuiteTarget, row_id: int) -> typing.Any:
    return target.models.TestSqliteType(
        id_=row_id,
        int_test=42,
        bigint_test=9_007_199_254_740_991,
        smallint_test=32_767,
        tinyint_test=255,
        int2_test=12_345,
        int8_test=123_456_789,
        bigserial_test=1,
        blob_test=memoryview(b"\x00\x01\x02hello"),
        real_test=math.pi,
        double_test=math.e,
        double_precision_test=1.41421,
        float_test=9.81,
        numeric_test=123.456,
        decimal_test=decimal.Decimal("789.0123"),
        bool_test=True,
        boolean_test=False,
        date_test=datetime.date(2025, 1, 1),
        datetime_test=datetime.datetime(2025, 1, 1, 12, 0),
        timestamp_test=datetime.datetime(2025, 6, 15, 9, 30, 45, 123456),
        character_test="ABCDEFGHIJ",
        varchar_test="Hello varchar",
        varyingcharacter_test="VarChar variant",
        nchar_test="ABCDEFGHIJ",
        nativecharacter_test="NativeChar",
        nvarchar_test=_CAPS[target.driver].nvarchar_sample,
        text_test="Some text",
        clob_test="Some clob data",
        json_test=json.dumps({"foo": "bar"}),
    )


def _make_inner_model(target: SuiteTarget, main: typing.Any) -> typing.Any:
    return target.models.TestInnerSqliteType(
        table_id=main.id_,
        int_test=None,
        bigint_test=main.bigint_test,
        smallint_test=main.smallint_test,
        tinyint_test=main.tinyint_test,
        int2_test=main.int2_test,
        int8_test=main.int8_test,
        bigserial_test=main.bigserial_test,
        blob_test=None,
        real_test=main.real_test,
        double_test=main.double_test,
        double_precision_test=main.double_precision_test,
        float_test=main.float_test,
        numeric_test=main.numeric_test,
        decimal_test=None,
        bool_test=None,
        boolean_test=None,
        date_test=None,
        datetime_test=None,
        timestamp_test=None,
        character_test=main.character_test,
        varchar_test=main.varchar_test,
        varyingcharacter_test=main.varyingcharacter_test,
        nchar_test=main.nchar_test,
        nativecharacter_test=main.nativecharacter_test,
        nvarchar_test=main.nvarchar_test,
        text_test=main.text_test,
        clob_test=main.clob_test,
        json_test=main.json_test,
    )


def _insert_kwargs(model: typing.Any, *, id_key: str = "id_") -> dict[str, typing.Any]:
    return {
        id_key: getattr(model, id_key),
        "int_test": model.int_test,
        "bigint_test": model.bigint_test,
        "smallint_test": model.smallint_test,
        "tinyint_test": model.tinyint_test,
        "int2_test": model.int2_test,
        "int8_test": model.int8_test,
        "bigserial_test": model.bigserial_test,
        "blob_test": model.blob_test,
        "real_test": model.real_test,
        "double_test": model.double_test,
        "double_precision_test": model.double_precision_test,
        "float_test": model.float_test,
        "numeric_test": model.numeric_test,
        "decimal_test": model.decimal_test,
        "bool_test": model.bool_test,
        "boolean_test": model.boolean_test,
        "date_test": model.date_test,
        "datetime_test": model.datetime_test,
        "timestamp_test": model.timestamp_test,
        "character_test": model.character_test,
        "varchar_test": model.varchar_test,
        "varyingcharacter_test": model.varyingcharacter_test,
        "nchar_test": model.nchar_test,
        "nativecharacter_test": model.nativecharacter_test,
        "nvarchar_test": model.nvarchar_test,
        "text_test": model.text_test,
        "clob_test": model.clob_test,
        "json_test": model.json_test,
    }


@pytest.fixture(params=_MATRIX, ids=[f"{d}-{m}-{s}" for d, m, s in _MATRIX])
def target(
    request: pytest.FixtureRequest,
    aiosqlite_conn: aiosqlite.Connection,
    turso_async_conn: turso.aio.Connection,
) -> SuiteTarget:
    driver, model_type, style = request.param
    conn = aiosqlite_conn if driver == "aiosqlite" else turso_async_conn
    return make_target(driver, model_type, style, conn)


@pytest_asyncio.fixture(loop_scope="session")
async def seeded(
    target: SuiteTarget,
) -> collections.abc.AsyncGenerator[tuple[SuiteTarget, typing.Any, typing.Any], None]:
    q = target.queries()
    main = _make_sample_model(target, next_id())
    inner = _make_inner_model(target, main)
    await q.insert_one_sqlite_type(**_insert_kwargs(main))
    await q.insert_one_inner_sqlite_type(**_insert_kwargs(inner, id_key="table_id"))
    try:
        yield target, main, inner
    finally:
        await q.delete_one_sqlite_type(id_=main.id_)
        await q.delete_one_test_inner_sqlite_type(table_id=inner.table_id)


def test_conn_property(target: SuiteTarget) -> None:
    q = target.queries()
    assert isinstance(q.conn, _CAPS[target.driver].conn_type)


@pytest.mark.asyncio(loop_scope="session")
async def test_get_one_and_missing(seeded: tuple[SuiteTarget, typing.Any, typing.Any]) -> None:
    target, main, inner = seeded
    q = target.queries()

    got_main = await q.get_one_sqlite_type(id_=main.id_)
    assert isinstance(got_main, target.models.TestSqliteType)
    assert got_main == main
    assert await q.get_one_sqlite_type(id_=0) is None

    got_inner = await q.get_one_inner_sqlite_type(table_id=inner.table_id)
    assert isinstance(got_inner, target.models.TestInnerSqliteType)
    assert got_inner == inner
    assert await q.get_one_inner_sqlite_type(table_id=0) is None


@pytest.mark.asyncio(loop_scope="session")
async def test_scalar_one_queries(seeded: tuple[SuiteTarget, typing.Any, typing.Any]) -> None:
    target, main, _inner = seeded
    q = target.queries()

    assert await q.get_one_date(id_=main.id_, date_test=main.date_test) == main.date_test
    assert await q.get_one_date(id_=0, date_test=datetime.date.today()) is None

    assert await q.get_one_datetime(id_=main.id_, datetime_test=main.datetime_test) == main.datetime_test
    assert await q.get_one_datetime(id_=0, datetime_test=datetime.datetime.now()) is None

    assert await q.get_one_timestamp(id_=main.id_, timestamp_test=main.timestamp_test) == main.timestamp_test
    assert await q.get_one_timestamp(id_=0, timestamp_test=datetime.datetime.now()) is None

    got_bool = await q.get_one_bool(id_=main.id_, bool_test=main.bool_test)
    assert isinstance(got_bool, bool)
    assert got_bool is True
    assert await q.get_one_bool(id_=0, bool_test=False) is None

    got_boolean = await q.get_one_boolean(id_=main.id_, boolean_test=main.boolean_test)
    assert isinstance(got_boolean, bool)
    assert got_boolean is False
    assert await q.get_one_boolean(id_=0, boolean_test=True) is None

    got_dec = await q.get_one_decimal(id_=main.id_, decimal_test=main.decimal_test)
    assert isinstance(got_dec, decimal.Decimal)
    assert got_dec == main.decimal_test
    assert await q.get_one_decimal(id_=0, decimal_test=decimal.Decimal("0.1")) is None

    got_blob = await q.get_one_blob(id_=main.id_, blob_test=main.blob_test)
    assert isinstance(got_blob, memoryview)
    assert got_blob == main.blob_test
    assert await q.get_one_blob(id_=0, blob_test=memoryview(b"test")) is None


@pytest.mark.asyncio(loop_scope="session")
async def test_many_queries_await_and_aiter(seeded: tuple[SuiteTarget, typing.Any, typing.Any]) -> None:
    target, main, inner = seeded
    q = target.queries()

    cases: list[tuple[collections.abc.Callable[[], typing.Any], typing.Any]] = [
        (lambda: q.get_many_sqlite_type(id_=main.id_), main),
        (lambda: q.get_many_inner_sqlite_type(table_id=inner.table_id), inner),
        (lambda: q.get_many_nullable_inner_sqlite_type(table_id=inner.table_id, int_test=None), inner),
        (lambda: q.get_many_date(id_=main.id_, date_test=main.date_test), main.date_test),
        (lambda: q.get_many_datetime(id_=main.id_, datetime_test=main.datetime_test), main.datetime_test),
        (lambda: q.get_many_timestamp(id_=main.id_, timestamp_test=main.timestamp_test), main.timestamp_test),
        (lambda: q.get_many_bool(id_=main.id_, bool_test=main.bool_test), main.bool_test),
        (lambda: q.get_many_boolean(id_=main.id_, boolean_test=main.boolean_test), main.boolean_test),
        (lambda: q.get_many_decimal(id_=main.id_, decimal_test=main.decimal_test), main.decimal_test),
        (lambda: q.get_many_blob(id_=main.id_, blob_test=main.blob_test), main.blob_test),
    ]
    for make_res, expected in cases:
        awaited = await make_res()
        assert list(awaited) == [expected]
        iterated = [item async for item in make_res()]
        assert iterated == [expected]


@pytest.mark.asyncio(loop_scope="session")
async def test_execresult_execrows_execlastid(target: SuiteTarget) -> None:
    caps = _CAPS[target.driver]
    q = target.queries()

    res_model = _make_sample_model(target, next_id())
    assert isinstance(await q.insert_result_one_sqlite_type(**_insert_kwargs(res_model)), caps.cursor_type)
    assert isinstance(await q.update_result_one_sqlite_type(id_=res_model.id_), caps.cursor_type)
    assert isinstance(await q.delete_result_one_sqlite_type(id_=res_model.id_), caps.cursor_type)

    rows_model = _make_sample_model(target, next_id())
    assert await q.insert_rows_one_sqlite_type(**_insert_kwargs(rows_model)) == 1
    assert await q.update_rows_one_sqlite_type(id_=rows_model.id_) == 1
    assert await q.delete_rows_one_sqlite_type(id_=rows_model.id_) == 1

    ddl_rows = await q.create_rows_table()
    await target.conn.execute("DROP TABLE test_create_rows_table;")
    await target.conn.commit()
    assert ddl_rows == caps.ddl_execrows

    last_model = _make_sample_model(target, next_id())
    inserted_id = await q.insert_last_id_one_sqlite_type(**_insert_kwargs(last_model))
    assert inserted_id == last_model.id_
    updated_id = await q.update_last_id_one_sqlite_type(id_=last_model.id_)
    deleted_id = await q.delete_last_id_one_sqlite_type(id_=last_model.id_)
    if caps.dml_lastid_is_none:
        assert updated_id is None
        assert deleted_id is None
    else:
        assert updated_id == last_model.id_
        assert deleted_id == last_model.id_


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
@pytest.mark.parametrize("driver", _ASYNC_DRIVERS)
async def test_slice_queries(
    driver: str,
    aiosqlite_conn: aiosqlite.Connection,
    turso_async_conn: turso.aio.Connection,
) -> None:
    conn = aiosqlite_conn if driver == "aiosqlite" else turso_async_conn
    target = make_target(driver, "dataclass", "functions", conn)
    q = target.queries("queries_slice")
    base = next_id()
    ids = [base, next_id(), next_id(), next_id()]
    for row_id, name, note in [
        (ids[0], "a", "x"),
        (ids[1], "b", "y"),
        (ids[2], "c", None),
        (ids[3], "b", "y"),
    ]:
        await q.insert_slice_row(id_=row_id, name=name, note=note)

    try:
        expected = [
            target.models.TestSlice(id_=ids[0], name="a", note="x"),
            target.models.TestSlice(id_=ids[2], name="c", note=None),
        ]
        assert list(await q.get_slice_rows(ids=[ids[0], ids[2]])) == expected
        assert [row async for row in q.get_slice_rows(ids=[ids[0], ids[2]])] == expected
        assert list(await q.get_slice_rows(ids=[])) == []

        assert await q.get_slice_row_filtered(name="b", ids=[ids[1], ids[3]], id_=ids[1]) == target.models.TestSlice(id_=ids[3], name="b", note="y")
        assert await q.get_slice_row_filtered(name="a", ids=[ids[0]], id_=ids[0]) is None

        assert [r.id_ for r in await q.get_slice_rows_by_notes(notes=["y"])] == [ids[1], ids[3]]
        assert list(await q.get_slice_rows_by_notes(notes=[])) == []

        assert [r.id_ for r in await q.get_slice_rows_by_name_or_note(names=["b", "x"])] == [ids[0], ids[1], ids[3]]
        assert list(await q.get_slice_rows_by_name_or_note(names=[])) == []

        assert [r.id_ for r in await q.get_slice_rows_by_name_or_note_filtered(names=["b", "x"], id_=ids[1])] == [ids[0], ids[3]]
        assert list(await q.get_slice_rows_by_name_or_note_filtered(names=[], id_=ids[0])) == []

        assert await q.get_first_slice_name(ids=[ids[1]], names=["a"]) == "a"
        assert await q.get_first_slice_name(ids=[], names=[]) is None

        assert await q.delete_slice_rows(ids=[]) == 0
    finally:
        deleted = await q.delete_slice_rows(ids=ids)
        assert deleted == len(ids)
