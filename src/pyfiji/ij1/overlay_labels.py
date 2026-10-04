"""TRANSCRIPTION — ij/plugin/OverlayLabels.java, the one row of
[#318](https://github.com/aseeber/PyFiji/issues/318), and it refuses.

`Image > Overlay > Labels...` is a six-widget `GenericDialog` over five fields of
`ij.gui.Overlay` that [ADR 0007](../../../docs/adr/0007-image-data-model.md) §6 declined —
`drawLabels`, `drawNames`, `drawBackgrounds`, `labelColor`, `labelFont` — plus one static
PyFiji does have, `Analyzer.drawLabels`. It is the class `overlay_commands.create_overlay`
named as *"the one writer of those properties"* when it reduced `createOverlay()` to an
empty list, and `createOverlay` moves here with the row: it is this class's method and it
was only ever in the other file because this one did not exist.

THE RULING: `NeedsMechanism`, AND THE MEASURED ARM IS THE ONE THE ABSENCE DECIDES
================================================================================
`run` binds `overlay` in three steps (`:25-35`) and the last of them is the class's own
`defaultOverlay`, so an image with no overlay reaches a field **this module could carry**.
The reference did not take that arm. `docs/wayfinder/command-effects.tsv:245`'s precondition
is `ovl=1:4,4,8,8` on both specimens, so `:32` bound the *image's* overlay — a plain list by
ADR 0007 §6, which cannot answer `:47`. Building the `defaultOverlay` arm alone would leave
the row running on the arm nothing measured and refusing on the arm that was, which is the
false green this project's whole method is against; `ij1/overlay.py`'s own words for it are
that *"inventing half of one would be worse than saying so"*.

**It is the second entry in `command_survey.MECHANISM_NAMES` that is an ADR 0007
consequence rather than a widget or a class**, and the first — `a processor-level threshold`
— is the precedent for the name. The gap is not `ij.gui.Overlay`, which `ij1/overlay.py`
builds two hundred lines of; it is five fields this project decided live nowhere, and
closing it is an architectural change rather than a transcription.

**What `ADR 0007 §6` is owed the day it moves is not this dialog.** All five fields are read
by one method, `ImageCanvas.drawRoiLabel` (`ImageCanvas.java:436-502`), and `ui/canvas.py`
paints `self.roi` and no overlay at all — `image_plus.py`'s `repaintOverlay` note is the
same absence from the other side. So the properties would arrive with no reader, and the
row would be a dialog whose every write is unobservable. `analyzer.py`'s note on
`addRoiToOverlay` had this exactly right on the second clause and wrong on the first: it
said the three flags are ones *"`ij1/overlay.py` carries and `ui/canvas.py` cannot paint"*,
and `ij1/overlay.py` lists all three under **WHAT IS NOT HERE**. Corrected with this row,
because this row is what the sentence was about.

THE DIALOG OFFERS ONE FONT SIZE FOR A QUANTITY THAT HAS NONE
============================================================
`:51` sets `fontSize = 12` *before* reading the overlay's font, and `:52-56` only overwrites
it when there is one. So an overlay that has never been through this dialog shows **12** in
the Choice.

That is not the size its labels are drawn at. With `labelFont` null, `ImageCanvas.java:446`
picks per ROI — `int size = width>40 || height>40?12:9;`, against the ROI's box in *screen*
pixels — and `:458-464` sets `smallFont` or `largeFont` accordingly, which `:381-384`
declares as `SansSerif PLAIN 9` and `IJ.font12`. Both numbers are in `FONT_SIZES` below;
neither is the answer, because with no font the answer is *"9 or 12, per ROI, at this
magnification"* and a `Choice` cannot say that.

**Opening the dialog and pressing OK does not collapse it**, and that is `:99`'s doing
rather than a mercy: `setLabelFont` is reached only when `sizeChanged || bold ||
bold!=bold2`, and an untouched dialog changes nothing at all. The reference's cell is that
arm — see below. Touch one checkbox that is not `Bold` and it *still* does not collapse:
`sizeChanged` is false because 12 was read back as 12. The per-ROI sizing survives every
change to this dialog except one that moves the size Choice or touches `Bold`.

THREE WAYS `showLabels` GOES TRUE AND ONLY ONE OF THEM IS ITS OWN CHECKBOX
=========================================================================
`:88-92`:

    if ((showNames&&!showNames2) || colorChanged || sizeChanged) {
        showLabels = true;
        Vector checkboxes = gd.getCheckboxes();
        ((Checkbox)checkboxes.elementAt(0)).setState(true);
    }

So **changing the colour turns labels on**, and so does changing the font size, and so does
ticking *Use names as labels* — each of them ticks a checkbox the user did not tick, in the
live dialog, through `getCheckboxes()`. `generic_dialog.get_checkboxes` is the accessor that
would serve it and is already built, for `background_subtracter`'s preview.

**Un-ticking *Use names* does not turn labels off**: the first disjunct is
`showNames && !showNames2`, one-directional, where the colour and size tests are equalities.

`Analyzer.drawLabels` AND `Overlay.drawLabels` DISAGREE UNTIL THIS ROW SYNCS THEM
================================================================================
`:93-94` writes the same boolean to both, and they do not start equal: `Analyzer.java:19` is
`private static boolean drawLabels = true` (`analyzer._draw_labels`) and `Overlay.java:15`'s
`label` field is a default `false`. Every other writer moves one of the two —
`Analyzer.setMeasurement(ADD_TO_OVERLAY, true)` forces the static true (`analyzer.
set_measurement`), `RoiProperties.java:245` forces it false — so this row is the only place
in ij1 where the process-wide flag and the overlay's own flag are made to agree, and it does
it inside the `changes` guard, so a dialog dismissed unchanged leaves them disagreeing.

WHAT THE REFERENCE MEASURED, WHICH IS THE IDENTITY ARM
======================================================
`command-effects.tsv:245` records this row as moving **nothing** on either specimen, and
`docs/wayfinder/empty-cells.tsv:47` is the reading of why: `dialogItemChanged` *does* run
under macro options, because `showDialog()` takes the macro arm and calls `dispose()`
(`GenericDialog.java:1509-1510`), `dispose` calls `finalizeRecording` (`:1948`), and that
invokes the first listener once (`:1577-1580`). Every value it read back equalled the value
already in place, so `changes` at `:84-86` was false and the whole write block `:87-111`
was skipped.

That cell is reproduced here and the reproduction costs nothing: PyFiji's refusal is above
every statement that could move a watched term, so the row moves nothing for a different
reason than ij1 did and the same reason it recorded. It is the shape
`overlay_commands.NOT_TRANSCRIBED["image-roi"]` already has — *"which is why the row's
command-effects cell is empty"* — and it is why a refusal can be graded against an invariant
cell at all.

**The other arm has no cell and cannot get one here.** `empty_cells.py` asks for it from
source, and the four headings above are that reading; measuring it would want
`image_census`'s `ovllab` column ([#173](https://github.com/aseeber/PyFiji/issues/173)),
which is a Fiji launch.

THE ADR 0007 §6 RULING THIS ROW NEEDS, PRICED — AND IT IS THE HUMAN'S
======================================================================
[#519](https://github.com/aseeber/PyFiji/issues/519) was told not to take it and did not.
What it did take is the measurement the ruling wants, because the ticket's own framing had
the scope one row short.

**The decision frees two labels, not one.** `Image > Overlay > Overlay Options...` was filed
behind `ij.gui.RoiProperties` and still is — the 456-line dialog is first on its path — but
its *whole measured cell* is two statements below the dialog:
`image-census.pristine.a.tsv`'s `Overlay Options...` row moves `drawlabels 1>0` and
`ovllab lnb>lnB`, which are `Analyzer.drawLabels(false)` and `overlay.drawBackgrounds(true)`
at `RoiProperties.java:245-246`, inside an `if (overlay!=null)` that ADR 0014's precondition
always satisfies. The first is `analyzer.draw_labels`, which PyFiji has. **The second is one
of the five properties below.** So a ticket that built `RoiProperties` whole and left §6
alone would move neither term of that row's cell, and a ticket that moves §6 puts both rows
within reach. `overlay_commands.NOT_TRANSCRIBED["options"]` says the same thing from the
other side.

**What building them would involve**, counted rather than estimated:

* **Five fields on an overlay** (`Overlay.java:15-19`): `label`, `drawNames`,
  `drawBackgrounds`, `labelColor`, `labelFont`. ADR 0007 §6 made an image's overlay a plain
  `list` of `Roi`, so they have nowhere to live — *a list has no attributes*. That is the
  whole of the architectural cost and it is not a line count: it is whether `overlay` stops
  being a builtin.
* **Eight properties copied by `Overlay.create()`** (`:320-331`), which `overlay.duplicate`
  reduces to a list copy and `create_overlay` below reduces to `[]`. Both reductions are
  exact *today* and stop being exact the moment a property exists.
* **Twelve methods of `Overlay.java` touch the five fields** — `create`, three setters named
  for the flags, three `get*` for them, `getLabelColor`/`setLabelColor`,
  `getLabelFont`/`setLabelFont` and `setLabelFontSize` — and PyFiji reaches one of the twelve
  (`create`, through `duplicate`). A hand count off the pinned tree, so it goes stale the day
  that file does; `tests/test_overlay_labels.py` derives it rather than trusting this line.
* **No reader for the result.** `ui/canvas.py` paints no overlay at all
  (`image_plus.py` records it), so the properties would arrive with nothing to draw them —
  which is the honest reason to doubt the whole move, and is stated here rather than left
  for the ruling to discover.

**The two shapes a ruling could take**, both of which keep §6's argument that *"inventing
half of one would be worse than saying so"*:

1. **A `label_properties` object hung beside the list** — `ImagePlus.overlay` stays a list
   and the five fields live on the image. Cheap, and it moves the properties off the thing
   that owns them, which is the half-invention §6 refused.
2. **An `Overlay` value object wrapping the list** — faithful, and it touches all ten of
   `ij1/overlay.py`'s functions, `ij.plugin.Duplicator`'s nine call sites (`overlay.py`'s own
   header counts them) and every `.overlay` read in `src/pyfiji/`, of which there were **90**
   when this was written. That last is a hand count and will go stale; it is here as an order
   of magnitude for the ruling and nothing computes on it.

**Nothing here is a recommendation.** The row keeps refusing by its current name, `ADR 0007`
is unamended, and the measurement above is what the ruling is owed.

NOT TRANSCRIBED
===============

* **`ic.getShowAllList()` at `:28-30`.** The ROI Manager's show-all list, which
  `ij1/image_canvas.ImageCanvas` has not got — `overlay_commands.remove` refused the same
  field from its own call site and the rule it set is followed here: the guard and the call
  are one absence, so `:31`'s test is decided by it and collapses onto `:32`. The same pair
  returns at `:104-107`, below the refusal.
* **`:37-43`, the five copies onto `defaultOverlay`.** Below `showDialog()`, so unreachable
  for the ordinary reason a branch under a refusal is; and each of the five is a getter on
  the absent properties, so it could not be written as code even where it is reached.
  `defaultOverlay` is also the *source* on the arm the reference did not take, which is the
  ruling above.
* **`dialogItemChanged` entire (`:68-113`).** Named in the three headings above rather than
  stubbed. Its six `getNext*` calls are all ones `generic_dialog` has; everything it does
  with them is one of the five fields or `imp.draw()`.
* **`imp.draw()` at `:109`.** The repaint, guarded at `:101-108` on an overlay being
  visible. `image_plus.py` records that `ui/canvas.py` paints no overlay, which is the same
  absence one level under the properties and the reason they would arrive with no reader.
"""
from __future__ import annotations

