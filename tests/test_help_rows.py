"""[#315](https://github.com/aseeber/PyFiji/issues/315) — `Help`'s two invariant rows.

Every figure `docs/wayfinder/help-rows.md` states is read back here off
`docs/wayfinder/command-effects.tsv`, off the pinned 1.54p tree under `build/ij1src/`, or
off the package's own derivations. Nothing in this file is a number somebody typed twice.

**The two rows are unrelated classes that share a submenu**, which is the submenu x tier
ticket unit doing what ADR 0014 built it for, so the file is in two halves with nothing
shared but the reference reader:

* `Help > Refresh Menus` is `ij.plugin.ImageJ_Updater("menus")`, and the half worth
  grading is that one class answers two rows out of two different refusal vocabularies.
* `Help > About ImageJ...` is `ij.plugin.AboutBox`, and the half worth grading is a
  picture: the cell carries a digest over 255,600 pixels and this package rebuilds it.

**Names that are also refusal subjects are spelled in halves**, `test_claim_audit.py`'s
idiom and for its reason: this file is inside `claim_audit`'s corpus, so a class name
written whole here is indistinguishable from a refusal sentence naming the same class.
"""
from __future__ import annotations

import csv
import hashlib
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))

import command_survey as cs  # noqa: E402

from pyfiji.ij1 import about_box, fonts, gui, image_window, ij as ij_module  # noqa: E402
from pyfiji.ij1 import imagej_updater, menus, text_roi  # noqa: E402
from pyfiji.ij1.window_manager import WindowManager  # noqa: E402
from pyfiji.ij1.executer import COMMANDS, MECHANISM_GAPS, NO_FAITHFUL_FORM  # noqa: E402
from pyfiji.ij1.executer import NeedsMechanism  # noqa: E402
from pyfiji.ij1.ij import IJ  # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
WAYFINDER = ROOT / "docs" / "wayfinder"
EFFECTS = WAYFINDER / "command-effects.tsv"
IJ1SRC = ROOT / "build" / "ij1src" / "ImageJ-1.54p"

#: The ticket's two owned paths, from the issue body's `pyfiji-ticket-paths` marker.
OWNED = ("Help > About ImageJ...", "Help > Refresh Menus")

#: The install this desktop measures against. Only the two tests that rebuild the picture
#: read it, and both skip when it is absent — `tools/fixture.py`'s rule for a pointer at
#: bytes this repository may not redistribute.
FIJI = pathlib.Path("C:/Utility/Fiji.app")

#: ij1's own seven lines as the reference's JVM produced them. **Five are literals of
#: `AboutBox.java` and two are not**: index 4 carries that JVM's `java.version` and index 5
#: is a memory reading the harness never recorded, so it is a placeholder here and every
#: assertion below says which of the two it is talking about.
IJ1_TEXT = ("ImageJ 1.54p",
            "Wayne Rasband and contributors",
            "National Institutes of Health, USA",
            "http://imagej.org",
            "Java 1.8.0_322 (64-bit)",
            None,
            "ImageJ is in the public domain")

#: `text[5]` as a **shape**, not as a reading. `IJ.freeMemory()` is this process's memory
#: and not that one's, so the string the reference saw is unrecoverable — but the box it
#: produced is not, because Arial's ten digits share one advance and the width therefore
#: depends on the string's length alone. 22 characters is what the recorded 240 says that
#: string was. See `test_the_memory_box_is_decided_by_a_length_because_arials_digits_are_uniform`
#: for the assertion and for the limit on it.
MEMORY_SHAPE = "14MB of 130980MB (<1%)"


def cells():
    """`paths -> (row, line number)` for the two rows, off the committed reference."""
    with EFFECTS.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        return {row["paths"]: (row, lineno)
                for lineno, row in enumerate(reader, start=2)
                if row["paths"] in OWNED}


def terms(cell, column):
    """One `after`/`obs` column split into its `name=value` pairs.

    The separator is `"; "` and **not** `";"`, which is the whole reason this is a function:
    `img.ovl`'s own members are joined by a bare semicolon (`command_effects.js:1237-1246`),
    so a split on the character alone tears the overlay into seven fragments with no `=` in
    them and silently drops the term this file is mostly about.
    """
    return dict(part.split("=", 1) for part in cell[column].split("; ") if "=" in part)


def ij1_source(name):
    """One file of the pinned tree, as lines, so a citation can be read rather than trusted."""
    return (IJ1SRC / name).read_text(encoding="utf-8", errors="replace").split("\n")


# --------------------------------------------------------------- 1. both rows, discharged

def test_the_two_rows_have_come_apart_and_the_registry_is_where_that_is_visible():
    """#315's criterion was *both* rows registered under `NeedsMechanism` with a named
    mechanism each. **[#529](https://github.com/aseeber/PyFiji/issues/529) made one of them
    run**, so the assertion is the split rather than the pair.

    Asserted both ways round on both rows — in `MECHANISM_GAPS` and not, `NeedsMechanism` and
    not — because a row that landed and left its gap entry behind would still be answered by
    `NeedsMechanism` and would look registered either way. `_claim` would not catch it: a
    module may name a label in `MENU_GAPS` and never in `MENU_ROWS` and nothing else checks.
    """
    assert "Refresh Menus" in COMMANDS
    assert COMMANDS["Refresh Menus"][0] is imagej_updater.ImageJ_Updater
    assert COMMANDS["Refresh Menus"][1] == imagej_updater.MENUS_ARG
    assert "Refresh Menus" not in MECHANISM_GAPS
    assert imagej_updater.MENU_GAPS == {}

    # **And #589 made the other one run**, so the split this test was written to assert
    # has closed: both of `Help`'s rows are registered commands and neither names a
    # mechanism. The both-ways-round form is kept, and it is doing more work now than it
    # did as a split -- a row that landed and left its `MENU_GAPS` entry behind would be
    # answered by `NeedsMechanism` and would look registered either way, and that is
    # exactly the mistake a landing makes.
    assert "About ImageJ..." in COMMANDS
    assert COMMANDS["About ImageJ..."][0] is about_box.AboutBox
    assert COMMANDS["About ImageJ..."][1] == ""
    assert "About ImageJ..." not in MECHANISM_GAPS
    assert about_box.MENU_ROWS == {"About ImageJ...": ""}
    assert not hasattr(about_box, "MENU_GAPS")


