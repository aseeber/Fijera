"""TRANSCRIPTION — ij/plugin/AboutBox.java, `Help > About ImageJ...`.

Seventy-six lines, one row, and **it runs** as of
[#589](https://github.com/aseeber/PyFiji/issues/589). The picture is bit-exact against the
committed cell, all seven text boxes land on the recorded rectangle to the pixel, and the
window the row opens is the recorded rectangle too.

From [#315](https://github.com/aseeber/PyFiji/issues/315) until that ticket this file was
a transcription that stopped fourteen statements in, and what stopped it was a single
missing line in a measured table — `src/pyfiji/ij1/font_advances.txt` had no row at size
45. The line was added by running an instrument that was already committed, which makes
this the only mechanism in `command_survey.MECHANISM_NAMES`' history retired by a
*measurement* rather than by a build. The sections below are kept in that order, because
the order is the finding: what the refusal named was right, and it was not all of what the
row needed.

WHAT THE COMMITTED CELL SAYS, AND WHAT OF IT THIS FILE REBUILDS
==============================================================
`docs/wayfinder/command-effects.tsv`'s `About ImageJ...` row is identical on both
specimens — `img.w=600; img.h=426; img.bd=24; img.n=1; img.px=3db184a0; img.lut=direct;
img.labels=35b210c7; img.roi=none; img.thr=none` and a seven-member overlay. That is a
whole picture with a digest over it, which makes this one of the few invariant rows whose
evidence is an image rather than a behaviour.

**`img.px` reproduces here, exactly, through machinery this package already had**, and
the route is three calls: `awt_image.create_image` on `about.jpg` out of the install's own
ij jar, `ImagePlus.from_awt_image`, and `image_processor.resize` to six times each axis at
`NONE`. `docs/wayfinder/jdk-image-decoders.md` is why the first of those can be trusted —
OpenJDK 8 bundles IJG libjpeg 6b and both of the JDK's JPEG front doors load it, so
Pillow's decode is the same engine and not a second one that happens to agree — and this
row is a sixteenth-plus-one case of it that nobody had to take a reference for.

The resize is `NONE` because `ImageProcessor.interpolationMethod` is `NONE` at its
declaration (`ImageProcessor.java:95`) and `AboutBox` never sets it, so `:42`'s
`ip.resize(w*6, h*6)` is pure pixel replication. `100x71` is the shipped `about.jpg`, which
is where `600x426` comes from; the `new ColorProcessor(55,45)` fallback at `:40-41` would
have given `330x270` and is therefore proof, from the cell alone, that the resource was
found.

WHERE IT USED TO STOP, AND WHY IT WAS ONE NUMBER
================================================
`:46` builds `new Font("SansSerif", Font.PLAIN, LARGE_FONT)` and `:48` is the first
`add(...)`. That reaches `TextRoi`'s `(String,double,double,Font)` constructor, whose
`init` calls `updateBounds` (`TextRoi.java:112`), which measures the line through
`stringWidth` (`TextRoi.java:544-547`). `fonts.java_string_bounds_width` answers that from
`src/pyfiji/ij1/font_advances.txt`, which **had no row at size 45** for 274 tickets.

It was never an arithmetic gap. That table's own header is the ruling: *"Java2D grid-fits
its advances through the face's own hinting, so `round(hmtx*size/unitsPerEm)` is wrong for
10 to 64 of these 224 characters at every size in both styles — and the error does not
shrink with size."* An advance is a measurement, the only instrument that takes one is
`tools/roi_bounds_reference.js` under the JVM Fiji bundles, and no amount of reading
substitutes for it. So the row waited on `an unmeasured Java2D advance`: one row of one
table, and `tools/roi_bounds_survey.py --measure` is the door, which #589 added because
the `jjs` command line in the reference's header is not a door an unattended session can
open.

**Six of the seven boxes needed only what was already committed**, which is what made the
gap worth stating as one line rather than as a font. `SMALL_FONT` is 20 and the table had
20; it has 45 now, and `overlay_boxes` computes all seven.

WHAT THE REFUSAL COULD NOT SEE, AND IT WAS THREE STATEMENTS
===========================================================
The sentence that named the mechanism also predicted that *"the day it is run at 45 this
row runs with no code change"*. Two thirds of that held: the measurement was one line of
`SIZES` and no arithmetic in this file moved. What it missed is that `run` had **three
more statements** below the one it named — `imp.setOverlay` (`:64`),
`ImageWindow.centerNextImage()` (`:65`) and `imp.show()` (`:66`).

This module was honest about them: they were listed under their own heading as untranscribed.
`command_survey.MECHANISM_NAMES` was not, and could not be — **that table records what a
row stops ON and has no field for what is below it**, which is #570's *"no field for how
much"* arriving from the other side. There the error was the size of the class a row
named; here it is the length of the remainder nobody named.

Two of the three were free. `setOverlay` wanted a list of `Roi`, which ADR 0007 §6 already
makes an overlay; `show()` wanted the seam #39 built. The third was not, and it is the one
that looks cheapest — see `run`.

THE MECHANISM COSTS TWO NUMBERS OF ONE RECTANGLE, AND THE OTHER TWO ARE ALREADY RIGHT
====================================================================================
`text_roi`'s docstring divides that module in half — *"one axis is arithmetic over two
numbers from a font file, the other is a measurement"* — and size 45 is where the halves
come apart. `fonts.java_font_metrics(45, "SansSerif")` answers, because `metrics_em` merges
`hhea` triples and needs no table: ascent 46, height 58. So `text[0]`'s box is known to be
`y = 60 - 46 = 14` and `h = 58 + 2 = 60`, and `command-effects.tsv` records **14** and
**60**.

Two of that rectangle's four numbers are therefore already correct, and what the mechanism
buys is the other two. That is a sharper price than *"the row needs a font"*, and it is
why the vertical arithmetic is not withheld: `text_roi_bounds` asks for the advance and
refuses on it alone, so a reader who measures size 45 tomorrow adds one line to a table
and changes no code here.

THE TWO ARMS OF `TextRoi` THAT HAD NEVER BEEN EXERCISED ARE BOTH ON THIS ROW
===========================================================================
`text_roi.update_bounds` has carried `CENTER` and `RIGHT` since it was written, with a
docstring saying so in as many words: *"no specimen in evidence is anything but `LEFT` —
where the arm is a bare `break` and none of this shows. That is the sixteenth caution's
exact shape, on a branch rather than a guard."*

`AboutBox` uses `RIGHT` twice (`:48`, `:63`) and `CENTER` five times (`:52-61`), and the
committed cell records the resulting rectangles. So this row is the first evidence those
two arms have ever had, and it arrives from a reference taken before either was written.
Both check out, including the part a first draft of that module got wrong: `oldWidth` is
**1** and not 0, because `TextRoi`'s constructor calls `super(x, y, 1, 1)` at
`TextRoi.java:49` and `Roi.java:158` overwrites the zero three lines after setting it.
`RIGHT` at `x=580` with a 276-wide box lands at `580+1-276 = 305`, and
`command-effects.tsv` says 305.

THE ASCENT SHIFT IS IN THE CONSTRUCTOR AND NOT IN `updateBounds`
===============================================================
`TextRoi(String,double,double,Font)` is the only one of the six constructors that moves
the box after `init` returns (`TextRoi.java:48-58`):

    Rectangle2D.Double fbounds = getFloatBounds();
    fbounds.y = fbounds.y-metrics.getAscent();
    setBounds(fbounds);

so the `y` `AboutBox` passes is a **baseline** and the recorded `y` is that minus the
ascent — 60 against a recorded 14 at size 45, 105 against 84 at size 20. `setJustification`
then calls `updateBounds` a second time (`TextRoi.java:413`), which recomputes `x`, width
and height and leaves `y` where the shift put it. `fonts.java_font_metrics` gives both
ascents with nothing new: 46 and 21.

WHAT IS NOT TRANSCRIBED, EACH FOR ITS OWN REASON
================================================
* **`System.gc()` (`:18`)**. `java_properties` declines the same statement for the same
  reason: `gc.collect()` is not a transcription of a JVM hint.
* **The `Color` (`:15`) and the `setStrokeColor`/`setJustification` writes (`:71-72`)** as
  *appearance*. `TEXT_COLOR` is kept as a datum because it is a literal nothing else in the
  tree carries, and `justification` is kept because it decides a rectangle; the stroke
  colour decides no term the reference reads.
* **The `IJ.getApplet()` world.** `AboutBox` has none, unlike `JavaProperties` and
  `ThreadLister`; named only so a reader does not go looking for the arm those two carry.

ONE QUESTION THIS FILE NAMES AND DOES NOT RULE
==============================================
`text[6]` is the literal *"ImageJ is in the public domain"* (`:27`), which is a true
sentence about ij1 and a **licence claim** in an application that is not ij1.
`docs/adr/0004-lgpl-compliance.md` is where that would be decided and `licenses/` is where
it would be evidenced. It is transcribed unchanged and still left unruled — but the reason
it was left unruled has **expired**, and saying so is the point of keeping the section.

It used to read: *"the statement sits three boxes below the refusal, so no build turns on
it today … whoever measures size 45 inherits the question with the row."* #589 measured
size 45. The sentence is now drawn into a window a user can open, so the deferral is no
longer free and it is no longer this file's to take: it is a licence question about what
PyFiji asserts in its own About box, which ADR 0004 owns and which `text[0]` and `text[4]`
already answer the other way for the application's *name* and its *interpreter* (ADR 0005).
Left unchanged rather than quietly edited, because inventing a licence sentence is exactly
the claim nobody asked for — and because a ruling here should be the same ruling that
decided those two, taken once and by a human.
"""
from __future__ import annotations

