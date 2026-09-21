"""TRANSCRIPTION — ij/plugin/filter/UnsharpMask.java, and `Process ▸ Filters ▸ Unsharp Mask...`.

**This class contains no filter.** Ninety-nine lines, five methods, and the only arithmetic
it owns is one line:

    pixels[p] = (snapshotPixels[p] - weight*pixels[p])/(1f - weight);   # :56

Everything above that line is `GaussianBlur.blurGaussian(fp, sigma, sigma, 0.01)` (`:48`),
a door this tree has had since [#87](https://github.com/aseeber/PyFiji/issues/87), and
everything below it is the dialog. So the row cost two numbers, one affine combination and
a snapshot — and the snapshot is the whole of what was actually missing, for the reason the
next section gives.

| ij1 | here |
| --- | --- |
| `setup(arg, imp)` `:31-33` | `UnsharpMask.setup` |
| `run(ip)` `:41-43` | `UnsharpMask.run` |
| `sharpenFloat(fp, sigma, weight)` `:46-57` | `UnsharpMask.sharpen_float` |
| `showDialog(imp, command, pfr)` `:60-82` | `UnsharpMask.show_dialog` |
| `dialogItemChanged(gd, e)` `:84-90` | `UnsharpMask.dialog_item_changed` |
| `setNPasses(n)` `:95-98` | `UnsharpMask.set_n_passes` |
| `sigma`, `weight` `:20-21` | `SIGMA_S`, `WEIGHT_S` |
| `flags` `:22` | `SETUP_FLAGS` |

THE SNAPSHOT IS A FIELD IN ij1 AND A PARAMETER HERE, AND THIS IS THE FIRST ROW THAT READS IT
============================================================================================

`:51` is `fp.getSnapshotPixels()`. In ij1 the snapshot lives on the processor, so
`PlugInFilterRunner.java:252`'s `fp.snapshot()` and this read are the same object seen twice.
ADR 0007 made `Plane` a frozen value with no snapshot field, so `plugin_filter_runner` threads
the array through `run(plane, *, roi, mask, snapshot)` instead — and in its `CONVERT_TO_FLOAT`
arm it was **taking the snapshot and throwing it away**, passing `snapshot=None` to the
filter (`plugin_filter_runner.py:252-254`, now fixed under
[#448](https://github.com/aseeber/PyFiji/issues/448)).

That was invisible for as long as it was, because `ij.plugin.filter.Convolver` is the only
other transcribed filter that sets `CONVERT_TO_FLOAT` and it refuses above the read. This
row is the first one to ask for the array, and asking for it is what found the discard.

WHAT THE ROW'S OWN CELL SAYS, AND WHICH LINE SAYS IT
====================================================

`docs/wayfinder/command-effects.tsv:331` is `OK` on both specimens with two watched terms
moving: `img.px`, and `img.thr=51-199>none` on A / `61259-62009>none` on B. The threshold is
the interesting half, because **this class cannot be what clears it**. `CONVERT_TO_FLOAT`
means `run` is handed a `FloatProcessor` the runner manufactured; the 8-bit and 16-bit
processors that carry those thresholds are never in scope here. The clearing line is
`PlugInFilterRunner.java:260`'s `ip.setPixels(i, fp)`, whose `ByteProcessor`/`ShortProcessor`
overrides end in `setMinAndMax`, which clears the minimum threshold.

`gaussian_blur.GaussianBlur.run` reaches the same observable from the *other* side — its own
`blurGaussian:187` calls `setPixels`, because `Gaussian Blur...` declares no
`CONVERT_TO_FLOAT` and filters the image's own processor. Two rows, one cell, two different
lines, and which line it is depends on one bit of the flag word. The `runner` group of
`docs/wayfinder/unsharp-mask-reference.tsv` sets a threshold before the four lines and reads
it back after, so that is measured here rather than argued.

NOT TRANSCRIBED, and each is named rather than approximated
===========================================================

* `:49` and the two `Thread.currentThread().isInterrupted()` returns inside `blurGaussian` —
  the preview being retyped while the filter runs. Nothing here can be interrupted;
  `gaussian_blur`'s docstring says the same of its own two.
* `:80`, `IJ.register(this.getClass())` — garbage-collection protection for the two statics.
  Module state outlives the process here; `image_math.ImageMath.setup` gives the reason.
* `ij.gui.ProgressBar`, where the pass count `set_n_passes` forwards ends up. The forward
  itself **is** transcribed — `gaussian_blur.GaussianBlur.set_n_passes` does the arithmetic
  and `tests/test_unsharp_mask.py` grades it against the reference's `passes` group — so what
  this line names is the bar and not the method.

WHAT `sharpenFloat` DOES NOT DO
==============================

It does not clamp. `showDialog:70-72` is where `sigma` is made positive and `weight` is
forced into `[0, 0.99]`, and both are above the dialog — so a caller reaching the public
method directly gets the arithmetic raw, and `weight == 1` is a division by float zero that
Java answers with an infinity rather than an exception. The `weight` group of the reference
is seven rows of that, and `_ieee_1_minus` below is why this file can answer them the same
way.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import plugin_filter
from pyfiji.ij1.image_plus import GRAY32, NO_THRESHOLD

#: `:20` — `private static double sigma = 1.0`. **Static**, so the second click of a
#: session gets whatever the first one typed, and `show_dialog` writes it back only when
#: `Macro.getOptions()` is `None`. Read off ij1's own field by reflection in the
#: reference's `statics` group rather than copied out of the source.
SIGMA_S = 1.0

#: `:21` — `private static double weight = 0.6`. The label advertises `0.1-0.9` and the
#: clamp at `:71-72` allows `0` to `0.99`, which is two different ranges and only the
#: second one is enforced.
WEIGHT_S = 0.6

#: `:22` — `DOES_ALL|SUPPORTS_MASKING|CONVERT_TO_FLOAT|SNAPSHOT|KEEP_PREVIEW`, and it is
#: `final`: `setup` returns it unchanged whatever it is handed, which the reference's
#: `flags` group measures over 27 argument-and-state pairs rather than reading off `:32`.
#:
#: Two of the five are why this row works at all. `CONVERT_TO_FLOAT` makes the runner hand
#: the filter a `FloatProcessor` per channel, so `sharpen_float`'s cast is the runner's
#: promise and not a check; `SNAPSHOT` makes the runner take the copy `:51` reads back.
SETUP_FLAGS = (plugin_filter.DOES_ALL | plugin_filter.SUPPORTS_MASKING
               | plugin_filter.CONVERT_TO_FLOAT | plugin_filter.SNAPSHOT
               | plugin_filter.KEEP_PREVIEW)

#: `:48` — the accuracy `sharpenFloat` hands `blurGaussian`, hard-coded and **coarser than
#: either accuracy the class computes for itself**: `GaussianBlur.run` would have used
#: 0.0002 for a `FloatProcessor` (`GaussianBlur.java:135-136`). So the blur under an unsharp
#: mask is not the blur the `Gaussian Blur...` row makes at the same sigma, and the
#: reference's `sharpen` group is measured at this number and no other.
ACCURACY = 0.01

#: `:73` and `:74` — the two labels, with the digits/columns/units `addNumericField` is
#: given. The second has no units and two digits, which is why it is a shorter call.
RADIUS_LABEL = "Radius (Sigma)"
RADIUS_DIGITS = 1
RADIUS_COLUMNS = 6
RADIUS_UNITS = "pixels"
WEIGHT_LABEL = "Mask Weight (0.1-0.9)"
WEIGHT_DIGITS = 2

#: `:72` — the clamp's ceiling. Not `1.0`: `1f - weight` is the divisor at `:56`, and the
#: dialog's job is to keep it away from zero.
WEIGHT_CEILING = 0.99

#: `:64` and `:66` — the pre-1.38u macro rule. A macro that said `gaussian=` meant a radius
#: of 2.5 sigma, so the option is rewritten to the modern key and the number divided at
#: `:79`. The test is `indexOf(OLD_MACRO_KEY) >= 0` and the rewrite is `replaceAll`, so an
#: option string naming `gaussian` without an `=` takes neither half.
OLD_MACRO_KEY = "gaussian="
NEW_MACRO_KEY = "radius="

#: `:79` — `sigma /= 2.5`, the other half of the same rule, and it is guarded by `oldMacro`
#: rather than by the presence of the key, exactly as `gaussian_blur.show_dialog`'s is.
OLD_MACRO_SIGMA_RATIO = 2.5


def _ieee_combine(snapshot: np.ndarray, pixels: np.ndarray,
                  weight: np.float32) -> np.ndarray:
    """`:56`, in float32 and in Java's order, with the division that does not raise.

        pixels[p] = (snapshotPixels[p] - weight*pixels[p])/(1f - weight);

    Every operand is a `float`: `pixels` and `snapshotPixels` are `float[]`, `weight` is
    the `(float)` cast `:42` applies to the `double` static, and Java's binary numeric
    promotion leaves all four operations at single precision. So the three temporaries are
    spelled out rather than written as one expression — a float64 intermediate would round
    once instead of three times, and `wide32`-shaped data is where that shows.

    **`1f - weight` and not `(float)(1.0 - weight)`**, which are not the same number for
    every weight: the first subtracts the float32 that `weight` already is.

    The `errstate` is Java's arithmetic, not a suppression of a Python error, and it wraps
    all three operations rather than only the division:

      * `weight == 1` makes the divisor a float zero, which IEEE 754 answers with an
        infinity or a NaN. `showDialog:72` is the clamp that keeps a *click* away from it,
        and `sharpenFloat` is public and reachable without one — seven rows of the
        reference's `weight` group are that.
      * `nan32` carries both infinities, so `snapshot - weight*pixels` reaches
        `inf - inf` and `0 * inf`, both of which numpy warns about and Java does not.

    A transcription that raised, or that left a warning on a legal value, would be
    answering a different question — `gaussian_blur._ieee_div`'s reason, one class over.
    """
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        scaled = weight * pixels                                     # :56, weight*pixels
        numerator = snapshot - scaled                                # :56, snapshot - ...
        divisor = np.float32(1.0) - weight                           # :56, 1f - weight
        return numerator / divisor


class UnsharpMask:
    """`UnsharpMask implements ExtendedPlugInFilter, DialogListener`.

    Three fields, and ij1 declares two of them `static` — which is why a fresh instance is
    built from the module globals rather than from literals. `gb` is the third and it is
    per-instance, created lazily in **two** places (`:47` and `:96`), so the order of a
    caller's `setNPasses`/`run` pair decides which line makes it.
    """

    def __init__(self, sigma: float | None = None, weight: float | None = None):
        #: **ij1 has no instance fields for these** — `sigma` and `weight` are `static` at
        #: `:20-21` and every method reaches them directly, where `GaussianBlur` keeps an
        #: instance `sigma` beside a static `sigmaS`. The attributes here are a seam so a
        #: caller can drive one object without reaching into module state, and the two
        #: methods that ij1 writes the statics *through* — `show_dialog`'s clamps and
        #: `dialog_item_changed`'s assignments — write both, because in ij1 they are one
        #: storage and what a click types outlives it.
        self.sigma = SIGMA_S if sigma is None else sigma
        self.weight = WEIGHT_S if weight is None else weight
        #: `:23` — `private GaussianBlur gb`, null until one of the two lines below makes
        #: it. The reference's `passes` group reads it back to say which one did.
        self.gb = None
        #: `:22`. A field here and `final` in ij1; `setup` returns it without touching it.
        self.flags = SETUP_FLAGS
        #: **Not ij1's** — `UnsharpMask` has no `imp` field. ADR 0007's seam; `setup` and
        #: `run` say what it is for and `None` is a working value for both.
        self.imp = None

    # -------------------------------------------------------------- the row's own
    def setup(self, arg: str, imp) -> int:
        """`setup`, UnsharpMask.java:31-33 — `return flags`, and **no branch**.

            public int setup(String arg, ImagePlus imp) {
                return flags;
            }

        Both parameters are unread, which is a claim about a body rather than about a
        signature, so the reference measures it: nine arguments crossed with a null image,
        a single image and a 17-slice stack, and all 27 rows carry the same int. A `setup`
        with a hidden stack test — `Shadows.java:16` has one — would show as one row that
        differs.

        **`self.imp` is not a transcription of a field ij1 has**, and it is stored here for
        one reason ADR 0007 creates. See `run`: on a 32-bit image the line that clears the
        threshold is inside `blurGaussian`, acting on the image's own processor, and a
        frozen `Plane` has nowhere to put a threshold. `gaussian_blur.setup` keeps an `imp`
        for the same seam and that class does have the field; this one does not, so the
        assignment is named rather than passed off as a transcription. Nothing else reads
        it, and `setup(arg, None)` is still a legal call — nine of the reference's 27
        `flags` rows make it.
        """
        self.imp = imp
        return self.flags

    def run(self, plane, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, UnsharpMask.java:41-43 — one statement.

            sharpenFloat((FloatProcessor)ip, sigma, (float)weight);

        **The cast is the runner's promise.** `CONVERT_TO_FLOAT` is in the flag word, so
        `PlugInFilterRunner.java:249` has already called `ip.toFloat(i, fp)` and what
        arrives is a `FloatProcessor` — for a 32-bit image because `toFloat` returns the
        processor itself, for the other three because it made one. Nothing checks it here
        and nothing needs to; a `Plane` of another type arriving would be the runner's bug.

        `mask` is `plugin_filter_runner`'s keyword and is **unread**, which is ij1's
        arrangement too: `SUPPORTS_MASKING` in the flag word makes the *runner* put back
        the pixels outside an irregular shape after this returns
        (`PlugInFilterRunner:271-275`). Accepted rather than omitted for the reason
        `gaussian_blur.run` gives — a filter that refused the keyword could not be clicked.

        `(float)weight` and a `double` sigma, which is ij1's asymmetry and not a slip: the
        blur's parameter is a `double` and the combination's is a `float`.

        **AND ON A 32-BIT IMAGE IT CLEARS THE THRESHOLD, WHICH THE RUNNER DOES ON THE OTHER
        THREE.** Every arm of this row reaches `FloatProcessor.setPixels(int,
        FloatProcessor)` — `blurGaussian:188` calls it once per channel — and that method
        ends `setMinAndMax`, which is `resetThreshold()` at `FloatProcessor.java:132`. The
        question is only *whose* processor it lands on:

          * 8-bit, 16-bit and RGB take `CONVERT_TO_FLOAT`, so the `setPixels` inside the
            blur clears a throwaway `FloatProcessor` and the one that reaches the image is
            `PlugInFilterRunner.java:260`'s. That is where `plugin_filter_runner` does it.
          * 32-bit does not convert (`:241`'s `!(ip instanceof FloatProcessor)`), so the
            filter is handed the image's own processor and the blur's `setPixels` is the
            only one there is.

        The reference's `runner` group has `thr=none` on all six rows including both
        32-bit ones, which is what says the two arms agree on the observable while
        disagreeing on the line. `gaussian_blur.run:846-851` is the same assignment for the
        same reason, one class over, and `Gaussian Blur...` reaches it on all four types
        because it declares no `CONVERT_TO_FLOAT`.

        The test is on the **image's** type and not the plane's: `run` is handed a 32-bit
        plane on every arm, because that is what `CONVERT_TO_FLOAT` means, so a plane test
        would clear an RGB image's threshold where `ColorProcessor` has no `setMinAndMax`
        at all.
        """
        out = self.sharpen_float(plane, self.sigma, self.weight, roi=roi,
                                 snapshot=snapshot)
        if self.imp is not None and self.imp.processor().image_type == GRAY32:
            self.imp.min_threshold = NO_THRESHOLD
        return out

    def sharpen_float(self, fp, sigma: float, weight: float, roi=None, snapshot=None):
        """`sharpenFloat`, UnsharpMask.java:46-57 — the whole of the class's arithmetic.

            if (gb == null) gb = new GaussianBlur();
            gb.blurGaussian(fp, sigma, sigma, 0.01);
            float[] pixels = (float[])fp.getPixels();
            float[] snapshotPixels = (float[])fp.getSnapshotPixels();
            int width = fp.getWidth();
            Rectangle roi = fp.getRoi();
            for (int y=roi.y; y<roi.y+roi.height; y++)
                for (int x=roi.x, p=width*y+x; x<roi.x+roi.width; x++,p++)
                    pixels[p] = (snapshotPixels[p] - weight*pixels[p])/(1f - weight);

        **`new GaussianBlur()` leaves `calledAsPlugin` false**, and that one field decides
        where the snapshot comes from. `blurGaussian:177-179` snapshots when
        `hasRoi && !calledAsPlugin`, and `hasRoi` tests the roi's **height** against the
        image's and never its width — so:

          * a roi shorter than the image re-snapshots *under* this method, and `:51` then
            reads the blur's copy rather than the runner's;
          * a full-height roi, however narrow, does not, and `:51` reads the runner's or
            nothing at all.

        Both arms are in the reference's `roi` group and they agree on the pixels, because
        the blur's snapshot is taken before it blurs anything and so holds the same values
        the runner's does. The arms differ in what happens when there is **no** runner
        snapshot: the short roi survives and the full-height one throws.

        That hoist is the one structural difference from ij1 here. ij1 reads the snapshot
        back off the processor after the blur has possibly replaced it; a frozen `Plane`
        has nowhere to put it (ADR 0007), so the same condition is evaluated one frame up
        and the array is passed down. The condition is `blurGaussian`'s own, copied with
        its line number, so the two cannot drift silently — `test_unsharp_mask` asserts
        they agree across the `roi` group's twelve rows.

        `:52`'s `width` and `:53`'s `Rectangle roi` are the loop's bounds, and the loop
        writes **only inside the roi** — so the extra lines `blurFloat` blurred above and
        below it, which `resetOutOfRoi` has already put back, stay put back.

        Raises `NullSnapshot` where ij1 raises `NullPointerException` out of `:51`, and it
        is `gaussian_blur`'s class rather than a new one: it is the same absence, one
        method later, and the reference records ij1 throwing at both.
        """
        from pyfiji.ij1 import gaussian_blur, image_processor

        if self.gb is None:                                          # :47
            self.gb = gaussian_blur.GaussianBlur()

        height, width = fp.pixels.shape                              # :52
        rect = (0, 0, width, height) if roi is None else tuple(roi)  # :53

        # `blurGaussian:176-178`, evaluated here because the snapshot it would take has to
        # reach `:51` and `Plane` cannot carry it. `sigma > 0` on both axes is the third
        # conjunct of ij1's `hasRoi`; `calledAsPlugin` is false by construction at `:47`.
        if snapshot is None and rect[3] != height and sigma > 0:
            fp, snapshot = image_processor.snapshot(fp)

        out = self.gb.blur_gaussian(fp, sigma, sigma, ACCURACY, roi=rect,
                                    snapshot=snapshot)               # :48

        if snapshot is None:                                         # :51
            raise gaussian_blur.NullSnapshot(
                "UnsharpMask.sharpenFloat:51 reads getSnapshotPixels(), and neither "
                "PlugInFilterRunner's SNAPSHOT flag nor blurGaussian's own roi arm "
                "supplied one — ij1 throws NullPointerException here")

        x, y, w, h = rect                                            # :53
        region = (slice(y, y + h), slice(x, x + w))                  # :54-55
        out.pixels[region] = _ieee_combine(snapshot[region], out.pixels[region],
                                           np.float32(weight))       # :56
        return out

    def show_dialog(self, imp, command, pfr):
        """`showDialog`, UnsharpMask.java:60-82.

        Two numbers, a preview checkbox and the *Process all N images?* question. The
        interesting half is above the dialog and is macro compatibility:

          * **`gaussian=` is rewritten to `radius=`** (`:63-67`) and `sigma` is divided by
            2.5 on the way out (`:79`). One rule split across the method, and the division
            is guarded by `oldMacro` rather than by the key, so a macro that set the key
            twice takes the division once. `gaussian_blur.show_dialog` carries the mirror
            image of this — `radius=` rewritten to `sigma=` — for the same ij1 version.
          * **The clamps** at `:70-72`: `sigma = Math.abs(sigma)`, then `weight` into
            `[0, WEIGHT_CEILING]`. They act on the *statics*, so they are the reason the
            remembered value a second click sees is never the one that would divide by
            zero — and they are above `sharpen_float`, which is why that method clamps
            nothing.

        Unlike `gaussian_blur`'s, this dialog is a plain `GenericDialog(command)` (`:69`)
        and not `GUI.newNonBlockingDialog`, so the guard that module needed does not arise.

        **There is no write-back statement here at all**, and that is the other difference
        from `gaussian_blur.show_dialog:99-102`. That class copies its instance fields into
        its statics inside `if (options == null)`, so a macro leaves the remembered defaults
        alone. This one has no instance fields to copy: `dialogItemChanged` assigns the
        statics directly on every keystroke, so a **macro** changes them too and the next
        click starts from whatever the last macro said. Recorded because it is a difference
        between two classes doing the same job, not because anything in a committed cell
        turns on it — and it is why the clamps below write `SIGMA_S`/`WEIGHT_S` as well as
        the instance attributes.

        The return is `IJ.setupDialog(imp, flags)` (`:81`), so a click with a stack in front
        stops by name at the *Process all N images?* box and a single image runs — see
        `ij.setup_dialog`, which is the arm `macro-fork.tsv:331` recorded.
        """
        from pyfiji.ij1 import generic_dialog, macro
        from pyfiji.ij1.ij import setup_dialog

        global SIGMA_S, WEIGHT_S

        options = macro.get_options()                                # :61
        old_macro = False                                            # :62
        if options is not None:                                      # :63
            if OLD_MACRO_KEY in options:                             # :64
                old_macro = True                                     # :65
                macro.set_options(options.replace(OLD_MACRO_KEY, NEW_MACRO_KEY))   # :66
        gd = generic_dialog.GenericDialog(command)                   # :69
        SIGMA_S = self.sigma = abs(self.sigma)                       # :70
        if self.weight < 0:                                          # :71
            self.weight = 0.0
        if self.weight > WEIGHT_CEILING:                             # :72
            self.weight = WEIGHT_CEILING
        WEIGHT_S = self.weight
        gd.add_numeric_field(RADIUS_LABEL, self.sigma, RADIUS_DIGITS,
                             RADIUS_COLUMNS, RADIUS_UNITS)           # :73
        gd.add_numeric_field(WEIGHT_LABEL, self.weight, WEIGHT_DIGITS)   # :74
        gd.add_preview_checkbox(pfr)                                 # :75
        gd.add_dialog_listener(self)                                 # :76
        gd.show_dialog()                                             # :77
        if gd.was_canceled:                                          # :78
            return plugin_filter.DONE
        if old_macro:                                                # :79
            SIGMA_S = self.sigma = self.sigma / OLD_MACRO_SIGMA_RATIO
        # `IJ.register(this.getClass())` at `:80` — see the module docstring.
        return setup_dialog(imp, self.flags)                         # :81

    def dialog_item_changed(self, gd, event):
        """`dialogItemChanged`, UnsharpMask.java:84-90 — and it **vetoes**.

            sigma = gd.getNextNumber();
            weight = gd.getNextNumber();
            if (sigma < 0 || weight < 0 || weight > 0.99 || gd.invalidNumber())
                return false;
            else return true;

        Both numbers are read **before** the test, and in the order the fields were added,
        so a veto still leaves the two fields assigned — which is why the statics can end a
        cancelled dialog holding values the clamp would have rejected, and why `:70-72`
        clamps again the next time round.

        Returning false is what `notifyListeners` walks: it disables the OK button and the
        preview checkbox and skips every later listener, the runner included
        (`GenericDialog.java:1852-1857`).

        **The two assignments are to `static` fields in ij1**, so a keystroke that is then
        vetoed still moves what the next click starts from — and a macro does too, because
        nothing here is guarded by `Macro.getOptions()`. `SIGMA_S`/`WEIGHT_S` are that
        storage; the instance attributes beside them are this port's seam and are described
        in `__init__`.

        **This is the one method of the class the reference does not measure.** Reading
        numbers takes a live `GenericDialog`, which is a `java.awt.Dialog`, and
        `tools/unsharp_mask_reference.js`'s header says why it opens none. The predicate is
        pinned against the source text in `tests/test_unsharp_mask.py` instead, and that is
        a reading rather than a measurement.
        """
        global SIGMA_S, WEIGHT_S

        SIGMA_S = self.sigma = gd.get_next_number()                  # :85
        WEIGHT_S = self.weight = gd.get_next_number()                # :86
        if (self.sigma < 0 or self.weight < 0                        # :87
                or self.weight > WEIGHT_CEILING or gd.invalid_number):
            return False                                             # :88
        return True                                                  # :89

    def set_n_passes(self, n_passes: int) -> None:
        """`setNPasses`, UnsharpMask.java:95-98 — a forward, and the **second** lazy `new`.

            if (gb == null) gb = new GaussianBlur();
            gb.setNPasses(nPasses);

        The class's own comment says why: *"Since most computing time is spent in
        GaussianBlur, forward the information about the number of passes to Gaussian Blur.
        The ProgressBar will be handled by GaussianBlur."*

        `GaussianBlur.setNPasses` is `2 * nChannels * nPasses` and its `nChannels` is at
        the field initialiser of 1, because the only line that sets it to 3 is
        `GaussianBlur.showDialog:79` and nothing here calls that. So an RGB image reports
        two passes per channel three times rather than six once — the reference's `passes`
        group is the arithmetic and its `runner` group is the three calls.
        """
        from pyfiji.ij1 import gaussian_blur

        if self.gb is None:                                          # :96
            self.gb = gaussian_blur.GaussianBlur()
        self.gb.set_n_passes(n_passes)                               # :97


#: `Process ▸ Filters ▸ Unsharp Mask...`, and it **is** an `IJ_Props.txt` row:
#: `src/pyfiji/ij1/IJ_Props.txt:329` is
#: `filters07="Unsharp Mask...",ij.plugin.filter.UnsharpMask`, so the label reaches the menu
#: through the props table that `menus.py` already reads and this file adds no item to it.
#: One row, one class, no argument.
MENU_ROWS = {"Unsharp Mask...": ""}
MENU_COMMAND = UnsharpMask
