"""`ij.plugin.filter.Writer`'s eleven `File ▸ Save As` rows — one dialog, not ten encoders.

[#449](https://github.com/aseeber/PyFiji/issues/449) owns the ten that are not `Tiff...`;
[#106](https://github.com/aseeber/PyFiji/issues/106) owned that one and the answer turned out
to be the same for all eleven. `docs/wayfinder/writer-rows.md` is the finding and
`docs/wayfinder/writer-reference.tsv` is the measurement.

WHAT THIS FILE GRADES
=====================
1. The committed reference, cell for cell, through `tools/writer_survey.py` — the same
   comparison `--compare` makes, so the ratchet is a test rather than a flag.
2. The **shape** of the reference: that exactly two of its sixty-six `asks` cases answer
   before the chooser, and which two. A run that agreed on every cell of a table that had
   quietly lost the split would be green and worthless.
3. The eleven `SaveDialog` titles and extensions, which the oracle could not measure — see
   §4 of the findings — re-derived here from the pinned tree under `build/ij1src/`.
4. Every module constant against the line it cites.
5. The registry: eleven rows split seven/four, four sentences, four mechanisms the survey's
   vocabulary knows. It was eleven/one and ten sentences until
   [#494](https://github.com/aseeber/PyFiji/issues/494) built the six plain-bytes writers;
   `tests/test_plain_writers.py` grades those six against ij1's own bytes and this file
   grades only where the submenu's rows now sit.

**No Fiji was launched and no window was opened.** The reference is `jjs -cp ij-1.54p.jar`
and `tools/fiji_locks.py --census` puts it in the *neither* bucket.

A NOTE ON SPELLING, WHICH IS THIS REPO'S MOST REPEATED TEST-FILE DEFECT
=======================================================================
Two instruments sweep every tracked file for prose written in their own vocabulary, and both
have been tripped by a test file's fixtures before ([#241](
https://github.com/aseeber/PyFiji/issues/241), [#235](
https://github.com/aseeber/PyFiji/issues/235)). So nothing here spells a refusal sentence and
nothing here types a `Foo.java:A-B` span: every assertion about one reads it off the module
that owns it, and every Java string this file needs is extracted from `build/ij1src` at run
time. The spans are taken apart with `split` rather than written, which is why
`_span` exists.
"""

from __future__ import annotations

import importlib
import io
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import writer_survey as survey                                      # noqa: E402

from pyfiji.ij1 import executer, file_saver, plugin_filter, writer   # noqa: E402
from pyfiji.ij1 import save_dialog as sd_module                      # noqa: E402
from pyfiji.ij1.file_saver import FileSaver                          # noqa: E402
from pyfiji.ij1.ij import IJ                                        # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                          # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

needs_tree = pytest.mark.skipif(
    not IJ1.exists(),
    reason="the pinned 1.54p source is not unpacked under build/ij1src")


def java(relative):
    return io.open(IJ1 / relative, encoding="utf-8", errors="replace").read()


def lines_of(text, span):
    """The source lines a `:A-B` span names, joined. `span` comes out of a module constant,
    never out of this file — see the header."""
    first, last = _span(span)
    return "\n".join(text.splitlines()[first - 1:last])


def _span(span):
    a, b = span.lstrip(":").split("-")
    return int(a), int(b)


@pytest.fixture(autouse=True)
def _clean_statics():
    """The JPEG quality is a module-level slot and `IJ`'s error message is another.

    `open_dialog.reset`'s reason: state that survives a test is a way for one test to decide
    another's outcome, and the `jpegq` group deliberately pushes the slot to 100 and 0.
    """
    file_saver.reset_jpeg_quality()
    IJ.get_error_message()
    yield
    file_saver.reset_jpeg_quality()
    IJ.get_error_message()


# --------------------------------------------------------- 1. the reference, cell for cell
def test_pyfiji_agrees_with_every_cell_of_the_committed_reference():
    """`tools/writer_survey.py --compare`, run as a test.

    The exit status and nothing else, because the survey already prints what disagreed and
    duplicating its diff here would give a second place for the comparison to be phrased.
    """
    assert survey.compare() == 0


