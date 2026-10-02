"""One class, seven rows, one subsystem — #305.

`ij.plugin.Commands` is ij1's File-and-Window-menu lobby: eleven `cmd.equals` arms, ten menu
rows, three of them built since #15/#43/#93. The seven that were left are
[#305](https://github.com/aseeber/PyFiji/issues/305)'s, and the finding is that **not one of
them is blocked inside `Commands.java`** — every arm is between two and 37 lines, every one
reads clean, and every one stops one call below the class at the same kind of absence.
`docs/wayfinder/commands-lifecycle.md` is the reading.

WHY THIS FILE IS MOSTLY SOURCE READINGS AND NOT CELL COMPARISONS
===============================================================
Every other row-building ticket's tests end in a whole-cell comparison against
`command-effects.tsv`. Seven refusals cannot: a refused row produces no cell, and asserting
that PyFiji does nothing would pass with the module deleted — `CONTEXT.md`'s twenty-ninth
caution, an expectation moving with its subject.

So the evidence here is the other kind ADR 0014 allows, and it is used in three shapes:

* **Against ij1's own source**, sliced out of the tree rather than transcribed into a test, so
  an upgrade that changes an arm fails here instead of leaving a stale sentence. That is
  `test_simple_commands.RUN_BODY`'s arrangement and the two findings in §3 of the wayfinder
  note are asserted this way — `close`'s dead conjunct and `closeAll`'s cleared `changes`.
* **Against the reference's *metadata***, which a refusal does not erase: `File ▸ Quit`'s
  `NOT RUN` and `Startup Macros...`'s 115 ms with an empty observable are both readings of a
  cell that exists, and both say something a refusal has to be consistent with.
* **Against the registry**, in both directions: every gap key is a label the command table
  really draws, and every gap sentence names exactly one declared mechanism.
"""
from __future__ import annotations

import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import commands, executer, file_saver, menus       # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")
JAVA = (IJ1 / "plugin" / "Commands.java").read_text(encoding="utf-8")

#: `run`'s body alone, `Commands.java:17-48`. Sliced for `test_simple_commands.RUN_BODY`'s
#: reason and with the same hazard in mind: `closeImage` and `openStartupMacros` further down
#: the file contain no `cmd.equals`, so the whole-file regex happens to agree here — which is
#: exactly why the slice is taken anyway rather than trusted to keep agreeing.
RUN_BODY = JAVA.split("public void run(String cmd)")[1].split("void revert()")[0]

#: `close()`'s body, `Commands.java:79-92` — the five-arm ladder §3.1 is about.
CLOSE_BODY = JAVA.split("\tvoid close() {")[1].split("\n\t}")[0]

#: `closeAll()`'s body, `Commands.java:95-131`.
CLOSE_ALL_BODY = JAVA.split("public static boolean closeAll() {")[1].split("\n\t}")[0]

ROWS = {r["label"]: r for r in cs.effects()}

#: The seven rows this ticket discharged, `label -> argument`. Not a hand-written subset:
#: `test_the_seven_gap_labels_are_the_command_tables_own` derives the same pairing out of
#: `menus.get_commands()` and fails if this and the table come apart.
GAPS = {
    "Save": "save",
    "Quit": "quit",
    "Put Behind [tab]": "tab",
    "Startup Macros...": "startup",
}

#: The three of #305's seven that have since landed — `label -> argument`, derived against
#: the command table beside `GAPS` in §2 so that the partition of this class's rows is
#: asserted rather than split by hand. `Close` and `Close All` are
#: [#501](https://github.com/aseeber/PyFiji/issues/501)'s and `Revert` is
#: [#510](https://github.com/aseeber/PyFiji/issues/510)'s.
LANDED = {"Close": "close", "Close All": "close-all", "Revert": "revert"}


# ---------------------------------------------------------------------------
# 1. ij1's own chain, read rather than remembered
# ---------------------------------------------------------------------------

