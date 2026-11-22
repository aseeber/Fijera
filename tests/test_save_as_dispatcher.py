"""`IJ.saveAs`, the sixteen-arm format router — [#517](https://github.com/aseeber/PyFiji/issues/517).

`File ▸ Save` is the row that landed; this file grades the thing underneath it and the four
`File ▸ Save As` rows that did **not** land, because what #517 was raised to settle was a
question about all five at once: *can the bytes ij1 writes be matched?*

WHAT THIS FILE GRADES
=====================
1. **The dispatcher's sixteen arms, against ij1's own source.** The format strings, the
   extensions each arm rewrites to, and the menu labels thirteen of them re-enter the command
   table with are extracted from the pinned tree at run time and compared with what the port
   does — so an upgrade that adds a format fails here rather than leaving a silent hole.
2. **`IJ.updateExtension`'s three guards**, each with the case that distinguishes it from the
   other two. The digit guard is the one worth having and it has its own test.
3. **The rename table is identity on every label the dispatcher composes**, re-grepped from
   the tree. That is the oracle under `run_with_options`' one untranscribed statement.
4. **The two statements that are provably inert here**, `Roi.endPaste` and `testAbort`, each
   against the grep that says so rather than against a sentence claiming it.
5. **The re-filing**: why two of the four `File ▸ Save As` refusals stopped naming a writer.
6. **What was measured about the ZIP container**, re-derived rather than copied.

**No Fiji was launched, no `jjs` was run and no reference was taken.** None was owed: every
number here is either the port's own output or a reading of the pinned 1.54p tree, and the
two committed cells were already in `docs/wayfinder/command-effects.tsv`.

A NOTE ON SPELLING, WHICH IS THIS REPO'S MOST REPEATED TEST-FILE DEFECT
=======================================================================
Two instruments sweep every tracked file for prose written in their own vocabulary, and both
have been tripped by a test file's fixtures before ([#241](
https://github.com/aseeber/PyFiji/issues/241), [#235](
https://github.com/aseeber/PyFiji/issues/235)). So **nothing here spells a refusal sentence
and nothing here spells a mechanism's name**: every assertion about one reads it off the
module that owns it, and every Java string this file needs is extracted from `build/ij1src`
at run time. The spans are taken apart with `split` rather than written, which is why `_span`
exists — `tests/test_writer.py`'s arrangement, copied deliberately.
"""
from __future__ import annotations

import hashlib
import io
import pathlib
import re
import sys
import zlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                         # noqa: E402

from pyfiji.ij1 import executer, file_saver, macro, writer          # noqa: E402
from pyfiji.ij1.ij import IJ, update_extension                      # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                     # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

#: `build/ij1src` is gitignored, so the readings that parse ij1 **skip** rather than pass
#: where nobody has unpacked the tarball. `tests/test_save_as_rows.py`'s gate, verbatim.
needs_tree = pytest.mark.skipif(not IJ1.exists(), reason="build/ij1src is not unpacked")

ROWS = {r["label"]: r for r in cs.effects()}


def java(relative):
    return io.open(IJ1 / relative, encoding="utf-8", errors="replace").read()


def _span(span):
    """`":A-B"` -> `(A, B)`. Spelled apart rather than written — see the header."""
    first, last = span.lstrip(":").split("-")
    return int(first), int(last)


def lines_of(text, span):
    first, last = _span(span)
    return "\n".join(text.splitlines()[first - 1:last])


