"""TRANSCRIPTION — ij/plugin/frame/ColorPicker.java, `Image > Color > Color Picker...`.

414 lines over three classes, one row, and until
[#499](https://github.com/aseeber/PyFiji/issues/499) **the refusal was at statement one**:
this class's `run` is its constructor and the constructor opens `super("CP")`, a
`ij.plugin.frame.PlugInDialog` (`PlugInDialog.java:11`). So
[#335](https://github.com/aseeber/PyFiji/issues/335) filed the row under **a non-image
top-level window** and added no vocabulary; #499 built that class — `ui/plug_in_dialog.py` —
and this is the first of its six labels to come back. Findings:
`docs/wayfinder/plug-in-dialog.md`.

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

**THE `dlg=` TERM AND THE `wins=` TERM ARE THE SAME WINDOW, WHICH NO EARLIER LANDING HAS
HAD.** `command_effects.js`' dismisser polls `java.awt.Window.getWindows()` for a *showing
`Dialog`*, records it as `class[title]` and then cancels it — through a button named in
`CANCEL_ORDER` if it finds one, and otherwise by `setVisible(false); dispose()`. This window
has no button at all (`:36-49` is a canvas and a read-only field), so the reference took the
`hideDialog` arm; and `dispose()` is **not** `close()`, which is `:60-65` and is reached only
from `windowClosing`. That is why one cell can say both *a dialog was seen and dismissed* and
*a window named `CP` is still registered*: `wins=` is `WindowManager.getNonImageTitles()`,
a list, and nothing the dismisser did touches it. `Line Width... `'s cell (`:162`) carries no
`dlg=` term for the complementary reason — a `PlugInFrame` is a `Frame` and the dismisser
only looks at `Dialog`s.

`Prefs.saveLocation(LOC_KEY, ...)` at `:63` is therefore **not** reached by the reference
either, which is what `LOC_KEY` below already recorded from the preferences side.

WHAT IS TRANSCRIBED, AND THE ONE HALF THAT IS NOT
==================================================
`ColorGenerator extends ColorProcessor` (`:79`), so the palette this row displays is drawn
into an `ImageProcessor` PyFiji has the operations for: `drawColors` (`:89-124`) is
`setRoi`/`fill` over a 110x320 grid, a hue-saturation sweep through `Color.getHSBColor`, and
`drawRamp`, `resetBW`, `flipper` and `drawSpectrum` beside it. **That half is arithmetic and
the window is not**, which is the opposite balance from `ij1/channels.py`, whose subject is
entirely widgets — and it is why this row rather than that one is the one #499 landed.

`ColorCanvas`'s **mouse handlers** (`:279-346`, `:355-380`) are the half that is not, and
until [#612](https://github.com/aseeber/PyFiji/issues/612) the absence was given as one
name: `Toolbar.setForegroundColor` (`Toolbar.java:937-955`). That sentence read

    PyFiji's `toolbar.FOREGROUND_COLOR` and `BACKGROUND_COLOR` are module constants read
    once out of `IJ_Prefs.txt` and there is no setter in the file ... because ij1's
    setter's tail is a toolbar repaint over every icon whose string contains `C123`, a
    `ColorPicker.update()` call back into this window, `setRoiColor` and two
    `IJEventListener` notifications.

and **four of the five things it priced sit below an early return.** `:943-944`'s
`if (instance==null) return` is above the `C123` loop, above `ColorPicker.update`, above
`setRoiColor` and above `fillColorSet`; only the notify at `:942` is above it. So the
method a port with no toolbar widget runs is **three statements**, and the sentence was
pricing an arm its own caller cannot enter. #612 built it for the macro built-in
`setForegroundColor(r,g,b)`, tail included, because `ui/toolbar.Toolbar.__init__` installs
a `repaint_listener` and a PyFiji with a window *does* have an instance.

**What this row still waits on is the window**, which is what the name above it says and
is unchanged: these handlers need `ColorCanvas`'s 110x320 grid and the `ColorGenerator`
that paints it, not the setter they would end in.

**An earlier clause of the same sentence named the wrong thing and
[#538](https://github.com/aseeber/PyFiji/issues/538) deleted it rather than softening it.**
It read *"and `ij1/event_listener.py` already refuses that last family under a listener
registry"*, which stopped being true the moment that module stopped refusing anything: the
`IJEventListener` bus is built, `IJ.notify_event_listeners` is live, and `closed()` below
calls it. **And `FOREGROUND_COLOR_CHANGED` and `BACKGROUND_COLOR_CHANGED` have publishers
now** — `toolbar.set_foreground_color:942` and `set_background_color:967` — so of the five
events, only `TOOL_CHANGED` is left without one, behind `Toolbar.setTool2`.

`editColor()` (`:372-380`) is the double-click arm and stops one class earlier: it is
`new ColorChooser(...)`, the same absence `ij1/lut_editor.py` records for
`ColorChooser.java:45`.

TWO CONSEQUENCES OF THE PALETTE BEING A PICTURE
================================================
* `setAntialiasedText(true)` (`:86`) is set on the generator and **nothing drawColors calls
  draws a string**: `drawLabel` (`:160-165`) is the only `drawString` in the class and both
  of its callers are guarded by `backgroundInFront`, which the constructor's two calls pass
  `false`. So the flag is inert for this row. It matters for `ColorCanvas`, which paints the
  hex value over the swatch under the pointer, and that is the half above.
* the palette is not a LUT. `ij1/lut.py` and `ij1/lut_loader.py` build 256-entry tables;
  this is a 110x322 `ColorProcessor` whose pixels are a picture of colours, and nothing in
  either file reads it.

`Prefs.getGuiScale()` SCALES THE CANVAS AND NOTHING THE GENERATOR DRAWS
=======================================================================
`:33-34` multiply the processor's *size* by the scale and `:38` hands `drawColors` the four
unscaled constants, whose own body then opens with the literal `setRoi(0, ybase, 110, 320)`
(`:93`). So above a scale of 1.0 ij1 allocates a bigger processor and paints the same
110x322 picture into its top-left corner — and `ColorCanvas.paint` (`:276`) then scales
`ip.createImage()` by the scale *again*, to `width*scale` by `height*scale`, inside a canvas
that is only `width` by `height`. ADR 0001 pins `gui.scale` at 1.0 on the target install and
`prefs.load` refuses any other value, so no path in this port reaches that state; it is
written down because a reader who assumed the scale was applied consistently would look for a
bug in the transcription instead of in ij1.

WHAT IS NOT TRANSCRIBED
=======================
* **`Prefs.getLocation(LOC_KEY)` / `Prefs.saveLocation`** (`:52-56`, `:63`). Neither is
  called here, so the window is centred on every open and remembers nothing.
  `ij1/line_width_adjuster.py` carries the same absence and the evidence that it costs
  its cell nothing; `LOC_KEY` below carries this row's version of that evidence.

  **The reason moved with [#657](https://github.com/aseeber/PyFiji/issues/657) and the
  behaviour did not.** This bullet used to read *"`ij1/prefs.py` has no location family
  at all"*, which was true of thirteen sites in twelve files until that ticket built the
  pair for `MemoryMonitor`. What is absent now is this class's own two calls, and ADR
  0022's *What this does not decide* is why they are: each geometry key arrives with the
  window that writes it.
* ~~**`IJ.notifyEventListeners(IJEventListener.COLOR_PICKER_CLOSED)`** (`:64`)~~ — **built by
  [#538](https://github.com/aseeber/PyFiji/issues/538)**, and it is the one statement of
  `close()` that is neither the superclass's nor the static's. `tools/silent_arms.py` is what
  caught this bullet still standing after the call went live, which is the gate working on
  the commit that made it wrong.
* **`addKeyListener(IJ.getInstance())`** (`:35`, and `ColorCanvas.java`-side at `:262`) — the
  main window's key handling, which is `ui/main_window`'s and not a per-window registration
  in this port. `ij1/line_width_adjuster.py` names the same absence.
* **`ColorPicker.update()`** (`:67-75`), the static that lets `ij.gui.Toolbar` push a colour
  change into this window, is transcribed below (`update()`), refreshing the
  `ColorGenerator` background/foreground swatches, repainting the canvas, and updating
  the hex text field when `instance` is open.
* **the three `ColorGenerator` methods `drawColors` never calls**: `drawColor` (`:126-130`),
  `drawLabel` (`:160-165`) and the `backgroundInFront` arms of `refreshBackground` and
  `refreshForeground`. All four are reached from `ColorCanvas.mousePressed` and are above.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import image_processor, java_color, prefs
from pyfiji.ij1.image_plus import COLOR_RGB
from pyfiji.ij1.image_processor import Plane

# **`toolbar` and `roi_defaults_dialog` are imported inside the four functions that read
# them**, which is `stack_combiner._background_color`'s rule and the reason it gives:
# `ij1/toolbar.py` reads `bcolor`, `fcolor` and `prefs.options` at import time and
# `ij1/roi_defaults_dialog.py` reads `roicolor` and `.group.names`, and `Executer`'s walk
# imports every module that declares a row — so a name at the top of this file would serve
# those five keys from their defaults before `prefs.load()` could run, and
# `prefs.PrefsLoadedTooLate` would fire in a test file that does not mention this module at
# all. That is not hypothetical here: it is what the first draft of #499 did, and
# `tests/test_command_registry.py` is the file it broke.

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
#:
#: #499 adds the mechanism behind that ordering and it is not a race: the dismisser's
#: `hideDialog` arm is `setVisible(false); dispose()`, and `close()` — the only writer of
#: this key — is reached from `windowClosing` alone. So the reference could not have
#: recorded `cp.loc` however long it had waited, and the team's `IJ_Prefs.txt` agrees:
#: `docs/wayfinder/ij-prefs-fixture.txt` carries no `.cp.loc` line.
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

#: `:82`, `ColorGenerator.colors` — **eight RGB ints with no reader in the class**.
#: `grep -n "colors\[" ColorPicker.java` answers with nothing: the field is initialised and
#: never indexed, so the array is dead in ij1 itself. Declared rather than dropped for the
#: reason `channels.MODES` is: a reader diffing the two files needs to find it, and its
#: *deadness* is the finding.
UNUSED_COLORS = (0xFF0000, 0x00FF00, 0x0000FF, 0xFFFFFF,
                 0x00FFFF, 0xFF00FF, 0xFFFF00, 0x000000)

#: `:22`, `static ColorPicker instance` — **held opaquely, never called into**, exactly as
#: `line_width_adjuster.instance` is. What it is for is the test at `:26`: whether a window
#: is already up, and therefore whether a click raises one or builds one.
#:
#: A module global rather than a class attribute because that is what ij1's `static` is, and
#: because `Executer` builds a fresh object per click.
#:
#: **Cleared by `ui/color_picker`'s `close`**, which is `:62`'s `instance = null`. Without
#: that clearing a click after the user shut the window would take the `to_front` arm on a
#: hidden widget and do nothing at all — the silent row ADR 0018 §3 refuses to have.
instance = None

#: What `ui/` installs so that this class can open its window — the same seam as
#: `line_width_adjuster.show_listener`, and installed by `ui/main_window.MainWindow.__init__`.
#:
#: Called with no arguments and **returns the window**, which is then `instance` above. No
#: argument because `IJ_Props.txt` `color12` is a bare class name: there is no initial state
#: a click can carry.
show_listener = None


def color_to_string(color):
    """`Colors.colorToString(Color)`, Colors.java:208-214 — `:43`'s seed for the hex field.

        if (color == null) return "none";
        String str = getColorName(color, null, false);
        if (str == null) str = "#"+getHexString(color);
        return str;

    `getColorName` is `roi_defaults_dialog.get_color_name`, transcribed there for
    `Edit ▸ Options ▸ Roi Defaults...` and reused rather than copied — which is that module's
    own ruling about where a foreign constant lives, applied from the second reader's side:
    *hosted at the site that reads it* stops being a rule the moment there are two sites, and
    the answer is still not a `colors.py`, because what the two readers share is **one
    function** and not a class. `ij1/images_to_stack.py`'s `Colors.decode` is a third
    fragment of the same 324-line file, hosted the same way.

    **The `null` default is what selects the lower-case table**, and it does so through a test
    on the *default's* first character (`Colors.java:82`): `getColorName(c, null, false)` is
    the three-argument overload with `useCapitalizedName` already decided, and passing `None`
    here reaches `get_color_name`'s own `default_name and default_name[0].isupper()` as
    `False`. So this function cannot reach that method's `colors2` refusal, which is the
    reason it can be a three-line composition rather than a transcription of its own.

    `getHexString` (`:227-236`) is `%06x` of `getRGB()&0x00ffffff` for an opaque colour and
    `%08x` for a translucent one. Every colour this port can hand it is an `(r, g, b)` triple
    with no alpha at all — `toolbar.FOREGROUND_COLOR` is `prefs.get(prefs.FCOLOR)` — so the
    opaque arm is the only one, and the translucent one is named rather than written because
    a three-element tuple has nothing to make eight digits out of.
    """
    from pyfiji.ij1 import roi_defaults_dialog

    if color is None:                                            # :209
        return "none"
    name = roi_defaults_dialog.get_color_name(color, None)       # :210
    if name is None:                                             # :211
        r, g, b = (int(v) for v in color)                        # `:229`, getRGB()
        return "#%06x" % ((r << 16) | (g << 8) | b)              # :212, the opaque arm
    return name                                                  # :213


def new_generator(width, height):
    """`new ColorGenerator(width, height, new int[width*height])`, ColorPicker.java:37.

    `ColorGenerator extends ColorProcessor` (`:79`) and its constructor is
    `super(width, height, pixels); setAntialiasedText(true);` (`:84-87`), so the pixels start
    as `width*height` zeros — `0x00000000`, which is transparent black and **not** the opaque
    black `new Color(0,0,0)` would give. The two rows above `ybase` are never painted, so the
    finished palette really does carry two rows of that value; the fill at `:93` starts at
    `ybase` and is 320 rows tall on a 322-row processor.

    `setAntialiasedText` has no counterpart here and none is needed — see the module
    docstring, where it is inert for every path this row takes.
    """
    return Plane(np.zeros((int(height), int(width)), dtype=np.uint32), COLOR_RGB)


def _hsb(hue, saturation, brightness):
    """`Color.getHSBColor(float, float, float)` — one packed `0xffRRGGBB`.

    `getHSBColor` is `new Color(Color.HSBtoRGB(h, s, b))` and `new Color(int)` sets the alpha
    to 255, so the value a subsequent `setColor(Color)` stores is `0xff000000|rgb`. That is
    `java_color.hsb_to_rgb`'s own return, and it is the difference between these swatches and
    every other fill in this file: the literal-int `setColor(0xffffff)` calls go through
    `ColorProcessor.setColor(int)` (`ColorProcessor.java:124-126`), which assigns `fgColor`
    **raw** and leaves the alpha byte zero.

    Scalars in and a scalar out, over `java_color`'s array shapes, because `drawColors` calls
    it 256 times inside two nested loops and the reading is per swatch.
    """
    packed = java_color.hsb_to_rgb(np.float32(hue), np.float32(saturation),
                                   np.float32(brightness))
    return int(np.asarray(packed).reshape(-1)[0])


def draw_ramp(plane, w, h):
    """`ColorGenerator.drawRamp()`, ColorPicker.java:198-206 — the grey column.

        for (int x=0; x<w; x++)
            for (int y=0; y<(h*16); y++) {
                r = g = b = (byte)y;
                set(x, ybase+y, 0xff000000 | ((r<<16)&0xff0000) | ((g<<8)&0xff00) | (b&0xff));
            }

    `w` and `h` are the generator's fields, assigned from `colorWidth` and `colorHeight` at
    the top of `drawColors` — so this is 22 columns by `16*16 = 256` rows, starting at
    `ybase`, and it is the left-hand grey ramp of the picker.

    **`(byte)y` is a sign-extending cast that the three masks undo.** For `y >= 128` the byte
    is `y-256` and `r<<16` is negative, but `&0xff0000` keeps only the low byte's worth of it
    and `(y-256) & 0xff == y & 0xff`. So the stored value is `0xff000000 | y<<16 | y<<8 | y`
    for every `y` in `0..255` and the cast changes nothing — written out because a reader
    checking a transcription against the Java has to satisfy themselves of that once.

    `set(x, y, value)` (`ColorProcessor.java:236-241`) is a bounds-checked store into the
    pixel array; a whole-array assignment is the same writes in one statement, and the
    bounds are `drawColors`' own constants.
    """
    y = np.arange(h * 16, dtype=np.uint32)                       # :201
    value = np.uint32(0xFF000000) | (y << 16) | (y << 8) | y     # :202-203
    pixels = plane.pixels.copy()
    pixels[YBASE:YBASE + h * 16, 0:w] = value[:, None]           # :203, set(x, ybase+y, ...)
    return plane.like(pixels)


def reset_bw(plane):
    """`ColorGenerator.resetBW()`, ColorPicker.java:208-216 — ij1's own *"Paints the Color
    Reset Button"*.

        setColor(0x000000);
        setRoi(92, ybase+300, 9, 7);  fill();
        drawRect(88, ybase+297, 9, 7);
        setColor(0xffffff);
        setRoi(89, ybase+298, 7, 5);  fill();

    Five statements and **three literal rectangles that share no constant with anything else
    in the class** — not `w`, not `h`, not `columns`. The little black square at
    `(92, 302)` with a white-filled outline over it at `(88, 299)` is the two-swatch
    *reset* icon, and `ColorCanvas.resetRect` (`:242`) is the 21x18 hit box over it.

    The `drawRect` is still black, because `setColor(0xffffff)` is the statement after it.
    """
    plane = image_processor.fill(plane, (92, YBASE + 300, 9, 7), 0x000000)     # :209-211
    plane = image_processor.draw_rect(plane, 88, YBASE + 297, 9, 7, 0x000000)  # :212
    return image_processor.fill(plane, (89, YBASE + 298, 7, 5), 0xFFFFFF)      # :213-215


def flipper(plane):
    """`ColorGenerator.flipper()`, ColorPicker.java:218-233 — ij1's own *"Paints the Flipper
    Button"*, and its comments name the three parts.

        int xa = 90; int ya = ybase+272; setColor(0x000000);
        drawLine(xa, ya, xa+9, ya+9);       //Main Body   (and its two neighbours)
        drawLine(xa, ya, xa, ya+5);         //Upper Arrow (and its three companions)
        drawLine(xa+9, ya+9, xa+9, ya+4);   //Lower Arrow (and its three companions)

    Eleven `drawLine`s making a two-headed diagonal arrow three pixels thick; the shape is
    drawn twice with a one-pixel offset rather than with `setLineWidth`, which is ij1's and
    is why the arrowheads are not symmetric about the body.
    """
    xa, ya = 90, YBASE + 272                                     # :219-220
    for x1, y1, x2, y2 in ((xa, ya, xa + 9, ya + 9),             # :222-224, the body
                           (xa + 1, ya, xa + 9, ya + 8),
                           (xa, ya + 1, xa + 8, ya + 9),
                           (xa, ya, xa, ya + 5),                 # :225-228, the upper arrow
                           (xa + 1, ya + 1, xa + 1, ya + 6),
                           (xa, ya, xa + 5, ya),
                           (xa + 1, ya + 1, xa + 6, ya + 1),
                           (xa + 9, ya + 9, xa + 9, ya + 4),     # :229-232, the lower arrow
                           (xa + 8, ya + 8, xa + 8, ya + 3),
                           (xa + 9, ya + 9, xa + 4, ya + 9),
                           (xa + 8, ya + 8, xa + 3, ya + 8)):
        plane = image_processor.draw_line(plane, x1, y1, x2, y2, 0x000000)
    return plane


def refresh_background(plane, w, h):
    """`ColorGenerator.refreshBackground(boolean)`, ColorPicker.java:132-144 — the swatch
    showing `Toolbar.getBackgroundColor()`, in a two-tone frame.

        setColor(0x444444);  drawRect((w*2)-12, ybase+276, (w*2)+4, (h*2)+4);
        setColor(0x999999);  drawRect((w*2)-11, ybase+277, (w*2)+2, (h*2)+2);
        setRoi((w*2)-10, ybase+278, w*2, h*2);
        Color bg = Toolbar.getBackgroundColor();  setColor(bg);  fill();
        if (backgroundInFront) drawLabel("B", bg, w*4-18, ybase+278+h*2);

    The `backgroundInFront` parameter is not taken: both of the constructor's calls pass
    `false` (`:100-101`) and the only `true` is inside `ColorCanvas.mousePressed`, which the
    module docstring names as absent. So this signature drops it rather than carrying a
    parameter nothing can set — the one place this file simplifies ij1's shape, and it is
    the shape `line_width_adjuster.is_polygon_roi` refused to take, for the opposite reason:
    there the argument was the *only* thing a future ticket would change, and here the whole
    arm arrives with the mouse handler that calls it.

    **`setColor(bg)` is the `Color` overload and the two above it are the `int` one**, so
    this fill writes `0xff000000|rgb` where the two frames write `0x00444444` and
    `0x00999999`. `ColorProcessor.setColor(int)` (`:124-126`) assigns `fgColor` raw and
    `setColor(Color)` (`:113-116`) assigns `color.getRGB()`; the alpha byte is the whole
    difference and the drawn image ignores it, which is why it is invisible on screen and
    present in the pixels.
    """
    from pyfiji.ij1 import toolbar

    plane = image_processor.draw_rect(plane, (w * 2) - 12, YBASE + 276,
                                      (w * 2) + 4, (h * 2) + 4, 0x444444)      # :134-135
    plane = image_processor.draw_rect(plane, (w * 2) - 11, YBASE + 277,
                                      (w * 2) + 2, (h * 2) + 2, 0x999999)      # :136-137
    background = image_processor.color_value(plane, toolbar.BACKGROUND_COLOR)  # :139-140
    return image_processor.fill(plane, ((w * 2) - 10, YBASE + 278, w * 2, h * 2),
                                background)                                    # :138, :141


def refresh_foreground(plane, w, h):
    """`ColorGenerator.refreshForeground(boolean)`, ColorPicker.java:146-158 — the same five
    statements over `Toolbar.getForegroundColor()`, at a different origin.

        setColor(0x444444);  drawRect(8, ybase+266, (w*2)+4, (h*2)+4);
        setColor(0x999999);  drawRect(9, ybase+267, (w*2)+2, (h*2)+2);
        setRoi(10, ybase+268, w*2, h*2);
        Color fg = Toolbar.getForegroundColor();  setColor(fg);  fill();

    **The foreground box is drawn second and overlaps the background box**, which is how the
    picker shows which of the two is in front: `:100-101` calls background then foreground, so
    the foreground swatch's frame wins on the ten rows they share. `ColorCanvas.mousePressed`
    reverses the order when `background` is true (`:319-327`), and that reversal is the whole
    of what clicking the two boxes does to the picture — see the module docstring for why that
    handler is not here.

    The two frame rectangles are literals where the background's are `(w*2)`-relative, which
    is ij1's and not a simplification: the left column is fixed at 8 and the right one moves
    with the swatch width.
    """
    from pyfiji.ij1 import toolbar

    plane = image_processor.draw_rect(plane, 8, YBASE + 266,
                                      (w * 2) + 4, (h * 2) + 4, 0x444444)      # :148-149
    plane = image_processor.draw_rect(plane, 9, YBASE + 267,
                                      (w * 2) + 2, (h * 2) + 2, 0x999999)      # :150-151
    foreground = image_processor.color_value(plane, toolbar.FOREGROUND_COLOR)  # :153-154
    return image_processor.fill(plane, (10, YBASE + 268, w * 2, h * 2),
                                foreground)                                    # :152, :155


def draw_spectrum(plane, w, h):
    """`ColorGenerator.drawSpectrum(double)`, ColorPicker.java:167-196 — the fully saturated
    column, and then six swatches at literal coordinates.

        for (int x=5; x<7; x++)
            for (int y=0; y<32; y++) {
                float hue = (float)(y/(2*h)-.15);
                c = Color.getHSBColor(hue, 1f, 1f);
                setRoi(x*(int)(w/2), ybase+y*(int)(h/2), (int)w/2, (int)h/2);
                setColor(c);  fill();
            }

    **It repaints two of the eight columns `drawColors`' own loop has just painted.** That
    loop (`:106-121`) runs `x` from 2 to 9 and gives `x==5` a brightness of `20/22` and
    `x==6` a saturation of `1 - 4/22`; this method paints both at `1f, 1f`. So the finished
    picture's middle two columns come from here and the ones either side from there, and the
    order matters: `drawSpectrum` is `:122`, after the loop.

    `w` is the **field** (an `int`, 22) and `h` is this method's **parameter** (a `double`,
    16.0, shadowing the field of the same name) — so `(int)(w/2)` is integer division to 11
    and `(int)(h/2)` is a cast of 8.0 to 8. The two spellings land on the same numbers here
    and would not if `colorWidth` were odd; transcribed as the two expressions rather than as
    one constant for that reason.

    The six swatches at `:178-195` are the pure red, green, blue, yellow, cyan and magenta
    the hue sweep cannot produce exactly, each at `x=55` — the middle of the 110-wide
    picture — and the last three are 8 rows tall where the first three are 16.
    """
    for x in range(5, 7):                                        # :169
        for y in range(32):                                      # :170
            hue = np.float32(y / (2 * h) - 0.15)                 # :171
            colour = _hsb(hue, 1.0, 1.0)                         # :172
            plane = image_processor.fill(
                plane, (x * (w // 2), YBASE + y * (int(h) // 2),
                        w // 2, int(h) // 2), colour)            # :173-175
    for x, y, width, height, colour in ((55, YBASE + 32, 22, 16, 0xFF0000),    # :178-180
                                        (55, YBASE + 120, 22, 16, 0x00FF00),   # :181-183
                                        (55, YBASE + 208, 22, 16, 0x0000FF),   # :184-186
                                        (55, YBASE + 80, 22, 8, 0xFFFF00),     # :187-189
                                        (55, YBASE + 168, 22, 8, 0x00FFFF),    # :190-192
                                        (55, YBASE + 248, 22, 8, 0xFF00FF)):   # :193-195
        plane = image_processor.fill(plane, (x, y, width, height), colour)
    return plane


def draw_colors(plane, color_width, color_height, columns, rows):
    """`ColorGenerator.drawColors(int,int,int,int)`, ColorPicker.java:89-124 — the whole
    picture, in ij1's order.

        w = colorWidth;  h = colorHeight;
        setColor(0xffffff);  setRoi(0, ybase, 110, 320);  fill();
        drawRamp();  resetBW();  flipper();
        refreshBackground(false);  refreshForeground(false);
        ... the hue/saturation sweep, x in 2..9 and y in 0..31 ...
        drawSpectrum(h);  resetRoi();

    **`setRoi(0, ybase, 110, 320)` is two literals in a method that was handed the numbers
    they came from.** `columns*colorWidth` is 110 and `rows*colorHeight` is 320, and neither
    parameter is read for the fill — so a caller passing a different grid gets a white
    background of the old size. `columns` and `rows` are in fact read **nowhere** in this
    method; they are parameters `drawColors` accepts and ignores, which is why they are
    accepted and ignored here too rather than dropped.

    THE SWEEP'S ARITHMETIC IS FOUR EXPRESSIONS AND ALL FOUR ARE `double`-THEN-`float`

        hue        = (float)(y/(2*h)-.15)
        saturation = x<6 ? 1f : 1f - ((float)((5-x)*-4/w))
        brightness = x<6 ? (float)(x*4/w) : 1f
        setRoi(x*(int)(w/2), ybase+y*(int)(h/2), (int)w/2, (int)h/2)

    `w` and `h` inside the sweep are **locals** — `double w=colorWidth, h=colorHeight` at
    `:105`, shadowing the two fields the three helpers above read — so every division here is
    floating point where `drawRamp`'s `h*16` is integer. `(5-x)*-4` is evaluated in `int`
    before the divide, so the saturations are `1 - 4k/22` for `k` in 1..4 and the eight
    columns run brightness-up then saturation-down across the hue strip.

    The `hue` of `-0.15` at `y==0` is **negative**, which `Color.HSBtoRGB` handles by
    `h - floor(h)`: it wraps to 0.85, in the magentas. So the strip starts magenta, not red.
    """
    w, h = color_width, color_height                             # :90-91
    del columns, rows                                            # read nowhere; see above
    plane = image_processor.fill(plane, (0, YBASE, 110, 320), 0xFFFFFF)   # :92-94
    plane = draw_ramp(plane, w, h)                               # :95
    plane = reset_bw(plane)                                      # :96
    plane = flipper(plane)                                       # :97
    plane = refresh_background(plane, w, h)                      # :100
    plane = refresh_foreground(plane, w, h)                      # :101
    fw, fh = float(color_width), float(color_height)             # :105, the locals
    for x in range(2, 10):                                       # :106
        for y in range(32):                                      # :107
            hue = np.float32(y / (2 * fh) - 0.15)                # :108
            if x < 6:                                            # :109
                saturation = np.float32(1.0)                     # :110
                brightness = np.float32(x * 4 / fw)              # :111
            else:
                saturation = np.float32(1.0) - np.float32((5 - x) * -4 / fw)   # :113
                brightness = np.float32(1.0)                     # :114
            colour = _hsb(hue, saturation, brightness)           # :116
            plane = image_processor.fill(
                plane, (x * int(fw / 2), YBASE + y * int(fh / 2),
                        int(fw) // 2, int(fh) // 2), colour)     # :117-119
    plane = draw_spectrum(plane, w, h)                           # :122
    return plane                                                 # :123, resetRoi()


def palette():
    """`:37-38` as one call — the generator, sized, and its picture drawn.

        int width = (int)(columns*colorWidth*scale);
        int height = (int)((rows*colorHeight+ybase)*scale);
        cg = new ColorGenerator(width, height, new int[width*height]);
        cg.drawColors(colorWidth, colorHeight, columns, rows);

    Returns the finished `Plane`. `Prefs.getGuiScale()` is read at `:30`, above
    `instance = this`, and ADR 0001 pins it at 1.0 — see the module docstring for what ij1
    does above that value and why no path here reaches it.

    Not memoised. ij1 builds a fresh `ColorGenerator` per window and the two colours the two
    `refresh` calls read are module state that a future `Toolbar` setter will move, so a
    cached picture would be a window showing the foreground colour that was current when some
    *earlier* window opened.
    """
    scale = prefs.get(prefs.GUI_SCALE)                           # :30
    width = int(COLUMNS * COLOR_WIDTH * scale)                   # :33
    height = int((ROWS * COLOR_HEIGHT + YBASE) * scale)          # :34
    return draw_colors(new_generator(width, height),             # :37-38
                       COLOR_WIDTH, COLOR_HEIGHT, COLUMNS, ROWS)


def initial_hex():
    """`:43`'s `Colors.colorToString(Toolbar.getForegroundColor())`, and `:44`'s trailing
    space.

        String hexColor = Colors.colorToString(Toolbar.getForegroundColor());
        colorField = new TextField(hexColor+" ", 7);
        colorField.setEditable(false);
        colorField.select(hexColor.length(), hexColor.length());

    Returns the pair — the name the field is *seeded* with and the text it actually shows —
    because `:46`'s `select(len, len)` puts the caret at the end of the **name** and not at
    the end of the string, so the trailing space is outside the selection. A caller that
    only had the concatenation could not place the caret where ij1 places it.

    On the team's install `toolbar.FOREGROUND_COLOR` is `prefs.get(prefs.FCOLOR)`, which
    `docs/wayfinder/ij-prefs-fixture.txt` leaves at `java.awt.Color.white`'s triple — so the
    field opens on `white ` and not on a hex string, which is the arm `color_to_string`'s
    name table takes.
    """
    from pyfiji.ij1 import toolbar

    hex_color = color_to_string(toolbar.FOREGROUND_COLOR)        # :43
    return hex_color, hex_color + " "                            # :44, :46


def closed():
    """The statics half of `close()`, ColorPicker.java:60-65.

        super.close();
        instance = null;
        Prefs.saveLocation(LOC_KEY, getLocation());
        IJ.notifyEventListeners(IJEventListener.COLOR_PICKER_CLOSED);

    `super.close()` is `ui/plug_in_dialog.PlugInDialog.close` — hide plus
    `WindowManager.removeWindow`. What is here is the statement that outlives the window —
    `instance = null` (`:62`), which is what makes the row work a second time — and, as of
    [#538](https://github.com/aseeber/PyFiji/issues/538), `:64`.

    **`:64` is the first of the five `IJEventListener` events to get a publisher in this
    port, and for a while it will be one of two.** The other four are fired from
    `Toolbar.setTool2` (`Toolbar.java:870-904`, notify at `:901`),
    `Toolbar.setForegroundColor` (`:937-955`, notify at `:942`),
    `Toolbar.setBackgroundColor` (`:961-969`, notify at `:967`)
    and `TextWindow.close`'s `Log` arm (`:330`); the fourth is `ui/text_window.close`'s,
    which #538 also built, and the three toolbar ones were all absent until
    [#612](https://github.com/aseeber/PyFiji/issues/612).

    **Four of the five have a publisher now.** That ticket built
    `toolbar.set_foreground_color` and `set_background_color` for the macro built-ins of
    the same names, so a `Monitor Events...` session can hear a colour change as well as
    *"Color picker closed"* and *"Log window closed"*. `TOOL_CHANGED` is the one left, and
    it is behind `Toolbar.setTool2` — the private method `setTool(String)` ends in, whose
    notify at `:901` is guarded by `!previousName.equals(getToolName())`.

    `Prefs.saveLocation(LOC_KEY, getLocation())` (`:63`) stays the module docstring's named
    absence, and it is **above** the notify in ij1, so a listener here is called one
    statement earlier than ij1's would be with the preference written in between. Nothing
    reads it; stated rather than reordered.
    """
    from pyfiji.ij1 import event_listener
    from pyfiji.ij1.ij import IJ

    global instance

    instance = None                                              # :62
    # `:63` — Prefs.saveLocation. See the docstring.
    IJ.notify_event_listeners(event_listener.COLOR_PICKER_CLOSED)   # :64


def update():
    """`ColorPicker.update()`, `ColorPicker.java:67-75` — static, null-safe, and called
    by **both** `Toolbar` colour setters.

        ColorPicker cp = instance;
        if (cp!=null && cp.colorCanvas!=null) {
            cp.cg.refreshBackground(false);
            cp.cg.refreshForeground(false);
            cp.colorCanvas.repaint();
            cp.colorField.setText(Colors.colorToString(Toolbar.getForegroundColor()));
        }
    """
    from pyfiji.ij1 import toolbar

    cp = instance                                                # :68
    if cp is None:                                               # :69
        return
    canvas = getattr(cp, "color_canvas", None)
    if canvas is None:
        canvas = getattr(cp, "canvas", None)
    if canvas is None:                                           # :69
        return
    cg = getattr(cp, "cg", None)
    if cg is not None:
        if hasattr(cg, "refresh_background"):                    # :70
            cg.refresh_background(False)
        elif isinstance(cg, Plane):
            cg = refresh_background(cg, COLOR_WIDTH, COLOR_HEIGHT)
            cp.cg = cg
        if hasattr(cg, "refresh_foreground"):                    # :71
            cg.refresh_foreground(False)
        elif isinstance(cp.cg, Plane):
            cp.cg = refresh_foreground(cp.cg, COLOR_WIDTH, COLOR_HEIGHT)
    plane = getattr(canvas, "_plane", None)
    if plane is not None:
        plane = refresh_background(plane, COLOR_WIDTH, COLOR_HEIGHT)   # :70
        plane = refresh_foreground(plane, COLOR_WIDTH, COLOR_HEIGHT)   # :71
        canvas._plane = plane
        buf = getattr(canvas, "_buffer", None)
        if buf is not None:
            arr = np.asarray(plane.pixels, dtype=np.uint32)
            if buf.shape == arr.shape:
                np.copyto(buf, arr)
    if hasattr(canvas, "repaint") and not hasattr(canvas, "paintEvent"):  # :72
        canvas.repaint()
    elif hasattr(canvas, "update"):
        canvas.update()
    elif hasattr(canvas, "repaint"):
        canvas.repaint()
    text = color_to_string(toolbar.FOREGROUND_COLOR)             # :73
    field = getattr(cp, "color_field", None)
    if field is None:
        field = getattr(cp, "field", None)
    if field is not None:
        if hasattr(field, "setText"):
            field.setText(text)
        elif hasattr(field, "set_text"):
            field.set_text(text)
        else:
            field.text = text


class ColorPicker:
    """ColorPicker, ColorPicker.java:12-77. A `PlugInDialog` whose `run` is its
    constructor.
    """

    def run(self, arg):
        """The constructor, ColorPicker.java:24-58, entered as `Executer` enters it.

        A `run` method rather than an `__init__`, `memory_monitor.MemoryMonitor.run`'s
        reason: the door `executer` opens, and a refusal inside an object's initialisation
        is one a caller cannot catch as a row's answer. It kept that shape when the row
        stopped refusing, because the reason is about where a *caller* stands and not about
        what the body does.

        `arg` is never read; `IJ_Props.txt` `color12` is a bare class name, so it is `""`.

        **The instance test happens after the dialog in ij1 and before it here**, which is
        `ij1/line_width_adjuster.run`'s divergence word for word: `:25`'s `super("CP")` is
        above `:26`'s `if (instance!=null)`, so a second click on this row builds a whole
        `java.awt.Dialog` and abandons it unshown and unregistered. The abandoned dialog is
        never `show()`n, never reaches `WindowManager.addWindow` and never gets a title on
        screen, so nothing a reference can record distinguishes the two orders —
        `command-effects.tsv` drives each row once per specimen and has no second-click cell
        either way.
        """
        global instance

        # `:25` — `super("CP")` is `ui/plug_in_dialog.PlugInDialog.__init__`, made by the
        # listener below rather than here; see the docstring on the reordering.
        if instance is not None:                                 # :26
            from pyfiji.ij1 import window_manager

            window_manager.to_front(instance)                    # :27
            return                                               # :28
        if show_listener is None:
            raise RuntimeError(
                "ColorPicker.run has no way to open a window: "
                "color_picker.show_listener is unset. Install ui/main_window "
                "(the application does) or build a ColorPickerWindow directly "
                "(a test does).")
        # `:30-57` — the scale, `WindowManager.addWindow(this)`, the generator, the canvas,
        # the hex field, `pack`, the remembered location and `show()`, all of which the
        # window does for itself. `:31`'s `instance = this` is the assignment below: ij1
        # stores the dialog it *is*, and this stores the dialog the listener made.
        instance = show_listener()                               # :30-57


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. `IJ_Props.txt` `color12="Color Picker...[K]"`, whose
#: `[K]` is a props-file shortcut `Menus` parses out and redraws from a key code
#: (`Menus.java:1523`), so the command table's key is the bracketless `Color Picker...` —
#: which is the label `command-effects.tsv:176` joins on. The accelerator is
#: `Ctrl+Shift+K`, read off `command-inventory.tsv:325`'s drawn `key` column rather than
#: inferred from the capital in the bracket.
#:
#: `MENU_ROWS` and not `MENU_GAPS` as of #499. **No `BUILT_LABELS`**, which
#: `executer.ROW_DECLARATIONS` requires only of a module whose `MENU_ROWS` holds more than
#: one label: this one holds one and a click runs it.
MENU_ROWS = {
    "Color Picker...": "",                            # IJ_Props.txt color12 · Ctrl+Shift+K
}

#: The class those labels run — `executer.ROW_DECLARATIONS`' second name.
MENU_COMMAND = ColorPicker
