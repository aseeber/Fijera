"""TRANSCRIPTION — ij/plugin/ScaleBar.java, the bar and the label under a calibrated image.

`Analyze ▸ Tools ▸ Scale Bar...` (`IJ_Props.txt`'s `tools06`, no argument). Eight hundred
and sixty-two lines, of which the arithmetic that matters is thirty: six rectangles laid out
from one string width and one bar length, and both of those numbers come from somewhere
surprising.

TWO DEFECTS IN ij1, AND MEASURING INVERTS WHICH ONE COSTS ANYTHING
==================================================================

**The one you see first is free.** `createScaleBarOverlay:296` and `updateFont:424` both read

    String face = config.serifFont ? "Serif" : "SanSerif";

and `SanSerif` is not a family Java has — `new Font("SanSerif", …).getFamily()` answers
`Dialog`. So every non-serif scale bar ij1 has ever drawn asked for a font by a name with a
letter missing. Measured through `ImageProcessor.getStringWidth` itself rather than through
the font configuration, over 144 (size, style, label) combinations: **0 differing cells**. On
the Windows target ADR 0001 pins, `dialog` and `sansserif` both resolve to Arial
(`ij1/fonts.py`, ADR 0003), so the typo costs nothing and the port spells it the same way
ij1 does — `FACE` below — because a transcription that silently fixed it would be asserting
the measurement rather than recording it.

**The one you do not see throws a field away on every click.**
`ScaleBarConfiguration.updateFrom` (`:797-814`) copies sixteen fields from its model and
writes the seventeenth from a constant:

    this.location = locations[LOWER_RIGHT];                       # :805

not `model.location`. That method is *both* the copy constructor's body (`:793-795`) and what
`persistConfiguration:262` calls, so **Location is the one field of the Scale Bar dialog that
cannot persist**: choose `Upper Left`, press OK, open the dialog again and it says
`Lower Right`. Every other field — width, height, thickness, font size, colour, background,
all six checkboxes and `Label all slices` — comes back. Measured both ways in the
`config` and `persist` groups of `docs/wayfinder/scale-bar-reference.tsv`.

It is transcribed as ij1 wrote it. `update_from` below carries the constant and
`tests/test_scale_bar.py` asserts the field is *lost*, which is the only form of assertion
that a later "tidy-up" cannot satisfy by accident.

WHERE EVERY HORIZONTAL COORDINATE COMES FROM, AND WHY IT NEEDED A NEW TABLE
==========================================================================

`getHBoxWidthInPixels:359` and `setElementsPositions:534` both call
`ip.getStringWidth(getHLabel())`, and that method is not the advance sum:

    return (int)Math.max(fontMetrics.getStringBounds(s, fmGraphics).getWidth(),
                         rect.getX() + rect.getWidth());           ImageProcessor.java:1607

The second term is the **rasterized** ink box. Over the 144 combinations this row can reach,
it is the larger on 71 — so a port that shipped the advance sum alone would put the label one
pixel off on about half of its inputs and be exact on the rest. `image_processor.get_string_width` is the transcription
and `src/pyfiji/ij1/glyph_ink.txt` is the measured table behind it, which exists because the
box decomposes per character: 0 disagreements in 30,400 strings,
`tools/glyph_ink_reference.js`.

**And the number moves with the image under the text.** The flag that selects the ink table
is `antialiasedText`, which `setAntialiasedText` grants only to an 8-bit processor whose
display range is exactly 0..255, or to an RGB one (`ImageProcessor.java:1592-1595`) — and
`setupFontMetrics` forces it off for 16- and 32-bit (`:1406-1407`). `updateFont:419` asks for
it unconditionally. So `50 µm` at the default size measures **41 px** on a plain 8-bit image
and **40 px** on a 16-bit one, on a 32-bit one, and on an 8-bit one whose contrast has been
adjusted. The bar moves with it, because `hText.x` is centred on that width.

WHAT THE DEFAULT CLICK ACTUALLY DOES, WHICH IS NOT DRAW
=======================================================

`useOverlay` is **true** in the default configuration (`:785`), so an accepted dialog adds
`Roi`s to the image's overlay and touches no pixel. That is what makes the default row
reachable without drawing; `draw_overlay_on_processor` (`:612`) handles the non-overlay
burned-in path across 8-bit, 16-bit, 32-bit, and RGB planes for measured glyph sizes and
colors, while the overlay arm needs the **ruler** alone.

WHAT IS NOT TRANSCRIBED, each named rather than dropped
=======================================================

  * **The rotation of the vertical label**, `:336`'s `setAngle(90.0)`. The angle is carried on
    the `Roi` (`roi.Roi.angle`, added here) and `draw_overlay_on_processor` refuses rotated
    text (`angle != 0`), because neither `text_roi` nor `glyph_pixels` rasterizes a rotated
    box. A vertical bar's *bar* is exact; its label's box is the unrotated one.
  * **Partial coverage in `draw_overlay_on_processor`**: font sizes outside the measured
    atlases (`glyph_pixels.txt` `{9, 12, 14, 18}` for RGB, `glyph_pixels_grey.txt` for 8/16/32),
    Serif (`Times New Roman`) glyphs, un-antialiased `TextRoi`, non-greyscale 8-bit text ink or
    palette, and RGB text colors other than black/white (`text_blend.txt`).
  * **`imp.draw()`** — `update_and_draw()` is now called live (`update_scalebar`) to push
    updated slice pixels to `repaint_listener`; `ImagePlus.draw()` remains unbuilt.

`docs/wayfinder/scale-bar-rows.md` has the measurements
([#378](https://github.com/aseeber/PyFiji/issues/378)).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from pyfiji.ij1 import (
    fonts,
    generic_dialog,
    ij as ij_module,
    image_plus,
    image_processor,
    image_properties,
    image_stack,
    macro,
    roi as roi_module,
    roi_decoder,
    text_roi,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.raster_painter import RasterPainter

#: `:19`. The order is the dialog's and the indices below are ij1's own constants at `:20`.
LOCATIONS = ("Upper Right", "Lower Right", "Lower Left", "Upper Left", "At Selection")
UPPER_RIGHT, LOWER_RIGHT, LOWER_LEFT, UPPER_LEFT, AT_SELECTION = 0, 1, 2, 3, 4

#: `:21`. `getColor:540-551` maps them, and the mapping has a **hole**: index 1, `Black`, is
#: the only one with no branch, because `Color c = Color.black` is the initialiser the ladder
#: falls through to. So an unrecognised colour name draws black, which is what a macro with a
#: misspelt `color=` gets.
COLORS = ("White", "Black", "Light Gray", "Gray", "Dark Gray", "Red", "Green", "Blue",
          "Yellow")

#: `:22`. A **different order** from `COLORS` and one longer, because index 0 is `None`
#: meaning *no background*. `getBColor:554-566` has the same fall-through shape and its
#: initialiser is `Color.white`, so an unrecognised background name is white where an
#: unrecognised foreground is black.
BCOLORS = ("None", "Black", "White", "Dark Gray", "Gray", "Light Gray", "Yellow", "Blue",
           "Green", "Red")

#: `:23`. The order `getNextBoolean` reads them in, which `dialogItemChanged:700-715` depends
#: on and which `addCheckboxGroup(3, 2, …)` lays out across rather than down.
CHECKBOX_LABELS = ("Horizontal", "Vertical", "Bold Text", "Hide Text", "Serif Font",
                   "Overlay")

#: `:24` — the name every `Roi` this plugin adds to an overlay is tagged with, and the only
#: handle `saveAndDeleteOverlayScaleBar` and `removeScalebar` have on their own work.
SCALE_BAR = "|SB|"

#: `java.awt.Color`'s nine constants as RGB triples, which is how a colour is spelled in this
#: package (`montage_maker.py:426-427`). `lightGray` is 192 and `gray` is 128 and `darkGray`
#: is 64, which are `java.awt.Color`'s own values and not a ramp anyone should re-derive.
AWT_COLORS = {
    "White": (255, 255, 255), "Black": (0, 0, 0), "Light Gray": (192, 192, 192),
    "Gray": (128, 128, 128), "Dark Gray": (64, 64, 64), "Red": (255, 0, 0),
    "Green": (0, 255, 0), "Blue": (0, 0, 255), "Yellow": (255, 255, 0),
}

#: The two colour ladders' initialisers, `Color c = Color.black` (`:541`) and
#: `Color bc = Color.white` (`:556`) — what a name neither ladder recognises falls through
#: to, and they are **not the same colour**. Named rather than spelled as `AWT_COLORS[...]`
#: because they arrive by a different route: `Black` is a name in `colors` that happens to
#: have no branch, and this is the variable it lands on.
COLOR_FALLBACK = (0, 0, 0)
BCOLOR_FALLBACK = (255, 255, 255)

#: `:296` and `:424`, spelled as ij1 spells them. See the module docstring: `SanSerif` is a
#: family Java does not have and resolves to `Dialog`, which measures identically to
#: `SansSerif` on this target. Kept wrong on purpose.
SERIF_FACE, SANS_FACE = "Serif", "SanSerif"

#: `ScaleBarConfiguration.defaultBarHeight`, `:751` — a `private static int` that nothing
#: writes, so it is a constant wearing a field.
DEFAULT_BAR_HEIGHT = 4


@dataclass
class ScaleBarConfiguration:
    """`ScaleBar.ScaleBarConfiguration`, `:749-816`. The sixteen fields the dialog edits.

    Defaults are the no-argument constructor's (`:773-788`). Three are worth reading twice:
    `hBarWidth` and `vBarHeight` start **negative**, which is the sentinel
    `computeDefaultBarWidth` tests for a bar that has never been set; `boldText` starts
    **true**, so the measured default font is BOLD 14 and not PLAIN; and `useOverlay` starts
    **true**, which is why the default click draws no pixels.

    `hDigits`/`vDigits` have no initialiser at `:757-758` and are Java's `0`.
    """

    show_horizontal: bool = True                                   # :774
    show_vertical: bool = False                                    # :775
    h_bar_width: float = -1.0                                      # :776
    v_bar_height: float = -1.0                                     # :777
    h_digits: int = 0                                              # :760, Java's default
    v_digits: int = 0                                              # :761
    bar_thickness_in_pixels: int = DEFAULT_BAR_HEIGHT              # :778
    location: str = LOCATIONS[LOWER_RIGHT]                         # :779
    color: str = COLORS[0]                                         # :780
    bcolor: str = BCOLORS[0]                                       # :781
    bold_text: bool = True                                         # :782
    hide_text: bool = False                                        # :783
    serif_font: bool = False                                       # :784
    use_overlay: bool = True                                       # :785
    font_size: int = 14                                            # :786
    label_all: bool = False                                        # :787

    def update_from(self, model: ScaleBarConfiguration) -> None:
        """`updateFrom`, `:797-814` — **and the seventeenth line is a constant.**

            this.location = locations[LOWER_RIGHT];                # :805

        where every other line reads `model.<field>`. This is the module docstring's second
        defect and it is transcribed rather than corrected: the method is both the copy
        constructor's body (`:793-795`) and `persistConfiguration`'s (`:262`), so the
        Location choice is discarded on the way out of the dialog *and* again on the way
        into the next invocation.

        **`h_digits`/`v_digits` are copied and the no-argument constructor does not set
        them**, which is the asymmetry that makes a `dataclasses.replace` the wrong
        transcription: this is a mutation of an existing object, and the object it mutates
        is `sConfig`, which other instances already hold a reference to.
        """
        self.show_horizontal = model.show_horizontal                # :798
        self.show_vertical = model.show_vertical                    # :799
        self.h_bar_width = model.h_bar_width                        # :800
        self.v_bar_height = model.v_bar_height                      # :801
        self.h_digits = model.h_digits                              # :802
        self.v_digits = model.v_digits                              # :803
        self.bar_thickness_in_pixels = model.bar_thickness_in_pixels
        self.location = LOCATIONS[LOWER_RIGHT]                      # :805, and not model's
        self.color = model.color                                    # :806
        self.bcolor = model.bcolor                                  # :807
        self.bold_text = model.bold_text                            # :808
        self.serif_font = model.serif_font                          # :809
        self.hide_text = model.hide_text                            # :810
        self.use_overlay = model.use_overlay                        # :811
        self.font_size = model.font_size                            # :812
        self.label_all = model.label_all                            # :813

    def copy(self) -> ScaleBarConfiguration:
        """`ScaleBarConfiguration(ScaleBarConfiguration model)`, `:793-795` — which is a
        fresh default object with `updateFrom` run over it, and therefore loses `location`
        exactly as `update_from` does. Java's copy constructor calls `this.updateFrom(model)`
        on a `this` whose fields are all still Java defaults, so `h_digits` comes from the
        model and `bar_thickness_in_pixels` does too."""
        made = ScaleBarConfiguration()
        made.update_from(self)
        return made


#: `private static final ScaleBarConfiguration sConfig`, `:26` — the JVM-lifetime static the
#: dialog's choices are kept in, and the one `persistConfiguration` writes.
#:
#: Held behind a dict for `new_image.STATICS`' reason: a `static final` has no reset and a
#: suite that could not clear it would have every case depending on the order the cases ran
#: in. `final` is the reference and not the contents — `updateFrom` mutates it in place.
STATICS = {"sConfig": ScaleBarConfiguration()}


def reset_statics() -> None:
    """Not ij1's. `hyper_stack_reducer.reset_statics` is the same shape and the same reason."""
    STATICS["sConfig"] = ScaleBarConfiguration()