def test_neither_row_names_a_mechanism_and_the_vocabulary_has_lost_the_name():
    """**This file graded two refusals, then one, and now none.**

    #315 declared `an unmeasured Java2D advance` for `About ImageJ...` and
    `a menu bar rebuilt and replaced after the build` for `Refresh Menus`; #529 made the
    second run; [#589](https://github.com/aseeber/PyFiji/issues/589) measured the advance
    and made the first run. So the test that asserted *exactly one `MECHANISM_NAMES`
    pattern matches this row's sentence* has nothing left to match, and the honest
    successor asserts the **absence from the vocabulary**, which is the stronger claim: a
    retired name left in that tuple is a pattern that can capture a future refusal and file
    it under a mechanism nothing is waiting on.
    """
    for paths in OWNED:
        label = paths.split(" > ")[-1]
        assert label not in MECHANISM_GAPS
    assert "an unmeasured Java2D advance" not in dict(cs.MECHANISM_NAMES)
    # And nothing anywhere still says those words, which is what makes the retirement safe
    # to perform: a surviving sentence would match no pattern, and `command_survey --check`
    # fails any live refusal naming a mechanism its table does not have.
    assert not [label for label, sentence in cs.live_refusals().items()
                if "unmeasured Java2D advance" in sentence]


def test_the_retired_mechanism_left_both_tables_together():
    """`MECHANISM_NAMES` and `mechanism_reach.SITES` are pinned to each other in both
    directions by `tests/test_mechanism_reach.py`, so a name retired from one and left in
    the other is red there rather than here. What this adds is the direction that pairing
    cannot see: that the retirement happened **because the row ran**, and not because
    somebody deleted a sentence.

    #315's entry was the narrowest this vocabulary ever carried — *"the only one whose
    whole absence is a single line of a committed file"* — and the line is there now, so
    both tables lose it on the commit that added the line.
    """
    import mechanism_reach as mr

    assert "an unmeasured Java2D advance" not in dict(cs.MECHANISM_NAMES)
    assert "an unmeasured Java2D advance" not in mr.SITES
    # The line whose absence *was* the mechanism.
    assert fonts.advances(about_box.LARGE_FONT, text_roi.DEFAULT_STYLE,
                          text_roi.DEFAULT_FAMILY) is not None


def test_the_menu_bar_mechanism_is_retired_and_the_one_row_it_leaves_behind_re_filed():
    """The other half: `Refresh Menus` joins a name that had carried two rows since #158,
    and the two it joins are `Plugins > Shortcuts`' own.

    **The two siblings left at [#515](https://github.com/aseeber/PyFiji/issues/515) and the
    name left with them**, so this list is two rather than four and the name it is read
    under is `a menu bar rebuilt and replaced after the build`. That ticket built the
    *row-level* half — `ui/main_window` is the tree's peer, so `Menus.installPlugin`'s
    `menu.add(item)` draws — and the two rows that reached ij1 through that method ran.
    Neither of the two left here does: `updateImageJMenus` builds a second `MenuBar`
    (`Menus.java:1707-1708`) and `menus.showing` asks object identity, so a rebuild is
    model-only by construction.

    The test name is kept, strikethrough and all: ~~*gained a third row*~~ is what this
    assertion was written to watch and it has now watched the row count go the other way,
    which is the whole reason it asserts the list whole.

    **A fourth arrived with [#482](https://github.com/aseeber/PyFiji/issues/482)**, and it
    arrived by a route none of the three took: `Plugins ▸ Install... ` was filed under
    `ij.io.SaveDialog` and #339 had argued at length that it must *not* be filed here, because
    `PluginInstaller.java:86` sits above the `:97` this name is for. Building the chooser
    settled it — `:86`'s second argument is the same `Menus.getPlugInsPath()` read `:67` and
    `:76` refuse at — so the row was always beside this mechanism rather than in front of it.

    The list is asserted whole rather than by membership, which is what made that visible: a
    `>= 3` would have gone on passing.

    **And at [#529](https://github.com/aseeber/PyFiji/issues/529) the list went to zero and
    the name retired**, one ticket after #515 created it — the shortest life any entry in
    that table has had. `Refresh Menus` runs; `Install... ` re-files a *third* time, onto a
    name whose subject is a ruling rather than a method, and `PluginInstaller.java:86` is
    still the statement it stops at. So the whole-list assertion that caught the fourth row
    arriving now catches the last one leaving, which is the same property read in the
    opposite direction and the reason it is a list and not a count.
    """
    assert "a menu bar rebuilt and replaced after the build" not in dict(cs.MECHANISM_NAMES)
    assert "a plugins directory PyFiji may write into" not in dict(cs.MECHANISM_NAMES)
    live = cs.live_refusals()
    on_it = sorted(label for label, sentence in live.items()
                   if cs.mechanism_named(sentence)
                   == "a menu bar rebuilt and replaced after the build")
    assert on_it == []
    # Batch 22 (`B22-1`): `Install... ` now runs into `~/.pyfiji/plugins/`, retiring
    # `"a plugins directory PyFiji may write into"` from `cs.MECHANISM_NAMES` as well.
    successor = sorted(label for label, sentence in live.items()
                       if cs.mechanism_named(sentence)
                       == "a plugins directory PyFiji may write into")
    assert successor == []


