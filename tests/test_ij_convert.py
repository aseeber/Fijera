"""Tests for `IJ.convert()` (53 legacy aliases) and `executer.run_with_options` wiring."""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess

import numpy as np
import pytest
from PIL import Image

from pyfiji.ij1 import executer, prefs
from pyfiji.ij1.ij import COMMAND_TABLE, IJ
from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ_JAVA = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "IJ.java"

EXPECTED_ALIASES: dict[str, str] = {
    "New...": "Image...",
    "Threshold": "Make Binary",
    "Display...": "Appearance...",
    "Start Animation": "Start Animation [\\]",
    "Convert Images to Stack": "Images to Stack",
    "Convert Stack to Images": "Stack to Images",
    "Convert Stack to RGB": "Stack to RGB",
    "Convert to Composite": "Make Composite",
    "RGB Split": "Split Channels",
    "RGB Merge...": "Merge Channels...",
    "Channels...": "Channels Tool...",
    "New... ": "Table...",
    "Arbitrarily...": "Rotate... ",
    "Measurements...": "Results... ",
    "List Commands...": "Find Commands...",
    "Capture Screen ": "Capture Screen",
    "Add to Manager ": "Add to Manager",
    "In": "In [+]",
    "Out": "Out [-]",
    "Enhance Contrast": "Enhance Contrast...",
    "XY Coodinates... ": "XY Coordinates... ",
    "Statistics...": "Statistics",
    "Channels Tool... ": "Channels Tool...",
    "Profile Plot Options...": "Plots...",
    "AuPbSn 40 (56K)": "AuPbSn 40",
    "Bat Cochlea Volume (19K)": "Bat Cochlea Volume",
    "Bat Cochlea Renderings (449K)": "Bat Cochlea Renderings",
    "Blobs (25K)": "Blobs",
    "Boats (356K)": "Boats",
    "Cardio (768K, RGB DICOM)": "Cardio (RGB DICOM)",
    "Cell Colony (31K)": "Cell Colony",
    "Clown (14K)": "Clown",
    "Confocal Series (2.2MB)": "Confocal Series",
    "CT (420K, 16-bit DICOM)": "CT (16-bit DICOM)",
    "Dot Blot (7K)": "Dot Blot",
    "Embryos (42K)": "Embryos",
    "Fluorescent Cells (400K)": "Fluorescent Cells",
    "Fly Brain (1MB)": "Fly Brain",
    "Gel (105K)": "Gel",
    "HeLa Cells (1.3M, 48-bit RGB)": "HeLa Cells (48-bit RGB)",
    "Leaf (36K)": "Leaf",
    "Line Graph (21K)": "Line Graph",
    "Mitosis (26MB, 5D stack)": "Mitosis (5D stack)",
    "MRI Stack (528K)": "MRI Stack",
    "M51 Galaxy (177K, 16-bits)": "M51 Galaxy (16-bits)",
    "Neuron (1.6M, 5 channels)": "Neuron (5 channels)",
    "Nile Bend (1.9M)": "Nile Bend",
    "Organ of Corti (2.8M, 4D stack)": "Organ of Corti (4D stack)",
    "Particles (75K)": "Particles",
    "T1 Head (2.4M, 16-bits)": "T1 Head (16-bits)",
    "T1 Head Renderings (736K)": "T1 Head Renderings",
    "TEM Filter (112K)": "TEM Filter",
    "Tree Rings (48K)": "Tree Rings",
}


def test_command_table_has_exact_53_entries():
    assert len(COMMAND_TABLE) == 53
    assert COMMAND_TABLE == EXPECTED_ALIASES


@pytest.mark.skipif(not IJ_JAVA.exists(), reason="build/ij1src is not unpacked")
def test_command_table_matches_ij_java_source():
    source = IJ_JAVA.read_text(encoding="utf-8", errors="replace")
    table_block = source.split("commandTable = new Hashtable(30);")[1].split("String command2")[0]
    pairs = re.findall(r'commandTable\.put\("((?:\\.|[^"\\])*)",\s*"((?:\\.|[^"\\])*)"\);', table_block)
    parsed = {
        bytes(k, "utf-8").decode("unicode_escape"): bytes(v, "utf-8").decode("unicode_escape")
        for k, v in pairs
    }
    assert len(parsed) == 53
    assert COMMAND_TABLE == parsed


@pytest.mark.parametrize("legacy,canonical", list(EXPECTED_ALIASES.items()))
def test_ij_convert_maps_every_legacy_alias(legacy, canonical):
    assert IJ.convert(legacy) == canonical


@pytest.mark.parametrize(
    "command",
    [
        "",
        "Median...",
        "Gaussian Blur...",
        "Make Binary",
        "Split Channels",
        "Blobs",
        "Enhance Contrast...",
        "Results...",
        "Unrecognized Command Name",
    ],
)
def test_ij_convert_passes_through_unknown_and_current_commands(command):
    assert IJ.convert(command) == command