def test_the_bytes_group_has_no_pyfiji_side_for_exactly_the_arms_that_still_refuse():
    """`writer_survey`'s `NO_ENCODER` sentinel, pinned to the table that decides it.

    `--compare` admits that sentinel wherever the arm raises, which is a reading of the code
    and would go on passing the day an encoder landed and somebody forgot to delete it. So
    the set it is admitted for is asserted here against `writer.PATH_ARMS` — the table that
    says which formats are still waiting — and against `BUILT_ARMS` from the other side.

    Today that is `gif` and `jpeg`, and the three arms with a PyFiji side are `tiff`, `zip`
    and `png`. A format that stops refusing and keeps the sentinel is red here; so is one
    that starts.

    **`png` left at [#572](https://github.com/aseeber/PyFiji/issues/572)**, and this test is
    where that shows as a *widening* rather than as a deletion: the group's 24 PNG cells had
    been excused by the sentinel and are now compared against Fiji's own bytes, which takes
    `--compare`'s exact-comparison count from 189 cells to 213. The sentence above predicted
    exactly this failure — *"a format that stops refusing and keeps the sentinel is red
    here"* — and it fired on the commit that made it true.

    **And `jpeg` left at [#628](https://github.com/aseeber/PyFiji/issues/628), which empties
    the sentinel outright**: no case in this group has a PyFiji side missing for want of an
    encoder, for the first time since #546 invented the three. The widening it bought found
    **two defects that the sentinel had been standing in front of**, and neither was in the
    JPEG encoder:

    * `png_writer._is_default_lut` answered **true** for an RGB plane, where
      `ImageProcessor.java:390-392` returns false before it looks at a ramp. Inert in
      `PNG_Writer`, live in `JpegWriter.java:51`, and the `rgb` specimen came out as a
      one-component JPEG where Fiji wrote three.
    * `writer_survey.bytes_row` produced every JPEG cell at quality 100, because the `jpegq`
      group runs first and leaves `FileSaver.jpegQuality` where its last case put it.

    So a sentinel that stands in for a comparison stands in for its **preconditions** too,
    and the second of those two had nothing to do with the format at all.
    """
    want = set(writer.PATH_ARMS) & set(survey.BYTE_ARGS)
    assert want == set()
    got = {row["case"] for row in survey.read_reference()
           if row["group"] == "bytes"
           and survey.case_answers(row).get(row["field"]) == survey.NO_ENCODER}
    assert got == want
    assert set(survey.BYTE_ARGS) - want == {"tiff", "zip", "png", "gif", "jpeg"}
    assert {"tiff"} | (set(writer.BUILT_ARMS) & set(survey.BYTE_ARGS)) == {
        "tiff", "zip", "png", "gif", "jpeg"}
    # **And `gif` wears a sentinel of its own, which is the fourth and the first about
    # an arm** ([#606](https://github.com/aseeber/PyFiji/issues/606)). The arm is built
    # and five of the six specimens are single-slice, where `GifWriter.java:46` sends
    # the write to `javax.imageio`. Asserted from both sides: the cases wearing
    # `OTHER_ARM` are exactly `{"gif"}`, and the one specimen that is a stack is the one
    # specimen compared byte for byte.
    other = {row["case"] for row in survey.read_reference()
             if row["group"] == "bytes"
             and survey.case_answers(row).get(row["field"]) == survey.OTHER_ARM}
    assert other == {"gif"}
    compared = {row["specimen"] for row in survey.read_reference()
                if row["group"] == "bytes" and row["case"] == "gif"
                and row["field"] == "hex"
                and survey.case_answers(row).get("hex") != survey.OTHER_ARM}
    assert compared == {"g8stack"}


def test_the_reference_is_the_shape_its_finding_claims():
    """Sixty-six `asks` cases, and **exactly two** answer before the chooser.

    This is the assertion the ruling rests on, and it is separate from the cell-for-cell
    comparison on purpose: a reference that lost the split — every arm asking, or none —
    would still compare green against a PyFiji that had lost it the same way. Here the
    claim is about ij1's table alone.
    """
    rows = survey.read_reference()
    asks = [r for r in rows if r["group"] == "asks" and r["field"] == "asked"]
    assert len(asks) == len(writer.ARGUMENTS) * len(survey.SPECIMEN_ORDER)
    before = {(r["case"], r["specimen"]) for r in asks if r["value"] == "no"}
    assert before == {("fits", "rgb"), ("lut", "rgb")}


def test_every_case_key_in_the_reference_is_unique_per_field():
    """A key that is not unique is a hole with no symptom — #444's lesson.

    `case_answers` memoises on `(group, case, specimen)`, so two cases sharing a key would
    silently grade the second against the first's answers.
    """
    seen = set()
    for row in survey.read_reference():
        key = (row["group"], row["case"], row["specimen"], row["field"])
        assert key not in seen, f"duplicate cell {key}"
        seen.add(key)


