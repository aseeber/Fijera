"""TRANSCRIPTION — ij/plugin/XYCoordinates.java, and `Analyze ▸ Tools ▸ Save XY Coordinates...`.

One hundred and seventy-four lines, one menu row, and **two writers** that share nothing but
the label on the menu. Which one a click reaches is decided at `:28` before anything is
asked, and the two disagree about the file's format, its delimiter, its default extension,
the direction of its `y` column, whether the Log is written and whether the selection
survives.

| ij1 | here |
| --- | --- |
| `run(String)` `:23-141` | `XYCoordinates.run` |
| `:91-140`, the inline writer | `write_coordinates` |
| `saveSelectionCoordinates(ImagePlus)` `:143-172` | `XYCoordinates.save_selection_coordinates` + `write_selection_coordinates` |
| `ResultsTable.save(String)` `ResultsTable.java:1341-1350` | `save` |
| `java.lang.Float.toString` at `:118` | `image_plus.java_float_string` |

WHERE THE ROW STOPS, AND WHY IT IS THE CHOOSER
==============================================

`ij.io.SaveDialog` is the first thing a click cannot do, on **both** doors — `:86` on the
full-image one and `:144` on the selection one — so this row is `NeedsMechanism` naming it,
and joins the twelve `File ▸ Save As` rows `ij1/writer.py` and `ij1/avi_writer.py` have named
the same chooser since [#449](https://github.com/aseeber/PyFiji/issues/449) and
[#410](https://github.com/aseeber/PyFiji/issues/410), plus `File ▸ Save` and
`Plugins ▸ Install...`. **Fifteenth label on that mechanism and the first in `Analyze`** —
and the first anywhere with *two* `SaveDialog` statements rather than one.

**The chooser is not the whole of what this row waits on, and `AVI_Writer`'s is.** One door
has a second absence *above* the chooser: `:59`'s `gd.addMessage(msg, null, Color.darkGray)`
passes a seven-line string, and `ij.gui.GenericDialog` builds an `ij.gui.MultiLineLabel` for
a message with a newline in it (`GenericDialog.java:794-795`) — a `Canvas` whose height is
its own line count rather than a peer's, which `ij1/generic_dialog.py:1879-1886` refuses
because no measured dialog in this tree has one. So on the full-image door a click stops one
statement *earlier* than the chooser, and on the selection door the chooser is the first
stop. The `MENU_GAPS` sentence names the chooser because that is the gap **neither** door
avoids and because a row declares one mechanism; the `MultiLineLabel` is named in the
sentence after it and in `docs/wayfinder/xy-coordinates-rows.md` §7.

**AND THERE IS NO SEAM BELOW THE CHOOSER, WHICH IS THE DIFFERENCE FROM `AVI_Writer`.**
`writeImage(imp, path, compression, quality)` is `public` and takes the path the chooser
would have produced, so #410's oracle called it directly and that module's `write_image`
answers a caller who never touched a dialog. Here both loops are **inside** `run` — one
inline at `:102-140`, one in a `private` method — so ij1 has no such door and a caller who
has a path has no way in. `write_coordinates` and `write_selection_coordinates` below are
module-level functions **this port adds**: the transcription is line for line and what is
new is only that they can be called. The alternative was to leave 39 statements unreachable
and ungraded.

WHAT THE REFERENCE GRADES
=========================

`docs/wayfinder/xy-coordinates-reference.tsv` is 26 cases of the row driven whole under
`jjs`, with `Macro.setOptions` answering the chooser through its `path=` key and
`GenericDialog`'s macro arm answering the dialog — the file on disk in five columns that tile
it (length, md5, line count, first line, last line), plus the Log, the selection the row left
behind, and the sequence of `IJ.showProgress` calls. `tools/xy_coordinates_survey.py
--compare` diffs every cell. Findings in `docs/wayfinder/xy-coordinates-rows.md`
([#408](https://github.com/aseeber/PyFiji/issues/408)).

THE SAME CLICK WRITES TWO DIFFERENT FILES DEPENDING ON A PRIVATE STATIC FIELD
=============================================================================

`:26-28` is three statements and the fork is between the first two:

    String options = Macro.getOptions();                                       :26
    boolean legacyMacro = IJ.isMacro() && options!=null                        :27
        && options.contains("background=");
    if (roi!=null && roi.isArea() && !legacyMacro) {                           :28

`Macro.getOptions()` (`Macro.java:86-95`) is a question about the **thread's name**;
`IJ.isMacro()` (`IJ.java:440-442`) is `macroRunning || Interpreter.getInstance()!=null`, and
`macroRunning` is a private static only `IJ.run`, `IJ.open` and `IJ.newImage` write
(`IJ.java:69`, `:324-327`). So the two halves of `:27` ask different questions one line
apart, and with an area selection and a `background=` key the row writes a 98-line
tab-delimited dump of the **whole image** from a macro and a 21-line `ResultsTable` of the
**selection** from anything else. `legacy` and `notlegacy` in the reference are that pair —
same specimen, same rectangle, same options string, same path, 713 bytes against 153 — and
`docs/wayfinder/xy-coordinates-rows.md` §2 is the reading. It is #429's finding one class
over, arrived at from the opposite side: there the field had to be *set* for a no-window arm
to be taken, here it decides which of two files a user gets.

THE `y` COLUMN IS THE LOOP COUNTER ON BOTH ARMS, AND THE FLIP IS THE SCAN ORDER
===============================================================================

`:113` and `:118` are a double negation:

    int y = invertY?i:height-1-i;                                              :113
    ...  pw.println(x+"\\t"+(invertY?y:height-1-y)+"\\t"+zstr+v);                :118

`invertY` true gives `y = i` and prints `y`; false gives `y = height-1-i` and prints
`height-1-y`, which is `i` again. **The printed coordinate is `i` in both arms.** What the
checkbox moves is which image row is sampled at each printed coordinate — so the file for a
ticked box over an image equals the file for an unticked one over that image flipped, and
the column of coordinates is byte-identical either way.

It is not cosmetic, because one statement reads `y` itself rather than the printed value:
`:130`'s progress fraction, `(height-y)/height`. §4 of the rows doc is that, measured.
"""
from __future__ import annotations

