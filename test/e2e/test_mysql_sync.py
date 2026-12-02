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
"""Parameterized E2E tests for sync MySQL driver (pymysql)."""

from __future__ import annotations

import collections
import collections.abc
import datetime
import decimal
import json
import math
import typing

import pymysql
import pymysql.cursors
import pytest

from test.converters import Preferences
from test.e2e.harness import ALL_MODELS
from test.e2e.harness import ALL_STYLES
from test.e2e.harness import PymysqlNoRowConn
from test.e2e.harness import SuiteTarget
from test.e2e.harness import load_module
from test.e2e.harness import make_target
from test.e2e.harness import next_id
from test.e2e.harness import replace_field

_MATRIX: typing.Final[list[tuple[str, str]]] = [(model, style) for model in ALL_MODELS for style in ALL_STYLES]
_EXPECTED_YEAR: typing.Final[int] = 2026
_THIRD_PARTY_TOTAL: typing.Final[int] = 9000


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
    pymysql_conn: pymysql.Connection,
) -> SuiteTarget:
    model_type, style = request.param
    return make_target("pymysql", model_type, style, pymysql_conn, has_enums=True)


@pytest.fixture
def seeded(target: SuiteTarget) -> collections.abc.Generator[tuple[SuiteTarget, typing.Any, typing.Any], None, None]:
    q = target.queries()
    main = _make_sample_model(target, next_id())
    inner = _make_inner_model(target, main)
    q.insert_one_mysql_type(**_insert_kwargs(main))
    q.insert_one_inner_mysql_type(**_insert_kwargs(inner, id_key="table_id"))
    try:
        yield target, main, inner
    finally:
        q.delete_one_mysql_type(id_=main.id_)
        with target.conn.cursor() as cur:
            cur.execute("DELETE FROM test_inner_mysql_types WHERE table_id = %s", (inner.table_id,))


def test_conn_property(target: SuiteTarget) -> None:
    q = target.queries()
    assert q.conn is target.conn


def test_get_one_scalar_and_missing(seeded: tuple[SuiteTarget, typing.Any, typing.Any]) -> None:
    target, main, inner = seeded
    q = target.queries()

    got = q.get_one_mysql_type(id_=main.id_)
    assert isinstance(got, target.models.TestMysqlType)
    assert got.tinyint1_test is True
    assert got.bool_test is True
    assert got.boolean_test is False
    assert str(got.decimal_test) == "1234.5000"
    assert str(got.numeric_test) == "87.60"
    assert got.mood is target.enums.TestMysqlTypesMood.VALUE_24H
    assert got.tag is target.enums.TestMysqlTypesTag.BETA
    assert _normalize_mysql_row(got, main) == main
    assert q.get_one_mysql_type(id_=0) is None

    got_inner = q.get_one_inner_mysql_type(table_id=inner.table_id)
    assert isinstance(got_inner, target.models.TestInnerMysqlType)
    assert got_inner == inner
    assert q.get_one_inner_mysql_type(table_id=0) is None

    assert target.enums.TestMysqlTypesMood.VALUE_24H.value == "24h"
    assert target.enums.TestMysqlTypesMood.VALUE__HIDDEN.value == "_hidden"
    assert target.enums.TestInnerMysqlTypesMood.VALUE_24H.value == "24h"
    assert target.enums.TestMysqlTypesTag.BETA.value == "beta"

    assert q.get_one_date(id_=main.id_, date_test=main.date_test) == main.date_test
    assert q.get_one_date(id_=0, date_test=main.date_test) is None
    assert q.get_one_datetime(id_=main.id_, datetime_test=main.datetime_test) == main.datetime_test
    assert q.get_one_datetime(id_=0, datetime_test=main.datetime_test) is None
    assert q.get_one_time(id_=main.id_, time_test=main.time_test) == main.time_test
    assert q.get_one_time(id_=0, time_test=main.time_test) is None
    assert q.get_one_bool(id_=main.id_, tinyint1_test=True) is True
    assert q.get_one_bool(id_=0, tinyint1_test=True) is None
    assert q.get_one_decimal(id_=main.id_, decimal_test=main.decimal_test) == main.decimal_test
    assert q.get_one_decimal(id_=0, decimal_test=main.decimal_test) is None
    assert q.get_one_blob(id_=main.id_, blob_test=main.blob_test) == main.blob_test
    assert q.get_one_blob(id_=0, blob_test=main.blob_test) is None
    assert q.get_one_bit(id_=main.id_) == memoryview(b"\x80")
    assert q.get_one_bit(id_=0) is None
    assert q.get_one_year(id_=main.id_) == _EXPECTED_YEAR
    assert q.get_one_year(id_=0) is None
    got_json = q.get_one_json(id_=main.id_)
    assert got_json is not None
    assert json.loads(got_json) == {"foo": "bar"}
    assert q.get_one_json(id_=0) is None
    assert q.get_one_mood(id_=main.id_, mood=main.mood) is target.enums.TestMysqlTypesMood.VALUE_24H
    assert q.get_one_mood(id_=0, mood=main.mood) is None
    assert q.get_one_tag(id_=main.id_) is target.enums.TestMysqlTypesTag.BETA
    assert q.get_one_tag(id_=0) is None


