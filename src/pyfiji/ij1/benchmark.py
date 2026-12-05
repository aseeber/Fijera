"""TRANSCRIPTION — ij/plugin/Benchmark.java, `Plugins > Utilities > Benchmark`.

131 lines, one row, and it is the only row of `Plugins > Utilities` that moves pixels:
14766 ms and 14566 ms on the two specimens (`command-effects.tsv:400`), 62 operations on a
5000x5000 16-bit image. **All sixty-two run**, and as of
[#647](https://github.com/aseeber/PyFiji/issues/647) **so does the whole of `run`**: `:90`'s
`rt.sort("Time")` was the last unbuilt statement of this class and
`ResultsTable.java:1613-1663` is now `results_table.ResultsTable.sort`, measured against ij1
under `jjs` rather than read off the source.

**FIVE FILINGS, AND THE FIFTH IS A SINGLE STATEMENT.**
[#321](https://github.com/aseeber/PyFiji/issues/321) read `:97` as `ij.ImagePlus.paste`'s
floating selection. [#527](https://github.com/aseeber/PyFiji/issues/527) moved it off, on
the ground that *"both `command-effects.tsv:400` and `executer.run` drive this row with
`macroRunning` set"* — which is true, and true of the **first** pass only.
[#564](https://github.com/aseeber/PyFiji/issues/564) and
[#621](https://github.com/aseeber/PyFiji/issues/621) then moved it twice more through
`ParticleAnalyzer`'s arms, [#638](https://github.com/aseeber/PyFiji/issues/638) built the
last of those and found the row standing where #321 had left it, and
[#642](https://github.com/aseeber/PyFiji/issues/642) built the floating paste and found it
standing at `:90`. #647 built the fifth, and it is the only one of the five that was a
single statement of a class this port already had.

What none of the first four read is that the row **turns the flag off itself**:
`IJ.run(ImagePlus,String,String)` forwards to `IJ.run(String,String)`, whose last three
statements are `macroRunning = false; Macro.setOptions(null); testAbort();`
(`IJ.java:325-329`). So `:99`'s Gaussian blur clears what the drive set, `ImagePlus.paste`
forks at `:2970` on `IJ.isMacro()`, and from `:100` onwards this row is not a macro. Both
arms are built now and the row runs through either, so the fork is a difference in what the
image *holds* between `:97` and `:99` rather than a difference in how far the row gets —
`tests/test_utilities_rows.py` asserts each arm on `Roi.clipboard`. See `analyze_particles`.

**THE FOUR FILINGS BEFORE THIS ONE EACH NAMED SOMETHING WITH A BODY**, and each was the
first thing a reader of `Benchmark.java` would stop at rather than the thing the row stopped
at: 1,390 lines of `AutoThresholder` behind `IJ.setAutoThreshold`, an 1,100-line
`ParticleAnalyzer`, a rasteriser in `ThresholdToSelection`, a canvas gesture in `Roi`. The
fifth is forty-eight lines that sort thirteen rows of a table nobody measures, and the row
is 62 operations and a results table past the fourth. What distinguishes it from its
predecessors is not that it is smaller — it is that `counter == OPS == 62` is **derived from
the drive**, so *"the row stops here"* is a comparison of two independently produced numbers
rather than a reading of ij1's source. Every one of the four before it was the second kind.

~~WHY `rt.sort` IS LEFT RATHER THAN BUILT, WHICH IS A DECISION AND NOT AN OVERSIGHT~~
WHY IT WAS BUILT ANYWAY, AND WHAT #642's HOLD WAS RIGHT AND WRONG ABOUT
=======================================================================
#642 held this statement back and its reasoning is reproduced here because four of its five
clauses are still true. It read: *"The row cannot be graded if it runs"* — `rtn=1886` and
`rt=7861e6ca` are the **system** `ResultsTable` after three particle analyses of a 5000x5000
image, a drive no test in this tree can afford (`:42` alone costs ~105 s here);
`clip=5000x5000:16:1e28922d` is a hand-run reading for the same reason; and `rthead= ,`
contradicts this repository's own preference fixture, which only a launch settles. All four
of those hold today and none of them has moved.

**The clause that does not hold is the fifth**: *"Building `sort` would move the label from
`MENU_GAPS` to `MENU_ROWS` and leave #150's landing rule with nothing to assert."* #150's
rule (ADR 0014 §*the landing rule*) is *at least one row that refused before now runs, with
its cell asserted*, and ADR 0014:1464-1470 is the five-term discharge vocabulary that exists
precisely because a cell can have a term no test can reach. This cell has five terms and
**one of them is about this class**: `wins=Benchmark Results`, which `obs_a`'s
`wins=Results>Benchmark Results` names as the window the row opens and which `:91`'s
`rt.show` produces at any `size`. The other four are about the *system* table and the
*image*, and they are discharged by name — `the row's other terms`, ADR 0014's third
discharge — rather than left unmentioned.

So #642 was right that four terms are out of reach and wrong that this leaves nothing to
assert. `Reduce Dimensionality...` (`tests/test_hyperstack_rows.py:431-433`) and
`Capture Screen` (`docs/wayfinder/screen-grabber-rows.md` §15) are the two rows that landed
this way before it, and `tests/test_utilities_rows.py` asserts `wins=` here the way
`ImageJ Properties` does: read the term off `command_survey.effects()`, diff `obs_a`'s
`before>after` for the window this row is responsible for, and drive the row to see the
window carry it.

**What would overturn this**: a launch that settles `rthead` on the install that recorded
the cell, or a drive that can afford 5000x5000. Either makes three more terms assertable and
neither makes this landing wrong. `docs/wayfinder/utilities-rows.md` §5 is where both would
be read.

THE ARM ABOVE THE REFUSAL IS GRADED BY A COMMITTED DIGEST, AND IT AGREES TO THE BYTE
====================================================================================
`:44`'s `imp.copy()` is the statement before the gap, and the effect reference recorded what
it left behind: `clip=5000x5000:16:1e28922d`. Run here —

    .venv/Scripts/python.exe -c "import hashlib, numpy as np; \\
      from pyfiji.ij1.ij import IJ; from pyfiji.ij1 import image_processor, image_plus; \\
      image_processor.set_random_seed(12345); \\
      imp = IJ.create_image('Untitled', '16-bit noise', 5000, 5000, 1); imp.copy(); \\
      c = image_plus.get_clipboard(); \\
      print('%dx%d:%d:%s' % (c.width, c.height, c.bit_depth(), \\
        hashlib.sha256(np.asarray(c.planes.array).astype('>u2').tobytes()).hexdigest()[:8]))"

— it prints `5000x5000:16:1e28922d`. **25,000,000 pixels of `java.util.Random` through
`NewImage.fillNoiseShort`, byte-identical to Fiji's**, which is the largest single agreement
this project has taken against `command-effects.tsv` and is the strongest evidence available
that `ij1/new_image.py`'s noise fill and `ij1/java_random.py` are right.

**It is a hand-run reading and it will go stale**, said plainly rather than dressed up: the
image takes ~105 s to generate on this box, which is five times the whole suite's budget for
one assertion, so no test here drives it. What *would* catch a regression in the generator is
`tests/test_new_image.py`, which grades the same fill at reference sizes; this is a
corroboration at four orders of magnitude more pixels, not the oracle. The digest formula is
`tools/command_effects.js:1212-1218`'s `stackDigest` — SHA-256 of the big-endian shorts,
first four bytes.

`ImageProcessor.setRandomSeed(12345)` at `:41` is what makes it reproducible at all, and the
reference proves the seed reaches the fill: this class's own guard expects exactly 1886
particles (`:113`) and both cells record `rtn=1886`. Only `fillNoiseInt` constructs its own
`new Random()` (`ij1/new_image.py`'s docstring, *"no seed can reach it"*), and a 16-bit image
takes `fillNoiseShort`.

WHAT `ops = 62` IS, WHICH IS A NUMBER WITH SIX SUMMANDS
=======================================================
`:30` declares 62 and six loops produce it: 3 particle analyses (`:45-46`), 3 medians
(`:47-50`), 12 unsharp masks (`:51-54`), 12 Gaussian blurs (`:57-60`), 18 rotations
(`:62-66`, `i<360` by 20) and 14 scalings (`:68-73`). `OPERATION_COUNTS` below is that table
and `OPS` is its sum, so the constant is derived here where ij1 types it — a status bar
reading `1/62` is the only place either number is observable.

NOTE ON THE 512x512 RGB DELEGATE
===============================
`:35-38` delegates a 512x512 24-bit current image to `FilterBenchmark`
(`ij/plugin/filter/Benchmark.java:11-78`) below.

WHAT IS NOT TRANSCRIBED, IN `run`'s OWN ORDER
=============================================
* ~~`:98`, `:100` — `IJ.setAutoThreshold(imp, "Default")`, twice.~~ **BUILT AT
  [#555](https://github.com/aseeber/PyFiji/issues/555), by a ticket that never opened this
  file.** `Image ▸ Adjust ▸ Threshold...`'s `autoSetLevels` is
  `imp.setAutoThreshold("Default dark no-reset")`, which is the same static, so the
  nineteen lines and the three absences under them landed for a row whose committed cell
  grades the number they produce. This row's walk moves two statements, from `:98` to
  `:101`, and the module's refusal sentence was re-pointed there. (#638 re-pointed it to
  `:90`; #647 built `:90` and the sentence is gone, so this clause is history rather than a
  pointer.)

  It was the *second* absence on this row when #321 wrote this list, the **first** since
  #527, and is now not an absence at all — which makes it the only entry here that has
  moved up twice and then left.

  **[#556](https://github.com/aseeber/PyFiji/issues/556) batched this name with three others
  as a "small door" and measured it instead, and it is the one of the four that is not one** —
  and the measurement was right about the price and wrong about who would pay it:
  `IJ.java:1491-1510` really is nineteen lines, and behind those nineteen lines are: five
  overloads of `ImageProcessor.setAutoThreshold` (`ImageProcessor.java:594`, `:615`, `:627`,
  `:631`, `:682`), of which the three the string arm funnels through are 20 + 10 + 40
  statements including a `convertToByte(true)` of a non-byte processor and a `getStats` on
  the result; the whole of `ij/process/AutoThresholder.java`, **1,390 lines** behind one
  entry point this port declines (`auto_thresholder`'s own sentence), of which `Benchmark`
  needs the `IJDefault` arm specifically; and the write at the far end, which ADR 0007 put on
  the `ImagePlus` where `image_plus.set_threshold` declines three of its four LUT modes.

  ~~So the queue's entry is correctly placed — `IJ.setAutoThreshold` is where the walk stops~~
  — and it is **not** a door in the sense `ImagePlus.getRawStatistics` was, which is the
  distinction #556 landed the other three against: a door is a method every part of whose
  body this port already has, and this one's body is three absences deep.

  Every clause of that paragraph held except the first, and #555 is why: a mechanism three
  absences deep gets built when **some other row's cell grades it**, which is a condition no
  ranking of this row could contain. #556 priced it correctly and concluded it would not be
  paid, and it was paid two tickets later by a ticket that was not about it. `Building the
  nineteen lines alone would turn one refusal into a deeper one and move no row` is the
  surviving half, and it is exactly what happened: the row moved two statements and stopped.
* `:99`, `:101` — `IJ.run(imp, "Gaussian Blur...", "sigma=10")` and
  `IJ.run(imp, "Analyze Particles...", "clear overlay composite")`. The blur is built
  (`ij1/gaussian_blur.py`); ~~the particle analyser is `ij.plugin.filter.ParticleAnalyzer`,
  which nothing here transcribes~~ — **[#564](https://github.com/aseeber/PyFiji/issues/564)
  built that row and this one still does not move**, which is the sharpest reading this
  entry has. That ticket's own measurement: the three words of `:101`'s options string
  select `CLEAR_WORKSHEET|OVERLAY|COMPOSITE_ROIS`, and driving exactly that string through
  `executer.run_with_options` on a thresholded 16-bit image stops at
  `ParticleAnalyzer.analyzeParticle:917`'s `ij.plugin.filter.ThresholdToSelection` —
  `particle_analyzer.NOT_TRANSCRIBED["composite"]`, one of ten arms *inside* a row that
  runs. So `Benchmark` is the second row in a row to show that building a mechanism in full
  frees nothing here, and the obstacle it would name next is not a class but a checkbox.

  ~~**[#621](https://github.com/aseeber/PyFiji/issues/621) built that class and this row
  moved by one word of the same string.**~~ **PAID AT
  [#638](https://github.com/aseeber/PyFiji/issues/638).** #621 left `"overlay"` stopping at
  `:937`'s `showOverlay`, which was `particle_analyzer.NOT_TRANSCRIBED["show"]`; that ticket
  built `drawParticle` (`:1012-1021`), `drawOutline`'s overlay arm and `showResults`'
  install, and `:101`'s whole options string now runs. **Three consecutive tickets priced
  this row by the thing *under* it, named the thing correctly, and were wrong about the
  distance** — #527 moved it off `ImagePlus.paste`, #564 off `ParticleAnalyzer` the class,
  #621 off `ThresholdToSelection` the class — and each time what stopped it next was another
  arm of the row that was already running. #638 paid the last of those arms and the row went
  back to where #527 had taken it from.
* ~~`:102-116` — the overlay walk, `imp.getStatistics()` and the guard.~~ **BUILT**, and the
  sentence that named it had been false for 280 issue numbers: it said
  *"`ij.process.ImageStatistics` is named in `ij1/fft.py`'s and `ij1/analyzer.py`'s headers
  as the engine PyFiji has not built"*, and `ij1/image_statistics.py` has existed since
  [#358](https://github.com/aseeber/PyFiji/issues/358) — which is what `ij1/analyzer.py`'s
  `measure` calls, through `ImagePlus.get_statistics`. The walk reaches it through
  `Roi.getMask()`, which **#638 is also where that stopped being an absence**: an overlay
  element is a traced or composite selection, and `plugin_filter_runner.mask_of` refused
  both until that ticket collapsed the port's three spellings of `getMask` onto
  `roi.get_mask`. So this entry needed two landings and got them in one.
* ~~`:48`, `:52` — `Median...` is built and `Unsharp Mask...` is not: there is no
  `ij1/unsharp_mask.py`.~~ **Both are built.** `ij1/rank_filters.py` has run all ten of its
  rows since [#556](https://github.com/aseeber/PyFiji/issues/556) and `ij1/unsharp_mask.py`
  has existed since [#448](https://github.com/aseeber/PyFiji/issues/448); the second half of
  that sentence was a claim about a **file name** and went stale the day the file arrived,
  which is `shape_roi.py`'s rule — *a refusal that names a class rather than a statement
  goes stale the day the class lands* — in its plainest form.
* ~~`:56-73` — `ip.snapshot`, `ip.blurGaussian`, `ip.reset`, `ip.rotate`, `ip.scale`. Two of
  the five are built.~~ ~~**All five are**, and what is not settled is the ADR 0007
  consequence.~~ **WRITTEN AT [#642](https://github.com/aseeber/PyFiji/issues/642)**, and
  the ADR 0007 consequence is settled by `write_back` below rather than by a decision: ij1
  mutates one `ImageProcessor` through all 57 calls and the image holds that object, where
  four of the five return a new frozen `Plane`. The fifth — `image_processor.reset` — copies
  **in place**, which is what makes the arrangement load-bearing rather than cosmetic:
  `:61`, `:63` and `:69` only reach the image if the `Plane` they are given is still a view
  of it, so every line above them has to end in a write-back. Chaining `ip` directly would
  have detached the whole loop at the first blur.
* ~~`:90` — **`ResultsTable.sort(String)`**, the one statement of `run` with nothing behind
  it, and as of #642 the one the row refuses on.~~ **BUILT AT
  [#647](https://github.com/aseeber/PyFiji/issues/647)**, and the half of that sentence
  worth keeping is why `RESULTS` below is written to one decimal with a leading space: ij1
  sorts this table **as strings**, because `addValue(String,String)` puts NaN in the numeric
  column and the text beside it and `ComparableEntry.isStr` then reads every one of the
  thirteen rows as a string. `" 6.3"` sorts below `"10.5"` only because the space `:85` pads
  with ranks below the digits, and `results-table.tsv`'s `bench9`, `bench12` and `bench123`
  cases are that claim measured at three machine times rather than argued.
* ~~`:91-92` — `rt.show("Benchmark Results")` and the closing status line, the only two
  statements below the refusal.~~ **Both run**, and one of them was wrong while it was
  unreachable: `:84` and `:92` are `IJ.d2s(time,1)` and this module called
  `ResultsTable.d2s`, whose small-value arm sends anything below `1/10^places` exponential.
  See the comment at `:84`.

WHAT `rt=7861e6ca` IS, WHICH IS A TABLE WITH NO COLUMNS IN IT
=============================================================
The cell's `rt` key is `dstr` of `getRowAsString(i)+"|"` over `Analyzer.getResultsTable()`
(`tools/command_effects.js:1611-1617`), and `rthead` is that table's `getColumnHeadings()`
with tabs as commas. Both are **derivable without a launch**, and #638 derived them:
`7861e6ca` is SHA-256 of `"1\\t|2\\t|3\\t|…|1886\\t|"`. That is `getRowAsString` with
`showRowNumbers` true and `lastColumn == -1` (`ResultsTable.java:707-731`) — so the system
table ends the run with **1886 rows, row numbers on and not one column**, which is also what
`rthead= ,` says on its own (`:653-654` appends `" \\t"` and then nothing).

**That does not agree with this repository's own preference fixture and the gap is named
rather than papered over.** `docs/wayfinder/ij-prefs-fixture.txt:160` is `measurements=19`
(`AREA|MEAN|MIN_MAX`), and `Analyzer.saveResults:556-562` writes four columns for that word
— which is what PyFiji produces today, measured. A table with no columns needs
`Analyzer.getMeasurements()` to have answered **0** on the install that recorded the cell.
Which of the two is right about that install is a question only a launch can settle, and
**`rtn`, `rthead` and `rt` are not asserted until it is**.

**[#642](https://github.com/aseeber/PyFiji/issues/642) IS WHERE THAT SENTENCE STARTED
DECIDING SOMETHING**, and [#647](https://github.com/aseeber/PyFiji/issues/647) is where it
stopped. It was written as a caveat under a row that could not run; #642 made it the reason
the row was held one statement short; #647 built the statement and discharged the four terms
by name instead. Two things are still true and neither is about `ij/plugin/Benchmark.java`:

* the disagreement above is unsettled, on the install that recorded the cell; and
* `rtn=1886` is unreachable, which needs the **5000x5000** drive — `:42` alone costs
  ~105 s here and the 62 operations after it are three particle analyses, twelve blurs at
  sigma 40, eighteen rotations and fourteen scalings over 25,000,000 pixels.

So four of the cell's five terms still cost a launch and a long drive, and the honest shape
for them is the one `:44`'s clipboard digest already has — a hand-run reading in
`docs/wayfinder/utilities-rows.md` §5, taken once and said to be stale. What changed at #647
is which question that answers: it is *how much of the cell is asserted*, not *whether the
row runs*.
"""
from __future__ import annotations

