"""TRANSCRIPTION — ij/gui/RoiDefaultsDialog.java, the whole class and neither of its two rows.

81 lines, **one argument and two rows** — the label is on the menu bar at
`Edit ▸ Options ▸ Roi Defaults...` and on the ROI popup at `<roipopup> ▸ Roi Defaults...`,
where `ImageCanvas.addRoiPopupMenu` passes a `null` action command so the popup row sends
the label itself (`docs/wayfinder/roi-popup.md` §1). One `MENU_GAPS` entry therefore answers
both, and [#302](https://github.com/aseeber/PyFiji/issues/302) costs the mechanism vocabulary
nothing:

    row                                 stops at                mechanism, and who declared it
    Edit > Options > Roi Defaults...    :32 gd.showDialog()      GridBagLayout's column-growth
    <roipopup> > Roi Defaults...        :32 gd.showDialog()          pass                (#324)

It is that name's **second** entry in the mechanism queue, beside
`Process ▸ FFT ▸ FFT Options...` (#324) — and the **fourth** dialog `arrange_grid` refuses,
after `Image ▸ Overlay ▸ Add Selection...` (#288, on a row the survey counts as running),
that one, and `Edit ▸ Options ▸ Plots...` (#325). Two different numbers, and the gap between
them is the queue's unit: `Plots...` is filed under the widget it waits on
(`GenericDialog.addCheckboxGroup`) and reaches the same layout two statements later, which
#325 measured and this row confirms from a third dialog. No Fiji was launched and no
reference was built: `command-effects.tsv`, `docs/wayfinder/empty-cells.tsv`'s ruling and
`macro-fork.tsv`'s row already held everything either row needed.

THE FINDING: THE REFUSAL SURVIVES BY ONE PIXEL ON THE FONT PYFIJI ACTUALLY DRAWS
===============================================================================
`generic_dialog.arrange_grid` refuses this dialog under all three measurers, and the margin
is not the same order of magnitude as the two rows before it. The spanning cell is
`addMessage("Color predefined if group>0", null, Color.gray)` at `:30`, whose `setInsets(2,
50, 5)` one line above adds a 50 px left inset to its own advance plus a `Label`'s 14 px of
peer padding:

    measurer                          needs / columns give     margin   what sets the columns
    ij1's own advances, Dialog 12       214 / 213 px             1 px    `Stroke width:` 84,
                                                                        `Name:`'s field 129
    7 px per character                  253 / 234 px            19 px    the same two
    0 px for every string                64 /  42 px            22 px    the insets alone

**One pixel**, and #324's and #325's rows had 90 and 34. So *"the verdict does not depend on
the measurer"* is true here and is a much weaker statement than it was for either of them:
the `real` column is a knife edge, and two of the three inputs to it are load-bearing. Widen
`Name:` from 15 columns to 16 and `col_w[1]` goes 129 → 136 and this dialog fits under ij1's
own advances while still failing the other two; shorten the message by one character and it
fits. `tests/test_roi_defaults.py` asserts all three margins rather than only the verdict,
which is the direction that fails if `fonts.java_string_bounds_width` moves by a pixel.

**And it is the only one of the four where a single cell is over the line.** `arrange_grid`
raises on the first spanning cell it reaches, so the count behind the raise is invisible from
the message — and it is one here, under ij1's advances and under the crude measurer alike.
In `Image ▸ Overlay ▸ Add Selection...` and `Process ▸ FFT ▸ FFT Options...` it is
**every** spanning cell the dialog has, which needs no counting: both of their columns are
0 px wide, which is #324's whole explanation, and any cell needing a positive width beats
zero. `Plots...` puts its second message and a checkbox over the line beside the one #325
named. So this dialog is the first whose columns are wide enough for all but one cell to
fit, which is why *"widen it a little"* looks like a fix here and is not one: under the zero
measurer the OK/Cancel panel `_add_buttons` builds is over the line too, at 43 px against
the same 42, and fixing the message alone would move this refusal rather than remove it.

WHAT THE REFERENCE SAYS, WHICH IS THAT THE MEASURED ARM MOVED NOTHING AND MEANT IT
=================================================================================
`docs/wayfinder/command-effects.tsv`'s cell for `Edit ▸ Options ▸ Roi Defaults...` is `OK`
with every term unchanged on both specimens, `prefs=-` among them, and
`docs/wayfinder/empty-cells.tsv` rules it the **identity arm**: *"wrote back what was
there"*. That ruling is the one asset that reads this class's listener, and it is worth
quoting rather than re-deriving:

  * the listener **does** run on the measured arm — `showDialog:1509-1512` disposes under
    macro options and `dispose -> finalizeRecording:1577-1580` calls
    `dialogItemChanged(gd, null)` once;
  * every read gives the field's own default back: `getNextChoice` returns the name of the
    colour already in `Roi.ROIColor`, `getNextNumber` returns the bare `0.0` static, and
    `group == currentGroup` sends `:57` down the `else` arm, where the name field's text
    already equals `getGroupName(group)`;
  * `Roi.setColor`, `setDefaultStrokeWidth` and `setDefaultGroup` reach **no watched
    preference key at all** — they are unwatched statics — so even a moving colour would
    leave the cell empty;
  * the one watched write in the class is `Roi.saveGroupNames`' `Prefs.set` at
    `Roi.java:1870`, and reaching it needs `nameChanges`, which needs a group *rename*.

So the cell is empty because ij1 did nothing observable, not because the instrument was
looking elsewhere — and the arm that would prove the instrument was watching is the re-drive
that ruling asks for (`group=1 name=foo`). `roi.set_group_name` and `roi.save_group_names`
are built, so `tests/test_roi_defaults.py` walks that path in Python and shows what the
preference would hold: `,,foo` for a name on group 3.

**And `macro-fork.tsv`'s `no fork site` for this row is the same conclusion from a second
instrument** — a *decided* answer rather than an absence, in that document's own words. Its
rule is that five of `GenericDialog`'s seven readers are not a fork at all, because
`getNextChoice`, `getNextNumber` and `getNextString` all take `Macro.getValue(options,
label, <the widget's own text>)` and so hand back the click's answer for any key the
options string does not name. `getNextBoolean` is the exception that makes forks, and **this
dialog has no checkbox**: a Choice, two numeric fields and a string field are exactly the
kinds whose arms coincide. So the identity arm is not a coincidence of the harness's
options string — for this dialog the two arms of #144's fork read the same values by
construction, and the only thing that separates them in PyFiji is the geometry.

TWO STATICS THIS ROW WRITES THAT NOTHING IN PYFIJI READS, AND ONE THAT MISSES THE TOOLBAR
=========================================================================================
`roi.py`'s new block carries the argument in full. `default_group` and
`default_stroke_width` are stored and read by nothing: in ij1 the two `Roi` constructors
read them, and PyFiji's `Roi` is a dataclass with no `group` field. That is `options.py`'s
ruling applied — storing the value is this row's job, having a reader is another row's.

~~The one that is a **divergence rather than a gap** is the colour.~~ It was, from
[#302](https://github.com/aseeber/PyFiji/issues/302) to
[#539](https://github.com/aseeber/PyFiji/issues/539). `roi.set_color` rebinds a module
global that `Roi.color`, `draw_roi` and `overlay_commands` all resolve at call time, so it
reaches every selection exactly as `Roi.java:1302` does — and it used to reach neither of
the two toolbar icons drawn in the same colour, because `ij1/toolbar.py` imported
`ROI_COLOR` and resolved it *into* its op tables at import (`TOOL_ICONS[7]`, `_point_ops`).
Those two icons are precisely what `:50-51` repaints. The tables now carry `("C", "ROI")`
and `toolbar._icon` resolves it at draw time beside `("C", "FG")` and `("C", None)`, which
is the fix `roi.set_color`'s own docstring had named for four tickets: *"what is wanted is
`("C", "ROI")` beside them plus a repaint hook, and not a rebuild of the tables."*

THE ROW RUNS, AND WHAT IT COST WAS THREE TUPLES AND A RECTANGLE
===============================================================
`Toolbar.repaintTool` was a `command_survey.MECHANISM_NAMES` entry gating **this one
label**, and what it turned out to be is: three `("C", ROI_COLOR)` tuples becoming
`("C", "ROI")`, one `tool_index` table ij1 already spells twice, and a listener that hands
`ui/toolbar.py` a button's rectangle. The entry's own sentence had described the obstacle
as *"ui/toolbar.py repaints the whole strip from paintEvent with no per-tool region"* —
which is still a true sentence about `paintEvent` and was never a wall, because Qt clips a
paint to the region it schedules, so the whole-strip painter under a one-button clip writes
one button. The missing thing was the **request**, and the sentence was looking at the
painter.

The entry's sentence also carried one absence that was never one. It said the statements
below the repaint were unwritten *"— the stroke width, the group, the group names and
`gd.getStringFields()` —"*, and the last of those four has been built since the getter
family landed: `generic_dialog.get_string_fields` is `generic_dialog.py:2117`, with
`ij1/distribution.py` as its other caller. The sentence was reasoned from `string_field`
being a list with no obvious accessor, and nobody grepped. `tools/silent_arms.py` found it
the moment the listener below became a live caller, which is that instrument working
exactly as its docstring says it does — an absence sentence that outlived the thing it
described.

TWO THINGS THE LOWER HALF SETTLED THAT NOBODY HAD READ
======================================================
**`:63` reads the widget, so a macro cannot rename a group through this row.** It is
`nameField.getText()` and not `getNextString`, and `showDialog` under macro options is
`dispose()` and nothing else (`GenericDialog.java:1509-1512`) — no options string ever
reaches a `TextField`. So `docs/wayfinder/empty-cells.tsv`'s asked-for re-drive for this
row, *"drive it with `group=1 name=foo` and assert prefs reads `+group.names=...`"*, would
not have written a name: `name=foo` is read by nobody, the field still holds
`getGroupName(group)`, and `:64`'s comparison is false. The arm's only writer is a human
typing, which is a thing this row cannot yet show and `tests/test_roi_defaults.py` reaches
by setting the field.

**`:58` is this row's one unbuilt arm.** `Roi.setDefaultGroup` sets a colour as well as a
number (`Roi.java:1814`), and `getGroupColor` above group 0 is the Glasbey LUT out of the
install's `luts/` directory — declared absent since #302 and still declined, now on ADR
0017's line alone rather than on *"the row above it refuses"*, which stopped being true
here. It is unreachable from the row's own defaults: `default_group` starts at 0 and `:57`'s
`group != currentGroup` sends an unchanged group down the rename arm, which is the arm the
committed cell was measured on and the arm a click takes.

WHAT IS NOT TRANSCRIBED
=======================
Nothing of `dialogItemChanged`: `:44-70` runs whole, `:53` to `:69` included.

What is still absent is **a click's picture**: `show_dialog` raises in `layout()`, on
`arrange_grid`'s growth pass, a 1 px margin under ij1's own advances. That gates the
dialog's pixels and not the row's verdict, and
[#502](https://github.com/aseeber/PyFiji/issues/502) is the ruling — it re-read all seven
labels standing on that raise and found that `GenericDialog.show_dialog` returns at
`:1509-1512` before `pack()`, so ij1 lays out none of them on the arm every committed cell
was measured on. `File ▸ Page Setup...`, `Image ▸ Adjust ▸ Reslice [/]...` and
`Edit ▸ Selection ▸ Enlarge...` are the precedents: three rows, one wall, and all three
run.

**And #325's *"nothing is written before the raise"* does not hold here**, which is worth
keeping now that the raise is gone: `Roi.setColor` at `:48` is *above* `:49`, so the
listener moved a static before it stopped, and that is why the row's committed cell could
never have told the two states apart. What it writes on the measured arm is the colour the
dialog was opened with — the identity arm's own value — so the write is observable only as
a rebind of `roi.ROI_COLOR` to what it already held, and `tests/test_roi_defaults.py`
drives the *other* arm (`color=red`) to show that the write is real rather than claiming
nothing happened.
"""
from __future__ import annotations

