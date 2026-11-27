"""`File > Save As`'s two invariant rows — [#333](https://github.com/aseeber/PyFiji/issues/333).

    label                 class                   bucket           mechanism
    Image Sequence...     ij.plugin.StackWriter   NeedsMechanism   IJ.getDirectory's unbuilt arms
    Text...               ij.plugin.TextWriter    NeedsMechanism   a non-image top-level window

(the first label carries a trailing space that this docstring cannot show and
`test_the_two_labels_are_ij1s_own_spelling` asserts.)

WHAT THIS FILE GRADES
=====================
The registry, the two refusals, and — the part worth having — the **readings** that
`docs/wayfinder/save-as-rows.md` states as facts about ij1. Every one of those is re-derived
here from the pinned tree under `build/ij1src/` and from `docs/wayfinder/*.tsv`, so the
document cannot rot in place:

1. The `IJ.getDir("downloads")` population — four sites, and every one of them inside a
   `Prefs.get` argument. Re-grepped, not read off the document's table.
2. That neither class constructs an `ij.io.SaveDialog`, and that both of `TextWriter`'s
   working arms do.
3. That no other class in 1.54p mentions either of these two, which is what makes
   `firstTime` a flag that can never be false and `useLabels` unticked on every click.
4. Every module constant, against the line it cites.
5. The two committed cells, and the one preference key between them.
6. That the two classes PyFiji is said to lack are still absent from `src/pyfiji`, and that
   the `downloads` arm is still unbuilt — so whoever builds either is told to come back here.

**No Fiji was launched, no `jjs` was run and no reference was taken.** None was owed: both
rows are at the invariant tier and their evidence was already committed.

A NOTE ON SPELLING, WHICH IS THIS REPO'S MOST REPEATED TEST-FILE DEFECT
=======================================================================
Two instruments sweep every tracked file for prose written in their own vocabulary, and both
have been tripped by a test file's fixtures before ([#241](
https://github.com/aseeber/PyFiji/issues/241), [#235](
https://github.com/aseeber/PyFiji/issues/235)). So nothing here spells a refusal sentence:
every assertion about one reads it off the module that owns it, and the two Java strings this
file needs are extracted from `build/ij1src` at run time rather than typed.
"""

from __future__ import annotations

import io
import os
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                         # noqa: E402

from pyfiji.ij1 import (executer, macro, prefs, stack_writer,       # noqa: E402
                        text_panel, text_writer, writer)
from pyfiji.ij1.ij import IJ                                        # noqa: E402
from pyfiji.ij1.ij import NAMED_DIRECTORY_TITLES, get_directory      # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402
from pyfiji.ij1.window_manager import WindowManagerState             # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
SRC = ROOT / "src" / "pyfiji"

#: `build/ij1src` is gitignored, so the readings that parse ij1 **skip** rather than pass where
#: nobody has unpacked the tarball. `tests/test_screen_grabber_rows.py`'s gate, verbatim.
needs_tree = pytest.mark.skipif(not IJ1.exists(), reason="build/ij1src is not unpacked")

#: The two paths this ticket owns, off the issue body's own `pyfiji-ticket-paths` marker.
#: Written out rather than re-derived so that a row silently leaving the menu fails here too.
OWNED_PATHS = ("File > Save As > Image Sequence... ",
               "File > Save As > Text...")

#: label -> the module that answers it.
OURS = {"Image Sequence... ": stack_writer, "Text...": text_writer}

EFFECTS = {r["paths"]: r for r in cs.effects()}


def java(relative):
    return io.open(IJ1 / relative, encoding="utf-8").read()


def line_of(text, n):
    """One 1-indexed line of a Java file, so a citation can be checked against it."""
    return text.split("\n")[n - 1]


#: ~~The one of the two that still refuses.~~ **Empty since
#: [#528](https://github.com/aseeber/PyFiji/issues/528).** This file was written for two rows
#: that were alike; they came apart at [#500](https://github.com/aseeber/PyFiji/issues/500),
#: when the `IJ.getDir("downloads")` arm `Image Sequence... ` stopped on was built, and they
#: came back together two tickets later when `TextPanel.saveAs` and `Editor.saveAs` landed.
#:
#: Kept as an empty dict rather than deleted, because every assertion about a refusal is keyed
#: on it and the next refusing row in this submenu should join a mapping rather than recreate
#: one. The four tests that walked it are rewritten as the landing — §1b — for #150's rule:
#: a parametrize over nothing is green and says nothing.
REFUSING: dict = {}


# --------------------------------------------------------------- 1. the two rows are answered
def test_both_rows_are_registered_and_each_is_answered_by_its_own_module():
    claimed = executer._register_command_modules()
    for label, module in OURS.items():
        assert claimed[label] == module.__name__
    for label, module in REFUSING.items():
        assert executer.MECHANISM_GAPS[label] == module.NOT_TRANSCRIBED_SENTENCE
    assert "Image Sequence... " not in executer.MECHANISM_GAPS
    assert "Text..." not in executer.MECHANISM_GAPS, "#528"


def test_the_sequence_row_is_registered_as_built():
    """The other half of the test above, for the row that left it.

    `executer.is_built` reads `BUILT_LABELS`, and `stack_writer`'s is a one-element tuple
    equal to `MENU_ROWS` — which is the case where the two can diverge without anybody
    noticing, so both are read."""
    executer._register_command_modules()
    factory, arg = executer.COMMANDS["Image Sequence... "]
    assert factory is stack_writer.StackWriter
    assert arg == stack_writer.MENU_ROWS["Image Sequence... "]
    assert executer.is_built(factory, "Image Sequence... ")
    assert not hasattr(stack_writer, "MENU_GAPS")


def test_the_text_row_is_registered_as_built_too():
    """**#528**, and the same three reads as the sibling above.

    `text_writer.BUILT_LABELS` is a one-element tuple equal to `MENU_ROWS`, which is the case
    where the two can diverge in silence; the `MENU_GAPS` that used to carry this label is
    gone, and so are `NOT_TRANSCRIBED_SENTENCE` and `_refuse`.
    """
    executer._register_command_modules()
    factory, arg = executer.COMMANDS["Text..."]
    assert factory is text_writer.TextWriter
    assert arg == text_writer.MENU_ROWS["Text..."] == ""
    assert executer.is_built(factory, "Text...")
    assert not hasattr(text_writer, "MENU_GAPS")
    assert not hasattr(text_writer, "NOT_TRANSCRIBED_SENTENCE")
    assert not hasattr(text_writer, "_refuse")