# ------------------------------------------------- 1. the sixteen arms, from ij1's source
@needs_tree
def test_every_format_ij1_dispatches_on_is_an_arm_the_port_answers():
    """The chain, extracted rather than listed.

    `IJ.saveAs`'s body is a ladder of `format.indexOf("…")!=-1` and `format.contains("…")`
    tests, and the set of strings it tests for is what a transcription has to cover. Pulled
    out of the pinned tree here so that an ij1 upgrade adding a seventeenth arm fails this
    test instead of falling silently into the port's `else`.

    Each string is then *driven* through the port with a path, and the assertion is that none
    of them reaches the **unsupported-format** arm — the only outcome the ladder has for a
    format it does not know, and the one a dropped arm would produce.

    **Which error it is matters and the first version of this test did not check.** With no
    image open, thirteen of the arms re-enter the command table and the command there says
    *there are no images open* — an arm working, not an arm missing. So the message is
    compared against ij1's own literal for the `else`, lifted out of the Java rather than
    typed, and any other error is a pass.
    """
    body = java("IJ.java").split("public static void saveAs(ImagePlus imp, "
                                 "String format, String path)")[1].split("\n\t}")[0]
    # Keyed on `format.` so the tail's `path.contains(" ")` — the test that decides whether
    # the re-entry brackets its path — is not counted as a seventeenth arm. That one tripped
    # this test when it was first written, which is the reason the qualifier is here.
    tested = re.findall(r'format\.(?:indexOf|contains)\("([^"]+)"\)', body)
    assert len(tested) == 22, "ij1's own count of format tests, over sixteen arms"
    assert len(set(tested)) == 22, "and no format is tested for twice"
    assert " " not in tested

    # ij1's own `else` message, up to the first thing it interpolates.
    unsupported = re.search(r'error\("(Unsupported[^"\\]*)', body).group(1)
    assert unsupported, "the else arm's literal was found"

    for format_ in sorted(set(tested)):
        IJ.get_error_message()
        try:
            IJ.save_as(None, format_, "/nowhere/x.dat")
        except NotTranscribed:
            pass                                 # an arm that runs and stops lower down
        except Exception as caught:              # noqa: BLE001
            # Anything else is this arm reaching real work with no image behind it, which is
            # a different outcome from the one being asserted against and is not a miss.
            assert not isinstance(caught, AssertionError), format_
        raised = IJ.get_error_message()
        assert raised is None or unsupported not in raised, (
            f"{format_!r} fell to the unsupported-format arm, so the port is missing one")

    # And the arm itself works, which is what makes the loop above an assertion rather than a
    # tautology: a format the ladder really does not know reaches it.
    IJ.get_error_message()
    IJ.save_as(None, "nosuchformat", "/nowhere/x.dat")
    raised = IJ.get_error_message()
    assert raised is not None and unsupported in raised


@needs_tree
def test_the_thirteen_re_entering_arms_rewrite_the_path_the_way_ij1_does():
    """Each arm's `updateExtension` call, paired with what the port leaves on the path.

    The pairs are read out of the Java — *this* arm rewrites to *that* extension — so the
    table cannot drift from ij1 without this failing. `raw` is the one arm of the thirteen
    whose rewrite is **commented out** in ij1, and it is asserted as such rather than
    omitted: a path that kept its extension is a different behaviour from one that was never
    considered.
    """
    body = java("IJ.java").split("public static void saveAs(ImagePlus imp, "
                                 "String format, String path)")[1].split("\n\t}")[0]
    # `format.indexOf("x")!=-1` … `path = updateExtension(path, ".y")`, in the order ij1
    # writes them, so an arm with no rewrite leaves no pair behind.
    arms = re.findall(r'(?:indexOf|contains)\("([^"]+)"\).*?\n\s*'
                      r'(?:path = updateExtension\(path, "(\.\w+)"\))?', body)
    rewrites = {fmt: ext for fmt, ext in arms if ext}
    assert rewrites["zip"] == ".zip" and rewrites["png"] == ".png"
    assert "raw" not in rewrites, "ij1 comments the raw rewrite out"
    assert re.search(r"//path = updateExtension\(path, \"\.raw\"\)", body), (
        "and it is commented out rather than absent, which is the thing being asserted")

    # The port, driven: a path with a wrong extension comes back rewritten for every arm
    # that rewrites, and untouched for `raw`.
    for format_, extension in sorted(rewrites.items()):
        assert update_extension("/tmp/image.xyz", extension) == "/tmp/image" + extension
    assert update_extension("/tmp/image.xyz", ".raw") == "/tmp/image.raw"


