"""Shared test configuration and fixtures.

Test gates (--runslow, RUN_SLOW_TESTS and so on), markers and shared fixtures
come from the pytest-inspect-evals plugin, which loads automatically.
"""

import logging
from pathlib import Path

import pytest


def pytest_configure(config: pytest.Config) -> None:
    logging.basicConfig(level=logging.INFO)


@pytest.fixture(autouse=True)
def eval_logs_in_tmp_path(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Keep the logs of evals run by tests out of the repo's `logs/`, where run logs are tracked.

    Inspect reads this variable when `eval` gets no `log_dir`, and prefers it to a `.env` file's.
    """
    monkeypatch.setenv("INSPECT_LOG_DIR", str(tmp_path / "logs"))
