"""Ralph's usage-limit detector, graded under the merge gate.

`.claude/ralph/session_limit.ps1` decides whether an iteration that printed no sentinel was a
failure (a strike) or the Claude usage limit (a sleep until the reset). Before it, three
campaigns in one week (2026-10-12, -13, -16) stopped on "3 consecutive failures" that were
one limit hit three times. It is PowerShell because the loop is, and because the time-zone
arithmetic needs a zone database Python's `zoneinfo` does not have here (no `tzdata` in
`.venv`) and .NET's `TimeZoneInfo` does.

So the cases live in `.claude/ralph/test_session_limit.ps1` and this file runs it -- the same
arrangement as `test_destination_check.py`, for the same reason: loop infrastructure is
outside `check_sweep`'s population, and a grader nothing grades is how #300 happened.
"""

import pathlib
import shutil
import subprocess

import pytest

REPO = pathlib.Path(__file__).resolve().parent.parent
HARNESS = REPO / ".claude" / "ralph" / "test_session_limit.ps1"
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")


@pytest.mark.skipif(POWERSHELL is None, reason="no PowerShell on PATH; the loop cannot run here either")
def test_session_limit_harness_passes():
    done = subprocess.run(
        [POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HARNESS)],
        capture_output=True, text=True, timeout=120,
    )
    out = done.stdout + done.stderr
    assert done.returncode == 0, out
    assert " 0 failed" in out, out