# ------------------------------------------- 2. one class, two rows, two vocabularies

def test_one_class_answers_two_rows_out_of_two_different_refusal_vocabularies():
    """`ij.plugin.ImageJ_Updater` backs `Update ImageJ...` and `Refresh Menus`, and the
    answers come from different tables — `executer.NO_FAITHFUL_FORM` and, until #529,
    `MECHANISM_GAPS`.

    This is the pair `docs/wayfinder/the-scope-floor.md` §2 wrote *"the reason the ruling is
    per row"* about, arriving. A class-shaped ruling would have put both rows in one table
    and there is no table either row could have shared.

    **The distance between the two rows is now as wide as it can get**: one is ruled
    `NoFaithfulForm` — nobody will ever build it — and the other runs. `MENU_ROWS` is the
    third table the pair has been split across and the one that makes the ruling's shape
    undeniable, because a class-level answer would now have to be *both* at once.
    """
    assert "Update ImageJ..." in NO_FAITHFUL_FORM
    assert "Update ImageJ..." not in MECHANISM_GAPS
    assert "Update ImageJ..." not in imagej_updater.MENU_ROWS
    assert "Refresh Menus" not in NO_FAITHFUL_FORM
    assert "Refresh Menus" not in MECHANISM_GAPS
    assert imagej_updater.MENU_ROWS == {"Refresh Menus": "menus"}
    assert imagej_updater.BUILT_LABELS == ("Refresh Menus",)


def test_the_branch_that_separates_them_is_the_first_statement_of_run():
    """Read off the pinned tree, not off the docstring: `arg.equals("menus")` is above every
    line the `NoFaithfulForm` ruling speaks about.

    The ruling's subject is the jar — `getResource("/ij/IJ.class")` and `saveJar` — so if
    the fork were ever moved below either, one row's answer would start depending on the
    other's statements.
    """
    lines = ij1_source("ij/plugin/ImageJ_Updater.java")
    fork = next(n for n, line in enumerate(lines, start=1)
                if 'arg.equals("menus")' in line)
    resource = next(n for n, line in enumerate(lines, start=1)
                    if 'getResource("/ij/IJ.class")' in line)
    save = next(n for n, line in enumerate(lines, start=1) if "saveJar(file, jar)" in line)
    assert fork == 17
    assert fork < resource < save


def test_run_takes_the_menus_arm_and_the_other_arm_points_at_the_ruling():
    """Both doors of this module, and they must not say the same thing.

    The `menus` arm **ran** as of #529, so what used to be two refusals with different
    sentences is now one return and one refusal — and the refusal is still the one that sends
    a reader to `NO_FAITHFUL_FORM` rather than to a mechanism of this file's.
    """
    menus.set_menu_bar_peer(None)
    assert imagej_updater.ImageJ_Updater().run(imagej_updater.MENUS_ARG) is None
    assert menus.menu_bar() is not None

    with pytest.raises(NotTranscribed) as other:
        imagej_updater.ImageJ_Updater().run("")
    assert "NO_FAITHFUL_FORM" in str(other.value)
    assert "menu bar" not in str(other.value)


def test_both_arms_of_update_menus_reach_the_call_they_share_and_only_one_logs():
    """`ImageJ_Updater.java:184-189` is two arms over one call, and the committed cell reads
    the `else` — see the silence test below.

    **The arms differ by a `Log` window and nothing else**, which is what the cell's silence
    is evidence of: `IJ.log` is what the harness counts in `wins` and `titles`, and neither
    specimen recorded one. So the quiet arm is asserted to write nothing at all and the debug
    arm to write exactly one line in ij1's spelling, the milliseconds read back as an integer
    rather than compared against a figure no test can know.

    `IJ.debugMode` is a static this port does not have, so `run` can only ever reach the
    quiet arm; the parameter is what makes `:186-187` drivable without inventing the flag.
    """
    updater = imagej_updater.ImageJ_Updater()
    menus.set_menu_bar_peer(None)

    before = len(IJ.logs)
    updater.update_menus(debug_mode=False)                   # :189
    assert len(IJ.logs) == before

    updater.update_menus(debug_mode=True)                    # :186-187
    assert len(IJ.logs) == before + 1
    logged = IJ.logs[-1]
    assert re.fullmatch(r"Refresh Menus: \d+ ms", logged), logged
    IJ.logs.clear()


# ------------------------------------------- 3. the six statements, graded from both ends