def test_executer_run_with_options_uses_ij_convert_without_mutating_errors():
    IJ.get_error_message()
    executer.run_with_options("No Such Command", "")
    err = IJ.get_error_message()
    assert err == 'Unrecognized command: "No Such Command"'

    # Verify a converted unknown-target command (if any) or known command goes through IJ.convert
    called = []
    orig_convert = IJ.convert
    try:
        def spy(cmd):
            out = orig_convert(cmd)
            called.append((cmd, out))
            return out

        IJ.convert = spy
        executer.run_with_options("No Such Command", "")
        assert called == [("No Such Command", "No Such Command")]
    finally:
        IJ.convert = orig_convert


def test_macro_runs_blobs_25k(tmp_path, monkeypatch):
    blobs_path = tmp_path / "blobs.gif"
    arr = np.arange(64, dtype=np.uint8).reshape(8, 8)
    Image.fromarray(arr).save(blobs_path)
    monkeypatch.setattr(prefs, "get_images_url", lambda: tmp_path.as_uri() + "/")

    IJ.run_macro('setBatchMode(true); run("Blobs (25K)");')
    imp = WindowManager.current_image
    assert imp is not None
    assert imp.title == "blobs.gif"
    assert (imp.width, imp.height) == (8, 8)


def test_macro_runs_enhance_contrast():
    arr = np.arange(100, dtype=np.uint8).reshape(10, 10)
    imp = ImagePlus("grad", arr)
    WindowManager.set_temp_current_image(imp)
    try:
        IJ.run_macro('setBatchMode(true); run("Enhance Contrast", "saturated=0.35");')
        lo, hi = imp.display_range()
        assert (lo, hi) == (0.0, 99.0)
    finally:
        WindowManager.set_temp_current_image(None)


def test_macro_runs_rgb_split():
    packed = np.zeros((6, 6), dtype=np.uint32)
    packed[...] = (0xFF << 24) | (10 << 16) | (20 << 8) | 30
    imp = ImagePlus("sample_rgb", packed, image_type=COLOR_RGB)
    WindowManager.set_temp_current_image(imp)
    try:
        IJ.run_macro('setBatchMode(true); run("RGB Split");')
        titles = WindowManager.get_image_titles()
        assert "sample_rgb (red)" in titles
        assert "sample_rgb (green)" in titles
        assert "sample_rgb (blue)" in titles
        red = WindowManager.get_image_by_title("sample_rgb (red)")
        green = WindowManager.get_image_by_title("sample_rgb (green)")
        blue = WindowManager.get_image_by_title("sample_rgb (blue)")
        assert int(red.plane()[0, 0]) == 10
        assert int(green.plane()[0, 0]) == 20
        assert int(blue.plane()[0, 0]) == 30
    finally:
        WindowManager.set_temp_current_image(None)


def test_macro_runs_threshold():
    arr = np.array([[0, 20, 220, 255]] * 4, dtype=np.uint8)
    imp = ImagePlus("thresh_test", arr)
    WindowManager.set_temp_current_image(imp)
    try:
        IJ.run_macro('setBatchMode(true); run("Threshold");')
        out = np.asarray(imp.plane())
        assert set(np.unique(out).tolist()) <= {0, 255}
        assert int(out[0, 0]) != int(out[0, 3])
    finally:
        WindowManager.set_temp_current_image(None)


@pytest.mark.fiji_live
def test_ij_convert_matches_headless_fiji_jjs_oracle(tmp_path):
    if os.environ.get("PYFIJI_LIVE_FIJI") != "1":
        pytest.skip("PYFIJI_LIVE_FIJI=1 required for live Fiji jjs oracle")
    fiji_root = pathlib.Path(r"C:\Utility\Fiji.app")
    jjs = next(fiji_root.rglob("jjs.exe"), None)
    ij_jar = fiji_root / "jars" / "ij-1.54p.jar"
    if jjs is None or not ij_jar.exists():
        pytest.skip("C:\\Utility\\Fiji.app jjs.exe or ij-1.54p.jar not found")

    probes = [*EXPECTED_ALIASES, "Median...", "Make Binary", "Unknown Command"]
    script = tmp_path / "check_convert.js"
    script.write_text(
        "\n".join([
            "var IJ = Java.type('ij.IJ');",
            "var m = IJ.class.getDeclaredMethod('convert', Java.type('java.lang.String').class);",
            "m.setAccessible(true);",
            f"var probes = {json.dumps(probes)};",
            "var out = {};",
            "for (var i = 0; i < probes.length; i++) {",
            "  out[probes[i]] = String(m.invoke(null, probes[i]));",
            "}",
            "print(JSON.stringify(out));",
        ]),
        encoding="utf-8",
    )
    proc = subprocess.run(
        [str(jjs), "-J-Djava.awt.headless=true", "-cp", str(ij_jar), str(script)],
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    oracle = json.loads(proc.stdout.strip().splitlines()[-1])
    for probe in probes:
        assert IJ.convert(probe) == oracle[probe], probe
