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
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                         # noqa: E402

from pyfiji.ij1 import executer, prefs, stack_writer, text_writer, writer  # noqa: E402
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


#: The one of the two that still refuses. **This file was written for two rows that were
#: alike and they came apart at [#500](https://github.com/aseeber/PyFiji/issues/500)**: the
#: `IJ.getDir("downloads")` arm `Image Sequence... ` stopped on was built, and nothing else
#: on its measured path was missing, so that row runs and `Text...` does not. Every
#: assertion about a refusal is keyed on this rather than on `OURS`, so the ones that are
#: about the *pair* — the labels, the cells, the macro fork — keep both.
REFUSING = {"Text...": text_writer}


# --------------------------------------------------------------- 1. the two rows are answered
def test_both_rows_are_registered_and_each_is_answered_by_its_own_module():
    claimed = executer._register_command_modules()
    for label, module in OURS.items():
        assert claimed[label] == module.__name__
    for label, module in REFUSING.items():
        assert executer.MECHANISM_GAPS[label] == module.NOT_TRANSCRIBED_SENTENCE
    assert "Image Sequence... " not in executer.MECHANISM_GAPS


@pytest.mark.parametrize("label", sorted(REFUSING))
def test_a_click_refuses_rather_than_running(label):
    executer._register_command_modules()
    factory, arg = executer.COMMANDS[label]
    assert factory is executer.NeedsMechanism
    with pytest.raises(NotTranscribed):
        factory().run(arg)
    assert not executer.is_built(factory, label)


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


@pytest.mark.parametrize("label", sorted(REFUSING))
def test_the_class_door_and_the_row_door_say_the_same_sentence(label):
    """`avi_reader._refuse`'s contract — one raiser, so the two cannot drift apart."""
    module = REFUSING[label]
    executer._register_command_modules()
    with pytest.raises(NotTranscribed) as through_the_class:
        module.TextWriter().run("")
    with pytest.raises(NotTranscribed) as through_the_row:
        executer.NeedsMechanism().run(executer.MECHANISM_GAPS[label])
    assert str(through_the_class.value) == str(through_the_row.value)


@pytest.mark.parametrize("label", sorted(REFUSING))
def test_each_refusal_names_exactly_one_declared_mechanism(label):
    """The vocabulary is closed and its patterns are disjoint over live refusals, so a
    sentence matching none makes `--pane mechanism` red and one matching two is ambiguous."""
    sentence = REFUSING[label].NOT_TRANSCRIBED_SENTENCE
    matched = [name for name, pattern in cs.MECHANISM_NAMES if re.search(pattern, sentence)]
    assert len(matched) == 1, matched


def test_the_surviving_row_waits_on_a_name_the_vocabulary_already_had():
    """**Neither row cost a new mechanism name**, which was #333's shape, and the half of
    that still standing is `Text...`. Derived by naming it and asserting it is not new,
    rather than by asserting a count that every future mechanism would have to move."""
    named = {label: [n for n, p in cs.MECHANISM_NAMES
                     if re.search(p, REFUSING[label].NOT_TRANSCRIBED_SENTENCE)][0]
             for label in REFUSING}
    assert named == {"Text...": "a non-image top-level window"}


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
    assert len(matched) == 1, (
        "one name and not two: a dead sentence matching two would still be ambiguous")
    # **And the name it matches moved at
    # [#517](https://github.com/aseeber/PyFiji/issues/517)**, which is the third position this
    # one string has held and the first time it moved because the sentence was *re-written*
    # rather than because the table was. #333 wrote it naming an undeclared mechanism; #507
    # declared that name and the sentence caught up without changing a character; #517 then
    # **built** the statement it led with, so the sentence had to be re-aimed or it would have
    # become a refusal naming a file with nothing missing in it — `ij.io.ImageWriter`'s defect,
    # in the one place no oracle watches. Read off the module rather than spelled, because the
    # point is that the two agree and not what either says.
    assert matched[0] == cs.mechanism_named(stack_writer.NOT_TRANSCRIBED_SENTENCE)
    assert matched[0] in {n for n, _ in cs.MECHANISM_NAMES}
    # And the thing that makes the match harmless, asserted rather than argued: no label
    # carries this string, so `live_refusals` cannot reach it however well the pattern fits.
    assert stack_writer.NOT_TRANSCRIBED_SENTENCE not in cs.live_refusals().values()
    # ~~The live row that *does* carry the name is `File > Save`, one submenu over.~~ —
    # **struck by #517, which is the whole of why the sentence moved**: no row carries that
    # name any longer, because `File > Save` runs. The live rows that carry the name this
    # sentence now matches are `PNG...` and `Jpeg...`, two submenus over, and they are read
    # out of the queue rather than spelled.
    assert "Save" not in executer.MECHANISM_GAPS
    carriers = {label for label, sentence in cs.live_refusals().items()
                if cs.mechanism_named(sentence) == matched[0]}
    assert len(carriers) >= 2 and "Save" not in carriers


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
    assert set(writer.MENU_ROWS) == {"Tiff...", "Raw Data...", "LUT...", "Text Image...",
                                     "BMP...", "PGM...", "FITS..."}
    assert len(writer.MENU_GAPS) == 4 and not set(writer.MENU_ROWS) & set(writer.MENU_GAPS)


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

    **The row still refuses, and the reason is now one statement past each of the two.** `:20`
    is `TextPanel.saveAs` — 68 lines (`TextPanel.java:1010-1077`) ending in a `SaveDialog` and
    a `ResultsTable.save` fork — and `:24` is `Editor.saveAs` (`Editor.java:1315-1344`), which
    is the same file writing reached from the other class. So the row that made this entry's
    mechanism groups stop being a partition is the one label two consecutive window landings
    could not move, and what it is waiting for turns out to be a *writer* rather than a window.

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
    assert callers == ["ij1/image_window.py", "ij1/results_table.py", "ui/editor.py",
                       "ui/image_window.py", "ui/plug_in_dialog.py", "ui/plug_in_frame.py",
                       "ui/text_window.py"]
    clearing = [p.relative_to(SRC).as_posix() for p in sorted(SRC.rglob("*.py"))
                if "set_window(None)" in io.open(p, encoding="utf-8").read()]
    assert clearing == ["ij1/image_window.py", "ij1/window_manager.py",
                        "ui/image_window.py"]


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
