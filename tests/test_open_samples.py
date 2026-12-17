"""`File ▸ Open Samples` — the widest single-class submenu Fiji has, on screen (#47).

Forty-two leaves, thirty of them `IJ_Props.txt`'s own, and **twenty-five of them
refusing by naming a decoder rather than a class** — which is the mechanism this
ticket adds, because for all 36 image rows the ij1 class is `ij.plugin.URLOpener`
and #45's later tickets transcribe it. A row that answered *"ij1 answers this row
with ij.plugin.URLOpener"* would be saying something true about ij1 and useless
about PyFiji.

THE SEPARATORS, WHICH THE TICKET SAID WERE NOT THERE
====================================================

#47 and #45 both assert *"No separators anywhere in this submenu"*, and the
submenu has **three**. The premise came from `docs/wayfinder/command-inventory.tsv`,
which cannot show one: `tools/command_inventory.js` counts separators and then
`continue`s past them, so every submenu's shape is unmeasured in that file by
construction. Two readings said otherwise before this ticket measured it —
`Menus.java:114-116` calls `openSamples.addSeparator()` unconditionally, and
`docs/wayfinder/fiji-vs-imagej1.md` counts this submenu at 32 items in ij1 and 45
in Fiji, where 30 + 1 + 1 and 42 + 3 land exactly.

`docs/wayfinder/open-samples-menu.tsv` is the measurement, one row per
`getItemCount()` index, and it is what every count here comes out of. Three
separators at indices 30, 32 and 39, and **the first of them is ij1's own** while
the other two arrive with Fiji's rows — a distinction no count can make and the
reason the split between `menus.CODE_ROWS` and `menus.FIJI_SUBMENU_ITEMS` is
where it is.

Nothing here needs a sample byte or a network, because nothing here opens an
image: this is the registration half, which is why the survey tool's `--check`
still runs anywhere.
"""
from __future__ import annotations

import pathlib

import fiji_rows
import pytest

from pyfiji.ij1 import executer, menus, prefs
from pyfiji.ij1.shortfall import NotTranscribed

WAYFINDER = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"

SUBMENU = "File > Open Samples"


@pytest.fixture(autouse=True)
def _fiji_rows(app):
    """Fiji's thirteen rows, **built** — a `MainWindow` pointed at the install.

    **This file asserts Fiji's 45 rows, so it needs an install**, and since
    [#236](https://github.com/aseeber/PyFiji/issues/236) it needs a real one rather than a
    replay of the file it asserts against. Until #68 the thirteen were a hand-written table
    inside `ij1/menus.py`; porting `Menus.addMenuBar` deleted it, because every one comes
    from a plugin jar or a `.ijm` in the install, and ADR 0017 §4 makes the bare submenu
    ij1's own thirty-two rather than a shortfall. Five arrive through `install_jar_plugins`,
    one through `fiji_hooks`' class-path sweep and the last seven — two separators and the
    five macros — through `fiji_bridge.install`, all three from inside `MainWindow`.

    So every test in this module is at ADR 0017 §6's third tier and skips, saying why, on a
    machine with no Fiji. That is the price of the rows being real, and `tools/fixture.py`'s
    rule is that it is the right way round: a green tick that measured nothing is worse.

    Autouse because all but three tests here want the full submenu; the ones that assert
    the props loop alone read `menus.props_rows`, which does not go through the tree.
    """
    fiji_rows.needs_install()
    win = fiji_rows.build()
    try:
        yield win
    finally:
        from PySide6.QtCore import QCoreApplication, QEvent
        from PySide6.QtWidgets import QMenu
        from shiboken6 import isValid

        if isValid(win):
            for menu in win.findChildren(QMenu):
                if isValid(menu):
                    menu.setStyle(None)
            win.close()
            win.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def shown():
    """The labels of `File > Open Samples`, in order, separators as `"-"`."""
    return menus.menu_rows(SUBMENU)


def rows(name):
    """One reference TSV as a list of dicts, keyed by its own header."""
    lines = (WAYFINDER / name).read_text(encoding="utf-8").splitlines()
    header = lines[0].split("\t")
    return [dict(zip(header, line.split("\t"), strict=False)) for line in lines[1:]]


def quirk(what):
    for row in rows("open-samples-quirks.tsv"):
        if row["what"] == what:
            return row["result"]
    raise KeyError(what)