def test_the_env_table_says_the_run_measured_ij1_and_not_this_desktop():
    """The two preference readings `--measure` refuses on, asserted against the committed
    table so that a reference taken on a dirtier JVM cannot land quietly."""
    env = survey.read_env()
    assert env["prefs.keysBefore"] == "0"
    assert env["prefs.keysAfterJpegq"] == "0", (
        "the JPEG quality would be this machine's file rather than ij1's default")
    assert env["prefs.keysBeforeAsks"] == "0", (
        "the guard group no longer witnesses that those two arms built no SaveDialog")
    assert env["ij.instance"] == "false"
    assert env["cases.threw"] == "0"
    # The one that is *true*, and it is the finding of §3 rather than a failure: the chooser
    # loads the preferences, so a run that had not loaded them by the end would mean the
    # `asks` group never reached one.
    assert env["prefs.loadedByAsks"] == "true"
    # `asks` sets one per argument per specimen; `bytes`
    # ([#546](https://github.com/aseeber/PyFiji/issues/546)) sets one per format per specimen
    # **twice**, because every one of its cases is written a second time 2.1 s later. Both
    # terms are `len()`s of the tables they count, so an argument or a format joining either
    # group moves this line without anybody editing it.
    assert env["options.set"] == str(
        len(writer.ARGUMENTS) * len(survey.SPECIMEN_ORDER)
        + 2 * len(survey.BYTE_ARGS) * len(survey.SPECIMEN_ORDER))
    assert env["bytes.gapMs"] == "2100", (
        "a gap under 2 s cannot guarantee two DOS timestamps differ, and the `diff` cells "
        "are the whole evidence that a ZIP's clock bytes are the only ones that move")
    assert env["bytes.cases"] == str(len(survey.BYTE_ARGS) * len(survey.SPECIMEN_ORDER))
    # Four of the five formats are a function of the image and one is not. Read off the
    # reference rather than spelled, so the day a sixth format joins the group this says what
    # the measurement says.
    assert env["bytes.stable"] == str(sum(
        1 for r in survey.read_reference()
        if r["group"] == "bytes" and r["field"] == "diff" and r["value"] == "none"))


# ------------------------------------------- 2. the two rows that answer before the chooser
@pytest.mark.parametrize("arg, message_owner", [("fits", "FITS Writer"),
                                                ("lut", "FileSaver")])
def test_the_two_guarded_arms_answer_an_rgb_image_with_no_chooser(arg, message_owner):
    """`saveAsFits()` and `saveAsLut()` on an RGB image: `false`, a message, and no raise.

    The titles differ and that is the point of the parametrisation — `okForFits` calls
    `IJ.error` itself while `saveAsLut` goes through `FileSaver`'s private helper, so two
    rows of one submenu refuse the same image under two window titles. The strings are read
    off the reference rather than typed.
    """
    imp = survey.build("rgb")
    IJ.get_error_message()
    assert getattr(FileSaver(imp), writer.ARGUMENTS[arg])() is False
    expected = [r["value"] for r in survey.read_reference()
                if r["group"] == "asks" and r["case"] == arg
                and r["specimen"] == "rgb" and r["field"] == "error"]
    assert IJ.get_error_message() == expected[0]
    assert message_owner in java("io/FileSaver.java")


@pytest.mark.parametrize("arg", sorted(writer.ARGUMENTS))
def test_every_other_arm_reaches_the_chooser_and_stops_for_want_of_a_dialog(arg):
    """Nine of eleven on a grayscale image, and all eleven when the guards cannot fire.

    **Rewritten by [#482](https://github.com/aseeber/PyFiji/issues/482), and the rewrite is
    the whole of what that ticket did to this class.** It used to read *"raises at the
    chooser and names it"*, and asserted the refusal contained the mechanism
    `MECHANISM_NAMES` declared. There is no such mechanism now: the chooser is transcribed
    and `MECHANISM_NAMES` retired the name.

    What is asserted instead is the statement the arm reaches with no toolkit installed —
    `SaveDialog.save`'s AWT arm at `:189-236`, refusing because `ui/save_dialog.install` has
    not run. That is a refusal *inside* a transcription rather than a refusal *of* one, and
    the difference is visible in the sentence: it names an installer, not a class.
    """
    assert "ij.io." + "SaveDialog" not in dict(cs.MECHANISM_NAMES)
    with pytest.raises(NotTranscribed, match="ui/save_dialog.install"):
        getattr(FileSaver(survey.build("g8")), writer.ARGUMENTS[arg])()


