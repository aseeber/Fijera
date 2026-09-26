"""`File ▸ Save As ▸ Selection...`: one row, one chooser, and a write that renames what it
wrote (#430).

Four tiers, failing differently on purpose.

- **Against the committed reference** — 24 cases of the row driven whole by ij1 under
  `jjs -cp ij-1.54p.jar` with no Fiji, no window and no preferences, each **saved twice** and
  graded over fourteen columns: two blobs recorded byte for byte as hex, and the selection's
  own state read off the image three times. Two rows are gated and both are
  [#123](https://github.com/aseeber/PyFiji/issues/123)'s refusals rather than this row's.
- **Against the two instrument groups** — `env.roi.<kind>` and `env.attrs.<kind>`, the
  geometry and the thirteen non-outline fields `RoiEncoder` reads, mirrored on both sides;
  and `env.sdname.<fname>`, which is `SaveDialog.getFileName()` measured for every basename
  the case list drives, because `write_roi` taking the basename of a path is a claim about a
  mechanism PyFiji refuses at.
- **Against nothing at all** — the things about this class a person can check by hand and
  that no single reference row states: the second save of an untouched selection is a
  different file from the first, a selection that already had a name loses it to the
  filename, a rectangle past 60000 is written with a header box wrong by 65536 and comes back
  from the save sub-pixel, and an area selection cannot carry both colours where a line can.
- **Against ij1's source** — the shape of the class, at the lines this module cites.
- **Against the menu** — the row is registered at the props entry the module names, it refuses
  at `ij.io.SaveDialog`, and the label count on that entry is read off the queue.

**The mutation pass is here rather than in a probe.** `MUTANTS_WORTH` applies six one-decision
changes to the shipped modules and reads the number of cells each moves off the shipped
comparison — #195's rule, and #338's restatement of it. The metric is the row cells **plus**
the two instrument groups, because two of the six decisions are in a recipe's specimen rather
than in a file and a metric counting blobs alone would call one of them equivalent.

Patched through module attributes rather than by rewriting the file, which is
`tests/test_xy_coordinates.py`'s arrangement and the reason #390's first mutation run was
worthless: Python's `.pyc` key is `(mtime in seconds, size)`, so a same-size rewrite inside
the same second grades the unmutated module.
"""
from __future__ import annotations

import io
import pathlib
import struct
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                          # noqa: E402
import roi_writer_survey as rws                                      # noqa: E402

from pyfiji.ij1 import executer                                      # noqa: E402
from pyfiji.ij1 import roi as roi_module                             # noqa: E402
from pyfiji.ij1 import roi_decoder, roi_encoder                      # noqa: E402
from pyfiji.ij1 import roi_writer as rw                              # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402

REFERENCE = rws.read_reference()
ENV = rws.read_env()
REPO = pathlib.Path(__file__).resolve().parent.parent
SOURCE = REPO / "build" / "ij1src" / "ImageJ-1.54p"


def _row(name: str) -> dict:
    return next(r for r in REFERENCE if r["case"] == name)


def _java(relative: str) -> list[str]:
    """One pinned 1.54p source file as lines, 1-indexed by the caller's own arithmetic."""
    with io.open(SOURCE / relative, encoding="utf-8", newline="") as fh:
        return fh.read().splitlines()


def _blob(case: str, which: str) -> bytes:
    return bytes.fromhex(_row(case)[which])


def _name_in(blob: bytes) -> str:
    """The name `RoiDecoder` would read back out of one blob, or `""` for none.

    Read through `roi_decoder`'s own offsets rather than through literals, so a test that
    claims *the first file says `spot`* is claiming it about the format and not about a byte
    index somebody counted once.
    """
    hdr2 = int.from_bytes(blob[roi_decoder.HEADER2_OFFSET:roi_decoder.HEADER2_OFFSET + 4],
                          "big")
    offset = int.from_bytes(blob[hdr2 + roi_decoder.NAME_OFFSET:
                                 hdr2 + roi_decoder.NAME_OFFSET + 4], "big")
    length = int.from_bytes(blob[hdr2 + roi_decoder.NAME_LENGTH:
                                 hdr2 + roi_decoder.NAME_LENGTH + 4], "big")
    return blob[offset:offset + 2 * length].decode("utf-16-be")


def _blank_image():
    import numpy as np

    from pyfiji.ij1.image_plus import ImagePlus

    return ImagePlus.from_array("blank", np.zeros((4, 4), dtype=np.uint8))