def measured():
    """`open-samples-menu.tsv`, every index, separators included."""
    return rows("open-samples-menu.tsv")


def measured_leaves():
    return [r for r in measured() if r["kind"] == "item"]


def refusal(label):
    """What clicking one row says, through the synchronous entry point.

    `executer.run` is `IJ.run`'s body and deliberately lets `NotTranscribed`
    escape, so this is the same path a click takes minus the thread. Asserting the
    *message* and not merely that something raised is the point: two refusals live
    here now and they have to be distinguishable.
    """
    with pytest.raises(NotTranscribed) as excinfo:
        executer.run(label)
    return str(excinfo.value)


# ---------------------------------------------------------------------------
# The shape: 45 items, 42 leaves, 3 separators
# ---------------------------------------------------------------------------

def test_the_submenu_is_the_45_rows_fiji_shows():
    """`docs/wayfinder/open-samples-menu.tsv`, every row, in order, with its kind.

    The thirty come from the vendored `IJ_Props.txt` through `addSubMenu`'s own loop,
    reached by `getMenu("File>Open Samples", true)` at `Menus.java:114` — the same
    route `File ▸ Import` takes at `:118`, and one of the 26 such calls the port makes.

    **The other thirteen were replayed out of this very file until
    [#236](https://github.com/aseeber/PyFiji/issues/236)**, so thirteen of these
    forty-five comparisons were the reference against itself. They are built now, by the
    three mechanisms the fixture above names.
    """
    # A row's label is only its label now: the accelerator is `MenuItem.shortcut`, so
    # there is nothing to strip before comparing against what Fiji renders. `Blobs`'
    # Ctrl+Shift+B is asserted on its own below.
    live, want = fiji_rows.against_the_install(SUBMENU)
    assert live == want
    assert len(measured()) == 45
    assert int(quirk("Open Samples item count")) == 45


def test_the_hollow_placeholder_row_is_gone():
    """Before this ticket the whole submenu was one `(contents)` row.

    **And now there is no such row anywhere in the tree** (#68). The placeholder was
    `submenu_items`' answer for a submenu no table described; `add_menu_bar` builds every
    submenu it creates, so a menu with nothing in it is empty rather than hollow — which
    `File ▸ Open Recent` is, exactly as ij1 leaves it on a fresh install.
    """
    assert "(contents)" not in shown()
    assert not [item for _p, item in menus.menu_bar().leaves()
                if item.label == "(contents)"]


def test_the_forty_five_rows_are_the_inventorys_own_order():
    """The second reference, and an independent one — now including separators.

    `command-inventory.tsv` was written by #43 for a different question, and until
    #65 it *could not* hold a separator: the walk did `if (label === "-") continue`.
    That is the whole reason this test used to compare 42 rows while the submenu has
    45, and why two documents once asserted from this file that `File ▸ Open Samples`
    has no separators at all. The walk emits them now, so the cross-check is against
    all 45 rows and the *shape* is corroborated by a second asset rather than only
    the labels.

    Kept as two assertions rather than one: the 45-row agreement is the new claim,
    and the 42-leaf agreement is the one this test has always made. A regression in
    either says something different.
    """
    prefix = "File > Open Samples > "
    inv = [r for r in rows("command-inventory.tsv")
           if r["path"].startswith(prefix)]
    assert len(inv) == 45
    assert [r["kind"] for r in inv] == [r["kind"] for r in measured()]
    assert [int(r["idx"]) for r in inv] == [int(r["idx"]) for r in measured()]

    inventory = [r["label"] for r in inv if r["kind"] != "separator"]
    assert len(inventory) == 42
    assert [r["label"] for r in measured_leaves()] == inventory
    assert [label for label in shown() if label != "-"] == inventory


def test_the_three_separators_are_at_the_indices_fiji_draws_them():
    """30, 32 and 39 — and the ticket said there were none.

    The positions are the finding, not the count: index 30 is ij1's own
    `openSamples.addSeparator()` (`Menus.java:115`) closing the thirty props rows,
    and 32 and 39 open Fiji's two blocks — the six absolute-URL rows and the five
    `.ijm` macros. So one separator is transcribed — `Menus.java:115` — and two arrive
    with an install's rows, which is a distinction only the source can make.
    """
    at = [int(r["idx"]) for r in measured() if r["kind"] == "separator"]
    assert at == [30, 32, 39]
    assert int(quirk("separators on screen")) == 3
    assert int(quirk("leaves on screen")) == 42
    assert [i for i, row in enumerate(shown()) if row == "-"] == at


