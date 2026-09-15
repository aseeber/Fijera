"""TRANSCRIPTION — ij/plugin/frame/ColorPicker.java, `Image > Color > Color Picker...`.

414 lines over three classes, one row, and **the refusal is at statement one** for
`memory_monitor`'s reason: this class's `run` is its constructor and the constructor opens
`super("CP")`, a `ij.plugin.frame.PlugInDialog` (`PlugInDialog.java:11`). So
[#335](https://github.com/aseeber/PyFiji/issues/335) files the row under **a non-image
top-level window**, and adds no vocabulary.

THE LABEL AND THE TITLE ARE DIFFERENT WORDS, AND THE CELL RECORDS BOTH
======================================================================
`command-effects.tsv:176` reads `wins=Results>Results|CP; dlg=ColorPicker[CP]` — the row
is drawn `Color Picker...` and the window it opens is called **`CP`** (`:25`). That is the
same shape `ij1/memory_monitor.py` found (`Monitor Memory...` opening `Memory`), and it is
why a census that joined rows to windows on the label would find neither.

45 ms and 42 ms on the two specimens, no image touched, and the tier is **invariant** —
`run_order_tiers.SETTLED` records it as *"read as the singleton dialog and measured as the
dismisser's poll; now invariant"*, so the specimen-dependence #163 saw was the reference's
own shape. The singleton is `:19`'s `private static ColorPicker instance` and `:26-29`'s
`toFront`, the same two lines `ij1/channels.py` has.

IT IS NOT ONLY A WINDOW, AND THAT IS WORTH KNOWING BEFORE ANYONE PRICES THE ROW
===============================================================================
`ColorGenerator extends ColorProcessor` (`:79`), so the palette this row displays is drawn
into an `ImageProcessor` PyFiji has most of: `drawColors` (`:89-124`) is `setRoi`/`fill`
over a 110x320 grid, a hue-saturation sweep through `Color.getHSBColor`, and `drawRamp`,
`resetBW`, `flipper` and `drawSpectrum` beside it. **That half is arithmetic and the
window is not**, which is the opposite balance from `ij1/channels.py`, whose subject is
entirely widgets.

Two consequences, written down here because they were read off the source once:

* `setAntialiasedText(true)` (`:86`) is set on the generator and nothing in `drawColors`
  draws a string, so the flag is inert for this row. It matters for `ColorCanvas`, which
  paints the hex value over the swatch under the pointer.
* the palette is not a LUT. `ij1/lut.py` and `ij1/lut_loader.py` build 256-entry tables;
  this is a 110x320 `ColorProcessor` whose pixels are a picture of colours, and nothing in
  either file reads it.

WHAT IS NOT TRANSCRIBED
=======================
Everything, and it is all below `super`. In the constructor's order: the `instance`
singleton and `toFront` (`:26-29`), `Prefs.getGuiScale` (`:30`), `WindowManager.addWindow`
(`:32`), `addKeyListener(IJ.getInstance())` (`:35`), the `BorderLayout` (`:36`), the
`ColorGenerator` and its `drawColors` (`:37-38`), the `ColorCanvas` (`:39`), the
`BoxLayout` panel (`:40-42`), the read-only hex `TextField` seeded from
`Toolbar.getForegroundColor()` (`:43-48`), `setResizable`/`pack` (`:50-51`), the remembered
location (`:52-56`) and `show()` (`:57`).

Then the two class-level methods: `close` (`:60-65`), which writes `cp.loc` back to the
preferences file and fires `IJEventListener.COLOR_PICKER_CLOSED` — a notification
`ij1/event_listener.py` already refuses under *a listener registry* — and the static
`update` (`:67-75`), which is how `ij.gui.Toolbar` pushes a colour change into this window.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

#: `:25`'s `super("CP")`. **Not `Color Picker...`**: the row's label and the window's title
#: differ here, which is `memory_monitor.WINDOW_TITLE`'s finding a second time and is what
#: the committed cell's `wins=...|CP` column is naming.
WINDOW_TITLE = "CP"

#: `:18`, and the key `close` writes. `docs/wayfinder/ij-prefs-audit.md` is the census of
#: that file. **The committed cell does not carry it**, where `Monitor Memory...`'s does
#: (`command-effects.tsv:394`'s `prefs=(+.memory.loc=...)`): this window was still up when
#: the reading was taken — `wins` still names `CP` — so the sweep recorded before it
#: dismissed and `close` had not run. Two rows, one preference shape, and the difference
#: is [#210](https://github.com/aseeber/PyFiji/issues/210)'s ordering rather than the
#: classes.
LOC_KEY = "cp.loc"

#: `:14-17` — the swatch grid the `ColorGenerator` fills, so the window is
#: `5*22 = 110` by `20*16 + 2 = 322` at `Prefs.getGuiScale()` of 1, which is the scale
#: `ij1/gui.py` measures on the team's install. Declared for `memory_monitor.WIDTH`'s
#: reason: a later reader finding them absent would have to guess whether that was a
#: reading or an oversight.
COLOR_WIDTH = 22
COLOR_HEIGHT = 16
COLUMNS = 5
ROWS = 20

#: `:13`, `public static int ybase` — the two-pixel offset `ColorGenerator` starts its fill
#: at (`:93`) and every swatch is placed against (`:117`). Public and static because
#: `ColorCanvas` reads it back when it converts a click to a swatch.
YBASE = 2

#: The mechanism this row waits on, at statement one. One sentence naming one mechanism,
#: `memory_monitor.NOT_TRANSCRIBED_SENTENCE`'s rule — the palette, the canvas and the hex
#: field are named in this module's docstring and not in the refusal.
NOT_TRANSCRIBED_SENTENCE = (
    "a non-image top-level window for ij.plugin.frame.PlugInDialog, which this class "
    "extends (ColorPicker.java:12) and whose constructor is this class's first statement "
    "(:25, super(\"CP\")) — everything else in the class is below it, including the "
    "110x322 ColorGenerator whose drawColors paints the swatch grid (:37-38) and the "
    "ColorCanvas that turns a click on it into a foreground colour (:39)")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `memory_monitor._refuse`'s contract; see `thread_lister._refuse`.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


class ColorPicker:
    """ColorPicker, ColorPicker.java:12-77. A `PlugInDialog` whose `run` is its
    constructor.
    """

    def run(self, arg):
        """The constructor, ColorPicker.java:24-58, entered as `Executer` enters it.

        A `run` method rather than an `__init__`, `memory_monitor.MemoryMonitor.run`'s
        reason: the door `executer` opens, and a refusal inside an object's initialisation
        is one a caller cannot catch as a row's answer.
        """
        _refuse()                                                      # :25


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. `IJ_Props.txt` `color12="Color Picker...[K]"`, whose
#: `[K]` is a props-file shortcut `Menus` parses out and redraws from a key code
#: (`Menus.java:1523`), so the command table's key is the bracketless `Color Picker...` —
#: which is the label `command-effects.tsv:176` joins on. The accelerator is
#: `Ctrl+Shift+K`, read off `command-inventory.tsv:325`'s drawn `key` column rather than
#: inferred from the capital in the bracket.
MENU_GAPS = {
    "Color Picker...": NOT_TRANSCRIBED_SENTENCE,      # IJ_Props.txt color12 · Ctrl+Shift+K
}