@pytest.mark.parametrize("arg", sorted(writer.ARGUMENTS))
def test_the_path_arms_split_into_four_that_refuse_and_seven_that_write(arg, tmp_path):
    """A caller who supplies a path is waiting on the encoder — for the three that are left.

    `Converter`'s pattern, and the half of it #449 did **not** move: what moved is which
    sentence a caller with *no* path gets.

    **[#494](https://github.com/aseeber/PyFiji/issues/494) split the parametrisation.** Six
    arms stopped waiting on an encoder, so a single assertion over all eleven would now have
    to be one that is true of a refusal *and* of a write, which is no assertion at all. The
    fork is read off `writer.BUILT_ARMS` rather than spelled here, so an arm moving between
    the two tables moves which half of this test it takes with it. Both halves are asserted:
    a built arm writes a file whose first byte exists, and a gap arm raises naming its class.

    **`zip` is the eighth and the one that does not write where it was told**
    ([#546](https://github.com/aseeber/PyFiji/issues/546)): `saveAsZip` appends `.zip` to the
    path it was handed (`FileSaver.java:298-299`), so the file is beside the name rather than
    at it. A `stat` on the argument would read this arm as having written nothing, which is
    the same trap `writer_reference.js` lists a directory to avoid — so this half globs the
    directory rather than naming the file.
    """
    method = writer.ARGUMENTS[arg]
    if arg == "tiff" or arg in writer.BUILT_ARMS:
        target = tmp_path / arg
        target.mkdir()
        path = target / f"x{arg}.dat"
        # **`gif` is the ninth and the first built arm whose class still refuses on an
        # arm** ([#606](https://github.com/aseeber/PyFiji/issues/606)):
        # `GifWriter.java:46` sends a one-slice image to `javax.imageio` and a stack to
        # `AnimatedGifEncoder2`, and only the second is transcribed. So the written half
        # is driven with a stack, and the refusal the `g8` specimen would have got is
        # asserted below rather than left as a hole — a built arm that silently refused
        # the commonest image there is would otherwise read as green here.
        specimen = "g8stack" if arg == "gif" else "g8"
        assert getattr(FileSaver(survey.build(specimen)), method)(str(path)) is True
        written = sorted(target.iterdir())
        assert len(written) == 1, f"{arg} left {[p.name for p in written]}"
        assert written[0].stat().st_size > 0, f"{arg} returned true and wrote nothing"
        assert written[0].name == (f"x{arg}.dat.zip" if arg == "zip" else f"x{arg}.dat")
        if arg == "gif":
            from pyfiji.ij1 import gif_writer
            with pytest.raises(NotTranscribed,
                               match=re.escape("GifWriter.writeImage")):
                getattr(FileSaver(survey.build("g8")), method)(
                    str(target / "single.dat"))
            assert gif_writer.SINGLE_SLICE_ABSENT.startswith("GifWriter.writeImage")
        return
    ij_name = file_saver._OTHER_FORMATS[method][0]
    with pytest.raises(NotTranscribed, match=re.escape(ij_name)):
        getattr(FileSaver(survey.build("g8")), method)("/nowhere/x.dat")


def test_a_path_arm_refusal_does_not_name_the_chooser_and_a_dialog_arm_does():
    """The two sentences are different on purpose and the difference is the ticket.

    Before #449 both doors said the encoder's name; the click door then said the chooser's.
    **#482 built the chooser and the pair survives with a third value on one side**: the
    dialog arm now stops for want of an *installed dialog* rather than of a class, and the
    path arm is unchanged. Asserted as a pair so that collapsing them back into one would be
    red, which is what this test was for and still is.
    """
    saver = FileSaver(survey.build("g8"))
    with pytest.raises(NotTranscribed) as dialog_arm:
        saver.save_as_gif()
    with pytest.raises(NotTranscribed) as path_arm:
        saver.save_as_gif("/nowhere/x.gif")
    assert "ui/save_dialog.install" in str(dialog_arm.value)
    assert "SaveDialog" not in str(path_arm.value)
    assert "GifWriter" in str(path_arm.value)
    assert "GifWriter" not in str(dialog_arm.value)


# ---------------------------------------------- 3. the titles and extensions, from the tree
@needs_tree
@pytest.mark.parametrize("arg", sorted(writer.DIALOG_ARMS))
def test_each_dialog_arm_is_the_method_and_the_span_its_constant_cites(arg):
    """The span in `DIALOG_ARMS` really is that method's, in the pinned tree.

    `range_citations` asks this of prose; this asks it of the table the prose is generated
    from, which is the one place a wrong span would reach eleven sentences at once.
    """
    method, span, _beyond = writer.DIALOG_ARMS[arg]
    body = lines_of(java("io/FileSaver.java"), span)
    assert f"public boolean {method}()" in body.splitlines()[0]
    assert "getPath(" in body