def test_the_dispatch_answers_every_argument_ij1s_own_chain_does():
    """A ratchet against the failure an eleven-arm `else if` invites: a dropped arm.

    ij1's arguments are read out of the Java rather than listed here, so an upgrade that adds
    one fails this test instead of leaving a silent hole. The module docstring records that
    this list has been wrong twice already (#15) — it named `about` and `search`, which belong
    to `ij.plugin.SimpleCommands`, and it omitted `close-all` and `ij`.
    """
    equals = set(re.findall(r'cmd\.equals\("([^"]+)"\)', RUN_BODY))
    assert len(equals) == 11, "ij1's own count of equality arms"
    built = set(commands.MENU_ROWS.values())
    assert built == {"undo", "open", "new", "close", "close-all", "revert"}
    # `ij` is the one argument with no menu row, so it is in neither table and in the chain.
    assert equals == built | set(commands.NOT_TRANSCRIBED) | {"ij"}
    assert "ij" not in commands.NOT_TRANSCRIBED, (
        "an argument with no row must not put a mechanism in the queue: nothing would be "
        "waiting behind it")


def test_the_batch_mode_conjunct_at_82_decides_nothing():
    """§3.1 — `close`'s five-arm ladder is a one-arm ladder, and the redundancy is ij1's.

    Derived, not restated. The ladder's first arm and its terminal `else` are asserted to be
    the *same call*, and the three arms between them are asserted to test for three classes
    none of which an `ImageWindow` is. Given those two, the `Interpreter.isBatchMode()`
    conjunct can only be true where the answer is already `closeImage(imp)` — so it changes
    the outcome for no window there is, in ij1 and not merely here.

    The consequence is a pricing error this kills: `ij.macro.Interpreter` is a declared
    mechanism with rows waiting on it, and a reader pricing `File ▸ Close` off a search for
    the interpreter's name would add one more. `mechanism_reach`'s `name` column is that
    search, and is why it is called *the sketch*.
    """
    arms = [line.strip() for line in CLOSE_BODY.splitlines() if line.strip()]
    first = arms.index("if (win==null || (Interpreter.isBatchMode() "
                       "&& win instanceof ImageWindow))")
    assert arms[first + 1] == "closeImage(imp);"
    assert arms[-2] == "else" and arms[-1] == "closeImage(imp);"
    # The three arms in between, and the classes they test for.
    middle = " ".join(arms[first + 2:-2])
    tested = set(re.findall(r"win instanceof (\w+)", middle))
    assert tested == {"PlugInFrame", "PlugInDialog", "TextWindow"}
    assert "ImageWindow" not in tested, (
        "if a middle arm ever tested for an ImageWindow the conjunct would start deciding "
        "something, and this reading would be wrong")
    # And ij1's own class graph agrees the three are disjoint from ImageWindow: each of them
    # extends something else, so no ImageWindow can satisfy a middle arm.
    for name, package in (("PlugInFrame", "plugin/frame"), ("PlugInDialog", "plugin/frame"),
                          ("TextWindow", "text")):
        source = (IJ1 / package / f"{name}.java").read_text(encoding="utf-8")
        declaration = re.search(rf"public class {name} extends (\w+)", source)
        assert declaration and declaration.group(1) != "ImageWindow", name


def test_close_all_clears_changes_before_every_close():
    """§3.3 — so `ImageWindow.close`'s per-window save prompt is unreachable from this row.

    The order is the whole claim and it is what makes `File ▸ Close` and `File ▸ Close All`
    want different halves of one absent method: reversed, every image with unsaved changes
    would raise its own dialog and the `GenericDialog` above would be asking twice.

    Asserted as an index comparison inside `closeAll`'s body rather than as a substring of the
    file, because both statements appear elsewhere in ij1 and a file-wide search would pass on
    two unrelated lines.
    """
    body = CLOSE_ALL_BODY
    assert body.index("imp.changes = false;") < body.index("imp.close();")
    # The one dialog, and the conjunct that made the reference's cell dialogless.
    assert "imagesWithChanges>0 && !IJ.macroRunning()" in body
    assert "new GenericDialog(\"Close All\")" in body


def test_prefs_closing_all_is_written_in_two_files_and_read_in_one():
    """§3.4 — the flag `closeAll` sets is obeyed 300 lines into another class.

    Walked over the whole ij1 tree rather than asserted about `Commands.java`, because the
    finding is about where the readers *are not*: a second reader appearing anywhere would be
    a different fact about the flag and this is the only thing that would say so.
    """
    sites = {}
    for path in sorted(IJ1.rglob("*.java")):
        hits = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()
                if "closingAll" in line]
        if hits:
            sites[path.name] = hits
    assert set(sites) == {"Commands.java", "Prefs.java", "WindowManager.java"}
    assert sites["Prefs.java"] == ["public static boolean closingAll;"]
    assert all(line.startswith("Prefs.closingAll =") for line in sites["Commands.java"])
    reads = [line for line in sites["WindowManager.java"]
             if not line.startswith("Prefs.closingAll =")]
    assert reads == ["if (imageList.size()>1 && !Prefs.closingAll) {"]