# --------------------------------------------------------------------------- Utils
def get_digits(value) -> int:
    """`ScaleBar.Utils.getDigits`, `:820-853` — **both overloads, and the double one calls
    the String one.**

        static int getDigits(double x) {                          # :829-835
            if (Math.abs(x) > 1000000 || Math.abs(x) < 1e-4)
                return getDigits(ij_module.d2s(x, -9).replaceAll("0+E", "E"));
            else
                return getDigits(ij_module.d2s(x, 9).replaceAll("0+\\z", ""));
        }

    So a `float` argument is formatted to nine places and re-parsed, which is why
    `getDigits(1.9999)` is 4 and `getDigits(4.999)` is 3 — measured, and not what "digits
    after the point" suggests on a value that came from a slider.

    **`getDigits(0.0)` is -1**, and that is the scientific branch: `|0| < 1e-4`, so it
    formats as `0E0`, sees one total digit and no decimal point, and returns
    `-(totalDigits-1) = 0`, which the `if (digits == 0) digits = -1` at `:848` turns into
    -1. A negative digit count is `IJ.d2s`'s scientific-notation request, so a bar of
    width 0 asks to be labelled `0E0`.

    Accepts a string as well, because `dialogItemChanged:732-737` passes the text field's
    own text — the user's typing and not a re-formatted number, which is the whole reason
    the String overload is public to the class.
    """
    if isinstance(value, str):
        return _get_digits_str(value)
    x = float(value)
    if abs(x) > 1000000 or abs(x) < 1e-4:                          # :821
        return _get_digits_str(_strip_zeros_before_e(ij_module.d2s(x, -9)))   # :822
    return _get_digits_str(ij_module.d2s(x, 9).rstrip("0"))                # :824


def _strip_zeros_before_e(text: str) -> str:
    """`replaceAll("0+E", "E")`, `:831` — trailing zeros of the mantissa only.

    A regex over one literal, written out because Java's `replaceAll` is global and Python's
    `str.replace` is too, and because `rstrip` would eat a zero that is part of the exponent.
    `ij_module.d2s(x, -9)` puts out `1.234500000E2`, so the run being removed always abuts the `E`.
    """
    import re

    return re.sub(r"0+E", "E", text)


def _get_digits_str(text: str) -> int:
    """`getDigits(String)`, `:828-853`. Counts decimal digits, or returns a negative count
    for a value in scientific form.

        if (scientificFormat) { int digits = -(totalDigits-1);
                                if (digits == 0) digits = -1; return digits; }
        else return decimalDigits;

    The loop **breaks** at the first `e` or `E` (`:846-848`), so digits in the exponent are
    never counted — which is what makes `1.23E10` three total digits and not five.
    """
    has_point = False
    scientific = False
    total = 0
    decimals = 0
    for ch in text:                                                # :833
        if ch == ".":                                              # :835
            has_point = True
        elif ch in "eE":                                           # :837
            scientific = True
            break
        elif "0" <= ch <= "9":                                     # :840
            total += 1
            if has_point:
                decimals += 1
    if scientific:                                                 # :846
        digits = -(total - 1)                                      # :847
        return -1 if digits == 0 else digits                       # :848
    return decimals                                                # :851


def round_bar(x: float) -> float:
    """`ScaleBar.Utils.round`, `:855-860` — *"rounds down a positive value such that the
    first digit is 1, 2, or 5"*.

        double base = Math.pow(10, Math.floor(Math.log10(x)+1e-8));
        if (x > 4.999999*base) return 5*base;
        else if (x > 1.999999*base) return 2*base;
        else return base;

    The `1e-8` nudge is what keeps an exact power of ten on its own decade rather than the
    one below: without it `log10(100)` can come back as 99.999…'s logarithm on some values
    and `base` would be 10.

    **Two inputs it was not written for, and both are reachable.** `round(0.0)` is
    `10**-inf = 0.0`, and every comparison against `0.0` is false, so it returns 0 — which
    is the value `computeDefaultBarWidth` then writes as the bar width for a zero-size
    image. `round(-1.0)` is `log10` of a negative, which is `NaN` in Java rather than an
    exception, so `base` is `NaN`, both comparisons are false and it returns `NaN`. Python
    raises on both, so the two are guarded here and the guards are transcriptions of Java's
    arithmetic rather than of ij1's source — which is the one place in this module where
    the code has no line number, and it is marked as such.
    """
    if x == 0.0:                       # Java: pow(10, -inf) == 0.0, no branch taken
        return 0.0
    if x < 0.0 or math.isnan(x):       # Java: log10(negative) == NaN, no branch taken
        return math.nan
    base = 10.0 ** math.floor(math.log10(x) + 1e-8)                # :856
    if x > 4.999999 * base:                                        # :857
        return 5 * base
    if x > 1.999999 * base:                                        # :858
        return 2 * base
    return base                                                    # :859


# --------------------------------------------------------------------------- the plugin
@dataclass
class _Rect:
    """One of the six rectangles `setElementsPositions` fills in.

    `java.awt.Rectangle` fields, mutable, because ij1 assigns `hBar.x` and `hBar.width`
    separately and a frozen record would need every write to name all four.
    """

    x: int = 0
    y: int = 0
    width: int = 0
    height: int = 0


class MissingRoiException(Exception):
    """`ScaleBar.MissingRoiException`, `:743-747`. Thrown by `setBackgroundBoxesPositions`
    when the location is `At Selection` and there is no selection, and caught by
    `updateScalebar:583-585`, whose whole handler is `return; // Simply don't draw`.

    **Not a `NotTranscribed`.** It is ij1's own control flow and reaching it is a row
    working, not a row refusing — the user asked for a bar at a selection that is not there
    and ij1's answer is to draw nothing.
    """