def test_neither_row_ever_cost_a_new_mechanism_name():
    """**#333's shape, and it survived both rows leaving.**

    Both labels named mechanisms the vocabulary already held — `IJ.getDirectory's unbuilt
    arms` and `a non-image top-level window` — and both have now been paid without the
    vocabulary moving in either direction. The second is the interesting one: twenty labels
    still name it, so the entry stays and this submenu simply stops contributing to it.

    Asserted by the entry's survival rather than by a count, which is what the deleted
    `test_the_surviving_row_waits_on_a_name_the_vocabulary_already_had` was doing from the
    other side.

    **And the count below rose for the first time with
    [#586](https://github.com/aseeber/PyFiji/issues/586)**, which is the strongest evidence
    this docstring's own claim could have asked for. The subject here is *the entry stays
    and this submenu stops contributing to it*; a rise driven by a label from a different
    submenu entirely — `Interactive Interpreter...`, re-filing back onto this name when
    `ij.macro.Interpreter` was built — leaves both halves of that claim untouched and moves
    the number. A count that only ever falls cannot tell a reader which of the two it was
    measuring.
    """
    names = {name for name, _ in cs.MECHANISM_NAMES}
    # PR #660 (#652): `Threads` ran, retiring `a non-image top-level window` (`names == set()`).
    assert "a non-image top-level window" not in names
    live = cs.live_refusals()
    assert "Text..." not in live and "Image Sequence... " not in live
    still = [label for label, sentence in live.items()
             if cs.mechanism_named(sentence) == "a non-image top-level window"]
    # 12 -> **13 with #586**, and it is this count's first rise in six moves. Every earlier
    # one was a window class landing and taking its labels out; this one is a label coming
    # **back**, because `Interactive Interpreter...`'s sentence names two mechanisms -- this
    # entry's window and the macro engine -- and sits under whichever is still absent. #495
    # built `ij.plugin.frame.Editor` and it left; #586 built `ij.macro.Interpreter` and it
    # returned. Nothing about this submenu's two rows moved, which is what the test is for.
    # **13 -> 12 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, which took
    # `Curve Fitting...` -- the fourth `ij.plugin.frame.PlugInFrame` subclass body in four
    # landings. Neither of this submenu's two rows moved again, which is what the test is
    # for.
    # 12 -> 11 with [#597](https://github.com/aseeber/PyFiji/issues/597), `Record...`.
    # **11 -> 10 with [#607](https://github.com/aseeber/PyFiji/issues/607)**:
    # `Plugins > Macros > Interactive Interpreter...` ran at [#607](https://github.com/aseeber/PyFiji/issues/607) on one statement,
    # `Editor.java:163`'s `ta.addKeyListener(this)` -- its class was built at #495 and four
    # documents named its door `keyPressed:1135`, which is inside `keyReleased:1126-1137`
    # (`keyPressed` is `:1086-1088`, body a commented-out line).
    # **9 -> 7 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, two labels at
    # once: `Control Panel...` ran on `ui/control_panel.TreePanel` and `Open as Panel`
    # re-filed onto `a preference write`. Neither of this submenu's two rows moved again,
    # which is what the test is for -- and this is the first landing in the ledger where the
    # entry lost a label to a **new name** rather than to a row running, so *the entry keeps
    # its name because N other rows still want it* now has two ways of being true.
    # **7 -> 6 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, one label
    # -- `Monitor Memory...` -- and neither of this submenu's two rows moved again, for
    # the ninth landing running. The ledger's two ways of being true gain nothing new
    # here: this one left by the first way, its row running.
    # **6 -> 5 with Batch 5 (`B5-6`)**, one label -- `Image > Show Info...` -- left the
    # `TextWindow` queue by running `ImageInfo` (headless `IJ.log`, GUI `TextWindow`).
    # **5 -> 1 with Batch 11 (`B11-1`)**, four labels -- `Text Window`, `Macro`, `Macro Tool`,
    # and `Startup Macros...` -- left the queue by running in `Editor`.
    # **1 -> 0 with PR #660 (#652)**, `Threads` ran, leaving 0 labels.
    assert len(still) == 0, (
        "the entry keeps its name because six other rows still want it; 22 before "
        "#528, which took `Text File... ` and `Text...`, 20 before #537, which took "
        "`ROI Manager...`, 19 before #535, which took `Channels Tool...` and `Commands...`, "
        "17 before #547, which took `Synchronize Windows`, 16 before #554, which took "
        "`ij.plugin.frame.ContrastAdjuster`'s three at once, 13 before #555, which took "
        "`Threshold...` -- the last `ij.plugin.frame.PlugInDialog` label of all -- and 12 "
        "before #586, which gave `Interactive Interpreter...` back, and 13 before #588, "
        "which took `Curve Fitting...`, and 10 before #623, which took `Fonts...` -- the "
        "first of them all whose sentence named this mechanism and whose row wanted an "
        "ij.gui.GenericDialog subclass instead, and 9 before #631, which took TWO -- "
        "`Control Panel...` by running and `Open as Panel` by re-filing onto a "
        "preference write once the window its sentence named was built, and 7 before "
        "#657, which took `Monitor Memory...` -- the last label of the "
        "ij.plugin.frame.PlugInFrame group, whose window class had been built 251 "
        "tickets earlier without the row moving")


def test_the_write_loops_dead_sentence_names_a_mechanism_the_vocabulary_caught_up_with():
    """`stack_writer.NOT_TRANSCRIBED_SENTENCE` survives the row leaving the queue, because
    `StackWriter.run` still raises at `:83` on a machine where the folder exists. **No label
    carries it**, so `test_the_patterns_are_disjoint_over_every_live_refusal` never sees it
    — which is exactly why it is graded here: a sentence outside every oracle is the shape
    #289 found eighteen of.

    ~~It matches no declared name, and *a dead sentence matching a live name would file a row
    that does not exist*.~~ **It matches one as of
    [#507](https://github.com/aseeber/PyFiji/issues/507)**, and the sentence this test was
    guarding against is the wrong reading of what happened.

    That ticket re-filed `File ▸ Save` onto `IJ.saveAs` and declared the name. This sentence
    has opened with `IJ.saveAs(ImagePlus, String, String)` since #333 — the *same static*,
    reached from `StackWriter.java:178` instead of from `FileSaver.java:63` — so what changed
    is not this module and not this string: **the vocabulary caught up with a sentence that
    had been naming an undeclared mechanism for seven tickets.** A dead sentence can be
    ahead of the table, and nothing until now could have said so.

    **The hazard the old assertion named is still not realised, and the reason is worth
    keeping**: filing reads `MECHANISM_GAPS`, this string is in no gap table, and
    `command_survey.live_refusals()` therefore cannot see it. A match is only a filing when a
    label carries the sentence. So the two halves come apart here for the first time — the
    pattern matches and no row exists — and the assertion is rewritten to say that rather
    than to forbid the match.
    """
    assert stack_writer.NOT_TRANSCRIBED_SENTENCE not in executer.MECHANISM_GAPS.values()
    matched = [n for n, p in cs.MECHANISM_NAMES
               if re.search(p, stack_writer.NOT_TRANSCRIBED_SENTENCE)]
    # **And the name it matches moved a fourth time with
    # [#526](https://github.com/aseeber/PyFiji/issues/526)** -- to `an ImageIO encoder` --
    # together with the *reason this sentence could name one at all*. #517 put `GIF`, `JPEG`
    # and `PNG` on one name by finding that all three flatten before they encode; #526 built
    # the flatten and the three came apart, `JPEG` and `PNG` onto `javax.imageio` and `GIF`
    # onto ij1's own encoder. So the string's own clause had to change from *the one three
    # of the four stop at* to *the one two of them do*, and this assertion is still one name
    # for the reason it always was: a dead sentence matching two would be ambiguous whatever
    # the arms do.
    #
    # **And at [#628](https://github.com/aseeber/PyFiji/issues/628) it matches NONE**, because
    # `an ImageIO encoder` left the vocabulary with `Jpeg...`. A dead sentence that names a
    # mechanism nothing in the vocabulary carries is this test's whole subject arriving at its
    # end state: `StackWriter`'s sentence has never been raised, and the name it would have
    # named has now been paid by somebody else four times over. So the assertion flips from
    # *exactly one* to *none*, and what it still catches is a vocabulary that grows a name this
    # dead sentence happens to match — which would make it ambiguous again without anybody
    # touching `stack_writer`.
    assert matched == [], (
        "none, since #628 paid the last name this dead sentence matched; a name arriving "
        "that it matches again is the ambiguity this line has always been about")
    # **And the name it matches moved at
    # [#517](https://github.com/aseeber/PyFiji/issues/517)**, which is the third position this
    # one string has held and the first time it moved because the sentence was *re-written*
    # rather than because the table was. #333 wrote it naming an undeclared mechanism; #507
    # declared that name and the sentence caught up without changing a character; #517 then
    # **built** the statement it led with, so the sentence had to be re-aimed or it would have
    # become a refusal naming a file with nothing missing in it — `ij.io.ImageWriter`'s defect,
    # in the one place no oracle watches. Read off the module rather than spelled, because the
    # point is that the two agree and not what either says.
    assert cs.mechanism_named(stack_writer.NOT_TRANSCRIBED_SENTENCE) is None, (
        "the sentence names no live mechanism since #628; it is dead prose about a\n"
        "mechanism four landings have each paid a piece of")
    assert "an ImageIO encoder" not in {n for n, _ in cs.MECHANISM_NAMES}, (
        "the name this dead sentence used to match left the vocabulary at #628")
    # And the thing that makes the match harmless, asserted rather than argued: no label
    # carries this string, so `live_refusals` cannot reach it however well the pattern fits.
    assert stack_writer.NOT_TRANSCRIBED_SENTENCE not in cs.live_refusals().values()
    # ~~The live row that *does* carry the name is `File > Save`, one submenu over.~~ —
    # **struck by #517, which is the whole of why the sentence moved**: no row carries that
    # name any longer, because `File > Save` runs. The live rows that carry the name this
    # sentence now matches are `PNG...` and `Jpeg...`, two submenus over, and they are read
    # out of the queue rather than spelled.
    #
    # **And at [#572](https://github.com/aseeber/PyFiji/issues/572) there is one carrier,
    # not two** — `PNG...` runs. The `>= 2` was the *plural* of the clause this sentence
    # leads with, `the one two of them do`, and the clause is now `the one one of them does`:
    # `stack_writer.NOT_TRANSCRIBED_SENTENCE` is re-written in the same commit, because a
    # dead sentence that says *two* while one row carries the name is the exact defect this
    # test exists to catch, one quantifier instead of one class. What stays `>= 1` rather
    # than `== 1` is the half that was never about the count: a dead sentence matching a name
    # **no live row carries at all** would be the #289 shape, and that is what the floor
    # forbids.
    assert "Save" not in executer.MECHANISM_GAPS
    # The carrier search is kept and asked of the *name this sentence names* rather than of a
    # matched pattern, because there is no match left to index. It is the same question — which
    # live refusals would an unraised sentence be ambiguous with — and today the answer is
    # none, on both sides: nothing matches the pattern and nothing carries the name.
    carriers = {label for label, sentence in cs.live_refusals().items()
                if cs.mechanism_named(sentence) == "an ImageIO encoder"}
    assert carriers == set(), (
        "Jpeg... carried it until #628; a label carrying it again would mean the name came "
        "back to a vocabulary this sentence has no business matching")