# ------------------------------------------------------- 1. against the committed reference
def test_every_recipe_is_built_identically_on_both_sides():
    """`env.roi.<kind>` and `env.attrs.<kind>` — two groups, and the second is the one that
    earns its keep.

    This row reads no pixels, so there is no `env.pixels.*` group to mirror and the specimen
    is a selection and a filename instead. The geometry group is `xy_writer`'s; the attribute
    group is new here and is why it exists: everything this row does below the chooser is
    `RoiEncoder`, and a specimen that differed only in its `scaleStrokeWidth` would produce a
    blob differing only in bit 8192 of one word. A geometry check would wave it through.

    **The integer boxes are derived and not copied**, which is what makes the assertion worth
    taking: three different rules produce them — `int_bounds`' area arm, `int_bounds`' line
    arm and `Roi(double,…)`'s truncate-and-ceiling — and a recipe that had copied the answers
    out of the env table would agree with the table by construction.
    """
    assert rws.mirror_check() == []
    assert len(rws.ROI_KINDS) == 19
    assert len(rws.CASES) == 24


def test_the_reference_records_every_case_and_only_noroi_threw():
    """24 cases, and the guard cells that say nothing reached the screen.

    `windows.open` counts **showing** windows. This class builds no `java.awt.Window` at all —
    `SaveDialog` returns from its constructor before it makes one and there is no
    `GenericDialog` on either side of it — so there is no `windows.constructed` cell here and
    nothing for a reader to mistake for a failed guard.
    """
    assert len(REFERENCE) == len(rws.CASES) == 24
    assert {r["case"] for r in REFERENCE} == set(rws.CASES)
    assert [r["case"] for r in REFERENCE if r["outcome"] != "OK"] == ["noroi"]
    assert _row("noroi")["message"] == "ROI required"
    assert ENV["threads.timed.out"] == "0"
    assert ENV["windows.open"] == "0"
    assert ENV["frames.up"] == "0"
    assert ENV["ij.instance"] == "<null>"
    assert ENV["ij.version"] == "1.54p"


def test_pyfiji_agrees_with_every_ungated_cell():
    """The comparison itself: 308 cells over 22 rows, 28 gated over two.

    Both gates are `ij1/roi_encoder.py`'s and predate this row — a `PointRoi`'s point type,
    size and counters and a sub-pixel polygon's second float copy of every vertex are things
    `roi_decoder` reads past, and a writer cannot round-trip what the reader discarded.
    `docs/wayfinder/roi-writer-rows.md` §5.
    """
    cells, diffs, gated, per_column = rws.grade(REFERENCE)
    assert diffs == []
    assert (cells, gated) == (308, 28)
    assert per_column == {}
    assert set(rws.GATED) == {"point", "polyf"}


def test_the_gated_rows_are_refused_by_name_and_not_silently_answered():
    """A gated row that quietly produced bytes would be a port claiming a format it has not
    read.

    So the gates are checked from the other end: the port **raises**, each sentence names the
    `RoiEncoder` lines whose payload `roi_decoder` discards, and ij1's own bytes are recorded
    beside them so the cell is a measurement waiting on a mechanism.
    """
    for case, lines in (("point", "RoiEncoder.java:229-237"),
                        ("polyf", "RoiEncoder.java:130-144")):
        with pytest.raises(roi_encoder.NotTranscribed) as excinfo:
            roi_encoder.save_as_byte_array(rws.make_roi(case))
        assert lines in str(excinfo.value)
        assert lines in rws.GATED[case]
    assert int(_row("point")["bytes1"]) == 144
    assert int(_row("polyf")["bytes1"]) == 164


# ------------------------------------------------------- 2. against the instrument groups
def test_the_chooser_answers_the_basename_and_never_adds_an_extension():
    """`env.sdname.<fname>` — five basenames through a real `SaveDialog`.

    `write_roi` takes `pathlib`'s `name` where ij1 takes `sd.getFileName()`, and that is a
    claim about the **one mechanism this row refuses at**, so it is asserted where it can be:
    the oracle drives a real `SaveDialog` under the same macro options each case uses and
    records what it answers.

    The group would also be the thing that caught `setExtension` running. It does not run —
    `SaveDialog.java:28`'s `if (isMacro()) return;` is three lines above `:31`'s
    `defaultName = setExtension(defaultName, extension)` — and `rect.txt` coming back as
    `rect.roi` is exactly what that failure would look like.
    """
    sampled, agreed, unexpected = rws.name_check()
    assert unexpected == []
    assert (sampled, agreed) == (5, 5)
    assert ENV["sdname.rect.txt"] == "rect.txt"
    assert ENV["sdname.rect.ROI"] == "rect.ROI"
    assert ENV["sdname..roi"] == ".roi"