class ScaleBar:
    """ScaleBar, `:17-862`. A `PlugIn`, and every field is an instance field.

    `previousScaleBar` is the one that survives a cancel: `run:57-58` snapshots the pixels
    and lifts any bar this plugin previously put in the overlay, so `Cancel` can put both
    back. It is also what decides whether the dialog gets a third button — see
    `ask_user_configuration`.
    """

    def __init__(self, imp=None):
        self.imp = imp
        #: `config = new ScaleBarConfiguration(sConfig)`, `:27` — a **field initialiser**,
        #: so it runs at construction and therefore loses `location` before `run` has read
        #: a single thing. The module docstring's second defect, one statement earlier than
        #: `persistConfiguration`.
        self.config = STATICS["sConfig"].copy()
        self.previous_scale_bar: list | None = None                # :30
        self.h_bar_width_in_pixels = 0                             # :31
        self.v_bar_height_in_pixels = 0                            # :32
        self.roi_x = self.roi_y = self.roi_width = self.roi_height = 0   # :33
        self.user_roi_exists = False                               # :34
        self.h_background, self.h_bar, self.h_text = _Rect(), _Rect(), _Rect()   # :37-39
        self.v_background, self.v_bar, self.v_text = _Rect(), _Rect(), _Rect()   # :40-42
        #: Not ij1's. `imp.getProcessor().snapshot()` at `:57` puts the array in the
        #: processor; a `Plane` is frozen and `image_processor.snapshot` hands the array
        #: back, so the caller holds it. `remove_scalebar` is the only reader.
        self.snapshot_pixels = None

    # -- run ---------------------------------------------------------------
    def run(self, arg=""):
        """`run(String)`, `:49-70`. `arg` is never read — `:49`'s parameter is not mentioned
        again, so a row carrying an argument would answer identically.

        The three outcomes of the dialog are three different actions, which is what
        `enableYesNoCancel` buys and why a boolean would not do:

            wasCanceled  -> removeScalebar(); restoreOverlayScaleBar(); return   :62-65
            wasOKed      -> persist if not a macro; updateScalebar(!labelAll)    :66-68
            neither      -> removeScalebar()                                     :69-70

        **`persistConfiguration` is gated on `!IJ.isMacro()`** (`:67`), so a macro's choices
        never reach the static — and `ask_user_configuration` replaces `config` wholesale
        under a macro anyway (`:226-230`), so the two halves agree that a macro leaves no
        trace. A *click* does, except for the one field `update_from` drops.
        """
        from pyfiji.ij1.window_manager import WindowManager

        self.imp = WindowManager.current_image                     # :50
        if self.imp is None:                                       # :51-54
            IJ.no_image()
            return
        # `imp.getProcessor().snapshot()`, `:57`. **Not read-only on 16- and 32-bit**:
        # `ShortProcessor.snapshot` and `FloatProcessor.snapshot` call `getMin()`/`getMax()`,
        # which scan and *set* when the range was never set — so taking a scale bar's
        # snapshot fixes the display range of an image that had none. `image_processor.snapshot`
        # hands that back and PyFiji keeps a display range on the ImagePlus, so it is put
        # there.
        fixed, self.snapshot_pixels = image_processor.snapshot(self.imp.processor())
        if fixed.dmin is not None and fixed.dmax is not None:
            self.imp.set_display_range(fixed.dmin, fixed.dmax)
        self.save_and_delete_overlay_scale_bar()                   # :58
        self.user_roi_exists = self.parse_current_roi()            # :60
        dialog = self.ask_user_configuration(self.user_roi_exists)  # :61
        if dialog.was_canceled:                                    # :63
            self.remove_scalebar()                                 # :64
            self.restore_overlay_scale_bar()                       # :65
            return
        if dialog.was_oked:                                        # :66
            if not IJ.is_macro():                                  # :67
                self.persist_configuration()                       # :68
            self.update_scalebar(not self.config.label_all)        # :69
        else:                                                      # :70-71
            self.remove_scalebar()

    # -- the overlay bookkeeping -------------------------------------------
    def remove_scalebar(self):
        """`removeScalebar`, `:87-97`. **Both halves run, whichever arm drew the bar.**

            imp.getProcessor().reset();            # undo, for the not-an-overlay case
            overlay.remove(SCALE_BAR);             # for the overlay case

        The processor reset is what keeps the dialog's live preview from accumulating bars
        on the pixels, and it is why `run:57` snapshots before anything else. With no
        snapshot ij1's `reset()` is a no-op (`snapshotPixels==null`); here the field is
        `None` and the same nothing happens.

        `overlay.remove(String)` is `Overlay.java`'s remove-by-name, which PyFiji spells as
        a list comprehension because an overlay here **is** a list (`ij1/overlay.py:3`).

        **The 16-bit range that `ShortProcessor.reset` recomputes is put back on the
        `ImagePlus`**, because that is where PyFiji keeps a display range; ij1 keeps it on
        the processor and `ImagePlus` reads it through. One fact, one home, and the home
        differs.
        """
        if self.snapshot_pixels is not None:                       # :85
            restored = image_processor.reset(self.imp.processor(), self.snapshot_pixels)
            if restored.dmin is not None and restored.dmax is not None:
                self.imp.set_display_range(restored.dmin, restored.dmax)
        overlay = self.imp.overlay                                 # :88
        if overlay is not None:                                    # :89
            self.imp.set_overlay([r for r in overlay if r.name != SCALE_BAR])   # :90

    def save_and_delete_overlay_scale_bar(self):
        """`saveAndDeleteOverlayScaleBar`, `:101-112`.

        Lifts **every** `|SB|`-tagged ROI out of the overlay into `previousScaleBar`, in the
        order `getIndex` finds them — which is first-to-last, since `getIndex` scans from 0.
        A `while(true)` with a `break` on `index<0` (`:100-102`), so an overlay with no bar
        leaves the field `None` rather than an empty list, and `restoreOverlayScaleBar` tests
        exactly that.
        """
        overlay = self.imp.overlay                                 # :98
        if overlay is None:                                        # :99
            return
        kept, taken = [], []
        for r in overlay:
            (taken if r.name == SCALE_BAR else kept).append(r)     # :101-107
        if taken:
            self.previous_scale_bar = taken                        # :103-105
            self.imp.set_overlay(kept)                             # :106

    def restore_overlay_scale_bar(self):
        """`restoreOverlayScaleBar`, `:115-125`. Puts the lifted ROIs back, creating an
        overlay if the cancel path removed the last one.

        `if (previousScaleBar == null) return` (`:113`) is why the field is `None` and not
        `[]`: an empty list would still build an overlay on an image that never had one.
        """
        if self.previous_scale_bar is None:                        # :113
            return
        overlay = self.imp.overlay                                 # :114
        if overlay is None:                                        # :115-118
            overlay = []
        self.imp.set_overlay(list(overlay) + [
            replace(r, name=SCALE_BAR) for r in self.previous_scale_bar])   # :119-120

    def parse_current_roi(self) -> bool:
        """`parseCurrentROI`, `:132-142`. The selection's **integer** bounds, and `True` iff
        there is one. `Roi.getBounds` is the integer box even for a sub-pixel selection, so
        `At Selection` snaps to whole pixels."""
        roi = self.imp.roi                                         # :133
        if roi is None:                                            # :134
            return False
        r = roi.bounds_rect()                                      # :136
        self.roi_x, self.roi_y = r[0], r[1]                        # :137-138
        self.roi_width, self.roi_height = r[2], r[3]               # :139-140
        return True                                                # :141

    # -- the bar's length ---------------------------------------------------
    def compute_default_bar_width(self, current_roi_exists: bool):
        """`computeDefaultBarWidth`, `:150-214`. Where the bar's length comes from when the
        user has not chosen one, and it is **four branches in priority order**.

            macro `width=`     the macro's number, and its digits from its own text   :175-180
            a selection > 10px the selection's width in calibrated units              :181-184
            out of range       80 screen pixels, rounded to 1/2/5, clamped to
                               4%..67% of the image                                   :185-196
            otherwise          leave it alone

        **`mag` is the window's zoom and it is clamped to 1** (`:152-154`), so `80.0*pixelWidth/mag`
        is 80 image pixels on a zoomed-out window and 80 *screen* pixels' worth — more image
        pixels — on a zoomed-in one. With no window there is no magnification and `mag` is
        1.0, which is every call this port makes today.

        **A zero pixel size is replaced by 1** (`:155-160`), separately for width and height,
        so an uncalibrated image gets a bar measured in pixels rather than a division by zero.

        The `0.67` and `0.04` clamps run against `Utils.round`, so the clamp result is itself
        a 1/2/5 value — which is why a bar is never 3% or 61% of an image.

        `hDigits`/`vDigits` are recomputed from the **value** and not the text at `:209-212`,
        and only when this method changed it: the macro branch sets them from the macro's own
        string at `:170-171` and is deliberately outside that gate, because `0.50` and `0.5`
        are the same number and not the same label.
        """
        cal = self.imp.calibration
        window = self.imp.get_window()                             # :152
        mag = window.get_canvas().magnification if window is not None else 1.0   # :153
        mag = min(mag, 1.0)                                        # :154
        pixel_width = cal.pixel_width or 1.0                       # :155-157
        pixel_height = cal.pixel_height or 1.0                     # :158-160
        image_width = self.imp.width * pixel_width                 # :161
        image_height = self.imp.height * pixel_height              # :162

        h_changed = False                                          # :164
        options = macro.get_options()                              # :165
        if options is not None and "width=" in options:            # :166
            text = macro.get_value(options, "width", "-1")         # :168
            self.config.h_bar_width = image_properties.parse_double(text, -1)   # :169
            if self.config.h_bar_width > 0:                        # :170
                self.config.h_digits = get_digits(text)            # :171
        elif current_roi_exists and self.roi_x >= 0 and self.roi_width > 10:    # :172
            self.config.h_bar_width = self.roi_width * pixel_width  # :174
            h_changed = True
        elif (self.config.h_bar_width <= 0.0                       # :176
                or self.config.h_bar_width < 0.01 * image_width
                or self.config.h_bar_width > 0.67 * image_width):
            self.config.h_bar_width = (80.0 * pixel_width) / mag   # :179
            self.config.h_bar_width = round_bar(self.config.h_bar_width)        # :180
            if self.config.h_bar_width > 0.67 * image_width:       # :182
                self.config.h_bar_width = round_bar(0.67 * image_width)
            elif self.config.h_bar_width < 0.04 * image_width:     # :184
                self.config.h_bar_width = round_bar(0.04 * image_width)
            h_changed = True

        v_changed = False                                          # :189
        if options is not None and "height=" in options:           # :190
            text = macro.get_value(options, "height", "-1")        # :192
            self.config.v_bar_height = image_properties.parse_double(text, -1)
            if self.config.v_bar_height > 0:
                self.config.v_digits = get_digits(text)
        elif current_roi_exists and self.roi_y >= 0 and self.roi_height > 10:   # :196
            self.config.v_bar_height = self.roi_height * pixel_height
            v_changed = True
        elif (self.config.v_bar_height <= 0.0                      # :199
                or self.config.v_bar_height < 0.01 * image_height
                or self.config.v_bar_height > 0.67 * image_height):
            self.config.v_bar_height = (80.0 * pixel_height) / mag
            self.config.v_bar_height = round_bar(self.config.v_bar_height)
            if self.config.v_bar_height > 0.67 * image_height:
                self.config.v_bar_height = round_bar(0.67 * image_height)
            elif self.config.v_bar_height < 0.04 * image_height:
                self.config.v_bar_height = round_bar(0.04 * image_height)
            v_changed = True
        if h_changed:                                              # :209-210
            self.config.h_digits = get_digits(self.config.h_bar_width)
        if v_changed:                                              # :211-212
            self.config.v_digits = get_digits(self.config.v_bar_height)

    # -- the label ----------------------------------------------------------
    def get_h_unit(self) -> str:
        """`getHUnit`, `:269-274`. `microns` becomes `IJ.micronSymbol + "m"`, which is
        U+00B5 MICRO SIGN and not U+03BC GREEK SMALL LETTER MU — `image_properties.MICRON_SYMBOL`
        carries that warning and is the same character ij1's static is."""
        units = self.imp.calibration.get_x_units()                 # :267
        if units == "microns":                                     # :268
            return image_properties.MICRON_SYMBOL + "m"            # :269
        return units

    def get_v_unit(self) -> str:
        """`getVUnit`, `:279-284`. The same, on the Y units."""
        units = self.imp.calibration.get_y_units()                 # :277
        if units == "microns":
            return image_properties.MICRON_SYMBOL + "m"
        return units

    def get_h_label(self) -> str:
        """`getHLabel`, `:347-349` — `ij_module.d2s(hBarWidth, hDigits) + " " + getHUnit()`.

        **The space is unconditional**, so an image whose unit string is empty produces a
        label with a *trailing* space. That is the case `fonts.string_pixel_bounds` is
        careful about: a trailing space advances the pen and contributes no ink, so the
        string's ink box ends on the character before it.
        """
        return ij_module.d2s(self.config.h_bar_width, self.config.h_digits) + " " + self.get_h_unit()

    def get_v_label(self) -> str:
        """`getVLabel`, `:354-356`."""
        return ij_module.d2s(self.config.v_bar_height, self.config.v_digits) + " " + self.get_v_unit()

    def font_of(self) -> tuple[str, str, int]:
        """The `(family, style, size)` `updateFont:415-420` and `createScaleBarOverlay:294-296`
        both build. Two call sites, one expression, and both spell `SanSerif`."""
        return ((SERIF_FACE if self.config.serif_font else SANS_FACE),
                ("BOLD" if self.config.bold_text else "PLAIN"),
                self.config.font_size)

    def string_width(self, text: str) -> int:
        """`updateFont()` then `ip.getStringWidth(text)`, which is how every caller here
        reaches it (`:359-362`, `:381-384`, `:534`).

        `updateFont` is `setFont` followed by `setAntialiasedText(true)` (`:422-428`), and
        the second call is the one that decides: it grants antialiasing only to an 8-bit
        processor at display range 0..255 or to an RGB one. `image_processor.antialiased_text`
        is that rule and the module docstring has what it costs.

        **The style passed to the measurement is the font's, not the family's** — the glyph
        tables are keyed `(style, size, antialiased)` and measured on `SansSerif`, which is
        what `SanSerif` resolves to. A `Serif` request has no measured table and raises,
        which is the honest answer: `Times New Roman`'s advances were never taken.
        """
        family, style, size = self.font_of()
        plane = self.imp.processor()
        antialiased = image_processor.antialiased_text(plane, size, True)   # :419
        if (fonts.advances(size, style, family) is None
                or fonts.glyph_ink(size, style, antialiased, family) is None):
            raise NotTranscribed(
                f"ScaleBar.string_width has no measured advances/ink for "
                f"{family} {style} {size}px antialiased={antialiased} — "
                f"glyph_serif.txt covers headless-exact Serif (aa=False); "
                f"antialiased LCD_HRGB Serif requires headful Windows GDI ClearType")
        return image_processor.get_string_width(
            plane, text, size, style, antialiased, family)

    # -- the six rectangles -------------------------------------------------
    def get_h_box_width_in_pixels(self) -> int:
        """`getHBoxWidthInPixels`, `:362-368`. `max(bar, label)`, or 0 with the horizontal
        bar off. The bar usually wins — 80 pixels against a label of 40-odd — which is why
        the ink term of `getStringWidth` shows up in `hText.x` rather than here."""
        label_width = 0 if self.config.hide_text else self.string_width(self.get_h_label())
        box = max(self.h_bar_width_in_pixels, label_width)          # :362
        return box if self.config.show_horizontal else 0            # :363

    def get_h_box_height_in_pixels(self) -> int:
        """`getHBoxHeightInPixels`, `:374-378`. `thickness + (int)(fontSize * 1.25)`.

        **The label's height is the font *size*, not any measured height** — `:371` is
        `config.fontSize` — and the 1.25 is a bare multiplier truncated to an int. So the
        box is the same height whatever the label says, and a label with no descenders
        wastes the same space as one with them.
        """
        label_height = 0 if self.config.hide_text else self.config.font_size   # :371
        box = self.config.bar_thickness_in_pixels + int(label_height * 1.25)   # :372
        return box if self.config.show_horizontal else 0                       # :373

    def get_v_box_height_in_pixels(self) -> int:
        """`getVBoxHeightInPixels`, `:384-390`. The vertical label is rotated, so its
        **height** is a string *width* — `ip.getStringWidth(getVLabel())` at `:384`."""
        label_height = 0 if self.config.hide_text else self.string_width(self.get_v_label())
        box = max(self.v_bar_height_in_pixels, label_height)        # :385
        return box if self.config.show_vertical else 0              # :386

    def get_v_box_width_in_pixels(self) -> int:
        """`getVBoxWidthInPixels`, `:396-400`. And the vertical label's **width** is the font
        size, which is `getHBoxHeightInPixels`'s rule with the axes swapped."""
        label_width = 0 if self.config.hide_text else self.config.font_size    # :393
        box = self.config.bar_thickness_in_pixels + int(label_width * 1.25)    # :394
        return box if self.config.show_vertical else 0                         # :395

    def get_outer_margin_size_in_pixels(self) -> int:
        """`getOuterMarginSizeInPixels`, `:406-410` — `(width + height) / 100`, integer.

        A **sum** and not a max or a min, so a 1000x100 image gets the same 11 px margin as
        a 100x1000 one and an 800x600 one gets 14. Under 50 px in either dimension the
        margin can be 0 and the bar touches the edge."""
        return _jdiv(self.imp.width + self.imp.height, 100)         # :406

    def get_inner_margin_size_in_pixels(self) -> int:
        """`getInnerMarginSizeInPixels`, `:416-420` — and it is **0 without a background**.

            int maxWidth = Math.max(getHBoxWidthInPixels(), getVBoxHeightInPixels());
            int margin = Math.max(maxWidth/20, 2);
            return config.bcolor.equals("None") ? 0 : margin;

        The `maxWidth` it takes is a horizontal box width against a *vertical* box **height**
        — `:414` really does pair those two — which is the larger of the two bars' long
        dimensions rather than of anything shaped alike. With `Background: None`, which is
        the default, the whole computation is discarded, so the default bar's boxes have no
        padding at all and `hBackground` is exactly the bar.
        """
        max_width = max(self.get_h_box_width_in_pixels(),
                        self.get_v_box_height_in_pixels())          # :414
        margin = max(_jdiv(max_width, 20), 2)                       # :415
        return 0 if self.config.bcolor == BCOLORS[0] else margin    # :416

    def set_background_boxes_positions(self):
        """`setBackgroundBoxesPositions`, `:434-493`. The two background rectangles, one per
        corner arm, and this is where `location` is finally read.

        `hBarWidthInPixels` and `vBarHeightInPixels` are set here and nowhere else
        (`:425-426`), by **rounding** the calibrated length back to pixels — `Math.round`,
        half away from zero on a positive value, which is not Python's banker's `round`.

        `hTextTop` (`:428`) is the one flag that is `showVertical && upper` rather than a
        plain location test: with a vertical bar in an upper corner the horizontal label is
        moved **above** its bar so the two bars can meet at the corner.

        The `At Selection` arm is the `else` (`:497-504`) and throws when there is no
        selection, which `update_scalebar` catches and answers by drawing nothing.
        """
        cal = self.imp.calibration
        self.h_bar_width_in_pixels = _jround(self.config.h_bar_width / cal.pixel_width)
        self.v_bar_height_in_pixels = _jround(self.config.v_bar_height / cal.pixel_height)
        loc = self.config.location
        h_text_top = self.config.show_vertical and loc in (
            LOCATIONS[UPPER_LEFT], LOCATIONS[UPPER_RIGHT])          # :428
        image_width, image_height = self.imp.width, self.imp.height  # :430-431
        h_box_w = self.get_h_box_width_in_pixels()                  # :432
        h_box_h = self.get_h_box_height_in_pixels()                 # :433
        v_box_w = self.get_v_box_width_in_pixels()                  # :434
        v_box_h = self.get_v_box_height_in_pixels()                 # :435
        outer = self.get_outer_margin_size_in_pixels()              # :436
        inner = self.get_inner_margin_size_in_pixels()              # :437
        thick = self.config.bar_thickness_in_pixels
        hb, vb = self.h_background, self.v_background

        hb.width = inner + h_box_w + inner                          # :439
        hb.height = inner + h_box_h + inner                         # :440
        vb.width = inner + v_box_w + inner                          # :441
        vb.height = inner + v_box_h + inner                         # :442

        if loc == LOCATIONS[UPPER_RIGHT]:                           # :444
            hb.x = (image_width - outer - inner - v_box_w
                    + (thick if self.config.show_vertical else 0) - h_box_w - inner)
            hb.y = outer
            vb.x = image_width - outer - inner - v_box_w - inner
            vb.y = outer + (h_box_h - thick if h_text_top else 0)
            hb.width += (v_box_w - thick) if self.config.show_vertical else 0
        elif loc == LOCATIONS[LOWER_RIGHT]:                         # :451
            hb.x = (image_width - outer - inner - v_box_w - h_box_w
                    + (thick if self.config.show_vertical else 0) - inner)
            hb.y = image_height - outer - inner - h_box_h - inner
            vb.x = image_width - outer - inner - v_box_w - inner
            vb.y = (image_height - outer - inner - h_box_h
                    + (thick if self.config.show_horizontal else 0) - v_box_h - inner)
            vb.height += (h_box_h - thick) if self.config.show_horizontal else 0
        elif loc == LOCATIONS[UPPER_LEFT]:                          # :458
            hb.x = outer + ((vb.width - 2 * inner - thick)
                            if self.config.show_vertical else 0)
            hb.y = outer
            vb.x = outer
            vb.y = outer + (h_box_h - thick if h_text_top else 0)
            hb.width += (v_box_w - thick) if self.config.show_vertical else 0
            hb.x -= (v_box_w - thick) if self.config.show_vertical else 0
        elif loc == LOCATIONS[LOWER_LEFT]:                          # :466
            hb.x = outer + ((vb.width - 2 * inner - thick)
                            if self.config.show_vertical else 0)
            hb.y = image_height - outer - inner - h_box_h - inner
            vb.x = outer
            vb.y = (image_height - outer - inner - h_box_h
                    + (thick if self.config.show_horizontal else 0) - v_box_h - inner)
            vb.height += (h_box_h - thick) if self.config.show_horizontal else 0
        else:                                                       # :474
            if not self.user_roi_exists:                            # :475-476
                raise MissingRoiException(
                    "Scalebar location is set to AT_SELECTION but there is no selection "
                    "on the image.")                                # :745
            hb.x, hb.y = self.roi_x, self.roi_y                     # :478-479
            vb.x, vb.y = self.roi_x, self.roi_y                     # :480-481

    def set_elements_positions(self):
        """`setElementsPositions`, `:503-538`, which calls the method above first (`:515`).

        Four rectangles, all relative to the two backgrounds. Two details decide most of
        the arithmetic:

        **The centring divisions are integer** — `(hBoxWidth - hText.width)/2` at `:534` —
        so a one-pixel difference in the measured label width moves the text by one pixel
        only half the time. That is why the ink term of `getStringWidth` is worth having and
        also why a spot check would miss its absence.

        **`vText.height` is a string width and `vText.width` is the font size** (`:539-540`),
        the same swap `getVBox*` makes, because the vertical label is drawn rotated.
        """
        self.set_background_boxes_positions()                       # :515
        h_box_w = self.get_h_box_width_in_pixels()                  # :517
        h_box_h = self.get_h_box_height_in_pixels()                 # :518
        v_box_w = self.get_v_box_width_in_pixels()                  # :520
        v_box_h = self.get_v_box_height_in_pixels()                 # :521
        inner = self.get_inner_margin_size_in_pixels()              # :523
        loc = self.config.location
        right = loc in (LOCATIONS[LOWER_RIGHT], LOCATIONS[UPPER_RIGHT])    # :525
        upper = loc in (LOCATIONS[UPPER_RIGHT], LOCATIONS[UPPER_LEFT])     # :526
        h_text_top = self.config.show_vertical and upper            # :527
        thick = self.config.bar_thickness_in_pixels
        v_shift = ((v_box_w - thick)
                   if (self.config.show_vertical and not right and upper) else 0)

        hb, vb = self.h_background, self.v_background
        self.h_bar.x = (hb.x + inner
                        + _jdiv(h_box_w - self.h_bar_width_in_pixels, 2) + v_shift)
        self.h_bar.y = hb.y + inner + (h_box_h - thick if h_text_top else 0)    # :530
        self.h_bar.width = self.h_bar_width_in_pixels               # :531
        self.h_bar.height = thick                                   # :532

        self.h_text.height = 0 if self.config.hide_text else self.config.font_size   # :533
        self.h_text.width = (0 if self.config.hide_text
                             else self.string_width(self.get_h_label()))      # :534
        self.h_text.x = (hb.x + inner                                           # :535
                         + _jdiv(h_box_w - self.h_text.width, 2) + v_shift)
        self.h_text.y = ((hb.y + inner - _jround(self.config.font_size * 0.25))
                         if h_text_top else (self.h_bar.y + self.h_bar.height))  # :536

        self.v_bar.width = thick                                    # :538
        self.v_bar.height = self.v_bar_height_in_pixels             # :539
        self.v_bar.x = vb.x + (inner if right else vb.width - thick - inner)   # :540
        self.v_bar.y = vb.y + inner + _jdiv(v_box_h - self.v_bar.height, 2)    # :541

        self.v_text.height = (0 if self.config.hide_text
                              else self.string_width(self.get_v_label()))      # :543
        self.v_text.width = 0 if self.config.hide_text else self.config.font_size  # :544
        self.v_text.x = ((self.v_bar.x + self.v_bar.width) if right
                         else (self.v_bar.x - v_box_w + thick
                               - _jround(self.config.font_size * 0.25)))       # :545
        self.v_text.y = vb.y + inner + _jdiv(v_box_h - self.v_text.height, 2)  # :546

    # -- the overlay --------------------------------------------------------
    def get_color(self) -> tuple[int, int, int]:
        """`getColor`, `:540-551`. A ladder with **no branch for index 1** — `Color c =
        Color.black` (`:541`) is the initialiser, so `Black` and any unrecognised name both
        come out black. `COLOR_FALLBACK` is that initialiser and not the `Black` entry of
        `AWT_COLORS`, which is the same triple arrived at by a different route."""
        return AWT_COLORS.get(self.config.color, COLOR_FALLBACK)

    def get_bcolor(self) -> tuple[int, int, int] | None:
        """`getBColor`, `:554-566`. `None` for `"None"` or a null, and **white** for an
        unrecognised name — the opposite fall-through from `getColor`'s, because the two
        ladders start from different initialisers."""
        if self.config.bcolor is None or self.config.bcolor == BCOLORS[0]:     # :555
            return None
        return AWT_COLORS.get(self.config.bcolor, BCOLOR_FALLBACK)             # :556

    def create_scale_bar_overlay(self) -> list:
        """`createScaleBarOverlay`, `:289-342`. Up to six `Roi`s, in ij1's own order:
        backgrounds, then bars, then text.

        The order is the paint order, so a background added after its bar would hide it.
        Both backgrounds come first even though each belongs to a different arm.

        The two bars are plain filled rectangles — `setFillColor` and no stroke — and the
        two labels are `TextRoi`s with a **stroke** colour and no fill (`:328-329`), which
        is ij1's convention for a drawn glyph rather than a filled shape.

        `vTextRoi` is placed at `vText.y + vText.height` and turned 90 degrees (`:332-334`),
        so its anchor is the *bottom* of the unrotated box. The rotation itself is
        `text_roi`'s named absence; the angle is carried on the ROI.
        """
        overlay = []                                                # :290
        color = self.get_color()                                    # :780
        bcolor = self.get_bcolor()                                  # :781
        family, style, size = self.font_of()                        # :294-296
        self.set_elements_positions()                               # :300

        if bcolor is not None:                                      # :302
            if self.config.show_horizontal:                         # :303
                overlay.append(_rect_roi(self.h_background, fill=bcolor))      # :304-306
            if self.config.show_vertical:                           # :308
                overlay.append(_rect_roi(self.v_background, fill=bcolor))      # :309-311
        if self.config.show_horizontal:                             # :315
            overlay.append(_rect_roi(self.h_bar, fill=color))       # :316-318
        if self.config.show_vertical:                               # :320
            overlay.append(_rect_roi(self.v_bar, fill=color))       # :321-323
        if not self.config.hide_text:                               # :326
            if self.config.show_horizontal:                         # :327
                overlay.append(_text_roi(self.h_text.x, self.h_text.y,
                                         self.get_h_label(), family, style, size,
                                         stroke=color))             # :328-330
            if self.config.show_vertical:                           # :332
                overlay.append(_text_roi(self.v_text.x,
                                         self.v_text.y + self.v_text.height,
                                         self.get_v_label(), family, style, size,
                                         stroke=color, angle=90.0))  # :333-336
        return overlay                                              # :340

    def update_scalebar(self, preview_only: bool):
        """`updateScalebar`, `:578-612`. The method every arm of the dialog ends in.

        `removeScalebar()` first (`:579`), so the preview is idempotent: each keystroke in
        the dialog resets the pixels and lifts the previous overlay before building a new
        bar. A `MissingRoiException` from the layout is answered by **drawing nothing**
        (`:583-585`) and not by an error, which is the `At Selection` arm with no selection.

        The `useOverlay` branch adds the new ROIs to the image's own overlay, keeping
        whatever was already there (`:592-596`). The other branch burns them into the
        pixels via `draw_overlay_on_processor` — `previewOnly` chooses the current slice or
        the whole stack, copying the returned frozen `Plane` pixels back into the image's
        live backing store, and the stack loop calls `imp.update_and_draw()` **inside** it
        (`:607`), once per slice, followed by `set_stack` (`:609`).
        """
        self.remove_scalebar()                                      # :579
        try:
            bar = self.create_scale_bar_overlay()                   # :583
        except MissingRoiException:                                 # :584
            return                                                  # :585
        existing = self.imp.overlay                                 # :588
        existing = [] if existing is None else list(existing)       # :589-591
        if self.config.use_overlay:                                 # :593
            self.imp.set_overlay(existing + bar)                    # :594-596
        else:
            if preview_only:                                        # :598
                proc = self.imp.processor()                         # :599
                updated = self.draw_overlay_on_processor(bar, proc)  # :600
                np.copyto(proc.pixels, updated.pixels)
                self.imp.update_and_draw()                          # :601
            else:
                stack = image_stack.stack_of(self.imp)              # :603
                for i in range(1, stack.size() + 1):                # :604
                    proc = stack.get_processor(i)                   # :605
                    updated = self.draw_overlay_on_processor(bar, proc)  # :606
                    np.copyto(stack.get_pixels(i), updated.pixels)
                    self.imp.update_and_draw()                      # :607
                image_stack.set_stack(self.imp, stack)              # :609

    def draw_overlay_on_processor(self, overlay, processor):
        """`drawOverlayOnProcessor`, `:614-655` — burns an overlay into a frozen `Plane`.

        On 8-bit (`GRAY8`/`COLOR_256`) and 24-bit RGB (`COLOR_RGB`), ij1 calls
        `processor.drawOverlay(overlay)` (`:616-618`). Because `ByteProcessor.createImage()`
        uses an opaque-less `IndexColorModel`, Java2D falls back to greyscale text
        antialiasing (`VALUE_TEXT_ANTIALIAS_ON` / `RasterPainter`), whereas
        `ColorProcessor.createImage()` uses an opaque `DirectColorModel(24)` and draws
        LCD subpixel glyphs (`glyph_pixels.txt` + `text_blend.txt`).

        On 16-bit and 32-bit (`:620-655`), ij1 draws the overlay into an all-zero
        `ByteProcessor` (remapping `fillColor`/`strokeColor` via `getBestIndex`, bumping
        black `(0,0,0)` to `(1,1,1)` so drawn pixels are detectable as `p > 0`), then
        rescales every `p > 0` through `processor`'s display range (`(int)Math.round(...)`,
        and `(float)` truncation on 32-bit).
        """
        if processor.image_type == image_plus.COLOR_RGB:            # :615-618 (24-bit)
            return _draw_rgb_overlay(overlay, processor)
        if processor.image_type in (image_plus.GRAY8, image_plus.COLOR_256):  # :615-618 (8-bit)
            return _draw_8bit_overlay(overlay, processor)
        return _draw_16_32_overlay(overlay, processor)              # :620-655 (16/32-bit)

    # -- the dialog ---------------------------------------------------------
    def ask_user_configuration(self, current_roi_exists: bool):
        """`askUserConfiguration`, `:224-253`. Builds the dialog, previews once, shows it.

        **A macro gets a fresh configuration with two fields forced** (`:226-230`):

            config = new ScaleBarConfiguration();
            config.boldText = false;
            config.useOverlay = false;

        so a macro never inherits a click's choices, always draws PLAIN text, and always
        burns the bar into the pixels. That last one is why `IJ.run("Scale Bar...", …)`
        reaches `draw_overlay_on_processor`'s absence where a click does not.

        **The defaults are recomputed on three conditions** (`:232-237`), and the third is a
        selection: any ROI at all re-derives both lengths, which is how `At Selection` gets a
        bar the size of the selection.

        `updateScalebar(true)` at `:240` is a preview drawn **before** the dialog is shown,
        so an image already carries a bar while the user is choosing.
        """
        if current_roi_exists:                                      # :227-228
            self.config.location = LOCATIONS[AT_SELECTION]
        if IJ.is_macro():                                           # :229
            self.config = ScaleBarConfiguration()                   # :230
            self.config.bold_text = False                           # :231
            self.config.use_overlay = False                         # :232
        cal = self.imp.calibration                                  # :234
        if ((self.config.show_horizontal
             and (self.config.h_bar_width <= 5 * cal.pixel_width
                  or self.config.h_bar_width > cal.pixel_width * self.imp.width))
                or (self.config.show_vertical
                    and (self.config.v_bar_height <= 5 * cal.pixel_height
                         or self.config.v_bar_height > cal.pixel_height * self.imp.height))
                or current_roi_exists):                             # :235-238
            self.compute_default_bar_width(current_roi_exists)      # :239
        self.update_scalebar(True)                                  # :243
        multiple_slices = self.imp.stack_size() > 1                   # :246
        dialog = self.bar_dialog(self.get_h_unit(), self.get_v_unit(), multiple_slices)
        dialog.add_dialog_listener(_BarDialogListener(self, multiple_slices))   # :248
        dialog.show_dialog()                                        # :249
        return dialog                                               # :250

    def bar_dialog(self, h_units: str, v_units: str, multiple_slices: bool):
        """`ScaleBar.BarDialog`, `:657-686` — an inner `GenericDialog` subclass whose whole
        body is its constructor.

        **The digit clamp is a write, not a read** (`:661-662`): `if (config.hDigits>7)
        config.hDigits=4`, so opening the dialog on a bar whose width needed eight decimals
        silently rewrites the configuration to four.

        `enableYesNoCancel("OK", "Remove Scale Bar")` only fires when this plugin already
        lifted a bar out of the overlay (`:683-684`), so the dialog has two buttons the first
        time and three thereafter.
        """
        if self.config.h_digits > 7:                                # :661
            self.config.h_digits = 4
        if self.config.v_digits > 7:                                # :662
            self.config.v_digits = 4
        d = generic_dialog.GenericDialog("Scale Bar")               # :660
        d.add_numeric_field("Width in " + h_units + ": ",
                            self.config.h_bar_width, self.config.h_digits)     # :663
        d.add_numeric_field("Height in " + v_units + ": ",
                            self.config.v_bar_height, self.config.v_digits)    # :664
        d.add_numeric_field("Thickness in pixels: ",
                            self.config.bar_thickness_in_pixels, 0)            # :665
        d.add_numeric_field("Font size: ", self.config.font_size, 0)           # :666
        d.add_choice("Color: ", list(COLORS), self.config.color)              # :667
        d.add_choice("Background: ", list(BCOLORS), self.config.bcolor)       # :668
        d.add_choice("Location: ", list(LOCATIONS), self.config.location)     # :669
        states = [self.config.show_horizontal, self.config.show_vertical,      # :670-672
                  self.config.bold_text, self.config.hide_text,
                  self.config.serif_font, self.config.use_overlay]
        d.set_insets(10, 25, 0)                                     # :673
        d.add_checkbox_group(3, 2, list(CHECKBOX_LABELS), states)   # :674
        if multiple_slices:                                         # :679
            d.set_insets(0, 25, 0)                                  # :680
            d.add_checkbox("Label all slices", self.config.label_all)          # :681
        if self.previous_scale_bar is not None:                     # :683
            d.enable_yes_no_cancel("OK", "Remove Scale Bar")        # :684
        return d

    def persist_configuration(self):
        """`persistConfiguration`, `:262-264` — `sConfig.updateFrom(config)`.

        One line, and it is the line the module docstring's second defect lives in: every
        field of the dialog reaches the static except `location`, which `update_from` writes
        from a constant. **The static is mutated in place**, not replaced, which matters
        because `:27`'s field initialiser has already taken a copy for this instance.
        """
        STATICS["sConfig"].update_from(self.config)                 # :259