def test_the_statement_census_is_six_rows_and_names_the_one_with_no_counterpart():
    """`UPDATE_IMAGEJ_MENUS` against the pinned tree: every site it names is inside
    `Menus.updateImageJMenus`, and the derived absence is the classloader reset.

    Derived from the table rather than stated beside it, which is
    [#319](https://github.com/aseeber/PyFiji/issues/319)'s lesson: that ticket wrote a count
    of absences into a refusal sentence, `command_survey --check` graded the mechanism name
    and nothing graded the number, and one of the absences had been built.
    """
    lines = ij1_source("ij/Menus.java")
    start = next(n for n, line in enumerate(lines, start=1)
                 if "public static void updateImageJMenus()" in line)
    assert start == 1705
    end = start
    while "}" not in lines[end - 1] or end == start:
        end += 1

    for site, _source, _answer in imagej_updater.UPDATE_IMAGEJ_MENUS:
        assert site.startswith("Menus.java:")
        # One of the six is a two-line span — the construction and the `addMenuBar` whose
        # return the next statement tests — so both ends are checked rather than the first.
        span = [int(part) for part in site.split(":")[1].split("-")]
        assert all(start <= lineno <= end for lineno in span), site
        assert span == sorted(span), site

    assert len(imagej_updater.UPDATE_IMAGEJ_MENUS) == 6
    assert imagej_updater.UNANSWERED_STATEMENTS == ("Menus.java:1711",)
    unanswered = dict((site, source) for site, source, answer
                      in imagej_updater.UPDATE_IMAGEJ_MENUS if answer is None)
    assert unanswered == {"Menus.java:1711": "IJ.resetClassLoader()"}


def test_every_answered_statement_names_something_this_package_actually_has():
    """The other end of the census, and the one that goes stale on its own.

    A pairing whose right-hand side is a name nobody can resolve is exactly the census
    `image_info.ABSENT_ABOVE_THE_WINDOW` got wrong from the other direction, so every
    answer is looked up rather than read.
    """
    import importlib

    for site, _source, answer in imagej_updater.UPDATE_IMAGEJ_MENUS:
        if answer is None:
            continue
        parts = answer.split(".")
        module = importlib.import_module("pyfiji.ij1." + parts[0])
        target = module
        for attr in parts[1:]:
            assert hasattr(target, attr), (site, answer)
            target = getattr(target, attr)


def test_the_status_line_pluralises_unconditionally():
    """`Menus.java:1713`, and ADR 0005's rule that ij1's defects are reproduced: one command
    reads *"1 commands"*."""
    assert imagej_updater.menus_updated_status(1, 1) == "Menus updated: 1 commands, 1 macros"
    assert (imagej_updater.menus_updated_status(430, 17)
            == "Menus updated: 430 commands, 17 macros")


def test_the_committed_cell_moved_nothing_on_either_specimen():
    """The `silent` predicate, read off the reference rather than off the prose — and it is
    also a reading of a branch.

    `updateMenus` logs under `IJ.debugMode` and `IJ.log` opens a `Log` window the harness
    counts in `wins` and `titles`. Neither specimen recorded one, so the cell grades the
    quiet arm.
    """
    cell, _lineno = cells()["Help > Refresh Menus"]
    assert cell["tier"] == "invariant"
    assert cell["outcome_a"] == cell["outcome_b"] == "OK"
    for column in ("after_a", "obs_a", "after_b", "obs_b"):
        assert cell[column] == "-", column
    assert imagej_updater.SILENT_ON_BOTH_SPECIMENS is True


def test_the_only_column_of_that_cell_that_moved_is_the_clock():
    """Eight seconds against two and a half minutes for a row whose observable effect is
    nothing, so `invariant` is a statement about the terms and not about the duration.

    Written as an inequality rather than as the two readings, because the point is the
    spread and a later re-reading would change both numbers and keep it.
    """
    cell, _lineno = cells()["Help > Refresh Menus"]
    fast, slow = sorted((int(cell["ms_a"]), int(cell["ms_b"])))
    assert slow > fast * 10
    assert cell["tier"] == "invariant"


# ------------------------------------------------------------------ 4. the picture

def test_the_cell_rules_out_the_fallback_processor():
    """`AboutBox.java:40-41`'s `new ColorProcessor(55,45)` would be `330x270` at six times.
    The cell says `600x426`, so `/about.jpg` was found on both readings — a fact about the
    reference taken from arithmetic over two constants and no measurement at all."""
    cell, _lineno = cells()["Help > About ImageJ..."]
    after = terms(cell, "after_a")
    fallback_w, fallback_h = about_box.FALLBACK_SIZE
    assert (fallback_w * about_box.SCALE, fallback_h * about_box.SCALE) == (330, 270)
    assert (after["img.w"], after["img.h"]) == ("600", "426")
    assert terms(cell, "after_b") == after, "invariant: both specimens, term for term"


@pytest.mark.skipif(not FIJI.exists(), reason="no Fiji install on this machine")
def test_the_picture_reproduces_the_committed_digest_pixel_for_pixel():
    """The strongest assertion this ticket has: `img.px` is the first four bytes of SHA-256
    over 255,600 big-endian `int`s (`command_effects.js:1212-1218`, `:684-692`), and
    `about_processor` rebuilds it out of the install's own jar.

    Three calls and no arithmetic of PyFiji's own — a JPEG decode, a coercion and a
    `NONE`-interpolation resize — so a failure here is a failure of one of those three and
    not of this row.
    """
    cell, _lineno = cells()["Help > About ImageJ..."]
    after = terms(cell, "after_a")
    plane = about_box.about_processor(str(FIJI))
    height, width = plane.pixels.shape
    assert (str(width), str(height)) == (after["img.w"], after["img.h"])
    digest = hashlib.sha256(plane.pixels.astype(">u4").tobytes()).digest()[:4].hex()
    assert digest == after["img.px"] == "3db184a0"