import time

from pyfiji.ij1 import byte_processor, color_processor, image_processor, plugin_filter, prefs
from pyfiji.ij1.duplicator import split
from pyfiji.ij1.ij import IJ, d2s
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, java_double_string
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.window_manager import WindowManager


class FilterBenchmark:
    """`ij.plugin.filter.Benchmark`, ij/plugin/filter/Benchmark.java:11-78.

    Implements the `Plugins > Utilities > Benchmark` delegate for a 512x512 RGB image:
    72 operations (`invert` x4, `flipVertical` x4, `flipHorizontal` x2, `smooth` x6,
    `sharpen` x6, `smooth`, `findEdges`, `invert`, `autoThreshold`, `medianFilter`,
    24 `rotate` steps by 15 degrees, 8 scale-up steps by 1.5, 12 scale-down steps by
    1.5, and a final `reset`) with `update_screen` after each.
    """

    def __init__(self):
        self.arg = None                                                # :13
        self.imp = None                                                # :14
        self.show_updates = True                                       # :15
        self.counter = 0                                               # :16

    def setup(self, arg: str, imp) -> int:
        """setup(String, ImagePlus), ij/plugin/filter/Benchmark.java:18-21."""
        self.arg = arg
        self.imp = imp                                                 # :19
        return (plugin_filter.DOES_ALL                                 # :20
                + plugin_filter.NO_CHANGES
                + plugin_filter.SNAPSHOT)

    def _commit(self, ip):
        if self.imp is not None:
            return write_back(self.imp, ip)
        return ip

    @staticmethod
    def _median_filter(ip):
        if ip.image_type == COLOR_RGB:
            return ip.like(
                color_processor.filter_rgb(ip.pixels, color_processor.RGB_MEDIAN)
            )
        if ip.image_type in (GRAY8, COLOR_256):
            return ip.like(byte_processor.median_filter(ip.pixels))
        return ip

    @staticmethod
    def _auto_threshold(ip):
        if ip.image_type == COLOR_RGB:
            return ip.like(
                color_processor.filter_rgb(ip.pixels, color_processor.RGB_THRESHOLD)
            )
        if ip.image_type in (GRAY8, COLOR_256):
            return ip.like(byte_processor.auto_threshold(ip.pixels))
        return ip

    def run(self, ip):
        """run(ImageProcessor), ij/plugin/filter/Benchmark.java:23-72."""
        ip, snap = image_processor.snapshot(ip)
        ip = self._commit(ip)
        method = image_processor.NEAREST_NEIGHBOR                      # :25

        for _ in range(4):                                             # :26-29
            ip = self._commit(image_processor.invert(ip))
            self.update_screen(self.imp)
        for _ in range(4):                                             # :30-33
            ip = self._commit(image_processor.flip_vertical(ip))
            self.update_screen(self.imp)
        ip = self._commit(image_processor.flip_horizontal(ip))         # :34
        self.update_screen(self.imp)
        ip = self._commit(image_processor.flip_horizontal(ip))         # :35
        self.update_screen(self.imp)
        for _ in range(6):                                             # :36-39
            ip = self._commit(image_processor.smooth(ip))
            self.update_screen(self.imp)
        ip = self._commit(image_processor.reset(ip, snap))             # :40
        for _ in range(6):                                             # :41-44
            ip = self._commit(image_processor.sharpen(ip))
            self.update_screen(self.imp)
        ip = self._commit(image_processor.reset(ip, snap))             # :45
        ip = self._commit(image_processor.smooth(ip))                  # :46
        self.update_screen(self.imp)
        ip = self._commit(image_processor.find_edges(ip))              # :47
        self.update_screen(self.imp)
        ip = self._commit(image_processor.invert(ip))                  # :48
        self.update_screen(self.imp)
        ip = self._commit(self._auto_threshold(ip))                    # :49
        self.update_screen(self.imp)
        ip = self._commit(image_processor.reset(ip, snap))             # :50
        ip = self._commit(self._median_filter(ip))                     # :51
        self.update_screen(self.imp)
        for angle in range(0, 360, 15):                                # :52-56
            ip = self._commit(image_processor.reset(ip, snap))
            ip = self._commit(image_processor.rotate(ip, angle, method=method))
            self.update_screen(self.imp)
        scale = 1.5                                                    # :57
        for _ in range(8):                                             # :58-63
            ip = self._commit(image_processor.reset(ip, snap))
            ip = self._commit(
                image_processor.scale(ip, scale, scale, method=method)
            )
            self.update_screen(self.imp)
            scale = scale * 1.5
        for _ in range(12):                                            # :64-69
            ip = self._commit(image_processor.reset(ip, snap))
            scale = scale / 1.5
            ip = self._commit(
                image_processor.scale(ip, scale, scale, method=method)
            )
            self.update_screen(self.imp)
        ip = self._commit(image_processor.reset(ip, snap))             # :70
        self.update_screen(self.imp)                                   # :71
        return ip

    def update_screen(self, imp) -> None:
        """updateScreen(ImagePlus), ij/plugin/filter/Benchmark.java:74-78."""
        if self.show_updates and imp is not None:                      # :75-76
            imp.update_and_draw()
        IJ.show_status(f"{self.counter}/72")                           # :77
        self.counter += 1