def test_only_the_refusing_module_declares_no_running_row():
    for module in REFUSING.values():
        assert getattr(module, "MENU_ROWS", None) is None
        assert getattr(module, "MENU_COMMAND", None) is None
    assert stack_writer.MENU_COMMAND is stack_writer.StackWriter


# ------------------------------------------------------------------ 2. the labels are ij1's
def test_the_two_labels_are_ij1s_own_spelling():
    """The trailing space on one and not the other is the whole of what keeps
    `File ▸ Save As ▸ Image Sequence... ` and `File ▸ Import ▸ Image Sequence...` apart in a
    registry that allows one owning module per label."""
    rows = {r["path"]: r for r in cs.leaves()}
    for path in OWNED_PATHS:
        assert path in rows, "a row this ticket answers has left the menu"
    save = rows["File > Save As > Image Sequence... "]
    imp = rows["File > Import > Image Sequence..."]
    assert save["label"] == imp["label"] + " "
    assert save["props_key"] == "save07" and imp["props_key"] == "import01"
    assert save["klass"] == "ij.plugin.StackWriter"
    assert rows["File > Save As > Text..."]["props_key"] == "save17"
    assert rows["File > Save As > Text..."]["klass"] == "ij.plugin.TextWriter"


# ------------------------------------- 3. the arm is never asked for directly, in all of 1.54p
@needs_tree
def test_every_downloads_site_in_the_tree_is_inside_a_prefs_get_argument():
    """`docs/wayfinder/save-as-rows.md` §1's table, re-derived. The finding is the *shape*:
    the arm is asked for exactly where the preference it backs makes it irrelevant, because
    Java evaluates the default before the call that might not need it."""
    arm = stack_writer.DIRECTORY_ARM
    call = "getDir" + f'("{arm}")'
    sites, wrapped = [], []
    for path in sorted(IJ1.rglob("*.java")):
        text = io.open(path, encoding="utf-8", errors="replace").read()
        for hit in re.finditer(re.escape(call), text):
            where = (path.relative_to(IJ1).as_posix(), text[:hit.start()].count("\n") + 1)
            sites.append(where)
            if re.search(r"Prefs\.get\w*\([^;]*$", text[:hit.start()]):
                wrapped.append(where)
    assert sites == [("plugin/AVI_Reader.java", 513),
                     ("plugin/FolderOpener.java", 569),
                     ("plugin/frame/RoiManager.java", 1344),
                     ("plugin/StackWriter.java", 189)]
    assert wrapped == sites, "a site of this arm that is not a Prefs.get default"


@needs_tree
def test_the_dialogs_third_statement_is_the_one_the_arm_was_under():
    """`:186` to `:189`: a test and an assignment on `Macro`, then the `Prefs.get` whose
    default is `IJ.getDir("downloads")`. The row stopped here from #333 to
    [#500](https://github.com/aseeber/PyFiji/issues/500); the statements are asserted the
    same way either side of that, because what they *are* did not change."""
    text = java("plugin/StackWriter.java")
    assert "Macro.getOptions()" in line_of(text, 186)
    assert "Macro.setOptions" in line_of(text, 188)
    #: `:189` names the Java constant, not its value: the literal is declared at `:18` and
    #: `test_the_stack_writer_constants_hold_at_the_lines_they_cite` is where that is graded.
    assert "Prefs.get(DIR_KEY," in line_of(text, 189)
    assert stack_writer.DEFAULT_FOLDER_NAME in line_of(text, 189)
    assert "getDir" in line_of(text, 189)


@needs_tree
def test_the_arm_is_built_and_the_preference_default_is_the_expression_ij1_writes():
    """**This test is the inverse of the one it replaces**, and the one it replaces said so:
    *"If somebody builds `IJ.getDirectory('downloads')` this goes red, which is the point."*
    [#500](https://github.com/aseeber/PyFiji/issues/500) built it and it went red on the
    commit that did, which is a ratchet firing in the direction it was written for.

    What it asserts now is the thing that could go wrong instead: the arm answers, and
    `prefs.SAVE_SEQUENCE_DIR`'s default is **composed** from it rather than being a path
    this repo typed. The two halves of `:189`'s expression are graded separately — the
    directory against `IJ.getDirectory`, the folder name against `StackWriter.java:189`
    itself — so neither can drift into the other."""
    assert stack_writer.DIRECTORY_ARM in NAMED_DIRECTORY_TITLES
    directory = get_directory(stack_writer.DIRECTORY_ARM)
    assert directory is not None and directory.endswith(("/", "\\"))
    assert (prefs.SAVE_SEQUENCE_DIR.default
            == directory + stack_writer.DEFAULT_FOLDER_NAME)
    #: and no path this repo typed: the only literal in it is the folder name, which
    #: `test_the_dialogs_third_statement_is_the_one_the_arm_was_under` grades against `:189`.
    assert stack_writer.DEFAULT_FOLDER_NAME not in directory


