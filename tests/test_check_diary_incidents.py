"""Exercise the diary check with the exact changed files a PR would supply."""

import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("include_report", [False, True])
def test_diary_entry_requires_its_own_incident_report(include_report):
    script = (
        Path(__file__).resolve().parents[1] / "scripts" / "check_diary_incidents.py"
    )
    entry = "agent0_diary/2026-12-02-2.md"
    report = "agent0_diary/2026-12-02-2.incidents.md"
    files = [entry, report] if include_report else [entry]
    result = subprocess.run(
        [sys.executable, str(script), "--files", *files], capture_output=True, text=True
    )
    assert result.returncode == (0 if include_report else 1)
    if not include_report:
        assert report in result.stdout