import locale
import os
import pathlib

import numpy as np

from pyfiji.ij1 import generic_dialog, image_processor, macro
from pyfiji.ij1.float_processor import java_float
from pyfiji.ij1.ij import IJ, d2s
from pyfiji.ij1.image_plus import (COLOR_RGB, GRAY32, java_float_string,
                                   java_int_cast)
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.save_dialog import SaveDialog

#: The charset `new PrintWriter(OutputStream)` writes, which is the platform's default and
#: **not** UTF-8 — `Cp1252` on this desktop, recorded as `env.file.encoding`.
#: `ij1/results_table.py:226` reads it the same way and for the same reason. Every byte this
#: module writes is ASCII on every specimen in the reference, so the constant is here to be
#: right rather than because a cell needs it.
PLATFORM_CHARSET = locale.getpreferredencoding(False)

#: `java.awt.Color.darkGray`, `:59`'s third argument, as the RGB triple
#: `ij1/generic_dialog.py` carries a colour in — `ij1/distribution.py:355` spells the same
#: constant the same way. Never painted: the dialog this row builds is refused at layout
#: before a colour is read.
DARK_GRAY = (64, 64, 64)

#: The mechanism the row waits on, and **the second absence is described without spelling
#: the phrase that table keys on** — `ij1/compiler.py:423-426`'s rule, which is that a
#: sentence naming two mechanisms makes the row's queue position depend on the order of
#: `command_survey.MECHANISM_NAMES`' tuple. So the multi-line message label is here by
#: description and without its `ij.gui.` prefix, and the one name that matches is
#: `ij.io.SaveDialog`.
#:
#: **Which of the two is *the* mechanism is a ruling and not an observation**, because this
#: row's two doors stop in two different places: with an area selection the chooser at `:144`
#: is the first statement a click cannot do, and without one the message label at `:59` comes
#: thirty statements earlier. The chooser wins on three counts — it is the gap **neither**
#: door avoids, it already has twelve rows waiting on it (`writer` and `avi_writer`) where
#: the label has one (`Edit ▸ Options ▸ Compiler...`), and a queue that filed this row under
#: the label would understate the chooser and overstate a one-row mechanism.
#:
#: The cost of that ruling is stated rather than hidden: **landing the chooser alone does not
#: turn this row green.** The full-image door would still stop at `:59`. That is the property
#: `MECHANISM_NAMES`' own comment records for four other names, `ij.gui.MultiLineLabel`
#: included, and `docs/wayfinder/xy-coordinates-rows.md` §7 has both measurements.
#: **Rewritten by [#482](https://github.com/aseeber/PyFiji/issues/482), and the old sentence
#: predicted its own replacement in its last clause**: *"landing this chooser alone leaves a
#: click with no selection stopping thirty statements earlier"*. That is exactly what
#: happened. The chooser at `:86` and `:144` is built, `saveSelectionCoordinates` runs whole,
#: and the full-image door — the one a click with no selection takes — stops at
#: `addMessage:59` as predicted. So the row keeps a gap and the gap changed its name.
#:
#: ~~The **door** the queue counts is the one a click takes with the reference's specimen,
#: which carries a rectangle; that door runs now. The row is still `MENU_GAPS` because the
#: *other* door refuses, and a row is in the queue if any door of it is — which is the same
#: rule `analyzer.MENU_GAPS`' `Measure` entry states for one label at two paths.~~
#:
#: **[#507](https://github.com/aseeber/PyFiji/issues/507) overturned the last paragraph and
#: with it the whole of the ruling above.** *A row is in the queue if any door of it is* is
#: not the queue's rule; `report_mechanism_queue`'s published meaning is **one label here is
#: one label that runs the day that mechanism lands**, which
#: [#502](https://github.com/aseeber/PyFiji/issues/502) settled and used to retire an entry
#: of seven labels. Under that reading the label-widget door never qualified: a click with no
#: selection is not the arm `command-effects.tsv:366` was taken on, `GenericDialog.showDialog`
#: under macro options is `dispose(); return;` (`GenericDialog.java:1509-1512`), and
#: `generic_dialog.layout` — where #167 put the multi-line label's refusal — is below that
#: return. Landing the widget would move this row not at all, which the paragraph above
#: *says in as many words* two paragraphs earlier and then files the row on it anyway.
#:
#: So the queue counts the door the reference took, and #507 drove it: it runs to the end and
#: writes a file that is not Fiji's. The sentence below is that measurement. The one thing
#: the old ruling got right is still right — the full-image door really does stop at `:59`,
#: and a click with no selection really does get less than ij1 gives — and it is now a
#: **click**'s shortfall recorded in prose rather than a mechanism the queue is ranking.
#:
#: **And the shortfall this re-filing exposes is the sharper half.** Until now the
#: `MENU_GAPS` entry masked a selection door that *writes the wrong file silently*: #482
#: deleted this module's `_refuse` and nothing replaced it, so the only thing standing
#: between a click-with-a-selection and a wrong file on disk was the registry declining the
#: row for an unrelated reason. ADR 0018 §2 — *a row that under-performs silently is worse
#: than one that refuses* — is why the entry stays rather than the row being released, and it
#: is #502's own argument for keeping `Edit ▸ Options ▸ Roi Defaults...` refused.
#: **RETIRED BY [#516](https://github.com/aseeber/PyFiji/issues/516), which measured the
#: eleven bytes and found them to be the session the cell was taken in rather than this
#: port.** The sentence that stood here was
#:
#:     ResultsTable.saveAs (ResultsTable.java:1360-1393), which saveSelectionCoordinates:171
#:     writes this row's whole file through and PyFiji's does not reproduce byte for byte.
#:     ... Both sides write the heading line ... so the residue is eleven characters inside
#:     the 256 rows on each specimen, over value columns three and five digits wide.
#:
#: Three of those clauses were wrong and the fourth could not have been right, and the way
#: they failed is worth more than the row:
#:
#:   * **The digest was never compared.** `command-effects.tsv`'s `files=` term is
#:     `dfile` (`command_effects.js:695-705`), a **SHA-256 truncated to four bytes**
#:     (`:669`, `hex8` at `:670-677`). The test guarding the sentence compared a
#:     `zlib.crc32` against it, so its *"and the bytes still do not agree"* assertion was
#:     true of two different functions and could not have failed. One `hashlib.sha256`
#:     and the port's output is `44123408` and `0f014fd6` — **Fiji's own, byte for byte,
#:     on both specimens** — the moment the heading line is not written.
#:   * **ij1 wrote no heading line, and arithmetic alone says so.** The 16-bit specimen's
#:     256 rows are uniform (`"XX	YY	VVVVV"` + CRLF = 13 bytes), and 256 x 13 = 3328,
#:     which is the whole of what the cell records. There is no room in it for a heading.
#:   * **And a clean ij1 *does* write one**, so the port's heading is right too:
#:     `xy-coordinates-reference.tsv`'s six selection-door cases were driven under `jjs`
#:     with no Fiji and no preferences and every one records `first=X,Y,Value` (or
#:     `X,Y,Red,Green,Blue`) and `lines=21` against a 5x4 rectangle. The two readings are
#:     only compatible if the *session* differed, which is the finding.
#:   * **The session differed, and the sweep is what differed it.**
#:     `Edit > Options > Input/Output...` is row 133 of the 424 and this row is 365.
#:     `Options.java:162` is `Prefs.dontSaveHeaders = !gd.getNextBoolean()`, and
#:     `command_effects.js:505-512` records that **every checkbox of every dialog in that
#:     run read false** -- so that row set `dontSaveHeaders` true for the remaining 290.
#:     `reset()` cannot put it back: `restorePrefs()` restores `Prefs.ijPrefs` and
#:     `Prefs.java:578`'s loader for this bit is **commented out**, so it is not among the
#:     41 booleans even the `Prefs.loadOptions()` repair #174 proposed would re-derive.
#:
#: So the row runs, and what the cell grades is a Fiji whose preferences one of its own
#: earlier rows had moved. `docs/wayfinder/xy-coordinates-rows.md` section 8 is the whole
#: account; `tests/test_xy_coordinates.py` asserts the match in both directions.