# ------------------------------------------------ 4. one submenu, one wall, two rows in front
@needs_tree
def test_neither_class_constructs_a_save_dialog_and_both_of_the_text_arms_do():
    """The submenu's characteristic wall is `ij.io.SaveDialog`, and these two rows are the
    two it does not explain — one in front of it and one beside it."""
    assert "SaveDialog" not in java("plugin/StackWriter.java")
    assert "SaveDialog" not in java("plugin/TextWriter.java")
    assert "new SaveDialog" in line_of(java("text/TextPanel.java"), 1022)
    assert "new SaveDialog" in line_of(java("text/TextPanel.java"), 1041)
    assert "new SaveDialog" in line_of(java("plugin/frame/Editor.java"), 1327)


def test_eleven_of_the_submenus_seventeen_ij1_rows_are_one_class():
    rows = [r for r in cs.leaves()
            if r["path"].startswith("File > Save As >") and r["origin"] == "ij-1.54p.jar"]
    assert len(rows) == 17
    assert sum(r["klass"] == "ij.plugin.filter.Writer" for r in rows) == 11
    # **`Tiff...` left `MENU_GAPS` at
    # [#482](https://github.com/aseeber/PyFiji/issues/482)**, which built the chooser its
    # value named. Eleven rows, ten sentences and one `MENU_ROWS` entry; §4 of this file's
    # own document is the paragraph that was counting them.
    #
    # **Six more left at [#494](https://github.com/aseeber/PyFiji/issues/494)**, which built
    # the writers behind the six rows whose output is plain bytes, so the split is now seven
    # and four. The wall this section is named for did not move: the four that are left were
    # said to stop at a **compression codec** rather than at a chooser, which is the line #494
    # drew and which is a property of the output rather than of this submenu.
    #
    # **[#517](https://github.com/aseeber/PyFiji/issues/517) measured that line and kept the
    # count.** Three of the four stop earlier than a codec — on `ImagePlus.flatten`, because
    # every arm of their writers branches on the image having a visible overlay and ADR 0014's
    # precondition gives every specimen one — so two of the four re-filed onto a name the
    # vocabulary already had. Still four gaps and still seven rows: what moved is which
    # mechanism each gap names, which this file's split is deliberately blind to.
    #
    # **And [#546](https://github.com/aseeber/PyFiji/issues/546) moved the wall**, which
    # is the first time anything has: eight and three. `ZIP...` was said to stop at a
    # *compression codec*, and the measurement that settled it found the codec was
    # already here -- `java.util.zip.Deflater` is zlib, and so is Python's, byte for
    # byte on all six specimens. What was missing was four header records. So the line
    # #494 drew is still a property of the output and was one format too generous:
    # *compressed* and *not reproducible* turn out to be different sets.
    #
    # **And [#572](https://github.com/aseeber/PyFiji/issues/572) moved it again, by the same
    # route and one format further: nine and two.** `PNG...` was the second of #494's four
    # said to stop at a *compression codec*, and the codec turned out to be reproducible once
    # somebody measured what the JDK does around the deflate rather than inside it — level,
    # chunk size, row filter and a palette permutation, four free choices and 115 cases.
    # So the wall has now moved twice for the **same reason in opposite directions from
    # #494's reading**: *compressed* was too generous for ZIP because the compression was
    # never the problem, and too generous for PNG because the compression was `zlib` all
    # along. What is left behind it is `Gif...`, which is ij1's own LZW, and `Jpeg...`,
    # which is lossy — and a lossy codec is the only one of the four that #494's word was
    # ever exactly right about.
    # **And `Gif...` crossed at [#606](https://github.com/aseeber/PyFiji/issues/606)**,
    # which makes the sentence above exactly right about `Jpeg...` and wrong about the
    # other half of its own clause: *ij1's own LZW* was never a wall, because ij1's own
    # source is in `build/ij1src` and reading it needs no reference at all. Lossy is the
    # one property of the four #494 named that has survived every re-reading.
    # **And `Jpeg...` crossed at [#628](https://github.com/aseeber/PyFiji/issues/628)**, so
    # the set is now every argument of the chain and the clause above has nothing left to be
    # right about. *Lossy* was the one property of the four #494 named that survived every
    # re-reading, and it survived right up to being measured: the loss is a quantisation
    # table, the table is 101 rows of DQT read off the encoder, and the encoder's own
    # published source is wrong about it. So the word was accurate about the format and said
    # nothing about the work, which is this submenu's lesson eleven times over.
    assert set(writer.MENU_ROWS) == {"Tiff...", "Raw Data...", "LUT...", "Text Image...",
                                     "BMP...", "PGM...", "FITS...", "ZIP...", "PNG...",
                                     "Gif...", "Jpeg..."}
    assert not writer.MENU_GAPS and not set(writer.MENU_ROWS) & set(writer.MENU_GAPS)
    assert set(writer.MENU_GAPS) == set()


# ------------------------------- 5. nothing else in 1.54p reaches either class, and what follows
@needs_tree
@pytest.mark.parametrize("name", ["StackWriter", "TextWriter"])
def test_no_other_class_in_the_tree_mentions_either_of_these(name):
    """Both are reached only through `IJ_Props.txt` and `IJ.runPlugIn`, so every door
    constructs a fresh instance — which is why `firstTime` can never be false and why the
    reference's *all unticked* arm and a click's *shipped defaults* arm agree on `useLabels`
    by construction rather than by luck."""
    others = [p.relative_to(IJ1).as_posix() for p in sorted(IJ1.rglob("*.java"))
              if p.name != name + ".java"
              and re.search(r"\b" + name + r"\b",
                            io.open(p, encoding="utf-8", errors="replace").read())]
    assert others == []


@needs_tree
def test_the_two_per_click_fields_are_instance_fields_with_the_defaults_read_here():
    text = java("plugin/StackWriter.java")
    assert "private boolean firstTime = true;" in line_of(text, 24)
    assert "private boolean useLabels;" in line_of(text, 23)
    assert "static" not in line_of(text, 23) and "static" not in line_of(text, 24)
    #: and the one that does outlive a click
    assert "static" in line_of(text, 20)
    assert stack_writer.STATIC_FILE_TYPE in line_of(text, 20)


# ------------------------------------------------------ 6. every constant, against its citation
@needs_tree
def test_the_stack_writer_constants_hold_at_the_lines_they_cite():
    text = java("plugin/StackWriter.java")
    assert stack_writer.DIR_KEY in line_of(text, 18)
    declared = re.findall(r'"([^"]+)"', line_of(text, 19))
    assert tuple(declared) == stack_writer.CHOICES
    assert stack_writer.STACK_REQUIRED_TITLE in line_of(text, 49)
    assert stack_writer.STACK_REQUIRED_MESSAGE in line_of(text, 49)
    assert stack_writer.ERROR_TITLE in line_of(text, 80)
    assert stack_writer.ERROR_PREFIX in line_of(text, 80)
    #: the seven widgets, so *the dialog is not the wall* is a derived sentence
    widgets = re.findall(r"gd\.(add\w+)\(", "\n".join(text.split("\n")[192:203]))
    assert widgets == ["addDirectoryField", "addMessage", "addChoice", "addStringField",
                       "addNumericField", "addNumericField", "addCheckbox"]


