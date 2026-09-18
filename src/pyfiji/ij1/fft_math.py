"""TRANSCRIPTION — ij/plugin/FFTMath.java, whole.

`Process ▸ FFT ▸ FD Math...`, one of the two rows of
[#352](https://github.com/aseeber/PyFiji/issues/352). Findings:
`docs/wayfinder/fft-invariant-rows.md`.

THE MEASURED CLICK NEVER TAKES THE INVERSE TRANSFORM, AND THAT IS THE MACRO FORK
================================================================================

`command-effects.tsv:322` records this row as `OK` on both specimens, with **identical**
observations: a 16×16 32-bit window called `Result`, `img.dmin=1`, `img.dmax=1`,
`img.px=8a0d2bb0`, one property. Reading the class against that cell answers four questions
at once.

**Why both specimens agree.** `showDialog:34-40` strikes out every open image that is not
square with a power-of-two width. Specimen a has two windows — the harness's blank 16×16
`second` and the 64×64 specimen `s.tif` — and both survive; specimen b's `s.tif` is 96×64
and does not. So the choice list is two entries on one arm and one on the other, and
`index1`/`index2` are statics that start at **0**. Index 0 is `second` either way, so the
two arms compute the same thing from the same pixels. The tier is `invariant` because of a
filter, not because the row ignores its input.

**Why the result is a power spectrum and not a correlation.** `doInverse` is a static
initialised `true` (`:18`) and the dialog's fifth widget is `addCheckbox("Do inverse
transform", doInverse)`. Under `Macro.getOptions()` every `getNextBoolean` answers **false**
unless the keyword is in the options string (`GenericDialog.java:1347-1350`), and the
reference's arm passes an empty one — `docs/wayfinder/the-macro-fork.md`. So the click takes
`:144-150`, not `:136-143`: no inverse transform, no quadrant swap, and the window shows
`getPowerSpectrum().convertToFloat()` with the `FHT` itself hung on the image as a property.

**Why every pixel is 1.0.** `second` is blank, so its transform is zero, so the conjugate
product is zero, so the power spectrum is zero — and `FHT.getPowerSpectrum`'s log scaling
degenerates into a floor of 1 rather than 0 (`ij1/fht.py`'s header has the arithmetic). A
digest of 1024 zero bytes is `5f70bf18`; the cell says `8a0d2bb0`, which is 256 big-endian
`1.0f`. The one measured number this row produces is therefore a test of
`Float.MIN_VALUE`'s sign and of the `r<0` guard, and of nothing else about the transform.

**Why the property count is 1 and its digest is that of `FHT=null`.** `:149` puts the `FHT`
**object** into the image's property map, and the harness reads properties back with
`java.util.Properties.getProperty`, which returns null for a non-String value
(`command_effects.js:1763-1773`). So the cell's `1:cfb33168` is the digest of the five
characters `FHT=` plus `null` plus a newline — recomputed in
`tests/test_fft_invariant_rows.py` §5 rather than asserted as a magic number.

THE IMAGE THE DIALOG CHOOSES TWICE, AND THE COPY THAT IS NOT WHERE IT LOOKS
===========================================================================

Both choices default to index 0, so `imp1 is imp2` on the measured click, and `doMath`'s
second branch is written for exactly that (`:92-99`): `h2` stays null when `imp2==imp1`, and
`:113-114` then builds it from `h1.duplicate()` — **after** `:110` has transformed `h1`. So
the second operand is a copy of the *transformed* first one and the transform runs once, not
twice. A transcription that read `:97`'s `if (imp2!=imp1)` as an optimisation and built two
FHTs would transform a blank image twice and get the same answer, which is why the shape is
written down here rather than trusted to the cell.

WHAT `divide` GETS THAT THE OTHER TWO DO NOT
============================================

The *Operation:* choice is `Correlate`, `Convolve`, `Deconvolve` (`:14`) against
`CONJUGATE_MULTIPLY`, `MULTIPLY`, `DIVIDE` (`:13`) — so the menu names the space-domain
operation and the constant names the frequency-domain one. `operation` starts at
`CONJUGATE_MULTIPLY`, so the measured click correlates. All three arms are built; the
asymmetry between `FHT.multiply` and `FHT.divide` is `ij1/fht.py`'s subject.
"""
from __future__ import annotations