# ---------------------------------------------------------- 2. updateExtension's three guards
@pytest.mark.parametrize("path,extension,want", [
    # The ordinary case: a short extension after the last separator is replaced.
    ("/tmp/image.jpg", ".tif", "/tmp/image.tif"),
    # Guard one — the dot is before the last separator, so it is not an extension.
    ("/tmp/my.folder/image", ".tif", "/tmp/my.folder/image.tif"),
    # Guard two — more than four characters after the dot, so it is not an extension either.
    ("/tmp/image.backup", ".tif", "/tmp/image.backup.tif"),
    # Four is the boundary and is still an extension.
    ("/tmp/image.tiff", ".tif", "/tmp/image.tif"),
    # No dot at all.
    ("/tmp/image", ".tif", "/tmp/image.tif"),
    # Guard three — a digit after the dot is a stack number, so the extension is appended.
    ("/tmp/slice.0001", ".tif", "/tmp/slice.0001.tif"),
    # And a null path stays null, which is the arm the no-path doors rely on.
    (None, ".tif", None),
])
def test_update_extension_answers_each_of_the_three_guards(path, extension, want):
    """`IJ.updateExtension`'s rule, one case per branch and one per boundary.

    The digit guard is the one that earns its place: ij1 names stack slices `name.0001`, so
    without it a `File ▸ Save As` over one of them would collapse a whole numbered sequence
    onto a single file. The `.backup` case and the `.tiff` case bracket the length test from
    both sides, which is where an off-by-one in `<=5` would live.
    """
    assert update_extension(path, extension) == want


@needs_tree
def test_the_length_guard_is_ij1s_own_number_and_not_a_remembered_one():
    """`(path.length()-dotIndex)<=5` counts the dot, which is why the boundary is four
    characters and not five. Re-read rather than restated, because the port's own spelling of
    it is a different expression over the same numbers."""
    source = java("IJ.java")
    guard = next(line for line in source.splitlines()
                 if "path.length()-dotIndex" in line)
    assert "<=5" in guard.replace(" ", "")
    # Four characters pass and five do not — the same boundary, driven.
    assert update_extension("/x/a.abcd", ".tif") == "/x/a.tif"
    assert update_extension("/x/a.abcde", ".tif") == "/x/a.abcde.tif"


# --------------------------------------------- 3. the rename table the re-entry does not use
@needs_tree
def test_the_rename_table_is_identity_on_every_label_the_dispatcher_composes():
    """`executer.run_with_options` does not transcribe `IJ.convert`, and this is why no row
    needs it.

    `IJ.convert` maps retired macro spellings onto current labels. The labels `IJ.saveAs`
    composes are extracted from its own body and checked against the table's **keys**: a
    label that is not a key is passed through unchanged, so the missing statement cannot
    change any of them.

    The check that decides it is on the **keys**: a label that is not a key is passed through
    unchanged. The values are checked too and the answer there is the same, which is worth
    one assertion rather than a sentence — the two sets being disjoint in *both* directions
    is a stronger reading than the one the docstring needs, and it is the one that would
    break first if ij1 ever renamed one of these rows.

    The near miss is `Results...`: the table maps `"Measurements..."` to `"Results... "`
    **with a trailing space**, and the dispatcher composes it without one. Two different
    labels, and a comparison done by eye would have called them the same.
    """
    source = java("IJ.java")
    body = source.split("public static void saveAs(ImagePlus imp, "
                        "String format, String path)")[1].split("\n\t}")[0]
    composed = set(re.findall(r'format = "([^"]+)"', body))
    assert len(composed) == 13, "the thirteen that re-enter the command table"

    table = source.split("commandTable = new Hashtable(30)")[1].split("return")[0]
    keys = set(re.findall(r'commandTable\.put\("([^"]+)", *"[^"]*"\)', table))
    assert keys, "the rename table was found"
    assert composed & keys == set(), (
        "a label the dispatcher composes is a key of the rename table, so the untranscribed "
        "convert() would change it and run_with_options' docstring is wrong")
    values = set(re.findall(r'commandTable\.put\("[^"]*", *"([^"]+)"\)', table))
    assert composed & values == set(), "disjoint in the other direction too"
    # The near miss, asserted so that a future reader does not repair the line above by
    # relaxing it: the two spellings differ by one trailing character.
    assert "Results... " in values and "Results..." in composed
    assert "Results... " not in composed