def test_ij1s_own_separator_and_cache_row_come_from_the_source_not_the_install():
    """`Menus.java:115-116`, transcribed — so they are cited, not measured.

    Both rows sit between the props loop and an install's, and `add_menu_bar` puts them
    there because that is where ij1's two lines are. **The assertion is now on the build
    rather than on two tables**: with no install the submenu is exactly 32 rows and its
    last two are the separator and `Cache Sample Images `. A measurement cannot tell
    ij1's separator from Fiji's two — only the source can, and this is what says so.
    """
    # **`prefs.reset()` and not only `reset_menu_bar()`**, since #236: the fixture points
    # this process at the install, and a bar rebuilt with that still set is 38 rows rather
    # than 32 — `install_jar_plugins` contributes six of the thirteen. What makes the bare
    # tree bare is having no install, which is the state this asserts.
    prefs.reset()
    menus.reset_menu_bar()
    bare = menus.menu_rows(SUBMENU)
    assert len(bare) == 32
    assert bare[30:] == ["-", "Cache Sample Images "]
    assert fiji_rows.SUBMENUS[SUBMENU][1] == 32, "ij1's own count, off the source"
    # And the thirteen an install adds open with a separator of their own.
    added = fiji_rows.measured(SUBMENU)[32:]
    assert len(added) == 13
    assert added[0][0] == "-"


def test_every_row_with_a_class_is_a_row_that_is_on_screen():
    """The guard on the one duplication this wiring still has.

    `executer.FIJI_SAMPLE_ROWS` keys six class names by label, and those six labels also
    appear in the measurement the install replays — so a typo in either means a class
    nothing renders or a row nothing can open. **The duplication survived #68 while the
    row list did not**, and the asymmetry is the point: a menu row is something an install
    supplies, and a command-table entry is something PyFiji must know because all six rows
    are *built*.
    """
    on_screen = set(shown())
    named = dict(executer.FIJI_SAMPLE_ROWS)
    assert len(named) == 6
    assert set(named) <= on_screen
    # `Cache Sample Images ` is the seventh label with a class and it is ij1's own, from
    # `Menus.java:116` — so it comes off the built command table rather than that dict.
    assert menus.get_commands()["Cache Sample Images "] == \
        'ij.plugin.URLOpener("cache")'
    # And each is the class-and-argument the measurement read off the live menu.
    entries = {r["label"]: r["entry"] for r in measured_leaves()}
    for label, class_name in named.items():
        assert entries[label] == class_name


def test_the_thirty_props_rows_are_the_files_own_and_fiji_moved_none():
    """Index N of the screen is `open<NN>` of the file, for all thirty.

    The measurement emits the props key *positionally* and reads its value in the
    same run, so a row Fiji had moved would show up as a label that does not match
    its own key rather than as a row that quietly could not be found.
    """
    parsed = menus.props_rows("Open Samples")
    assert len(parsed) == 30
    assert int(quirk("open<NN> keys declared")) == 30
    assert int(quirk("first missing open<NN>")) == 31   # where addSubMenu breaks
    for row, (label, _token, _shift, class_name) in zip(measured(), parsed, strict=False):
        assert row["props_value"].startswith(f'"{label}')
        assert class_name and class_name == row["entry"]


def test_the_two_load_bearing_trailing_spaces_survive():
    """`Cache Sample Images ` and `Spirals `, and nothing on this path trims.

    ij1 disambiguates duplicate labels with a trailing space and
    `Menus.getCommands()` is keyed by the exact text, so a tidied label is a
    command that can never be looked up. Read out of the measurement's own
    `trailing` column, because a trailing space in a TSV cell is invisible on
    inspection.
    """
    ends_in_space = [r["label"] for r in measured() if r["trailing"] == "yes"]
    assert ends_in_space == ["Cache Sample Images ", "Spirals "]
    assert int(quirk("labels ending in whitespace")) == 2
    on_screen = shown()
    for label in ends_in_space:
        assert label in on_screen
        assert label.rstrip() not in on_screen
    # And the registered one is keyed by the untrimmed label, or the click that
    # reaches it cannot find it.
    assert "Cache Sample Images " in executer.COMMANDS
    assert "Cache Sample Images" not in executer.COMMANDS


# ---------------------------------------------------------------------------
# Blobs' accelerator — derived, not written down
# ---------------------------------------------------------------------------

