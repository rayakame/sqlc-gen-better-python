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
from __future__ import annotations

import os
import pathlib
import sys
import typing

import nox
from nox import options

if typing.TYPE_CHECKING:
    import collections.abc

PATH_TO_PROJECT = pathlib.Path(__file__).resolve().parent
GENERATED_DIR = PATH_TO_PROJECT / "test" / "_generated"
SCRIPT_PATHS = ["noxfile.py", PATH_TO_PROJECT / "scripts", PATH_TO_PROJECT / "test"]

options.default_venv_backend = "uv"
options.sessions = ["generate", "ruff_format", "pyright", "ruff", "pytest"]

DEFAULT_POSTGRES_URI = os.getenv("POSTGRES_URI", "postgresql://root:187187@localhost:5432/root")
DEFAULT_MYSQL_URI = os.getenv("MYSQL_URI", "mysql://root:187187@localhost:3306/root")


# uv_sync taken from: https://github.com/hikari-py/hikari/blob/master/pipelines/nox.py#L48
#
# Copyright (c) 2020 Nekokatt
# Copyright (c) 2021-present davfsa
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
def uv_sync(
    session: nox.Session,
    /,
    *,
    include_self: bool = False,
    extras: collections.abc.Sequence[str] = (),
    groups: collections.abc.Sequence[str] = (),
) -> None:
    if extras and not include_self:
        msg = "When specifying extras, set `include_self=True`."
        raise RuntimeError(msg)

    args: list[str] = []
    for extra in extras:
        args.extend(("--extra", extra))

    group_flag = "--group" if include_self else "--only-group"
    for group in groups:
        args.extend((group_flag, group))

    session.run_install(
        "uv",
        "sync",
        "--frozen",
        *args,
        silent=True,
        env={"UV_PROJECT_ENVIRONMENT": session.virtualenv.location},
    )


def _require_generated_fixtures() -> None:
    if not (GENERATED_DIR / "__init__.py").is_file():
        msg = "Generated fixtures missing at test/_generated. Run 'uv run nox -s generate' first."
        raise RuntimeError(msg)


@nox.session(python=False)
def generate(session: nox.Session) -> None:
    session.run(
        sys.executable,
        str(PATH_TO_PROJECT / "scripts" / "generate_fixtures.py"),
        *session.posargs,
        external=True,
    )


@nox.session(reuse_venv=True)
def pyright(session: nox.Session) -> None:
    _require_generated_fixtures()
    uv_sync(session, include_self=True, groups=["pyright"])

    session.run("pyright", *SCRIPT_PATHS, GENERATED_DIR)


@nox.session(reuse_venv=True)
def ruff_format(session: nox.Session) -> None:
    uv_sync(session, include_self=True, groups=["ruff"])

    session.run("ruff", "format")
    session.run("ruff", "check", "--select", "I", "--fix")


@nox.session(reuse_venv=True)
def ruff(session: nox.Session) -> None:
    uv_sync(session, include_self=True, groups=["ruff"])

    session.run("ruff", "format")
    session.run("ruff", "check", "--no-cache", *session.posargs)
    if (GENERATED_DIR / "__init__.py").is_file():
        session.run("ruff", "format", "--check", "--no-respect-gitignore", GENERATED_DIR)
        session.run("ruff", "check", "--no-cache", "--no-respect-gitignore", *session.posargs, GENERATED_DIR)


@nox.session(reuse_venv=True)
def ruff_check(session: nox.Session) -> None:
    _require_generated_fixtures()
    uv_sync(session, include_self=True, groups=["ruff"])

    session.run("ruff", "format", "--check")
    session.run("ruff", "format", "--check", "--no-respect-gitignore", GENERATED_DIR)
    session.run("ruff", "check", "--no-cache", *session.posargs)
    session.run("ruff", "check", "--no-cache", "--no-respect-gitignore", *session.posargs, GENERATED_DIR)


PYTEST_RUN_FLAGS = [
    "--showlocals",
    "--show-capture",
    "all",
    f"--db={DEFAULT_POSTGRES_URI}",
    f"--mysql-db={DEFAULT_MYSQL_URI}",
]
PYTESTCOVERAGE_FLAGS = [
    "--cov",
    "--cov-config",
    "pyproject.toml",
    "--cov-report",
    "term",
    "--cov-report",
    "html:public",
    "--cov-report",
    "xml",
]


@nox.session(reuse_venv=True)
def pytest(session: nox.Session) -> None:
    _require_generated_fixtures()
    uv_sync(session, include_self=True, groups=["pytest"])

    flags = list(PYTEST_RUN_FLAGS)
    posargs = list(session.posargs)

    if "--coverage" in posargs:
        posargs.remove("--coverage")
        flags.extend(PYTESTCOVERAGE_FLAGS)

    session.run("pytest", *flags, *posargs)