from pyfiji.ij1 import roi as roi_module
from pyfiji.ij1 import toolbar
from pyfiji.ij1.generic_dialog import GenericDialog

#: `Colors.colors`, `ij/plugin/Colors.java:14` — the thirteen names the Choice offers, in
#: ij1's order, which is *not* alphabetical and is what `getNextChoice` reads back
#: positionally.
#:
#: **Hosted here rather than in a `colors.py`**, which is `profiler.MIN_FRAMEWIDTH`'s
#: precedent — a foreign constant declared at the site that reads it, with the citation
#: attached — and deliberately not a transcription of `ij.plugin.Colors`. That class is 324
#: lines and `command-inventory.tsv` gives it exactly one row, `Edit ▸ Options ▸ Colors...`,
#: which is a different ticket's; what this row needs out of it is one array and two static
#: methods (`getColorName`'s pair of overloads and `getColor`), about fifty lines.
COLOR_NAMES = ("red", "green", "blue", "magenta", "cyan", "yellow", "orange", "black",
               "white", "gray", "lightgray", "darkgray", "pink")

#: `Colors.java:15` — `private static final String[] colors2`, the **second** table, in
#: `COLOR_NAMES`' order and one-to-one with it. Two of the thirteen are camel-cased rather
#: than capitalised (`lightGray`, `darkGray`), which is why this is a table and not
#: `name.capitalize()` applied to the one above.
#:
#: **It was a named absence from #539 until
#: [#623](https://github.com/aseeber/PyFiji/issues/623)**, and the sentence that declared
#: it was right about why: *"transcribing it would add a table with no reader"*. The reader
#: arrived with `ij.plugin.Text`, whose `:48` is `Colors.colorToString2(color)` — the
#: three-argument `getColorName` with `useCapitalizedName` already true — and whose `:53`
#: and `:54` hand every one of these thirteen strings to a `Choice`. So the absence was
#: discharged by a label needing it rather than by anybody deciding the table was cheap,
#: which is this file's own rule about where a foreign constant lives, applied in time
#: rather than in space.
COLORS2 = ("Red", "Green", "Blue", "Magenta", "Cyan", "Yellow", "Orange", "Black",
           "White", "Gray", "lightGray", "darkGray", "Pink")