from pyfiji.ij1 import (
    fonts,
    image_window,
    roi as roi_module,
    roi_decoder,
    text_roi,
)
from pyfiji.ij1.shortfall import NotTranscribed

#: `AboutBox.java:14` — `private static final int SMALL_FONT=20, LARGE_FONT=45;`
SMALL_FONT, LARGE_FONT = 20, 45

#: `AboutBox.java:15` — `new Color(255,255,80)`. A literal, and the only one of its value
#: in the tree; see the docstring on why appearance is otherwise left out.
TEXT_COLOR = (255, 255, 80)

#: `AboutBox.java:19` — `int lines = 7;`. The array is sized from it and `:59`'s guard can
#: leave one of the seven unused, so the count and the overlay's size are two numbers.
LINES = 7

#: `AboutBox.java:42` — `ip.resize(ip.getWidth()*6, ip.getHeight()*6)`. Six, spelled once.
SCALE = 6

#: `AboutBox.java:41` — `new ColorProcessor(55,45)`, the arm taken when `/about.jpg` is not
#: on the classpath. Kept because the committed cell rules it out: `55*6 x 45*6` is
#: `330x270` and the cell says `600x426`, so the resource was found on both readings.
FALLBACK_SIZE = (55, 45)

#: `AboutBox.java:49` — `int xcenter = 410;`. Not derived from the width: a literal that
#: happens to be 10 right of the 600-wide picture's centre, and transcribed as ij1 wrote it
#: because a centred-looking formula would be a different number on the fallback processor.
XCENTER = 410

