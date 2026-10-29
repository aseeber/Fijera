"""TRANSCRIPTION — ij/plugin/filter/Filters.java, and six rows across three submenus.

Ninety-five lines of ij1 whose `run` is six `if (arg.equals(...))` blocks and nothing else
([#427](https://github.com/aseeber/PyFiji/issues/427)). The class holds no pixels and does
no arithmetic: every one of the six rows is a call to a method of `ImageProcessor`, and the
whole of what this file adds is *which* method, *what it does to the display range
afterwards*, and *one dialog*.

    Edit ▸ Invert                            invert    ip.invert()            :35-41
    Process ▸ Smooth                         smooth    ip.smooth()            :43-48
    Process ▸ Sharpen                        sharpen   ip.sharpen()           :50-55
    Process ▸ Find Edges                     edge      ip.findEdges()         :57-62
    Process ▸ Noise ▸ Add Noise              add       ip.noise(25.0)         :64-67
    Process ▸ Noise ▸ Add Specified Noise... noise     ip.noise(sd)           :69-86

THE SIX ROWS ARE FOUR DOORS AND THE DOORS DO NOT AGREE
======================================================

`smooth()` and `findEdges()` are `filter(BLUR_MORE)` and `filter(FIND_EDGES)`; `sharpen()`
is a nine-integer kernel and `convolve3x3`; `invert()` is `process(INVERT, 0.0)`; `noise()`
is its own abstract method. **Each of the four is abstract or overridden four ways**, so
these six menu rows reach *nineteen* distinct implementations, and the ones that look most
alike are the ones that differ most:

* **The border ring.** `filter` hands the 8-bit border to `ByteProcessor.filterEdge` and
  clamps it; `filter3x3` on 16- and 32-bit replicates the edge inside one loop;
  `ColorProcessor.blurMore` replicates too — but `ColorProcessor.convolve3x3`, which is
  where `Sharpen` lands, writes **only the interior**. So `Smooth` rewrites an RGB image's
  outermost pixels and `Sharpen` does not, and nothing in the menu says so.
* **The `width>1` guard.** `ImageProcessor.smooth`, `sharpen` and `findEdges` each open with
  it (`:1634`, `:1640`, `:1649`), and `ColorProcessor.findEdges` **overrides the method**
  (`:820-822`) without one — which reads as an exemption for RGB and is not: the arm it
  reaches calls `r.findEdges()` on three `ByteProcessor`s, and those inherit the guarded
  method. The exemption cancels itself three lines later, and the specimen that settled it
  is `columnRGB`.
* **The rounding.** `Smooth` is `(sum+4)/9` in `int` on 8- and 16-bit, the same arithmetic
  scaled by 65536 and 256 inside a packed word on RGB, and a **multiply by a float32
  reciprocal** on 32-bit. `float_processor.BLUR_MORE_SCALE` is that number, and its note is
  the one place a reader is told the truncated literal ij1 typed is exactly a ninth's
  float32 and the *multiply* is what differs from a divide.
* **The display range.** `noise` calls `resetMinAndMax` on 16- and 32-bit and not on 8-bit
  or RGB; `invert` resets, inverts and *restores* on 16-bit, and touches nothing on the
  other three.

WHAT THE CLASS ITSELF ADDS, WHICH IS FOUR THINGS
================================================

**1. `noRoi`, and it fires on a selection that is not an area.** `setup:22-24` sets the flag
when `imp.getRoi()` is non-null and `!roi.isArea()`, and `run:32-33` answers it with
`ip.resetRoi()` — so clicking `Smooth` with a *line* selection filters the whole image
rather than nothing. It is the first statement of `run`, before the argument is looked at,
so it governs all six rows.

**2. `slice`, a per-instance counter that two arms read for different reasons.** The `invert`
arm increments it and compares it with the stack size, to call `resetDisplayRange()` exactly
once, on the last slice of a 16-bit stack (`:38-39`). The `noise` arm increments it and shows
its dialog only when it is 1 (`:73`), so a stack is asked for a standard deviation once and
noised with it throughout. One field, two uses, and neither is what the name suggests.

**3. `canceled`, which is how a cancelled dialog stops a whole stack.** `:70-71` returns
immediately when it is set, and `:77-80` sets it. Without that field a cancel would only skip
the slice that was asked.

**4. `DOES_ALL - DOES_8C`.** `setup:26` subtracts 8-bit colour from the all-types flag, so
these six rows are **93** where `Process ▸ Shadows`' are 95 — and an indexed-colour image is
refused by `PlugInFilterRunner`'s type check rather than by anything here. That subtraction
is ij1's own, `DOES_ALL` being a sum of five bits (`plugin_filter.py`), and it is the only
appearance of the idiom in this tree.

THE TWO NOISE ROWS ARE NOT THE SAME ROW WITH A DIALOG
=====================================================

`Add Noise` is `ip.noise(25.0)` — a **literal**. `Add Specified Noise...` is `ip.noise(sd)`,
where `sd` is a static initialised from `Prefs.NOISE_SD` with a default of 25.0 and
*overwritten by the dialog*. So on a fresh install the two rows agree, and on an install
where anyone has ever typed a number into the dialog they do not — and the difference
persists across restarts, because `Prefs.java:506` writes the static out through
`Filters.getSD()`. `prefs.NOISE_SD`'s note is the whole of that account; the `sd` group of
`docs/wayfinder/filters-reference.tsv` is where the two rows are driven apart.

`IJ.register(Filters.class)` at `:84` is on the `noise` arm and on no other, and it is there
for that static: it keeps the class off `Menus.updateImageJMenus()`'s fresh class loader so
the remembered standard deviation survives a plugin rescan. PyFiji has no class loader to
reset, so `ij.IJ.register` records the call rather than storing anything.

WHAT THE REFERENCE MEASURED
===========================

`docs/wayfinder/filters-reference.tsv` is ij1 1.54p answering for itself under `jjs` with no
Fiji running, built by `tools/filters_reference.js` and diffed cell for cell by
`tools/filters_survey.py --compare`. Findings in `docs/wayfinder/filters-rows.md`.

**Every arm of this class is reachable from that oracle and every one is measured**, the
`noise` dialog included: `Macro.setOptions` puts a `standard=…` in force and
`GenericDialog.showDialog` takes its macro branch (`GenericDialog.java:1509-1512`), which is
the same suppression `tools/shadows_reference.js` used for `IJ.setupDialog` and the same one
`docs/wayfinder/the-macro-fork.md` is the account of.
"""
from __future__ import annotations