#: The `Color` constants `get_color_name` compares against, in `COLOR_NAMES`' order —
#: `java.awt.Color`'s thirteen public statics as RGB. The three greys are the triple worth
#: reading rather than assuming: `gray` is 128 (not 127), `lightGray` 192 and `darkGray` 64,
#: which are not evenly spaced.
#:
#: **These are declared from `java.awt.Color` and eleven of the thirteen have no oracle in
#: this repository**, which is stated rather than left to look measured. Two do: `yellow` is
#: `prefs.ROICOLOR`'s own default and the team's file records `roicolor=#FFFF00`, and
#: `darkGray` is written down twice already (`generic_dialog.DARK_GRAY`,
#: `image_window.py:351`). Yellow is the only one on any path a PyFiji session reaches today
#: — `get_color_name` is called once, on `Roi.getColor()`, and a wrong triple there would
#: show the Choice's default instead of the colour's name. Measuring the other eleven means
#: asking a JVM for them, which is a launch, and no row here needs it.
AWT_COLORS = ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 0, 255), (0, 255, 255),
              (255, 255, 0), (255, 200, 0), (0, 0, 0), (255, 255, 255), (128, 128, 128),
              (192, 192, 192), (64, 64, 64), (255, 175, 175))

#: `Color.gray`, the third argument of `:30`'s `addMessage`. Named rather than spelled at
#: the call, so the `AWT_COLORS` entry and the message colour cannot drift apart.
GRAY = AWT_COLORS[COLOR_NAMES.index("gray")]

