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
"""Parameterized E2E tests for sync SQLite-family drivers (sqlite3, turso_sync)."""

from __future__ import annotations

import collections
import collections.abc
import dataclasses
import datetime
import decimal
import json
import math
import pathlib
import sqlite3
import typing

import pytest
import turso

from test.e2e.harness import ALL_MODELS
from test.e2e.harness import ALL_STYLES
from test.e2e.harness import SuiteTarget
from test.e2e.harness import make_target
from test.e2e.harness import next_id

_OVERRIDE_PRICE: typing.Final[float] = 12.5


@dataclasses.dataclass(frozen=True)
class _DriverCaps:
    conn_type: type[typing.Any]
    cursor_type: type[typing.Any]
    ddl_execrows: int
    dml_lastid_is_none: bool
    nvarchar_sample: str


_CAPS: typing.Final[dict[str, _DriverCaps]] = {
    "sqlite3": _DriverCaps(
        conn_type=sqlite3.Connection,
        cursor_type=sqlite3.Cursor,
        ddl_execrows=-1,
        dml_lastid_is_none=False,
        nvarchar_sample="Ol\u00e1 mundo",
    ),
    "turso_sync": _DriverCaps(
        conn_type=turso.Connection,
        cursor_type=turso.Cursor,
        ddl_execrows=0,
        dml_lastid_is_none=True,
        nvarchar_sample="Ola mundo",
    ),
}

_SYNC_DRIVERS: typing.Final[tuple[str, ...]] = ("sqlite3", "turso_sync")
_MATRIX: typing.Final[list[tuple[str, str, str]]] = [(drv, model, style) for drv in _SYNC_DRIVERS for model in ALL_MODELS for style in ALL_STYLES]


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
    sqlite3_conn: sqlite3.Connection,
    turso_sync_conn: turso.Connection,
) -> SuiteTarget:
    driver, model_type, style = request.param
    conn = sqlite3_conn if driver == "sqlite3" else turso_sync_conn
    return make_target(driver, model_type, style, conn)


@pytest.fixture
def seeded(target: SuiteTarget) -> collections.abc.Generator[tuple[SuiteTarget, typing.Any, typing.Any], None, None]:
    q = target.queries()
    main = _make_sample_model(target, next_id())
    inner = _make_inner_model(target, main)
    q.insert_one_sqlite_type(**_insert_kwargs(main))
    q.insert_one_inner_sqlite_type(**_insert_kwargs(inner, id_key="table_id"))
    try:
        yield target, main, inner
    finally:
        q.delete_one_sqlite_type(id_=main.id_)
        q.delete_one_test_inner_sqlite_type(table_id=inner.table_id)


def test_conn_property(target: SuiteTarget) -> None:
    q = target.queries()
    assert isinstance(q.conn, _CAPS[target.driver].conn_type)


def test_get_one_and_missing(seeded: tuple[SuiteTarget, typing.Any, typing.Any]) -> None:
    target, main, inner = seeded
    q = target.queries()

    got_main = q.get_one_sqlite_type(id_=main.id_)
    assert isinstance(got_main, target.models.TestSqliteType)
    assert got_main == main
    assert q.get_one_sqlite_type(id_=0) is None

    got_inner = q.get_one_inner_sqlite_type(table_id=inner.table_id)
    assert isinstance(got_inner, target.models.TestInnerSqliteType)
    assert got_inner == inner
    assert q.get_one_inner_sqlite_type(table_id=0) is None


def test_scalar_one_queries(seeded: tuple[SuiteTarget, typing.Any, typing.Any]) -> None:
    target, main, _inner = seeded
    q = target.queries()

    assert q.get_one_date(id_=main.id_, date_test=main.date_test) == main.date_test
    assert q.get_one_date(id_=0, date_test=datetime.date.today()) is None

    assert q.get_one_datetime(id_=main.id_, datetime_test=main.datetime_test) == main.datetime_test
    assert q.get_one_datetime(id_=0, datetime_test=datetime.datetime.now()) is None

    assert q.get_one_timestamp(id_=main.id_, timestamp_test=main.timestamp_test) == main.timestamp_test
    assert q.get_one_timestamp(id_=0, timestamp_test=datetime.datetime.now()) is None

    got_bool = q.get_one_bool(id_=main.id_, bool_test=main.bool_test)
    assert isinstance(got_bool, bool)
    assert got_bool is True
    assert q.get_one_bool(id_=0, bool_test=False) is None

    got_boolean = q.get_one_boolean(id_=main.id_, boolean_test=main.boolean_test)
    assert isinstance(got_boolean, bool)
    assert got_boolean is False
    assert q.get_one_boolean(id_=0, boolean_test=True) is None

    got_dec = q.get_one_decimal(id_=main.id_, decimal_test=main.decimal_test)
    assert isinstance(got_dec, decimal.Decimal)
    assert got_dec == main.decimal_test
    assert q.get_one_decimal(id_=0, decimal_test=decimal.Decimal("0.1")) is None

    got_blob = q.get_one_blob(id_=main.id_, blob_test=main.blob_test)
    assert isinstance(got_blob, memoryview)
    assert got_blob == main.blob_test
    assert q.get_one_blob(id_=0, blob_test=memoryview(b"test")) is None