@needs_tree
@pytest.mark.parametrize("arg", sorted(writer.DIALOG_ARMS))
def test_the_type_and_extension_pyfiji_hands_the_chooser_are_the_ones_in_the_tree(arg):
    """`getPath`'s two arguments, which no headless run could observe — §4 of the findings.

    **#482 turned this from a reading of a refusal into a measurement.** PyFiji's two
    arguments used to be recovered from the sentence `get_path` raised, because there was no
    chooser to hand them to. There is one now, so they are read off the dialog itself: a
    substituted `show_listener` records the `(title, directory, fileName)` the class passes
    and answers `None`, which is `:206`'s null `getFile()` and takes every arm to a quiet
    `False` with no file written.

    The title is `"Save as "+type` and the default file name is `setExtension(imp.getTitle(),
    extension)`, so both of `getPath`'s arguments are in what the dialog was handed. ij1's
    are still read out of the `getPath(...)` call in the arm's own span; nine are literals and
    the two that are not are checked as the expressions they are.
    """
    method, span, _beyond = writer.DIALOG_ARMS[arg]
    source = lines_of(java("io/FileSaver.java"), span)
    call = re.search(r'getPath\(([^;]*)\)', source).group(1)

    imp = survey.build("rgb" if arg in ("pgm",) else "g8")
    said = _handed(imp, arg)

    if arg == "jpeg":
        # `:376` builds the type from `getJpegQuality()`, so the literal in the tree is the
        # surrounding text and the number is the preference.
        assert "getJpegQuality()" in source
        assert f'JPEG ({file_saver.get_jpeg_quality()})' in said
        assert '".jpg"' in call
        return
    if arg == "pgm":
        # `:418` is the ternary; the specimen above is 24-bit so the branch under test is
        # the pixmap one, and the graymap one is the assertion after it.
        assert '?".pnm":".pgm"' in source.replace(" ", "")
        assert '".pnm"' in said and '"PGM"' in said
        assert '".pgm"' in _handed(survey.build("g8"), "pgm")
        return

    kind, extension = [part.strip() for part in call.split(",")]
    assert kind in said and extension in said


def _handed(imp, arg):
    """What one arm hands `SaveDialog`, as a string the assertions above can search.

    The listener answers `None` — `SaveDialog.save`'s `:206` null `getFile()` — so
    `get_path` returns `None` at `:76` and the arm returns `False` without writing. The
    title carries `getPath`'s *type* argument and the default file name carries its
    *extension*, which is why one string is enough for both.
    """
    seen: list[tuple] = []

    def listener(title, directory, file_name):
        seen.append((title, directory, file_name))
        return None

    previous = sd_module.show_listener
    sd_module.show_listener = listener
    try:
        getattr(FileSaver(imp), writer.ARGUMENTS[arg])()
    finally:
        sd_module.show_listener = previous
    assert len(seen) == 1, f"{arg} did not reach the chooser exactly once"
    title, _directory, file_name = seen[0]
    # `"Save as TIFF"` -> `"TIFF"` quoted the way the tree spells the argument, and
    # `"s.tif"` -> `".tif"` likewise, so both can be matched against the source's literals.
    kind = title[len("Save as "):]
    dot = file_name.rfind(".")
    extension = file_name[dot:] if dot >= 0 else ""
    return f'"{kind}" "{extension}"'


@needs_tree
def test_the_chain_this_module_transcribes_is_the_chain_in_the_tree():
    """`Writer.run`'s eleven `arg.equals` arms, in ij1's order, against the file."""
    source = java("plugin/filter/Writer.java")
    found = re.findall(r'arg\.equals\("([a-z]+)"\)', source)
    assert found == list(writer.ARGUMENTS)
    for arg, method in writer.ARGUMENTS.items():
        assert f"saveAs{arg.capitalize()}()" in source
        assert method in dir(FileSaver)


@needs_tree
def test_the_eleven_labels_are_the_props_files_own_spelling():
    """`LABELS` against `IJ_Props.txt`, which is where a trailing space would hide.

    The two rows of this submenu that are **not** this class are asserted absent from the
    table for the same reason: `save07` and `save08` really do carry trailing spaces, and a
    slice by prefix would have taken them.
    """
    props = io.open(ROOT / "src" / "pyfiji" / "ij1" / "IJ_Props.txt",
                    encoding="utf-8").read()
    for arg, label in writer.LABELS.items():
        assert f'"{label}",ij.plugin.filter.Writer("{arg}")' in props
    assert set(writer.LABELS) == set(writer.ARGUMENTS)
    assert len(set(writer.LABELS.values())) == len(writer.LABELS)


