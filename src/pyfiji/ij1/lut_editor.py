"""TRANSCRIPTION — ij/plugin/LUT_Editor.java, `Image > Color > Edit LUT...`.

480 lines over two classes, one row, and **the arm the reference measured never draws a
pixel.** `GenericDialog.showDialog` under macro options is `dispose(); return;`
(`GenericDialog.java:1506-1512`) and `wasCanceled` stays false, so `:62`'s test fails and
`:66`'s `applyLUT()` runs — which is the whole of what `command-effects.tsv:175` recorded, on
both ADR 0014 specimens, in 7 ms and 19 ms. The 192×192 grid of colour swatches that gives this
row its name is on the other arm.

THE COMMITTED CELL IS THREE FIELDS AND THE ROW'S OWN PRODUCT IS NOT ONE OF THEM
===============================================================================
`command-effects.tsv:175`'s after-side is `img.dmin`, `img.dmax` and `img.thr`, and
`command_effects.js`' `KEYS` (`:1157`) holds `img.lut` as well — sampled on both passes, and
absent from the union because **it did not move**. `applyLUT` (`:428-430`) builds a *new*
`IndexColorModel` out of the *same* three byte arrays, so `lutStr` digests identical bytes.
`docs/wayfinder/lut-editor-reference.tsv`'s `row/*/post.lut` is `pre.lut` on all five
specimens, and `tests/test_lut_editor.py` asserts the equality rather than leaving the absence
to be read as an oversight.

What the cell does record is a side effect two classes down: `ImageProcessor.setColorModel`
ends `minThreshold = NO_THRESHOLD` (`:196`), so installing a palette identical to the one
already there **clears the threshold**. Both specimens carried one, and both lost it.

THE 16-BIT ARM IS THE ONLY STATEMENT THAT MOVES A NUMBER
=========================================================
`:30-33` is `imp.getProcessor().resetMinAndMax(); imp.updateAndDraw();` for anything that is
not 8-bit, and on specimen b that is `60000..65535 -> 61000..62294` — the data range of slice
one, because `ShortProcessor.findMinAndMax` walks one processor's pixels. It also clears the
threshold on its own (`ShortProcessor.java:282-286` ends `resetThreshold()`), so the 16-bit
cell's `img.thr` had already gone before `applyLUT` cleared it again. Specimen a's did not:
`ByteProcessor.resetMinAndMax` is never reached on the 8-bit arm at all.

WHAT IS BUILT, AND WHAT THE DIALOG ARM WAITS ON
===============================================
Everything `run`'s macro arm reaches, and everything `ColorPanel` computes: the three scaling
methods, the ramp, the inversion, the status-bar string, the hit test, the palette install and
the restore. What refuses is the dialog at `:42-60`, and it refuses **twice on the same name**:

* `:59` is `gd.addPanel(panel, GridBagConstraints.CENTER, new Insets(10, 0, 0, 0))` over a
  `Panel` holding the `ColorPanel` and a 4×1 `GridLayout` of four `Button`s. ~~*"`ij1/
  generic_dialog.py` has every field this dialog asks for — which is none — and no way to put
  a component between them."*~~ — [#553](https://github.com/aseeber/PyFiji/issues/553) built
  that way, and the statement is still refused: what cannot be made is the `ColorPanel`, a
  `Panel` subclass with a `paint` of its own.
* `mouseReleased:200-226` opens one or two `ij.gui.ColorChooser`s, and `ColorChooser.getColor`
  is three `addSlider` calls and then `gd.addPanel(panel, ...)` at `ColorChooser.java:45` over
  a second painted `Panel`. So the grid and the thing a click on the grid opens are **the same
  mechanism** — and what that mechanism is turns out not to be the dialog method both call:
  that one is nine statements and #553 wrote them.

The row is still **built**, because `executer.is_built` asks what the *recorded* click does:
this one runs to `:69` and completes. `channel_arranger.PANEL_ABSENT` is the precedent one row
over — same submenu, same mechanism, same ruling — and `gel_analyzer.BUILT_LABELS` states it:
*"what puts a label here is that the click `command-effects.tsv` recorded completes"*.

THE REFUSAL IS PLACED WHERE THE WIDGET WOULD BE BUILT, NOT WHERE ij1 CALLS `addPanel`
======================================================================================
(This heading is the one #553 cited from `ij1/batch_converter.py` when it had to decide
where that row's refusal goes now that the method exists. It was written here first.)

ij1 calls `addPanel` unconditionally and then finds out at `:60` whether anything will be
shown; under macro options the call succeeds and the component is disposed unpainted. So the
faithful statement is not *"`:59` raises"* — it is that **PyFiji cannot build the widget `:59`
adds, and under macro options no widget is built by anybody**. `run` therefore tests
`gd.macro`, which is `Macro.getOptions()!=null` latched in the constructor
(`GenericDialog.java:120-121`), and raises only on the arm where something would go on screen.
A transcription that raised at `:59` regardless would refuse the very cell this module
reproduces.

WHAT IS NOT TRANSCRIBED
=======================
* `paint:442-474` — the grid itself: 256 `fillRect`s, a `drawRect` and two `drawLine`s per
  cell, in `java.awt.Graphics2D`, which is the mechanism `ij1/lut_viewer.py` refuses on one
  row over. Below the dialog refusal, and it has no `Graphics` to be handed.
  **Two of its three arms would be wrong on screen if it were built**: `:459` measures the
  right-hand edge with `(y*entryWidth)+entryHeight` and `:468` the top edge with
  `(x*entryWidth), (y*entryWidth)` — `entryWidth` where the axis is `y` — which is invisible
  only because the two constants are both 12 (`:93`).
* `mousePressed`/`mouseReleased`/`mouseDragged`/`mouseMoved` (`:180-254`) — the pointer, and
  the `ColorChooser` above.
* `open:270-275` and `save:73-76` — the `Open...` and `Save...` buttons, which are
  `IJ.run("LUT... ")` and `IJ.run("LUT...")`: *other menu rows*, reached through a button this
  module does not build. `ij1/lut_loader.py` answers the first and
  `ij1/lut_writer.py` the second, so both would work the day the panel does.
* `resize:304-323` — the `Set...` button's own `GenericDialog`. Its two fields are an
  `addNumericField` and an `addChoice`, which `ij1/generic_dialog.py` has; what it does not
  have is the button that opens it. The arithmetic behind it — `scale` and all three methods —
  is here, so the day the `ColorPanel` lands this dialog is four lines. (~~*"the day `addPanel`
  lands"*~~ — it landed at #553 and this sentence was one of the four in the tree that went
  stale with it.)
* `Recorder.suspendRecording`/`resumeRecording` (`:40`, `:61`) — a per-thread suspend count
  `ij1/recorder.py:114` names among what it does not transcribe. There is nothing to suspend:
  the whole `Recorder` is a refusal shell, so the two calls have no observable here rather
  than an approximated one.
* `ImagePlus.getChannelProcessor` (`:120`, `:278`, `:429`) — `ImagePlus.java:393-395` is
  `return getProcessor()` and `imp.color_model` is that; `CompositeImage.java:123-128` returns
  `cip[currentChannel]` in COMPOSITE mode, and ADR 0007 has no per-channel processor to be
  that. The divergence is confined to a COMPOSITE-mode composite, which neither ADR 0014
  specimen is.
"""
from __future__ import annotations