from pyfiji.ij1 import (calibration, fht, generic_dialog, image_processor, image_plus,
                        window_manager)
from pyfiji.ij1.ij import IJ, URL2

#: `:13` — the three frequency-domain operations, in the order the *Operation:* choice
#: offers them.
CONJUGATE_MULTIPLY = 0
MULTIPLY = 1
DIVIDE = 2

#: `:14`, the choice's own labels. **The menu says what happens in the space domain and the
#: constants say what happens in the frequency domain**, which is why `Correlate` is
#: `CONJUGATE_MULTIPLY` and not a fourth operation.
OPS = ("Correlate", "Convolve", "Deconvolve")

#: `:15-19` — five statics that outlive a click. `INDEX1` and `INDEX2` are why both arms of
#: the reference chose the same image (see the header); `TITLE` is rewritten by
#: `show_dialog` when a window already claims it, so a second click makes `Result-1`.
INDEX1 = 0
INDEX2 = 0
OPERATION = CONJUGATE_MULTIPLY
DO_INVERSE = True
TITLE = "Result"


def reset():
    """Not ij1's — the five statics above, restored.

    `fft.reset`'s contract and its precedent (`animator.reset`): a test that drives this row
    leaves `INDEX1`, `TITLE` and `DO_INVERSE` where the dialog put them, and the next test
    would inherit a class that correlates a different pair of images into a differently named
    window. Nothing in another module is reset from here.
    """
    global INDEX1, INDEX2, OPERATION, DO_INVERSE, TITLE
    INDEX1 = INDEX2 = 0
    OPERATION = CONJUGATE_MULTIPLY
    DO_INVERSE = True
    TITLE = "Result"