def write_back(imp, out):
    """ADR 0007's cost, charged once for `run:55-73` and named rather than hidden.

    ij1 takes one `ImageProcessor` at `:55` and calls `snapshot`, `blurGaussian`, `reset`,
    `rotate` and `scale` on it 57 times; every one of those **mutates the array the
    `ImagePlus` holds**, so the image is up to date after each without being told. PyFiji's
    `Plane` is frozen and four of those five return a new one, so each call needs the pixels
    put back and the next `ip` re-read from the image. That is this function: write, store
    the range, hand back a processor aliased to the image again.

    **`image_processor.reset` is the exception and it is why the alias matters.** It copies
    in place (`np.copyto`, its own docstring's *"the array is the same object that went
    in"*), so `:61`, `:63` and `:69` only land on the image if the `Plane` they are given is
    still a view of it — which it is exactly because every line above them ended here.
    Writing the loop without this function and chaining `ip` directly would make the first
    blur detach the chain from the image and the eleven after it would compute a picture
    nobody can see.

    `_store_range` and not `set_display_range`, which is `image_plus.paste`'s finding at
    [#554](https://github.com/aseeber/PyFiji/issues/554): `ShortProcessor.snapshot` and
    `reset` fix the range through `findMinAndMax`, a method that does not touch the
    threshold, and `setMinAndMax` ends in `resetThreshold()`. This row's two
    `IJ.setAutoThreshold` calls are three statements above the loop and ij1 keeps their
    threshold across it.
    """
    imp.plane()[...] = out.pixels
    if out.dmin is not None and out.dmax is not None:
        imp._store_range(out.dmin, out.dmax)
    return imp.processor()