# --------------------------------------------------------------- 4. the module's constants
def test_setup_returns_ij1s_own_flags_and_the_sum_is_derived():
    w = writer.Writer()
    # **159, and this line asserted 63 until #87.** `NO_CHANGES` is 128
    # (`PlugInFilter.java:57`) and #89 transcribed the bit's position in the list. The
    # twenty bits now live in `ij1/plugin_filter.py`, spelled out one citation each, so
    # the sum is derived from the table rather than written out twice.
    assert w.setup("tiff", None) == 159
    assert w.setup("tiff", None) == plugin_filter.DOES_ALL + plugin_filter.NO_CHANGES
    assert w.arg == "tiff"
    assert len(writer.ARGUMENTS) == 11, "eleven arms"


def test_the_chain_does_nothing_at_all_for_an_unrecognised_argument():
    """`Writer.run`'s chain has no `else` (`:42`) — no error, no file, silence."""
    w = writer.Writer("wrongarg")
    IJ.get_error_message()
    assert w.run() is None
    assert IJ.get_error_message() is None


def test_the_jpeg_quality_is_a_clamped_preference_read_lazily():
    """`prefs.JPEG` through `FileSaver`'s static block, and the clamp on the way in.

    The clamp table is the reference's; what this adds is that the *read* is lazy, which is
    `PrefsLoadedTooLate`'s whole subject — a module body that read the preference at import
    would decide the value before `prefs.load()` could arrive.
    """
    from pyfiji.ij1 import prefs

    # **Out of `REGISTRY`, which is `prefs.NOISE_SD`'s rule and not an omission.** That
    # tuple is the *startup*-read set; `ij.io.FileSaver` is loaded the first time something
    # saves, so this key is read on a click. `tests/test_prefs.py`'s read-key list is the
    # assertion from the other side.
    assert prefs.JPEG not in prefs.REGISTRY
    assert prefs.JPEG.parse is prefs.parse_int
    assert prefs.JPEG.default == file_saver.DEFAULT_JPEG_QUALITY
    file_saver.reset_jpeg_quality()
    assert file_saver._jpeg_quality is None, "the slot is not filled until it is asked for"
    assert file_saver.get_jpeg_quality() == prefs.get(prefs.JPEG)


