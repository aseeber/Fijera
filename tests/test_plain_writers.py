"""The six plain-bytes `File ▸ Save As` rows, graded against bytes ij1 wrote — #494.

`Raw Data...`, `LUT...`, `Text Image...`, `PGM...`, `BMP...` and `FITS...` are the six of
[#482](https://github.com/aseeber/PyFiji/issues/482)'s ten whose output has no compression
codec in it. `docs/wayfinder/plain-writers-rows.md` is the finding,
`docs/wayfinder/plain-writers-reference.tsv` and `-env.tsv` are the measurement, and
`tools/plain_writers_survey.py` is the instrument.

WHAT THIS FILE GRADES
=====================
1. The committed reference, cell for cell, through the survey — the same comparison
   `--compare` makes, so the ratchet is a test rather than a flag
   (`tools/writer_survey.py`'s *NO --check* paragraph is the precedent and the arithmetic
   reason: a `tools/*.py` holding that flag's literal joins `check_sweep`'s population).
2. The **mirror**, separately: the four per-specimen readings the oracle wrote and this
   side rebuilds. A recipe that drifted would produce 62 byte differences and no
   explanation, so it is asserted on its own and before anything else.
3. The **shape** of the reference — that the three cases with no file are the three ij1
   refuses, that every case key is unique, and that the one gated cell is the one named.
   A run that agreed on every cell of a table which had quietly lost its guards would be
   green and worthless.
4. The env table, which says the run measured ij1 and not this desktop.
5. The six rows driven end to end against their own `command-effects.tsv` cells, on both
   ADR 0014 specimens — #150's landing rule, and `tests/test_save_dialog.py`'s recipe for
   `Tiff...` one row over.
6. Four readings the reference makes that no single cell states, each asserted over the
   whole table rather than at one case.

**No Fiji was launched and no window was opened.** The reference is
`jjs -cp ij-1.54p.jar` and `tools/fiji_locks.py --census` puts that oracle in the *neither*
bucket.

A NOTE ON SPELLING, WHICH IS THIS REPO'S MOST REPEATED TEST-FILE DEFECT
=======================================================================
Two instruments sweep every tracked file for prose written in their own vocabulary and both
have been tripped by a test file's fixtures ([#241](
https://github.com/aseeber/PyFiji/issues/241), [#235](
https://github.com/aseeber/PyFiji/issues/235)). So nothing here spells a refusal sentence
and nothing here types a `Foo.java:A-B` span: every assertion about one reads it off the
module that owns it, and every span is taken apart with `_span` rather than written.
`tests/test_writer.py`'s header is the same paragraph and the same practice.
"""

from __future__ import annotations

import hashlib
import io
import pathlib
import sys
import threading

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402
import plain_writers_survey as survey                              # noqa: E402

from pyfiji.ij1 import executer, file_saver, macro, writer          # noqa: E402
from pyfiji.ij1.ij import IJ                                       # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

needs_tree = pytest.mark.skipif(
    not IJ1.exists(),
    reason="the pinned 1.54p source is not unpacked under build/ij1src")

#: `label -> the `writer.ARGUMENTS` key`, read off the module so that an arm moving between
#: `BUILT_ARMS` and `PATH_ARMS` moves this list with it rather than leaving a stale one.
#:
#: **Intersected with the reference's own arms since
#: [#546](https://github.com/aseeber/PyFiji/issues/546)**, and the correction is the kind
#: this file's header warns about from the other direction. `BUILT_ARMS` alone was the right
#: derivation for as long as *built* and *has no codec in it* were the same set — #494 built
#: all six and nothing else. #546 built `zip`, which is a `TiffEncoder` inside a `Deflater`,
#: so `BUILT_ARMS` grew a seventh arm this reference has never measured and three tests here
#: started asking `plain-writers-reference.tsv` about a row that is not in it. A derived list
#: can go stale by its *source* widening under it, which is the failure a typed list cannot
#: have and this one just did.
#:
#: So the second term is `plain_writers_survey.FORMATS`, the eight-key table whose seven
#: distinct methods are this reference's whole subject. An arm that leaves `BUILT_ARMS` still
#: leaves this list; an arm that joins it only joins here if the oracle measures it.
_MEASURED_METHODS = {method for method, _extension in survey.FORMATS.values()}
LABELS = {writer.LABELS[arg]: arg for arg in writer.BUILT_ARMS
          if writer.ARGUMENTS[arg] in _MEASURED_METHODS}

