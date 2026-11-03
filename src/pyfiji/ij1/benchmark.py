"""TRANSCRIPTION — ij/plugin/Benchmark.java, `Plugins > Utilities > Benchmark`.

131 lines, one row, and it is the only row of `Plugins > Utilities` that moves pixels:
14766 ms and 14566 ms on the two specimens (`command-effects.tsv:400`), 62 operations on a
5000x5000 16-bit image. **`analyzeParticles` is transcribed whole and it runs whole once**;
the row stops on `run:45-46`'s **second** pass, at `:97`'s `imp.paste()`, by the floating
paste selection [#304](https://github.com/aseeber/PyFiji/issues/304) declared for
`Edit > Paste`.

**THE WALK HAS BEEN RE-FILED FOUR TIMES AND #321's FIRST FILING WAS THE RIGHT ONE.**
[#321](https://github.com/aseeber/PyFiji/issues/321) read `:97` as `ij.ImagePlus.paste`'s
floating selection. [#527](https://github.com/aseeber/PyFiji/issues/527) moved it off, on
the ground that *"both `command-effects.tsv:400` and `executer.run` drive this row with
`macroRunning` set"* — which is true, and true of the **first** pass only.
[#564](https://github.com/aseeber/PyFiji/issues/564) and
[#621](https://github.com/aseeber/PyFiji/issues/621) then moved it twice more through
`ParticleAnalyzer`'s arms, and [#638](https://github.com/aseeber/PyFiji/issues/638) built
the last of those and found the row standing where #321 had left it.

What none of the four read is that the row **turns the flag off itself**:
`IJ.run(ImagePlus,String,String)` forwards to `IJ.run(String,String)`, whose last three
statements are `macroRunning = false; Macro.setOptions(null); testAbort();`
(`IJ.java:325-329`). So `:99`'s Gaussian blur clears what the drive set, `ImagePlus.paste`
forks at `:2970` on `IJ.isMacro()`, and from `:100` onwards this row is not a macro. Driven
as a bare click it stops on the **first** pass instead — `counter==1` rather than `2` — and
the two drives differ by one operation and not by one mechanism. See `analyze_particles`.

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

WHAT IS NOT TRANSCRIBED, IN `run`'s OWN ORDER
=============================================
* `:35-38` — the delegate arm. A current image that is **512x512 and 24-bit** goes to
  `ij.plugin.filter.Benchmark`, a *different class* in a different package that PyFiji has no
  line of, and this class returns. Transcribed as a guard that raises by that class's name:
  neither specimen takes it (`command-effects.tsv:400`'s preconditions are 64x64x17 8-bit and
  96x64x16 16-bit), so the row is filed under the arm both cells measured —
  `ij1/printer.py`'s ruling for a class whose two arms refuse in two places.
* ~~`:98`, `:100` — `IJ.setAutoThreshold(imp, "Default")`, twice.~~ **BUILT AT
  [#555](https://github.com/aseeber/PyFiji/issues/555), by a ticket that never opened this
  file.** `Image ▸ Adjust ▸ Threshold...`'s `autoSetLevels` is
  `imp.setAutoThreshold("Default dark no-reset")`, which is the same static, so the
  nineteen lines and the three absences under them landed for a row whose committed cell
  grades the number they produce. This row's walk moves two statements, from `:98` to
  `:101`, and `NOT_TRANSCRIBED_SENTENCE` is re-pointed there.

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
  the five are built.~~ **All five are**, in `ij1/image_processor.py`, and the count was
  wrong rather than merely stale. What is **not** settled is the ADR 0007 consequence: ij1
  mutates one `ImageProcessor` through all five and the image holds that object, where a
  frozen `Plane` makes each of them a new value that has to be written back to the
  `ImagePlus`. `run:55-73` is unwritten here for that reason and not for a missing method.
* `:90` — **`ResultsTable.sort(String)`**, the one statement of `run` with nothing behind it.
  `rt.addValue(String,String)` puts string values in two columns and
  `results_table.ResultsTable.add_value` serves it, and `rt.show` is built; `sort` is not, and ij1
  sorts this table **as strings**, which is why `RESULTS` below is written to one decimal
  with a leading space.
* `:92` — the closing status line, the one line of this row a user reads at the end. The
  *call* is `IJ.show_status`, which this module makes twice; what is not transcribed is the
  elapsed time and the operation count it reports, both of which are below the refusal.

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
Which of the two is right about that install is a question only a launch can settle, and the
row cannot be asserted until it is.
"""
from __future__ import annotations