from pyfiji.ij1 import overlay as overlay_module
from pyfiji.ij1.shortfall import NotTranscribed

#: `:12`, `private static final String[] fontSizes` — the twelve sizes the *Font size:*
#: Choice offers, in ij1's order, which is the order `getNextChoice` reads back
#: positionally. `docs/wayfinder/imagej1-ui-inventory.md` already cites this line for the
#: same list, from the survey side.
#:
#: **Both of `ImageCanvas`' two no-font sizes are in it and neither is the default the
#: dialog shows** — see the module docstring. Kept as a constant although the dialog that
#: reads it refuses, because the list is a fact about ij1 rather than a widget: it is what
#: bounds the `labelFont` this row can produce, and `:77` parses the Choice's string back
#: through `Tools.parseDouble(s, 12)`, so the twelve entries are also the whole domain of
#: that parse on any path a click can take.
FONT_SIZES = ("7", "8", "9", "10", "12", "14", "18", "24", "28", "36", "48", "72")  # :12

#: `:13`, `private static Overlay defaultOverlay = new Overlay()` — as ADR 0007 §6's list.
#:
#: **An empty list and it stays empty**, which is the reduction `overlay_commands.
#: create_overlay` was already making with a literal `[]`. Its five label properties are
#: the ones this module refuses, so what survives the reduction is the list; `create()`
#: copies eight properties (`Overlay.java:320-331`) and this row writes five of them, and
#: neither number is one PyFiji holds.
#:
#: A module global rather than a class attribute, which is `overlay_commands.default_roi`'s
#: reason: ij1's is `private static` and a class attribute would be reachable as
#: `self.default_overlay`, the one spelling that makes a static look like per-instance
#: state.
default_overlay = []                                           # :13