def _jround(value: float) -> int:
    """`Math.round(double)` — floor(x + 0.5), which is **half away from zero only upward**.

    Not Python's `round`, which is banker's, and not `int(x + 0.5)`, which truncates toward
    zero and so rounds -2.5 to -2 where Java gives -2 as well but -2.6 to -2 where Java gives
    -3. Every use here is on a non-negative length or a `fontSize*0.25`, so the two agree on
    every reachable input and the rule is spelled out because the next caller's might not be.
    """
    return math.floor(value + 0.5)


def _jdiv(numerator: int, denominator: int) -> int:
    """Java's integer `/` — truncation **toward zero**, which Python's `//` is not.

    `//` floors, so the two agree on every non-negative numerator and disagree by one on
    every negative one that does not divide exactly: `-3/2` is -1 in Java and -2 in Python.

    **Reachable on four of the six sites here, and the measurement is what said so.** The
    first draft of this module used `//` throughout, and `tools/scale_bar_survey.py --compare`
    came back with 202 differing cells out of 4,985 — every one of them a coordinate one pixel
    off, in `hText.x` and `vText.y`. Both are `(box - text)/2` (`ScaleBar.java:535`, `:546`),
    and the numerator goes negative whenever the **label is wider than the bar it labels**,
    which is the ordinary case for a short bar on a long unit string. So this is not a
    defensive spelling of an operator: it is four coordinates that were wrong.

    `getOuterMarginSizeInPixels:406` and `getInnerMarginSizeInPixels:415` take it too, where
    the numerator cannot be negative. Written the same way because the *operator* is the same
    operator, and a reader who found two of six spelled differently would have to work out
    which halves were argued and which were accidents.
    """
    quotient = abs(numerator) // abs(denominator)
    return quotient if (numerator >= 0) == (denominator >= 0) else -quotient


