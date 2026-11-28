"""Tests for B25-3: `Opener.openZip` ROI sets and `Opener.openImage(path, n)` / `IJ.open(path, n)` single-slice TIFF."""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import textwrap
import zipfile

import numpy as np
import pytest
import tifffile

from pyfiji.ij1 import image_plus, interpreter, macro, opener
from pyfiji.ij1 import roi_manager as rm_module
from pyfiji.ij1.file_saver import FileSaver
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.window_manager import WindowManager


def _make_roi_set_zip(tmp_path: pathlib.Path, filename: str = "RoiSet.zip") -> pathlib.Path:
    """Create a valid RoiSet.zip containing two rectangle ROIs via RoiManager."""
    rm = rm_module.get_roi_manager()
    imp = ImagePlus("seed", ArrayPlanes(np.zeros((20, 20), dtype=np.uint8)))
    WindowManager.set_temp_current_image(imp)
    rm.add_roi(Roi(1, 2, 4, 5))
    rm.rename_at(0, "rect_a")
    rm.add_roi(Roi(6, 7, 8, 9))
    rm.rename_at(1, "rect_b")
    zip_path = tmp_path / filename
    assert rm.run_command("save", str(zip_path))
    rm.reset()
    rm_module.reset_statics()
    WindowManager.set_temp_current_image(None)
    return zip_path


def _make_calibrated_stack_tiff(tmp_path: pathlib.Path, filename: str = "stack.tif") -> pathlib.Path:
    """Create a 4-slice uint16 calibrated TIFF stack with distinct pixel values per slice."""
    arr = np.stack([np.full((6, 8), (i + 1) * 100, dtype=np.uint16) for i in range(4)])
    imp = ImagePlus(filename, ArrayPlanes(arr))
    imp.calibration.pixel_width = 0.25
    imp.calibration.pixel_height = 0.25
    imp.calibration.pixel_depth = 1.5
    imp.calibration.unit = "um"
    imp.set_display_range(50.0, 500.0)
    path = tmp_path / filename
    assert FileSaver(imp).save_as_tiff_stack(str(path))
    return path


@pytest.fixture(autouse=True)
def _clean_ij_state():
    IJ.logs.clear()
    IJ._macro_running = False
    macro.reset()
    rm_module.reset_statics()
    WindowManager.set_temp_current_image(None)
    yield
    IJ.logs.clear()
    IJ._macro_running = False
    macro.reset()
    rm_module.reset_statics()
    WindowManager.set_temp_current_image(None)


def test_open_zip_roi_set_loads_into_roi_manager(tmp_path):
    zip_path = _make_roi_set_zip(tmp_path)

    res = opener.open_zip(zip_path)
    assert res is None
    rm = rm_module.get_instance()
    assert rm is not None
    assert rm.get_count() == 2
    assert rm.get_name(0) == "rect_a"
    assert rm.get_name(1) == "rect_b"
    assert rm.rois[0].bounds_rect() == (1, 2, 4, 5)
    assert rm.rois[1].bounds_rect() == (6, 7, 8, 9)


def test_open_image_and_ij_open_roi_set(tmp_path, monkeypatch):
    zip_path = _make_roi_set_zip(tmp_path)
    monkeypatch.setattr(image_plus, "show_listener", lambda imp: "win")

    assert opener.open_image(zip_path) is None
    rm = rm_module.get_instance()
    assert rm is not None
    assert rm.get_count() == 2

    rm_module.reset_statics()
    macro.reset()
    IJ.open(zip_path)
    rm2 = rm_module.get_instance()
    assert rm2 is not None
    assert rm2.get_count() == 2
    assert rm2.get_name(0) == "rect_a"


def test_open_zip_roi_set_silent_mode_skips_macro(tmp_path):
    zip_path = _make_roi_set_zip(tmp_path)

    assert opener.open_zip(zip_path, silent_mode=True) is None
    assert rm_module.get_instance() is None
    assert IJ.logs == []


def test_macro_open_roi_set_normal_and_batch_mode(tmp_path, monkeypatch):
    zip_path = _make_roi_set_zip(tmp_path)
    zip_arg = str(zip_path).replace("\\", "/")

    # Normal (non-batch) macro mode loads into RoiManager.
    monkeypatch.setattr(image_plus, "show_listener", lambda imp: "win")
    interpreter.Interpreter().run(f'open("{zip_arg}");')
    rm = rm_module.get_instance()
    assert rm is not None
    assert rm.get_count() == 2
    assert rm.get_name(1) == "rect_b"

    # Batch-mode macro with no RoiManager logs the IJ1 hint instead of opening.
    rm_module.reset_statics()
    macro.reset()
    IJ.logs.clear()
    interpreter.Interpreter().run(f'setBatchMode(true);\nopen("{zip_arg}");')
    assert rm_module.get_instance() is None
    assert any(
        'Use roiManager("Open", path) instead of open(path)\nto open ROI sets in batch mode macros.'
        in line
        for line in IJ.logs
    )


def test_macro_open_roi_set_batch_mode_with_existing_roi_manager(tmp_path):
    zip_path = _make_roi_set_zip(tmp_path)
    zip_arg = str(zip_path).replace("\\", "/")
    IJ.logs.clear()

    script = f"""
    setBatchMode(true);
    roiManager("reset");
    open("{zip_arg}");
    """
    interpreter.Interpreter().run(script)
    rm = rm_module.get_instance()
    assert rm is not None
    assert rm.get_count() == 2
    assert not any("Use roiManager" in line for line in IJ.logs)


