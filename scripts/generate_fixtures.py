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
"""Build the WASM plugin and generate Python test fixtures via sqlc."""

from __future__ import annotations

import argparse
import collections.abc
import dataclasses
import hashlib
import json
import os
import pathlib
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import]
import typing

REPO_ROOT: typing.Final[pathlib.Path] = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_WASM_PATH: typing.Final[pathlib.Path] = REPO_ROOT / "sqlc-gen-better-python.wasm"
DEFAULT_OUT_DIR: typing.Final[pathlib.Path] = REPO_ROOT / "test" / "_generated"
SQL_ROOT: typing.Final[pathlib.Path] = REPO_ROOT / "test" / "sql"
PACKAGE_ROOT: typing.Final[str] = "test._generated"

ALL_DRIVERS: typing.Final[tuple[str, ...]] = (
    "asyncpg",
    "psycopg_async",
    "psycopg_sync",
    "sqlite3",
    "aiosqlite",
    "turso_sync",
    "turso_async",
    "pymysql",
    "asyncmy",
)

_INIT_TEMPLATE: typing.Final[str] = """# Copyright (c) 2025-present Rayakame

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
\"\"\"Generated test fixtures package.\"\"\"
"""

_VARIANT_RUFF_CONFIGS: typing.Final[dict[str, str]] = {
    "attrs": ('extend = "../../../../ruff.toml"\n\n[lint.pydocstyle]\nconvention = "numpy"\n'),
    "dataclass": ('extend = "../../../../ruff.toml"\n\n[lint.pydocstyle]\nconvention = "google"\n'),
    "dbtype": ('extend = "../../../../ruff.toml"\n\n[lint.pydocstyle]\nconvention = "google"\n'),
    "msgspec": ('extend = "../../../../ruff.toml"\n\n[lint.pydocstyle]\nconvention = "pep257"\n'),
    "omit_tc": ('extend = "../../../../ruff.toml"\n\n[lint.pydocstyle]\nconvention = "google"\n'),
    "pydantic": ('extend = "../../../../ruff.toml"\n\n[lint.flake8-type-checking]\nruntime-evaluated-base-classes = ["pydantic.BaseModel"]\n\n[lint.pydocstyle]\nconvention = "google"\n'),
}

type JsonScalar = str | int | bool
type JsonValue = JsonScalar | collections.abc.Sequence[JsonValue] | collections.abc.Mapping[str, JsonValue]


@dataclasses.dataclass(frozen=True)
class CodegenSpec:
    """Single sqlc codegen block inside a driver fixture matrix."""

    variant: str
    style: str
    schema: str
    queries: tuple[str, ...]
    model_type: str
    docstrings: str
    omit_unused_models: bool = True
    speedups: bool = False
    omit_kwargs_limit: int | None = None
    omit_typechecking_block: bool = False
    overrides: tuple[collections.abc.Mapping[str, JsonValue], ...] = ()
    converters: tuple[collections.abc.Mapping[str, JsonValue], ...] = ()


@dataclasses.dataclass(frozen=True)
class DriverSpec:
    """Fixture matrix specification for one Python driver."""

    driver: str
    engine: str
    blocks: tuple[CodegenSpec, ...]


_USER_STRING_OVERRIDE: typing.Final[dict[str, JsonValue]] = {
    "column": "test_type_override.text_test",
    "py_type": {"import": "collections", "package": "UserString", "type": "UserString"},
}
_ENUM_STR_OVERRIDE: typing.Final[dict[str, JsonValue]] = {
    "column": "test_enum_override.mood_test",
    "py_type": {"type": "str"},
}
_COPY_AMOUNT_OVERRIDE: typing.Final[dict[str, JsonValue]] = {
    "column": "test_copy_override.amount",
    "py_type": {"type": "float"},
}
_PRICE_FLOAT_OVERRIDE: typing.Final[dict[str, JsonValue]] = {
    "column": "test_override_conversion.price",
    "py_type": {"type": "float"},
}
_JULIANDAY_STR_OVERRIDE: typing.Final[dict[str, JsonValue]] = {
    "db_type": "JULIANDAY",
    "py_type": {"type": "str"},
}
_TAGTYPE_PATH_OVERRIDE: typing.Final[dict[str, JsonValue]] = {
    "db_type": "TAGTYPE",
    "py_type": {"import": "pathlib", "package": "PurePosixPath", "type": "PurePosixPath"},
}