def test_the_group_colour_in_the_env_table_is_this_jvms_and_the_specimen_does_not_use_it():
    """`Roi.setGroup` reaches the filesystem, and the reference says so rather than baking it
    in.

    `setGroup(n>0)` calls `setStrokeColor(getGroupColor(n))` (`Roi.java:1891-1892`), which
    opens `IJ.getDir("luts")+"Glasbey.lut"` and falls back to `Roi.getColor()` when it is not
    there (`:1901-1918`). Under `jjs` with `user.dir` at the repo it is never there, so
    `env.groupcolor` **is** `env.roicolor` — the fallback, recorded — and what a real Fiji
    install would have handed back is a different colour that no graded cell may depend on.

    So the `group` specimen overwrites it with an explicit green, and the byte that case is
    about is the group at the end of header2. Both cells are recorded and neither is graded,
    which is the only honest arrangement for a measurement an install decides.
    """
    assert ENV["groupcolor"] == ENV["roicolor"] == "ffffff00"
    assert ENV["attrs.group"].split(";")[7] == "ff00ff00"
    blob = _blob("group", "hex1")
    hdr2 = int.from_bytes(blob[roi_decoder.HEADER2_OFFSET:roi_decoder.HEADER2_OFFSET + 4],
                          "big")
    assert blob[hdr2 + roi_decoder.GROUP] == 7


# ---------------------------------------------------------------- the mutation pass
def _disagreeing_cells() -> int:
    """The metric: reference rows **and** both instrument groups.

    Two of the six mutants below are decisions inside a *specimen* rather than inside a file —
    `Roi.set_fill_color`'s second assignment is one — and they move `mirror_check` as well as
    a blob. A metric that counted graded cells alone would still catch that one, but it would
    understate it by exactly the cell that says what went wrong, which is the cell a person
    reads first.
    """
    return (len(rws.grade(REFERENCE)[1]) + len(rws.mirror_check())
            + len(rws.name_check()[2]))


_write_roi = rw.write_roi
_stripped = rw.stripped_name
_encoder_write = roi_encoder._write
_set_fill = roi_module.Roi.set_fill_color


def _rename_before_the_write(imp, path):
    """`:51` hoisted above `:48` — the selection named *before* the blob is built.

    One statement moved four lines, and it is the whole of §2: `RoiEncoder.java:89` would
    then read the new name on the first save and every case's two files would be identical.
    """
    roi = imp.roi
    if roi is None:
        raise ValueError("ROI required")
    target = pathlib.Path(str(path))
    roi.name = rw.stripped_name(target.name)
    return roi_encoder.write(roi, target)


def _no_rename(imp, path):
    """`:49-51` deleted — the writer with nothing after it, which is the sibling row's shape."""
    roi = imp.roi
    if roi is None:
        raise ValueError("ROI required")
    return roi_encoder.write(roi, pathlib.Path(str(path)))


def _always_strips(name: str) -> str:
    """`:49`'s test dropped — `substring(0, length()-4)` on every filename."""
    return name[:-4]


def _never_strips(name: str) -> str:
    """`:50` dropped — the filename kept whole, extension and all."""
    return name


def _promotion_is_a_local(roi):
    """`:82-83`'s `roi.enableSubPixelResolution()` promoting into a local instead.

    The blob is unchanged — this is what `ij1/roi_encoder.py` did until #430 and its 35-blob
    reference could not see it, because a table of blobs has no cell for *what the selection
    is afterwards*.
    """
    saved = (roi.bounds, roi.sub_pixel)
    try:
        return _encoder_write(roi)
    finally:
        roi.bounds, roi.sub_pixel = saved


def _fill_keeps_the_stroke(self, colour):
    """`Roi.setFillColor:1986-1987` dropped — a plain assignment to one field."""
    self.fill_color = colour