def test_many_count_update_cursor_and_execlastid(seeded: tuple[SuiteTarget, typing.Any, typing.Any]) -> None:
    target, main, inner = seeded
    q = target.queries()

    # :many (both eager () and cursor iteration)
    many_main = q.get_many_mysql_type(id_=main.id_)
    assert [_normalize_mysql_row(r, main) for r in many_main()] == [main]
    assert [_normalize_mysql_row(r, main) for r in many_main] == [main]

    for res, expected in [
        (q.get_many_inner_mysql_type(table_id=inner.table_id), [inner]),
        (q.get_many_nullable_inner_mysql_type(table_id=inner.table_id, int_test=None), [inner]),
        (q.get_many_nullable_inner_mysql_type(table_id=inner.table_id, int_test=0), []),
        (q.get_many_date(id_=main.id_, date_test=main.date_test), [main.date_test]),
        (q.get_many_time(id_=main.id_, time_test=main.time_test), [main.time_test]),
        (q.get_many_bool(id_=main.id_, tinyint1_test=True), [True]),
        (q.get_many_decimal(id_=main.id_, decimal_test=main.decimal_test), [main.decimal_test]),
    ]:
        assert list(res()) == expected
        assert list(res) == expected

    moods_res = q.get_many_mood(mood=main.mood)
    assert len(moods_res()) >= 1
    assert all(m is target.enums.TestMysqlTypesMood.VALUE_24H for m in moods_res)

    months_res = q.list_months()
    assert "2026-01" in list(months_res())
    assert "2026-01" in list(months_res)

    # count(*) + NoRowConn
    count = q.count_mysql_types()
    assert count is not None
    assert count >= 1
    assert q.with_conn(PymysqlNoRowConn()).count_mysql_types() is None

    # :execrows (1 changed, 0 noop, 0 missing)
    assert q.update_varchar_test(varchar_test="updated varchar", id_=main.id_) == 1
    assert q.update_varchar_test(varchar_test="updated varchar", id_=main.id_) == 0
    assert q.update_varchar_test(varchar_test="updated varchar", id_=0) == 0

    # :execresult
    cur = q.all_mysql_types_cursor()
    try:
        assert isinstance(cur, pymysql.cursors.Cursor)
        rows = cur.fetchall()
        assert main.id_ in {row[0] for row in rows}
    finally:
        cur.close()

    # :execlastid
    first_id = q.insert_exec_last_id(name=f"first-{main.id_}")
    second_id = q.insert_exec_last_id(name=f"second-{main.id_}")
    assert isinstance(first_id, int)
    assert first_id > 0
    assert isinstance(second_id, int)
    assert second_id > first_id
    assert q.get_exec_last_id_name(id_=first_id) == f"first-{main.id_}"
    assert q.get_exec_last_id_name(id_=0) is None
    assert q.touch_exec_last_id(name="missing", id_=-1) is None
    with target.conn.cursor() as cleanup_cur:
        cleanup_cur.execute("DELETE FROM test_execlastid WHERE id IN (%s, %s)", (first_id, second_id))