#: `Color.yellow` — `:47`'s default colour and `Roi.ROIColor`'s own (`Roi.java:71`), which is
#: why an unnamed colour survives one trip through this dialog only if it is already yellow.
#:
#: A constant rather than `_awt("yellow")` at `:47`'s call site, and `tools/line_citations.py`
#: is the reason: ij1 writes `Color.yellow` there and the quoted name only at `:18`, so a
#: string literal on that statement is a citation naming a line that does not hold it. The
#: fix the tool wants is to stop passing the literal, not to move the citation.
YELLOW = AWT_COLORS[COLOR_NAMES.index("yellow")]


def get_color_name(color, default_name, capitalized=None):
    """`Colors.getColorName(Color, String)`, Colors.java:80-104 — the two overloads.

    **The capitalisation branch is the interesting half.** `:82` reads the *default's* first
    character and, if it is upper case, answers out of a second table (`colors2`, `:15`)
    whose entries are `Red`, `Green`, … `lightGray`, `darkGray` — so the case of the
    fallback decides the case of the answer, and two of the thirteen are camel-cased rather
    than capitalised. `RoiDefaultsDialog:18` passes `"yellow"`, so **this row still takes
    the lower-case table**; what changed at
    [#623](https://github.com/aseeber/PyFiji/issues/623) is that the other branch is now
    live rather than a raise. The refusal it replaced declared `colors2` missing and said
    *"transcribing it would add a table with no reader, and the branch that would use it is
    one `Character.isUpperCase` away for whoever needs it"* — right in every clause and
    discharged exactly as written: the reader is `text.color_to_string2`, the branch was one
    test, and `COLORS2` above is the table. (Paraphrased rather than quoted whole, because
    the sentence it replaced carried `silent_arms`' inline marker and a struck-through
    quotation of it would keep that file in the corpus on a claim the same commit made
    false. That is the trap this ledger has recorded three landings running, met here in
    its one shape a strikethrough does not fix.)

    **Both overloads, and the third parameter is the private one.** `Colors` has a public
    `getColorName(Color,String)` (`:80-84`) that *derives* the flag from the default's case
    and a private `getColorName(Color,String,boolean)` (`:88-104`) that is *passed* it;
    `colorToString2:220` calls the private one with `(c, null, true)`, which no derivation
    can produce — a `null` default always derives `false`. So `capitalized` defaults to
    `None` meaning *derive*, which is the public overload, and `True`/`False` is the
    private one. One function with a defaulted argument because the two differ in a
    constant and not in a guard, which is `calibration.get_c_value_int`'s rule read the
    way round that keeps them together, and the same shape as `text_roi.set_font`'s fourth
    argument one module over.

    `null` is answered before anything else (`:81`), which matters because `Roi.getColor()`
    can be `null` in ij1 — `setColor(null)` is reachable from a macro — and the Choice then
    shows the default rather than nothing.

    An unnamed colour falls through all thirteen tests to `defaultName` (`:103`), so a
    teammate whose `roicolor` preference is some arbitrary hex opens this dialog on
    `yellow` and accepting it **changes their selection colour**. That is ij1's, not a
    simplification: the dialog offers thirteen names and has no way to show a fourteenth
    colour.
    """
    if color is None:                                            # :81
        return default_name
    if capitalized is None:                                      # :82, the public overload
        capitalized = bool(default_name) and default_name[0].isupper()
    names = COLORS2 if capitalized else COLOR_NAMES              # :89
    for name, rgb in zip(names, AWT_COLORS):                     # :90-102
        if tuple(color) == rgb:
            return name
    return default_name                                          # :103