@needs_tree
def test_the_text_writer_message_is_the_three_literals_ij1_concatenates():
    """Reassembled from `:27-29` rather than typed, because a message this port would one day
    have to reproduce exactly is the wrong thing to hand-copy."""
    lines = java("plugin/TextWriter.java").split("\n")[26:29]
    parts = [re.search(r'"(.*)"', ln).group(1) for ln in lines]
    rebuilt = "".join(parts).replace("\\n", "\n").replace('\\"', '"')
    assert rebuilt == text_writer.ERROR_MESSAGE
    assert text_writer.ERROR_TITLE in lines[0] or text_writer.ERROR_TITLE in \
        java("plugin/TextWriter.java").split("\n")[25]


@needs_tree
def test_the_whole_of_text_writer_is_one_three_armed_question():
    text = java("plugin/TextWriter.java")
    assert "getFrontWindow()" in line_of(text, 18)
    assert "instanceof TextWindow" in line_of(text, 19)
    assert "instanceof Editor" in line_of(text, 22)
    #: no dialog, no checkbox, no macro fork anywhere in the class
    assert "Macro." not in text and "GenericDialog" not in text


# --------------------------- 7. one of the three classes PyFiji lacked is lacking no longer
#: Where each of `saveText`'s `instanceof` subjects is defined in this port, as of
#: [#483](https://github.com/aseeber/PyFiji/issues/483). `Editor` is still nowhere; the other
#: two arrived with that ticket, so `docs/wayfinder/save-as-rows.md` §3's ruling had to be
#: **re-read rather than re-asserted** — which is what the test below does and what the
#: parametrised absence it replaces was written to force.
CLASS_HOMES = {
    "TextWindow": ["ui/text_window.py"],
    "TextPanel": ["ij1/text_panel.py"],
    # **`[]` -> `["ui/editor.py"]` with
    # [#495](https://github.com/aseeber/PyFiji/issues/495)**, and the docstring below predicted
    # exactly this: *"so the day `Editor` lands this fails with the file that built it rather
    # than with an empty list."* It did.
    "Editor": ["ui/editor.py"],
}


@pytest.mark.parametrize("name", sorted(CLASS_HOMES))
def test_where_each_instanceof_subject_lives_in_this_port(name):
    """§3's ruling rested on **both** `instanceof` tests being statically false here.
    [#483](https://github.com/aseeber/PyFiji/issues/483) built `ij.text.TextWindow` and its
    panel and [#495](https://github.com/aseeber/PyFiji/issues/495) built
    `ij.plugin.frame.Editor`, so **neither** test is statically false any more and §3's ruling
    has no leg of that shape left.

    **The row refused for two more tickets, and the reason was one statement past each of the
    two.** `:20` is `TextPanel.saveAs` — 66 lines (`TextPanel.java:1010-1075`) that fork on a
    `ResultsTable` — and `:24` is `Editor.saveAs` (`Editor.java:1315-1344`). So the row that
    made this entry's mechanism groups stop being a partition was the one label two
    consecutive window landings could not move, and what it was waiting for turned out to be
    a *writer* rather than a window.

    **[#528](https://github.com/aseeber/PyFiji/issues/528) built both writers and the row
    runs.** The sentence above called them *"the same file writing reached from the other
    class"* and that was wrong: the panel writes `println` over its rows with a tab strip and
    an optional comma substitution, and the editor writes `newLine()` over a re-split of one
    string. One menu row, two formats. §8 is the landing.

    Derived from the tree rather than asserted as a bare absence, which is what made the
    arrival visible: the predecessor of this comment said *"so the day `Editor` lands this
    fails with the file that built it rather than with an empty list"*, and it did.
    """
    defined = [p.relative_to(SRC).as_posix() for p in sorted(SRC.rglob("*.py"))
               if re.search(r"^class " + name + r"\b",
                            io.open(p, encoding="utf-8").read(), re.M)]
    assert defined == CLASS_HOMES[name]