import math

import numpy as np

from pyfiji.ij1 import image_processor, spline_fitter
from pyfiji.ij1.ij import IJ, d2s
from pyfiji.ij1.lut import NAME_KEY, Lut
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

# ---------------------------------------------------------------------------
# The literals. Every one of these is a cell of `docs/wayfinder/lut-editor-reference.tsv`'s
# `literal` group, read off the class by reflection rather than copied out of the source.

#: `:93`. `static final int entryWidth=12, entryHeight=12` — one declaration, two names, and
#: `paint` confuses them twice (see the module docstring).
ENTRY_WIDTH = 12
ENTRY_HEIGHT = 12

#: `:94-95`. Not final and not static: `resize` never touches them, so the grid is 16×16
#: whatever the map size, and the entries past `mapSize` are painted light grey (`:450-452`).
ROWS = 16
COLUMNS = 16

#: `:105`. The `Scale Using:` choice, in the dialog's order.
CHOICES = ("Replication", "Interpolation", "Spline Fitting")

#: `:42`, and all three `IJ.showMessage` titles as well.
TITLE = "LUT Editor"

#: `:44-53`, in the order `buttonPanel` adds them, and `:43`'s layout.
BUTTONS = ("Open...", "Save...", "Set...", "Invert...")
BUTTON_GRID = "4x1 gap 0,5"

#: `:59`'s `new Insets(10, 0, 0, 0)`, as the reference spells it.
PANEL_INSETS = "10,0,0,0"

#: The three `IJ.showMessage` bodies: `:22`, `:27`, `:37`.
NO_IMAGES = "No images are open"
RGB_MESSAGE = "RGB images do not use LUTs"
MAP_SIZE_MESSAGE = "LUT must have 256 entries"

#: `:68-69`, leading space included — the suffix is `endsWith`-tested before it is appended,
#: so editing an already-edited LUT does not stack a second one.
EDITED_SUFFIX = " (edited)"

