"""Batch 34 B34-4 acceptance tests: FolderOpener, ListVirtualStack, Thresholder, HyperStackConverter, Animator."""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import (
    animator,
    calibration,
    composite_image,
    executer,
    folder_opener as fo_mod,
    generic_dialog as gd_mod,
    hyper_stack_converter,
    image_plus,
    image_processor,
    list_virtual_stack,
    macro,
    opener as opener_mod,
    overlay as overlay_mod,
    prefs,
    roi as roi_mod,
    thresholder,
    toolbar,
)
from pyfiji.ij1.file_saver import FileSaver
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, NO_THRESHOLD, ImagePlus
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


_THRESHOLDER_STATICS = (
    "_static_use_local",
    "_static_list_thresholds",
    "_static_create_stack",
    "_static_method",
    "_static_background",
    "_static_fill1",
    "_static_fill2",
    "_static_use_bw",
)


def _simple_measure(text, font=None):
    return len(text) * 8


@pytest.fixture(autouse=True)
def _clean_b34_state():
    saved_th = {name: getattr(thresholder, name) for name in _THRESHOLDER_STATICS}
    saved_fo = (fo_mod._static_sort_file_names, fo_mod._static_open_as_virtual_stack)
    saved_fg = toolbar.FOREGROUND_COLOR
    saved_bg = toolbar.BACKGROUND_COLOR
    saved_show = image_plus.show_listener
    saved_gd = gd_mod.show_listener
    saved_gd_measurer = gd_mod.measurer
    saved_gd_show = gd_mod.GenericDialog.show_dialog

    animator.reset()
    calibration.reset()
    list_virtual_stack.reset()
    fo_mod._static_sort_file_names = True
    fo_mod._static_open_as_virtual_stack = False
    gd_mod.measurer = lambda: _simple_measure
    prefs.reset()
    macro.reset()
    WindowManager.reset()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.waits.clear()
    IJ.beeps = 0

    yield

    gd_mod.GenericDialog.show_dialog = saved_gd_show
    gd_mod.measurer = saved_gd_measurer
    gd_mod.show_listener = saved_gd
    image_plus.show_listener = saved_show
    toolbar.FOREGROUND_COLOR = saved_fg
    toolbar.BACKGROUND_COLOR = saved_bg
    fo_mod._static_sort_file_names, fo_mod._static_open_as_virtual_stack = saved_fo
    for name, value in saved_th.items():
        setattr(thresholder, name, value)
    animator.reset()
    calibration.reset()
    list_virtual_stack.reset()
    prefs.reset()
    macro.reset()
    WindowManager.reset()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.waits.clear()
    IJ.beeps = 0


def _write_tiff(path, arr):
    imp = ImagePlus.from_array(path.name, arr)
    if arr.ndim == 3:
        assert FileSaver(imp).save_as_tiff_stack(str(path))
    else:
        assert FileSaver(imp).save_as_tiff(str(path))
    return path


def _cut_off_after(imp, limit: int) -> list[tuple[int, tuple[int, int, int]]]:
    seen: list[tuple[int, tuple[int, int, int]]] = []
    original = imp.set_slice

    def record(slice_no: int) -> None:
        seen.append((slice_no, imp.position))
        original(slice_no)
        if len(seen) >= limit:
            imp.animating = False

    imp.set_slice = record
    return seen


def _hyperstack(nc=2, nz=3, nt=4, w=6, h=6) -> ImagePlus:
    vol = np.arange(nt * nz * nc * h * w, dtype=np.uint8).reshape(nt, nz, nc, h, w)
    imp = ImagePlus("hs", vol, GRAY8)
    imp.open_as_hyperstack = True
    imp.win = object()
    return imp


# ---------------------------------------------------------------------------
# 1. FolderOpener: open_as_separate_images & per-slice Overlay merge
# ---------------------------------------------------------------------------