def test_many_queries_eager_and_iter(seeded: tuple[SuiteTarget, typing.Any, typing.Any]) -> None:
    target, main, inner = seeded
    q = target.queries()

    cases: list[tuple[typing.Any, typing.Any]] = [
        (q.get_many_sqlite_type(id_=main.id_), main),
        (q.get_many_inner_sqlite_type(table_id=inner.table_id), inner),
        (q.get_many_nullable_inner_sqlite_type(table_id=inner.table_id, int_test=None), inner),
        (q.get_many_date(id_=main.id_, date_test=main.date_test), main.date_test),
        (q.get_many_datetime(id_=main.id_, datetime_test=main.datetime_test), main.datetime_test),
        (q.get_many_timestamp(id_=main.id_, timestamp_test=main.timestamp_test), main.timestamp_test),
        (q.get_many_bool(id_=main.id_, bool_test=main.bool_test), main.bool_test),
        (q.get_many_boolean(id_=main.id_, boolean_test=main.boolean_test), main.boolean_test),
        (q.get_many_decimal(id_=main.id_, decimal_test=main.decimal_test), main.decimal_test),
        (q.get_many_blob(id_=main.id_, blob_test=main.blob_test), main.blob_test),
    ]
    for result, expected in cases:
        assert isinstance(result, q.module.QueryResults)
        assert list(result()) == [expected]
        assert list(result) == [expected]


def test_execresult_execrows_execlastid(target: SuiteTarget) -> None:
    caps = _CAPS[target.driver]
    q = target.queries()

    # :execresult
    res_model = _make_sample_model(target, next_id())
    assert isinstance(q.insert_result_one_sqlite_type(**_insert_kwargs(res_model)), caps.cursor_type)
    assert isinstance(q.update_result_one_sqlite_type(id_=res_model.id_), caps.cursor_type)
    assert isinstance(q.delete_result_one_sqlite_type(id_=res_model.id_), caps.cursor_type)

    # :execrows (DML + DDL)
    rows_model = _make_sample_model(target, next_id())
    assert q.insert_rows_one_sqlite_type(**_insert_kwargs(rows_model)) == 1
    assert q.update_rows_one_sqlite_type(id_=rows_model.id_) == 1
    assert q.delete_rows_one_sqlite_type(id_=rows_model.id_) == 1

    ddl_rows = q.create_rows_table()
    target.conn.execute("DROP TABLE test_create_rows_table;")
    target.conn.commit()
    assert ddl_rows == caps.ddl_execrows

    # :execlastid (insert -> update -> delete must stay back-to-back on one conn)
    last_model = _make_sample_model(target, next_id())
    inserted_id = q.insert_last_id_one_sqlite_type(**_insert_kwargs(last_model))
    assert inserted_id == last_model.id_
    updated_id = q.update_last_id_one_sqlite_type(id_=last_model.id_)
    deleted_id = q.delete_last_id_one_sqlite_type(id_=last_model.id_)
    if caps.dml_lastid_is_none:
        assert updated_id is None
        assert deleted_id is None
    else:
        assert updated_id == last_model.id_
        assert deleted_id == last_model.id_


def test_type_override_roundtrip(target: SuiteTarget) -> None:
    q = target.queries()
    row_id = next_id()
    override = target.models.TestTypeOverride(id_=row_id, text_test=collections.UserString("Test"))
    q.insert_type_override(id_=override.id_, text_test=override.text_test)
    try:
        assert q.get_one_type_override(id_=row_id) == override
        assert q.get_one_type_override(id_=0) is None

        many = q.get_many_type_override(id_=row_id)
        assert isinstance(many, q.module.QueryResults)
        assert list(many()) == [override]
        assert list(many) == [override]

        assert q.get_one_text_type_override(id_=row_id) == override.text_test
        assert q.get_one_text_type_override(id_=0) is None

        many_text = q.get_many_text_type_override(id_=row_id)
        assert isinstance(many_text, q.module.QueryResults)
        assert list(many_text()) == [override.text_test]
        assert list(many_text) == [override.text_test]
    finally:
        q.delete_type_override(id_=row_id)


