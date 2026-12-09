"""TRANSCRIPTION — ij/plugin/filter/XYWriter.java, and `File ▸ Save As ▸ XY Coordinates...`.

Sixty-five lines, one menu row, one method that does the work, and **one fork** — and the
fork is a question two of ij1's eleven selection classes answer with a literal rather than
with the field it names.

| ij1 | here |
| --- | --- |
| `setup(String,ImagePlus)` `:19-22` | `XYWriter.setup` |
| `run(ImageProcessor)` `:24-26` | `XYWriter.run` |
| `saveXYCoordinates(ImagePlus)` `:28-63`, down to the chooser at `:32` | `XYWriter.save_xy_coordinates` |
| `:46-62`, the whole writer below the chooser | `write_xy_coordinates` |
| `roi.subPixelResolution()` at `:48` | `roi.Roi.sub_pixel_resolution` |
| `roi.getFloatPolygon()` / `getPolygon()` at `:49`, `:53` | `roi.Roi.float_polygon` / `roi.Roi.polygon` |

WHERE THE ROW STOPS, AND WHY IT IS THE CHOOSER
==============================================

`:32`'s `new SaveDialog("Save Coordinates as Text...", imp.getTitle(), ".txt")` is the
**second** statement of `saveXYCoordinates` and the first a click cannot do, so this row is
`NeedsMechanism` naming `ij.io.SaveDialog` — the entry `ij1/writer.py`'s eleven
([#449](https://github.com/aseeber/PyFiji/issues/449)), `ij1/avi_writer.py`'s one
([#410](https://github.com/aseeber/PyFiji/issues/410)), `Analyze ▸ Tools ▸ Save XY
Coordinates...` ([#408](https://github.com/aseeber/PyFiji/issues/408)), `File ▸ Save` and
`Plugins ▸ Install...` are already on. **Sixteen labels with this one, thirteen of them
`File ▸ Save As`** — both figures read off `command_survey.live_refusals()` by
`tests/test_xy_writer.py` rather than written down here, because the ordinals in that queue's
own comments count two different things and a third recital would pick one by accident.

**The chooser is the whole of what this row waits on**, which is the difference from #408's
row one submenu over: that one has a `GenericDialog` with a multi-line message label standing
*in front of* the chooser on one of its two doors, and this class builds no dialog of any kind
and asks the user nothing but a filename. Everything above `:32` is one `getRoi()` and one
null check; everything below it is `write_xy_coordinates`.

WHAT THE REFERENCE GRADES
=========================

`docs/wayfinder/xy-writer-reference.tsv` is 24 cases of the row driven whole under `jjs`, with
`Macro.setOptions` answering the chooser through its `path=` key — the file on disk in six
columns that tile it (length, md5, line count, first line, last line and the whole body), plus
the two predicates the class forks on. `tools/xy_writer_survey.py --compare` diffs every cell.
Findings in `docs/wayfinder/xy-writer-rows.md`
([#450](https://github.com/aseeber/PyFiji/issues/450)).

THE FORK IS NOT ABOUT PRECISION, IT IS ABOUT WHICH CLASS DREW THE SELECTION
===========================================================================

`:48-54` is the whole of this class's branching:

    if (roi.subPixelResolution()) {                                            :48
        FloatPolygon p = roi.getFloatPolygon();                                :49
        for (i)  pw.print(IJ.d2s(p.xpoints[i]*cal.pixelWidth,4) + "\\t" + …);   :50-51
    } else {
        Polygon p = roi.getPolygon();                                          :53
        boolean scaled = cal.scaled();                                         :54
        …

`subPixelResolution()` is `return subPixel` in `Roi.java:2367-2369` and the literal `return
true` in `Line.java:654-657` and `PointRoi.java:614-617`. A `Line`'s constructors never write
the field — the double form opens `super((int)(ox1+0.5),(int)(oy1+0.5),0,0)`, the *integer*
`Roi` constructor — so **every line and every point takes the float arm whatever the user
drew**, and the float arm has no `cal.scaled()` test in it at all.

Two consequences, and both are files:

* `line` and `rect` in the reference are the same uncalibrated image; the rectangle writes
  `1\\t1` at 22 bytes and the line writes `1.0000\\t1.0000` at 31. The four decimals are not a
  precision the coordinates need — `Line(1,1,12,9)` is whole pixels — they are the arm.
* `rect` and `rectint` are the **same four corners**, `3,2`, `10,2`, `10,7`, `3,7`, built by
  `new Roi(3,2,7,5)` and `new Roi(3.0,2.0,7.0,5.0)`. 22 bytes against 62. Nothing on screen
  distinguishes the two selections and nothing in the file is the same.

AND THE SCALED ARM IS NOT THE FLOAT ARM WITH A MULTIPLIER
=========================================================

`:54`'s `cal.scaled()` is `Calibration.java:92-94`, which tests the three pixel sizes **and
the unit string**. So an image whose unit was set to `mm` with both multipliers left at 1.0 is
`scaled()`, the integer arm multiplies every coordinate by exactly one, and `IJ.d2s(x*1.0,4)`
writes the plain-integer file with four zeros glued to each number. `unitrect` in the
reference is that file and its md5 is **`rectint`'s** — a sub-pixel rectangle on an
uncalibrated image and an integer rectangle on a unit-only one are byte for byte the same 62
bytes, by two routes that share no statement.

`unitline` is the control for it: the float arm had already multiplied by `pixelWidth`, so the
unit-only calibration moves every area row in the table and leaves the line rows exactly where
they were — `unitline`'s md5 is `line`'s.
"""
from __future__ import annotations