@pytest.mark.skipif(not FIJI.exists(), reason="no Fiji install on this machine")
def test_the_resource_is_found_by_what_holds_ij_and_not_by_a_filename():
    """`AboutBox.java:30` asks `ij.ImageJ`'s own classloader, so the jar is identified by
    holding that class. The version is in the filename on this install and nothing may
    depend on it — `tools/ij_fixture.py`'s note on a version that moves when the updater
    runs."""
    raw = about_box.about_resource(str(FIJI))
    assert raw[:2] == b"\xff\xd8", "a JPEG's SOI marker"
    assert about_box.IJ_MARKER_ENTRY == "ij/ImageJ.class"
    with pytest.raises(about_box.NoAboutResource):
        about_box.about_resource(str(ROOT / "docs" / "wayfinder" / "ij-fixture"))


# ------------------------------------------------------------------ 5. the seven boxes

def plan_for_the_cell():
    """The overlay plan at the recorded picture's size, with memory present."""
    return about_box.overlay_plan(600, 426, max_memory=1)


def cell_boxes():
    """`img.ovl`'s members as `"x,y,w,h"` strings, in the reference's order."""
    cell, _lineno = cells()["Help > About ImageJ..."]
    members = terms(cell, "after_a")["img.ovl"].split(";")
    assert members[0] == "7"
    return [m.split(":", 1)[1] for m in members[1:]]


def test_the_plan_is_seven_entries_and_the_gaps_are_one_45_and_a_run_of_27s():
    """`AboutBox.java:47-63`. The accumulation is the finding, not the absolute numbers: the
    second gap is 45 and the rest are 27, and the last box is placed off the picture's height
    so the run stops before it."""
    plan = plan_for_the_cell()
    assert len(plan) == 7
    baselines = [baseline for _i, _x, baseline, _s, _j in plan]
    assert baselines == [60, 105, 132, 159, 186, 213, 416]
    # The run is over the five `CENTER` lines, so four gaps of 27 between six baselines,
    # and the 45 is the one that separates `LARGE_FONT`'s line from the rest.
    assert [b - a for a, b in zip(baselines[1:-2], baselines[2:-1])] == [27, 27, 27, 27]
    assert baselines[1] - baselines[0] == 45
    assert baselines[-1] == 426 - 10


def test_the_memory_guard_drops_a_line_without_moving_the_last_box():
    """`AboutBox.java:59`'s `IJ.maxMemory()>0L`. Six members instead of seven, and `text[6]`
    lands in the same place — which is why it is placed off `ip.getHeight()` and not off `y`."""
    seven = plan_for_the_cell()
    six = about_box.overlay_plan(600, 426, max_memory=0)
    assert len(six) == 6
    assert [i for i, *_ in six] == [0, 1, 2, 3, 4, 6]
    assert six[-1] == seven[-1]


def test_the_two_justification_arms_are_used_and_they_had_never_been_exercised():
    """`text_roi.update_bounds`' `CENTER` and `RIGHT` arms carried a docstring saying *"no
    specimen in evidence is anything but `LEFT`"*. This row uses `RIGHT` twice and `CENTER`
    five times, and the cell records every resulting rectangle."""
    plan = plan_for_the_cell()
    justifications = [just for *_rest, just in plan]
    assert justifications.count(text_roi.RIGHT) == 2
    assert justifications.count(text_roi.CENTER) == 5
    assert text_roi.LEFT not in justifications


def test_five_of_the_seven_boxes_reproduce_the_cell_exactly():
    """The five whose text is a literal of `AboutBox.java` or a string the cell's own width
    pins. Each is asserted against the recorded rectangle, not against a number here.

    Index 4 is in this set although PyFiji's own `text[4]` differs: feeding ij1's string
    reproduces the recorded box, which proves the *geometry* and says nothing about the text.
    That separation is the point — see the two tests below for the halves it leaves out.
    """
    plan = plan_for_the_cell()
    recorded = cell_boxes()
    reproduced = []
    for (index, x, baseline, size, just), cell in zip(plan, recorded):
        if IJ1_TEXT[index] is None or size == about_box.LARGE_FONT:
            continue
        bounds = about_box.text_roi_bounds(IJ1_TEXT[index], x, baseline, size, just)
        assert "%d,%d,%d,%d" % bounds == cell, (index, IJ1_TEXT[index])
        reproduced.append(index)
    assert reproduced == [1, 2, 3, 4, 6]


def test_the_recorded_width_of_index_four_pins_the_reference_jvms_java_version():
    """A reading taken *out* of the cell rather than checked against it.

    `text[4]` is `"Java "+System.getProperty("java.version")+" (64-bit)"` and the harness
    recorded a box and never the string. The advance of `Java 1.8.0_322 (64-bit)` at size 20
    is what that box's width implies, so the reference JVM's version is legible from a
    rectangle — and it agrees with `docs/agents/measuring.md`'s bundled Zulu 8.0.322.
    """
    width = int(cell_boxes()[4].split(",")[2])
    advance = fonts.java_string_bounds_width(
        "Java 1.8.0_322 (64-bit)", about_box.SMALL_FONT,
        text_roi.DEFAULT_STYLE, text_roi.DEFAULT_FAMILY)
    assert advance + 2 == width


def test_the_sixth_box_is_a_machine_reading_and_is_not_reproducible():
    """`text[5]` is `IJ.freeMemory()`, which is this process's memory and not that one's.
    The harness recorded the rectangle and not the string, so nothing can rebuild it — and
    the two specimens agreeing is a fact about one JVM run and not about the row."""
    assert IJ1_TEXT[5] is None
    cell, _lineno = cells()["Help > About ImageJ..."]
    assert terms(cell, "after_a")["img.ovl"] == terms(cell, "after_b")["img.ovl"]
    here = about_box.current_text()[5]
    assert here and here != IJ1_TEXT[5]


