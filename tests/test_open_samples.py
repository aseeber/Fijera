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

import pytest

from pyfiji.ij1 import executer, menus
from pyfiji.ij1.image_converter import NotTranscribed

WAYFINDER = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"

SUBMENU = "Open Samples>"


def rows(name):
    """One reference TSV as a list of dicts, keyed by its own header."""
    lines = (WAYFINDER / name).read_text(encoding="utf-8").splitlines()
    header = lines[0].split("\t")
    return [dict(zip(header, line.split("\t"))) for line in lines[1:]]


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

    The thirty come from `IJ_PROPS` through `addSubMenu`'s own loop, reached by
    `getMenu("File>Open Samples", true)` at `Menus.java:114` — the same route
    `File ▸ Import` takes at `:118` and the reason both are in `CODE_SUBMENUS`
    with a comment rather than an `addSubMenu` call anywhere near the File menu.
    """
    want = []
    for row in measured():
        want.append("-" if row["kind"] == "separator" else row["label"])
    # `row_command` strips this module's own `^^B` notation back off, which is what
    # ij1 does before keying its command table (`Menus.java:526-536`) — so the
    # comparison is against the label Fiji renders and the accelerator is asserted
    # on its own below.
    assert [menus.row_command(row) for row in menus.submenu_items(SUBMENU)] == want
    assert len(want) == 45
    assert int(quirk("Open Samples item count")) == 45


def test_the_hollow_placeholder_row_is_gone():
    """Before this ticket the whole submenu was one `(contents)` row.

    Asserted against the constant the survey tool uses to tell a placeholder from
    an invented label, so this fails if the wiring is reverted or if the submenu
    stops reaching `CODE_SUBMENUS` for any reason.
    """
    assert "(contents)" not in menus.submenu_items(SUBMENU)
    assert SUBMENU in menus.CODE_SUBMENUS


def test_the_forty_two_leaves_are_the_inventorys_own_order():
    """The second reference, and an independent one.

    `command-inventory.tsv` was written by #43 for a different question and holds
    all 42 leaves of this submenu; it *cannot* hold a separator. So agreement here
    checks the labels and their order against an asset that knows nothing about
    this ticket, and the count is 42 rather than 45 for a reason that is now
    understood rather than assumed.
    """
    prefix = "File > Open Samples > "
    inventory = [r["label"] for r in rows("command-inventory.tsv")
                 if r["path"].startswith(prefix)]
    assert len(inventory) == 42
    assert [r["label"] for r in measured_leaves()] == inventory
    # A shown row carries its accelerator in this module's own notation, so
    # `Blobs` reaches the screen as `Blobs ^^B`; `row_command` is the converse ij1
    # applies before keying its command table.
    shown = [menus.row_command(row) for row in menus.submenu_items(SUBMENU)
             if row != "-"]
    assert shown == inventory


def test_the_three_separators_are_at_the_indices_fiji_draws_them():
    """30, 32 and 39 — and the ticket said there were none.

    The positions are the finding, not the count: index 30 is ij1's own
    `openSamples.addSeparator()` (`Menus.java:115`) closing the thirty props rows,
    and 32 and 39 open Fiji's two blocks — the six absolute-URL rows and the five
    `.ijm` macros. So one separator is transcribable and two are measured, which is
    exactly the split between `menus.CODE_ROWS` and `menus.FIJI_SUBMENU_ITEMS`.
    """
    at = [int(r["idx"]) for r in measured() if r["kind"] == "separator"]
    assert at == [30, 32, 39]
    assert int(quirk("separators on screen")) == 3
    assert int(quirk("leaves on screen")) == 42
    shown = menus.submenu_items(SUBMENU)
    assert [i for i, row in enumerate(shown) if row == "-"] == at


def test_ij1s_own_separator_and_cache_row_are_not_filed_under_fijis():
    """`Menus.java:115-116`, transcribed — so they are cited, not measured.

    Both rows sit between the props loop and Fiji's blocks, which is where
    `submenu_items` already inserts `CODE_ROWS`. Filing them under
    `FIJI_SUBMENU_ITEMS` would have put two rows of stock ij1 in a table whose
    docstring says every entry is Fiji's, and the measurement cannot tell them
    apart — only the source can.
    """
    assert menus.CODE_ROWS[SUBMENU] == ["-", "Cache Sample Images "]
    assert "Cache Sample Images " not in menus.FIJI_SUBMENU_ITEMS[SUBMENU]
    assert menus.FIJI_SUBMENU_ITEMS[SUBMENU][0] == "-"
    assert len(menus.FIJI_SUBMENU_ITEMS[SUBMENU]) == 13


def test_every_row_with_a_class_is_a_row_that_is_on_screen():
    """The guard on the one duplication this wiring has.

    `FIJI_SUBMENU_COMMANDS` and `CODE_ROW_COMMANDS` key their class names by label, so
    the seven labels appear twice — once in the table that puts a row on screen and once
    in the table that says what would answer it. The alternative was widening every
    entry of `FIJI_SUBMENU_ITEMS` for one submenu's sake, so the duplication is
    deliberate and this is what stops the two halves drifting: a typo in either table
    means a class nothing renders or a row nothing can refuse.
    """
    shown = {menus.row_command(row) for row in menus.submenu_items(SUBMENU)}
    named = menus.extra_commands(SUBMENU)
    assert len(named) == 7
    assert set(named) <= shown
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
    for row, (label, _token, _shift, class_name) in zip(measured(), parsed):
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
    shown = menus.submenu_items(SUBMENU)
    for label in ends_in_space:
        assert label in shown
        assert label.rstrip() not in shown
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
    # And it reaches the screen as this module's own `^^B`, which is what the UI
    # turns into Ctrl+Shift+B.
    assert "Blobs ^^B" in menus.submenu_items(SUBMENU)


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
    until #50, and now no row of `File ▸ Open Samples` takes that arm at all. So the
    contrast is drawn against `File ▸ Import ▸ Raw...`, which is a genuine unbuilt class,
    and `test_no_sample_row_keeps_the_class_naming_refusal` records that the arm is empty
    here.

    **And the `NeedsMechanism` example had to move too, at #57.** It read `Blobs` — *"PyFiji
    has no GIF decoder yet"* — until that ticket built the sixteen JDK-decoded rows, which
    is every remaining gap whose reason really was a decoder. What is left names an AWT
    surface, which is exactly why #58 renamed the class: *mechanism* was always the true
    word and *decoder* had become the false one.
    """
    assert refusal("Raw...") == "ij1 answers this row with ij.plugin.Raw"
    assert refusal("Image with Overlay") == (
        "PyFiji has no TextRoi bounds from font metrics, and Arrow geometry yet")
    assert "URLOpener" not in refusal("Image with Overlay")
    assert "decoder" not in refusal("Image with Overlay")