def java_div(numerator, denominator):
    """Java's `/` on two doubles, which answers an infinity rather than raising.

    `analyzeParticles:113-114` divides `sumArea` and `sumMean` by the particle count, and
    the count is 0 for any image small enough to drive in a test — so ij1 logs `0 NaN NaN`
    where Python would raise `ZeroDivisionError`. The division at `:113` is spared by `||`'s
    short-circuit and the one at `:114` is not, which is why the hazard is reachable here at
    all.

    **The fourth spelling of this in the tree**, and per-module is the convention rather than
    an oversight: `calibration_bar.java_div`, `scale_bar._jdiv` and `image_statistics._div`
    are the other three, each written where its own caller's zero comes from. Named here so
    that a ticket consolidating them finds all four.
    """
    if denominator == 0:
        if numerator == 0:
            return float("nan")
        return float("inf") if numerator > 0 else float("-inf")
    return numerator / denominator

#: `:15-28` — the twelve reference machines, `"time|name"`, in ij1's order. Data, and the
#: order is not the sort order: `rt.sort("Time")` (`:90`) re-sorts the table **as strings**
#: after this machine's own row is appended, which is why every time here is written to one
#: decimal with a leading space for the single digits (`:16-22`) — a string sort puts
#: `" 6.3"` before `"10.5"` only because the space sorts below the digits.
RESULTS = (
    " 6.3|Custom PC (AMD 9700X, Zen 5, 2024)",
    " 6.8|MacBook Pro (M3 Pro, 2023)",
    " 9.5|MacBook Pro (M1 Max, 2021)",
    "10.5|Custom PC (12th Gen Core i9, 2022)",
    "10.9|MacBook Air (M1, 2020, Native)",
    "17.2|iMac Pro (2017)",
    "18.1|MacBook Air (M1, 2020, Rosetta)",
    "22.8|Dell T7920 (Dual Xeon, 282GB RAM, 2018)",
    '24.7|27" iMac (Early 2015)',
    '29.7|13" MacBook Pro (Late 2015)',
    '29.7|15" MacBook Pro (Early 2013)',
    "62.3|Acer Aspire laptop (Core i5, 2014)",
)