def test_the_first_box_lands_on_the_recorded_rectangle():
    """`text[0]` at `SansSerif PLAIN 45` — **the box the whole mechanism was about**.

    This test raised `NotTranscribed` from #315 to #589 and asserted that the sentence was
    the one `command_survey` filed the row under. What it asserts now is the rectangle, and
    the rectangle is the better claim for the reason the mechanism's own entry gave: two of
    its four numbers were already right from `java_font_metrics`, and the measurement bought
    the other two. All four are checked here, against the cell rather than against a
    constant typed into this file.
    """
    index, x, baseline, size, just = plan_for_the_cell()[0]
    assert (index, size) == (0, about_box.LARGE_FONT)
    got = about_box.text_roi_bounds(IJ1_TEXT[0], x, baseline, size, just)
    assert got == tuple(int(v) for v in cell_boxes()[0].split(","))


def test_an_unmeasured_size_still_refuses_and_names_no_mechanism():
    """The guard that outlived the refusal, and the two halves of why it is kept.

    `about_box._refuse` is now unreachable from a click — `AboutBox` asks for 20 and 45 and
    the table has both — so this drives it directly at a size nobody has measured. Two
    things are asserted and the second is the one that matters for the vocabulary: the
    sentence still refuses rather than returning a computed box, and it matches **no**
    `MECHANISM_NAMES` pattern, because there is no label behind it any more.
    """
    unmeasured = 23
    assert fonts.advances(unmeasured, text_roi.DEFAULT_STYLE,
                          text_roi.DEFAULT_FAMILY) is None, "pick a size with no row"
    with pytest.raises(NotTranscribed) as raised:
        about_box.text_roi_bounds("x", 0, 60, unmeasured, text_roi.LEFT)
    assert str(raised.value).endswith(" yet")
    assert cs.mechanism_named(str(raised.value)) is None


def test_the_mechanism_costs_two_numbers_of_one_rectangle_and_the_other_two_are_right():
    """The sharpest statement of the price, and it is why the vertical arithmetic is not
    withheld: `fonts.java_font_metrics` answers at 45 with no table at all, so `text[0]`'s
    `y` and `height` are already the recorded ones and the advance buys its `x` and `width`.

    `text_roi`'s docstring divides that module into *"one axis is arithmetic over two numbers
    from a font file, the other is a measurement"*, and size 45 is where the halves come
    apart. **#589 paid the measurement**, so the assertion is now that all four numbers of
    that rectangle are right and that the two halves came from two different places — which
    is a claim the refusal could only make about half of.
    """
    _index, x, baseline, size, _just = plan_for_the_cell()[0]
    ascent, _descent, _leading, height = fonts.java_font_metrics(
        size, text_roi.DEFAULT_FAMILY)
    recorded = [int(v) for v in cell_boxes()[0].split(",")]
    # The arithmetic half, which never needed a table.
    assert baseline - ascent == recorded[1]
    assert height + 2 == recorded[3]
    # The measured half, which is what the mechanism bought.
    width = fonts.java_string_bounds_width(
        IJ1_TEXT[0], size, text_roi.DEFAULT_STYLE, text_roi.DEFAULT_FAMILY)
    assert width is not None
    assert round(width) + 2 == recorded[2]
    # `RIGHT` at `x` with a header width of 1: `Roi.java:158` overwrites `:155`'s zero.
    assert x + 1 - recorded[2] == recorded[0]


def test_the_gap_was_one_size_and_the_table_now_has_it():
    """**The test that predicted its own inversion, inverted.**

    It used to assert that `SMALL_FONT` is in the table and `LARGE_FONT` is not, and its
    docstring said in as many words that *"measuring 45 tomorrow turns this test red in the
    direction it should"*. #589 is that tomorrow. The shape is kept — asserted over the
    table rather than over a list of sizes — and the one-line-of-one-file claim is kept with
    it, because that is what made the mechanism cheap: exactly one line of `SIZES` moved,
    and `tools/roi_bounds_reference.js` is where it moved.
    """
    for size in (about_box.SMALL_FONT, about_box.LARGE_FONT):
        assert fonts.advances(size, text_roi.DEFAULT_STYLE,
                              text_roi.DEFAULT_FAMILY) is not None
    plan = plan_for_the_cell()
    large = [i for i, _x, _b, size, _j in plan if size == about_box.LARGE_FONT]
    assert large == [0], "one box of the seven, and it was the whole mechanism"
    # The instrument's own grid, not a list typed here — see `test_roi_bounds.env`.
    rows = (WAYFINDER / "roi-bounds-env.tsv").read_text(
        encoding="utf-8").splitlines()[1:]
    grid = dict(r.split("\t", 1) for r in rows if "\t" in r)
    assert str(about_box.LARGE_FONT) in grid["grid.sizes"].split(",")


def test_the_overlay_string_is_the_references_own_spelling():
    """`command_effects.js`' `ovlStr` writes the count then `type:x,y,w,h` per member, and a
    text ROI's type is `RECTANGLE`, which is 0. Driven on the six boxes that compute."""
    plan = [entry for entry in plan_for_the_cell()
            if entry[3] != about_box.LARGE_FONT and IJ1_TEXT[entry[0]] is not None]
    boxes = about_box.overlay_boxes(
        tuple(t or "" for t in IJ1_TEXT), plan)
    rendered = about_box.overlay_string(boxes)
    assert rendered.startswith("5;0:")
    assert rendered.count(";") == 5
    for part in rendered.split(";")[1:]:
        assert part.startswith("0:")


# ------------------------------------------------------------- 6. the text, and one ruling

