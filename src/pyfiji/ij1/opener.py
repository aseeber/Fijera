"""TRANSCRIPTION — ij/io/Opener.java, reduced to what opens a 16-bit TIFF.

`Opener` is 1,400 lines that sniff **19** formats and defer in four named places
(#5). This is the TIFF path only, which is what milestone 1 opens.

WHICH PACKAGE READS THE BYTES IS NOT DECIDED HERE
=================================================

`tifffile`, because it is already in the repo's `.venv` and #28 measured it
byte-identical to Fiji on this exact file. **Whether it is what PyFiji ships is
[#31]'s question**, deliberately not answered by this module: the read is behind
one function so that decision changes one place. Nothing else in PyFiji imports
`tifffile`.

**`tifffile.imread()` is not used, and that is deliberate.** It returns *series 0
only*, silently — one plane of the fixture's two, because each page carries its own
`ImageDescription` shape and tifffile therefore sees two series (#5 found the
hazard, #28 fired it on the team's own file). Reading `pages` is what agrees with
ij1, which has no notion of a series at all.

THE DISPLAY RANGE ON OPEN IS A MEASURED RULE, NOT AN OBVIOUS ONE
================================================================

For a multi-IFD 16-bit TIFF it is **slice 1's extent**, unconditionally
(`Opener.java:905-911`):

    if (fi.fileType==FileInfo.GRAY16_UNSIGNED||...) {
        ImageProcessor ip = stack.getProcessor(1);
        ip.resetMinAndMax();
        stack.update(ip);
    }

`FileOpener.openStack` has a *different* rule — slice 1's extent falling back to
the whole stack's when slice 1 is uniform (`FileOpener.java:301-303`) — and it
applies to a **contiguous** stack, one `FileInfo` with `nImages>1`
(`Opener.java:821-822`). Reading `FileOpener` alone gives the wrong rule for this
file, and the milestone fixture cannot tell the two apart because its plane 1
holds both the global minimum and the global maximum. A specimen with a uniform
first slice settled it at rung 1: it opens at `7..7`, so the fallback does not run.
See `tools/convert_survey.py --write-synth`.

ESCAPE ABANDONS THE OPEN, WHERE ELSEWHERE IT TRUNCATES
======================================================

`openTiffStack`'s read loop polls `IJ.escapePressed()` and on a hit beeps, clears
the progress bar and **`return null`** (`Opener.java:849-853`) — there is no image
at all, not a short one. `FolderOpener`'s loop beeps and **`break`s**
(`FolderOpener.java:376-377`), keeping every slice already read. Both are "Escape
cancels" and they are not the same behaviour, which is why #32 decided the cancel
per site rather than once; see `IJ.escape_pressed`.

NOT TRANSCRIBED: format sniffing, the other 18 formats, `HandleExtraFileTypes`,
calibration from the TIFF tags beyond the unit, ROI and overlay decoding, and the
ImageJ-header branch (`FileOpener.java:458-461`) that restores a **saved** display
range — which is what makes an ij1-written TIFF behave differently from this one.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY16, ArrayPlanes, ImagePlus


def read_tiff_planes(path, silent_mode=False):
    """Every page of a TIFF, in file order. The one place `tifffile` is used.

    Returns a list of 2-D arrays rather than a stacked one, because pages of
    different shapes are a real TIFF and the caller should be the thing that
    rejects them. **Returns `None` if Escape was pressed** — see below.

    The loop is `Opener.openTiffStack`'s (`Opener.java:844-890`), and three of its
    lines are the reason this is a loop at all rather than one call into `tifffile`:

        IJ.resetEscape();                                          // :844
        for (...) {
            if (!silentMode) IJ.showStatus("Reading: "+(i+1)+"/"+n);  // :848-849
            if (IJ.escapePressed()) {IJ.beep(); IJ.showProgress(1.0); return null;}
            ...
            IJ.showProgress(i, info.length);                       // :889
        }
        IJ.showProgress(1.0);                                      // :901

    `resetEscape` here is not redundant with `Executer`'s: a file can be opened by
    something that is not a menu command, and a stale flag would abandon the read
    before it started. `silentMode` is ij1's own field (`Opener.java:57`), set when a
    scripted open should not narrate.
    """
    import tifffile

    IJ.reset_escape()                                             # :844
    out = []
    with tifffile.TiffFile(str(path)) as tf:
        pages = tf.pages
        n = len(pages)
        for i, page in enumerate(pages):
            if not silent_mode:
                IJ.show_status(f"Reading: {i + 1}/{n}")            # :848-849
            if IJ.escape_pressed():                               # :850-854
                IJ.beep()
                IJ.show_progress(1.0)
                return None
            out.append(page.asarray())
            IJ.show_progress_index(i, n)                          # :889
    IJ.show_progress(1.0)                                         # :901
    return out


def open_image(path, silent_mode=False):
    """Opener.openImage, Opener.java:239 — an ImagePlus, not shown.

    `Opener.openImage` returns without displaying anything, which is why a scripted
    measurement can drive it with no window (`tools/convert_reference.js` depends on
    that). Showing is the caller's job.

    **Returns `None` if the read was cancelled**, which is not an error and is not
    raised: `openTiffStack` returns null and its caller reports the file as
    unopenable (`Opener.java:851-853`, `:902-903`). A malformed file still raises —
    the difference is that the user asked for one and not the other.
    """
    import pathlib

    path = pathlib.Path(path)
    if path.suffix.lower() not in (".tif", ".tiff"):
        raise NotImplementedError(
            f"{path.suffix!r}: only TIFF is transcribed. `Opener` sniffs 19 "
            "formats (Opener.java:1390-1428) and PGM is milestone 2's")
    pages = read_tiff_planes(path, silent_mode)
    if pages is None:
        return None
    if not pages:
        raise ValueError(f"{path.name}: no pages")
    shapes = {p.shape for p in pages}
    if len(shapes) != 1:
        # Opener.allSameSizeAndType, Opener.java:818-819 — returns null, and the
        # caller reports the file as unopenable rather than opening part of it.
        raise ValueError(f"{path.name}: pages differ in size: {sorted(shapes)}")
    arr = np.stack(pages)                    # (nZ, H, W); ArrayPlanes adds t and c
    if arr.dtype != np.uint16:
        raise NotImplementedError(
            f"{path.name} is {arr.dtype}; only GRAY16 is transcribed")
    # Opener.java:1093 — the title is the file name, not the path.
    imp = ImagePlus(path.name, ArrayPlanes(arr), image_type=GRAY16)
    set_open_display_range(imp)
    return imp


def set_open_display_range(imp):
    """Opener.java:905-911 — slice 1's extent, copied onto the stack.

    `stack.update(ip)` is the second half and it is observable: it puts slice 1's
    range on the `ImageStack`, so a plane extracted later inherits *that* rather
    than autoscaling to its own extent. PyFiji stores the range once per channel
    (ADR 0007), so the broadcast is what the store already does and `update` needs
    no counterpart — the absence is the transcription, not an omission.

    See the module docstring on why this is not `FileOpener`'s rule.
    """
    slice1 = imp.planes.plane(0, 0, 0)
    imp.set_display_range(float(slice1.min()), float(slice1.max()))