_CONVERTER_PREFS: typing.Final[dict[str, JsonValue]] = {
    "name": "prefs",
    "py_type": {"import": "test.converters", "package": "Preferences", "type": "Preferences"},
    "to_db": "test.converters.encode_preferences",
    "from_db": "test.converters.decode_preferences",
}
_CONVERTER_TAGS: typing.Final[dict[str, JsonValue]] = {
    "name": "tags",
    "py_type": {"type": "frozenset[str]"},
    "to_db": "test.converters.encode_tags",
    "from_db": "test.converters.decode_tags",
}
_CONVERTER_LABEL: typing.Final[dict[str, JsonValue]] = {
    "name": "label",
    "py_type": {"import": "pathlib", "package": "PurePosixPath", "type": "PurePosixPath"},
    "to_db": "test.converters.encode_label",
    "from_db": "test.converters.decode_label",
}
_CONVERTER_STAMP: typing.Final[dict[str, JsonValue]] = {
    "name": "stamp",
    "py_type": {"type": "str"},
    "to_db": "test.converters.encode_stamp",
    "from_db": "test.converters.decode_stamp",
}

_STANDARD_MODELS: typing.Final[tuple[tuple[str, str], ...]] = (
    ("attrs", "numpy"),
    ("dataclass", "google"),
    ("msgspec", "pep257"),
    ("pydantic", "google"),
)


def _postgres_driver(driver: str, *, include_backslash: bool = False) -> DriverSpec:
    schema = "postgres/schema.sql"
    base_queries = (
        "postgres/queries.sql",
        "postgres/queries_enum_override.sql",
        "postgres/queries_copy_override.sql",
        "postgres/queries_field_namings.sql",
        "postgres/queries_invalid_identifiers.sql",
    )
    base_overrides = (_USER_STRING_OVERRIDE, _ENUM_STR_OVERRIDE, _COPY_AMOUNT_OVERRIDE)
    conv_overrides = (
        *base_overrides,
        {"column": "test_converters.prefs", "converter": "prefs"},
        {"column": "test_converters.maybe_prefs", "converter": "prefs"},
        {"column": "test_converters.tags", "converter": "tags"},
        {"db_type": "converter_label", "converter": "label"},
    )
    conv_queries = (*base_queries, "postgres/queries_converters.sql")
    if include_backslash:
        conv_queries = (*conv_queries, "postgres/queries_backslash.sql")

    blocks: list[CodegenSpec] = []
    for model_type, docstrings in _STANDARD_MODELS:
        for style in ("classes", "functions"):
            is_dc_fn = model_type == "dataclass" and style == "functions"
            blocks.append(
                CodegenSpec(
                    variant=model_type,
                    style=style,
                    schema=schema,
                    queries=conv_queries if is_dc_fn else base_queries,
                    model_type=model_type,
                    docstrings=docstrings,
                    speedups=model_type == "attrs",
                    overrides=conv_overrides if is_dc_fn else base_overrides,
                    converters=(_CONVERTER_PREFS, _CONVERTER_TAGS, _CONVERTER_LABEL) if is_dc_fn else (),
                ),
            )

    blocks.extend(
        CodegenSpec(
            variant="omit_tc",
            style=style,
            schema=schema,
            queries=("postgres/queries_enum_override.sql",),
            model_type="dataclass",
            docstrings="google",
            omit_typechecking_block=True,
            overrides=(_ENUM_STR_OVERRIDE,),
        )
        for style in ("classes", "functions")
    )
    return DriverSpec(driver=driver, engine="postgresql", blocks=tuple(blocks))