def test_folder_opener_open_as_separate_images_and_skip_multipage(tmp_path):
    # First file is a 2-slice TIFF so FileInfoVirtualStack expands it into 2 slice
    # entries; open_as_separate_images's `skip` suppresses the duplicate entry.
    _write_tiff(tmp_path / "img01.tif", np.full((2, 4, 4), 10, dtype=np.uint8))
    _write_tiff(tmp_path / "img02.tif", np.full((4, 4), 20, dtype=np.uint8))
    _write_tiff(tmp_path / "img03.tif", np.full((4, 4), 30, dtype=np.uint8))

    shown = []
    image_plus.show_listener = lambda imp, msg="": shown.append((imp.title, imp.stack_size()))

    def on_dialog(gd):
        gd.string_field[0].text = str(tmp_path)
        gd.checkbox[2].state = True  # Open as separate images

    gd_mod.show_listener = on_dialog
    fo_mod.FolderOpener().run("")

    assert shown == [("img01.tif", 2), ("img02.tif", 1), ("img03.tif", 1)]


def test_folder_opener_separate_images_max_separate_confirmation(tmp_path, monkeypatch):
    for idx in range(1, 4):
        _write_tiff(tmp_path / f"s{idx:02d}.tif", np.full((4, 4), idx, dtype=np.uint8))

    monkeypatch.setattr(fo_mod, "MAX_SEPARATE", 2)
    shown = []
    image_plus.show_listener = lambda imp, msg="": shown.append(imp.title)

    # Cancel confirmation when non-macro -> returns None and opens no windows.
    def on_dialog(gd):
        gd.string_field[0].text = str(tmp_path)
        gd.checkbox[2].state = True

    gd_mod.show_listener = on_dialog
    monkeypatch.setattr(IJ, "show_message_with_cancel", lambda title, msg: False)
    res = fo_mod.FolderOpener().run("")
    assert res is None
    assert shown == []

    # Confirm OK -> opens all 3 windows.
    monkeypatch.setattr(IJ, "show_message_with_cancel", lambda title, msg: True)
    fo_mod.FolderOpener().run("")
    assert shown == ["s01.tif", "s02.tif", "s03.tif"]

    # Macro mode bypasses confirmation even when > MAX_SEPARATE.
    shown.clear()
    called = []
    monkeypatch.setattr(IJ, "show_message_with_cancel", lambda title, msg: called.append(title) or False)
    IJ.set_macro_running(True)
    macro.set_options(f"dir=[{tmp_path}] open")
    try:
        fo_mod.FolderOpener().run("")
    finally:
        IJ.set_macro_running(False)
    assert called == []
    assert shown == ["s01.tif", "s02.tif", "s03.tif"]


def test_folder_opener_merges_per_slice_overlays_cloning_and_setting_position(tmp_path, monkeypatch):
    r0 = roi_mod.Roi(1, 1, 2, 2)
    r_fixed = roi_mod.Roi(2, 2, 2, 2)
    r_fixed.set_position(5)

    p1 = ImagePlus.from_array("a.tif", np.zeros((6, 6), dtype=np.uint8))
    ov1 = overlay_mod.Overlay()
    ov1.add(r0)
    p1.set_overlay(ov1)

    p2 = ImagePlus.from_array("b.tif", np.ones((6, 6), dtype=np.uint8))
    ov2 = overlay_mod.Overlay()
    ov2.add(r_fixed)
    p2.set_overlay(ov2)

    fo = fo_mod.FolderOpener()
    fo.directory = str(tmp_path) + "/"
    fo.directory_set = True
    fo.n_files = 2
    monkeypatch.setattr(fo_mod, "_listing", lambda _d: ["a.tif", "b.tif"])
    monkeypatch.setattr(fo, "_open", lambda name: p1 if name == "a.tif" else p2)

    image_plus.show_listener = lambda imp, msg="": None
    out = fo.run(str(tmp_path))

    assert isinstance(out.overlay, overlay_mod.Overlay)
    assert len(out.overlay) == 2
    # Source ROI at position 0 was cloned before repositioning.
    assert r0.position == 0
    assert out.overlay[0] is not r0
    assert out.overlay[0].position == 1
    assert out.overlay[1] is not r_fixed
    assert out.overlay[1].position == 5