def test_blobs_answers_ctrl_shift_b_and_the_bracket_is_gone_from_the_label():
    """`open04="Blobs[B]"` through `parse_plugin_item`, against Fiji's own
    `MenuShortcut`.

    The uppercase `B` is `convertShortcutToCode`'s +200 encoding of Shift — the
    encode is `Menus.java:1587` (`code = KeyEvent.VK_A+c-65 + 200`) and the unpack a
    thousand lines *earlier* at `:542` — so `66` and `usesShiftModifier()` are what
    the live menu reports and what the parser has to produce. Read as a key code and
    a flag rather than as a rendered accelerator string, so this asserts the encoding
    and not AWT's spelling of it.
    """
    blobs = next(r for r in measured() if r["label"] == "Blobs")
    assert (blobs["accel"], blobs["accel_shift"]) == ("66", "yes")
    label, token, shift, class_name = next(
        row for row in menus.props_rows("Open Samples") if row[0] == "Blobs")
    assert (label, token, shift) == ("Blobs", "B", True)
    assert menus.shortcut_code("B") == 66 + 200
    assert class_name == 'ij.plugin.URLOpener("blobs.gif")'
    # And it reaches the tree as the label plus a key code and a shift flag, which is
    # `MenuShortcut(66, true)` and what the UI turns into Ctrl+Shift+B.
    row = next(i for i in menus.find_menu(SUBMENU).items if i.label == "Blobs")
    assert (row.shortcut, row.shift) == (66, True)
    # `Menus.getShortcuts()` keys a shifted accelerator by code+200, `add_item`'s `:422`.
    assert menus.shortcuts()[66 + 200] == "Blobs"


def test_blobs_is_the_only_accelerator_this_submenu_declares():
    """One of 42, measured — so a second one appearing is a finding and not noise."""
    with_accel = [r["label"] for r in measured_leaves() if r["accel"]]
    assert with_accel == ["Blobs"]


# ---------------------------------------------------------------------------
# The two refusals, and why one was not enough
# ---------------------------------------------------------------------------

def test_the_two_refusals_say_different_things():
    """The whole reason this ticket adds a mechanism.

    `NotBuilt` names the ij1 class, which is right for a row whose class PyFiji has
    not transcribed. `NeedsMechanism` names what **PyFiji** lacks, which is the only
    honest message for a row whose ij1 class is `ij.plugin.URLOpener` — a class
    #45's later tickets build.

    **The `NotBuilt` example had to leave this submenu at #50**, and that is the point
    rather than an inconvenience: it read `Bat Cochlea Volume` until #49, then `Fly Brain`
    until #50, and now no row of `File ▸ Open Samples` takes that arm at all. It then read
    `File ▸ Import ▸ Raw...` until [#331](https://github.com/aseeber/PyFiji/issues/331),
    which discharged that whole submenu's invariant tier and left that row refusing by
    mechanism instead — a `NeedsMechanism` message, so the contrast collapsed onto one arm.
    (That row **runs** as of [#510](https://github.com/aseeber/PyFiji/issues/510), which is a
    third reason it could not have stayed here; the mechanism it used to name is deliberately
    not spelt above, because `tools/claim_audit.py` reads a built class named beside the word
    *refusing* as a live claim and this paragraph is history.)
    `test_no_sample_row_keeps_the_class_naming_refusal` records that the arm is empty here.

    **It now reads `Edit ▸ Selection ▸ Rotate...`, and the choice is about how far away its
    ticket is.** `ij.plugin.Selection` backs **24** backlog rows — the largest ticket in
    `command_survey --pane tickets` — so the example is as far from being built as any row in
    the tree, which is the only property this assertion wants of it. A row picked for being
    convenient is what moved this docstring five times.

    **And the `NeedsMechanism` example has left this submenu entirely, at #60.** It read
    `Blobs` — *"PyFiji has no GIF decoder yet"* — until #57 built the sixteen JDK-decoded
    rows, then `Image with Overlay` — *"no TextRoi bounds from font metrics, and Arrow
    geometry"* — until #60 built those. So **both** arms are empty here now and the contrast
    has to be drawn entirely outside the submenu: the **fifth** time this docstring's example
    has had to move, and the reason the surviving assertions name an `Edit > Selection` row.
    """
    # The argument is in the message, because `NotBuilt` names the **command-table entry**
    # (after Batch 11 (`B11-3`) transcribed `ij.plugin.Memory`, only the unshown sample
    # orphans `Bridge (174K)` and `Lena (68K)` remain `NotBuilt` in Fiji's bar).
    assert refusal("Bridge (174K)") == 'ij1 answers this row with ij.plugin.URLOpener("bridge.gif")'
    # The shape the two refusals differ by, asserted on the one still reachable: a
    # `NeedsMechanism` message says what PyFiji lacks and a `NotBuilt` one what Fiji/ij1 uses.
    # A substring test cannot tell them apart — see the mutation note below — so the
    # prefix is what carries the distinction.
    assert not refusal("Bridge (174K)").startswith("PyFiji has no ")
    # ~~And the row this example replaced, from the other side: #331 moved it onto the arm
    # whose *prefix* is the one asserted absent above.~~
    #
    # **That line drove `File ▸ Import ▸ Raw...` and had to go at
    # [#510](https://github.com/aseeber/PyFiji/issues/510), which is the hazard
    # `tests/test_undo.py`'s docstring describes happening a second time**: *"a test that
    # enumerates unbuilt arms is one built arm away from driving the application"*. The row
    # runs now, so `executer.run("Raw...")` reaches `OpenDialog`'s AWT arm with no `path=`
    # in the options — and this module's autouse `_fiji_rows` fixture has built a real
    # `MainWindow`, so `ui/open_dialog.install` has run and a **modal Qt file chooser**
    # opens. The test did not fail; it stopped, and took the suite with it.
    #
    # The claim it made is kept and asked of the registry instead, which is where it could
    # be answered without a click all along: the row is no longer a `NeedsMechanism` entry
    # at all.
    assert executer.COMMANDS["Raw..."][0] is not executer.NeedsMechanism
    assert "Raw..." not in executer.MECHANISM_GAPS


