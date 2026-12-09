"""TRANSCRIPTION — ij/io/TextEncoder.java, the whole class, 59 lines.

`File ▸ Save As ▸ Text Image...` is `ij.plugin.filter.Writer` at the argument `text` ->
`FileSaver.saveAsText()` -> the chooser [#482](https://github.com/aseeber/PyFiji/issues/482)
built -> `saveAsText(path)`, which constructs one of these and calls `write`
(`FileSaver.java:593-597`). Findings: `docs/wayfinder/plain-writers-rows.md`
([#494](https://github.com/aseeber/PyFiji/issues/494)). The smallest of the six plain-bytes
writers, and the only one whose output is text.

THE DELIMITER IS DECIDED BY THE FILENAME AND THE DEFAULT NAME IS `.csv`
======================================================================
The field is a tab (`:13`) and `setDelimiter` is called from exactly one place::

    if (path.endsWith(".csv")||path.endsWith(".CSV"))
        file.setDelimiter(",");                                  # FileSaver.java:594-595

and the chooser one statement above it offers `.csv` (`:577`). So the row named *Text
Image...*, whose method is named for tab-delimited text, writes **commas** unless the user
renames the file — and the test is `endsWith`, case-sensitive in exactly two spellings, so
`out.Csv` gets tabs.

`intData` IS NOT A TYPE TEST, IT IS A TYPE TEST **AND** A CALIBRATION TEST
=========================================================================
`:30` is::

    boolean intData = !calibrated && ((ip instanceof ByteProcessor) || (ip instanceof ShortProcessor));

so a density-calibrated 8-bit image goes through `IJ.d2s` and an uncalibrated one prints
`(int)value` — and `(int)` is a *cast*, not a rounding, which is why the precision argument
is inert on that arm. `docs/wayfinder/plain-writers-reference.tsv`'s `txtcsv_g16_p0` and
`txtcsv_g16` are the same 206 bytes at precision 0 and 3 for that reason, and `txtcsv_g16lin`
is 358 because one straight-line calibration moved every sample onto the other arm.

**`COLOR_256` is a `ByteProcessor` too.** ij1 has no separate 8-bit-colour processor class —
an indexed image is a `ByteProcessor` with an `IndexColorModel` — so the `instanceof` catches
it and `image_type` here has to name three constants where ij1 names two classes.

THE CALIBRATION TABLE IS INSTALLED ON THE PROCESSOR AND NOT READ FROM THE CALIBRATION
====================================================================================
`:26-29` sets `ip.setCalibrationTable(cal.getCTable())` or clears it, and then every read is
`ip.getPixelValue`, which consults that table. Transcribed as a new `Plane` with `c_table`
replaced, because `Plane` is frozen — and the difference is visible: ij1 **mutates the
processor the image is still holding**, so a calibrated `Text Image...` leaves the table
installed afterwards where this leaves the image untouched. Named rather than reproduced: the
table ij1 installs is the one `ImagePlus.getProcessor` would have installed anyway
(`ImagePlus.java:1988-1991`), so no later reader can tell, and reproducing it would mean a
writer that mutates its argument.

THE PROGRESS IS PER `height/20` ROWS AND THE STATUS LINE IS COMMENTED OUT
========================================================================
`:33-34`'s `inc = height/20` with a floor of 1 makes the bar move at most twenty-one times,
and `:35` and `:52`'s `IJ.showStatus` are commented out in ij1's own source — so this class
writes to the status bar never and to the progress bar once per `inc` rows plus a final
`1.0`. Both are transcribed; the two commented lines are not, and are named here instead.
"""
from __future__ import annotations

import dataclasses
import os

import numpy as np

from pyfiji.ij1 import image_processor
from pyfiji.ij1.ij import IJ, d2s
from pyfiji.ij1.image_plus import COLOR_256, GRAY8, GRAY16

#: `TextEncoder.java:13` — the field's initialiser, and the value every caller but
#: `FileSaver.saveAsText`'s `.csv` test leaves alone.
DEFAULT_DELIMITER = "\t"

#: `:30`'s `(ip instanceof ByteProcessor) || (ip instanceof ShortProcessor)`. Three constants
#: for two classes — see the module docstring on `COLOR_256`.
_INT_TYPES = (GRAY8, COLOR_256, GRAY16)


class TextEncoder:
    """`new TextEncoder(ip, cal, precision)`, `TextEncoder.java:16-20`.

    Three fields and a fourth with an initialiser. The constructor does nothing else — the
    calibration is *read* in `write` and not here, which matters because `FileSaver` hands it
    `imp.getCalibration()` (`FileSaver.java:587`) and a caller that recalibrated between the
    two would be writing the second one.
    """

    def __init__(self, ip, cal, precision: int):
        self.ip = ip                                               # :17
        self.cal = cal                                             # :18
        self.precision = precision                                 # :19
        self.delimiter = DEFAULT_DELIMITER                         # :13

    def set_delimiter(self, delimiter: str) -> None:
        """TextEncoder.setDelimiter, TextEncoder.java:55-57."""
        self.delimiter = delimiter                                 # :56

    def write(self, out, *, line_separator: str | None = None) -> None:
        """TextEncoder.write(DataOutputStream), TextEncoder.java:23-53.

        `line_separator` is `PrintWriter.println`'s, which is the platform's — CRLF on this
        desktop and what `docs/wayfinder/plain-writers-env.tsv`'s `line.separator` records.
        The keyword exists for the same reason `xy_coordinates.write_coordinates`' does: a
        reference assertion should be a statement about the *encoder*, not about the machine
        the test is running on.

        **`pw.close()` at `:50` closes the stream this method was handed**, and
        `FileSaver.saveAsText` then closes it again at `:598` and a third time in its
        `finally` (`:603-604`). Not transcribed: Python's `close` is idempotent too, but the
        caller here owns the file object and a writer that closed it would break the `with`
        block that opened it. The visible consequence is the same — the bytes are flushed
        before the method returns — because this writes them in one call.
        """
        separator = os.linesep if line_separator is None else line_separator
        plane = self.ip
        calibrated = self.cal is not None and self.cal.calibrated()  # :25
        if calibrated:                                              # :26-27
            plane = dataclasses.replace(plane, c_table=self.cal.c_table())
        else:                                                       # :28-29
            plane = dataclasses.replace(plane, c_table=None)
        int_data = not calibrated and plane.image_type in _INT_TYPES  # :30
        _width, height = plane.width, plane.height                  # :31-32
        inc = height // 20                                          # :33
        if inc < 1:                                                 # :34
            inc = 1
        values = image_processor.pixel_values(plane)                # :39

        rows = []
        if int_data:
            # `pw.print((int)value)` (`:41`) — a **cast**, truncating toward zero, which is
            # what `astype` does. The precision argument never reaches this arm.
            text = np.asarray(values, dtype=np.int64).astype(str)
        else:
            text = np.empty(values.shape, dtype=object)
            flat = values.reshape(-1)
            out_flat = text.reshape(-1)
            for i in range(flat.size):                              # :43
                out_flat[i] = d2s(float(flat[i]), self.precision)
        for y in range(height):                                     # :37
            rows.append(self.delimiter.join(text[y]))               # :38-46
            if y % inc == 0:                                        # :48
                IJ.show_progress(y / height)
        out.write((separator.join(rows) + separator).encode("ascii"))  # :47
        IJ.show_progress(1.0)                                       # :51
