"""MEASURED — the status bar Fiji shows, which is not the one ij1 shows.

Same provenance as `pyfiji.fiji_toolset`: read live from the running Fiji 2.14.0 /
ij1 1.54p install while resolving
[#8](https://github.com/aseeber/PyFiji/issues/8). See
`docs/wayfinder/fiji-vs-imagej1.md` §2, and ADR 0005 for why Fiji's window rather
than ij1's is the target.

**The entire main-window geometry difference between ij1 and Fiji is this panel.**
Everything else — toolbar, insets, background — matches to the pixel. ij1's panel
is 609x20 with two children; Fiji's is 609x26 with four, because Fiji injects two
widgets whose class names name their own mechanism:

    net.imagej.legacy.search.SearchBarHacker        the 142x26 search field
    net.imagej.legacy.task.TaskMonitorButtonHacker  the 20x20 task monitor

Measured child geometry, verbatim:

    Panel 609x26
      JLabel        0,4   870x18   SansSerif 13
      ProgressBar   327,3 120x20
      LegacySearchBar
                    447,0 142x26   "Click here to search"
      JProgressBar  589,3  20x20

Two things to notice. The three right-hand widgets **tile exactly** — 327+120=447,
447+142=589, 589+20=609 — so the row is fully determined and there is no slack to
absorb a rounding error. And the label is **870 px wide inside a 609 px panel**,
which is a Fiji layout defect: ij1 gives its label 479, stopping where the progress
bar begins. ADR 0005 reproduces Fiji's defects rather than improving on them, so
the width is transcribed as measured; the 261 px overhang lands under the
right-hand widgets, which paint over it.

**And `JLabel` in that dump is load-bearing, not incidental (#18).** Being Swing
rather than a native AWT `Label` is what makes the status row the one place in the
current application whose text position is laid out from Java2D's `FontMetrics`
instead of from a constant measured here — Swing centres `fm.getHeight()` and adds
`fm.getAscent()`, and those are the *composite* numbers, 2 and 3 px away from what
Qt reports for the face that draws the glyphs. The baseline lands at 14 inside this
18 px box, PyFiji's Qt label agrees, and the agreement is a cancellation rather than
a match: see `pyfiji.ij1.fonts.swing_label_baseline` and
`docs/wayfinder/statuslabel-swing-300x18.png`, which is Swing's own pixels for it.

What was **not** measured, and so is not claimed here: the search field's own font
and border style. `pyfiji.ui.status_bar` uses the UI face and Qt's default frame,
which is a guess flagged as one, not a transcription.
"""

# The panel. ij1's height is progress_bar.PROGRESS_H (20); Fiji's is 6 px more,
# and the 6 px is exactly the search field standing taller than the progress bar.
STATUS_H = 26

# Fiji's status label. The 870 is measured and deliberately wrong — see above.
LABEL_X, LABEL_Y, LABEL_W, LABEL_H = 0, 4, 870, 18

# ij1's own progress bar, shoved left from x=479 to make room.
PROGRESS_X, PROGRESS_Y = 327, 3

SEARCH_X, SEARCH_Y, SEARCH_W, SEARCH_H = 447, 0, 142, 26
SEARCH_PLACEHOLDER = "Click here to search"

TASK_X, TASK_Y, TASK_W, TASK_H = 589, 3, 20, 20