#: **`_refuse` was deleted by #482 and its absence is the finding.** It existed so that the
#: class door and the row door could not drift, and after the chooser landed there is no
#: statement in this module that raises at all: the full-image door's gap is
#: `generic_dialog`'s, raised one module over at layout, and the row door's sentence named
#: the same thing so the two still agreed — by citation now rather than by a shared constant.
#:
#: ~~That is a weaker join and it is written down rather than papered over~~ — **and
#: [#507](https://github.com/aseeber/PyFiji/issues/507) is the join failing, which is the
#: strongest thing this paragraph could have said about itself.** The citation stopped being
#: true the moment the queue's rule was read properly: the row door's sentence now names
#: `ResultsTable.saveAs` and the class door raises nothing at all, because the door the
#: reference took **runs**. A join by citation cannot notice that; only driving the row can,
#: and driving it is what #507 did.
#:
#: `tests/test_xy_coordinates.py` asserts that a click with no selection raises from
#: `generic_dialog` — still true, and now recorded as a click's shortfall rather than as the
#: row's mechanism — and that `MENU_GAPS`' value names the mechanism the queue counts.


# `java_int_cast` — `(int)` of a `float`, `:126`: truncation toward zero, `0` for NaN,
# clamped at both ends.
#
# Python's `int()` truncates the same way and **raises** on NaN, which is the difference that
# matters here: `:126` is the arm every 8- and 16-bit image takes, and a *calibrated* one
# reaches it through `cTable`, where a calibration function is free to answer NaN or an
# infinity. No specimen in the reference is calibrated, so the three special cases are
# transcribed from JLS §5.1.3 rather than measured, and this comment is that admission.
#
# **THE BODY MOVED TO `image_plus.java_int_cast` IN
# [#390](https://github.com/aseeber/PyFiji/issues/390)**, which needed the same cast for
# `StackReducer.java:50` and would otherwise have imported it out of a *row's* module or
# written a fourth copy. The name is still this module's — it comes in at the head with the
# other `image_plus` names, `:292` and `:449` call it as a module global, and
# `tests/test_xy_coordinates.py:204`'s mutation fixture rebinds that global — so nothing
# about this row's reference moved.


