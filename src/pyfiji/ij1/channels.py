"""TRANSCRIPTION — ij/plugin/frame/Channels.java, `Image > Color > Channels Tool...`.

309 lines, one row, and **the refusal is at statement one** for `memory_monitor`'s reason:
this class's `run` is its constructor and the constructor opens `super("Channels")`, a
`ij.plugin.frame.PlugInDialog` (`PlugInDialog.java:11`). So
[#335](https://github.com/aseeber/PyFiji/issues/335) files the row under **a non-image
top-level window**, and adds no vocabulary.

`Channels` is the second of this submenu's two `PlugInDialog` rows —
`ij1/color_picker.py` is the other — and the pair is why the mechanism queue's largest
entry is the one it is: two of `Image > Color`'s six backlog rows are windows and neither
of them is a window PyFiji could draw without the other seventeen.

WHAT THE COMMITTED CELL SAYS, AND THE ONE TERM IT NO LONGER CARRIES
===================================================================
`command-effects.tsv:170` records `wins=Results>Results|Channels; dlg=Channels[Channels]`
on both specimens, 76 ms and 87 ms — a window with the same title as its class, and no
image touched. The row is **invariant** and that tier was argued over:
`run_order_tiers.SETTLED` has it as *"read as the singleton dialog and measured as the
dismisser's poll; now invariant"*, so the specimen-dependence #163 saw here was the
reference's own shape and not this class's.

The singleton is real, and it is `:47`'s `private static Channels instance` — a second
click calls `instance.toFront()` and returns before building anything (`:54-57`). What
#185's two-launch reference removed is the *cross-row* leak: `Make Composite`'s cell used
to carry this window because an earlier row in the same launch had opened it
(`run_order_tiers.SETTLED`'s last entry). One launch per specimen is what made both rows
readable.

WHAT IS NOT TRANSCRIBED
=======================
Everything, and it is all below `super`. In the constructor's order: the `instance`
singleton and `toFront` (`:54-57`), `WindowManager.addWindow` (`:59`), the `GridBagLayout`
and its `Insets` ladder (`:61-73`), the seven-item mode `Choice` (`:74-80`), the
`CompositeImage.MAX_CHANNELS`-capped checkbox column (`:82-94`), the two `TrimmedButton`s
(`:96-111`), `update()` (`:112`), the fourteen-item `PopupMenu` behind *More »*
(`:114-118`), `setResizable`/`GUI.scale`/`pack` (`:121-123`), the remembered location
(`:124-128`) and `show()` (`:129`).

Then the three methods the widgets call, which are the class's whole subject:

* `update` (`:132-163`) — reads `CompositeImage.getActiveChannels()` into the checkboxes
  and the mode into the `Choice`, and **closes and rebuilds itself** when the channel count
  changed (`:138-144`), because the checkbox column's length is fixed at construction.
  `ij1/composite_image.py` has the mode constants and `get_channel_lut`; the active-channel
  array has no reader here.
* `itemStateChanged` (`:184-...`) — the mode switch, which is `composite_image.set_mode`
  plus the promotion of a plain 1-channel image of 4 slices or fewer (`:188-189`).
* `actionPerformed` — the *More »* menu, whose fourteen items are fourteen other rows'
  commands run from this window. Two of them are this ticket's own (`Split Channels`,
  `Show LUT`) and `:14-15` is the whole list.

**The help string is 24 lines of HTML in a `public static final` field** (`:18-42`), and
`grep -rn "Channels.help" ij/` in the pinned tree answers with nothing at all — so the one
part of this class another class *could* read is read by none. It is shown by the *Help*
button four lines further down, which is inside the window this row cannot open. Not
transcribed and not declared below, because a string with no reader is not a mechanism.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

#: `:53`'s `super("Channels")`. **The label and the title agree here**, which is worth
#: saying only because `ij1/color_picker.py`'s do not: that row draws `Color Picker...` and
#: opens a window called `CP`. The committed cell's `dlg=Channels[Channels]` is
#: `class[title]`, so the pair reads the same twice for this row and twice differently for
#: the other.
WINDOW_TITLE = "Channels"

#: `:11-13` — the `Choice`'s seven items and the indices `itemStateChanged` switches on.
#: `---------` at index 3 is a divider `Choice` has no way to disable, so selecting it is a
#: live event ij1 answers by doing nothing. Declared for `memory_monitor.SIZE`'s reason: a
#: later reader finding them absent would have to guess whether that was a reading or an
#: oversight.
MODES = ("Composite", "Color", "Grayscale", "---------",
         "Composite Max", "Composite Min", "Composite Invert")

#: `:14-15` — the fourteen items of the *More »* popup, in ij1's order. Every one is
#: another menu row's label, and `-` at index 6 is a separator. Two of them,
#: `Split Channels` and `Show LUT`, are rows of this same ticket.
MORE_ITEMS = ("Make Composite", "Create RGB Image", "Split Channels", "Merge Channels...",
              "Show LUT", "Invert LUTs", "-", "Red", "Green", "Blue", "Cyan", "Magenta",
              "Yellow", "Grays")

#: The mechanism this row waits on, at statement one. One sentence naming one mechanism,
#: `memory_monitor.NOT_TRANSCRIBED_SENTENCE`'s rule — the popup, the checkbox column and
#: the mode switch are named in this module's docstring and not in the refusal.
NOT_TRANSCRIBED_SENTENCE = (
    "a non-image top-level window for ij.plugin.frame.PlugInDialog, which this class "
    "extends (Channels.java:9) and whose constructor is this class's first statement "
    "(:53, super(\"Channels\")) — everything else in the class is below it, including the "
    "GridBagLayout that sizes a checkbox column from the current image's channel count "
    "(:82-94) and the fourteen-item More » popup (:114-118)")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `memory_monitor._refuse`'s contract; see `thread_lister._refuse`.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


class Channels:
    """Channels, Channels.java:9-309. A `PlugInDialog` whose `run` is its constructor."""

    def run(self, arg):
        """The constructor, Channels.java:52-130, entered as `Executer` enters it.

        A `run` method rather than an `__init__`, `memory_monitor.MemoryMonitor.run`'s
        reason: the door `executer` opens, and a refusal inside an object's initialisation
        is one a caller cannot catch as a row's answer.
        """
        _refuse()                                                      # :53


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. `IJ_Props.txt` `color05="Channels Tool...[Z]"`, whose
#: `[Z]` is a props-file shortcut `Menus` parses out and redraws from a key code
#: (`Menus.java:1523`), so the command table's key is the bracketless `Channels Tool...` —
#: which is the label `command-effects.tsv:170` joins on. `commands.MENU_GAPS`' note on
#: `Put Behind [tab]` is the other half of that distinction.
#: The accelerator is `Ctrl+Shift+Z`, read off `command-inventory.tsv:318` rather than
#: inferred from the bracket: that row's `key` column is the drawn one and its `origin` is
#: `props`, so the capital in `[Z]` is what `Menus` turned into a shift.
MENU_GAPS = {
    "Channels Tool...": NOT_TRANSCRIBED_SENTENCE,     # IJ_Props.txt color05 · Ctrl+Shift+Z
}