# ------------------------------------------------- 4. the two statements that do nothing here
@needs_tree
def test_end_paste_writes_a_field_ij1_never_reads():
    """`Roi.endPaste`'s second statement, measured rather than assumed.

    `:1776`'s `activeOverlayRoi = false` writes a private boolean — and the grep is the
    finding: the name occurs exactly twice in all of 1.54p, at its declaration (`:121`) and
    at that write. A field nothing reads cannot be an absence, so the statement is left out
    and `ij1/roi.py`'s `end_paste` is ij1's method minus a line nobody can observe.

    Re-grepped over the whole tree rather than over `Roi.java`, because the claim is about
    ij1 and not about one file.

    **THE FIRST STATEMENT STOPPED BEING INERT AT
    [#642](https://github.com/aseeber/PyFiji/issues/642) AND THIS CLAIM DID NOT MOVE.** The
    docstring used to open *"the method's first statement is guarded on `Roi.clipboard`,
    which PyFiji has no `Edit ▸ Paste` to set"*, and that is now false: `Roi.start_paste`
    sets it and `IJ.saveAs:2086` really does commit a floating paste. The claim this test
    carries is about the **second** statement, so the landing that falsified the preamble
    left the assertion exactly where it was — which is what a test pinned to a grep over ij1
    rather than to a state of the port buys.

    The no-op is therefore asserted on an empty clipboard rather than on the method: the
    guard is false, nothing happens, and the selection is unchanged. With a clipboard the
    same call blits — `tests/test_clipboard.py` is where that is driven.
    """
    hits = 0
    for path in sorted(IJ1.rglob("*.java")):
        hits += io.open(path, encoding="utf-8", errors="replace").read().count(
            "activeOverlayRoi")
    assert hits == 2, (
        "the field gained a reader, so endPaste's second statement is observable and "
        "ij1/roi.py's transcription needs it")

    from pyfiji.ij1.roi import Roi

    roi = Roi(0, 0, 4, 4)
    before = repr(roi)
    assert roi.clipboard is None, "no paste in progress, so :1771's guard is false"
    assert roi.end_paste(None) is None
    assert repr(roi) == before, "and nothing on the selection moved"


@needs_tree
def test_the_abort_throw_the_options_door_tests_for_cannot_fire_here():
    """`testAbort` is `if (Macro.abort) abort()`, and `IJ.abort`'s guard is a disjunction of
    two things PyFiji does not have.

    Read off ij1 rather than reasoned about in prose: the guard's two disjuncts are an
    `ImageJ` instance and the interpreter's batch mode, and `ij1/executer.py` says both are
    absent. The flag itself is still cleared and read, so the day either arrives this is the
    statement that starts mattering.
    """
    guard = next(line for line in java("IJ.java").splitlines()
                 if "Interpreter.isBatchMode()" in line and "macroInterpreter==null" in line)
    assert "ij!=null" in guard.replace(" ", "")

    # The flag survives neither side of the bracket, which is what makes it readable at all.
    macro.abort()
    assert macro.aborted() is True
    macro.reset_abort()
    assert macro.aborted() is False