#: The mechanisms rows still wait on — **none, and #60 is the ticket where it emptied.**
#:
#: Held here rather than read off `executer.OPEN_SAMPLES_GAPS` because the point is to
#: disagree with it when it drifts: `test_no_row_of_45s_scope_is_out_of_it_any_more`
#: compares the two, so a row moving between the registries fails against a table written
#: down independently rather than against itself. An empty table still does that job — it
#: is the claim that the registry is empty too, made from the other side.
#:
#: The keys emptied one ticket at a time, and every deletion is a hand-off that fired:
#: #52 the five `CompositeImage` rows and RGB48, #54 the ROI decoder, #55 both DICOM-named
#: rows (only one of which was a DICOM — #51), #57 all sixteen JDK-decoded rows with the
#: JPEG, GIF and PNG keys, and **#60 the last key of all** — `TextRoi bounds from font
#: metrics`, over `Image with Overlay` and `HeLa Cells (48-bit RGB)`.
DECODERS: dict[str, list[str]] = {
    # **No DICOM key and no pixel-value-calibration key, and #55 is why.** There was one
    # DICOM row and not two (#51 — `ct.dcm.zip` holds a big-endian TIFF), and both are now
    # built: `Cardio (RGB DICOM)` through `ij1/dicom.py`, and `CT (16-bit DICOM)` through
    # two fields of `FileOpener.setCalibration` plus a one-slice stack's derived label.
    # **No "CompositeImage" key any more, and #52 is why.** It is built, and the five rows
    # that used to be here open. `HeLa Cells (48-bit RGB)` was the sixth and no longer
    # names RGB48 either — that read is built too — so it appears once, below, rather than
    # being the row counted twice.
    #
    # **No "TextRoi bounds from font metrics" key, and #60 is why.** It was never a ROI
    # decoder — that was built at #54 — but the bounds Fiji recomputes *after* decoding:
    # `TextRoi.updateBounds` re-measures through `g.getFontMetrics` and `Arrow.getBounds`
    # returns a stroked envelope. Both are built, so both rows open.
}