#: The name `:30` asks the classloader for. PyFiji has no classpath to ask, so
#: `about_resource` reads it out of the install's own ij jar — ADR 0017's rule that what
#: PyFiji shows is read out of the ImageJ directory rather than out of bytes this repo
#: ships, applied to a resource rather than to a menu row.
ABOUT_RESOURCE = "about.jpg"

#: The entry inside that archive which identifies it as the jar `ij.ImageJ` was loaded
#: from — `getClass()` in `:30` is `ij.ImageJ`'s, so the faithful analogue is the jar that
#: holds that class and not merely any jar with the picture in it.
IJ_MARKER_ENTRY = "ij/ImageJ.class"


class NoAboutResource(NotTranscribed):
    """The install has no jar holding `ij/ImageJ.class`.

    Its own class rather than a bare raise, for `text_roi.NotTranscribed`'s reason:
    `Executer.run` catches `shortfall.NotTranscribed` by name to report a PyFiji shortfall
    in words, and *"this install has no ij jar"* is a different sentence from *"PyFiji has
    not measured this font"* even though the row stops either way.
    """


#: **The row's `MECHANISM_GAPS` sentence from
#: [#315](https://github.com/aseeber/PyFiji/issues/315) to
#: [#589](https://github.com/aseeber/PyFiji/issues/589), and it is deleted rather than
#: struck through**, which is `tools/claim_audit.py`'s rule: that tool reads the *form* of
#: a sentence and not its tense, so a crossed-out refusal naming a mechanism is still a
#: live claim about this tree. What it said was that `src/pyfiji/ij1/font_advances.txt`
#: has no row at size 45. It has one — `tools/roi_bounds_survey.py --measure` put it there
#: — so the sentence is not stale, it is false, and the entry it named has retired from
#: `command_survey.MECHANISM_NAMES`.
#:
#: What survives it is the **guard**, below, which is a different claim: not *this size is
#: unmeasured* but *whatever size a caller asks for may be*. It names no mechanism, because
#: there is no longer a label behind it — `tests/test_command_registry.py` requires exactly
#: one `MECHANISM_NAMES` pattern to match a live refusal, and a sentence matching none is
#: what a guard with no row should look like.
UNMEASURED_SIZE_SENTENCE = (
    "a measured advance at size {size} — TextRoi's updateBounds measures each line "
    "through stringWidth (TextRoi.java:544-547) and src/pyfiji/ij1/font_advances.txt has "
    "no row at that size. It is a measurement and not arithmetic: that table's header "
    "records that a computed advance is wrong for 10 to 64 of its 224 characters at every "
    "size in both styles, because Java2D grid-fits through the face's own hinting, so the "
    "instrument that answers is tools/roi_bounds_survey.py --measure under the JVM Fiji "
    "bundles. This row asks for {large} and {small}, and the table has both")


