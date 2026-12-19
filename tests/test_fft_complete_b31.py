"""B31-1: Complete `FFT`, `FFTFilter`, and `FFTCustomFilter` (0 `NotTranscribed` raises).

Reference values were measured directly against `ij-1.54p.jar` under headless `jjs`.
"""
from __future__ import annotations

import ast
import json
import math
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    color_processor,
    composite_image,
    fft,
    fft_custom_filter,
    fft_filter,
    fht,
    generic_dialog,
    gui,
    image_plus,
    macro,
    undo,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY32, ImagePlus
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.window_manager import WindowManager

REPO = pathlib.Path(__file__).resolve().parent.parent
JJS_EXE = pathlib.Path(
    "C:/Utility/Fiji.app/java/win64/"
    "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe"
)
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")


@pytest.fixture(autouse=True)
def _clean_world():
    prev_imp_show = image_plus.show_listener
    prev_gd_show = generic_dialog.show_listener
    prev_gd_measurer = generic_dialog.measurer
    fft.reset()
    fft_filter.reset()
    fft_custom_filter.reset()
    WindowManager.reset()
    WindowManager.set_temp_current_image(None)
    macro.reset()
    macro.set_options(None)
    IJ.set_macro_running(False)
    undo.Undo.setup(undo.NOTHING, None)
    IJ.statuses.clear()
    IJ.logs.clear()
    IJ.progress.clear()

    def _register_only(imp):
        win = object()
        imp.win = win
        WindowManager.add_image(imp)
        return win

    image_plus.show_listener = _register_only
    generic_dialog.measurer = lambda: (lambda t: 7 * len(t))
    try:
        yield
    finally:
        image_plus.show_listener = prev_imp_show
        generic_dialog.show_listener = prev_gd_show
        generic_dialog.measurer = prev_gd_measurer
        fft.reset()
        fft_filter.reset()
        fft_custom_filter.reset()
        WindowManager.reset()
        WindowManager.set_temp_current_image(None)
        macro.reset()
        macro.set_options(None)
        IJ.set_macro_running(False)
        undo.Undo.setup(undo.NOTHING, None)
        IJ.statuses.clear()
        IJ.logs.clear()
        IJ.progress.clear()


def _rgb8_ramp() -> np.ndarray:
    y, x = np.mgrid[0:8, 0:8]
    r = (x * 31 + y * 17) & 0xFF
    g = (x * 13 + y * 29) & 0xFF
    b = (x * 7 + y * 43) & 0xFF
    return (
        np.uint32(0xFF000000)
        | (r.astype(np.uint32) << 16)
        | (g.astype(np.uint32) << 8)
        | b.astype(np.uint32)
    )


# ---------------------------------------------------------------------------
# 1. ColorProcessor.getBrightness / setBrightness
# ---------------------------------------------------------------------------

def test_color_processor_get_and_set_brightness_matches_ij1_reference():
    px = np.array(
        [
            [
                0xFF000000 | (0 << 16) | (0 << 8) | 0,
                0xFF000000 | (255 << 16) | (255 << 8) | 255,
                0xFF000000 | (255 << 16) | (0 << 8) | 0,
                0xFF000000 | (12 << 16) | (100 << 8) | 200,
            ],
            [
                0x00000000 | (50 << 16) | (150 << 8) | 250,
                0xFF000000 | (128 << 16) | (128 << 8) | 128,
                0xFF000000 | (1 << 16) | (2 << 8) | 3,
                0xFF000000 | (200 << 16) | (100 << 8) | 50,
            ],
        ],
        dtype=np.uint32,
    )
    plane = Plane(px, COLOR_RGB)

    got_b = color_processor.get_brightness(plane)
    assert got_b.image_type == GRAY32
    assert got_b.pixels.dtype == np.float32
    assert got_b.pixels.shape == (2, 4)

    expected_b = np.array(
        [
            0.0, 1.0, 1.0, 0.7843137383460999,
            0.9803921580314636, 0.501960813999176, 0.0117647061124444, 0.7843137383460999,
        ],
        dtype=np.float32,
    )
    np.testing.assert_array_equal(got_b.pixels.ravel(), expected_b)

    new_b = Plane(
        np.array(
            [[-0.5, 0.0, 0.25, 0.5], [0.75, 1.0, 1.5, 0.33333334]],
            dtype=np.float32,
        ),
        GRAY32,
    )
    out = color_processor.set_brightness(plane, new_b)
    assert out.image_type == COLOR_RGB
    assert out.pixels.dtype == np.uint32
    expected_rgb = [
        4278190080, 4278190080, 4282384384, 4278730880,
        4280710079, 4294967295, 4283804415, 4283771669,
    ]
    assert out.pixels.ravel().tolist() == expected_rgb

    with pytest.raises(ValueError, match="fp is wrong size"):
        color_processor.set_brightness(
            plane, Plane(np.zeros((2, 3), dtype=np.float32), GRAY32)
        )