def test_two_of_the_seven_lines_name_the_runtime_and_the_rest_are_ij1_s_literals():
    """`imagej.version`'s two substitutions, applied to a second method that composes the
    same facts. Every other line is `AboutBox.java`'s own string, checked against the pinned
    tree so a typo here is not a silent divergence."""
    lines = ij1_source("ij/plugin/AboutBox.java")
    source = "\n".join(lines)
    here = about_box.current_text()
    for index in (1, 2, 3, 6):
        assert f'"{here[index]}"' in source, here[index]
    assert here[0].startswith("PyFiji ")
    assert here[4].startswith("Python ")
    assert here[4].endswith(" (64-bit)") or here[4].endswith(" (32-bit)")


def test_the_runtime_clause_keeps_ij1_s_parentheses_and_not_the_status_line_s_brackets():
    """`imagej.version` writes `[64-bit];` and `AboutBox.java:25` writes ` (64-bit)`. The
    substitution moves the key and the value and leaves the punctuation where it was, which
    is the difference between transcribing a method and copying a sibling."""
    from pyfiji.ij1 import imagej

    assert "[64-bit]" in imagej.version()
    assert "(64-bit)" in about_box.about_text("PyFiji x", "1MB", is_64_bit=True)[4]
    assert "[64-bit]" not in about_box.about_text("PyFiji x", "1MB", is_64_bit=True)[4]
    assert about_box.about_text("PyFiji x", "1MB", is_64_bit=False)[4].endswith(" (32-bit)")


def test_the_licence_line_is_transcribed_unchanged_and_the_question_is_named():
    """`AboutBox.java:27` is a true sentence about ij1 and a licence claim in an application
    that is not ij1. It sits three boxes below the refusal, so no build turns on it today and
    inventing a replacement would be a claim nobody asked for.

    Asserted as a *deliberate* literal rather than left to drift: the module docstring names
    `docs/adr/0004-lgpl-compliance.md` as where it would be decided, and this is the test that
    goes red if somebody quietly decides it here instead.
    """
    assert about_box.current_text()[6] == "ImageJ is in the public domain"
    assert "0004-lgpl-compliance.md" in about_box.__doc__


def test_the_text_is_seven_lines_and_the_array_says_so():
    """`AboutBox.java:19`'s `int lines = 7;` — the array's size, which is not the overlay's:
    `:59`'s guard can leave one of the seven out."""
    assert about_box.LINES == 7
    assert len(about_box.current_text()) == about_box.LINES
    assert len(about_box.overlay_plan(600, 426, max_memory=0)) == about_box.LINES - 1


# ---------------------------------------------------------------- 7. the whole-row door

@pytest.fixture
def installed_and_batch():
    """The install this row reads its picture out of, and `ImagePlus.show`'s headless arm.

    Batch mode is `show`'s `:496-502` return, **above** the statement that builds a window,
    so a test in this fixture drives every statement of the row and puts nothing on anyone's
    screen.

    **Three pieces of session state are undone here and each was a real leak**, which is the
    whole reason this is a fixture rather than two lines in each test:

    * the static `centerNextImage` sets, because under batch mode nothing consumes it —
      `test_a_batch_mode_show_leaves_the_flag_set_and_ij1_does_too` is the assertion that it
      survives, and the next window built anywhere would otherwise inherit it;
    * `Prefs.getImageJDir`, so a later test does not read this desktop's install;
    * **`WindowManager`'s temp current image**, which `show`'s batch arm *writes*
      (`ImagePlus.java:500`) and nothing clears. That one escaped a first draft and took
      `tests/test_hyperstack_rows.py` down with it: `setTempCurrentImage` is per-thread and
      outlives the test, so every later `WindowManager.current_image` on that thread
      answered *About ImageJ* and a converter two files away ran against the wrong image.
      A row whose last statement is `show()` leaves the session pointing at its product —
      that is ij1's behaviour and the point of the arm, so the cleanup belongs here.
    """
    import pyfiji.ij1.prefs as prefs_module
    from pyfiji.ij1 import macro

    prefs_module._imagej_dir = str(FIJI)
    was = macro.batch_mode
    was_temp = WindowManager.temp_current_image
    macro.batch_mode = True
    try:
        yield
    finally:
        macro.batch_mode = was
        prefs_module._imagej_dir = None
        image_window.take_center_on_screen()
        WindowManager.set_temp_current_image(was_temp)


@pytest.mark.skipif(not FIJI.exists(), reason="no Fiji install on this machine")
def test_the_row_runs_every_statement_and_leaves_the_image_it_built(installed_and_batch):
    """**The whole-row door, which raised for 274 tickets and now returns an image.**

    `AboutBox.run` is written as ij1's order rather than as a bare raise, and that is what
    made this landing cheap to check: the picture, the text and the plan were each already
    asserted here, so what #589 added to that function is `:64-66` and nothing else.

    The row's product is an `ImagePlus` and `WindowManager` is where ij1 leaves it. The
    window itself is asserted separately, because `img.win` is a **derivation** here rather
    than a widget — see `ij1/image_window.ImageWindow`'s docstring on the two
    implementations of that protocol.
    """
    imp = about_box.AboutBox().run()
    assert (imp.title, imp.width, imp.height) == ("About ImageJ", 600, 426)
    assert len(imp.overlay) == about_box.LINES
    # `show`'s batch arm is `setTempCurrentImage`, not `setCurrentImage` — `:500`.
    assert WindowManager.current_image is imp