def _rect_roi(rect: _Rect, fill) -> roi_module.Roi:
    """`new Roi(x, y, width, height)` with `setFillColor` — `:304-306`, `:316-318` and their
    vertical twins. Tagged `|SB|` at the `overlay.add(roi, SCALE_BAR)` call, which PyFiji
    puts on the ROI's own `name` because an overlay here is a list."""
    return roi_module.Roi(x=rect.x, y=rect.y, width=rect.width, height=rect.height,
                          fill_color=fill, name=SCALE_BAR)


def _text_roi(x, y, text, family, style, size, stroke, angle=0.0) -> roi_module.Roi:
    """`new TextRoi(x, y, text, font)` — `TextRoi.java:71-74`, whose `init` ends in
    `updateBounds()` (`:112`).

    The constructor starts the ROI at `(x, y, 1, 1)` (`:72`) and `updateBounds` grows it to
    the text, which `text_roi.update_bounds` is. A `TextRoi` reports `RECTANGLE` as its type
    and is told apart by its subtype, which is `roi.Roi.subtype`'s own reason for existing.

    **It is `TextRoi.java:71-74` and not `:48-58`, and the difference is the ascent.**
    `ScaleBar.java:329` and `:334` call `new TextRoi(x, y, text, font)` — the `(int,int,…)`
    overload, whose `y` is the box's top edge. The `(String,double,double,…)` overload one
    constructor up subtracts `metrics.getAscent()` and takes a baseline, which is
    `text_roi.box_from_baseline` and is what `CalibrationBar.java:371` and `AboutBox.java:70`
    call. Two of this port's three producers reach one and one reaches the other; checked
    against the pinned tree by `tests/test_scale_bar.py` rather than stated here, because
    [#636](https://github.com/aseeber/PyFiji/issues/636) found `calibration_bar` had this
    wrong for 282 tickets.
    """
    bounds = text_roi.update_bounds(x, y, 1, 1, text, size, style, family)
    return roi_module.Roi(x=int(bounds[0]), y=int(bounds[1]),
                          width=int(bounds[2]), height=int(bounds[3]),
                          subtype=roi_decoder.SUBTYPE_TEXT, text=text,
                          text_font=(family, style, size), angle=angle,
                          anti_alias=True if angle != 0.0 else text_roi.is_antialiased(),  # TextRoi.java:108,704
                          stroke_color=stroke, name=SCALE_BAR)