# ------------------------------------------------------------------------ 5. the registry
def test_all_eleven_rows_are_registered_and_name_one_mechanism():
    """Eleven labels, four sentences, seven rows, and the mechanisms `MECHANISM_NAMES` has.

    The sentence is never spelled here: `mechanism_named` is asked, which is the same
    function `report_mechanism_queue` grades every live refusal with.

    **Ten gaps and one row until [#494](https://github.com/aseeber/PyFiji/issues/494); four
    and seven after it; three and eight after
    [#546](https://github.com/aseeber/PyFiji/issues/546); two and nine after
    [#572](https://github.com/aseeber/PyFiji/issues/572).** The two halves are asserted
    against `PATH_ARMS` and `BUILT_ARMS` rather than against the numerals, so that an arm
    moving between those two tables and forgetting one of these two dictionaries is red here.
    The numerals are kept as well, because a *pair* of tables that moved together but wrongly
    — an arm dropped from both — would satisfy the set equality and not the count.
    """
    assert len(writer.ARGUMENTS) == 11
    assert len(writer.MENU_GAPS) == 0 and len(writer.MENU_ROWS) == 11
    assert set(writer.MENU_GAPS) == {writer.LABELS[a] for a in writer.PATH_ARMS}
    assert set(writer.MENU_ROWS) == {writer.LABELS[a] for a in writer.BUILT_ARMS} | {
        writer.LABELS["tiff"]}
    assert set(writer.MENU_GAPS) | set(writer.MENU_ROWS) == set(writer.LABELS.values())
    assert not set(writer.MENU_GAPS) & set(writer.MENU_ROWS)
    assert len(set(writer.MENU_GAPS.values())) == 0, "no sentence left"
    named = set()
    for label, sentence in writer.MENU_GAPS.items():
        assert executer.MECHANISM_GAPS[label] is sentence
        name = cs.mechanism_named(sentence)
        assert name is not None, label
        named.add(name)
        assert not sentence.endswith(".")
    # ~~**Four rows, four names, and the many-to-one is gone.** Until #494 this read *ten
    # rows, nine names*, because `raw` and `lut` both stopped at `ij.io.ImageWriter` for
    # opposite reasons. Both of those arms are built, so the one collision this table ever had
    # left with them and the mapping is now injective.~~ — **struck by
    # [#517](https://github.com/aseeber/PyFiji/issues/517)**: four rows, **three** names,
    # because `png` and `jpeg` both stop on one statement. Injectivity lasted one ticket and
    # was never the property worth pinning; what it stood in for is that every gap names
    # *something*, which the loop above asserts per label.
    #
    # **The two collisions are different in kind and the difference is the finding.**
    # `raw`/`lut` wanted the same missing *class* for opposite purposes, which is a sign the
    # name was too coarse. `png`/`jpeg` stop at the same *statement*, which is a sign the name
    # is right and the two rows really are one mechanism's. A pin that could not tell those
    # apart would have read #494 as progress and this as a regression.
    #
    # **And [#546](https://github.com/aseeber/PyFiji/issues/546) built `zip`, which leaves
    # three rows on two names and the collision still the whole of the difference.** The row
    # that left was the one with a name of its own, so the ratio moved from four-on-three to
    # three-on-two and the *shape* — one mechanism answering two labels — did not. That is
    # what makes this an inequality rather than a pair of numerals: `len(named)` is the number
    # of things that would have to be paid, and it has never once been the number of rows.
    #
    # **And at [#572](https://github.com/aseeber/PyFiji/issues/572) the collision ENDS, by the
    # one route the paragraph above did not consider.** Two rows on two names: the mapping is
    # injective again, three tickets after #494's injectivity was struck as *"never the
    # property worth pinning"*. It did not come back by the name being refined — `an ImageIO
    # encoder` is spelled exactly as #526 spelled it — but by **one of its two labels being
    # paid**, which is the first time anything here has left this table by running.
    #
    # So the strict inequality is retired rather than loosened, and what replaces it is the
    # claim it was standing in for: `len(named)` is the number of things that would have to be
    # paid, it is still never more than the number of rows, and the one remaining collision
    # risk is named from the other side — `an ImageIO encoder` must still answer `Jpeg...` and
    # must no longer answer anything else. A `<=` would have passed silently on the day the
    # last gap left, and an `==` would read as though the two numbers were the same quantity.
    #
    # **And at [#628](https://github.com/aseeber/PyFiji/issues/628) the day the last gap left
    # arrives, and the paragraph above was right about what it would look like.** Zero names
    # on zero gaps: `len(named) == len(writer.MENU_GAPS) == 0` is what a `<=` would have
    # passed silently through and what the `==` form states. `an ImageIO encoder` is gone from
    # `command_survey.MECHANISM_NAMES` entirely, so the *must still answer* half of the clause
    # above has no subject left and is replaced by the strongest form of the claim: **no label
    # of this chain names any mechanism at all**.
    assert len(named) == len(writer.MENU_GAPS) == 0
    assert named == set()
    assert "jpeg" not in writer.PATH_ARMS, (
        "Jpeg... runs since #628; the encoder it was waiting on is ij1/jpeg_image_writer.py "
        "and a name back in this table would mean those bytes stopped being written")
    assert "png" not in writer.PATH_ARMS, (
        "PNG... runs since #572; the encoder it was waiting on is ij1/png_image_writer.py "
        "and a name back in this table would mean those bytes stopped being written")
    assert "zip" not in writer.PATH_ARMS, (
        "ZIP... runs since #546; a name back in this table would mean the container "
        "stopped being written, not that the queue grew")
    assert not {n for n in named if "ImageWriter" in n}, (
        "ij.io.ImageWriter was transcribed whole by #89; no row waits on it")


