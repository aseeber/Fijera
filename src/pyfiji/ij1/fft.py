"""TRANSCRIPTION — ij/plugin/FFT.java, every arm that is not the transform.

`ij.plugin.FFT` backs five rows of `Process > FFT` — `fft`, `inverse`, `redisplay`,
`options` and `swap` (`IJ_Props.txt:311-314,319`, keys `fft01`-`fft04` and `fft09`) — and
[#324](https://github.com/aseeber/PyFiji/issues/324) is the ticket for all five.

THREE OF THE FIVE NEVER REACH THE TRANSFORM, AND THE REFERENCE PROVED IT FIRST
==============================================================================

The Fast Hartley Transform is 662 lines of `ij/process/FHT.java` and PyFiji has none of
it, which reads like a ticket that owes an engine before it can answer anything. It is
not, and `docs/wayfinder/command-effects.tsv:316-323` is where that was already written
down — before this module existed, from a running Fiji:

    Inverse FFT                 THREW  log=FFT: Frequency domain image required
    Redisplay Power Spectrum    THREW  log=FFT: Frequency domain image required
    Swap Quadrants              OK on specimen a; THREW `Image must be square` on b
    FFT Options...              (empty cell — the fork's other arm)
    FFT                         OK, a 16x16 power spectrum

Three of those outcomes are **the whole of what ij1 does** on any image PyFiji can put in
front of them, and all three run here. `Inverse FFT` and `Redisplay Power Spectrum` both
end at `imp.getProperty("FHT")` returning null (`:91-93`, `:451-453`), and that property
has exactly one writer in the whole of ij1 — `doForwardTransform`'s `:290`.
`Swap Quadrants` is four crops and four inserts (`:458-477`), and its cell agreed with this
transcription on the first run: `d3ad2131` before and `4f892ae8` after, on all 17 slices of
specimen a, with the *Image must be square* error and an unmoved `img.px` on b.

So the engine gates **one** row of five. The fifth is a dialog, and it turned out to be the
expensive one — see below.

TWO MECHANISM NAMES, AND THE SECOND IS A DIALOG PYFIJI CANNOT LAY OUT
=====================================================================

`FFT Options...` is `setInsets`, `addMessage`, six `addCheckbox` calls and `addHelp`
(`:493-507`). Every widget of it is transcribed and every answer it takes back is a
`getNextBoolean` PyFiji has. It still refuses, and the reason is one line of
`ij1/generic_dialog.arrange_grid`:

    a Label spanning 2 columns needs 90px where they give 0px; GridBagLayout's
    column-growth pass is not transcribed because no measured ij1 dialog reaches it

ij1 gives **every** widget of a `GenericDialog` `gridwidth = 2` except a label/field pair
(`GenericDialog.java:558` for a checkbox, and `addMessage`'s own), so a dialog with no
`addNumericField`, `addStringField` or `addChoice` has no single-column cell at all — and
`arrange_grid` takes each column's width from the widest single-column cell in it, which
leaves both columns 0 px wide. Its refusal then fires on the first spanning cell. A real
`GridBagLayout` grows the columns; PyFiji raises rather than inventing a distribution rule,
which is `generic_dialog.py:576-581`'s own ruling and is not this ticket's to overturn:
closing it wants a measured dialog geometry, and no committed reference has one.

**`arrange_grid`'s comment calls that growth *"the growth ij1 never needs"* and it is
false**, which is this ticket's second finding. ij1 needs it for every fieldless dialog,
and `Image > Overlay > Add Selection...` already reaches it: `overlay_commands.py:467-470`
builds a `No Selection` dialog out of one message and one checkbox, on an arm its own
docstring calls *"still built"*, and that dialog raises here for exactly the reason this one
does — measured the same way, 279 px needed where the columns give 0.

That row is #288's and not this ticket's to re-verdict, so it is written down rather than
changed. What #324 does is name the absence: `FFT Options...` is the first row in the
backlog to refuse on it, and `command_survey.MECHANISM_NAMES` declares it from today.

**Why this row is not `BUILT_LABELS` with a raise inside it, where `animator`'s four
hyperstack arms are.** Those rows do their whole job on a plain stack and refuse on a shape
PyFiji cannot show; this one has no arm a click can take. The macro arm *does* run —
`GenericDialog.show_dialog` returns at `:1509-1512` before it lays anything out, so the
empty cell the reference recorded is reproduced exactly — but a row whose only interactive
path raises is not a row that runs, and calling it built would put a black label on a menu
row that cannot answer. `tests/test_fft.py` asserts both halves.

WHAT THE ONE REFUSAL WAITS ON, AND WHY THE QUEUE'S PROMISE IS ONLY TRUE OF THE THIRD
====================================================================================

`FFT` is `MENU_GAPS`' single entry and it names `ij.process.FHT`, because that is the
**first** absent collaborator on its path: `newFHT(ip)` at `:101`. It is not the only one,
and the mechanism queue's standing promise — *a row that names its mechanism turns green
the day the mechanism lands* — is not true of this row. Three absences stand on the
`fft` arm, in the order a click meets them:

  1. **`GUI.showCompositeAdvisory`** (`:60-63`), for a composite image only.
     `ij1/gui.py:71` has named it *NOT TRANSCRIBED (needs composite images)* since #29, so
     this module adds no name for it; `_refuse("composite")` is the door.
  2. **`ij.process.FHT`** (`:101`, `newFHT` → `new FHT(pad(ip))`), for every image. This is
     the declared mechanism.
  3. **`ij.process.ImageStatistics`**, twice. `pad` reads
     `ImageStatistics.getStatistics(ip, MEAN, null)` for the fill value of a padded border
     (`:348`) — reached only when the image is not already a square power of two — and
     `doForwardTransform` reads `ps.getStats().mean` into `fht.powerSpectrumMean` two
     statements after the window is shown (`:289`). The second is unconditional.

So landing the FHT alone leaves this row one `getStats()` short, and #327's finding is the
reason that is worth saying out loud rather than leaving for the next iteration to
discover: *three other tickets name the statistics engine as what stands between PyFiji
and a measurement*, and the queue is not a promise that one name is one row's whole debt.
`ij.process.ImageStatistics` is named **here** and not in
`command_survey.MECHANISM_NAMES`, for that table's own rule: a name there with no row
refusing on it is dead vocabulary, and no row of this class refuses on the engine first.

THE ONE PLACE THE TRANSFORM IS NAMED ON A ROW THAT RUNS, AND IT IS DEAD CODE
===========================================================================

`swapQuadrants(ImageStack)` opens with

    FHT fht = new FHT(new FloatProcessor(1, 1));

(`:480`) and never reads `fht` again. A transcription that took that line literally would
raise `NotTranscribed` out of `Swap Quadrants` — a row `command-effects.tsv` measured as
`OK` — so the line is omitted here rather than transcribed, and this paragraph is the
citation for the omission. It is harmless in ij1: `FHT(ImageProcessor)` is a
`FloatProcessor` copy and a `resetRoi` (`FHT.java:45-49`), with no power-of-two check in
the constructor at all (`powerOf2Size` is a separate method, `:57-61`), so a 1x1
`FloatProcessor` builds without complaint.

**This is the shape `docs/wayfinder/the-claim-and-the-row.md` is about, inverted.** The
usual defect is a refusal wider than the absence; this would have been an absence
transcribed into a row it does not reach. Both come from reading a class by its imports.

WHY `swapQuadrants` NEEDS NO ROI AND `resetRoi` IS NOT A LOSS
=============================================================

ij1's `:462-474` is `setRoi`/`crop` four times and a closing `resetRoi()`. ADR 0007 gave
PyFiji no processor-level ROI — `image_processor.Plane` says so in as many words — and
`image_processor.crop(plane, rect)` takes the rectangle directly, so the pair collapses to
one call and the `resetRoi` has nothing to reset. That the *image's* selection survives
the row is measured, not assumed: specimen a's cell keeps `img.roi=0:32,32,16,16` across
the swap and reports `img.px` as its only change, which is what a processor-level ROI being
a different thing from `ImagePlus.roi` looks like from outside.

TWO STATICS THAT OUTLIVE THE ROW, AND FOUR THAT ARE NOT PREFERENCES
===================================================================

`displayRawPS`, `displayFHT`, `displayComplex`, `displayFFT`, `doFFT` and `reuseWindow`
(`:26-31`) are plain statics with no `Prefs` behind them — this class reads no preference
and writes none, which makes it the rare options dialog whose answers die with the
session. `fileName` (`:32`) is the seventh and is written by `doForwardTransform` alone, so
it stays `None` here until the engine lands. `reset()` below is not ij1's; see it.

The instance/static split at `:486-492` and `:517-523` is
`docs/wayfinder/the-macro-fork.md`'s subject and it is why `FFT Options...`' measured cell
is **empty**: under `Macro.getOptions()` every checkbox reads false (`GenericDialog.java:
1347-1350`), so `iDoFFT` is false at `:516` and `run` returns at `:56` having transformed
nothing. `tools/empty_cells.py`'s ruling for the row said exactly that before this module
existed and this transcription agrees with it.

**And the fork's guard is `IJ.isMacro()`, which the harness's own arm makes false.**
`IJ.isMacro` is `macroRunning || Interpreter.getInstance()!=null` (`IJ.java:440-442`), and
`Macro.setOptions` on a thread sets neither — so the reference's run took the *interactive*
fork of `:486-492` and `:517-523` while `GenericDialog` took the *macro* fork of its own
reads. The consequence is measured and is #222's shape: every one of the five statics came
back **false**, including `displayFFT`, which starts true. So one scripted click leaves that
Fiji session unable to show a `FFT of...` window until something sets it back. Reproduced
here, and `reset()` is what keeps it from leaking between tests.
"""
from __future__ import annotations