def create_overlay():
    """`OverlayLabels.createOverlay()`, OverlayLabels.java:116-118 — `defaultOverlay.duplicate()`.

    **An empty list, and the reduction is exact rather than convenient.** `default_overlay`
    above holds no ROIs ever; `duplicate()` copies the ROIs (none) and then the label, font
    and background properties through `create()`, which is `ij1/overlay.duplicate`'s own
    note. ADR 0007 §6 declines those properties, so what survives the duplication here is
    the empty list.

    **The reduction is exact *because* this row refuses.** `run` below is the only writer
    ij1 has for `default_overlay`'s properties, and it stops above the first one, so the
    values this drops are the ones ij1 would also have at their defaults — `false`, `false`,
    `false`, null and null (`Overlay.java:15-19`). The day the mechanism lands, the decision
    that moves is ADR 0007 §6 and not this function.

    Called from `overlay_commands.add_selection` only, at `OverlayCommands.java:152-153`,
    and reached whenever the image has no overlay yet or the selection is named
    `new-overlay`. It lived in that module until #318, for the ordinary reason a method of a
    class nobody had written lives in its one caller.
    """
    return overlay_module.duplicate(default_overlay)           # :117


#: What the click says and what the raise says, spelled once. `simple_commands.MENU_GAPS`'
#: arrangement -- it named `gel_analyzer.MENU_GAPS` until
#: [#509](https://github.com/aseeber/PyFiji/issues/509) emptied that table: `NeedsMechanism.run` prints *"PyFiji has no {arg} yet"* around it, so the
#: sentence is a bare noun phrase, and `MENU_GAPS` below and `OverlayLabels.show_dialog`
#: both read it rather than each carrying a wording that can drift from the other.
NOT_TRANSCRIBED = (
    "an overlay's label properties -- the five this dialog reads at "
    "OverlayLabels.java:47-52 and writes back at :93-100: drawLabels, drawNames, "
    "drawBackgrounds, labelColor and labelFont, whose backing fields are Overlay.java:15-19 "
    "and the first of them is spelled label. ADR 0007 section 6 declined them and made an "
    "image's overlay a bare list with no properties on it at all, and ij1/overlay.py "
    "names all five under WHAT IS NOT HERE, so showDialog's first statement has nothing to "
    "read -- and the arm the reference measured is the one that binds the image's own "
    "overlay, which is exactly the arm that absence decides"
)