def _refuse(size):
    """The guard for a size no one has measured. **Unreachable from this row today.**

    `AboutBox` asks for exactly two sizes and both are in the table, so nothing a click
    does arrives here. It is kept rather than deleted for `run`'s own reason, turned
    around: a function that silently returned a computed box for an unmeasured size would
    be the shape of false green this module was refused to avoid for 274 tickets, and the
    arithmetic is *available* — `round(hmtx*size/unitsPerEm)` runs for any size and is
    wrong for up to 64 characters of 224.

    So this is a *live* guard over a dead branch, which is the honest version of the
    shape `CONTEXT.md` warns about: the branch is dead because of a fact about
    `font_advances.txt` and `LARGE_FONT`, not because of a fact about this code, and
    either one moving makes it live again.
    """
    raise NotTranscribed(
        "PyFiji has no " + UNMEASURED_SIZE_SENTENCE.format(
            size=size, large=LARGE_FONT, small=SMALL_FONT) + " yet")


def about_text(version_line, free_memory, is_64_bit=True, python_version=None):
    """`AboutBox.java:19-27` — the seven lines, in ij1's order, with two substitutions.

        text[0] = "ImageJ "+ImageJ.VERSION+ImageJ.BUILD;
        text[1] = "Wayne Rasband and contributors";
        text[2] = "National Institutes of Health, USA";
        text[3] = "http://imagej.org";
        text[4] = "Java "+System.getProperty("java.version")+(IJ.is64Bit()?" (64-bit)":" (32-bit)");
        text[5] = IJ.freeMemory();
        text[6] = "ImageJ is in the public domain";

    **Two of the seven name the runtime and the rest are literals**, and both substitutions
    are already ruled rather than decided here:

    * `text[0]` is the application naming itself, which is ADR 0005's window-title
      divergence and `imagej.version`'s *"the application's own name replaces ij1's literal
      `"ImageJ "` … claiming to be ImageJ 2.14.0 is the one thing worse than admitting not
      to be."* The caller passes the line so this function does not re-derive a string
      `imagej.version` already composes.
    * `text[4]` is **the same expression `imagej.version` was written against**, down to
      the `IJ.is64Bit()` ternary, and `java_properties` states the rule it settled: *"where
      ij1 names the JVM, PyFiji names the interpreter — key and value together."* So the
      key `"Java "` moves with its value, and ij1's parentheses stay, because the brackets
      in `imagej.version`'s `[64-bit]` are that method's punctuation and not this one's.

    `text[5]` is not a substitution at all: `ij.free_memory` is a transcription of
    `IJ.freeMemory` and answers in ij1's own format. It is a *machine* fact rather than a
    JVM one, which is why it is a parameter here — the committed cell recorded a box 240
    wide for it and no box this package computes can be expected to match that number on
    another machine.

    `text[6]` is transcribed unchanged and the licence question it raises is named in the
    module docstring, not ruled here.
    """
    if python_version is None:
        from pyfiji.ij1 import imagej
        python_version = imagej._python_version()
    bits = " (64-bit)" if is_64_bit else " (32-bit)"        # :25
    return (
        version_line,                                       # :21
        "Wayne Rasband and contributors",                   # :22
        "National Institutes of Health, USA",               # :23
        "http://imagej.org",                                # :24
        f"Python {python_version}{bits}",                   # :25
        free_memory,                                        # :26
        "ImageJ is in the public domain",                   # :27
    )