@pytest.fixture(params=_SYNC_DRIVERS)
def extra_target(
    request: pytest.FixtureRequest,
    sqlite3_conn: sqlite3.Connection,
    turso_sync_conn: turso.Connection,
) -> SuiteTarget:
    driver: str = request.param
    conn = sqlite3_conn if driver == "sqlite3" else turso_sync_conn
    return make_target(driver, "dataclass", "functions", conn)


def test_override_adapter_and_converter(target: SuiteTarget) -> None:
    adapter_q = target.queries("queries_override_adapter", "QueriesOverrideAdapter")
    converter_q = target.queries("queries_override_converter", "QueriesOverrideConverter")
    assert isinstance(adapter_q.conn, _CAPS[target.driver].conn_type)
    assert isinstance(converter_q.conn, _CAPS[target.driver].conn_type)
    row_id = next_id()
    missing_id = next_id()
    happened_at = datetime.datetime(2026, 7, 19, 12, 30)

    adapter_q.insert_override_conversion(id_=row_id, price=_OVERRIDE_PRICE, happened_at=happened_at)
    try:
        price = adapter_q.get_override_price(id_=row_id)
        assert isinstance(price, float)
        assert math.isclose(price, _OVERRIDE_PRICE)
        assert adapter_q.get_override_price(id_=missing_id) is None

        got_dt = converter_q.get_override_happened_at(id_=row_id)
        assert isinstance(got_dt, datetime.datetime)
        assert got_dt == happened_at
        assert converter_q.get_override_happened_at(id_=missing_id) is None
    finally:
        target.conn.execute("DELETE FROM test_override_conversion WHERE id = ?", (row_id,))


def test_case_sensitivity_and_reserved_args(target: SuiteTarget) -> None:
    q = target.queries("queries_case", "QueriesCase")
    assert isinstance(q.conn, _CAPS[target.driver].conn_type)
    row_id = next_id()
    case_dt = datetime.datetime(2026, 7, 19, 8, 15)
    case_dec = decimal.Decimal("12.34")
    reserved_id = next_id()
    reserved_val = f"reserved-{reserved_id}"
    conn_param = "conn" if target.style == "classes" else "conn_2"

    q.insert_case_row(id_=row_id, upper_dt=case_dt, prec_dec=case_dec)
    q.insert_reserved_arg(id_=reserved_id, **{conn_param: reserved_val})
    try:
        row = q.get_case_row(id_=row_id)
        assert row is not None
        assert isinstance(row.upper_dt, datetime.datetime)
        assert row.upper_dt == case_dt
        assert isinstance(row.prec_dec, decimal.Decimal)
        assert row.prec_dec == case_dec
        assert q.get_case_row(id_=0) is None

        assert q.get_reserved_arg(**{conn_param: reserved_val}) == reserved_id
        assert q.get_reserved_arg(**{conn_param: "missing-reserved-arg"}) is None
    finally:
        target.conn.execute("DELETE FROM test_case_sensitivity WHERE id = ?", (row_id,))
        target.conn.execute("DELETE FROM test_reserved_args WHERE id = ?", (reserved_id,))


def test_unknown_override(target: SuiteTarget) -> None:
    q = target.queries("queries_unknown_override", "QueriesUnknownOverride")
    assert isinstance(q.conn, _CAPS[target.driver].conn_type)
    row_id = next_id()
    null_id = next_id()

    q.insert_unknown_override(id_=row_id, happened_at="2460500.5")
    q.insert_unknown_override(id_=null_id, happened_at=None)
    try:
        assert q.get_unknown_override(id_=row_id) == "2460500.5"
        assert q.get_unknown_override(id_=0) is None
        assert q.get_unknown_override(id_=null_id) is None
    finally:
        target.conn.execute("DELETE FROM test_unknown_override WHERE id IN (?, ?)", (row_id, null_id))