MUTANTS_WORTH = {
    # **Sixty over twenty rows, three cells each, and every one of them is the *first* blob**
    # — `bytes1`, `md51`, `hex1`. Nothing else moves: the row ends in the same place either
    # way, with the same name and the same selection, and what changes is the file it leaves
    # behind on the first click. Two of the twenty-two ungraded rows do not move, and neither
    # is an exception: `noroi` never reaches the write, and `bare`'s stripped name is the
    # empty string, so `roiNameSize` is 0 before and after and its two blobs were already
    # identical.
    "the rename runs before the write": (
        {"write_roi": _rename_before_the_write}, rw, 60),
    # **A hundred and two over twenty-one rows**, which is every row that writes a file.
    # `:49-51` deleted is the sibling row's shape — `XYWriter` has nothing after its writer at
    # all — and it costs five cells on twenty of them (the whole second blob, `bytes2`/`md52`/
    # `hex2`, and both names) and **two** on `bare`, whose names move from `<empty>` to
    # `<null>` while its blobs stay where they were. That two is the sharpest cell in the
    # pass: it is a row where the rename is observable *only* in the selection, because the
    # name it sets is one the format cannot write down.
    "the rename is dropped entirely": (
        {"write_roi": _no_rename}, rw, 102),
    # **Fifteen over three rows, and the fourth filename case cannot tell.** `endsWith` is the
    # test and `length()-4` is the arithmetic, so dropping the test moves only the filenames
    # that do not end in `.roi` — `rect.txt`, `rect.ROI` and `selection`, five cells each.
    # `bare` is `.roi`, whose unconditional strip is the *same answer* the conditional one
    # gives, so the case built to make `:50` degenerate is also the one blind to `:49`.
    "the extension is stripped unconditionally": (
        {"stripped_name": _always_strips}, rw, 15),
    # **Ninety over eighteen rows, and it is the complement of the mutant above, exactly.**
    # Eighteen `.roi`-named cases keep four characters they should have lost — the name, the
    # name tail and the second blob's three cells — and the three filename cases are
    # untouched, because none of them was being stripped. 3 + 18 is the twenty-one rows the
    # deletion above moves, so the two halves of `:49-50` partition the table between them
    # with nothing counted twice and nothing missed.
    "the extension is never stripped": (
        {"stripped_name": _never_strips}, rw, 90),
    # **Two, both on `huge`, and no byte among them.** This is what `ij1/roi_encoder.py` did
    # before this landing and what its 35-blob reference was structurally unable to see: the
    # promotion at `:82-83` is `roi.enableSubPixelResolution()`, a mutation of the caller's
    # selection, and a port that promoted into a local wrote ij1's bytes and left a different
    # object behind. `roi1` and `roi2` are the two cells; there is no third, because nothing
    # else in the table has a box past 60000.
    "the overflow promotion is a local and not the selection": (
        {"_write": _promotion_is_a_local}, roi_encoder, 2),
    # **Five, and one of them is `attrs.fill` rather than a byte.** `setFillColor` nulls the
    # stroke colour on an area selection (`Roi.java:1986-1987`), so a plain assignment builds
    # a rectangle carrying both colours — which ij1 cannot make — and the four graded cells
    # are `fill`'s two blobs and their digests. `linefill` moves nothing: a line is not an
    # area, so the statement never fires on it and the two cases are each other's control.
    "setFillColor keeps the stroke colour": (
        {"set_fill_color": _fill_keeps_the_stroke}, roi_module.Roi, 5),
}


@pytest.mark.parametrize("name", sorted(MUTANTS_WORTH))
def test_a_mutant_of_one_decision_moves_the_cells_it_is_pinned_at(name):
    """Six one-decision changes, and what each costs in cells.

    All six move something, which is not the usual outcome here and is worth naming: this row
    has no arm that only one unbuilt specimen could reach, because every case drives the whole
    of it twice. What is recorded beside each number is *which cases moved*, because that is
    the part a count cannot say — and in three entries the interesting half is a case that did
    **not** move.
    """
    patch, target, cells = MUTANTS_WORTH[name]
    saved = {attr: getattr(target, attr) for attr in patch}
    for attr, value in patch.items():
        setattr(target, attr, value)
    try:
        moved = _disagreeing_cells()
    finally:
        for attr, value in saved.items():
            setattr(target, attr, value)
    assert moved == cells
    assert _disagreeing_cells() == 0, "and the modules are put back"


# --------------------------------------------------------------- 3. against nothing at all
def test_saving_the_same_selection_twice_writes_two_different_files():
    """§2: the row has no fixed point until the third click.

    `RoiEncoder.java:89` reads `roi.getName()` for the name it embeds, and `:51` sets that
    name *after* the blob is written. So the first file of an unnamed selection has no name
    tail and the second, of the same untouched selection to the same path, has one — 128 bytes
    against 136 for a plain rectangle, and the difference is the four UTF-16 characters of the
    filename plus the two header2 fields that point at them.
    """
    assert _row("rect")["name0"] == "<null>"
    assert (int(_row("rect")["bytes1"]), int(_row("rect")["bytes2"])) == (128, 136)
    assert _row("rect")["md51"] != _row("rect")["md52"]
    assert _name_in(_blob("rect", "hex1")) == ""
    assert _name_in(_blob("rect", "hex2")) == "rect"
    assert _row("rect")["name1"] == _row("rect")["name2"] == "rect"
    # Twenty-two of the twenty-three cases that write a file move. The one that does not is
    # named below and it is not an exception to the mechanism.
    written = [r for r in REFERENCE if r["bytes1"] != "-1"]
    moved = [r["case"] for r in written if r["md51"] != r["md52"]]
    assert len(written) == 23 and len(moved) == 22
    assert set(r["case"] for r in written) - set(moved) == {"bare"}