def test_the_front_window_this_port_offers_starts_as_none_and_now_has_three_callers():
    """The other half of §3's ruling, re-read for the same reason as the test above.

    ij1 reached the `else` with a non-null front window of the wrong class. Before #483 this
    port would reach it because `:19`'s **first** conjunct fails — `set_window` had one caller
    and no image window touches it. **It now has three**, and two of them can put a real
    `ij.text.TextWindow` there, so the premise is ij1's.

    **The third is the first caller outside `ui/`**
    ([#493](https://github.com/aseeber/PyFiji/issues/493)), and that is worth more than the
    count. `ResultsTable.show:1104` is `WindowManager.setWindow(frame)` on the arm that
    *reuses* an existing window — ij1 fronts a table's window when it shows into one — so a
    model-side statement writes this field, where the two before it were a widget reacting to
    a Qt event. The field is not a view concern in ij1 and now is not one here either.

    A fresh state rather than the module's singleton, which any earlier test may have written
    to: the claim is about what this port *starts* with, and `set_window` is still the field's
    one writer.
    """
    assert WindowManagerState().front_window is None
    writers = [p.relative_to(SRC).as_posix() for p in sorted(SRC.rglob("*.py"))
               if "_front_window =" in io.open(p, encoding="utf-8").read()]
    assert writers == ["ij1/window_manager.py"]
    # `ui/text_window.changeEvent` reaches it through `WindowManager.set_window`, the public
    # door — and it carries `TextWindow.java:292`'s guard that `PlugInFrame` has not: a window
    # titled `Log` never becomes the front window. `ij1/results_table.show` reaches the same
    # door with no guard at all, which is `ResultsTable.java:1104` exactly: ij1 fronts whatever
    # `getFrame(title)` answered, `Log` included, and the guard lives on the *activation* path
    # rather than on this one.
    callers = [p.relative_to(SRC).as_posix() for p in sorted(SRC.rglob("*.py"))
               if "WindowManager.set_window(" in io.open(p, encoding="utf-8").read()]
    # **`ui/editor.py` is a fourth caller as of
    # [#495](https://github.com/aseeber/PyFiji/issues/495)**, and it reaches the door twice --
    # `create:351` and `display:439`, ij1's own two, both after the window has been given its
    # text. It carries **no** guard: `Editor` has nothing like `TextWindow.java:292`'s `Log`
    # test, so an editor always becomes the front window, which is `ij1/results_table.show`'s
    # case rather than `ui/text_window`'s. Three callers, three different guard readings, and
    # the list is sorted by path so a fifth arrives in place.
    # [#501](https://github.com/aseeber/PyFiji/issues/501), and both write `None`** — which is
    # a use of this field none of the four above has. `WindowManager.java:403` is
    # `setWindow(null)` at the bottom of `removeWindow`, *outside* its `if (index>=0)`, so it
    # fires for a window that never registered as well as for one that did; the two
    # `ImageWindow.close` implementations reach it down `removeWindow`'s image arm, and
    # `ij1/window_manager.remove_window` reaches it down the other one — which is why the
    # third writer below is inside the module itself and does not spell the public name.
    #
    # It came due because `Commands.close` is `getActiveWindow`'s first reader
    # (`Commands.java:81`): a closed `Results` window left in this field would send the next
    # `File ▸ Close` at a window that is already gone.
    #
    # So the field now has **seven** callers under two readings — five that front a window
    # (`ui/plug_in_dialog.py` arrived from #499 while this branch was open) and
    # two that clear it — plus the manager's own line, and the clearing three arrived together
    # because nothing read the field until the row that picks an arm from it.
    # **`ij1/non_blocking_generic_dialog.py` is an eighth caller as of
    # [#536](https://github.com/aseeber/PyFiji/issues/536)**, and it is the **second**
    # model-side one after `ij1/results_table.py` — but it reaches the door for the reason
    # every `ui/` caller does, an *activation*: `NonBlockingGenericDialog.windowActivated:99`.
    # The split this list has been drawing between a model statement and a widget reacting to
    # an event therefore does not survive contact with ij1's own file, because in ij1 that
    # method is a `WindowListener` callback on a `java.awt.Dialog` and the dialog is the
    # model object. `window_activated` takes **no argument** where ij1 takes a `WindowEvent`,
    # and the reason is the other half of the same statement: `:98`'s `toFront()` is guarded
    # by `e.getWindow() instanceof ImageWindow` and `GenericDialog.java:123` registers the
    # dialog as a listener of nothing but itself, so both terms the event would supply feed an
    # arm that cannot fire. An eighth caller with a **third** guard reading: no guard at all,
    # like `ij1/results_table.show`, and one that ij1 wrote a guard for and could not reach.
    # **A ninth as of [#554](https://github.com/aseeber/PyFiji/issues/554)**, and it is the
    # first that is an *override* rather than a new reader: `ui/contrast_adjuster.py`'s
    # `window_activated` calls `super().window_activated()` and then
    # `WindowManager.setWindow(this)` **again**, because `ContrastAdjuster.java:1171,1185`
    # does — `super.windowActivated(e)` at the top and `WindowManager.setWindow(this)` at
    # the bottom, with `setup()` between them. So ij1 writes this field twice on one
    # activation, and the second write is after a method that can change which image is
    # current. The duplicate is transcribed rather than collapsed: it is idempotent today
    # and the statement order is ij1's own answer to a question (*which window is in front
    # after `setup` has re-read the image?*) that a collapsed version would be answering by
    # accident.
    # **A tenth with [#597](https://github.com/aseeber/PyFiji/issues/597)**, and it is the
    # fourth `ui/` window to call it: `Recorder.windowActivated` (`Recorder.java:1025-1027`)
    # is the ONE method that class overrides from `PlugInFrame`, and its whole body is this
    # call. So the new caller is a window whose override exists for no other purpose, which
    # is the clearest instance this list has of what the seam is for -- keeping a non-image
    # window from becoming the current *image* window while it has focus.
    # **An eleventh with [#613](https://github.com/aseeber/PyFiji/issues/613)**, `ij1/ij.py`,
    # and it is the only one on this list that is **not** an activation, an override or a
    # window fronting itself: `IJ.selectWindow:1596` is a *command* telling the manager
    # which window is in front, two statements after `win.toFront()` asked the desktop for
    # the same thing. Every caller above answers a question the toolkit asked; this one asks.
    #
    # It is also the only entry here that was a **declared absence while being buildable**.
    # `select_window`'s docstring named `:1596` as not transcribed because *"`frontWindow`/
    # `frontFrame` are the two fields `window_manager`'s own docstring names as absent, and
    # nothing here reads them"* -- a sentence that was already false when written, since
    # #406 added the field and #501 gave `get_active_window` a reader. Nothing could catch
    # it: the statement sits three lines above a `raise`, so no run ever reached the line
    # that would have falsified it. That is the shape this list should watch for next --
    # not a missing caller, but a caller declared missing inside an arm that never runs.
    # **A twelfth with [#631](https://github.com/aseeber/PyFiji/issues/631)**,
    # `ui/control_panel.py`, and it is the first caller on this list whose window is in **no
    # registry at all**. `TreePanel.window_activated` is `ControlPanel.java:952-954`, the
    # only `WindowManager` call that class makes in 1092 lines, and `setWindow` fills no
    # list -- so this window becomes the front one and `getNonImageTitles()` never answers
    # with it. Every caller above is a window `addWindow` also knows about; this one is the
    # proof that the two halves of `WindowManager` really are separate, and it is why
    # `command-effects.tsv:389` is empty with the row running.
    assert callers == ["ij1/ij.py", "ij1/image_window.py",
                       "ij1/non_blocking_generic_dialog.py",
                       "ij1/results_table.py", "ui/contrast_adjuster.py",
                       "ui/control_panel.py", "ui/editor.py",
                       "ui/image_window.py", "ui/plug_in_dialog.py", "ui/plug_in_frame.py",
                       "ui/recorder.py", "ui/text_window.py"]
    clearing = [p.relative_to(SRC).as_posix() for p in sorted(SRC.rglob("*.py"))
                if "set_window(None)" in io.open(p, encoding="utf-8").read()]
    # **`ij1/ij.py` JOINS THE CLEARING LIST WITH
    # [#612](https://github.com/aseeber/PyFiji/issues/612)**, and it is the first entry
    # here that clears the slot without a window closing. `IJ.selectWindow(int)`'s batch
    # arm is `:1588`'s `WindowManager.setWindow(null)` — ij1 clears the front *window*
    # when it selects an image that has none, because under `setBatchMode(true)` the thing
    # being selected is a row of `Interpreter.imageTable`. Every other member of this list
    # clears the slot on a `dispose`; this one clears it on a **selection**, which is the
    # distinction the list was added to be able to show.
    assert clearing == ["ij1/ij.py", "ij1/image_window.py",
                        "ij1/window_manager.py", "ui/image_window.py"]


# ---------------------------------------------------------------- 8. the two committed cells
@pytest.mark.parametrize("path", OWNED_PATHS)
def test_the_cell_is_invariant_and_threw_on_both_specimens(path):
    cell = EFFECTS[path]
    assert cell["tier"] == "invariant"
    assert cell["outcome"] == cell["outcome_a"] == cell["outcome_b"] == "THREW"
    assert cell["after_a"] == cell["after_b"], "an invariant cell that is not invariant"


def test_the_sequence_rows_whole_observable_is_one_preference_key():
    """`showDialog` returns **true** and the row still fails: `:209` writes the default back
    before `:79` rejects it. The key it writes is the one whose default PyFiji cannot compute."""
    cell = EFFECTS["File > Save As > Image Sequence... "]
    keys = re.findall(r"\+\.([\w.]+)=", cell["after_a"])
    assert keys == ["save." + "sequence.dir"]
    assert stack_writer.DIR_KEY == keys[0]
    assert "Directory not found" in cell["after_a"]


def test_the_text_row_moves_no_preference_and_forks_nowhere():
    cell = EFFECTS["File > Save As > Text..."]
    assert "prefs=" not in cell["after_a"] and "prefs=" not in cell["after_b"]
    fork = {r["paths"]: r for r in cs.read_tsv(cs.WAYFINDER / "macro-fork.tsv")}
    row = fork["File > Save As > Text..."]
    assert row["families"] == "-" and row["sites"] == "-"
    assert row["verdict"] == "refused"


def test_the_fork_reference_names_the_two_statements_around_the_one_that_stops_us():
    """`:189` is not a fork site, because **both arms reach it** — it is the statement that
    stops PyFiji and the statement whose write at `:209` is the whole of the measured cell."""
    fork = {r["paths"]: r for r in cs.read_tsv(cs.WAYFINDER / "macro-fork.tsv")}
    sites = fork["File > Save As > Image Sequence... "]["sites"]
    assert "showDialog:203" in sites and "showDialog:186" in sites
    assert "showDialog:189" not in sites


