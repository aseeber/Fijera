"""`open()` on a missing file — `Opener.java:154-170`'s `case UNKNOWN`, not `NotTranscribed`.

Measured against headless ImageJ 1.54p (`probe_open_missing`): `IJ.open(missing)` stores
`"File not found: \\n<path>"` as `IJ.lastErrorMessage` and aborts the macro as
`RuntimeException("Macro canceled")` — `Interpreter.wasError()` stays false, so there is no
`Macro Error ... in line N`. With `IJ.redirectErrorMessages()` set, an `"Opener"` title
skips the abort (`IJ.java:845-848`) and the macro runs on.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from pyfiji.ij1 import macro, opener
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.interpreter import Interpreter, MacroCanceled, MacroError
from pyfiji.ij1.shortfall import NotTranscribed


@pytest.fixture(autouse=True)
def _clean_error_state():
    macro.reset_abort()
    IJ.last_error_message = None
    IJ.redirect_error_messages(False)
    IJ.logs.clear()
    yield
    macro.reset_abort()
    IJ.last_error_message = None
    IJ.redirect_error_messages(False)
    IJ.logs.clear()


def _short_missing() -> str:
    p = "C:/pf_no_such_98765.tif" if os.name == "nt" else "/tmp/pf_no_such_98765.tif"
    assert not Path(p).exists()
    assert len(opener.make_full_path(p)) <= 64
    return p


def test_short_missing_path_reports_file_not_found_with_the_path():
    p = _short_missing()
    assert opener.open(p) is None
    assert IJ.last_error_message == f"File not found: \n{opener.make_full_path(p)}"
    assert macro.aborted() is True


def test_long_missing_path_reports_only_the_file_name(tmp_path):
    p = tmp_path / ("a" * 70) / "missing_long_test.tif"
    assert len(str(p)) > 64
    assert opener.open(str(p)) is None
    assert IJ.last_error_message == "File not found: \nmissing_long_test.tif"
    assert macro.aborted() is True


def test_macro_open_missing_cancels_without_a_macro_error():
    missing = _short_missing()
    with pytest.raises(MacroCanceled) as info:
        Interpreter().run(f'open("{missing}"); print("METRIC after=1");')
    assert not isinstance(info.value, MacroError)
    assert not isinstance(info.value, NotTranscribed)
    assert IJ.last_error_message.startswith("File not found:")
    assert not any("METRIC after=1" in line for line in IJ.logs)


def test_bench_run_single_macro_fails_without_not_transcribed():
    from pyfiji import bench_core

    missing = _short_missing()
    spec = bench_core.MacroSpec(
        id="t_open_missing",
        category="unit",
        title="open missing",
        setup=lambda workdir: None,
        ijm=f'open("{missing}");\nprint("METRIC after=1");\n',
        check=lambda res: (True, ""),
    )
    res = bench_core.run_single_macro(spec, measure_memory=False)
    assert res.passed is False
    assert res.errors
    assert not any("NotTranscribed" in e for e in res.errors)
    assert res.metrics == {}


def test_redirected_error_does_not_abort_and_the_macro_runs_on():
    missing = _short_missing()
    IJ.redirect_error_messages(True)
    Interpreter().run(f'open("{missing}"); print("METRIC after=1");')
    assert macro.aborted() is False
    assert any("METRIC after=1" in line for line in IJ.logs)


def test_existing_unsupported_file_still_raises_not_transcribed(tmp_path):
    x_xyz = tmp_path / "x.xyz"
    x_xyz.write_bytes(b"\x00\x01\x02\x03 not an image")
    with pytest.raises(NotTranscribed, match="getFileType returned unknown"):
        opener.open(str(x_xyz))