#: `:29` — the side of the square image, and an **instance** field in ij1 too, which is why
#: `Benchmark.run` below reads `self.size`: a caller that wants the arm without 50 MB of
#: pixels lowers it, and `tests/test_benchmark.py` does.
DEFAULT_SIZE = 5000

#: Every loop that calls `showProgress`, with the count it contributes — the module
#: docstring's table, as data. `OPS` is the sum, so `:30`'s constant is derived here.
OPERATION_COUNTS = {
    "Particle analyzer": 3,       # :45-46
    "Median": 3,                  # :47-50
    "Unsharp Mask": 12,           # :51-54
    "Gaussian blur": 12,          # :57-60
    "Rotate": 18,                 # :62-66, i<360 step 20
    "Scale": 14,                  # :68-73
}

#: `:30`, `ops = 62` — **derived**, and the sum is the assertion. ij1 types the number and
#: nothing in ij1 checks it; here a loop count that moved would move this.
OPS = sum(OPERATION_COUNTS.values())

#: `:42` — the image `IJ.createImage` is asked for. The type string is what `NewImage.open`
#: parses, so `16-bit` picks `fillNoiseShort` and `noise` picks the fill.
IMAGE_TITLE = "Untitled"
IMAGE_TYPE = "16-bit noise"

#: `:41`, and the reason the whole row is reproducible. `Double.NaN` at `:43` puts the
#: generator back to unseeded, which `image_processor.set_random_seed` takes as a float NaN.
RANDOM_SEED = 12345