def test_folder_opener_keeps_mixed_bit_depth_and_dicom_refusals(tmp_path, monkeypatch):
    p8 = ImagePlus.from_array("a.tif", np.zeros((4, 4), dtype=np.uint8))
    p16 = ImagePlus.from_array("b.tif", np.zeros((4, 4), dtype=np.uint16))

    fo_mixed = fo_mod.FolderOpener()
    fo_mixed.directory = str(tmp_path) + "/"
    fo_mixed.directory_set = True
    fo_mixed.n_files = 2
    monkeypatch.setattr(fo_mod, "_listing", lambda _d: ["a.tif", "b.tif"])
    monkeypatch.setattr(fo_mixed, "_open", lambda name: p8 if name == "a.tif" else p16)
    # B36-2 transcribed mixed bit-depth conversion in FolderOpener._read_planes.
    mixed_imp = fo_mixed.run(str(tmp_path))
    assert mixed_imp is not None
    assert mixed_imp.stack_size() == 2

    # B35-4 transcribed `DicomTools.sort`, so DICOM FolderOpener runs without refusing.
    dicom_imp = ImagePlus.from_array("d1.tif", np.zeros((4, 4), dtype=np.uint8))
    dicom_imp.info = "0002,0000 7FE0,0010 Pixel Data"
    fo_dcm = fo_mod.FolderOpener()
    fo_dcm.directory = str(tmp_path) + "/"
    fo_dcm.directory_set = True
    fo_dcm.sort_file_names = False
    monkeypatch.setattr(fo_mod, "_listing", lambda _d: ["d1.tif"])
    monkeypatch.setattr(fo_dcm, "_open", lambda _name: dicom_imp)
    fo_dcm.run(str(tmp_path))

    fo_dcm2 = fo_mod.FolderOpener()
    fo_dcm2.directory = str(tmp_path) + "/"
    fo_dcm2.directory_set = True
    fo_dcm2.sort_file_names = True
    monkeypatch.setattr(fo_dcm2, "_open", lambda _name: dicom_imp)
    fo_dcm2.run(str(tmp_path))


# ---------------------------------------------------------------------------
# 2. ListVirtualStack: open_url + full VirtualStack adapter & run()
# ---------------------------------------------------------------------------

def test_list_virtual_stack_open_url_reads_via_url_bytes_and_handles_errors(monkeypatch):
    monkeypatch.setattr(opener_mod, "url_bytes", lambda url: b"http://x/1.tif\nhttp://x/2.tif\n")
    assert list_virtual_stack.open_url("http://example.org/list.txt") == (
        "http://x/1.tif",
        "http://x/2.tif",
    )

    def boom(_url):
        raise OSError("404")

    monkeypatch.setattr(opener_mod, "url_bytes", boom)
    assert list_virtual_stack.open_url("http://example.org/missing.txt") is None
    assert any("Stack From List: <Error:" in line for line in IJ.logs)