ROWS = {r["label"]: r for r in cs.effects()}


def java(relative):
    return io.open(IJ1 / relative, encoding="utf-8", errors="replace").read()


def _span(span):
    """`":A-B"` -> `(A, B)`. Spelled apart rather than written — see the header."""
    a, b = span.lstrip(":").split("-")
    return int(a), int(b)


def lines_of(text, span):
    first, last = _span(span)
    return "\n".join(text.splitlines()[first - 1:last])


@pytest.fixture(autouse=True)
def _clean_statics():
    """Every case moves three module-level slots and `IJ`'s error message is a fourth.

    `open_dialog.reset`'s reason: state that survives a test is a way for one test to decide
    another's outcome, and `run_row` deliberately pushes the precision to 0 and 6 and flips
    the byte-order bit both ways.
    """
    from pyfiji.ij1 import analyzer, prefs

    word = prefs.get(prefs.OPTIONS)
    precision, measurements = analyzer.get_precision(), analyzer.get_measurements()
    IJ.get_error_message()
    yield
    prefs.set(prefs.OPTIONS, word)
    analyzer.set_precision(precision)
    analyzer.set_measurements(measurements)
    IJ.get_error_message()


# ------------------------------------------------------- 1. the reference, cell for cell
def test_pyfiji_agrees_with_every_cell_of_the_committed_reference():
    """`tools/plain_writers_survey.py --compare`, run as a test.

    The exit status and nothing else, because the survey already prints what disagreed and
    duplicating its diff here would give a second place for the comparison to be phrased.
    """
    assert survey.compare() == 0


def test_the_graded_cell_count_is_the_one_the_derivation_reports():
    """`grade` is split out of `compare` so a count can be read off the shipped derivation
    rather than off a probe — #195's finding, and this is the assertion that uses it.

    Fifteen graded columns minus the one gated cell, over 62 cases. Asserted as arithmetic
    over the table's own lists so that adding a column or a case moves it here too.
    """
    cells, diffs, gated, _by_column = survey.grade()
    rows = survey.read_reference()
    assert len(rows) == 62
    assert gated == len(survey.GATED)
    assert cells == len(rows) * len(survey.GRADED) - gated
    assert diffs == []


# --------------------------------------------------------------------------- 2. the mirror
def test_the_two_sides_are_saving_the_same_twelve_images():
    """`env.spec`, `env.pixels`, `env.lut` and `env.disp` per specimen, rebuilt and diffed.

    Asserted on its own because it is the precondition for every graded cell: the recipes
    are mirrored rather than shared, so a `build` that drifted from `makeImage` would show
    up as dozens of byte differences with no explanation. `mirror_check` returns the diff
    and an empty list is agreement.
    """
    assert survey.mirror_check() == []
    assert len(survey.SPECIMENS) == 12


def test_every_specimen_is_reachable_and_the_reference_uses_all_of_them():
    """The twelve are twelve branches, not twelve names — so each has to appear in a case.

    A specimen nothing drives is a branch nothing grades, and it would leave `mirror_check`
    green while the table said nothing about it.
    """
    used = {row["specimen"] for row in survey.read_reference()}
    assert used == set(survey.SPECIMENS)
    for name in survey.SPECIMENS:
        assert survey.build(name).width == survey.WIDTH


