"""TRANSCRIPTION — ImageJ1's appearance and behaviour, read from ij1 source.

One module per ij1 source file, named after it, so any citation resolves to
exactly one module here:

    imagej.py            ij/ImageJ.java
    menus.py             ij/Menus.java
    toolbar.py           ij/gui/Toolbar.java
    progress_bar.py      ij/gui/ProgressBar.java
    image_canvas.py      ij/gui/ImageCanvas.java
    image_window.py      ij/gui/ImageWindow.java
    image_plus.py        ij/ImagePlus.java  (also stands in for ij/ImageStack.java
                                            — see ADR 0007 on why the stack is a
                                            PlaneSource and not its own module)
    lut.py               ij/process/LUT.java
    calibration.py       ij/measure/Calibration.java
    prefs.py             ij/Prefs.java
    roi.py               ij/gui/Roi.java
    short_processor.py   ij/process/ShortProcessor.java
    contrast_adjuster.py ij/plugin/frame/ContrastAdjuster.java
    fonts.py             NOT a transcription — see its docstring

Colours and constants live in the module transcribing the class that *defines*
them, never collected into a shared colours module: that is what keeps a citation
checkable by opening one file. Where one module imports another, it is because
ij1 has the same dependency (toolbar.py imports ROI_COLOR because
Toolbar.drawButton calls Roi.getColor()).


THE PIN
=======

Every citation in this package is a repo-relative path and line number in:

    repo     https://github.com/imagej/ImageJ
    version  1.54u  (ij/ImageJ.java, VERSION)
    commit   4c4975d6df7cf89334e7bc7bb56c48f7b204f244   (2026-07-22)

Open any one of them at:

    https://github.com/imagej/ImageJ/blob/4c4975d/<path>#L<line>

**Line numbers are pinned to that commit and drift against master.** Moving the
pin means re-checking every citation; do not bump it casually.

**There are two pins, and the newer one is the correct one.** ADR 0005 fixes the
spec at ij1 **1.54p**, the release the team's Fiji actually wraps, so the modules
added while resolving #6 — `image_plus.py`, `lut.py`, `calibration.py`,
`prefs.py`, and the `Roi` value object in `roi.py` — cite **1.54p** and were read
against that tree. Everything older cites 1.54u and so runs one release ahead
until re-cited. Bumping the whole package to 1.54p is the right end state and is
a re-checking job, not an edit to this docstring.

ImageJ 1.x is **public domain** — developed at the NIH by a federal employee,
so not subject to copyright under 17 U.S.C. §105 (upstream `LICENSE.txt`).
Nothing restricts quoting its source, which is why the load-bearing
transcriptions below quote the original Java verbatim rather than only citing it.

The team's own install is Fiji/ImageJ2 2.14.0 wrapping ij1 **1.54p**, running in
legacy mode — so the windows on screen are these classes.

**There IS a Fiji install on this machine and it runs** — `C:\\Utility\\Fiji.app`.
An earlier version of this docstring said otherwise, and that claim is withdrawn:
several of these modules are now asserted against Fiji's own pixels. Prefer
measuring to reading, and see `docs/agents/measuring.md` first.

Related: docs/adr/0001-fidelity-target.md fixes the Windows branch at
gui.scale 1.0, and every per-platform fork below is resolved that way.
"""