#: `:306-307`, the `Set...` dialog's two field labels. Kept because the dialog they belong to
#: is four lines away from existing and its labels are what a macro would key on.
RESIZE_NUMERIC = "Number of Colors:"
RESIZE_CHOICE = "Scale Using:"

#: `:106`. **A static**, so a `Set...` that chose Spline Fitting leaves every later edit — and
#: every later *image* — on that method for the life of the session. Module state here for the
#: same reason, and `default_scale_method()` is the pristine value a test can ask for.
_SCALE_METHOD = CHOICES[1]

#: The dialog arm, named where the arm is. Not a `MENU_GAPS` entry and therefore not a
#: `command_survey.MECHANISM_NAMES` name: the row this module registers is built — its measured
#: click runs to `:69` — so declaring a mechanism here would put a name in the queue with no
#: refused row behind it. `channel_arranger.PANEL_ABSENT`'s rule, and its wording.
#:
#: **Narrowed by [#553](https://github.com/aseeber/PyFiji/issues/553)**, alongside
#: `channel_arranger.PANEL_ABSENT` and for its reason: `addPanel` is built, so the clause
#: about the method had to go and the clause about the `ColorPanel` is the whole absence.
#: The four `Button`s are now makeable — `generic_dialog.new_button` takes a label and a
#: listener, and these four have `LUT_Editor`'s own — but the 192x192 swatch grid they sit
#: under is a `Panel` subclass that paints itself, which is the same kind of thing one
#: module over and the same reason it survives.
PANEL_ABSENT = (
    "ij.plugin.frame.LUT_Editor.ColorPanel, the 192x192 swatch grid Edit LUT... hands to its "
    "dialog at LUT_Editor.java:59 beside a 4x1 GridLayout of four Buttons: an AWT Panel "
    "subclass that paints one 12-pixel swatch per LUT entry with java.awt.Graphics (:442-474) "
    "and opens an ij.gui.ColorChooser under the pointer (:200-226) -- and ColorChooser."
    "getColor hands a second painted Panel to a dialog of its own at ColorChooser.java:45, "
    "so the grid and the picker are one mechanism")

# **`MESSAGE_ABSENT` is gone**, removed by
# [#509](https://github.com/aseeber/PyFiji/issues/509). The three guards — `:22` no image,
# `:27` an RGB image, `:37` a LUT that is not 256 entries long — are transcribed, and this
# module is the one in that ticket's sweep where the correction is largest, because it had
# **three** sites behind one sentence:
#
#     a modal message box for IJ.showMessage, which LUT_Editor reaches three times (:22 no
#     image, :27 an RGB image, :37 a LUT that is not 256 entries long) and which neither ADR
#     0014 specimen reaches: both are single-channel grey stacks with a 256-entry palette
#
# Its comment added *"`IJ.showMessage` is a raw modal `java.awt.Dialog` with no stand-in here
# ... `ij.py`'s ruling, `contrast_enhancer.py`'s wording"*, and that is the whole defect in one
# line: a ruling about `ij.gui.MessageDialog` was quoted as a ruling about `IJ.showMessage`,
# and then **quoted again from a module that had quoted it**, so one misreading reached three
# raise sites through two hops. The `IJ.error` half is untouched and is still why none of the
# three could be redirected. The last clause — that neither specimen reaches any of them —
# stands, and is why this correction moves no reference cell.


def default_scale_method() -> str:
    """`:106`'s field initialiser, which the live static drifts away from.

    Separate from `_SCALE_METHOD` so a test can ask what ij1 starts at without reading a
    value some earlier case parked.
    """
    return CHOICES[1]


def preferred_size() -> tuple[int, int]:
    """getPreferredSize, LUT_Editor.java:136-138 — `columns*entryWidth by rows*entryHeight`."""
    return (COLUMNS * ENTRY_WIDTH, ROWS * ENTRY_HEIGHT)


def minimum_size() -> tuple[int, int]:
    """getMinimumSize, LUT_Editor.java:140-142 — the same pair, spelled again."""
    return (COLUMNS * ENTRY_WIDTH, ROWS * ENTRY_HEIGHT)


# ---------------------------------------------------------------------------
# Java's narrowing, which Python's `int()` is not


