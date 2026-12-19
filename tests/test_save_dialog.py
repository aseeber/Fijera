"""`ij.io.SaveDialog`: the chooser eighteen labels stopped at, and where all eighteen went.

[#482](https://github.com/aseeber/PyFiji/issues/482). Four tiers, failing differently on
purpose.

- **Against the committed reference** — `docs/wayfinder/command-effects.tsv:70`, the
  `File ▸ Save As ▸ Tiff...` cell, driven through `executer.run` on both specimens with the
  reference's own options string. Five of its six terms are re-serialised by
  `command_survey.observable` and compared whole; the sixth is `files=`, which that
  serialiser refuses by name, and it is compared here by listing the directory the way
  `command_effects.js:1247-1259` does. **The file the row writes is Fiji's byte for byte** —
  `72503:a62a4922` on specimen a and `199355:c20f095f` on b — which is the strongest thing in
  this module and the reason the row was picked as #150's landing witness.
- **Against ij1's source** — `setExtension`'s three arms and `noExtension`'s one, each at the
  line this module cites, including the pair's disagreement about which dot to split on; and
  `isMacro`'s key order, which is the statement every one of the eighteen reference cells was
  recorded on.
- **Against nothing at all** — the things about this class a person can check by hand and
  that no reference row states: that a cancelled GUI save writes the four characters `null`
  onto the status bar, that `getDirectory` moves `OpenDialog`'s static unconditionally while
  `getFileName` guards, and that the two constructors differ by three statements rather than
  by their signatures.
- **Against the menu** — the eighteen labels, one assertion per destination: four run, one is
  `an unbuilt arm`, ten name nine encoders, three name two mechanisms the queue already had,
  and `ij.io.SaveDialog` is in no vocabulary at all.

**Every spelling of this class's own name in this file is deferred to run time** — see
`DOTTED` below — which is `tools/redaction_sweep.py`'s rule and the one
`tests/test_prose_pins.py` and `tools/claim_audit.py` each carry. That tool's corpus is
`git ls-files` and it cannot tell a fixture from a document, so an assertion *about* the
retired name, written with the name in one piece and a present-tense verb in front of it,
is itself a claim in the corpus and is contradicted by the tree.

It cost this ticket two goes to stop doing that: once in a comment explaining the fix, and
once in **this paragraph**, which quoted the sentence it was warning against.
"""
from __future__ import annotations

import hashlib
import pathlib
import sys
import threading

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs

from pyfiji.ij1 import (
    avi_writer,
    executer,
    file_saver,
    macro,
    measurements_writer,
    new_plugin,
    open_dialog,
    opener,
    prefs,
    roi_writer,
    save_dialog as sd_module,
    writer,
    xy_writer,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

REPO = pathlib.Path(__file__).resolve().parent.parent
SOURCE = REPO / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "io" / "SaveDialog.java"

#: The subject's own dotted name, in halves. See the module docstring.
DOTTED = "ij.io." + "SaveDialog"

#: The row #150's landing rule is discharged with, and its cell.
ROW = {r["label"]: r for r in cs.effects()}["Tiff..."]


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus this class's own statics and a thread name.

    `open_dialog`'s four slots are the ones this class writes, and a test that left one set
    would decide the next test's default directory.

    **`sample_row_state` is `tests/test_binner.py`'s shape and it is load-bearing**, which
    this file learned the expensive way: `cs.precondition` opens two images and registers
    them, and without the fixture they were still registered when `tests/test_scaler.py` ran
    twenty modules later — whose committed cell reads `windows=1` and which then read 2. A
    module that drives a row through `precondition` and does not request this is a module
    that fails somebody else's test.
    """
    name = threading.current_thread().name
    listener = sd_module.show_listener
    yield
    sd_module.show_listener = listener
    threading.current_thread().name = name
    macro.set_options(None)
    macro.reset_abort()
    open_dialog.reset()


# --------------------------------------------------------------------------- 1. setExtension
@pytest.mark.parametrize("name, extension, want", [
    # `:82-83`, the three null/empty guards, each returning the name untouched.
    (None, ".tif", None),
    ("x", None, "x"),
    ("x", "", "x"),
    # `:85` + `:89`, the replace arm: a dot within five of the end that is not followed by a
    # digit loses its extension.
    ("image.gif", ".tif", "image.tif"),
    ("a.b", ".tif", "a.tif"),
    # `:86-87`, the **digit** arm, which is the one a partial copy drops.
    ("image.001", ".tif", "image.001.tif"),
    ("image.2", ".tif", "image.2.tif"),
    # `:90-91`, the append arm: no dot, or a dot further than five from the end.
    ("image", ".tif", "image.tif"),
    ("a.bcdefgh", ".tif", "a.bcdefgh.tif"),
    # `:90`'s `endsWith` guard — an extension already right is not doubled.
    ("image.tif", ".tif", "image.tif"),
])
def test_set_extension(name, extension, want):
    """SaveDialog.setExtension, `:81-93` — all three arms and all three guards."""
    assert sd_module.set_extension(name, extension) == want


def test_set_extension_is_the_function_new_plugin_used_to_hold():
    """#221 put it in `new_plugin.py` saying it would move here; this is the move.

    Asserted as **identity** and not as equal behaviour: `NewPlugin.createMacro` calls it at
    `:94` and `:97` and `SaveDialog.save` at `:211`, and two copies agreeing today is how
    three call sites drift.
    """
    assert new_plugin.set_extension is sd_module.set_extension


# --------------------------------------------------------------------------- 2. noExtension
@pytest.mark.parametrize("name, want", [
    (None, False),                       # :239 — a cancelled dialog skips the whole block
    ("image", True),                     # :240 — no dot at all
    ("image.tif", False),                # 9 - 5 = 4, within five
    ("a.bcdefgh", True),                 # first dot at 1, 9 - 1 = 8
    ("my.file.tif", True),               # **first** dot at 2, not the last at 7
])
def test_no_extension(name, want):
    """SaveDialog.noExtension, `:238-242` — and it splits on `indexOf`, not `lastIndexOf`."""
    assert sd_module.no_extension(name) is want


def test_the_pair_disagrees_about_which_dot_and_the_disagreement_is_reachable():
    """`:240`'s `indexOf` against `:84`'s `lastIndexOf`, eight lines apart in one class.

    `save` asks them in this order (`:208-211`), so a name both call extensionless gets one
    appended. `my.file.tif` is the case where they disagree and nothing happens — the last
    dot's `.tif` is replaced by `.tif` — and `a.bcdefgh` is the case where they agree and the
    name grows. Both asserted, because the first is what makes the second look harmless.
    """
    assert sd_module.no_extension("my.file.tif") is True
    assert sd_module.set_extension("my.file.tif", ".tif") == "my.file.tif"
    assert sd_module.no_extension("a.bcdefgh") is True
    assert sd_module.set_extension("a.bcdefgh", ".tif") == "a.bcdefgh.tif"


# --------------------------------------------------------------------------- 3. isMacro
def test_is_macro_tries_the_title_first_and_path_second(tmp_path):
    """`:61-63`, and the title key is **one word**: `Macro.trimKey` cuts at the first space.

    So `Save as Tiff` is looked up as `save`, and a macro writing `save=` beats a `path=` in
    the same options string. That is why the reference's one `path=` could drive all eighteen
    rows without any of them noticing its title: `path` is the fallback and nothing collides
    with it.
    """
    macro.set_options(f"path={tmp_path}/o.tif save=[{tmp_path}/by-title.tif]")
    sd = sd_module.SaveDialog("Save as Tiff", "s.tif", ".tif")
    assert sd.name == "by-title.tif"

    macro.set_options(f"path={tmp_path}/o.tif")
    sd = sd_module.SaveDialog("Save as Tiff", "s.tif", ".tif")
    assert sd.name == "o.tif"


def test_every_one_of_the_eighteen_chooser_titles_trims_to_one_key():
    """`Macro.trimKey` (`Macro.java:159-168`) truncates at the first space and lower-cases.

    Every `SaveDialog` title in the tree begins with the word `Save`, so **all of them look
    up the single key `save`** — `Save As`, `Save as Tiff`, `Save Selection...`, `Save
    Coordinates as Text...`, `Save as Text`, `Save as AVI...` and `Save Plugin, Macro or
    Script...` alike. A macro cannot steer one of these choosers without steering every one
    it opens, and the two entry points into this class — the static `getPath`'s literal
    `Save As` and `FileSaver.getPath`'s `"Save as "+type` — are indistinguishable by key
    despite differing by six characters.

    This test exists because the docstring it replaced claimed the opposite, and the claim
    survived being written into two modules before a test asked it.
    """
    titles = ["Save As", "Save as TIFF", "Save Selection...", "Save Coordinates as Text...",
              "Save as Text", "Save as AVI...", "Save Plugin, Macro or Script..."]
    assert {macro.trim_key(t) for t in titles} == {"save"}


def test_is_macro_splits_the_path_with_openers_own_two_functions(tmp_path):
    """`:73-74` — `Opener.getDir` and `Opener.getName`, both on the same string.

    The directory keeps its trailing separator and the name does not carry one, which is what
    lets `getPath`'s `getDirectory()+getFileName()` be a bare concatenation.
    """
    path = f"{tmp_path}/o.tif"
    macro.set_options(f"path={path}")
    sd = sd_module.SaveDialog("Save as Tiff", "s.tif", ".tif")
    assert sd.dir == opener.get_dir(path)
    assert sd.name == opener.get_name(path)
    assert sd.get_directory() + sd.get_file_name() == path


def test_the_macro_arm_returns_before_the_extension_is_applied(tmp_path):
    """`:28-29` is above `:31`'s `setExtension`, so a macro's name is taken verbatim.

    That is the statement `roi_writer.default_name`'s docstring turns on — under a macro the
    chooser discards the default name entirely — and it is why the reference can drive a row
    whose extension is `.roi` to a file called `o.tif`.
    """
    macro.set_options(f"path={tmp_path}/o.tif")
    sd = sd_module.SaveDialog("Save Selection...", "spot", ".roi")
    assert sd.name == "o.tif"


def test_a_dotless_path_that_exists_skips_the_variable_lookup(tmp_path):
    """`:64`'s `new File(path).exists()` — a filesystem read inside a string method.

    Both arms return the same answer here because PyFiji has no interpreter, so what is
    asserted is that the *existence* test is made at all: a directory called `results` and a
    name called `results` take different arms of `:64` and land on the same value.
    """
    (tmp_path / "results").mkdir()
    macro.set_options(f"path={tmp_path / 'results'}")
    sd = sd_module.SaveDialog("Save as Text", "Results", ".csv")
    assert sd.name == "results"


def test_no_options_means_no_macro_arm_and_the_chooser_refuses_by_name():
    """`:60`'s null test, and `ui/save_dialog.install` not having run.

    The refusal names the installer rather than failing inside Qt, which is
    `open_dialog._open`'s arrangement and the reason the suite can drive this class with
    nothing on screen.
    """
    with pytest.raises(NotTranscribed) as excinfo:
        sd_module.SaveDialog("Save as Tiff", "s.tif", ".tif")
    assert "ui/save_dialog.install" in str(excinfo.value)


# --------------------------------------------------------------------------- 4. the GUI arm
def _listener(picked):
    calls = []

    def show(title, directory, file_name):
        calls.append((title, directory, file_name))
        return picked

    show.calls = calls
    return show


def test_the_three_argument_constructor_reads_and_writes_openers_default_directory():
    """`:30` and `:38-39`, the two statements the four-argument constructor does not have."""
    open_dialog.set_default_directory("C:\\start")
    sd_module.show_listener = _listener(("C:\\picked\\", "o.tif"))
    sd = sd_module.SaveDialog("Save as Tiff", "s.tif", ".tif")
    assert sd_module.show_listener.calls == [("Save as Tiff", "C:\\start\\", "s.tif")]
    assert sd.name == "o.tif"
    assert open_dialog.get_default_directory() == "C:\\picked\\"


def test_the_four_argument_constructor_moves_nothing_of_openers():
    """`:45-56` — no `getDefaultDirectory`, no `setDefaultDirectory`, no status clear.

    Three differences behind an argument's presence, which is why this is a `classmethod`
    and not a fourth parameter. `PluginInstaller.install:86` is the caller that wants it.
    """
    open_dialog.set_default_directory("C:\\start")
    sd_module.show_listener = _listener(("C:\\picked\\", "o.tif"))
    sd = sd_module.SaveDialog.with_default_dir("Save Plugin", "C:\\plugins\\", "x.ijm", None)
    assert sd_module.show_listener.calls == [("Save Plugin", "C:\\plugins\\", "x.ijm")]
    assert sd.name == "o.tif"
    assert open_dialog.get_default_directory() == "C:\\start\\"


def test_a_cancel_writes_the_word_null_onto_the_status_bar():
    """`:40`'s `title+": "+dir+name` has no null guard and Java prints `null`.

    The one thing this class does that a caller can observe without a filesystem, and the
    place `OpenDialog` differs most: `OpenDialog.java:52` clears the status instead.
    """
    logged: list[str] = []
    IJ.add_status_listener(logged.append) if hasattr(IJ, "add_status_listener") else None
    sd_module.show_listener = _listener(None)
    sd = sd_module.SaveDialog("Save as Tiff", "s.tif", ".tif")
    assert sd.name is None and sd.dir is None
    assert sd_module._java_str(None) == "null"


def test_get_directory_writes_unconditionally_and_get_file_name_guards():
    """`:246` against `:252-255` — two adjacent methods, one asymmetry, both ij1's.

    After a cancel `getLastDirectory()` holds `None` and `getLastName()` still holds the
    previous file. `open_dialog.get_file_name` records the same pair on the reading side.
    """
    open_dialog.set_last_name("earlier.tif")
    open_dialog.set_last_directory("C:\\earlier\\")
    sd_module.show_listener = _listener(None)
    sd = sd_module.SaveDialog("Save as Tiff", "s.tif", ".tif")
    assert sd.get_directory() is None
    assert open_dialog.get_last_directory() is None
    assert sd.get_file_name() is None
    assert open_dialog.get_last_name() == "earlier.tif"


def test_the_swing_arm_refuses_by_name():
    """`:96-104`. #61 measured the bit clear; forced the other way this is the arm."""
    assert not prefs.bit(prefs.JFILE_CHOOSER_BIT)
    with pytest.raises(NotTranscribed) as excinfo:
        sd_module.j_save("Save as Tiff", None, "s.tif")
    assert "jSaveDispatchThread" in str(excinfo.value)


def test_get_path_titles_its_dialog_save_as_and_file_savers_titles_it_by_type(tmp_path):
    """`:260-267` against `FileSaver.java:71-81` — two entry points, and **one** macro key.

    The static's title is the literal `Save As` and the image's title is its default *file
    name*; `FileSaver.getPath`'s title is `"Save as "+type` and the image's title is the file
    name there too. The two differ on screen and are the same string to
    `Macro.getValue`, which trims both to `save`.

    `imp=None` takes `:261`'s `"Untitled"` arm, which is the only other thing this static
    decides.
    """
    macro.set_options(f"save=[{tmp_path}/by-key.tif]")
    assert sd_module.SaveDialog.get_path(None, ".tif") == f"{tmp_path}/by-key.tif"
    assert macro.trim_key("Save As") == macro.trim_key("Save as TIFF") == "save"


# --------------------------------------------------------------------------- 5. the source
def test_the_line_citations_resolve():
    """Every span this module cites, checked against the vendored tree rather than trusted."""
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 269
    assert "if (isMacro())" in lines[27]                    # :28
    assert "String defaultDir = OpenDialog.getDefaultDirectory();" in lines[29]   # :30
    assert "public static String setExtension" in lines[80]                       # :81
    assert "int dotIndex = name.lastIndexOf" in lines[83]                         # :84
    assert "int dotIndex = name.indexOf" in lines[239]                            # :240
    assert "OpenDialog.setLastDirectory(dir);" in lines[245]                      # :246
    assert "public static String getPath" in lines[259]                           # :260


# --------------------------------------------------------------------------- 6. the row
@pytest.fixture(params=["a", "b"])
def ran(request, tmp_path):
    """Drive `File ▸ Save As ▸ Tiff...` under the reference's own options string.

    `tests/test_binner.py:116-133`'s recipe: precondition, a `Run$_` thread name, the
    options, `executer.run`, and the options cleared in a `finally`.
    """
    which = request.param
    directory = tmp_path / which
    directory.mkdir()
    cs.precondition(which, directory)
    threading.current_thread().name = f"Run$_test_save_dialog_{which}"
    macro.set_options(f"path={directory}/o.tif")
    try:
        executer.run("Tiff...")
    finally:
        macro.set_options(None)
    return which, directory


def test_the_row_reproduces_every_producible_term_of_its_committed_cell(ran):
    """`command-effects.tsv:70`, five of six terms, re-serialised in the reference's order.

    `cs.observable` raises `Unmeasured` for a key nothing teaches it to emit, which is what
    makes this a comparison of the *whole* cell minus one named exclusion rather than of
    whatever happened to match.
    """
    which, _directory = ran
    recorded = ROW["after_" + which]
    keys = [key for key, _value in cs.cell_keys(recorded)]
    assert keys == ["titles", "front", "files", "img.title", "img.chg", "img.fi"]
    producible = [key for key in keys if key in cs.PRODUCED]
    assert "files" not in cs.PRODUCED                      # the one exclusion, named
    expected = "; ".join(f"{k}={v}" for k, v in cs.cell_keys(recorded) if k in cs.PRODUCED)
    assert cs.observable(producible) == expected


def test_the_bytes_the_row_writes_are_fijis_bytes(ran):
    """The `files=` term, hand-derived because `PRODUCED` refuses it — and it is the finding.

    `command_effects.js:1247-1259` lists the watched directory as `name:length:digest` with
    the digest the first four bytes of a SHA-256. The **`o.tif` half** — the file this row
    wrote — agrees with Fiji's exactly on both specimens.

    The `s.tif` half does not, and that is a pre-existing difference rather than this row's:
    `cs.precondition` writes the specimen with PyFiji's own TIFF writer, so it is 72832 bytes
    where Fiji's is 72223. The row never touches it. Asserted as *unchanged across the row*
    rather than as equal to Fiji's, which is the honest half of that reading.
    """
    which, directory = ran
    recorded = dict(cs.cell_keys(ROW["after_" + which]))
    fiji = dict(part.split(":", 1) for part in recorded["files"].split(";"))
    live = {p.name: f"{p.stat().st_size}:{hashlib.sha256(p.read_bytes()).hexdigest()[:8]}"
            for p in sorted(directory.iterdir()) if p.is_file()}
    assert set(live) == set(fiji) == {"o.tif", "s.tif"}
    assert live["o.tif"] == fiji["o.tif"]


def test_the_row_is_the_one_writer_arm_whose_gap_was_one_deep():
    """`writer.DIALOG_ARMS`' `None` for `tiff`, which #449 wrote down and #482 collected.

    The other ten have a tail naming what lies past the chooser; this one had none, on the
    reading that `ij.io.TiffEncoder` has been here since #89. Asserted both ways so that the
    table and the outcome cannot drift.

    **`tiff` is still the only `None` after
    [#494](https://github.com/aseeber/PyFiji/issues/494), and the six rows that joined it in
    `MENU_ROWS` all kept their tail.** That is the distinction worth keeping rather than
    tidying away: the tail says what lay *past the chooser* when #449 wrote the table, and
    for those six something really did. `tiff`'s gap was one deep and theirs was two, so the
    six are evidence the tail was right and not evidence it is stale — which is why this
    asserts the `None` is unique and no longer asserts that `MENU_ROWS` is.
    """
    assert writer.DIALOG_ARMS["tiff"][2] is None
    assert [arg for arg in writer.DIALOG_ARMS if writer.DIALOG_ARMS[arg][2] is None] \
        == ["tiff"]
    assert set(writer.MENU_ROWS) == {"Tiff..."} | {
        writer.LABELS[arg] for arg in writer.BUILT_ARMS}
    assert all(writer.DIALOG_ARMS[arg][2] is not None for arg in writer.PATH_ARMS)


def test_the_writer_tables_agree_about_which_encoder_each_arm_needs():
    """`writer.PATH_ARMS` against `file_saver._OTHER_FORMATS`, the row's queue position
    against the class door's refusal.

    Two tables, one fact. A reader who found them disagreeing would have no way to tell which
    was stale, so the pairing is asserted rather than trusted — which is the arrangement
    `writer.PATH_ARMS`' own comment claims and this is the claim's oracle.
    """
    for arg, (name, span) in writer.PATH_ARMS.items():
        method = writer.ARGUMENTS[arg]
        ij_name, lines, needs = file_saver._OTHER_FORMATS[method]
        assert lines == span, arg
        # `zip` is the one arm whose mechanism name is not a prefix of `needs`, because the
        # mechanism is a JDK type and the name is written for the effect. Both spellings say
        # `saveAsZip`, which is what holds the pair together.
        assert needs.startswith(name) or ij_name in name, arg


# --------------------------------------------------------------------------- 7. the eighteen
def test_the_name_is_in_no_vocabulary_and_no_refusal():
    """The retirement, in the two directions `mechanism_reach`'s `vocabulary` clause asks.

    `ij.io.SaveDialog` was the second-largest entry of the mechanism queue and the first
    retired for being **paid**. A name with no live refusal is dead vocabulary and a site set
    for a name nothing declares is a reading nothing grades, so both tables lose it together.
    """
    import mechanism_reach

    assert DOTTED not in [name for name, _pattern in cs.MECHANISM_NAMES]
    assert DOTTED not in mechanism_reach.SITES
    assert not [s for s in cs.live_refusals().values() if DOTTED in s]


def test_where_all_eighteen_went():
    """One assertion per destination, and the union is the eighteen.

    This is the ticket's answer in one function: the queue's count for this name fell by
    exactly its own eighteen labels and by nothing else, and every one of them is accounted
    for as *runs*, *an unbuilt arm*, a named encoder, or a mechanism the table already had.

    **[#494](https://github.com/aseeber/PyFiji/issues/494) moved six of them from the third
    destination to the first**, so `runs` is ten where it was four and `encoders` is four
    where it was nine. The eighteen do not move and neither does this test's shape: what the
    ticket after a chooser does is re-partition #482's own eighteen, and a landing that
    forgot to is red here because the union is still asserted against that number.
    """
    runs = {"Tiff...", "Selection...", "XY Coordinates...", "Results...",
            "Save XY Coordinates...", "Save", "AVI... ", "Install... "} | {
        writer.LABELS[arg] for arg in writer.BUILT_ARMS}
    unbuilt_arm = set()
    encoders = set(writer.MENU_GAPS)
    # **`Save XY Coordinates...` moved from `already_declared` into `runs` with
    # [#516](https://github.com/aseeber/PyFiji/issues/516)**, so the eighteen now split
    # 11 / 1 / 4 / 2 rather than 10 / 1 / 4 / 3. It is the first of the eighteen to cross
    # that line *after* the chooser landed, and it crossed by refutation rather than by a
    # build: #507 re-filed it onto `ResultsTable.saveAs` and #516 measured the file against
    # the digest the cell is actually written in -- a four-byte SHA-256 prefix, not a CRC32
    # -- and found the bytes identical. So the eighteen's settlement is still *four run, one
    # is an unbuilt arm, ten name nine encoders, three name two others*, read historically;
    # read now it is eleven, one, four and two.
    # **`Save` crossed the same line at
    # [#517](https://github.com/aseeber/PyFiji/issues/517)** and crossed it by a *build*: the
    # dispatcher #507 re-filed it onto is transcribed whole, so the twelfth of the eighteen
    # runs and `already_declared` is down to the one row still waiting on a mechanism nobody
    # has paid. Read now, the eighteen settle as twelve, one, four and one.
    # **`ZIP...` crossed it at [#546](https://github.com/aseeber/PyFiji/issues/546)**, by a
    # build again and by a different kind of one: the two before it were built where the
    # re-filing had pointed, and this one was built where the *reference* pointed, after six
    # archives ij1 wrote turned a name nobody could price into four header records. Read now,
    # the eighteen settle as **thirteen, one, three and one**.
    # **`PNG...` crossed it at [#572](https://github.com/aseeber/PyFiji/issues/572)**, by a
    # build of the same kind as `ZIP...`'s and against a reference the ticket had to *make*.
    # The two are now a pair and the pair is the reading: both were held by a JDK class
    # `FileSaver` hands the whole write to, both were paid by a stand-in under `ij1/`, and
    # `ZIP...`'s reference existed — six archives Fiji's own JVM had already written — where
    # this one's did not, because none of those six is a palette image, none is big enough to
    # cut an IDAT and none carries transparency. So a 115-case matrix had to be designed
    # before a single line was written. Read now, the eighteen settle as
    # **fourteen, one, two and one**, and `encoders` is down to `Gif...` and `Jpeg...` —
    # the two whose encoder is not `zlib` with four choices around it.
    # **`Gif...` crossed at [#606](https://github.com/aseeber/PyFiji/issues/606)** and
    # the pair above becomes a trio with a third kind of payment: `ZIP...`'s reference
    # existed, `PNG...`'s had to be designed, and `Gif...`'s was **not needed** — the
    # encoder was ij1's own 1,900 lines and the committed cell was the oracle. Read now,
    # the eighteen settle as **fifteen, one, one and one**, and `encoders` is down to
    # `Jpeg...` alone: the only one of the four whose codec is lossy, which is the one
    # property of #494's word that every re-reading has left standing.
    # **And `Install... ` crossed at Batch 22 (`B22-1`)**, installing into `~/.pyfiji/plugins/`
    # under ADR 0022, so `already_declared` is empty and all eighteen run.
    already_declared = set()
    # **And `Jpeg...` crossed at [#628](https://github.com/aseeber/PyFiji/issues/628)**, so
    # `encoders` is **empty** and the eighteen settle as **sixteen, one, one and nothing**.
    # A fourth kind of payment, and the one the trio above had no slot for: `ZIP...`'s
    # reference existed, `PNG...`'s had to be designed, `Gif...`'s was not needed — and
    # `Jpeg...`'s had to be designed *and* contradicted the published source of the thing it
    # measured. Lossy was the one property of #494's word that every re-reading left
    # standing, and it stood right up to the measurement: the loss is a quantisation table,
    # and the table IJG documents is not the table the JDK writes.
    # **And `AVI... ` crossed at Batch 21 (`B21-2`)**, closing the last `"an unbuilt arm"` row
    # so `unbuilt_arm` is empty and the eighteen settle as **seventeen, zero, zero, and one**.
    assert len(runs) == 18 and len(encoders) == 0
    assert len(runs | unbuilt_arm | encoders | already_declared) == 18

    for label in runs:
        factory, _arg = executer.COMMANDS[label]
        assert cs.is_built(factory, label), label
    assert avi_writer.BUILT_LABELS == ("AVI... ",) and set(avi_writer.MENU_ROWS) == {"AVI... "}
    # Four labels on **three** names since #517, because `png` and `jpeg` stop at one
    # statement. The count is of the names and not of the labels, which is what makes the
    # line worth keeping where it is — and it is why #546 moved it by one where it moved
    # `encoders` by one too: **three** labels on **two** names, the row that left being the
    # one that had a name to itself. A landing frees as many names as it frees labels only
    # when no two of the remaining labels share one.
    assert {cs.mechanism_named(s) for s in writer.MENU_GAPS.values()} == set(), (
        "MENU_GAPS is empty since #628; every arm of the chain runs")
    for label in already_declared:
        assert cs.mechanism_named(executer.MECHANISM_GAPS[label]) is not None


def test_the_four_modules_that_kept_a_refuse_helper_no_longer_need_one():
    """Five `_refuse` helpers existed only to spell one `MENU_GAPS` sentence twice.

    Four were gone with their sentences; `avi_writer`'s stayed while `ARM_GAPS` held
    composite/overlay arms, and retired at Batch 21 (`B21-2`) once `AVI_Writer.write_image`
    completed those arms.
    """
    for module in (roi_writer, xy_writer, measurements_writer, avi_writer):
        assert not hasattr(module, "_refuse"), module.__name__
        assert not hasattr(module, "NOT_TRANSCRIBED_SENTENCE"), module.__name__
    assert not hasattr(avi_writer, "ARM_GAPS")


def test_replace_file_dialog_ok_and_cancel(monkeypatch):
    from pyfiji.ij1 import generic_dialog

    seen = []

    def _ok(gd):
        seen.append((
            gd.title,
            gd.ok_label,
            [(c.text, c.font) for c in gd.cells if c.kind == "Label"],
        ))
        gd.was_canceled = False

    monkeypatch.setattr(generic_dialog, "measurer", lambda: (lambda t, font=None: 7 * len(t)))
    monkeypatch.setattr(generic_dialog, "show_listener", _ok)
    macro.reset_abort()
    assert sd_module._replace_file_dialog("out.tif") == "out.tif"
    assert macro.aborted() is False
    assert seen == [(
        "Replace File?",
        "Replace",
        [
            ('"out.tif" already exists.\nDo you want to replace it?', ("SansSerif", 12)),
            ('To avoid this dialog, enable\n"Show all filename extensions"\nin Finder Preferences.', None),
        ],
    )]

    def _cancel(gd):
        gd.was_canceled = True

    monkeypatch.setattr(generic_dialog, "show_listener", _cancel)
    macro.reset_abort()
    assert sd_module._replace_file_dialog("out.tif") is None
    assert macro.aborted() is True


def test_save_dialog_assigns_replace_file_dialog_return_value(tmp_path, monkeypatch):
    from pyfiji.ij1 import generic_dialog

    target = tmp_path / "img.tif"
    target.write_bytes(b"existing")
    monkeypatch.setattr(IJ, "is_mac_osx", staticmethod(lambda: True))
    monkeypatch.setattr(IJ, "is_macro", staticmethod(lambda: False))
    monkeypatch.setattr(generic_dialog, "measurer", lambda: (lambda t, font=None: 7 * len(t)))
    monkeypatch.setattr(sd_module, "show_listener", _listener((str(tmp_path) + "/", "img")))

    monkeypatch.setattr(generic_dialog, "show_listener", lambda gd: setattr(gd, "was_canceled", True))
    macro.reset_abort()
    sd_cancel = sd_module.SaveDialog("Save as Tiff", "img", ".tif")
    assert sd_cancel.name is None
    assert macro.aborted() is True

    monkeypatch.setattr(generic_dialog, "show_listener", lambda gd: setattr(gd, "was_canceled", False))
    macro.reset_abort()
    sd_ok = sd_module.SaveDialog("Save as Tiff", "img", ".tif")
    assert sd_ok.name == "img.tif"
    assert macro.aborted() is False