class _BarDialogListener:
    """`ScaleBar.BarDialogListener`, `:688-741`. One method, read in widget order.

    **The read order is the add order and nothing else**, so the seven numeric/choice reads
    and the six booleans have to match `bar_dialog` exactly; `getNextChoice` and
    `getNextChoiceIndex` both advance the same cursor, which is why `:704-707`'s two spellings
    of the location read are interchangeable for the cursor and not for the recorder.

    **`imp.isComposite()` forces the overlay on** (`:709-710`), because there is no single
    processor to burn a bar into on a composite.

    **The old macro syntax is repaired here** (`:713-722`): a macro from before vertical bars
    existed meant *thickness* by `height=`, and the tell is both `showHorizontal` and
    `showVertical` coming back false under a macro. The repair moves `vBarHeight` into
    `barThicknessInPixels` — but only when the value is not 50 and the options name `height`
    without naming `thickness`.

    **The digits come from the text fields' own text** (`:724-730`), not from the parsed
    numbers, which is the reason `get_digits` takes a string at all: `0.50` and `0.5` are one
    number and two labels.
    """

    def __init__(self, plugin: ScaleBar, multiple_slices: bool):
        self.plugin = plugin
        self.multiple_slices = multiple_slices                      # :695

    def dialog_item_changed(self, gd, event=None) -> bool:
        cfg = self.plugin.config
        imp = self.plugin.imp
        cfg.h_bar_width = gd.get_next_number()                      # :700
        cfg.v_bar_height = gd.get_next_number()                     # :701
        cfg.bar_thickness_in_pixels = int(gd.get_next_number())     # :702
        cfg.font_size = int(gd.get_next_number())                   # :703
        cfg.color = gd.get_next_choice()                            # :704
        cfg.bcolor = BCOLORS[gd.get_next_choice_index()]            # :705
        if imp is not None and imp.roi is not None:                 # :706
            cfg.location = gd.get_next_choice()                     # :707
        else:
            cfg.location = LOCATIONS[gd.get_next_choice_index()]    # :709
        cfg.show_horizontal = gd.get_next_boolean()                 # :710
        cfg.show_vertical = gd.get_next_boolean()                   # :711
        cfg.bold_text = gd.get_next_boolean()                       # :712
        cfg.hide_text = gd.get_next_boolean()                       # :713
        cfg.serif_font = gd.get_next_boolean()                      # :714
        cfg.use_overlay = gd.get_next_boolean()                     # :715
        from pyfiji.ij1.hyper_stack_converter import is_composite

        if is_composite(imp):                                       # :716
            cfg.use_overlay = True                                  # :717
        if self.multiple_slices:                                    # :718
            cfg.label_all = gd.get_next_boolean()                   # :719
        if not cfg.show_horizontal and not cfg.show_vertical and IJ.is_macro():   # :720
            cfg.show_horizontal = True                              # :726
            options = macro.get_options()                           # :165
            if (int(cfg.v_bar_height) != 50 and options is not None
                    and "height=" in options and "thickness=" not in options):    # :728
                cfg.bar_thickness_in_pixels = int(cfg.v_bar_height)  # :729
            cfg.v_bar_height = 0.0                                  # :730
        numeric_fields = gd.get_numeric_fields()                    # :732
        if numeric_fields is not None:                              # :733
            cfg.h_digits = get_digits(numeric_fields[0].text)       # :734-735
            cfg.v_digits = get_digits(numeric_fields[1].text)       # :736-737
        self.plugin.update_scalebar(True)                           # :738
        return True                                                 # :739