def test_the_other_class_called_commands_is_told_apart_by_a_title_string():
    """§3.2 — `:84` special-cases a class whose only relationship to this one is its name.

    Two facts, and the second is what makes the first more than trivia: ij1 tests a *title*
    where a package or a type would do, and PyFiji's own command table already holds both
    classes under two labels, so the collision is live here rather than only in the Java.
    """
    assert '!"Commands".equals(((PlugInFrame)win).getTitle())' in CLOSE_BODY
    other = (IJ1 / "plugin" / "frame" / "Commands.java").read_text(encoding="utf-8")
    assert "public class Commands extends PlugInFrame" in other
    assert "ij.plugin.Commands" not in other, "neither imports the other"
    table = menus.get_commands()
    assert table["Close"] == 'ij.plugin.Commands("close")'
    assert table["Commands..."] == "ij.plugin.frame.Commands"


# ---------------------------------------------------------------------------
# 2. the registry, in both directions
# ---------------------------------------------------------------------------

def test_the_gap_labels_are_the_command_tables_own():
    """PyFiji invents no label, asserted at the unit `MENU_GAPS` is keyed on.

    Seven labels at #305, five after [#501](https://github.com/aseeber/PyFiji/issues/501) and
    **four** since [#510](https://github.com/aseeber/PyFiji/issues/510); the three that left
    are derived here too, out of the same table, so a row that ran cannot quietly leave both
    tables at once.

    The pairing above is re-derived out of `menus.get_commands()` rather than compared to a
    list, so a key spelled from memory fails here — which is the failure mode `Put Behind
    [tab]` invites, being the one label of the seven that keeps a bracket. It keeps it because
    `Menus.java:237` passes the whole string with a key code of **0**: Tab is not a
    `MenuShortcut`, so nothing strips it, where `overlay01`'s `[b]` is a props-file shortcut
    `Menus` parses out.
    """
    table = menus.get_commands()
    derived, landed = {}, {}
    for label, entry in table.items():
        found = re.fullmatch(r'ij\.plugin\.Commands\("([^"]+)"\)', entry)
        if not found:
            continue
        (landed if label in commands.MENU_ROWS else derived)[label] = found.group(1)
    assert derived == GAPS
    assert {k: v for k, v in landed.items() if k in LANDED} == LANDED
    assert set(commands.MENU_GAPS) == set(GAPS)
    assert all(commands.MENU_GAPS[label] == commands.NOT_TRANSCRIBED[arg]
               for label, arg in GAPS.items())


def test_every_gap_sentence_names_exactly_one_declared_mechanism():
    """The closed vocabulary, at this class's four remaining rows.

    `command_survey --check` asks this of the whole tree and would go red on a sentence naming
    nothing; what it cannot ask is that a sentence name only **one**, which is the property
    that keeps `mechanism_named`'s first-match-wins from silently re-ranking the queue. Both
    directions here, over the seven.
    """
    named = {}
    for label, sentence in commands.MENU_GAPS.items():
        matched = [name for name, pattern in cs.MECHANISM_NAMES
                   if re.search(pattern, sentence)]
        assert len(matched) == 1, (label, matched)
        named[label] = matched[0]
    assert named == {
        "Save": "IJ.saveAs",
        "Quit": "ImageJ.quit",
        "Put Behind [tab]": "IJ.selectWindow",
        "Startup Macros...": "a non-image top-level window",
    }
    # **Two of these five are `ij.IJ` methods now**, which no other module's gap table has,
    # and they are the two ends of this class's reach: `IJ.selectWindow` is a window the port
    # cannot raise and `IJ.saveAs` is a dispatcher that re-enters the command table. Worth the
    # line because `mechanism_named` takes the first matching pattern and the two patterns
    # share a prefix — `IJ\.selectWindow` and `IJ\.saveAs` are disjoint only because neither
    # sentence spells the other, which `tests/test_command_registry.py` asserts over the tree.
    # Four names for four rows now — `Revert`'s `ij.io.FileOpener` left with
    # [#510](https://github.com/aseeber/PyFiji/issues/510), which built the class and is the
    # fourth entry `MECHANISM_NAMES` has retired for being paid. ~~*"Six names for seven rows,
    # and the two that share one are §3.3's split"*~~ — that pair was `Close` and `Close All`, and
    # [#501](https://github.com/aseeber/PyFiji/issues/501) both landed them and disproved the
    # split: the save prompt `Close` was said to need is unreachable for *both*, because
    # `ImageWindow.java:426`'s leading disjunct is `ij==null`. So this class no longer has two
    # rows sharing a name, and the one property that made sharing interesting was wrong.
    #
    # **`Save`'s name moved at [#482](https://github.com/aseeber/PyFiji/issues/482)**: the
    # chooser it used to spell is built, and what the row waits on now is the newline in
    # `FileSaver.java:55`'s `addMessage`. The count of distinct names is asserted outright
    # beside the subtraction, because the subtraction was never about which two names this
    # class happened to be filed under.
    assert len(set(named.values())) == 4
    assert len(set(named.values()) - {"IJ.saveAs",
                                      "a non-image top-level window"}) == 2
    # And the two that landed are in neither table, which is the other direction of the same
    # partition: a row cannot both run and name a mechanism.
    for label in LANDED:
        assert label not in commands.MENU_GAPS
        assert label not in cs.live_refusals()