def test_the_one_file_that_does_not_move_is_the_one_whose_name_is_the_empty_string():
    """`bare` — a file called `.roi`, whose stripped name is `""`.

    `:49`'s `endsWith(".roi")` is true and `:50`'s `substring(0, length()-4)` leaves nothing,
    so `:51` sets the name to the empty string. `RoiEncoder.java:90-91` computes
    `roiNameSize = roiName.length()*2`, which is **0** for it exactly as for `null` — so the
    second blob is byte for byte the first, and this is the one case where saving twice is
    idempotent.

    It is not the same state as unnamed, and `:39-40` is where the difference shows: a
    selection whose name is `""` is not `null`, so the *next* chooser defaults to an empty
    filename rather than to the image's title.
    """
    assert _row("bare")["fname"] == ".roi"
    assert _row("bare")["name0"] == "<null>"
    assert _row("bare")["name1"] == _row("bare")["name2"] == "<empty>"
    assert _row("bare")["md51"] == _row("bare")["md52"]
    assert int(_row("bare")["bytes1"]) == int(_row("bare")["bytes2"]) == 128
    assert rw.stripped_name(".roi") == ""
    # And the port's own two halves agree about it: an empty name is falsy, so
    # `roi_encoder._write`'s `if roi.name` gives the same zero-length tail ij1 computes.
    assert _name_in(_blob("bare", "hex2")) == ""


def test_a_selection_that_already_had_a_name_loses_it_to_the_filename():
    """`named` — the sharpest consequence of `:51`, and the one a user would meet first.

    The selection is called `spot`. The first file says `spot`, because `:89` read the name
    before `:51` moved it. The selection is then called `named`, after the file — so the blob
    on disk and the ROI on screen disagree about what the selection is called until the next
    save, which is what the second file is.

    Nothing asks. There is no prompt between `:48` and `:51` and nothing in the class reads
    the old name again.
    """
    assert ENV["attrs.named"].split(";")[0] == "spot"
    assert _row("named")["name0"] == "spot"
    assert _name_in(_blob("named", "hex1")) == "spot"
    assert _row("named")["name1"] == "named"
    assert _name_in(_blob("named", "hex2")) == "named"
    assert (int(_row("named")["bytes1"]), int(_row("named")["bytes2"])) == (136, 138)


def test_a_selection_past_60000_is_promoted_by_the_save_and_its_header_box_is_wrong():
    """§3: `RoiEncoder.java:82-83` mutates the selection it was handed.

    `new Roi(70000,1,10,10)` has a box the format's four **signed shorts** cannot hold, so the
    encoder calls `enableSubPixelResolution()` on it — rewriting `bounds` and setting
    `subPixel` — and then writes the true coordinates as four float32s at 18..33. The shorts
    are written anyway and wrap: `left` is `70000 & 0xFFFF`, which is 4464.

    So the only correct record of where this selection was is a field that exists **because**
    the promotion fired, and the selection on the image is sub-pixel afterwards where it was
    not before. `roi0` against `roi1` is the one pair in the table that differ.
    """
    assert _row("huge")["roi0"] == "Rectangle;70000,1,10,10;false"
    assert _row("huge")["roi1"] == _row("huge")["roi2"] == "Rectangle;70000,1,10,10;true"
    moved = [r["case"] for r in REFERENCE if r["roi0"] != r["roi1"]]
    assert moved == ["huge"]
    blob = _blob("huge", "hex1")
    assert int.from_bytes(blob[roi_decoder.LEFT:roi_decoder.LEFT + 2], "big") == 4464
    assert 70000 & 0xFFFF == 4464
    assert struct.unpack(">ffff", blob[roi_decoder.XD:roi_decoder.XD + 16]) == (
        70000.0, 1.0, 10.0, 10.0)
    options = int.from_bytes(blob[roi_decoder.OPTIONS:roi_decoder.OPTIONS + 2], "big")
    assert options == roi_decoder.SUB_PIXEL_RESOLUTION
    # And the port promotes the selection rather than a local, which is what #430 changed.
    roi = rws.make_roi("huge")
    roi_encoder.save_as_byte_array(roi)
    assert roi.sub_pixel is True and roi.bounds == (70000.0, 1.0, 10.0, 10.0)


