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
5. The registry: eleven rows, eleven sentences, one mechanism the survey's vocabulary knows.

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

import io
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import writer_survey as survey                                      # noqa: E402

from pyfiji.ij1 import executer, file_saver, plugin_filter, writer   # noqa: E402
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
    assert env["options.set"] == str(len(writer.ARGUMENTS) * len(survey.SPECIMEN_ORDER))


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
def test_every_other_arm_raises_at_the_chooser_and_names_it(arg):
    """Nine of eleven on a grayscale image, and all eleven when the guards cannot fire.

    The sentence is asserted to contain the mechanism `MECHANISM_NAMES` matches on, read off
    that table rather than spelled here.
    """
    name = dict(cs.MECHANISM_NAMES)
    assert "ij.io.SaveDialog" in name, "MECHANISM_NAMES no longer declares this mechanism"
    with pytest.raises(NotTranscribed, match="SaveDialog"):
        getattr(FileSaver(survey.build("g8")), writer.ARGUMENTS[arg])()


@pytest.mark.parametrize("arg", sorted(writer.ARGUMENTS))
def test_the_path_arms_still_refuse_by_the_writer_they_need(arg):
    """A caller who supplies a path really is waiting on the encoder, so that refusal stays.

    `Converter`'s pattern, and the half of it #449 did **not** move: what moved is which
    sentence a caller with *no* path gets.
    """
    if arg == "tiff":
        return                                                  # the one arm that is built
    method = writer.ARGUMENTS[arg]
    ij_name = file_saver._OTHER_FORMATS[method][0]
    with pytest.raises(NotTranscribed, match=re.escape(ij_name)):
        getattr(FileSaver(survey.build("g8")), method)("/nowhere/x.dat")


def test_a_path_arm_refusal_does_not_name_the_chooser_and_a_dialog_arm_does():
    """The two sentences are different on purpose and the difference is the ticket.

    Before #449 both doors said the encoder's name; the click door now says the chooser's.
    Asserted as a pair so that collapsing them back into one would be red.
    """
    saver = FileSaver(survey.build("g8"))
    with pytest.raises(NotTranscribed) as dialog_arm:
        saver.save_as_gif()
    with pytest.raises(NotTranscribed) as path_arm:
        saver.save_as_gif("/nowhere/x.gif")
    assert "SaveDialog" in str(dialog_arm.value)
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
    """`getPath`'s two arguments, which no headless run can observe — §4 of the findings.

    PyFiji's are recovered from the refusal it raises, ij1's from the `getPath(...)` call in
    the arm's own span. Nine are literals; the two that are not are checked as the
    expressions they are.
    """
    method, span, _beyond = writer.DIALOG_ARMS[arg]
    source = lines_of(java("io/FileSaver.java"), span)
    call = re.search(r'getPath\(([^;]*)\)', source).group(1)

    imp = survey.build("rgb" if arg in ("pgm",) else "g8")
    try:
        getattr(FileSaver(imp), writer.ARGUMENTS[arg])()
        pytest.fail(f"{arg} did not reach the chooser")
    except NotTranscribed as exc:
        said = str(exc)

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
        assert '".pgm"' in str(_raise_of(survey.build("g8"), "pgm"))
        return

    kind, extension = [part.strip() for part in call.split(",")]
    assert kind in said and extension in said


def _raise_of(imp, arg):
    with pytest.raises(NotTranscribed) as excinfo:
        getattr(FileSaver(imp), writer.ARGUMENTS[arg])()
    return excinfo.value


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
    """Eleven labels, eleven sentences, and the mechanism `MECHANISM_NAMES` declares.

    The sentence is never spelled here: `mechanism_named` is asked, which is the same
    function `report_mechanism_queue` grades every live refusal with.
    """
    assert len(writer.MENU_GAPS) == len(writer.ARGUMENTS) == 11
    assert set(writer.MENU_GAPS) == set(writer.LABELS.values())
    assert len(set(writer.MENU_GAPS.values())) == 11, "eleven distinct sentences"
    for label, sentence in writer.MENU_GAPS.items():
        assert executer.MECHANISM_GAPS[label] is sentence
        assert cs.mechanism_named(sentence) == "ij.io.SaveDialog"
        assert not sentence.endswith(".")


def test_ten_sentences_end_in_the_second_gap_and_the_eleventh_has_none():
    """The tail carries the second gap, so the queue's optimism is visible at the row.

    `Tiff...` is the one whose second gap is already closed — `ij.io.TiffEncoder` has been
    here since #89 — so its value is the **bare class name**, which is also the last value of
    that shape in `MECHANISM_GAPS` and the control
    `tests/test_claim_audit.py::test_a_prose_mechanism_puts_no_junk_in_the_exemption_set`
    reads. Both halves are asserted here, because the second is a fact about another tool
    that this module can break without touching it.
    """
    tailed = 0
    for arg, (_method, _span, beyond) in writer.DIALOG_ARMS.items():
        sentence = writer.NOT_TRANSCRIBED[arg]
        assert writer.LABELS[arg] in writer.MENU_GAPS
        if beyond is None:
            assert " " not in sentence, (
                "a value with a space in it is not split on its last dot by "
                "claim_audit.live_mechanisms, so the bare spelling stops being exempt")
            continue
        tailed += 1
        assert sentence.endswith(beyond)
        assert " " in sentence
    assert tailed == 10

    from pyfiji.ij1 import tiff_encoder
    assert hasattr(tiff_encoder, "TiffEncoder"), (
        "tiff's value is bare because nothing is missing behind the chooser for that row; "
        "if the encoder goes, this table is the first thing that is wrong"
    )
    bare = [v for v in executer.MECHANISM_GAPS.values() if " " not in v]
    assert bare == [writer.NOT_TRANSCRIBED["tiff"]], (
        "the last bare mechanism value in the whole table, and claim_audit's last-dot "
        "split matches nothing without it")


def test_the_eleven_rows_are_the_submenus_eleven_and_none_of_them_runs():
    """`command_survey`'s own view of the submenu, and the bucket every one of them is in."""
    rows = [r for r in cs.leaves()
            if r["path"].startswith("File > Save As >") and r["origin"] == "ij-1.54p.jar"]
    assert len(rows) == 17
    ours = [r for r in rows if r["klass"] == "ij.plugin.filter.Writer"]
    assert len(ours) == 11
    assert {r["label"] for r in ours} == set(writer.LABELS.values())
    assert not hasattr(writer, "MENU_ROWS"), (
        "no arm runs, so there is nothing for BUILT_LABELS to be a subset of")
    assert not hasattr(writer, "MENU_COMMAND")