def test_value_normalization(target: SuiteTarget) -> None:
    q = target.queries()
    row_id = next_id()
    raw = replace_field(
        _make_sample_model(target, row_id),
        decimal_test=decimal.Decimal("12.34"),
        numeric_test=decimal.Decimal("3.5"),
        char_test="AB   ",
        binary_test=memoryview(b"abc"),
    )
    q.insert_one_mysql_type(**_insert_kwargs(raw))
    try:
        got = q.get_one_mysql_type(id_=row_id)
        assert got is not None
        assert str(got.decimal_test) == "12.3400"
        assert str(got.numeric_test) == "3.50"
        assert got.char_test == "AB"
        assert bytes(got.binary_test) == b"abc" + b"\x00" * 13
    finally:
        q.delete_one_mysql_type(id_=row_id)


def test_type_override_and_reserved_args(target: SuiteTarget) -> None:
    q = target.queries()
    row_id = next_id()
    null_id = next_id()
    override = target.models.TestTypeOverride(id_=row_id, text_test=collections.UserString("Test"))
    q.insert_type_override(id_=row_id, text_test=override.text_test)
    q.insert_type_override(id_=null_id, text_test=None)

    reserved_id = next_id()
    reserved_val = f"pymysql-reserved-{reserved_id}"
    conn_param = "conn" if target.style == "classes" else "conn_2"
    q.insert_reserved_arg(id_=reserved_id, **{conn_param: reserved_val})
    try:
        got = q.get_type_override(id_=row_id)
        assert got is not None
        assert isinstance(got.text_test, collections.UserString)
        assert got == override

        got_null = q.get_type_override(id_=null_id)
        assert got_null is not None
        assert got_null.text_test is None
        assert q.get_type_override(id_=0) is None

        got_res = q.get_reserved_arg(**{conn_param: reserved_val})
        assert got_res is not None
        assert got_res.id_ == reserved_id
        assert q.get_reserved_arg(**{conn_param: "missing-reserved"}) is None
    finally:
        with target.conn.cursor() as cur:
            cur.execute("DELETE FROM test_type_override WHERE id IN (%s, %s)", (row_id, null_id))
            cur.execute("DELETE FROM test_reserved_args WHERE id = %s", (reserved_id,))


def test_case_sensitivity(target: SuiteTarget) -> None:
    case_q = target.queries("queries_case", "QueriesCase")
    assert case_q.conn is target.conn
    c1, c2 = next_id(), next_id()
    case_dt = datetime.datetime(2026, 7, 19, 8, 15)
    case_dec = decimal.Decimal("12.34")
    case_q.insert_case_row(id_=c1, upper_dt=case_dt, prec_dec=case_dec)
    case_q.insert_case_row(id_=c2, upper_dt=case_dt, prec_dec=case_dec)
    try:
        got_c = case_q.get_case_row(id_=c1)
        assert got_c is not None
        assert got_c.upper_dt == case_dt
        assert got_c.prec_dec == case_dec
        assert case_q.get_case_row(id_=0) is None

        low = case_q.count_case_rows(id_=c1)
        high = case_q.count_case_rows(id_=c2)
        assert low is not None
        assert high is not None
        assert low - high == 1
        assert case_q.with_conn(PymysqlNoRowConn()).count_case_rows(id_=0) is None
    finally:
        with target.conn.cursor() as cur:
            cur.execute("DELETE FROM test_case_sensitivity WHERE id IN (%s, %s)", (c1, c2))