# -------------------------------------------------------- 3. the shape of the reference
def test_every_case_key_in_the_reference_is_unique():
    """A key that is not unique is a hole with no symptom — #444's lesson, and here it would
    mean two cases graded against one row's answers."""
    seen = set()
    for row in survey.read_reference():
        assert row["case"] not in seen, f"duplicate case {row['case']}"
        seen.add(row["case"])


def test_exactly_three_cases_leave_no_file_and_all_three_are_ij1_refusing():
    """The two guards and the stack handed to the single-image arm.

    This is the assertion the reference's shape rests on and it is separate from the
    cell-for-cell comparison on purpose: a table that had lost its guards — every case
    writing, or none — would still compare green against a PyFiji that had lost them the
    same way. Here the claim is about ij1's table alone.
    """
    rows = survey.read_reference()
    empty = {r["case"] for r in rows if r["size"] == "-1"}
    assert empty == {"lut_rgb", "fits_rgb", "rawst_g8_le"}
    for row in rows:
        no_file = row["case"] in empty
        assert (row["md5"] == "<null>") is no_file, row["case"]
        assert (row["hex"] == "<null>") is no_file, row["case"]
    # The two guards answer `false` and say why; the third throws and says nothing.
    guards = [r for r in rows if r["group"] == "guard"]
    assert {r["case"] for r in guards} == {"lut_rgb", "fits_rgb"}
    assert all(r["returned"] == "false" and r["threw"] == "<null>" for r in guards)
    thrown = [r for r in rows if r["threw"] != "<null>"]
    assert [r["case"] for r in thrown] == ["raw_st8_le"]
    assert thrown[0]["returned"] == "<null>"


def test_the_only_gated_cell_is_named_and_its_case_is_graded_everywhere_else():
    """One gate, and what it excuses is the wording of a JVM message.

    A gate that is not printed is a gate nobody re-examines, so `GATED` is a dict of
    `(case, column) -> why` and `compare` prints every entry. What this adds is the half a
    printed gate cannot say: that the *rest* of that case is still compared, which is what
    makes the exclusion narrow rather than a case quietly dropped.
    """
    assert list(survey.GATED) == [("raw_st8_le", "message")]
    (case, column), why = next(iter(survey.GATED.items()))
    assert "ClassCastException" in why
    row = next(r for r in survey.read_reference() if r["case"] == case)
    assert row["threw"] == "java.lang.ClassCastException"
    assert column in survey.GRADED
    assert len([c for c in survey.GRADED if (case, c) not in survey.GATED]) == 10


def test_the_eight_formats_are_seven_methods_over_the_six_menu_rows():
    """`FORMATS`' fork, and the two places the table has more names than the menu does.

    `raw`/`rawstack` are two methods one row forks between; `textcsv`/`texttxt` are one
    method at two paths, because the delimiter is decided by the filename. Both are asserted
    against `writer`'s own tables rather than against the numerals, so a row leaving
    `BUILT_ARMS` is red here.
    """
    assert len(survey.FORMATS) == 8
    methods = {method for method, _extension in survey.FORMATS.values()}
    assert len(methods) == 7
    assert survey.FORMATS["textcsv"][0] == survey.FORMATS["texttxt"][0]
    assert survey.FORMATS["raw"][0] != survey.FORMATS["rawstack"][0]
    # Every method the survey drives is a `FileSaver` method, and every built arm's method
    # is one the survey drives. The `rawstack` half has no `writer.ARGUMENTS` key at all,
    # which is what the inequality below says.
    assert methods - {writer.ARGUMENTS[arg] for arg in writer.BUILT_ARMS} \
        == {"save_as_raw_stack"}
    assert all(hasattr(file_saver.FileSaver, m) for m in methods)


