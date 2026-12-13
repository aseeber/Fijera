"""`ij.VirtualStack` and `TiffDecoder.getTiffInfo` — [#581](https://github.com/aseeber/PyFiji/issues/581).

`tests/test_import_rows.py` §10 grades the row and its committed cell. This grades the two
mechanisms under it, and the sections are the two halves plus the seam between them:

    §1  `opener.get_tiff_info`, the transport            one FileInfo per IFD
    §2  the `nImages` short-circuit and its inverse      ij1-written against foreign
    §3  `init`'s three exits                             null, IOException, `.zip`
    §4  `ij.VirtualStack`'s flat half                    translate, bitDepth, isVirtual
    §5  the stack read on demand                         and the statement that defends it

THE ORACLE IS THE EAGER READER, THROUGHOUT
==========================================
Every pixel claim below is *"the lazy read agrees with `opener.open_tiff`"*, which is the
same oracle `command-effects.tsv:57` uses against `:9` without saying so — the two rows
record one digest between them. That is worth having as a rule rather than as one assertion:
a transport is right when it lands on the bytes the decoder lands on, and the port already
has a decoder that does.
"""
from __future__ import annotations

import pathlib
import sys
from unittest.mock import Mock

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

from pyfiji.ij1 import file_info as fi_module, opener, virtual_stack
from pyfiji.ij1.file_info_virtual_stack import (
    ERROR_TITLE,
    NOT_A_TIFF_STACK,
    ZIP_UNSUPPORTED,
    FileInfoVirtualStack,
)
from pyfiji.ij1.file_saver import FileSaver
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus


def ramp(n_slices: int, h: int = 4, w: int = 5) -> np.ndarray:
    """A volume whose every plane is identifiable from its first pixel."""
    return (np.arange(n_slices, dtype=np.uint8)[:, None, None] * 16
            + np.arange(h * w, dtype=np.uint8).reshape(h, w) % 16)


def written(tmp_path, vol, name="s.tif") -> pathlib.Path:
    """`vol` through PyFiji's own `FileSaver`, which is what writes the `images=` header."""
    path = tmp_path / name
    saver = FileSaver(ImagePlus(name, vol))
    assert (saver.save_as_tiff_stack(str(path)) if vol.ndim == 3
            else saver.save_as_tiff(str(path)))
    return path


def opened(tmp_path, name) -> ImagePlus:
    """The row's own two statements, without the dialog — `init` then `open`."""
    stack = FileInfoVirtualStack()
    stack.init(str(tmp_path), name)
    return stack.open()


# ===========================================================================
# 1. `opener.get_tiff_info` — one `FileInfo` per IFD, and what each carries
# ===========================================================================

def test_a_single_page_tiff_answers_one_record_with_the_geometry_the_reader_needs(tmp_path):
    """`TiffDecoder.getTiffInfo:813-860` over a file with one IFD.

    The five fields #556 priced, and **two of them are not work**: `gap` is never assigned
    anywhere in `TiffDecoder`'s 881 lines, so it is the `FileInfo` default; and `nImages` is
    1 here because the description of a *single* image carries no `images=` line at all.
    What is left to carry is the offset and the two dimensions, plus the type and byte order
    the pixel reader dispatches on.
    """
    path = written(tmp_path, ramp(1)[0], "o.tif")
    info = opener.get_tiff_info(str(tmp_path), "o.tif")
    assert len(info) == 1
    fi, = info
    assert (fi.width, fi.height) == (5, 4)
    assert fi.file_type == fi_module.GRAY8
    assert fi.file_format == fi_module.TIFF
    assert fi.n_images == 1
    assert fi.gap_between_images == 0 and fi.get_gap() == 0, (
        "TiffDecoder never writes gapBetweenImages; grep its 881 lines")
    assert fi.file_name == "o.tif"
    assert fi.directory.endswith(("/", "\\"))
    # `TiffEncoder.java:43` writes big-endian, which is `intelByteOrder == false`
    # (`TiffDecoder.java:385`, inside `case IMAGE_WIDTH`).
    assert fi.intel_byte_order is False
    assert fi.compression == fi_module.COMPRESSION_NONE
    # The offset is the strip offset and the file really does start the pixels there.
    assert fi.get_offset() == path.stat().st_size - 5 * 4
    assert path.read_bytes()[fi.get_offset():] == bytes(ramp(1)[0].reshape(-1))


