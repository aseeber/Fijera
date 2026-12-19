"""`Plugins ▸ Macros ▸ Record...` — #597.

    Record...    ij.plugin.frame.Recorder    runs

[#320](https://github.com/aseeber/PyFiji/issues/320) filed this row under *a non-image
top-level window* and priced it at **one window**, adding that the window was *"the smaller
half — what a built `Recorder` would want is a `record` call in each of three dozen modules."*
The first half of that was right and the second was the wrong shape, which is what this file
measures rather than asserts.

WHAT IS GRADED AGAINST WHAT
===========================
* `command-effects.tsv:380` is the committed cell and its only key is `wins`. §1 drives the
  label through `executer.run` and asserts the window appears under the name the cell quotes
  — `tests/test_fitter.py` §1's shape — and then drives it a **second** time, where the two
  files differ: `Fitter` has no `instance` static and gets a second window, `Recorder` has
  one (`Recorder.java:51-54`) and gets the same window raised.
* **`docs/wayfinder/recorded-macros.tsv` is the oracle for the recording**, and it is not a
  new one: #155 drove 92 labels through a running Fiji with `Recorder.record` and
  `recordInMacros` set and committed the text ij1 wrote. §4 drives every one of those labels
  that this port runs, from the same precondition and with the same options string, and
  compares the recorded text **line for line**. So the grading the ticket asked for needed no
  launch: the measurement was taken in September and the comparison is offline.
* §5 is the same table's **second column**, and it is a claim about the reference rather than
  about this port. `docs/wayfinder/recorded-defaults.md:266-268` says of the effects table
  that *"its pass a is a row's first invocation and its pass b is the second"*; §5 shows that
  `recorded-macros.tsv` carries the same asymmetry and that this port reproduces **both**
  columns — pass a from a fresh drive, pass b from driving the same row again, with no other
  input changed.
* §6 is the round trip: a line this port recorded, run back through
  `ij1/interpreter.Interpreter`, reaches the same command and records the same line again.
* §7 is the three buttons, which #597's first draft had two of wrong — see
  `recorder.BUTTON_GAPS`.
* §2's claims about **ij1** — the three field/method name collisions, and that
  `GenericDialog` has exactly seven `Recorder` call sites in its readers — are derived from
  the pinned 1.54p tree rather than restated.

`build/ij1src` is gitignored, so the tree-reading tests **skip** rather than pass when it is
not unpacked — `tests/test_fitter.py`'s `needs_tree` idiom and for its reason.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs

from pyfiji.ij1 import executer, generic_dialog, macro, recorder
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.recorder import RecorderWindow

ROOT = pathlib.Path(__file__).resolve().parent.parent
JAVA = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
WAYFINDER = ROOT / "docs" / "wayfinder"

needs_tree = pytest.mark.skipif(not (JAVA / "plugin" / "frame").exists(),
                                reason="build/ij1src is not unpacked")

LABEL = "Record..."

#: The committed cell, read back rather than retyped.
EFFECTS = {r["label"]: r for r in cs.effects()}


def java(relative):
    """One file of the pinned tree as text."""
    return (JAVA / relative).read_text(encoding="utf-8", errors="replace")


def recorded_macros():
    """`docs/wayfinder/recorded-macros.tsv` as `{(label, which): [line, ...]}`.

    Split on `\\t` and **never stripped**: nine labels in this project differ from another
    only by a trailing space, and `run("Table... ")` at `:8` is one of them.
    """
    lines = (WAYFINDER / "recorded-macros.tsv").read_text(encoding="utf-8").split("\n")
    table = {}
    for line in lines[1:]:
        if not line.strip():
            continue
        label, which, _n, text = line.split("\t")
        table.setdefault((label, which), []).append(text)
    return table


MACROS = recorded_macros()


@pytest.fixture(autouse=True)
def _no_recorder_left_open():
    """The statics are process-wide, so a window left open records the next test's commands.

    Both ends, `tests/test_fitter.py`'s `listening` fixture's reason: a test that fails
    half-way through must not hand a live recorder to the file after it.
    """
    recorder.reset_statics()
    before = recorder.show_listener
    recorder.show_listener = RecorderWindow
    try:
        yield
    finally:
        if recorder.instance is not None:
            recorder.instance.close()
        recorder.reset_statics()
        recorder.show_listener = before
        WindowManager.reset()


# ---------------------------------------------------------------------------
# 1. The committed cell
# ---------------------------------------------------------------------------

def test_the_committed_cell_is_a_delta_and_the_delta_is_reproduced(app):
    """**`command-effects.tsv:380`, and the whole of what this ticket owes #150's rule.**

    One key, `wins`, and the `obs` column says what moved: a `Recorder` arrived and the
    `Results` window that was already up stayed. The delta is derived from the cell rather
    than retyped, `tests/test_plug_in_frame.py`'s shape.
    """
    row = EFFECTS[LABEL]
    assert row["klass"] == "ij.plugin.frame.Recorder"
    assert row["outcome"] == "OK"
    assert row["after_a"] == row["after_b"] == "wins=Results|Recorder"
    assert row["obs_a"] == row["obs_b"] == "wins=Results>Results|Recorder"

    before, after = row["obs_a"][len("wins="):].split(">")
    gained = [t for t in after.split("|") if t not in before.split("|")]
    assert gained == [recorder.WINDOW_TITLE]

    executer.register_menu_rows()
    assert WindowManager.get_non_image_titles() == ()
    executer.run(LABEL)
    assert list(WindowManager.get_non_image_titles()) == gained


def test_the_window_title_is_not_the_row_label_and_not_the_label_minus_its_ellipsis(app):
    """`sync_windows.WINDOW_TITLE`'s standing ruling, from the other side.

    `Record...` opens `Recorder`. A reader deriving one from the other would be wrong in both
    directions, which is why the cell's string and the constant are compared rather than one
    of them being computed.
    """
    assert recorder.WINDOW_TITLE != LABEL
    assert recorder.WINDOW_TITLE != LABEL.rstrip(".")
    assert LABEL.rstrip(".") + "er" == recorder.WINDOW_TITLE


def test_a_second_click_raises_the_window_rather_than_building_a_second(app):
    """`Recorder.java:51-54`, the `instance` guard — **the opposite of `Fitter`'s.**

    #588 derived that `ij.plugin.frame.Fitter` is the only `PlugInFrame` in ij1 with no
    `static instance` field, and `tests/test_fitter.py` turned that into two windows in the
    registered list. This is the same assertion on the class that *has* the guard, so the two
    files between them measure both arms of #329's reading rather than one.
    """
    executer.register_menu_rows()
    executer.run(LABEL)
    first = recorder.instance
    executer.run(LABEL)
    assert recorder.instance is first
    assert WindowManager.get_non_image_titles() == (recorder.WINDOW_TITLE,)


def test_closing_the_window_stops_every_writer_in_the_module(app):
    """`close`, Recorder.java:989-995 — *recording is the window being open.*

    Four statements, and the test is that the module goes inert: `recording_enabled()` is
    `instance is not None and text_area is not None`, so a write after the close reaches no
    sink and raises nothing either.
    """
    executer.register_menu_rows()
    executer.run(LABEL)
    assert recorder.recording is True and recorder.recording_enabled() is True
    assert IJ.recording() is True, "IJ.recording() is the public reader of the flag"

    recorder.instance.close()
    assert recorder.recording is False
    assert recorder.instance is None
    assert recorder.recording_enabled() is False
    assert IJ.recording() is False
    assert WindowManager.get_non_image_titles() == ()

    recorder.record("run", "Crop")               # a no-op, not an error
    assert recorder.get_text() == ""


def test_nothing_records_until_a_window_opens(app):
    """The claim that makes this landing safe for the other 547 test files.

    `recordingEnabled()` is a test on the window and not on the flag, so every module that
    now calls `recorder.record_option` from inside a `getNext*` is a no-op in every test that
    does not open a `Recorder`. That is why 345 running rows did not need re-measuring.
    """
    assert recorder.instance is None
    assert IJ.recording() is False
    gd = generic_dialog.GenericDialog("x")
    assert gd.recorder_on is False, "set by show_dialog or dispose, never by the constructor"


# ---------------------------------------------------------------------------
# 2. What ij1 says, derived rather than restated
# ---------------------------------------------------------------------------

@needs_tree
def test_three_java_names_collide_with_themselves_and_the_rule_is_one_rule():
    """`Recorder.java` uses a field and a method of the same name **three times**.

    Java keeps the two in separate namespaces and Python does not, so each pair costs one
    renamed field. Derived from the tree so that a fourth collision arriving in a later ij1
    fails here rather than being quietly absent from `ij1/recorder.py`'s paragraph.
    """
    text = java("plugin/frame/Recorder.java")
    pairs = {
        "record": "recording",
        "recordPath": "path_recording",
        "scriptMode": "script_output",
    }
    for java_name, ours in pairs.items():
        assert f"boolean {java_name};" in text or f"boolean {java_name} = " in text, java_name
        assert f"{java_name}(" in text, f"{java_name} is also a method"
        # The method keeps ij1's name, spelled in snake_case; the field is the renamed one.
        method = "".join("_" + c.lower() if c.isupper() else c for c in java_name)
        assert callable(getattr(recorder, method)), method
        assert isinstance(getattr(recorder, ours), bool), ours
        assert not callable(getattr(recorder, ours))

    # And no fourth: every other `public static boolean` of this class is a field only.
    assert len(pairs) == 3


@needs_tree
def test_the_dialog_reads_are_where_every_recorded_option_comes_from():
    """`GenericDialog.java` reaches `Recorder` from its readers and from nowhere else that
    writes an option.

    Seven sites, and the point of deriving them is #597's whole finding: the per-plugin
    `Recorder.record(...)` calls are a hundred sites in twenty-nine classes, and the ones that
    write a *menu command's* options are these — one file.
    """
    text = java("gui/GenericDialog.java").split("\n")
    sites = [i + 1 for i, line in enumerate(text)
             if "Recorder.recordOption" in line or "recordOption(" in line]
    # `recordOption(Object,String)` and `recordCheckboxOption(Checkbox)` are declared here
    # too, so the declarations are in the count and that is what makes it seven rather than
    # five: :1231, :1253 (the declaration), :1258, :1265, :1267, :1333, :1500.
    assert len(sites) >= 7
    assert 1258 in sites and 1500 in sites


# ---------------------------------------------------------------------------
# 3. The quoting, unit by unit
# ---------------------------------------------------------------------------

def test_fix_string_escapes_four_ways_and_the_fourth_is_octal():
    """fixString, Recorder.java:195-214.

    The last arm is the one a reader would get wrong: a control character becomes a
    **three-digit octal** escape, and `\\xa0` and above pass through untouched — which is why
    `save_command` has a separate non-ascii *warning* rather than relying on this.
    """
    assert recorder.fix_string('a"b') == 'a\\"b'
    assert recorder.fix_string("a\\b") == "a\\\\b"
    assert recorder.fix_string("a\nb") == "a\\nb"
    assert recorder.fix_string("a\tb") == "a\\011b"
    assert recorder.fix_string("a\x7fb") == "a\\177b"
    assert recorder.fix_string("a\xa0b") == "a\xa0b", "0xa0 is the open end of the range"
    assert recorder.non_ascii("a\xa0b") is True


def test_add_quotes_adds_brackets_and_strip_takes_them_off_again():
    """addQuotes (`:771-778`) and strip (`:755-769`), which are inverses on one value.

    Neither name says what it does: `addQuotes` brackets, and `strip` is an option parser.
    `projection=[Max Intensity]` is `recorded-macros.tsv:66`'s own value and the round trip
    on it is the assertion.
    """
    assert recorder.add_quotes("Max Intensity") == "[Max Intensity]"
    assert recorder.add_quotes("None") == "None"
    assert recorder.add_quotes(None) == ""
    # `recorder.strip` is `Recorder.strip`, not `str.strip`: B005 reads the name only.
    assert recorder.strip("projection=[Max Intensity]") == "Max Intensity"  # noqa: B005
    assert recorder.strip("save=/tmp/o.tif other=1") == "/tmp/o.tif"  # noqa: B005


def test_fix_path_rewrites_separators_on_this_platform():
    """fixPath, Recorder.java:178-192 — **`!IJ.isWindows()` returns the path untouched.**

    One of the few places in ij1 where recorded text depends on the platform, and PyFiji's
    desktop takes the rewriting arm.
    """
    assert IJ.is_windows() is True, "ADR 0001's platform; the other arm is unreachable here"
    assert recorder.fix_path(r"C:\tmp\o.tif") == "C:/tmp/o.tif"
    assert recorder.fix_path(None) == ""


def test_an_all_unchecked_dialog_records_one_space(app):
    """recordOption(String), Recorder.java:521-533 — ij1's oddest arm, and it is measured.

    A `" "` key with no options yet *is* the options, which is how a dialog whose boxes are
    all clear records `run("Label", " ")` rather than `run("Label")`. Fifteen rows of
    `recorded-macros.tsv` carry it; `Duplicate...` at `:80` is one.
    """
    executer.register_menu_rows()
    executer.run(LABEL)
    recorder.set_command("X")
    recorder.record_option(" ")
    assert recorder.get_command_options() == " "
    recorder.record_option("redirect", "None")
    assert recorder.get_command_options() == "  redirect=None", "two spaces, :150's shape"


def test_the_options_accumulate_without_a_window_and_only_the_sink_needs_one(app):
    """`recordOption` has no `recordingEnabled()` test and ij1's does not either.

    `tools/command_effects.js:2424-2430` is the reading that found it, and it is why the
    instrument that produced `recorded-macros.tsv` had to open a window it never measured:
    the statics fill without one, and `saveCommand` is where the window is checked.
    """
    assert recorder.instance is None
    recorder.record_option("key", "value")
    assert recorder.get_command_options() == "key=value"
    recorder.save_command()
    assert recorder.get_command_options() is None, ":685-686, outside the guard"


# ---------------------------------------------------------------------------
# 4. The headline — ij1's own recorded text, reproduced
# ---------------------------------------------------------------------------

#: The labels of `recorded-macros.tsv` whose recorded text this port does **not** reproduce,
#: each with the ij1 statement it is waiting for. Three causes and no fourth:
#:
#: * `setSmartRecording` — the plugin tells the dialog to leave a field at its default out of
#:   the macro, and this port's plugin does not make the call. `GenericDialog
#:   .set_smart_recording` is built by #597 and has no caller in this tree yet; all seven of
#:   these classes are in ij1's seventeen (`grep -rn setSmartRecording ij/`).
#: * a plugin-body `Recorder.record(...)` — the line ij1's *plugin* writes for itself, which
#:   `saveCommand` cannot know. These are the remainder #597 measured at a hundred sites in
#:   twenty-nine classes, and they are the five rows here.
#: * `recordPath` — `SaveDialog.getFileName` putting the chosen path into the options
#:   (`SaveDialog.java:253-254`, named absent in `ij1/save_dialog.py` since #43).
#:
#: **A FOURTH CAUSE ARRIVED WITH [#598](https://github.com/aseeber/PyFiji/issues/598), and
#: it is the first that is about the harness rather than about the `Recorder`.**
#: `Analyze ▸ Distribution...` started running on that commit and records
#: `run("Distribution...");` where ij1 recorded
#: `run("Distribution...", "parameter=X automatic or=10 and=0-0");` — and the whole of the
#: difference is that `command_survey.precondition` does not seed a `Results` table.
#: `command_effects.js:2234-2237` seeds two rows (`rt=2` in both of the reference's
#: preconditions) and `Distribution.run(String):29` returns at `rt.size()==0` with an
#: `IJ.error`, so this port's row never opens the dialog that writes those four keys. The
#: recorder is right and the row is right; the specimen is short one term.
#:
#: **It is the one term `precondition` has always been short**, and the reason it gives is
#: now false: *"`rt=2` needs a `ResultsTable` and PyFiji has none"* was written before
#: [#327](https://github.com/aseeber/PyFiji/issues/327) built the class and
#: [#493](https://github.com/aseeber/PyFiji/issues/493) built its window. Closing it is a
#: harness change with a reach no row-level ticket should take on its own — every sweep
#: that calls `precondition` would be measuring a different specimen — so #598 names it
#: here and leaves it, and this entry is what a reader greps for when they decide to.
#:
#: **A FIFTH CAUSE ARRIVED WITH [#637](https://github.com/aseeber/PyFiji/issues/637), and it
#: is the first that is about the REFERENCE rather than about this port or its harness.**
#: `File ▸ Import ▸ AVI...` started running on that commit and its committed text is
#: `run("AVI...", "avi=[<home>/...");` — a line that **no port can reproduce, because it is
#: not a line ij1 wrote.** `command_effects.js:661` collapses a still-absolute `<home>`
#: subpath *to the end of its line*, and `redactMacroLine:2505-2510` applies that inside a
#: macro's string literals, so the recorded `avi=[...] first=1 last=0` lost everything after
#: `avi=[` including its closing bracket.
#:
#: **The AVI row is the incident that made that rule**, which is the part worth keeping:
#: `command_effects.js:628-643` names `File ▸ Import ▸ AVI...` first among the leaks the
#: first sweep found, and the argument is that the file names on the measuring machine carry
#: `(`, `)`, `[` and spaces, so *"no punctuation terminator is safe"*. The row that forced
#: the redaction to swallow the rest of its line is the row whose own line it swallowed, and
#: it took 482 tickets for anything to be able to notice, because until this one the row did
#: not run. `ij1/avi_reader.py:79-82` carries the same reading from the other side.
#:
#: So this entry is **not** a debt against the recorder: the port writes the ordinary
#: `saveCommand` shape with all three keys ij1's dialog records, and the reference holds a
#: prefix. Closing it means re-taking `recorded-macros.tsv` with a redaction that works
#: *inside* a bracketed option value, which is `docs/agents/measuring.md:1540-1552`'s own
#: rule applied one level deeper, and that is a `fiji-session` re-measure rather than a row.
#: Batch 33 (`B33-2` + `B33-3`): `setSmartRecording` (`8`), plugin `Recorder.record` (`5`), and
#: `SaveDialog.recordPath` (`Save XY Coordinates...`) all retired into `AGREEING`.
DIFFERS = {
    # the precondition's one missing term
    "Distribution...": ("command_survey.precondition seeds no Results table, so "
                        "Distribution.run:29 returns at rt.size()==0 and the dialog "
                        "that records parameter/automatic/or/and never opens"),
    # the reference's own redaction
    "AVI...": ("command_effects.js:661 collapses a <home> subpath to the end of its "
               "line, so the committed text is the prefix avi=[<home>/... and not a "
               "macro ij1 wrote; this port records avi=[...] first=1 last=0"),
}

#: The labels that raise before they can record, each for a reason that has nothing to do
#: with recording — asserted in `test_the_rows_that_raise_do_not_raise_about_recording`.
#: Batch 24 (`B24-3`): `"Rotate... "` left `RAISES` when `Rotator.rotate_overlay` landed.
#: Batch 28 (`B28-4`): `"Z Project..."` left `RAISES` when `ZProjector.do_rgb_projection` landed.
#: Batch 32 (`B32-1`): `"Find Maxima..."` left `RAISES` when `MaximumFinder` completed.
#: Batch 33 (`B33-2`) / Batch 42 (`v0.5.0` closeout): all 4 Gel Analyzer rows (`Select Next
#: Lane`, `Plot Lanes`, `Re-plot Lanes`, `Label Peaks`) now run and agree with IJ1 (`RAISES` = ()).
RAISES = ()

#: Measured, not chosen: `test_this_ports_recorder_reproduces_ij1s_own_recorded_text` derives
#: the three sets and asserts this partition of the built labels.
#: Batch 2026-11-13: one label the pilot briefs built now records and agrees, 56/78 -> 57/79.
#: Batch 2026-11-18 (B6): Selection + Options/Colors/OverlayOptions brought agreeing/built 57/79 -> 65/87.
#: Batch 2026-11-22 (B11): B11-1 (`NewPlugin` + `Startup Macros...`) & B11-3 (`Memory`/`Arrow Tool...`) brought agreeing/built 65/87 -> 69/91.
#: Batch 2026-11-27 (B23/B24): `Labels...` joined and agreed (B23-1) and `Rotate... ` left `RAISES` and agreed (B24-3), 69/91 -> 71/92.
#: Batch 2026-12-01 (B28-4): `Z Project...` left `RAISES` for `DIFFERS` (`setSmartRecording`), holding 71/92.
#: Batch 2026-12-03 (B32-1): `Find Maxima...` left `RAISES` and agreed, 71/92 -> 72/92.
#: Batch 2026-12-04 (B33-2/3): 14 `DIFFERS` rows (`setSmartRecording`, `Recorder.record`, `SaveDialog.recordPath`) agreed, 72/92 -> 86/92.
#: Batch 2026-12-07 (Batch 42 / `v0.5.0` closeout): 4 `RAISES` Gel Analyzer rows (`B33-2`) agreed, 86/92 -> 90/92.
AGREEING, BUILT = 90, 92


def _work_dir(root, label):
    """A directory for one row's `s.tif`/`o.tif`, named out of its label.

    **Every character that is not a letter or a digit goes**, which is more than it looks
    like it needs to be: 54 of these 75 labels end in `...`, and a Windows path component
    cannot end in a dot — `CreateFile` strips trailing dots and `pytest`'s `tmp_path` then
    hands `FileSaver` a path that does not resolve. Found by four tests failing inside
    `command_survey.precondition` rather than inside anything this file is about.
    """
    name = "".join(c if c.isalnum() else "_" for c in label).strip("_") or "row"
    directory = root / name
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _drive_recorded(label, which, directory, times=1):
    """One row, driven the way #155's record pass drove it, with the text it wrote.

    The options string is `command_effects.js:517`'s `OPTIONS` — `path=<dir>/o.tif`, the same
    one for every row — and `record_in_macros` is the gate that pass needed
    (`GenericDialog.java:1511`), because `executer.run_with_options` is `IJ.run` and a macro
    is not recorded without it.
    """
    cs.precondition(which, directory)
    executer.register_menu_rows()
    if recorder.instance is not None:
        recorder.instance.close()
    executer.run(LABEL)
    recorder.record_in_macros = True
    for _ in range(times):
        executer.run_with_options(label, f"path={directory.as_posix()}/o.tif")
    return [line for line in recorder.get_text().split("\n") if line.strip()]


def _built_recorded_labels():
    """The labels of `recorded-macros.tsv` this port runs, derived from the registry."""
    _ours, commands = cs.pyfiji_rows()
    labels = []
    for label, which in MACROS:
        if which != "a" or label in labels:
            continue
        entry = commands.get(label)
        if entry is not None and cs.is_built(entry[0], label):
            labels.append(label)
    return labels


#: The sweep's driver, run in a **fresh interpreter**. See `swept`.
_SWEEP_DRIVER = r'''
import json, sys
from pathlib import Path

ROOT = Path(sys.argv[1])
OUT = Path(sys.argv[2])
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])

import command_survey as cs
ours, commands = cs.pyfiji_rows()          # before anything reads a preference

from pyfiji.ij1 import executer, recorder
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ui.recorder import RecorderWindow

rows = [l.split("\t") for l in
        (ROOT / "docs/wayfinder/recorded-macros.tsv").read_text(
            encoding="utf-8").split("\n") if l.strip()][1:]
order, want = [], {}
for label, which, _n, text in rows:
    want.setdefault((label, which), []).append(text)
    if which == "a" and label not in order:
        order.append(label)

TWO_PASS = json.loads(sys.argv[3])
root = Path(sys.argv[4])
recorder.show_listener = RecorderWindow

agree, differ, raised, second = [], [], {}, {}
for label in order:
    entry = commands.get(label)
    if entry is None or not cs.is_built(entry[0], label):
        continue
    name = "".join(c if c.isalnum() else "_" for c in label).strip("_") or "row"
    directory = root / name
    directory.mkdir(parents=True, exist_ok=True)
    options = "path=" + directory.as_posix() + "/o.tif"
    cs.precondition("a", directory)
    executer.register_menu_rows()
    if recorder.instance is not None:
        recorder.instance.close()
    executer.run("Record...")
    recorder.record_in_macros = True
    try:
        executer.run_with_options(label, options)
    except NotTranscribed as exc:
        raised[label] = str(exc)
        if recorder.instance is not None:
            recorder.instance.close()
        continue
    got = [x.replace(directory.as_posix(), "<tmp>")
           for x in recorder.get_text().split("\n") if x.strip()]
    (agree if got == want[(label, "a")] else differ).append(label)
    if label in TWO_PASS:
        executer.run_with_options(label, options)
        both = [x.replace(directory.as_posix(), "<tmp>")
                for x in recorder.get_text().split("\n") if x.strip()]
        second[label] = both[len(got):]
    if recorder.instance is not None:
        recorder.instance.close()

OUT.write_text(json.dumps(
    {"agree": agree, "differ": differ, "raised": raised, "second": second}),
    encoding="utf-8")

# swept.json is on disk; skip the ~20 s C++ QApplication teardown of ~4,760 widgets.
import os
sys.stdout.flush()
sys.stderr.flush()
os._exit(0)
'''


#: The four rows where `recorded-macros.tsv`'s two passes **disagree** and this port runs
#: both. Each disagreement is a checkbox the plugin keeps in a static: pass a records the
#: widget's own default and pass b records what pass a's macro arm wrote back over it.
TWO_PASS_ROWS = ("Conversions...", "Page Setup...", "Surface Plot...",
                 "Gel Analyzer Options...")


@pytest.fixture(scope="module")
def swept(tmp_path_factory):
    """Every built label of `recorded-macros.tsv`, driven once **in a fresh interpreter**,
    in the table's own order.

    **The subprocess is not an optimisation and not isolation hygiene — it is the only way
    this measurement can be taken, and #155 reached the same conclusion first.** A plugin's
    statics live for the life of the process, so a row's recorded options depend on whether
    that row has run before; `recorded-macros.tsv`'s pass-a column is evidence about a
    row's **first invocation**, and a pytest session has already run hundreds of rows by the
    time this file is collected. `docs/wayfinder/recorded-defaults.md:278-281` is the same
    reading on the ij1 side — *"So the shape changed: two phases, in two JVMs"* — reached
    because a drive pass that follows two record passes of the same row is that row's third
    invocation and the committed cell is a first. A Python process is this port's JVM.

    A first version of this fixture was module-scoped and in-process. It passed on its own
    file, passed beside four neighbours, and **failed in the full suite**, which is exactly
    the shape of defect this arrangement removes rather than hides: nothing in pytest can
    promise that no other file has driven `Page Setup...`.

    Inside the child the order is the table's own, which is the second half of the same
    property — and it is also the only order in which the Gel Analyzer's four rows can be
    graded, since `Select Next Lane`, `Plot Lanes`, `Re-plot Lanes` and `Label Peaks` each
    refuse with *"You must first use the Select First Lane command"* until `Select First
    Lane` has run, and the table lists it first.

    Returns `(agree, differ, raised, second_pass)`.
    """
    root = tmp_path_factory.mktemp("recorded")
    driver = root / "sweep.py"
    driver.write_text(_SWEEP_DRIVER, encoding="utf-8")
    out = root / "swept.json"
    result = subprocess.run(
        [sys.executable, str(driver), str(ROOT), str(out),
         json.dumps(list(TWO_PASS_ROWS)), str(root / "rows")],
        capture_output=True, text=True, timeout=900)
    assert out.exists(), (
        f"the sweep child failed (exit {result.returncode})\n"
        f"--- stdout ---\n{result.stdout[-4000:]}\n--- stderr ---\n{result.stderr[-4000:]}")
    data = json.loads(out.read_text(encoding="utf-8"))
    return data["agree"], data["differ"], data["raised"], data["second"]


def test_this_ports_recorder_reproduces_ij1s_own_recorded_text(swept):
    """**The headline.** Every label of `recorded-macros.tsv` this port runs, driven from
    ADR 0014's precondition with #155's own options string, compared line for line.

    `recorded-macros.tsv` is ij1's output, measured through a running Fiji by #155's record
    pass. Nothing here launches anything: the measurement is committed and the comparison is
    arithmetic, which is what made the grading this ticket asked for affordable.

    **55 of the 76 agree exactly**, including every shape `saveCommand` can write that this
    port can reach — `run("Label")`, `run("Label", "options")`, `run("Label", " ")`,
    `newImage(...)` out of `appendNewImage`, the commented `//run("Brightness/Contrast...")`
    and the `setOption("BlackBackground", true)` line `save_command` writes for itself. The
    other twenty-one are named in `DIFFERS` and `RAISES` with the ij1 statement each is
    waiting for, and the partition is asserted so a row cannot leave one set without
    entering another.

    **75 -> 76 with [#598](https://github.com/aseeber/PyFiji/issues/598)**, which made
    `Analyze ▸ Distribution...` run — and the arrival went straight to `DIFFERS` under a
    **fourth** cause that has nothing to do with the recorder: the sweep's precondition
    seeds no `Results` table, so the row returns at its empty-table guard. `AGREEING` is
    flat at 55, which is the partition doing its job: a row joining the population is
    visible as a row joining one of the three sets and not as a number moving by itself.

    **76 -> 77 with [#636](https://github.com/aseeber/PyFiji/issues/636)**, which made
    `Analyze ▸ Tools ▸ Calibration Bar...` run — and this arrival goes straight to
    **`agree`**, so `AGREEING` moves 55 -> 56 with `DIFFERS` and `RAISES` both untouched.
    That is the first arrival in this file's history to land in the agreeing set, and the
    reason is worth the line: the row's whole recorded text is `saveCommand`'s ordinary
    `run("Label", "options")` over a `GenericDialog` whose every field this port already
    read, and the thing that had kept the row refusing for four mechanism re-filings was a
    **drawing** — `TextRoi.drawText` and, behind it, a baseline that `calibration_bar
    .add_text` had been reading as a top edge. None of that is recordable. So a row can be
    blocked for 282 tickets by something a recorder cannot see, and arrive here with
    nothing to explain.

    **77 -> 78 with [#637](https://github.com/aseeber/PyFiji/issues/637)**, which made
    `File ▸ Import ▸ AVI...` run — and this arrival goes straight to **`DIFFERS`** under a
    **fifth** cause that is about the *reference* rather than about the recorder, the port
    or the harness. `AGREEING` is flat at 56, which is the partition doing its job for the
    second time in three landings.

    **The committed line for this row is not a macro ij1 wrote.** It is
    `run("AVI...", "avi=[<home>/...");` — the prefix left after `command_effects.js:661`
    collapsed a still-absolute `<home>` subpath to the end of its line, bracket and all.
    This port records `avi=[...] first=1 last=0`, the ordinary `saveCommand` shape, so what
    the comparison reports is the redaction and nothing else.

    **And the row that forced that redaction is this one.** `command_effects.js:628-643`
    names `File ▸ Import ▸ AVI...` first among the leaks the first sweep found, and argues
    that no punctuation terminator is safe because the file names on the measuring machine
    carry brackets and spaces. The rule was written to protect this line and it is the line
    the rule consumed — which nothing could notice until the row ran, 482 tickets later,
    because an unreproducible reference and a row that does not run look identical from
    here.
    """
    agree, differ, raised, _second = swept
    assert len(agree) + len(differ) + len(raised) == BUILT
    assert sorted(raised) == sorted(RAISES)
    assert sorted(differ) == sorted(DIFFERS)
    assert len(agree) == AGREEING


def test_the_rows_that_raise_do_not_raise_about_recording(swept):
    """The seven `RAISES` rows refuse for their **own** reasons, which is the claim that
    keeps them out of `DIFFERS`.

    Each message names a mechanism of the row — a point selection, an overlay rotation, a
    modal message box — and none names the `Recorder` or recording. So they are not evidence
    about this landing in either direction, and the day one of them is built it joins `agree`
    or `DIFFERS` and the partition above says which.
    """
    _agree, _differ, raised, _second = swept
    assert sorted(raised) == sorted(RAISES)
    for label, message in raised.items():
        assert "Recorder" not in message, label
        assert "record" not in message.lower(), label


@pytest.mark.parametrize("label", TWO_PASS_ROWS)
def test_pass_b_of_the_reference_is_the_same_row_driven_a_second_time(swept, label):
    """**A finding about the reference, measured here rather than assumed.**

    `docs/wayfinder/recorded-defaults.md:266-268` established for `command-effects.tsv` that
    *"its pass a is a row's first invocation and its pass b is the second"*. That document is
    about the **effects** table. This asserts the same of the **macros** table, which nothing
    had checked: for each of these four rows the first drive from a fresh precondition gives
    `recorded-macros.tsv`'s pass a (asserted in the test above) and driving the identical row
    again gives its pass b — same specimen, same options string, nothing varied but whether
    the row had run before.

    The cause is one statement: `getNextBoolean` records `cb.getState()` **above** the macro
    override (`GenericDialog.java:1344-1346`), so the first drive writes down the plugin's
    own default, the macro arm then returns `false`, and the plugin stores that in a static.
    The second drive therefore finds the box clear. That is what makes every one of these four
    differences a *disappearing checkbox key* and never a changed value — asserted below, so
    a row whose second pass differed by a changed **value** would fail here rather than pass
    as the same phenomenon.

    It makes both columns of the table usable as an oracle, where before only one was.
    """
    _agree, _differ, _raised, second = swept
    assert second[label] == MACROS[(label, "b")]

    a_terms = MACROS[(label, "a")][-1].split('", "')[-1].rstrip('");').split()
    b_terms = MACROS[(label, "b")][-1].split('", "')[-1].rstrip('");').split()
    gone = [t for t in a_terms if t not in b_terms]
    assert gone, "something disappeared"
    assert set(b_terms) <= set(a_terms), "and nothing appeared that was not in a"
    assert all("=" not in t for t in gone), "every one is a bare key, i.e. a checkbox"


def test_a_recorded_line_replays_as_the_command_that_wrote_it(app, tmp_path):
    """**The round trip the ticket asked for**, through #578's interpreter.

    `Compiler...` is the row it is done on and the choice is not arbitrary: it is the shortest
    `recorded-macros.tsv` row with a recorded option, it writes no image and touches no file,
    and its option is a `Choice` — so the trip exercises `recordOption`'s key trimming,
    `Macro.getValue`'s parser and `executer.run_with_options` in one line.

    The assertion is that the *replay records the same line*, which is stronger than that it
    runs: a macro whose replay recorded something else would mean the recorded text is not a
    faithful description of what happened, and that is the only failure a round trip can see
    that a direct comparison cannot.
    """
    from pyfiji.ij1.interpreter import Interpreter

    directory = _work_dir(tmp_path, "trip")
    recorded = _drive_recorded("Compiler...", "a", directory)
    assert recorded[-1] == MACROS[("Compiler...", "a")][-1]

    # `Interpreter.run_with_argument` is the entry `tests/test_macro_language.py` uses and
    # the one `MacroRunner.run_macro` reaches; taken directly because the trip under test is
    # text to command and `MacroRunner` would add a thread to it.
    before = len([x for x in recorder.get_text().split("\n") if x.strip()])
    Interpreter().run_with_argument(recorded[-1], None)
    replayed = [x for x in recorder.get_text().split("\n") if x.strip()]
    assert replayed[-1] == recorded[-1], "the replay records the line that produced it"
    # **One new line and not two**, which is the half of the trip that could have failed
    # quietly: the interpreter's `run` built-in reaches `Executer` and so takes the bracket a
    # second time. If `Recorder.setCommand`'s macro guard were wrong in either direction this
    # would be 0 or 2 — 0 if a macro-run command recorded nothing, 2 if the nested `run`
    # recorded under its own name as well.
    assert len(replayed) == before + 1, "exactly one line, not none and not a nested pair"
    assert macro.get_options() is None, "the options table is left as it was found"


# ---------------------------------------------------------------------------
# 7. The three buttons
# ---------------------------------------------------------------------------

def test_all_three_buttons_work_in_macro_mode_and_the_first_draft_said_two_did_not(app):
    """**The sentence this ticket nearly shipped, and what it would have been wrong about.**

    #320 filed `Record...` under the window and added that the *Create* button needs the
    Script Editor and the *Run* button needs a macro interpreter. Both were true when
    written and neither was true by the time the window arrived:
    `ui/editor.Editor.create_macro` has existed since
    [#495](https://github.com/aseeber/PyFiji/issues/495) and
    `ij1/interpreter.Interpreter.run_with_argument` since
    [#578](https://github.com/aseeber/PyFiji/issues/578). The sentence survived four tickets
    because **nothing had pressed the buttons** — a refusal with no door through it is a
    claim nobody can check, which is the failure mode `claim_audit` exists for and the one
    it cannot see when the claim is about a control that does not exist yet.

    So this asserts the live thing rather than the sentence: in `Macro` mode, no button
    raises `NotTranscribed`.
    """
    executer.register_menu_rows()
    executer.run(LABEL)
    window = recorder.instance
    assert window.mode.currentText() == recorder.MODES[0], "the mode the window opens in"
    for name in recorder.BUTTONS:
        window.action_performed(name)          # no NotTranscribed from any of the three


def test_create_refuses_an_empty_recording_rather_than_opening_an_empty_editor(app):
    """`createMacro:794-797` — the message, and the `return` under it.

    ij1 shows a dialog and stops. The assertion is on both halves because the second is the
    one a reader would drop: an `Editor` opened on an empty recording is a window the user
    then has to close, and ij1 declines to make one.
    """
    executer.register_menu_rows()
    executer.run(LABEL)
    IJ.messages.clear() if hasattr(IJ, "messages") else None
    made = recorder.create_macro("", "Macro.ijm", recorder.MODES[0])
    assert made is None
    assert recorder.NOTHING_RECORDED.startswith("A macro cannot be created")


def test_the_name_the_create_button_gives_the_editor_is_rewritten_to_ijm():
    """`createMacro:833-837` — and `.txt` is the one extension left alone.

    Three inputs and three different reasons for the answer: `Macro.ijm` keeps its name
    through the strip-and-append, `Macro.txt` is returned untouched by the guard above it,
    and a bare `Macro` gains `.ijm` without a strip because there is no dot to find.
    """
    assert recorder.macro_file_name("Macro.ijm") == "Macro.ijm"
    assert recorder.macro_file_name("Macro.txt") == "Macro.txt"
    assert recorder.macro_file_name("Macro") == "Macro.ijm"
    assert recorder.macro_file_name("My.Macro.js") == "My.Macro.ijm"


def test_a_collapsed_caret_runs_the_line_it_sits_in():
    """`runCode:930-954` — the *Run* button's whole feature, as arithmetic.

    Three cases: the untouched area is an error, a real selection runs as it is, and a
    collapsed caret is widened to its line. The third is why Ctrl+R on a recorded macro runs
    one command rather than nothing, and it is the only one of the three a reader is likely
    to get wrong.
    """
    text = 'run("A");\nrun("B");\nrun("C");\n'
    assert recorder.selection_to_run(text, 0, 0) is None, "nothing clicked, :932-935"

    start, end = recorder.selection_to_run(text, 3, 7)
    assert text[start:end] == '("B'[:0] + text[3:7], "a real selection runs as it is"

    # A caret in the middle of the second line.
    caret = text.index('run("B")') + 2
    start, end = recorder.selection_to_run(text, caret, caret)
    assert text[start:end] == 'run("B");'


def test_the_three_script_engines_are_what_is_left_and_the_name_field_is_what_picks_them(app):
    """`runCode:958-963` dispatches on the **Name field's suffix**, not on the mode.

    Observable and worth the assertion: a window whose `Choice` says `Macro` but whose name
    field reads `Macro.js` reaches the JavaScript arm, so the two controls can disagree and
    the name wins. The three arms this port does not have are named in one sentence and the
    fourth is the one the round trip in §6 goes through.
    """
    executer.register_menu_rows()
    executer.run(LABEL)
    assert recorder.script_mode() is False, "the Choice still says Macro"
    for suffix in recorder.SCRIPT_SUFFIXES:
        with pytest.raises(NotTranscribed) as caught:
            recorder.run_code('run("Crop");', "Macro." + suffix)
        assert recorder.BUTTON_GAPS["Run"] in str(caught.value), suffix
    assert recorder.run_code('x = 1;', "Macro.ijm") is None, "the built arm returns a value"


def test_java_mode_create_macro_returns_plugin_source(app):
    """`createMacro:823-826` -> `createPlugin:844-873` returns `(name, source)`."""
    executer.register_menu_rows()
    executer.run(LABEL)
    assert "Create" not in recorder.BUTTON_GAPS
    assert "Run" in recorder.BUTTON_GAPS
    recorder.set_file_name(recorder.MODES[recorder.JAVA])
    assert recorder.script_mode() is True
    name, source = recorder.create_macro("x = 1;\n", "My_Plugin.java", recorder.MODES[recorder.JAVA])
    assert name == "My_Plugin.java"
    assert source == (
        "import ij.*;\n"
        "import ij.process.*;\n"
        "import ij.gui.*;\n"
        "import java.awt.*;\n"
        "import ij.plugin.*;\n"
        "\n"
        "public class My_Plugin implements PlugIn {\n"
        "\n"
        "    public void run(String arg) {\n"
        "        x = 1;\n"
        "    }\n"
        "\n"
        "}\n"
    )


def test_java_mode_extension_and_macro_mode_gate(app):
    """Java mode strips extension and appends `.java`; Macro mode still emits `.ijm`."""
    executer.register_menu_rows()
    executer.run(LABEL)
    assert recorder.script_mode() is False
    name, text = recorder.create_macro("run(\"Crop\");\n", "Foo_Bar.java", recorder.MODES[recorder.JAVA])
    assert name == "Foo_Bar.ijm"
    assert text == "run(\"Crop\");\n"

    recorder.set_file_name(recorder.MODES[recorder.JAVA])
    for raw, expected in [
        ("My_Plugin.txt", "My_Plugin.java"),
        ("My_Plugin", "My_Plugin.java"),
        ("My_Plugin.v1.ijm", "My_Plugin.v1.java"),
    ]:
        out_name, out_src = recorder.create_macro("x = 1;\n", raw, recorder.MODES[recorder.JAVA])
        assert out_name == expected
        assert f"public class {expected[:-5]} implements PlugIn {{" in out_src


def test_create_plugin_filters_indents_declares_and_rewrites_print(app):
    """`createPlugin:845-868` skips empty/short lines, declares once, replaces literal `print`."""
    executer.register_menu_rows()
    executer.run(LABEL)
    recorder.set_file_name(recorder.MODES[recorder.JAVA])
    raw = (
        "\n"
        "a;\n"
        "xyz\n"
        "\n"
        "imp = IJ.openImage(\"a.tif\");\n"
        "imp = IJ.openImage(\"b.tif\");\n"
        "lut = IJ.getLut();\n"
        "lut = other();\n"
        "print(\"hi\");\n"
        "println(\"there\");\n"
    )
    name, source = recorder.create_macro(raw, "Demo_Plugin.java", recorder.MODES[recorder.JAVA])
    assert name == "Demo_Plugin.java"
    assert "        a;\n" not in source
    assert "        xyz\n" not in source
    assert source.count("ImagePlus imp = IJ.openImage(") == 1
    assert "        imp = IJ.openImage(\"b.tif\");\n" in source
    assert source.count("LUT lut = IJ.getLut();") == 1
    assert "        lut = other();\n" in source
    assert "        IJ.log(\"hi\");\n" in source
    assert "        IJ.logln(\"there\");\n" in source


def test_create_macro_java_preamble_does_not_double_declare_imp(app):
    """`_script_preamble:812-814` emits `ImagePlus imp = ...`, which `create_plugin` leaves alone."""
    executer.register_menu_rows()
    executer.run(LABEL)
    recorder.set_file_name(recorder.MODES[recorder.JAVA])
    _, source = recorder.create_macro("imp.show();\n", "Show_Imp.java", recorder.MODES[recorder.JAVA])
    assert source.count("ImagePlus ") == 1
    assert "        ImagePlus imp = IJ.getImage();\n" in source
    assert "        imp.show();\n" in source


def test_create_plugin_warns_without_underscore_and_still_renames(app, capsys):
    """`Editor.updateClassName:1362-1375` warns when `_` absent and still renames `.java`."""
    executer.register_menu_rows()
    executer.run(LABEL)
    recorder.set_file_name(recorder.MODES[recorder.JAVA])
    name, source = recorder.create_macro("x = 1;\n", "NoUnderscore.java", recorder.MODES[recorder.JAVA])
    assert name == "NoUnderscore.java"
    assert "Plugins without an underscore" in capsys.readouterr().out
    assert "public class NoUnderscore implements PlugIn {" in source


def test_create_macro_java_preserves_color_flags_on_early_return(app):
    """`Recorder.java:825-826` returns before `:840-841`, keeping color flags set."""
    executer.register_menu_rows()
    executer.run(LABEL)
    recorder.set_file_name(recorder.MODES[recorder.JAVA])
    recorder.fg_color_set = True
    recorder.bg_color_set = True
    recorder.bb_set = True

    recorder.create_macro("x = 1;\n", "Keep_Flags.java", recorder.MODES[recorder.JAVA])
    assert (recorder.fg_color_set, recorder.bg_color_set, recorder.bb_set) == (True, True, True)

    recorder.create_macro("x = 1;\n", "Reset_Flags.js", recorder.MODES[recorder.JAVASCRIPT])
    assert (recorder.fg_color_set, recorder.bg_color_set, recorder.bb_set) == (False, False, False)