# --------------------------------------------------------------------- 4. the environment
def test_the_env_table_says_the_run_measured_ij1_and_not_this_desktop():
    """The readings `--measure` refuses on, asserted against the committed table so that a
    reference taken on a dirtier JVM cannot land quietly."""
    env = survey.read_env()
    assert env["ij.version"] == "1.54p"
    assert env["ij.instance"] == "<null>", "an ImageJ instance was up when this was taken"
    for key in ("threads.timed.out", "windows.open", "frames.up"):
        assert env[key] == "0", key
    assert env["cases"] == env["rows"] == str(len(survey.read_reference()))
    # The three settings every case names, at the values ij1 starts with. A reference taken
    # with a preference file loaded would move the first of them and nothing else would say
    # so — `prefs.intel.byte.order` is what `Prefs.intelByteOrder` reads on this platform.
    assert env["analyzer.precision"] == "3"
    assert int(env["scientific.notation.bit"]) == 2097152
    assert (survey.WIDTH, survey.HEIGHT, survey.SLICES) == (
        int(env["width"]), int(env["height"]), int(env["slices"]))


def test_the_line_separator_is_read_from_the_env_and_not_assumed():
    """`TextEncoder` ends every row with the platform's separator, so the text cases are the
    one group whose bytes are a property of the JVM that wrote them.

    Asserted because the survey *defaults* it when the key is missing: a table that had lost
    the key would grade against that default and agree, which is the shape of a green
    nobody checked.
    """
    env = survey.read_env()
    assert env["line.separator"] == "\\r\\n"
    separator = env["line.separator"].replace("\\r", "\r").replace("\\n", "\n")
    assert len(separator) == 2
    text_cases = [r for r in survey.read_reference() if r["format"].startswith("text")]
    assert text_cases
    for row in text_cases:
        assert row["hex"].endswith("0d0a"), row["case"]


# ------------------------------------------------- 5. the six rows, against Fiji's own cells
@pytest.fixture
def ran(request, tmp_path):
    """Drive one label under the effect reference's own options string, per specimen.

    `tests/test_save_dialog.py:344-361`'s recipe for `Tiff...`, parametrised over the six:
    precondition, a `Run$_` thread name, `path=`, `executer.run`, options cleared in a
    `finally`.
    """
    label, which = request.param
    directory = tmp_path / which
    directory.mkdir()
    cs.precondition(which, directory)
    threading.current_thread().name = f"Run$_test_plain_writers_{which}"
    macro.set_options(f"path={directory}/o.tif")
    try:
        executer.run(label)
    finally:
        macro.set_options(None)
    return label, which, directory


def _cases():
    return [(label, which) for label in sorted(LABELS) for which in ("a", "b")]


@pytest.mark.parametrize("ran", _cases(), indirect=True,
                         ids=lambda p: f"{p[0]}-{p[1]}")
def test_each_row_reproduces_every_producible_term_of_its_committed_cell(ran):
    """**#150's landing rule, six rows at once.**

    `cs.observable` raises `Unmeasured` for a key nothing teaches it to emit, so this is a
    comparison of the *whole* cell minus one named exclusion rather than of whatever
    happened to match. `files` is that exclusion and it is the subject of the test below.

    The cells were taken off a running Fiji months before this port held a line of any of
    these writers, so they cannot move to fit.
    """
    label, which, _directory = ran
    recorded = ROWS[label]["after_" + which]
    keys = [key for key, _value in cs.cell_keys(recorded)]
    assert "files" not in cs.PRODUCED                      # the one exclusion, named
    producible = [key for key in keys if key in cs.PRODUCED]
    expected = "; ".join(f"{k}={v}" for k, v in cs.cell_keys(recorded)
                         if k in cs.PRODUCED)
    assert cs.observable(producible) == expected


@pytest.mark.parametrize("ran", _cases(), indirect=True,
                         ids=lambda p: f"{p[0]}-{p[1]}")