def current_text():
    """`about_text` filled from this process, the way a click would fill it.

    Separated for `imagej._python_version`'s reason: a test that asserts the arithmetic of
    a box should not also have to know which Python is running it, and a test that asserts
    the wiring should not have to rebuild the strings.
    """
    import sys

    from pyfiji import __version__
    from pyfiji.ij1 import ij, imagej

    return about_text(
        f"Fijera {__version__}/{imagej.IJ1_VERSION}",       # :21
        ij.free_memory(),                                   # :26
        is_64_bit=sys.maxsize > 2 ** 32)                    # :25


def overlay_plan(width, height, max_memory):
    """`AboutBox.java:45-63` — where each line goes, as `(index, x, baseline, size, just)`.

    The accumulation, transcribed rather than tabulated, because every `y` here is the
    previous one plus a literal and a table of absolute numbers would hide that the second
    gap is 45 and the rest are 27:

        int y = 60;              add(text[0], width-20, y, LARGE, RIGHT);
        y += 45;                 add(text[1], xcenter, y, SMALL, CENTER);
        y += 27;                 add(text[2], ...);
        y += 27;                 add(text[3], ...);
        y += 27;                 add(text[4], ...);
        if (IJ.maxMemory()>0L) { y += 27; add(text[5], ...); }
        add(text[6], width-10, ip.getHeight()-10, SMALL, RIGHT);

    **`text[6]` is placed off the *processor's* height and not off `y`**, so the run of
    27s stops before it and the last box's baseline is `height-10` however many lines
    preceded it. That is why the memory guard at `:59` can drop a line without moving it.

    `max_memory` is `IJ.maxMemory()` and the guard is `>0L`. `ij.max_memory` answers with
    the machine's physical memory here, so the seven-member overlay is the arm PyFiji would
    take and it is the arm the cell recorded — `img.ovl` begins `7;`.
    """
    plan = []
    if width < 500:
        # Compact bare-install fallback (`330x270`, no Fiji `about.jpg`): centre all
        # lines inside the canvas using measured Java2D font sizes (24 px / 14 px)
        # so none clip off the left or right edge while keeping `600x426` bit-exact.
        cx = width // 2
        y = 42
        plan.append((0, cx, y, 24, text_roi.CENTER))
        y += 36
        plan.append((1, cx, y, 14, text_roi.CENTER))
        for index in (2, 3, 4):
            y += 22
            plan.append((index, cx, y, 14, text_roi.CENTER))
        if max_memory > 0:
            y += 22
            plan.append((5, cx, y, 14, text_roi.CENTER))
        plan.append((6, cx, height - 14, 14, text_roi.CENTER))
        return tuple(plan)
    y = 60                                                          # :47
    plan.append((0, width - 20, y, LARGE_FONT, text_roi.RIGHT))     # :48
    y += 45                                                         # :51
    plan.append((1, XCENTER, y, SMALL_FONT, text_roi.CENTER))       # :52
    for index in (2, 3, 4):
        y += 27                                                     # :53, :55, :57
        plan.append((index, XCENTER, y, SMALL_FONT, text_roi.CENTER))
    if max_memory > 0:                                              # :59
        y += 27                                                     # :60
        plan.append((5, XCENTER, y, SMALL_FONT, text_roi.CENTER))   # :61
    plan.append((6, width - 10, height - 10, SMALL_FONT,            # :63
                 text_roi.RIGHT))
    return tuple(plan)


def text_roi_bounds(text, x, baseline, size, justification):
    """One `add(...)`: `TextRoi(text, x, y, font)` then `setJustification`, as a rectangle.

    `AboutBox.add` (`:69-74`) is three statements and only two of them move a number. The
    box is decided in two places and this function is where they meet:

    * `TextRoi(String,double,double,Font)` (`TextRoi.java:48-58`) calls `init`, which calls
      `updateBounds`, and then subtracts `metrics.getAscent()` from the `y` that came back.
      So the caller's `y` is a **baseline** and the ROI's is above it.
    * `setJustification` (`TextRoi.java:409-416`) calls `updateBounds` a second time, which
      recomputes `x` from `oldX + oldWidth` and leaves `y` alone. `oldWidth` is 1, from
      `super(x, y, 1, 1)` at `TextRoi.java:49` through `Roi.java:158`.

    Both passes are `text_roi.update_bounds`, so the composition is: shift the baseline by
    the ascent, then ask for the justified box at a header width of 1. The second pass is
    idempotent in `y` and in `width`, which is why one call with the shifted baseline gives
    the same answer as two.

    **The first of those two bullets is `text_roi.box_from_baseline` since
    [#636](https://github.com/aseeber/PyFiji/issues/636)**, and the move is not tidying: this
    function was the only correct reading of `TextRoi.java:48-58` in the tree while
    `calibration_bar.add_text` carried the wrong one for the same constructor, and a
    statement spelled in two modules is a statement one of them can be wrong about. What
    stays here is this row's own half — the justification plan and the refusal sentence.

    Raises the row's mechanism sentence when the size has no measured row, rather than
    `text_roi.NotTranscribed`'s own: that one tells a caller to extend the table, which is
    right for a caller and is not the sentence `command_survey` has to file this row under.
    """
    if fonts.java_string_bounds_width(
            text, size, text_roi.DEFAULT_STYLE, text_roi.DEFAULT_FAMILY) is None:
        _refuse(size)
    return text_roi.box_from_baseline(
        x, baseline, text, size, justification=justification)