def _sqlite_sync_driver(driver: str, *, is_sqlite3: bool) -> DriverSpec:
    schema = "sqlite/schema.sql"
    base_queries = (
        "sqlite/queries.sql",
        "sqlite/queries_override_adapter.sql",
        "sqlite/queries_override_converter.sql",
        "sqlite/queries_case.sql",
        "sqlite/queries_unknown_override.sql",
    )
    extra_dc_fn_queries = ("sqlite/queries_any_param.sql", "sqlite/queries_slice.sql", "sqlite/queries_named_slice.sql", "sqlite/queries_backslash.sql", "sqlite/queries_triple_quote.sql") if is_sqlite3 else ("sqlite/turso/queries_slice.sql", "sqlite/queries_named_slice.sql")
    base_overrides = (_USER_STRING_OVERRIDE, _PRICE_FLOAT_OVERRIDE, _JULIANDAY_STR_OVERRIDE)
    dc_fn_overrides = (*base_overrides, _TAGTYPE_PATH_OVERRIDE) if is_sqlite3 else base_overrides

    blocks: list[CodegenSpec] = []
    for model_type, docstrings in _STANDARD_MODELS:
        for style in ("classes", "functions"):
            is_dc_fn = model_type == "dataclass" and style == "functions"
            is_attrs_cls = model_type == "attrs" and style == "classes"
            blocks.append(
                CodegenSpec(
                    variant=model_type,
                    style=style,
                    schema=schema,
                    queries=(*base_queries, *extra_dc_fn_queries) if is_dc_fn else base_queries,
                    model_type=model_type,
                    docstrings=docstrings,
                    omit_unused_models=not is_attrs_cls,
                    speedups=is_attrs_cls,
                    overrides=dc_fn_overrides if is_dc_fn else base_overrides,
                ),
            )
    return DriverSpec(driver=driver, engine="sqlite", blocks=tuple(blocks))


def _sqlite_async_driver(driver: str, *, slice_query: str) -> DriverSpec:
    schema = "sqlite/async/schema.sql"
    base_queries = ("sqlite/async/queries.sql",)
    base_overrides = (_USER_STRING_OVERRIDE,)

    blocks: list[CodegenSpec] = []
    for model_type, docstrings in _STANDARD_MODELS:
        for style in ("classes", "functions"):
            is_dc_fn = model_type == "dataclass" and style == "functions"
            is_attrs_cls = model_type == "attrs" and style == "classes"
            blocks.append(
                CodegenSpec(
                    variant=model_type,
                    style=style,
                    schema=schema,
                    queries=(*base_queries, slice_query) if is_dc_fn else base_queries,
                    model_type=model_type,
                    docstrings=docstrings,
                    speedups=is_attrs_cls,
                    omit_kwargs_limit=1 if is_attrs_cls else None,
                    overrides=base_overrides,
                ),
            )
    return DriverSpec(driver=driver, engine="sqlite", blocks=tuple(blocks))


def _mysql_driver(driver: str, *, full: bool) -> DriverSpec:
    schema = "mysql/schema.sql"
    base_queries = (
        (
            "mysql/queries.sql",
            "mysql/queries_case.sql",
            "mysql/queries_enum_override.sql",
            "mysql/queries_field_namings.sql",
            "mysql/queries_invalid_identifiers.sql",
        )
        if full
        else ("mysql/queries.sql",)
    )
    dc_fn_queries = (*base_queries, "mysql/queries_converters.sql", "mysql/queries_slice.sql", "mysql/queries_backslash.sql") if full else (*base_queries, "mysql/queries_slice.sql")
    base_overrides = (_USER_STRING_OVERRIDE, _ENUM_STR_OVERRIDE)
    dc_fn_overrides = (
        (
            *base_overrides,
            {"column": "test_converters.prefs", "converter": "prefs"},
            {"column": "test_converters.maybe_prefs", "converter": "prefs"},
            {"column": "test_converters.tags", "converter": "tags"},
        )
        if full
        else base_overrides
    )
    dc_fn_converters = (_CONVERTER_PREFS, _CONVERTER_TAGS) if full else ()

    blocks: list[CodegenSpec] = []
    for model_type, docstrings in _STANDARD_MODELS:
        for style in ("classes", "functions"):
            is_dc_fn = model_type == "dataclass" and style == "functions"
            is_attrs_cls = model_type == "attrs" and style == "classes"
            blocks.append(
                CodegenSpec(
                    variant=model_type,
                    style=style,
                    schema=schema,
                    queries=dc_fn_queries if is_dc_fn else base_queries,
                    model_type=model_type,
                    docstrings=docstrings,
                    omit_unused_models=not is_attrs_cls,
                    overrides=dc_fn_overrides if is_dc_fn else base_overrides,
                    converters=dc_fn_converters if is_dc_fn else (),
                ),
            )

    if full:
        blocks.append(
            CodegenSpec(
                variant="dbtype",
                style="functions",
                schema=schema,
                queries=("mysql/queries_dbtype_override.sql",),
                model_type="dataclass",
                docstrings="google",
                overrides=({"db_type": "DATETIME", "converter": "stamp"},),
                converters=(_CONVERTER_STAMP,),
            ),
        )
        blocks.extend(
            CodegenSpec(
                variant="omit_tc",
                style=style,
                schema=schema,
                queries=("mysql/queries_enum_override.sql",),
                model_type="dataclass",
                docstrings="google",
                omit_typechecking_block=True,
                overrides=(_ENUM_STR_OVERRIDE,),
            )
            for style in ("classes", "functions")
        )
    return DriverSpec(driver=driver, engine="mysql", blocks=tuple(blocks))