from pyfiji.ij1 import image_processor, plugin_filter, prefs

#: `Filters.java:11` — `private static double sd = Prefs.getDouble(Prefs.NOISE_SD, 25.0)`.
#:
#: **`None` means *not yet read*, and the laziness is deliberate.** ij1 does this read once,
#: at class load; here the read is deferred to the first caller for `blitter.float_blit`'s
#: reason — `prefs.get` records the read and `prefs.load` refuses to arrive after a value has
#: been served, so a module that consulted the preferences at *import* time would make
#: importing `pyfiji.ij1` an act that pins the configuration. Once read, the value behaves
#: exactly as ij1's static does: the dialog overwrites it and the next click sees the new
#: number.
_sd: float | None = None


def get_sd() -> float:
    """`getSD()`, Filters.java:90-93 — *"Returns the default standard deviation used by
    Process/Noise/Add Specified Noise"*.

    **A public accessor for a private static, and it exists for exactly one caller**:
    `Prefs.savePreferences` at `Prefs.java:506` writes `Double.toString(Filters.getSD())`
    into `IJ_Prefs.txt`. So the method is the persistence half of `prefs.NOISE_SD` and not an
    API anybody calls for a number — which is why its javadoc says *"default"* about a field
    the dialog has usually already overwritten.

    PyFiji never writes preferences (ADR 0011), so nothing here reaches that call site; the
    function is transcribed because `tests/test_filters.py` reads it to assert that the
    dialog moved the static, which is the same observable ij1's own caller consumes.
    """
    global _sd
    if _sd is None:                                          # :11, the class-load read
        _sd = float(prefs.get(prefs.NOISE_SD))
    return _sd


