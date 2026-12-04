"""B33-3 recorder fidelity tests across setSmartRecording, plugin recording,
SaveDialog/DirectoryChooser recordPath, and Toolbar/Python Run.
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from pyfiji.ij1 import (                                      # noqa: E402
    concatenator, directory_chooser, executer, macro, recorder, toolbar,
)
from pyfiji.ij1.image_plus import ImagePlus                   # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed               # noqa: E402
from pyfiji.ij1.window_manager import WindowManager           # noqa: E402
from pyfiji.ui.recorder import RecorderWindow                 # noqa: E402

WAYFINDER = ROOT / "docs" / "wayfinder"

OWNED_PASS_A_LABELS = (
    "Z Project...",
    "Properties...",
    "Make Montage...",
    "Duplicate...",
    "Scale...",
    "Options...",
    "Set Scale...",
    "Plots...",
    "Apply LUT",
    "Make Binary",
    "Convert to Mask",
    "Image Calculator...",
    "Save XY Coordinates...",
)

TWO_PASS_ROWS = (
    "Conversions...",
    "Page Setup...",
    "Surface Plot...",
    "Gel Analyzer Options...",
)


def _recorded_macros():
    lines = (WAYFINDER / "recorded-macros.tsv").read_text(encoding="utf-8").split("\n")
    table = {}
    for line in lines[1:]:
        if not line.strip():
            continue
        label, which, _n, text = line.split("\t")
        table.setdefault((label, which), []).append(text)
    return table


MACROS = _recorded_macros()


_CHILD_DRIVER = r'''
import json
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
OUT = Path(sys.argv[2])
LABELS = json.loads(sys.argv[3])
TWO_PASS = json.loads(sys.argv[4])
WORK_ROOT = Path(sys.argv[5])

sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])

import command_survey as cs
cs.pyfiji_rows()

from pyfiji.ij1 import executer, recorder
from pyfiji.ui.recorder import RecorderWindow

recorder.show_listener = RecorderWindow

pass_a = {}
pass_b = {}

for label in LABELS:
    safe = "".join(c if c.isalnum() else "_" for c in label).strip("_") or "row"
    directory = WORK_ROOT / "a" / safe
    directory.mkdir(parents=True, exist_ok=True)
    options = "path=" + directory.as_posix() + "/o.tif"
    cs.precondition("a", directory)
    executer.register_menu_rows()
    if recorder.instance is not None:
        recorder.instance.close()
    executer.run("Record...")
    recorder.record_in_macros = True
    executer.run_with_options(label, options)
    lines = [x for x in recorder.get_text().split("\n") if x.strip()]
    if label == "Save XY Coordinates...":
        prefix = directory.as_posix().rstrip("/")
        lines = [line.replace(prefix, "<tmp>") for line in lines]
    pass_a[label] = lines
    if recorder.instance is not None:
        recorder.instance.close()

for label in TWO_PASS:
    safe = "".join(c if c.isalnum() else "_" for c in label).strip("_") or "row"
    directory = WORK_ROOT / "two" / safe
    directory.mkdir(parents=True, exist_ok=True)
    options = "path=" + directory.as_posix() + "/o.tif"
    cs.precondition("a", directory)
    executer.register_menu_rows()
    if recorder.instance is not None:
        recorder.instance.close()
    executer.run("Record...")
    recorder.record_in_macros = True
    executer.run_with_options(label, options)
    first = [x for x in recorder.get_text().split("\n") if x.strip()]
    executer.run_with_options(label, options)
    both = [x for x in recorder.get_text().split("\n") if x.strip()]
    pass_b[label] = {"a": first, "b": both[len(first):]}
    if recorder.instance is not None:
        recorder.instance.close()

OUT.write_text(json.dumps({"pass_a": pass_a, "pass_b": pass_b}), encoding="utf-8")
'''


@pytest.fixture(scope="module")
def child_sweep(tmp_path_factory):
    root = tmp_path_factory.mktemp("b33_3_recorder")
    home = root / "home"
    prefs_dir = home / ".imagej"
    prefs_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(WAYFINDER / "ij-prefs-fixture.txt", prefs_dir / "IJ_Prefs.txt")
    env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home)}
    driver = root / "driver.py"
    driver.write_text(_CHILD_DRIVER, encoding="utf-8")
    out = root / "out.json"
    result = subprocess.run(
        [
            sys.executable,
            str(driver),
            str(ROOT),
            str(out),
            json.dumps(list(OWNED_PASS_A_LABELS)),
            json.dumps(list(TWO_PASS_ROWS)),
            str(root / "work"),
        ],
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert out.exists(), (
        f"subprocess failed (exit {result.returncode})\n"
        f"--- stdout ---\n{result.stdout[-4000:]}\n"
        f"--- stderr ---\n{result.stderr[-4000:]}"
    )
    return json.loads(out.read_text(encoding="utf-8"))


@pytest.fixture()
def live_recorder(app):
    recorder.reset_statics()
    before = recorder.show_listener
    recorder.show_listener = RecorderWindow
    try:
        executer.register_menu_rows()
        executer.run("Record...")
        yield recorder.instance
    finally:
        macro.set_options(None)
        if recorder.instance is not None:
            recorder.instance.close()
        recorder.reset_statics()
        recorder.show_listener = before
        WindowManager.reset()


@pytest.mark.parametrize("label", OWNED_PASS_A_LABELS)
def test_owned_pass_a_recorded_macros_match_tsv(child_sweep, label):
    assert child_sweep["pass_a"][label] == MACROS[(label, "a")]


@pytest.mark.parametrize("label", TWO_PASS_ROWS)
def test_two_pass_rows_still_match_pass_a_and_pass_b(child_sweep, label):
    assert child_sweep["pass_b"][label]["a"] == MACROS[(label, "a")]
    assert child_sweep["pass_b"][label]["b"] == MACROS[(label, "b")]


def test_concatenator_script_mode_and_smart_recording(live_recorder):
    imp1 = ImagePlus.from_array("a.tif", np.full((1, 1, 1, 4, 5), 1, dtype=np.uint8))
    imp2 = ImagePlus.from_array("b.tif", np.full((1, 1, 1, 4, 5), 2, dtype=np.uint8))
    WindowManager.add_image(imp1)
    WindowManager.add_image(imp2)

    recorder.set_file_name(recorder.MODES[recorder.PYTHON])
    assert recorder.script_mode() is True
    out = concatenator.Concatenator().concatenate_two(imp1, imp2, True)
    assert out is not None
    assert "imp3 = Concatenator.run(imp1, imp2);" in recorder.get_text()

    # Smart recording on Title: leaves default "Untitled" (and Image3=-- None --) out.
    saved = (concatenator._all_option, concatenator._keep_option, concatenator._im4d_option)
    recorder.set_file_name(recorder.MODES[recorder.MACRO])
    recorder.record_in_macros = True
    recorder.set_command("Concatenate...")
    macro.set_options("image1=a.tif image2=b.tif title=Untitled")
    try:
        conc = concatenator.Concatenator()
        assert conc.show_dialog() is True
    finally:
        macro.set_options(None)
        (concatenator._all_option, concatenator._keep_option,
         concatenator._im4d_option) = saved
    recorder.save_command()
    lines = [x for x in recorder.get_text().split("\n") if x.strip()]
    assert lines[-1] == 'run("Concatenate...", "open image1=a.tif image2=b.tif");'


def test_toolbar_color_macro_recording(live_recorder):
    saved_fg = toolbar.FOREGROUND_COLOR
    saved_bg = toolbar.BACKGROUND_COLOR
    try:
        toolbar.set_foreground_color((12, 34, 56))
        toolbar.set_background_color((78, 90, 12))

        recorder.set_command("Fill")
        recorder.save_command()
        recorder.set_command("Clear")
        recorder.save_command()
    finally:
        toolbar.set_foreground_color(saved_fg)
        toolbar.set_background_color(saved_bg)

    lines = [x for x in recorder.get_text().split("\n") if x.strip()]
    assert lines == [
        "setForegroundColor(12, 34, 56);",
        'run("Fill", "slice");',
        "setBackgroundColor(78, 90, 12);",
        'run("Clear", "slice");',
    ]


def test_directory_chooser_record_path(live_recorder, tmp_path):
    folder = (tmp_path / "picked").as_posix() + "/"
    macro.set_options(f"choose={folder}")
    try:
        dc = directory_chooser.DirectoryChooser("Choose a Folder")
        assert dc.get_directory() == folder
    finally:
        macro.set_options(None)
    assert recorder.get_command_options() == f"choose={folder}"


def test_recorder_run_code_python_mode(live_recorder):
    assert recorder.run_code("x = 2 + 3\nresult = x * 2", "Macro.py") == "10"
    assert recorder.run_code("x = 1", "Macro.py") is None
    for suffix in ("js", "bsh", "java"):
        with pytest.raises(NotTranscribed) as caught:
            recorder.run_code('run("Crop");', "Macro." + suffix)
        assert recorder.BUTTON_GAPS["Run"] in str(caught.value)