def pixel_values(plane) -> np.ndarray:
    """`ip.getPixelValue(x, y)` over the whole plane, as `:115` reads it, in **float32**.

    The four overrides moved to `image_processor.pixel_values` with
    [#494](https://github.com/aseeber/PyFiji/issues/494), which would otherwise have written
    a fourth copy of them for `ij1/text_encoder.py`; this name stays because it is the seam
    `tests/test_xy_coordinates.py:204`'s mutation fixture rebinds, and a delegate keeps that
    rebinding pointed at this row.

    **The RGB arm is why `rgbdup` is in the reference.** `:116`'s background test runs on
    *this* number, so for an RGB image two different colours with the same brightness are
    both background — `(3,3,3)` and `(9,0,0)` are `1+1+1` and `3+0+0`, and the row writes
    neither.
    """
    return image_processor.pixel_values(plane)


def _text(*parts) -> str:
    """One `pw.println` argument, built by `+` the way Java builds it.

    Every operand of `:118`, `:124` and `:126` is already a `String` or an `int` except the
    `float` of the 32-bit arm, and `String.valueOf(float)` is `Float.toString` — so the one
    conversion that is not `str()` is the one this function exists to get right.
    `image_plus.java_float_string` is that conversion and its docstring has the three bit
    patterns Java 8 spells differently from the shortest round-trip.
    """
    return "".join(
        java_float_string(p) if isinstance(p, np.float32) else str(p) for p in parts)