def roi_defaults_dialog():
    """`showDialog`'s widget statements, RoiDefaultsDialog.java:16-30 — the dialog and the
    snapshot, up to the `addDialogListener` its caller makes and the `gd.showDialog()` that
    refuses.

    **A function of its own where ij1 has one method**, for `profiler.plot_defaults_dialog`'s
    reason: the module docstring's finding is a statement about this dialog's *geometry*, and
    a geometry inside a method that raises one statement later cannot be measured.
    `generic_dialog.layout` is the seam that makes it assertable with no toolkit installed.

    Returns `(gd, snapshot)`, where `snapshot` is `(group_names, color, stroke_width, group)`
    — the four locals `:16-20` take before anything is shown and `:34-37` puts back on
    Cancel. `cname` and `gname` are not in it: both are derived, and both are already in the
    dialog as a selected index and a field's text.

    `strokeWidth` is an **`int`** in ij1 (`:20` casts) and the field is stored with 0 decimal
    places, so a session whose default stroke width is 1.5 opens this dialog on `1` and
    accepting it writes 1.0 back. The cast is transcribed and the snapshot keeps the cast
    value, exactly as `:36` restores it — so Cancel does not restore 1.5 either.
    """
    group_names = roi_module.get_group_names()                   # :16
    color = roi_module.get_color()                               # :17
    cname = get_color_name(color, "yellow")                      # :18
    group = roi_module.get_default_group()                       # :19
    stroke_width = int(roi_module.get_default_stroke_width())    # :20
    gname = _group_name(group)                                   # :21
    gd = GenericDialog("ROI Defaults")                           # :22
    gd.add_choice("Color:", COLOR_NAMES, cname)                  # :23
    gd.add_numeric_field("Stroke width:", stroke_width, 0, 3, "")   # :24
    gd.set_insets(18, 0, 5)                                      # :25
    gd.add_numeric_field("Group:", group, 0, 3, "")              # :26
    gd.set_insets(2, 0, 5)                                       # :27
    gd.add_string_field("Name:", gname, 15)                      # :28
    gd.set_insets(2, 50, 5)                                      # :29
    gd.add_message("Color predefined if group>0", None, GRAY)    # :30
    return gd, (group_names, color, stroke_width, group)


def _group_name(group):
    """`getGroupName(int)`, RoiDefaultsDialog.java:72-79 — the *display* name, and it is a
    different function from `Roi.getGroupName` it wraps.

    Three answers where `Roi`'s has two: group 0 is the literal string `"0 = no group"`
    (`:74-75`), an unnamed group in range is `"unnamed"` (`:76-77`), and anything named is
    its name. So the field is never empty, which is what makes `:63-64`'s comparison —
    *has the user typed something different?* — well defined on a fresh session.

    The 0 branch is why `Roi.setGroupName`'s silent out-of-range return matters: `"0 = no
    group"` reaches `:65` as a proposed name for group 0 whenever the user edits the field
    without changing the group, and `Roi.setGroupName` drops it.
    """
    gname = roi_module.get_group_name(group)                     # :73
    if group == 0:                                               # :74
        return "0 = no group"                                    # :75
    if gname is None:                                            # :76
        return "unnamed"                                         # :77
    return gname                                                 # :78


