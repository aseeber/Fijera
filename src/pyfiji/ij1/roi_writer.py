"""TRANSCRIPTION — ij/plugin/filter/RoiWriter.java, and `File ▸ Save As ▸ Selection...`.

Fifty-four lines, one menu row, one method that does the work, and **no fork at all** — the
whole of `saveRoi` is straight-line. What is here instead is the thing the row one line below
it in `IJ_Props.txt` does not have: **three statements after the write, and two of them change
the selection that was just saved.**

| ij1 | here |
| --- | --- |
| `setup(String,ImagePlus)` `:19-22` | `RoiWriter.setup` |
| `run(ImageProcessor)` `:24-33` | `RoiWriter.run` |
| `saveRoi(ImagePlus)` `:35-52`, down to the chooser at `:42` | `RoiWriter.save_roi` |
| `:39-41`, the chooser's default name | `default_name` |
| `:46-51`, the writer and the rename under it | `write_roi` |
| `new RoiEncoder(dir+name); re.write(roi)` at `:47-48` | `roi_encoder.write` |

WHERE THE ROW STOPS, AND WHY IT IS THE CHOOSER
==============================================

`:42`'s `new SaveDialog("Save Selection...", name, ".roi")` is the **fourth** statement of
`saveRoi` and the first a click cannot do, so this row is `NeedsMechanism` naming
`ij.io.SaveDialog` — the same entry `xy_writer.py`'s row joined one props line below this one
([#450](https://github.com/aseeber/PyFiji/issues/450)), `writer.py`'s eleven
([#449](https://github.com/aseeber/PyFiji/issues/449)) and `avi_writer.py`'s one
([#410](https://github.com/aseeber/PyFiji/issues/410)). The label count on that entry is read
off `command_survey.live_refusals()` by `tests/test_roi_writer.py` rather than written down
here, for the reason `xy_writer` gives: the ordinals in that queue's own comments count two
different things and a third recital would pick one by accident.

**The chooser is the whole of what this row waits on.** There is no `GenericDialog` in the
class and nothing below `:42` that needs a mechanism PyFiji lacks: `RoiEncoder` has been
transcribed since [#123](https://github.com/aseeber/PyFiji/issues/123) and 35 of its blobs are
graded byte for byte in `docs/wayfinder/roi-encoder-reference.tsv`. What `:47-48` needed and
did not have was a **door taking a path** — `roi_encoder.save_as_byte_array` is `:65-78`, the
one `file_saver` uses to put a blob inside a TIFF tag — and `roi_encoder.write` is now `:54-62`
beside it.

THE ROW IS NOT IDEMPOTENT, AND THE SECOND SAVE IS EIGHT BYTES LONGER
====================================================================

`:49-51` is the part with no counterpart in the sibling row:

    RoiEncoder re = new RoiEncoder(dir+name);                                  :47
    re.write(roi);                                                             :48
    if (name.endsWith(".roi"))                                                 :49
        name = name.substring(0, name.length()-4);                             :50
    roi.setName(name);                                                         :51

`RoiEncoder.java:89` reads `roi.getName()` for the name it embeds. On an unnamed selection
that is `null`, so the first file carries **no name tail at all** — and then `:51` names the
selection after the file. Save the *same, untouched* selection a second time to the *same*
path and `:89` now finds a name, writes eight more bytes of UTF-16 and two more header2
fields, and the two files disagree. The third save agrees with the second: the row reaches a
fixed point, and it reaches it one click later than anybody would guess.

`docs/wayfinder/roi-writer-reference.tsv` therefore records **two** saves per case and the
selection's state after each, and it is the second pair of columns rather than the first that
this landing exists for.

THE EXTENSION STRIP IS A SUFFIX TEST AND NOT A FILENAME RULE
============================================================

`:49`'s `name.endsWith(".roi")` is case-sensitive and unconditional. Three consequences, all
of them in the reference:

* a file saved as `rect.txt` names the selection `rect.txt` — the extension and all;
* a file saved as `rect.ROI` names it `rect.ROI`, because `endsWith` is not `equalsIgnoreCase`;
* a file named `.roi` and nothing else names the selection the **empty string**, which is not
  `null`: `RoiEncoder.java:90-91` writes `roiNameSize = 0` for it exactly as for `null`, so
  that case is the one where the second save does *not* grow and the fixed point is reached
  with a name no dialog will ever show.

Under a macro, `SaveDialog` never touches the name it was handed — its constructor returns at
`SaveDialog.java:28-29` before `setExtension` runs — so `sd.getFileName()` is
`Opener.getName(path)`, the basename, spelled however the caller spelled it.

AND `:39-41` IS A CHOOSER DEFAULT THE REFERENCE CANNOT SEE
==========================================================

    String name = roi.getName();                                               :39
    if (name==null)                                                            :40
        name = imp.getTitle();                                                 :41

Those two statements feed `defaultName` and nothing else, and the macro arm discards
`defaultName` — so **no case in the reference grades them**, because there is no drive of this
row under automation in which they have an effect. `default_name` below is transcribed anyway
and is graded two other ways: against ij1's source by `tests/test_roi_writer.py`, and by being
called directly. Saying that plainly is the point; a reference row silently covering nothing is
worse than a paragraph admitting it.
"""
from __future__ import annotations