def test_no_row_of_this_class_is_still_unanswered():
    """The destination oracle's question, asked of this class alone.

    `.claude/ralph/destination_check.py 305` asks it of the ticket and is the criterion that a
    green ratchet cannot fake; this is the same reading kept beside the module it is about, so
    a future edit that drops a `MENU_GAPS` entry fails in `pytest` rather than only in the
    loop's own gate.
    """
    # **`pyfiji_rows()` first, and it is not cosmetic**: it calls `prefs.load()`, which raises
    # `PrefsLoadedTooLate` once a key has been served from its default, and
    # `menus.get_commands()` serves several. `command_survey.live_refusals` carries the same
    # note for the same reason. The walk memoises, so this is one boot per process.
    rows, table = cs.pyfiji_rows()
    ours = {label for label, entry in menus.get_commands().items()
            if re.fullmatch(r'ij\.plugin\.Commands\("[^"]+"\)', entry)}
    assert ours == set(commands.MENU_ROWS) | set(GAPS)
    # Menu rows only. The class's one popup path answers through `MacroInstaller` and is the
    # test below's; counting it here would put *the popup installer's* in the bucket set.
    buckets = {row["path"]: cs.classify_row(row, table) for row in rows
               if row["command"] in ours and not row["path"].startswith("<")}
    assert len(buckets) == 10, "ij1 registers ten menu rows against this class"
    assert "NotBuilt" not in buckets.values()
    assert cs.UNBUILT_ARM not in buckets.values()
    assert set(buckets.values()) <= {"runs", "NeedsMechanism"}


def test_the_class_door_and_the_row_door_say_the_same_words():
    """A click, a macro and a Python call get one sentence — `gel_analyzer._refuse`'s contract.

    The two doors are genuinely different code: the row refuses through
    `executer.NeedsMechanism.run`, which never reaches this class, and a caller who builds a
    `Commands` and calls `run("close")` refuses through `commands._refuse`. Both wrap the same
    entry of `NOT_TRANSCRIBED` in the same words, and the test is that the *strings* match
    rather than that both raise.
    """
    for label, arg in GAPS.items():
        with pytest.raises(NotTranscribed) as through_the_class:
            commands.Commands().run(arg)
        factory, gap = executer.COMMANDS[label]
        with pytest.raises(NotTranscribed) as through_the_row:
            factory().run(gap)
        assert str(through_the_class.value) == str(through_the_row.value)
        assert commands.NOT_TRANSCRIBED[arg] in str(through_the_row.value)


def test_the_terminal_raise_still_answers_an_argument_ij1_has_no_arm_for():
    """`run`'s `else`, which the seven refusals must not have swallowed.

    ij1's chain has no `else` at all, so its answer to a twelfth argument is silence. PyFiji
    raises instead, and `ij` — the one real argument with no row — falls here rather than into
    `NOT_TRANSCRIBED`, which is the assertion in the dispatch test above stated from the
    running side.
    """
    for arg in ("ij", "<no-such-argument>"):
        with pytest.raises(NotTranscribed) as raised:
            commands.Commands().run(arg)
        assert "Commands.java:17-48" in str(raised.value)
        assert "PyFiji has no" not in str(raised.value)


