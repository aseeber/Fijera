"""TRANSCRIPTION — ij/plugin/filter/FFTCustomFilter.java, whole.

`Process ▸ FFT ▸ Custom Filter...`, the other row of
[#352](https://github.com/aseeber/PyFiji/issues/352). Findings:
`docs/wayfinder/fft-invariant-rows.md`.

THE MEASURED CLICK STOPS IN `setup`, ON A GUARD THAT COMPARES TWO WINDOWS
=========================================================================

`command-effects.tsv:321` is `THREW` on both specimens with one log line —
*"FFT: The filter cannot be the same as the image being filtered."* — and
`threw=java.lang.RuntimeException: Macro canceled`. Every term of that is decided before a
pixel is read, in `getFilter` (`:133-170`):

    filterIndex is a static initialised to 1 (:16)
    titles comes from WindowManager.getIDList(), in window order
    the macro arm answers every getNextChoiceIndex with the choice's own default

The harness opens `second` and then the specimen, and makes the specimen frontmost, so the
id list is `[second, s.tif]` and index **1 is the image being filtered**. `filterImp==imp`
at `:158` is therefore true on the first click of a fresh session, and
`IJ.error("FFT", ...)` with a title aborts the macro (`ij.py`'s `error`, #351). The row's
whole measured behaviour is a static that defaults to the front window.

**Both specimens agree for the same reason and not by luck.** Nothing in the guard reads a
pixel, a bit depth or a size, so the 8-bit 64×64×17 and the 16-bit 96×64×16 arms cannot
differ — which is what makes the row `invariant` where its neighbour `Bandpass Filter...`,
one entry up the same submenu, is `specimen-dependent`.

**And the dialog is not the same dialog on the two arms**, which the cell cannot show
because neither arm gets past the guard: `:148-149` adds a *Process entire stack* checkbox
only when `stackSize>1`, and both specimens are stacks, so both arms drew two widgets. A
single-image click draws one. `:155-156` reads the checkbox back under the same condition,
so the read-back order is stack-dependent as well — one of the few dialogs in the tree whose
widget count depends on the image.

WHAT RUNS WHEN THE GUARD PASSES, AND THE ONE ARM THAT DOES NOT
===============================================================

`run(ip)` is five calls: pad-and-mirror to a square of at least 1.5× the longest side,
forward transform, multiply by the filter with the quadrants swapped into place, inverse
transform, crop back and insert. All of it is built except the 24-bit arm, which is
`ColorProcessor.getBrightness`/`setBrightness` — a pair `ij1/color_processor.py` does not
have — and which is refused by name rather than guessed at. That is `animator`'s
arrangement, stated in `executer.is_built`'s terms: a label is built when a click runs, and
a shape PyFiji cannot show is a refusal inside a built row rather than an unbuilt one.

TWO DEAD LOCALS AND TWO FIELDS THAT ARE ALWAYS ZERO
===================================================

`customFilter`'s `int size = fht.getWidth();` (`:119`) is assigned and never read, and
`doInverseTransform`'s `ImageProcessor ip2 = fht;` (`:68`) is overwritten two lines later
without being read. Both are omitted here and both are cited, because a reader diffing the
two files will look for them.

`originalWidth` and `originalHeight` (`:22-23`) are **declared and never assigned**, so
`newFHT:105-106` copies 0 into the FHT's own `originalWidth`/`originalHeight`. That is not
harmless bookkeeping: `FFT.unpad` reads an image's `Original width` property to undo a pad,
and an FHT carrying 0 tells it there was none. It costs this row nothing — nothing here
reads the fields back — and it is written down because the same two names are live on
`ij.plugin.FFT`'s own path.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import (contrast_enhancer, fft_filter, fht, generic_dialog,
                        image_processor, plugin_filter, shortfall, window_manager)
from pyfiji.ij1.image_plus import COLOR_RGB
from pyfiji.ij1.ij import IJ, URL2

#: **The base class and not a subclass** — `fft.NotTranscribed`'s ruling and its reason:
#: `tests/test_refusal_hierarchy.py` keeps a closed list of the modules that narrow the
#: sentence, and what refuses here is a pair of methods on another class.
NotTranscribed = shortfall.NotTranscribed

#: `:16` — `filterIndex`, a static initialised to **1**, which is why the measured click
#: picks the front window as its own filter. `:20` — `processStack`, false.
FILTER_INDEX = 1
PROCESS_STACK = False


def reset():
    """Not ij1's — the two statics above, restored. `fft.reset`'s contract."""
    global FILTER_INDEX, PROCESS_STACK
    FILTER_INDEX = 1
    PROCESS_STACK = False


#: The one absence on this row, phrased as the mechanism rather than as this class
#: (`gel_analyzer.NOT_TRANSCRIBED`'s contract). Not a `MENU_GAPS` value: the label is built
#: and this refuses on an image shape, which is `animator._hyperstack_fog`'s position.
NOT_TRANSCRIBED = {
    "rgb": (
        "ColorProcessor.getBrightness and ColorProcessor.setBrightness, the pair ij1 "
        "filters an RGB image through -- newFHT:100 transforms the brightness plane alone "
        "and doInverseTransform:77 writes the filtered brightness back into a saved copy of "
        "the colour image (ColorProcessor.java's HSB round trip). ij1/color_processor.py has "
        "neither, and inventing one would decide the colour model's brightness definition "
        "from this row rather than from the class that owns it"),
}


def _refuse(key: str):
    """One raiser, so the class door and the row door say the same sentence."""
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[key]} yet")


class FFTCustomFilter:
    """`ij.plugin.filter.FFTCustomFilter`, FFTCustomFilter.java:13-181. A `PlugInFilter`."""

    def __init__(self):
        self.imp = None                                          # :15
        self.slice = 0                                           # :17
        self.stack_size = 1                                      # :18
        self.filter = None                                       # :19
        self.padded = False                                      # :21
        #: `:22-23` — declared, never assigned. See the header.
        self.original_width = 0
        self.original_height = 0
        #: `:24` — the rectangle `newFHT` writes and `doInverseTransform` crops with. An
        #: instance field in ij1 too, so the two methods share it rather than passing it.
        self.rect = (0, 0, 0, 0)

    def setup(self, arg, imp) -> int:
        """`setup(String,ImagePlus)`, :26-41 — **the dialog is inside `setup`, not
        `showDialog`**.

        This is a plain `PlugInFilter`, not an `ExtendedPlugInFilter`, so there is no
        `showDialog(imp, cmd, pfr)` for `PlugInFilterRunner` to call — and the class needs an
        answer from the user before it can say which image types it handles, because
        `processStack` decides whether `DOES_STACKS` is in the flags (`:40`). So the dialog
        runs in `setup` and the flags are computed from its answer. `Binary.setup` has the
        opposite shape and `docs/wayfinder/binary-rows.md` §2 is where that contrast is drawn.

        The `getProperty("FHT")` guard at `:36` is the mirror image of `FFTMath.doMath`'s:
        that one *wants* a frequency-domain image and this one refuses it.
        """
        self.imp = imp                                           # :27
        if imp is None:                                          # :28-31
            IJ.no_image()
            return plugin_filter.DONE
        self.stack_size = imp.stack_size()                       # :32
        self.filter = self.get_filter()                          # :33
        if self.filter is None:                                  # :34-35
            return plugin_filter.DONE
        if imp.get_property("FHT") is not None:                  # :36-38
            IJ.error("FFT Custom Filter", "Spatial domain (non-FFT) image required")
            return plugin_filter.DONE
        return (plugin_filter.DOES_ALL + plugin_filter.DOES_STACKS   # :40
                if PROCESS_STACK else plugin_filter.DOES_ALL)

    def get_filter(self):
        """`getFilter`, :133-170 — three refusals and a coercion.

        `wList.length<2` (`:135`) is the first: a filter is another *open image*, so one
        window can never be filtered. Then `filterImp==imp` (`:158`) — identity, not title —
        and `filterImp.getStackSize()>1` (`:162`). The measured cell is the second.

        **`filterIndex` is clamped against `titles.length` and not against the count of
        *valid* filters** (`:144-145`), so closing a window between two clicks silently moves
        which image is the filter rather than refusing.

        The coercion at `:167-168` is the one line that decides what `custom_filter` below
        does: a filter that is not 32-bit becomes an 8-bit **scaled** conversion, so its own
        display range is what maps to 0..255 and the filter's effect depends on a window
        setting rather than on its pixels alone.
        """
        global FILTER_INDEX, PROCESS_STACK

        w_list = window_manager.WindowManager.get_id_list()      # :134
        if w_list is None or len(w_list) < 2:                    # :135-138
            IJ.error("FFT", "A filter (as an open image) is required.")
            return None
        titles = []                                              # :139-143
        for image_id in w_list:
            imp = window_manager.WindowManager.get_image(image_id)
            titles.append(imp.title if imp is not None else "")
        if FILTER_INDEX < 0 or FILTER_INDEX >= len(titles):      # :144-145
            FILTER_INDEX = 1
        gd = generic_dialog.GenericDialog("FFT Filter")          # :146
        gd.add_choice("Filter:", titles, titles[FILTER_INDEX])    # :147
        if self.stack_size > 1:                                  # :148-149
            gd.add_checkbox("Process entire stack", PROCESS_STACK)
        gd.add_help(URL2 + "/docs/menus/process.html#fft-filter")  # :150
        gd.show_dialog()                                          # :151
        if gd.was_canceled:                                       # :152-153
            return None
        FILTER_INDEX = gd.get_next_choice_index()                 # :154
        if self.stack_size > 1:                                   # :155-156
            PROCESS_STACK = gd.get_next_boolean()
        filter_imp = window_manager.WindowManager.get_image(w_list[FILTER_INDEX])   # :157
        if filter_imp is self.imp:                                # :158-161
            IJ.error("FFT", "The filter cannot be the same as the image being filtered.")
            return None
        if filter_imp.stack_size() > 1:                           # :162-165
            IJ.error("FFT", "The filter cannot be a stack.")
            return None
        plane = filter_imp.processor()                            # :166
        if plane is not None and plane.bit_depth != 32:           # :167-168
            plane = image_processor.convert_to_byte(plane, True)
        return plane                                              # :169

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, :43-60 — the five steps, in order.

        `ip.resetMinAndMax()` at `:52` is the processor's in ij1 and the *image's* here: ADR
        0007 put the display range on the `ImagePlus`, so the reset lands one object over.
        `image_calculator._apply_range` is the precedent and its docstring is the argument.

        `IJ.recording()`/`Recorder.recordCall` (`:58-59`) are omitted, which is `ij1/fft.py`'s
        standing ruling for this family: PyFiji has no macro recorder and a call that records
        into nothing would be a line claiming a channel.
        """
        self.slice += 1                                          # :44
        fht_obj = self.new_fht(plane)                             # :45
        if self.slice == 1:                                       # :46-47
            self.filter = self.resize_filter(self.filter, fht_obj.width)
        fht_obj.transform()                                       # :48
        self.custom_filter(fht_obj)                               # :49
        result = self.do_inverse_transform(fht_obj, plane)         # :50
        if self.slice == 1:                                        # :51-52
            self.imp.reset_min_and_max()
        if self.slice == self.stack_size:                          # :53-56
            contrast_enhancer.ContrastEnhancer().stretch_histogram(self.imp, 0.0)
            self.imp.repaint_window()                              # :55, updateAndDraw
        IJ.show_progress(1.0)                                      # :57
        return result

    def do_inverse_transform(self, fht_obj, plane):
        """`doInverseTransform`, :62-84 — back to the space domain and back into the image.

        The crop rectangle is the one `new_fht` stored, so the mirrored border is thrown away
        and what is inserted is the original footprint.

        **`fht.originalBitDepth>0 ? ... : imp.getBitDepth()`** (`:71`) is a conditional whose
        two arms always agree here, because `newFHT:107` sets the field from that same image
        one call earlier. It is not dead: the field is public and `ij.plugin.FFT` sets it from
        a different image on its own path.

        `convertToByte(true)` and `convertToShort(true)` scale by the processor's range, and
        `:67`'s `resetMinAndMax` is what makes that range the filtered plane's own.
        """
        self._show_status("Inverse transform")                     # :63
        fht_obj.inverse_transform()                                # :64
        # `:65-66` — ij1's own commented-out `if (fht.quadrantSwapNeeded) fht.swapQuadrants();`
        fht_obj.reset_min_and_max()                                # :67
        # `:68` — `ImageProcessor ip2 = fht;`, overwritten at `:70` without being read.
        ip2 = image_processor.crop(fht_obj.plane, self.rect)       # :69-70
        bit_depth = (fht_obj.original_bit_depth if fht_obj.original_bit_depth > 0
                     else self.imp.bit_depth())                      # :71
        if bit_depth == 8:                                         # :73
            ip2 = image_processor.convert_to_byte(ip2, True)
        elif bit_depth == 16:                                      # :74
            ip2 = image_processor.convert_to_short(ip2, True)
        elif bit_depth == 24:                                      # :75-80
            self._show_status("Setting brightness")
            _refuse("rgb")
        # `:81` — `case 32: break;`, a float image keeps the filtered floats as they are.
        return image_processor.insert(plane, ip2, 0, 0)            # :83

    def new_fht(self, plane):
        """`newFHT`, :86-109 — the padded, mirrored square the transform runs on.

            int size = 2;
            while (size<1.5*maxN) size *= 2;

        **1.5×, not 1×**, so a 64×64 image transforms at 128×128 and a 100×100 one at 256×256
        — the mirrored border is at least a quarter of the longest side on each side, which is
        what keeps the filter's ringing out of the cropped result. The comparison is against a
        `double`, so `maxN` exactly 2/3 of a power of two still doubles.

        `Math.round((size-width)/2.0)` is `floor(x+0.5)` in Java and is written that way here:
        Python's `round` is banker's rounding and would place an odd difference half a pixel
        the other way.

        `fht.originalWidth = originalWidth` copies a field nobody assigned; see the header.
        """
        width = plane.width                                        # :88
        height = plane.height                                      # :89
        max_n = max(width, height)                                 # :90
        size = 2                                                   # :91
        while size < 1.5 * max_n:                                  # :92
            size *= 2
        self.rect = (int(math.floor((size - width) / 2.0 + 0.5)),   # :93
                     int(math.floor((size - height) / 2.0 + 0.5)),  # :94
                     width, height)                                # :95-96
        fft_filter_obj = fft_filter.FFTFilter()                    # :97
        if plane.image_type == COLOR_RGB:                          # :98-102
            self._show_status("Extracting brightness")
            _refuse("rgb")
        tiled = fft_filter_obj.tile_mirror(plane, size, size,      # :104
                                           self.rect[0], self.rect[1])
        fht_obj = fht.FHT(tiled)
        fht_obj.original_width = self.original_width               # :105
        fht_obj.original_height = self.original_height             # :106
        fht_obj.original_bit_depth = self.imp.bit_depth()            # :107
        return fht_obj                                             # :108

    def _show_status(self, msg: str) -> None:
        """`showStatus`, :111-116 — the slice counter wins over the message on a stack."""
        if self.stack_size > 1:                                    # :112-113
            IJ.show_status(f"FFT: {self.slice}/{self.stack_size}")
        else:                                                      # :114-115
            IJ.show_status(msg)

    def custom_filter(self, fht_obj) -> None:
        """`customFilter`, :118-131 — the multiply, between two swaps of the **filter**.

            fht.swapQuadrants(filter);
            for (i) fhtPixels[i] = isFloat ? fhtPixels[i]*filter.getf(i)
                                           : (float)(fhtPixels[i]*(filter.get(i)/255.0));
            fht.swapQuadrants(filter);

        **Both swaps are on the filter and not on the transform**, which is easy to misread
        as a swap-do-unswap around the data. The transform's origin sits at the corners and a
        filter image is drawn with its centre in the middle, so the first swap moves the
        filter into the transform's coordinates; the second puts the caller's own image back
        the way it was found, because `swapQuadrants` mutates and `filter` is a processor the
        caller may still be holding.

        The byte arm divides by `255.0` in **double** and narrows once
        (`float * double -> double`, then `(float)`), so a filter value of 128 is
        `128/255.0` and not `0.5f`.

        `int size = fht.getWidth();` at `:119` is assigned and never read; omitted.
        """
        self._show_status("Filtering")                             # :120
        fht_obj.swap_quadrants(self.filter)                        # :121
        fht_pixels = fht_obj.pixels                                # :122
        is_float = self.filter.bit_depth == 32                     # :123
        flat = self.filter.pixels.ravel()
        if is_float:                                               # :125-126
            fht_pixels *= flat
        else:                                                      # :127-128
            from pyfiji.ij1 import float_processor
            fht_pixels[:] = float_processor.java_float(
                fht_pixels.astype("float64") * (flat.astype("float64") / 255.0))
        fht_obj.swap_quadrants(self.filter)                        # :130

    def resize_filter(self, ip, max_n: int):
        """`resizeFilter`, :172-179 — a no-op when the filter is already square at `maxN`.

        `ip.resize(maxN, maxN)` uses the processor's `interpolationMethod`, whose default is
        `NONE` (`ImageProcessor.java`'s field initialiser) — so a filter smaller than the
        transform is *replicated*, not interpolated, unless something else in the session has
        set a method. `image_processor.resize`'s `method` parameter carries that default.
        """
        width = ip.width                                           # :173
        height = ip.height                                         # :174
        if width == max_n and height == max_n:                     # :175-176
            return ip
        self._show_status(f"Scaling filter to {max_n}x{max_n}")     # :177
        return image_processor.resize(ip, max_n, max_n)            # :178


#: `IJ_Props.txt:317` `fft07` — one label, one class, no argument.
MENU_ROWS = {"Custom Filter...": ""}
MENU_COMMAND = FFTCustomFilter