def test_three_sentences_lead_with_the_encoder_and_the_eight_rows_have_none_at_all():
    """The tail used to carry the second gap; #482 made the second gap the whole sentence.

    Until then each value read *"ij.io.SaveDialog, which FileSaver.saveAsX … before <the
    encoder>"* — the chooser first, because that is what `MECHANISM_NAMES` matched on, and
    the encoder as a tail so a reader could see the second gap without opening the module.
    The chooser is built, so the tail is the whole claim and leads.

    **`Tiff...` is not here at all, and what it took with it is a control in another tool.**
    Its value was the last in `MECHANISM_GAPS` with no space in it — the one input
    `claim_audit.live_mechanisms`' last-dot split had left — and `DIALOG_ARMS`' comment said
    in as many words that giving it a sentence *"would leave that branch matching nothing at
    all"*. The row ran instead, which removes the value the same way. Both halves asserted:
    the table no longer holds a bare value, and `claim_audit` is told so by its own test
    rather than by this one.

    **Ten fell to four with [#494](https://github.com/aseeber/PyFiji/issues/494)**, and the
    second half of this test is what grew: `tiff` used to be the only argument absent from
    `PATH_ARMS`, and the reason it was absent — *nothing is missing behind the chooser for
    that row* — is now true of six more. So the import that stood as `tiff`'s witness is
    joined by `BUILT_ARMS`' own six, each asserted to name a module that really holds the
    class its arm calls. That pairing is `BUILT_ARMS`' whole purpose and it is checked here
    rather than in the module, because a table asserting itself is not an oracle.
    """
    for arg, (name, _span) in writer.PATH_ARMS.items():
        sentence = writer.NOT_TRANSCRIBED[arg]
        assert writer.LABELS[arg] in writer.MENU_GAPS
        assert sentence.startswith(name), arg
        assert cs.mechanism_named(sentence) == name, arg
        assert " " in sentence
    assert len(writer.PATH_ARMS) == 0
    assert not set(writer.PATH_ARMS) & set(writer.BUILT_ARMS)
    assert "tiff" not in writer.PATH_ARMS and "tiff" not in writer.BUILT_ARMS

    from pyfiji.ij1 import tiff_encoder
    assert hasattr(tiff_encoder, "TiffEncoder"), (
        "tiff has no sentence because nothing is missing behind the chooser for that row; "
        "if the encoder goes, this table is the first thing that is wrong"
    )
    for arg, module_name in writer.BUILT_ARMS.items():
        module = importlib.import_module(module_name)
        assert arg not in writer.NOT_TRANSCRIBED, arg
        assert writer.LABELS[arg] not in executer.MECHANISM_GAPS, arg
        # **The pairing, and it is the binding rather than the name.** `BUILT_ARMS` claims
        # that arm's write lands in that module; what makes the claim checkable is that
        # `file_saver` holds the very module object under its own bare name, which is the
        # import `save_as_<arg>` reaches it through. A `BUILT_ARMS` entry naming a module
        # `file_saver` never imported is red here, and a string comparison would not be.
        assert getattr(file_saver, module_name.rsplit(".", 1)[-1]) is module, module_name
    assert not [v for v in executer.MECHANISM_GAPS.values() if " " not in v], (
        "the table held exactly one bare mechanism value and it was this row's")


def test_the_eleven_rows_are_the_submenus_eleven_and_eight_of_them_run():
    """`command_survey`'s own view of the submenu, and the bucket every one of them is in.

    **One ran until [#494](https://github.com/aseeber/PyFiji/issues/494); seven did until
    [#546](https://github.com/aseeber/PyFiji/issues/546); eight until
    [#572](https://github.com/aseeber/PyFiji/issues/572); nine until
    [#606](https://github.com/aseeber/PyFiji/issues/606); all eleven since
    [#628](https://github.com/aseeber/PyFiji/issues/628).**
    `is_built` is asked of every one of the eleven rather than of `Tiff...` alone, because
    that is the predicate the partition's `runs` bucket is computed from and it is the only
    thing here that could tell a registered label from a running one.

    **Eleven of eleven, and #517's reading of the submenu is settled by exhaustion.** That
    ticket called the four survivors *"the four with a compression codec in the way"* and was
    wrong about three of them; the fourth, `Jpeg...`, really did have one, and it was a price
    rather than a wall. So the sentence was right about one row out of four and the thing it
    was right about took one ticket — which is the whole of what this submenu has to teach
    about reading a difficulty off a package name.
    """
    rows = [r for r in cs.leaves()
            if r["path"].startswith("File > Save As >") and r["origin"] == "ij-1.54p.jar"]
    assert len(rows) == 17
    ours = [r for r in rows if r["klass"] == "ij.plugin.filter.Writer"]
    assert len(ours) == 11
    assert {r["label"] for r in ours} == set(writer.LABELS.values())
    assert writer.MENU_COMMAND is writer.Writer
    assert len(writer.BUILT_LABELS) == 11
    assert set(writer.BUILT_LABELS) == set(writer.MENU_ROWS)
    for label in writer.BUILT_LABELS:
        factory, argument = executer.COMMANDS[label]
        assert factory is writer.Writer and argument == writer.MENU_ROWS[label]
        assert cs.is_built(factory, label), label