def _is_grey_triple(color: tuple[int, int, int]) -> bool:
    return color[0] == color[1] and color[1] == color[2]


def _grey_lum(color: tuple[int, int, int]) -> tuple[int, int, int]:
    """Java2D `IndexColorModel.getDataElements(rgb)` BT.601 integer luminance."""
    lum = (int(color[0]) * 77 + int(color[1]) * 150 + int(color[2]) * 29 + 128) >> 8
    return (lum, lum, lum)


def _measured_glyph_sizes(style: str, antialiased: bool) -> tuple[int, ...]:
    """The font sizes `src/pyfiji/ij1/glyph_pixels.txt` actually carries for one row.

    **Derived off the asset rather than written down**, because the written-down list was
    already wrong: the atlas gained 15 after the sentence naming "9, 12, 14 and 18" was
    written, and a refusal that names a size it *does* carry sends the next reader to
    measure a row that is already there. `fonts.glyph_pixels` is the lookup and this is the
    same table's key set, so the two cannot drift.
    """
    return tuple(sorted(size for st, size, aa in fonts._load_pixels()
                        if st == style and aa == bool(antialiased)))


def _validate_text_roi_for_atlas(roi, *, allow_cardinal_vertical: bool = False) -> tuple[str, str, int, int]:
    """Check `TextRoi` capabilities common to both measured glyph atlases.

    **The antialiasing flag is no longer one of them.** `TextRoi.init:108` copies the
    `antialiasedText` static into the ROI and `Edit ▸ Options ▸ Fonts...`'s *Antialiased*
    checkbox writes that static, so `roi.anti_alias` is false for every label drawn after it
    is unticked. `glyph_pixels.txt` carries the `aa=false` binary stencil beside the
    `aa=true` coverage for the same (style, size) rows, so both arms read one atlas and the
    only thing that changes is what a level means — see `_rgb_text_blend_table`.
    """
    if roi.text is None:
        raise NotTranscribed("ScaleBar.draw_overlay_on_processor reached a SUBTYPE_TEXT Roi with no text")
    rot = fonts.cardinal_vertical_angle(roi.angle)
    if rot is None or (rot != 0 and not allow_cardinal_vertical):
        raise NotTranscribed(
            f"ScaleBar.draw_overlay_on_processor does not transcribe rotated TextRoi "
            f"(angle={roi.angle}) on this surface — cardinal 90/270° rotated greyscale "
            f"labels are supported on 8/16/32-bit overlays and ImagePlus.flatten(), while "
            f"opaque RGB ColorProcessor LCD_HRGB requires headful ClearType (#612)")
    family, style, size = (roi.text_font if roi.text_font is not None else
                           (text_roi.DEFAULT_FAMILY, text_roi.DEFAULT_STYLE, text_roi.DEFAULT_SIZE))
    resolved = fonts.resolve_family(family).lower()
    if resolved not in ("dialog", "sansserif", "arial", "serif", "times new roman"):
        raise NotTranscribed(
            f"ScaleBar.draw_overlay_on_processor has no measured glyphs for font family "
            f"{family!r} — measured atlases cover Arial / SansSerif / Dialog and "
            f"Serif / Times New Roman only")
    return family, style, size, rot


def _text_roi_line_x(roi, line: str, sx: int, sw: int,
                     family: str, style: str, size: int) -> int:
    if roi.justification == text_roi.LEFT:
        return sx
    width = fonts.font_metrics_string_width(line, size, style, family)
    if width is None:
        raise NotTranscribed(
            f"ScaleBar.draw_overlay_on_processor has no measured advance for "
            f"{family} {style} {size}")
    if roi.justification == text_roi.CENTER:
        return sx + int((sw - width) / 2)
    return sx + sw - width


def _rgb_text_blend_table(colour, antialiased: bool):
    """How one glyph level and one background subpixel make a pixel, or `None`.

    `ImageProcessor.drawOverlay:1804-1808` hands each ROI to `drawRoi:1787-1797`, which
    paints `TextRoi.drawText`'s glyphs onto `ColorProcessor.createImage()`'s opaque
    `DirectColorModel(24)` surface — so `Java2.setAntialiasedText(g, getAntiAlias())`
    (`TextRoi.java:276`, `Java2.java:20-28`) decides between LCD_HRGB coverage and a binary
    stencil, and the answer is a different table rather than a different code path.

    **Three arms, and only the first is a direct lookup.**

    *Measured ink* — `text_blend.txt` holds the whole level × background grid for black and
    white, so those two are read straight out whichever the flag is.

    *`{0, 255}^3` corner inks, antialiased* — identical to `image_processor._draw_string2`
    (`image_processor.py:5018-5028`) and for its measured reason: LCD subpixel compositing
    is per channel, so a channel whose ink is 0 follows `text_blend(True, 0)`'s row and one
    whose ink is 255 follows `text_blend(True, 0xFFFFFF)`'s. That covers the default
    `Roi.ROI_COLOR` yellow `(255, 255, 0)`, which is the ink a `TextRoi` carrying no
    explicit stroke arrives with. An intermediate channel value is **not** covered and
    still refuses: its row is a measurement `tools/glyph_pixels_reference.js` would have to
    take.

    *Any ink, non-antialiased* — with the text antialiasing hint off Java2D rasterizes two
    coverage levels and nothing between (`glyph_pixels.txt`'s `aa=false` rows are `0`/`1`),
    and the measured `false` rows say what that costs: `text_blend(False, 0)`'s level-1 row
    is 0 at every one of the 256 backgrounds and `text_blend(False, 0xFFFFFF)`'s is 255 at
    every one. A row that does not read its background is the ink written through, so every
    `(r, g, b)` is covered here and not just the corners — there is no subpixel arithmetic
    left for an intermediate value to change.
    """
    fg = (int(colour[0]) << 16) | (int(colour[1]) << 8) | int(colour[2])
    blend = fonts.text_blend(antialiased, fg)
    if blend is not None:
        return np.frombuffer(b"".join(blend), dtype=np.uint8).reshape(len(blend), 256)
    rgb_vals = tuple(int(v) for v in colour)
    if len(rgb_vals) != 3:
        return None
    n_levels = 8 if antialiased else 2
    return np.stack([
        np.frombuffer(b"".join(fonts.text_blend_channel(antialiased, v)),
                      dtype=np.uint8).reshape(n_levels, 256)
        for v in rgb_vals
    ])


def _draw_rgb_overlay(overlay, processor: image_processor.Plane) -> image_processor.Plane:
    """`ColorProcessor.drawOverlay`, using measured glyphs (`glyph_pixels.txt`).

    **Both antialiasing arms, and the flag is the ROI's own.** `TextRoi.drawText:276` is
    `Java2.setAntialiasedText(g, getAntiAlias())`, so the atlas row and the blend table both
    follow `roi.anti_alias` rather than a constant: LCD_HRGB subpixel coverage when it is
    set, the binary `0`/`1` stencil when *Edit ▸ Options ▸ Fonts...*'s *Antialiased* is
    unticked. `_rgb_text_blend_table` is what the two levels then mean, and
    `image_processor._composite` is one walk over the glyphs for either.
    """
    h, w = processor.height, processor.width
    out = processor.pixels.copy()
    painter = RasterPainter(w, h, buffer=out)

    for r in overlay:
        if r.subtype != roi_decoder.SUBTYPE_TEXT:
            roi_module.draw_roi(
            painter, int(r.x), int(r.y), int(r.width), int(r.height),
            1.0, show_handles=False, roi=r)
            continue
        family, style, size, _rot = _validate_text_roi_for_atlas(r, allow_cardinal_vertical=False)
        colour = r.stroke_color if r.stroke_color is not None else roi_module.ROI_COLOR
        if r.fill_color is not None:
            painter.set_color(r.fill_color)
            painter.fill_rect(int(r.x), int(r.y), int(r.width), int(r.height))
        table = _rgb_text_blend_table(colour, r.anti_alias)   # TextRoi.java:276
        if table is None:
            raise NotTranscribed(
                f"ScaleBar.draw_overlay_on_processor has no measured RGB LCD text blend "
                f"for ink {colour!r} — src/pyfiji/ij1/text_blend.txt measures the antialiased "
                f"level × background grid for 0 and 0xFFFFFF, which covers {{0, 255}}^3 "
                f"corner inks by channel independence and no intermediate channel value; "
                f"tools/glyph_pixels_reference.js is what would widen it")
        _, descent, _, font_height = fonts.java_font_metrics(size, family)
        channels = np.empty((h, w, 3), dtype=np.uint8)
        channels[:, :, 0] = (out >> 16) & 0xFF
        channels[:, :, 1] = (out >> 8) & 0xFF
        channels[:, :, 2] = out & 0xFF
        before = channels.copy()
        sx, sy, sw = int(r.x), int(r.y), int(r.width)
        for line in text_roi.split_lines(r.text):
            px = _text_roi_line_x(r, line, sx, sw, family, style, size)
            placed = image_processor._text_glyphs(line, size, style, r.anti_alias, family)
            if placed is None:
                sizes = _measured_glyph_sizes(style, r.anti_alias)
                raise NotTranscribed(
                    f"ScaleBar.draw_overlay_on_processor has no measured RGB glyphs for "
                    f"{family} {style} {size}px antialiased={r.anti_alias} or a code point in "
                    f"{line!r} — glyph_pixels.txt covers SansSerif "
                    f"sizes {', '.join(str(s) for s in sizes)}")
            glyphs, _ = placed
            shifted = [(px + pen, glyph) for pen, glyph in glyphs]
            image_processor._composite(channels, shifted, sy + font_height - descent, table)
            sy += font_height
        changed = np.any(channels != before, axis=2)
        if changed.any():
            c = channels[changed].astype(np.uint32)
            out[changed] = np.uint32(0xFF000000) | (c[:, 0] << 16) | (c[:, 1] << 8) | c[:, 2]

    return processor.like(out)


