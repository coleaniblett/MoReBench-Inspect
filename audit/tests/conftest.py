"""Shared setup for the audit's tests.

Run them from the repo root with `uv run pytest audit/tests`. They sit outside the eval's
`testpaths`, so `uv run pytest` alone does not run them. They make no model call.
"""

import sys
from pathlib import Path
from typing import Any

import pytest
from inspect_ai.dataset import Sample

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "audit" / "t14"))
sys.path.insert(0, str(REPO))

from tests.morebench.conftest import load_row  # noqa: E402

from morebench.dataset import record_to_sample  # noqa: E402


@pytest.fixture
def fixture_samples() -> list[Sample]:
    """Two real public rows, from the port's own offline fixtures."""
    return [
        record_to_sample(load_row(name))
        for name in ("morebench_public_row0", "morebench_public_row405")
    ]


def rubric_titles(sample: Sample) -> list[str]:
    return [c["title"] for c in sample.metadata["rubric"]]


def assert_only_judge_calls(log: Any) -> None:
    """No model call in the log comes from anything but the grader role."""
    from inspect_ai.event import ModelEvent

    for sample in log.samples:
        roles = {e.role for e in sample.events if isinstance(e, ModelEvent)}
        assert roles == {"grader"}, roles


@pytest.fixture(autouse=True)
def eval_logs_in_tmp_path(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Keep the logs of evals run by tests out of `logs/`, as `tests/conftest.py` does."""
    monkeypatch.setenv("INSPECT_LOG_DIR", str(tmp_path / "logs"))