@pytest.mark.parametrize("slice_n", [1, 2, 3, 4])
def test_open_image_and_ij_open_single_slice_tiff(tmp_path, slice_n):
    path = _make_calibrated_stack_tiff(tmp_path)

    imp = opener.open_image(path, slice_n)
    assert imp is not None
    assert imp.title == "stack.tif"
    assert imp.stack_size() == 1
    assert imp.dimensions() == (8, 6, 1, 1, 1)
    plane = imp.planes.plane(0, 0, 0)
    assert plane.shape == (6, 8)
    assert int(plane[0, 0]) == slice_n * 100
    assert imp.calibration.unit == "µm"
    assert imp.calibration.pixel_width == pytest.approx(0.25)
    assert imp.calibration.pixel_height == pytest.approx(0.25)
    assert imp.calibration.pixel_depth == pytest.approx(1.5)
    assert imp.display_range() == pytest.approx((50.0, 500.0))

    imp_ij = IJ.open_image(str(path), slice_n)
    assert imp_ij is not None
    assert imp_ij.stack_size() == 1
    assert int(imp_ij.planes.plane(0, 0, 0)[0, 0]) == slice_n * 100


def test_open_image_n_accepts_multipage_foreign_tiff(tmp_path):
    path = tmp_path / "foreign.tif"
    pages = [np.full((4, 5), val, dtype=np.uint8) for val in (11, 22, 33)]
    with tifffile.TiffWriter(path) as tw:
        for p in pages:
            tw.write(p)

    for idx, expected in enumerate((11, 22, 33), start=1):
        imp = opener.open_image(path, idx)
        assert imp is not None
        assert imp.stack_size() == 1
        assert int(imp.planes.plane(0, 0, 0)[0, 0]) == expected


def test_ij_open_and_macro_open_single_slice_tiff(tmp_path, monkeypatch):
    path = _make_calibrated_stack_tiff(tmp_path)
    path_arg = str(path).replace("\\", "/")

    # IJ.open(path, n) displays via imp.show(); verify under batch mode / show_listener.
    shown: list[ImagePlus] = []
    monkeypatch.setattr(image_plus, "show_listener", lambda imp: (shown.append(imp), "win")[1])
    IJ.open(path, 3)
    assert len(shown) == 1
    assert shown[0].stack_size() == 1
    assert int(shown[0].planes.plane(0, 0, 0)[0, 0]) == 300

    # Macro open(path, n) in batch mode activates the single-slice image.
    macro.reset()
    WindowManager.set_temp_current_image(None)
    script = f"""
    setBatchMode(true);
    open("{path_arg}", 2);
    w = getWidth();
    h = getHeight();
    v = getPixel(0, 0);
    t = getTitle();
    print(t + ":" + w + "," + h + "," + v);
    """
    IJ.logs.clear()
    interpreter.Interpreter().run(script)
    assert any("stack.tif:8,6,200" in line for line in IJ.logs)


@pytest.mark.parametrize("bad_n", [0, -1, 5])
def test_open_image_n_out_of_range_raises_and_macro_errors(tmp_path, bad_n):
    path = _make_calibrated_stack_tiff(tmp_path)
    path_arg = str(path).replace("\\", "/")

    with pytest.raises(ValueError, match="N out of 1-4 range"):
        opener.open_image(path, bad_n)
    with pytest.raises(ValueError, match="N out of 1-4 range"):
        IJ.open_image(str(path), bad_n)

    interp = interpreter.Interpreter()
    interp.ignoreErrors = True
    interp.run(f'setBatchMode(true);\nopen("{path_arg}", {bad_n});')
    assert interp.errorMessage is not None
    assert "N out of 1-4 range" in interp.errorMessage


def test_open_image_n_requires_tiff(tmp_path):
    not_tif = tmp_path / "plain.txt"
    not_tif.write_text("hello", encoding="utf-8")

    with pytest.raises(ValueError, match="Opener: TIFF file required"):
        opener.open_image(not_tif, 1)

    zip_path = tmp_path / "empty.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("a.roi", b"Iout")
    with pytest.raises(ValueError, match="Opener: TIFF file required"):
        IJ.open_image(str(zip_path), 1)


def test_display_free_invariant_no_pyside6(tmp_path):
    zip_path = _make_roi_set_zip(tmp_path)
    tif_path = _make_calibrated_stack_tiff(tmp_path)
    src_root = pathlib.Path(__file__).resolve().parent.parent / "src"

    code = textwrap.dedent(f"""
        import sys
        from pyfiji.ij1 import opener, roi_manager, interpreter, macro
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.window_manager import WindowManager

        assert "PySide6" not in sys.modules
        opener.open_zip({str(zip_path)!r})
        assert roi_manager.get_instance().get_count() == 2
        roi_manager.reset_statics()
        macro.reset()

        imp = opener.open_image({str(tif_path)!r}, 3)
        assert imp.stack_size() == 1
        assert int(imp.planes.plane(0, 0, 0)[0, 0]) == 300

        imp2 = IJ.open_image({str(tif_path)!r}, 4)
        assert int(imp2.planes.plane(0, 0, 0)[0, 0]) == 400

        p = {str(tif_path).replace(os.sep, "/")!r}
        IJ.logs.clear()
        interpreter.Interpreter().run(f'setBatchMode(true);\\nopen("{{p}}", 1);\\nprint(getPixel(0, 0));')
        assert any("100" in line for line in IJ.logs)
        assert "PySide6" not in sys.modules, "PySide6 was imported in display-free path"
    """)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(src_root)
    proc = subprocess.run(
        [sys.executable, "-c", code],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stderr:\n{proc.stderr}\nstdout:\n{proc.stdout}"