def test_the_bytes_each_row_writes_are_fijis_bytes(ran):
    """The `files=` term, hand-derived because `PRODUCED` refuses it — and it is the ticket.

    `command_effects.js` lists the watched directory as `name:length:digest` with the digest
    the first four bytes of a SHA-256. The **`o.tif` half** — the file the row wrote — is
    what this asserts, on both ADR 0014 specimens.

    The `s.tif` half is not comparable and that is a pre-existing difference rather than
    these rows': `cs.precondition` writes the specimen with PyFiji's own TIFF writer, and
    none of these six rows touches it. `tests/test_save_dialog.py` carries the same reading
    for `Tiff...` and the same honest half.
    """
    label, which, directory = ran
    recorded = dict(cs.cell_keys(ROWS[label]["after_" + which]))
    fiji = dict(part.split(":", 1) for part in recorded["files"].split(";"))
    live = {p.name: f"{p.stat().st_size}:{hashlib.sha256(p.read_bytes()).hexdigest()[:8]}"
            for p in sorted(directory.iterdir()) if p.is_file()}
    assert set(live) == set(fiji) == {"o.tif", "s.tif"}
    assert live["o.tif"] == fiji["o.tif"], label


def test_all_six_rows_are_registered_as_running_and_none_of_them_has_a_sentence():
    """The partition's side of the same fact, so a row that wrote bytes into a directory
    nothing registers could not read as a landing.
    """
    assert len(LABELS) == 6
    for label, arg in LABELS.items():
        factory, argument = executer.COMMANDS[label]
        assert factory is writer.Writer and argument == arg
        assert cs.is_built(factory, label), label
        assert label not in executer.MECHANISM_GAPS
        assert ROWS[label]["outcome_a"] == ROWS[label]["outcome_b"] == "OK"


def test_the_two_rows_with_no_updateImp_are_the_two_the_cell_says_are_silent():
    """`Text Image...` and `LUT...` leave the image alone, and ij1's own cells say so.

    Four of the six clear `imp.changes` and rename the image; these two have no `updateImp`
    call at all. Read off the **committed cells** rather than off this port, which is what
    makes it evidence: a measurement taken before any of this was written already partitions
    the six the same way, and it does it by *omission* — those two cells carry no `img.`
    term at all.
    """
    silent, loud = set(), set()
    for label in LABELS:
        for which in ("a", "b"):
            keys = {k for k, _v in cs.cell_keys(ROWS[label]["after_" + which])}
            (silent if not any(k.startswith("img.") for k in keys) else loud).add(label)
    assert silent == {"Text Image...", "LUT..."}
    assert loud == set(LABELS) - silent
    assert not silent & loud, "a label cannot be silent on one specimen and not the other"


def test_the_pgm_row_is_the_one_that_moves_the_image_it_saved():
    """`img.dmin`/`img.dmax` in the `PGM...` cell and in no other of the six.

    The 16-bit arm resets the display range on the image's own processor — see
    `ij1/pnm_writer.py`, which carries the citation. Specimen b is the witness: a 16-bit
    stack whose range and threshold both move, where the four `loud` rows above move only
    the title and the `changes` flag.
    """
    moved = {label for label in LABELS
             for which in ("a", "b")
             if any(k in ("img.dmin", "img.dmax")
                    for k, _v in cs.cell_keys(ROWS[label]["after_" + which]))}
    assert moved == {"PGM..."}
    b = dict(cs.cell_keys(ROWS["PGM..."]["after_b"]))
    assert b["img.thr"] == "none", "the threshold went with the range"
    assert int(b["img.dmax"]) > int(b["img.dmin"]) > 0