def test_enum_override(target: SuiteTarget) -> None:
    eo_q = target.queries("queries_enum_override", "QueriesEnumOverride")
    assert eo_q.conn is target.conn
    e1, e2 = next_id(), next_id()
    eo_q.insert_enum_override(id_=e1, mood_test="happy")
    eo_q.insert_enum_override(id_=e2, mood_test="sad")
    with pytest.raises(ValueError, match="angry"):
        eo_q.insert_enum_override(id_=next_id(), mood_test="angry")
    try:
        assert eo_q.get_enum_override_mood(id_=e1) == "happy"
        assert eo_q.get_enum_override_mood(id_=0) is None

        list_res = eo_q.list_enum_override_by_ids(ids=[e1, e2])
        expected_eo = [
            target.models.TestEnumOverride(id_=e1, mood_test="happy"),
            target.models.TestEnumOverride(id_=e2, mood_test="sad"),
        ]
        assert list(list_res()) == expected_eo
        assert list(list_res) == expected_eo
        assert list(eo_q.list_enum_override_by_ids(ids=[])()) == []

        happy_n = eo_q.count_enum_override_by_moods(moods=["happy"])
        sad_n = eo_q.count_enum_override_by_moods(moods=["sad"])
        both_n = eo_q.count_enum_override_by_moods(moods=("happy", "sad"))
        assert happy_n is not None
        assert sad_n is not None
        assert both_n is not None
        assert happy_n >= 1
        assert sad_n >= 1
        assert both_n == happy_n + sad_n
        assert eo_q.count_enum_override_by_moods(moods=[]) == 0
        with pytest.raises(ValueError, match="not-a-mood"):
            eo_q.count_enum_override_by_moods(moods=["not-a-mood"])
        assert eo_q.with_conn(PymysqlNoRowConn()).count_enum_override_by_moods(moods=[]) is None
    finally:
        with target.conn.cursor() as cur:
            cur.execute("DELETE FROM test_enum_override WHERE id IN (%s, %s)", (e1, e2))


def test_field_namings_and_invalid_identifiers(target: SuiteTarget) -> None:
    fn_q = target.queries("queries_field_namings", "QueriesFieldNamings")
    assert fn_q.conn is target.conn
    fn_id = next_id()
    with target.conn.cursor() as cur:
        cur.execute("INSERT INTO test_field_namings (id, outputs) VALUES (%s, %s)", (fn_id, '{"a": 1}'))
    try:
        got_fn = fn_q.get_field_naming(id_=fn_id)
        assert got_fn is not None
        assert json.loads(got_fn.outputs) == {"a": 1}
        assert fn_q.get_field_naming(id_=0) is None

        joined = fn_q.get_joined_field_namings(id_=fn_id)
        assert joined is not None
        assert json.loads(joined.outputs) == {"a": 1}
        assert json.loads(joined.outputs_2) == {"a": 1}
        assert fn_q.get_joined_field_namings(id_=0) is None

        fn_q.set_field_naming_outputs(outputs='{"a": 2}', id_=fn_id)
        updated_fn = fn_q.get_field_naming(id_=fn_id)
        assert updated_fn is not None
        assert json.loads(updated_fn.outputs) == {"a": 2}
    finally:
        with target.conn.cursor() as cur:
            cur.execute("DELETE FROM test_field_namings WHERE id = %s", (fn_id,))

    inv_q = target.queries("queries_invalid_identifiers", "QueriesInvalidIdentifiers")
    assert inv_q.conn is target.conn
    inv_id = next_id()
    inv_q.insert_invalid_identifiers(id_=inv_id, column_3p_="3%", new_notes="hello")
    inv_q.insert_third_party_stat(id_=inv_id, total=_THIRD_PARTY_TOTAL)
    try:
        inv_row = inv_q.get_invalid_identifiers(id_=inv_id)
        assert inv_row is not None
        assert inv_row.column_3p_ == "3%"
        assert inv_row.new_notes == "hello"
        assert inv_row.column__pct is None
        assert inv_q.get_invalid_identifiers(id_=0) is None

        stat = inv_q.get_third_party_stat(id_=inv_id)
        assert isinstance(stat, target.models.Model3RdPartyStat)
        assert stat.total == _THIRD_PARTY_TOTAL
        assert inv_q.get_third_party_stat(id_=0) is None
    finally:
        with target.conn.cursor() as cur:
            cur.execute("DELETE FROM test_invalid_identifiers WHERE id = %s", (inv_id,))
            cur.execute("DELETE FROM `3rd_party_stats` WHERE id = %s", (inv_id,))