def _jbyte(value: float) -> int:
    """`(byte) aDouble`, read back through `&255` — which is every read in this class.

    Java narrows in two steps: double→int saturates (NaN gives 0, ±∞ give the int extremes)
    and int→byte keeps the low eight bits. Both matter here: `scaleUsingSplineFitting`
    clamps to `0..255` *before* the cast and `colorRamp` does not, so a ramp whose step
    overshoots wraps rather than clipping.
    """
    if value != value:                                    # NaN → 0
        return 0
    if value >= 2147483647.0:
        truncated = 2147483647
    elif value <= -2147483648.0:
        truncated = -2147483648
    else:
        truncated = int(value)                            # toward zero, as Java's cast is
    return truncated & 255


def _jround(value: float) -> float:
    """`Math.round(double)`, whose result is a `long` and is then widened again at `:396`.

    `floor(x + 0.5)`, with NaN answering 0 and the infinities answering the `long` extremes —
    which `:397`'s clamp then turns into 0 and 255. That pair is not decorative: the whole
    `scale/SplineFitting/256->128` block of the reference is an all-zero palette, because
    colliding knots make every `evalSpline` NaN.
    """
    if value != value:
        return 0.0
    if value == math.inf:
        return float(2 ** 63 - 1)
    if value == -math.inf:
        return float(-(2 ** 63))
    return float(math.floor(value + 0.5))


def _trunc_div(numerator: int, denominator: int) -> int:
    """Java's `/` on ints, which truncates toward zero where Python's `//` floors.

    Reachable: `getMouseZone` divides the pointer's coordinates, and a drag that leaves the
    component to the left or above delivers negative ones.
    """
    quotient = abs(numerator) // abs(denominator)
    return quotient if (numerator >= 0) == (denominator > 0) else -quotient


# ---------------------------------------------------------------------------
# The three scaling methods, as module functions
#
# ij1 has them as instance methods reading `this.mapSize` and the `scaleMethod` static. Here
# both are parameters, because `applyLUT` calls `scale` with arrays that are **not** the
# panel's (`:426`) and a reader should not have to work out which store each argument is.


def scale_using_replication(reds, greens, blues, new_size: int, map_size: int) -> None:
    """scaleUsingReplication, LUT_Editor.java:336-351 — nearest-below, in place.

    The copy at `:337-344` is `byte[256]` whatever `mapSize` is, so growing a short map reads
    zeros from the tail only if `(int)(i*mapSize/newSize)` ever reaches past it, which it
    cannot. Shrinking is what this method is for and it is also what `scale:328` sends *every*
    method here for.
    """
    reds2 = [0] * 256                                     # :337
    greens2 = [0] * 256                                   # :338
    blues2 = [0] * 256                                    # :339
    for i in range(map_size):                             # :340-344
        reds2[i] = reds[i]
        greens2[i] = greens[i]
        blues2[i] = blues[i]
    for i in range(new_size):                             # :345
        index = int(i * (map_size / new_size))            # :346
        reds[i] = reds2[index]                            # :347
        greens[i] = greens2[index]                        # :348
        blues[i] = blues2[index]                          # :349


def scale_using_interpolation(reds, greens, blues, new_size: int, map_size: int) -> None:
    """scaleUsingInterpolation, LUT_Editor.java:353-375 — linear between neighbours.

    `scale = (mapSize-1)/(newSize-1)` in **double**, and `i2 = i1+1` is clamped at the top
    (`:368`) rather than the fraction being forced to zero — so the last entry is
    `(1-f)*r[n-1] + f*r[n-1]`, which is `r[n-1]` for any `f`. That is why growing a map always
    ends on the source's last colour exactly.
    """
    r = [reds[i] & 255 for i in range(map_size)]          # :354-361
    g = [greens[i] & 255 for i in range(map_size)]
    b = [blues[i] & 255 for i in range(map_size)]
    scale_factor = (map_size - 1) / (new_size - 1)        # :362
    for i in range(new_size):                             # :365
        i1 = int(i * scale_factor)                        # :366
        i2 = i1 + 1                                       # :367
        if i2 == map_size:                                # :368
            i2 = map_size - 1
        fraction = i * scale_factor - i1                  # :369
        reds[i] = _jbyte((1.0 - fraction) * r[i1] + fraction * r[i2])      # :371
        greens[i] = _jbyte((1.0 - fraction) * g[i1] + fraction * g[i2])    # :372
        blues[i] = _jbyte((1.0 - fraction) * b[i1] + fraction * b[i2])     # :373


