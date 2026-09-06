"""TRANSCRIPTION — ij/measure/Measurements.java, an interface of twenty-four bits.

Twenty-one lines of Java and every one of them a constant. It is here for
[`plugin_filter.py`](plugin_filter.py)'s reason: ij1 keeps a `PlugInFilter`'s flags in the
interface the filter implements, and a port that folds them into the one class that reads
them first loses the fact that the *next* class reads the same numbers. `ij.measure.
Measurements` is implemented by `Analyzer`, `ParticleAnalyzer`, `ImageStatistics` and
`ij.plugin.filter.Filler` among others, so the word `AREA` means bit 0 to all of them.

THE TWO ALIASED PAIRS ARE THE ONLY THING IN HERE A READER CAN GET WRONG
======================================================================

`CIRCULARITY` and `SHAPE_DESCRIPTORS` are both `8192`, and `SLICE` and `STACK_POSITION`
are both `0x100000` (`Measurements.java:6-9`). They are not two settings that happen to
collide — each pair is one bit that ij1 renamed and kept the old name for, so a dialog
checkbox labelled *"Shape descriptors"* clears the bit a plugin set as `CIRCULARITY`.
`Analyzer.list` (`Analyzer.java:28-32`) carries `SHAPE_DESCRIPTORS` and `STACK_POSITION`,
which is why `setOptions`' loop over 24 labels sets 24 distinct bits from 22 distinct
names.

`ALL_STATS` IS NOT ALL THE BITS
==============================

`ALL_STATS` (`:17-20`) is seventeen of the twenty-four. It leaves out `LIMIT`, `LABELS`,
`INVERT_Y`, `STACK_POSITION`, `SCIENTIFIC_NOTATION`, `ADD_TO_OVERLAY` and
`NaN_EMPTY_CELLS` — the seven that change how a measurement is *taken* or *shown* rather
than which number it is. So `ALL_STATS` is *"every statistic"*, not *"every option"*, and
a caller reaching for it to mean the latter turns six behaviours off.

`MAX_STANDARDS` is not a measurement at all: it is the length of `Analyzer.umeans`
(`Analyzer.java:44`), the twenty uncalibrated means `ij.plugin.filter.Calibrator` reads
back as its standards.

Named rather than transcribed: nothing. Every member of the interface is here, because an
interface of constants has no other half.
"""
from __future__ import annotations

#: `Measurements.java:4-10`, in ij1's own order and spelling.
AREA = 1
MEAN = 2
STD_DEV = 4
MODE = 8
MIN_MAX = 16
CENTROID = 32
CENTER_OF_MASS = 64
PERIMETER = 128
LIMIT = 256
RECT = 512
LABELS = 1024
ELLIPSE = 2048
INVERT_Y = 4096
#: `:7`. The same bit under two names — read the header.
CIRCULARITY = 8192
SHAPE_DESCRIPTORS = 8192
FERET = 16384
INTEGRATED_DENSITY = 0x8000
MEDIAN = 0x10000
SKEWNESS = 0x20000
KURTOSIS = 0x40000
AREA_FRACTION = 0x80000
#: `:9`. The second aliased pair.
SLICE = 0x100000
STACK_POSITION = 0x100000
SCIENTIFIC_NOTATION = 0x200000
ADD_TO_OVERLAY = 0x400000
NaN_EMPTY_CELLS = 0x800000  # noqa: N816 — ij1's spelling, and it is public API

#: `:13`, ij1's own *"Maximum number of calibration standard (20)"*.
MAX_STANDARDS = 20

#: `:17-20`. Seventeen of the twenty-four — see the header for the seven it leaves out.
ALL_STATS = (AREA + MEAN + STD_DEV + MODE + MIN_MAX
             + CENTROID + CENTER_OF_MASS + PERIMETER + RECT
             + ELLIPSE + SHAPE_DESCRIPTORS + FERET + INTEGRATED_DENSITY
             + MEDIAN + SKEWNESS + KURTOSIS + AREA_FRACTION)