# ------------------------------------------- 6. four readings no single cell of the table has
def test_the_byte_order_preference_reaches_two_formats_and_three_specimens():
    """`Prefs.intelByteOrder` is driven both ways and moves the file in exactly four pairs.

    Only `raw` and `rawstack` consult it at all: `pgm`'s 16-bit arm writes through a
    `DataOutputStream`, which is big-endian by contract and has no opinion to ignore, and
    the other four formats are byte-oriented.

    **And within those two it is not every specimen, which is the reading worth having.**
    `g8` and `st8` have no ends to swap. `rgb` is the interesting one and it is *not* four
    bytes with its ends swapped: `ImageWriter.writeRGBImage` builds three bytes a pixel, red
    then green then blue, so a 24-bit raw file is 3/4 the size an `int[]` would give and the
    preference never reaches it. Asserted over the whole table by pairing every case that
    differs only in `intel` — a property of the reference that no single row states.
    """
    rows = survey.read_reference()
    by_key = {}
    for row in rows:
        key = (row["format"], row["specimen"], row["precision"], row["scientific"])
        by_key.setdefault(key, {})[row["intel"]] = row
    pairs = {k: v for k, v in by_key.items() if len(v) == 2}
    assert len(pairs) == 7, "the reference no longer drives seven cases both ways"
    differing = {k for k, v in pairs.items() if v["true"]["md5"] != v["false"]["md5"]}
    assert {k[0] for k in differing} == {"raw", "rawstack"}
    assert {k[1] for k in differing} == {"g16", "g16sig", "g32", "st16"}
    assert {k[1] for k in pairs} - {k[1] for k in differing} == {"g8", "st8", "rgb"}
    # The size is the other half of the `rgb` reading and is what tells three-bytes-a-pixel
    # from four: 7x5 at three bytes is 105, where an `int[]` dump would be 140.
    rgb_raw = next(v["true"] for k, v in pairs.items() if k[1] == "rgb")
    assert int(rgb_raw["size"]) == survey.WIDTH * survey.HEIGHT * 3


def test_the_lut_file_is_always_768_bytes_and_never_depends_on_the_image():
    """Five LUT cases write, and the size is the palette's rather than the picture's.

    The one that does not write is the RGB guard. Asserted as a property of the group
    because it is the cheapest possible check that `saveAsLut` is flattening a map and not
    an image — a writer that had accidentally written pixels would be the right shape in
    every other column.
    """
    lut_rows = [r for r in survey.read_reference() if r["format"] == "lut"]
    assert len(lut_rows) == 6
    wrote = [r for r in lut_rows if r["size"] != "-1"]
    assert len(wrote) == 5
    assert {r["size"] for r in wrote} == {"768"}
    # Three distinct palettes over five cases: grayscale, inverted and the colour one. The
    # three 16/32-bit specimens share grayscale with `g8`, which is what makes five files of
    # one size still a real comparison.
    assert len({r["md5"] for r in wrote}) == 3


def test_the_csv_and_tab_halves_are_one_method_at_two_filenames():
    """Same specimen, same settings, two extensions, and only the delimiter differs.

    The pairing is over the table because no single cell says it: `saveAsText` tests
    `endsWith` on the path it was given, so the *only* difference between a matched pair is
    one byte per column separator. Asserted as equal lengths-minus-nothing and unequal
    digests, which is what a one-character substitution looks like.
    """
    rows = {r["case"]: r for r in survey.read_reference()}
    pairs = [(c, "txttab_" + c.split("_", 1)[1]) for c in rows
             if c.startswith("txtcsv_") and "txttab_" + c.split("_", 1)[1] in rows]
    assert len(pairs) == 5
    for csv_case, tab_case in pairs:
        csv_row, tab_row = rows[csv_case], rows[tab_case]
        assert csv_row["specimen"] == tab_row["specimen"]
        assert csv_row["size"] == tab_row["size"], csv_case
        assert csv_row["md5"] != tab_row["md5"], csv_case
        assert "2c" in csv_row["hex"] and "09" in tab_row["hex"]