from pyfiji.ij1 import generic_dialog, image_processor, shortfall
from pyfiji.ij1.ij import IJ, URL2
from pyfiji.ij1.image_plus import COLOR_RGB

#: **The base class and not a subclass**, which is `rank_filters`' and `commands`'
#: arrangement and the list `tests/test_refusal_hierarchy.py` keeps closed. What refuses
#: here is a whole absent class and a dialog PyFiji cannot draw, both sayable in
#: `NotTranscribed`'s own words; a subclass would be a name with nothing behind it.
NotTranscribed = shortfall.NotTranscribed

#: `displayRawPS`, `displayFHT`, `displayComplex`, `FFT.java:26-28` — public statics with
#: no initialiser, so `false`. Read by `doForwardTransform` (`:251,260,268`) and by
#: `showDialog` on the non-macro fork.
DISPLAY_RAW_PS = False
DISPLAY_FHT = False
DISPLAY_COMPLEX = False

#: `displayFFT`, `:29` — the one of the six that starts **true**, and the reason a click
#: with every box left alone still gets a `FFT of...` window.
DISPLAY_FFT = True

#: `doFFT`, `:30`. False, and it is what makes `FFT Options...` a dialog rather than a
#: transform: `run` turns `options` into `fft` only when this comes back true (`:53-54`).
DO_FFT = False