def set_sd(value: float) -> None:
    """`sd = gd.getNextNumber()` (`Filters.java:81`), as a named write.

    ij1 assigns the field inline. A function here because the field is module state and a
    test that wants a known starting point has to be able to put one there — the shape
    `color_processor.set_weighting_factors` uses for the same reason. `None` restores the
    unread state, which is what `tests/test_filters.py` uses to prove the class-load read
    happens once.
    """
    global _sd
    _sd = None if value is None else float(value)


#: `Filters.java:65` — `ip.noise(25.0)`, the `Add Noise` row's standard deviation.
#:
#: **It is a literal and not `sd`**, which is the whole of what separates the two rows of
#: `Process ▸ Noise` this class backs. Named rather than inlined so that the coincidence with
#: `prefs.NOISE_SD`'s default of 25.0 is visible as a coincidence: the two numbers are equal
#: and independent, and a reader who assumed one was the other would expect the rows to track
#: each other forever.
ADD_NOISE_SD = 25.0

#: `Filters.java:74` — the dialog's title, and `:75` its one field's label. Both are read by
#: the macro branch of `GenericDialog.showDialog`, where the **label** is the key an options
#: string is looked up by — so `"Standard Deviation:"` is load-bearing text and not
#: decoration. `generic_dialog`'s own docstring has the lookup rule.
DIALOG_TITLE = "Gaussian Noise"
DIALOG_LABEL = "Standard Deviation:"