def test_the_description_rides_on_record_zero_and_on_no_other(tmp_path):
    """`case IMAGE_DESCRIPTION` is inside `if (ifdCount==1)` — TiffDecoder.java:555-560.

    A port that gave every `FileInfo` the first page's description would have
    `FileOpener.decodeDescriptionString` rename every slice from a `name=` line and reset
    each record's `nImages` from `images=`. Graded on a **foreign** stack, because an
    ij1-written one never produces a second record at all (§2).
    """
    import tifffile

    vol = ramp(3)
    path = tmp_path / "f.tif"
    tifffile.imwrite(str(path), vol, description="not an ImageJ header", photometric="minisblack")
    info = opener.get_tiff_info(str(tmp_path), "f.tif")
    assert len(info) == 3, "one record per IFD, because nothing short-circuits the walk"
    assert info[0].description == "not an ImageJ header"
    assert [fi.description for fi in info[1:]] == [None, None]
    assert [fi.n_images for fi in info] == [1, 1, 1]
    assert [(fi.width, fi.height) for fi in info] == [(5, 4)] * 3
    offsets = [fi.get_offset() for fi in info]
    assert offsets == sorted(offsets) and len(set(offsets)) == 3
    for i, fi in enumerate(info):
        assert path.read_bytes()[fi.get_offset():fi.get_offset() + 20] == \
            bytes(vol[i].reshape(-1)), f"page {i} is at the offset its record names"


# ===========================================================================
# 2. The `nImages` short-circuit, and the clone loop that undoes it
# ===========================================================================

def test_an_imagej_written_stack_comes_back_as_one_record_saying_n(tmp_path):
    """`getTiffInfo:833-834` — *"ignore extra IFDs in ImageJ and NIH Image stacks"*.

    `saveImageDescription:206-215` reads `images=` off the description and
    `getTiffInfo:833-834` stops the walk the moment a record says more than one. So a
    seventeen-page file written by this port is **one** `FileInfo` — and the file genuinely
    has seventeen IFDs, which the assertion on `tifffile` beside it is there to show.
    """
    import tifffile

    path = written(tmp_path, ramp(17))
    with tifffile.TiffFile(str(path)) as tf:
        assert len(tf.pages) == 17, "the file has seventeen IFDs"
    info = opener.get_tiff_info(str(tmp_path), "s.tif")
    assert len(info) == 1 and info[0].n_images == 17


def test_the_clone_loop_rebuilds_the_offsets_arithmetically(tmp_path):
    """`open:100-113` against the IFDs the decoder refused to walk.

    ij1 computes each slice's offset as `first + i*(bytesPerImage + gap)` rather than
    reading it, which is the whole saving — and the only thing that makes it correct is that
    an ij1-written stack is contiguous. Graded against `tifffile`'s own `dataoffsets`, so
    the arithmetic is checked against the file rather than against itself.
    """
    import tifffile

    path = written(tmp_path, ramp(17))
    with tifffile.TiffFile(str(path)) as tf:
        real = [int(page.dataoffsets[0]) for page in tf.pages]
    stack = FileInfoVirtualStack()
    stack.init(str(tmp_path), "s.tif")
    stack.open()
    assert stack.get_size() == 17
    assert [fi.get_offset() for fi in stack.info] == real
    assert {fi.n_images for fi in stack.info} == {1}, ":110's reset on every clone"


def test_a_truncated_stack_opens_as_the_slices_it_actually_holds(tmp_path):
    """`validateNImages:151-162`, the backwards walk.

    The header still says seventeen; the file holds nine whole planes and a fragment. ij1
    returns on the first slice that fits, counting down, so the stack is nine — and a port
    that trusted the header would build seventeen records of which eight read past the end.
    """
    path = written(tmp_path, ramp(17))
    info = opener.get_tiff_info(str(tmp_path), "s.tif")
    first, per_image = info[0].get_offset(), 5 * 4
    path.write_bytes(path.read_bytes()[:first + 9 * per_image + 3])
    stack = FileInfoVirtualStack()
    stack.init(str(tmp_path), "s.tif")
    stack.open()
    assert stack.get_size() == 9


# ===========================================================================
# 3. `init`'s three exits, each leaving `info` unset
# ===========================================================================