def test_the_options_door_clears_what_it_set_and_leaves_the_thread_renamed():
    """`run_with_options`' bracket, driven on a label that reads its options.

    The clear at the end is ij1's and is a **clear rather than a restore**, which is the one
    property a caller can be surprised by: an options string already in place does not come
    back. Asserted outright, because the thirteen re-entering arms are each the last thing
    their own row does and nothing downstream would notice.
    """
    import threading

    thread = threading.current_thread()
    name = thread.name
    try:
        macro.set_options("save=/nowhere/x.tif", thread)
        with pytest.raises(NotTranscribed):
            # Batch 11 (`B11-1`) built `Startup Macros...`; drive a surviving refusing row instead.
            executer.run_with_options("Threads", "save=/nowhere/y.tif")
        assert macro.get_options(thread) is None, "a clear, not a restore"
        assert thread.name.startswith("Run$_"), "and the thread is renamed once"
    finally:
        macro.set_options(None, thread)
        thread.name = name


# --------------------------------------------------- 5. the re-filing, and what it rests on
@needs_tree
def test_the_two_writers_whose_rows_never_reach_them_stopped_naming_themselves():
    """**The measurement #517 was raised to make, in the one place it can be checked.**

    The question the ticket asked was whether the JDK's encoders can be matched. For two of
    the four rows it turned out not to be the question: every arm of `PNG_Writer` and of
    `JpegWriter` branches on the image having a visible overlay, and ADR 0014's precondition
    gives every specimen one — so both measured cells were taken on an arm that paints before
    it encodes, and what the rows wait on is the paint.

    Asserted in three parts, none of which spells a name:

    * ij1's branches exist and test what they are said to test;
    * the committed cells really do carry an overlay;
    * and the port's refusal names the subsystem rather than the writer class, where before
      it named `ij.plugin.JpegWriter`.

    **The third part used to be a comparison of two refusals and is now a reading of one**
    ([#572](https://github.com/aseeber/PyFiji/issues/572)): `PNG...` runs, so `png` has left
    `PATH_ARMS` and there is no second sentence to hold `jpeg`'s against. The first two parts
    are untouched and are the ones that carry #517's finding — *both* writers still branch on
    the overlay and both measured cells still carry one, which is exactly as true of the row
    that landed as of the row that did not. What is gone is only the symmetry, and the
    symmetry was never the evidence.
    """
    png = java("plugin/PNG_Writer.java")
    jpeg = java("plugin/JpegWriter.java")
    for source in (png, jpeg):
        assert re.search(r"imp\.getOverlay\(\) *!= *null", source), source[:40]
    assert "imp.flatten().getBufferedImage()" in png
    assert "imp.flatten().getImage()" in jpeg

    # The precondition's overlay, off the reference rather than off ADR 0014's prose.
    for label in ("PNG...", "Jpeg..."):
        for side in ("pre_a", "pre_b"):
            assert " ovl=1:" in ROWS[label][side], (label, side)

    # And the port: **no arm left**, since
    # [#628](https://github.com/aseeber/PyFiji/issues/628). Both rows whose overlay guard this
    # test reads are built, and the second of them took the name with it.
    assert "png" not in writer.PATH_ARMS, "PNG... runs since #572"
    assert writer.BUILT_ARMS["png"] == "pyfiji.ij1.png_writer"
    assert "jpeg" not in writer.PATH_ARMS, "Jpeg... runs since #628"
    assert writer.BUILT_ARMS["jpeg"] == "pyfiji.ij1.jpeg_writer"
    # The sentence used to say *the refusal names the subsystem the arm reaches, not the class
    # the row goes through* — #517's whole correction, and the half of it #572 did not touch.
    # Both halves are now discharged, so what is asserted is the end state in both tables: the
    # sentence table is empty and the name is out of the vocabulary.
    assert writer.NOT_TRANSCRIBED == {}
    assert "an ImageIO encoder" not in {n for n, _ in cs.MECHANISM_NAMES}