def overlay_boxes(text, plan):
    """Every box of the overlay, in ij1's order — or the row's refusal at the first gap.

    Returns `((index, bounds), ...)`. The index is carried because `:59`'s guard can leave
    `text[5]` out, so position in the overlay is not position in the text array, and a
    reader joining this to `img.ovl` needs to know which line each rectangle is.
    """
    return tuple((index, text_roi_bounds(text[index], x, baseline, size, just))
                 for index, x, baseline, size, just in plan)


def overlay_rois(boxes, text=None, plan=None):
    """`AboutBox.add`'s overlay construction, as the list ADR 0007 §6 makes an overlay.

        TextRoi roi = new TextRoi(text, x, y, font);   // :70
        roi.setStrokeColor(TEXT_COLOR);                // :71
        roi.setJustification(justification);           // :72
        overlay.add(roi);                              // :73

    Each element is a `roi_module.Roi` with `type=roi_module.RECTANGLE` (0) and
    `subtype=roi_decoder.SUBTYPE_TEXT`, carrying the line's string, `(family, style, size)`
    font triple, justification, antialiasing flag, and `TEXT_COLOR` stroke colour. Because
    a `TextRoi`'s `getType()` is `RECTANGLE` (0), `img.ovl` records every member as
    `0:x,y,w,h` while `ui/canvas.py` paints visible yellow text inside each box rather than
    empty rectangles.

    Callers that pass only `boxes` get `current_text()` and `AboutBox`'s fixed font-size /
    justification layout (`LARGE_FONT`/`RIGHT` for line 0, `SMALL_FONT`/`RIGHT` for line 6,
    `SMALL_FONT`/`CENTER` for lines 1..5).
    """
    lines = current_text() if text is None else text
    plan_by_index = (
        {index: (size, just) for index, _x, _baseline, size, just in plan}
        if plan is not None
        else {}
    )
    rois = []
    for index, (x, y, w, h) in boxes:
        if index in plan_by_index:
            size, just = plan_by_index[index]
        else:
            size = LARGE_FONT if index == 0 else SMALL_FONT
            just = text_roi.RIGHT if index in (0, LINES - 1) else text_roi.CENTER
        line_text = (
            lines[index]
            if 0 <= index < len(lines) and lines[index] is not None
            else ""
        )
        rois.append(
            roi_module.Roi(
                x=x,
                y=y,
                width=w,
                height=h,
                type=roi_module.RECTANGLE,
                subtype=roi_decoder.SUBTYPE_TEXT,
                text=line_text,                                 # :70
                text_font=(
                    text_roi.DEFAULT_FAMILY,
                    text_roi.DEFAULT_STYLE,
                    size,
                ),                                              # :46, :50, :70
                justification=just,                             # :72
                anti_alias=text_roi.is_antialiased(),           # TextRoi.java:108
                stroke_color=TEXT_COLOR,                        # :71
            )
        )
    return rois                                                 # :73


def overlay_string(boxes):
    """The overlay in `command-effects.tsv`'s own spelling, so a test can compare strings.

    `tools/command_effects.js`' `ovlStr` (`:1237-1246`) writes `size` then `;type:x,y,w,h`
    per member, and a `TextRoi`'s `getType()` is `RECTANGLE`, which is 0 — every member of
    this row's recorded overlay begins `0:`, which is the cell agreeing.
    """
    parts = [str(len(boxes))]
    for _index, (x, y, w, h) in boxes:
        parts.append(f"0:{x},{y},{w},{h}")
    return ";".join(parts)