def write_coordinates(imp, path, background, invert_y, suppress, process_stack,
                      *, line_separator: str | None = None) -> list[int]:
    """`:91-140`, the whole of the full-image writer, from the stream to `pw.close()`.

    **Not a method of anything in ij1**, and the module docstring says why: the loop is
    inline inside `run` under a chooser, so there is no door to it there and this is the
    door. Everything inside is line for line.

    `line_separator` is `PrintWriter.println`'s, which is the platform's — CRLF on this
    desktop and LF on a Linux ij1, and there is no way to ask ij1 for the other one. The
    keyword exists so the reference assertion is a statement about ij1 rather than about
    `os.linesep`, which is `ij1/results_table.py:1170-1177`'s arrangement and its reason.

    Returns the per-slice pixel counts — what `count` holds each time `:135` reads it, before
    `:136` clears it. Returned rather than discarded so a test can assert the figures the Log
    lines carry without parsing the Log.
    """
    separator = os.linesep if line_separator is None else line_separator
    width = imp.width                                              # :33
    height = imp.height                                            # :34
    rgb = imp.bit_depth() == 24                                    # :37
    slices = imp.stack_size()                                      # :48
    if not process_stack:                                          # :84
        slices = 1
    IJ.show_status("Saving coordinates...")                        # :102
    count = 0                                                      # :103
    image_type = imp.image_type                                    # :106
    nan_background = background != background                      # :108
    out: list[str] = []
    counts: list[int] = []
    for z in range(slices):                                        # :109
        # `:110` is `stack.getProcessor(z+1)`, which differs from `imp.getProcessor()` only
        # in where the calibration table comes from — the stack's field rather than the
        # image's calibration (`ImageStack.java:331-332`). Nothing in the reference is
        # calibrated, so the two are the same processor here, and `processor()` is the one
        # that carries a `cTable` at all in this package.
        plane = imp.processor(z=z + 1) if slices > 1 else imp.processor()   # :110, :32
        zstr = f"{z}\t" if slices > 1 else ""                      # :111
        values = pixel_values(plane)
        for i in range(height):                                    # :112
            y = i if invert_y else height - 1 - i                  # :113
            printed = y if invert_y else height - 1 - y            # :118, :124, :126
            for x in range(width):                                 # :114
                v = values[y, x]                                   # :115
                if float(v) != background and not (nan_background and v != v):    # :116
                    if image_type == GRAY32:                       # :117
                        out.append(_text(x, "\t", printed, "\t", zstr, v))        # :118
                    elif rgb:                                      # :119
                        c = int(plane.pixels[y, x])                # :120
                        r = (c & 0xFF0000) >> 16                   # :121
                        g = (c & 0xFF00) >> 8                      # :122
                        b = c & 0xFF                               # :123
                        out.append(_text(x, "\t", printed, "\t", zstr,            # :124
                                         r, "\t", g, "\t", b))
                    else:
                        out.append(_text(x, "\t", printed, "\t", zstr,            # :126
                                         java_int_cast(float(v))))
                    count += 1                                     # :127
            if slices == 1 and y % 10 == 0:                        # :130
                IJ.show_progress((height - y) / height)
        if slices > 1:                                             # :132
            IJ.show_progress_index(z + 1, slices)
        img = f"-{z + 1}" if slices > 1 else ""                    # :133
        if not suppress:                                           # :134-135
            IJ.log(f"{imp.title}{img}: {count} pixels "
                   f"({d2s(count * 100.0 / (width * height))}%)\n")
        counts.append(count)
        count = 0                                                  # :136
    IJ.show_progress(1.0)                                          # :138
    IJ.show_status("")                                             # :139
    _write_bytes(path, "".join(line + separator for line in out))  # :140
    return counts


def _write_bytes(path, payload: str) -> None:
    """`new PrintWriter(new BufferedOutputStream(new FileOutputStream(path)))`, `:93-95`, and
    the `pw.close()` at `:140` that is the only flush it gets.

    Binary, never `open(..., "w")`: Python's universal-newline translation would rewrite the
    separator the caller has just chosen deliberately. `ij1/results_table.py:1207-1208` is
    the same write and the repo's only other text one.
    """
    pathlib.Path(str(path)).write_bytes(payload.encode(PLATFORM_CHARSET, errors="replace"))