def test_a_zip_name_is_refused_on_the_name_and_never_opened(tmp_path, monkeypatch):
    """`:74-76`. A **string test**, so a TIFF renamed `.zip` never reaches the decoder."""
    path = written(tmp_path, ramp(1)[0], "o.tif")
    renamed = path.with_suffix(".zip")
    path.rename(renamed)
    monkeypatch.setattr(opener, "get_tiff_info", Mock(side_effect=AssertionError))
    monkeypatch.setattr(IJ, "open", Mock(side_effect=AssertionError))
    stack = FileInfoVirtualStack()
    logged = []
    IJ.log_listener = logged.append
    try:
        stack.init(str(tmp_path), renamed.name)
    finally:
        IJ.log_listener = None
    assert stack.info is None
    assert any(ZIP_UNSUPPORTED in line and ERROR_TITLE in line for line in logged)


def test_a_file_that_is_not_a_tiff_is_the_null_return_and_not_the_exception(tmp_path):
    """`OpenImageFileHeader:130-146` answers -1 and `init:89-91` says so.

    ij1 tells two failures apart here and PyFiji has to as well: a file that is *readable*
    and is not a TIFF is a message, and a file that cannot be read is the Bio-Formats
    fallback. `opener.get_tiff_info`'s docstring is where the mapping onto tifffile's
    exceptions is argued.
    """
    (tmp_path / "x.tif").write_bytes(b"not a tiff at all")
    assert opener.get_tiff_info(str(tmp_path), "x.tif") is None
    stack = FileInfoVirtualStack()
    logged = []
    IJ.log_listener = logged.append
    try:
        stack.init(str(tmp_path), "x.tif")
    finally:
        IJ.log_listener = None
    assert stack.info is None
    assert any(NOT_A_TIFF_STACK in line for line in logged)


def test_missing_file_reports_the_opener_error(tmp_path, sample_row_state):
    """FileInfoVirtualStack.java:81-91 delegates the error to Opener.java:154-170."""
    stack = FileInfoVirtualStack()
    stack.init(str(tmp_path / "nowhere"), "gone.tif")
    assert stack.info is None
    message = IJ.get_error_message()
    assert message.startswith("File not found:") and message.endswith("gone.tif")


def test_decoder_io_error_opens_png_through_ij(tmp_path, monkeypatch, sample_row_state):
    path = tmp_path / "ramp.png"
    pixels = ramp(1)[0]
    assert FileSaver(ImagePlus(path.name, pixels)).save_as_png(str(path))
    monkeypatch.setattr(opener, "get_tiff_info", Mock(side_effect=OSError("decode failed")))
    monkeypatch.setattr(IJ, "open", Mock(wraps=IJ.open))
    shown = []
    monkeypatch.setattr(ImagePlus, "show", lambda imp: shown.append(imp))

    stack = FileInfoVirtualStack()
    stack.init(str(tmp_path), path.name)
    IJ.open.assert_called_once_with(str(path))
    assert stack.info is None
    image, = shown
    np.testing.assert_array_equal(image.plane(), pixels)
    assert IJ.get_error_message() is None


def test_decoder_io_error_does_not_reopen_the_same_path_recursively(tmp_path, monkeypatch):
    def reopen(path):
        assert IJ.open.call_count == 1
        nested = FileInfoVirtualStack()
        nested.init(str(tmp_path), "gone.tif")
        assert nested.info is None

    monkeypatch.setattr(IJ, "open", Mock(side_effect=reopen))
    for _ in range(2):  # A later, independent attempt can still fall back.
        IJ.open.reset_mock()
        stack = FileInfoVirtualStack()
        stack.init(str(tmp_path), "gone.tif")
        assert stack.info is None
        IJ.open.assert_called_once_with(str(tmp_path / "gone.tif"))


def test_other_decoder_errors_propagate_without_reopening(tmp_path, monkeypatch):
    monkeypatch.setattr(opener, "get_tiff_info", Mock(side_effect=ValueError("decoder bug")))
    monkeypatch.setattr(IJ, "open", Mock())
    stack = FileInfoVirtualStack()
    with pytest.raises(ValueError, match="decoder bug"):
        stack.init(str(tmp_path), "x.tif")
    IJ.open.assert_not_called()


# ===========================================================================
# 4. `ij.VirtualStack`'s flat half
# ===========================================================================

