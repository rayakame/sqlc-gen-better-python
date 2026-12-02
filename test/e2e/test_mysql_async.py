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
"""Parameterized E2E tests for async MySQL driver (asyncmy)."""

from __future__ import annotations

import collections
import collections.abc
import datetime
import decimal
import json
import math
import typing

import asyncmy
import asyncmy.cursors
import pytest
import pytest_asyncio

from test.e2e.harness import ALL_MODELS
from test.e2e.harness import ALL_STYLES
from test.e2e.harness import AsyncmyNoRowConn
from test.e2e.harness import SuiteTarget
from test.e2e.harness import make_target
from test.e2e.harness import next_id
from test.e2e.harness import replace_field

_MATRIX: typing.Final[list[tuple[str, str]]] = [(model, style) for model in ALL_MODELS for style in ALL_STYLES]
_EXPECTED_YEAR: typing.Final[int] = 2026


def _make_sample_model(target: SuiteTarget, row_id: int) -> typing.Any:
    return target.models.TestMysqlType(
        id_=row_id,
        int_test=42,
        integer_test=43,
        mediumint_test=8_388_607,
        smallint_test=32_767,
        tinyint_test=127,
        bigint_test=9_007_199_254_740_991,
        int_unsigned_test=4_294_967_295,
        bigint_unsigned_test=2**63 + 10,
        year_test=2026,
        tinyint1_test=True,
        bool_test=True,
        boolean_test=False,
        float_test=2.5,
        double_test=math.e,
        double_precision_test=1.41421,
        real_test=math.pi,
        decimal_test=decimal.Decimal("1234.5000"),
        numeric_test=decimal.Decimal("87.60"),
        char_test="ABC",
        varchar_test="Hello varchar",
        tinytext_test="tiny text",
        text_test="Some text",
        mediumtext_test="medium text",
        longtext_test="long text",
        binary_test=memoryview(b"bin-test".ljust(16, b"\x00")),
        varbinary_test=memoryview(b"\x00\x01\x02hello"),
        tinyblob_test=memoryview(b"tiny blob"),
        blob_test=memoryview(b"\x00\x01\x02blob"),
        mediumblob_test=memoryview(b"medium blob"),
        longblob_test=memoryview(b"long blob"),
        bit_test=memoryview(b"\x80"),
        date_test=datetime.date(2026, 1, 1),
        datetime_test=datetime.datetime(2026, 1, 15, 12, 30, 45),
        datetime6_test=datetime.datetime(2026, 1, 15, 12, 30, 45, 123456),
        timestamp_test=datetime.datetime(2026, 1, 15, 6, 30, 45),
        time_test=datetime.timedelta(hours=13, minutes=14, seconds=15),
        json_test=json.dumps({"foo": "bar"}),
        mood=target.enums.TestMysqlTypesMood.VALUE_24H,
        tag=target.enums.TestMysqlTypesTag.BETA,
    )


def _make_inner_model(target: SuiteTarget, main: typing.Any) -> typing.Any:
    return target.models.TestInnerMysqlType(
        table_id=main.id_,
        int_test=None,
        integer_test=main.integer_test,
        mediumint_test=main.mediumint_test,
        smallint_test=main.smallint_test,
        tinyint_test=main.tinyint_test,
        bigint_test=main.bigint_test,
        int_unsigned_test=main.int_unsigned_test,
        bigint_unsigned_test=main.bigint_unsigned_test,
        year_test=None,
        tinyint1_test=None,
        bool_test=None,
        boolean_test=None,
        float_test=main.float_test,
        double_test=main.double_test,
        double_precision_test=main.double_precision_test,
        real_test=main.real_test,
        decimal_test=None,
        numeric_test=main.numeric_test,
        char_test=main.char_test,
        varchar_test=main.varchar_test,
        tinytext_test=main.tinytext_test,
        text_test=main.text_test,
        mediumtext_test=main.mediumtext_test,
        longtext_test=main.longtext_test,
        binary_test=None,
        varbinary_test=main.varbinary_test,
        tinyblob_test=None,
        blob_test=None,
        mediumblob_test=None,
        longblob_test=main.longblob_test,
        bit_test=None,
        date_test=None,
        datetime_test=None,
        datetime6_test=None,
        timestamp_test=None,
        time_test=main.time_test,
        json_test=None,
        mood=None,
        tag=target.enums.TestInnerMysqlTypesTag.ALPHA,
    )