def scale_using_spline_fitting(reds, greens, blues, new_size: int, map_size: int) -> None:
    """scaleUsingSplineFitting, LUT_Editor.java:377-403 — three natural cubic splines.

    The knots are `xValues[i] = (int)(i*newSize/(mapSize-1))` (`:389`) and the evaluation
    points are the plain integers `0..newSize-1` (`:396`), so the fit is over a *stretched*
    domain and read back on the unstretched one. Growing works because `newSize/(mapSize-1)`
    is then above one and the knots stay distinct; **shrinking makes them collide**, and
    `ij.measure.SplineFitter` divides by their difference without checking — the whole palette
    comes back zero. `scale:328` is the only reason no caller meets it.

    `:397` is three statements on one line per channel — `if (v<0.0) v=0.0; if (v>255.0)
    v=255.0; reds[i] = (byte)v;` — so the clamp is real and the wrap `colorRamp` can produce
    is not available here.
    """
    reds2 = [reds[i] & 255 for i in range(map_size)]       # :379-386
    greens2 = [greens[i] & 255 for i in range(map_size)]
    blues2 = [blues[i] & 255 for i in range(map_size)]
    x_values = [int(i * new_size / (map_size - 1)) for i in range(map_size)]   # :387-391
    sf_reds = spline_fitter.SplineFitter(x_values, reds2, map_size)            # :392
    sf_greens = spline_fitter.SplineFitter(x_values, greens2, map_size)        # :393
    sf_blues = spline_fitter.SplineFitter(x_values, blues2, map_size)          # :394
    for i in range(new_size):                                                  # :395
        v = _jround(sf_reds.eval_spline(x_values, reds2, map_size, i))         # :396
        v = 0.0 if v < 0.0 else (255.0 if v > 255.0 else v)                    # :397
        reds[i] = _jbyte(v)
        v = _jround(sf_greens.eval_spline(x_values, greens2, map_size, i))     # :398
        v = 0.0 if v < 0.0 else (255.0 if v > 255.0 else v)                    # :399
        greens[i] = _jbyte(v)
        v = _jround(sf_blues.eval_spline(x_values, blues2, map_size, i))       # :400
        v = 0.0 if v < 0.0 else (255.0 if v > 255.0 else v)                    # :401
        blues[i] = _jbyte(v)


def scale(reds, greens, blues, new_size: int, map_size: int, method: str) -> None:
    """scale, LUT_Editor.java:325-334 — the three-way dispatch, and its first test.

        if (newSize==mapSize) return;
        else if (newSize<mapSize || scaleMethod.equals(choices[0])) replication
        else if (scaleMethod.equals(choices[1])) interpolation
        else spline

    **`newSize<mapSize` is replication whatever `Scale Using:` says.** So two of the three
    choices are live in one direction only, and the reference records both the method called
    by name and the same pair through this function to say so — `scale/Interpolation/256->128`
    has one digest for the direct call and the *replication* digest for the dispatch.
    """
    if new_size == map_size:                              # :326-327
        return
    if new_size < map_size or method == CHOICES[0]:       # :328-329
        scale_using_replication(reds, greens, blues, new_size, map_size)
    elif method == CHOICES[1]:                            # :330-331
        scale_using_interpolation(reds, greens, blues, new_size, map_size)
    else:                                                 # :332-333
        scale_using_spline_fitting(reds, greens, blues, new_size, map_size)


def get_mouse_zone(x: int, y: int) -> int:
    """getMouseZone, LUT_Editor.java:144-149 — the hit test, and it has no bound.

        int horizontal = (int)x/entryWidth;
        int vertical = (int)y/entryHeight;
        return (columns*vertical + horizontal);

    A point below or to the right of the grid answers an index past the end of the map, and
    the clamping is `mouseReleased`'s (`:190-199`) rather than this method's. Module-level
    because it reads three constants and no instance state.
    """
    horizontal = _trunc_div(x, ENTRY_WIDTH)               # :145
    vertical = _trunc_div(y, ENTRY_HEIGHT)                # :146
    return COLUMNS * vertical + horizontal                # :147-148


# ---------------------------------------------------------------------------