import locale
import os
import pathlib

from pyfiji.ij1 import plugin_filter
from pyfiji.ij1.float_processor import java_float
from pyfiji.ij1.ij import d2s
from pyfiji.ij1.save_dialog import SaveDialog

#: The charset `new PrintWriter(OutputStream)` writes, which is the platform's default and
#: **not** UTF-8 — `Cp1252` on this desktop, recorded as `env.file.encoding`.
#: `ij1/xy_coordinates.py:120` reads it the same way and for the same reason; every byte this
#: module writes is ASCII on every case in the reference, so the constant is here to be right
#: rather than because a cell needs it.
PLATFORM_CHARSET = locale.getpreferredencoding(False)

#: `XYWriter.setup`'s return value, `DOES_ALL+ROI_REQUIRED+NO_CHANGES` (`:21`).
#:
#: **`ROI_REQUIRED` is why `:30-31` is unreachable from the menu.** `PlugInFilterRunner`
#: refuses the row with *"This command requires a selection"* before `run` is called, so the
#: `IllegalArgumentException` below is reachable only by a caller holding the `ImagePlus` —
#: which is what the reference's `noroi` case is, and it is the one case in the table ij1
#: answers by raising.
SETUP_FLAGS = (plugin_filter.DOES_ALL + plugin_filter.ROI_REQUIRED
               + plugin_filter.NO_CHANGES)

#: The mechanism the row waits on. One sentence, spelled once, so the class door and the row
#: door cannot drift — `avi_writer.NOT_TRANSCRIBED_SENTENCE`'s contract.
#:
#: `ij.io.SaveDialog` is first because that is what `command_survey.MECHANISM_NAMES` matches
#: on, and a sentence that buried it would drop the row out of the mechanism queue silently.
#: Unlike `xy_coordinates.NOT_TRANSCRIBED_SENTENCE`, there is no second mechanism to describe
#: after it: this class builds no dialog.
#: **Deleted by [#482](https://github.com/aseeber/PyFiji/issues/482), with `_refuse` under
#: it.** It read *"ij.io.SaveDialog, which XYWriter.saveXYCoordinates:32 opens as
#: SaveDialog("Save Coordinates as Text...", imp.getTitle(), ".txt") as the second statement
#: of the method and the first a click cannot do -- the only gap this row has"*. The chooser
#: is built and the clause held: `:32` now returns a path and `:33-63` runs under it.
#:
#: `roi_writer.py` carries the same paragraph for the same reason. A refusal sentence naming
#: exactly one thing is a prediction, and two of them came true in one commit.