def test_the_mechanism_refusals_message_shape_still_holds_where_it_is_reachable():
    """What the per-row parametrisation over `DECODERS` used to assert, kept unskippable.

    This was `test_each_out_of_scope_row_names_the_mechanism_it_waits_on`, one case per
    (mechanism, row). #60 emptied `DECODERS`, and an empty parametrisation **skips** — which
    `tests/conftest.py`'s own rule calls a green tick over a measurement nobody made. So the
    claim is restated over the class rather than over rows that no longer exist.

    **The shape is what matters, and a mutation is why.** Replacing `NeedsMechanism`'s
    message with `NotBuilt`'s left every one of the 26 old cases passing, because
    *"ij1 answers this row with GIF decoder"* contains `GIF decoder` too. A substring test
    cannot tell the two refusals apart, and telling them apart is the entire point of the
    ticket that added the second one — so what is asserted is the **prefix and suffix**,
    driven through the class directly since no menu row reaches it any more.
    """
    with pytest.raises(NotTranscribed) as caught:
        executer.NeedsMechanism().run("a mechanism nobody has built")
    message = str(caught.value)
    assert message == "PyFiji has no a mechanism nobody has built yet"
    assert message.startswith("PyFiji has no ") and message.endswith(" yet")
    assert "ij1 answers this row with" not in message
    # And the other class still says the other thing, which is the half a substring test
    # could not see.
    with pytest.raises(NotTranscribed) as caught:
        executer.NotBuilt().run("ij.plugin.Whatever")
    assert str(caught.value) == "ij1 answers this row with ij.plugin.Whatever"


def test_no_row_of_45s_scope_is_out_of_it_any_more():
    """The count, as a set — so a row drifting into a refusal fails here rather than
    silently changing what the submenu claims.

    **Twenty-five, then twenty, then eighteen, then two, now none**: #52 opened five and
    took `HeLa Cells (48-bit RGB)` from two reasons to one; #55 opened both DICOM-named
    rows; #57 opened the sixteen the JDK decodes; #60 opened the last two. #45's submenu is
    finished.

    Equality between two empty sets is worth little on its own, so the registration count
    is asserted beside it: that is what would catch a row losing its *registration* rather
    than losing its refusal, which is the failure an all-empty comparison cannot see.

    **Scoped to this submenu's rows, which it was not until
    [#85](https://github.com/aseeber/PyFiji/issues/85).** The comparison used to run over
    the whole of `executer.COMMANDS`, and that was equal to #45's set only by
    coincidence — `NeedsMechanism` answered no row anywhere else. #85 registered
    `Find Maxima...` to it, so the unscoped version failed on a row in another menu
    entirely, which is not what this test is about. Narrowing it to `measured_leaves()`
    makes the assertion say what its own docstring says.

    The scoping is still load-bearing and the row that forced it is not: #106 wired
    `Find Maxima...` and it refuses nothing today. Which rows `NeedsMechanism` answers now
    is `executer.MECHANISM_GAPS`, and this docstring deliberately does not restate it —
    the restatement it used to carry is one of the five
    [#124](https://github.com/aseeber/PyFiji/issues/124) found on its first run.

    **Scoped to the image rows since [#236](https://github.com/aseeber/PyFiji/issues/236)**,
    and the narrowing is a correction rather than a weakening. `measured_leaves()` is 42
    rows, 37 image rows and the five `.ijm` macros, and the macros *do* answer with
    `NeedsMechanism` — it names the interpreter PyFiji has not got. They read as silent
    only while `fiji_rows.install` replayed them, because nothing re-ran
    `register_menu_rows` after a replay; a `MainWindow` calls it after `fiji_bridge.install`
    and the five have been registered ever since #71. So the empty set this test is about is
    the image rows', and the macros are asserted positively below."""
    refusing = {l for ls in DECODERS.values() for l in ls}
    here = {r["label"] for r in measured_leaves()} - set(MACRO_ROWS)
    named = {label for label, (factory, _arg) in executer.COMMANDS.items()
             if factory is executer.NeedsMechanism and label in here}
    assert named == refusing == set()
    assert len(here & set(executer.COMMANDS)) == 37