def _insert_kwargs(model: typing.Any, *, id_key: str = "id_") -> dict[str, typing.Any]:
    return {
        id_key: getattr(model, id_key),
        "int_test": model.int_test,
        "integer_test": model.integer_test,
        "mediumint_test": model.mediumint_test,
        "smallint_test": model.smallint_test,
        "tinyint_test": model.tinyint_test,
        "bigint_test": model.bigint_test,
        "int_unsigned_test": model.int_unsigned_test,
        "bigint_unsigned_test": model.bigint_unsigned_test,
        "year_test": model.year_test,
        "tinyint1_test": model.tinyint1_test,
        "bool_test": model.bool_test,
        "boolean_test": model.boolean_test,
        "float_test": model.float_test,
        "double_test": model.double_test,
        "double_precision_test": model.double_precision_test,
        "real_test": model.real_test,
        "decimal_test": model.decimal_test,
        "numeric_test": model.numeric_test,
        "char_test": model.char_test,
        "varchar_test": model.varchar_test,
        "tinytext_test": model.tinytext_test,
        "text_test": model.text_test,
        "mediumtext_test": model.mediumtext_test,
        "longtext_test": model.longtext_test,
        "binary_test": model.binary_test,
        "varbinary_test": model.varbinary_test,
        "tinyblob_test": model.tinyblob_test,
        "blob_test": model.blob_test,
        "mediumblob_test": model.mediumblob_test,
        "longblob_test": model.longblob_test,
        "bit_test": model.bit_test,
        "date_test": model.date_test,
        "datetime_test": model.datetime_test,
        "datetime6_test": model.datetime6_test,
        "timestamp_test": model.timestamp_test,
        "time_test": model.time_test,
        "json_test": model.json_test,
        "mood": model.mood,
        "tag": model.tag,
    }


def _normalize_mysql_row(row: typing.Any, expected: typing.Any) -> typing.Any:
    assert json.loads(row.json_test) == json.loads(expected.json_test)
    return replace_field(row, json_test=expected.json_test)


@pytest.fixture(params=_MATRIX, ids=[f"{m}-{s}" for m, s in _MATRIX])
def target(
    request: pytest.FixtureRequest,
    asyncmy_conn: asyncmy.Connection,
) -> SuiteTarget:
    model_type, style = request.param
    return make_target("asyncmy", model_type, style, asyncmy_conn, has_enums=True)


@pytest_asyncio.fixture(loop_scope="session")
async def seeded(
    target: SuiteTarget,
) -> collections.abc.AsyncGenerator[tuple[SuiteTarget, typing.Any, typing.Any], None]:
    q = target.queries()
    main = _make_sample_model(target, next_id())
    inner = _make_inner_model(target, main)
    await q.insert_one_mysql_type(**_insert_kwargs(main))
    await q.insert_one_inner_mysql_type(**_insert_kwargs(inner, id_key="table_id"))
    try:
        yield target, main, inner
    finally:
        await q.delete_one_mysql_type(id_=main.id_)
        async with target.conn.cursor() as cur:
            await cur.execute("DELETE FROM test_inner_mysql_types WHERE table_id = %s", (inner.table_id,))


def test_conn_property(target: SuiteTarget) -> None:
    q = target.queries()
    assert isinstance(q.conn, asyncmy.Connection)


@pytest.mark.asyncio(loop_scope="session")
async def test_get_one_scalar_and_missing(seeded: tuple[SuiteTarget, typing.Any, typing.Any]) -> None:
    target, main, inner = seeded
    q = target.queries()

    got = await q.get_one_mysql_type(id_=main.id_)
    assert isinstance(got, target.models.TestMysqlType)
    assert got.tinyint1_test is True
    assert got.bool_test is True
    assert got.boolean_test is False
    assert str(got.decimal_test) == "1234.5000"
    assert str(got.numeric_test) == "87.60"
    assert got.mood is target.enums.TestMysqlTypesMood.VALUE_24H
    assert got.tag is target.enums.TestMysqlTypesTag.BETA
    assert _normalize_mysql_row(got, main) == main
    assert await q.get_one_mysql_type(id_=0) is None

    got_inner = await q.get_one_inner_mysql_type(table_id=inner.table_id)
    assert isinstance(got_inner, target.models.TestInnerMysqlType)
    assert got_inner == inner
    assert await q.get_one_inner_mysql_type(table_id=0) is None

    assert target.enums.TestMysqlTypesMood.VALUE_24H.value == "24h"
    assert target.enums.TestMysqlTypesMood.VALUE__HIDDEN.value == "_hidden"
    assert target.enums.TestInnerMysqlTypesMood.VALUE_24H.value == "24h"
    assert target.enums.TestMysqlTypesTag.BETA.value == "beta"

    assert await q.get_one_date(id_=main.id_, date_test=main.date_test) == main.date_test
    assert await q.get_one_date(id_=0, date_test=main.date_test) is None
    assert await q.get_one_datetime(id_=main.id_, datetime_test=main.datetime_test) == main.datetime_test
    assert await q.get_one_datetime(id_=0, datetime_test=main.datetime_test) is None
    assert await q.get_one_time(id_=main.id_, time_test=main.time_test) == main.time_test
    assert await q.get_one_time(id_=0, time_test=main.time_test) is None
    assert await q.get_one_bool(id_=main.id_, tinyint1_test=True) is True
    assert await q.get_one_bool(id_=0, tinyint1_test=True) is None
    assert await q.get_one_decimal(id_=main.id_, decimal_test=main.decimal_test) == main.decimal_test
    assert await q.get_one_decimal(id_=0, decimal_test=main.decimal_test) is None
    assert await q.get_one_blob(id_=main.id_, blob_test=main.blob_test) == main.blob_test
    assert await q.get_one_blob(id_=0, blob_test=main.blob_test) is None
    assert await q.get_one_bit(id_=main.id_) == memoryview(b"\x80")
    assert await q.get_one_bit(id_=0) is None
    assert await q.get_one_year(id_=main.id_) == _EXPECTED_YEAR
    assert await q.get_one_year(id_=0) is None
    got_json = await q.get_one_json(id_=main.id_)
    assert got_json is not None
    assert json.loads(got_json) == {"foo": "bar"}
    assert await q.get_one_json(id_=0) is None
    assert await q.get_one_mood(id_=main.id_, mood=main.mood) is target.enums.TestMysqlTypesMood.VALUE_24H
    assert await q.get_one_mood(id_=0, mood=main.mood) is None
    assert await q.get_one_tag(id_=main.id_) is target.enums.TestMysqlTypesTag.BETA
    assert await q.get_one_tag(id_=0) is None


