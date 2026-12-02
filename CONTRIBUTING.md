# sqlc-gen-better-python contribution guidelines

Thank you for investing your time trying to improve this plugin. We have some contribution guidelines
that you should follow to ensure that your contribution is at its best.

## Prerequisites

- **Go** - the version from [`go.mod`](go.mod). Any recent Go installation works, the toolchain
  is downloaded automatically if yours is older.
- **Python >= 3.12** and [**uv**](https://docs.astral.sh/uv/) - all Python tooling runs through uv.
- [**sqlc**](https://docs.sqlc.dev/en/latest/overview/install.html) on your PATH, in the
  version CI pins (`sqlc-version` in `.github/workflows/ci.yml`). The sqlc version is
  stamped into every generated file header, so a different version diffs all fixtures.
  The easiest way to get exactly that version without a Go toolchain is
  [sqlc-bin](https://pypi.org/project/sqlc-bin/), whose package version tracks the
  sqlc version: `uv tool install "sqlc-bin==1.31.1"`.
- **Docker** (or a local PostgreSQL plus a local MySQL) - only needed for the runtime tests.

One-time setup for the Python tooling:

```bash
uv sync --group dev
```

## How the repo fits together

The plugin itself is Go code under `internal/`, compiled to a WASM binary that `sqlc generate`
executes. The test suite has three layers:

- **Go unit and golden snapshot tests** (`internal/*_test.go`, `internal/testdata/golden/`):
  fast sub-second tests that pin representative generated output across all drivers, model types,
  docstring styles, converters, overrides, and options.
- **On-the-fly generated fixtures** (`test/sql/` -> gitignored `test/_generated/`):
  `scripts/generate_fixtures.py` builds the WASM binary and runs `sqlc generate` across all 9
  drivers and 4 model types into `test/_generated/`, plus `sqlc diff` in CI to verify deterministic
  output. Every generated file is checked by `ruff` (formatting, linting, and per-variant docstring
  conventions) and `pyright` (strict mode).
- **Parameterized E2E suites and static typing contracts** (`test/e2e/`):
  runtime pytest suites against real PostgreSQL, SQLite, Turso, and MySQL instances plus
  `typing.assert_type` contracts checked by pyright strict.

## Building the WASM plugin and generating fixtures

After any Go change, rebuild the WASM binary and regenerate `test/_generated/` with one command:

```bash
uv run nox -s generate
```

Extra arguments pass through after `--`, for example:

```bash
uv run nox -s generate -- --drivers sqlite3 aiosqlite
uv run nox -s generate -- --verify-determinism
```

To rebuild the root `sqlc-gen-better-python.wasm` and update the scratch root `sqlc.yaml` only:

```bash
./scripts/build/build.sh      # Linux/macOS
.\scripts\build\build.bat     # Windows
```

## Go checks

```bash
make tests      # go test -shuffle=on ./...
make fmt        # golangci-lint fmt
make lint       # golangci-lint run
make pipelines  # lint-fix + fmt + lint (default goal)
```

When a Go change intentionally alters generated output, refresh the curated Go golden snapshots:

```bash
go test ./internal -run TestGolden -update
```

`make lint` passes with zero issues on a clean checkout; please keep it that way. CI runs
the golangci-lint version pinned in `.github/workflows/ci.yml`; use the same one locally
so `make lint` matches the CI result.

## Python pipelines

The pipelines are built with `nox`. `uv run nox` runs the default sessions (`generate`,
`ruff_format`, `pyright`, `ruff`, and `pytest`), single sessions run with `uv run nox -s name1 name2`:

| Session       | What it does                                                                  |
|---------------|-------------------------------------------------------------------------------|
| `generate`    | Build the WASM plugin and generate all driver fixtures into `test/_generated` |
| `pyright`     | Type-check the repository and `test/_generated` in strict mode                |
| `ruff_check`  | Non-mutating format + lint check on tracked files and `test/_generated`       |
| `ruff`        | Format tracked files and lint both tracked files and `test/_generated`        |
| `ruff_format` | Format tracked Python files                                                   |
| `pytest`      | Runtime E2E tests against real databases                                      |

SQLite and Turso suites run locally without Docker (using in-memory databases by default).
The PostgreSQL and MySQL suites read `POSTGRES_URI` (default
`postgresql://root:187187@localhost:5432/root`) and `MYSQL_URI` (default
`mysql://root:187187@localhost:3306/root`). To start matching instances with docker, run

```bash
docker run --rm --name sqlc-gen-better-python-postgres \
  -e POSTGRES_USER=root \
  -e POSTGRES_PASSWORD=187187 \
  -e POSTGRES_DB=root \
  -p 5432:5432 \
  -d postgres
```

```bash
docker run --rm --name sqlc-gen-better-python-mysql \
  -e MYSQL_ROOT_PASSWORD=187187 \
  -e MYSQL_DATABASE=root \
  -p 3306:3306 \
  -d mysql:26
```

Stop the containers (after running the tests) with the commands below; `--rm` removes a
container on stop, so the `docker run` commands above can be reused as is next time.

```bash
docker stop sqlc-gen-better-python-postgres
docker stop sqlc-gen-better-python-mysql
```

Extra pytest arguments pass through after `--`, e.g.
`uv run nox -s pytest -- test/e2e/test_sqlite_sync.py -k test_name`.

## The full loop for generator changes

1. Change the Go code and run `make tests` / `make lint`.
2. If generated output changed intentionally, update snapshots with
   `go test ./internal -run TestGolden -update` and review the diff under `internal/testdata/golden/`.
3. Run `uv run nox` (or `uv run nox -s generate pyright ruff_check pytest`) to build the WASM
   plugin, regenerate `test/_generated/`, and verify formatting, linting, strict typing, and
   runtime behavior.
4. If your change adds a new feature or edge case, add coverage: a golden snapshot case if needed,
   SQL queries under `test/sql/`, and runtime assertions in `test/e2e/`. CI gates pull requests
   on patch coverage, so aim for covering every branch of code your PR adds.

Two gotchas worth knowing: generated output must be byte-identical across runs AND a no-op under
`ruff format`, and `.sql` files must stay ASCII-only - multi-byte characters in comments corrupt
sqlc's byte-offset parameter rewriting and can silently drop `?` placeholders.

## Changelog fragments

We use [changie](https://changie.dev/) to manage changelog creation, and every PR needs a
changelog fragment. changie is set up as a Go tool, so no separate installation is needed:

```bash
make changelog    # or: go tool changie new
```

Changie will ask you for the following fields:

- Kind: The kind of changes, should be self-explanatory
- Body: A short description of the changes.
- PR: The number of the pull request associated to the changes.
- Github Name: The **username** of the github account that made the changes. This is used for
  giving credits to contributors in the changelog. When a fix was diagnosed by someone else
  (e.g. an issue reporter), feel free to credit them here instead.