def test_slice_and_named_slice(extra_target: SuiteTarget) -> None:
    slice_q = extra_target.queries("queries_slice")
    named_q = extra_target.queries("queries_named_slice")
    base = next_id()
    ids = [base, next_id(), next_id(), next_id()]
    seed = [
        (ids[0], "a", "x"),
        (ids[1], "b", "y"),
        (ids[2], "c", None),
        (ids[3], "b", "y"),
    ]
    for row_id, name, note in seed:
        slice_q.insert_slice_row(id_=row_id, name=name, note=note)

    try:
        res = slice_q.get_slice_rows(ids=[ids[0], ids[2]])
        assert isinstance(res, slice_q.module.QueryResults)
        expected = [
            extra_target.models.TestSlice(id_=ids[0], name="a", note="x"),
            extra_target.models.TestSlice(id_=ids[2], name="c", note=None),
        ]
        assert list(res()) == expected
        assert list(res) == expected
        assert list(slice_q.get_slice_rows(ids=[])()) == []

        assert slice_q.get_slice_row_filtered(name="b", ids=[ids[1], ids[3]], id_=ids[1]) == extra_target.models.TestSlice(id_=ids[3], name="b", note="y")
        assert slice_q.get_slice_row_filtered(name="a", ids=[ids[0]], id_=ids[0]) is None

        assert [r.id_ for r in slice_q.get_slice_rows_by_notes(notes=["y"])()] == [ids[1], ids[3]]
        assert list(slice_q.get_slice_rows_by_notes(notes=[])()) == []

        assert [r.id_ for r in slice_q.get_slice_rows_by_name_or_note(names=["b", "x"])()] == [ids[0], ids[1], ids[3]]
        assert list(slice_q.get_slice_rows_by_name_or_note(names=[])()) == []

        assert [r.id_ for r in slice_q.get_slice_rows_by_name_or_note_filtered(names=["b", "x"], id_=ids[1])()] == [ids[0], ids[3]]
        assert list(slice_q.get_slice_rows_by_name_or_note_filtered(names=[], id_=ids[0])()) == []

        assert slice_q.get_first_slice_name(ids=[ids[1]], names=["a"]) == "a"
        assert slice_q.get_first_slice_name(ids=[], names=[]) is None

        # queries_named_slice across slice lengths 0..3
        for probe_ids, want in [
            ([], []),
            ([ids[1]], [ids[1]]),
            ([ids[1], ids[3]], [ids[1], ids[3]]),
            ([ids[0], ids[1], ids[3]], [ids[1], ids[3]]),
        ]:
            assert [r.id_ for r in named_q.get_named_slice_rows(ids=probe_ids, wanted="b")()] == want
            assert [r.id_ for r in named_q.get_named_slice_rows_reused(ids=probe_ids, wanted="b")()] == want
            assert [r.id_ for r in named_q.get_named_slice_rows_arg_first(wanted="b", ids=probe_ids)()] == want
            row = named_q.get_named_slice_row(ids=probe_ids, wanted="b")
            assert (row.id_ if row is not None else None) == (want[0] if want else None)

        assert [r.id_ for r in named_q.get_named_slice_rows_reused(ids=[ids[1], ids[3]], wanted="b")] == [ids[1], ids[3]]
        assert slice_q.delete_slice_rows(ids=[]) == 0
    finally:
        deleted = slice_q.delete_slice_rows(ids=ids)
        assert deleted == len(ids)


def test_sqlite3_any_param(sqlite3_conn: sqlite3.Connection) -> None:
    target = make_target("sqlite3", "dataclass", "functions", sqlite3_conn)
    q = target.queries("queries_any_param")
    row_id = next_id()
    tag = pathlib.PurePosixPath("a/b")
    sqlite3.register_adapter(pathlib.PurePosixPath, str)

    q.insert_any_param(id_=row_id, tag=tag)
    try:
        res = q.list_any_param_ids(tag=tag)
        assert list(res()) == [row_id]
        assert list(res) == [row_id]
    finally:
        sqlite3_conn.execute("DELETE FROM test_any_param WHERE id = ?", (row_id,))


def test_sqlite3_backslash_and_triple_quotes(sqlite3_conn: sqlite3.Connection) -> None:
    target = make_target("sqlite3", "dataclass", "functions", sqlite3_conn)
    backslash_q = target.queries("queries_backslash")
    quotes_q = target.queries("queries_triple_quote")
    bs_id = next_id()
    tq_id = next_id()

    backslash_q.insert_backslash_row(id_=bs_id, name="path", note="C:\\dir\\name")
    backslash_q.insert_backslash_row(id_=tq_id, name="quotes", note=None)
    try:
        assert backslash_q.get_backslash_pattern(id_=bs_id) == "a\\tb\\d+"
        assert backslash_q.get_backslash_pattern(id_=-1) is None
        assert backslash_q.get_backslash_note(id_=bs_id) == "C:\\dir\\name"
        assert backslash_q.get_backslash_note(id_=-1) is None

        assert quotes_q.get_triple_quote_pattern(id_=tq_id) == 'a"""b'
        assert quotes_q.get_triple_quote_pattern(id_=-1) is None
        assert quotes_q.get_both_quotes_pattern(id_=tq_id) == "a\"\"\"b'''c"
        assert quotes_q.get_both_quotes_pattern(id_=-1) is None
    finally:
        sqlite3_conn.execute("DELETE FROM test_slice WHERE id IN (?, ?)", (bs_id, tq_id))