class Filters:
    """`Filters implements PlugInFilter`, with five fields (`:11-16`).

    `sd` is the module-level static above; the other four — `arg`, `imp`, `slice`,
    `canceled`, `noRoi` — are per-instance, and the runner builds one instance per click, so
    a stack's slices share them and two clicks do not.
    """

    def __init__(self):
        self.arg = ""                                        # :12
        self.imp = None                                      # :13
        self.slice = 0                                       # :14
        self.canceled = False                                # :15
        self.no_roi = False                                  # :16

    def setup(self, arg: str, imp) -> int:
        """`setup(String, ImagePlus)`, Filters.java:18-28 — **it refuses nothing.**

            this.arg = arg;
            this.imp = imp;
            if (imp!=null) {
                Roi roi = imp.getRoi();
                if (roi!=null && !roi.isArea())
                    noRoi = true;
            }
            int flags = IJ.setupDialog(imp, DOES_ALL-DOES_8C+SUPPORTS_MASKING);
            return flags;

        No `DONE` and no `IJ.error` anywhere in the class, so all six rows are
        specimen-dependent at the tier `command-effects.tsv` measured and none of them has an
        invariant refusal to reproduce. What can stop a click is the *runner*: `DOES_8C` is
        subtracted, so an 8-bit colour image is refused by `PlugInFilterRunner`'s type check
        (`plugin_filter_runner.wrong_type`), and `IJ.setupDialog`'s stack arm is a modal
        `YesNoCancelDialog` that asks *Process all N images?* and can answer `DONE`
        (~~*"that `ij.setup_dialog` refuses by name"*~~ until
        [#620](https://github.com/aseeber/PyFiji/issues/620) built the box). Both are
        somebody else's, which is why this method has no vocabulary of its own.

        **`DOES_ALL-DOES_8C+SUPPORTS_MASKING` is 93.** Written as the subtraction ij1 writes
        rather than as the number, because the number is only meaningful beside `Shadows`' 95
        and the one-bit difference is the point.

        **`noRoi` is decided here and consumed in `run`**, and it is the only piece of state
        `setup` computes. `roi.isArea()` is false for a line, a polyline, a point and an
        angle (`roi.Roi.is_area`), so those four selections make all six rows treat the image
        as unselected — where a rectangle or an oval makes the runner pass a rectangle and,
        for the non-rectangular ones, a mask.
        """
        from pyfiji.ij1.ij import setup_dialog

        self.arg = arg                                       # :19
        self.imp = imp                                       # :20
        if imp is not None:                                  # :21
            roi = imp.roi                                    # :22
            if roi is not None and not roi.is_area():        # :23
                self.no_roi = True                           # :24
        return setup_dialog(imp, plugin_filter.DOES_ALL      # :26-27
                            - plugin_filter.DOES_8C
                            + plugin_filter.SUPPORTS_MASKING)

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, Filters.java:30-88 — six blocks and no `else`.

        `plugin_filter_runner`'s contract: a `Plane` in, a `Plane` out, with the roi, the
        mask and the snapshot as parameters where ij1 keeps them on the processor.

        **An argument that names none of the six returns the plane unchanged.** `:87` is the
        end of the method with no fall-through arm, exactly as `Shadows.run` has none — so
        `run("smoothh")` succeeds, touches nothing and reports success.

        **`mask` is accepted and not read.** `SUPPORTS_MASKING` means the runner restores the
        outside of a non-rectangular selection after the filter returns
        (`PlugInFilterRunner.java:271`); no method this class calls consults a mask in ij1
        either.

        `snapshot` is `getPixelsCopy`'s other arm — see `_copy_mode` below.
        """
        if self.no_roi:                                      # :32
            roi = None                                       # :33, ip.resetRoi()
        if self.arg == "invert":                             # :35
            return self._invert(plane, roi)
        if self.arg == "smooth":                             # :43
            return image_processor.smooth(plane, roi, self._copy_mode(snapshot))  # :45
        if self.arg == "sharpen":                            # :50
            # **No `pixels2` here, and the door is why**: `sharpen` is `convolve3x3`, whose
            # four overrides each call `getPixelsCopy` themselves and which PyFiji's
            # `image_processor.convolve3x3` gives no parameter for. `_copy_mode` says why the
            # flag is unobservable on every path a runner can produce; this is the one arm
            # where that argument is load-bearing rather than belt-and-braces.
            return image_processor.sharpen(plane, roi)       # :52
        if self.arg == "edge":                               # :57
            return image_processor.find_edges(plane, roi,
                                              self._copy_mode(snapshot))          # :59
        if self.arg == "add":                                # :64
            return image_processor.noise(plane, ADD_NOISE_SD, roi)                # :65
        if self.arg == "noise":                              # :69
            return self._specified_noise(plane, roi)
        return plane                                         # :87, no else

    @staticmethod
    def _copy_mode(snapshot):
        """`ip.setSnapshotCopyMode(true)` … `ip.setSnapshotCopyMode(false)`, `:44`/`:46`.

        The flag makes the **next** `getPixelsCopy()` hand back the snapshot buffer itself
        instead of allocating a copy, and clear itself (`ImageProcessor.java:2688-2690`,
        `ByteProcessor.java:401-410`). It is an allocation saved and nothing else *whenever
        the snapshot still equals the pixels* — which is the only state a `PlugInFilterRunner`
        call can be in, because the runner snapshots immediately before `run` and this filter
        writes nothing first.

        So the three arms that set it are transcribed as passing the snapshot through where
        the door has somewhere to put it, and the pairs of `true`/`false` statements around
        them are this function. `byte_processor.filter_`'s `pixels2` parameter is the door;
        `tests/test_filters.py`'s
        `test_the_snapshot_a_runner_hands_this_filter_equals_the_pixels_it_is_given` asserts
        the premise rather than assuming it — driving a real `PlugInFilterRunner` over an
        **oval** selection, because a rectangle produces no snapshot at all — which is
        `tests/test_binary_rows.py`'s shape for #412's caller.
        """
        return None if snapshot is None else snapshot

    def _invert(self, plane, roi):
        """`run`'s `invert` arm, Filters.java:35-41 — one call and a **stack-end** condition.

            ip.invert();
            slice++;
            if (imp.getBitDepth()==16 && imp.getStackSize()>1 && slice==imp.getStackSize())
                imp.resetDisplayRange();
            return;

        Three terms, all of which must hold, so the reset fires **once per click on a 16-bit
        stack and never otherwise** — not on a single 16-bit image, not on an 8-bit stack, and
        not on slices 1..n-1. That is the row's whole interaction with the image window, and
        it is the reason the counter exists.

        **It is needed because `ShortProcessor.invert` deliberately puts the old range back.**
        That method resets, inverts about the reset range and restores (`:592-596`), which
        leaves a stack showing every inverted slice through a window computed for the
        *un*inverted one. So ij1 undoes its own restoration at the end of a stack — through
        `ImagePlus.resetDisplayRange`, which is a different method from
        `ImageProcessor.resetMinAndMax` and consults `prefs.DEFAULT_16BIT_RANGE` on the way.
        A single image is left with the wrong window and nothing fixes it, which is not an
        omission here but a behaviour this row has.
        """
        out = image_processor.invert(plane, roi)              # :36
        self.slice += 1                                       # :37
        if (self.imp is not None and self.imp.bit_depth() == 16  # :38
                and self.imp.stack_size() > 1
                and self.slice == self.imp.stack_size()):
            self.imp.reset_display_range()                    # :39
        return out

    def _specified_noise(self, plane, roi):
        """`run`'s `noise` arm, Filters.java:69-86 — **the only dialog in the class.**

            if (canceled) return;
            slice++;
            if (slice==1) {
                GenericDialog gd = new GenericDialog("Gaussian Noise");
                gd.addNumericField("Standard Deviation:", sd, 2);
                gd.showDialog();
                if (gd.wasCanceled()) { canceled = true; return; }
                sd = gd.getNextNumber();
            }
            ip.noise(sd);
            IJ.register(Filters.class);

        **The dialog is inside `run` and not in a `showDialog` method**, because `Filters` is
        a plain `PlugInFilter` and not an `ExtendedPlugInFilter` — so it is asked *after* the
        runner has snapshotted and started iterating, and the `slice==1` guard is what stops a
        20-slice stack from asking twenty times. `rank_filters.RankFilters.show_dialog` is the
        other shape, where the runner asks before it starts.

        **A cancel returns the slice unchanged and sets a flag**, so slices 2..n return at
        `:71` without asking. The runner has already snapshotted, so the pixels it writes back
        are the ones it was given: cancelling leaves the image alone rather than leaving it
        half noised. Verified rather than assumed — `filters-reference.tsv`'s `dialog` group
        drives a cancel over a three-slice stack.

        `sd` is read *before* the dialog (as the field's default) and written *after* it, so a
        cancelled dialog leaves the static where it was. `:81` is the only write.

        **`IJ.register` is outside the `slice==1` block**, so it runs once per slice. On a
        17-slice stack ij1 calls it seventeen times and `ImageJ.register`'s
        `if (!classes.contains(c))` (`ImageJ.java:695`) makes sixteen of them no-ops — the
        kind of line a transcription would tidy into the block above it and change the count
        `ij.IJ.registered` reports.
        """
        from pyfiji.ij1.generic_dialog import GenericDialog
        from pyfiji.ij1.ij import IJ

        if self.canceled:                                     # :70
            return plane                                      # :71
        self.slice += 1                                       # :72
        if self.slice == 1:                                   # :73
            gd = GenericDialog(DIALOG_TITLE)                  # :74
            gd.add_numeric_field(DIALOG_LABEL, get_sd(), 2)   # :75
            gd.show_dialog()                                  # :76
            if gd.was_canceled:                               # :77
                self.canceled = True                          # :78
                return plane                                  # :79
            set_sd(gd.get_next_number())                      # :81
        out = image_processor.noise(plane, get_sd(), roi)     # :83
        IJ.register(Filters)                                  # :84
        return out


#: The six rows, keyed by the label the command table draws and valued by the argument the
#: `IJ_Props.txt` or `Menus` entry carries. Four of the six are **not** in `IJ_Props.txt` at
#: all: `Menus.addPluginItem` writes them into the menu bar directly
#: (`Menus.java:152`, `:192`, `:193`, `:194`), which is why `menus.py` is their citation and
#: the props file is the other two's.
MENU_ROWS = {
    "Invert": "invert",                                      # Menus.java:152
    "Smooth": "smooth",                                      # :192
    "Sharpen": "sharpen",                                    # :193
    "Find Edges": "edge",                                    # :194
    "Add Noise": "add",                                      # IJ_Props.txt:247 noise01
    "Add Specified Noise...": "noise",                       # :248 noise02
}
MENU_COMMAND = Filters

#: Every row in `MENU_ROWS`, because every one of them is built. A label in `MENU_ROWS` and
#: not here classifies as `an unbuilt arm` and stays in the backlog
#: (`command_survey.classify_row`), which is what this tuple is for.
BUILT_LABELS = tuple(MENU_ROWS)