import pathlib

from pyfiji.ij1 import plugin_filter, roi_encoder
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

#: `RoiWriter.setup`'s return value, `DOES_ALL+ROI_REQUIRED+NO_CHANGES` (`:21`) — the same
#: three flags `xy_writer.SETUP_FLAGS` carries, one props line below this row.
#:
#: **`ROI_REQUIRED` is why `:37-38` is unreachable from the menu.** `PlugInFilterRunner`
#: refuses the row with *"This command requires a selection"* before `run` is called, so the
#: `IllegalArgumentException` at `:38` is reachable only by a caller holding the `ImagePlus` —
#: which is what the reference's `noroi` case is, and it is the one case in the table ij1
#: answers by raising.
SETUP_FLAGS = (plugin_filter.DOES_ALL + plugin_filter.ROI_REQUIRED
               + plugin_filter.NO_CHANGES)

#: The mechanism the row waits on. One sentence, spelled once, so the class door and the row
#: door cannot drift — `avi_writer.NOT_TRANSCRIBED_SENTENCE`'s contract.
#:
#: `ij.io.SaveDialog` is first because that is what `command_survey.MECHANISM_NAMES` matches
#: on, and a sentence that buried it would drop the row out of the mechanism queue silently.
#: Like `xy_writer`'s and unlike `xy_coordinates`', there is no second mechanism to describe
#: after it: this class builds no dialog.
NOT_TRANSCRIBED_SENTENCE = (
    "ij.io.SaveDialog, which RoiWriter.saveRoi:42 opens as "
    'SaveDialog("Save Selection...", name, ".roi") as the fourth statement of the method '
    "and the first a click cannot do -- the only gap this row has, with write_roi below "
    "transcribed under it over a RoiEncoder graded byte for byte since #123, and the row "
    "itself graded whole by docs/wayfinder/roi-writer-reference.tsv")

#: `:49`'s suffix, and it is written down once because two statements read it — the test at
#: `:49` and the arithmetic at `:50`, which is `name.length()-4` and not a `lastIndexOf`.
ROI_EXTENSION = ".roi"


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `avi_writer._refuse`'s contract and `xy_writer._refuse`'s after it: `MENU_GAPS` hands its
    value to `NeedsMechanism`, which wraps it in *"PyFiji has no … yet"*, and a second
    spelling inside the method body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


def default_name(imp) -> str:
    """`:39-41`, the name `SaveDialog` is handed — **and nothing else reads it.**

    The selection's own name if it has one, the image's title if it does not. Under
    `Macro.setOptions` the chooser discards it (`SaveDialog.java:28-29` returns before
    `setExtension`), so this is the one part of the row no case in the reference can grade,
    and the module docstring says so rather than letting a column imply otherwise.

    Worth transcribing regardless, because it is the statement that makes the row's *second*
    click different from its first: after `:51` a selection has a name, so the chooser it is
    offered the next time defaults to the file it went into and not to the image it came from.
    """
    name = imp.roi.name if imp.roi is not None else None           # :39
    if name is None:                                               # :40
        name = imp.title                                           # :41
    return name


def stripped_name(name: str) -> str:
    """`:49-50` — the filename with a trailing `.roi` removed, and only that.

    Case-sensitive (`endsWith`, not `equalsIgnoreCase`) and positional (`length()-4`, not a
    `lastIndexOf`), so `rect.ROI` keeps its extension and `.roi` becomes the **empty string**
    rather than staying `.roi`. Both are cases in `docs/wayfinder/roi-writer-reference.tsv`
    and the second is the one that matters: an empty name is not a null one to `:39`, and it
    is one to `RoiEncoder.java:90-91`'s `roiNameSize`.
    """
    if name.endswith(ROI_EXTENSION):                               # :49
        return name[:-len(ROI_EXTENSION)]                          # :50
    return name


