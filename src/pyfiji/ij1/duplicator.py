"""TRANSCRIPTION — ij/plugin/Duplicator.java, `Image ▸ Duplicate...` and its four doors.

The row is `Menus.java:183` (`Ctrl+Shift+D`), and a click reaches it from **three** surfaces:
the menu bar, the ROI popup (`image_canvas.ROI_POPUP_ROWS`) and the image popup. All three
under the same label — see `BUILT_LABELS`, which is where the `Duplicate Image...` that
`IJ_Props.txt`'s `popup06` declares turns out not to be Fiji's.

**Four public entry points, and the menu row is a fifth thing that chooses between them**
([#94](https://github.com/aseeber/PyFiji/issues/94)):

    run(imp)                            :230-289   the whole stack, cropped to the selection
    crop(imp)                           :295-347   one slice, cropped
    run(imp, first, last)               :350-398   a slice range
    run(imp, c1,c2, z1,z2, t1,t2)       :401-471   a subvolume of a hyperstack

smFRETanalyzer reaches two of them **thirteen times**, and not through the names you would
guess. `ImagePlus.duplicate()` is `run(imp)` bracketed by a `deleteRoi`/`setRoi` pair, so it
never crops; `ImagePlus.crop()` is `crop(imp)` with no bracket, so it always does. Both
wrappers are in `ij1/image_plus.py` beside their citations.

Findings: `docs/wayfinder/duplicate.md`. Reference:
`docs/wayfinder/duplicator-reference.tsv`, 543 rows measured from `ij-1.54p.jar` with no
Fiji running.

THE SAME SELECTION, THREE ANSWERS, DECIDED BY WHICH DOOR
=======================================================

A selection wholly outside the image is the sharpest thing this class does, and it does
three different things with it:

* **`run(imp)` and `crop(imp)`** go through `cropRoi`, which **throws**
  `IllegalArgumentException("Selection is outside the image")` (`:690`).
* **`run(imp, first, last)`** does not — it reads `roi.getBounds()` directly (`:352-354`) and
  hands the rectangle to `ImageProcessor.setRoi`, which **intersects** and answers `0,0,0,0`
  (`:860-865`). The result is a **0×0 image**.
* **`run(String)`** detects the case itself at `:49-55` and sets two flags — and then
  **throws one of them away nine lines later**, which is the next section.

WHAT `run(String)` COMPUTES TWICE, AND THE FIRST WRITE IS DEAD
=============================================================

    :48   boolean roiOutside = false;
    :49   if (roiA!=null) {
    :51       if (r.x>=imp.getWidth() || ... ) {
    :52           ignoreSelection = true;
    :53           roiOutside = true;
    ...
    :60   duplicateStack = staticDuplicateStack && !IJ.isMacro();
    :61   ignoreSelection = (staticIgnoreSelection||ignoreNextSelection)
                                && Macro.getOptions()==null;

**`:61` overwrites `:52` unconditionally.** So the "selection is outside the image" guard
survives only as `roiOutside`, and `roiOutside` is read in exactly one place — the hyperstack
fork's `imp.deleteRoi()` at `:64-65`. On every other path the selection stays, and:

* a **single image** with a selection wholly outside duplicates to a **0×0 image**, shown,
  titled and propped;
* a **stack** with `duplicate` requested **throws** out of `cropRoi`;
* a **hyperstack or composite** duplicates the whole plane, because `roiOutside` deleted the
  selection first.

All three measured (`cmd` and `intr` rows, `roi=rout`). The dead store is transcribed and
named rather than dropped, because a reader who fixed it would change all three.

TWO DIALOGS, AND THE INTERACTIVE DOOR IS NOT THE MACRO DOOR
===========================================================

`showDialog` (`:473-535`) is the flat one and `showHSDialog` (`:589-668`) the hyperstack one,
and which is used is decided at `:63` by `imp.isHyperStack() || imp.isComposite()`. The
hyperstack fork **returns at `:69`**, so nothing in `run`'s tail — the calibration shift, the
`UniqueName` property, the cropped-shape-on-the-output block, the slice restore — happens for
a hyperstack. Two commands wearing one label.

Three things a **macro** click cannot do, all of them `!isMacro` guards:

* `duplicateStack` is forced false at `:478`, so a macro must say `duplicate` explicitly
  while a click inherits `staticDuplicateStack` from the previous click;
* `ignoreSelection` is forced false at `:61` by `Macro.getOptions()==null`;
* the two statics are **not written back** (`:527-530`), so a macro leaves no trace for the
  next click.

So `Image ▸ Duplicate...` is *stateful across clicks* and stateless under a macro, and the
reference measures both doors on the same specimens for that reason.

WHAT IS NOT TRANSCRIBED, AND WHY EACH ONE IS NAMED
==================================================

* **`straighten_rotated_rect` (`:152-225`) and the `RotatedRectRoi` fork** are now transcribed
  using `canvas_resizer.CanvasResizer.expand_stack`, `image_processor.rotate`,
  `image_processor.translate`, and `image_processor.crop`.

  **The background setters left this list at
  [#612](https://github.com/aseeber/PyFiji/issues/612)**, which built
  `IJ.setBackgroundColor` and `Toolbar.setBackgroundColor` for the macro built-in of the
  same name. They were here on the reading that the getter was transcribed and the setters
  were not; the arm is still unreachable and now for one fewer reason.

  **This bullet said `CanvasResizer.expandStack` until
  [#316](https://github.com/aseeber/PyFiji/issues/316) and `Toolbar`'s background colour
  before that**, and `tools/claim_audit.py` is what said so on the commit that built
  `ij1/canvas_resizer.py`: the expansion at `:203` is transcribed now, so an absence list
  naming it had gone false. It also said *four classes* and the count was of an older list.
  A refusal's reasons age one at a time, which is the whole argument for naming them.

  **And it said `ImageProcessor.rotate` until
  [#431](https://github.com/aseeber/PyFiji/issues/431)**, which is the third time the same
  tool has caught the same bullet — `image_processor.rotate` is four overrides, three
  interpolation methods and a bicubic gather now, built for `Image ▸ Transform ▸ Rotate... `
  and available here the moment somebody wants the rotated-rectangle fork. The
  `setInterpolationMethod`/`setBackgroundValue` pair that used to be named beside it is built
  too (`image_processor.set_interpolation_method`, `set_background_value`).

  **`ImageProcessor.translate` was the last of the arithmetic and went the same way with
  [#447](https://github.com/aseeber/PyFiji/issues/447)** — a **fourth** catch by the same tool
  on the same bullet, one submenu row later. That sentence had narrowed to *"what is left of
  this arm's arithmetic is `translate` alone"*, and now nothing is: `image_processor.translate`
  is one concrete method with no override in any processor, measured over 814 cells of
  `docs/wayfinder/translator-reference.tsv`. **So this bullet's whole remaining reason is the
  selection type**, and every class it still names is a ROI, a toolbar or a stack rather than
  an arithmetic. That is what a refusal looks like after four of its reasons have aged out one
  at a time — the argument for naming them, made four times over.
* **`ShapeRoi.and` (`:684-687`).** `cropRoi` intersects a selection that hangs off the edge
  through `java.awt.geom.Area`, and for a **rectangle** that is plain arithmetic — which is
  transcribed. For any other shape it is not: ij1's answer for the reference's `poly`
  specimen is bounds `(-1,1,8,7)`, which is not the arithmetic intersection of anything, and
  reproducing it needs the geometry library PyFiji does not have. So a non-rectangular
  selection that needs clipping **refuses by name**, and the survey's `NOT_ANSWERABLE` names
  it rather than the rows quietly vanishing.
* ~~**`Recorder`** — `recordCrop` (`:118-137`) and the four `Recorder.recordCall` sites.~~ Wired.
* **`ImagePlus.getWindow()`** at `:585` — `IJ.wait(50)` under a macro when the output got a
  window. PyFiji's `show` hands the window to a listener and `win` is opaque
  (`image_plus.__init__`), so the wait has nothing to wait for.
* **`VirtualStack`.** `stack.isVirtual()` is read on two doors (`:239`, `:356`) and decides
  whether `imp2.setDisplayRange(min, max)` is called (`:275-276`, `:387-388`) and whether the
  progress bar shows. ADR 0007 §5 has no virtual `PlaneSource` yet, so `is_virtual()` is
  always false here and both lines are **dead in PyFiji's world and live in ij1's** — the
  same two kinds of dead `docs/wayfinder/thirty-two-bit-conversion.md` §"two dead lines"
  distinguishes. The consequence is worth stating: `min` and `max` are read at `:240-241` and
  `:357-358` on **every** duplicate and used on no reachable path.
"""
from __future__ import annotations

import copy
import math