def test_the_bit_depth_is_zero_until_something_sets_it_and_the_type_tag_is_not():
    """`VirtualStack.java:307-309` against `ImagePlus.setStack:846`.

    ij1's `getBitDepth()` is *"0 if the bit depth is not known"* and
    `FileInfoVirtualStack.open` calls `setBitDepth` **four statements after** it builds the
    `ImagePlus`. It survives that because `setStack` reads slice 1 for the processor. The
    two questions are kept apart here for the same reason: `get_bit_depth` is literal, and
    `image_type_tag` is what ADR 0007's constructor asks.
    """
    stack = virtual_stack.VirtualStack(8, 8)
    assert stack.get_bit_depth() == 0
    assert stack.is_virtual() is True
    stack.set_bit_depth(16)
    assert stack.get_bit_depth() == 16 and np.dtype(stack.dtype) == np.uint16
    stack.set_bit_depth(24)
    assert stack.get_bit_depth() == 24, "RGB is 24 and not the 32 bits it occupies"
    with pytest.raises(ValueError, match="ij1's four"):
        stack.set_bit_depth(12)


def test_the_names_half_refuses_by_the_method_and_the_subclass_never_reaches_it(tmp_path):
    """`VirtualStack.getProcessor:149-232`, and `FileInfoVirtualStack:198` overriding it.

    The three virtual-stack absences left in this tree — `import_dialog.VIRTUAL_SENTENCE`,
    `folder_opener.run` and `list_virtual_stack.open` — all want this method and none of
    them wants the half that landed. A refusal left naming the bare `ij.VirtualStack` would
    read, to `tools/claim_audit.py`, as a debt `ij1/virtual_stack.py` had just paid.
    """
    from pyfiji.ij1 import folder_opener, import_dialog, list_virtual_stack  # noqa: F401

    # Batch 35 (`B35-4`) transcribed `VirtualStack.getProcessor`.
    assert hasattr(virtual_stack, "GET_PROCESSOR_SENTENCE")
    vs = virtual_stack.VirtualStack(8, 8)
    vs.set_bit_depth(8)
    ip = vs.get_processor(1)
    assert ip.pixels.shape == (8, 8) and ip.pixels.dtype == np.uint8
    # And the subclass answers the same call out of the file instead.
    written(tmp_path, ramp(3))
    stack = FileInfoVirtualStack()
    stack.init(str(tmp_path), "s.tif")
    stack.open()
    assert stack.get_processor(2).pixels[0, 0] == 16


def test_translate_ignores_a_table_whose_length_stopped_matching(tmp_path):
    """`translate:335-340` — the length test is the whole guard.

    `indexes.length==getSize()` is what makes a stale table ignored rather than fatal, and
    `deleteSlice` is how it goes stale: it decrements the count and leaves the table alone.
    """
    written(tmp_path, ramp(3))
    stack = FileInfoVirtualStack()
    stack.init(str(tmp_path), "s.tif")
    stack.open()
    stack.set_indexes([2, 1, 0])
    assert [stack.translate(n) for n in (1, 2, 3)] == [3, 2, 1]
    stack.delete_slice(3)
    assert stack.get_size() == 2
    assert [stack.translate(n) for n in (1, 2)] == [1, 2], "a stale table is ignored"
    stack.set_indexes(None)
    assert [stack.translate(n) for n in (1, 2)] == [1, 2]


def test_reshaping_copies_the_stack_so_two_images_may_disagree_about_its_axes(tmp_path):
    """`PlaneSource.reshaped` over `ImagePlus.setDimensions:1349-1362`.

    ij1's `setDimensions` writes three integers on the **`ImagePlus`** and never touches the
    stack, so two images may share one `ImageStack` and disagree about its axes — which is
    what `CompositeImage`'s constructor produces. A copy reproduces that; mutating would
    make the second image's reshape reach the first. The copy **shares `info`**, which is
    what keeps it a virtual stack rather than a second decode.
    """
    written(tmp_path, ramp(6))
    imp = opened(tmp_path, "s.tif")
    before = imp.planes
    imp.set_dimensions(2, 3, 1)
    assert imp.planes is not before
    assert imp.planes.info is before.info, "the FileInfo list is shared, not re-read"
    assert before.shape[:3] == (1, 6, 1) and imp.planes.shape[:3] == (1, 3, 2)


# ===========================================================================
# 5. Read on demand — and the one statement that defends the read
# ===========================================================================

def test_every_slice_agrees_with_the_eager_reader_and_nothing_is_cached(tmp_path):
    """The whole claim, both ways round: `opener.open_tiff` is the oracle.

    Nothing is cached because ij1 caches nothing — `VirtualStack.getProcessor` re-reads
    every time — so the second pass is a second read of the same bytes and must agree with
    the first.
    """
    vol = ramp(17)
    path = written(tmp_path, vol)
    eager = opener.open_tiff(path, silent_mode=True)
    imp = opened(tmp_path, "s.tif")
    assert imp.stack_size() == eager.stack_size() == 17
    for z in range(1, 18):
        assert np.array_equal(imp.plane(z=z), eager.plane(z=z)), f"slice {z}"
    for z in (1, 9, 17):
        assert np.array_equal(imp.plane(z=z), vol[z - 1]), "a second read of the same slice"


