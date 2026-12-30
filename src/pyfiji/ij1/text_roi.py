"""TRANSCRIPTION — ij/gui/TextRoi.java, and the one method of it that decides a number.

`RoiDecoder.getTextRoi` (`:461-492`) hands `TextRoi` the box that was written into the
file. `TextRoi`'s constructor calls `init`, `init` calls `updateBounds` (`:112`), and
`updateBounds` (`:489-523`) **throws that box away** and re-measures from the ROI's own
font. So for a text overlay the numbers in the TIFF are not the numbers Fiji shows, and
`HeLa Cells (48-bit RGB)` is the proof rather than an inference: `370,490,`**`300`**`,19`
in the file against `370,490,`**`271`**`,21` in the recorded cell — *same origin*,
different size, and `updateBounds` is the only thing on the path between them.

~~*"**Only `updateBounds` is here.**"*~~ — true from #22 until
[#623](https://github.com/aseeber/PyFiji/issues/623), which added **the seven statics and
their nine accessors** because `ij.plugin.Text` reads or writes every one of them. The
sentence's reason has not changed and is worth keeping as the rule the addition obeys:
`TextRoi.java` is 743 lines and nearly all of them decide *appearance* — the drawing, the
angle transform, the text tool's mouse handling, the macro recorder. What a reopened
overlay needs is a box, so this transcribed the method that computes one and stopped; what
`Edit ▸ Options ▸ Fonts...` needs is the shared state the text tool and that widget read,
so this now also holds `name`/`size`/`style`, `antialiasedText`, `globalJustification`,
`defaultFillColor` and `defaultAngle`.

~~*"Everything between those two — the instance half — is still absent."*~~ —
[#636](https://github.com/aseeber/PyFiji/issues/636) added **the drawing**, which is the one
part of that half a row ever reached: `draw_text` is `drawText` (`:274-328`) and
`box_from_baseline` is the `(String,double,double,Font)` constructor (`:48-58`).
`Analyze ▸ Tools ▸ Calibration Bar...` is what needed them, and
`ImageCanvas.java:418-419`'s fork is what had nowhere to land.

**`roi.py:1001-1003`'s ruling is unchanged and is why both are free functions.** PyFiji's one
`Roi` has no text subclass, so every `instanceof TextRoi` arm in this file's statics is still
dead and still named rather than written, and the fork that ij1 spells as an override is a
`roi.subtype` test in `roi.draw_roi` with the body here. ADR 0007 §6 is followed and not
amended: nothing gained a back-pointer, nothing gained a subclass, and the three fields the
drawing reads back (`text`, `text_font`, `justification`) are fields on the one `Roi` that
`#378` and this ticket added as things something *produces*. `roi_decoder`'s docstring records
the same discipline for the same reason: a field nothing reads and no test pins is a claim
about ij1 that never gets checked.

What is still absent is the rest of the appearance half — the text tool's mouse handling, the
macro recorder, `drawPixels`, `clear`, and the `AffineTransform` rotation, which `draw_text`
refuses by name because `glyph_pixels_grey.txt` is axis-aligned coverage.

## Everything vertical was already here, and that is worth saying

`fontHeight` is `metrics.getHeight()`, which `ij1/fonts.java_font_metrics` has computed
exactly since #18 — 19 px at size 14, 24 at 18, 77 at 60, and identical for BOLD because
`metrics_em` merges `hhea` triples and Symbol's ascent wins in both styles. All five text
ROIs' heights fall out of it with nothing new: `nLines * fontHeight + 2` gives 21, 74, 79,
21 and 59, which is what Fiji recorded.

**The width is the part that needed measuring**, and `fonts.java_string_bounds_width`
carries it
over a table rather than a formula — see the note above `fonts.advances` for why no formula
exists. That split is the whole shape of this module: one axis is arithmetic over two
numbers from a font file, the other is a measurement.

## The three things that look like they should matter and do not

* **`mag`** — `updateBounds` divides both terms by `getMagnification()` and derives its
  font through `getScaledFont()`. `Roi.getMagnification` is `ic!=null ? … : 1.0`
  (`Roi.java:2328-2330`), and a decoded overlay ROI has no `ImageCanvas`, so it is
  **1.0** and `getScaledFont` returns the font unscaled at its own `mag==1.0` arm
  (`TextRoi.java:200-201`). Both are transcribed anyway, as a parameter with that
  default, because the divisor is in the source and a reader who could not see it here
  would have to go and check. Since
  [#1058](https://github.com/aseeber/PyFiji/issues/1058) the *other* arm is built as
  well, for the canvas that does have a magnification: `size*mag` is measured when it is
  a whole pixel size the tables carry, and refuses when it is not.
* **Antialiasing.** `updateBounds` sets it before asking for the metrics, and
  `Java2.setAntialiasedText(g, true)` leaves **LCD_HRGB** rather than `_ON`
  (`ij/util/Java2.java:26`, driven and read back in `roi-bounds-env.tsv`). That goes into
  the `FontRenderContext` the advances are fitted against, so it *could* have moved every
  number here. Measured across all three settings at 38 style/size pairs: **it moves
  none** — `roi-bounds-metrics.tsv` carries a digest per setting and they are equal. An
  inert dependency, recorded rather than dropped, because the reason it is inert is a
  property of this JDK and not of the code.
* **`justification`.** `RoiDecoder` calls `setJustification` *after* the constructor
  (`:487`), and that calls `updateBounds` a **second** time (`TextRoi.java:413`). The
  second pass is idempotent: `oldX`/`oldWidth` are untouched by `setBounds`, so
  `oldX + oldWidth - newWidth` recomputes to the same place. All five ROIs in evidence
  are `LEFT`, where the arm is a bare `break`, so `CENTER` and `RIGHT` are transcribed
  and **unexercised** — named here so nobody reads their presence as evidence.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import fonts, shortfall

#: `TextRoi.java:16` — `public static final int LEFT=0, CENTER=1, RIGHT=2;`
LEFT, CENTER, RIGHT = 0, 1, 2

#: `TextRoi.java:17` — `static final int MAX_LINES = 50;`. The `while` in `updateBounds`
#: tests it, so a text of 60 lines is measured as 50; `theText` is a fixed `String[50]`
#: and `init` (`:99-102`) copies `Math.min(lines.length, MAX_LINES)`.
MAX_LINES = 50

#: `TextRoi.java:24-26` — the statics `getTextRoi` never reads, since it always builds a
#: `Font` from the payload's own name/style/size. Here so the default is visible where a
#: future caller that *has* no font would need it, and so it is not re-guessed:
#: `SansSerif`, `PLAIN`, 18.
DEFAULT_FAMILY, DEFAULT_STYLE, DEFAULT_SIZE = "SansSerif", "PLAIN", 18

#: `java.awt.Font.PLAIN`, `BOLD` and `ITALIC` — `0`, `1` and `2`, and the fourth style is
#: `BOLD|ITALIC == 3`. Needed here because `TextRoi`'s `style` static is an **int** where
#: `DEFAULT_STYLE` above is the string `"PLAIN"`, and the two spellings are not a
#: duplication: `fonts.advances` keys its measured table by a name, and `java.awt.Font`'s
#: own member is a bit pair. `roi_decoder._FONT_STYLE` and `stack_labeler._STYLE_NAMES`
#: are the map between them, declared twice already and not needed by this module —
#: `ij.plugin.Text` indexes `styles[style]` and never measures a glyph.
PLAIN, BOLD, ITALIC = 0, 1, 2
_STYLE_NAMES = {0: "PLAIN", 1: "BOLD", 2: "ITALIC", 3: "BOLDITALIC"}

#: `TextRoi.java:24-26`, `:28-30` and `:36` — **the seven statics the text tool and the
#: `Fonts` widget share**, as module state rather than as class attributes, because this
#: module is free functions by its own ruling at the top of the file and `roi.Roi` has no
#: text subclass for them to hang off (`roi.py:1001-1003`).
#:
#: Here since [#623](https://github.com/aseeber/PyFiji/issues/623), which built
#: `ij.plugin.Text` — every one of the seven is read by `Text.showDialog` or written by
#: `Text.dialogItemChanged`, and before that ticket nothing in this port had a reader for
#: any of them. `DEFAULT_FAMILY`/`DEFAULT_STYLE`/`DEFAULT_SIZE` above stay as the
#: *initialisers*, spelled the way `update_bounds` wants them; these are the live values.
#:
#: `defaultFont` (`:40`, `IJ.font12`) is deliberately **not** among them: its only writers
#: are `setDefaultFont`/`setDefaultFontSize`, whose only callers in ij1's tree are
#: `ij.plugin.Options.lineWidth` and the macro function `setFont`, and its only reader is
#: `setFontSize` on an instance. No row here reaches any of the three.
_name = DEFAULT_FAMILY                                       # :24
_size = DEFAULT_SIZE                                         # :26
_style = PLAIN                                               # :25
_antialiased_text = True                                     # :28
_global_justification = LEFT                                 # :29
_default_fill_color = None                                   # :30
_default_angle = 0.0                                         # :36


def get_default_font_name():
    """`TextRoi.getDefaultFontName()`, TextRoi.java:332-334 — `return name`."""
    return _name                                             # :333


def get_default_font_size():
    """`TextRoi.getDefaultFontSize()`, TextRoi.java:338-340 — `return size`."""
    return _size                                             # :339


def get_default_font_style():
    """`TextRoi.getDefaultFontStyle()`, TextRoi.java:344-346 — `return style`.

    An `int` in `java.awt.Font`'s encoding, which is what `Text.java:51`'s
    `styles[style]` indexes with.
    """
    return _style                                            # :345


def is_antialiased():
    """`TextRoi.isAntialiased()`, TextRoi.java:367-369 — `return antialiasedText`.

    ij1's own javadoc calls this *"the global 'antialiasedText' variable, which is used
    by the 'Fonts' widget"*, and that widget is the one reader this port has.
    """
    return _antialiased_text                                 # :368


def set_antialiased_text(antialiased):
    """`TextRoi.setAntialiasedText(boolean)`, TextRoi.java:372-374.

    **Not reached by `Fonts`**, which writes the same static through `set_font`'s fourth
    argument (`Text.java:106`). Built because it is the only *named* writer and a reader
    looking for one would otherwise find the assignment buried in `set_font`.
    """
    global _antialiased_text
    _antialiased_text = antialiased                          # :373


def get_global_justification():
    """`TextRoi.getGlobalJustification()`, TextRoi.java:404-406."""
    return _global_justification                             # :405


def set_global_justification(justification):
    """`TextRoi.setGlobalJustification(int)`, TextRoi.java:389-401 — clamp, then a redraw.

        if (justification<0 || justification>RIGHT) justification = LEFT;
        globalJustification = justification;
        ImagePlus imp = WindowManager.getCurrentImage();
        if (imp!=null) {
            Roi roi = imp.getRoi();
            if (roi instanceof TextRoi) {
                ((TextRoi)roi).setJustification(justification);
                imp.draw();
            }
        }

    **The clamp is not dead and `Fonts` is why it is not.** `Text.dialogItemChanged:95`
    passes `gd.getNextChoiceIndex()`, which is 0..2 by construction — but `:107` is not
    the only caller: the macro function `setJustification` reaches the same static with
    whatever a script wrote. Transcribed as ij1 has it rather than as the one live
    caller needs it.

    NOT TRANSCRIBED: `:393-400`'s tail, **by a ruling this port already took and states
    in the same words one module over.** `roi.py:1001-1003` — *"PyFiji's one `Roi` has
    no text subclass to be an instance of, and `roi_decoder` refuses the subtype on the
    way in"* — so `roi instanceof TextRoi` can only answer false and the three statements
    inside it (`setJustification`, `updateBounds` through it, `imp.draw()`) have no object
    to run on. Writing the fetch and the dead test would be an `if` on a condition this
    port decides rather than evaluates, which is `gui.new_non_blocking_dialog_without_image`'s
    reason for leaving out ij1's headless arm.
    """
    global _global_justification

    if justification < 0 or justification > RIGHT:           # :390-391
        justification = LEFT                                 # :391
    _global_justification = justification                    # :392


def set_font(font_name, font_size, font_style, antialiased=True):
    """`TextRoi.setFont(String,int,int,boolean)`, TextRoi.java:431-447 — **and `:425-427`.**

        name = fontName; size = fontSize; style = fontStyle;
        globalJustification = LEFT;
        antialiasedText = antialiased;
        ...
        public static void setFont(String fontName, int fontSize, int fontStyle) {
            setFont(fontName, fontSize, fontStyle, true);
        }

    The three-argument overload is the default argument, which is `calibration
    .get_c_value_int`'s rule read the other way: two overloads that differ only in a
    constant are one method with a default, where two that differ in their *guards* are
    two methods.

    **`globalJustification = LEFT` at `:435` is the statement worth noticing**, because
    `Text.dialogItemChanged` calls this at `:106` and then `setGlobalJustification` at
    `:107`. So choosing a font resets the justification and the next statement puts it
    back — and a reader who transcribed only `:107` would have the same visible result
    with the order reversed, which is wrong the moment anything else calls this.

    NOT TRANSCRIBED: `:437-445`'s tail, which is `set_global_justification`'s and is left
    out by the same ruling.
    """
    global _name, _size, _style, _global_justification, _antialiased_text

    _name = font_name                                        # :432
    _size = font_size                                        # :433
    _style = font_style                                      # :434
    _global_justification = LEFT                             # :435
    _antialiased_text = antialiased                          # :436


def get_default_fill_color():
    """`defaultFillColor` (`TextRoi.java:30`) read back.

    **ij1 has no getter for it** — the field is private and its readers are `init:147`
    and `setDefaultFillColor` itself. This exists because `Text.showDialog:35` sets it to
    `null` and a test has to be able to say that it did, and because the alternative is a
    test reaching into a module-private name. Named as the addition it is rather than
    cited as a line that is not there.
    """
    return _default_fill_color


def set_default_fill_color(fill_color):
    """`TextRoi.setDefaultFillColor(Color)`, TextRoi.java:460-462."""
    global _default_fill_color
    _default_fill_color = fill_color                         # :461


def get_default_angle():
    """`defaultAngle` (`TextRoi.java:36`) read back — `get_default_fill_color`'s twin, and
    not a method ij1 has either."""
    return _default_angle


def set_default_angle(angle):
    """`TextRoi.setDefaultAngle(double)`, TextRoi.java:465-467."""
    global _default_angle
    _default_angle = float(angle)                            # :466


def reset_statics():
    """Put the seven back where `TextRoi`'s own initialisers leave them.

    Not ij1's — ij1 has no such method, because a JVM gets its initialisers by loading
    the class once. PyFiji's tests share a process, and `Text.dialogItemChanged` writes
    five of the seven, so a test that drives the `Fonts` dialog would otherwise leave the
    next one reading its values. `tests/conftest.py`'s door-clearing fixtures are the
    same problem one layer up, and this is the smallest thing that answers it.
    """
    global _name, _size, _style, _antialiased_text
    global _global_justification, _default_fill_color, _default_angle
    _name, _size, _style = DEFAULT_FAMILY, DEFAULT_SIZE, PLAIN
    _antialiased_text = True
    _global_justification = LEFT
    _default_fill_color = None
    _default_angle = 0.0


class NotTranscribed(shortfall.NotTranscribed):
    """A glyph measurement ij1 has and PyFiji has not taken.

    One line until [#636](https://github.com/aseeber/PyFiji/issues/636), when it read *"a
    font `updateBounds` can measure"* — true of the two raisers that existed and false the
    moment `draw_text` arrived with three more, none of which is `updateBounds`' and all of
    which are a row this tree has not measured: a fractional font size for `:284`'s
    `getScaledFont`, a rotated grid for `:295`, and an advance for a `CENTER`/`RIGHT` line.
    What they share is the table, not the method, so the summary names the table.
    `box_from_baseline` raises it through `update_bounds` and is the fourth.

    Its own class, for the reason `roi_decoder.NotTranscribed` and `pgm_reader`'s record:
    `Executer.run` catches `shortfall.NotTranscribed` by name to report a PyFiji
    shortfall in words rather than as an ij1 exception report, and a text overlay is
    reachable from a command.

    Raised here rather than in `fonts`, which deliberately depends on nothing in this
    package — see the note above `fonts.advances`.
    """


def split_lines(text):
    """`Tools.split(text, "\\n")` — and it is a `StringTokenizer`, so **empties vanish**.

    `ij/util/Tools.java`'s `split` builds a `StringTokenizer` over the delimiters, which
    never yields an empty token. Every one of the five text payloads in evidence ends in a
    newline, so `str.split("\\n")` would count one line too many on all five and every
    height would come out one `fontHeight` too tall. Python's `splitlines` happens to
    agree on a *trailing* newline and disagrees on a *doubled* one, which is the worse
    kind of near-miss, so the tokenizer's rule is spelled out rather than approximated.

    Truncated to `MAX_LINES` here rather than in the caller, because that is where `init`
    truncates (`TextRoi.java:98-102`) and the `while` below would otherwise stop at 50 on
    its own and hide the fact that the array is what limits it.
    """
    return [part for part in text.split("\n") if part][:MAX_LINES]


def get_text(text):
    """`TextRoi.getText`, `TextRoi.java:631-638` — **not the string that was stored.**

        String text = "";
        for (int i=0; i<MAX_LINES; i++) {
            if (theText[i]==null) break;
            text += theText[i]+"\\n";
        }

    A `TextRoi` holds a `String[50]` that `init` filled through `Tools.split`, and this
    rejoins it with a newline after **every** line, the last one included. So a ROI built
    from `"20 pixels"` answers `"20 pixels\\n"`, and one built from `"a\\n\\nb"` answers
    `"a\\nb\\n"` — the blank line is gone, because `split_lines`' tokenizer never yielded it.

    `roi.Roi.text` keeps the original string, so this is the function that turns a stored
    text into the one ij1's accessor reports. Both spellings exist because both are real:
    the field is what was asked for and this is what a reader gets back, and
    `tools/scale_bar_survey.py` found the difference as 152 differing cells before it was
    written ([#378](https://github.com/aseeber/PyFiji/issues/378)).
    """
    return "".join(line + "\n" for line in split_lines(text))


def update_bounds(x, y, width, height, text, size, style=DEFAULT_STYLE,
                  family=DEFAULT_FAMILY, justification=LEFT, mag=1.0):
    """`TextRoi.updateBounds`, `TextRoi.java:489-523`. Returns `(x, y, width, height)`.

    Takes the **whole header box**, because two of the four numbers decide the answer even
    though neither survives into it: `width` and `height` are re-measured away, and
    `width` is also what the justification arms read back as `oldWidth`. A signature taking
    only the origin cannot express `CENTER`, which is how a first draft got it wrong — see
    below.

    Integers, already through `Roi.setBounds` (`Roi.java:512-521`) — part of the method's
    answer and not a separate step:

        this.x = (int)b.x;  this.y = (int)b.y;
        this.width = (int)Math.ceil(b.width);  this.height = (int)Math.ceil(b.height);

    Origin **truncated**, size **ceilinged**, and the two directions are why a box that is
    271.0 wide and one that is 270.1 wide both report 271. `int(...)` on a negative float
    truncates toward zero in Python as in Java, so the operator is faithful and not merely
    the closest one — `CENTER` from a box at the origin reaches a negative x, and
    `math.floor` would disagree there by one.

    ## `oldWidth` IS THE HEADER BOX'S WIDTH, NOT ZERO

    `Roi`'s int constructor sets `oldWidth=0` at `Roi.java:155` — and **overwrites it at
    `:158`** with `oldWidth=width`, three lines later, after the `<1` clamp at `:147`. A
    first draft of this module read only the first of those two lines and transcribed
    `oldWidth` as 0, which makes `CENTER` and `RIGHT` land in the wrong place. Code review
    caught it and the real `TextRoi` settled it — three header boxes, chosen to separate
    `oldWidth` from any constant:

        header box        LEFT   CENTER   RIGHT
        370,490,300,19    370      534     399
        370,490,10,19     370      244     109
        0,0,0,0             0     -134    -270

    With `oldWidth == 0` every `CENTER` would be 234. The last row also exercises the
    `<1` clamp: `oldWidth` is **1**, not 0, so `0 + 1 - 135.5` truncates to -134.

    All six are asserted in `tests/test_roi_bounds.py`, and **no specimen in evidence is
    anything but `LEFT`** — where the arm is a bare `break` and none of this shows. That is
    the sixteenth caution's exact shape, on a branch rather than a guard.

    ## What this does not return

    `setBounds` also stores the exact rectangle in `bounds` (`:519`), which
    `getFloatBounds` reports — and for `CENTER` it differs from the integer x: the first row
    above is `534.5` against a reported `534`. PyFiji's `roi.Roi.bounds` is left `None` for a
    text ROI, a **named absence**: `command_survey.overlay_string` reads `getBounds`, so the
    float is unobservable through every reference in the tree.

    Raises `NotTranscribed` naming the font when `fonts` has not measured it.

    ## A magnification other than 1.0 measures at the scaled size, or refuses

    ~~*"A magnification other than 1.0 refuses."*~~ — true until
    [#1058](https://github.com/aseeber/PyFiji/issues/1058). `getScaledFont` (`:196-204`)
    derives the font at `font.getSize()*mag`, and the divisors below then put the answer
    back in image coordinates; the pair is only unbuildable when the product is a pixel
    size `font_advances.txt` has no row for. **It often is not** — `9 * 2.0`, `12 * 1.5`
    and `30 * 0.5` all land on measured sizes — so the arm now measures at `size*mag` and
    divides, and refuses only on a *fractional* product or an unmeasured whole one. What
    is not approximated is the font: no zoomed box is ever computed from the unscaled
    metrics, which is the thing the old refusal was protecting and still the rule.

    Every decoded overlay ROI still has `mag == 1.0`, because `Roi.getMagnification` is
    `ic!=null ? … : 1.0` and a decoded ROI has no canvas; the zoomed arm is `ImageCanvas`'
    and is reached from `roi.draw_roi`'s side.
    """
    # `:196-204` — `getScaledFont`. The `mag==1.0` arm at `:199-200` returns the ROI's own
    # font, so `font_size` is `size` and nothing below changes; the `else` at `:202-203`
    # is `font.deriveFont((float)(font.getSize()*mag))`, and `Font.getSize()` reports a
    # whole number, so a fractional product is a size this port has not measured.
    font_size = size
    if mag != 1.0:                                                     # :199-203
        scaled = float(size) * float(mag)                              # :203
        font_size = int(math.floor(scaled + 0.5))
        if abs(scaled - font_size) > 1e-6:
            raise NotTranscribed(
                f"TextRoi.updateBounds at magnification {mag}: getScaledFont "
                f"(TextRoi.java:196-204) derives the font at size*mag = {size}*{mag} = "
                f"{scaled}, a fractional pixel size that "
                f"src/pyfiji/ij1/font_advances.txt has no row for; PyFiji measures whole "
                f"pixel sizes only"
            )
    line_texts = split_lines(text)
    n_lines = len(line_texts)

    # `Roi.java:147` and `:152-158` — what the constructor kept, which is what the
    # justification arms read. `ceil` because the double constructor ceilings the size
    # (`:183-187`) before the int one clamps it.
    old_x = int(x)
    old_width = max(1, math.ceil(width))

    # `:498` — `double fontHeight = metrics.getHeight()/mag;`. Index 3 of the 4-tuple is
    # `getHeight()`, which is the sum of two separately rounded terms; see
    # `fonts.java_font_metrics` for why it is not ascent+descent+leading. `metrics` is
    # `g.getFontMetrics(font)` at `:496` and `font` is the **scaled** one, so the height
    # read here is the scaled font's and the divisor undoes the magnification.
    font_height = fonts.java_font_metrics(font_size, family)[3] / mag

    # `:501-507` — the loop. `newWidth` starts at **10**, not 0, so a ROI whose every
    # line is narrower than 10 px still gets a 12-wide box. None of the five reaches it.
    new_width = 10.0
    for line in line_texts:
        advance = fonts.java_string_bounds_width(line, font_size, style, family)
        if advance is None:
            raise NotTranscribed(
                f"TextRoi.updateBounds re-measures this text through "
                f"g.getFontMetrics (TextRoi.java:489-523) at magnification {mag}, where "
                f"getScaledFont (TextRoi.java:196-204) asks for size*mag = {font_size}, "
                f"and PyFiji has no measured "
                f"advance for {family} {style} {font_size}: Java2D grid-fits advances "
                f"through the face's own hinting, so they cannot be computed — extend "
                f"src/pyfiji/ij1/font_advances.txt with tools/roi_bounds_reference.js"
            )
        w = advance / mag
        if w > new_width:
            new_width = w
    new_width += 2.0                                                   # :508

    bx = float(x)
    if justification == CENTER:                                        # :514-516
        bx = old_x + old_width - new_width / 2.0
    elif justification == RIGHT:                                       # :517-519
        bx = old_x + old_width - new_width

    box_height = n_lines * font_height + 2                             # :521

    # `Roi.setBounds`, `Roi.java:515-518` — origin truncated, size ceilinged, and the two
    # operators are on adjacent lines here for the same reason they are there.
    return int(bx), int(y), math.ceil(new_width), math.ceil(box_height)


def create(x: int, y: int, text: str, font=None):
    """`TextRoi(int, int, String, Font)`, `TextRoi.java:71-74` and `init` (`:98-113`).

    Builds a `SUBTYPE_TEXT` `Roi` with bounds recomputed by `update_bounds` (`:112`),
    the ROI font triple, `LEFT` justification, and `anti_alias` copied from
    `is_antialiased()` (`:108`). `font` may be ``(family, style, size)`` (with ``style``
    as a string or `java.awt.Font` int bitmask) or ``None`` (falling back to
    `DEFAULT_FAMILY`, `DEFAULT_STYLE`, 12 for `IJ.font12` at `:40`).
    """
    from pyfiji.ij1 import roi as roi_module, roi_decoder

    if font is None:                                           # :103-106
        family, style_str, size = DEFAULT_FAMILY, DEFAULT_STYLE, 12
    else:
        family, style, size = font
        style_str = _STYLE_NAMES[style] if isinstance(style, int) else style
    box = update_bounds(int(x), int(y), 1, 1, text, size,      # :72, :112
                        style=style_str, family=family, justification=LEFT)
    return roi_module.Roi(
        *box,
        type=roi_module.RECTANGLE,
        subtype=roi_decoder.SUBTYPE_TEXT,
        text=text,                                             # :101-102
        text_font=(family, style_str, size),                   # :107
        justification=LEFT,
        anti_alias=_antialiased_text,                          # :108
    )


def box_from_baseline(x, baseline, text, size, style=DEFAULT_STYLE,
                      family=DEFAULT_FAMILY, justification=LEFT):
    """`TextRoi(String,double,double,Font)`, `TextRoi.java:48-58` — **and its `y` is a
    baseline, not a top edge.**

        super(x, y, 1, 1);
        init(text,font);
        if (font!=null) {
            Graphics g = getFontGraphics(font);
            FontMetrics metrics = g.getFontMetrics(font);
            Rectangle2D.Double fbounds = getFloatBounds();
            fbounds.y = fbounds.y-metrics.getAscent();
            setBounds(fbounds);
        }

    Four of `TextRoi`'s six constructors place the box's **top-left** at the point they are
    given; this one alone subtracts `metrics.getAscent()` afterwards, so the caller's `y` is
    where the glyphs sit. The two are not interchangeable and this port had both readings in
    it at once: `about_box.text_roi_bounds` transcribed the subtraction for
    `AboutBox.java:70` while `calibration_bar.add_text` omitted it for
    `CalibrationBar.java:371` — which is the same constructor, called with the same
    `(text, x, y, font)` argument order — and the labels came out `ascent` pixels low
    (13 at size 12, against a 16 px line). Found by
    [#636](https://github.com/aseeber/PyFiji/issues/636) when the overlay was first drawn
    rather than measured; nothing could have found it earlier, because every reference in
    the tree reads `getBounds` and both readings answer the same *size*.

    So it is one function now, here, where the constructor is — `about_box` and
    `calibration_bar` are two callers of one statement and not two spellings of it. The
    composition is `update_bounds` at the shifted baseline: `setBounds` leaves `oldX` and
    `oldWidth` alone (`Roi.java:512-521`), so the second pass a later `setJustification`
    would run recomputes `x` to the same place, which is `update_bounds`' own idempotence
    note.

    `ascent` is read at the **unscaled** font, which is what `getFontGraphics(font)` is
    handed: `getScaledFont` is not on this path at all.
    """
    ascent = fonts.java_font_metrics(size, family)[0]            # :53, getAscent
    return update_bounds(x, baseline - ascent, 1, 1, text, size, style=style,
                         family=family, justification=justification)


def draw_text(p, roi, sx, sy, sw, sh, mag=1.0, default_color=None):
    """`TextRoi.drawText(Graphics)`, `TextRoi.java:274-328` — the label's glyphs, in screen
    coordinates, which is the method `ImageCanvas.java:418-419` forks a text element out to.

    Built by [#636](https://github.com/aseeber/PyFiji/issues/636). Before it,
    `roi.draw_roi` raised on the subtype and `Analyze ▸ Tools ▸ Calibration Bar...` waited
    here; before [#629](https://github.com/aseeber/PyFiji/issues/629) it silently drew the
    label's **box**, which is what that ticket measured.

    **This is a free function over `roi.Roi` and not a method, which is ADR 0007 §6 and not
    a convenience.** PyFiji's `Roi` is one class carrying a `subtype` where ij1 has a
    hierarchy, so there is no `TextRoi` to override `drawOverlay` on; the dispatch is a
    `subtype` test in `roi.draw_roi` and the body is here, beside `update_bounds`, which is
    the other half of this class that decides a number. The ADR is followed rather than
    amended: nothing gains a back-pointer, nothing gains a subclass, and the four screen
    numbers arrive from the canvas exactly as `draw_roi`'s do.

    ## The four screen numbers are the caller's, and that is `nonScalable`'s whole story

    `:290-293` chooses between the image coordinates and the screen ones::

        int sx = nonScalable?xi:screenXD(getXBase());
        int sw = nonScalable?widthi:(int)(getMagnification()*widthd);

    and `image_canvas._draw_roi` already computes the `screenXD` arm for every element it
    walks, which is why this takes them rather than re-deriving them. When
    `roi.non_scalable` is set (`Roi.java:108`, `:2056-2060`, written by
    `StackLabeler.drawLabel:235` and `Functions.overlayDrawString:7148-7149`), `:200` keeps
    the unscaled font and `:290-293` draws at the ROI's unscaled image bounds.

    ## The antialiasing hint, and why one measured table serves it

    `:276` is `Java2.setAntialiasedText(g, getAntiAlias())`, and `Java2.java:25` sets
    `VALUE_TEXT_ANTIALIAS_**LCD_HRGB**` rather than `_ON` for true — a third setting, not
    the one `LutViewer.java:50` names and not `flatten`'s deferral either. #629 measured
    what that costs: `SurfaceData.canRenderLCDText` requires `Transparency.OPAQUE`, so on
    the `TYPE_INT_ARGB` surface `ImagePlus.flatten:3231` makes, `SunGraphics2D.getTextPipe`
    falls back to the greyscale renderer and LCD_HRGB differs from `_ON` in **0** pixels
    (`docs/wayfinder/glyph-grey-env.tsv`, against **47,230** on a `TYPE_INT_RGB`). `flatten`
    is the only caller that reaches this port's canvas with a painter, so the hint is
    passed as `True` and `glyph_pixels_grey.txt` is the table — recorded as the measurement
    it is rather than as a spelling, because on an opaque surface the same statement would
    need a table this tree has not got.

    **The `getAntiAlias()` false arm is reachable and refuses**, which it was not before
    this function existed: `init:108` copies the `antialiasedText` static into the ROI, and
    `Edit ▸ Options ▸ Fonts...`'s *Antialiased* checkbox writes that static
    (`text.dialog_item_changed`). So unticking it and then running the bar reaches
    `raster_painter.draw_string`'s un-antialiased refusal, which named itself unreachable
    until now and no longer does.

    ## What is not transcribed, by name

    * **The rotation**, `:295-300` and `:326-327` — `g2d.rotate(-theta, cx, cy)` around the
      box's own origin, which is a Java2D `AffineTransform` over the whole drawing and not
      a glyph table lookup. Refused below where ij1 installs it. `ScaleBar.java:334` is the
      one producer of a non-zero angle in this port's reach and its row takes the other arm.
    * **`:304`'s `int alpha = fillColor.getAlpha();`** — computed and read by nothing, ij1's
      own dead statement. Named rather than written, like `addText`'s `yLabelD`.
    """
    from pyfiji.ij1 import roi as roi_module

    if roi.text is None:
        raise shortfall.NotTranscribed(
            "TextRoi.drawText was reached by a Roi carrying no text. ADR 0007 section 6 "
            "makes a text selection one Roi with SUBTYPE_TEXT and three fields beside it, "
            "and every producer in this port fills them -- so a subtype with no string is "
            "a producer that measured the box and dropped what was in it")
    family, style, size = roi.text_font if roi.text_font is not None else (
        DEFAULT_FAMILY, DEFAULT_STYLE, DEFAULT_SIZE)             # :197-198, ImageJ.SansSerif14

    # `:275`, with `ImageCanvas.drawRoi:414-415`'s lend folded in: the canvas substitutes
    # its own default into `strokeColor` when the element carries neither colour, and this
    # statement then reads the field back. PyFiji's `Roi` is a value object the canvas does
    # not mutate, so the substitution is a parameter. `Roi.getColor()` is the fallback when
    # the element has a fill and no stroke, which is the one combination the lend skips.
    colour = roi.stroke_color
    if colour is None and roi.fill_color is None and default_color is not None:
        colour = default_color                                   # ImageCanvas.java:414-415
    if colour is None:
        colour = roi_module.ROI_COLOR                            # :275, ROIColor
    p.set_color(colour)
    if roi.non_scalable:                                         # :290-293
        sx, sy, sw, sh = roi.bounds_rect()
    rot = fonts.cardinal_vertical_angle(roi.angle)
    if rot is None:                                              # :295
        raise NotTranscribed(
            f"TextRoi.drawText's rotation arm (TextRoi.java:295-300 and :326-327) turns the "
            f"whole drawing by {roi.angle} degrees through a Java2D AffineTransform "
            f"(g2d.rotate(-theta, sx, sy)) — measured greyscale coverage covers 0, 90, and "
            f"270 degrees only")
    # TextRoi.getAntiAlias returns antialiased || angle != 0.0 (TextRoi.java:704-708).
    p.set_text_antialias(True if rot != 0 else roi.anti_alias)   # :276, Java2.java:20-28

    # `:284`'s `getScaledFont` (`:196-204`). `nonScalable` takes the unscaled arm at `:200`
    # together with `:290-293`'s unscaled box, which is why the guard reads both.
    font_size = size
    if mag != 1.0 and not roi.non_scalable:                      # :200, :284, getScaledFont
        scaled = float(size) * float(mag)                        # :203, deriveFont(size*mag)
        font_size = int(math.floor(scaled + 0.5))
        if (abs(scaled - font_size) > 1e-6
                or fonts.glyph_pixels_grey(font_size, style, family, angle=rot) is None):
            raise NotTranscribed(
                f"TextRoi.drawText at magnification {mag}: :284's getScaledFont "
                f"(TextRoi.java:196-204) derives the font at size*mag = {size}*{mag} = "
                f"{scaled}, and src/pyfiji/ij1/glyph_pixels_grey.txt has no row for "
                f"{family} {style} {font_size}. Widening it means running "
                f"tools/glyph_grey_survey.py --measure rather than interpolating. "
                f"ImagePlus.flatten builds its canvas at 1.0 (ImagePlus.java:3219), so no "
                f"flatten reaches this")
    # `:285-287`. `getHeight()` is the sum of two separately rounded terms and `getDescent()`
    # is one of them; see `fonts.java_font_metrics`. Both are read at the **scaled** font,
    # which at mag 1.0 is the ROI's own.
    metrics = fonts.java_font_metrics(font_size, family)
    descent, font_height = metrics[1], metrics[3]                # :286-287
    try:
        p.set_font(font_size, style == "BOLD", family)           # :288, g.setFont
    except TypeError:
        p.set_font(font_size, style == "BOLD")

    sx_i, sy_i = int(sx), int(sy)
    if roi.fill_color is not None:                               # :302
        # `:303-307`. The pen colour is saved and put back, so the fill does not survive
        # into the glyphs. `:304`'s alpha read is dead -- see the docstring.
        p.set_color(roi.fill_color)                              # :305
        if rot == 0:
            p.fill_rect(sx_i, sy_i, sw, sh)                      # :306
        elif rot == 90:
            p.fill_rect(sx_i, sy_i - sw, sh, sw)                 # rotate(-90, sx, sy)
        else:
            p.fill_rect(sx_i - sh, sy_i, sh, sw)                 # rotate(-270, sx, sy)
        p.set_color(colour)                                      # :307

    cur_y = sy_i
    for line in split_lines(roi.text):                           # :309
        if roi.justification == LEFT:                            # :311-313
            px = sx_i
        else:
            # `metrics` at `:285` is the **scaled** font's, so this reads `font_size`.
            width = fonts.font_metrics_string_width(line, font_size, style, family)  # :315, :319
            if width is None:
                raise NotTranscribed(
                    f"TextRoi.drawText's {'CENTER' if roi.justification == CENTER else 'RIGHT'} "
                    f"arm measures the line through FontMetrics.stringWidth "
                    f"(TextRoi.java:315, :319) and PyFiji has no measured advance for "
                    f"{family} {style} {font_size}: extend src/pyfiji/ij1/font_advances.txt with "
                    f"tools/roi_bounds_reference.js")
            if roi.justification == CENTER:                      # :314-317
                # `(sw-tw)/2` over two `int`s, so Java truncates **toward zero** where
                # Python's `//` floors — and `sw-tw` is negative whenever the line is wider
                # than its box, which is every line of a one-pixel-wide header box.
                px = sx_i + int((sw - width) / 2)
            else:                                                # :318-321
                px = sx_i + sw - width
        # `:312` — the baseline is `sy+fontHeight-descent` and **not** `sy+ascent`, although
        # the two agree at every size this port has measured: `getHeight()` is
        # `ascent+descent+leading` with each term rounded separately, and SansSerif's leading
        # is 0 at all five. Spelled ij1's way so the agreement stays a measurement.
        baseline = cur_y + font_height - descent
        if rot == 0:
            p.draw_string(line, px, baseline)
        elif rot == 90:
            p.draw_string(line, sx_i + (baseline - sy_i), sy_i - (px - sx_i), angle=90)
        else:
            p.draw_string(line, sx_i - (baseline - sy_i), sy_i + (px - sx_i), angle=270)
        cur_y += font_height                                     # :324