def test_an_area_selection_cannot_carry_both_colours_and_a_line_can():
    """§4: `Roi.setFillColor:1986-1987`, measured as two files.

    `fill` and `linefill` are the **same two setters in the same order** — `setStrokeColor`
    red, then `setFillColor` blue — on a rectangle and on a line. The rectangle ends with no
    stroke colour, because `setFillColor` nulls it for anything `isArea()`; the line keeps
    both, because a line is not an area.

    `RoiEncoder.java:296-301` writes the two as independent `putInt`s, so the pair is the
    measurement that says those two writes can never both fire for a rectangle.
    """
    assert ENV["attrs.fill"].split(";")[7:9] == ["-", "ff0000ff"]
    assert ENV["attrs.linefill"].split(";")[7:9] == ["ffff0000", "ff0000ff"]
    for case, stroke, fill in (("fill", 0, 0xFF0000FF),
                               ("linefill", 0xFFFF0000, 0xFF0000FF)):
        blob = _blob(case, "hex1")
        got_stroke = int.from_bytes(
            blob[roi_decoder.STROKE_COLOR:roi_decoder.STROKE_COLOR + 4], "big")
        got_fill = int.from_bytes(
            blob[roi_decoder.FILL_COLOR:roi_decoder.FILL_COLOR + 4], "big")
        assert (got_stroke, got_fill) == (stroke, fill), case
    # The port's own setter, asked directly on one of each.
    rect = roi_module.Roi(x=3, y=2, width=7, height=5, type=roi_module.RECTANGLE,
                          stroke_color=(255, 0, 0))
    rect.set_fill_color((0, 0, 255))
    assert rect.stroke_color is None and rect.fill_color == (0, 0, 255)
    line = roi_module.Roi(x=1, y=1, width=11, height=8, type=roi_module.LINE,
                          bounds=(1.0, 1.0, 12.0, 9.0), stroke_color=(255, 0, 0))
    line.set_fill_color((0, 0, 255))
    assert line.stroke_color == (255, 0, 0) and line.fill_color == (0, 0, 255)


def test_a_stroke_width_sets_the_scale_bit_and_that_is_one_field_answering_two_questions():
    """`stroke` — `setStrokeWidth(3.5)` moves `scaleStrokeWidth` too (`Roi.java:2076-2078`).

    Options bit 8192 in the blob, and the width itself lands **twice**: as an `(int)` cast at
    `STROKE_WIDTH` and as the float in header2, which `roi_encoder._save_stroke_width_and_colour`
    already names. This case is what holds that pair down through a real file rather than
    through a byte array.
    """
    assert ENV["attrs.stroke"].split(";")[3:6] == ["3.5", "true", "true"]
    blob = _blob("stroke", "hex1")
    options = int.from_bytes(blob[roi_decoder.OPTIONS:roi_decoder.OPTIONS + 2], "big")
    assert options == roi_decoder.SCALE_STROKE_WIDTH == 8192
    assert int.from_bytes(blob[roi_decoder.STROKE_WIDTH:roi_decoder.STROKE_WIDTH + 2],
                          "big") == 3
    hdr2 = int.from_bytes(blob[roi_decoder.HEADER2_OFFSET:roi_decoder.HEADER2_OFFSET + 4],
                          "big")
    assert struct.unpack(">f", blob[hdr2 + roi_decoder.FLOAT_STROKE_WIDTH:
                                    hdr2 + roi_decoder.FLOAT_STROKE_WIDTH + 4])[0] == 3.5


def test_the_classs_own_exception_cannot_be_reached_from_the_menu_it_is_on():
    """`:37-38` against `:21`.

    `setup` returns `ROI_REQUIRED`, so `PlugInFilterRunner` answers a selectionless image
    before `run` is called and the throw is reachable only by a caller holding the
    `ImagePlus`. `noroi` is that caller, and it is the one row in the reference ij1 answers by
    raising rather than by writing.
    """
    from pyfiji.ij1 import plugin_filter

    assert rw.SETUP_FLAGS == (plugin_filter.DOES_ALL + plugin_filter.ROI_REQUIRED
                              + plugin_filter.NO_CHANGES)
    assert rw.SETUP_FLAGS & plugin_filter.ROI_REQUIRED
    assert _row("noroi")["outcome"] == "THREW"
    assert _row("noroi")["bytes1"] == _row("noroi")["bytes2"] == "-1"
    with pytest.raises(ValueError, match="ROI required"):
        rw.RoiWriter().save_roi(_blank_image())
    with pytest.raises(ValueError, match="ROI required"):
        rw.write_roi(_blank_image(), REPO / "build" / "unreached.roi")