def sub_pixel_resolution(roi) -> bool:
    """`:48`'s predicate, which is `roi.Roi.sub_pixel_resolution` and nothing of this module's.

    Re-exported under this name for one reason: it is **the** statement of this row, and a
    survey that reached past the module for it would be asserting `roi.py` rather than
    asserting what this class asks. `tools/xy_writer_survey.py` calls it here, so a change to
    which method the fork reads shows up as a moved reference cell rather than as nothing.
    """
    return roi.sub_pixel_resolution()                               # :48


def write_xy_coordinates(imp, path, *, line_separator: str | None = None) -> list[str]:
    """`:37-62`, the whole of the writer, from the stream to `pw.close()`.

    **Not a method of anything in ij1**, and the module docstring says why: the loop is inline
    inside `saveXYCoordinates` under a chooser, so there is no door to it there and this is
    the door. `xy_coordinates.write_coordinates` is the same move one submenu over and its
    docstring is the precedent. Everything inside is line for line.

    `line_separator` is `System.getProperty("line.separator")` at `:47` — the platform's, CRLF
    on this desktop and LF on a Linux ij1, and there is no way to ask ij1 for the other one.
    The keyword exists so the reference assertion is a statement about the JVM the reference
    was taken on rather than about `os.linesep`, which is `ij1/results_table.py:1170-1177`'s
    arrangement and its reason.

    Returns the lines it wrote, without the separator. Returned rather than discarded so a
    test can assert the coordinates without re-reading the file it just wrote.

    **`:29-31` is repeated at the head and that is deliberate.** ij1 reads the selection once
    at `:29`, raises at `:30-31` and then uses that same local at `:49` and `:53`; a door cut
    below the chooser has to read it again, and a door that read it *without* the check would
    answer `None.float_polygon()` where ij1 answers `IllegalArgumentException("ROI required")`.
    So the two statements above the chooser appear in both halves — once in
    `XYWriter.save_xy_coordinates`, which is the row's path, and once here, which is the
    caller's — and the reference's `noroi` case grades this one.

    **The coordinates are narrowed to float32 before they are scaled.** `FloatPolygon` holds
    `float`s and `:51` widens each one to a `double` for the multiplication, so a value that
    is not exactly representable in 32 bits — every point of an ellipse flattening, for
    instance — is the *float* and not the double a Python computation would carry. `java_float`
    is that narrowing; the int arm needs none.
    """
    separator = _line_separator(line_separator)
    roi = imp.roi                                                  # (the caller's, :29)
    if roi is None:                                                # :30-31
        raise ValueError("ROI required")
    cal = imp.calibration                                          # :46
    out: list[str] = []
    if sub_pixel_resolution(roi):                                  # :48
        xs, ys = roi.float_polygon()                               # :49
        for x, y in zip(xs, ys, strict=False):                                   # :50
            out.append(d2s(float(java_float(x)) * cal.pixel_width, 4) + "\t"    # :51
                       + d2s(float(java_float(y)) * cal.pixel_height, 4))
    else:
        xs, ys = roi.polygon()                                     # :53
        scaled = cal.scaled()                                      # :54
        for x, y in zip(xs, ys, strict=False):                                   # :55
            if scaled:                                             # :56
                out.append(d2s(x * cal.pixel_width, 4) + "\t"      # :57
                           + d2s(y * cal.pixel_height, 4))
            else:
                out.append(f"{x}\t{y}")                            # :59
    _write_bytes(path, "".join(line + separator for line in out))  # :62
    return out


def _line_separator(value: str | None) -> str:
    """`:47`'s `System.getProperty("line.separator")`, or the caller's override.

    A function rather than a default argument because `os.linesep` read at **import** time is
    a different claim from `os.linesep` read at call time — a default is evaluated once when
    the module is loaded, and ij1 asks the system property on every call.
    """
    return os.linesep if value is None else value