class RoiDefaultsDialog:
    """RoiDefaultsDialog, RoiDefaultsDialog.java:8-81. `PlugIn` **and `DialogListener`**,
    which is the whole of its shape: the dialog writes nothing on the way out, and every
    setting it changes is written by the listener as the user types.

    So `wasCanceled` at `:33` is an *undo* rather than a skip — the four restores at
    `:34-37` put back what the listener has already been changing — and a class that read
    its fields after OK instead would not need `nameChanges` at all.
    """

    def __init__(self):
        #: `:9`. An **instance** field, and `Executer` builds a new dialog per click, so it
        #: is false on every click a menu can make. Its one reader is `:40`, and its one
        #: writer is `:66` — inside the listener, below this row's refusal.
        self.name_changes = False

    def run(self, arg):
        """run(String), RoiDefaultsDialog.java:11-13 — `showDialog()`, and the argument is
        never read.

        `IJ_Props.txt`'s `options15` entry is a bare class name, so `Executer` sends `""`;
        the popup row sends no argument either. One arm, no table to be wrong about.
        """
        self.show_dialog()                                       # :12

    def show_dialog(self):
        """showDialog, RoiDefaultsDialog.java:15-42 — and it refuses at `:32`.

        The raise comes out of `generic_dialog.layout`, not from a `_refuse` here, and that
        is deliberate: the mechanism is the layout's own and a second spelling of it in this
        file is how the two drift. `MENU_GAPS` below names the same absence for the click.

        `:33-41` is transcribed and unreachable today, which is the ordinary state of a
        branch below a refusal (`animator.py` is the precedent, and the ticket that found
        one of those branches *live*). Two things about it are worth keeping:

        * the Cancel restore is **four calls and not five** — `groupNames`, colour, stroke
          width, group. Nothing restores `groupNamesChanged`, so a rename made and then
          cancelled leaves that flag set and the next `Roi.getGroupNames()` from anywhere
          flushes the restored string back to the preference. ij1's, transcribed.
        * `saveGroupNames` on the OK path (`:40-41`) is guarded by `nameChanges` only, so
          the row's one watched preference write happens exactly when a name was edited.
        """
        gd, snapshot = roi_defaults_dialog()                     # :16-30
        gd.add_dialog_listener(self)                             # :31
        gd.show_dialog()                                         # :32
        group_names, color, stroke_width, group = snapshot
        # `was_canceled` is a property here where ij1's is a method — `generic_dialog`'s
        # choice, and the only reason this line does not read like the Java.
        if gd.was_canceled:                                      # :33
            roi_module.set_group_names(group_names)              # :34
            roi_module.set_color(color)                          # :35
            roi_module.set_default_stroke_width(stroke_width)    # :36
            roi_module.set_default_group(group)                  # :37
            return                                              # :38
        if self.name_changes:                                    # :40
            roi_module.save_group_names()                        # :41

    def dialog_item_changed(self, gd, event):
        """dialogItemChanged, RoiDefaultsDialog.java:44-70 — whole, as of
        [#539](https://github.com/aseeber/PyFiji/issues/539).

        Reached only under macro options, where `GenericDialog.show_dialog` disposes without
        laying anything out and `finalize_recording` calls this once with a `None` event.
        A click still never gets here — `layout()` raises first, on the one-pixel margin
        `tests/test_roi_defaults.py` measures — and #502 is the ruling that says so without
        making the row refuse: *"ij1 lays out none of the seven on the arm the reference
        took"*, so the layout gates a picture and not a verdict.

        `:49`'s test — `color.equals(Roi.getColor())` — is a tautology one line after
        `setColor(color)` assigned it (`Colors.getColor` cannot return null, so not even the
        NPE arm is live), and ij1 wrote it as a test anyway; transcribed as the test it is,
        because the two repaints are the only thing it guards and a reader asking why they
        are unconditional deserves to find ij1's answer rather than ours.

        **`event` is read nowhere, here or in ij1.** The `AWTEvent` parameter is
        `DialogListener`'s interface and this implementation ignores it, which is why the
        `None` `finalize_recording` passes is not a divergence.

        Two readings corrected here, both of which had been written down as facts:

        * *"`gd.getStringFields()` is a PyFiji absence"* — it is not and was not.
          `GenericDialog.get_string_fields` is at `generic_dialog.py:2117`, built with the
          rest of the getter family, and `ij1/distribution.py` is its other caller. The
          sentence was reasoned from `string_field` being a list with no obvious accessor
          and nobody grepped.
        * *"the **eighteen** statements below it"* — `:53-69` is **seventeen** lines, twelve
          of which end in a semicolon, and the other two statements are the `if`s at `:57`
          and `:64`. Both figures are derived off the pinned tree in
          `tests/test_roi_defaults.py` rather than counted again by eye, which is how the
          first count got to be eighteen.
        """
        current_group = roi_module.get_default_group()           # :45
        cname = gd.get_next_choice()                             # :46
        color = get_color(cname, YELLOW)                         # :47
        roi_module.set_color(color)                              # :48
        if color == roi_module.get_color():                      # :49
            toolbar.repaint_tool(toolbar.POINT)                  # :50
            toolbar.repaint_tool(toolbar.WAND)                   # :51
        roi_module.set_default_stroke_width(gd.get_next_number())   # :53
        group = int(gd.get_next_number())                        # :54
        # `:55-56`. ij1 takes element 0 of the `Vector` and casts it to `TextField`; this
        # dialog has exactly one string field, so the index is not a search. The cast has
        # no counterpart — `generic_dialog.Cell` is one class for every widget and `text`
        # is the slot `getText`/`setText` reach.
        string_fields = gd.get_string_fields()                   # :55
        name_field = string_fields[0]                            # :56
        if 0 <= group <= 255 and group != current_group:         # :57
            roi_module.set_default_group(group)                  # :58
            name = _group_name(group)                            # :59
            # `:60`'s `nameField.setText(name)` writes the **widget**, so the group's name
            # appears in the field as soon as the number changes. Under macro options the
            # dialog is never shown and `finalize_recording` calls this listener once, so
            # nothing reads the field back — `getNextString` is never called by this class
            # at all, `:63` being the only reader and it being the *other* arm. A write with
            # no reader on the measured arm and a visible one on any other.
            name_field.text = name                               # :60
        else:                                                    # :61
            name = _group_name(group)                            # :62
            name2 = name_field.text                              # :63
            if name2 is not None and name2 != name:              # :64
                roi_module.set_group_name(group, name2)          # :65
                self.name_changes = True                         # :66
        return True                                              # :69