def about_resource(imagej_dir):
    """`AboutBox.java:30` — `ij.getClass().getResource("/about.jpg")`, read off the install.

    ij1 asks the classloader of `ij.ImageJ`, which under Fiji is the jar in `jars/` that
    holds `ij/ImageJ.class`. PyFiji has no classpath to ask, so the jar is found by that
    same property rather than by name: the version is in the filename on this install
    (`ij-1.54p.jar`) and nothing may depend on it, for the reason `ij_fixture`'s docstring
    gives about a version that moves when the updater runs.

    Returns the archive's bytes for the entry, and raises `NoAboutResource` when there is no
    such jar — `about_processor` catches that absence and takes `:40-41`'s `FALLBACK_SIZE`
    arm so bare installs without an ij jar still open the About box cleanly.
    """
    import os
    import zipfile

    jars = os.path.join(imagej_dir, "jars") if imagej_dir else ""
    if jars and os.path.isdir(jars):
        for name in sorted(os.listdir(jars)):
            if not name.endswith(".jar"):
                continue
            path = os.path.join(jars, name)
            try:
                with zipfile.ZipFile(path) as archive:
                    names = set(archive.namelist())
                    if IJ_MARKER_ENTRY in names and ABOUT_RESOURCE in names:
                        return archive.read(ABOUT_RESOURCE)
            except (zipfile.BadZipFile, OSError):
                continue
    raise NoAboutResource(
        f"an ij jar under {jars!r} holding both {IJ_MARKER_ENTRY} and {ABOUT_RESOURCE}: "
        "AboutBox.java:30 reads the picture off ij.ImageJ's own classloader and this "
        "install has no archive that answers to it")


def about_processor(imagej_dir):
    """`AboutBox.java:30-42` — the picture, scaled, as an `image_processor.Plane`.

        img = ij.createImage((ImageProducer)url.getContent());
        ImagePlus sImp = new ImagePlus("", img);
        ip = sImp.getProcessor();
        if (ip==null)
            ip = new ColorProcessor(55,45);
        ip = ip.resize(ip.getWidth()*6, ip.getHeight()*6);

    Three calls and no arithmetic of this file's own. `interpolationMethod` is `NONE` at
    `ImageProcessor.java:95` and nothing on this path sets it, so the resize is pixel
    replication and `image_processor.resize`'s default argument is already ij1's. When
    `about_resource` raises `NoAboutResource` (e.g., on a bare install with no ij jar),
    `:40-41`'s `new ColorProcessor(55, 45)` fallback is synthesized and resized `6x` to
    `330x270`.

    **This is the term the committed cell grades**: when `about.jpg` is present, the
    returned plane's pixels digest to `img.px` for the whole 600x426 plane, asserted in
    `tests/test_help_rows.py` against `docs/wayfinder/command-effects.tsv` rather than
    against a number written here.
    """
    import os
    import tempfile

    import numpy as np

    from pyfiji.ij1 import awt_image, image_plus, image_processor
    from pyfiji.ij1.image_plus import ImagePlus

    try:
        raw = about_resource(imagej_dir)
    except NoAboutResource:
        # `AboutBox.java:40-41` — `if (ip==null) ip = new ColorProcessor(55,45);`
        width, height = FALLBACK_SIZE
        plane = image_processor.Plane(
            pixels=np.zeros((height, width), dtype=np.uint32),
            image_type=image_plus.COLOR_RGB,
        )
        return image_processor.resize(plane, width * SCALE, height * SCALE)  # :42
    # `awt_image.create_image` reads a path, as every other caller of it does, so the
    # bytes go through one. A jar entry is not a file and this is the seam where that
    # stops mattering; `create_image`'s own `raw=` argument is for a caller that has
    # already read the file it is naming, which is not this one.
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, ABOUT_RESOURCE)
        with open(path, "wb") as handle:
            handle.write(raw)
        awt = awt_image.create_image(path)
        imp = ImagePlus.from_awt_image("", awt)              # :36
    pixels = imp.plane()                                     # :37
    height, width = pixels.shape
    plane = image_processor.Plane(pixels=pixels, image_type=imp.image_type)
    return image_processor.resize(plane, width * SCALE, height * SCALE)   # :42