def write_roi(imp, path) -> bytes:
    """`:36-38` and `:46-51` — the writer and the two statements that rename the selection.

    **Not a method of anything in ij1**, and for `xy_writer.write_xy_coordinates`' reason: the
    write is inline inside `saveRoi` under a chooser, so there is no door to it there and this
    is the door. Everything inside is line for line.

    Returns the bytes it wrote. Returned rather than discarded so a test can assert the blob
    without re-reading the file, which is the latitude `roi_encoder.write` takes one level
    down and for the same reason.

    **`:36-38` is repeated at the head and that is deliberate**, exactly as it is in
    `xy_writer`: ij1 reads the selection once at `:36`, raises at `:37-38` and then uses that
    same local at `:48` and `:51`; a door cut below the chooser has to read it again, and a
    door that read it *without* the check would hand `None` to `RoiEncoder` — which answers
    `null` at `:66` rather than raising, so the failure would be a file that was never written
    and nobody told about.

    **The name comes from the path and that is `sd.getFileName()`, not `dir+name`.** `:47`
    joins the two for the encoder and `:49-51` uses the *file* name alone, so the rename never
    carries a directory. Under a macro `SaveDialog` sets `name` from `Opener.getName(path)`
    (`Opener.java:1118-1126`), the basename, and `pathlib`'s `name` is the same split on this
    platform's two separators.
    """
    roi = imp.roi                                                  # (the caller's, :36)
    if roi is None:                                                # :37-38
        raise ValueError("ROI required")
    target = pathlib.Path(str(path))
    data = roi_encoder.write(roi, target)                          # :47-48
    roi.name = stripped_name(target.name)                          # :49-51
    return data


class RoiWriter:
    """RoiWriter, RoiWriter.java:16-54 — `setup` then `run(ip)`, a `PlugInFilter`."""

    def __init__(self):
        self.imp = None

    def setup(self, arg, imp):
        """RoiWriter.setup, `:19-22` — stores the image and returns the flags."""
        self.imp = imp                                             # :20
        return SETUP_FLAGS                                         # :21

    def run(self, ip=None):
        """RoiWriter.run, `:24-33` — one call in a `try`, and `ip` is ignored.

        Ignored exactly as ij1 ignores it: `NO_CHANGES` is why the runner hands this filter a
        processor it will not touch, and the whole of the work is on `imp`.

        **The `catch` is transcribed and cannot fire through this door**, which is
        `CONTEXT.md`'s twelfth caution rather than a dead arm: ij1's `catch (IOException)`
        wraps the whole of `saveRoi`, write included, and PyFiji's `save_roi` stops at the
        chooser four statements before the write. So the arm is reachable from `write_roi`'s
        callers and not from here, and `tests/test_roi_writer.py` grades it by supplying the
        `OSError` this door cannot produce. `IOException` is `OSError` for the reason
        `binary_processor.py:241` fixes `IllegalArgumentException` as `ValueError`: the class
        is the one cell no port can match and the sentence is the one it can.
        """
        try:
            return self.save_roi(self.imp)                         # :26
        except OSError as e:                                       # :27
            msg = str(e)                                           # :28
            if not msg:                                            # :29-30
                msg = repr(e)                                      # :30
            IJ.error("ROI Writer", msg)                            # :31
            return None

    def save_roi(self, imp):
        """`saveRoi(ImagePlus)`, `:35-52`, down to the chooser at `:42`.

        Three statements above it and all three are here — which is one more than the sibling
        row has, and the extra one is `default_name`, whose value the chooser is the only
        reader of. The null check raises before the chooser is reached, so a caller with no
        selection gets ij1's own answer rather than the refusal; that is the only way this
        method ever returns something other than the refusal.
        """
        roi = imp.roi                                              # :36
        if roi is None:                                            # :37-38
            raise ValueError("ROI required")
        default_name(imp)                                          # :39-41
        _refuse()                                                  # :42


# ---------------------------------------------------------------------------

#: `File ▸ Save As ▸ Selection...`, and it **is** an `IJ_Props.txt` row:
#: `src/pyfiji/ij1/IJ_Props.txt:63` is `save14="Selection...",ij.plugin.filter.RoiWriter`, so
#: the label reaches the menu through the props table `menus.py` already reads and this file
#: adds no item to it. `save15` one line below is `xy_writer`'s row, which landed first.
#:
#: **`MENU_GAPS` and no `MENU_ROWS`**: the row does not run, so there is nothing for
#: `BUILT_LABELS` to be a subset of. Everything below the chooser is `write_roi`, which a
#: caller reaches directly — the shape `avi_writer.MENU_GAPS` states, in the same submenu.
MENU_GAPS = {
    "Selection...": NOT_TRANSCRIBED_SENTENCE,                      # IJ_Props.txt save14
}