def _brightness_oracle(tmp_path, px, new_b):
    """Run the ColorProcessor brightness oracle under contained `jjs`; return its JSON.

    Headless, UTF-8, a disposable `user.home` and `cwd` both under `tmp_path`, so the JVM can
    neither open a window nor read `~/.imagej/IJ_Prefs.txt` or an `IJ_Prefs.txt` in the caller's cwd.
    """
    js_path = tmp_path / "brightness_oracle.js"
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    js_path.write_text(
        "\n".join(
            [
                'var ColorProcessor = Java.type("ij.process.ColorProcessor");',
                'var FloatProcessor = Java.type("ij.process.FloatProcessor");',
                f"var px = {json.dumps([int(v) if int(v) < 0x80000000 else int(v) - 0x100000000 for v in px.ravel()])};",
                f"var nb = {json.dumps([float(v) for v in new_b.ravel()])};",
                'var cp = new ColorProcessor(4, 2, Java.to(px, "int[]"));',
                "var bp = cp.getBrightness().getPixels();",
                "var bout = [];",
                "for (var i = 0; i < bp.length; i++) bout.push(bp[i]);",
                'var fp = new FloatProcessor(4, 2, Java.to(nb, "float[]"), null);',
                "cp.setBrightness(fp);",
                "var cpix = cp.getPixels();",
                "var cout = [];",
                "for (var i = 0; i < cpix.length; i++) cout.push(cpix[i] >>> 0);",
                'print(JSON.stringify({b: bout, c: cout}));',
            ]
        ),
        encoding="utf-8",
    )
    res = subprocess.run(
        [
            str(JJS_EXE),
            "-J-Djava.awt.headless=true",
            "-J-Dfile.encoding=UTF-8",
            f"-J-Duser.home={home}",
            "-cp",
            str(IJ_JAR),
            str(js_path),
        ],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        check=True,
        timeout=300,
    )
    return json.loads(res.stdout.strip().splitlines()[-1])


_ORACLE_PX = np.array(
    [
        [0xFF102030, 0xFFFE8001, 0x004080C0, 0xFF7F7F7F],
        [0xFF000000, 0xFFFFFFFF, 0xFF010203, 0xFFC86432],
    ],
    dtype=np.uint32,
)
_ORACLE_NEW_B = np.array(
    [[-0.25, 0.125, 0.875, 0.0], [1.0, 1.25, 0.5, 0.6]],
    dtype=np.float32,
)


