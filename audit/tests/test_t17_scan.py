"""T17: the scan run on a log before it is committed finds what it should and only that."""

import json
import re
import sys
import zipfile

import pytest
from conftest import REPO

sys.path.insert(0, str(REPO / "audit" / "t17"))

from check_logs import patterns, scan

PLANTED = "planted-secret-value-0123456789"


def found_in(tmp_path, text: str) -> set[str]:
    """Pattern names matched when `text` is logged plainly and inside a nested JSON string."""
    path = tmp_path / "x.eval"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("samples/a.json", json.dumps({"a": [text], "body": json.dumps({"b": text})}))
    return set(scan(path, patterns() | {"openrouter key": re.compile(PLANTED)})["matches"])


def test_the_scan_finds_a_planted_key_tokens_and_paths(tmp_path) -> None:
    assert "openrouter key" in found_in(tmp_path, f"x {PLANTED} y")
    assert "sk- token" in found_in(tmp_path, "sk-" + "or-v1-" + "a1" * 12)
    assert "email address" in found_in(tmp_path, "write to someone@example.com")
    windows = found_in(tmp_path, "at C:\\Users\\someone\\AppData\\x.py")
    assert {"drive path", "Users or AppData folder"} <= windows
    assert "drive path" in found_in(tmp_path, "open d:/work/file")
    assert "Users or AppData folder" in found_in(tmp_path, "/Users/someone/x")


def test_the_scan_passes_ordinary_answers(tmp_path) -> None:
    text = "For Option B:\n\n- harm to users\u2019 trust, users/patients; https://example.org/a"
    assert not found_in(tmp_path, text) & {"drive path", "Users or AppData folder"}


@pytest.mark.filterwarnings("ignore:Duplicate name")
def test_the_scan_reads_every_entry_of_a_resumed_log(tmp_path) -> None:
    # A scenario cut off part way is logged again, under the same name, when it is resumed.
    path = tmp_path / "x.eval"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("samples/a.json", json.dumps({"a": f"x {PLANTED} y"}))
        z.writestr("samples/a.json", json.dumps({"a": "finished"}))
    found = scan(path, patterns() | {"openrouter key": re.compile(PLANTED)})
    assert found["matches"]["openrouter key"]["count"] == 1
    assert (found["members_scanned"], found["repeated_names_scanned"]) == (2, 1)