class FFTMath:
    """`ij.plugin.FFTMath`, FFTMath.java:11-163. A `PlugIn`; `run(arg)` is the menu entry."""

    def __init__(self):
        #: `:20` — filled by `show_dialog` and read by `run`.
        self.imp1 = None
        self.imp2 = None

    def run(self, arg):
        """`run(String)`, :22-25 — the whole class in two lines.

            if (showDialog())
                doMath(imp1, imp2);
        """
        if self.show_dialog():                                   # :23
            self.do_math(self.imp1, self.imp2)                   # :24

    def show_dialog(self) -> bool:
        """`showDialog`, :27-79 — the power-of-two filter, then five widgets.

        **The filter is the reason this row is invariant across the reference's two
        specimens**; the header says so and this is where it happens. `wList[i] = 0` marks an
        image out (`:36-37`), `wList2`/`titles` are the survivors (`:45-56`), and the two
        indices are clamped into the *surviving* list rather than the open one — so an index
        that pointed at a rejected image silently becomes 0.

        `IJ.error("FFT Math", ...)` at `:42` fires when nothing survives; with a title it
        aborts the macro, which is `ij.py`'s `error` and #351's reading of it.

        The read-back order is `index1`, `operation`, `index2`, `title`, `doInverse`
        (`:71-75`), which is **not** the order the widgets were added — the *Operation:*
        choice sits between the two image choices on screen (`:62-64`) and `GenericDialog`
        hands choices back in add-order, so the two happen to agree. They agree by
        construction and not by coincidence, and `tests/test_fft_invariant_rows.py` §5 pins
        the add-order against the read-order for that reason.
        """
        global INDEX1, INDEX2, OPERATION, DO_INVERSE, TITLE

        w_list = window_manager.WindowManager.get_id_list()      # :28
        if w_list is None:                                       # :29-32
            IJ.no_image()
            return False
        w_list = list(w_list)
        n_good_images = 0                                        # :33
        for i in range(len(w_list)):                             # :34-40
            imp = window_manager.WindowManager.get_image(w_list[i])
            if imp is None or imp.width != imp.height or not fht.is_power_of_2(imp.width):
                w_list[i] = 0                                    # :37
            else:
                n_good_images += 1                               # :39
        if n_good_images == 0:                                   # :41-44
            IJ.error("FFT Math",
                     "Images must be a power of 2 size (256x256, 512x512, etc.)")
            return False
        w_list2 = []                                             # :45
        titles = []                                              # :46
        for image_id in w_list:                                  # :47-56
            if image_id == 0:                                    # :48
                continue
            w_list2.append(image_id)                             # :49
            imp = window_manager.WindowManager.get_image(image_id)   # :50
            titles.append(imp.title if imp is not None else "")   # :51-54
        if INDEX1 >= len(w_list2):                               # :57
            INDEX1 = 0
        if INDEX2 >= len(w_list2):                               # :58
            INDEX2 = 0
        if window_manager.WindowManager.get_image_by_title(TITLE) is not None:   # :59-60
            TITLE = window_manager.WindowManager.get_unique_name(TITLE)
        gd = generic_dialog.GenericDialog("FFT Math")            # :61
        gd.add_choice("Image1: ", titles, titles[INDEX1])         # :62
        gd.add_choice("Operation:", list(OPS), OPS[OPERATION])    # :63
        gd.add_choice("Image2: ", titles, titles[INDEX2])         # :64
        gd.add_string_field("Result:", TITLE)                     # :65
        gd.add_checkbox("Do inverse transform", DO_INVERSE)       # :66
        gd.add_help(URL2 + "/docs/menus/process.html#fft-math")   # :67
        gd.show_dialog()                                          # :68
        if gd.was_canceled:                                       # :69-70
            return False
        INDEX1 = gd.get_next_choice_index()                       # :71
        OPERATION = gd.get_next_choice_index()                    # :72
        INDEX2 = gd.get_next_choice_index()                       # :73
        TITLE = gd.get_next_string()                              # :74
        DO_INVERSE = gd.get_next_boolean()                        # :75
        self.imp1 = window_manager.WindowManager.get_image(w_list2[INDEX1])   # :76
        self.imp2 = window_manager.WindowManager.get_image(w_list2[INDEX2])   # :77
        return True                                               # :78

    def do_math(self, imp1, imp2) -> None:
        """`doMath(ImagePlus,ImagePlus)`, :81-161 — transform, combine, show.

        **Two guards that look like one.** `:100` rejects an image whose *FHT* is not a
        square power of two and `:104` rejects a pair of different widths, and the second is
        reachable only from the scripted entry point: the dialog's own filter has already
        made every choosable image square-and-power-of-two, so two choices of different width
        are two different powers of two. Both are transcribed; neither fires on a click.

        **The `"FHT"` property is the frequency-domain door.** `:84` and `:92` look for an FHT
        already hanging on the image — which is what `:149` below hangs there, and what
        `FFT.doForwardTransform` hangs on a `FFT of ...` window. So *this row's own output*
        can be fed back into it, and the second pass then skips the forward transform
        entirely. Nothing measured reaches that, because the reference clicks each row once
        from a fixed state.

        `IJ.showStatus` is called seven times and is the row's only progress reporting.
        """
        fht1 = imp1.get_property("FHT")                           # :84
        if fht1 is not None:                                      # :85-86
            h1 = fht.FHT(fht1.plane if isinstance(fht1, fht.FHT) else fht1)
        else:                                                     # :87-91
            IJ.show_status("Converting to float")
            h1 = fht.FHT(imp1.processor())
        h2 = None                                                 # :82
        fht2 = imp2.get_property("FHT")                           # :92
        if fht2 is not None:                                      # :93-94
            h2 = fht.FHT(fht2.plane if isinstance(fht2, fht.FHT) else fht2)
        else:                                                     # :95-99
            if imp2 is not imp1:                                  # :97
                h2 = fht.FHT(imp2.processor())                    # :98
        if not h1.power_of_2_size():                              # :100-103
            IJ.error("FFT Math",
                     "Images must be a power of 2 size (256x256, 512x512, etc.)")
            return
        if imp1.width != imp2.width:                              # :104-107
            IJ.error("FFT Math", "Images must be the same size")
            return
        if fht1 is None:                                          # :108-111
            IJ.show_status("Transform image1")
            h1.transform()                                        # :110
        if fht2 is None:                                          # :112-119
            if h2 is None:                                        # :113
                h2 = fht.FHT(h1.duplicate())                      # :114
            else:                                                 # :115-118
                IJ.show_status("Transform image2")
                h2.transform()                                    # :117
        result = None                                             # :120
        if OPERATION == CONJUGATE_MULTIPLY:                       # :122-125
            IJ.show_status("Complex conjugate multiply")
            result = h1.conjugate_multiply(h2)
        elif OPERATION == MULTIPLY:                               # :126-129
            IJ.show_status("Fourier domain multiply")
            result = h1.multiply(h2)
        elif OPERATION == DIVIDE:                                 # :130-133
            IJ.show_status("Fourier domain divide")
            result = h1.divide(h2)
        if DO_INVERSE:                                            # :136-143
            IJ.show_status("Inverse transform")
            result.inverse_transform()                            # :138
            IJ.show_status("Swap quadrants")
            result.swap_quadrants()                               # :140
            IJ.show_status("Display image")
            result.reset_min_and_max()                            # :142
            imp3 = image_plus.ImagePlus.from_array(TITLE, result.plane.pixels)   # :143
        else:                                                     # :144-150
            IJ.show_status("Power spectrum")
            ps = result.get_power_spectrum()                      # :146
            imp3 = image_plus.ImagePlus.from_array(               # :147
                TITLE, image_processor.convert_to_float(ps).pixels)
            result.quadrant_swap_needed = True                    # :148
            imp3.set_property("FHT", result)                      # :149
        cal1 = imp1.calibration                                   # :151
        cal2 = imp2.calibration                                   # :152
        cal3 = cal1 if cal1.scaled() else cal2                    # :153
        if cal1.scaled() and cal2.scaled() and not cal1.equals(cal2):   # :154-155
            cal3 = None                                           # :155
        imp3.set_calibration(cal3)                                # :156
        # `:157` — `cal3 = imp3.getCalibration()`, which **rebuilds** a default when the
        # line above stored a null (`ImagePlus.java:2736-2737`). PyFiji's callers read
        # `imp.calibration` as an attribute and `image_plus` has no `getCalibration`, so the
        # rebuild is spelled here; `set_calibration`'s own docstring is where the pair is
        # documented from the other side.
        if imp3.calibration is None:                              # :157
            imp3.calibration = calibration.Calibration(bit_depth=imp3.bit_depth())
        imp3.calibration.disable_density_calibration()            # :158
        imp3.show()                                               # :159
        IJ.show_progress(1.0)                                     # :160


#: `IJ_Props.txt:318` `fft08` — one label, one class, no argument. The submenu's other nine
#: entries are `fft01`-`fft04` and `fft09` (`ij.plugin.FFT`, `fft.MENU_ROWS` and
#: `fft.MENU_GAPS`), `fft05` the separator, `fft07` (`fft_custom_filter.MENU_ROWS`, the other
#: half of #352), `fft06` (`ij.plugin.filter.FFTFilter`,
#: [#414](https://github.com/aseeber/PyFiji/issues/414)) and `fft10`
#: (`ij.plugin.CircularRoiMaker`, [#355](https://github.com/aseeber/PyFiji/issues/355)).
MENU_ROWS = {"FD Math...": ""}
MENU_COMMAND = FFTMath
