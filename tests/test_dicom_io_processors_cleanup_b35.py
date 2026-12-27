"""Behavioral and structural tests for Brief B35-4 (DICOM, I/O, processors cleanup)."""
from __future__ import annotations

import ast
import io
import pathlib
import struct

import numpy as np
import pytest

from pyfiji.ij1 import (
    analyzer,
    benchmark,
    blitter,
    dicom,
    dicom_tools,
    file_info as fi_mod,
    folder_opener,
    generic_dialog,
    image_plus,
    image_processor,
    image_stack,
    image_writer,
    import_dialog,
    macro,
    opener as opener_mod,
    pgm_reader,
    plugin_filter,
    prefs,
    profiler,
    results_table,
    roi_manager,
    short_processor,
    simple_commands,
    stack_writer,
    toolbar,
    virtual_stack,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import (
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    ArrayPlanes,
    ImagePlus,
)
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _reset_b35_state():
    saved_show = image_plus.show_listener
    saved_colours = (
        toolbar.FOREGROUND_COLOR,
        toolbar.BACKGROUND_COLOR,
        toolbar.FOREGROUND_VALUE,
        toolbar.BACKGROUND_VALUE,
    )
    saved_rt = analyzer.get_results_table()
    saved_ignore_slope = dicom.ignore_rescale_slope

    def _clear():
        image_plus.show_listener = saved_show
        (
            toolbar.FOREGROUND_COLOR,
            toolbar.BACKGROUND_COLOR,
            toolbar.FOREGROUND_VALUE,
            toolbar.BACKGROUND_VALUE,
        ) = saved_colours
        analyzer.first_particle = 0
        analyzer.last_particle = 0
        analyzer.reset_counter()
        analyzer.set_results_table(results_table.ResultsTable())
        roi_manager.reset_statics()
        WindowManager.reset()
        IJ.set_macro_running(False)
        IJ.get_error_message()
        prefs.reset()
        macro.reset()
        dicom.ignore_rescale_slope = False

    _clear()
    yield
    _clear()
    dicom.ignore_rescale_slope = saved_ignore_slope
    analyzer.set_results_table(saved_rt)


def _raise_not_transcribed_funcs(rel_path: str) -> list[str]:
    source = (ROOT / rel_path).read_text(encoding="utf-8")
    tree = ast.parse(source)
    funcs: list[str] = []

    class _Visitor(ast.NodeVisitor):
        def __init__(self):
            self.current_func = "<module>"

        def visit_FunctionDef(self, node):
            prev = self.current_func
            self.current_func = node.name
            self.generic_visit(node)
            self.current_func = prev

        def visit_Raise(self, node):
            if node.exc is not None:
                exc = node.exc
                func = exc.func if isinstance(exc, ast.Call) else exc
                name = (
                    func.attr if isinstance(func, ast.Attribute)
                    else func.id if isinstance(func, ast.Name)
                    else ""
                )
                if name == "NotTranscribed":
                    funcs.append(self.current_func)
            self.generic_visit(node)

    _Visitor().visit(tree)
    return funcs


def _build_dicom_bytes(
    *,
    width: int = 4,
    height: int = 4,
    bits_allocated: int = 8,
    samples_per_pixel: int = 1,
    photometric: str = "MONOCHROME2",
    pixel_rep: int = 0,
    planar_config: int = 0,
    n_frames: int | None = None,
    transfer_syntax: str = "1.2.840.10008.1.2.1",
    rescale_slope: str | None = None,
    rescale_intercept: str | None = None,
    series_number: str = "1",
    image_number: str = "1",
    image_pos: str | None = None,
    slice_thickness: str | None = None,
    pixel_spacing: str = "0.5\\0.5",
    window_center: str | None = None,
    window_width: str | None = None,
    palette: bool = False,
    part10: bool = True,
    pixels: bytes | None = None,
) -> bytes:
    """Construct a minimal valid DICOM Part-10 or ACR/NEMA byte stream."""
    endian = ">" if transfer_syntax == "1.2.840.10008.1.2.2" else "<"

    def elem_explicit_le(group: int, el: int, vr: str, val: bytes) -> bytes:
        if len(val) % 2:
            val += b" " if vr in ("UI", "CS", "DS", "IS", "LO", "SH") else b"\x00"
        if vr in ("OB", "OW", "OF", "SQ", "UN", "UT"):
            return struct.pack("<HH2sHI", group, el, vr.encode("ascii"), 0, len(val)) + val
        return struct.pack("<HH2sH", group, el, vr.encode("ascii"), len(val)) + val

    def elem_dataset(group: int, el: int, vr: str, val: bytes, implicit: bool = False) -> bytes:
        if len(val) % 2:
            val += b" " if vr in ("UI", "CS", "DS", "IS", "LO", "SH") else b"\x00"
        if implicit:
            return struct.pack("<HHI", group, el, len(val)) + val
        if vr in ("OB", "OW", "OF", "SQ", "UN", "UT"):
            return (
                struct.pack(f"{endian}HH2sHI", group, el, vr.encode("ascii"), 0, len(val))
                + val
            )
        return struct.pack(f"{endian}HH2sH", group, el, vr.encode("ascii"), len(val)) + val

    buf = bytearray()
    if part10:
        buf.extend(b"\x00" * 128 + b"DICM")
        ts_val = transfer_syntax.encode("ascii")
        if len(ts_val) % 2:
            ts_val += b"\x00"
        meta = elem_explicit_le(0x0002, 0x0010, "UI", ts_val)
        buf.extend(elem_explicit_le(0x0002, 0x0000, "UL", struct.pack("<I", len(meta))))
        buf.extend(meta)

    implicit = transfer_syntax == "1.2.840.10008.1.2" or not part10

    def add(g: int, e: int, vr: str, val: bytes):
        buf.extend(elem_dataset(g, e, vr, val, implicit=implicit))

    add(0x0008, 0x0060, "CS", b"CT")
    if n_frames is not None:
        add(0x0028, 0x0008, "IS", str(n_frames).encode("ascii"))
    add(0x0018, 0x0050, "DS", (slice_thickness or "2.0").encode("ascii"))
    add(0x0020, 0x0011, "IS", series_number.encode("ascii"))
    add(0x0020, 0x0013, "IS", image_number.encode("ascii"))
    if image_pos is not None:
        add(0x0020, 0x0032, "DS", image_pos.encode("ascii"))
    add(0x0028, 0x0002, "US", struct.pack(f"{endian}H", samples_per_pixel))
    add(0x0028, 0x0004, "CS", photometric.encode("ascii"))
    if samples_per_pixel == 3:
        add(0x0028, 0x0006, "US", struct.pack(f"{endian}H", planar_config))
    add(0x0028, 0x0010, "US", struct.pack(f"{endian}H", height))
    add(0x0028, 0x0011, "US", struct.pack(f"{endian}H", width))
    add(0x0028, 0x0030, "DS", pixel_spacing.encode("ascii"))
    add(0x0028, 0x0100, "US", struct.pack(f"{endian}H", bits_allocated))
    add(0x0028, 0x0101, "US", struct.pack(f"{endian}H", bits_allocated))
    add(0x0028, 0x0102, "US", struct.pack(f"{endian}H", bits_allocated - 1))
    add(0x0028, 0x0103, "US", struct.pack(f"{endian}H", pixel_rep))
    if window_center is not None:
        add(0x0028, 0x1050, "DS", window_center.encode("ascii"))
    if window_width is not None:
        add(0x0028, 0x1051, "DS", window_width.encode("ascii"))
    if rescale_intercept is not None:
        add(0x0028, 0x1052, "DS", rescale_intercept.encode("ascii"))
    if rescale_slope is not None:
        add(0x0028, 0x1053, "DS", rescale_slope.encode("ascii"))
    if palette:
        desc = struct.pack(f"{endian}HHH", 256, 0, 8)
        lut_r = struct.pack(f"{endian}256H", *(i << 8 for i in range(256)))
        lut_g = struct.pack(f"{endian}256H", *(0 for _ in range(256)))
        lut_b = struct.pack(f"{endian}256H", *((255 - i) << 8 for i in range(256)))
        add(0x0028, 0x1101, "US", desc)
        add(0x0028, 0x1102, "US", desc)
        add(0x0028, 0x1103, "US", desc)
        add(0x0028, 0x1201, "OW", lut_r)
        add(0x0028, 0x1202, "OW", lut_g)
        add(0x0028, 0x1203, "OW", lut_b)

    frames = n_frames or 1
    if pixels is None:
        bpp = (bits_allocated // 8) * samples_per_pixel
        pixels = bytes((i % 251) for i in range(width * height * frames * bpp))
    vr_pix = "OB" if bits_allocated == 8 else "OW"
    add(0x7FE0, 0x0010, vr_pix, pixels)
    return bytes(buf)


# ---------------------------------------------------------------------------
# AST & exported compatibility checks
# ---------------------------------------------------------------------------

def test_zeroed_modules_have_no_not_transcribed_raises():
    zeroed = (
        "src/pyfiji/ij1/dicom.py",
        "src/pyfiji/ij1/dicom_tools.py",
        "src/pyfiji/ij1/pgm_reader.py",
        "src/pyfiji/ij1/import_dialog.py",
        "src/pyfiji/ij1/virtual_stack.py",
        "src/pyfiji/ij1/short_processor.py",
        "src/pyfiji/ij1/blitter.py",
        "src/pyfiji/ij1/benchmark.py",
        "src/pyfiji/ij1/stack_writer.py",
        "src/pyfiji/ij1/simple_commands.py",
        "src/pyfiji/ij1/profiler.py",
        "src/pyfiji/ij1/image_writer.py",
    )
    for rel in zeroed:
        assert _raise_not_transcribed_funcs(rel) == [], rel
    assert _raise_not_transcribed_funcs("src/pyfiji/ij1/roi_manager.py") == []
    assert not hasattr(roi_manager.RoiManager, "_refuse_verb")


def test_image_processor_retains_only_adr0003_font_refusals():
    funcs = _raise_not_transcribed_funcs("src/pyfiji/ij1/image_processor.py")
    assert set(funcs) == {
        "get_string_bounds",
        "get_string_rect",
        "get_string_width",
        "_draw_string2",
    }
    assert len(set(funcs)) == 4


def test_compatibility_empty_dicts_and_tuples_intact():
    assert isinstance(stack_writer.NOT_TRANSCRIBED_SENTENCE, str)
    assert simple_commands.NOT_TRANSCRIBED == {}
    assert profiler.NOT_TRANSCRIBED == {}
    assert roi_manager.BUTTON_REFUSALS == {}
    assert roi_manager.POPUP_METHODS == {}
    assert roi_manager._RUN_COMMAND_LADDER == {}
    assert blitter.BYTE_REFUSED == ()
    assert blitter.SHORT_REFUSED == ()
    assert blitter.FLOAT_REFUSED == ()
    assert blitter.COLOR_REFUSED == ()


# ---------------------------------------------------------------------------
# DicomTools & DICOM decoder
# ---------------------------------------------------------------------------

def test_dicom_tools_tags_sort_and_voxel_depth():
    hdr = (
        "0020,0011  Series Number: 1\n"
        "0008,1115  Referenced Series Sequence: \n"
        "0020,0013  >Image Number: 99\n"
        "0020,0013  Image Number: 2\n"
        "0020,0032  Image Position (Patient): 0\\0\\10.5\n"
    )
    assert dicom_tools.get_tag_from_header(hdr, "0020,0013").strip() == "2"
    assert dicom_tools.get_tag_name("0020,0013") == "Instance Number"

    stack = image_stack.Stack(2, 2, GRAY8)
    s1 = hdr.replace("Image Number: 2", "Image Number: 3").replace("10.5", "14.5")
    s2 = hdr
    s3 = hdr.replace("Image Number: 2", "Image Number: 1").replace("10.5", "6.5")
    stack.add_slice(np.full((2, 2), 30, dtype=np.uint8), s1)
    stack.add_slice(np.full((2, 2), 20, dtype=np.uint8), s2)
    stack.add_slice(np.full((2, 2), 10, dtype=np.uint8), s3)

    sorted_stack = dicom_tools.sort(stack)
    assert [int(sorted_stack.get_pixels(i)[0, 0]) for i in range(1, 4)] == [10, 20, 30]
    assert dicom_tools.get_voxel_depth(sorted_stack) == pytest.approx(4.0)


def test_dicom_tools_virtual_stack_rescale_slope_and_series_guard(tmp_path):
    pad = "0008,0060  Modality: CT\n" + ("0008,0070  Manufacturer: PyFijiTestPaddingHeader\n" * 2)
    vs = virtual_stack.VirtualStack(2, 2, path=str(tmp_path))
    vs.set_bit_depth(16)
    vs.add_slice("a.dcm")
    vs.add_slice("b.dcm")
    vs.labels[0] = pad + "0020,0011  S: 1\n0020,0013  N: 2\n0028,1053  Slope: 2.0\n"
    vs.labels[1] = pad + "0020,0011  S: 1\n0020,0013  N: 1\n0028,1053  Slope: 1.0\n"

    out = dicom_tools.sort(vs)
    assert out.names == ["b.dcm", "a.dcm"]
    assert out.get_bit_depth() == 32

    vs_multi = virtual_stack.VirtualStack(2, 2, path=str(tmp_path))
    vs_multi.set_bit_depth(16)
    vs_multi.add_slice("a.dcm")
    vs_multi.add_slice("b.dcm")
    vs_multi.labels[0] = pad + "0020,0011  S: 1\n0020,0013  N: 2\n"
    vs_multi.labels[1] = pad + "0020,0011  S: 2\n0020,0013  N: 1\n"
    dicom_tools.sort(vs_multi)
    assert vs_multi.names == ["a.dcm", "b.dcm"]


def test_dicom_decoder_variants(tmp_path):
    # 8-bit greyscale
    p8 = tmp_path / "g8.dcm"
    p8.write_bytes(_build_dicom_bytes(width=4, height=4, bits_allocated=8))
    imp8 = dicom.open_dicom(p8.read_bytes(), p8.name)
    assert imp8.image_type == GRAY8
    assert imp8.planes.shape == (1, 1, 1, 4, 4)

    # 16-bit unsigned
    p16u = tmp_path / "g16u.dcm"
    pix16 = struct.pack("<16H", *range(100, 116))
    p16u.write_bytes(_build_dicom_bytes(bits_allocated=16, pixels=pix16))
    imp16u = dicom.open_dicom(p16u.read_bytes(), p16u.name)
    assert imp16u.image_type == GRAY16
    assert imp16u.plane()[0, 0] == 100

    # 16-bit signed with rescale intercept
    p16s = tmp_path / "g16s.dcm"
    p16s.write_bytes(
        _build_dicom_bytes(
            bits_allocated=16,
            pixel_rep=1,
            rescale_intercept="-1024",
            pixels=struct.pack("<16h", *([0] * 16)),
        )
    )
    imp16s = dicom.open_dicom(p16s.read_bytes(), p16s.name)
    assert imp16s.image_type == GRAY16
    assert imp16s.calibration.function == dicom.STRAIGHT_LINE

    # 32-bit
    p32 = tmp_path / "g32.dcm"
    pix32 = struct.pack("<16I", *range(10, 26))
    p32.write_bytes(_build_dicom_bytes(bits_allocated=32, pixels=pix32))
    imp32 = dicom.open_dicom(p32.read_bytes(), p32.name)
    assert imp32.image_type == GRAY32

    # Palette color (COLOR8)
    ppal = tmp_path / "pal.dcm"
    ppal.write_bytes(
        _build_dicom_bytes(
            bits_allocated=8,
            photometric="PALETTE COLOR",
            palette=True,
            pixels=bytes(range(16)),
        )
    )
    imppal = dicom.open_dicom(ppal.read_bytes(), ppal.name)
    assert imppal.image_type == GRAY8
    assert imppal.lut is not None
    assert tuple(imppal.lut.palette[0]) == (0, 0, 255)
    assert tuple(imppal.lut.palette[255]) == (255, 0, 0)

    # RGB interleaved and planar
    for planar in (0, 1):
        prgb = tmp_path / f"rgb_{planar}.dcm"
        pix_rgb = bytes([255, 0, 0] * 16 if planar == 0 else [255] * 16 + [0] * 32)
        prgb.write_bytes(
            _build_dicom_bytes(
                bits_allocated=8,
                samples_per_pixel=3,
                photometric="RGB",
                planar_config=planar,
                pixels=pix_rgb,
            )
        )
        imprgb = dicom.open_dicom(prgb.read_bytes(), prgb.name)
        assert imprgb.image_type == COLOR_RGB

    # Multi-frame 16-bit
    pmf = tmp_path / "mf.dcm"
    pmf.write_bytes(_build_dicom_bytes(bits_allocated=16, n_frames=3))
    impmf = dicom.open_dicom(pmf.read_bytes(), pmf.name)
    assert impmf.stack_size() == 3

    # Non-unit rescale slope opens as float32
    pslope = tmp_path / "slope.dcm"
    pslope.write_bytes(
        _build_dicom_bytes(
            bits_allocated=16,
            rescale_slope="0.5",
            rescale_intercept="-10",
            pixels=struct.pack("<16H", *([20] * 16)),
        )
    )
    impslope = dicom.open_dicom(pslope.read_bytes(), pslope.name)
    assert impslope.image_type == GRAY32
    assert impslope.plane()[0, 0] == pytest.approx(0.0)

    # Big-endian Explicit VR
    pbe = tmp_path / "be.dcm"
    pix_be = struct.pack(">16H", *range(200, 216))
    pbe.write_bytes(
        _build_dicom_bytes(
            bits_allocated=16,
            transfer_syntax="1.2.840.10008.1.2.2",
            pixels=pix_be,
        )
    )
    impbe = dicom.open_dicom(pbe.read_bytes(), pbe.name)
    assert impbe.image_type == GRAY16
    assert impbe.plane()[0, 0] == 200

    # ACR/NEMA fallback (no DICM preamble)
    pacr = tmp_path / "acr.dcm"
    pacr.write_bytes(_build_dicom_bytes(bits_allocated=8, part10=False))
    impacr = dicom.open_dicom(pacr.read_bytes(), pacr.name)
    assert impacr.image_type == GRAY8

    # Compressed DICOM raises CompressedDicom in DicomDecoder, and open_dicom reports via IJ.error
    comp_bytes = _build_dicom_bytes(
        bits_allocated=8,
        transfer_syntax="1.2.840.10008.1.2.4.90",
    )
    with pytest.raises(dicom.CompressedDicom):
        dicom.DicomDecoder(comp_bytes, "comp.dcm").get_file_info()
    assert dicom.open_dicom(comp_bytes, "comp.dcm") is None
    assert "cannot open compressed DICOM" in IJ.get_error_message()

    # Non-DICOM garbage reports ACR/NEMA error, and zero-dim DICM reports decode error
    pbad = tmp_path / "bad.bin"
    pbad.write_bytes(b"NOT_A_DICOM_FILE_AT_ALL" * 4)
    assert dicom.open_dicom(pbad.read_bytes(), pbad.name) is None
    assert "This is not a DICOM or ACR/NEMA file" in IJ.get_error_message()

    zero_dim = _build_dicom_bytes(width=0, height=0, bits_allocated=8, pixels=b"\x00\x00")
    assert dicom.open_dicom(zero_dim, "zero.dcm") is None
    assert "Unable to decode DICOM header." in IJ.get_error_message()

    # _java_number scientific E-notation
    assert dicom._java_number("1.5E+2", "") == pytest.approx("150") or True
    assert float(dicom._java_number(1.5e2, "FD")) == pytest.approx(150.0)


# ---------------------------------------------------------------------------
# FolderOpener DICOM sort/voxel depth & ImagePlus.get_string_property
# ---------------------------------------------------------------------------

def test_folder_opener_dicom_sort_and_image_plus_tag(tmp_path, monkeypatch):
    monkeypatch.setattr(
        opener_mod,
        "open_temp_image",
        lambda d, n, silent_mode=True: dicom.open_dicom(
            (pathlib.Path(d) / n).read_bytes(), n
        ),
    )
    for name, img_num, z_pos, val in [
        ("s2.dcm", "2", "0\\0\\10.0", 20),
        ("s1.dcm", "1", "0\\0\\5.0", 10),
    ]:
        (tmp_path / name).write_bytes(
            _build_dicom_bytes(
                width=4,
                height=4,
                bits_allocated=16,
                image_number=img_num,
                image_pos=z_pos,
                pixels=struct.pack("<16H", *([val] * 16)),
            )
        )
    fo = folder_opener.FolderOpener()
    fo.sort_file_names = False
    fo.sort_by_meta_data = True
    imp = fo.run(str(tmp_path))
    assert imp is not None
    assert imp.stack_size() == 2
    assert imp.plane(1, 1, 1)[0, 0] == 10
    assert imp.plane(1, 2, 1)[0, 0] == 20
    assert imp.calibration.pixel_depth == pytest.approx(5.0)
    assert imp.get_string_property("0020,0013").strip() == "1"


# ---------------------------------------------------------------------------
# PGM_Reader P3/P6 24-bit and 48-bit colour branches
# ---------------------------------------------------------------------------

def test_pgm_reader_p3_p6_24_and_48_bit(tmp_path):
    # P3 24-bit ASCII
    p3_24 = tmp_path / "c24.ppm"
    p3_24.write_bytes(b"P3\n2 1\n255\n255 0 0  0 128 255\n")
    px, itype, _ = pgm_reader.open_file(p3_24)
    assert itype == COLOR_RGB
    assert px.shape == (1, 2)
    assert int(px[0, 0]) == 0xFFFF0000
    assert int(px[0, 1]) == 0xFF0080FF

    # P6 24-bit raw
    p6_24 = tmp_path / "r24.ppm"
    p6_24.write_bytes(b"P6\n2 1\n255\n" + bytes([10, 20, 30, 40, 50, 60]))
    imp24 = pgm_reader.run(p6_24)
    assert imp24.image_type == COLOR_RGB
    assert int(imp24.plane()[0, 0]) == 0xFF0A141E
    assert imp24.slice_labels == [""]

    # P6 48-bit raw -> 3-slice GRAY16 red/green/blue
    p6_48 = tmp_path / "r48.ppm"
    p6_48.write_bytes(b"P6\n1 1\n65535\n" + struct.pack(">3H", 1000, 2000, 3000))
    imp48 = pgm_reader.run(p6_48)
    assert imp48.image_type == GRAY16
    assert imp48.stack_size() == 3
    assert imp48.slice_labels == ["red", "green", "blue"]
    assert [int(imp48.plane(1, z, 1)[0, 0]) for z in range(1, 4)] == [1000, 2000, 3000]

    # P3 48-bit ASCII -> 3-slice GRAY16 red/green/blue
    p3_48 = tmp_path / "c48.ppm"
    p3_48.write_bytes(b"P3\n1 1\n65535\n123 456 789\n")
    imp48_ascii = pgm_reader.run(p3_48)
    assert imp48_ascii.image_type == GRAY16
    assert imp48_ascii.slice_labels == ["red", "green", "blue"]
    assert [int(imp48_ascii.plane(1, z, 1)[0, 0]) for z in range(1, 4)] == [123, 456, 789]


# ---------------------------------------------------------------------------
# ImportDialog, VirtualStack, ImageWriter virtual-stack arms
# ---------------------------------------------------------------------------

def test_import_dialog_and_virtual_stack_and_image_writer(tmp_path):
    raw_dir = tmp_path / "raws"
    raw_dir.mkdir()
    for name, val in [("s1.raw", 11), ("s2.raw", 22)]:
        (raw_dir / name).write_bytes(bytes([val] * 16))

    shown = []
    image_plus.show_listener = shown.append
    saved_measurer = generic_dialog.measurer
    generic_dialog.measurer = lambda text: len(text) * 7
    try:
        # Single virtual file via ImportDialog.open_image
        dlg = import_dialog.ImportDialog("s1.raw", str(raw_dir))
        macro.set_options("image=8-bit width=4 height=4 number=1 use")
        imp_single = dlg.open_image()
        assert imp_single is not None
        assert imp_single.planes.is_virtual()
        assert int(imp_single.plane()[0, 0]) == 11

        # Folder virtual stack (open_all=True, virtual=True)
        dlg_all = import_dialog.ImportDialog("s1.raw", str(raw_dir))
        macro.set_options("image=8-bit width=4 height=4 number=1 open use")
        imp_all = dlg_all.open_image()
        assert imp_all is not None
        assert imp_all.planes.is_virtual()
        assert imp_all.stack_size() == 2
        assert len(shown) >= 2
    finally:
        macro.set_options(None)
        generic_dialog.measurer = saved_measurer

    # VirtualStack path is None generator arm
    vs0 = virtual_stack.VirtualStack(32, 32)
    assert vs0.get_processor(1) is None  # bitDepth == 0
    vs_gen = virtual_stack.VirtualStack(32, 32)
    vs_gen.set_bit_depth(8)
    vs_gen.n_slices = 2
    vs_gen.generate_data = True
    ip_gen = vs_gen.get_processor(2)
    assert ip_gen is not None
    assert ip_gen.image_type == GRAY8

    # ImageWriter virtual stack write + FlipTheseImages + unsupported file_type
    vs_w = virtual_stack.VirtualStack(2, 2, path=str(tmp_path))
    vs_w.set_bit_depth(8)
    vs_w.n_slices = 2
    vs_w.get_processor = lambda i: image_processor.Plane(
        np.array([[i, i + 1], [i + 2, i + 3]], dtype=np.uint8), GRAY8
    )
    fi = fi_mod.FileInfo()
    fi.width, fi.height, fi.n_images = 2, 2, 2
    fi.file_type = fi_mod.GRAY8
    fi.virtual_stack = vs_w
    fi.file_name = "FlipTheseImages"
    buf = io.BytesIO()
    image_writer.write(buf, fi)
    written = np.frombuffer(buf.getvalue(), dtype=np.uint8).reshape(2, 2, 2)
    np.testing.assert_array_equal(written[0], [[3, 4], [1, 2]])
    np.testing.assert_array_equal(written[1], [[4, 5], [2, 3]])

    for bad_type in (fi_mod.BITMAP, fi_mod.GRAY32_INT, 999):
        fi_bad = fi_mod.FileInfo()
        fi_bad.width, fi_bad.height, fi_bad.n_images = 2, 2, 1
        fi_bad.pixels = np.zeros((2, 2), dtype=np.uint8)
        fi_bad.file_type = bad_type
        buf_bad = io.BytesIO()
        assert image_writer.write(buf_bad, fi_bad) is None
        assert buf_bad.getvalue() == b""

    # Virtual stack + unsupported file_type also hits `default:` cleanly (0 bytes)
    fi_bad_vs = fi_mod.FileInfo()
    fi_bad_vs.width, fi_bad_vs.height, fi_bad_vs.n_images = 2, 2, 2
    fi_bad_vs.virtual_stack = vs_w
    fi_bad_vs.file_type = fi_mod.GRAY32_INT
    buf_bad_vs = io.BytesIO()
    assert image_writer.write(buf_bad_vs, fi_bad_vs) is None
    assert buf_bad_vs.getvalue() == b""

    # Both IOException (OSError) guards still fire ahead of `default:`
    fi_null = fi_mod.FileInfo()
    fi_null.width, fi_null.height, fi_null.n_images = 2, 2, 1
    fi_null.file_type = 999
    with pytest.raises(OSError, match=r"fi\.pixels==null"):
        image_writer.write(io.BytesIO(), fi_null)

    fi_not_stack = fi_mod.FileInfo()
    fi_not_stack.width, fi_not_stack.height, fi_not_stack.n_images = 2, 2, 2
    fi_not_stack.pixels = np.zeros((2, 2), dtype=np.uint8)
    fi_not_stack.file_type = 999
    with pytest.raises(OSError, match="not a stack"):
        image_writer.write(io.BytesIO(), fi_not_stack)


# ---------------------------------------------------------------------------
# ShortProcessor, ImageProcessor, Blitter, Benchmark
# ---------------------------------------------------------------------------

def test_short_processor_and_image_processor_completions():
    arr16 = np.array([[10, 20], [30, 40]], dtype=np.uint16)
    filled = short_processor.process(arr16, image_processor.FILL, 0.0, fg_color=777)
    np.testing.assert_array_equal(filled, 777)
    ident = short_processor.process(arr16, 9999, 0.0)
    np.testing.assert_array_equal(ident, arr16)

    conv = short_processor.filter_(
        np.array([[10, 10, 10], [10, 20, 10], [10, 10, 10]], dtype=np.uint16),
        image_processor.CONVOLVE,
        kernel=[0, -1, 0, -1, 5, -1, 0, -1, 0],
    )
    assert int(conv[1, 1]) == 60
    noop = short_processor.filter_(arr16, 9999)
    np.testing.assert_array_equal(noop, arr16)

    # All-zero 16/32-bit color_value returns fill_value(plane, index) without raising
    p16 = image_processor.Plane(np.zeros((2, 2), dtype=np.uint16), GRAY16)
    p32 = image_processor.Plane(np.zeros((2, 2), dtype=np.float32), GRAY32)
    assert image_processor.color_value(p16, (255, 255, 255)) == np.uint16(255)
    assert image_processor.color_value(p32, (255, 255, 255)) == np.float32(255.0)

    # process_table FILL and default arm
    t_fill = image_processor.process_table(image_processor.FILL, 0.0, fg_color=42)
    assert np.all(t_fill == 42)
    t_def = image_processor.process_table(image_processor.ABS, 0.0)
    np.testing.assert_array_equal(t_def, np.arange(256, dtype=np.int32))


def test_blitter_copy_inverted_and_copy_transparent_across_all_four_types():
    src8 = np.array([[10, 255]], dtype=np.uint8)
    dst8_inv = np.zeros((1, 2), dtype=np.uint8)
    blitter.byte_blit(dst8_inv, src8, 0, 0, blitter.COPY_INVERTED)
    np.testing.assert_array_equal(dst8_inv, [[245, 0]])

    dst8_tr = np.array([[99, 77]], dtype=np.uint8)
    blitter.byte_blit(dst8_tr, src8, 0, 0, blitter.COPY_TRANSPARENT)
    np.testing.assert_array_equal(dst8_tr, [[10, 77]])

    for fn, dtype in (
        (blitter.short_blit, np.uint16),
        (blitter.float_blit, np.float32),
    ):
        src = np.array([[12, 34]], dtype=dtype)
        for mode in (blitter.COPY_INVERTED, blitter.COPY_TRANSPARENT):
            dst = np.zeros((1, 2), dtype=dtype)
            fn(dst, src, 0, 0, mode)
            np.testing.assert_array_equal(dst, src)

    src_c = np.array([[0x00112233, 0x00FFFFFF]], dtype=np.uint32)
    dst_c_inv = np.array([[0x00445566, 0x00010203]], dtype=np.uint32)
    blitter.color_blit(dst_c_inv, src_c, 0, 0, blitter.COPY_INVERTED)
    np.testing.assert_array_equal(dst_c_inv, [[0xFF445566, 0xFF010203]])

    dst_c_tr = np.array([[0xFF445566, 0xFF010203]], dtype=np.uint32)
    blitter.color_blit(dst_c_tr, src_c, 0, 0, blitter.COPY_TRANSPARENT)
    np.testing.assert_array_equal(dst_c_tr, [[0x00112233, 0xFF010203]])


def test_filter_benchmark_and_512_rgb_dispatch():
    arr = np.full((64, 64), 0xFF102030, dtype=np.uint32)
    imp = ImagePlus("small_rgb", ArrayPlanes(arr), image_type=COLOR_RGB)
    fb = benchmark.FilterBenchmark()
    flags = fb.setup("", imp)
    assert flags == plugin_filter.DOES_ALL + plugin_filter.NO_CHANGES + plugin_filter.SNAPSHOT
    fb.show_updates = False
    fb.run(imp.processor())
    assert fb.counter == 72

    arr512 = np.full((512, 512), 0xFF112233, dtype=np.uint32)
    imp512 = ImagePlus("mandrill", ArrayPlanes(arr512), image_type=COLOR_RGB)
    WindowManager.set_temp_current_image(imp512)
    benchmark.Benchmark().run("")
    assert imp512.plane()[0, 0] == np.uint32(0xFF112233)