@pytest.mark.asyncio(loop_scope="session")
async def test_many_count_update_cursor_and_execlastid(seeded: tuple[SuiteTarget, typing.Any, typing.Any]) -> None:
    target, main, inner = seeded
    q = target.queries()

    assert [_normalize_mysql_row(r, main) for r in await q.get_many_mysql_type(id_=main.id_)] == [main]
    assert [_normalize_mysql_row(r, main) async for r in q.get_many_mysql_type(id_=main.id_)] == [main]

    cases: list[tuple[collections.abc.Callable[[], typing.Any], list[typing.Any]]] = [
        (lambda: q.get_many_inner_mysql_type(table_id=inner.table_id), [inner]),
        (lambda: q.get_many_nullable_inner_mysql_type(table_id=inner.table_id, int_test=None), [inner]),
        (lambda: q.get_many_nullable_inner_mysql_type(table_id=inner.table_id, int_test=0), []),
        (lambda: q.get_many_date(id_=main.id_, date_test=main.date_test), [main.date_test]),
        (lambda: q.get_many_time(id_=main.id_, time_test=main.time_test), [main.time_test]),
        (lambda: q.get_many_bool(id_=main.id_, tinyint1_test=True), [True]),
        (lambda: q.get_many_decimal(id_=main.id_, decimal_test=main.decimal_test), [main.decimal_test]),
    ]
    for make_res, expected in cases:
        assert list(await make_res()) == expected
        assert [row async for row in make_res()] == expected

    moods_all = await q.get_many_mood(mood=main.mood)
    assert len(moods_all) >= 1
    assert all(m is target.enums.TestMysqlTypesMood.VALUE_24H for m in moods_all)
    moods_iter = [m async for m in q.get_many_mood(mood=main.mood)]
    assert all(m is target.enums.TestMysqlTypesMood.VALUE_24H for m in moods_iter)

    assert "2026-01" in list(await q.list_months())
    assert "2026-01" in [m async for m in q.list_months()]

    count = await q.count_mysql_types()
    assert count is not None
    assert count >= 1
    assert await q.with_conn(AsyncmyNoRowConn()).count_mysql_types() is None

    assert await q.update_varchar_test(varchar_test="updated varchar", id_=main.id_) == 1
    assert await q.update_varchar_test(varchar_test="updated varchar", id_=main.id_) == 0
    assert await q.update_varchar_test(varchar_test="updated varchar", id_=0) == 0

    cur = await q.all_mysql_types_cursor()
    try:
        assert isinstance(cur, asyncmy.cursors.Cursor)
        rows = await cur.fetchall()
        assert main.id_ in {row[0] for row in rows}
    finally:
        await cur.close()

    first_id = await q.insert_exec_last_id(name=f"first-{main.id_}")
    second_id = await q.insert_exec_last_id(name=f"second-{main.id_}")
    assert isinstance(first_id, int)
    assert first_id > 0
    assert isinstance(second_id, int)
    assert second_id > first_id
    assert await q.get_exec_last_id_name(id_=first_id) == f"first-{main.id_}"
    assert await q.get_exec_last_id_name(id_=0) is None
    assert await q.touch_exec_last_id(name="missing", id_=-1) is None
    async with target.conn.cursor() as cleanup_cur:
        await cleanup_cur.execute("DELETE FROM test_execlastid WHERE id IN (%s, %s)", (first_id, second_id))


