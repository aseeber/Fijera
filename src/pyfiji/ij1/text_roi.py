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
`defaultFillColor` and `defaultAngle`. Everything between those two — the instance half —
is still absent, and `roi.py:1001-1003` is the ruling that keeps it absent: PyFiji's one
`Roi` has no text subclass, so every `instanceof TextRoi` arm in this file's statics is
dead and is named rather than written. `roi_decoder`'s docstring records the same
discipline for the same reason: a field nothing reads and no test pins is a claim about
ij1 that never gets checked.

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
  would have to go and check.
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
    """A font `updateBounds` can measure and PyFiji has not measured.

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

    **A magnification other than 1.0 refuses.** The divisors below are ij1's and are
    transcribed, but `getScaledFont` (`:196-204`) also derives the font at
    `font.getSize()*mag` — a *fractional* pixel size, which the measured table has no row
    for. Reproducing a zoomed remeasure means measuring fractional sizes, so the honest
    answer is a refusal rather than dividing by `mag` while measuring at the unscaled size.
    Every decoded overlay ROI has `mag == 1.0`, because `Roi.getMagnification` is
    `ic!=null ? … : 1.0` and a decoded ROI has no canvas.
    """
    if mag != 1.0:
        raise NotTranscribed(
            f"TextRoi.updateBounds at magnification {mag}: getScaledFont "
            "(TextRoi.java:196-204) derives the font at size*mag, a fractional pixel size "
            "that src/pyfiji/ij1/font_advances.txt has no row for; PyFiji has not built it"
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
    # `fonts.java_font_metrics` for why it is not ascent+descent+leading.
    font_height = fonts.java_font_metrics(size, family)[3] / mag

    # `:501-507` — the loop. `newWidth` starts at **10**, not 0, so a ROI whose every
    # line is narrower than 10 px still gets a 12-wide box. None of the five reaches it.
    new_width = 10.0
    for line in line_texts:
        advance = fonts.java_string_bounds_width(line, size, style, family)
        if advance is None:
            raise NotTranscribed(
                f"TextRoi.updateBounds re-measures this text through "
                f"g.getFontMetrics (TextRoi.java:489-523) and PyFiji has no measured "
                f"advance for {family} {style} {size}: Java2D grid-fits advances "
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