def write_selection_coordinates(imp, path, *, line_separator: str | None = None):
    """`saveSelectionCoordinates`'s body below the chooser, `:149-171`.

    The `ResultsTable` door. Five differences from `write_coordinates`, and every one of them
    is a difference in the file a user gets rather than in how it is computed:

      * the `y` column is the **image's** `y` (`:160`), never flipped — the checkbox that
        flips the other writer is on a dialog this door never shows;
      * there is a header row, `X,Y,Value` or `X,Y,Red,Green,Blue`;
      * the delimiter is `,` or a tab depending on whether the path ends `.csv`
        (`ResultsTable.java:1369-1370`), and the chooser above offers `.csv` here where the
        other offers `.txt`;
      * the value is a `double` through `ResultsTable`'s own formatting, not
        `Float.toString`;
      * nothing is logged and no progress is shown.

    `Roi.getMask()` is `null` for a plain rectangle (`Roi.java:2226`), so `:157`'s
    `mask==null ||` is the rectangle arm rather than a guard —
    `ij1/image_processor.py:3051-3095` answers `None` for exactly the same shapes.

    **No bounds test, and that is ij1's.** `:167` reads `r.x+x, r.y+y` with nothing between
    it and the array; a selection dragged past the edge is clamped by `Roi` itself long
    before this, so the residue is a roi built by a script. `getPixelValue` answers 0 outside
    on both sides, so the two agree there as well.
    """
    roi = imp.roi                                                  # :149
    plane = imp.processor()                                        # :150
    mask = image_processor.roi_mask(plane, roi)                    # :151
    x0, y0, w, h = roi.bounds_rect()                               # :152
    rt = ResultsTable()                                            # :153
    rgb = imp.bit_depth() == 24                                    # :154
    values = pixel_values(plane)
    for y in range(h):                                             # :155
        for x in range(w):                                         # :156
            if mask is None or mask[y, x] != 0:                    # :157
                rt.increment_counter()                             # :158
                rt.add_value("X", x0 + x)                          # :159
                rt.add_value("Y", y0 + y)                          # :160
                if rgb:                                            # :161
                    c = int(plane.pixels[y0 + y, x0 + x])          # :162
                    rt.add_value("Red", (c & 0xFF0000) >> 16)      # :163
                    rt.add_value("Green", (c & 0xFF00) >> 8)       # :164
                    rt.add_value("Blue", c & 0xFF)                 # :165
                else:                                              # :167
                    rt.add_value("Value", float(values[y0 + y, x0 + x]))
    save(rt, path, line_separator=line_separator)                  # :171
    return rt


def save(rt: ResultsTable, path, *, line_separator: str | None = None) -> bool:
    """`ResultsTable.save(String)`, `ResultsTable.java:1341-1350` — the wrapper `:171` calls.

    `ij1/results_table.py` has `save_as` and not this; the three statements that separate
    them are the `try`, the restoration of the tab delimiter and the `IJ.error`, and the
    third is what a caller can tell them apart by. Hosted here rather than added to
    `results_table` because `:171` is its only reader in the 1.54p tree, which is
    `ij1/file_saver.py:117`'s rule for a one-reader member.
    """
    try:
        rt.save_as(path, line_separator=line_separator)             # :1343
        return True
    except OSError as e:                                            # :1345
        rt.delimiter = "\t"                                         # :1346
        IJ.error("Save As>Results", f"Error saving results:\n   {e}")   # :1347
        return False


def takes_selection_door(imp) -> bool:
    """`:25-28`'s predicate — which of the two writers this click reaches.

    Lifted out of `run` because it is the row's headline finding and because
    `tools/xy_coordinates_survey.py` grades the fork itself: a survey that hard-coded the
    door per case would be asserting its own table rather than this predicate, and the
    `legacy`/`notlegacy` pair is exactly the pair a hard-coded table cannot tell apart.

    Both halves of `:27` are questions about *this* thread and they are not the same
    question. `macro.get_options()` is the thread's name; `IJ.is_macro()` is a flag only
    `IJ.run`, `IJ.open` and `IJ.newImage` set. So a `background=` key alone does not take the
    legacy arm — the flag has to be up as well.
    """
    roi = imp.roi                                                  # :25
    options = macro.get_options()                                  # :26
    legacy_macro = (IJ.is_macro() and options is not None          # :27
                    and "background=" in options)
    return roi is not None and roi.is_area() and not legacy_macro   # :28


