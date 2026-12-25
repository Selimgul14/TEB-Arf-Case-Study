"""Fixtures and helpers shared by every test.

Import helpers as `from tests.conftest import skip_if_stub, sha256_of`; pytest passes the
fixtures in by name.
"""

from __future__ import annotations

import hashlib
import os
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--live", action="store_true", help="run tests that call the real Gemini API"
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Skip `live` tests unless they were asked for, so a plain run never spends quota."""
    if not config.getoption("--live"):
        reason = "spends quota; run with --live"
    elif not os.environ.get("GEMINI_API_KEY"):
        # .env is not loaded here, so a unit test can never pick up the real key by accident.
        reason = "GEMINI_API_KEY is not set in the environment (tests do not read .env)"
    else:
        return
    for item in items:
        if item.get_closest_marker("live"):
            item.add_marker(pytest.mark.skip(reason=reason))


def skip_if_stub(function: Callable[..., Any], *args: Any) -> Any:
    """Call the function and return its result, or skip the test while it is still a stub.

    Wave 2 is built in parallel. A test that leans on another package's module skips with
    a reason until that module is merged, and then runs for real without being edited.
    """
    try:
        return function(*args)
    except NotImplementedError as stub:
        pytest.skip(f"waiting for {stub}")


def sha256_of(path: str | Path) -> str:
    """Hash a file, so a test can prove that it did not change."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@pytest.fixture
def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


@pytest.fixture
def dev_db_path(repo_root: Path) -> str:
    """The tracked dev database. Open it read-only; use db_copy to attempt a write."""
    path = repo_root / "ecommerce_dev.db"
    if not path.is_file():
        pytest.fail(f"the dev database is missing: {path}")
    return str(path)


@pytest.fixture
def db_copy(tmp_path: Path, dev_db_path: str) -> str:
    """A throwaway copy of the dev database, for tests that attempt a write."""
    return str(shutil.copyfile(dev_db_path, tmp_path / "copy.db"))