# ---------------------------------------------------------------------------
# 3. `Revert`'s cell, driven — #510, and the first whole-cell comparison this file has
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("which,px", [("a", "ebadac5c"), ("b", "357c575a")])
def test_revert_reproduces_its_measured_cell_on_both_specimens(which, px, tmp_path):
    """`docs/wayfinder/command-effects.tsv:87`, every recorded key, through the row's own arm.

    The module docstring says this file is *"mostly source readings and not cell
    comparisons"* because a refused row produces no cell.
    [#510](https://github.com/aseeber/PyFiji/issues/510) is where one of the seven stopped
    being refused, so this is the other kind of evidence arriving for the first time.

    **Five keys and each is a different mechanism:**

    * `img.px` — the digest of the *saved* file. The precondition edits pixel (0,1) after
      saving (`command_survey.precondition`), so a revert that did nothing would leave
      `d3ad2131`/`95e1f19c` here and a revert that re-read the file leaves these.
    * `img.chg=1>0` — `ImagePlus.java:2329`, the last statement of `revert`.
    * `img.ovl` and `img.thr` go to `none` because `setImage` replaced the stack and the
      overlay wholesale, not because `revert` clears them.
    * **`img.roi` is absent from the diff**, which is the one key that says the method did
      something deliberate: `:2311-2314` clones the selection and `:2326` puts it back, so
      the ROI survives a replacement that took the overlay and the threshold with it.
    * `img.prop=none>0:e3b0c442` — a **non-null empty** property map, which is
      `ImagePlus.setProperty`'s allocate-then-test-for-null (`:1665-1668`) reached through
      `setImage:740` with a file that carries no `Info`. `command_survey.prop_string` could
      not tell null from empty until this ticket.
    """
    from pyfiji.ij1.ij import IJ

    cs.precondition(which, tmp_path / which)
    imp = IJ.get_image()
    before = cs.snapshot()
    commands.Commands().run("revert")
    after = cs.snapshot()
    recorded = dict(cs.cell_keys(ROWS["Revert"][f"obs_{which}"]))
    assert set(recorded) == {"img.chg", "img.px", "img.ovl", "img.thr", "img.prop"}
    for key, want in recorded.items():
        was, now = want.split(">")
        assert before[key] == was, (key, before[key], was)
        assert after[key] == now, (key, after[key], now)
    assert after["img.px"] == px
    # The keys the reference did **not** record are the other half of the claim: the cell is
    # a diff, so a key it omits is a key that did not move. `img.roi` is the one that could
    # have and did not.
    assert after["img.roi"] == before["img.roi"] != "none"
    assert imp.changes is False


# ---------------------------------------------------------------------------
# 4. the reference's metadata, which a refusal does not erase
# ---------------------------------------------------------------------------