DRIVER_SPECS: typing.Final[dict[str, DriverSpec]] = {
    "asyncpg": _postgres_driver("asyncpg"),
    "psycopg_async": _postgres_driver("psycopg_async"),
    "psycopg_sync": _postgres_driver("psycopg_sync", include_backslash=True),
    "sqlite3": _sqlite_sync_driver("sqlite3", is_sqlite3=True),
    "aiosqlite": _sqlite_async_driver("aiosqlite", slice_query="sqlite/queries_slice.sql"),
    "turso_sync": _sqlite_sync_driver("turso_sync", is_sqlite3=False),
    "turso_async": _sqlite_async_driver("turso_async", slice_query="sqlite/turso/queries_slice.sql"),
    "pymysql": _mysql_driver("pymysql", full=True),
    "asyncmy": _mysql_driver("asyncmy", full=False),
}


def _posix_relpath(target: pathlib.Path, start: pathlib.Path) -> str:
    return pathlib.PurePath(os.path.relpath(target, start)).as_posix()


def _build_sqlc_config(spec: DriverSpec, driver_dir: pathlib.Path, wasm_path: pathlib.Path, sha256_hex: str) -> dict[str, JsonValue]:
    wasm_rel = _posix_relpath(wasm_path, driver_dir)
    sql_entries: list[JsonValue] = []
    for block in spec.blocks:
        options: dict[str, JsonValue] = {
            "package": f"{PACKAGE_ROOT}.driver_{spec.driver}.{block.variant}.{block.style}",
            "sql_driver": spec.driver,
            "model_type": block.model_type,
            "emit_classes": block.style == "classes",
            "omit_unused_models": block.omit_unused_models,
            "emit_init_file": True,
            "docstrings": block.docstrings,
        }
        if block.speedups:
            options["speedups"] = True
        if block.omit_kwargs_limit is not None:
            options["omit_kwargs_limit"] = block.omit_kwargs_limit
        if block.omit_typechecking_block:
            options["omit_typechecking_block"] = True
        if block.overrides:
            options["overrides"] = list(block.overrides)
        if block.converters:
            options["converters"] = list(block.converters)

        schema_rel = _posix_relpath(SQL_ROOT / block.schema, driver_dir)
        queries_rel: list[JsonValue] = [_posix_relpath(SQL_ROOT / q, driver_dir) for q in block.queries]

        sql_entries.append(
            {
                "schema": schema_rel,
                "queries": queries_rel,
                "engine": spec.engine,
                "codegen": [
                    {
                        "out": f"{block.variant}/{block.style}",
                        "plugin": "python",
                        "options": options,
                    },
                ],
            },
        )

    return {
        "version": "2",
        "plugins": [
            {
                "name": "python",
                "wasm": {
                    "url": f"file://{wasm_rel}",
                    "sha256": sha256_hex,
                },
            },
        ],
        "sql": sql_entries,
    }


def _require_executable(name: str) -> str:
    path = shutil.which(name)
    if path is None:
        msg = f"Required executable not found on PATH: {name}"
        raise RuntimeError(msg)
    return path


def build_wasm(output_path: pathlib.Path) -> pathlib.Path:
    """Compile the Go WASM plugin to `output_path`.

    Returns
    -------
    pathlib.Path
        The resolved path to the built WASM binary.
    """
    go_bin = _require_executable("go")
    env = os.environ.copy()
    env["GOOS"] = "wasip1"
    env["GOARCH"] = "wasm"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Building WASM plugin -> {output_path}")
    subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        [go_bin, "build", "-o", str(output_path), "plugin/main.go"],
        cwd=REPO_ROOT,
        env=env,
        check=True,
    )
    return output_path.resolve()