from pyfiji.ij1 import (
    canvas_resizer,
    composite_image,
    generic_dialog,
    image_plus,
    image_processor,
    image_stack,
    macro,
    overlay as overlay_mod,
    prefs,
    recorder,
    roi_decoder,
    toolbar,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, ImagePlus
from pyfiji.ij1.roi import COMPOSITE, RECTANGLE, Roi
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

#: `Duplicator.java:22-24` — three private statics that survive between clicks, and the
#: reason `Image ▸ Duplicate...` behaves differently the second time. Module-level here for
#: the reason ADR 0007 §7 gives for `globalCalibration`: a static that is user-visible is
#: application state, and these are visible as the dialog's remembered checkboxes.
#:
#: `static_ignore_selection` and `static_duplicate_stack` are written **only** on the
#: interactive path (`:527-530`); `ignore_next_selection` is set by the public
#: `ignoreNextSelection()` (`:718-720`) and cleared by every `showDialog` (`:531`).
static_duplicate_stack = False
static_ignore_selection = False
ignore_next_selection = False

#: `IJ.COMPOSITE`/`COLOR`/`GRAYSCALE` (`IJ.java:75-77`), which is where `Duplicator` reads
#: them from rather than from `CompositeImage`. Same three values.
COMPOSITE_MODE = 1
COLOR_MODE = 2
GRAYSCALE_MODE = 3


def reset_statics() -> None:
    """Put the three statics back to their field initialisers.

    **ij1 has no such method**, and that is a declared divergence rather than an omission:
    its statics live for the life of the JVM, and a test suite that could not clear them
    would have every case depending on the order the cases ran in. `macro.reset_abort` is the
    same shape and the same argument.
    """
    global static_duplicate_stack, static_ignore_selection, ignore_next_selection

    static_duplicate_stack = False
    static_ignore_selection = False
    ignore_next_selection = False


def ignore_next_selection_once() -> None:
    """`Duplicator.ignoreNextSelection()`, Duplicator.java:718-720 — a public static.

    Its callers are elsewhere in ij1 (`RoiManager`, `Selection`), none of them built here, so
    nothing in PyFiji sets it — but `showDialog` **reads and clears** it (`:61`, `:529`,
    `:531`), and the reference measures all three of its effects. Transcribed so the read is
    reading something rather than a constant.
    """
    global ignore_next_selection

    ignore_next_selection = True


def split(s, delimiters):
    """`ij.util.Tools.split(String, String)`, Tools.java:250-263 — a `StringTokenizer`.

    **The citation said `:96-108` until [#367](https://github.com/aseeber/PyFiji/issues/367)**,
    which in the pinned 1.54p tree is the tail of `Tools.getMinMax(float[])` — a range from a
    different method in the same file, of the shape `overlay.duplicate`'s docstring carried
    until #447. The two-argument `split` is at `:250` and the one-argument delegator at
    `:244-246`.

    **The first statement of the real one was named as unreachable and is now built**:
    `:251-252` is `if (delim.equals("\\n")) return splitLines(str)`. This docstring said *no
    caller in this tree passes a newline — `" -"` here, `","` from `ij1/grid.py`* and that
    was true from #367 until [#604](https://github.com/aseeber/PyFiji/issues/604), whose
    `macros/Search.txt:92` passes exactly one. See `split_lines` below for what the branch
    is and why it is a different function rather than a different delimiter set.

        StringTokenizer t = new StringTokenizer(str, delim);
        int n = t.countTokens();
        String[] tokens = new String[n];
        for (int i=0; i<n; i++) tokens[i] = t.nextToken();

    **Every character of `delimiters` is a delimiter**, and consecutive delimiters produce
    **no empty tokens** — a `StringTokenizer`, not a `split`. So `Tools.split("2-3", " -")`
    is `["2","3"]`, `"2 - 3"` is also `["2","3"]`, and `"-2-3"` is `["2","3"]` too, which is
    why a negative first slice cannot be expressed in the Range field at all.

    Transcribed here rather than in a shared `tools.py` for the reason `file_saver.int2hex`
    gives: ij1's `Tools` is a bag of statics with no shared state and each caller needs one.
    This one has three (`:511`, `:633`, `:644`, `:655`) plus `ImagePlus.crop(String)`'s, which
    imports it from here.
    """
    if delimiters == "\n":                                          # :251-252
        return split_lines(s)
    out, current = [], []
    for ch in s:
        if ch in delimiters:
            if current:
                out.append("".join(current))
                current = []
        else:
            current.append(ch)
    if current:
        out.append("".join(current))
    return out


def split_lines(s):
    """`ij.util.Tools.splitLines(String)`, Tools.java:265-280 — a `BufferedReader`.

    **The branch `split` above named as unreachable, built.** That docstring said
    *"no caller in this tree passes a newline"* and
    [#604](https://github.com/aseeber/PyFiji/issues/604) is the ticket that brought one:
    `macros/Search.txt:92` is `split(s, "\\n")`, so `Tools.split`'s first statement
    (`:251-252`) now forks and the other side of it is this. A named absence that named
    its own caller as hypothetical, paid by a caller arriving — and the sentence had been
    true for 237 tickets.

    **It is `readLine` and not a `split` on the delimiter, which is the whole point of the
    special case.** `BufferedReader.readLine` ends a line on `\\n`, on `\\r`, *or* on
    `\\r\\n`, and it drops the terminator — so a CRLF file split this way gives lines with
    no stray `\\r`, where `"a\\r\\nb".split("\\n")` gives `["a\\r", "b"]`. That is why ij1
    routes a newline delimiter away from the `StringTokenizer` and why this is the
    function a macro searching source files needs. `str.splitlines()` is Python's
    `readLine` loop, and it agrees on all three terminators.

    **A trailing terminator produces no empty final element** in either, because
    `readLine` answers null at the end rather than `""` — `"a\\nb\\n"` is two lines in
    both. The `StringTokenizer` the other branch uses would also drop it, so the two
    branches agree there and disagree on `"a\\n\\nb"`: this gives three lines and the
    tokenizer gives two.

    `splitlines()` additionally ends a line on the five Unicode separators Java's
    `readLine` does not (`\\x0b`, `\\x0c`, `\\x1c`-`\\x1e`, `\\x85`, `\\u2028`, `\\u2029`).
    Declared rather than worked around: none can appear in the one caller's input without
    the file already being something `IJ.openAsString` decoded wrongly, and the repair is
    a hand-rolled scanner whose own correctness would then need the grading this one does
    not have.
    """
    return s.splitlines()


def _parse_double(s):
    """`GenericDialog.parseDouble(String)`, GenericDialog.java:1436-1439.

        if (s==null) return Double.NaN;
        return Tools.parseDouble(s);

    A protected method of the dialog rather than of this class, and it is `Tools.parseDouble`
    with a null guard — so an unparseable Range field is NaN and not an error, which is what
    makes `showDialog`'s `Double.isNaN` fallbacks reachable.

    **The `catch` is `Tools.parseDouble`'s and it has to be here** (`Tools.java:186-193`)::

        try { defaultValue = Double.parseDouble(s); }
        catch (NumberFormatException e) {}
        return defaultValue;

    A first draft delegated straight to `prefs.parse_double`, which is `Double.valueOf` with no
    guard because *its* caller holds the `try` (`Prefs.java:783`) — so `range=bogus` came back
    as a `ValueError` where ij1 falls back to the whole stack. One row of the reference's `cmd`
    group, and it is there precisely because a macro can put anything in that field.
    """
    if s is None:                                              # :1437
        return float("nan")
    try:
        return prefs.parse_double(s)                           # Tools.java:190
    except ValueError:                                         # :191
        return float("nan")


class UnclippableRoi(NotTranscribed):
    """A non-rectangular selection that hangs off the edge of the image.

    `cropRoi` clips it through `ShapeRoi.and`, which is `java.awt.geom.Area` — see the module
    docstring. A subclass of `NotTranscribed` so `Executer.run` re-raises it by identity and
    PyFiji's own shortfall is never filed as an ij1 exception report (ADR 0018).
    """


class Duplicator:
    """Duplicator, Duplicator.java:21-722. `run(arg)` is the menu entry point."""

    def __init__(self):
        self.duplicate_stack = False          # :25
        self.ignore_selection = False         # :26
        self.first = 0                        # :27
        self.last = 0
        self.first_c = self.last_c = 0        # :31
        self.first_z = self.last_z = 0
        self.first_t = self.last_t = 0
        self.default_title = None             # :32
        self.slice_label = None               # :33
        self.imp = None                       # :34
        self.legacy_macro = False             # :35
        self.title_changed = False            # :36
        self.gd = None                        # :37
        #: `:28-30` — the widgets the two listeners talk to. `None` under a macro, because
        #: `showDialog` wires them only when `!isMacro` (`:491-499`).
        self.stack_checkbox = None
        self.title_field = None
        self.range_field = None

    # -- the four public doors ---------------------------------------------
    def run(self, imp, *args):
        """The four `run` overloads, dispatched on the argument list.

        ij1 has `run(String)`, `run(ImagePlus)`, `run(ImagePlus,int,int)` and
        `run(ImagePlus,int,int,int,int,int,int)`; Java picks by signature and Python cannot,
        so this is the vtable written out. `crop(imp)` keeps its own name because ij1 gives it
        one.

        `run("")` — a string — is the **menu** entry point and everything else is the library.
        Keeping them on one name is not tidiness: `executer` calls `run(arg)` for every
        command by ADR 0008's protocol, and a second method name would put this class outside
        it.
        """
        if isinstance(imp, str) or (imp is None and not args):
            return self.run_command(imp if isinstance(imp, str) else "")
        if not args:
            return self.run_image(imp)
        if len(args) == 2:
            return self.run_range(imp, args[0], args[1])
        if len(args) == 6:
            return self.run_hyperstack(imp, *args)
        raise TypeError(
            f"Duplicator.run takes a String, an ImagePlus, an ImagePlus and two ints, or "
            f"an ImagePlus and six ints — not {1 + len(args)} arguments "
            f"(Duplicator.java:39, :230, :350, :401)")

    def run_image(self, imp):
        """`run(ImagePlus)`, Duplicator.java:230-289 — the whole stack, cropped.

            if (imp.getStackSize()==1) return crop(imp);
            Roi roi2 = cropRoi(imp, imp.getRoi());
            if (roi2!=null && roi2.isArea()) rect = roi2.getBounds();
            ... per slice: ip2 = stack.getProcessor(i); ip2.setRoi(rect); ip2 = ip2.crop();
                           stack2.addSlice(stack.getSliceLabel(i), ip2);
            imp2 = imp.createImagePlus();
            imp2.setStack("DUP_"+imp.getTitle(), stack2);
            ... Info, properties, calibration, dimensions, composite, virtual, hyperstack,
                overlay, Recorder

        **A single-slice image never reaches the loop** (`:231-232`), so `run(imp)` and
        `crop(imp)` are the same call for two thirds of the reference's specimens — and the
        suite asserts that rather than remarking on it, because the two methods then diverge
        again for the wrapper that calls each.

        **The colour model comes from `imp.getProcessor()` and not from the slice** (`:258`):
        `new ImageStack(w, h, imp.getProcessor().getColorModel())` is evaluated once, on the
        first slice that produces output, and reads the *current* slice's processor. For a
        composite that is the front channel's, whatever slice the loop is on — **and the
        argument is dead**, because `addSlice` overwrites `cm` from the first slice
        (`ImageStack.java:115-119`). See `run_hyperstack`, whose `null` is the same line
        saying something different and equally unobservable.

        **`setDimensions` is fed `getDimensions()`** (`:269-270`), so the shape survives — but
        `setStack` has already been called, and ij1's `setStack` collapses the dimensions to
        `(1, n, 1)` when they disagree with the stack size (`ImagePlus.java:1264-1270`). ADR
        0007 has no such repair because the shape is the source's own, so the assignment is
        the whole of it here.

        `min`/`max` at `:240-241` are read and used only under `virtualStack` — see the module
        docstring's last note.
        """
        if imp.stack_size() == 1:                                  # :231-232
            return self.crop(imp)
        rect = None                                                # :233
        roi = imp.roi                                              # :234
        roi2 = self.crop_roi(imp, roi)                             # :235
        if roi2 is not None and roi2.is_area():                    # :236-237
            rect = roi2.bounds_rect()
        stack = image_stack.stack_of(imp)                          # :238
        virtual_stack = _is_virtual(stack)                         # :239
        lo, hi = imp.display_range()                               # :240-241
        stack2 = None                                              # :242
        n = stack.size()                                           # :243
        # :244 — `showProgress` is `virtualStack || n*w*h >= 209715200`, and `IJ.showStatus`
        # / `IJ.showProgress` are the only things it guards. Both are inert without a window,
        # and PyFiji's `IJ.show_progress` writes to the same place, so the *threshold* is
        # transcribed and the calls follow it.
        show_progress = virtual_stack or (float(n) * stack.width * stack.height
                                          >= 209715200.0)
        if not show_progress and n >= 1 and isinstance(imp.planes, image_plus.ArrayPlanes):
            import numpy as np

            arr5 = imp.planes.array
            ip1 = image_processor.crop(stack.get_processor(1), rect)
            if rect is None:
                source = arr5
            else:
                rx, ry, rw, rh = rect
                x0 = max(0, int(rx))
                y0 = max(0, int(ry))
                x1 = min(imp.width, int(rx) + int(rw))
                y1 = min(imp.height, int(ry) + int(rh))
                if x0 < x1 and y0 < y1 and (x1 - x0) == ip1.width and (y1 - y0) == ip1.height:
                    source = arr5[..., y0:y1, x0:x1]
                else:
                    source = None
            if source is not None:
                # A full-frame ROI is already contiguous but still belongs to the source.
                new_arr = np.array(source, copy=True, order="C")
                IJ.show_progress(1.0)
                h2, w2 = new_arr.shape[-2], new_arr.shape[-1]
                itype = COLOR_RGB if imp.image_type == COLOR_RGB else (
                    GRAY8 if imp.image_type in (GRAY8, COLOR_256) else imp.image_type
                )
                pal = imp.processor().palette
                luts = [image_plus.Lut(pal)] if pal is not None else None
                imp2 = ImagePlus(
                    f"DUP_{imp.title}",
                    image_plus.ArrayPlanes(new_arr.reshape(1, n, 1, h2, w2)),
                    image_type=itype,
                    luts=luts,
                )
                labels = tuple(stack.get_slice_label(i) for i in range(1, n + 1))
                imp2.slice_labels = None if all(lbl is None for lbl in labels) else labels
                if ip1.dmin is not None:
                    imp2.set_display_range(ip1.dmin, ip1.dmax)
                imp2.set_calibration(imp.calibration)              # :2652
                info = imp.get_property("Info")                    # :2653
                if info is not None:                               # :2654-2655
                    imp2.set_property("Info", info)
                imp2.set_properties(imp.properties_as_array())     # :2656
                fi = imp.original_file_info()                      # :2657
                if fi is not None:                                 # :2658-2663
                    fi = copy.copy(fi)
                    fi.directory = None
                    fi.url = None
                    imp2.file_info = fi
                dim = imp.dimensions()                             # :269
                imp2.set_dimensions(dim[2], dim[3], dim[4])        # :270
                if imp.composite:                                  # :271-274
                    composite_image.wrap(imp2, 0)                  # :272
                    composite_image.copy_luts(imp2, imp)           # :273
                if imp.is_hyperstack():                            # :277-278
                    imp2.open_as_hyperstack = True
                if imp.overlay is not None and not imp.get_hide_overlay():  # :279-281
                    imp2.set_overlay(overlay_mod.crop_rect(imp.overlay, rect))
                if IJ.recording():                                 # :282
                    if imp.roi is None or self.ignore_selection:   # :283
                        recorder.record_call("imp = imp.duplicate();")     # :284
                    else:                                          # :285
                        recorder.record_call('imp = imp.crop("stack");')   # :286
                return imp2                                        # :288
        for i in range(1, n + 1):                                  # :245
            if show_progress:                                      # :246-249
                IJ.show_status(f"Duplicating: {i}/{n}")
                IJ.show_progress(i, n)
            ip2 = stack.get_processor(i)                            # :250
            # :251-254 is the Fiji FFMPEG work-around — `stack.getProcessor(i)` returning
            # null. `image_stack.Stack.get_processor` cannot, so the branch has no way to be
            # reached; named rather than written.
            ip2 = image_processor.crop(ip2, rect)                  # :255-256
            if stack2 is None:                                     # :257-258
                stack2 = image_stack.Stack(ip2.width, ip2.height, imp.image_type,
                                           palette=imp.processor().palette)
            stack2.add_slice_processor(ip2, stack.get_slice_label(i))   # :259
        IJ.show_progress(1.0)                                      # :261
        imp2 = create_image_plus(imp, f"DUP_{imp.title}", stack2)   # :262-263
        info = imp.get_property("Info")                            # :264
        if info is not None:                                       # :265-266
            imp2.set_property("Info", info)
        imp2.set_properties(imp.properties_as_array())             # :267
        imp2.set_calibration(imp.calibration)                      # :268
        dim = imp.dimensions()                                     # :269
        imp2.set_dimensions(dim[2], dim[3], dim[4])                # :270
        if imp.composite:                                          # :271-274
            composite_image.wrap(imp2, 0)                          # :272
            composite_image.copy_luts(imp2, imp)                   # :273
        if virtual_stack:                                          # :275-276
            imp2.set_display_range(lo, hi)
        if imp.is_hyperstack():                                    # :277-278
            imp2.open_as_hyperstack = True
        if imp.overlay is not None and not imp.get_hide_overlay():  # :279-281
            imp2.set_overlay(overlay_mod.crop_rect(imp.overlay, rect))
        if IJ.recording():                                         # :282
            if imp.roi is None or self.ignore_selection:           # :283
                recorder.record_call("imp = imp.duplicate();")     # :284
            else:                                                  # :285
                recorder.record_call('imp = imp.crop("stack");')   # :286
        return imp2                                                # :288

    def crop(self, imp):
        """`crop(ImagePlus)`, Duplicator.java:295-347 — one slice, and **sometimes three**.

            if (imp.getNChannels()>1 && imp.getCompositeMode()==IJ.COMPOSITE) {
                int z = imp.getSlice(), t = imp.getFrame();
                return run(imp, 1, imp.getNChannels(), z, z, t, t);
            }

        **The first four lines can send the whole call somewhere else** (`:296-300`), and the
        somewhere else returns *every channel* — so `imp.crop()` on a composite in COMPOSITE
        mode is not a one-slice crop, it is a one-(z,t) crop of the whole channel axis. The
        reference's `cmp1` specimen is that row, and it comes back with three slices.

        The other unobvious part is the **slice label**, which does not go where the input's
        did (`:311-331`):

        * with a stack, the current slice's label becomes the output's `Slice_Label`
          **property** — a property, not a stack label, because the output has one slice;
        * unless it is over 250 characters, contains a newline **and** contains `0002,`, in
          which case it is DICOM metadata and goes into `Info` instead (`:315-316`). Three
          conditions, all three required, and the reference's `stdcm` specimen carries all
          three at once;
        * without a stack, the input's own `Slice_Label` property is copied instead
          (`:327-331`) — so the property survives a crop of a single image.

        And the **colour model** (`:320-326`): for a composite the output processor takes the
        front channel's LUT, or **null** in GRAYSCALE mode. That is the one cell where
        `cmp8` and `cmpgs` — identical but for the mode — differ.

        `hyperstack` and `displayMode` are read at `:301-302`, before anything is built,
        because `imp2.setProcessor` would otherwise have changed what they answer.
        """
        if imp.n_channels > 1 and _composite_mode(imp) == COMPOSITE_MODE:   # :296
            z = imp.position[1]                                  # :297
            t = imp.position[2]                                  # :298
            return self.run_hyperstack(imp, 1, imp.n_channels, z, z, t, t)  # :299
        hyperstack = imp.is_hyperstack()                           # :301
        display_mode = imp.display_mode if imp.composite else 0    # :302
        ip = imp.processor()                                       # :303
        rect = _processor_roi(imp)
        ip2 = image_processor.crop(ip, rect)                       # :304
        imp2 = create_image_plus(imp, f"DUP_{imp.title}", ip2)     # :305-306
        info = imp.get_property("Info")                            # :307
        if info is not None:                                       # :308-309
            imp2.set_property("Info", info)
        imp2.set_properties(imp.properties_as_array())             # :310
        if imp.has_image_stack():                                  # :311
            stack = image_stack.stack_of(imp)                      # :312
            label = stack.get_slice_label(imp.current_slice)     # :313
            if label is not None:                                  # :314
                if (len(label) > 250 and label.find("\n") > 0      # :315
                        and "0002," in label):
                    imp2.set_property("Info", label)               # :316
                else:
                    imp2.set_prop("Slice_Label", label)            # :318
            if imp.composite:                                      # :320
                lut = composite_image.get_channel_lut(imp)         # :321
                if display_mode == GRAYSCALE_MODE:                 # :322-323
                    imp2.color_model = None
                else:                                              # :325
                    imp2.color_model = lut
        else:                                                      # :327-331
            label = imp.get_prop("Slice_Label")                    # :328
            if label is not None:                                  # :329-330
                imp2.set_prop("Slice_Label", label)
        if imp.overlay is not None and not imp.get_hide_overlay():  # :332-333
            # **`ip.getRoi()` and not the image's** (`:334`): the rectangle the *processor*
            # was left holding, which `image_processor.crop` above has just used. Same
            # rectangle, read from the place that clipped it.
            overlay2 = overlay_mod.crop_rect(imp.overlay, rect)    # :334
            if imp.stack_size() > 1:                               # :335
                if hyperstack:                                     # :336-340
                    c, z, t = imp.position                       # :337-339
                    overlay_mod.crop_czt(overlay2, c, c, z, z, t, t)   # :340
                else:                                              # :341-342
                    overlay_mod.crop_slices(overlay2, imp.current_slice,
                                            imp.current_slice)
            imp2.set_overlay(overlay2)                             # :344
        return imp2                                                # :346

    def run_range(self, imp, first_slice, last_slice):
        """`run(ImagePlus,int,int)`, Duplicator.java:350-398 — a slice range.

        **The one door that does not go through `cropRoi`.** `:352-354` is

            Roi roi = imp.getRoi();
            if (roi!=null && roi.isArea()) rect = roi.getBounds();

        so a selection hanging off the edge arrives at `ImageProcessor.setRoi` unclipped and
        gets **intersected** there instead (`:855-866`) — and one wholly outside becomes
        `0,0,0,0`, which is a **0×0 image** rather than the throw the other doors give. Same
        input, two answers; see the module docstring.

        **And the output's shape is decided by a property of the input that no argument
        mentions** (`:382-386`):

            boolean tseries = imp.getNFrames()==imp.getStackSize();
            if (tseries) imp2.setDimensions(1, 1, size);
            else         imp2.setDimensions(1, size, 1);

        So `run(imp, 2, 3)` on a four-frame t-series gives `1/1/2` and on a four-slice z-stack
        gives `1/2/1`. Nothing about the call says which.

        No composite wrap and no `copyLuts` here — unlike `run(imp)` — so a range of a
        composite comes back as a plain stack. That is ij1's, and `:271-274`'s absence is the
        whole of it.
        """
        rect = None                                                # :351
        roi = imp.roi                                              # :352
        if roi is not None and roi.is_area():                      # :353-354
            rect = roi.bounds_rect()
        stack = image_stack.stack_of(imp)                          # :355
        virtual_stack = _is_virtual(stack)                         # :356
        lo, hi = imp.display_range()                               # :357-358
        stack2 = None                                              # :359
        n = last_slice - first_slice + 1                           # :360
        show_progress = virtual_stack or (float(n) * stack.width * stack.height
                                          >= 209715200.0)          # :361
        for i in range(first_slice, last_slice + 1):               # :362
            if show_progress:                                      # :363-366
                IJ.show_status(f"Duplicating: {i}/{last_slice}")
                IJ.show_progress(i - first_slice, n)
            ip2 = stack.get_processor(i)                           # :367
            ip2 = image_processor.crop(ip2, rect)                  # :368-369
            if stack2 is None:                                     # :370-371
                stack2 = image_stack.Stack(ip2.width, ip2.height, imp.image_type,
                                           palette=imp.processor().palette)
            stack2.add_slice_processor(ip2, stack.get_slice_label(i))   # :372
        IJ.show_progress(1.0)                                      # :374
        imp2 = create_image_plus(imp, f"DUP_{imp.title}", stack2)   # :375-376
        info = imp.get_property("Info")                            # :377
        if info is not None:                                       # :378-379
            imp2.set_property("Info", info)
        imp2.set_properties(imp.properties_as_array())             # :380
        size = stack2.size()                                       # :381
        tseries = imp.n_frames == imp.stack_size()               # :382
        if tseries:                                                # :383-384
            imp2.set_dimensions(1, 1, size)
        else:                                                      # :385-386
            imp2.set_dimensions(1, size, 1)
        if virtual_stack:                                          # :387-388
            imp2.set_display_range(lo, hi)
        if imp.overlay is not None and not imp.get_hide_overlay():  # :389-390
            overlay2 = overlay_mod.crop_rect(imp.overlay, rect)    # :391
            overlay_mod.crop_slices(overlay2, first_slice, last_slice)   # :392
            imp2.set_overlay(overlay2)                             # :393
        if IJ.recording():                                         # :395
            recorder.record_call(                                  # :396
                f'imp = imp.crop("{first_slice}-{last_slice}");')
        return imp2                                                # :397

    def run_hyperstack(self, imp, first_c, last_c, first_z, last_z, first_t, last_t):
        """`run(ImagePlus,int×6)`, Duplicator.java:401-471 — a subvolume.

        The door `run(String)` takes for **every** hyperstack and **every** composite, and the
        one `crop` diverts to for a COMPOSITE-mode image whose channels are its whole stack.

        Three things worth pointing at.

        **The stack is built in t, z, c order** (`:409-421`), which is the order ij1's flat
        index runs in — so the output's slices come out in canonical order whatever order the
        input's were asked for, and `getStackIndex` **clamps** rather than raising
        (`ImagePlus.java:1916-1924`), so an out-of-range request is legal and returns an edge
        slice.

        **The colour model of the new stack is `null`** (`:418`), not
        `imp.getProcessor().getColorModel()` as on the other two stack doors — one argument
        different in one constructor call, three lines apart from its siblings, and **it cannot
        be observed**. `ImageStack.addSlice(String, ImageProcessor)` overwrites `cm` from the
        first slice added (`ImageStack.java:115-119`) and all three doors add a slice
        immediately, so the output's palette is the cropped slice's own whichever argument the
        constructor was given. #94's mutation pass is what established that — a first draft's
        docstring here said *"a subvolume of an indexed image loses its palette where a
        whole-stack duplicate keeps it"* and the test that agreed with it was tautological.
        Transcribed anyway, because ij1 wrote it; #91 found the same dead argument at
        `Concatenator:165`.

        **The composite handling forks on the channel count** (`:426-451`): more than one
        channel wraps a `CompositeImage` and copies the per-channel LUTs *and* the active
        flags; exactly one channel sets the **processor's** colour model instead and takes the
        display range from that LUT (`:443-450`). So a single-channel crop of a composite is
        not a composite at all, and its range comes from the LUT rather than from the image.

        `active[]` — which channels are shown in a blend — has no counterpart here; see
        `composite_image.copy_luts`, which names the same gap for the same reason.
        """
        rect = None                                                # :402
        roi = imp.roi                                              # :403
        roi2 = self.crop_roi(imp, roi)                             # :404
        if roi2 is not None and roi2.is_area():                    # :405-406
            rect = roi2.bounds_rect()
        stack = image_stack.stack_of(imp)                          # :407
        stack2 = None                                              # :408
        for t in range(first_t, last_t + 1):                       # :409
            for z in range(first_z, last_z + 1):                   # :410
                for c in range(first_c, last_c + 1):               # :411
                    n1 = imp.stack_index(c, z, t)                  # :412
                    ip = stack.get_processor(n1)                   # :413
                    label = stack.get_slice_label(n1)              # :414
                    ip = image_processor.crop(ip, rect)            # :415-416
                    if stack2 is None:                             # :417-418
                        # **`null` colour model**, unlike the other two stack doors.
                        stack2 = image_stack.Stack(ip.width, ip.height, imp.image_type)
                    stack2.add_slice_processor(ip, label)          # :419
        imp2 = create_image_plus(imp, f"DUP_{imp.title}", stack2)   # :423-424
        imp2.set_dimensions(last_c - first_c + 1, last_z - first_z + 1,
                            last_t - first_t + 1)                  # :425
        if imp.composite:                                          # :426
            mode = imp.display_mode                                # :427
            if last_c > first_c:                                   # :428
                composite_image.wrap(imp2, mode)                   # :429
                i2 = 1                                             # :430
                for i in range(first_c, last_c + 1):               # :431
                    lut = composite_image.get_channel_lut(imp, i)  # :432
                    composite_image.set_channel_lut(imp2, lut, i2)  # :433
                    i2 += 1
                # :435-442 — the `active[]` copy, whose store PyFiji does not have.
            elif first_c == last_c:                                # :443
                lut = composite_image.get_channel_lut(imp, first_c)   # :444
                if mode == GRAYSCALE_MODE:                         # :445-446
                    imp2.color_model = None
                else:                                              # :448
                    imp2.color_model = lut
                imp2.set_display_range(lut.min, lut.max)           # :449
        imp2.open_as_hyperstack = True                             # :452
        cal = imp2.calibration                                     # :453
        if roi is not None and (cal.x_origin != 0.0 or cal.y_origin != 0.0):  # :454
            cal.x_origin -= roi.bounds_rect()[0]                   # :455
            cal.y_origin -= roi.bounds_rect()[1]                   # :456
        if imp.overlay is not None and not imp.get_hide_overlay():  # :458-459
            bounds = roi2.bounds_rect() if roi2 is not None else None   # :460
            overlay2 = overlay_mod.crop_rect(imp.overlay, bounds)
            n_channels = imp.n_channels                          # :461
            n_slices = imp.n_slices                              # :462
            n_frames = imp.n_frames                              # :463
            # **The whole-volume case skips the renumbering entirely** (`:464`), and the
            # identity is not free: `setPosition(c,z,t)` sets `hyperstackPosition`, which
            # changes what `getZPosition()` answers afterwards.
            if not (first_c == 1 and last_c == n_channels
                    and first_z == 1 and last_z == n_slices
                    and first_t == 1 and last_t == n_frames):      # :464
                overlay_mod.crop_czt(overlay2, first_c, last_c, first_z, last_z,
                                     first_t, last_t)              # :465
            imp2.set_overlay(overlay2)                             # :466
        if IJ.recording():                                         # :468
            recorder.record_call(                                  # :469
                f"imp = new Duplicator().run(imp, {first_c}, {last_c}, "
                f"{first_z}, {last_z}, {first_t}, {last_t});")
        return imp2                                                # :470

    # -- the funnel ---------------------------------------------------------
    def crop_roi(self, imp, roi):
        """`cropRoi(ImagePlus, Roi)`, Duplicator.java:674-692 — **five outcomes.**

            if (roi==null) return null;
            if (imp==null) return roi;
            Rectangle b = roi.getBounds();
            if (b.width==0 || b.height==0) return null;        // zero area
            if (b.x<0 || b.y<0 || b.x+b.width>w || b.y+b.height>h)
                roi = new ShapeRoi(new Roi(0,0,w,h)).and(new ShapeRoi(roi));
            if (roi.getBounds().width==0 || roi.getBounds().height==0)
                throw new IllegalArgumentException("Selection is outside the image");
            return roi;

        no selection → **null**; no image → the selection **unclipped**; zero bounds →
        **null**; hanging off the edge → the **intersection**; nothing left after clipping →
        **throw**. Three of the five are `null`-or-`return` and the fifth is an exception that
        `Converter`-style callers do not catch, so it escapes to `Executer`.

        **A rectangle cannot reach the zero-bounds arm**, and the reference is what says so:
        `Roi(x,y,w,h)` clamps width and height up to 1 in the constructor
        (`Roi.java:148-149`), so `new Roi(5,5,0,0)` is a 1×1 selection. The arm *is* reachable
        — by a collinear `PolygonRoi`, whose bounds are genuinely flat — and that specimen is
        the one row where `run(String)` builds a duplicate and then **drops** it (`:104-106`).

        **The intersection is transcribed for a rectangle and refused for anything else.** For
        two rectangles `ShapeRoi.and` is the arithmetic intersection and the result's type is
        `COMPOSITE`; for any other shape it is `java.awt.geom.Area`, and ij1's answer for the
        reference's `poly` specimen — bounds `(-1,1,8,7)` — is not the intersection of
        anything PyFiji can compute. See the module docstring.
        """
        if roi is None:                                            # :675-676
            return None
        if imp is None:                                            # :677-678
            return roi
        bx, by, bw, bh = roi.bounds_rect()                         # :679
        if bw == 0 or bh == 0:                                     # :680-681
            return None
        w = imp.width                                            # :682
        h = imp.height                                           # :683
        if bx < 0 or by < 0 or bx + bw > w or by + bh > h:          # :684
            if roi.type not in (RECTANGLE, COMPOSITE):
                raise UnclippableRoi(
                    "ShapeRoi.and, through java.awt.geom.Area "
                    "(Duplicator.java:684-687) — clipping a selection of type "
                    f"{roi.type} that hangs off the edge of the image")
            x2, y2 = max(bx, 0), max(by, 0)                        # :685-687
            w2 = min(bx + bw, w) - x2
            h2 = min(by + bh, h) - y2
            roi = Roi(x=x2, y=y2, width=max(w2, 0), height=max(h2, 0),
                      type=COMPOSITE)
        rb = roi.bounds_rect()
        if rb[2] == 0 or rb[3] == 0:                               # :689-690
            raise ValueError("Selection is outside the image")
        return roi                                                 # :691

    def straighten_rotated_rect(self, imp_a, roi_a, imp_b) -> None:
        """`Duplicator.straightenRotatedRect`, `Duplicator.java:152-225`."""
        imp_b.delete_roi()                                        # :153
        color_back = toolbar.get_background_color()               # :154
        IJ.set_background_color(0, 0, 0)                          # :155
        title = imp_b.title                                       # :156
        if imp_b.overlay:                                         # :157-158
            imp_b.overlay = ()
        bound_left, bound_top, bound_width, bound_height = roi_a.bounds_rect()  # :159-162
        xx, yy = roi_a.float_polygon()                            # :164-165
        dx1 = xx[1] - xx[0]                                       # :167
        dy1 = yy[1] - yy[0]                                       # :168
        dx2 = xx[2] - xx[1]                                       # :169
        dy2 = yy[2] - yy[1]                                       # :170
        rr_width = math.hypot(dx1, dy1)                           # :172
        rr_height = math.hypot(dx2, dy2)                          # :173
        rr_dia = math.hypot(rr_width, rr_height)                  # :174
        phi1 = -math.atan2(dy1, dx1)                              # :176
        phi0 = phi1 * 180.0 / math.pi                             # :177
        used_l = max(bound_left, 0)                               # :179
        used_r = min(bound_left + bound_width, imp_a.width)       # :180
        used_t = max(bound_top, 0)                                # :181
        used_b = min(bound_top + bound_height, imp_a.height)      # :182
        used_cx = (used_l + used_r) / 2.0                         # :183
        used_cy = (used_t + used_b) / 2.0                         # :184
        bounds_cx = bound_left + bound_width // 2                 # :186
        bounds_cy = bound_top + bound_height // 2                 # :187
        dx3 = bounds_cx - used_cx                                 # :189
        dy3 = bounds_cy - used_cy                                 # :190
        rad3 = math.hypot(dx3, dy3)                               # :191
        phi3 = math.atan2(dy3, dx3)                               # :192
        phi4 = phi3 + phi1                                        # :193
        dx4 = -rad3 * math.cos(phi4)                              # :194
        dy4 = -rad3 * math.sin(phi4)                              # :195
        stack_old = image_stack.stack_of(imp_b)                   # :198
        current_slice = imp_b.current_slice                       # :199
        x_off = (rr_dia - (used_r - used_l)) / 2.0                # :200
        y_off = (rr_dia - (used_b - used_t)) / 2.0                # :201
        stack_new = canvas_resizer.CanvasResizer().expand_stack(
            stack_old, int(rr_dia), int(rr_dia), int(x_off), int(y_off)
        )                                                         # :203
        crop_w = max(int(rr_width), 1)
        crop_h = max(int(rr_height), 1)
        x = (stack_new.width - crop_w) // 2                       # :215
        y = (stack_new.height - crop_h) // 2                      # :216
        cropped_planes = []
        for slc in range(1, stack_new.size() + 1):                # :209-213, :218
            plane = stack_new.get_processor(slc)
            p_rot = image_processor.rotate(
                plane, phi0, method=image_processor.BILINEAR, background=0.0
            )
            p_tr = image_processor.translate(
                p_rot, dx4, dy4, method=image_processor.BILINEAR
            )
            p_crop = image_processor.crop(p_tr, (x, y, crop_w, crop_h))
            cropped_planes.append(p_crop.pixels)
        imp_b.set_stack(title, cropped_planes, image_type=imp_b.image_type)  # :218
        imp_b.set_slice(current_slice)                            # :219
        imp_b.set_title(title)                                    # :220
        imp_b.show()                                              # :221
        imp_a.set_roi(roi_a)                                      # :223
        toolbar.set_background_color(color_back)                  # :224

    # -- the menu row -------------------------------------------------------
    def run_command(self, arg):
        """`run(String)`, Duplicator.java:39-116 — the menu row.

        Read the module docstring first: `:52`'s write to `ignore_selection` is dead, the
        hyperstack fork returns before the whole tail, and the interactive and macro doors
        compute different values from the same source.

        The tail, after a title has been chosen, is five things in ij1's order:

            :80-81    the selection is deleted if it is being ignored
            :82-90    ONE OF THREE DOORS, chosen by `duplicateStack` and the range
            :91-95    the selection is put back — on the source, and on the OUTPUT too
                      unless it was outside the image
            :96-100   the calibration origin is shifted by the selection's bounds
            :101-113  title, `UniqueName`, the cropped shape, `show`, the slice restore

        **`:94` puts a clone of the selection on the output** at its *original* coordinates,
        which for a cropped duplicate is the wrong place — and then `:103-110` may overwrite
        it with a cropped one moved to the origin. Two different selections on the output from
        one click, and which you get depends on `ignoreSelection` and the ROI's type.
        """
        # `IJ.getImage()` and not `WindowManager.getCurrentImage()`: the two differ only when
        # there is no image, and then ij1's ends the JVM. See `IJ.get_image`'s docstring for
        # the divergence, and the `None` test below for what stands in for it.
        self.imp = imp = IJ.get_image()                            # :40
        if imp is None:
            return
        roi_a = imp.roi                                            # :41
        is_rotated_rect = (
            roi_a is not None
            and roi_a.subtype == roi_decoder.SUBTYPE_ROTATED_RECT
        )                                                          # :43
        if is_rotated_rect:                                        # :44-47
            imp.set_roi_rect(*roi_a.bounds_rect())
        roi_outside = False                                        # :48
        if roi_a is not None:                                      # :49
            rx, ry, rw, rh = roi_a.bounds_rect()                   # :50
            if (rx >= imp.width or ry >= imp.height            # :51
                    or rx + rw <= 0 or ry + rh <= 0):
                # **A dead store.** `:61` overwrites this nine lines down, unconditionally.
                self.ignore_selection = True                       # :52
                roi_outside = True                                 # :53
        stack_size = imp.stack_size()                              # :56
        title = imp.title                                          # :57
        new_title = WindowManager.get_unique_name(imp, title)      # :58
        self.default_title = new_title                             # :59
        # **`IJ.is_macro` and not `macro_running`, as of #93** — the pair
        # `IJ.macro_running`'s docstring warns about, and this line used to be the one place
        # the substitution was named instead of made. `isMacro()` is `macroRunning ||
        # Interpreter.getInstance()!=null` (`IJ.java:440-442`); PyFiji has no interpreter, so
        # the two are one predicate today and two names, which is what makes an interpreter an
        # edit rather than a search. The guard is false on every measured row on **both**
        # sides — neither instrument goes through `IJ.run` — so `:478`'s
        # `Macro.getOptions()!=null` is what actually clears the flag under a macro.
        self.duplicate_stack = static_duplicate_stack and not IJ.is_macro()   # :60
        self.ignore_selection = ((static_ignore_selection or ignore_next_selection)
                                 and macro.get_options() is None)  # :61
        # :62 — `!IJ.altKeyDown() || stackSize>1`. `IJ.altKeyDown()` reads a static ij1 sets
        # from a real modifier key; PyFiji's `executer` does not press modifiers, so it is
        # false and the condition holds. Alt-clicking the row in Fiji skips the dialog for a
        # single image, which is the arm this cannot reach.
        if not IJ.alt_key_down() or stack_size > 1:                # :62
            if imp.is_hyperstack() or imp.composite:               # :63
                if roi_outside:                                    # :64-65
                    imp.delete_roi()
                self.duplicate_hyperstack(imp, new_title)          # :66
                if is_rotated_rect:                                # :67-68
                    self.straighten_rotated_rect(imp, roi_a, IJ.get_image())
                return                                            # :69
            new_title = self.show_dialog(imp, "Duplicate...", "Title: ")   # :71
        if new_title is None:                                      # :73-77
            if is_rotated_rect:
                imp.set_roi(roi_a)
            return
        roi = imp.roi                                              # :79
        if self.ignore_selection and roi is not None:              # :80-81
            imp.delete_roi()
        if self.duplicate_stack and (self.first > 1 or self.last < stack_size):   # :82
            imp2 = self.run_range(imp, self.first, self.last)      # :83
        elif self.duplicate_stack or imp.stack_size() == 1:        # :84
            imp2 = self.run_image(imp)                             # :85
            self.record_crop(imp)                                  # :86
        else:                                                      # :87
            imp2 = self.crop(imp)                                  # :88
            self.record_crop(imp)                                  # :89
        if self.ignore_selection and roi is not None:              # :91
            imp.roi = roi                                          # :92
            if not roi_outside:                                    # :93
                imp2.roi = roi.clone()                             # :94
        cal = imp2.calibration                                     # :96
        if roi is not None and (cal.x_origin != 0.0 or cal.y_origin != 0.0):  # :97
            cal.x_origin -= roi.bounds_rect()[0]                   # :98
            cal.y_origin -= roi.bounds_rect()[1]                   # :99
        imp2.set_title(new_title)                                  # :101
        imp2.set_prop("UniqueName", "true")                        # :102
        if (roi is not None and not self.ignore_selection          # :103
                and roi.is_area() and roi.type != RECTANGLE):
            roi2 = self.crop_roi(imp, roi)                         # :104
            if roi2 is None:                                       # :105-106
                # **The duplicate is built, titled, propped — and dropped.** The only route
                # here is a zero-bounds area selection that is not a rectangle.
                return
            roi2 = roi2.clone()                                    # :107
            roi2.set_location(0, 0)                                # :108
            imp2.roi = roi2                                        # :109
        imp2.show()                                                # :111
        if stack_size > 1 and imp2.stack_size() == stack_size:     # :112
            imp2.set_slice(imp.current_slice)                    # :113
        if is_rotated_rect:                                        # :114-115
            self.straighten_rotated_rect(imp, roi_a, imp2)
        return imp2

    def duplicate_hyperstack(self, imp, new_title):
        """`duplicateHyperstack`, Duplicator.java:554-587.

        **`singleComposite` is the interesting line** (`:562`):

            boolean singleComposite = imp.isComposite() && nChannels==imp.getStackSize();
            if (!singleComposite && nChannels>1 && imp.isComposite()
                    && ((CompositeImage)imp).getMode()==IJ.COMPOSITE) {
                firstC = 1; lastC = nChannels;
            } else
                firstC = lastC = imp.getChannel();

        A composite whose channels *are* its whole stack takes the `else` and duplicates **one
        channel**, while a composite with a z or t axis takes the `if` and duplicates **all**
        of them. The distinction is which axis the blend is over, and it is drawn by comparing
        a channel count to a stack size — the shape of test ADR 0007 §2 exists to make
        impossible internally and which is still ij1's here.

        The zero-size check at `:574-577` is the only `IJ.error` in the file, and it fires
        *after* `setTitle` — so the refused output has been named before it is abandoned.
        """
        new_title = self.show_hs_dialog(imp, new_title)            # :555
        if new_title is None:                                      # :556-557
            return
        roi = imp.roi                                              # :559
        if not self.duplicate_stack:                               # :560
            n_channels = imp.n_channels                          # :561
            single_composite = imp.composite and n_channels == imp.stack_size()   # :562
            if (not single_composite and n_channels > 1 and imp.composite   # :563
                    and imp.display_mode == COMPOSITE_MODE):
                self.first_c = 1                                   # :564
                self.last_c = n_channels                           # :565
            else:                                                  # :566-567
                self.first_c = self.last_c = imp.position[0]
            self.first_z = self.last_z = imp.position[1]         # :568
            self.first_t = self.last_t = imp.position[2]         # :569
        imp2 = self.run_hyperstack(imp, self.first_c, self.last_c, self.first_z,
                                   self.last_z, self.first_t, self.last_t)   # :571
        if imp2 is None:                                           # :572
            return
        imp2.set_title(new_title)                                  # :573
        if imp2.width == 0 or imp2.height == 0:                # :574
            IJ.error("Duplicator", "Selection is outside the image")   # :575
            return                                                 # :576
        if roi is not None and roi.is_area() and roi.type != RECTANGLE:   # :578
            roi2 = self.crop_roi(imp, roi).clone()                 # :579
            roi2.set_location(0, 0)                                # :580
            imp2.roi = roi2                                        # :581
        imp2.show()                                                # :583
        imp2.set_position(*imp.position)                         # :584
        # :585-586 — `IJ.wait(50)` under a macro when the output got a window; see the module
        # docstring.
        return imp2

    # -- the two dialogs ----------------------------------------------------
    def show_dialog(self, imp, dialog_title, prompt):
        """`showDialog`, Duplicator.java:473-535 — the flat dialog.

        **Three fields at most and each one is conditional** (`:484-499`): the title always, an
        *Ignore selection* checkbox only when there is a selection, and a *Duplicate stack*
        checkbox plus a *Range* field only for a stack. So the same row shows four different
        dialogs, and the reference's `intr` rows record which one appeared as a cell.

        **`:478` and `:479` are what separate the two doors.**

            duplicateStack = stackSize>1 && duplicateStack && !isMacro;
            legacyMacro = options!=null && (options.contains("duplicate")
                                            || !options.contains("use"));

        The first means a macro can never inherit `staticDuplicateStack`; the second is a
        compatibility test for old macros, and it is the reason `getNewTitle` does not offer a
        slice label under a macro. Note the second disjunct: an options string **without**
        `use` is a legacy macro, so *most* macros are.

        The range parse is four fallbacks deep (`:510-521`): a missing token gives NaN and
        then `first=1`/`last=stackSize`; a first past the last resets **both**; and the clamps
        are one-sided, so `0-99` on a four-slice stack becomes `1-4`.

        `setSmartRecording(true)` (`:501`) and the `Recorder.recordOption("use")` at `:532-533`
        belong to the Recorder — a guarded branch, see the module docstring.
        """
        stack_size = imp.stack_size()                              # :474
        options = macro.get_options()                              # :475
        is_roi = imp.roi is not None                               # :476
        is_macro = options is not None                             # :477
        self.duplicate_stack = (stack_size > 1 and self.duplicate_stack
                                and not is_macro)                  # :478
        self.legacy_macro = options is not None and ("duplicate" in options
                                                    or "use" not in options)   # :479
        title = self.get_new_title()                               # :480
        if title is None:                                          # :481
            title = self.default_title
        gd = generic_dialog.GenericDialog(dialog_title)             # :482
        self.gd = gd                                               # :483
        gd.add_string_field(prompt, title, 15)                     # :484
        if is_roi:                                                 # :485-486
            gd.add_checkbox("Ignore selection", self.ignore_selection)
        if stack_size > 1:                                         # :487
            gd.add_checkbox("Duplicate stack", self.duplicate_stack)   # :488
            gd.set_insets(2, 30, 3)                                # :489
            gd.add_string_field("Range:", f"1-{stack_size}")       # :490
            if not is_macro:                                       # :491
                # :492-499 — the widget wiring. `generic_dialog` keeps its components in
                # `checkboxes` and `string_fields`, the same two vectors ij1 reads, so this is
                # the same look-up by index.
                self.stack_checkbox = gd.checkbox[-1]            # :492-493
                self.title_field = gd.string_field[0]             # :495
                self.range_field = gd.string_field[1]             # :496
                # :497-498 — `addTextListener(this)`/`addItemListener(this)`. PyFiji's
                # dialog has no AWT peers to fire events; `ui/generic_dialog` calls
                # `text_value_changed`/`item_state_changed` below when a real widget changes,
                # so the listeners are transcribed and the wiring lives at the UI layer.
                gd.text_listener = self.text_value_changed
                gd.item_listener = self.item_state_changed
        gd.set_smart_recording(True)                               # :501
        gd.show_dialog()                                           # :502
        if gd.was_canceled:                                      # :503-504
            return None
        title = gd.get_next_string()                               # :505
        if is_roi:                                                 # :506-507
            self.ignore_selection = gd.get_next_boolean()
        if stack_size > 1:                                         # :508
            self.duplicate_stack = gd.get_next_boolean()           # :509
            if self.duplicate_stack:                               # :510
                rng = split(gd.get_next_string(), " -")            # :511
                d1, d2 = 1.0, float(stack_size)                    # :512
                if rng:                                            # :513
                    d1 = _parse_double(rng[0])                     # :514
                    d2 = _parse_double(rng[1]) if len(rng) == 2 else float("nan")   # :515
                self.first = 1 if math.isnan(d1) else int(d1)      # :517
                self.last = stack_size if math.isnan(d2) else int(d2)   # :518
                if self.first < 1:                                 # :519
                    self.first = 1
                if self.last > stack_size:                         # :520
                    self.last = stack_size
                if self.first > self.last:                         # :521
                    self.first, self.last = 1, stack_size
            else:                                                  # :522-525
                self.first, self.last = 1, stack_size
        if not is_macro:                                           # :527
            _set_statics(duplicate=self.duplicate_stack,
                         ignore=(None if ignore_next_selection
                                 else self.ignore_selection))      # :528-529
        _set_statics(next_selection=False)                          # :531
        if (IJ.recording() and self.title_field is not None        # :532
                and self.title_field.text == self.slice_label):
            recorder.record_option("use")                          # :533
        return title                                               # :534

    def record_crop(self, imp):
        """`recordCrop`, Duplicator.java:118-137."""
        if not recorder.recording:                                 # :119-120
            return
        if imp.stack_size() == 1:                                  # :121
            if imp.roi is None or self.ignore_selection:           # :122
                recorder.record_call("imp = imp.duplicate();")     # :123
            else:                                                  # :124
                recorder.record_call("imp = imp.crop();")          # :125
        elif imp.roi is None or self.ignore_selection:             # :126
            if self.duplicate_stack:                               # :127
                recorder.record_call("imp = imp.duplicate();")     # :128
            else:                                                  # :129
                recorder.record_call('imp = imp.crop("whole-slice");')  # :130
        else:                                                      # :131
            if self.duplicate_stack:                               # :132
                recorder.record_call("imp = imp.crop();")          # :133
            else:                                                  # :134
                recorder.record_call('imp = imp.crop("slice");')   # :135

    def get_new_title(self):
        """`getNewTitle`, Duplicator.java:537-552 — **and it can answer `None`.**

            if (titleChanged) return null;
            String title = defaultTitle;
            if (imp.getStackSize()>1 && !duplicateStack && !legacyMacro
                    && (stackCheckbox==null||!stackCheckbox.getState())) {
                String label = imp.getStack().getShortSliceLabel(imp.getCurrentSlice());
                if (label!=null && label.length()==0) label = null;
                if (label!=null) { title = label; sliceLabel = label; }
            }
            return title;

        **The default title a click offers for a stack is the current slice's label**, not the
        image's name — which is why duplicating one slice of `stack8` proposes `two`. Four
        conditions gate it, and `titleChanged` is the one that makes the whole method a
        `None`: once the user has typed a title of their own, `itemStateChanged` stops
        overwriting it.

        **`getShortSliceLabel`, not `getSliceLabel`** — it truncates at the first newline,
        drops a trailing extension of under six characters and returns `None` over 60
        characters (`ImageStack.java:352-366`). So the 300-character DICOM label of the
        reference's `stdcm` specimen offers `0002,0000 Group Length: 190` as a title, and a
        label that is merely long offers nothing at all.
        """
        if self.title_changed:                                     # :538-539
            return None
        title = self.default_title                                 # :540
        if (self.imp.stack_size() > 1 and not self.duplicate_stack  # :541
                and not self.legacy_macro
                and (self.stack_checkbox is None
                     or not self.stack_checkbox.state)):
            label = self.imp.short_slice_label(self.imp.current_slice)   # :542-543
            if label is not None and len(label) == 0:              # :544-545
                label = None
            if label is not None:                                  # :546-549
                title = label
                self.slice_label = label
        return title                                               # :551

    def show_hs_dialog(self, imp, new_title):
        """`showHSDialog`, Duplicator.java:589-668 — the hyperstack dialog.

        **The checkbox default is not the static alone** (`:599`):

            gd.addCheckbox("Duplicate hyperstack", (duplicateStack&&!isMacro)||composite);

        where `composite` is `isComposite() && nChannels==getStackSize()` — so a composite
        whose channels are its whole stack arrives with the box **ticked whatever the static
        says**, and that is the one dialog default a previous click cannot change. The
        reference's `cmp1` row is it.

        **One to three Range fields, and they are added conditionally** (`:601-615`), so the
        `getNextString` calls below have to be read in the same conditional order — which is
        why each is guarded by the same `n>1` test that added it. A dialog with no z axis has
        no Slices field and the Frames field is then `stringFields[1]`.

        Each range's fallback differs from `showDialog`'s in one word: `lastX` falls back to
        **`firstX`** (`:637`, `:648`, `:659`) where the flat dialog falls back to the stack
        size. So `channels=2` means channel 2 only, and `range=2` in the flat dialog means
        2 to the end.
        """
        n_channels = imp.n_channels                              # :590
        n_slices = imp.n_slices                                  # :591
        n_frames = imp.n_frames                                  # :592
        composite = imp.composite and n_channels == imp.stack_size()   # :593
        options = macro.get_options()                              # :594
        is_macro = options is not None                             # :595
        gd = generic_dialog.GenericDialog("Duplicate")              # :596
        self.gd = gd
        gd.add_string_field("Title:", new_title, 15)               # :597
        gd.set_insets(12, 20, 8)                                   # :598
        gd.add_checkbox("Duplicate hyperstack",
                        (self.duplicate_stack and not is_macro) or composite)   # :599
        n_range_fields = 0                                         # :600
        if n_channels > 1:                                         # :601
            gd.set_insets(2, 30, 3)                                # :602
            gd.add_string_field("Channels (c):", f"1-{n_channels}")   # :603
            n_range_fields += 1
        if n_slices > 1:                                           # :606
            gd.set_insets(2, 30, 3)
            gd.add_string_field("Slices (z):", f"1-{n_slices}")    # :608
            n_range_fields += 1
        if n_frames > 1:                                           # :611
            gd.set_insets(2, 30, 3)
            gd.add_string_field("Frames (t):", f"1-{n_frames}")    # :613
            n_range_fields += 1
        if not is_macro:                                           # :616
            self.stack_checkbox = gd.checkbox[-1]                # :617-618
            # :620-624 — `rangeFields[3]`, wired to `textValueChanged`. The listener's `else`
            # branch is what they reach, and it ticks the checkbox; see
            # `text_value_changed`.
            self.range_field = (gd.string_field[1] if n_range_fields else None)
            gd.text_listener = self.text_value_changed
            gd.item_listener = self.item_state_changed
        gd.set_smart_recording(True)                               # :626
        gd.show_dialog()                                           # :627
        if gd.was_canceled:                                      # :628-629
            return None
        new_title = gd.get_next_string()                           # :630
        self.duplicate_stack = gd.get_next_boolean()               # :631
        if n_channels > 1:                                         # :632
            self.first_c, self.last_c = _range(gd.get_next_string(), n_channels)   # :633-640
        else:                                                      # :641-642
            self.first_c = self.last_c = 1
        if n_slices > 1:                                           # :643
            self.first_z, self.last_z = _range(gd.get_next_string(), n_slices)
        else:                                                      # :652-653
            self.first_z = self.last_z = 1
        if n_frames > 1:                                           # :654
            self.first_t, self.last_t = _range(gd.get_next_string(), n_frames)
        else:                                                      # :663-664
            self.first_t = self.last_t = 1
        if not is_macro:                                           # :665-666
            _set_statics(duplicate=self.duplicate_stack)
        return new_title                                           # :667

    # -- the two listeners --------------------------------------------------
    def text_value_changed(self, source):
        """`textValueChanged(TextEvent)`, Duplicator.java:698-705.

            if (e.getSource()==titleField) {
                if (!titleField.getText().equals(getNewTitle())) titleChanged = true;
            } else
                stackCheckbox.setState(true);

        **Two effects and neither is the obvious one.** Typing in the *title* field does not
        change the title — it latches `titleChanged`, which stops `itemStateChanged` from ever
        overwriting what you typed. Typing in the *range* field **ticks the Duplicate stack
        checkbox**, which no label on the dialog says.

        The `else` is everything that is not the title field, so under `showHSDialog` all three
        range fields reach it — one listener, three widgets, and the checkbox they tick is the
        one this class remembers in a static.

        ij1 takes a `TextEvent` and asks it for its source; here the caller passes the source,
        because PyFiji's `GenericDialog` has no AWT events. `measuring.md` §5's rule — drive
        the real listener — is how the reference's `listen` rows were measured against real
        widgets.
        """
        if source is self.title_field:                              # :700
            if self.title_field.text != self.get_new_title():      # :701
                self.title_changed = True                          # :702
        else:                                                      # :703-704
            self.stack_checkbox.state = True

    def item_state_changed(self, source=None):
        """`itemStateChanged(ItemEvent)`, Duplicator.java:707-716.

            duplicateStack = stackCheckbox.getState();
            if (titleField!=null) {
                String title = getNewTitle();
                if (title!=null && !title.equals(titleField.getText())) {
                    titleField.setText(title);
                    if (gd!=null) gd.setDefaultString(0, title);
                }
            }

        Ticking *Duplicate stack* rewrites the **title** — from the slice label back to the
        image's name — because `getNewTitle`'s slice-label arm is gated on
        `!duplicateStack`. So the two widgets are bound in both directions, and the binding
        breaks the moment `titleChanged` latches.

        `setDefaultString` matters for the Recorder rather than for the screen: with
        `smartRecording` on, a field still holding its default is not recorded, so rewriting
        the default is what keeps a click that changed nothing out of the macro.
        """
        self.duplicate_stack = self.stack_checkbox.state            # :708
        if self.title_field is not None:                            # :709
            title = self.get_new_title()                            # :710
            if title is not None and title != self.title_field.text:   # :711
                self.title_field.text = title                      # :712
                if self.gd is not None:                             # :713
                    self.gd.set_default_string(0, title)


# ---------------------------------------------------------------------------
# helpers, and each one is a line of ij1 that has no home of its own here
# ---------------------------------------------------------------------------

def _set_statics(duplicate=None, ignore=None, next_selection=None):
    """The three module-level statics, written in one place.

    `showDialog`'s `:528-529` is two assignments with one guard between them —
    `if (!ignoreNextSelection) staticIgnoreSelection=ignoreSelection` — so `ignore=None`
    means *"the guard declined"* rather than *"no change requested"*, which is the same thing
    here and is worth saying because they are not the same thing in general.
    """
    global static_duplicate_stack, static_ignore_selection, ignore_next_selection

    if duplicate is not None:
        static_duplicate_stack = duplicate
    if ignore is not None:
        static_ignore_selection = ignore
    if next_selection is not None:
        ignore_next_selection = next_selection


def _range(text, n):
    """The range parse `showHSDialog` repeats three times (`:633-640`, `:644-651`, `:655-662`).

        String[] range = Tools.split(gd.getNextString(), " -");
        double c1 = gd.parseDouble(range[0]);
        double c2 = range.length==2?gd.parseDouble(range[1]):Double.NaN;
        firstC = Double.isNaN(c1)?1:(int)c1;
        lastC  = Double.isNaN(c2)?firstC:(int)c2;
        if (firstC<1) firstC = 1;
        if (lastC>nChannels) lastC = nChannels;
        if (firstC>lastC) {firstC=1; lastC=nChannels;}

    Written once because ij1's three copies are identical but for the field names — and
    **`lastX` falls back to `firstX`**, where `showDialog`'s falls back to the stack size.
    That one word is the difference between `channels=2` meaning *channel 2* and meaning
    *2 to the end*.

    `range[0]` on an empty token list would throw in ij1 too; `Tools.split` returns at least
    one token for any non-delimiter input, and an all-delimiter string reaches the same
    `ArrayIndexOutOfBoundsException` on both sides.
    """
    rng = split(text, " -")
    v1 = _parse_double(rng[0]) if rng else float("nan")
    v2 = _parse_double(rng[1]) if len(rng) == 2 else float("nan")
    first = 1 if math.isnan(v1) else int(v1)
    last = first if math.isnan(v2) else int(v2)
    if first < 1:
        first = 1
    if last > n:
        last = n
    if first > last:
        first, last = 1, n
    return first, last


def _is_virtual(stack) -> bool:
    """`ImageStack.isVirtual()`, ImageStack.java:381-383 — `return false`.

    ADR 0007 §5 has no virtual `PlaneSource` yet, so this is the base class's answer and the
    two lines it guards on each stack door are unreachable. A function rather than a literal
    `False` at four call sites, so that the day a lazy source arrives there is one place to
    change and four citations already pointing at it. See the module docstring on the two
    kinds of dead.
    """
    return False


def _composite_mode(imp) -> int:
    """`ImagePlus.getCompositeMode()`, ImagePlus.java:3585-3590.

        if (isComposite()) return ((CompositeImage)this).getMode();
        else return -1;

    **-1 and not 0 for a non-composite**, which matters because `crop`'s test is
    `getCompositeMode()==IJ.COMPOSITE` and `IJ.COMPOSITE` is 1: a zero would have been just as
    safe here and is not the value, so a transcription that guessed would pass this test and
    fail a future one.
    """
    return imp.display_mode if imp.composite else -1


def _processor_roi(imp):
    """The rectangle `crop(imp)`'s `ip.crop()` uses, as `(x, y, w, h)` or `None`.

    ij1 does not compute one: `imp.getProcessor()` **installs the image's ROI on the
    processor** (`ImagePlus.java:1120-1125`'s `ip.setRoi(roi)`), so `ip.crop()` at `:304`
    reads a rectangle that was set two lines earlier by a getter. PyFiji's `Plane` has no ROI
    field — see `image_processor.set_roi` — so the rectangle is passed instead, and this is
    where `getProcessor`'s side effect is reproduced.

    **The bounds, unclipped, and no `cropRoi`.** `setRoi(Rectangle)` does the intersecting
    (`ImageProcessor.java:855-866`), which is why `crop(imp)` answers a **0×0 image** for a
    selection wholly outside where `run(imp)` throws — the two doors differ in this one line.

    **And a non-area selection is `resetRoi()`, not its bounds** — `getProcessor`'s test is
    `roi!=null && roi.isArea()` and the `else` arm is `ip.resetRoi()`. So a `Line` across the
    middle of the image duplicates the **whole plane**, not the line's bounding box: measured,
    the `line` and `hline` rows of every `crop` and `dup` group, where ij1 answers 12×9 and a
    first draft that read the bounds unconditionally answered 8×6 and 8×1. `run(imp)` reaches
    the same rule by a different road — `cropRoi`'s result is only used `if (roi2.isArea())`
    (`:236`) — so the two doors agree here and disagree three lines later.
    """
    if imp.roi is None or not imp.roi.is_area():
        return None
    return imp.roi.bounds_rect()


def create_image_plus(imp, title, source, image_type=None):
    """`ImagePlus.createImagePlus()` (`ImagePlus.java:2649-2666`) **plus** the `setStack` or
    `setProcessor` that every caller follows it with.

        ImagePlus imp2 = new ImagePlus();
        imp2.setType(getType());
        imp2.setCalibration(getCalibration());
        String info = (String)getProperty("Info");
        if (info!=null) imp2.setProperty("Info", info);
        imp2.setProperties(getPropertiesAsArray());
        FileInfo fi = getOriginalFileInfo();
        if (fi!=null) { fi=(FileInfo)fi.clone(); fi.directory=null; fi.url=null;
                        imp2.setFileInfo(fi); }

    **One function where ij1 has two calls, because `new ImagePlus()` has no pixels and
    PyFiji's constructor requires them.** That is a divergence in shape and not in behaviour:
    every one of the four callers is `createImagePlus()` immediately followed by
    `setStack(title, stack2)` or `setProcessor(title, ip2)`, and the metadata copy is
    order-independent of the pixels except for the calibration — which is re-applied by
    `run(imp)` at `:268` anyway and, for `crop`, depends on the **type**, which is known here.

    The three things it carries and the one it drops:

    * **the type**, so a 16-bit crop is 16-bit;
    * **the calibration**, through `setCalibration` — which copies and runs `setImage`, so a
      32-bit or RGB source's density calibration is disabled on the way (`calibration.py`'s
      `set_image`, and #92's finding);
    * **both property maps**, `Info` from one and everything else from the other;
    * **the file info, with `directory` and `url` cleared** — so the copy remembers what kind
      of file it came from and not where it was, which is what stops `File ▸ Save` writing
      over the original.

    And two things the `setStack`/`setProcessor` half decides, both of which a reader would
    expect `createImagePlus`' `setType(getType())` to have settled already:

    * **the display range is the new pixels' processor's**, because in ij1 there is no other
      copy of it: `getDisplayRangeMin()` *is* `ip.getMin()`. So a 16-bit crop keeps 500/3000
      because `ShortProcessor.crop` carried it, and an 8-bit one keeps 20/100 only if a colour
      model had been installed — `image_processor.crop`'s three rules, arriving here. A stack
      carries the **first added slice's** (`ImageStack.addSlice`'s `if (nSlices==0)`,
      `ImageStack.java:115-119`), which `ImageStack.getProcessor` then puts back on every
      processor it hands out (`:329-330`).
    * **`COLOR_256` does not survive**, because `setProcessor2` derives the type from the
      processor's *class* — `ByteProcessor` is `GRAY8`, full stop (`ImagePlus.java:794-805`) —
      and with `width==0` on a fresh `ImagePlus` that answer is assigned rather than merged
      (`:802-803`). The palette rides across on the colour model, so an indexed image
      duplicates to an 8-bit image that still looks indexed and no longer says so. The
      reference's `c256` row is one cell wide and this is it.
    """
    if hasattr(source, "volume"):
        # **A z-stack, and it was a t-stack for eight tickets**
        # ([#393](https://github.com/aseeber/PyFiji/issues/393)). The canonical axes are
        # `(nT, nZ, nC, H, W)` (`image_plus.ArrayPlanes`), and this line spelled the volume's
        # depth into the **first** of them — so `setStack(title, stack)` produced
        # `nFrames=n, nSlices=1` where ij1's `setProcessor2` produces `nChannels=1,
        # nSlices=stackSize, nFrames=1` (`ImagePlus.java:794-822`, and `ArrayPlanes`' own
        # 3-D promotion is that rule). Handing the 3-D volume over and letting `ArrayPlanes`
        # promote it is the same statement written once.
        #
        # **Nothing could see it until a caller arrived that does not overwrite the answer.**
        # Three of `Duplicator`'s four stack doors set the dimensions on the next line —
        # `:270`, `:383-386`, `:425` — and ij1 has those lines for its own reasons, so the
        # wrong shape was assigned and immediately replaced every time. `binner.shrink`'s
        # `else` arm (`Binner.java:93-94`) does **not**, and neither does
        # `substack_maker.stack_list`/`stack_range`, because ij1's `SubstackMaker` has no
        # `setDimensions` at all outside `makeSubstack:137-138`. Measured before the fix:
        # `Image ▸ Transform ▸ Bin...` on an 8-slice stack answered `nSlices=1, nFrames=8`.
        planes = image_plus.ArrayPlanes(source.volume())
        labels = tuple(source.get_slice_label(i) for i in range(1, source.size() + 1))
        if all(label is None for label in labels):
            labels = None
        palette = source.palette
        itype = source.image_type if image_type is None else image_type
        # `ImageStack.addSlice`'s `if (nSlices==0) { min = ip.getMin(); max = ip.getMax(); }`
        # (`ImageStack.java:115-119`), read back by `getProcessor` (`:329-330`) and landing on
        # the image through `setStack` -> `setProcessor2`. `DOUBLE_MAX` is the sentinel
        # `ImageStack` uses for "nothing added yet", so it means *no* range rather than a huge
        # one — the same `if (min!=Double.MAX_VALUE)` guard `getProcessor` has.
        drange = None if source.dmin == image_stack.DOUBLE_MAX else (source.dmin, source.dmax)
    else:
        planes = image_plus.ArrayPlanes(source.pixels[None, None, None, :, :])
        labels = None
        palette = source.palette
        itype = source.image_type if image_type is None else image_type
        # `setProcessor` keeps no second copy: `getDisplayRangeMin()` returns `ip.getMin()`,
        # so the processor's range *is* the image's. `None` here is a processor whose range
        # was never set, which `Plane.range()` derives instead of storing.
        drange = None if source.dmin is None else (source.dmin, source.dmax)
    # `setProcessor2`'s four-way `instanceof` (`ImagePlus.java:794-805`), which is where
    # `COLOR_256` is lost. Applied to the type the caller asked for, so `run_range`'s explicit
    # argument goes through the same collapse.
    itype = COLOR_RGB if itype == COLOR_RGB else (
        GRAY8 if itype in (GRAY8, COLOR_256) else itype)
    luts = None
    if palette is not None:
        luts = [image_plus.Lut(palette)]
    imp2 = ImagePlus(title, planes, image_type=itype, luts=luts)
    imp2.slice_labels = labels
    if drange is not None:
        imp2.set_display_range(*drange)
    imp2.set_calibration(imp.calibration)                          # :2652
    info = imp.get_property("Info")                                # :2653
    if info is not None:                                           # :2654-2655
        imp2.set_property("Info", info)
    imp2.set_properties(imp.properties_as_array())                 # :2656
    fi = imp.original_file_info()                                  # :2657
    if fi is not None:                                             # :2658-2663
        # `(FileInfo)fi.clone()` — a **shallow** field copy, which is what
        # `Object.clone` gives and what `copy.copy` gives.
        fi = copy.copy(fi)
        fi.directory = None                                        # :2660
        fi.url = None                                              # :2661
        imp2.file_info = fi                                        # :2662
    return imp2


#: The labels this class answers, and there is **one** — which is #104's correction to the two
#: this held.
#:
#: `IJ_Props.txt`'s `popup06` really is `Duplicate Image...`, so ij1 on its own does draw that
#: label on the image popup. **The running Fiji does not**, and the inventory is what says so:
#: `command-inventory.tsv`'s `<popup>` block has thirteen rows and its third is
#: `<popup> > Duplicate...`, filed to `ij.plugin.Duplicator` by rule. Fiji's `MacroInstaller`
#: rebuilds that popup out of `macros/StartupMacros.fiji.ijm`'s `pmCmds`, so the props key never
#: runs and `Duplicate Image...` is a label Fiji has **nowhere on any of the three surfaces**.
#:
#: Registering it anyway is what `tools/command_survey.py --check` caught, in the one direction
#: ADR 0005 does not license: PyFiji answering a command Fiji has not got. And the correction
#: costs nothing, because Fiji's popup row carries the **same** label as the menu bar's — so one
#: registration lights the menu bar (`Menus.java:183`, `Ctrl+Shift+D`), the ROI popup
#: (`image_canvas.ROI_POPUP_ROWS`' fifth entry) and the image popup at once.
#:
#: A tuple rather than a string, kept for the reason `converter.LABELS` is a table: the day
#: PyFiji builds its own props-fed image popup (#72's fog), that surface *will* draw
#: `Duplicate Image...` on a bare checkout — which is ADR 0017 §6's tiers applied to a **label**
#: rather than to a row count, and this is where the second entry would go back.
BUILT_LABELS = ("Duplicate...",)

#: `Menus.java:183` (`Ctrl+Shift+D`), and **one label lights all three surfaces** (#94): the menu
#: bar, the ROI popup — whose fifth `image_canvas.ROI_POPUP_ROWS` entry is `Duplicate...` with no
#: command of its own — and Fiji's image popup, whose row carries the same label. `BUILT_LABELS`
#: above is where that measurement and its correction are written down.
#:
#: `Duplicator implements PlugIn` at a bare class name, so ADR 0008's protocol fits and `run("")`
#: is the live path.
#:
#: **Two clicks raise by name and neither is this class's own arithmetic.** A `RotatedRectRoi`
#: selection wants `straightenRotatedRect` and four more classes, which ADR 0007 §6 rules out —
#: unreachable rather than refusing, because PyFiji has no such `Roi` subclass to make. A
#: non-rectangular selection that hangs off the **edge** does refuse, at `ShapeRoi.and` through
#: `java.awt.geom.Area` (`:684-687`): six rows of the reference, and ij1's answer for a triangle
#: is bounds `(-1,1,8,7)`, which is not the arithmetic intersection of anything.
#:
#: Every other click, and all four public doors — which is where `ImagePlus.duplicate()` and
#: `ImagePlus.crop()` live, the two smFRETanalyzer reaches thirteen times — are asserted against
#: 545 measured rows.
MENU_ROWS = {label: "" for label in BUILT_LABELS}         # Menus.java:183 · popup06
MENU_COMMAND = Duplicator