@pytest.mark.skipif(not FIJI.exists(), reason="no Fiji install on this machine")
def test_the_whole_recorded_overlay_reproduces_from_ij1s_own_seven_strings(
        installed_and_batch):
    """**The cell's `img.ovl`, every member, term for term.**

    Driven with ij1's seven strings rather than with PyFiji's, and that substitution is the
    only reason this is not simply `run()`'s own overlay: `text[0]` and `text[4]` are ADR
    0005's divergence — the application names *itself* and its *interpreter* — so a click
    computes two boxes this reference could never have recorded. Everything that decides a
    rectangle is shared, which is what this test is for.

    `text[5]` is the one box that **cannot** be driven from a live string, and the first
    draft of this test got that wrong in a way worth recording: it used `IJ.freeMemory()`
    and passed, then failed on the next run inside the same session, because in-use memory
    had crossed from two digits to three and the box grew 11 px. So the seventh is
    reconstructed from its own length — see the test below for what that length licenses.
    """
    cell, _lineno = cells()["Help > About ImageJ..."]
    recorded = terms(cell, "after_a")["img.ovl"]
    assert recorded == terms(cell, "after_b")["img.ovl"]

    text = tuple(t if t is not None else MEMORY_SHAPE for t in IJ1_TEXT)
    plan = about_box.overlay_plan(600, 426, ij_module.max_memory())
    got = about_box.overlay_string(about_box.overlay_boxes(text, plan))
    assert got == recorded

    # Which of the seven needed reconstructing, stated rather than left to be inferred.
    free = [i for i, t in enumerate(IJ1_TEXT) if t is not None]
    assert free == [0, 1, 2, 3, 4, 6]


def test_the_memory_box_is_decided_by_a_length_because_arials_digits_are_uniform():
    """Why `text[5]`'s rectangle is reconstructible at all, and where that stops.

    `IJ.freeMemory()` is `<inUse>MB of <max>MB (<pct>)` and the digits are the only part
    that moves run to run on one machine. **Every decimal digit in Arial has the same
    advance** — 11 px at size 20 — so the box's width is a function of the string's
    *length* and of nothing else about it, which is what lets `MEMORY_SHAPE` stand in for a
    string nobody recorded.

    What that does not license is calling the box reproduced. The recorded 240 says the
    string was 22 characters when `tools/command_effects.js` ran; three digits in use makes
    it 23 and the box 251. Both are asserted, so the limit sits in the file rather than in
    a reader's head.
    """
    first, adv = fonts.advances(about_box.SMALL_FONT, text_roi.DEFAULT_STYLE,
                                text_roi.DEFAULT_FAMILY)
    assert len({adv[ord(d) - first] for d in "0123456789"}) == 1

    recorded = [int(v) for v in cell_boxes()[5].split(",")]
    assert len(MEMORY_SHAPE) == 22
    width = fonts.java_string_bounds_width(
        MEMORY_SHAPE, about_box.SMALL_FONT, text_roi.DEFAULT_STYLE,
        text_roi.DEFAULT_FAMILY)
    assert round(width) + 2 == recorded[2] == 240

    one_more_digit = MEMORY_SHAPE.replace("14MB of", "140MB of")
    assert len(one_more_digit) == 23
    assert round(fonts.java_string_bounds_width(
        one_more_digit, about_box.SMALL_FONT, text_roi.DEFAULT_STYLE,
        text_roi.DEFAULT_FAMILY)) + 2 == 251


@pytest.mark.skipif(not FIJI.exists(), reason="no Fiji install on this machine")
def test_the_window_is_centred_and_eleven_pixels_shorter_for_it(installed_and_batch):
    """**`img.win`, and the finding: `centerNextImage` is not a placement call.**

    `ImageWindow.centerNextImage()` is one statement (`:711-713`) and a reader prices it at
    a `setLocation`. The static it sets has two readers eleven lines apart in the class that
    declares it: `:142-143`'s `GUI.center(this)`, and `:49`'s
    `textGap = centerOnScreen?0:TEXT_GAP`, which deletes the info-line band. So the window
    is both moved **and** 11 px shorter, and the cell records the shorter number.

    Asserted as a derivation, which is how every `img.win` in this tree is asserted — see
    `tests/test_binner.py` and `tests/test_composite_image.py`. The ordinary size is
    computed too, because the claim is a *difference* and one number cannot carry it.
    """
    about_box.AboutBox().run()
    ordinary = image_window.frame_size(600, 426)
    centred = image_window.frame_size(600, 426, text_gap=0)
    assert ordinary[1] - centred[1] == image_window.TEXT_GAP
    placed = gui.center(centred, (0, 0, 2560, 1392)) + centred
    cell, _lineno = cells()["Help > About ImageJ..."]
    assert ",".join(str(v) for v in placed) == terms(cell, "after_a")["img.win"]


@pytest.mark.skipif(not FIJI.exists(), reason="no Fiji install on this machine")
def test_a_batch_mode_show_leaves_the_flag_set_and_ij1_does_too(installed_and_batch):
    """The leak, named rather than patched — it is ij1's.

    `ImagePlus.show` returns at `:502` under batch mode, **above** the line that builds an
    `ImageWindow`, and `centerOnScreen` is cleared inside that constructor at `:145`. So a
    batch-mode `About ImageJ...` leaves the static set and the next window built anywhere
    gets centred and loses its info line. ij1 has exactly this behaviour for exactly this
    reason, which is why `take_center_on_screen` is a read-and-clear rather than something
    `run` resets in a `finally`: a `finally` would be a divergence invented to tidy up.

    The fixture clears it, so the rest of the suite is not the next window.
    """
    about_box.AboutBox().run()
    assert image_window.take_center_on_screen() is True
    assert image_window.take_center_on_screen() is False
