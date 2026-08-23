"""TRANSCRIPTION — ij/plugin/filter/LutApplier.java, `Image ▸ Lookup Tables ▸ Apply LUT` —
**five lines of it, which is the whole of what the row's evidence covers.**

    void apply(ImagePlus imp, ImageProcessor ip) {
        if (ip.isThreshold()) {
            imp.unlock();
            IJ.runPlugIn("ij.plugin.Thresholder", "skip");
            return;
        }

`:27-32`. [ADR 0014](../../../docs/adr/0014-evidence-tiers.md)'s fixed precondition **sets a
threshold**, so the first statement of the method under test hands the row to another class
and returns — which is why both of this row's recorded cells are `ij.plugin.Thresholder`'s.
They are not quite `Make Binary`'s: the two differ by the missing `undo` term on both
specimens and by `img.thr` on specimen A, and both differences are the *runner*'s rather than
this file's — see below.
[#146](https://github.com/aseeber/PyFiji/issues/146) is where that was found, by deriving the
cells rather than by reading this file, and it is `CONTEXT.md`'s hundred-and-thirtieth
caution: *the class a menu row names is not necessarily the class that does the work.*

So `:33-102` — 70 of the class's 130 lines — has **zero reference rows out of 424**: the
display-range gate, the 256- or 65536-entry table, `getDefault16bitRange`, `ip.reset(mask)`,
the RGB arm, `applyRGBStack`, the `IJ.setupDialog` stack branch and `ContrastAdjuster.update`.
Every one refuses by name in `apply` below. Naming them individually rather than refusing the
method wholesale is ADR 0018's rule and it earns its keep here: the next ticket to reach this
row is the one that gives PyFiji a `Brightness/Contrast` window, and it needs to know which of
the eight it is paying for.

WHY THIS ROW GOES THROUGH `PlugInFilterRunner` AND WHY THAT DECIDES A CELL
=========================================================================
`LutApplier` is a `PlugInFilter`, so `executer.is_filter` sends it through
`PlugInFilterRunner` (`ij1/plugin_filter_runner.py`) rather than calling `run(arg)`. Two lines
of the runner then produce the whole difference between this row's cells and `Make Binary`'s,
and neither is in this file:

* **`:116-118` re-arms the undo slot.** `Thresholder` empties it (`Thresholder.java:123`); the
  runner puts `FILTER` back because a snapshot was taken. So `Apply LUT`'s cell has **no
  `undo` term** — the slot ends where the precondition left it — while `Make Binary`'s reads
  `undo=0`. The same work through two doors leaves the undo slot differently.
* **`:122-123` clears the mask threshold, on one specimen out of two.** `resetBinaryThreshold`
  is called on the processor the runner captured *before* the filter ran. On the 8-bit
  specimen that object is still the image's, so the reset lands and the cell reads
  `img.thr=none`; on the 16-bit one `Thresholder.applyShortOrFloatThreshold:317` replaced the
  stack, so the runner is holding something detached and the cell keeps `img.thr=255-255`.
  **Same value, same call, opposite outcome, and the only difference is which object the
  runner is still holding** — see `plugin_filter_runner.PlugInFilterRunner._one_slice` for
  what stands in for that identity here, and `docs/wayfinder/thresholder.md` §1 for why ADR
  0007 has no home for it — plus §2, which is the control that stops the rule collapsing into
  a constant.

`imp.unlock()` at `:29` is not housekeeping. The runner locked the image at its own `:57`, and
`Thresholder.applyThreshold:160` locks it again — ij1's lock is a per-thread counter, so the
nested lock would succeed either way, and ij1 releases it anyway. Transcribed because the
count is observable through `img.lock` and because a reader should see that this method hands
the image over rather than sharing it.
"""
from __future__ import annotations

from pyfiji.ij1 import plugin_filter
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.thresholder import Thresholder