#: The mechanisms rows still wait on — **one, over two rows, and no longer a decoder.**
#:
#: Held here rather than read off `executer.OPEN_SAMPLES_GAPS` because the point is to
#: disagree with it when it drifts: `test_the_two_are_exactly_the_rows_out_of_45s_scope`
#: compares the two, so a row moving between the registries fails against a table written
#: down independently rather than against itself.
#:
#: The keys have emptied one ticket at a time, and every deletion is a hand-off that fired:
#: #52 the five `CompositeImage` rows and RGB48, #54 the ROI decoder, #55 both DICOM-named
#: rows (only one of which was a DICOM — #51), and **#57 all sixteen JDK-decoded rows**, the
#: JPEG, GIF and PNG keys with them.
DECODERS = {
    # **No DICOM key and no pixel-value-calibration key, and #55 is why.** There was one
    # DICOM row and not two (#51 — `ct.dcm.zip` holds a big-endian TIFF), and both are now
    # built: `Cardio (RGB DICOM)` through `ij1/dicom.py`, and `CT (16-bit DICOM)` through
    # two fields of `FileOpener.setCalibration` plus a one-slice stack's derived label.
    # **No "CompositeImage" key any more, and #52 is why.** It is built, and the five rows
    # that used to be here open. `HeLa Cells (48-bit RGB)` was the sixth and no longer
    # names RGB48 either — that read is built too — so it appears once, below, rather than
    # being the row counted twice.
    #
    # Not "ROI decoder" — that is built (#54). Both rows wait one level up, on the
    # bounds Fiji recomputes *after* decoding: `TextRoi.updateBounds` re-measures
    # through `g.getFontMetrics`, and `HeLa Cells`' single overlay ROI is one of those
    # despite the cell's `0:` reading as a rectangle.
    "TextRoi bounds from font metrics": [
        "Image with Overlay", "HeLa Cells (48-bit RGB)"],
}


@pytest.mark.parametrize("needs,label",
                         [(n, l) for n, ls in DECODERS.items() for l in ls])
def test_each_out_of_scope_row_names_the_mechanism_it_waits_on(needs, label):
    """Per row, and not in aggregate — two assertions over two rows.

    **There is no longer a row counted twice.** `HeLa Cells (48-bit RGB)` was, needing
    `CompositeImage` *and* the ROI decoder; #52 built the first and #54 the second, so what
    is left is one reason (the AWT font metrics) and one entry.

    **Two since #57**, which built all sixteen JDK-decoded rows at once — 11 JPEG, 4 GIF and
    1 PNG. It was 25 when #47 coined the class, 20 after #52 and 18 after #55.

    **The shape is asserted as well as the name, and a mutation is why.** Replacing
    `NeedsMechanism`'s message with `NotBuilt`'s left every one of these 26 passing,
    because *"ij1 answers this row with GIF decoder"* contains `GIF decoder` too. A
    substring test cannot tell the two refusals apart, and telling them apart is the
    entire point of the ticket that added the second one.
    """
    message = refusal(label)
    assert needs in message
    assert message.startswith("PyFiji has no ") and message.endswith(" yet")
    assert "ij1 answers this row with" not in message