@dataclasses.dataclass(frozen=True)
class GenerateContext:
    """Shared generation settings across all drivers."""

    out_root: pathlib.Path
    wasm_path: pathlib.Path
    sha256_hex: str
    sqlc_bin: str
    verify_determinism: bool


def generate_driver(spec: DriverSpec, ctx: GenerateContext) -> None:
    """Generate all fixture variants for a single driver."""
    driver_dir = ctx.out_root / f"driver_{spec.driver}"
    if driver_dir.exists():
        shutil.rmtree(driver_dir)
    driver_dir.mkdir(parents=True, exist_ok=True)
    (driver_dir / "__init__.py").write_text(_INIT_TEMPLATE, encoding="utf-8")

    variants = sorted({block.variant for block in spec.blocks})
    for variant in variants:
        variant_dir = driver_dir / variant
        variant_dir.mkdir(parents=True, exist_ok=True)
        (variant_dir / "__init__.py").write_text(_INIT_TEMPLATE, encoding="utf-8")
        (variant_dir / "ruff.toml").write_text(_VARIANT_RUFF_CONFIGS[variant], encoding="utf-8")

    # YAML 1.2 is a strict superset of JSON; sqlc parses it natively without
    # adding a third-party YAML dependency to the generator script.
    config = _build_sqlc_config(spec, driver_dir, ctx.wasm_path, ctx.sha256_hex)
    config_path = driver_dir / "sqlc.yaml"
    config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")

    print(f"Generating fixtures for {spec.driver}...")
    subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        [ctx.sqlc_bin, "generate", "-f", str(config_path)],
        cwd=driver_dir,
        check=True,
    )
    if ctx.verify_determinism:
        subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
            [ctx.sqlc_bin, "diff", "-f", str(config_path)],
            cwd=driver_dir,
            check=True,
        )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments.

    Returns
    -------
    argparse.Namespace
        Parsed command-line options.
    """
    parser = argparse.ArgumentParser(description="Build WASM plugin and generate Python test fixtures.")
    parser.add_argument(
        "--wasm",
        type=pathlib.Path,
        default=None,
        help="Path to a prebuilt sqlc-gen-better-python.wasm binary. Builds from source when omitted.",
    )
    parser.add_argument(
        "--out",
        type=pathlib.Path,
        default=DEFAULT_OUT_DIR,
        help="Output directory for generated fixtures (default: test/_generated).",
    )
    parser.add_argument(
        "--drivers",
        nargs="+",
        choices=ALL_DRIVERS,
        default=list(ALL_DRIVERS),
        help="Subset of drivers to generate (default: all drivers).",
    )
    parser.add_argument(
        "--verify-determinism",
        action="store_true",
        help="Run 'sqlc diff' after 'sqlc generate' for each driver to verify deterministic output.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Run fixture generation.

    Raises
    ------
    FileNotFoundError
        If the configured WASM binary path does not exist.
    """
    args = parse_args(argv)
    wasm_path = args.wasm.resolve() if args.wasm is not None else build_wasm(DEFAULT_WASM_PATH)
    if not wasm_path.is_file():
        msg = f"WASM binary not found: {wasm_path}"
        raise FileNotFoundError(msg)

    sha256_hex = hashlib.sha256(wasm_path.read_bytes()).hexdigest()
    sqlc_bin = _require_executable("sqlc")

    out_root: pathlib.Path = args.out.resolve()
    out_root.mkdir(parents=True, exist_ok=True)
    (out_root / "__init__.py").write_text(_INIT_TEMPLATE, encoding="utf-8")

    ctx = GenerateContext(
        out_root=out_root,
        wasm_path=wasm_path,
        sha256_hex=sha256_hex,
        sqlc_bin=sqlc_bin,
        verify_determinism=args.verify_determinism,
    )
    for driver in args.drivers:
        generate_driver(DRIVER_SPECS[driver], ctx)

    print(f"Generated fixtures for {len(args.drivers)} driver(s) in {out_root}")


if __name__ == "__main__":
    main()