def test_save_s_measured_cell_took_the_arm_that_needs_no_dialog():
    """§3.5 — and it is why this row's refusal names a dialog the cell never opened.

    The cell is read for the *shape* of what moved rather than for its digests: one file on
    disk changed, it is the file the image was opened from, and it grew. That is
    `FileSaver.save`'s in-place resave (`FileSaver.java:56-67`), which needs no `SaveDialog` —
    and a reader who priced the row off this cell alone would conclude the row was nearly
    free. The `else` at `:68` is the arm a click on an unsaved image takes.
    """
    cell = ROWS["Save"]
    assert cell["klass"] == "ij.plugin.Commands" and cell["arg"] == "save"
    for observable in (cell["obs_a"], cell["obs_b"]):
        moved = dict(part.split("=", 1) for part in observable.split("; "))
        assert set(moved) == {"files", "img.chg"}, (
            "a save that opened a dialog or made a window would have moved more than the "
            "files on disk and the changes flag")
        assert moved["img.chg"] == "1>0"
        before, after = moved["files"].split(">")
        changed = [(b, a) for b, a in zip(before.split(";"), after.split(";")) if b != a]
        assert len(changed) == 1, "exactly one file on disk was rewritten"
        (was, now), = changed
        assert was.split(":")[0] == now.split(":")[0] == "s.tif", "in place, same name"
        assert int(now.split(":")[1]) > int(was.split(":")[1]), "and it grew"
    # PyFiji's own end of the same sentence: the class refuses by naming the dialog, and it
    # did so before this ticket — the row was `NotBuilt` while the reason was already written.
    # Unbound, because `FileSaver.save` raises before it reads anything off `self` and giving
    # it a real image would be staging a precondition the method never consults.
    with pytest.raises(NotTranscribed) as raised:
        file_saver.FileSaver.save(None)
    # **#482 built the chooser and this sentence narrowed rather than went green**, which is
    # the sharper version of what the paragraph above says: the row is nearly free on the
    # measured arm, and what is left on it is `IJ.saveAs` at `:63`, the arm every stack takes.
    #
    # ~~`:55`'s two-line `addMessage` — an `ij.gui.MultiLineLabel`~~ — **struck by
    # [#507](https://github.com/aseeber/PyFiji/issues/507)**, and the loop above is what
    # should have struck it three tickets earlier: *"a save that opened a dialog or made a
    # window would have moved more than the files on disk and the changes flag"* is this
    # test already asserting, on both specimens, that **no dialog was shown** — because
    # `FileSaver.java:53` is `if (!IJ.isMacro())` and `IJ.run` sets `macroRunning`
    # (`IJ.java:324-327`). The cell and the refusal were in the same file disagreeing with
    # each other, and the cell was right.
    assert "MultiLineLabel" not in str(raised.value)
    assert "IJ.saveAs" in str(raised.value)
    assert "IJ.isMacro()" in str(raised.value)


def test_quit_is_the_one_row_of_the_class_the_reference_could_not_run():
    """§4 — so its evidence is a reading of ij1 and nothing else, and the tier column is blank.

    Worth an assertion rather than a sentence because the ticket body's `(not measured)` is
    the sort of thing a later reader repairs by guessing. The note is the reference's own and
    it says why.
    """
    cell = ROWS["Quit"]
    assert cell["outcome"] == "NOT RUN" and cell["tier"] == ""
    assert "ends the JVM" in cell["note"]
    assert cell["obs_a"] == cell["obs_b"] == "-"
    # And it is the only one of the seven in that state: the other six all ran.
    ran = {label: ROWS[label]["outcome"] for label in GAPS if label != "Quit"}
    assert set(ran.values()) == {"OK"}


def test_startup_macros_did_its_work_where_the_instrument_was_not_looking():
    """§4 — an empty cell with a hundred milliseconds in it is not an inert row.

    `simple-commands.md` §5's fifth cause, on a second class: the row opens an
    `ij.plugin.frame.Editor` and the reference watches images, image windows, the undo slot
    and the files on disk. Asserted as a *conjunction* — nothing moved **and** the run was
    long — because either half alone says nothing. The 100 ms floor is well under the two
    measured readings and is a floor rather than a pin, so a faster machine does not fail it.
    """
    cell = ROWS["Startup Macros..."]
    assert cell["outcome"] == "OK"
    assert cell["obs_a"] == cell["obs_b"] == "-"
    assert min(int(cell["ms_a"]), int(cell["ms_b"])) > 100
    # The reference is silent about text windows, which is why the cell can be empty: no key
    # it can answer names one.
    assert not [key for key in cs.PRODUCED if "text" in key or "editor" in key]


def test_the_startup_row_is_two_paths_and_one_gap_entry():
    """The popup's copy of the row answers elsewhere, so one entry discharges both.

    `command_survey.classify_row` files a `<popup>` row under *the popup installer's* before it
    ever consults the command table — the popup's items go through `MacroInstaller` — so a
    second `MENU_GAPS` key for it would be a key no row is keyed on. Read off the reference's
    own `paths` column rather than asserted about the menu, because that column is what the
    ticket's row count came from.
    """
    paths = ROWS["Startup Macros..."]["paths"].split(" | ")
    assert len(paths) == 2
    assert "Plugins > Macros > Startup Macros..." in paths
    assert any(p.startswith("<popup> > ") for p in paths)
    rows, table = cs.pyfiji_rows()
    popup = [r for r in rows if r["path"].startswith("<popup> > ")
             and r["command"] == "Startup Macros..."]
    assert all(cs.classify_row(r, table) == "the popup installer's" for r in popup)