def test_no_sample_row_keeps_the_class_naming_refusal():
    """**It was twelve, then eleven, then ten, and now none — three designed hand-offs.**

    #47 wrote this over the eleven rows #45 builds *plus* `Cache Sample Images `, saying
    the class-naming refusal *"stops being truthful the moment #48 lands, which is what
    makes this the assertion that notices"*. #48 landed and it failed on exactly that row.
    #49 built `Bat Cochlea Volume` and it failed again, on exactly that one. #50 built the
    remaining ten and it failed a third time, on all ten at once. Every hand-off fired.

    So the assertion inverts, and what it now says is the end of #45: **neither refusal
    answers any row of this submenu.** All thirty-seven open something. (Twelve and
    twenty-five until #52, then seventeen and twenty, then nineteen and eighteen after #55,
    then thirty-five and two after #57; #60's last two are the seventh hand-off this
    assertion has caught, and the one that empties the other arm as well.)

    The arm itself is deliberately still in `_register_builtins`' loop, because that loop
    is what makes this checkable: a row Fiji adds tomorrow lands in `NotBuilt` and fails
    here rather than opening nothing quietly. `tests/test_open_samples_rows.py` asserts the
    partition from the other side, over the two sets rather than over the outcome.
    """
    from pyfiji.ij1.url_opener import URLOpener

    rows = {r["label"] for r in measured_leaves()} & set(executer.COMMANDS)
    by_factory = {}
    for label in rows:
        by_factory.setdefault(executer.COMMANDS[label][0], []).append(label)
    assert executer.NotBuilt not in by_factory, by_factory.get(executer.NotBuilt)
    # **`NeedsMechanism` answers the five macros and nothing else here** (#236). It used to
    # answer nothing at all, which was the replay's doing: those five carry a `script:`
    # entry rather than a class, so what they need is an interpreter and the refusal says
    # so. A row of #45's own scope landing here is still the failure this line is for.
    assert sorted(by_factory.get(executer.NeedsMechanism, [])) == sorted(MACRO_ROWS)
    assert len(by_factory[URLOpener]) == 37
    # And every one of the thirty-seven carries the argument ij1's command table holds,
    # which is what #48's row and #49's row each established one at a time.
    assert executer.COMMANDS["Cache Sample Images "] == (URLOpener, "cache")
    assert executer.COMMANDS["Bat Cochlea Volume"] == (URLOpener,
                                                      "bat-cochlea-volume.zip")


def test_every_leaf_is_registered_and_the_37_image_rows_open():
    """**42 of the 42 leaves answer a click**, and since #60 all 37 image rows open.

    It was *"37 of the 42"* until [#236](https://github.com/aseeber/PyFiji/issues/236), and
    the five it left out were the macros — silent under the replay, registered against a
    macro interpreter by the real build. So the claim gets stronger rather than moving: no
    leaf of this submenu is unregistered.
    """
    registered = [r["label"] for r in measured_leaves()
                  if r["label"] in executer.COMMANDS]
    assert len(registered) == 42
    images = [r for r in measured_leaves() if r["label"] not in MACRO_ROWS]
    assert len(images) == 37
    assert all(r["entry"].startswith("ij.plugin.URLOpener(") for r in images)


# ---------------------------------------------------------------------------
# The five macro rows
# ---------------------------------------------------------------------------

MACRO_ROWS = ["Adelsons Squares", "Comparing Lengths", "Spirals ",
              "Straight Lines", "Striped Circles"]


def test_pyfijis_own_menu_puts_45_actions_there_all_enabled(_fiji_rows):
    """The one assertion in this file that walks **PyFiji's** QMenu rather than the
    table behind it.

    Everything above reads `menus.submenu_items`, which returns strings. Two of #47's
    criteria are about what a Qt action *is* rather than what a string says — the
    rows are "labelled, **enabled** and silent", and `Blobs` "answers Ctrl+Shift+B" —
    and neither is checkable one level down. So this builds the real window.

    **The `isEnabled` half is unfalsifiable today and is here anyway**, which is
    CONTEXT.md's fifteenth caution turned around: nothing in `ui/` disables a menu
    action, so every row is enabled by construction and this cannot fail until
    something can disable one. It earns its place on the other half — that all 45
    rows reach the screen as actions with the right text and the accelerator arrives
    as a real `QKeySequence` rather than as the literal `^^B` a missing parse would
    leave behind.

    **It takes the fixture's window rather than building a second one**, and that is a
    finding of [#236](https://github.com/aseeber/PyFiji/issues/236) rather than tidiness.
    `MainWindow._build_menus` asks `menus.menu_bar()`, which returns the bar it already
    built, and then calls `fiji_bridge.install` — which **appends unconditionally**. So a
    second window in one process without an intervening `reset_menu_bar` draws the bridge's
    seven `File ▸ Open Samples` rows twice, and this test met it as 51 kinds against 45. Not
    reachable in the product, which builds one window; reachable in a pytest process, which
    is the same *"a JVM gets a fresh set of statics per launch and this does not"* that
    `conftest._fresh_menu_bar` exists for. `fiji_rows.build` resets the bar first, so every
    window it makes is clean.
    """
    win = _fiji_rows
    file_menu = next(a.menu() for a in win.menubar.actions() if a.text() == "File")
    submenu = next(a.menu() for a in file_menu.actions()
                   if a.text().replace("&", "") == "Open Samples")

    kinds, labels, accels = [], [], {}
    for act in submenu.actions():
        if act.isSeparator():
            kinds.append("separator")
            continue
        kinds.append("item")
        label = act.text().split("\t")[0].replace("&", "")
        labels.append(label)
        assert act.isEnabled(), label
        if act.shortcut().toString():
            accels[label] = act.shortcut().toString()

    assert kinds == [r["kind"] for r in measured()]
    assert labels == [r["label"] for r in measured_leaves()]
    assert accels == {"Blobs": "Ctrl+Shift+B"}