def read_dialog(imp):
    """`:32-84` — everything between the fork and the chooser, as the four values it yields.

    Lifted out of `run` for the reason the module docstring gives about the writers: the
    chooser is at `:86` and a caller who has a path still has to get the dialog's answers,
    which only these statements produce. `run` calls it in place, so the statement order a
    reader follows is unchanged.

    Returns `(background, invert_y, suppress, process_stack)`. **It also deletes the
    selection** (`:46`), because that is where ij1 does it — before the dialog rather than
    after it, which is §5 of the rows doc.
    """
    plane = imp.processor()                                        # :32
    background = float(pixel_values(plane)[0, 0])                  # :35
    rgb = imp.bit_depth() == 24                                    # :37
    if rgb:                                                        # :38-45
        c = int(plane.pixels[0, 0])                                # :39
        r = (c & 0xFF0000) >> 16                                   # :40
        g = (c & 0xFF00) >> 8                                      # :41
        b = c & 0xFF                                               # :42
        # `bg` is assigned at `:36`, `:43` and `:44` and **read nowhere** — the three lines
        # that build the RGB background sentence, and the ` \n` the grey arm gives it, are a
        # dead local, the shape `calibration_bar.histogram` has one submenu over (#354).
        # Kept, and kept dead, because the arithmetic above it is not: `:39-42` is the same
        # unpacking `:120-123` writes out.
        _bg = f" \n    Background value: {r},{g},{b}\n"            # :43-44
    else:
        _bg = " \n"                                                # :36
    del _bg
    imp.delete_roi()                                               # :46
    slices = imp.stack_size()                                      # :48
    msg = (                                                        # :49-55
        "This plugin writes to a text file the XY coordinates and\n"
        "pixel value of all non-background pixels. Backround\n"
        "defaults to be the value of the pixel in the upper\n"
        "left corner of the image.\n \n"
        "If there is a selection, this dialog is skipped and the\n"
        "coordinates and values of pixels in the selection are saved.\n")
    gd = generic_dialog.GenericDialog("Save XY Coordinates")       # :57
    gd.set_insets(0, 20, 0)                                        # :58
    gd.add_message(msg, None, DARK_GRAY)                           # :59
    digits = 0 if java_int_cast(background) == background else 4   # :60
    if not rgb:                                                    # :61
        gd.set_insets(5, 35, 3)                                    # :62
        gd.add_numeric_field("Background value:", background, digits)   # :63
    gd.set_insets(10, 35, 0)                                       # :65
    gd.add_checkbox("Invert y coordinates off (0 at top of image)",  # :66
                    XYCoordinates.invert_y)
    gd.set_insets(0, 35, 0)                                        # :67
    gd.add_checkbox("Suppress Log output", XYCoordinates.suppress)   # :68
    if slices > 1:                                                 # :69
        gd.set_insets(0, 35, 0)                                    # :70
        gd.add_checkbox(f"Process all {slices} images",            # :71
                        XYCoordinates.process_stack)
    gd.show_dialog()                                               # :73
    if gd.was_canceled:                                            # :74
        return None                                                # :75
    if not rgb:                                                    # :76
        background = gd.get_next_number()                          # :77
    XYCoordinates.invert_y = gd.get_next_boolean()                 # :78
    XYCoordinates.suppress = gd.get_next_boolean()                 # :79
    if slices > 1:                                                 # :80
        XYCoordinates.process_stack = gd.get_next_boolean()        # :81
    else:
        XYCoordinates.process_stack = False                        # :83
    return (background, XYCoordinates.invert_y, XYCoordinates.suppress,
            XYCoordinates.process_stack)