#: `reuseWindow`, `:31`. Read at `:283` inside the refused arm, and written by the dialog,
#: so it is observable from a built row and used only by an unbuilt one.
REUSE_WINDOW = False

#: `fileName`, `:32` — a public static String ij1's own `FFT Filter` example reads back.
#: Written at `:107` only, which is inside the refusal, so it stays `None`.
FILE_NAME = None


def reset():
    """Not ij1's — statics that outlive a row have no reset there, and tests need one.

    All six of the dialog's answers plus `fileName`, which is
    [#222](https://github.com/aseeber/PyFiji/issues/222)'s shape: a test that drives
    `options` and ticks a box would otherwise hand the next test a class that transforms
    on `FFT Options...`. `animator.reset`'s docstring is the precedent and its rule holds
    here too — nothing in another module is reset from this one.
    """
    global DISPLAY_RAW_PS, DISPLAY_FHT, DISPLAY_COMPLEX, DISPLAY_FFT
    global DO_FFT, REUSE_WINDOW, FILE_NAME
    DISPLAY_RAW_PS = DISPLAY_FHT = DISPLAY_COMPLEX = False
    DISPLAY_FFT = True
    DO_FFT = REUSE_WINDOW = False
    FILE_NAME = None


#: The absences this class waits on, as noun phrases that slot into `NeedsMechanism`'s
#: *"PyFiji has no X yet"* (`executer.py:895`). **Phrased as the mechanism and never as
#: this class**, which is `gel_analyzer.NOT_TRANSCRIBED`'s contract: the class is
#: transcribed from today, so `NotBuilt`'s *"ij1 answers this row with ij.plugin.FFT"*
#: would be a lie about every one of the five rows.
#:
#: `forward` and `options` are the two `MENU_GAPS` values. Of the other two, `fht_inverse`
#: and `complex_inverse` are two branches of the **built** `Inverse FFT` — which is
#: `animator._hyperstack_fog`'s arrangement and #141's point restated: a built label is not a
#: built method. `composite` is the odd one: it sits on the `fft` arm, above `forward`, and is
#: reachable only from `run("options")`' fall-through — a path the registry no longer offers,
#: since both of those labels refuse. It is written out rather than folded into `forward`
#: because the two are different absences and `ij1/gui.py` has been carrying the first
#: since #29.
#:
#: **There is no entry for `redisplayPowerSpectrum:454-455`, and that is deliberate**:
#: `redisplay_power_spectrum`'s docstring is where that absence is named, because a `_refuse`
#: call nothing can reach would be a line doing nothing while its sentence claims a
#: mechanism.
NOT_TRANSCRIBED = {
    "forward": (
        "ij.process.FHT, the Fast Hartley Transform itself — newFHT(ip) at FFT.java:101 "
        "constructs one for every image and doForwardTransform:250 transforms it. That is "
        "the first absence on this row and not the last: pad(:348) reads "
        "ImageStatistics.getStatistics(ip, MEAN, null) for the fill value of a border, and "
        ":289 reads ps.getStats().mean into fht.powerSpectrumMean two statements after the "
        "window is shown, so an ij.process.ImageStatistics nothing in ij1/ builds gates "
        "this row as well. The engine is named because it is the collaborator a walk of "
        "ij1's classes finds first"),
    "options": (
        "GridBagLayout's column-growth pass, which every widget of this dialog needs and "
        "no field of it supplies. ij1 gives a checkbox gridwidth 2 (GenericDialog.java:558) "
        "and a message the same, so FFT Options...' seven widgets are all spanning and "
        "ij1/generic_dialog.arrange_grid -- which takes a column's width from the widest "
        "single-column cell in it -- leaves both columns 0px wide and refuses on the first "
        "of them (generic_dialog.py:604-619). Only a label/field pair gives a column a "
        "width, and this dialog has no addNumericField, addStringField or addChoice. The "
        "macro arm runs: GenericDialog.show_dialog returns at :1509-1512 before it lays "
        "anything out, which is the empty cell the reference recorded"),
    "composite": (
        "GUI.showCompositeAdvisory, the advisory ij1 puts in front of a composite image "
        "before it transforms one (FFT.java:60-63). ij1/gui.py has carried it as NOT "
        "TRANSCRIBED since #29 for the reason it still gives — it needs composite images "
        "— and this is its first caller"),
    "fht_inverse": (
        "ij.process.FHT, which doFHTInverseTransform:527 constructs directly from the "
        "displayed pixels rather than off a property — new FHT(imp.getProcessor()."
        "duplicate(), true) — and then inverse-transforms. Reachable only from an image "
        "titled \"FHT of ...\", which is a title only doForwardTransform:263 writes"),
    "complex_inverse": (
        "ij.process.FHT, which doComplexInverseTransform reaches through c2c2DFFT:577 for "
        "a two-slice stack whose first slice is labelled Real. The complex-to-complex "
        "arithmetic at :597-611 is transcribable arithmetic; what it writes into is an "
        "FHT's own pixel array and what runs it is fht.inverseTransform()"),
}