def test_the_brightness_oracle_runs_contained(tmp_path, monkeypatch):
    """The oracle's command line, asserted offline: no window, no real home, no caller cwd."""
    seen = []

    def fake_run(argv, **kwargs):
        seen.append((list(argv), kwargs))
        return subprocess.CompletedProcess(argv, 0, '{"b": [1], "c": [2]}\n', "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert _brightness_oracle(tmp_path, _ORACLE_PX, _ORACLE_NEW_B) == {"b": [1], "c": [2]}
    [(argv, kwargs)] = seen
    flags = argv[1:argv.index("-cp")]
    assert "-J-Djava.awt.headless=true" in flags
    assert "-J-Dfile.encoding=UTF-8" in flags
    assert f"-J-Duser.home={tmp_path / 'home'}" in flags
    assert pathlib.Path(argv[0]) == JJS_EXE
    assert kwargs["cwd"] == str(tmp_path)


@pytest.mark.fiji_live
def test_color_processor_brightness_matches_live_jjs_oracle(tmp_path):
    if not (JJS_EXE.exists() and IJ_JAR.exists()):
        pytest.skip(f"no jjs at {JJS_EXE} or no {IJ_JAR.name}")
    oracle = _brightness_oracle(tmp_path, _ORACLE_PX, _ORACLE_NEW_B)
    px, new_b = _ORACLE_PX, _ORACLE_NEW_B
    plane = Plane(px, COLOR_RGB)
    np.testing.assert_array_equal(
        color_processor.get_brightness(plane).pixels.ravel(),
        np.array(oracle["b"], dtype=np.float32),
    )
    out = color_processor.set_brightness(plane, Plane(new_b, GRAY32))
    assert out.pixels.ravel().tolist() == oracle["c"]


# ---------------------------------------------------------------------------
# 2. ImagePlus.get_numeric_prop & GUI.show_composite_advisory
# ---------------------------------------------------------------------------

def test_image_plus_get_numeric_prop():
    imp = ImagePlus.from_array("props", np.zeros((4, 4), dtype=np.uint8))
    assert math.isnan(imp.get_numeric_prop("Original width"))

    imp.set_prop("Original width", 12)
    imp.set_prop("Original height", "9")
    imp.set_prop("Scale", "1.5d")
    imp.set_prop("Bad", "not-a-number")
    assert imp.get_numeric_prop("Original width") == 12.0
    assert imp.get_numeric_prop("Original height") == 9.0
    assert imp.get_numeric_prop("Scale") == 1.5
    assert math.isnan(imp.get_numeric_prop("Bad"))
    assert math.isnan(imp.get_numeric_prop("Missing"))


def test_gui_show_composite_advisory_guards_and_dialog(monkeypatch):
    assert gui.show_composite_advisory(None, "FFT") is True

    plain = ImagePlus.from_array("plain", np.zeros((4, 4), dtype=np.uint8))
    assert gui.show_composite_advisory(plain, "FFT") is True

    single_c = ImagePlus("single_c", np.zeros((1, 2, 1, 4, 4), dtype=np.uint8), composite=True)
    single_c.display_mode = composite_image.COMPOSITE
    assert gui.show_composite_advisory(single_c, "FFT") is True

    comp = ImagePlus("comp", np.zeros((1, 1, 3, 4, 4), dtype=np.uint8), composite=True)
    comp.display_mode = composite_image.COLOR
    assert gui.show_composite_advisory(comp, "FFT") is True

    comp.display_mode = composite_image.COMPOSITE
    comp.set_position(2, 1, 1)

    IJ.set_macro_running(True)
    assert gui.show_composite_advisory(comp, "FFT") is True
    IJ.set_macro_running(False)

    # Interactive dialog without single-column fields now lays out via GridBagLayout pass 3
    seen_size = []
    generic_dialog.show_listener = lambda gd: (
        seen_size.append(gd.client_size), setattr(gd, "was_canceled", True))
    assert gui.show_composite_advisory(comp, "FFT") is False
    assert len(seen_size) == 1 and seen_size[0][0] > 0 and seen_size[0][1] > 0

    # Verify message text, OK, Cancel, and FFT.run("fft") early return
    seen_messages: list[list[str]] = []

    def _ok(gd):
        seen_messages.append([gd.the_label.text])
        gd.was_canceled = False

    generic_dialog.show_listener = _ok
    assert gui.show_composite_advisory(comp, "FFT") is True
    assert seen_messages == [["Channel 2 of this color composite image will be processed."]]

    def _cancel(gd):
        gd.was_canceled = True

    generic_dialog.show_listener = _cancel
    assert gui.show_composite_advisory(comp, "FFT") is False

    # Canceling advisory stops FFT.run("fft") early
    WindowManager.set_temp_current_image(comp)
    fft.FFT().run("fft")
    assert WindowManager.get_image_by_title("FFT of comp") is None


# ---------------------------------------------------------------------------
# 3. RGB FFT, RGB FFTFilter, RGB FFTCustomFilter, reuse_window
# ---------------------------------------------------------------------------

def test_fft_rgb_forward_and_inverse_matches_ij1_oracle():
    imp = ImagePlus.from_array("rgb8", _rgb8_ramp(), image_type=COLOR_RGB)
    WindowManager.set_temp_current_image(imp)
    fft.FFT().run("fft")
    fft_imp = WindowManager.get_image_by_title("FFT of rgb8")
    assert fft_imp is not None
    assert fft_imp.bit_depth() == 8
    assert (fft_imp.width, fft_imp.height) == (8, 8)
    fht_prop = fft_imp.get_property("FHT")
    assert isinstance(fht_prop, fht.FHT)
    assert fht_prop.original_bit_depth == 24
    assert fht_prop.rgb is not None
    assert fft_imp.processor().pixels.ravel()[:8].tolist() == [
        31, 1, 85, 114, 95, 114, 85, 1,
    ]

    WindowManager.set_temp_current_image(fft_imp)
    fft.FFT().run("inverse")
    inv_imp = WindowManager.get_image_by_title("Inverse FFT of rgb8")
    assert inv_imp is not None
    assert inv_imp.bit_depth() == 24
    assert (inv_imp.width, inv_imp.height) == (8, 8)
    assert inv_imp.processor().pixels.ravel()[:8].tolist() == [
        4278190080, 4280225031, 4282259982, 4284294933,
        4286329884, 4288364835, 4290399786, 4292434737,
    ]

    # Missing fht.rgb logs IJ.error("FFT", "Unable to set brightness")
    fht_prop.rgb = None
    WindowManager.set_temp_current_image(fft_imp)
    fft.FFT().run("inverse")
    assert any("Unable to set brightness" in msg for msg in IJ.logs)


def test_fft_reuse_window_updates_existing_window_in_place():
    arr1 = np.zeros((8, 8), dtype=np.uint8)
    arr1[0, 0] = 100
    imp1 = ImagePlus.from_array("reuse_test", arr1, image_type=GRAY8)
    imp1.calibration.pixel_width = 2.5
    imp1.show()

    WindowManager.set_temp_current_image(imp1)
    fft.FFT().run("fft")
    first_fft = WindowManager.get_image_by_title("FFT of reuse_test")
    assert first_fft is not None
    assert first_fft.get_property("FHT") is not None
    assert first_fft.calibration.pixel_width == 2.5

    fft.REUSE_WINDOW = True
    arr2 = np.zeros((8, 8), dtype=np.uint8)
    arr2[1, 1] = 200
    imp2 = ImagePlus.from_array("reuse_test", arr2, image_type=GRAY8)
    imp2.calibration.pixel_width = 7.0
    WindowManager.set_temp_current_image(imp2)
    fft.FFT().run("fft")

    reused = WindowManager.get_image_by_title("FFT of reuse_test")
    assert reused is first_fft
    assert reused.get_property("FHT") is None
    assert reused.get_property("Info") is None
    assert reused.calibration.pixel_width == 1.0
    assert int(reused.processor().pixels[0, 0]) == 1


def test_fft_filter_rgb_runs_without_refusal():
    plane = Plane(_rgb8_ramp(), COLOR_RGB)
    imp = ImagePlus.from_array("rgb_flt", plane.pixels, image_type=COLOR_RGB)
    ff = fft_filter.FFTFilter()
    ff.imp = imp
    ff.slice, ff.stack_size = 1, 1
    out = ff.filter(plane)
    assert out.image_type == COLOR_RGB
    assert out.pixels.shape == (8, 8)


def test_fft_custom_filter_rgb_matches_ij1_oracle():
    rgb_plane = Plane(_rgb8_ramp(), COLOR_RGB)
    imp_rgb = ImagePlus.from_array("rgb_cf", rgb_plane.pixels, image_type=COLOR_RGB)
    flt_arr = np.full((16, 16), 0.5, dtype=np.float32)
    flt_arr[8, 8] = np.float32(1.0)
    flt_plane = Plane(flt_arr, GRAY32)

    cf = fft_custom_filter.FFTCustomFilter()
    cf.imp = imp_rgb
    cf.stack_size = 1
    cf.filter = flt_plane
    out = cf.run(rgb_plane)
    assert out.image_type == COLOR_RGB
    assert out.pixels.ravel()[:8].tolist() == [
        4281742902, 4283629568, 4285399040, 4287299584,
        4289137664, 4291041024, 4292813824, 4294717184,
    ]


# ---------------------------------------------------------------------------
# 4. doFHTInverseTransform & doComplexInverseTransform (pow2 & non-pow2)
# ---------------------------------------------------------------------------

def test_do_fht_inverse_transform_pow2_and_non_pow2_matches_ij1_oracle():
    # Power-of-2: 8x8
    y8, x8 = np.mgrid[0:8, 0:8]
    bp8 = ((y8 * 23 + x8 * 11) & 0xFF).astype(np.uint8)
    fht8 = fht.FHT(Plane(bp8, GRAY8))
    fht8.transform()
    fht8_dup = fht8.duplicate()
    fft.swap_quadrants(fht8_dup)
    imp_fht8 = ImagePlus.from_array("FHT of g8", fht8_dup.pixels, image_type=GRAY32)
    imp_fht8.set_prop(" ", "Fast Hartley Transform")
    imp_fht8.set_prop("Original width", 8)
    imp_fht8.set_prop("Original height", 8)

    WindowManager.set_temp_current_image(imp_fht8)
    fft.FFT().run("inverse")
    inv8 = WindowManager.get_image_by_title("g8-1")
    assert inv8 is not None
    assert (inv8.width, inv8.height, inv8.bit_depth()) == (8, 8, 32)
    np.testing.assert_allclose(
        inv8.processor().pixels.ravel()[:8],
        [0, 11, 22, 33, 44, 55, 66, 77],
        atol=1e-5,
    )

    # Non-power-of-2: 6x5 padded to 8x8 -> unpadded back to 6x5
    y65, x65 = np.mgrid[0:5, 0:6]
    bp65 = ((y65 * 30 + x65 * 15) & 0xFF).astype(np.uint8)
    src65 = ImagePlus.from_array("g65", bp65, image_type=GRAY8)
    WindowManager.set_temp_current_image(src65)
    fft.FFT().run("fft")
    fft65 = WindowManager.get_image_by_title("FFT of g65")
    fht65 = fft65.get_property("FHT")
    fht65_dup = fht65.duplicate()
    fft.swap_quadrants(fht65_dup)
    imp_fht65 = ImagePlus.from_array("FHT of g65", fht65_dup.pixels, image_type=GRAY32)
    imp_fht65.set_prop(" ", "Fast Hartley Transform")
    imp_fht65.set_prop("Original width", 6)
    imp_fht65.set_prop("Original height", 5)

    WindowManager.set_temp_current_image(imp_fht65)
    fft.FFT().run("inverse")
    inv65 = WindowManager.get_image_by_title("DUP_g65-1")
    assert inv65 is not None
    assert (inv65.width, inv65.height, inv65.bit_depth()) == (6, 5, 32)
    np.testing.assert_array_equal(
        inv65.processor().pixels.ravel()[:8],
        np.array(
            [0.0, 15.0, 30.0, 45.0, 60.0, 75.0, 30.00000762939453, 45.0],
            dtype=np.float32,
        ),
    )


def test_do_complex_inverse_transform_pow2_and_non_pow2_matches_ij1_oracle():
    # Power-of-2: 8x8
    y8, x8 = np.mgrid[0:8, 0:8]
    bp8 = ((y8 * 23 + x8 * 11) & 0xFF).astype(np.uint8)
    fht8 = fht.FHT(Plane(bp8, GRAY8))
    fht8.transform()
    ct8 = fht8.get_complex_transform()
    imp_ct8 = ImagePlus("Complex of g8", ct8.volume(), image_type=GRAY32)
    imp_ct8.slice_labels = ("Real", "Imaginary")
    imp_ct8.set_prop(" ", "Complex Fourier Transform")
    imp_ct8.set_prop("Original width", 8)
    imp_ct8.set_prop("Original height", 8)

    WindowManager.set_temp_current_image(imp_ct8)
    fft.FFT().run("inverse")
    inv8 = WindowManager.get_image_by_title(" g8-1")
    assert inv8 is not None
    assert (inv8.width, inv8.height, inv8.stack_size()) == (8, 8, 2)
    assert (inv8.slice_label(1), inv8.slice_label(2)) == ("Real", "Imaginary")
    np.testing.assert_allclose(
        inv8.plane(1, 1, 1).ravel()[:8],
        [0, 11, 22, 33, 44, 55, 66, 77],
        atol=1e-5,
    )
    np.testing.assert_allclose(inv8.plane(1, 2, 1), 0.0, atol=1e-5)

    # Non-power-of-2: 6x5 padded to 8x8 -> unpadded back to 6x5
    y65, x65 = np.mgrid[0:5, 0:6]
    bp65 = ((y65 * 30 + x65 * 15) & 0xFF).astype(np.uint8)
    src65 = ImagePlus.from_array("g65b", bp65, image_type=GRAY8)
    WindowManager.set_temp_current_image(src65)
    fft.FFT().run("fft")
    fft65 = WindowManager.get_image_by_title("FFT of g65b")
    fht65 = fft65.get_property("FHT")
    ct65 = fht65.get_complex_transform()
    imp_ct65 = ImagePlus("Complex of g65", ct65.volume(), image_type=GRAY32)
    imp_ct65.slice_labels = ("Real", "Imaginary")
    imp_ct65.set_prop(" ", "Complex Fourier Transform")
    imp_ct65.set_prop("Original width", 6)
    imp_ct65.set_prop("Original height", 5)

    WindowManager.set_temp_current_image(imp_ct65)
    fft.FFT().run("inverse")
    inv65 = WindowManager.get_image_by_title("DUP_ g65-1")
    assert inv65 is not None
    assert (inv65.width, inv65.height, inv65.stack_size()) == (6, 5, 2)
    assert (inv65.slice_label(1), inv65.slice_label(2)) == ("Real", "Imaginary")
    np.testing.assert_array_equal(
        inv65.plane(1, 1, 1).ravel()[:8],
        np.array(
            [0.0, 14.999996185302734, 30.0, 45.0, 60.0, 75.0, 30.00000762939453, 45.0],
            dtype=np.float32,
        ),
    )
    np.testing.assert_allclose(inv65.plane(1, 2, 1), 0.0, atol=1e-5)


# ---------------------------------------------------------------------------
# 5. Structural & hygiene invariants
# ---------------------------------------------------------------------------

def test_zero_not_transcribed_raises_and_no_pyside6_and_lf_line_endings():
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO / "src")
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; "
            "from pyfiji.ij1 import color_processor, gui, image_plus, fft, fft_filter, fft_custom_filter; "
            "assert 'PySide6' not in sys.modules, [k for k in sys.modules if 'PySide6' in k]",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert proc.returncode == 0

    for mod_name in ("fft.py", "fft_filter.py", "fft_custom_filter.py"):
        src_path = REPO / "src" / "pyfiji" / "ij1" / mod_name
        tree = ast.parse(src_path.read_text(encoding="utf-8"))
        raises = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Raise)
            and node.exc is not None
            and isinstance(node.exc, ast.Call)
            and getattr(node.exc.func, "id", "") == "NotTranscribed"
        ]
        assert raises == [], f"{mod_name} still raises NotTranscribed"

    assert fft.NOT_TRANSCRIBED == {}
    assert fft_filter.NOT_TRANSCRIBED == {}
    assert fft_custom_filter.NOT_TRANSCRIBED == {}

    write_set = (
        "src/pyfiji/ij1/color_processor.py",
        "src/pyfiji/ij1/gui.py",
        "src/pyfiji/ij1/image_plus.py",
        "src/pyfiji/ij1/fft.py",
        "src/pyfiji/ij1/fft_filter.py",
        "src/pyfiji/ij1/fft_custom_filter.py",
        "tests/test_fft_complete_b31.py",
    )
    for rel in write_set:
        raw = (REPO / rel).read_bytes()
        assert b"\r\n" not in raw, f"{rel} has CRLF line endings"
