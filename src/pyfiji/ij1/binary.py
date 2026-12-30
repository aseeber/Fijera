"""TRANSCRIPTION — ij/plugin/filter/Binary.java, whole.

The nine `Process ▸ Binary` rows `IJ_Props.txt:271-280` and `:287` register on this one
class — `Erode`, `Dilate`, `Open`, `Close-`, `Median`, `Outline`, `Fill Holes`,
`Skeletonize` and `Options...`. Findings: `docs/wayfinder/binary-rows.md`
([#412](https://github.com/aseeber/PyFiji/issues/412)).

EIGHT OF THE NINE MEASURED CELLS ARE A GUARD, AND THE TWO ARMS REFUSE IN DIFFERENT PLACES
=========================================================================================

`docs/wayfinder/command-effects.tsv:284-291` records the eight operational rows as `THREW`
on **both** specimens, and the two arms do not agree about why:

    arm a, 8-bit stack     8-bit binary (0 and 255 only) image required.
    arm b, 16-bit stack    "Erode" requires an image of type: ... 8-bit grayscale ...

Those are two different mechanisms two methods apart. Arm b never reaches this class's own
code at all: `PlugInFilterRunner` calls `setup` (`plugin_filter_runner.py:400`), takes the
`DOES_8G | DOES_8C` in the returned flags to `check_image_plus` (`:403`) and stops there, so
`showDialog` is never called. Arm a passes the type check — 8-bit is 8-bit — and stops one
method later, at `showDialog:82`'s `isBinary()`, because the specimen carries a 51-199
threshold and intermediate greys.

**So the reference for these eight rows says nothing whatever about morphology.** Not one
of the sixteen measured cells contains a pixel this class wrote. That is `edm.py`'s shape
one submenu over, with the same consequence and the same remedy: `Process ▸ Binary ▸ Make
Binary` and `Convert to Mask` are built (`thresholder.MENU_ROWS`) and produce exactly an
8-bit plane of 0 and 255, so the far side of the guard is one click away and the rows are
answered by transcribing the class rather than by naming what is missing behind it.

AND THE NINTH ROW'S CELL IS ONE PREFERENCE KEY, FOR TWO DIFFERENT REASONS
========================================================================

`Options...` is the only row of the nine the reference records as `OK`, at the **invariant**
tier, and its whole effect on both specimens is

    prefs=(+.binary.count=1)

That is `showDialog:75`, `Prefs.set(COUNT_KEY, count)`, and nothing else — no pixel, no
window, no log line. It is invariant because both arms take the same exit from `setup` for
*different* reasons: arm a is a `ByteProcessor` that is not binary (`:45`), arm b is not a
`ByteProcessor` at all (`:44`), and both return `NO_IMAGE_REQUIRED`. The runner then nulls
`imp` (`:405-406`), so `showDialog`'s `if (imp!=null)` block at `:64-69` — the *Do:* choice,
the preview checkbox and the dialog listener — **did not run in either reference arm**. The
dialog the cell measures has five widgets, not eight.

`macro-fork.tsv:284-291` attributes all nine rows to the same five `showDialog` sites, which
is an attribution to lines eight of them never reached and to three widgets the ninth did
not build. Its verdict column is right on both counts — `refused` for the eight, `one arm of
two` for `Options...` — and its *sites* are a static reading of the class.

**One dialog site is missing from that attribution, and it is the only one outside
`showDialog`.** `setup:47-48` runs `IJ.getNumber("Radius:", medianRadius)` for the `median`
argument alone, before the runner's type check. So `Median` is the one row of the nine whose
dialog is asked on the 16-bit specimen and whose cell still records only the type refusal —
under macro options `showDialog` disposes without showing and the default comes back
(`ij.Ij.get_number`). Not repaired here: moving `macro-fork.tsv` is a reference edit with
its own blast radius, and this is a reading of it rather than a defect in this class.

NOT TRANSCRIBED
===============

~~`ThresholdAdjuster.update()` (`:96`), fired when the *Black background* checkbox flips.
`ij.plugin.frame.ThresholdAdjuster` is a `PlugInDialog` PyFiji does not have — it is
`Image ▸ Adjust ▸ Threshold...`, itself a backlog row — and the call is a repaint of a window
that is not open. Named rather than stubbed, because a stub would claim the window had been
told.~~ Built at [#555](https://github.com/aseeber/PyFiji/issues/555), which made that row
run; `threshold_adjuster.update` returns on the first statement when `instance` is `None`, so
the call is now the *whole* of ij1's behaviour including the closed-window case this
paragraph described. The absence is struck through rather than deleted because the reading it
records — *a repaint of a window that is not open* — is why the statement is cheap.

**This line said `PlugInFrame` until [#452](https://github.com/aseeber/PyFiji/issues/452)**,
which is ij1's own mistake copied: `ThresholdAdjuster.java:932` is
`/** Overrides close() in PlugInFrame. */` above a `close()` that overrides
`PlugInDialog.close()`, and the declaration at `:18` is `extends PlugInDialog`. The
distinction became load-bearing at [#406](https://github.com/aseeber/PyFiji/issues/406), which
built `ui/plug_in_frame.PlugInFrame` — a row filed under the wrong superclass would read as
buildable today. `ij1/threshold_adjuster.py` is where the row is answered.

`escapePressed` and `IJ.escapePressed()` (`:146`, `:151-155`) are transcribed and the flag
is read; what has no expression here is `Thread.currentThread().isInterrupted()` (`:150`),
for `edm._thread_interrupted`'s reason — PyFiji's threads are not interruptible.

`ip.setSnapshotCopyMode` (`:122`, `:141`) is an allocation optimisation on `erode`/`dilate`
where the snapshot still equals the pixels, **and is observable on `outline` under
`Prefs.blackBackground=true`**: `PlugInFilterRunner` snapshots the un-inverted pixels before
`Binary.run`, `Binary.outline` inverts `ip` at `:164`, and `BinaryProcessor.process:27`
calls `parent.getPixelsCopy()`, which consumes the one-shot `snapshotCopyMode` flag
(`ByteProcessor.java:402-404`) and reads the **un-inverted snapshot** rather than the
inverted pixels — producing the 1-px outer halo after `:166`'s second invert. `outline()`
below transcribes that exact `snapshot` read whenever the runner supplies one.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import (
    byte_processor,
    edm,
    flood_filler,
    generic_dialog,
    image_processor,
    plugin_filter,
    prefs,
    rank_filters,
    threshold_adjuster,
)

#: `:15` — the ceiling `dialogItemChanged` clamps *Iterations* to.
MAX_ITERATIONS = 100

#: `:16` — the *Do:* choice's first entry, and the one that means *do nothing*. `showDialog`
#: compares against it by value (`:80`), so the string is load-bearing rather than cosmetic.
NO_OPERATION = "Nothing"

#: `:17` — the *EDM output:* choice, indexed by `EDM.getOutputType()`. Four strings for the
#: four `edm` constants, and `edm.BYTE_OVERWRITE` is `outputTypes[0]`.
OUTPUT_TYPES = ("Overwrite", "8-bit", "16-bit", "32-bit")

#: `:18` — the *Do:* choice. **The labels are not the menu's**: this list says `Close` and
#: `Fill Holes` where the menu draws `Close-` and registers `fill`, and `dialogItemChanged`
#: lower-cases whichever is chosen into `arg` (`:109`). So the preview path produces
#: `"fill holes"` and `"skeletonize"` where a click produces `fill` and `skel` — which is
#: exactly why `run` matches those two with `startswith` and the other five with `==`.
OPERATIONS = (NO_OPERATION, "Erode", "Dilate", "Open", "Close", "Outline",
              "Fill Holes", "Skeletonize")

#: `:19` — `static final String COUNT_KEY = "binary.count"`. The dotted form
#: `prefs.BINARY_COUNT` carries is `Prefs.set`'s own (`Prefs.java:227-228` stores under
#: `"." + key`), which is why the measured cell reads `.binary.count` and this constant does
#: not.
COUNT_KEY = "binary.count"

#: `:22` — *"iterations for erode, dilate, open, close"*. A **static**, so it survives the
#: click that set it and the next `Erode` uses it; module-level here for `edm._output_type`'s
#: reason, and mutated only through `dialog_item_changed`.
_iterations = 1

#: `:23` — `static int count = (int)Prefs.get(COUNT_KEY, 1)`, a class-load read of the
#: preferences file. `None` until first asked, because ij1's read happens when the class is
#: initialised and PyFiji's modules are imported at process start, long before
#: `prefs.load()`; `_count()` below is that deferral and its docstring is the argument.
_count = None

#: `:35` — the radius `IJ.getNumber` prompts for, and a static for the same reason. Note
#: `double` rather than `int`: `rank_filters.rank` takes a fractional radius and 3.0 is not
#: 3 pixels but the kernel `make_line_radii(3.0)` builds.
_median_radius = 3.0


def _count_value():
    """`Binary.count`'s class-load initialiser, deferred to first use.

    ij1 reads `Prefs.get("binary.count", 1)` when the class is initialised, which on a
    real launch is after `Prefs.load()` and before any click. PyFiji imports every
    `pyfiji.ij1` module at process start — `executer.command_modules()` walks the package —
    so a module-level `prefs.get(...)` here would read the file *before it is loaded* and
    `prefs`' own `PrefsLoadedTooLate` guard would then refuse the load outright.

    So the read is deferred to the first ask rather than moved. The observable is the same:
    a `CLASS_LOAD` key is read once per process and never again, which is what the cached
    `_count` gives, and `prefs.BINARY_COUNT`'s own note records that editing `IJ_Prefs.txt`
    between clicks cannot reach this row in ij1 either.
    """
    global _count
    if _count is None:
        _count = int(prefs.get(prefs.BINARY_COUNT))               # :23
    return _count


def reset_statics():
    """The three statics back to their declared values — **and it is not test hygiene.**

    `prefs.reset()` models a fresh JVM, and a fresh JVM re-initialises these three: Java's
    own `1` for `iterations`, a re-read of `binary.count`, `3` for `medianRadius`. Without
    this, a test that set *Iterations* to 4 would decide the next test's `Erode`, which is
    the same hazard `prefs._black_background`'s reset paragraph describes one field over —
    and here it is worse, because `iterations` is not a preference and has no file to fall
    back to.

    Called by `tests/conftest.py` beside `prefs.reset()` rather than from inside it, so that
    `prefs` does not import a command module.
    """
    global _iterations, _count, _median_radius
    _iterations = 1                                               # :22
    _count = None                                                 # :23
    _median_radius = 3.0                                          # :35


class Binary:
    """`ij.plugin.filter.Binary`, an `ExtendedPlugInFilter` over nine arguments."""

    #: `:33` — `DOES_8G | DOES_8C | SUPPORTS_MASKING | PARALLELIZE_STACKS | KEEP_PREVIEW |
    #: KEEP_THRESHOLD`, 16942659. Four readings, and the first is what the 16-bit reference
    #: arm measured:
    #:
    #: * only the two 8-bit types are offered, so `check_image_plus` refuses everything else
    #:   before `showDialog` is reached — `"Erode" requires an image of type:` is that
    #:   refusal and it belongs to `plugin_filter_runner.wrong_type`, not to this class;
    #: * `SUPPORTS_MASKING` makes the runner snapshot and restore outside a non-rectangular
    #:   selection, which is also what puts a snapshot under `setSnapshotCopyMode`;
    #: * `KEEP_THRESHOLD` protects the binary threshold `run:142` sets, exactly as it
    #:   protects `EDM`'s watershed arm — the runner would otherwise clear it two lines
    #:   later (`PlugInFilterRunner.java:122-123`);
    #: * `KEEP_PREVIEW` is the extended-interface bit `GaussianBlur` also sets, and it is
    #:   dormant here for `plugin_filter_runner`'s stated reason: the preview thread is
    #:   unbuilt, so ij1's own `else` runs `killPreview()` and zeroes `previewTime`.
    SETUP_FLAGS = (plugin_filter.DOES_8G | plugin_filter.DOES_8C
                   | plugin_filter.SUPPORTS_MASKING | plugin_filter.PARALLELIZE_STACKS
                   | plugin_filter.KEEP_PREVIEW | plugin_filter.KEEP_THRESHOLD)

    def __init__(self):
        self.arg = ""                   # `:26`, and `dialogItemChanged` rewrites it
        self.imp = None                 # `:27` — *"null if only setting options"*
        self.pfr = None                 # `:28`
        self.do_options = False         # `:29`
        self.previewing = False         # `:30`
        self.escape_pressed = False     # `:31`
        self.foreground = 0             # `:32`
        self.background = 0             # `:32`
        self.flags = self.SETUP_FLAGS   # `:33`
        self.n_passes = 0               # `:34`
        #: `:24` — *"for dialog; will be copied to 'arg' for actual previewing"*. An
        #: **instance** field where the three parameters above it are statics, so the chosen
        #: operation does not survive the click and *Iterations* does.
        self.operation = NO_OPERATION

    # ------------------------------------------------------------ the row's own
    def setup(self, arg, imp):
        """`setup`, :37-50 — **and the binary guard is not here.**

        Three things happen and none of them is the check a reader expects. `IJ.register`
        (`:39`) is ij1's class-loader bookkeeping and has no expression here.

        **The `options` arm downgrades rather than refusing** (`:41-46`). Three tests in
        sequence — no image, not a `ByteProcessor`, not binary — and every one of them
        returns the *same* `NO_IMAGE_REQUIRED`, which is not an error: it tells the runner
        this row wants no image, so the dialog opens anyway and simply has nothing to
        preview on. Both reference specimens take it, by different tests, which is the whole
        of why `Options...`' cell is invariant.

        **The `median` arm prompts, here, before the runner has checked the type**
        (`:47-48`). `setup` is called at `plugin_filter_runner.py:400` and
        `check_image_plus` at `:403`, so on a 16-bit image the *Radius:* dialog is asked and
        *then* the row is refused for its bit depth. The module docstring has what the
        reference did and did not record about that.

        **And the return is unconditional** (`:49`): the eight operational rows leave
        `setup` with the full flag word whatever the image is. Their guard is
        `show_dialog`'s.
        """
        self.arg = arg                                            # :38
        self.do_options = arg == "options"                        # :40
        if self.do_options:                                       # :41
            if imp is None:                                       # :42
                return plugin_filter.NO_IMAGE_REQUIRED
            plane = imp.processor()                               # :43
            # `:44`'s `!(ip instanceof ByteProcessor)`. The class test is a bit-depth test
            # here, as everywhere in this port — `image_processor.is_binary` makes the same
            # two-step and its docstring is the argument.
            if plane.image_type not in (image_processor.GRAY8,
                                        image_processor.COLOR_256):
                return plugin_filter.NO_IMAGE_REQUIRED
            if not byte_processor.is_binary(plane.pixels):        # :45
                return plugin_filter.NO_IMAGE_REQUIRED
        if arg == "median":                                       # :47
            from pyfiji.ij1.ij import IJ

            global _median_radius
            _median_radius = IJ.get_number("Radius:", _median_radius)   # :48
        return self.flags                                         # :49

    def show_dialog(self, imp, command, pfr):
        """`showDialog`, :52-88 — the options dialog, or the guard the other eight meet.

        **The `else` at `:81-87` is where eight of the nine rows end on specimen a**, and it
        is three statements: cast, `isBinary`, `IJ.error`. The cast is unchecked
        (`((ByteProcessor)imp.getProcessor())`) and safe only because `check_image_plus` has
        already refused everything that is not a `ByteProcessor` — which is why arm b's
        refusal arrives from the runner and not as a `ClassCastException`.

        Two divergences from the recorded cell, both declared and both `edm.EDM.setup`'s:
        PyFiji's log line is `<<error>> <msg>` where Fiji's is `(Fiji Is Just) ImageJ:
        <msg>` (the app name is `imagej-legacy`'s patch and is nowhere in the pinned tree),
        and `Macro canceled` is a thrown `RuntimeException` there and `macro.aborted()` here.

        **The `options` arm builds five widgets, or eight** (`:53-80`). The `if (imp!=null)`
        at `:64` adds the *Do:* choice, the preview checkbox and the dialog listener; with
        `imp` nulled by `NO_IMAGE_REQUIRED` it adds none of them, and that is the arm both
        reference specimens took. `previewing` is set inside that block and cleared
        unconditionally after `showDialog` (`:68`, `:72`), so it is true only while the
        modal dialog is up — `doIterations` reads it to decide whether to write a status
        line.

        **`Prefs.set(COUNT_KEY, count)` is at `:75`, after the cancel test and before
        everything else**, so a dialog that was *answered* writes the key even if the chosen
        operation is `Nothing` and the method returns `DONE` two lines later. That ordering
        is the whole of `Options...`' measured cell.

        **The two exits are not the same `DONE`** (`:78` and `:80`). With no image the
        method reads the dialog back by hand — `dialogItemChanged(gd, null)`, because
        nothing else will call the listener that was never added — and returns. With an
        image it returns `DONE` for `Nothing` and `IJ.setupDialog` otherwise, which is the
        only path in this class that can reach `run` from the `options` argument.
        """
        from pyfiji.ij1 import ij
        from pyfiji.ij1.ij import IJ, setup_dialog

        global _count
        if self.do_options:                                       # :53
            self.imp = imp                                        # :54
            self.pfr = pfr                                        # :55
            _count = min(max(_count_value(), 1), 8)               # :56-57
            gd = generic_dialog.GenericDialog("Binary Options")   # :58
            gd.add_numeric_field(                                 # :59
                "Iterations (1-" + str(MAX_ITERATIONS) + "):", _iterations, 0, 3, "")
            gd.add_numeric_field("Count (1-8):", _count, 0, 3, "")     # :60
            gd.add_checkbox("Black background", prefs.black_background())   # :61
            gd.add_checkbox("Pad edges when eroding", prefs.pad_edges)      # :62
            gd.add_choice("EDM output:", list(OUTPUT_TYPES),                # :63
                          OUTPUT_TYPES[edm.get_output_type()])
            if imp is not None:                                   # :64
                gd.add_choice("Do:", list(OPERATIONS), self.operation)      # :65
                gd.add_preview_checkbox(pfr)                      # :66
                gd.add_dialog_listener(self)                      # :67
                self.previewing = True                            # :68
            gd.add_help(ij.URL2 + "/docs/menus/process.html#options")       # :70
            gd.show_dialog()                                      # :71
            self.previewing = False                               # :72
            if gd.was_canceled:                                   # :73-74
                return plugin_filter.DONE
            prefs.set(prefs.BINARY_COUNT, _count)                 # :75
            if imp is None:                                       # :76
                self.dialog_item_changed(gd, None)                # :77
                return plugin_filter.DONE                         # :78
            return (plugin_filter.DONE if self.operation == NO_OPERATION      # :80
                    else setup_dialog(imp, self.flags))
        if not byte_processor.is_binary(imp.processor().pixels):  # :82
            IJ.error("8-bit binary (0 and 255 only) image required.")   # :83
            return plugin_filter.DONE                             # :84
        return setup_dialog(imp, self.flags)                      # :86

    def dialog_item_changed(self, gd, e):
        """`dialogItemChanged`, :90-112 — the listener, **and the fields are read in order.**

        Every `get_next_*` is positional (`generic_dialog`'s counters), so this method and
        `show_dialog`'s widget order are one contract: adding a field to one without the
        other silently shifts every read after it. That is why the five unconditional reads
        come first and the sixth is behind the same `imp != None` the sixth widget was.

        **It returns `False` on an invalid entry and that is a veto, not an error**
        (`:101-106`). `generic_dialog.notify_listeners` stops the chain at the first `False`
        and disables OK and the preview checkbox — so a typed `0` in *Iterations* is
        corrected to 1 *and* refuses the dialog, and the user sees a disabled button rather
        than a message. The clamping happens either way, which is why the corrected value is
        what the next click starts from.

        **`Prefs.blackBackground` is compared before it is written** (`:93-96`) so that
        `ThresholdAdjuster.update()` fires only on a change. That call was a named absence
        until [#555](https://github.com/aseeber/PyFiji/issues/555) built the window; the
        comparison is still the part that decides.

        **`setSmartRecording` brackets the EDM choice alone** (`:98-100`), and the condition
        is *the output type is currently Overwrite* — ij1's way of keeping a default-valued
        choice out of a recorded macro.
        """
        global _iterations, _count
        _iterations = int(gd.get_next_number())                   # :91
        _count = int(gd.get_next_number())                        # :92
        bb = prefs.black_background()                             # :93
        prefs.set_black_background(gd.get_next_boolean())         # :94
        if prefs.black_background() != bb:                        # :95-96
            threshold_adjuster.update()
        prefs.pad_edges = gd.get_next_boolean()                   # :97
        gd.set_smart_recording(edm.get_output_type() == 0)        # :98
        edm.set_output_type(gd.get_next_choice_index())           # :99
        gd.set_smart_recording(False)                             # :100
        is_invalid = gd.invalid_number                            # :101
        if _iterations < 1:                                       # :102
            _iterations, is_invalid = 1, True
        if _iterations > MAX_ITERATIONS:                          # :103
            _iterations, is_invalid = MAX_ITERATIONS, True
        if _count < 1:                                            # :104
            _count, is_invalid = 1, True
        if _count > 8:                                            # :105
            _count, is_invalid = 8, True
        if is_invalid:                                            # :106
            return False
        if self.imp is not None:                                  # :107
            self.operation = gd.get_next_choice()                 # :108
            self.arg = self.operation.lower()                     # :109
        return True                                               # :111

    def set_n_passes(self, n_passes):
        """`setNPasses`, :114-116 — stores, and nothing here reads it.

        ij1 does not read it either: `nPasses` is assigned at `:115` and appears nowhere
        else in the class. Kept because the method is the `ExtendedPlugInFilter` interface's
        and `plugin_filter_runner._is_extended` duck-types on it — a filter without it is
        not an extended filter, and this one is.
        """
        self.n_passes = n_passes                                  # :115

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, :118-143 — the polarity, then one of seven arms.

        **The polarity is two lines and it is the only place the preference reaches the
        pixels** (`:119-121`): `fg` is 255 when the background is black, flipped again if
        the LUT is inverted, and `background` is its complement. An inverted LUT and a black
        background cancel — the same two-term cancellation `set_binary_threshold` and
        `EDM.setup` each spell, and the third site of it in this port.

        `roi` and `mask` are the runner's. The roi is passed through to every arm that has a
        loop over it; `mask` is unread here because `SUPPORTS_MASKING` puts the restoring in
        the runner (`ByteProcessor.java:192`, `ip.reset(ip.getMask())`) rather than in the
        filter, which is the contract `gaussian_blur` documents from the other side.

        **`skel` is the only argument that resets the roi** (`:130`), so `Skeletonize` runs
        on the whole image whatever is selected and the other six honour the selection.
        Worth stating because it is a one-line asymmetry inside a seven-way dispatch and
        nothing about the label suggests it.

        **`open` and `close` are the same two calls in the opposite order** (`:134-140`),
        each `iterations` deep — so *Open* is `iterations` erosions followed by `iterations`
        dilations and **not** `iterations` repetitions of an erode/dilate pair. With
        `iterations` at 2 those are different images.

        `setBinaryThreshold` at `:142` is on the `ImagePlus` here (ADR 0007), so it is
        applied by `_finish` below against `self.imp` rather than against the returned plane.
        """
        pixels = np.array(plane.pixels, dtype=np.uint8, copy=True)
        fg = 255 if prefs.black_background() else 0               # :119
        inverted = self.imp is not None and self.imp.is_inverted_lut()
        self.foreground = 255 - fg if inverted else fg            # :120
        self.background = 255 - self.foreground                   # :121
        snap = None if snapshot is None else np.asarray(snapshot)  # :122
        arg = self.arg
        if arg == "median":                                       # :123-124
            out = self.median(plane, roi=roi)
        elif arg == "outline":                                    # :125-126
            out = self.outline(pixels, inverted, roi, snap)
        elif arg.startswith("fill"):                              # :127-128
            out = self.fill(pixels, self.foreground, self.background)
        elif arg.startswith("skel"):                              # :129-131
            out = self.skeletonize(pixels)                        # `:130`'s resetRoi
        elif arg in ("erode", "dilate"):                          # :132-133
            out = self.do_iterations(pixels, arg, roi, snap)
        elif arg == "open":                                       # :134-136
            out = self.do_iterations(pixels, "erode", roi, snap)
            out = self.do_iterations(out, "dilate", roi, None)
        elif arg == "close":                                      # :137-140
            out = self.do_iterations(pixels, "dilate", roi, snap)
            out = self.do_iterations(out, "erode", roi, None)
        else:
            # `:118-140` has no else arm at all; an argument matching none of the seven
            # falls out of `run` with the image untouched, exactly as `EDM.setup`'s
            # branchless dispatch keeps `PROCESS_EDM`. Spelled here because Python needs a
            # binding and ij1 does not.
            out = pixels
        if self.imp is not None:                                  # :142
            self.imp.set_binary_threshold()
        return plane.like(out)

    # ------------------------------------------------------------ the seven arms
    def do_iterations(self, pixels, mode, roi=None, snapshot=None):
        """`doIterations`, :145-161 — `iterations` erodes or dilates, escapable.

        **The escape test is inside the loop and it restores** (`:151-155`): `ip.reset()`
        puts the snapshot back, so an aborted `Erode` leaves the image as it was and not
        half-eroded. The sticky `escapePressed` then makes every *later* call return at
        `:146` without doing anything — which is what stops `Open`'s second half running
        after its first was cancelled.

        `ip.reset()` needs the runner's snapshot, and that is the one thing in this class
        that has no stand-in when there is none: a direct caller with `snapshot=None` gets
        the pixels it passed in. Stated rather than hidden, and `plugin_filter_runner`
        always supplies one for this filter because `SUPPORTS_MASKING` is in its flags.

        **The status line is suppressed while previewing and for a single iteration**
        (`:147-148`), which is the only thing `previewing` decides in the whole class.
        """
        from pyfiji.ij1.ij import IJ

        if self.escape_pressed:                                   # :146
            return pixels
        if not self.previewing and _iterations > 1:               # :147-148
            IJ.show_status(self.arg + "... press ESC to cancel")
        out = pixels
        for _ in range(_iterations):                              # :149
            if IJ.escape_pressed():                               # :151
                self.escape_pressed = True                        # :152
                return (np.array(snapshot, dtype=np.uint8, copy=True)   # :153
                        if snapshot is not None else out)
            if mode == "erode":                                   # :156-157
                out = byte_processor.erode(out, _count_value(), self.background,
                                           roi, prefs.pad_edges)
            else:                                                 # :159
                out = byte_processor.dilate(out, _count_value(), self.background,
                                            roi, prefs.pad_edges)
        return out

    def outline(self, pixels, inverted_lut, roi=None, snapshot=None):
        """`outline`, :163-167 — **an invert, the outline, and the invert back.**

            if (Prefs.blackBackground) ip.invert();
            ((ByteProcessor)ip).outline();
            if (Prefs.blackBackground) ip.invert();

        `BinaryProcessor.process` hard-codes *white is background* — its `bgColor` is 255
        unless the LUT is inverted (`BinaryProcessor.java:23-25`) and it never asks
        `Prefs.blackBackground` — so this method brings the preference in by inverting
        either side of `outline()`.

        **`snapshotCopyMode` (`Binary.java:122`, `ByteProcessor.java:401-410`) is load-bearing
        here when `Prefs.blackBackground` is true and a runner supplied `snapshot`.**
        `PlugInFilterRunner` captures `snapshot` before `Binary.run`; `:122` sets
        `ip.setSnapshotCopyMode(true)`; `:164` calls `ip.invert()` (which mutates `pixels`
        via `applyTable` without consuming `snapshotCopyMode`); then
        `BinaryProcessor.process:27` calls `parent.getPixelsCopy()`, which sees
        `snapshotPixels != null && snapshotCopyMode`, clears the flag, and returns the
        **un-inverted `snapshot`** as `pixels2` while writing only the interior
        `[yMin..yMax, xMin..xMax]` of `pixels`. The second `ip.invert()` at `:166` then
        restores the untouched 1-px border (and outside-ROI pixels) and turns the interior
        into the 1-px outer halo of white-on-black objects. When `snapshot is None` (e.g. a
        direct `Binary.run(plane)` call with no snapshot buffer), `getPixelsCopy()` falls
        back to copying the inverted `pixels`, producing the inner boundary.
        """
        black = prefs.black_background()
        if black:                                                 # :164
            pixels = byte_processor.process(pixels, image_processor.INVERT, 0.0)
        if snapshot is not None:                                  # :122, ByteProcessor:402-404
            outlined = byte_processor.outline(snapshot, inverted_lut, roi)  # :165
            x_min, x_max, y_min, y_max = byte_processor._roi_bounds(pixels, roi)
            if x_max >= x_min and y_max >= y_min:
                pixels = np.array(pixels, dtype=np.uint8, copy=True)
                pixels[y_min:y_max + 1, x_min:x_max + 1] = outlined[
                    y_min:y_max + 1, x_min:x_max + 1]
        else:
            pixels = byte_processor.outline(pixels, inverted_lut, roi)      # :165
        if black:                                                 # :166
            pixels = byte_processor.process(pixels, image_processor.INVERT, 0.0)
        return pixels

    def median(self, plane, roi=None):
        """`median`, :169-173 — **and it is a mean, not a median.**

            ip.resetThreshold();
            new RankFilters().rank(ip, medianRadius, RankFilters.MEAN);
            ip.threshold(128,255);

        `RankFilters.MEAN`, at `rank_filters.MEAN == 0`. On an image of 0 and 255 a mean
        over the kernel followed by a threshold at 128 *is* a majority vote of the
        neighbourhood, which is what a binary median would be — so the row's label is
        right about the effect and wrong about the mechanism, and a transcription that
        reached for `rank_filters.MEDIAN` would agree with it on most images and disagree
        on ties. It is the one line of this class most likely to be ported wrong.

        `threshold(128,255)` is the **two-argument** override,
        `byte_processor.threshold_two` — whole-array and roi-blind, as its docstring
        records. So the rank filter honours the selection and the threshold after it does
        not, and a `Median` inside a selection re-thresholds the whole plane.

        `resetThreshold` is on the `ImagePlus` here (ADR 0007) and is applied to
        `self.imp`; with no image — a direct call — there is nothing to reset, which is
        stated rather than guarded away.
        """
        if self.imp is not None:                                  # :170
            self.imp.reset_threshold()
        filtered = rank_filters.rank(plane, _median_radius,       # :171
                                     rank_filters.MEAN, roi=roi)
        return byte_processor.threshold_two(filtered.pixels, 128, 255)   # :172

    def skeletonize(self, pixels):
        """`skeletonize`, :175-180 — **the polarity computed a second time.**

            int fg = Prefs.blackBackground?255:0;
            if (ip.isInvertedLut()) fg = 255-fg;
            ((ByteProcessor)ip).skeletonize(fg);

        Three lines that recompute exactly what `run:119-120` has already put in
        `this.foreground`, from the same two reads, and then ignore the field. Transcribed
        as the duplicate it is rather than collapsed onto `self.foreground`: the two agree
        today because both reads are of statics that nothing changes between `:120` and
        `:176`, and folding them would be asserting that rather than observing it.
        """
        fg = 255 if prefs.black_background() else 0               # :176
        if self.imp is not None and self.imp.is_inverted_lut():   # :177
            fg = 255 - fg                                         # :178
        return byte_processor.skeletonize(pixels, fg)             # :179

    def fill(self, pixels, foreground, background):
        """`fill`, :184-205 — Gabriel Landini's, and it floods the **background**.

        Four border loops seed a 4-connected flood with the scratch value 127 from every
        background pixel on the edge (`:189-196`), and then a single sweep says what the
        result meant (`:197-204`):

            127  -> background     background the flood reached, i.e. really outside
            else -> foreground     an object, or background it could not reach

        So the second clause is doing all the work: a background region with no path to the
        border is a *hole* and becomes foreground. **And "else" includes the objects**, which
        is why the sweep writes every pixel rather than only the 127s — an object that was
        already foreground is rewritten to the same value, and nothing in the image keeps a
        value that is neither.

        **127 can only be a scratch value because the guard held.** `show_dialog:82`
        refused anything that is not 0 and 255, so no pixel can already be 127 and be
        mistaken for flooded background. That is the one place in this class where the
        binary guard is load-bearing rather than merely protective — the other six arms
        would produce *something* on a greyscale image and this one would produce nonsense.

        `ip.setColor(127)` has no home on a frozen `Plane`; `flood_filler.FloodFiller.fill`
        takes it as its third argument and that module's docstring is the ruling.
        """
        height, width = pixels.shape                              # :185-186
        if (
            height > 0
            and width > 0
            and height * width >= 4096
            and background != 127
            and not (pixels == 127).any()
        ):
            import sys as _sys

            _ndimage = None
            if not ("scipy" in _sys.modules and _sys.modules["scipy"] is None):
                _ndimage = _sys.modules.get("scipy.ndimage")
                if _ndimage is None and "scipy.ndimage" not in _sys.modules:
                    try:
                        from scipy import ndimage as _ndimage
                    except Exception:
                        _ndimage = None
            if _ndimage is not None:
                bg_mask = pixels == background
                border_seed = np.zeros_like(bg_mask)
                border_seed[0, :] = bg_mask[0, :]
                border_seed[-1, :] = bg_mask[-1, :]
                border_seed[:, 0] = bg_mask[:, 0]
                border_seed[:, -1] = bg_mask[:, -1]
                outside = (
                    _ndimage.binary_propagation(border_seed, mask=bg_mask)
                    if border_seed.any()
                    else border_seed
                )
                pixels[outside] = 127
                return np.where(outside, background, foreground).astype(np.uint8)
        ff = flood_filler.FloodFiller(pixels)                     # :187
        for y in range(height):                                   # :189
            if ff.get_pixel(0, y) == background:                  # :190
                ff.fill(0, y, 127)
            if ff.get_pixel(width - 1, y) == background:          # :191
                ff.fill(width - 1, y, 127)
        for x in range(width):                                    # :193
            if ff.get_pixel(x, 0) == background:                  # :194
                ff.fill(x, 0, 127)
            if ff.get_pixel(x, height - 1) == background:         # :195
                ff.fill(x, height - 1, 127)
        return np.where(pixels == 127, background, foreground).astype(np.uint8)  # :199-204


#: The nine rows, from `IJ_Props.txt:271-280` and `:287` — `binary04`-`binary12` in the
#: file's order, plus `binary19`. The submenu's other six entries are `binary01`/`binary02`
#: (`ij.plugin.Thresholder`, built) and `binary14`-`binary17` (`edm.MENU_ROWS`); `binary03`,
#: `binary09`, `binary13` and `binary18` are `-`, the four separators, which is why the
#: numbering this table cites is not contiguous.
#:
#: **`Close-`'s trailing hyphen is the menu's own and ij1 says why, in a comment**: `:274`
#: reads *"Can't use \"Close\" because it conflicts with File/Close"*. So the label is a
#: workaround for an accelerator collision rather than a typo, and it is the reason this
#: table and `OPERATIONS`' *Do:* choice — which does say `Close` — disagree about one name.
MENU_ROWS = {
    "Erode": "erode",                                        # IJ_Props.txt:271 binary04
    "Dilate": "dilate",                                      # :272 binary05
    "Open": "open",                                          # :273 binary06
    "Close-": "close",                                       # :275 binary07
    "Median": "median",                                      # :276 binary08
    "Outline": "outline",                                    # :278 binary10
    "Fill Holes": "fill",                                    # :279 binary11
    "Skeletonize": "skel",                                   # :280 binary12
    "Options...": "options",                                 # :287 binary19
}
MENU_COMMAND = Binary

#: Every row in `MENU_ROWS`, because every one of them is built. A label in `MENU_ROWS` and
#: not here classifies as `an unbuilt arm` and stays in the backlog
#: (`command_survey.classify_row`), which is what this tuple is for.
BUILT_LABELS = tuple(MENU_ROWS)