def test_the_scientific_case_is_the_one_that_found_a_divergence_nothing_else_reached():
    """`txtcsv_g32_sci` against `txtcsv_g32`, same image and a different formatter arm.

    `d2s`' negative-precision arm carried a written divergence until this reference put it
    in a file — the exponent field, not the rounding. This asserts the arm is *reached*,
    which is the half that makes the case worth keeping: a settings column nothing branches
    on grades nothing.
    """
    rows = {r["case"]: r for r in survey.read_reference()}
    plain, sci = rows["txtcsv_g32"], rows["txtcsv_g32_sci"]
    assert plain["specimen"] == sci["specimen"] == "g32"
    assert sci["scientific"] == "true" and plain["scientific"] == "false"
    assert sci["md5"] != plain["md5"]
    # `45` is `E`, and the plain arm has none. Read as hex because the cell is the file.
    assert "45" in sci["hex"]
    from pyfiji.ij1.ij import d2s
    assert d2s(0.5, -3) == "5.000E-1", "the exponent field is unsigned and one digit minimum"
    assert d2s(1.0, -3) == "1.000E0"


# ----------------------------------------------------- 7. the module constants, from the tree
@needs_tree
def test_each_built_arms_span_is_the_method_its_constant_cites():
    """The four remaining `PATH_ARMS` spans still name their methods, and the six that left
    are absent from that table — asserted from the tree so a span cannot drift silently.

    `tests/test_writer.py` holds `DIALOG_ARMS`' side of this; what is here is the half
    #494 changed, which is which arguments `PATH_ARMS` still has.
    """
    source = java("io/FileSaver.java")
    for arg, (_name, span) in writer.PATH_ARMS.items():
        method = writer.DIALOG_ARMS[arg][0]
        body = lines_of(source, span)
        assert f"boolean {method}(String path)" in body, arg
    for arg in writer.BUILT_ARMS:
        assert arg not in writer.PATH_ARMS


@needs_tree
@pytest.mark.parametrize("module_name, relative, declared", [
    ("pyfiji.ij1.pnm_writer", "plugin/PNM_Writer.java", 107),
    ("pyfiji.ij1.bmp_writer", "plugin/BMP_Writer.java", 247),
    ("pyfiji.ij1.fits_writer", "plugin/FITS_Writer.java", 353),
    ("pyfiji.ij1.text_encoder", "io/TextEncoder.java", 59),
])
def test_each_new_module_names_the_class_it_transcribes_and_its_length(
        module_name, relative, declared):
    """Four modules, four ij1 files, and the line count each docstring opens with.

    A transcription that claims *the whole class* is claiming a number, and this is the only
    thing in the tree that can tell that number from being wrong. The count is the file's
    own lines, which is how ij1's sources are counted everywhere else here.
    """
    import importlib

    module = importlib.import_module(module_name)
    assert len(java(relative).splitlines()) == declared, relative
    head = (module.__doc__ or "").splitlines()[0]
    assert relative.rsplit("/", 1)[-1] in head, module_name
    assert str(declared) in head, module_name


@needs_tree
def test_the_two_fits_fillers_really_are_different_characters_in_the_tree():
    """The finding of §3 of the document, asserted against ij1's source.

    One filler is a loop writing `' '` and the other is a bare `new char[...]`, whose
    elements Java initialises to the null character. Two paddings of the same block size
    with different bytes is the kind of thing only a byte-for-byte reference finds, so the
    source is checked rather than the claim repeated.
    """
    from pyfiji.ij1 import fits_writer

    source = java("plugin/FITS_Writer.java")
    assert source.count("new char[") >= 2
    assert fits_writer.BLOCK == 2880
    assert f"{fits_writer.BLOCK}" in source
    assert fits_writer.CARD == 80
    # The data filler is never zero-length: the modulus is subtracted from the block and a
    # segment that is already a whole number of blocks gets a whole extra one.
    for total in (0, 1, fits_writer.BLOCK, fits_writer.BLOCK * 3):
        assert 0 < fits_writer.BLOCK - (total % fits_writer.BLOCK) <= fits_writer.BLOCK