def test_the_catch_wraps_a_write_this_door_cannot_reach():
    """`:27-32`, and the arm it guards is reachable from `write_roi`'s callers only.

    ij1's `catch (IOException)` wraps the whole of `saveRoi`, write included; PyFiji's
    `save_roi` stops at the chooser four statements before the write, so nothing this door
    does can raise an `OSError`. Transcribed rather than dropped, and graded by supplying the
    failure the door cannot produce — `CONTEXT.md`'s twelfth caution: the rule is asserted
    over every state and the wiring can only supply one.
    """
    from pyfiji.ij1.ij import IJ

    writer = rw.RoiWriter()
    writer.imp = _blank_image()
    saved = rw.RoiWriter.save_roi
    IJ.logs.clear()
    try:
        rw.RoiWriter.save_roi = lambda self, imp: (_ for _ in ()).throw(
            OSError("disk full"))
        assert writer.run() is None
    finally:
        rw.RoiWriter.save_roi = saved
    assert IJ.get_error_message() == "disk full"
    # And through the door it is on, the refusal is what comes out instead.
    writer.imp.roi = rws.make_roi("rect")
    with pytest.raises(NotTranscribed):
        writer.run()


# ---------------------------------------------------------------- 4. against ij1's source
def test_the_chooser_is_the_fourth_statement_and_three_statements_follow_the_write():
    """`RoiWriter.java:35-52` read out of the pinned tree.

    The whole finding is a line count: three statements above the chooser and four below it,
    of which the last three are not the write. `XYWriter.saveXYCoordinates` one props line
    below has two above and nothing after.
    """
    source = _java("ij/plugin/filter/RoiWriter.java")
    assert source[34].strip().startswith("public void saveRoi(ImagePlus imp)")
    assert source[35].strip() == "Roi roi = imp.getRoi();"
    assert source[37].strip() == 'throw new IllegalArgumentException("ROI required");'
    assert source[38].strip() == "String name = roi.getName();"
    assert source[40].strip() == "name = imp.getTitle();"
    assert 'new SaveDialog("Save Selection...", name, ".roi")' in source[41]
    assert source[46].strip() == "RoiEncoder re = new RoiEncoder(dir+name);"
    assert source[47].strip() == "re.write(roi);"
    assert source[48].strip() == 'if (name.endsWith(".roi"))'
    assert source[49].strip() == "name = name.substring(0, name.length()-4);"
    assert source[50].strip() == "roi.setName(name);"
    assert source[20].strip() == "return DOES_ALL+ROI_REQUIRED+NO_CHANGES;"
    # And the class builds no dialog of any kind, which is what makes the gap one deep.
    assert not [line for line in source if "GenericDialog" in line]
    # The sibling row, for the contrast the module docstring draws: nothing after its writer.
    sibling = _java("ij/plugin/filter/XYWriter.java")
    assert sibling[61].strip() == "pw.close();"
    assert not [line for line in sibling[62:] if "roi." in line]


def test_the_encoder_reads_the_name_before_the_row_writes_it():
    """`RoiEncoder.java:89` against `RoiWriter.java:51` — the two statements §2 is about.

    They are in different files and neither mentions the other. The order is decided by the
    call at `:48`, which is one line above the rename.
    """
    encoder = _java("ij/io/RoiEncoder.java")
    assert encoder[88].strip() == "roiName = roi.getName();"
    assert encoder[90].strip() == "roiNameSize = roiName.length()*2;"
    assert encoder[81].strip().startswith("if (r.width>60000")
    assert encoder[82].strip() == "roi.enableSubPixelResolution();"
    base = _java("ij/gui/Roi.java")
    assert base[2637].strip() == "public void enableSubPixelResolution() {"
    assert base[2639].strip() == "subPixel = true;"
    assert base[1983].strip() == "public void setFillColor(Color color) {"
    assert base[1985].strip() == (
        "if (fillColor!=null && (isArea()&&!(this instanceof TextRoi)))")
    assert base[1986].strip() == "strokeColor=null;"


def test_the_macro_arm_returns_before_the_extension_is_applied():
    """`SaveDialog.java:28-29` against `:31` — three lines, and they are why the filename
    cases work.

    A chooser that had run `setExtension` would hand `rect.roi` back for a driven `rect.txt`,
    and `:49`'s test would never see a filename that does not end in `.roi`.
    """
    source = _java("ij/io/SaveDialog.java")
    assert source[27].strip() == "if (isMacro())"
    assert source[28].strip() == "return;"
    assert source[30].strip() == "defaultName = setExtension(defaultName, extension);"
    assert source[80].strip().startswith("public static String setExtension")


