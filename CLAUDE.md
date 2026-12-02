# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Ground rules

- NEVER add Claude as an author, co-author, or contributor to commits. No
  `Co-Authored-By` trailers, no "Generated with" lines. Commits are authored
  solely by the repository owner.
- NEVER commit (or push) unless explicitly told to. Finish the work, validate
  it, and report; the user decides when to commit.
- Use only plain ASCII characters in everything you write (code, comments,
  docs, SQL, commit messages). No em-dashes, curly quotes, arrows, or box
  drawing. Non-ASCII in .sql files has corrupted sqlc's byte-offset parameter
  rewriting before.

## Writing style (docs, comments, commit messages)

- Lead with the fact. No preamble, no restating the question.
- One idea per sentence. Short sentences. Cut every word that adds nothing.
- Show an example instead of describing behavior in prose.
- Comments explain only what the code cannot: constraints, whys, gotchas.
  Never narrate what the next line does.
- No marketing tone ("powerful", "simply", "clean"). No hedging
  ("should", "generally") unless the uncertainty is real.
- When in doubt, write half as much.

## What this is

A sqlc WASM plugin written in Go that generates Python database code (models +
query functions + enums) from SQL. The plugin is compiled to `wasip1/wasm` and
executed by `sqlc generate`. Supported Python drivers: `asyncpg`,
`psycopg_async`, `psycopg_sync` (PostgreSQL engine); `aiosqlite`, `sqlite3`,
`turso_async`, `turso_sync` (SQLite engine; turso is pyturso, experimental);
`pymysql`, `asyncmy` (MySQL engine).
Model types: `dataclass`, `attrs`, `msgspec`, `pydantic`. Command support
differs by family: `:copyfrom` is postgres-only, `:execlastid` is
sqlite/turso/mysql-only, `:batch*` is unsupported everywhere.

Generated code targets Python 3.12+ (PEP 695 type aliases and generics,
`enum.StrEnum`). Generated output must be deterministic and byte-identical
across runs: Go golden tests pin representative outputs under
`internal/testdata/golden/`, and CI builds the WASM plugin, generates all
driver fixtures on the fly into `test/_generated/`, verifies determinism with
`sqlc diff`, checks them with `ruff format --check`, `ruff check`, and pyright
strict, and runs runtime pytest suites against real databases.

## Commands

### Go (plugin source)

```text
make tests      # go test -shuffle=on ./...
make fmt        # golangci-lint fmt
make lint       # golangci-lint run
make lint-fix   # auto-fix a subset of linters
make pipelines  # lint-fix + fmt + lint (default goal)
```

Update curated golden snapshots after intentional generator output changes:

```text
go test ./internal -run TestGolden -update
```

### Building the WASM plugin and generating fixtures

After any Go change, rebuild the WASM plugin and regenerate `test/_generated/`:

```text
uv run nox -s generate
```

`scripts/generate_fixtures.py` builds `sqlc-gen-better-python.wasm` with
`GOOS=wasip1 GOARCH=wasm`, computes its SHA-256, and generates all 9 drivers
from `test/sql/` into gitignored `test/_generated/`. Pass `-- --drivers <name>`
for a subset or `-- --verify-determinism` to run `sqlc diff` immediately after
generation.

`scripts/build/build.sh` (and `scripts/build/build.bat` on Windows) builds the
root `sqlc-gen-better-python.wasm` and patches the scratch root `sqlc.yaml`.

### Python (verification of generated code)

Python tooling is uv + nox. One-time setup: `uv sync --group dev`. Requires
`sqlc` on PATH and Python >= 3.12.

```text
uv run nox                    # generate + ruff_format + pyright + ruff + pytest
uv run nox -s generate        # build wasm + generate test/_generated/ for all 9 drivers
uv run nox -s pyright         # strict type-check on tracked files and test/_generated/
uv run nox -s ruff_check      # non-mutating format + lint check on tracked files and test/_generated/
uv run nox -s ruff            # format tracked files + check tracked files and test/_generated/
uv run nox -s pytest          # runtime E2E tests under test/e2e/
```

Extra pytest args pass through after `--`, e.g.
`uv run nox -s pytest -- test/e2e/test_sqlite_sync.py -k test_name`.