def get_color(name, default_color):
    """`Colors.getColor(String, Color)`, Colors.java:108-129 — **a `contains` chain, not a
    lookup**, and the order is what makes it correct.

    ij1 lower-cases the name and then asks `name.contains(colors[i])` in a hand-picked
    sequence: black, white, red, blue, yellow, green, magenta, cyan, orange, pink, and then
    grey **last**, with `light`/`dark` nested inside that arm. Nesting is the whole trick —
    `"lightgray"` and `"darkgray"` both contain `"gray"`, so a flat chain in `COLOR_NAMES`
    order would answer plain grey for two of the thirteen names the Choice offers. `"grey"`
    is admitted beside `"gray"` in that arm's own test (`:123`) and is the one spelling that
    is not in `colors` at all.

    Transcribed as the substring chain rather than collapsed to a dictionary, although the
    two agree on all thirteen exact names — which is every input *this* row can produce,
    since the Choice offers nothing else. They part on anything a macro sends: `color=lightblue`
    is `blue` here and would be the default from a lookup, and `color=greyhound` is grey.
    `CONTEXT.md`'s twelfth caution is the reason to keep the mechanism rather than the
    values it happens to produce.

    `:47`'s `defaultColor` is `Color.yellow`, which is also `Roi.ROIColor`'s own default —
    so a colour with no name survives one round trip through this dialog only if it is
    already yellow.
    """
    if name is None or len(name) < 2:                            # :109-110
        return default_color
    name = name.lower()                                          # :111
    c = default_color                                            # :112
    if "black" in name:                                          # :113
        c = _awt("black")
    elif "white" in name:                                        # :114
        c = _awt("white")
    elif "red" in name:                                          # :115
        c = _awt("red")
    elif "blue" in name:                                         # :116
        c = _awt("blue")
    elif "yellow" in name:                                       # :117
        c = _awt("yellow")
    elif "green" in name:                                        # :118
        c = _awt("green")
    elif "magenta" in name:                                      # :119
        c = _awt("magenta")
    elif "cyan" in name:                                         # :120
        c = _awt("cyan")
    elif "orange" in name:                                       # :121
        c = _awt("orange")
    elif "pink" in name:                                         # :122
        c = _awt("pink")
    elif "gray" in name or "grey" in name:                       # :123
        if "light" in name:                                      # :124
            c = _awt("lightgray")
        elif "dark" in name:                                     # :125
            c = _awt("darkgray")
        else:                                                    # :126
            c = _awt("gray")
    return c                                                     # :128


def _awt(name):
    """One `AWT_COLORS` entry by its `COLOR_NAMES` name — `Color.<name>` in ij1, where the
    chain above spells the constant directly. Indexed rather than spelled so the two tables
    cannot drift, which is the same reason `GRAY` is derived."""
    return AWT_COLORS[COLOR_NAMES.index(name)]


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers and the argument the command table sends. Read off
#: `docs/wayfinder/command-inventory.tsv` (`options15="Roi Defaults...",ij.gui.RoiDefaultsDialog`)
#: and `docs/wayfinder/roi-popup.tsv`, whose row 1 sends the same string because
#: `addPopupItem`'s third argument is `null`.
#:
#: ~~**Not `MENU_ROWS`, and there is no `MENU_COMMAND` either** — `profiler.LABELS` and
#: `gel_analyzer` are the precedent: `MENU_ROWS` is the table of labels a click *runs*, and
#: this one does not.~~ It does, as of
#: [#539](https://github.com/aseeber/PyFiji/issues/539): `Toolbar.repaintTool` is built and
#: `dialogItemChanged` runs to its `return true`. The name is kept — `LABELS` rather than
#: `MENU_ROWS` directly — because `tests/test_roi_defaults.py` and `docs/wayfinder/` both
#: read it, and because the popup row and the menu row are two rows on one string.
LABELS = {"Roi Defaults...": ""}

