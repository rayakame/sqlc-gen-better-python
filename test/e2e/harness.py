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
"""Shared harness for parameterized end-to-end tests."""

from __future__ import annotations

import asyncio
import dataclasses
import functools
import importlib
import itertools
import typing

import attrs
import msgspec
import pydantic

if typing.TYPE_CHECKING:
    import types

GENERATED_ROOT: typing.Final[str] = "test._generated"
ALL_MODELS: typing.Final[tuple[str, ...]] = ("attrs", "dataclass", "msgspec", "pydantic")
ALL_STYLES: typing.Final[tuple[str, ...]] = ("classes", "functions")

_id_counter = itertools.count(100_000)


def next_id() -> int:
    """Return a unique positive integer ID for the current test process.

    Returns
    -------
    int
        A monotonically increasing integer ID.
    """
    return next(_id_counter)


def load_module(driver: str, variant: str, style: str, module: str) -> types.ModuleType:
    """Import a generated Python module for a driver, variant, and style.

    Returns
    -------
    types.ModuleType
        The imported generated module.
    """
    return importlib.import_module(f"{GENERATED_ROOT}.driver_{driver}.{variant}.{style}.{module}")


class BoundQueries:
    """Uniform facade over a generated Querier class or functions module."""

    def __init__(
        self,
        module: types.ModuleType,
        style: str,
        conn: typing.Any,
        class_name: str = "Queries",
    ) -> None:
        self._module = module
        self._style = style
        self._conn = conn
        self._class_name = class_name
        self._instance: typing.Any = getattr(module, class_name)(conn=conn) if style == "classes" else None

    @property
    def module(self) -> types.ModuleType:
        """Underlying generated module.

        Returns
        -------
        types.ModuleType
            The generated module containing models, params, and QueryResults.
        """
        return self._module

    @property
    def style(self) -> str:
        """Code generation style (`classes` or `functions`).

        Returns
        -------
        str
            The style name.
        """
        return self._style

    @property
    def conn(self) -> typing.Any:
        """Active connection, read through the Querier property in `classes` mode.

        Returns
        -------
        typing.Any
            The bound database connection.
        """
        if self._style == "classes":
            return self._instance.conn
        return self._conn

    def with_conn(self, conn: typing.Any) -> BoundQueries:
        """Return a copy bound to a different connection (for example a no-row stub).

        Returns
        -------
        BoundQueries
            A new facade bound to `conn`.
        """
        return BoundQueries(self._module, self._style, conn, self._class_name)

    def __getattr__(self, name: str) -> typing.Any:
        """Dispatch a query call to either the Querier method or a conn-bound function.

        Returns
        -------
        typing.Any
            A callable that invokes the generated query.
        """
        if self._style == "classes":
            return getattr(self._instance, name)
        fn = getattr(self._module, name)
        return functools.partial(fn, conn=self._conn)


@dataclasses.dataclass(frozen=True)
class SuiteTarget:
    """Generated package target bound to a live connection."""

    driver: str
    variant: str
    style: str
    conn: typing.Any
    models: typing.Any
    enums: typing.Any = None

    def queries(self, module: str = "queries", class_name: str = "Queries") -> BoundQueries:
        """Load and bind a generated query module for this target.

        Returns
        -------
        BoundQueries
            A uniform facade over the module's queries.
        """
        mod = load_module(self.driver, self.variant, self.style, module)
        return BoundQueries(mod, self.style, self.conn, class_name)


def make_target(
    driver: str,
    variant: str,
    style: str,
    conn: typing.Any,
    *,
    has_enums: bool = False,
) -> SuiteTarget:
    """Build a `SuiteTarget` for a generated package.

    Returns
    -------
    SuiteTarget
        The initialized target holding loaded `models` and optional `enums`.
    """
    models_mod = load_module(driver, variant, style, "models")
    enums_mod = load_module(driver, variant, style, "enums") if has_enums else None
    return SuiteTarget(
        driver=driver,
        variant=variant,
        style=style,
        conn=conn,
        models=models_mod,
        enums=enums_mod,
    )


def replace_field(obj: typing.Any, **updates: typing.Any) -> typing.Any:
    """Return a copy of a generated model instance with updated field values.

    Returns
    -------
    typing.Any
        A copy of `obj` with `updates` applied.

    Raises
    ------
    TypeError
        If `obj` is not an instance of a supported generated model type.
    """
    if isinstance(obj, pydantic.BaseModel):
        return obj.model_copy(update=updates)
    if isinstance(obj, msgspec.Struct):
        return msgspec.structs.replace(obj, **updates)
    if attrs.has(typing.cast("type[object]", type(obj))):
        return attrs.evolve(obj, **updates)
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return dataclasses.replace(obj, **updates)
    msg = f"Unsupported model instance: {type(obj)!r}"
    raise TypeError(msg)


class AsyncpgNoRowConn:
    """Minimal asyncpg-like connection whose `fetchrow` always returns None."""

    @staticmethod
    async def fetchrow(_query: str, *_args: object) -> None:
        """Yield once and return None."""
        await asyncio.sleep(0)


class _AsyncNoRowCursor:
    @staticmethod
    async def fetchone() -> None:
        await asyncio.sleep(0)


class PsycopgAsyncNoRowConn:
    """Minimal async psycopg-like connection whose cursor returns no rows."""

    @staticmethod
    async def execute(_query: object, _params: object = None) -> _AsyncNoRowCursor:
        """Return a cursor whose `fetchone` returns None.

        Returns
        -------
        _AsyncNoRowCursor
            An empty async cursor stub.
        """
        await asyncio.sleep(0)
        return _AsyncNoRowCursor()


class _SyncNoRowCursor:
    @staticmethod
    def fetchone() -> None:
        return None


class PsycopgSyncNoRowConn:
    """Minimal sync psycopg-like connection whose cursor returns no rows."""

    @staticmethod
    def execute(_query: object, _params: object = None) -> _SyncNoRowCursor:
        """Return a cursor whose `fetchone` returns None.

        Returns
        -------
        _SyncNoRowCursor
            An empty sync cursor stub.
        """
        return _SyncNoRowCursor()


class _SyncContextNoRowCursor:
    def __enter__(self) -> typing.Self:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    @staticmethod
    def execute(_query: str, _params: object = None) -> None:
        return None

    @staticmethod
    def fetchone() -> None:
        return None


class PymysqlNoRowConn:
    """Minimal PyMySQL-like connection whose cursor returns no rows."""

    @staticmethod
    def cursor() -> _SyncContextNoRowCursor:
        """Return a context-managed cursor whose `fetchone` returns None.

        Returns
        -------
        _SyncContextNoRowCursor
            An empty PyMySQL cursor stub.
        """
        return _SyncContextNoRowCursor()


class _AsyncContextNoRowCursor:
    async def __aenter__(self) -> typing.Self:
        await asyncio.sleep(0)
        return self

    async def __aexit__(self, *_exc: object) -> None:
        await asyncio.sleep(0)

    @staticmethod
    async def execute(_query: str, _params: object = None) -> None:
        await asyncio.sleep(0)

    @staticmethod
    async def fetchone() -> None:
        await asyncio.sleep(0)


class AsyncmyNoRowConn:
    """Minimal asyncmy-like connection whose cursor returns no rows."""

    @staticmethod
    def cursor() -> _AsyncContextNoRowCursor:
        """Return an async context-managed cursor whose `fetchone` returns None.

        Returns
        -------
        _AsyncContextNoRowCursor
            An empty asyncmy cursor stub.
        """
        return _AsyncContextNoRowCursor()