class OverlayLabels:
    """`ij.plugin.OverlayLabels`, the `PlugIn` **and `DialogListener`** —
    OverlayLabels.java:11-120.

    Both halves matter and neither is reached: the `PlugIn` half stops at `show_dialog`, and
    the `DialogListener` half is `dialogItemChanged`, which ij1 reaches from inside
    `GenericDialog` on both arms of #144's fork — through the widgets on a click, through
    `finalizeRecording` under macro options. `roi_defaults_dialog.RoiDefaultsDialog` is the
    same pair of interfaces in the same shape, and the same module is where its
    `dialog_item_changed` names *its* absence.

    The class is transcribed although no click can reach it, because `run`'s binding is the
    evidence the ruling rests on: it is what says the measured arm is the image's overlay
    and not this class's static.
    """

    def __init__(self):
        #: `:14-15`. Instance fields, and `Executer` builds a new plugin per click, so both
        #: are None on every click a menu can make. `run` is their only writer.
        self.imp = None
        self.overlay = None

    def run(self, arg):
        """run(String), OverlayLabels.java:24-44 — bind the overlay, then the dialog.

        The argument is never read: `IJ_Props.txt`'s `overlay11` entry is a bare class name
        (`docs/wayfinder/command-inventory-props.tsv:66`), so `Executer` sends `""` and
        there is no table to be wrong about.

        **`WindowManager.getCurrentImage()` and not `IJ.getImage()`**, so this row is silent
        with nothing open rather than showing *"There are no images open"* — the same
        distinction `overlay_commands.remove` carries, and the reason the `imp!=null` test
        at `:27` is ij1's own rather than PyFiji's `IJ.get_image` divergence.

        `:37-43`, the five copies back onto `default_overlay`, are below `show_dialog` and
        are named in the module docstring.
        """
        from pyfiji.ij1.window_manager import WindowManager     # noqa: PLC0415

        self.imp = WindowManager.current_image                  # :25
        self.overlay = None                                     # :26
        if self.imp is not None:                                # :27
            # `:28-30` is `ic.getShowAllList()`; see the module docstring. It is the only
            # writer of `overlay` above `:31`, so that test is true on every path a PyFiji
            # session has and the assignment below is `:32` with its guard collapsed onto
            # the absence — `overlay_commands.remove`'s rule and not `show`'s.
            self.overlay = self.imp.overlay                     # :32
        if self.overlay is None:                                # :34
            self.overlay = default_overlay                      # :35
        self.show_dialog()                                      # :36

    def show_dialog(self):
        """showDialog, OverlayLabels.java:46-66 — and it refuses at `:47`.

            showLabels = overlay.getDrawLabels();
            showNames = overlay.getDrawNames();
            drawBackgrounds = overlay.getDrawBackgrounds();
            colorName = Colors.getColorName(overlay.getLabelColor(), "white");
            fontSize = 12;
            Font font = overlay.getLabelFont();

        **The raise is at the first statement and not at the dialog**, which is the whole of
        the ruling: every widget below wants a value these six lines read, so a dialog built
        without them would be six defaults wearing an image's clothes. `roi_defaults_dialog.
        show_dialog` stops at `generic_dialog.layout` instead, and the difference is worth
        keeping straight — that row has its values and cannot draw them; this one can draw
        anything and has no values.

        Everything the six widgets would need is already built: `generic_dialog.add_choice`,
        `add_checkbox`, `add_dialog_listener` and `get_checkboxes`, and
        `roi_defaults_dialog.get_color_name` is `Colors.getColorName`, transcribed there for
        `Roi Defaults...`' own Choice. So the absence is exactly five fields deep and the
        refusal names five fields.
        """
        raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED} yet")


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers and the argument the command table sends. Read off
#: `docs/wayfinder/command-inventory-props.tsv` (`overlay11="Labels...",ij.plugin.
#: OverlayLabels`), whose bare class name is an argument of `""`.
#:
#: **Not `MENU_ROWS`, and there is no `MENU_COMMAND` either** — `roi_defaults_dialog.LABELS`
#: is the precedent: `MENU_ROWS` is the table of labels a click *runs*, and this one does
#: not. Kept because `MENU_GAPS` cannot record the argument and the argument is the evidence
#: that `run`'s `arg` is dead.
LABELS = {"Labels...": ""}

#: One entry, one row. The sentence names `an overlay's label properties` and nothing else a
#: `command_survey.MECHANISM_NAMES` pattern matches, which
#: `tests/test_command_registry.py`'s
#: `test_the_patterns_are_disjoint_over_every_live_refusal` requires — the painter absence
#: under it is named in the module docstring rather than here, which is
#: `roi_defaults_dialog.MENU_GAPS`' own arrangement for the toolbar.
MENU_GAPS = {"Labels...": NOT_TRANSCRIBED}