class ColorPanel:
    """ColorPanel, LUT_Editor.java:92-480 — the class minus its `java.awt.Panel` half.

    Three stores and they are not interchangeable: `colors` is what `colorRamp` reads at its
    two ends and `paint` draws, `reds`/`greens`/`blues` is what every scaling method writes
    and `applyLUT` installs, and the image's own palette is what `setup` and `update_lut`
    read. ij1 keeps all three and copies between them by hand at `:175-176`, `:284-285`,
    `:298-299` and `:319-320`; so does this.
    """

    def __init__(self, imp):
        """ColorPanel(ImagePlus), LUT_Editor.java:109-111 → setup:113-134.

        `setup`'s null arm (`:114-117`) is `IJ.noImage()`, which with no ImageJ instance is
        `System.exit(0)` (`IJ.java:1810-1811`) — an ending, not a refusal, and the reason
        `tools/lut_editor_reference.js` never passes one. `run` guards at `:21` so no menu
        click reaches it; a caller that does gets ij1's own question back rather than an exit.
        """
        if imp is None:                                   # :114-116
            raise ValueError("ColorPanel: there are no images open (IJ.noImage, :115)")
        self.imp = imp                                    # :118
        self.bit_depth = imp.bit_depth()                  # :119
        # `:120-122`. `getChannelProcessor().getColorModel()` — see the module docstring on
        # the one arm where that is not `getProcessor()`.
        cm = imp.color_model                              # :121
        self.origin = cm                                  # :122
        self.map_size = len(cm.palette)                   # :123
        self.reds = [0] * 256                             # :124
        self.greens = [0] * 256                           # :125
        self.blues = [0] * 256                            # :126
        # `:127-129`. `IndexColorModel.getReds(byte[])` writes `getMapSize()` entries and
        # leaves the rest of a longer array alone — which is why a 40-entry palette arrives
        # here as 40 colours followed by 216 zeros, and the reference's `short` specimen
        # digests exactly that.
        self._read_palette(cm)
        # `:130-131`'s `addMouseListener`/`addMouseMotionListener` are the pointer, refused.
        self.colors = [None] * 256                        # :96
        for index in range(self.map_size):                # :132-133
            self.colors[index] = (self.reds[index] & 255, self.greens[index] & 255,
                                  self.blues[index] & 255)
        self.initial_c = -1                               # :102
        self.final_c = -1                                 # :102
        self.update_lut_pending = False                   # :104
        self.scale_method = _SCALE_METHOD                 # :106, the static, read once

    def _read_palette(self, cm) -> None:
        """`cm.getReds(reds); cm.getGreens(greens); cm.getBlues(blues);` — three calls, once."""
        palette = cm.palette
        for i in range(len(palette)):
            self.reds[i] = int(palette[i, 0])
            self.greens[i] = int(palette[i, 1])
            self.blues[i] = int(palette[i, 2])

    def get_map_size(self) -> int:
        """getMapSize, LUT_Editor.java:476-478 — the value `run:36` refuses on."""
        return self.map_size

    def color_ramp(self) -> None:
        """colorRamp, LUT_Editor.java:151-178 — a linear fill between two chosen entries.

        **Single precision, and it is load-bearing.** `float difference` and `float rstep`
        (`:157`, `:160`) make the step a 32-bit float, so `start + (index-initialC)*rstep` is
        evaluated at `float` and narrowed to a byte — a sweep computed at double would differ
        in the last entry of a ramp whose step is not exactly representable.

        `:152-156` swaps the two ends **in place**, so a drag from a high entry to a low one
        leaves `initialC` and `finalC` the other way round for whoever reads them next; the
        reference records both after the call for that reason.
        """
        if self.initial_c > self.final_c:                 # :152-156
            self.initial_c, self.final_c = self.final_c, self.initial_c
        initial, final = self.initial_c, self.final_c
        difference = np.float32(final - initial + 1)      # :157
        for channel, store in ((0, self.reds), (1, self.greens), (2, self.blues)):
            start = self.colors[initial][channel] & 255   # :158, :164, :170
            end = self.colors[final][channel] & 255       # :159, :165, :171
            step = np.float32(end - start) / difference   # :160, :166, :172
            for index in range(initial, final + 1):       # :161-162, :167-168, :173-174
                store[index] = _jbyte(
                    float(np.float32(start) + np.float32(index - initial) * step))
        for index in range(initial, final + 1):           # :175-176
            self.colors[index] = (self.reds[index] & 255, self.greens[index] & 255,
                                  self.blues[index] & 255)
        # `:177`'s `repaint()` is the grid, refused.

    def get_index(self, index: int) -> str:
        """getIndex, LUT_Editor.java:256-268 — the status-bar string, and its two arms.

        8-bit answers the index alone; anything else answers the index and the *calibrated*
        value the display range maps it onto, at two decimals when that range spans less than
        100 and none otherwise (`:266`). The range is the processor's, re-read every call, so
        the same entry reads differently after `run:31`'s `resetMinAndMax` than before it.
        """
        if self.bit_depth == 8:                           # :257-258
            return str(index)
        lo, hi = self.imp.display_range()                 # :260-261
        cal = self.imp.calibration                        # :262
        lo = cal.get_c_value(lo)                          # :263
        hi = cal.get_c_value(hi)                          # :264
        value = lo + (index / 255.0) * (hi - lo)          # :265
        digits = 2 if (hi - lo) < 100 else 0              # :266
        return f"{index} ({d2s(value, digits)})"          # :267

    def update_lut(self) -> None:
        """updateLut, LUT_Editor.java:277-286 — re-read the image's palette into the grid.

        The `Open...` button's other half: `open:270-275` runs the import row and sets a flag,
        and `paint` (`:443-446`) calls this before it draws. Nothing else calls it, so with
        the grid refused this method is reachable only from a caller of its own — which is
        what `docs/wayfinder/lut-editor-reference.tsv`'s `updatelut` group is.
        """
        cm = self.imp.color_model                         # :278
        if self.map_size == 0:                            # :279-280
            return
        self._read_palette(cm)                            # :281-283
        for i in range(self.map_size):                    # :284-285
            self.colors[i] = (self.reds[i] & 255, self.greens[i] & 255, self.blues[i] & 255)

    def invert(self) -> None:
        """invert, LUT_Editor.java:288-302 — reverse the *used* entries and install.

        The three buffers it allocates are `mapSize` long and it **replaces** the 256-long
        ones with them (`:297`), so a short map leaves this panel's stores short as well and
        `applyLUT`'s scale-up is what puts them back to 256. That is a state ij1 can only
        reach through `Set...` followed by `Invert...`, and the reference's `short` and `two`
        cases are it.
        """
        reds2 = [self.reds[self.map_size - i - 1] & 255 for i in range(self.map_size)]
        greens2 = [self.greens[self.map_size - i - 1] & 255 for i in range(self.map_size)]
        blues2 = [self.blues[self.map_size - i - 1] & 255 for i in range(self.map_size)]
        self.reds, self.greens, self.blues = reds2, greens2, blues2       # :297
        for i in range(self.map_size):                                    # :298-299
            self.colors[i] = (self.reds[i] & 255, self.greens[i] & 255, self.blues[i] & 255)
        self.apply_lut()                                                  # :300
        # `:301`'s `repaint()` is the grid, refused.

    def resize(self):
        """resize, LUT_Editor.java:304-323 — the `Set...` button's dialog.

        Refused at its first statement and not at `addPanel`'s: the two fields it asks for are
        an `addNumericField` and an `addChoice`, both of which `ij1/generic_dialog.py` has —
        what is absent is the **button**, which lives on the panel `run` cannot add. So this
        method is below the refusal rather than on it, and the arithmetic it would drive
        (`:314-322`: clamp to 2..256, `scale`, rebuild `colors`, `applyLUT`) is all here.
        """
        raise NotTranscribed(f"PyFiji has no {PANEL_ABSENT} yet")

    def cancel_lut(self) -> None:
        """cancelLUT, LUT_Editor.java:405-413 — put back the palette `setup` captured.

        `:411` sets `mapSize = 256` unconditionally, so a cancel after a `Set...` restores the
        length as well as the colours — and it does that **before** `applyLUT`, which is why
        the scale-up arm is not taken on the way out.

        `origin.getReds(reds)` writes `origin`'s own length into the current buffers, so a
        cancel after an `Invert...` on a short map would write 256 entries into a 40-long
        array. ij1 answers that with `ArrayIndexOutOfBoundsException` and so does this; it is
        unreachable, because `resize` is refused and nothing else shortens the buffers.
        """
        if self.map_size == 0:                            # :406-407
            return
        self._read_palette(self.origin)                   # :408-410
        self.map_size = 256                               # :411
        self.apply_lut()                                  # :412

    def apply_lut(self) -> None:
        """applyLUT, LUT_Editor.java:415-436 — the statement the recorded click is.

        Under 256 entries the used ones are copied into fresh 256-long buffers and grown by
        `scale` (`:417-427`); at 256 the three buffers are handed straight to the colour
        model, **aliased** (`:416`), which is ij1's and is why nothing here copies first.

        Three installs in ij1 and one here, and ADR 0007 is the reason: `ip.setColorModel`
        (`:430`), `CompositeImage.setChannelColorModel` (`:432`) and
        `imp.getStack().setColorModel` (`:434`) are three stores of one palette in ij1's model
        and one store in this one — `image_processor.set_color_model` writes the per-channel
        `Lut`s and the front colour model together. The composite line is kept, because
        `set_channel_color_model` is a *different* write: it goes through
        `setChannelLut(LUT)`, which puts the channel's own display range back over the new
        table.
        """
        reds2, greens2, blues2 = self.reds, self.greens, self.blues        # :416
        if self.map_size < 256:                                            # :417
            reds2 = [0] * 256                                              # :418
            greens2 = [0] * 256                                            # :419
            blues2 = [0] * 256                                             # :420
            for i in range(self.map_size):                                 # :421-425
                reds2[i] = self.reds[i]
                greens2[i] = self.greens[i]
                blues2[i] = self.blues[i]
            scale(reds2, greens2, blues2, 256, self.map_size, self.scale_method)   # :426
        palette = np.array(
            [[reds2[i] & 255, greens2[i] & 255, blues2[i] & 255] for i in range(256)],
            dtype=np.uint8)                                                # :428
        new_lut = Lut(palette)
        image_processor.set_color_model(self.imp, new_lut)                 # :429-430
        if self.imp.composite:                                             # :431-432
            from pyfiji.ij1 import composite_image

            composite_image.set_channel_color_model(self.imp, new_lut)
        # `:433-434` is `imp.getStack().setColorModel(cm)` for a non-composite stack, which
        # ADR 0007 makes the same store as `:430` — one palette per channel on the ImagePlus,
        # and no separate `ImageStack` colour model to write.
        self.imp.update_and_draw()                                         # :435