def test_slice_queries(pymysql_conn: pymysql.Connection) -> None:
    target = make_target("pymysql", "dataclass", "functions", pymysql_conn, has_enums=True)
    sq = target.queries("queries_slice")
    ids = [next_id(), next_id(), next_id(), next_id()]
    for row_id, name, note in [
        (ids[0], "a", "x"),
        (ids[1], "b", "y"),
        (ids[2], "c", None),
        (ids[3], "b", "y"),
    ]:
        sq.insert_slice_row(id_=row_id, name=name, note=note)
    try:
        res = sq.get_slice_rows(ids=[ids[0], ids[2]])
        expected = [
            target.models.TestSlice(id_=ids[0], name="a", note="x"),
            target.models.TestSlice(id_=ids[2], name="c", note=None),
        ]
        assert list(res()) == expected
        assert list(res) == expected
        assert list(sq.get_slice_rows(ids=[])()) == []

        assert sq.get_slice_row_filtered(name="b", ids=[ids[1], ids[3]], id_=ids[1]) == target.models.TestSlice(id_=ids[3], name="b", note="y")
        assert sq.get_slice_row_filtered(name="a", ids=[ids[0]], id_=ids[0]) is None

        assert [r.id_ for r in sq.get_slice_rows_by_notes(notes=["y"])()] == [ids[1], ids[3]]
        assert list(sq.get_slice_rows_by_notes(notes=[])()) == []

        assert [r.id_ for r in sq.get_slice_rows_by_name_or_note(names=["b", "x"])()] == [ids[0], ids[1], ids[3]]
        assert list(sq.get_slice_rows_by_name_or_note(names=[])()) == []

        assert [r.id_ for r in sq.get_slice_rows_by_name_or_note_filtered(names=["b", "x"], id_=ids[1])()] == [ids[0], ids[3]]
        assert list(sq.get_slice_rows_by_name_or_note_filtered(names=[], id_=ids[0])()) == []

        assert sq.get_first_slice_name(ids=[ids[1]], names=["a"]) == "a"
        assert sq.get_first_slice_name(ids=[], names=[]) is None
        assert sq.delete_slice_rows(ids=[]) == 0
    finally:
        assert sq.delete_slice_rows(ids=ids) == len(ids)