def test_list_virtual_stack_run_resident_and_virtual_and_adapter_methods(tmp_path):
    p1 = _write_tiff(tmp_path / "p1.tif", np.full((4, 6), 10, dtype=np.uint8))
    p2 = _write_tiff(tmp_path / "p2.tif", np.full((8, 12), 20, dtype=np.uint16))
    p3 = _write_tiff(tmp_path / "p3.tif", np.full((4, 6), 30, dtype=np.uint8))
    missing = tmp_path / "missing.tif"
    list_file = tmp_path / "paths.txt"
    list_file.write_text(f"{p1}\n{p2}\n{p3}\n{missing}\n", encoding="utf-8")

    shown = []
    image_plus.show_listener = lambda imp, msg="": shown.append(imp)

    # 1. Resident stack (virtual=False)
    def pick_resident(gd):
        gd.checkbox[0].state = False
        gd.was_canceled = False

    gd_mod.GenericDialog.show_dialog = pick_resident
    lvs1 = list_virtual_stack.ListVirtualStack()
    lvs1.run(str(list_file))
    assert len(shown) == 1
    res = shown[0]
    assert res.planes.is_virtual() is False
    assert (res.width, res.height, res.stack_size()) == (6, 4, 4)
    assert int(res.plane(1, 1, 1)[0, 0]) == 10
    assert int(res.plane(1, 3, 1)[0, 0]) == 30
    assert int(res.plane(1, 4, 1)[0, 0]) == 0  # missing file falls back to zero plane
    assert list_virtual_stack.ListVirtualStack.virtual is False

    # 2. Virtual stack (virtual=True) + static persistence + delete_slice + reduce
    shown.clear()

    def pick_virtual(gd):
        gd.checkbox[0].state = True
        gd.was_canceled = False

    gd_mod.GenericDialog.show_dialog = pick_virtual
    lvs2 = list_virtual_stack.ListVirtualStack()
    lvs2.run(str(list_file))
    assert len(shown) == 1
    vimp = shown[0]
    assert vimp.planes.is_virtual() is True
    assert list_virtual_stack.ListVirtualStack.virtual is True
    assert (lvs2.get_width(), lvs2.get_height(), lvs2.get_size()) == (6, 4, 4)
    assert lvs2.get_slice_label(1).startswith("p1.tif")
    assert lvs2.get_processor(3).pixels[0, 0] == 30

    lvs2.delete_slice(2)
    assert lvs2.get_size() == 3
    assert lvs2.get_processor(2).pixels[0, 0] == 30

    WindowManager.set_current_image(vimp)
    lvs2.reduce(2)
    assert lvs2.get_size() == 1
    assert vimp.current_slice == 1


# ---------------------------------------------------------------------------
# 3. Thresholder: legacy Make Binary dialog, RGB mask update, item_state_changed
# ---------------------------------------------------------------------------

def test_thresholder_legacy_make_binary_dialog_and_toolbar_colors():
    arr = np.array([[10, 100], [200, 50]], dtype=np.uint8)
    imp = ImagePlus.from_array("single.tif", arr.copy())
    imp.set_threshold(80, 255, image_processor.NO_LUT_UPDATE)
    WindowManager.set_current_image(imp)

    # Cancel unlocks and keeps pixels intact (clicked path: IJ.macro_running() is False).
    def cancel_dialog(gd):
        assert gd.title == "Make Binary"
        gd.was_canceled = True

    gd_mod.GenericDialog.show_dialog = cancel_dialog
    thresholder.Thresholder().run("")
    assert not imp.locked
    assert np.array_equal(imp.plane(), arr)

    # Use black foreground, white background=True; fill1=True, fill2=False.
    def pick_bw(gd):
        gd.checkbox[0].state = True   # fill1
        gd.checkbox[1].state = False  # fill2
        gd.checkbox[2].state = True   # use_bw -> fg=0, bg=255
        gd.was_canceled = False

    gd_mod.GenericDialog.show_dialog = pick_bw
    thresholder.Thresholder().run("")
    assert thresholder._static_use_bw is True
    assert np.array_equal(imp.plane(), np.array([[10, 0], [0, 50]], dtype=np.uint8))

    # Use toolbar colors when use_bw=False.
    imp2 = ImagePlus.from_array("single2.tif", arr.copy())
    imp2.set_threshold(80, 255, image_processor.NO_LUT_UPDATE)
    WindowManager.set_current_image(imp2)
    toolbar.set_foreground_color((255, 255, 255))
    toolbar.set_background_color((0, 0, 0))

    def pick_toolbar(gd):
        gd.checkbox[0].state = True
        gd.checkbox[1].state = True
        gd.checkbox[2].state = False
        gd.was_canceled = False

    gd_mod.GenericDialog.show_dialog = pick_toolbar
    thresholder.Thresholder().run("")
    assert thresholder._static_use_bw is False
    assert np.array_equal(imp2.plane(), np.array([[0, 255], [255, 0]], dtype=np.uint8))