def test_the_two_are_exactly_the_rows_out_of_45s_scope():
    """The count, as a set — so a row drifting between the two refusals fails here
    rather than silently changing what the submenu claims.

    **Twenty-five, then twenty, then eighteen, now two**: #52 opened five and took
    `HeLa Cells (48-bit RGB)` from two reasons to one; #55 opened both DICOM-named rows;
    #57 opened the sixteen the JDK decodes. #45's submenu is finished except for the AWT
    font metrics #60 measures."""
    refusing = {l for ls in DECODERS.values() for l in ls}
    assert len(refusing) == 2
    named = {label for label, (factory, _arg) in executer.COMMANDS.items()
             if factory is executer.NeedsMechanism}
    assert named == refusing


def test_no_sample_row_keeps_the_class_naming_refusal():
    """**It was twelve, then eleven, then ten, and now none — three designed hand-offs.**

    #47 wrote this over the eleven rows #45 builds *plus* `Cache Sample Images `, saying
    the class-naming refusal *"stops being truthful the moment #48 lands, which is what
    makes this the assertion that notices"*. #48 landed and it failed on exactly that row.
    #49 built `Bat Cochlea Volume` and it failed again, on exactly that one. #50 built the
    remaining ten and it failed a third time, on all ten at once. Every hand-off fired.

    So the assertion inverts, and what it now says is the end of #45: **`NotBuilt` answers
    no row of this submenu.** Thirty-five open something and two name a mechanism PyFiji has
    not got, which is a truthful message that stays truthful — it describes PyFiji's own gap
    rather than a class that is now transcribed. (Twelve and twenty-five until #52, then
    seventeen and twenty, then nineteen and eighteen after #55; #57's sixteen are the sixth
    hand-off this assertion has caught.)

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
    assert len(by_factory[URLOpener]) == 35
    assert len(by_factory[executer.NeedsMechanism]) == 2
    # And every one of the thirty-five carries the argument ij1's command table holds, which
    # is what #48's row and #49's row each established one at a time.
    assert executer.COMMANDS["Cache Sample Images "] == (URLOpener, "cache")
    assert executer.COMMANDS["Bat Cochlea Volume"] == (URLOpener,
                                                      "bat-cochlea-volume.zip")


def test_every_image_row_is_registered_and_none_is_silent():
    """37 of the 42 leaves answer a click: 2 by mechanism, 35 by class or argument."""
    registered = [r["label"] for r in measured_leaves()
                  if r["label"] in executer.COMMANDS]
    assert len(registered) == 37
    assert all(r["entry"].startswith("ij.plugin.URLOpener(") for r in measured_leaves()
               if r["label"] in registered)


# ---------------------------------------------------------------------------
# The five macro rows
# ---------------------------------------------------------------------------

MACRO_ROWS = ["Adelsons Squares", "Comparing Lengths", "Spirals ",
              "Straight Lines", "Striped Circles"]


def test_pyfijis_own_menu_puts_45_actions_there_all_enabled(app):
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
    """
    from pyfiji.ui.main_window import MainWindow

    win = MainWindow()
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


def test_the_five_macro_rows_are_labelled_enabled_and_registered_against_nothing():
    """As `File ▸ Import`'s forty-one Fiji rows already are — but for a different
    reason, which is worth keeping straight.

    Import's forty-one have **no command-table entry at all**, so nothing names a
    class for them. These five *do* have one, and it names a **macro file**:
    `script:File/Open_Samples/Spirals_.ijm`. So they are unrefusable not because ij1
    is silent about them but because what ij1 says is not a class — which is also
    why #43's inventory recorded them as `origin=NOT_LOADED`.

    The `enabled` column read here is **Fiji's**, out of the measurement. PyFiji's own
    actions are asserted enabled in
    `test_pyfijis_own_menu_puts_45_actions_there_all_enabled`, which is the only test
    in this file that builds a window.
    """
    tail = measured()[-5:]
    assert [r["label"] for r in tail] == MACRO_ROWS
    for row in tail:
        assert row["enabled"] == "yes"
        assert row["entry"].startswith("script:File/Open_Samples/")
        assert row["entry"].endswith(".ijm")
        assert row["label"] not in executer.COMMANDS
    # And they are on screen, which is the half that is not an absence.
    shown = menus.submenu_items(SUBMENU)
    assert shown[-5:] == MACRO_ROWS


def test_a_silent_row_is_a_click_that_does_nothing_rather_than_a_traceback():
    """`Executer.run` returns None for a label with no entry, as ij1's does.

    Worth an assertion rather than an assumption: a hand-written menu with rows no
    command backs is the reason that branch exists, and five more of them just
    arrived.
    """
    for label in MACRO_ROWS:
        assert executer.run(label) is None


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