def test_converters_and_backslash(pymysql_conn: pymysql.Connection) -> None:
    target = make_target("pymysql", "dataclass", "functions", pymysql_conn, has_enums=True)
    cq = target.queries("queries_converters")
    cid1, cid2 = next_id(), next_id()
    dark_prefs = Preferences(theme="dark", notifications=True)
    light_off = Preferences(theme="light", notifications=False)
    light_on = Preferences(theme="light", notifications=True)
    cq.insert_converted(id_=cid1, prefs=dark_prefs, maybe_prefs=None, tags=frozenset({"alpha", "beta"}))
    cq.insert_converted(id_=cid2, prefs=light_off, maybe_prefs=light_on, tags=frozenset({"gamma"}))
    try:
        got1 = cq.get_converted(id_=cid1)
        assert got1 is not None
        assert got1.prefs == dark_prefs
        assert got1.maybe_prefs is None
        assert got1.tags == frozenset({"alpha", "beta"})
        assert cq.get_converted(id_=0) is None

        got2 = cq.get_converted(id_=cid2)
        assert got2 == target.models.TestConverter(
            id_=cid2,
            prefs=light_off,
            maybe_prefs=light_on,
            tags=frozenset({"gamma"}),
        )

        tag_res = cq.list_converted_by_tags(tags=frozenset({"alpha", "beta"}))
        assert list(tag_res()) == [cid1]
        assert list(tag_res) == [cid1]
    finally:
        cq.delete_converted(id_=cid1)
        cq.delete_converted(id_=cid2)
    assert cq.get_converted(id_=cid1) is None

    # queries_backslash
    bq = target.queries("queries_backslash")
    bs_id = next_id()
    bq.insert_backslash_row(id_=bs_id, name="path", note="C:\\dir\\name")
    try:
        assert bq.get_backslash_pattern(id_=bs_id) == "a\\tb\\d+"
        assert bq.get_backslash_pattern(id_=-1) is None
        assert bq.get_backslash_note(id_=bs_id) == "C:\\dir\\name"
        assert bq.get_backslash_note(id_=-1) is None
    finally:
        with pymysql_conn.cursor() as cur:
            cur.execute("DELETE FROM test_slice WHERE id = %s", (bs_id,))


def test_dbtype_override(pymysql_conn: pymysql.Connection) -> None:
    target = make_target("pymysql", "dbtype", "functions", pymysql_conn)
    q = target.queries("queries_dbtype_override")
    row_id = next_id()
    stamp = "2026-01-02T03:04:05"

    q.insert_dbtype_override(id_=row_id, happened_at=stamp)
    try:
        got = q.get_dbtype_override(id_=row_id)
        assert got == target.models.TestDbtypeOverride(id_=row_id, happened_at=stamp)
        assert isinstance(got.happened_at, str)
        with pymysql_conn.cursor() as cur:
            cur.execute("SELECT happened_at FROM test_dbtype_override WHERE id = %s", (row_id,))
            raw = cur.fetchone()
        assert raw is not None
        assert raw[0] == datetime.datetime.fromisoformat(stamp)
    finally:
        with pymysql_conn.cursor() as cur:
            cur.execute("DELETE FROM test_dbtype_override WHERE id = %s", (row_id,))
    assert q.get_dbtype_override(id_=row_id) is None


@pytest.mark.parametrize("style", ALL_STYLES)
def test_omit_typechecking_block(style: str, pymysql_conn: pymysql.Connection) -> None:
    mod = load_module("pymysql", "omit_tc", style, "queries_enum_override")
    assert mod.INSERT_ENUM_OVERRIDE

    target = make_target("pymysql", "omit_tc", style, pymysql_conn, has_enums=True)
    q = target.queries("queries_enum_override", "QueriesEnumOverride")
    assert q.conn is pymysql_conn

    id1, id2 = next_id(), next_id()
    q.insert_enum_override(id_=id1, mood_test="happy")
    q.insert_enum_override(id_=id2, mood_test="sad")
    with pytest.raises(ValueError, match="angry"):
        q.insert_enum_override(id_=next_id(), mood_test="angry")
    try:
        assert q.get_enum_override_mood(id_=id1) == "happy"
        assert q.get_enum_override_mood(id_=0) is None

        res = q.list_enum_override_by_ids(ids=[id1, id2])
        assert {r.id_: r.mood_test for r in res()} == {id1: "happy", id2: "sad"}
        assert {r.id_: r.mood_test for r in res} == {id1: "happy", id2: "sad"}
        assert list(q.list_enum_override_by_ids(ids=[])()) == []
        assert list(q.list_enum_override_by_ids(ids=[])) == []

        assert q.count_enum_override_by_moods(moods=[]) == 0
        assert q.with_conn(PymysqlNoRowConn()).count_enum_override_by_moods(moods=[]) is None
    finally:
        with pymysql_conn.cursor() as cur:
            cur.execute("DELETE FROM test_enum_override WHERE id IN (%s, %s)", (id1, id2))
