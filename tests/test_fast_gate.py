"""Tests for Tier-1 fast-gate infrastructure and live-Fiji marker gating (B12-1)."""
from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
FAST_GATE = REPO / "scripts" / "exec" / "fast-gate"
GIT_BASH = pathlib.Path(r"C:\Program Files\Git\bin\bash.exe")


def _bash_exe() -> str | None:
    if GIT_BASH.exists():
        return str(GIT_BASH)
    return shutil.which("bash")


def test_markers_slow_and_fiji_live_are_registered(pytestconfig):
    """Both `slow` and `fiji_live` markers must be registered in pytest config."""
    markers = " ".join(pytestconfig.getini("markers"))
    assert "slow:" in markers
    assert "fiji_live:" in markers


def test_live_fiji_retake_test_is_skipped_when_env_unset():
    """`test_launch_provenance.py`'s live-Fiji test must skip cleanly without PYFIJI_LIVE_FIJI=1."""
    env = {k: v for k, v in os.environ.items() if k != "PYFIJI_LIVE_FIJI"}
    env["PYTHONPATH"] = str(REPO / "src")
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "-rs",
            "tests/test_launch_provenance.py",
            "-k",
            "test_the_re_take_still_reproduces_every_technique_free_table",
        ],
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    out = proc.stdout + proc.stderr
    assert proc.returncode == 0, out
    assert "1 skipped" in out, out


def test_fast_gate_script_exists_uses_lf_and_parses_cleanly():
    """`scripts/exec/fast-gate` exists, has LF endings only, and passes `bash -n`."""
    assert FAST_GATE.is_file(), f"missing {FAST_GATE}"
    raw = FAST_GATE.read_bytes()
    assert b"\r\n" not in raw, "fast-gate must use LF line endings, not CRLF"
    text = raw.decode("utf-8")
    assert text.startswith("#!/usr/bin/env bash\n")
    assert "workflows/run.py" in text
    assert "workflows/validate_scoreboard.py" in text
    assert "tests/test_provenance.py" in text

    # Prefer a real `bash -n`. Git Bash cannot start in some restricted environments
    # (msys-2.0 dies with `NtCreateDirectoryObject ... 0xC0000022` before reading the file), which
    # says nothing about the script, so that one failure mode falls back to a structural check.
    bash = _bash_exe()
    if bash is not None:
        proc = subprocess.run([bash, "-n", str(FAST_GATE)], cwd=str(REPO),
                              capture_output=True, text=True, timeout=30)
        if "fatal error" not in proc.stderr:
            assert proc.returncode == 0, proc.stdout + proc.stderr
            return
    _structural_syntax_check(text)


def _structural_syntax_check(text: str) -> None:
    """Cheap bash-syntax proxy: balanced quotes, parens, braces and `if`/`fi` blocks."""
    code = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
    body = "\n".join(code)
    assert body.count('"') % 2 == 0, "unbalanced double quotes"
    assert body.count("$(") <= body.count(")"), "unclosed $( ... )"
    assert body.count("{") == body.count("}"), "unbalanced braces"
    ifs = sum(
        1
        for ln in code
        if ln.lstrip().startswith("if ") and ("; then" in ln or ln.rstrip().endswith("then"))
    )
    fis = sum(1 for ln in code if ln.strip() == "fi")
    assert ifs == fis and ifs >= 2, f"{ifs} bash `if` blocks but {fis} `fi`"
    assert "set -uo pipefail" in body
