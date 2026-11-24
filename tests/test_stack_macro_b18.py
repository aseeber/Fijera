"""Tests for Batch 18 (`B18-2`) `Stack.*` hyperstack & display-mode macro built-ins."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from pyfiji.ij1 import composite_image, image_plus
from pyfiji.ij1.functions import Functions
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.macro_runner import Macro_Runner
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

ROOT = Path(__file__).resolve().parent.parent


def _run_macro(code: str) -> list[str]:
    """Run macro via `Macro_Runner().run_macro` and return new `IJ.logs` lines."""
    start = len(IJ.logs)
    result = Macro_Runner().run_macro(code, "")
    assert result != "[aborted]", f"macro aborted unexpectedly: {code!r}"
    return list(IJ.logs[start:])


def _make_8bit_stack(values: list[int], h: int = 4, w: int = 4,
                     title: str = "stk8.tif") -> image_plus.ImagePlus:
    arr = np.stack([np.full((h, w), v, dtype=np.uint8) for v in values], axis=0)
    return image_plus.ImagePlus(title, arr, image_plus.GRAY8)


def _make_composite_3ch(vals=(200, 150, 100), mode=composite_image.COMPOSITE,
                        h: int = 4, w: int = 4) -> image_plus.ImagePlus:
    # (nT=1, nZ=1, nC=3, H, W)
    vol = np.zeros((1, 1, 3, h, w), dtype=np.uint8)
    for c, v in enumerate(vals):
        vol[0, 0, c, :, :] = v
    imp = image_plus.ImagePlus("comp3.tif", vol, image_plus.GRAY8)
    composite_image.wrap(imp, mode=mode, channels=3)
    composite_image.update_image(imp)
    return imp


@pytest.fixture(autouse=True)
def _clean_wm():
    WindowManager.reset()
    yield
    WindowManager.reset()


# -- 1. Inventory, refusals & single-slice gating ----------------------------------------


def test_stack_members_inventory_and_absent_refusals():
    built = set(Functions.STACK_MEMBERS)
    absent = set(Functions.STACK_MEMBERS_ABSENT)
    assert len(Functions.STACK_MEMBERS) == 17
    assert len(Functions.STACK_MEMBERS_ABSENT) == 16
    assert not (built & absent)
    expected_new = {
        "setDimensions", "setDisplayMode", "getDisplayMode",
        "setActiveChannels", "getActiveChannels", "toggleChannel",
        "swap", "getStatistics",
    }
    assert expected_new <= built

    # Cross-check against pinned Functions.java when present on disk.
    java_path = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "macro" / "Functions.java"
    if java_path.exists():
        java = java_path.read_text(encoding="utf-8")
        chain = java.split("double doStack() {", 1)[1].split("Unrecognized Stack function", 1)[0]
        for member in Functions.STACK_MEMBERS + Functions.STACK_MEMBERS_ABSENT:
            assert f'"{member}"' in chain, member

    # Remaining absent members raise NotTranscribed naming the member.
    imp = _make_8bit_stack([10, 20])
    WindowManager.set_current_image(imp)
    for member in Functions.STACK_MEMBERS_ABSENT:
        with pytest.raises(NotTranscribed, match=f"Stack\\.{member}"):
            Interpreter().run_with_argument(f"Stack.{member}();", None)

    # An unknown Stack.<name> reaches IJ1's MacroError, not NotTranscribed.
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument("Stack.noSuchMember();", None)
    assert caught.value.message == "Unrecognized Stack function"


@pytest.mark.parametrize("stmt", [
    "Stack.setDimensions(1, 1, 1);",
    'Stack.setDisplayMode("composite");',
    "Stack.getDisplayMode(m);",
    'Stack.setActiveChannels("1");',
    "Stack.getActiveChannels(s);",
    "Stack.toggleChannel(1);",
    "Stack.swap(1, 1);",
    "Stack.getStatistics(v, m, mn, mx, sd);",
])
def test_single_slice_image_requires_stack(stmt):
    imp = image_plus.ImagePlus("single.tif", np.zeros((4, 4), dtype=np.uint8), image_plus.GRAY8)
    WindowManager.set_current_image(imp)
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument(stmt, None)
    assert caught.value.message == "Stack required"
    assert Macro_Runner().run_macro(stmt, "") == "[aborted]"


# -- 2. Stack.setDimensions --------------------------------------------------------------


def test_stack_set_dimensions_valid_and_invalid():
    imp = _make_8bit_stack(list(range(12)))
    WindowManager.set_current_image(imp)
    assert imp.n_channels == 1 and imp.n_slices == 12 and imp.n_frames == 1
    assert not imp.is_hyperstack()

    logs = _run_macro(
        "Stack.setDimensions(2, 3, 2);"
        "Stack.getDimensions(w, h, c, s, f);"
        "print(c + ',' + s + ',' + f + ',' + Stack.isHyperstack);"
    )
    assert logs == ["2,3,2,1"]
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (2, 3, 2)
    assert imp.is_hyperstack()
    assert imp.open_as_hyperstack is True

    # Re-reshape to another valid triple
    logs2 = _run_macro(
        "Stack.setDimensions(3, 2, 2);"
        "Stack.getDimensions(w, h, c, s, f);"
        "print(c + ',' + s + ',' + f);"
    )
    assert logs2 == ["3,2,2"]
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (3, 2, 2)

    # Invalid products / non-positive dimensions raise MacroError and keep prior dims.
    for bad in (
        "Stack.setDimensions(2, 2, 2);",
        "Stack.setDimensions(0, 12, 1);",
        "Stack.setDimensions(-2, -3, 2);",
    ):
        with pytest.raises(MacroError):
            Interpreter().run_with_argument(bad, None)
        assert (imp.n_channels, imp.n_slices, imp.n_frames) == (3, 2, 2)


# -- 3. Stack.setDisplayMode & Stack.getDisplayMode --------------------------------------


def test_stack_display_mode_round_trip_and_rgb():
    imp = _make_composite_3ch(vals=(200, 150, 100), mode=composite_image.COLOR)
    WindowManager.set_current_image(imp)

    logs = _run_macro(
        "Stack.getDisplayMode(m0);"
        'Stack.setDisplayMode("Composite");'
        "Stack.getDisplayMode(m1);"
        'Stack.setDisplayMode("COLOR");'
        "Stack.getDisplayMode(m2);"
        'Stack.setDisplayMode("Grayscale");'
        "Stack.getDisplayMode(m3);"
        'Stack.setDisplayMode("gray");'
        "Stack.getDisplayMode(m4);"
        "print(m0 + '|' + m1 + '|' + m2 + '|' + m3 + '|' + m4);"
    )
    assert logs == ["color|composite|color|grayscale|grayscale"]
    assert imp.display_mode == composite_image.GRAYSCALE

    # Verify composite RGB changes with display mode
    _run_macro('Stack.setDisplayMode("composite");')
    px_comp = int(imp._composite_rgb[0, 0])
    assert ((px_comp >> 16) & 0xFF, (px_comp >> 8) & 0xFF, px_comp & 0xFF) == (200, 150, 100)

    _run_macro('Stack.setDisplayMode("color");')
    px_color = int(imp._composite_rgb[0, 0])
    assert ((px_color >> 16) & 0xFF, (px_color >> 8) & 0xFF, px_color & 0xFF) == (200, 0, 0)

    _run_macro('Stack.setDisplayMode("grayscale");')
    px_gray = int(imp._composite_rgb[0, 0])
    assert ((px_gray >> 16) & 0xFF, (px_gray >> 8) & 0xFF, px_gray & 0xFF) == (200, 200, 200)

    # Invalid mode raises MacroError("Invalid mode")
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument('Stack.setDisplayMode("rainbow");', None)
    assert caught.value.message == "Invalid mode"


def test_stack_display_mode_on_non_composite_stack():
    imp = _make_8bit_stack([10, 20, 30])
    WindowManager.set_current_image(imp)

    # getDisplayMode returns empty string on non-composite stacks (Functions.java:5597-5600)
    logs = _run_macro('Stack.getDisplayMode(m); print("[" + m + "]");')
    assert logs == ["[]"]

    # setDisplayMode requires a composite image
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument('Stack.setDisplayMode("composite");', None)
    assert caught.value.message == "Composite image required"


# -- 4. Stack.setActiveChannels, getActiveChannels & toggleChannel -----------------------


def test_stack_active_channels_and_toggle_update_composite_rgb():
    imp = _make_composite_3ch(vals=(200, 150, 100), mode=composite_image.COMPOSITE)
    WindowManager.set_current_image(imp)

    # Initially all 3 channels active (padded to MAX_CHANNELS=8 with '0')
    logs = _run_macro("Stack.getActiveChannels(a0); print(a0);")
    assert logs == ["11100000"]

    # Set channels 1 and 3 active ("101") and verify RGB output drops green
    logs = _run_macro(
        'Stack.setActiveChannels("101");'
        "Stack.getActiveChannels(a1);"
        "print(a1);"
    )
    assert logs == ["10100000"]
    assert imp.active_channels[:3] == [True, False, True]
    px = int(imp._composite_rgb[0, 0])
    assert ((px >> 16) & 0xFF, (px >> 8) & 0xFF, px & 0xFF) == (200, 0, 100)

    # Toggle channel 2 ON -> back to (200, 150, 100)
    logs = _run_macro("Stack.toggleChannel(2); Stack.getActiveChannels(a2); print(a2);")
    assert logs == ["11100000"]
    px2 = int(imp._composite_rgb[0, 0])
    assert ((px2 >> 16) & 0xFF, (px2 >> 8) & 0xFF, px2 & 0xFF) == (200, 150, 100)

    # Toggle channel 1 OFF -> (0, 150, 100)
    logs = _run_macro("Stack.toggleChannel(1); Stack.getActiveChannels(a3); print(a3);")
    assert logs == ["01100000"]
    px3 = int(imp._composite_rgb[0, 0])
    assert ((px3 >> 16) & 0xFF, (px3 >> 8) & 0xFF, px3 & 0xFF) == (0, 150, 100)

    # toggleChannel from COLOR mode switches to COMPOSITE (all true) then flips channel 2
    logs = _run_macro(
        'Stack.setDisplayMode("color");'
        "Stack.toggleChannel(2);"
        "Stack.getDisplayMode(dm);"
        "Stack.getActiveChannels(a4);"
        "print(dm + ':' + a4);"
    )
    assert logs == ["composite:10100000"]

    # Invalid channel bounds
    for bad_ch in (0, 4):
        with pytest.raises(MacroError) as caught:
            Interpreter().run_with_argument(f"Stack.toggleChannel({bad_ch});", None)
        assert caught.value.message == f"Invalid channel: {bad_ch}"


def test_stack_active_channels_on_non_composite_stack():
    imp = _make_8bit_stack([10, 20, 30])
    WindowManager.set_current_image(imp)

    # ImagePlus.setActiveChannels is a silent no-op on non-composite images
    _run_macro('Stack.setActiveChannels("101");')

    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument("Stack.getActiveChannels(s);", None)
    assert caught.value.message == "Composite image required"

    with pytest.raises(MacroError) as caught2:
        Interpreter().run_with_argument("Stack.toggleChannel(1);", None)
    assert caught2.value.message == "Composite image required"


# -- 5. Stack.swap -----------------------------------------------------------------------


def test_stack_swap_slices_labels_and_bounds():
    imp = _make_8bit_stack([10, 20, 30, 40])
    imp.slice_labels = ["s1", "s2", "s3", "s4"]
    WindowManager.set_current_image(imp)
    assert imp.current_slice == 1

    # Swap two non-current slices (2 and 4)
    _run_macro("Stack.swap(2, 4);")
    assert [int(imp.plane(1, z, 1)[0, 0]) for z in range(1, 5)] == [10, 40, 30, 20]
    assert imp.slice_labels == ["s1", "s4", "s3", "s2"]

    # Swap involving the current slice (1 and 3)
    logs = _run_macro("Stack.swap(1, 3); print(getPixel(0, 0));")
    assert logs == ["30"]
    assert [int(imp.plane(1, z, 1)[0, 0]) for z in range(1, 5)] == [30, 40, 10, 20]
    assert imp.slice_labels == ["s3", "s4", "s1", "s2"]

    # Swapping a slice with itself is a no-op
    _run_macro("Stack.swap(2, 2);")
    assert [int(imp.plane(1, z, 1)[0, 0]) for z in range(1, 5)] == [30, 40, 10, 20]

    # Out-of-range arguments error
    for n1, n2 in ((0, 2), (1, 5), (5, 1), (-1, 2)):
        with pytest.raises(MacroError) as caught:
            Interpreter().run_with_argument(f"Stack.swap({n1}, {n2});", None)
        assert caught.value.message == "Argument out of range"


def test_stack_swap_on_composite_updates_rgb():
    imp = _make_composite_3ch(vals=(100, 200, 50), mode=composite_image.COMPOSITE)
    WindowManager.set_current_image(imp)
    _run_macro("Stack.swap(1, 2);")
    assert int(imp.plane(1, 1, 1)[0, 0]) == 200
    assert int(imp.plane(2, 1, 1)[0, 0]) == 100
    px = int(imp._composite_rgb[0, 0])
    assert ((px >> 16) & 0xFF, (px >> 8) & 0xFF, px & 0xFF) == (200, 100, 50)


# -- 6. Stack.getStatistics --------------------------------------------------------------


def _expected_stats(arr: np.ndarray) -> tuple[int, float, float, float, float]:
    flat = arr.astype(np.float64).ravel()
    n = int(flat.size)
    mean = float(flat.mean())
    vmin = float(flat.min())
    vmax = float(flat.max())
    std = float(math.sqrt(float(((flat - mean) ** 2).sum()) / (n - 1)))
    return n, mean, vmin, vmax, std


def test_stack_get_statistics_8bit_and_histogram():
    vol = np.stack([
        np.full((4, 4), 10, dtype=np.uint8),
        np.full((4, 4), 40, dtype=np.uint8),
        np.full((4, 4), 100, dtype=np.uint8),
    ], axis=0)
    imp = image_plus.ImagePlus("stats8.tif", vol, image_plus.GRAY8)
    WindowManager.set_current_image(imp)

    logs = _run_macro(
        "Stack.getStatistics(vc, mn, lo, hi, sd, hist);"
        "print(vc + '|' + d2s(mn, 9) + '|' + lo + '|' + hi + '|' + d2s(sd, 9));"
        "print(lengthOf(hist) + '|' + hist[10] + '|' + hist[40] + '|' + hist[100] + '|' + hist[0]);"
    )
    exp_n, exp_mean, exp_min, exp_max, exp_std = _expected_stats(vol)
    vc, mn, lo, hi, sd = (float(x) for x in logs[0].split("|"))
    assert vc == exp_n
    assert mn == pytest.approx(exp_mean, rel=1e-9)
    assert lo == exp_min
    assert hi == exp_max
    assert sd == pytest.approx(exp_std, rel=1e-9)
    assert logs[1] == "256|16|16|16|0"

    # Optional trailing arguments work down to 1 variable
    logs_short = _run_macro("Stack.getStatistics(vc1); Stack.getStatistics(vc2, m2); print(vc1 + ',' + m2);")
    assert logs_short == ["48,50"]


def test_stack_get_statistics_16bit():
    vol = np.stack([
        np.full((4, 4), 1000, dtype=np.uint16),
        np.full((4, 4), 2500, dtype=np.uint16),
        np.full((4, 4), 5500, dtype=np.uint16),
    ], axis=0)
    imp = image_plus.ImagePlus("stats16.tif", vol, image_plus.GRAY16)
    WindowManager.set_current_image(imp)

    logs = _run_macro(
        "Stack.getStatistics(vc, mn, lo, hi, sd);"
        "print(vc + '|' + d2s(mn, 9) + '|' + lo + '|' + hi + '|' + d2s(sd, 9));"
    )
    exp_n, exp_mean, exp_min, exp_max, exp_std = _expected_stats(vol)
    vc, mn, lo, hi, sd = (float(x) for x in logs[0].split("|"))
    assert vc == exp_n
    assert mn == pytest.approx(exp_mean, rel=1e-9)
    assert lo == exp_min
    assert hi == exp_max
    assert sd == pytest.approx(exp_std, rel=1e-9)


def test_stack_get_statistics_32bit():
    vol = np.stack([
        np.full((4, 4), -1.5, dtype=np.float32),
        np.full((4, 4), 2.5, dtype=np.float32),
        np.full((4, 4), 8.0, dtype=np.float32),
    ], axis=0)
    imp = image_plus.ImagePlus("stats32.tif", vol, image_plus.GRAY32)
    WindowManager.set_current_image(imp)

    logs = _run_macro(
        "Stack.getStatistics(vc, mn, lo, hi, sd);"
        "print(vc + '|' + d2s(mn, 9) + '|' + lo + '|' + hi + '|' + d2s(sd, 9));"
    )
    exp_n, exp_mean, exp_min, exp_max, exp_std = _expected_stats(vol)
    vc, mn, lo, hi, sd = (float(x) for x in logs[0].split("|"))
    assert vc == exp_n
    assert mn == pytest.approx(exp_mean, rel=1e-6)
    assert lo == pytest.approx(exp_min, rel=1e-6)
    assert hi == pytest.approx(exp_max, rel=1e-6)
    assert sd == pytest.approx(exp_std, rel=1e-6)