# ---------------------------------------------- 9. `Text...` runs, and all three arms do — #528

def test_the_text_row_runs_and_reproduces_its_cell_on_both_specimens(app):
    """**#150's landing rule**: the row that refused for four tickets now runs, cell asserted.

    `command-effects.tsv:86` is the **`else`** arm — `IJ.error("Save As Text", …)` and a
    `Macro canceled` — because the reference's front window on both preconditions is an
    `ImageWindow`, which is neither of the two classes `:19` and `:22` test for. Both of
    `after_a` and `after_b` are read, because the two agreeing is what makes this an
    invariant-tier cell.

    `threw=java.lang.RuntimeException: Macro canceled` is `IJ.error`'s abort
    (`IJ.java:843,852-853`), which this port records as a flag rather than a raise —
    `ij1/macro.abort`'s standing divergence, the same one `channel_arranger` and five other
    modules grade their `THREW` cells against.
    """
    cell = EFFECTS["File > Save As > Text..."]
    assert cell["klass"] == "ij.plugin.TextWriter"
    assert cell["outcome"] == "THREW"
    assert "Macro canceled" in cell["after_a"] and "Macro canceled" in cell["after_b"]

    IJ.logs.clear()
    macro.reset_abort()
    assert WindowManagerState().front_window is None
    executer.run("Text...")
    assert IJ.logs == ["<<error>> " + text_writer.ERROR_TITLE + ": "
                       + text_writer.ERROR_MESSAGE]
    assert macro.aborted() is True, "the cell's threw= term"
    macro.reset_abort()

    # And the log line is the cell's own, rendered the way `command-effects.md` renders a
    # newline inside a `log=` term — ` \n `, with the trailing one the reference records.
    rendered = cell["after_a"].split("log=", 1)[1].split("; threw=", 1)[0]
    assert rendered == (text_writer.ERROR_TITLE + ": "
                        + text_writer.ERROR_MESSAGE.replace("\n", r" \n ") + r" \n ")


def test_the_else_is_taken_for_ij1s_reason_as_well_as_for_this_ports(app):
    """The one divergence left, asserted **both ways** so the cell is graded on both premises.

    ij1 reached `:26` with `frame` non-null and of the wrong class; PyFiji reaches it with
    `front_window` `None`, because `ij.gui.ImageWindow` does not write that field here. Same
    statement, two reasons, and nothing in the committed cell can tell them apart — which was
    `ij1/text_writer.py`'s standing ruling for four tickets and is why the `else` was not
    transcribed alone.

    So the row is driven a second time with a front window of the **wrong class**, which is
    ij1's premise exactly: a registered frame that is neither a `TextWindow` nor an `Editor`.
    `ui/plug_in_frame.PlugInFrame` is the nearest thing this port has to an `ImageWindow` in
    the registry — it answers `get_title`/`to_front` and neither `get_text_panel` nor
    `get_text_area`.
    """
    from pyfiji.ij1 import editor as ij1_editor
    from pyfiji.ij1 import text_window
    from pyfiji.ij1.window_manager import WindowManager
    from pyfiji.ui.plug_in_frame import PlugInFrame

    wrong = PlugInFrame("Not a text window")
    try:
        WindowManager.set_window(wrong)
        assert WindowManager.front_window is wrong, "ij1's premise: non-null"
        assert text_window.is_text_window(wrong) is False, ":19"
        assert ij1_editor.is_editor(wrong) is False, ":22"
        IJ.logs.clear()
        macro.reset_abort()
        executer.run("Text...")
        assert IJ.logs == ["<<error>> " + text_writer.ERROR_TITLE + ": "
                           + text_writer.ERROR_MESSAGE]
    finally:
        macro.reset_abort()
        wrong.close()


def test_the_text_window_arm_writes_the_panels_rows_through_a_print_writer(app, tmp_path):
    """`:19-21` — `getTextPanel()` then `TextPanel.saveAs("")`, driven with `path=`.

    `TextPanel.save:986-1004` is the writer: the headings line when there is one, then every
    row with **one** trailing tab stripped, each followed by the platform separator. Both
    halves are asserted against bytes rather than against a line list, because the separator
    is the thing a `open(..., "w")` would silently rewrite.

    The chooser's caption on this arm is `"Save as Text"` (`:1041`), and `SaveDialog.is_macro`
    trims it to the single word `save` — so `path=` is what steers it, which is the key every
    committed cell in this file was driven with.
    """
    from pyfiji.ij1 import text_window
    from pyfiji.ij1.window_manager import WindowManager
    from pyfiji.ui.text_window import TextWindow

    out = tmp_path / "t.txt"
    win = TextWindow("W", "A\tB", ["1\t2", "3\t4\t"], 400, 450)
    try:
        WindowManager.set_window(win)
        assert text_window.is_text_window(win) is True, ":19"
        executer.run_with_options("Text...", "path=" + str(out).replace("\\", "/"))
        sep = os.linesep.encode()
        assert out.read_bytes() == b"A\tB" + sep + b"1\t2" + sep + b"3\t4" + sep, (
            ":988-992 the headings, :994-1001 the rows, and :997-998 strips ONE trailing tab")
        assert win.text_panel.unsaved_lines is False, ":1003"
        assert win.text_panel.get_selection_start() == -1, ":987's resetSelection"
        assert win.text_panel.get_line(1) == "3\t4\t", "the strip is the file's, not the row's"
    finally:
        win.close()


def test_the_csv_suffix_substitutes_every_tab_and_is_live_for_two_statements(app, tmp_path):
    """`:1057` and `:1059`, and `saveAsCSV` is a field between them.

    `String.replaceAll("\\t", ",")` replaces **every** tab rather than the first, on the
    headings line as well as on the rows. And the test is lower case only: `:1057` asks
    `path.endsWith(".csv")` where `ResultsTable.saveAs:1369` asks `.csv` *or* `.CSV`, so the
    same panel written to `T.CSV` is tab-delimited.
    """
    from pyfiji.ij1.window_manager import WindowManager
    from pyfiji.ui.text_window import TextWindow

    win = TextWindow("W", "A\tB\tC", ["1\t2\t3"], 400, 450)
    try:
        WindowManager.set_window(win)
        lower = tmp_path / "t.csv"
        executer.run_with_options("Text...", "path=" + str(lower).replace("\\", "/"))
        sep = os.linesep.encode()
        assert lower.read_bytes() == b"A,B,C" + sep + b"1,2,3" + sep
        assert win.text_panel.save_as_csv is False, ":1059 — live for two statements"

        upper = tmp_path / "T.CSV"
        executer.run_with_options("Text...", "path=" + str(upper).replace("\\", "/"))
        assert upper.read_bytes() == b"A\tB\tC" + sep + b"1\t2\t3" + sep, (
            ":1057 is lower case only, where ResultsTable.saveAs:1369 is not")
    finally:
        win.close()