class LutApplier:
    """`ij.plugin.filter.LutApplier`, `:12-130` — a `PlugInFilter` with three fields."""

    def __init__(self):
        self.imp = None                                      # :13
        self.min = 0                                         # :14
        self.max = 0
        #: `:15`. Written only by `applyRGBStack`'s cancel path, which is refused, and read
        #: by nothing in the class — ij1 leaves it for a caller that does not exist.
        self.canceled = False

    def setup(self, arg, imp):
        """setup, `:17-21` — the flags, and **no `DOES_32`**.

            int baseOptions = DOES_8G+DOES_8C+DOES_16+DOES_RGB;
            return baseOptions;

        Four type bits and nothing else: no `DOES_STACKS`, so the runner takes its
        single-slice path (`PlugInFilterRunner:95`, `do_stack` false) even on a 17-slice
        stack; no `NO_CHANGES`, so a snapshot is taken and the undo slot is re-armed; no
        `KEEP_THRESHOLD`, which is what lets `:122-123` fire at all; and no `SUPPORTS_MASKING`,
        so the roi's mask never reaches the filter.

        **A 32-bit image cannot reach this row**, which is worth saying because
        `Thresholder.applyShortOrFloatThreshold` has a `GRAY32` arm: it is reachable from
        `Make Binary` and not from here. `check_image_plus` is what turns the missing bit into
        ij1's *"32-bit images are not supported"*.
        """
        self.imp = imp                                       # :18
        return (plugin_filter.DOES_8G + plugin_filter.DOES_8C               # :19
                + plugin_filter.DOES_16 + plugin_filter.DOES_RGB)

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """run, `:23-25` — `apply(imp, ip)`, and it returns **nothing**.

        `plugin_filter_runner`'s contract is `run(plane, *, roi, mask, snapshot) -> Plane |
        None`, and `None` normally means a filter that clears `NO_CHANGES` has nothing to
        write back — a contract error. **This filter is the exception, and it is ij1's shape
        rather than a gap**: the work is done by `Thresholder` against the `ImagePlus`
        directly, in place on the 8-bit arm and by replacing the stack on the 16-bit one, so
        the pixels are already in the image before this returns. There is no `Plane` to hand
        back that the runner could usefully write, and on the 16-bit specimen writing one
        back would push 16-bit samples into the 8-bit store the conversion just installed.

        The runner's `_call` is what knows this, through `changes_the_image_itself`; see there
        for why that is a declaration on the filter rather than a special case in the runner.
        """
        self.apply(self.imp, plane)                          # :24

    #: NOT an ij1 field. `PlugInFilterRunner._call` reads it: this filter clears
    #: `NO_CHANGES` and returns no pixels, because it mutates the `ImagePlus` itself. ij1
    #: needs no equivalent — its `run(ImageProcessor)` is `void` and the processor *is* the
    #: image's — so this is ADR 0007's value object showing through the runner's contract,
    #: declared here where the reason lives rather than special-cased by class name in the
    #: runner. See `run` above.
    changes_the_image_itself = True

    def apply(self, imp, ip):
        """apply, `:27-103` — **the first branch, then eight named refusals.**

        The measured path is `:28-32` and nothing else. Everything below the branch is a
        display-range operation on an image with no threshold, which ADR 0014's precondition
        makes unreachable for all 424 rows; the refusals are ordered as ij1's own statements
        are, so a reader following a line number lands on the right one.
        """
        # `:28`'s `ip.isThreshold()` asks the **processor**, and the `ip` the runner hands a
        # PyFiji filter is a `Plane` — a frozen value with "no ROI, no mask, no snapshot, no
        # threshold" (`image_processor.Plane`). So the question goes to the image, which is
        # where ADR 0007 keeps the pair, and `ImagePlus.is_threshold` is ij1's own one-line
        # delegation to the same field (`ImagePlus.java:3060-3062`). The substitution is named
        # rather than silent because it is the *only* line of this method that runs.
        if imp.is_threshold():                               # :28, ip.isThreshold()
            # **Unobservable here, and named rather than dropped**: ij1's lock is a per-thread
            # counter, both locks are taken on one thread, and `Thresholder.applyThreshold:160`
            # would succeed nested. So `img.lock` ends 0 with or without this line, and a
            # mutation pass survives on it. Testing it would mean locking from a second thread,
            # which is a test of `ImagePlus.lock` rather than of this row.
            imp.unlock()                                     # :29
            # `IJ.runPlugIn("ij.plugin.Thresholder", "skip")` (`:30`). ij1 resolves the class
            # by name through the command table's reflection; PyFiji resolves it by import,
            # which is `executer`'s own note on `runPlugIn`. `"skip"` is the argument that
            # clears `showLegacyDialog` without setting `convertToMask` — see
            # `Thresholder.run`.
            Thresholder().run("skip")                        # :30
            return                                           # :31
        self.min = int(imp.display_range()[0])               # :33
        self.max = int(imp.display_range()[1])               # :34
        depth = imp.bit_depth()                              # :35
        if not IJ.is_macro() and depth in (8, 24) and self.min == 0 and self.max == 255:
            raise NotTranscribed(                            # :36-42
                "LutApplier.apply's display-range gate (:36-42) — IJ.error(\"Apply LUT\", "
                "\"The display range must first be updated…\"). A click-only path (the "
                "guard is `!IJ.isMacro()`), and PyFiji has no modal message box.")
        if imp.image_type == COLOR_RGB:                      # :43-54
            raise NotTranscribed(
                "LutApplier.apply's COLOR_RGB arm (:43-54) — ip.reset()/setMinAndMax for a "
                "single image, applyRGBStack for a stack (:109-128, which shows a "
                "showMessageWithCancel), then ColorProcessor.caSnapshot(false) and "
                "ContrastAdjuster.update(). Needs the ColorProcessor contrast snapshot and "
                "the B&C window; see `apply_rgb_stack`.")
        raise NotTranscribed(
            f"LutApplier.apply's table (:55-102) — the whole of what this row does to an "
            f"image with no threshold, and no reference row reaches it (ADR 0014's "
            f"precondition sets one). Six parts: ip.resetMinAndMax (:55); "
            f"getDefault16bitRange (:59-61), a session setting ContrastAdjuster owns; the "
            f"{'65536' if depth == 16 else '256'}-entry ramp table (:63-72); imp.getMask "
            f"and ip.reset(mask) (:73, :88, :94, :98), which is the roi-shaped undo "
            f"PlugInFilterRunner does for a masking filter and this does by hand; "
            f"IJ.setupDialog's Process Stack? question (:76-91), whose ten arms #144 "
            f"measured; and ContrastAdjuster.update (:105-107). "
            f"min={self.min} max={self.max} depth={depth}")

    def apply_rgb_stack(self, imp):
        """applyRGBStack, `:109-128` — **refused**: a modal question, then a range per slice.

        `IJ.showMessageWithCancel("Update Entire Stack?", …)` and, if accepted,
        `setMinAndMax(min, max)` on every slice but the current one. Two mechanisms: the modal
        message box and the RGB display-range rule `color_processor.set_min_and_max` has but
        nothing here calls.

        **This refusal used to call the modal box "the map's largest, 263 rows" and
        [#150](https://github.com/aseeber/PyFiji/issues/150) measured that it is not.** 276
        backlog rows name the family; 250 of them name only `IJ.error`/`IJ.showMessage`, which
        `ij.Ij.error` already answers by storing `lastErrorMessage` and logging. Of the 26 that
        ask a *question*, exactly one — `Edit ▸ Options ▸ Reset... ` — reaches it
        unconditionally on the row's own click arm. The two refusals here are on *arms* of rows
        that already run, which is the honest way to count them.

        Named as its own method rather than folded into `apply`'s RGB refusal because the
        *cancel* path is what writes `self.canceled`, and that field would otherwise look
        like dead state rather than an unbuilt path's.
        """
        raise NotTranscribed(
            f"LutApplier.applyRGBStack (:109-128) — showMessageWithCancel(\"Update Entire "
            f"Stack?\") and then one setMinAndMax per slice ({imp.stack_size()} here). "
            f"Needs the modal message-box host.")


#: `Menus.java`'s `Image ▸ Lookup Tables ▸ Apply LUT`, no argument. Declared here because the
#: label names this class, even though the work is `thresholder`'s — see the module docstring.
MENU_ROWS = {"Apply LUT": ""}
MENU_COMMAND = LutApplier