@pytest.mark.asyncio(loop_scope="session")
async def test_value_normalization(target: SuiteTarget) -> None:
    q = target.queries()
    row_id = next_id()
    raw = replace_field(
        _make_sample_model(target, row_id),
        decimal_test=decimal.Decimal("12.34"),
        numeric_test=decimal.Decimal("3.5"),
        char_test="AB   ",
        binary_test=memoryview(b"abc"),
    )
    await q.insert_one_mysql_type(**_insert_kwargs(raw))
    try:
        got = await q.get_one_mysql_type(id_=row_id)
        assert got is not None
        assert str(got.decimal_test) == "12.3400"
        assert str(got.numeric_test) == "3.50"
        assert got.char_test == "AB"
        assert bytes(got.binary_test) == b"abc" + b"\x00" * 13
    finally:
        await q.delete_one_mysql_type(id_=row_id)


@pytest.mark.asyncio(loop_scope="session")
async def test_type_override_and_reserved_args(target: SuiteTarget) -> None:
    q = target.queries()
    row_id = next_id()
    null_id = next_id()
    override = target.models.TestTypeOverride(id_=row_id, text_test=collections.UserString("Test"))
    await q.insert_type_override(id_=row_id, text_test=override.text_test)
    await q.insert_type_override(id_=null_id, text_test=None)

    reserved_id = next_id()
    reserved_val = f"asyncmy-reserved-{reserved_id}"
    conn_param = "conn" if target.style == "classes" else "conn_2"
    await q.insert_reserved_arg(id_=reserved_id, **{conn_param: reserved_val})
    try:
        got = await q.get_type_override(id_=row_id)
        assert got is not None
        assert isinstance(got.text_test, collections.UserString)
        assert got == override

        got_null = await q.get_type_override(id_=null_id)
        assert got_null is not None
        assert got_null.text_test is None
        assert await q.get_type_override(id_=0) is None

        got_res = await q.get_reserved_arg(**{conn_param: reserved_val})
        assert got_res is not None
        assert got_res.id_ == reserved_id
        assert await q.get_reserved_arg(**{conn_param: "missing-reserved"}) is None
    finally:
        async with target.conn.cursor() as cur:
            await cur.execute("DELETE FROM test_type_override WHERE id IN (%s, %s)", (row_id, null_id))
            await cur.execute("DELETE FROM test_reserved_args WHERE id = %s", (reserved_id,))


@pytest.mark.asyncio(loop_scope="session")
async def test_slice_queries(asyncmy_conn: asyncmy.Connection) -> None:
    target = make_target("asyncmy", "dataclass", "functions", asyncmy_conn, has_enums=True)
    sq = target.queries("queries_slice")
    ids = [next_id(), next_id(), next_id(), next_id()]
    for row_id, name, note in [
        (ids[0], "a", "x"),
        (ids[1], "b", "y"),
        (ids[2], "c", None),
        (ids[3], "b", "y"),
    ]:
        await sq.insert_slice_row(id_=row_id, name=name, note=note)
    try:
        expected = [
            target.models.TestSlice(id_=ids[0], name="a", note="x"),
            target.models.TestSlice(id_=ids[2], name="c", note=None),
        ]
        assert list(await sq.get_slice_rows(ids=[ids[0], ids[2]])) == expected
        assert [row async for row in sq.get_slice_rows(ids=[ids[0], ids[2]])] == expected
        assert list(await sq.get_slice_rows(ids=[])) == []

        assert await sq.get_slice_row_filtered(name="b", ids=[ids[1], ids[3]], id_=ids[1]) == target.models.TestSlice(id_=ids[3], name="b", note="y")
        assert await sq.get_slice_row_filtered(name="a", ids=[ids[0]], id_=ids[0]) is None

        assert [r.id_ for r in await sq.get_slice_rows_by_notes(notes=["y"])] == [ids[1], ids[3]]
        assert list(await sq.get_slice_rows_by_notes(notes=[])) == []

        assert [r.id_ for r in await sq.get_slice_rows_by_name_or_note(names=["b", "x"])] == [ids[0], ids[1], ids[3]]
        assert list(await sq.get_slice_rows_by_name_or_note(names=[])) == []

        assert [r.id_ for r in await sq.get_slice_rows_by_name_or_note_filtered(names=["b", "x"], id_=ids[1])] == [ids[0], ids[3]]
        assert list(await sq.get_slice_rows_by_name_or_note_filtered(names=[], id_=ids[0])) == []

        assert await sq.get_first_slice_name(ids=[ids[1]], names=["a"]) == "a"
        assert await sq.get_first_slice_name(ids=[], names=[]) is None
        assert await sq.delete_slice_rows(ids=[]) == 0
    finally:
        assert await sq.delete_slice_rows(ids=ids) == len(ids)
