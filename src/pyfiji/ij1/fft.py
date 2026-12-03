"""TRANSCRIPTION — ij/plugin/FFT.java: four rows built, one dialog still refusing.

`ij.plugin.FFT` backs five rows of `Process > FFT` — `fft`, `inverse`, `redisplay`,
`options` and `swap` (`IJ_Props.txt:311-314,319`, keys `fft01`-`fft04` and `fft09`) — and
[#324](https://github.com/aseeber/PyFiji/issues/324) is the ticket for all five.

WHAT [#352](https://github.com/aseeber/PyFiji/issues/352) CHANGED, AND WHY IT IS AT THE TOP
===========================================================================================

**The `fft` row was `MENU_GAPS`' first entry and is now built.** Everything below this
section was written by #324 against a tree with no Fast Hartley Transform in it; #352
transcribed `ij.process.FHT` for two rows of its own — `FD Math...` and `Custom Filter...` —
and the engine this row had been queued behind arrived with them. Three sections below say
*"PyFiji has none of it"* about the transform and *"the engine gates one row of five"*; both
were true when written and the second one's arithmetic still is, read as history.

**The queue's promise held and its stated cause did not**, which is the finding and is why
this is corrected in place rather than rewritten away. #324 wrote down that landing the
transform would *not* turn this row green, because `pad:348` and `doForwardTransform:289`
read an `ij.process.ImageStatistics` nothing built. The row did not turn green by itself —
but not for that reason: #327 and #329 had built `ij1/image_statistics.py` in the interval,
so by the time the engine landed the arm had **no absent mechanism at all**, only
untranscribed lines, and it was built in the same commit out of `pad`,
`doForwardTransform`, `set_image_properties` and `enhance_contrast`. A sentence naming a
second absence behind the first cannot be graded on the second, because nothing refuses on
it. `docs/wayfinder/fft-invariant-rows.md` §6, and `command_survey.MECHANISM_NAMES` where
`ij.process.FHT`'s entry used to be.

**Three arms became reachable on the same commit and each refuses by name.**
`doForwardTransform:290` is ij1's single writer of the `"FHT"` property, so `run:88`'s
`instanceof` test stopped being vacuous — and `doInverseTransform` (`FFT.doMasking`),
`doFHTInverseTransform` and `doComplexInverseTransform` (`FFT.unpad`) are now paths a user
can get to. A user can take a forward transform here and cannot take it back. That seam is
named rather than hidden and belongs to whoever next picks this class up.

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

~~**Why this row is not `BUILT_LABELS` with a raise inside it, where `animator`'s four
hyperstack arms are.** Those rows do their whole job on a plain stack and refuse on a shape
PyFiji cannot show; this one has no arm a click can take. The macro arm *does* run —
`GenericDialog.show_dialog` returns at `:1509-1512` before it lays anything out, so the
empty cell the reference recorded is reproduced exactly — but a row whose only interactive
path raises is not a row that runs, and calling it built would put a black label on a menu
row that cannot answer.~~

**[#502](https://github.com/aseeber/PyFiji/issues/502) overturned that paragraph**, and the
reason is that the tree never held the rule it states. Two other rows sit behind the *same*
`arrange_grid` raise and are classified as running:

    Image ▸ Overlay ▸ Add Selection...   `overlay_commands.BUILT_LABELS` names it; #288's
                                         own docstring calls the arm "still built"
    Image ▸ Stacks ▸ Reslice [/]...      #386: "the human click is stopped one module away
                                         by generic_dialog.layout's GridBagLayout
                                         column-growth refusal" — and the row runs

So *a row whose only interactive path raises is not a row that runs* was applied to one of
three rows in the identical position, and the one it was applied to was the one whose ticket
happened to write the sentence down. Three further things decided it the other way:

* **The bucket says something false.** `report_mechanism_queue`'s published meaning is *one
  label here is one label that runs the day that mechanism lands*. Land the growth pass
  tomorrow and this row's cell does not change by one character, because the cell is already
  reproduced. ADR 0014's #106 addendum is the same lesson at 105 rows and one; this is the
  first entry measured to free **none**.
* **Nothing in this file refused.** `NOT_TRANSCRIBED["options"]` had no caller — `_refuse`
  was never written for it. The row refused because the registry was told to, which is a
  claim with no statement under it.
* **The exposure it was standing in for has its own instrument.** A row drawn without a mark
  whose click raises is `tools/silent_arms.py`'s `ROW_EXPOSURE`, and that figure rises by
  this row rather than the mechanism queue absorbing it. Measuring the damage where it is
  measured beats hiding it in a queue that means something else.

`tests/test_fft.py` asserts the macro arm against the cell, and `arrange_grid`'s geometry —
90 px of spanning `Label` against 0 px of column — is still measured there, because what
changed is the row's filing and not one pixel of the layout reading.

WHAT THE ONE REFUSAL WAITED ON — #324'S READING, AND WHERE EACH HALF STANDS NOW
==============================================================================

*Written by #324, corrected by #352 in the line after each item; the structure is kept
because the item that was wrong is only legible beside the two that were right.*

`FFT` was `MENU_GAPS`' single entry and it named `ij.process.FHT`, because that was the
**first** absent collaborator on its path: `newFHT(ip)` at `:101`. It was not the only one,
and the mechanism queue's standing promise — *a row that names its mechanism turns green
the day the mechanism lands* — was said not to be true of this row. Three absences were
read as standing on the `fft` arm, in the order a click meets them:

  1. **`GUI.showCompositeAdvisory`** (`:60-63`), for a composite image only.
     `ij1/gui.py:71` has named it *NOT TRANSCRIBED (needs composite images)* since #29, so
     this module adds no name for it; `_refuse("composite")` is the door.
     — **Still true, still conditional**, and now a refusal inside a built row.
  2. **`ij.process.FHT`** (`:101`, `newFHT` → `new FHT(pad(ip))`), for every image. This was
     the declared mechanism.
     — **Paid by #352**; `ij1/fht.py` is the transcription and the entry has left
     `command_survey.MECHANISM_NAMES`.
  3. **`ij.process.ImageStatistics`**, twice. `pad` reads
     `ImageStatistics.getStatistics(ip, MEAN, null)` for the fill value of a padded border
     (`:348`) — reached only when the image is not already a square power of two — and
     `doForwardTransform` reads `ps.getStats().mean` into `fht.powerSpectrumMean` two
     statements after the window is shown (`:289`). The second is unconditional.
     — **Both citations still exactly true of `FFT.java`, and the conclusion drawn from
     them was already false when it was written down.** `ij1/image_statistics.py` was built
     by #327 and #329, and `get_statistics` fills the mean whatever the option word asks
     for. Nothing caught it, because no row refused on the name.

So the sentence *"landing the FHT alone leaves this row one `getStats()` short"* was the
one thing here that did not survive contact with the engine. The half that did survive is
the warning it was attached to: **the queue is not a promise that one name is one row's
whole debt**, and this row is still the proof — it needed forty lines of transcription
after the mechanism was paid, and it was those lines and not the mechanism that made it
run.

`ij.process.ImageStatistics` was named **here** and not in
`command_survey.MECHANISM_NAMES`, for that table's own rule: a name there with no row
refusing on it is dead vocabulary. That rule is what kept it out and is also what stopped
anybody noticing it had been built, which is the cost of the rule stated plainly.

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

import numpy as np

from pyfiji.ij1 import fht as fht_module
from pyfiji.ij1 import (color_processor, float_processor, generic_dialog, gui,
                        image_plus, image_processor, image_stack,
                        image_statistics, lut as lut_module, shortfall,
                        type_converter, window_manager)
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
#: `forward` and `options` are the two `MENU_GAPS` values. Of the remaining entries,
#: `fht_inverse` and `complex_inverse` are two branches of the **built** `Inverse FFT` —
#: which is `animator._hyperstack_fog`'s arrangement and #141's point restated: a built
#: label is not a built method. `composite` is the odd one: it sits on the `fft` arm, above
#: `forward`, and is reachable only from `run("options")`' fall-through — a path the
#: registry no longer offers, since both of those labels refuse. It is written out rather
#: than folded into `forward` because the two are different absences and `ij1/gui.py` has
#: been carrying the first since #29.
#:
#: **There is no entry for `redisplayPowerSpectrum:454-455`, and that is deliberate**:
#: `redisplay_power_spectrum`'s docstring is where that absence is named, because a `_refuse`
#: call nothing can reach would be a line doing nothing while its sentence claims a
#: mechanism.
#: All reachable FFT paths are transcribed (`rgb`, `reuse`, `composite`,
#: `fht_inverse`, and `complex_inverse` landed).
NOT_TRANSCRIBED: dict[str, str] = {}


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


def change_values_and_symmetrize(plane, v1: int, v2: int) -> None:
    """`changeValuesAndSymmetrize(ImageProcessor, byte, byte)`, FFT.java:402-416.

    Replaces pixels != `v1` with `v2` and sets the frequency-domain conjugate partner
    of every `v1` pixel to `v1` in place on a square 8-bit plane.
    """
    pixels = plane.pixels.ravel()
    n = plane.width
    orig_idx = np.flatnonzero(pixels == (v1 & 0xFF))
    pixels[:] = v2 & 0xFF
    if orig_idx.size == 0:
        return
    pixels[orig_idx] = v1 & 0xFF
    mirror = np.empty_like(orig_idx)
    left = (orig_idx % n) == 0
    top = (~left) & (orig_idx < n)
    interior = (~left) & (~top)
    mirror[left] = np.where(orig_idx[left] > 0, n * n - orig_idx[left], 0)
    mirror[top] = n - orig_idx[top]
    mirror[interior] = n * (n + 1) - orig_idx[interior]
    pixels[mirror] = v1 & 0xFF


def smooth_mask(plane) -> None:
    """`smooth(ImageProcessor)`, FFT.java:421-448 — 3x3 periodic box average `(sum+4)//9`."""
    a = plane.pixels
    a_int = a.astype(np.int32)
    s = (
        np.roll(np.roll(a_int, 1, axis=0), 1, axis=1)
        + np.roll(a_int, 1, axis=0)
        + np.roll(np.roll(a_int, 1, axis=0), -1, axis=1)
        + np.roll(a_int, 1, axis=1)
        + a_int
        + np.roll(a_int, -1, axis=1)
        + np.roll(np.roll(a_int, -1, axis=0), 1, axis=1)
        + np.roll(a_int, -1, axis=0)
        + np.roll(np.roll(a_int, -1, axis=0), -1, axis=1)
    )
    a[:] = ((s + 4) // 9).astype(np.uint8)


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
            if not gui.show_composite_advisory(imp, "FFT"):       # :61-62
                return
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
        # `:87-88` — `Object obj = imp.getProperty("FHT"); FHT fht = (obj instanceof FHT)
        # ? (FHT)obj : null`. **The `instanceof` is load-bearing and it was not before
        # [#352](https://github.com/aseeber/PyFiji/issues/352)**: until the engine landed,
        # nothing PyFiji could reach had ever put an instance under that key, so the cast
        # could only answer null and this module said so. `do_forward_transform` below is
        # the writer now — the same single writer ij1 has (`:290`) — so the test is real,
        # and a foreign value under the key answers null here exactly as it does there.
        obj = imp.get_property("FHT")                              # :87
        fht = obj if isinstance(obj, fht_module.FHT) else None      # :88
        self.stack_size = imp.stack_size()                         # :89
        if fht is None and arg == "inverse":                        # :91
            # `:92`, and the measured cell of two rows: `Inverse FFT` on both specimens
            # and `Redisplay Power Spectrum` through its own copy of this line.
            IJ.error("FFT", "Frequency domain image required")      # :92
            return                                                 # :93
        if fht is not None:                                         # :95-97
            inverse = True
            imp.delete_roi()                                        # :97
        else:                                                       # :98-103
            if imp.roi is not None:                                 # :99
                ip = image_processor.crop(ip, imp.roi.bounds_rect())   # :100
            fht = self.new_fht(ip)                                  # :101
            inverse = False                                         # :102
        if inverse:                                                 # :104-105
            self.do_inverse_transform(fht)
        else:                                                       # :106-109
            global FILE_NAME
            FILE_NAME = imp.title                                   # :107
            self.do_forward_transform(fht)                          # :108
        IJ.show_progress(1.0)                                       # :110
        # `:111-116` — `IJ.recording()` and two `Recorder.recordCall` lines. PyFiji has no
        # macro recorder; `ij1/fft.py`'s standing ruling for this family is that a call
        # recording into nothing would be a line claiming a channel.

    # -- the forward half --------------------------------------------------

    def do_forward_transform(self, fht):
        """`doForwardTransform(FHT)`, FFT.java:247-299 — four outputs and only one by default.

        The three optional windows — raw power spectrum, Fast Hartley Transform, complex
        transform — are each `iDisplayX || (displayX && !IJ.isMacro())`, so an
        interactive session can show them and a macro cannot unless its own `FFT Options...`
        click set the instance flag. `:274-275` then forces `iDisplayFFT` true when none of
        the three is wanted, which is why a plain `FFT` click always produces exactly one
        window.

        **The measured cell is that one window and its digest is this method's oracle**:
        `command-effects.tsv:316` records `img.px=132896f8` for a 16×16 8-bit
        `FFT of s.tif`, taken from a running Fiji, and `tests/test_fft.py` recomputes it
        from `ij1/fht.py`'s transform. That is the purpose-built reference #324 said the
        engine would owe, arriving as a cell somebody had already recorded — see
        `docs/wayfinder/fft-invariant-rows.md` §6.

        `System.currentTimeMillis()` bounds the status string `show` is given (`:284`); the
        elapsed time is not measured here because nothing reads it back and a clock in a
        transcription is a value no test can pin.
        """
        self.show_status("Forward transform")                       # :248
        fht.transform()                                             # :250
        if self.i_display_raw_ps or (DISPLAY_RAW_PS and not IJ.is_macro()):   # :251
            rawps = fht.get_raw_power_spectrum()                    # :252
            if rawps is not None:                                   # :253
                swap_quadrants(rawps)                               # :254
                imp2 = image_plus.ImagePlus.from_array(             # :255
                    "PS of " + str(FILE_NAME), rawps.pixels)
                self.enhance_contrast(imp2)                         # :256
                imp2.show()                                         # :257
        if self.i_display_fht or (DISPLAY_FHT and not IJ.is_macro()):   # :260
            ip2 = fht.duplicate()                                   # :261
            swap_quadrants(ip2)                                     # :262
            imp2 = image_plus.ImagePlus.from_array(                 # :263
                "FHT of " + str(FILE_NAME), ip2.pixels)
            self.enhance_contrast(imp2)                             # :264
            self.set_image_properties(imp2, "Fast Hartley Transform")   # :265
            imp2.show()                                             # :266
        if self.i_display_complex or (DISPLAY_COMPLEX and not IJ.is_macro()):   # :268
            ct = fht.get_complex_transform()                        # :269
            imp2 = image_plus.ImagePlus("Complex of " + str(FILE_NAME), ct.volume())   # :270
            self.enhance_contrast(imp2)                             # :271
            self.set_image_properties(imp2, "Complex Fourier Transform")   # :272
            imp2.show()                                             # :273
        if not (self.i_display_fht or self.i_display_complex        # :274
                or self.i_display_raw_ps):
            self.i_display_fft = True                               # :275
        if self.i_display_fft:                                      # :276
            self.show_status("Calculating power spectrum")          # :278
            ps = fht.get_power_spectrum()                           # :278
            title = "FFT of " + self.imp.title                      # :279
            imp2 = image_plus.ImagePlus.from_array(title, ps.pixels)   # :280
            if self.show_output:                                    # :281
                fft_image = (window_manager.WindowManager.get_image_by_title(title)
                             if REUSE_WINDOW else None)             # :282-283
                if fft_image is not None:                           # :284-285
                    fft_image.set_image(imp2)
                else:                                               # :286-287
                    imp2.show("0 ms")
            # `:289` — `fht.powerSpectrumMean = ps.getStats().mean`. The default option word
            # is `ImageStatistics.getStatistics(ip)`'s, and the mean is filled whatever it
            # says (`image_statistics._byte_statistics`' own docstring).
            from pyfiji.ij1 import image_statistics
            fht.power_spectrum_mean = image_statistics.get_statistics(ps).mean
            imp2.set_property("FHT", fht)                           # :290
            imp2.set_calibration(self.imp.calibration)              # :291
            properties = "Fast Hartley Transform\n"                 # :292
            properties += "width: " + str(fht.original_width) + "\n"        # :293
            properties += "height: " + str(fht.original_height) + "\n"      # :294
            properties += "bitdepth: " + str(fht.original_bit_depth) + "\n"  # :295
            imp2.set_property("Info", properties)                   # :296
            if not self.show_output:                                # :297-298
                self.imp2 = imp2
        return None

    def set_image_properties(self, imp, type_):
        """`setImageProperties`, FFT.java:302-306 — three `setProp` calls.

        `setProp(" ", type)` puts the transform's name under a **single-space** key, which is
        `ImagePlus.setProp`'s convention for a line of the Info panel with no label. Both
        callers are optional-window arms above.
        """
        imp.set_prop(" ", type_)                                    # :303
        imp.set_prop("Original width", self.original_width)         # :304
        imp.set_prop("Original height", self.original_height)       # :305

    def enhance_contrast(self, imp):
        """`enhanceContrast`, FFT.java:308-310 — `IJ.run(imp, "Enhance Contrast", ...)`.

        Spelled as the class the command reaches rather than through `IJ.run`, because
        `ij1/ij.py`'s `run(imp, command, options)` would look the label up in the same
        registry this module is registered in and `ContrastEnhancer` is one call away. The
        option string is `saturated=0.35` and `stretchHistogram` is what reads it.

        Unreachable from a default click: all three of its callers are the optional-window
        arms, and `:274-275` is what makes those false by default.
        """
        from pyfiji.ij1 import contrast_enhancer
        contrast_enhancer.ContrastEnhancer().stretch_histogram(imp, 0.35)   # :309

    def new_fht(self, ip):
        """`newFHT`, FFT.java:312-330 — and `pad` before it.

        Four statements, and the first is `new FHT(...)` either way: the `ColorProcessor`
        arm takes `getBrightness()` and keeps the RGB aside so the inverse can put the
        brightness back (`:314-318`), the other takes the padded processor whole (`:320`).

        **`originalWidth`/`originalHeight` are copied only when `pad` actually padded**
        (`:321-324`), so an image that was already a square power of two leaves them 0 — and
        `doInverseTransform:211` tests `originalWidth>0` to decide whether to crop. Two
        fields doing duty as a flag.
        """
        if ip.image_type == COLOR_RGB:                             # :314
            self.show_status("Extracting brightness")              # :315
            ip2 = color_processor.get_brightness(ip)               # :316
            fht = fht_module.FHT(self.pad(ip2))                    # :317
            fht.rgb = ip.like(ip.pixels.copy())                    # :318
        else:
            fht = fht_module.FHT(self.pad(ip))                     # :320
        if self.padded:                                            # :321-324
            fht.original_width = self.original_width
            fht.original_height = self.original_height
        bit_depth = self.imp.bit_depth()                           # :325
        fht.original_bit_depth = bit_depth                         # :326
        if bit_depth != 24:                                        # :327-328
            fht.original_color_model = ip.palette
        return fht                                                 # :329

    def pad(self, ip):
        """`pad`, FFT.java:331-356 — to the next square power of two, filled with the mean.

            int maxN = Math.max(originalWidth, originalHeight);
            int i = 2;
            while(i<maxN) i *= 2;
            if (i==maxN && originalWidth==originalHeight) { padded = false; return ip; }

        **The early return is the common case and it is what the measured cell takes**:
        specimen a's selection is 16×16, which is square and a power of two, so nothing is
        padded and `originalWidth`/`originalHeight` stay 0 on the FHT.

        The fill value is `ImageStatistics.getStatistics(ip, MEAN, null).mean` — the *whole
        image's* mean, so the border fades into the picture's own average rather than into
        black. `ij1/image_statistics.py` fills the mean whatever the option word asks for,
        which is why `MEAN` alone is enough here.

        `Undo.reset()` at `:354` throws away the undo buffer, because a padded processor is
        a different array from the one the buffer belongs to.
        """
        from pyfiji.ij1 import image_statistics, measurements, undo

        self.original_width = ip.width                             # :332
        self.original_height = ip.height                           # :333
        max_n = max(self.original_width, self.original_height)      # :334
        i = 2                                                       # :335
        while i < max_n:                                            # :336
            i *= 2
        if i == max_n and self.original_width == self.original_height:   # :337-340
            self.padded = False
            return ip
        max_n = i                                                   # :341
        self.show_status(f"Padding to {max_n}x{max_n}")             # :342
        if max_n >= 65536:                                          # :343-346
            IJ.error("FFT", f"Padded image is too large ({max_n}x{max_n})")
            return None
        stats = image_statistics.get_statistics(ip, measurements.MEAN, None)   # :347
        ip2 = ip.create_processor(max_n, max_n)                     # :348
        # `:349-350` — `ip2.setValue(stats.mean); ip2.fill();`. `image_processor.fill` takes
        # the value directly, which is `fill_value`'s own arrangement for a `Plane` with no
        # drawing colour to set.
        ip2 = image_processor.fill(ip2, None, stats.mean)           # :349-350
        ip2 = image_processor.insert(ip2, ip, 0, 0)                 # :351
        self.padded = True                                          # :352
        undo.Undo.reset()                                           # :354
        return ip2                                                  # :355

    def show_status(self, msg):
        """`showStatus`, FFT.java:358-362 — the slice counter wins on a stack."""
        if self.stack_size > 1:                                     # :359-360
            IJ.show_status(f"FFT: {self.slice}/{self.stack_size}")
        else:                                                       # :361
            IJ.show_status(msg)

    def do_inverse_transform(self, fht):
        """`doInverseTransform(FHT)`, FFT.java:202-245 — copy, mask, inverse FHT, crop.

        Copies `fht` so repeated `Inverse FFT` clicks on a power spectrum do not mutate the
        stored spectrum (`:203`), applies `do_masking` (`:204`), runs `inverse_transform`,
        swaps quadrants if `quadrant_swap_needed`, resets display range, crops back to
        `original_width`×`original_height` when `pad` padded the input (`:211-214`), converts
        to the original bit depth (`8`/`16`/`32`; `24` still waits on
        `ColorProcessor.setBrightness`), restores `original_color_model` when present, copies
        calibration, and displays `"Inverse FFT of <title>"` (stripping a `"FFT of "` prefix).
        """
        fht = fht.get_copy()                                        # :203
        self.do_masking(fht)                                        # :204
        self.show_status("Inverse transform")                       # :205
        fht.inverse_transform()                                     # :206
        if fht.quadrant_swap_needed:                                # :207-208
            fht.swap_quadrants()
        fht.reset_min_and_max()                                     # :209
        ip2 = fht.plane                                             # :210
        if fht.original_width > 0:                                  # :211-214
            ip2 = image_processor.crop(
                ip2, (0, 0, fht.original_width, fht.original_height))
        bit_depth = (fht.original_bit_depth if fht.original_bit_depth > 0
                     else self.imp.bit_depth())                     # :215
        if not self.show_output and bit_depth != 24:                # :216-217
            bit_depth = 32
        if bit_depth == 8:                                          # :219
            ip2 = type_converter.convert_to_byte(ip2, False)
        elif bit_depth == 16:                                       # :220
            ip2 = type_converter.convert_to_short(ip2, False)
        elif bit_depth == 24:                                       # :221-231
            self.show_status("Setting brightness")                  # :222
            if fht.rgb is None or ip2 is None:                      # :223
                IJ.error("FFT", "Unable to set brightness")         # :224
                return                                              # :225
            rgb = fht.rgb.like(fht.rgb.pixels.copy())               # :227
            ip2 = color_processor.set_brightness(rgb, ip2)          # :228-229
            fht.rgb = None                                          # :230
        # case 32: pass                                             # :232
        if bit_depth != 24 and fht.original_color_model is not None:   # :234-235
            ip2 = ip2.like(ip2.pixels, palette=fht.original_color_model)
        title = self.imp.title                                      # :236
        if title.startswith("FFT of "):                             # :237-238
            title = title[7:]
        luts = None
        if bit_depth != 24 and ip2.palette is not None:
            luts = [ip2.palette if isinstance(ip2.palette, lut_module.Lut)
                    else lut_module.Lut(ip2.palette)]
        imp2 = image_plus.ImagePlus.from_array(                     # :239
            "Inverse FFT of " + title, ip2.pixels,
            image_type=ip2.image_type, luts=luts)
        imp2.set_calibration(self.imp.calibration)                  # :240
        if self.show_output:                                        # :241-242
            imp2.show()
        else:                                                       # :243-244
            self.imp2 = imp2

    def do_masking(self, ip):
        """`doMasking(FHT)`, FFT.java:365-397 — filter or pass frequencies from 0/255 pixels."""
        if self.stack_size > 1:                                     # :366-367
            return
        fht = ip.pixels                                             # :368
        mask = self.imp.processor()                                 # :369
        bit_depth = mask.bit_depth                                  # :370
        mask = type_converter.convert_to_byte(mask, False)          # :371
        if mask.width != ip.width or mask.height != ip.height:      # :372-373
            return
        # :374 — `mask.resetRoi()`; ADR 0007 gives `Plane` no ROI.
        stats = image_statistics.get_statistics(mask)               # :375
        if stats.histogram[0] == 0 and stats.histogram[255] == 0:   # :376-380
            if bit_depth == 8 and ip.power_spectrum_mean != stats.mean:
                IJ.show_message(
                    "Inverse FFT",
                    "No pixels have been set to 0 (black) or\n"
                    "255 (white) so filtering will not be done.")
            return
        pass_mode = stats.histogram[255] != 0                       # :381
        IJ.show_status("Masking: " + ("pass" if pass_mode else "filter"))   # :382
        mask = mask.like(mask.pixels.copy())                        # :383
        if pass_mode:                                               # :384-385
            change_values_and_symmetrize(mask, 255, 0)
        else:                                                       # :386-387
            change_values_and_symmetrize(mask, 0, 255)
        for _ in range(3):                                          # :388-389
            smooth_mask(mask)
        if IJ.alt_key_down():                                       # :390-391 (IJ has no debugMode)
            image_plus.ImagePlus.from_array(
                "mask", mask.pixels.copy(), image_type=mask.image_type).show()
        swap_quadrants(mask)                                        # :392
        mask_pixels = mask.pixels.ravel().astype(np.float32)        # :393-396
        fht[:] = float_processor.java_float((fht * mask_pixels) / 255.0)

    def do_fht_inverse_transform(self):
        """`doFHTInverseTransform`, FFT.java:526-536 — `Inverse FFT` on an `FHT of ...`."""
        ip = self.imp.processor()
        fht = fht_module.FHT(ip.like(ip.pixels.copy()), True)      # :527
        swap_quadrants(fht.plane)                                  # :528
        fht.inverse_transform()                                    # :529
        fht.reset_min_and_max()                                    # :530
        name = window_manager.WindowManager.get_unique_name(
            self.imp.title[7:])                                    # :531
        IJ.show_progress(1.0)                                      # :532
        img = image_plus.ImagePlus.from_array(
            name, fht.plane.pixels, image_type=fht.plane.image_type)  # :533
        img = self._unpad(img)                                     # :534
        img.show()                                                 # :535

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
        max_n = self.imp.width                                     # :542
        swap_quadrants_stack(self.imp)                             # :543
        c1, z1, t1 = self.imp.position_from_index(1)
        c2, z2, t2 = self.imp.position_from_index(2)
        rein = np.ascontiguousarray(
            self.imp.plane(c1, z1, t1), dtype=np.float32).ravel()  # :544
        imin = np.ascontiguousarray(
            self.imp.plane(c2, z2, t2), dtype=np.float32).ravel()  # :545
        reout = np.zeros(max_n * max_n, dtype=np.float32)          # :546
        imout = np.zeros(max_n * max_n, dtype=np.float32)          # :547
        self.c2c_2d_fft(rein, imin, max_n, reout, imout)           # :548
        stack2 = image_stack.Stack(max_n, max_n, image_plus.GRAY32)  # :549
        swap_quadrants_stack(self.imp)                             # :550
        stack2.add_slice(reout.reshape(max_n, max_n), "Real")      # :551
        stack2.add_slice(imout.reshape(max_n, max_n), "Imaginary")  # :552
        name = window_manager.WindowManager.get_unique_name(
            self.imp.title[10:])                                   # :553
        imp2 = image_plus.ImagePlus(
            name, stack2.volume(), image_type=image_plus.GRAY32)   # :554
        imp2.slice_labels = ("Real", "Imaginary")                  # :551-552
        imp2 = self._unpad(imp2)                                   # :555
        imp2.reset_min_and_max()                                   # :556
        imp2.show()                                                # :557

    def _unpad(self, img):
        """`unpad(ImagePlus)`, FFT.java:560-571."""
        width = image_plus.java_int_cast(
            self.imp.get_numeric_prop("Original width"))           # :561
        height = image_plus.java_int_cast(
            self.imp.get_numeric_prop("Original height"))          # :562
        if (width == 0 or height == 0
                or (width == img.width and height == img.height)):  # :563-564
            return img
        i = 2                                                      # :565
        while i < width:                                           # :566
            i *= 2
        if i == width and width == height:                         # :567-568
            return img
        img.set_roi_rect(0, 0, width, height)                      # :569
        return img.crop_options("stack")                           # :570

    def c2c_2d_fft(self, rein, imin, max_n: int, reout, imout):
        """`c2c2DFFT`, FFT.java:576-592 — complex-to-complex 2D inverse FFT."""
        fht = fht_module.FHT(image_processor.Plane(
            np.zeros((max_n, max_n), dtype=np.float32),
            image_plus.GRAY32))                                    # :577
        fhtpixels = fht.pixels                                     # :578
        for iy in range(max_n):                                    # :580-581
            self.cplx_fht(iy, max_n, rein, imin, False, fhtpixels)
        fht.inverse_transform()                                    # :582
        hlp = fhtpixels.copy()                                     # :584-585
        for iy in range(max_n):                                    # :587-588
            self.cplx_fht(iy, max_n, rein, imin, True, fhtpixels)
        fht.inverse_transform()                                    # :589
        reout[:] = hlp                                             # :590
        imout[:] = fhtpixels                                       # :591

    def cplx_fht(self, row: int, max_n: int, re, im, reim: bool, fht):
        """`cplxFHT`, FFT.java:597-611 — build FHT input for equivalent inverse FFT."""
        base = row * max_n                                         # :598
        offs = ((max_n - row) % max_n) * max_n                     # :599
        cols = np.arange(max_n)
        l = offs + (max_n - cols) % max_n                          # :602, :607
        half = np.float32(0.5)
        if not reim:                                               # :600-604
            fht[base:base + max_n] = (
                (re[base:base + max_n] + re[l])
                - (im[base:base + max_n] - im[l])) * half
        else:                                                      # :605-610
            fht[base:base + max_n] = (
                (im[base:base + max_n] + im[l])
                + (re[base:base + max_n] - re[l])) * half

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

#: `FFT`'s five rows, in the order `IJ_Props.txt` declares them. ~~The other two, `FFT` and
#: `FFT Options...`, are in `MENU_GAPS` below`~~ — `FFT` left for `BUILT_LABELS` with #352 and
#: `FFT Options...` left with [#502](https://github.com/aseeber/PyFiji/issues/502), which
#: emptied this module's `MENU_GAPS` altogether.
#:
#: **`FFT Options...` was never stopped by anything in this file**, and that is #502's
#: finding about it rather than a change to it: `show_dialog` below is `:485-524` whole, and
#: under the macro options `tools/command_effects.js` drives every row with,
#: `generic_dialog.show_dialog` returns at `:1509-1512` before `pack()` — so the six
#: `getNextBoolean`s read a string with no key of theirs in it, `i_do_fft` comes back false
#: and `run` returns at `:56`. That **is** `command-effects.tsv:319`, `-` on both specimens.
#: What refused the row was the `MENU_GAPS` entry and nothing else; the layout pass the entry
#: named is a wall in front of a *click*, which `arrange_grid`'s docstring has always said and
#: which no cell of this row has ever been behind.
#:
#: **All three are asserted against a cell a running Fiji recorded**, which is the strongest
#: shape available with no launch on the critical path — and the reason this ticket built no
#: purpose-built reference of its own: `Inverse FFT` and `Redisplay Power Spectrum` against
#: the `THREW` cells and their log line on **both** specimens, and `Swap Quadrants` against
#: `img.px` on specimen a (`d3ad2131` to `4f892ae8`, all 17 slices) and the
#: *Image must be square* error with an unmoved digest on b. `tests/test_fft.py` is all of
#: it, plus the quadrant permutation swept over four pixel types and both parities of size.
MENU_ROWS = {
    "FFT": "fft",                                   # IJ_Props.txt:311 fft01
    "Inverse FFT": "inverse",                       # :312 fft02
    "Redisplay Power Spectrum": "redisplay",        # :313 fft03
    "FFT Options...": "options",                    # :314 fft04
    "Swap Quadrants": "swap",                       # :319 fft09
}
MENU_COMMAND = FFT

#: The three labels a click runs — the declaration `executer.ROW_DECLARATIONS`' contract
#: requires of every multi-label module, added by
#: [#141](https://github.com/aseeber/PyFiji/issues/141) because `is_built` asked the
#: **class** and `FFT.run` dispatches on the argument (`FFT.java:50-117`).
#:
#: **Three of the four keep a reachable `NotTranscribed` inside them**, which is #141's point
#: exactly: `Inverse FFT` reaches an unbuilt arm down either of its two special-case branches
#: — an image titled `FHT of ...` and a two-slice stack labelled `Real` — and runs its
#: measured arm past both; `FFT` refuses on an RGB image and on a composite. A built label is
#: not a built method.
#:
#: **`FFT` is on this list from [#352](https://github.com/aseeber/PyFiji/issues/352) and was
#: `MENU_GAPS`' first entry before it.** Its measured cell is
#: `command-effects.tsv:316`, `img.px=132896f8` over a 16×16 8-bit power spectrum, and
#: `tests/test_fft.py` recomputes that digest from `ij1/fht.py`'s transform — which makes it
#: the only row in this module graded against a *pixel* a running Fiji produced rather than
#: against an error it logged.
BUILT_LABELS = tuple(MENU_ROWS)

#: ~~The one row that refuses, and the mechanism it names.~~ **There is none left**, and the
#: two departures are worth reading together because they are the two shapes a `MENU_GAPS`
#: entry can be wrong in.
#:
#: **`FFT` left this table when the engine landed**, and what it left behind is written down
#: rather than quietly dropped. #324 filed it here naming `ij.process.FHT` and said out loud
#: that landing the engine *would not* turn the row green, because `pad` and
#: `doForwardTransform` read `ij.process.ImageStatistics` two statements past the transform.
#: The prediction held for the wrong reason: the statistics engine had been built by #327 and
#: #329 in the meantime, so when #352 transcribed the Hartley transform the arm had **no
#: absent mechanism left at all** — only untranscribed lines. So the row did not "turn green
#: the day the mechanism landed"; it turned green the day somebody transcribed the forty
#: lines above it, in the same commit, which is a different claim. `docs/wayfinder/
#: fft-invariant-rows.md` §6.
#:
#: ~~`FFT Options...` is unmoved: every widget of its dialog is transcribed and every answer
#: it reads back is a `getNextBoolean` PyFiji has, and it is stopped by the layout of a dialog
#: with no labelled field in it.~~ **Every clause of that is true and the conclusion was
#: not** — #502's finding, and the difference between the two departures is which half of
#: *"the mechanism would turn this row green"* failed. `FFT` was filed under a mechanism that
#: landed and did not free it; `FFT Options...` was filed under a mechanism that gates no
#: statement its measured arm executes. The first is ADR 0014's #106 addendum; the second has
#: no precedent in this file and is why #502 re-read all seven of that entry's labels.
#:
#: No table here now — `_register_module` reads a module with no `MENU_GAPS` as one that
#: declares no refusal, which is what this module is.