def test_an_unopenable_path_is_an_error_and_still_answers_true(app, tmp_path):
    """`:1048-1052`'s `catch` wraps the three stream constructors and nothing else.

    `IJ.error("Save As>Text", …)` and **`return true`** (`:1054-1055`) — ij1 reports a failure
    and tells its caller the save succeeded. `save(pw)` and `pw.close()` are *outside* the
    `try` (`:1058`, `:1060`), which is why `text_panel._PrintWriter` is an object of its own:
    folding the stream into `save` would make the two failures one.

    Driven at a directory, which is the one path `FileOutputStream` refuses on every platform.
    """
    from pyfiji.ij1.text_panel import TextPanel

    (tmp_path / "folder.txt").mkdir()
    panel = TextPanel("W")
    panel.set_column_headings("")
    panel.append_line("one")
    IJ.logs.clear()
    assert panel.save_as(str(tmp_path / "folder.txt")) is True, ":1055"
    assert IJ.logs[0].startswith("<<error>> " + text_panel.OPEN_FAILED_TITLE + ": ")
    assert panel.unsaved_lines is True, "save(pw) was never reached, so :1003 did not run"


def test_the_editor_arm_normalises_the_text_areas_line_endings(app, tmp_path):
    """`:22-24` — `Editor.saveAs()`, and `Editor.save:442-470` under it.

    The round trip through a `CharArrayReader` is what rewrites the endings: ij1 reads the
    text area back a line at a time with `BufferedReader.readLine` — which accepts `\\n`,
    `\\r` and `\\r\\n` and keeps none of them — and writes each line with `bw.newLine()`,
    the platform's. So **an editor's text is normalised whatever it held**, and a file with no
    final newline gains one.

    `saveAs` picks the directory from the **title's suffix** (`:1321-1326`) and opens the
    four-argument `SaveDialog`, whose caption `"Save As..."` trims to `save` like the other
    two — so one `path=` steers whichever arm the row lands in.
    """
    from pyfiji.ij1 import editor as ij1_editor
    from pyfiji.ij1.window_manager import WindowManager
    from pyfiji.ui.editor import Editor

    out = tmp_path / "Script.ijm"
    ed = Editor()
    try:
        ed.create("Script.ijm", "alpha\r\nbeta\rgamma")
        WindowManager.set_window(ed)
        assert ij1_editor.is_editor(ed) is True, ":22"
        ij1_editor.set_default_dir(str(tmp_path))
        executer.run_with_options("Text...", "path=" + str(out).replace("\\", "/"))
        sep = os.linesep.encode()
        assert out.read_bytes() == b"alpha" + sep + b"beta" + sep + b"gamma" + sep, (
            ":458-463 — three terminators in, one out, and a final one added")
        assert ed.path == str(out).replace("\\", "/"), ":1333"
        assert ed.changes is False, ":1335"
        assert ed.get_title() == "Script.ijm", ":1336"
    finally:
        ed.close()


def test_the_editors_default_directory_is_chosen_by_the_titles_suffix(app, tmp_path):
    """`:1317-1326`, which is three statements and a static this method writes twice.

    A title with no dot gains `.txt` (`:1317`); `.txt`/`.ijm` route to
    `Menus.getMacrosPath()` and everything else to `getPlugInsPath()` (`:1322-1325`); and a
    remembered directory is **thrown away** when the title ends `.java` and the directory is
    not under `plugins/` (`:1318-1320`), so a plugin cannot be saved next to the last macro
    by accident.

    Asserted through the static rather than through a file, because the static is what the
    *next* editor reads — `ij1/editor.set_default_dir` against `set_default_directory`, two
    writers for one field and one trailing separator between them.
    """
    from pyfiji.ij1 import editor as ij1_editor
    from pyfiji.ij1 import menus
    from pyfiji.ui.editor import Editor
    from pyfiji.ij1 import save_dialog

    seen = []
    ed = Editor()
    try:
        # `ij1/menus.py` has no setter for these two -- `setup_plugins_and_macros_paths`
        # computes them from the launch directory -- so the module globals its three
        # getters read are written directly and `clear_paths()` puts them back. That is
        # the method this suite already uses to model a fresh JVM.
        menus._plugins_path = str(tmp_path / "plugins") + os.sep
        menus._macros_path = str(tmp_path / "macros") + os.sep
        ij1_editor.set_default_dir(None)
        save_dialog.show_listener = lambda title, directory, name: (
            seen.append((title, directory, name)) or None)

        ed.set_window_title("Untitled")
        ed.save_as()
        assert seen[-1][0] == "Save As..." and seen[-1][2] == "Untitled.txt", ":1317"
        assert seen[-1][1] == menus.macros_path(), ":1322-1323"

        ij1_editor.set_default_dir(None)
        ed.set_window_title("My_Plugin.java")
        ed.save_as()
        assert seen[-1][1] == menus.plugins_path(), ":1325"

        # `:1318-1320` — a `.java` title whose remembered directory is not under `plugins/`
        # has that directory dropped, and `:1321` then picks the plugins path.
        ij1_editor.set_default_dir(str(tmp_path / "macros") + os.sep)
        ed.save_as()
        assert seen[-1][1] == menus.plugins_path(), ":1319 nulled it"
        assert len(seen) == 3
    finally:
        save_dialog.show_listener = None
        ij1_editor.set_default_dir(None)
        menus.clear_paths()
        ed.close()


def test_update_class_name_warns_above_the_guard_that_returns(app, capsys):
    """`:1361-1375` — the message box is *above* the two tests that return.

    So a file saved as `Foo.java` with no underscore gets the warning even when nothing is
    renamed, and `:1365`'s guard then returns because the old name does not end `.java`. One
    warning, two guards, in that order.

    `index+13` at `:1373` is `"public class "` spelled as a number twice in one expression,
    and only the **first** occurrence is renamed.
    """
    from pyfiji.ui.editor import Editor, CLASS_DECLARATION

    ed = Editor()
    try:
        ed.create("My_Plugin.java",
                  "public class My_Plugin implements PlugIn {}\n"
                  "// public class My_Plugin again\n")
        capsys.readouterr()
        ed.update_class_name("My_Plugin.java", "Your_Plugin.java")
        assert capsys.readouterr().out == "", "an underscore, so :1362 does not fire"
        text = ed.get_text()
        assert text.startswith(CLASS_DECLARATION + "Your_Plugin implements")
        assert "// public class My_Plugin again" in text, "only the first, :1370"

        ed.update_class_name("Note.txt", "Nounderscore.java")
        # `IJ.showMessage` with no `ImageJ` instance is `IJ.java:817`'s `print(msg)` and
        # writes no log line — `ij1/ij.py`'s own arm, not this method's choice.
        assert "Plugins without an underscore" in capsys.readouterr().out, (
            ":1362-1364, above the guard that returns")
        assert ed.get_text() == text, ":1365 returned — the old name does not end .java"
    finally:
        ed.close()


def test_the_three_captions_are_three_strings_and_one_macro_key():
    """`Save Table`, `Save as Text` and `Save As...` all look up `save`.

    `Macro.trimKey` (`Macro.java:159-168`), which `Macro.getValue:116` calls first, cuts a key
    at its first space and lower-cases it, which `ij1/save_dialog.is_macro`'s docstring
    records — so a macro
    cannot steer one of this row's arms without steering whichever of the three it lands in.
    Derived off `macro.get_value` rather than restated.
    """
    options = "path=/tmp/x.txt save=/tmp/y.txt"
    for caption in (text_panel.SAVE_TABLE_TITLE, text_panel.SAVE_AS_TEXT_TITLE,
                    "Save As..."):
        assert macro.get_value(options, caption, None) == "/tmp/y.txt", caption
    assert macro.get_value(options, "path", None) == "/tmp/x.txt", (
        "and `path` is the second key every SaveDialog tries, SaveDialog.java:63")