class XYCoordinates:
    """XYCoordinates, XYCoordinates.java:17-174. `run(arg)` is the menu entry point."""

    #: `:19-21`, three private statics. They are the dialog's remembered state and they are
    #: **class** attributes rather than instance ones because that is what `static` is: a
    #: second click reads what the first click left. Under macro options none of the three is
    #: an input — `GenericDialog.getNextBoolean` throws the widget's default away and answers
    #: the *presence* of the key (`GenericDialog.java:1340-1354`, and `tools/macro_fork.py`
    #: has the reading) — which is why the reference drives every combination without
    #: resetting them between cases.
    process_stack = False                                          # :19
    invert_y = False                                               # :20
    suppress = False                                               # :21

    def run(self, arg):
        """`run(String)`, `:23-141`, down to the chooser at `:86`.

        The statements above it are all here, because the fork they compute is the row's
        headline finding and because two of them are observable before the refusal.

        **`:46`'s `deleteRoi` runs before `gd.showDialog()` at `:73`**, so a click that opens
        this dialog on a line or point selection and then presses Cancel has still lost the
        selection: `:74-75` returns without putting it back, and nothing else in the class
        remembers it. `ij.plugin.Grid` is the counter-example in the same submenu — it keeps
        `gridOnEntry` for exactly this and restores it on cancel. Measured here as far as a
        macro can take it: the reference's `line` case leaves `roi.after` null where every
        selection-door case leaves its rectangle in place.
        """
        imp = IJ.get_image()                                       # :24
        if takes_selection_door(imp):                              # :25-28
            return self.save_selection_coordinates(imp)            # :29-30
        answers = read_dialog(imp)                                 # :32-84
        if answers is None:                                        # :74
            return None                                            # :75
        background, invert_y, suppress, process_stack = answers
        sd = SaveDialog("Save Coordinates as Text...", imp.title, ".txt")   # :86
        name = sd.get_file_name()                                  # :87
        if name is None:                                           # :88
            return None                                            # :89
        directory = sd.get_directory()                             # :90
        write_coordinates(imp, directory + name, background, invert_y,      # :91-136
                          suppress, process_stack)
        return None

    def save_selection_coordinates(self, imp):
        """`saveSelectionCoordinates(ImagePlus)`, `:143-172` — **whole**, since #482.

        The chooser is the method's **first** statement, so unlike the other door there is
        nothing above it to transcribe and `write_selection_coordinates` is everything below.

        **`.csv` and not `.txt`** (`:144` against `:86`), which is the one argument the two
        doors of this row disagree about and the reason a click with a selection writes a
        differently-named file from a click without one. The extension reaches
        `SaveDialog.setExtension` only on the GUI arm; under a macro's `path=` both doors
        return whatever was asked for, which is why the reference's two cases differ by
        content and not by name.
        """
        sd = SaveDialog("Save Coordinates as Text...", imp.title, ".csv")   # :144
        name = sd.get_file_name()                                  # :145
        if name is None:                                           # :146
            return None                                            # :147
        directory = sd.get_directory()                             # :148
        write_selection_coordinates(imp, directory + name)         # :149-172
        return None


# ---------------------------------------------------------------------------

#: `Analyze ▸ Tools ▸ Save XY Coordinates...`, and it **is** an `IJ_Props.txt` row:
#: `src/pyfiji/ij1/IJ_Props.txt:358` is
#: `tools01="Save XY Coordinates...",ij.plugin.XYCoordinates`, so the label reaches the menu
#: through the props table `menus.py` already reads and this file adds no item to it.
#:
#: **`MENU_ROWS` and an empty `MENU_GAPS` as of
#: [#516](https://github.com/aseeber/PyFiji/issues/516)**, which is the reverse of what this
#: paragraph said for eight tickets. The row **runs**, on the arm every cell of every
#: reference in this tree was taken on, and it writes Fiji's own bytes — see the retired
#: sentence above for the measurement and for why the eleven bytes were the sweep's session
#: rather than this port's rendering.
#:
#: **One label, so no `BUILT_LABELS`** (`executer.ROW_DECLARATIONS`: the declaration is owed
#: by a module whose `MENU_ROWS` holds more than one).
#:
#: **What still cannot be clicked is the other door, and it is not this row's mechanism.**
#: `XYCoordinates.java:59`'s seven-line `addMessage` builds an `ij.gui.MultiLineLabel`, which
#: `ij1/generic_dialog.layout` refuses — so a click with **no** selection stops there. A
#: click *with* one never reaches that dialog (`:28` sends it to the other door), and every
#: committed cell and all 26 reference cases carry a selection or a macro's options, both of
#: which return above layout. [#507](https://github.com/aseeber/PyFiji/issues/507) is the
#: ruling that a row is read on the arm it was measured on, and
#: `tests/test_xy_coordinates.py` asserts the clicked door still raises.
MENU_ROWS = {
    "Save XY Coordinates...": "",                                  # IJ_Props.txt tools01
}

MENU_COMMAND = XYCoordinates

#: Empty, and declared rather than deleted: `executer.register_menu_rows` reads it with
#: `getattr(..., None) or {}` either way, and a module that spells it is a module whose
#: queue position is a statement rather than an absence.
MENU_GAPS: dict[str, str] = {}