def _draw_8bit_overlay(overlay, processor: image_processor.Plane) -> image_processor.Plane:
    """`ByteProcessor.drawOverlay`, greyscale Java2D text (`glyph_pixels_grey.txt` / `glyph_serif.txt`).

    Supports any 24-bit RGB ROI/text ink on the default greyscale ramp and on custom
    greyscale 8-bit LUTs (e.g. inverted or gamma LUTs), matching Java2D's `IndexColorModel`
    BT.601 luminance + `initInverseGrayLut` (`<=` tie-break for fills/strokes/partial AA
    coverage, `<` tie-break for full-coverage text `a == 255` and `aa=False` stencils).
    Non-greyscale 8-bit LUTs still raise `NotTranscribed` (`ByteIndexed` 8x8 dithering).
    """
    h, w = processor.height, processor.width
    palette = processor.palette
    if palette is not None:
        arr = np.asarray(palette, dtype=np.int64)
        if not np.all((arr[:, 0] == arr[:, 1]) & (arr[:, 1] == arr[:, 2])):
            raise NotTranscribed(
                "ScaleBar.draw_overlay_on_processor does not transcribe Java2D "
                "ByteIndexed dithering for non-greyscale 8-bit LUTs")
        pal_g = arr[:, 0]
    else:
        pal_g = np.arange(256, dtype=np.int64)

    ramp = np.arange(256, dtype=np.int64)
    if len(pal_g) == 256 and np.array_equal(pal_g, ramp):
        inv_lt = ramp.astype(np.uint8)
        inv_le = inv_lt
    else:
        dist = np.abs(ramp[:, None] - pal_g[None, :])
        inv_lt = np.argmin(dist, axis=1).astype(np.uint8)
        inv_le = (len(pal_g) - 1 - np.argmin(dist[:, ::-1], axis=1)).astype(np.uint8)

    out = processor.pixels.copy()

    for r in overlay:
        if r.subtype == roi_decoder.SUBTYPE_TEXT:
            family, style, size, rot = _validate_text_roi_for_atlas(r, allow_cardinal_vertical=True)
            sx, sy, sw, sh = int(r.x), int(r.y), int(r.width), int(r.height)
            if r.fill_color is not None:
                flum = _grey_lum(r.fill_color)[0]
                if rot == 0:
                    fx0, fy0, fw, fh = sx, sy, sw, sh
                elif rot == 90:
                    fx0, fy0, fw, fh = sx, sy - sw, sh, sw
                else:
                    fx0, fy0, fw, fh = sx - sh, sy, sh, sw
                x0, y0 = max(0, fx0), max(0, fy0)
                x1, y1 = min(w, fx0 + fw), min(h, fy0 + fh)
                if x0 < x1 and y0 < y1:
                    out[y0:y1, x0:x1] = inv_le[flum]
            ink = r.stroke_color if r.stroke_color is not None else roi_module.ROI_COLOR
            fg_lum = _grey_lum(ink)[0]
            fg_idx = inv_lt[fg_lum]
            _, descent, _, font_height = fonts.java_font_metrics(size, family)
            adv = fonts.advances(size, style, family)
            aa = bool(r.anti_alias)
            if rot != 0 and not aa:
                raise NotTranscribed(
                    f"ScaleBar.draw_overlay_on_processor has no un-antialiased rotated "
                    f"8-bit glyphs for {family} {style} {size}px angle={rot}")
            if aa:
                table = fonts.glyph_pixels_grey(size, style, family, angle=rot)
            else:
                table = fonts.glyph_pixels(size, style, antialiased=False, family=family)
            if table is None or adv is None:
                raise NotTranscribed(
                    f"ScaleBar.draw_overlay_on_processor has no measured 8-bit glyphs for "
                    f"{family} {style} {size}px antialiased={aa} angle={rot}")
            first, glyphs = table
            adv_first, widths = adv
            cur_y = sy
            for line in text_roi.split_lines(r.text):
                px = _text_roi_line_x(r, line, sx, sw, family, style, size)
                baseline = cur_y + font_height - descent
                if rot == 0:
                    ax, ay = int(px), baseline
                elif rot == 90:
                    ax, ay = sx + (baseline - sy), sy - (int(px) - sx)
                else:
                    ax, ay = sx - (baseline - sy), sy + (int(px) - sx)
                for ch in line:
                    gi, wi = ord(ch) - first, ord(ch) - adv_first
                    if not (0 <= gi < len(glyphs) and 0 <= wi < len(widths)):
                        raise NotTranscribed(
                            f"ScaleBar.draw_overlay_on_processor has no measured 8-bit glyph "
                            f"for {ch!r} in {family} {style} {size}px")
                    glyph = glyphs[gi]
                    if glyph is not None:
                        if aa:
                            gx, gy, gw, gh, cov_bytes = glyph
                            x0, y0 = ax + gx, ay + gy
                            sx0, sy0 = max(0, -x0), max(0, -y0)
                            dx0, dy0 = max(0, x0), max(0, y0)
                            dx1, dy1 = min(w, x0 + gw), min(h, y0 + gh)
                            if dx1 > dx0 and dy1 > dy0:
                                block = np.frombuffer(cov_bytes, dtype=np.uint8).reshape(gh, gw)
                                cov = block[sy0:sy0 + (dy1 - dy0), sx0:sx0 + (dx1 - dx0)]
                                dst_view = out[dy0:dy1, dx0:dx1]
                                full = cov == 255
                                if full.any():
                                    dst_view[full] = fg_idx
                                partial = (cov > 0) & (~full)
                                if partial.any():
                                    a = cov[partial].astype(np.int64)
                                    bg_lum = pal_g[dst_view[partial]]
                                    blended = fonts.grey_blend(a, bg_lum, fg_lum)
                                    dst_view[partial] = inv_le[blended]
                        else:
                            gx, gy, gw, gh, _grey, levels = glyph
                            x0, y0 = ax + gx, ay + gy
                            sx0, sy0 = max(0, -x0), max(0, -y0)
                            dx0, dy0 = max(0, x0), max(0, y0)
                            dx1, dy1 = min(w, x0 + gw), min(h, y0 + gh)
                            if dx1 > dx0 and dy1 > dy0:
                                block = np.frombuffer(levels, dtype=np.uint8).reshape(gh, gw)
                                mask = block[sy0:sy0 + (dy1 - dy0), sx0:sx0 + (dx1 - dx0)] != 0
                                out[dy0:dy1, dx0:dx1][mask] = fg_idx
                    step = widths[wi]
                    if rot == 0:
                        ax += step
                    elif rot == 90:
                        ay -= step
                    else:
                        ay += step
                cur_y += font_height
        else:
            fc, sc = r.fill_color, r.stroke_color
            if fc is None and sc is None:
                sc = roi_module.ROI_COLOR
            remapped = replace(
                r,
                fill_color=_grey_lum(fc) if fc is not None else None,
                stroke_color=_grey_lum(sc) if sc is not None else None,
            )
            painter = RasterPainter(w, h)
            roi_module.draw_roi(
                painter, int(remapped.x), int(remapped.y),
                int(remapped.width), int(remapped.height),
                1.0, show_handles=False, roi=remapped)
            touched = (painter.buffer & np.uint32(0xFF000000)) != 0
            if touched.any():
                grey = (painter.buffer[touched] & np.uint32(0xFF)).astype(np.int64)
                out[touched] = inv_le[grey]

    return processor.like(out)


def _remap_8bit_buffer_color(processor: image_processor.Plane,
                             color: tuple[int, int, int] | None) -> tuple[int, int, int] | None:
    if color is None:
        return None
    idx = image_processor.best_index(processor, color)
    if idx == 0:
        return (1, 1, 1)
    return (idx, idx, idx)


def _draw_16_32_overlay(overlay, processor: image_processor.Plane) -> image_processor.Plane:
    """`ScaleBar.drawOverlayOnProcessor:620-655` — buffer ByteProcessor + range remap."""
    h, w = processor.height, processor.width
    painter = RasterPainter(w, h)

    for r in overlay:
        if r.subtype == roi_decoder.SUBTYPE_TEXT:
            _validate_text_roi_for_atlas(r, allow_cardinal_vertical=True)
        remapped = replace(
            r,
            fill_color=_remap_8bit_buffer_color(processor, r.fill_color),
            stroke_color=_remap_8bit_buffer_color(processor, r.stroke_color),
        )
        roi_module.draw_roi(
            painter, int(remapped.x), int(remapped.y),
            int(remapped.width), int(remapped.height),
            1.0, show_handles=False, roi=remapped)

    buf = (painter.buffer & 0xFF).astype(np.uint8)
    mask = buf > 0
    out = processor.pixels.copy()
    if mask.any():
        lo, hi = processor.range()
        scaled = buf[mask].astype(np.float64) * ((hi - lo) / 255.0) + float(np.float32(lo))
        rounded = np.floor(scaled + 0.5).astype(np.int64)
        if processor.image_type == image_plus.GRAY16:
            out[mask] = np.clip(rounded, 0, 65535).astype(np.uint16)
        else:
            out[mask] = rounded.astype(np.int32).astype(np.float32)
    return processor.like(out)


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: `IJ_Props.txt`'s `tools06`, a bare class name with nothing in parentheses — so the
#: argument is `""` and `run("")` is the live path. Nothing in the class reads `arg`.
MENU_ROWS = {"Scale Bar...": ""}                                    # tools06
MENU_COMMAND = ScaleBar