#: The one label a click runs, and `MENU_COMMAND` arrives with it. `printer.py:495-497` is
#: the shape; there is no `BUILT_LABELS` because this module registers one label and
#: `executer.is_built` reads that table only for a class with more than one.
MENU_ROWS = dict(LABELS)
MENU_COMMAND = RoiDefaultsDialog

#: One entry, two rows. ~~The sentence names `GridBagLayout's column-growth pass`~~ — it
#: named it until [#502](https://github.com/aseeber/PyFiji/issues/502), which drove the row
#: under the macro options `tools/command_effects.js` uses and found that the layout is
#: never asked: `GenericDialog.show_dialog` returns at `:1509-1512` before `pack()`, and what
#: the arm then reaches is `dialog_item_changed`, whose **third statement** is the toolbar
#: repaint. So the two walls this class has are one per arm, and the one `MENU_GAPS` is
#: allowed to name is the one in front of the measured cell.
#:
#: **This row is the reason `Toolbar.repaintTool` is a `command_survey.MECHANISM_NAMES`
#: name at all**, and it arrived on the same commit that retired the layout pass from that
#: table — the first time the vocabulary has swapped a name rather than gained or lost one.
#:
#: **The row must keep a registry refusal and that is the sharp half.** Without this entry
#: the click *completes*: `notify_listeners` swallows a `DialogListener`'s exception and logs
#: it (`GenericDialog.java:1859-1863`, transcribed), so `dialog_item_changed` would raise,
#: be logged, and `show_dialog` would return with `was_canceled` false and the row would
#: report success having written one of the four settings ij1 writes. A row that
#: under-performs silently is worse than one that refuses, which is ADR 0018 §2's whole
#: argument, and it is why this is the one of the seven labels #502 re-read that stays in
#: this table.
#:
#: The layout reading is not lost: `arrange_grid`'s fourth dialog and its one-pixel margin
#: are `tests/test_roi_defaults.py`'s, measured under three measurers, and a click still
#: cannot draw this dialog.
#:
#: ~~`MENU_GAPS = {"Roi Defaults...": "Toolbar.repaintTool, which
#: RoiDefaultsDialog.java:50-51 calls twice -- for POINT and for WAND -- after
#: dialogItemChanged has set the new default colour at :48. ij1/toolbar.py resolves
#: ROI_COLOR into TOOL_ICONS[7] and _point_ops at import, so the wand and both point icons
#: keep the colour the process launched with, and ui/toolbar.py repaints the whole strip
#: from paintEvent with no per-tool region for a repaint to name. ..."}`~~ **stood here
#: from [#502](https://github.com/aseeber/PyFiji/issues/502) to
#: [#539](https://github.com/aseeber/PyFiji/issues/539)**, and it is struck rather than
#: deleted because three of its clauses are still true and one was never a wall:
#:
#: * *"ij1/toolbar.py resolves ROI_COLOR into TOOL_ICONS[7] and `_point_ops` at import"* —
#:   true when written, and #539's whole fix. The tables carry `("C", "ROI")` now, which is
#:   the sentinel vocabulary `("C", "FG")` and `("C", None)` had used since the dropper was
#:   drawn, so the fix cost **three tuples** and the sentence had been naming a one-line
#:   binding as though it were a subsystem.
#: * *"ui/toolbar.py repaints the whole strip from paintEvent with no per-tool region"* —
#:   still true of `paintEvent`, and it was **never the obstacle**: Qt clips a paint to the
#:   region it schedules, so a full-strip `draw_toolbar` under a one-button clip writes one
#:   button. The clause described the painter where the missing thing was the *request*.
#: * *"the eighteen statements below it ... gd.getStringFields() ... are behind it and
#:   unwritten"* — the count was seventeen lines, and `get_string_fields` was already
#:   built (`generic_dialog.py:2117`). See `dialog_item_changed`.
#:
#: What the entry got right is the one thing nothing else recorded: the measured arm really
#: does reach `:50-51`, and `ADR 0018 §2`'s argument for refusing there — a click that
#: writes one of four settings and reports success — was correct for as long as the repaint
#: was missing. It stops applying the moment the listener runs to `:69`, which is now.