def test_the_record_the_image_carries_is_not_the_record_any_slice_is_read_from(tmp_path):
    """`:98`'s `fi` against `:107`'s new array — and what `:203`'s famous comment is for.

    `open:98` binds `fi` **before** `:107` replaces `info`, so `decodeDescriptionString(fi)`
    at `:119` and `setFileInfo(fi)` at `:122` act on the original record and not on clone
    zero. The visible consequence is that the image's `getOriginalFileInfo()` says
    `nImages=17` while every record a slice is read from says 1 — one `FileInfo` describing
    the file and seventeen describing offsets into it.

    **And that is the answer to `getProcessor:203`'s `// why is this needed?`.** The
    statement undoes `:119`'s write, and `:119` writes to a record that is in `info` only
    when the clone loop did **not** run — a multi-IFD file whose first page carries an
    ImageJ `images=` line that `saveImageDescription:214` rejected for being compressed. On
    the cloned path it has nothing to undo, which is why it reads as mysterious.

    Its one live arm is RGB48: `getProcessor:213` calls `fo.openImage()`, and
    `FileOpener.open:72-73` returns `openStack(...)` for a record saying more than one
    image, so without `:203` that branch reads the whole file for one slice. The other arm
    (`:218`, `openProcessor`) has **no** `nImages` branch at all — asserted below, because
    *"this statement guards the read"* is the plausible reading and it is wrong for fifteen
    of the sixteen file types.
    """
    import inspect

    from pyfiji.ij1.file_opener import FileOpener

    written(tmp_path, ramp(17))
    stack = FileInfoVirtualStack()
    stack.init(str(tmp_path), "s.tif")
    imp = stack.open()
    assert imp.file_info.n_images == 17, ":119 put the header's `images=` back on `fi`"
    assert imp.file_info is not stack.info[0], ":98 bound it before :107 replaced the array"
    assert {fi.n_images for fi in stack.info} == {1}
    assert np.array_equal(stack.get_processor(2).pixels, ramp(17)[1])

    # `openProcessor` is the arm fifteen of ij1's sixteen file types take and it is a
    # cut-down copy of `open` with the stack branch removed — so `:203` cannot be what makes
    # the non-RGB48 read one slice. Read off the source rather than argued.
    assert "n_images > 1" not in inspect.getsource(FileOpener.open_processor)
    assert "n_images > 1" in inspect.getsource(FileOpener.open)
    record = stack.info[1]
    record.n_images = 17                                  # the inverse of `:203`
    pixels, _cm = FileOpener(record).open_processor()
    assert np.array_equal(pixels.reshape(4, 5), ramp(17)[1]), (
        "and the non-RGB48 read is unmoved by it")


def test_building_the_image_reads_one_slice_and_scrolling_re_reads_every_time(tmp_path):
    """`ImagePlus.setStack:846` is **one** `getProcessor`, and `plane()` caches nothing.

    Two claims the pixels cannot distinguish, counted instead. ij1 reads slice 1 once when
    it builds an `ImagePlus` over a stack, and ADR 0007's constructor asks a plane source
    for a dtype *separately* — so without `VirtualStack._derived_type` the same construction
    would read slice 1 twice. The slot holds a **type tag** and never a plane, which is what
    the second count is for: scrolling back to a slice reads it again, as
    `VirtualStack.getProcessor` does.
    """
    from pyfiji.ij1 import file_opener as file_opener_module

    written(tmp_path, ramp(5))
    reads = []
    original = file_opener_module.FileOpener.open_processor

    def counted(self):
        reads.append(self.fi.get_offset())
        return original(self)

    file_opener_module.FileOpener.open_processor = counted
    try:
        imp = opened(tmp_path, "s.tif")
        assert len(reads) == 1, f"one slice at construction, read {reads}"
        reads.clear()
        for _ in range(2):
            imp.plane(z=4)
        assert len(reads) == 2 and reads[0] == reads[1], (
            "nothing is cached; the same offset is read twice")
    finally:
        file_opener_module.FileOpener.open_processor = original