class LUT_Editor:                                     # noqa: N801 — ij1's own name
    """LUT_Editor, LUT_Editor.java:13-89. A `PlugIn` and an `ActionListener`."""

    def run(self, arg):
        """LUT_Editor.run, LUT_Editor.java:19-71.

        `WindowManager.getCurrentImage()` and **not** `IJ.getImage()` (`:20`), which is the
        difference between a null answer this method handles and one that ends the JVM.
        """
        imp = WindowManager.current_image                 # :20
        if imp is None:                                   # :21
            IJ.show_message(TITLE, NO_IMAGES)             # :22
            return                                        # :23
        bit_depth = imp.bit_depth()                       # :25
        if bit_depth == 24:                               # :26
            IJ.show_message(TITLE, RGB_MESSAGE)           # :27
            return                                        # :28
        if bit_depth != 8:                                # :30
            imp.reset_min_and_max()                       # :31
            imp.update_and_draw()                         # :32
        panel = ColorPanel(imp)                           # :35
        if panel.get_map_size() != 256:                   # :36
            IJ.show_message(TITLE, MAP_SIZE_MESSAGE)      # :37
            return                                        # :38
        # `:40`'s `Recorder.suspendRecording()` — see the module docstring: there is nothing
        # to suspend, and `ij1/recorder.py` already names the pair among its absences.
        from pyfiji.ij1.generic_dialog import GenericDialog

        gd = GenericDialog(TITLE)                         # :42
        # `:43-58` build a 4x1 `GridLayout` of four `Button`s and a `Panel` holding them
        # beside the grid. No widget of that is built here, and `:59` is where it would be
        # handed over — under macro options `showDialog` disposes the dialog unpainted, so
        # nothing is on screen on the arm the reference measured and the absence costs it
        # nothing. See the module docstring on why the test is `gd.macro` and not the line.
        if not gd.macro:                                  # :59
            raise NotTranscribed(f"PyFiji has no {PANEL_ABSENT} yet")
        gd.show_dialog()                                  # :60
        # `:61`'s `Recorder.resumeRecording()`, the other half of `:40`.
        if gd.was_canceled:                               # :62
            panel.cancel_lut()                            # :63
            return                                        # :64
        panel.apply_lut()                                 # :66
        lut_name = imp.get_prop(NAME_KEY)                 # :67
        if lut_name is not None and not lut_name.endswith(EDITED_SUFFIX):   # :68
            imp.set_prop(NAME_KEY, lut_name + EDITED_SUFFIX)                # :69

    def action_performed(self, source):
        """actionPerformed, LUT_Editor.java:78-88 — the four buttons.

        Below the refusal by construction: the buttons are on the panel `run` cannot add, so
        nothing can be their source. Kept as the one place that says what each is wired to,
        because three of the four (`open`, `save`, `resize`) are the class's only other doors
        and the fourth is fully built.
        """
        raise NotTranscribed(f"PyFiji has no {PANEL_ABSENT} yet")


#: Re-exported so callers and the survey spell the property key once. `LUT.nameKey` is
#: `CurrentLUT`, and `:67-69` is the only writer of it in this class.
__all__ = ["CHOICES", "ColorPanel", "LUT_Editor", "NAME_KEY", "scale", "get_mouse_zone"]


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. `IJ_Props.txt` `color11="Edit LUT...",ij.plugin.LUT_Editor`.
#:
#: **No `BUILT_LABELS`**, which `executer.is_built`'s `label not in rows` fallthrough makes the
#: right declaration for a one-label module: the click `command-effects.tsv:175` recorded runs
#: to `:69` here, and `docs/wayfinder/lut-editor-reference.tsv`'s `row` group is that cell's
#: three fields re-derived.
MENU_ROWS = {"Edit LUT...": ""}                       # IJ_Props.txt color11
MENU_COMMAND = LUT_Editor