#: `:113`'s three constants — **the self-check, and the only assertion ij1 makes about its
#: own benchmark.** `analyzeParticles` compares them on the *first* of three passes
#: (`counter==1`) and logs the three numbers it got when any one disagrees.
#:
#: `PARTICLE_COUNT` is the one with corroboration outside this file:
#: `command-effects.tsv:400` records `rtn=1886`, which is the system `ResultsTable`'s row
#: count after the run, and the particle analyser writes one row per particle. So ij1's
#: hard-coded expectation and the reference's measured cell are the same number arrived at
#: two ways. The other two are the mean area and the mean grey of those 1886 particles and
#: nothing outside `Benchmark.java` states either — they are data here, typed to the digit.
PARTICLE_COUNT = 1886                                             # :113
MEAN_AREA = 5843.324496288441                                     # :113
MEAN_VALUE = 32637.72733693335                                    # :113

class Benchmark:
    """Benchmark, Benchmark.java:14-131. `PlugIn`, one row, three instance fields.

    `counter` is the operation number the status bar shows and `size` and `ops` are the two
    constants above. Instance fields in ij1 as well, so a fresh `Benchmark` per click starts
    at zero — which is what `:113`'s `counter==1` guard depends on: the self-check runs on the
    *first* particle analysis of a click and not on the fourth of a session.
    """

    def __init__(self):
        self.size = DEFAULT_SIZE                                      # :29
        self.ops = OPS                                                # :30
        self.counter = 0                                              # :31

    def run(self, arg):
        """run(String), Benchmark.java:33-93 — complete transcription.

        The argument is ignored in ij1: the props entry is a bare class name.
        When the front image is 512x512 and 24-bit RGB, delegates to `FilterBenchmark`
        (`ij/plugin/filter/Benchmark.java`, `:35-38`).

        **THE METHOD ENDED AT `:46` UNTIL [#642](https://github.com/aseeber/PyFiji/issues/642)
        AND NOW ENDS AT `:90`.** Everything between is `executer.run_with_options` twice and
        five `ImageProcessor` methods in four loops, all of them built — and the reason the
        tail was absent was never any of those: it was `:46` refusing, which made `:47-93`
        unreachable and therefore unwritten. The moment the floating paste landed, leaving
        them out would have made this method *return* where ij1 shows a window, which is the
        one failure mode `shortfall.NotTranscribed` exists to prevent. So the tail is here and
        `:90` carries the refusal.

        `:40`'s `t0` is taken, which it was not before: the old comment said *"the elapsed
        time is read at `:74` and printed at `:84` and `:92`, all below the refusal"*, and
        `:74` and `:84` are above it now. `time.monotonic()` where ij1 has
        `System.currentTimeMillis()`, which is `binner.Binner.run:30`'s spelling of
        `IJ.startTiming` and for its reason — the number is an elapsed interval and never an
        absolute instant, and `monotonic` is the clock that cannot step backwards under it.
        """
        from pyfiji.ij1 import executer

        # `WindowManager.getCurrentImage()` is an **attribute** here, not a method: see
        # `window_manager.WindowManagerState.current_image` on why the getter is not
        # reproduced as one.
        c_imp = WindowManager.current_image                            # :34
        if (c_imp is not None and c_imp.width == 512                  # :35
                and c_imp.height == 512 and c_imp.bit_depth() == 24):
            fb = FilterBenchmark()                                     # :36
            fb.setup("", c_imp)
            fb.run(c_imp.processor())
            return                                                     # :37
        IJ.show_status(f"Creating {self.size}x{self.size} 16-bit image")   # :39
        t0 = time.monotonic()                                          # :40
        image_processor.set_random_seed(RANDOM_SEED)                   # :41
        imp = IJ.create_image(IMAGE_TITLE, IMAGE_TYPE,                 # :42
                              self.size, self.size, 1)
        image_processor.set_random_seed(float("nan"))                  # :43
        imp.copy()                                                     # :44
        # `:45-46` is three passes and they differ in what they *reach*, so the loop is
        # written as ij1 writes it rather than unrolled: the first takes `ImagePlus.paste`'s
        # `copyBits` arm under the drive's `macroRunning` and the second and third take
        # `Roi.start_paste`'s, because `:99` and `:101` clear the flag. `counter==1`'s guard
        # at `:113` distinguishes them again and a reader checking either needs the loop.
        for _ in range(OPERATION_COUNTS["Particle analyzer"]):         # :45
            self.analyze_particles(imp)                                # :46
        for _ in range(OPERATION_COUNTS["Median"]):                    # :47
            executer.run_with_options("Median...", "radius=2", imp)    # :48
            self.show_progress("Median")                               # :49
        for _ in range(OPERATION_COUNTS["Unsharp Mask"]):              # :51
            executer.run_with_options("Unsharp Mask...",               # :52
                                      "radius=1 mask=0.60", imp)
            self.show_progress("Unsharp Mask")                         # :53
        # `:55-73` — the one stretch of this class ADR 0007 rewrites rather than copies.
        # See `write_back` on why every line of it ends in an assignment where ij1's ends
        # in a call.
        ip = imp.processor()                                           # :55
        ip, snapshot_pixels = image_processor.snapshot(ip)             # :56
        ip = write_back(imp, ip)
        for _ in range(OPERATION_COUNTS["Gaussian blur"]):             # :57
            ip = write_back(imp, image_processor.blur_gaussian(ip, 40))   # :58
            self.show_progress("Gaussian blur")                        # :59
        ip = write_back(imp, image_processor.reset(ip, snapshot_pixels))  # :61
        for angle in range(0, 360, 20):                                # :62
            ip = write_back(imp, image_processor.reset(ip, snapshot_pixels))   # :63
            ip = write_back(imp, image_processor.rotate(ip, angle))     # :64
            self.show_progress("Rotate")                               # :65
        scale = 1.2                                                    # :67
        for _ in range(OPERATION_COUNTS["Scale"]):                     # :68
            ip = write_back(imp, image_processor.reset(ip, snapshot_pixels))   # :69
            ip = write_back(imp, image_processor.scale(ip, scale, scale))      # :70
            self.show_progress("Scale")                                # :71
            scale = scale * 1.2                                        # :72
        elapsed = time.monotonic() - t0                                # :74
        rt = ResultsTable()                                            # :75
        rt.show_row_numbers(True)                                      # :76
        for row in RESULTS:                                            # :77
            columns = split(row, "|")                                  # :78
            rt.add_row()                                               # :79
            rt.add_value("Time", columns[0])                           # :80
            rt.add_value("Computer", columns[1])                       # :81
        rt.add_row()                                                   # :83
        # `IJ.d2s` and **not** `ResultsTable.d2s`, which is what this line said until
        # [#647](https://github.com/aseeber/PyFiji/issues/647) and is a difference a drive
        # can see: `ResultsTable.d2s` sends everything below `1/10^places` exponential
        # (`results_table.d2s`'s second boundary), so at one place a run that took 0.05 s
        # renders `5.000E-2` there and `0.1` here. The committed cell's two passes are 14.7
        # and 14.6 seconds and could not have shown it; `tests/test_utilities_rows.py`
        # drives this row at `size = 8`, where the elapsed time is under 0.1 s **every
        # time** — so the row that was held one statement short was also, for three
        # tickets, formatting this cell with the wrong function.
        t = d2s(elapsed, 1)                                            # :84
        if len(t) < 4:                                                 # :85
            t = " " + t
        rt.add_value("Time", t)                                        # :86
        threads = prefs.get_threads()                                  # :87
        suffix = f" THREAD{'S' if threads > 1 else ''})>>"             # :88
        rt.add_value("Computer", f"<<THIS MACHINE ({threads}{suffix}")  # :89
        rt.sort("Time")                                                # :90
        rt.show("Benchmark Results")                                   # :91
        IJ.show_status(f"!{d2s(elapsed, 1)} seconds to perform "       # :92
                       f"{self.counter} operations on a "
                       f"{self.size}x{self.size} 16-bit image")

    def analyze_particles(self, imp):
        """analyzeParticles, Benchmark.java:95-117 — **whole, and it runs once.**

        `showProgress` runs first (`:96`), so a click's first reported operation reaches the
        status bar and the progress bar before anything else happens.
        `IJ.show_progress_index`'s negative-index arm was built by #321 because this is the
        caller that needs it.

        THE THREE PASSES TAKE TWO DIFFERENT ARMS OF `:97`, AND BOTH ARE BUILT
        =====================================================================
        `run:45-46` calls this three times and all twenty-one statements run on every one of
        them as of [#642](https://github.com/aseeber/PyFiji/issues/642). The **second** and
        third nevertheless go down a different arm of `:97`'s `imp.paste()` than the first —
        a floating paste where the first blits — and what put `macroRunning` back to false
        between them is **this method's own `:99` and `:101`**:

            macroRunning = true;  Executer e = new Executer(command);  e.run();
            macroRunning = false;                           IJ.java:324-327

        `IJ.run(ImagePlus,String,String)` forwards to `IJ.run(String,String)` (`:410-420`),
        which clears the flag in its last three statements whatever it was before. So the
        drive that set `macroRunning` for the row sets it once, `:99`'s Gaussian blur clears
        it, and from `:100` onwards `IJ.isMacro()` is **false** for the rest of the click —
        which sends `ImagePlus.paste:2970` down the arm that parks a floating paste on the
        selection and snapshots the plane. **It had no transcription here from #304 to #642
        and it has one now**, and the arm is reachable on this row precisely because the
        image is never shown: `Roi.start_paste` refuses an image with a window and
        `Benchmark.java:42` is `IJ.createImage`.

        **WHAT THAT MEANS FOR `:98`, WHICH IS A TRACE AND NOT AN ASSUMPTION.** On the second
        and third passes `:97` moves **no pixel** — `startPaste` writes `Roi.clipboard` and
        takes a snapshot and nothing else — so `:98`'s `IJ.setAutoThreshold` measures the
        image as `:101`'s particle analyser left it on the pass before, not as the clipboard
        would have it. What lands the paste is `:99`: `PlugInFilterRunner.java:56` calls
        `roi.endPaste()` before `:57`'s `imp.lock()` and before the runner's own `SNAPSHOT`
        flag at `:109`, so the blur's first act is to commit the paste. `:100` then measures
        the pasted pixels and `:101` scans them. Three statements, two thresholds, and only
        the second of them sees what was pasted.

        **THAT IS WHY `:45-46` IS WRITTEN AS A LOOP AND NOT UNROLLED**, and the reason given
        when it was written — *"`counter==1`'s guard at `:113` distinguishes them"* — turned
        out to be the smaller of two. The passes differ in what they *reach*, not only in
        what they check, and a reader of an unrolled version would see three identical
        bodies where ij1 has one that behaves differently the second time it is entered.

        **FOUR TICKETS READ THE FORK AND EACH READ ONE PASS, AND THE FIFTH DROVE IT.**
        [#321](https://github.com/aseeber/PyFiji/issues/321) filed the row on the floating
        paste; [#527](https://github.com/aseeber/PyFiji/issues/527) moved it off, on the
        ground that *"both `command-effects.tsv:400` and `executer.run` drive this row with
        `macroRunning` set"* — true, and true of the first pass only;
        [#564](https://github.com/aseeber/PyFiji/issues/564) and
        [#621](https://github.com/aseeber/PyFiji/issues/621) then moved it twice more
        through `ParticleAnalyzer`'s arms, each time past a statement that clears the flag
        they were all standing on. #321's filing was right about the mechanism and its
        reason named the wrong driver; `command_survey`'s entry for it was **retired by
        #527**, [#638](https://github.com/aseeber/PyFiji/issues/638) put it back, and
        [#642](https://github.com/aseeber/PyFiji/issues/642) retired it a second time by
        building it. That ticket is the only one of the five that **drove** the method after
        it landed, and it is the only one whose filing was not a reading of the statement
        under the one that had just arrived.

        **The first pass's paste moves nothing, and that is derivable rather than lucky.**
        `run:44`'s `imp.copy()` runs with no selection, so the clipboard is the whole plane
        and carries no roi; `cr` is `(0,0,w,h)` and `r` is `None`, which takes `:2956`'s true
        arm, and with no window `srcRect` is the whole image and `w>=width` so the new
        selection is `(0,0,w,h)` exactly. `copyBits` then writes the plane back onto itself
        at the origin — and leaves a **rectangular selection on the image**, which is what
        `:101`'s particle analyser then scans and `:112` deletes.

        `:98` and `:100`'s `IJ.setAutoThreshold(imp, "Default")` is the `IJ.java:1502` arm
        built by [#555](https://github.com/aseeber/PyFiji/issues/555), and `:101`'s three
        option words are `CLEAR_WORKSHEET|OVERLAY|COMPOSITE_ROIS` — the last of which #621
        built and the middle of which #638 did.
        """
        # `executer` imports every command module at registration and this one is among
        # them, so the import is here rather than at the top — `particle_analyzer.analyze`'s
        # arrangement and for its reason.
        from pyfiji.ij1 import executer

        self.show_progress("Particle analyzer")                        # :96
        imp.paste()                                                    # :97
        IJ.set_auto_threshold(imp, "Default")                          # :98
        executer.run_with_options("Gaussian Blur...", "sigma=10", imp)  # :99
        IJ.set_auto_threshold(imp, "Default")                          # :100
        executer.run_with_options("Analyze Particles...",              # :101
                                  "clear overlay composite", imp)
        # `:102-103` — `Overlay overlay = imp.getOverlay(); int n = overlay.size();`,
        # **with no null test in ij1 and none here.** `ImagePlus.getOverlay()` answers null
        # when the analysis found nothing, so `:103` is a `NullPointerException` on an image
        # with no particle in it; `len(None)` is the same statement failing the same way.
        # Reproduced rather than guarded (ADR 0005): at `size = 5000` the threshold always
        # finds some, and at every size `tests/test_utilities_rows.py` drives it finds some
        # too, so the arm is ij1's and not reachable from this row either way.
        overlay = imp.overlay                                          # :102
        n = len(overlay)                                               # :103
        sum_area = 0.0                                                 # :104
        sum_mean = 0.0                                                 # :105
        for i in range(n):                                             # :106
            imp.set_roi(overlay[i])                                    # :107
            stats = imp.get_statistics()                               # :108
            sum_area += stats.area                                     # :109
            sum_mean += stats.mean                                     # :110
        # `:112` is `imp.resetRoi()`, which `ImagePlus.java:2241-2243` forwards to
        # `deleteRoi()` — one method here, because PyFiji's is the one ij1's delegates to.
        imp.delete_roi()                                               # :112
        # `:113-116`, and **both `/` are Java `double` divisions on a count that can be
        # zero.** `||` short-circuits in Java and in Python, so `n != PARTICLE_COUNT` being
        # true spares the divisions in `:113` — but `:114` then runs and divides anyway, on
        # exactly the `n` that was wrong. Any image small enough to drive in a test finds no
        # particle at all, so the log line is `0 NaN NaN` in ij1 and a `ZeroDivisionError`
        # here without `image_statistics._div`, which is that module's own transcription of
        # the same hazard.
        if self.counter == 1 and (n != PARTICLE_COUNT                  # :113
                                  or java_div(sum_area, n) != MEAN_AREA
                                  or java_div(sum_mean, n) != MEAN_VALUE):
            IJ.log(f"{n} {java_double_string(java_div(sum_area, n))} "  # :114
                   f"{java_double_string(java_div(sum_mean, n))}")
            self.error("Particle analyzer")                            # :115

    def show_progress(self, msg):
        """showProgress, Benchmark.java:119-124 — the status line and the moving dot.

            counter++;
            msg = msg.length()>1?" ("+msg+")":"";
            IJ.showStatus("!"+counter + "/"+ops+msg);
            IJ.showProgress(-counter, ops);

        Three things transcribed exactly:

        * **The `"!"` prefix**, which `IJ.showStatus` reads as *"this message outranks
          subordinate ones"* (`IJ.java`'s own comment, and the class's javadoc at `:9-12`
          says that is why it is here). PyFiji records the string as given, so the prefix is
          carried and nothing yet acts on it.
        * **`msg.length()>1`**, not `>0` — a one-character message is dropped and the
          parentheses with it. No caller passes one; transcribed because the test is not the
          obvious one.
        * **The negative index**, `IJ.showProgress(-counter, ops)`, which draws the operations
          as a moving dot rather than a filling bar. `IJ.show_progress_index` flattened that
          with an `abs()` until this ticket and its docstring said the arm stayed because
          nothing showed a dot; this class is the something.
        """
        self.counter += 1                                              # :120
        suffix = f" ({msg})" if len(msg) > 1 else ""                   # :121
        IJ.show_status(f"!{self.counter}/{self.ops}{suffix}")          # :122
        IJ.show_progress_index(-self.counter, self.ops)                # :123

    def error(self, msg):
        """error, Benchmark.java:126-128 — `IJ.log("Benchmark: "+msg+" error")`.

        **An `IJ.log` and not an `IJ.error`**, so a failed self-check does not interrupt the
        run: `:115` logs the three numbers it got and `:116` calls this, and the benchmark
        carries on and reports a time. Transcribed for that reason — a reader expecting a
        dialog from a method called `error` would misread `:113-116` as a hard stop.
        """
        IJ.log(f"Benchmark: {msg} error")                              # :127


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. ~~`MENU_GAPS` and no `MENU_ROWS` — `profiler`'s
#: shape.~~ **`MENU_ROWS` since [#647](https://github.com/aseeber/PyFiji/issues/647)**,
#: which built `ResultsTable.sort(String)`; this row was filed under five mechanisms in
#: five tickets and the fifth is the one that was a single statement.
#:
#: **The label is `Benchmark` and the class's javadoc calls the row `Run Benchmark`** (`:8`),
#: which `IJ_Props.txt` `utilities14` does not: it is `"Benchmark"`. The second javadoc in
#: this submenu to name a row that does not exist — `frame_commands`' says
#: `Plugins>Utiltiees>Recent Commands` — which is worth knowing before quoting one.
MENU_ROWS = {
    "Benchmark": "",                                   # IJ_Props.txt utilities14
}

MENU_COMMAND = Benchmark
