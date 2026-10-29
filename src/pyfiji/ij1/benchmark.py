"""TRANSCRIPTION — ij/plugin/Benchmark.java, `Plugins > Utilities > Benchmark`.

131 lines, one row, and it is the only row of `Plugins > Utilities` that moves pixels:
14766 ms and 14566 ms on the two specimens (`command-effects.tsv:400`), 62 operations on a
5000x5000 16-bit image. **Eleven statements of it are transcribed and the twelfth is
`IJ.setAutoThreshold(imp, "Default")`** (`:98`).

**It was ten and `imp.paste()`, and the re-file is
[#527](https://github.com/aseeber/PyFiji/issues/527)'s rather than a correction of
[#321](https://github.com/aseeber/PyFiji/issues/321).** That ticket read `:97` as
`ij.ImagePlus.paste`'s floating selection — the mechanism
[#304](https://github.com/aseeber/PyFiji/issues/304) declared for `Edit > Paste` — and was
right about the arm a *click* takes. `ImagePlus.paste` forks at `:2970` on `IJ.isMacro()`,
and both `command-effects.tsv:400` and `executer.run` drive this row with `macroRunning`
set, so under the drive that graded it the paste completes and the row stops one statement
later. The floating selection is still absent and this row can still reach it; what changed
is which absence comes first. See `analyze_particles` for both arms.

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

  **[#621](https://github.com/aseeber/PyFiji/issues/621) built that class and this row moved
  by one word of the same string.** The `composite` arm runs — driving `"clear composite"`
  through `executer.run_with_options` on the 16-bit specimen now completes — and `"overlay"`
  stops it one statement later, at `:937`'s `showOverlay`, which is
  `particle_analyzer.NOT_TRANSCRIBED["show"]`: seven output images, `drawParticle`
  (`:1012-1021`) and the five `draw*` methods under it. **Three consecutive tickets have now
  priced this row by the thing *under* it, named the thing correctly, and been wrong about
  the distance** — #527 moved it off `ImagePlus.paste`, #564 off `ParticleAnalyzer` the
  class, #621 off `ThresholdToSelection` the class — and each time what stopped it next was
  another arm of the row that was already running. The lead is unchanged for the reason #615
  gave, and `NOT_TRANSCRIBED_SENTENCE`'s tail is re-pointed from `composite` to `show`.
* `:102-116`— the overlay walk, `imp.getStatistics()` and the guard that compares three
  constants against it. `ij.process.ImageStatistics` is named in `ij1/fft.py`'s and
  `ij1/analyzer.py`'s headers as the engine PyFiji has not built.
* `:48`, `:52` — `Median...` is built (`ij1/rank_filters.py`, nine of ten rows run since
  [#328](https://github.com/aseeber/PyFiji/issues/328) and **all ten** since
  [#556](https://github.com/aseeber/PyFiji/issues/556)) and `Unsharp Mask...` is not: there
  is no `ij1/unsharp_mask.py`.
* `:56-73` — `ip.snapshot`, `ip.blurGaussian`, `ip.reset`, `ip.rotate`, `ip.scale`. Two of the
  five are built.
* `:75-91` — the results table. `rt.addValue(String, String)` puts **string** values in two
  columns and `rt.sort("Time")` sorts on one of them; `ij1/results_table.py` is dense by
  decision and has neither, and `rt.show` wants the displayed table
  `ResultsTable.setDefaultHeadings` is declared for
  ([#327](https://github.com/aseeber/PyFiji/issues/327)).
* `:92` — the closing status line, the one line of this row a user reads at the end. The
  *call* is `IJ.show_status`, which this module makes twice; what is not transcribed is the
  elapsed time and the operation count it reports, both of which are below the refusal.
"""
from __future__ import annotations

from pyfiji.ij1 import image_processor
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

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

#: The mechanism this row waits on. One sentence naming one mechanism,
#: `profiler.NOT_TRANSCRIBED`'s rule — the four absences below it are in this module's
#: docstring and not in the refusal.
NOT_TRANSCRIBED_SENTENCE = (
    "IJ.setAutoThreshold's stack arm and its null-method arm, the two of IJ.java:1492-1510 "
    "that #555 left: :1512's private static setStackThreshold, and :1507's "
    "ip.setAutoThreshold(ISODATA2, RED_LUT) fallback. Benchmark.analyzeParticles:98 and "
    ":100 take NEITHER — they pass \"Default\", which is the :1502 arm #555 built — so this "
    "row is two statements past this sentence, and :101's own options string now stops it "
    "inside a row that runs, on the Show: arm of ij1/particle_analyzer's NOT_TRANSCRIBED. "
    "The queue cannot be re-pointed at either: a command string is not an edge in ij1's "
    "call graph. See the entry in command_survey.MECHANISM_NAMES for the price of that "
    "re-filing")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `profiler._refuse`'s contract; see `thread_lister._refuse`.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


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
        """analyzeParticles, Benchmark.java:95-117 — and it stops on its **third** statement.

        `showProgress` runs first (`:96`) and is transcribed, so a click's **first reported
        operation reaches the status bar and the progress bar** before the row refuses. That
        is deliberate rather than incidental: it is the one part of this row's observable
        PyFiji can produce, and `IJ.show_progress_index`'s negative-index arm was built by
        #321 because this is the caller that needs it.

        **`:97`'s `imp.paste()` ran in #321's reading of this method and does not stop it
        any more**, and the two arms of `ImagePlus.paste`'s `:2970` fork are both visible
        from here, one statement apart:

        * Driven through `executer.run` — which sets `macroRunning` as `IJ.java:324-327`
          does, and which is how `tools/command_effects.js` took `command-effects.tsv:400` —
          the paste is a `copyBits` and this method goes on to `:98`, where it refuses by
          `IJ.setAutoThreshold`.
        * Driven as a *click* (`executer.do_command`, or a bare `Benchmark().run("")`),
          `IJ.isMacro()` is false and `ImagePlus.paste` refuses by the floating selection
          instead — which is where #321 filed the whole row.

        So the mechanism this row waits on depends on how it is driven, and the declaration
        follows the drive that produced its cell. `tests/test_utilities_rows.py` asserts both
        arms rather than picking one.

        **The paste itself moves nothing, and that is derivable rather than lucky.** `:44`'s
        `imp.copy()` runs with no selection, so the clipboard is the whole plane and carries
        no roi; `cr` is `(0,0,w,h)` and `r` is `None`, which takes `:2956`'s true arm, and
        with no window `srcRect` is the whole image and `w>=width` so the new selection is
        `(0,0,w,h)` exactly. `copyBits` then writes the plane back onto itself at the
        origin.
        """
        self.show_progress("Particle analyzer")                        # :96
        imp.paste()                                                    # :97
        _refuse()                                                      # :98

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