def test_the_five_macro_rows_are_labelled_enabled_and_name_the_interpreter_they_need():
    """Not as `File ▸ Import`'s forty-one Fiji rows are — and the difference is the entry.

    Import's forty-one have **no command-table entry at all**, so nothing names a
    class for them. These five *do* have one, and it names a **macro file**:
    `script:File/Open_Samples/Spirals_.ijm`. So what ij1 says about them is not a class,
    which is also why #43's inventory recorded them as `origin=NOT_LOADED` — and it is
    exactly what `executer.script_gap` reads to name the *interpreter* instead.

    **This test read `label not in executer.COMMANDS` until
    [#236](https://github.com/aseeber/PyFiji/issues/236), and its name said "registered
    against nothing".** Both were true of `fiji_rows.install`'s replay and neither was ever
    true of the product: `MainWindow` calls `register_menu_rows()` after
    `fiji_bridge.install`, so these five have answered with a named refusal since #71
    landed. A replay that stops one statement short of what the application does is a
    replay that can make a test assert the absence of a feature that shipped.

    The `enabled` column read here is **Fiji's**, out of the measurement. PyFiji's own
    actions are asserted enabled in
    `test_pyfijis_own_menu_puts_45_actions_there_all_enabled`.
    """
    tail = measured()[-5:]
    assert [r["label"] for r in tail] == MACRO_ROWS
    for row in tail:
        assert row["enabled"] == "yes"
        assert row["entry"].startswith("script:File/Open_Samples/")
        assert row["entry"].endswith(".ijm")
        factory, arg = executer.COMMANDS[row["label"]]
        assert factory is executer.NeedsMechanism
        assert arg == executer.script_gap(row["entry"][len("script:"):])
        assert arg.startswith("macro interpreter for File/Open_Samples/")
    # And they are on screen, which is the half that is not an absence.
    assert shown()[-5:] == MACRO_ROWS


def test_a_silent_row_is_a_click_that_does_nothing_rather_than_a_traceback():
    """`Executer.run` returns None for a label with no entry, as ij1's does.

    Worth an assertion rather than an assumption: a hand-written menu with rows no
    command backs is the reason that branch exists.

    **The five macro rows used to be its specimen and no longer are** (#236) — they carry a
    `script:` entry, so with the window built rather than replayed they raise a named
    refusal instead. The branch is unchanged and this asserts it with a label the menu has
    never held, which is the only specimen left that cannot silently acquire an entry.
    """
    assert executer.run("no row draws this label") is None
    assert "no row draws this label" not in executer.COMMANDS


# ---------------------------------------------------------------------------
# What #48 will need, measured while a Fiji was up
# ---------------------------------------------------------------------------

def test_the_images_location_preference_is_the_one_ij1_ships():
    """`IJ_Props.txt:437`, read out of the running Fiji rather than off the page.

    #48 builds `imageURL` on top of this and its criterion is that the preference
    is read and not hard-coded; recording the value now is what lets that ticket
    check its own arithmetic without a launch of its own.
    """
    assert quirk("images.location") == "http://imagej.net/images/"


def test_the_imagej_directory_ends_in_a_separator_on_the_teams_own_fiji():
    """The shape of `IJ.getDirectory("imagej")`, which is all that can be committed.

    The value is the team's install path and the redaction sweep rejects it, so the
    measurement records only that it ends in a separator — which is the property
    `openCachedImage`'s `ijDir + "samples"` concatenation rests on and the one #46
    reproduced from `Prefs.java:389`.
    """
    assert quirk('IJ.getDirectory("imagej")') == "ends with separator: yes"