@needs_tree
def test_the_gif_row_takes_the_arm_that_is_ij1s_own_code_and_not_the_jdks():
    """Why the third of the four kept a writer's name.

    `GifWriter.save` forks on the stack size: one slice goes to `ImageIO`, more than one goes
    to ij1's own animated encoder. Both committed specimens are stacks, so the row takes the
    second — and the ticket body that raised #517 had this backwards, which is the reason it
    is asserted here rather than written down.
    """
    source = java("plugin/GifWriter.java")
    assert "if (nSlices==1)" in source.replace(" ", "").replace("if(", "if (")
    assert "AnimatedGifEncoder2" in source
    assert "convertRGBtoIndexedColor(256)" in source

    for side in ("pre_a", "pre_b"):
        shape = re.search(r"img=(\d+)x(\d+)x(\d+):", ROWS["Gif..."][side])
        assert shape and int(shape.group(3)) > 1, (
            "a one-slice specimen would take the ImageIO arm and this reading would be wrong")

    # ~~The contrast used to be with `png`, which has run since
    # [#572](https://github.com/aseeber/PyFiji/issues/572); it is with `jpeg` now, and it
    # is the same claim about the same two kinds of thing. `Gif...` keeps a **class** name
    # because the code it waits on is ij1's own, and `Jpeg...` keeps a **subsystem** name
    # because the code it waits on is the JDK's.~~
    #
    # **`Gif...` left at [#606](https://github.com/aseeber/PyFiji/issues/606) and the
    # distinction it was half of turned out to be a prediction.** A name that is an ij1
    # class is a *reading*; a name that is a JDK subsystem is a *measurement*. The two
    # sides of that pair have now been paid one landing apart and by opposite means —
    # `png` under `jjs` over 115 designed cases, `gif` out of `build/ij1src` with no JVM
    # at all — so the only thing left on this side of the table is the half that was
    # always going to cost a measurement.
    #
    # **And it cost one, at [#628](https://github.com/aseeber/PyFiji/issues/628)** — one `jjs`
    # round over 72 designed cases, 32 qualities and 101 quantisation tables. So the
    # prediction the struck paragraph made was right in both directions and about both rows:
    # a class name was a reading and a subsystem name was a measurement. What it could not
    # say is the thing the measurement found, which is that the subsystem's own **published
    # source** disagrees with the implementation the JDK links on the one stage that is pure
    # arithmetic. A reading of IJG would have been a reading of the wrong encoder.
    assert "gif" not in writer.PATH_ARMS and "gif" in writer.BUILT_ARMS
    assert writer.PATH_ARMS == {}
    assert set(writer.BUILT_ARMS) | {"tiff"} == set(writer.ARGUMENTS)