from pyfiji.ij1 import image_processor
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import java_double_string
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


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

#: The mechanism this row waits on. One sentence naming one mechanism,
#: `profiler.NOT_TRANSCRIBED`'s rule — the absences below it are in this module's docstring
#: and not in the refusal.
#:
#: **RE-POINTED BY [#638](https://github.com/aseeber/PyFiji/issues/638) TO THE MECHANISM
#: [#321](https://github.com/aseeber/PyFiji/issues/321) FILED IT ON.** It named
#: `IJ.setAutoThreshold` from #527 to #638 and said the row was *"two statements past this
#: sentence"*; it is three statements past it in the other direction. `analyzeParticles`
#: runs whole on `run:45-46`'s **first** pass and the **second** stops on `:97`, because
#: `:99`'s and `:101`'s own `IJ.run(ImagePlus,String,String)` clear `macroRunning` on the
#: way out (`IJ.java:327`) and `ImagePlus.paste:2970` forks on it. See `analyze_particles`.
NOT_TRANSCRIBED_SENTENCE = (
    "a floating paste selection on the second of Benchmark.run:45-46's three passes. "
    "analyzeParticles:97 is imp.paste() and ImagePlus.paste:2970 forks on IJ.isMacro(): "
    "the drive sets macroRunning, the first pass takes the copyBits arm and runs all "
    "twenty-one statements of the method, and then :99's and :101's own IJ.run(ImagePlus, "
    "String,String) each clear the flag in their last three statements (IJ.java:327) -- so "
    "from :100 onwards a click is no longer a macro and the second pass reaches "
    "Roi.startPaste, which ij1/image_plus.py's paste raises by name. Every one of the "
    "twenty other statements of analyzeParticles runs, and this module's docstring says "
    "which ticket paid each of them")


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
        """run(String), Benchmark.java:33-93 — ten statements, then the paste.

        The argument is ignored in ij1: the props entry is a bare class name.

        **The current-image guard is transcribed and its arm is not.** A 512x512 24-bit image
        sends the click to `ij.plugin.filter.Benchmark` (`:36`), a different class PyFiji has
        no line of, so this raises by that class's name rather than by the row's mechanism —
        the module docstring says why the row is filed under the other arm, and both committed
        cells are on it.
        """
        # `WindowManager.getCurrentImage()` is an **attribute** here, not a method: see
        # `window_manager.WindowManagerState.current_image` on why the getter is not
        # reproduced as one.
        c_imp = WindowManager.current_image                            # :34
        if (c_imp is not None and c_imp.width == 512                  # :35
                and c_imp.height == 512 and c_imp.bit_depth() == 24):
            raise NotTranscribed(
                "PyFiji has no ij.plugin.filter.Benchmark, the PlugInFilter this class "
                "delegates a 512x512 RGB image to (Benchmark.java:36) — a different class "
                "in ij/plugin/filter, and neither specimen of command-effects.tsv:400 "
                "reaches it")                                          # :36-37
        IJ.show_status(f"Creating {self.size}x{self.size} 16-bit image")   # :39
        # `:40`, `long t0 = System.currentTimeMillis()`. Not taken: the elapsed time is read
        # at `:74` and printed at `:84` and `:92`, all below the refusal, and a wall-clock
        # read inside a transcription is what `progress_bar.show`'s `now_ms` argument exists
        # to avoid.
        image_processor.set_random_seed(RANDOM_SEED)                   # :41
        imp = IJ.create_image(IMAGE_TITLE, IMAGE_TYPE,                 # :42
                              self.size, self.size, 1)
        image_processor.set_random_seed(float("nan"))                  # :43
        imp.copy()                                                     # :44
        # `:45-46` is three passes and the refusal is inside the first, so the loop is
        # written as ij1 writes it rather than unrolled: `counter==1`'s guard at `:113`
        # distinguishes them and a reader checking that needs the loop here.
        for _ in range(OPERATION_COUNTS["Particle analyzer"]):         # :45
            self.analyze_particles(imp)                                # :46

    def analyze_particles(self, imp):
        """analyzeParticles, Benchmark.java:95-117 — **whole, and it runs once.**

        `showProgress` runs first (`:96`), so a click's first reported operation reaches the
        status bar and the progress bar before anything else happens.
        `IJ.show_progress_index`'s negative-index arm was built by #321 because this is the
        caller that needs it.

        THE ROW STOPS ON THE **SECOND** PASS, AND THE STATEMENT THAT STOPS IT IS `:101`
        ===============================================================================
        `run:45-46` calls this three times and all twenty-one statements of it run on the
        first. The second call stops on `:97`'s `imp.paste()`, by the floating paste
        selection — and what put `macroRunning` back to false between the two is **this
        method's own `:99` and `:101`**:

            macroRunning = true;  Executer e = new Executer(command);  e.run();
            macroRunning = false;                           IJ.java:324-327

        `IJ.run(ImagePlus,String,String)` forwards to `IJ.run(String,String)` (`:410-420`),
        which clears the flag in its last three statements whatever it was before. So the
        drive that set `macroRunning` for the row sets it once, `:99`'s Gaussian blur clears
        it, and from `:100` onwards `IJ.isMacro()` is **false** for the rest of the click —
        which sends `ImagePlus.paste:2970` down the arm with no transcription here.

        **THAT IS WHY `:45-46` IS WRITTEN AS A LOOP AND NOT UNROLLED**, and the reason given
        when it was written — *"`counter==1`'s guard at `:113` distinguishes them"* — turned
        out to be the smaller of two. The passes differ in what they *reach*, not only in
        what they check, and a reader of an unrolled version would see three identical
        bodies where ij1 has one that behaves differently the second time it is entered.

        **FOUR TICKETS READ THE FORK AND EACH READ ONE PASS.**
        [#321](https://github.com/aseeber/PyFiji/issues/321) filed the row on the floating
        paste; [#527](https://github.com/aseeber/PyFiji/issues/527) moved it off, on the
        ground that *"both `command-effects.tsv:400` and `executer.run` drive this row with
        `macroRunning` set"* — true, and true of the first pass only;
        [#564](https://github.com/aseeber/PyFiji/issues/564) and
        [#621](https://github.com/aseeber/PyFiji/issues/621) then moved it twice more
        through `ParticleAnalyzer`'s arms, each time past a statement that clears the flag
        they were all standing on. #321's filing was right about the mechanism and its
        reason named the wrong driver; `command_survey`'s entry for it was **retired by
        #527** and [#638](https://github.com/aseeber/PyFiji/issues/638) puts it back.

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

#: The one label this class answers. `MENU_GAPS` and no `MENU_ROWS` — `profiler`'s shape.
#:
#: **The label is `Benchmark` and the class's javadoc calls the row `Run Benchmark`** (`:8`),
#: which `IJ_Props.txt` `utilities14` does not: it is `"Benchmark"`. The second javadoc in
#: this submenu to name a row that does not exist — `frame_commands`' says
#: `Plugins>Utiltiees>Recent Commands` — which is worth knowing before quoting one.
MENU_GAPS = {
    "Benchmark": NOT_TRANSCRIBED_SENTENCE,             # IJ_Props.txt utilities14
}