def test_thresholder_update_color_thresholded_image_with_and_without_properties():
    orig_rgb = np.full((4, 4), 0xFF112233, dtype=np.uint32)
    orig_imp = ImagePlus("orig", orig_rgb, COLOR_RGB)
    disp_rgb = np.full((4, 4), 0xFFFF0000, dtype=np.uint32)
    imp = ImagePlus("color_thr", disp_rgb, COLOR_RGB)
    mask_arr = np.array(
        [[0, 255, 0, 255], [255, 0, 255, 0], [0, 0, 255, 255], [255, 255, 0, 0]],
        dtype=np.uint8,
    )
    imp.set_property("Mask", Plane(mask_arr, GRAY8))
    imp.set_property("OriginalImage", orig_imp)
    WindowManager.set_current_image(imp)

    executer.run("Convert to Mask")
    assert imp.bit_depth() == 8
    assert imp.min_threshold == 255.0 and imp.max_threshold == 255.0
    assert np.array_equal(imp.plane(), mask_arr)

    # Without Mask property, falls back to convert_to_byte and auto-thresholds.
    rgb_plain = ImagePlus("plain_rgb", orig_rgb, COLOR_RGB)
    WindowManager.set_current_image(rgb_plain)
    executer.run("Convert to Mask")
    assert rgb_plain.bit_depth() == 8


def test_thresholder_item_state_changed_updates_threshold_and_guards_none():
    th = thresholder.Thresholder()
    th.imp = None
    th.item_state_changed(0, "Otsu")  # no-op when imp is None

    s = np.full((2, 8, 8), 20, dtype=np.uint8)
    s[:, :4, :4] = 200
    imp = ImagePlus.from_array("stack.tif", s)

    seen_thresholds = []

    def on_dialog(gd):
        choices = gd.get_choices()
        assert len(choices) == 2
        assert choices[0].item_listener is not None
        assert choices[1].item_listener is not None
        choices[0].selected = choices[0].items.index("Otsu")
        choices[0].item_listener()
        seen_thresholds.append((th.method, imp.min_threshold, imp.max_threshold))
        choices[1].selected = choices[1].items.index("Dark")
        choices[1].item_listener()
        seen_thresholds.append((th.background, imp.min_threshold, imp.max_threshold))
        gd.was_canceled = True

    gd_mod.GenericDialog.show_dialog = on_dialog
    th.convert_stack(imp)
    assert seen_thresholds[0][0] == "Otsu"
    assert seen_thresholds[0][1] != NO_THRESHOLD
    assert seen_thresholds[1][0] == "Dark"
    assert seen_thresholds[1][1] != NO_THRESHOLD


# ---------------------------------------------------------------------------
# 4. HyperStackConverter: new_hyper_stack invokes HyperStackMaker
# ---------------------------------------------------------------------------

def test_hyperstack_converter_new_invokes_hyperstack_maker():
    shown = []
    image_plus.show_listener = lambda imp, msg="": shown.append(imp)
    macro.set_options("name=Made create=8-bit display=Color width=16 height=12 channels=2 slices=3 frames=2")
    hyper_stack_converter.HyperStackConverter().run("new")
    assert len(shown) == 1
    out = shown[0]
    assert out.title == "Made"
    assert out.dimensions()[:5] == (16, 12, 2, 3, 2)


# ---------------------------------------------------------------------------
# 5. Animator: all 6 isDisplayedHyperStack() branches, _hyperstack_fog retired
# ---------------------------------------------------------------------------

def test_animator_retires_hyperstack_fog_and_respects_open_as_hyperstack():
    assert not hasattr(animator, "_hyperstack_fog")

    # Multi-axis image opened WITHOUT open_as_hyperstack takes plain-stack branch!
    vol = np.arange(2 * 3 * 4 * 4 * 4, dtype=np.uint8).reshape(4, 3, 2, 4, 4)
    plain_view = ImagePlus("plain_view", vol, GRAY8)
    plain_view.open_as_hyperstack = False
    plain_view.win = object()
    WindowManager.set_current_image(plain_view)
    executer.run("Next Slice [>]")
    assert plain_view.current_slice == 2