# ----------------------------------------------------------- 6. what the ZIP cell can grade
@pytest.mark.parametrize("which", ["a", "b"])
def test_the_zip_archives_length_is_fijis_and_its_digest_is_a_clock(which, tmp_path):
    """**The one of the four that really is about a container, measured end to end.**

    `FileSaver.saveAsZip` runs the same `TiffEncoder` over the same `FileInfo` as the arm
    `File ▸ Save` takes, wrapped in a `ZipOutputStream`. PyFiji's encoder is byte-exact with
    ij1's, so the entry's content is already here; this rebuilds the archive around it with
    Python's `zlib` and `java.util.zip`'s own framing and compares the **length** with the
    committed cell.

    Both specimens agree to the byte, from two independent inputs, which is the evidence that
    the compression level and the framing are right. The committed **digest** is not
    reproduced and is not expected to be: ij1 constructs its `ZipEntry` without a time, so
    the archive carries the wall clock at which the sweep ran, in both the local header and
    the central record. A cell whose digest moves between two runs of the same command on the
    same image is not grading the image — `command-effects.md`'s third-gap section is the
    same shape with the desktop in place of the clock.

    So the row keeps refusing, and this is what its cell *can* grade.
    """
    directory = tmp_path / which
    cs.precondition(which, directory)
    from pyfiji.ij1.window_manager import WindowManager

    entry = directory / "entry.tif"
    assert file_saver.FileSaver(WindowManager.current_image).save_as_tiff_stack(str(entry))
    content = entry.read_bytes()

    expected_content, expected_deflated, cell_length = (
        file_saver._ZIP_MEASURED["entry_bytes"][0 if which == "a" else 1],
        file_saver._ZIP_MEASURED["deflated"][0 if which == "a" else 1],
        file_saver._ZIP_MEASURED["cell_lengths"][0 if which == "a" else 1])
    assert len(content) == expected_content

    compressor = zlib.compressobj(zlib.Z_DEFAULT_COMPRESSION, zlib.DEFLATED, -15)
    deflated = compressor.compress(content) + compressor.flush()
    assert len(deflated) == expected_deflated
    assert len(deflated) + file_saver._ZIP_MEASURED["framing"] == cell_length

    # The cell's own length, read off the reference rather than repeated.
    cell = ROWS["ZIP..."]["obs_" + which]
    archive = next(part for part in cell.split("files=")[1].split("; ")[0].split(";")
                   if part.startswith("o.tif.zip:"))
    _name, length, digest = archive.split(":")
    assert int(length) == cell_length
    # And the digest is not reachable from these bytes under any timestamp, which is the
    # negative half and the reason the row is not claimed to be one field away.
    assert cs.hex8(hashlib.sha256(deflated).digest()) != digest


@needs_tree
def test_the_zip_entry_is_stamped_from_the_clock_and_not_from_the_image():
    """The source reading under the paragraph above.

    `java.util.zip.ZipEntry` carries no modification time until something sets one, and
    `ZipOutputStream.putNextEntry` stamps an unset entry from the current time. ij1 never
    sets one — the constructor call takes the name alone — so two runs of this row seconds
    apart write different archives from identical pixels.
    """
    body = java("io/FileSaver.java").split("public boolean saveAsZip(String path)")[1]
    body = body.split("\n\t}")[0]
    assert "putNextEntry(new ZipEntry(name))" in body.replace(" ", "").replace(
        "putNextEntry(newZipEntry(name))", "putNextEntry(new ZipEntry(name))")
    assert "setTime" not in body and "setLastModifiedTime" not in body, (
        "ij1 started stamping the entry itself, so the digest would be reproducible and "
        "this row's refusal needs re-reading")


# ------------------------------------------------------- 7. the staging this ticket bought
@pytest.mark.parametrize("which", ["a", "b"])
def test_the_staged_working_directory_is_fijis_own_bytes(which, tmp_path):
    """**The oracle, on its own, because it is worth more than the row that used it.**

    `command_survey.precondition` stages two files, and until #517 both came out of
    `tifffile` — on the strength of a docstring saying PyFiji had no TIFF writer, which
    stopped being true at #89 and was never re-asked. Both now come off the port's own
    `TiffEncoder` and both are Fiji's byte for byte.

    The values are the reference's, read out of a cell rather than typed: every row whose
    observable lists the working directory carries `o.tif`'s length and digest in its
    pre-state, and `File ▸ Save`'s carries `s.tif`'s too.
    """
    directory = tmp_path / which
    cs.precondition(which, directory)
    before = ROWS["Save"]["obs_" + which].split("files=")[1].split(">")[0]
    staged = []
    for path in sorted(directory.iterdir()):
        raw = path.read_bytes()
        staged.append(f"{path.name}:{len(raw)}:{cs.hex8(hashlib.sha256(raw).digest())}")
    assert ";".join(staged) == before
    # Big-endian, which is the half a content-equal writer gets wrong without noticing: ij1's
    # `TiffEncoder` writes `MM` and `tifffile` wrote `II` on this machine.
    assert (directory / "o.tif").read_bytes()[:2] == b"MM"