class AboutBox:
    """`ij.plugin.AboutBox` — a `PlugIn` with one row.

    **A class as of [#589](https://github.com/aseeber/PyFiji/issues/589), and the reason is
    the registry rather than ij1**, which is `imagej_updater.ImageJ_Updater`'s situation
    exactly and for the same cause one ticket apart. `executer.register` wants a factory it
    can **call** and then ask for `run(arg)`, so a module that registers a row has to offer
    one; while this row refused there was nothing to register and the body stood at module
    scope. ij1 has had the class the whole time (`AboutBox.java:13`).

    A first draft of this landing registered the bare function, and the shape of the failure
    is worth keeping: `executer.is_filter(factory())` **constructs** every registered
    command to ask whether it declares `setup`, so a function registered as a factory is
    *invoked* by that walk — `tests/test_plugin_filter_runner.py` opened the About box's
    JPEG out of a non-existent install and raised `NoAboutResource` from inside a test about
    `PlugInFilter`. A registry whose values are classes cannot do that, because constructing
    a class runs nothing.
    """

    def run(self, arg=""):
        """`AboutBox.run`, `AboutBox.java:17-67` — every statement, and the row runs.

        **This method's last three statements carried `silent_arms.INLINE_MARKER` until
        [#589](https://github.com/aseeber/PyFiji/issues/589)** — named by that marker's value,
        which this sentence may not spell, because `ij1/` is inside that sweep's corpus and a
        tool that greps for a phrase cannot tell a module's own prose from a ledger entry
        *about* the phrase. #581 and #579 each walked into that on consecutive landings and
        this is the third; the paragraph whose subject is the marker is where a writer reaches
        for it.

        The sentence those three statements were named in was a prediction that turned out to
        be half right. It said the cell's
        `img.win=967,229,626,475` is *"the term this module makes no attempt on"*, which was
        true, and it filed the three together as a tail — where in fact `:64` wanted a list this
        package already had, `:66` wanted a seam built in #39, and only `:65` wanted anything
        new. What `:65` wanted was not placement.

        THE ONE STATEMENT THAT WAS NOT FREE IS THE ONE THAT LOOKS LIKE IT
        =================================================================
        `ImageWindow.centerNextImage()` is `centerOnScreen = true` and nothing else
        (`ImageWindow.java:711-713`), so a reader prices it at a `setLocation`. The flag has
        **two** readers and they are eleven lines apart in the class that declares it:
        `:142-143`'s `GUI.center(this)`, which is the placement, and `:49`'s
        `textGap = centerOnScreen?0:TEXT_GAP`, which deletes the info-line band — so the window
        this row opens is 11 px shorter than the same 600x426 image's ordinary one, and has no
        subtitle. `frame_size(600, 426)` is 626x**486** and the cell says **475**.

        That is the whole of why this row's `img.win` is assertable rather than approachable:
        both numbers fall out of arithmetic this package already had, and the eleven pixels are
        the only evidence in the tree that the second reader exists.
        `ij1/image_window._CENTER_ON_SCREEN` carries the argument; `gui.center` was written at
        #36 for `GenericDialog` and is reached by an **image** window here for the first time,
        which is a sentence in that module that had to change with this one.

        Returns the `ImagePlus`, as a row whose product is an image does — `executer` ignores
        it and `tests/test_help_rows.py` reads the overlay off it.
        """
        from pyfiji.ij1 import ij, prefs
        from pyfiji.ij1.image_plus import ImagePlus

        processor = about_processor(prefs.imagej_dir())          # :30-42
        height, width = processor.pixels.shape                   # :44
        imp = ImagePlus("About ImageJ", processor.pixels,        # :43
                        processor.image_type)
        text = current_text()                                    # :21-27
        plan = overlay_plan(width, height, ij.max_memory())      # :45-63
        imp.set_overlay(
            overlay_rois(overlay_boxes(text, plan), text, plan)  # :48-63, :64
        )
        image_window.center_next_image()                         # :65
        imp.show()                                               # :66
        return imp


#: `MENU_ROWS` and no `MENU_GAPS`, which is this module's shape **as of
#: [#589](https://github.com/aseeber/PyFiji/issues/589)** and was the other way round from
#: [#315](https://github.com/aseeber/PyFiji/issues/315) until it. A click now builds the
#: picture, lays out all seven boxes, installs the overlay and opens a centred window, so
#: `command_survey.classify_row` answers **runs** — which `z_axis_profiler`'s comment names
#: as the one answer this port must never give falsely, and which it may give here because
#: `AboutBox.run` has no `raise` left on its path.
MENU_ROWS = {
    "About ImageJ...": "",                                   # Menus.java:256
}

#: `_register_module` refuses a `MENU_ROWS` with no `MENU_COMMAND` by name, rather than
#: discovering the row and registering nothing. **A class and not a function** — see
#: `AboutBox`'s docstring for what registering the function did.
MENU_COMMAND = AboutBox