# ---------------------------------------------------------------- 5. against the menu
def test_the_row_is_registered_at_the_props_entry_the_module_names():
    """`IJ_Props.txt`'s `save14`, one line above the row that landed before it."""
    props = (REPO / "src" / "pyfiji" / "ij1" / "IJ_Props.txt").read_text(encoding="utf-8")
    assert 'save14="Selection...",ij.plugin.filter.RoiWriter' in props
    assert 'save15="XY Coordinates...",ij.plugin.filter.XYWriter' in props
    assert set(rw.MENU_GAPS) == {"Selection..."}
    assert not hasattr(rw, "MENU_ROWS")


def test_the_row_refuses_at_the_chooser_and_says_so_once():
    """One sentence, one raiser — `avi_writer._refuse`'s contract.

    `ij.io.SaveDialog` is first in the sentence because that is what
    `command_survey.MECHANISM_NAMES` matches on, and a sentence that buried it would drop the
    row out of the mechanism queue silently.
    """
    sentence = rw.NOT_TRANSCRIBED_SENTENCE
    assert sentence.startswith("ij.io.SaveDialog")
    assert "RoiWriter.saveRoi:42" in sentence
    assert rw.MENU_GAPS["Selection..."] is sentence
    imp = _blank_image()
    imp.roi = rws.make_roi("rect")
    with pytest.raises(NotTranscribed) as excinfo:
        rw.RoiWriter().save_roi(imp)
    assert str(excinfo.value) == f"PyFiji has no {sentence} yet"


def test_the_chooser_entrys_labels_are_counted_off_the_queue_and_not_off_a_sentence():
    """`ij.io.SaveDialog` now holds **eighteen** labels, fifteen of them `File ▸ Save As`.

    Derived rather than recited, and `tests/test_xy_writer.py` says why in full: the ordinals
    in `tests/test_command_registry.py`'s queue comments do not all count the same thing, so
    an arrival that added its own to the sequence would be extending a run of numbers that
    were never one series. `cs.live_refusals()` owns the count and this reads it.

    **Seventeen to eighteen with [#373](https://github.com/aseeber/PyFiji/issues/373)**,
    `save16`, the props line two below this row's — so three consecutive props lines have now
    joined this entry from three consecutive tickets, and the number moved without a word of
    this docstring having to be trusted.
    """
    labels = {label for label, mechanism in cs.live_refusals().items()
              if "ij.io.SaveDialog" in mechanism}
    assert "Selection..." in labels
    assert len(labels) == 18
    save_as = labels - {"Save", "Install... ", "Save XY Coordinates..."}
    assert len(save_as) == 15


def test_the_row_is_on_screen_and_does_not_run():
    """The walk finds the module and the label is registered as a gap rather than as a row.

    `MECHANISM_GAPS` is the table the walk *writes*, so reading it here is reading what a
    click would meet rather than what this module declares — and `COMMANDS` holds the label
    too, bound to `NeedsMechanism` rather than to a class, which is what *on screen and does
    not run* means in this registry.
    """
    assert "Selection..." in cs.live_refusals()
    assert executer.MECHANISM_GAPS.get("Selection...") == rw.NOT_TRANSCRIBED_SENTENCE
    command, argument = executer.COMMANDS["Selection..."]
    assert command is executer.NeedsMechanism
    assert argument == rw.NOT_TRANSCRIBED_SENTENCE


def test_the_format_this_row_writes_has_had_a_reader_since_60_and_a_writer_since_123():
    """The two halves were built years of tickets before the row that puts either on a menu.

    `roi_decoder` is [#60](https://github.com/aseeber/PyFiji/issues/60) and `roi_encoder` is
    [#123](https://github.com/aseeber/PyFiji/issues/123), and until this ticket the encoder
    had exactly one door — `save_as_byte_array`, `:65-78` — because its only caller was
    `file_saver`, which puts the blob inside a TIFF tag. `RoiWriter:47-48` wants a file, so
    `roi_encoder.write` is `:54-62` and the difference between the two is where the bytes go.

    Asserting it here rather than in `tests/test_roi_encoder.py` because the new door is this
    row's need: nothing else in the tree writes a standalone `.roi`.
    """
    assert roi_encoder.write.__doc__.startswith("`RoiEncoder.write(Roi)`, `:54-62`")
    target = REPO / "build" / "roi-writer-py" / "door.roi"
    target.parent.mkdir(parents=True, exist_ok=True)
    roi = rws.make_roi("rect")
    written = roi_encoder.write(roi, target)
    assert written == target.read_bytes() == roi_encoder.save_as_byte_array(roi)
    # And what it wrote reads back as the selection it came from, through #60's half.
    back = roi_decoder.decode(written)
    assert back.bounds_rect() == roi.bounds_rect()
    assert back.type == roi.type