SQLite and Turso suites run locally without Docker (in-memory by default);
session-end cleanup only touches engines whose fixtures actually ran.
PostgreSQL (`POSTGRES_URI`, default `postgresql://root:187187@localhost:5432/root`)
and MySQL (`MYSQL_URI`, default `mysql://root:187187@localhost:3306/root`)
suites need matching database servers. CONTRIBUTING.md has `docker run`
one-liners for both.

The full verification loop after a generator change: `make tests` ->
`make lint` -> `uv run nox -s generate pyright ruff_check pytest`.

### Changelog

Every PR needs a changie fragment: `make changelog` (or `changie new`).
Fragments live in `.changes/unreleased/`.

## Architecture

Entry point: `plugin/main.go` -> `codegen.Run(internal.Handler)`. The whole
generation pipeline lives in `internal/handler.go`:

1. **`internal/config`** - parses and validates plugin options from the
   `GenerateRequest` (driver, model type, docstrings, overrides, converters,
   speedups, ...). Enum-like constants in `constants.go`, override matching in
   `overrides.go`. Converters are named `to_db`/`from_db` function pairs
   referenced by overrides; they resolve before override parsing (the override
   inherits the converter's py_type).
2. **`internal/types`** - engine-specific SQL-type -> Python-type mapping
   (`postgresql.go`, `sqlite.go`, `mysql.go`), selected by
   `GetTypeConversionFunc(engine)`.
3. **`internal/transform`** - turns the sqlc catalog/queries into the IR:
   `BuildEnums()`, `BuildTables()`, `BuildQueries(tables)`,
   `FilterUnusedModels()`. `type.go` builds `PyType` and normalizes
   `SQLType` (lowercased once here; every downstream consumer relies on it).
   `psycopg_sql.go` and `mysql_sql.go` rewrite placeholders at IR build time
   (psycopg: `$N` -> `%(pN)s`; MySQL: `?` -> `%s` with `%` doubled). MySQL
   lexes through `internal/sqllex`; psycopg keeps its own lexer, since
   PostgreSQL has no `sqlc.slice` and therefore no second consumer to stay
   in step with. `plainParams` pre-reserves
   every local the driver bodies emit (`conn`/`self`, `sql` for slice
   queries, psycopg's and MySQL's `sql_params`/`cur`/`row`/`_decode_hook`);
   a new local in a driver body needs a matching seed or a param can shadow
   it. It also merges MySQL's per-occurrence duplicates of reused NAMED
   parameters (`IsNamedParam`; the `Repeated` flag keeps their binding
   slots) - bare `?` params that share a column name stay distinct.
4. **`internal/model`** - the IR structs (`Enum`, `Table`, `Query`, `PyType`,
   ...) plus naming logic: initialisms, table-name singularization
   (jinzhu/inflection; exclusions match bare AND schema-qualified names),
   Python reserved-word escaping (`reserved.go`), and `DedupName`.
5. **`internal/driver`** - the `Driver` interface (`driver.go`) with five
   implementations: `asyncpg.go`; `psycopg.go` for BOTH psycopg flavors
   (parameterized by an async flag); `sqlite_base.go` for BOTH sqlite drivers
   (module name + async flag); `turso.go` for BOTH turso flavors;
   `mysql_base.go` for BOTH MySQL drivers (module name + async flag). A driver
   knows which query commands it supports and emits query function bodies and
   the `QueryResults` class. `conversion.go` holds the asyncpg conversion set
   and the ordered sqlite adapter/converter spec table; adapters are
   registered for parameter types, converters for non-overridden return
   types, and the import resolver mirrors exactly what `WriteConversionSetup`
   emits. psycopg registers a raw-text loader instead so returned json/jsonb
   stay `str`, and binds params as a dict keyed `pN`; turso converts inline
   in BOTH directions (pyturso has no adapter/converter registry and binds
   only None/numbers/str/bytes). `rowbuilder.go` builds row-decoding
   expressions (overrides/enums convert inline; lists convert element-wise).
   `common.go` has the shared signature/param expansion; `convertParamExpr`
   converts overridden params back to their DefaultType (element-wise for
   lists) and is also used by the copyfrom emitters.
6. **`internal/render`** - file-level orchestration: produces `models.py`
   (always, even when empty), `enums.py` (when enums exist), and one queries
   module per query file; resolves imports (`imports.go`, including the
   `typing.TYPE_CHECKING` block and the omit_typechecking_block layout),
   returns `[]*plugin.File`.
7. **`internal/writer`** - `CodeWriter`, the low-level indented-Python emitter
   (lines, headers, docstrings in google/numpy/pep257 conventions,
   `QueryResults` class skeleton, line-length-aware call wrapping).

`internal/log` is a debug logger; with the `debug: true` plugin option its
buffer is emitted as an extra output file.

### Invariants that bite

- Generated output must be byte-identical to the committed fixtures AND a
  no-op under `ruff format` (line-length 320; anything longer is emitted
  pre-exploded with magic trailing commas via `writer.MaxLineLength`,
  `FitsLine`, `WriteWrappedCall`).
- Import resolution must match emission exactly: a name referenced at runtime
  by emitted code needs a runtime import; an annotation-only name belongs in
  the TYPE_CHECKING block (annotations are lazy via
  `from __future__ import annotations`). pyright strict + ruff (select ALL)
  on the fixtures are the enforcement.
- Type aliases in generated code must be lazy (PEP 695 `type` statements):
  with `omit_typechecking_block: true` they execute at module level, and
  `asyncpg.Connection[...]` is a stub-only generic that raises TypeError if
  evaluated eagerly.
- sqlite `register_converter` is process-global; per-module registration
  emits only what that module needs (params -> adapters, non-overridden
  returns -> converters). psycopg's loader registration follows the same
  policy (returned json/jsonb types only).
- The MySQL drivers interpolate pyformat placeholders client-side: rewritten
  SQL constants carry `%s`/`%%`. `internal/sqllex` owns every rule for
  telling a bindable placeholder from one inside a string, identifier or
  comment; the MySQL rewriter and the drivers' slice ordering both scan
  through it, so the rules cannot drift apart. Callers pick a named dialect
  (`MySQLRaw`, `MySQLPyformat`, `SQLite`) - the fields are unexported, so no
  call site can assemble rules the producer of the text never used.
- `speedups: true` swaps date/datetime decoding to `ciso8601` (sqlite
  converter bodies, turso inline decodes); the import resolver tracks which
  variant is emitted.
- Converter functions are never called with None (nullable columns stay
  guarded) and convert list columns element-wise.
- Column overrides do not attach to `ANY($1::type[])` parameters (sqlc does
  not link them to the column); only `db_type` overrides reach those.

### Test layout

- `internal/testdata/golden/`: curated Go golden snapshots checked by
  `internal/golden_test.go` (`go test ./internal -run TestGolden -update`).
- `test/sql/{postgres,sqlite,mysql}/`: deduplicated SQL schemas and queries
  for the E2E fixture matrix. Query `.sql` files map 1:1 to generated Python
  modules, so edge cases get their own query file when they need an isolated
  module (e.g. adapter-only vs converter-only sqlite conversion setups).
- `test/_generated/`: gitignored output generated on the fly by
  `scripts/generate_fixtures.py` (4 model types x `classes`/`functions` plus
  special-purpose variants like `omit_tc/` and `dbtype/`, with per-variant
  `ruff.toml` files).
- `test/e2e/`: parameterized runtime pytest suites (`test_*_{async,sync}.py`)
  sharing `test/e2e/harness.py`, plus `test/e2e/test_typing_contracts.py`
  for static `typing.assert_type` verification under pyright strict.

Keep .sql files ASCII-only: multi-byte characters in comments corrupt sqlc's
byte-offset parameter rewriting and can silently drop `?` placeholders.

The root `sqlc.yaml` generating into `test/` directly is a scratch config for
quick manual `sqlc generate` runs during development.

### Lint config gotchas

- `ruff.toml` is the root config; `scripts/generate_fixtures.py` writes
  per-variant `ruff.toml` files under `test/_generated/driver_*/<variant>/`
  extending it to set the matching docstring convention. Never define
  `[lint.per-file-ignores]` in an extending config: it REPLACES the root's
  table for that subtree instead of merging. Add patterns to the root config
  instead.
- Because `test/_generated/` is gitignored, `ruff` skips it by default;
  `noxfile.py` passes `--no-respect-gitignore` explicitly when checking
  `test/_generated/`.
- Validate ruff changes with `--no-cache`; stale caches have masked real
  failures locally that CI then caught.
- pyright is configured in `pyproject.toml` (pythonVersion 3.12, strict). Do
  not use `executionEnvironments`; it breaks third-party import resolution.