def _write_bytes(path, payload: str) -> None:
    """`new PrintWriter(new BufferedOutputStream(new FileOutputStream(path)))`, `:39`, and the
    `pw.close()` at `:62` that is the only flush it gets.

    Binary, never `open(..., "w")`: Python's universal-newline translation would rewrite the
    separator the caller has just chosen deliberately. `ij1/xy_coordinates.py:308-316` is the
    same write and says the same thing.

    **`:41-44`'s `catch (IOException)` is not here, and that is ij1's shape rather than an
    omission.** The `try` wraps the three stream constructors alone, so a failure to *open*
    the file is an `IJ.error` and a `return`; a failure to *write* one — the disk filling
    between `:51` and `:62` — is outside the block and propagates out of a `void` method. This
    function is the second half, so it raises, and the first half is above the chooser PyFiji
    does not have.
    """
    pathlib.Path(str(path)).write_bytes(payload.encode(PLATFORM_CHARSET, errors="replace"))


class XYWriter:
    """XYWriter, XYWriter.java:16-65 — `setup` then `run(ip)`, a `PlugInFilter`."""

    def __init__(self):
        self.imp = None

    def setup(self, arg, imp):
        """XYWriter.setup, `:19-22` — stores the image and returns the flags."""
        self.imp = imp                                             # :20
        return SETUP_FLAGS                                         # :21

    def run(self, plane=None, *, roi=None, mask=None, snapshot=None):
        """XYWriter.run, `:24-26` — one statement, and the processor is ignored.

        Ignored exactly as ij1 ignores its `ip`: `NO_CHANGES` is why the runner hands this
        filter a processor it will not touch, and the whole of the work is on `imp`. The
        keyword arguments are `PlugInFilterRunner._call`'s contract and not ij1's; see
        `writer.Writer.run` for what a missing one costs.
        """
        self.save_xy_coordinates(self.imp)                         # :25
        return None

    def save_xy_coordinates(self, imp):
        """`saveXYCoordinates(ImagePlus)`, `:28-63` — **whole**, since #482 built `:32`.

        Two statements above the chooser and both are here. The null check raises before the
        chooser is reached, so a caller with no selection gets ij1's own
        `IllegalArgumentException` rather than a dialog.

        **`:34-35` is the cancel** — a bare `return` with the file never opened — and `:36`
        reads the directory only after it. Below that is `write_xy_coordinates`, which is
        `:37-63` with its `PrintWriter` failure arm; the `IJ.error("XYWriter", …)` at `:42`
        belongs to the open and is reached through that function's own `OSError` arm.
        """
        roi = imp.roi                                              # :29
        if roi is None:                                            # :30-31
            raise ValueError("ROI required")
        sd = SaveDialog("Save Coordinates as Text...", imp.title, ".txt")   # :32
        name = sd.get_file_name()                                  # :33
        if name is None:                                           # :34
            return None                                            # :35
        directory = sd.get_directory()                             # :36
        write_xy_coordinates(imp, directory + name)                # :37-63
        return None


# ---------------------------------------------------------------------------

#: `File ▸ Save As ▸ XY Coordinates...`, and it **is** an `IJ_Props.txt` row:
#: `src/pyfiji/ij1/IJ_Props.txt:64` is `save15="XY Coordinates...",ij.plugin.filter.XYWriter`,
#: so the label reaches the menu through the props table `menus.py` already reads and this
#: file adds no item to it.
#:
#: **`MENU_ROWS` and no `MENU_GAPS` since #482**: the chooser at `:32` was the only gap this
#: row had. `write_xy_coordinates` keeps its own door, because that is where the reference
#: grades it and a door below the chooser is not a door the chooser closed.
MENU_ROWS = {
    "XY Coordinates...": "",                                       # IJ_Props.txt save15
}

MENU_COMMAND = XYWriter

#: The one row, because it is built.
BUILT_LABELS = tuple(MENU_ROWS)