def test_animator_hyperstack_start_animation_frames_and_slices_and_loop():
    prefs._file["fps"] = "1000.0"
    animator.reset()

    # 2x3x4 hyperstack -> frames > 1 loop animates t with bounce on cal.loop=True
    hs_t = _hyperstack(nc=2, nz=3, nt=4)
    hs_t.calibration.loop = True
    WindowManager.set_current_image(hs_t)
    seen_t = _cut_off_after(hs_t, 5)
    animator.Animator().run("start")
    assert [pos for _, pos in seen_t] == [
        (1, 1, 2),
        (1, 1, 3),
        (1, 1, 4),
        (1, 1, 3),
        (1, 1, 2),
    ]

    # 2x3x1 hyperstack -> frames == 1, slices > 1 loop animates z
    hs_z = _hyperstack(nc=2, nz=3, nt=1)
    WindowManager.set_current_image(hs_z)
    seen_z = _cut_off_after(hs_z, 4)
    animator.Animator().run("start")
    assert [pos for _, pos in seen_z] == [
        (1, 2, 1),
        (1, 3, 1),
        (1, 1, 1),
        (1, 2, 1),
    ]


def test_animator_hyperstack_do_options_next_previous_change_and_set_slice():
    prefs._file["fps"] = "1000.0"
    animator.reset()
    hs = _hyperstack(nc=2, nz=3, nt=4)
    WindowManager.set_current_image(hs)

    # doOptions omits First/Last Frame fields for displayed hyperstack.
    seen_dialogs = []

    def on_options(gd):
        seen_dialogs.append(gd)
        gd.checkbox[0].state = True   # loop
        gd.checkbox[1].state = False  # don't start animation loop

    gd_mod.show_listener = on_options
    executer.run("Animation Options...")
    assert len(seen_dialogs[0].number_field) == 1
    assert hs.calibration.loop is True
    assert (animator._first_frame, animator._last_frame) == (1, 4)

    # nextSlice / previousSlice step c first when channels > 1
    executer.run("Next Slice [>]")
    assert hs.position == (2, 1, 1)
    executer.run("Next Slice [>]")
    assert hs.position == (2, 1, 1)  # clamped
    executer.run("Previous Slice [<]")
    assert hs.position == (1, 1, 1)
    executer.run("Previous Slice [<]")
    assert hs.position == (1, 1, 1)  # clamped

    # changeSlice with reverseNextPreviousOrder steps t when idle, z when animating t
    prefs._file["prefs.options2"] = str(1 << 5)
    executer.run("Next Slice [>]")
    assert hs.position == (1, 1, 2)
    executer.run("Previous Slice [<]")
    assert hs.position == (1, 1, 1)

    hs.set_animate(True)
    executer.run("Next Slice [>]")
    assert hs.position == (1, 2, 1)
    hs.set_animate(False)

    # Single-axis displayed hyperstack (2x1x1) stops animation under changeSlice
    hs_c = _hyperstack(nc=2, nz=1, nt=1)
    WindowManager.set_current_image(hs_c)
    hs_c.set_animate(True)
    executer.run("Next Slice [>]")
    assert hs_c.get_animate() is False

    # setSlice opens "Set Position" dialog (Channel, Slice, Frame)
    WindowManager.set_current_image(hs)

    def on_set_pos(gd):
        assert gd.title == "Set Position"
        gd.number_field[0].text = "2"
        gd.number_field[1].text = "3"
        gd.number_field[2].text = "4"
        gd.was_canceled = False

    gd_mod.GenericDialog.show_dialog = on_set_pos
    executer.run("Set Slice...")
    assert hs.position == (2, 3, 4)