def _refuse(key: str):
    """One raiser, so the class door and the row door say the same sentence.

    `rank_filters._refuse`'s contract, repeated for its reason: `MENU_GAPS` hands its value
    to `NeedsMechanism`, which wraps it in *"PyFiji has no ... yet"*, and a second spelling
    inside the method body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[key]} yet")


# ---------------------------------------------------------------------------
# The quadrant swap. `:458-483`, and the whole of what `Swap Quadrants` is.
# ---------------------------------------------------------------------------

def swap_quadrants(plane):
    """`swapQuadrants(ImageProcessor)`, FFT.java:458-477 — **and it mutates in place**.

    Four crops and four inserts, exchanging quadrant 1 with 3 and 2 with 4:

        size = ip.getWidth()/2
        ip.setRoi(size,0,size,size); t1 = ip.crop()
        ip.setRoi(0,size,size,size); t2 = ip.crop()
        ip.insert(t1,0,size); ip.insert(t2,size,0)
        ip.setRoi(0,0,size,size); t1 = ip.crop()
        ip.setRoi(size,size,size,size); t2 = ip.crop()
        ip.insert(t1,size,size); ip.insert(t2,0,0)
        ip.resetRoi()

    **`size` is integer division, so an odd width keeps its middle row and column.**
    `FFT.run`'s only guard is `width==height` (`:69`), which a 5x5 image passes — and
    `size` is then 2, so the swap moves the outer 4x4 and leaves row 2 and column 2 exactly
    where they were. Nothing in ij1 says so and the arithmetic is the only place it is
    written down, which is why `tests/test_fft.py` sweeps odd sizes beside even ones.

    `insert` is `copyBits(.., COPY)` (`ImageProcessor.java:1703-1705`) and PyFiji's writes
    `dst.pixels` in place (`byte_processor.copy_bits`' closing paragraph), so a `Plane` over
    a view of an `ImagePlus`' planes is modified through it — which is what makes the stack
    arm below a loop with no write-back step, exactly as ij1's is.

    Returns nothing, because ij1's returns nothing and the pixels are the answer.
    """
    size = plane.width // 2                                     # :461
    t1 = image_processor.crop(plane, (size, 0, size, size))      # :462-463
    t2 = image_processor.crop(plane, (0, size, size, size))      # :464-465
    image_processor.insert(plane, t1, 0, size)                   # :466
    image_processor.insert(plane, t2, size, 0)                   # :467
    t1 = image_processor.crop(plane, (0, 0, size, size))         # :468-469
    t2 = image_processor.crop(plane, (size, size, size, size))   # :470-471
    image_processor.insert(plane, t1, size, size)                # :472
    image_processor.insert(plane, t2, 0, 0)                      # :473
    # :474 — `ip.resetRoi()`. A `Plane` has no ROI to reset (ADR 0007); see the header.


def swap_quadrants_stack(imp):
    """`swapQuadrants(ImageStack)`, FFT.java:479-483 — **minus its first line**.

    ij1's is

        FHT fht = new FHT(new FloatProcessor(1, 1));
        for (int i=1; i<=stack.size(); i++) swapQuadrants(stack.getProcessor(i));

    and `fht` is never read. The header says why that line is omitted rather than
    transcribed: taking it literally would refuse a row the reference measured as `OK`.

    **Every slice, not the shown one.** So `Swap Quadrants` on specimen a moves all 17
    slices, which is why its cell's `img.px` is a whole-stack digest that changed rather
    than one plane's.
    """
    for i in range(1, imp.stack_size() + 1):                    # :481
        c, z, t = imp.position_from_index(i)
        swap_quadrants(imp.processor(c, z, t))                  # :482


class FFT:
    """FFT, FFT.java:23-613. `run(arg)` dispatches on the argument."""

    def __init__(self):
        #: `:41` — set by the two static entry points (`forward`, `inverse`) and read by
        #: `run` when it is not null (`:58-59`). PyFiji reaches `run` from the registry
        #: only, so this is always None on the way in.
        self.imp = None
        self.imp2 = None
        #: `:42-46`. `stack_size` and `slice` feed `showStatus`' progress text alone
        #: (`:358-362`); `padded`, `original_width` and `original_height` are `pad`'s and
        #: are inside the refusal.
        self.padded = False
        self.original_width = 0
        self.original_height = 0
        self.stack_size = 1
        self.slice = 1
        #: `:47` — false only on the two static call paths, both of which are `ij.process.
        #: FHT`'s and neither of which PyFiji can reach.
        self.show_output = True
        #: `:35-39`, the instance copies the macro fork writes. Seeded from the statics by
        #: `show_dialog` on the interactive arm and left at the class default on the macro
        #: arm — which is the fork, and `:511-516` overwrites all five either way.
        self.i_display_raw_ps = False
        self.i_display_fht = False
        self.i_display_complex = False
        self.i_display_fft = False
        self.i_do_fft = False

    def run(self, arg):
        """FFT.run, FFT.java:50-117 — the dispatch, and where each of the five stops.

        The order is the finding. `options` is handled *first* and can rewrite `arg` to
        `fft` (`:51-57`), so the options row owns the forward transform's whole path when
        its last checkbox is ticked; `redisplay` and `swap` return before the processor is
        ever fetched (`:64-75`); `inverse`'s two special cases are tested before its
        general one (`:76-85`); and everything left falls into the `getProperty("FHT")`
        block that decides forward from inverse (`:86-109`).

        **`IJ.showProgress(1.0)` at `:110` and the `IJ.recording()` block at `:111-116`
        are unreachable here**, because the only route to them is through
        `doForwardTransform` or `doInverseTransform` and both are refused. So PyFiji's
        absent `Recorder` is not a gap of this class — the same reading
        `animator.set_slice` took of its own `:377-381`.
        """
        if arg == "options":                                      # :51
            self.show_dialog()                                    # :52
            if self.i_do_fft:                                     # :53
                arg = "fft"                                       # :54
            else:
                return                                            # :55-56
        if self.imp is None:                                      # :58
            self.imp = IJ.get_image()                             # :59
        imp = self.imp
        # `:60` is `imp.isComposite()`, which is four terms rather than one
        # (`ImagePlus.java:3107-3109`): the flag, at least one channel, not RGB, and the
        # subclass — and ADR 0007 folded `CompositeImage` into `ImagePlus`, so
        # `imp.composite` is that last term as well as the first. `generic_dialog.
        # add_preview_checkbox` spells the same test with the flag alone; the other two
        # terms are written out here because they cost a line and an RGB image reaching a
        # composite advisory would be a divergence nothing else in the tree could see.
        if (arg == "fft" and imp.composite and imp.n_channels >= 1
                and imp.image_type != COLOR_RGB):                 # :60
            # `GUI.showCompositeAdvisory(imp, "FFT")` — a dialog with a *Do not show
            # again* box whose answer is a preference. Reachable only through the
            # `options` fall-through, since `fft` itself is `MENU_GAPS`'.
            _refuse("composite")                                  # :61-62
        if arg == "redisplay":                                    # :64
            self.redisplay_power_spectrum()                       # :65
            return                                                # :66
        if arg == "swap":                                         # :68
            if imp.width == imp.height:                           # :69
                swap_quadrants_stack(imp)                         # :70
                imp.repaint_window()                              # :71, updateAndDraw
            else:
                # :73 — a titled `IJ.error`, so it aborts the macro as well as logging.
                # Specimen b's cell is this line: `log=Swap Quadrants: Image must be
                # square` and `threw=Macro canceled`, with `img.px` unmoved.
                IJ.error("Swap Quadrants", "Image must be square")
            return                                                # :74
        if arg == "inverse":                                      # :76
            if imp.title.startswith("FHT of"):                    # :77
                self.do_fht_inverse_transform()                   # :78
                return                                            # :79
            if imp.stack_size() == 2:                             # :81
                self.do_complex_inverse_transform()               # :82
                return                                            # :83
        ip = imp.processor()                                       # :86
        # :87-88 — `Object obj = imp.getProperty("FHT"); FHT fht = (obj instanceof FHT)
        # ? (FHT)obj : null`. **The cast can only ever answer null here**, and it is worth
        # being explicit about why rather than leaving a `None` that looks like a stub:
        # there is no `ij.process.FHT` type to test against, and if there were, nothing
        # PyFiji can reach would have put an instance on an image — `setProperty("FHT",
        # fht)` has one writer in the whole of ij1 (`:290`), inside the refusal below. A
        # foreign value under the same key answers null in ij1 too, so this is faithful
        # for every property map either side can hold.
        imp.get_property("FHT")                                    # :87
        fht = None                                                 # :88
        self.stack_size = imp.stack_size()                         # :89
        if fht is None and arg == "inverse":                        # :91
            # `:92`, and the measured cell of two rows: `Inverse FFT` on both specimens
            # and `Redisplay Power Spectrum` through its own copy of this line.
            IJ.error("FFT", "Frequency domain image required")      # :92
            return                                                 # :93
        # `:95-103`'s else arm — `fht` is null, so this is a forward transform of the
        # selection if there is one and of the whole image if not.
        if imp.roi is not None:                                    # :99
            ip = image_processor.crop(ip, imp.roi.bounds_rect())    # :100
        self.new_fht(ip)                                           # :101

    # -- the forward half, all of which waits on the engine ----------------

    def new_fht(self, ip):
        """`newFHT`, FFT.java:312-330 — and `pad` before it.

        Four statements, and the first is `new FHT(...)` either way: the `ColorProcessor`
        arm takes `getBrightness()` and keeps the RGB aside so the inverse can put the
        brightness back (`:314-318`), the other takes the padded processor whole (`:320`).
        `pad`'s own `ImageStatistics` read is behind that constructor and is named in this
        module's `forward` sentence rather than in a second entry, because a caller that
        cannot make an FHT never reaches it.
        """
        _refuse("forward")                                         # :317, :320

    def do_fht_inverse_transform(self):
        """`doFHTInverseTransform`, FFT.java:526-536 — `Inverse FFT` on an `FHT of ...`.

        `new FHT(imp.getProcessor().duplicate(), true)`, a `swapQuadrants`, an
        `inverseTransform`, an unpad and a `show`. The title test that guards it (`:77`) is
        satisfied only by `doForwardTransform`'s own `"FHT of "+FFT.fileName` (`:263`), so
        this is reachable in PyFiji today only by an image a user titled that way by hand —
        which is why it refuses rather than returning.
        """
        _refuse("fht_inverse")                                     # :527

    def do_complex_inverse_transform(self):
        """`doComplexInverseTransform`, FFT.java:538-558 — `Inverse FFT` on a 2-slice stack.

        **The first statement is a null dereference on any ordinary two-slice stack**, and
        that is ij1's rather than this transcription's: `stack.getSliceLabel(1).equals(
        "Real")` (`:540`) calls a method *on the label*, and `ImageStack.getSliceLabel`
        returns the stored `String` — null for a slice nothing labelled. So opening two
        images as a stack and clicking `Inverse FFT` throws `NullPointerException` in Fiji
        before the guard it looks like can return.

        `new_image.py`'s ruling is that an `AttributeError` stands in for a
        `NullPointerException`, and `!=` on `None` would not raise one, so the comparison
        is spelled through the attribute Java's `.equals` needs.
        """
        # `:539-540` — `imp.getStack()` and then `getSliceLabel(1)`, which ADR 0007 folds
        # into one call here (`ImagePlus.slice_label`'s own docstring says so).
        label = self.imp.slice_label(1)                            # :539-540
        if label is None:
            raise AttributeError(
                "'NoneType' object has no attribute 'equals' — ij1 throws "
                "NullPointerException at FFT.java:540 on a two-slice stack whose first "
                "slice has no label")
        if label != "Real":                                        # :540
            return                                                 # :541
        _refuse("complex_inverse")                                 # :548

    # -- the two rows whose whole reachable body is one error ---------------

    def redisplay_power_spectrum(self):
        """`redisplayPowerSpectrum`, FFT.java:450-456 — four lines and a measured cell.

            FHT fht = (FHT)imp.getProperty("FHT");
            if (fht==null) {IJ.error("FFT", "Frequency domain image required"); return;}
            ImageProcessor ps = fht.getPowerSpectrum();
            imp.setProcessor(null, ps);

        The cast at `:451` is unchecked and would throw `ClassCastException` on a foreign
        value under the key; the null test at `:452` is the reachable arm on every image
        PyFiji can build, and `command-effects.tsv` recorded it on both specimens.

        **`:454-455` is not transcribed and there is no `NotTranscribed` standing in for it
        either**, which is the one place this module declines to write a refusal down. The two
        lines are `fht.getPowerSpectrum()` and `imp.setProcessor(null, ps)`, and no value can
        get past the test above them: `setProperty("FHT", ..)` has one writer in the whole of
        ij1 (`:290`, inside this class's own refusal) and a foreign value under the key would
        be `ClassCastException` rather than a spectrum. A `_refuse` call here would be a line
        that does nothing while its sentence claims a mechanism — `CONTEXT.md`'s twelfth
        caution — so the absence is named in prose and `NOT_TRANSCRIBED` has no entry for it.
        `tests/test_fft.py` asserts the single writer instead, which is the claim the omission
        rests on.
        """
        self.imp.get_property("FHT")                               # :451
        fht = None                                                 # :451, see `run`
        if fht is None:                                            # :452
            IJ.error("FFT", "Frequency domain image required")     # :453
            return                                                 # :453

    # -- the dialog --------------------------------------------------------

    def show_dialog(self):
        """`showDialog`, FFT.java:485-524 — six checkboxes, and the fork around them.

        **The insets are the layout and they are transcribed rather than approximated**:
        `setInsets(0,20,0)` before the *Display:* message and `(0,35,0)` before each of the
        four boxes under it indent the group, and `(8,20,0)` reopens the gap before the two
        that are not part of it. `docs/wayfinder/generic-dialog.md` is where PyFiji's insets
        model is, and the four `addCheckbox` calls under the message are the only place in
        the tree where a dialog indents a *group* rather than a row.

        **The fork at `:486-492` and `:517-523` reads and writes the statics only when this
        is not a macro**, so a macro's answers are per-invocation and a click's persist. The
        five instance fields are assigned from `getNextBoolean` either way (`:511-516`),
        which is what makes the macro arm's every-box-false the measured empty cell:
        `iDoFFT` comes back false and `run` returns at `:56`.

        `reuseWindow` is the sixth box and is **not** in the fork — it is written straight
        to the static at `:515` and read at `:283`, inside the refused arm.
        """
        global DISPLAY_RAW_PS, DISPLAY_FHT, DISPLAY_COMPLEX, DISPLAY_FFT
        global DO_FFT, REUSE_WINDOW

        if not IJ.is_macro():                                      # :486
            self.i_display_raw_ps = DISPLAY_RAW_PS                 # :487
            self.i_display_fht = DISPLAY_FHT                       # :488
            self.i_display_complex = DISPLAY_COMPLEX               # :489
            self.i_display_fft = DISPLAY_FFT                       # :490
            self.i_do_fft = DO_FFT                                 # :491
        gd = generic_dialog.GenericDialog("FFT Options")           # :493
        gd.set_insets(0, 20, 0)                                    # :494
        gd.add_message("Display:")                                 # :495
        gd.set_insets(5, 35, 0)                                    # :496
        gd.add_checkbox('FFT ("FFT of...") window',
                        self.i_display_fft)                        # :497
        gd.set_insets(0, 35, 0)                                    # :498
        gd.add_checkbox("Raw power spectrum", self.i_display_raw_ps)   # :499
        gd.set_insets(0, 35, 0)                                    # :500
        gd.add_checkbox("Fast Hartley Transform", self.i_display_fht)  # :501
        gd.set_insets(0, 35, 0)                                    # :502
        gd.add_checkbox("Complex Fourier Transform",
                        self.i_display_complex)                    # :503
        gd.set_insets(8, 20, 0)                                    # :504
        gd.add_checkbox('Reuse "FFT of..." window', REUSE_WINDOW)  # :505
        gd.add_checkbox("Do forward transform", self.i_do_fft)     # :506
        # `:507` — `IJ.URL2` is a module constant here rather than a member of `IJ`, which
        # is `browser_launcher`'s import of the same name (`ij.py:75`).
        gd.add_help(URL2 + "/docs/menus/process.html#fft-options")      # :507
        gd.show_dialog()                                           # :508
        if gd.was_canceled:                                        # :509
            return                                                 # :510
        self.i_display_fft = gd.get_next_boolean()                 # :511
        self.i_display_raw_ps = gd.get_next_boolean()              # :512
        self.i_display_fht = gd.get_next_boolean()                 # :513
        self.i_display_complex = gd.get_next_boolean()             # :514
        REUSE_WINDOW = gd.get_next_boolean()                       # :515
        self.i_do_fft = gd.get_next_boolean()                      # :516
        if not IJ.is_macro():                                      # :517
            DISPLAY_RAW_PS = self.i_display_raw_ps                 # :518
            DISPLAY_FHT = self.i_display_fht                       # :519
            DISPLAY_COMPLEX = self.i_display_complex               # :520
            DISPLAY_FFT = self.i_display_fft                       # :521
            DO_FFT = self.i_do_fft                                 # :522


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: `FFT`'s three rows a click runs, in the order `IJ_Props.txt` declares them. The other
#: two, `FFT` and `FFT Options...`, are in `MENU_GAPS` below.
#:
#: **All three are asserted against a cell a running Fiji recorded**, which is the strongest
#: shape available with no launch on the critical path — and the reason this ticket built no
#: purpose-built reference of its own: `Inverse FFT` and `Redisplay Power Spectrum` against
#: the `THREW` cells and their log line on **both** specimens, and `Swap Quadrants` against
#: `img.px` on specimen a (`d3ad2131` to `4f892ae8`, all 17 slices) and the
#: *Image must be square* error with an unmoved digest on b. `tests/test_fft.py` is all of
#: it, plus the quadrant permutation swept over four pixel types and both parities of size.
MENU_ROWS = {
    "Inverse FFT": "inverse",                       # IJ_Props.txt:312 fft02
    "Redisplay Power Spectrum": "redisplay",        # :313 fft03
    "Swap Quadrants": "swap",                       # :319 fft09
}
MENU_COMMAND = FFT

#: The three labels a click runs — the declaration `executer.ROW_DECLARATIONS`' contract
#: requires of every multi-label module, added by
#: [#141](https://github.com/aseeber/PyFiji/issues/141) because `is_built` asked the
#: **class** and `FFT.run` dispatches on the argument (`FFT.java:50-117`).
#:
#: **One of the three keeps a reachable `NotTranscribed` inside it**, which is #141's point
#: exactly: `Inverse FFT` reaches the engine down either of its two special-case branches —
#: an image titled `FHT of ...` and a two-slice stack labelled `Real` — and runs its measured
#: arm past both. A built label is not a built method.
BUILT_LABELS = tuple(MENU_ROWS)

#: The two rows that refuse, and the two mechanisms they name.
#:
#: `command_survey.MECHANISM_NAMES` declares both for #324. The header says why `FFT`'s name
#: is the transform and not the statistics engine standing behind it — and why the queue's
#: *green the day it lands* is not true of that row — and why `FFT Options...`, whose every
#: widget PyFiji has, is stopped by the layout of a dialog with no labelled field in it.
MENU_GAPS = {
    "FFT": NOT_TRANSCRIBED["forward"],              # IJ_Props.txt:311 fft01
    "FFT Options...": NOT_TRANSCRIBED["options"],   # :314 fft04
}
