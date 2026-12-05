"""TRANSCRIPTION — ij/plugin/Clipboard.java, the six rows of `ij.plugin.Clipboard` (#304).

`Edit > Copy`, `Edit > Cut`, `Edit > Copy to System`, `Edit > Paste`,
`File > New > Internal Clipboard` and `File > New > System Clipboard`. Five ran and one
refused, and which one refused was #304's finding rather than its cost.
[#527](https://github.com/aseeber/PyFiji/issues/527) made it six, and the §below that said
why the sixth could not run is kept with its correction rather than deleted.

TWO CLIPBOARDS, AND FOUR OF THE SIX ROWS NEVER LEAVE THE PROCESS
================================================================
`copy`, `cut`, `paste` and `show` read or write `image_plus.clipboard` — ij1's own static
`ImagePlus`, the reference's watched `clip` key. `scopy` and `showsys` cross to the
operating system's clipboard, in opposite directions, and are the pair
`docs/wayfinder/outside-the-jvm.tsv` files under the `clipboard` door. That split decides
everything below: the four internal rows are ordinary transcription against committed
cells, and the two crossing rows are governed by
[#211](https://github.com/aseeber/PyFiji/issues/211)'s eagerness ruling
(`tools/clipboard_fidelity.py`) and by #178's rule that a harness must not normalise a
channel it does not own.

`ij.plugin.Clipboard` is **the only one of ij1's 469 classes that implements
`java.awt.datatransfer.Transferable`** (`docs/wayfinder/ij1-1.54p-classes.tsv:174`), and
it publishes *itself* (`:106` hands `setContents` `this`), so its `getTransferData`
(`:157-173`) renders at read time from whatever `gImp` then is. #211 ruled PyFiji **eager**
against that: `copy_to_system` renders once, at copy time, and publishes fixed bytes.
`system_clipboard` below is the seam that publishes them.

EDIT > PASTE WAS THE ROW THAT REFUSED, AND IT REFUSED FOR HALF A REASON
======================================================================
`Clipboard.paste` (`:83-95`) is three arms, and the one a click with an image and a full
clipboard reaches is `imp.paste()` — which forks (`ImagePlus.java:2970`):

    if (IJ.isMacro()) {  ... ip.copyBits(clipboard.getProcessor(), ...); updateAndDraw(); }
    else if (roi!=null) { roi.startPaste(clipboard); Undo.setup(Undo.PASTE, this); }

`startPaste` is a **floating** selection — the pasted pixels ride under a draggable ROI and
are committed by `endPaste()` on the next action. PyFiji had no such mechanism until
[#642](https://github.com/aseeber/PyFiji/issues/642), which transcribed `Roi.java:1741-1783`
whole and wired ten of ij1's eleven call sites; `plugin_filter_runner.py:406-408` is the one
that decides `Benchmark` and was the line that named the absence from the other side.

**What is left of it is the half a user can see.** `Roi.start_paste` refuses an image that
has a **window**, by `ImageCanvas.java:221`'s name: ij1 calls `roi.updatePaste()` on every
repaint so the pasted pixels follow a draggable selection, and this port's canvas does not
(`ij1/image_canvas.py`'s `paint` is the `imageWidth==0` flattening arm only, and
`ui/canvas.py`'s `paintEvent` never asks a `Roi` whether it is mid-paste). On an **unshown**
image both of `startPaste`'s last two statements are no-ops in ij1 as well — `updateClipRect`
feeds only `imp.draw(int,int,int,int)`, whose whole body is inside `if (win!=null)` — so the
windowless arm is the whole of ij1's and it runs.

#304 read that fork and filed the whole row under its lower arm: *"the row goes in
`MENU_GAPS` and `ImagePlus.paste` is not transcribed: with the row refused it would have no
door."* Every clause is true of the **clicked** arm and none of it is true of the other one,
and the other one is the arm the reference measured — `tools/command_effects.js` drives
every row through `IJ.run`, which sets `macroRunning` (`IJ.java:324-327`), so
`command-effects.tsv:95` is `:2971-2986`: a `copyBits` into the selection with no floating
anything. #527 built that arm, `Edit > Paste` runs, and the clicked arm raised by name
*inside* `ImagePlus.paste` — which is this module's own `BUILT_LABELS` rule for
`System Clipboard`, reaching a second row: **what puts a label there is that the click the
reference recorded completes**, not that every arm of its method does.

That asymmetry between a *click* through `executer.do_command` and a drive through
`executer.run` is ij1's rather than this port's: `IJ.doCommand` is one line and sets nothing
(`IJ.java:287-289`), so in Fiji too the menu item starts a floating paste and the macro does
not. **As of #642 the two differ in what the image holds rather than in whether the row
completes** — the macro arm blits into the pixels and leaves `Roi.clipboard` null, the
clicked arm parks the clipboard and snapshots and moves no pixel until something ends the
paste. `tests/test_clipboard.py` asserts both on that field.

**And `docs/wayfinder/macro-fork.tsv:95` records `Paste` as `no fork site`, which is a
positive claim** — `docs/wayfinder/the-macro-fork.md:291`, *"`no fork site` is a positive
claim that it reaches none"* — and it is wrong. `macro_fork.reach`'s docstring says it
reads *"what one class's source says"*, and `Clipboard.java` holds no `IJ.isMacro()`; the
fork is one ordinary Java call below it, in `ij.ImagePlus`. §7 of that document already
knows the bound and rescues `Save As > Tiff...` from it with a second column
(*"cheaper than widening the scan to every call between two ij1 classes"*), but the rescue
is per-family and there is none for `macro-running`. `Paste`'s cell is empty, so nothing in
the reference could have contradicted the verdict. `docs/wayfinder/empty-cells.tsv:14`'s
discharge names **both** arms of that fork for this very row, so two committed assets
disagree about `Edit > Paste` and it took transcribing the row to make them meet.
`tests/test_clipboard.py::test_the_macro_fork_verdict_for_paste_is_contradicted_by_the_source`
pins the disagreement so that whichever side moves first is a finding.

**#527 moved neither side and is the evidence the pin was waiting for.** That test's own
reading was that correcting the verdict *"means widening `macro_fork`'s scan, which moves
its verdict counts and is a different ticket"*; building the row needed no widening, and
what it adds is that the fork is now live **in this port** — `ij1/image_plus.py` holds an
`IJ.is_macro()` whose two arms `ij1/clipboard.py` still does not, so the asset's claim about
`Clipboard.java` and the port's behaviour have come apart in the same direction the
document predicted. The third committed asset, `clipboard-fidelity.tsv`'s `asserts` column
for `paste`, said *"with the internal clipboard set the paste is a floating ROI the
snapshot does not read"*, which is the same mistake in a third place, and #527 corrected it
in `tools/clipboard_fidelity.py` because it is a claim about the recorded run rather than
about the source.

WHAT EACH ROW ASSERTS, AND IT IS #211'S COLUMN RATHER THAN THIS FILE'S OPINION
=============================================================================
`docs/wayfinder/clipboard-fidelity.tsv`'s `asserts` column was written by #211 for exactly
this ticket, one sentence per argument, and `tests/test_clipboard.py` reads it rather than
restating it. The two that need saying here:

* **`scopy` asserts the published image and never the `sysclip` term**, because that term's
  *before* side is the operator's desktop. That is #188's `the after-value` discharge
  (`docs/wayfinder/sampled-cells.tsv`), and the digests are corroborated: #156 derived
  `3cbc0a77` (specimen a) and `ef51ed10` (specimen b) from source *before* either was
  measured, and `tools/outside_jvm.py:86-88` holds the table. The test re-derives both
  through this module.
* **`showsys`'s committed cell is not an assertion target in either half** — its input is
  the desktop — so the test sets its own clipboard and drives all three arms.

NOT TRANSCRIBED, and each because the thing named is absent rather than skipped:

* ~~**`showSystemClipboard`'s text arm** (`:134-141`).~~ **BUILT IN B34-3**: opens a
  600x300 `editor.open_editor()` titled `"Clipboard"` with the clipboard text and clears
  the status bar (`Clipboard.java:138-141`).
* ~~**`ImagePlus.paste`**, above.~~ **BUILT WHOLE AT
  [#642](https://github.com/aseeber/PyFiji/issues/642)**; what is left is one refusal a
  statement further down, in `Roi.start_paste`, and it names the canvas rather than the
  paste. See the correction above.
* **`Recorder.recordCall`** at `:59-64`, `:90-91` and `:108-109` — PyFiji has no macro
  recorder.
* **The `spaste` alias**, and it is ij1's own dead end rather than PyFiji's: `:24-25`
  rewrites `paste` to `spaste` when alt is down, and **no arm of the ladder tests
  `spaste`** (`:27-38` tests six args and that is not one), so alt+Paste falls off the end
  of `run` and does nothing at all. Alt+Copy's `scopy` rewrite (`:22-23`) does have an arm.
  `IJ.alt_key_down()` is false for every PyFiji gesture, so neither rewrite fires here; the
  asymmetry is transcribed in `run`, so the day PyFiji has real modifiers it inherits ij1's
  behaviour rather than a tidied version of it.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import image_plus, roi as roi_module
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

#: The system clipboard, as `ui/` supplies it — `None` until something installs one, which
#: is `image_plus.show_listener`'s arrangement and for the same reason: `ij1/` names no Qt
#: class (`ADR 0002`), and the *application* is what owns a resource outside the process.
#:
#: ij1 has no such seam because `Toolkit.getDefaultToolkit().getSystemClipboard()` (`:99`)
#: is a JDK call it can make from anywhere. `setup()` below is that line, and the seam is
#: what it resolves to.
#:
#: THE PROTOCOL, which is two required methods (plus optional `publish_text`) and is
#: `Transferable` turned the right way up:
#:
#:   * ``publish(rgb)`` — take a `(h, w)` array of packed `0xAARRGGBB` `uint32` **by value**
#:     and put it on the OS clipboard. By value is the eagerness ruling: `QMimeData.
#:     setImageData` copies, so every later reader gets the image the row copied.
#:   * ``publish_text(text)`` (optional) — put a string on the OS clipboard. When
#:     `system_clipboard` is unset or omits `publish_text`, `copy_text`/`paste_text` use
#:     `_text_clipboard`.
#:   * ``contents()`` — one of `("image", rgb)`, `("image", None)`, `("text", str)` or
#:     `None`, which is exactly the shape `:117-143` branches on. `("image", None)` is the
#:     flavour-offered-but-would-not-decode state that keeps `:121-124` reachable — #211
#:     measured that a `QMimeData` really can be in it, so the branch is transcribed and
#:     asserted rather than refused.
#:
#: **The tests install a fake and never touch the operator's clipboard**, which is #156's
#: refusal of a harness that writes it, kept.
system_clipboard = None

#: In-process text clipboard backing `String.copy` / `String.paste` / `String.copyResults`
#: when no `system_clipboard` provider (or one without `publish_text`) is installed.
_text_clipboard: str | None = None


def copy_text(text: str) -> None:
    """Put `text` on the text clipboard (and `system_clipboard.publish_text` if present)."""
    global _text_clipboard
    s = "" if text is None else str(text)
    _text_clipboard = s
    if system_clipboard is not None and hasattr(system_clipboard, "publish_text"):
        system_clipboard.publish_text(s)


def paste_text() -> str:
    """Read text from `system_clipboard` if available, else `_text_clipboard`."""
    if system_clipboard is not None:
        contents = system_clipboard.contents()
        if contents is not None:
            if contents[0] == "text":
                return "" if contents[1] is None else str(contents[1])
            return str(contents[0])
    return "" if _text_clipboard is None else _text_clipboard


def setup():
    """Clipboard.setup, Clipboard.java:97-100 — resolve the system clipboard, once.

        if (clipboard==null)
            clipboard = Toolkit.getDefaultToolkit().getSystemClipboard();

    Returns the seam, or refuses by name. ij1's memoising `if` has no counterpart: the
    thing being memoised there is a JDK lookup and here it is an object `ui/` already holds,
    so caching it in a second global would only add a way for the two to disagree after a
    test swapped one.

    **This is a `PlugIn`'s helper and not `PlugInFilter.setup`**, which
    `docs/agents/measuring.md:1737` records as one of six classes where the two names
    collide — `executer.is_filter` duck-types on `hasattr(plugin, "setup")`, so a `setup`
    on the `Clipboard` *class* would send its rows through `PlugInFilterRunner`. That is why
    this is a module function and `Clipboard` below has no method of the name.
    """
    if system_clipboard is None:                               # :98
        raise NotTranscribed(
            "PyFiji has no system clipboard installed: ij1 takes one from "
            "Toolkit.getDefaultToolkit().getSystemClipboard() (Clipboard.java:99) and "
            "clipboard.system_clipboard is the seam ui/ fills in, the same arrangement "
            "image_plus.show_listener has")
    return system_clipboard                                    # :99


def transfer_data(imp):
    """Clipboard.getTransferData, Clipboard.java:157-173 — the bytes a reader receives.

    Returns a `(h, w)` `uint32` array of packed `0xAARRGGBB`, or `None`.

    **Called once, at copy time, and that is the whole of #211's divergence.** In ij1 this
    is the `Transferable`'s own method and runs on every read, so the crop is taken against
    whatever ROI the image carries *then* and the render dies with the `ImagePlus`
    (`render-once` and `roi-at-copy` in `clipboard_fidelity.DIVERGENCES`). PyFiji calls it
    from `copy_to_system` and publishes the result.

    `:160`'s `gImp!=null?gImp:WindowManager.getCurrentImage()` is the caller's choice here:
    both ij1 overloads reach this with one or the other already decided, so the argument is
    the disjunction rather than a field plus a fallback.

    THE CROP TEST IS NOT `roi!=null`
    ================================
    `:164-167` skips the crop for a **line** ROI and for an area ROI whose bounds are the
    whole image — the second is a real saving in ij1 (no `Duplicator` run) and here it is
    the difference between publishing the plane and publishing a copy of it. Both are
    transcribed because the *overlay* test below runs on whichever image comes out.

    THE FLATTEN ARM IS TAKEN ON BOTH SPECIMENS AND CHANGES NOTHING, WHICH IS MEASURED
    =================================================================================
    `:169-171` flattens when the (possibly cropped) image has a visible, non-temporary
    overlay, and the natural reading — *the reference's overlay is at 4,4,8,8, the crop is
    at 32,32, so there is no overlay left and the arm is skipped* — is **wrong**.
    `Overlay.crop` returns an `Overlay` that is *empty*, not null (`Overlay.java:226-234`,
    `create()` then add only what intersects), `ImagePlus.setOverlay` stores whatever it is
    handed (`:3379-3385`), and `:169`'s test is `getOverlay()!=null`. So ij1 flattens both
    specimens with nothing to draw. PyFiji's `Duplicator.crop` reproduces that exactly —
    `overlay_mod.crop_rect` returns a list and `set_overlay` stores the empty one.

    **What the arm then produces is the plain crop rendered to RGB, and that is measured
    rather than argued.** `flatten` paints `getImage()` into a `width x height`
    `TYPE_INT_ARGB` buffer and then paints the canvas over it (`ImagePlus.java:3231-3238`);
    with an empty overlay and no ROI on the copy there is nothing in the second paint, and
    #156 reproduced `ef51ed10` — `System Clipboard`'s committed `img.px` on **both** arms —
    bit for bit from a model with no flatten in it (`tools/outside_jvm.py:86-88`). A digest
    that agrees with a committed cell is a stronger statement about this arm than any
    reading of `ic2.paint` would be, so the empty case is *derived* here and not refused.

    A **non-empty** overlay is refused, and that is where Java2D really is required:
    `ic2.paint` strokes every overlay ROI, which is `docs/wayfinder/canvas-pixels.md`'s
    whole subject. Neither specimen reaches it.

    `tempOverlay()` (`:170`) is the flag `Overlay` sets for the show-all/ROI-manager
    overlay; PyFiji's `ImagePlus` has no such flag, so the conjunct is named here rather
    than stored — `duplicator._is_virtual`'s treatment.
    """
    if imp is None:                                            # :161-162
        return None
    roi = imp.roi                                              # :163
    # `:164`'s test is `isLine()` — `type>=LINE && type<=ANGLE` (`Roi.java:2311-2313`) —
    # and **not** `isLineOrPoint()`, which `roi.py` does have. The difference is `POINT`: a
    # point selection reaches the crop and a line does not. Spelled here rather than added
    # to `Roi` because `isLine` has this one caller in PyFiji and a second predicate one
    # constant away from an existing one is how the two get confused at a later call site.
    if roi is not None and not (roi_module.LINE <= roi.type <= roi_module.ANGLE):   # :164
        x, y, w, h = roi.bounds_rect()                         # :165
        if not (x == 0 and y == 0                              # :166-167
                and w == imp.width and h == imp.height):
            imp = imp.crop()
    overlay = imp.overlay is not None and not imp.get_hide_overlay()   # :169
    # `:170-171`. ~~`PyFiji has no ImagePlus.flatten`~~ — it has one since
    # [#526](https://github.com/aseeber/PyFiji/issues/526), so the arm is the statement ij1
    # wrote and no longer a refusal. What that ticket's measurement moved here is the
    # *reason* this line can be one line: a selection whose rasterisation Java2D blends
    # raises inside `flatten` with this module naming nothing, which is the same bargain
    # `Image ▸ Overlay ▸ Flatten` took. The EMPTY-overlay reading below is unchanged and
    # is still what both effect-reference specimens record.
    if overlay and len(imp.overlay) > 0:                       # :170-171
        imp = imp.flatten()
    return _as_rgb(imp)                                        # :172


def _as_rgb(imp):
    """`imp.getImage()` (`:172`) rendered the way `showSystemClipboard` then reads it.

    Not ij1's method — it is the join of two of them, and the join is where the type is
    decided. `getImage()` hands back an AWT `Image` carrying the *drawn* appearance
    (`image_plus.display_image`: the display range and the LUT already applied, one byte per
    pixel for every non-RGB type), and the only thing that ever reads a published image back
    is `:126-133`, which paints it into a `TYPE_INT_RGB` `BufferedImage`. So the bytes on
    the wire are RGB whatever the source was, and `File > New > System Clipboard` records
    `img.bd=24` and `img.lut=direct` on a 16-bit specimen for that reason.

    Packing is `color_processor`'s convention, alpha re-imposed: a `TYPE_INT_RGB` raster has
    no alpha and `stackDigest` reads the `int[]`, so the top byte is `0xFF` on both sides.
    """
    from pyfiji.ij1.image_plus import DIRECT_COLOR_MODEL

    display = imp.display_image()
    if display.color_model is DIRECT_COLOR_MODEL:
        return np.asarray(display.pixels, dtype=np.uint32) | np.uint32(0xFF000000)
    lut = imp.lut.palette
    idx = np.asarray(display.pixels, dtype=np.int64)
    r = lut[idx, 0].astype(np.uint32)
    g = lut[idx, 1].astype(np.uint32)
    b = lut[idx, 2].astype(np.uint32)
    return np.uint32(0xFF000000) | (r << 16) | (g << 8) | b


def copy_to_system(imp=None):
    """Clipboard.copyToSystem, both overloads — `:42-49` and `:102-110`, which are one here.

        static copyToSystem(ImagePlus imp)   cplugin.gImp = imp;   setContents(cplugin, null)
        void   copyToSystem()                this.gImp = current;  setContents(this,   null)

    #211 counted these two as *one decision counted twice*: they differ only in where the
    image comes from, so the default argument is the difference and there is one body.

    **Every `Throwable` is swallowed** (`:48`, `:107`), and that is transcribed rather than
    improved: a clipboard the platform will not hand over leaves ij1 silent, and a PyFiji
    that raised there would make `Edit > Copy to System` the one row in the class that can
    fail loudly. `NotTranscribed` is *not* caught — PyFiji's own shortfall is never filed as
    ij1's silence, which is `executer.Executer.run`'s re-raise rule applied one level down.

    `Recorder.recordCall` (`:108-109`) is not transcribed; see the module docstring.
    """
    global _text_clipboard
    if imp is None:                                            # :103
        imp = WindowManager.current_image
    board = setup()                                            # :104
    rgb = transfer_data(imp)                                   # rendered once — #211
    try:                                                       # :105-107
        board.publish(rgb)                                     # :106
        _text_clipboard = None
    except NotTranscribed:
        raise
    except Exception:                                          # `catch (Throwable t) {}`
        pass


#: `Clipboard.java:122`'s sentence, quoted so a rewording upstream is a finding rather than
#: a silent drift. `tools/clipboard_fidelity.ERROR_MESSAGE` holds the same string for the
#: same reason and `tests/test_clipboard.py` asserts the two agree — two spellings of one
#: sentence is how they drift.
UNCONVERTIBLE = "Unable to convert image on system clipboard"

#: `:143`'s, the other error. No tool holds this one, so this is its only home.
NO_IMAGE_ON_CLIPBOARD = "Unable to find an image on the system clipboard"


def show_system_clipboard():
    """Clipboard.showSystemClipboard, Clipboard.java:112-147 — read the OS clipboard.

    Four outcomes over three flavour states, and only the text one is refused:

      * an image that decodes -> a new 16x16-or-whatever RGB window titled `Clipboard`
        (`:126-133`);
      * the image flavour offered and `null` back -> `IJ.error(UNCONVERTIBLE)` (`:121-124`);
      * text -> `Editor`, which PyFiji has not got (`:134-141`) — refused by name;
      * neither flavour -> `IJ.error(NO_IMAGE_ON_CLIPBOARD)` (`:142-143`).

    The second is the one that looks unreachable and is not. In ij1 it is *usually* reached
    by the program's own doing — `getTransferData` renders lazily and returns null once the
    `ImagePlus` behind it has been flushed, which is `no-self-null` in
    `clipboard_fidelity.DIVERGENCES` and the route eagerness closes. #211 measured the other
    route and it stays open: a `QMimeData` can offer `application/x-qt-image` and hand back
    a `QByteArray`, and any application can leave the clipboard in that state.

    `IJ.isMacintosh()`'s `Tools.fixNewLines` (`:136-137`) is inside the refused arm and is
    not transcribed twice over.

    NOT TRANSCRIBED: `IJ.handleException` (`:144-146`). ij1 catches every `Throwable` around
    the whole body and logs it; PyFiji has no exception reporter and swallowing here would
    hide the text arm's own refusal, which is the one thing a reader of this row needs to
    see. `IJ.error` already records and logs, so the two error arms lose nothing.
    """
    board = setup()                                            # :113
    IJ.show_status("Opening system clipboard...")              # :114
    contents = board.contents()                                # :116
    flavour = None if contents is None else contents[0]
    if flavour == "image":                                     # :119
        rgb = contents[1]                                      # :120
        if rgb is None:                                        # :121-125
            IJ.error(UNCONVERTIBLE)
            IJ.show_status("")
            return
        # `:126-133` — width, height, a TYPE_INT_RGB BufferedImage, drawImage, then a new
        # ImagePlus shown. The draw is what makes the result RGB whatever was published;
        # `_as_rgb` has already packed it that way, so `bi` and `img` are one array here.
        rgb = np.asarray(rgb, dtype=np.uint32) | np.uint32(0xFF000000)
        imp = ImagePlus.from_array("Clipboard", rgb, image_type=COLOR_RGB)   # :133
        WindowManager.check_for_duplicate_name = True          # :132
        imp.show()
        return
    if flavour == "text":                                      # :134-141
        from pyfiji.ij1 import editor

        text = "" if contents[1] is None else str(contents[1])
        # `IJ.isMacintosh()` (`:136-137`) omitted per ADR 0001 (Windows pinned).
        ed = editor.open_editor()                              # :138
        ed.set_size(600, 300)                                  # :139
        ed.create("Clipboard", text)                           # :140
        IJ.show_status("")                                     # :141
        return
    IJ.error(NO_IMAGE_ON_CLIPBOARD)                            # :142-143


def show_internal_clipboard():
    """Clipboard.showInternalClipboard, Clipboard.java:175-193 — the `clip` slot, shown.

    `File > New > Internal Clipboard`, and the reference's cell for it is the fullest of the
    six: eighteen keys on both specimens, and `img.px` equal to the `clip` digest the
    precondition left. That equality is the assertion — the window shows the clipboard's
    own pixels and nothing re-renders them.

    `ip.duplicate()` (`:179`) is a copy, so a later `Cut` cannot move the shown window's
    pixels; here it is `np.array(..., copy=True)` through `from_array`, since a `Plane`'s
    array would otherwise be shared with the clipboard's.

    THE CLEAR-OUTSIDE ARM
    =====================
    `:182-188` handles a clipboard whose ROI is an area but **not** a rectangle: it clones
    the ROI to the origin, runs `Edit > Clear Outside` through `IJ.run(imp2, "Clear Outside", None)`,
    and deletes it again, so a non-rectangular copy shows with its surround cleared to the
    background colour.

    It is not reached by either specimen — the precondition's selection is a rectangle — and
    that is the same shape as `transfer_data`'s flatten: a transcribed arm no cell exercises,
    named rather than dropped.

    `deleteRoi()` is called at `:181` **and** at `:187`; the second is inside the arm and is
    what leaves the shown window with `img.roi=none` either way.
    """
    board = image_plus.get_clipboard()                         # :176
    if board is None:                                          # :191-192
        IJ.error("The internal clipboard is empty.")
        return
    ip = board.processor()                                     # :178
    imp2 = ImagePlus.from_array(                               # :179
        "Clipboard", np.array(ip.pixels, copy=True), image_type=ip.image_type,
        luts=None if ip.palette is None else [image_plus.Lut(ip.palette)])
    if ip.dmin is not None and ip.dmax is not None:
        imp2.set_display_range(ip.dmin, ip.dmax)
    roi = board.roi                                            # :180
    imp2.delete_roi()                                          # :181
    if roi is not None and roi.is_area() and roi.type != roi_module.RECTANGLE:   # :182
        roi = roi.clone()                                      # :183
        roi.set_location(0, 0)                                 # :184
        imp2.set_roi(roi)                                      # :185
        IJ.run(imp2, "Clear Outside", None)                    # :186
        imp2.delete_roi()                                      # :187
    WindowManager.check_for_duplicate_name = True              # :189
    imp2.show()                                                # :190


class Clipboard:
    """`ij.plugin.Clipboard`, the `PlugIn` — `Clipboard.java:16-39`.

    No `setup` method: see `setup()` above on why that name would send these rows through
    `PlugInFilterRunner`.
    """

    def run(self, arg):
        """Clipboard.run, Clipboard.java:20-39 — the alt rewrite, then the ladder.

        **The rewrite and the ladder disagree, in ij1, about `spaste`.** `:21-26` maps
        `copy`->`scopy` and `paste`->`spaste` when alt is down; `:27-38` has arms for
        `copy`, `paste`, `cut`, `scopy`, `showsys` and `show` — six, and `spaste` is not one
        of them. So alt+Copy copies to the system clipboard and alt+Paste does **nothing**,
        falling off the end of the ladder in silence. Transcribed as written, including the
        dead end; `IJ.alt_key_down()` is false for every PyFiji gesture
        (`ij.IJ.alt_key_down`), so neither rewrite fires today and the arm below that would
        catch `spaste` is the terminal raise.

        **`paste` is an arm as of [#527](https://github.com/aseeber/PyFiji/issues/527)** and
        was named in the terminal raise before it, which was `commands.py`'s rule — *an
        argument with no branch raises rather than pretending*. This ladder now answers
        **all six** of ij1's arms, and the only string that still reaches the terminal raise
        is `spaste` — which reaches no arm in ij1 either, so what is left here is ij1's own
        dead end rather than PyFiji's gap.
        """
        if IJ.alt_key_down():                                  # :21
            if arg == "copy":                                  # :22-23
                arg = "scopy"
            elif arg == "paste":                               # :24-25
                arg = "spaste"                                 # and the ladder has no arm
        if arg == "copy":                                      # :27-28
            self.copy(False)
        elif arg == "paste":                                   # :29-30
            self.paste()
        elif arg == "cut":                                     # :31-32
            self.copy(True)
        elif arg == "scopy":                                   # :33-34
            copy_to_system()
        elif arg == "showsys":                                 # :35-36
            show_system_clipboard()
        elif arg == "show":                                    # :37-38
            show_internal_clipboard()
        else:
            raise NotTranscribed(
                f"ij.plugin.Clipboard has no built arm for {arg!r}. ij1's ladder "
                f"(Clipboard.java:27-38) tests six arguments and PyFiji builds all six "
                f"since #527. 'spaste' is ij1's own dead end -- :24-25 writes it and no "
                f"arm reads it -- and it is the only string that reaches this line")

    @staticmethod
    def paste():
        """Clipboard.paste(), Clipboard.java:83-95 — **three arms and none of them an error.**

            if (ImagePlus.getClipboard()==null)
                showSystemClipboard();
            else {
                ImagePlus imp = WindowManager.getCurrentImage();
                if (imp!=null) { imp.paste(); ... }
                else showInternalClipboard();
            }

        Both fallbacks are rows of this same class, which is why this method is four lines
        and not a guard: an empty internal clipboard sends `Edit > Paste` to
        `File > New > System Clipboard` (`:85`) and a full one with **no image open** sends
        it to `File > New > Internal Clipboard` (`:93`). So the row never says *"nothing to
        paste"* — it opens a window instead, and which window depends on which of the two
        clipboards is the one that is empty.

        `:90-91`'s `Recorder.recordCall("imp.paste();")` is not transcribed; PyFiji has no
        macro recorder (`ImagePlus.copy`'s closing note is the same absence).

        `imp.paste()` at `:89` is where the fork lives — see the module docstring and
        `ImagePlus.paste`. The reference reached `:89` on both specimens: its precondition
        leaves a 16x16 clipboard and `s.tif` in front (`command_effects.js:2232`), so
        neither fallback fires and both committed cells grade the third arm.
        """
        if image_plus.get_clipboard() is None:                 # :84
            show_system_clipboard()                            # :85
        else:
            imp = WindowManager.current_image                  # :87
            if imp is not None:                                # :88
                imp.paste()                                    # :89
                # `:90-91` — `Recorder.recordCall`. See the docstring.
            else:
                show_internal_clipboard()                      # :93

    @staticmethod
    def copy(cut):
        """Clipboard.copy(boolean), Clipboard.java:51-65 — the current image, or a notice.

        Two rows, `Edit > Copy` and `Edit > Cut`, and the only difference reaching
        `ImagePlus.copy` is the flag. `imp.changes = true` at `:56` is ij1's and is **not**
        what `ImagePlus.copy` does — the cut's own `Undo.setup` is there, but the dirty flag
        is set by the caller, which is why a cut driven through `ImagePlus.cut()` directly
        leaves `changes` alone and one driven through this row does not.

        `IJ.noImage()` (`:58`) rather than a refusal: no image open is ij1's answer to both
        rows and it is a dialog, not a shortfall.

        `Recorder.recordCall` (`:59-64`) is not transcribed.
        """
        imp = WindowManager.current_image                      # :52
        if imp is not None:                                    # :53
            imp.copy(cut)                                      # :54
            if cut:                                            # :55-56
                imp.changes = True
        else:
            IJ.no_image()                                      # :58


#: All six rows, `label -> argument`. The four `Edit` labels come from
#: `Menus.java:142-145` (`menus.py:3225-3229`) and `Internal Clipboard` from `IJ_Props.txt`'s
#: `new04`. `System Clipboard` is `new05`, whose props value is `"System Clipboard[V]"` — the
#: `[V]` is the accelerator and `Menus` strips it, so the command-table key has no bracket.
#:
#: **`Paste` joined this table in [#527](https://github.com/aseeber/PyFiji/issues/527)** and
#: is the last of the six; `MENU_GAPS` below is now empty, which is the shape this module was
#: always going to end at and is why that name is kept rather than deleted.
MENU_ROWS = {
    "Copy": "copy",                                            # Ctrl+C
    "Cut": "cut",                                              # Ctrl+X
    "Paste": "paste",                                          # Ctrl+V
    "Copy to System": "scopy",
    "Internal Clipboard": "show",
    "System Clipboard": "showsys",                             # Ctrl+Shift+V
}

MENU_COMMAND = Clipboard

#: All six of `MENU_ROWS`, which is `executer.ROW_DECLARATIONS`' `BUILT_LABELS` paragraph.
#:
#: Equal to `MENU_ROWS` for `gel_analyzer.BUILT_LABELS`' reason, and since #527 trivially so:
#: `MENU_GAPS` is empty, so this tuple has nothing to exclude and no row to exclude it for.
#:
#: **Two of the six carry a refusal inside them and are still built**, which is that same
#: declaration's second rule — *what puts a label here is that the click the reference
#: recorded completes*.
#:
#: `System Clipboard` needs one word of care, because the reference's two halves recorded
#: **different arms**: launch a's clipboard held text and launch b's held an image left by
#: launch a's `Copy to System`. #211 and ADR 0014's clipboard addendum both rule that cell
#: unassertable in either half — its input is the desktop — so the recorded click is not the
#: test here and the ruling is the ticket's: the image arms are the row's purpose and they
#: run, the text arm names the editor. Refusing the whole row would have withdrawn the arm
#: #211 spent a ticket ruling on.
#:
#: `Paste` is the second and it is the cleaner case, because the arm that refuses is one ij1
#: `if` away from the arm that runs and the reference says which it took. `ImagePlus.paste`'s
#: `:2970` fork sends a macro-driven row to `copyBits` and a clicked one to a floating
#: selection; `command-effects.tsv:95` was driven through `IJ.run` and so is the first.
#: Under `executer.do_command` — the click — this row **used to raise**, which that fork made
#: *reachable* rather than vestigial. As of [#642](https://github.com/aseeber/PyFiji/issues/642)
#: it starts a floating paste exactly as ij1 does, on an image with no window, and the arm
#: that still raises is one class down and a different claim: `Roi.start_paste` on a **shown**
#: image, naming `ImageCanvas.java:221`. So this entry's reason for being the *cleaner case*
#: survives and what it is cleaner about has changed — the `if` that separated a running arm
#: from a refusing one now separates two running arms, and the refusal has moved to a test on
#: the window.
BUILT_LABELS = ("Copy", "Cut", "Paste", "Copy to System", "Internal Clipboard",
                "System Clipboard")

#: **Empty since [#527](https://github.com/aseeber/PyFiji/issues/527)**, and kept rather than
#: deleted: `executer.ROW_DECLARATIONS` reads the name off every command module, and an
#: absent table and an empty one say different things to a reader — the first that nobody has
#: asked, the second that somebody asked and the answer is none. `Paste` was the only entry;
#: its sentence named `a floating paste selection`, which
#: [#642](https://github.com/aseeber/PyFiji/issues/642) built. What is left of that mechanism
#: is one refusal in `Roi.start_paste`, on an image that has a **window**, naming
#: `ImageCanvas.java:221`'s `roi.updatePaste()` — so this table would still be empty even if
#: the rule were *a row refuses somewhere below it*, and it is empty for the stronger reason
#: that a click on an unshown image pastes.
MENU_GAPS = {}
