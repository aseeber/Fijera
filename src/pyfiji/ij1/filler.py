"""TRANSCRIPTION — ij/plugin/filter/Filler.java, and five rows across two submenus.

    Edit > Clear          clear    ip.fill() with the background colour     :79-91
    Edit > Clear Outside  outside  ip.fillOutside(roi)                      :210-219
    Edit > Fill           fill     ip.fill() with the foreground colour     :97-110
    Edit > Draw           draw     roi.drawPixels(ip)                       :116-121
    Analyze > Label       label    a refusal, and then a label              :123-149

[#426](https://github.com/aseeber/PyFiji/issues/426). Two hundred and thirty-three lines of
ij1 whose javadoc is one sentence — *"This plugin implements ImageJ's Fill, Clear, Clear
Outside and Draw commands"* — and which names four rows where the menus draw five.

THE FIRST ROWS IN THIS PORT WHOSE ANSWER IS AN OUTLINE
======================================================

Every `ij.plugin.filter` class built before this one transformed every pixel of a rectangle:
`Filters` ([#427](https://github.com/aseeber/PyFiji/issues/427)) is six calls to four
`ImageProcessor` doors and `Shadows` ([#433](https://github.com/aseeber/PyFiji/issues/433))
is nine convolutions. **`Draw` is the first row that asks *which pixels*** — and the answer
is a stepped walk, a dot rasteriser with two arms that disagree, and a polygon filler whose
float half had been a named absence since #107.

`Filler.java` names **seventeen distinct `ImageProcessor` methods** and PyFiji had five of
them. So the ten new doors are where the work was — `image_processor`'s `draw_line`,
`draw_rect`, `draw_polygon`, `draw_polyline`, `draw_points`, `draw_dot`, `fill_polygon`,
`fill_outside`, `roi_mask` and `global_foreground_value`, plus `roi.draw_pixels` over five
selection families and the float arm of `polygon_filler` — and this file is the part that
says which door each row takes and almost nothing else.

The seventeenth is `drawString`, and [#636](https://github.com/aseeber/PyFiji/issues/636) /
this completion round transcribe all remaining `Filler` arms (`_clear`'s `TextRoi`
measurement, `_fill`'s macro/foreground fallback, `_label`, `_draw_particle_labels`,
and `_draw_label` / `draw_label`) on top of `image_processor.get_string_width`,
`image_processor.draw_string`, `results_table`, `toolbar`, and `fonts`.

WHAT `setup` DECIDES, WHICH IS FOUR THINGS AND ONE OF THEM IS A REFUSAL
=======================================================================

**1. `DONE` on a point selection, for two of the five rows.** `clear` (`:32-35`) and `fill`
(`:49-52`) each answer a `POINT` with `IJ.error(..., "Area selection required")` and stop;
`draw`, `label` and `outside` do not, so the same selection is refused by two rows and
drawn on by a third. The `setup` group of `docs/wayfinder/filler-reference.tsv` is where
those thirty rows are graded, and the refusal's own text is the `note` cell.

**2. `SUPPORTS_MASKING`, on three of the five.** `clear` with an area selection, `fill` and
the terminal `else` get `baseCapabilities+SUPPORTS_MASKING` = **1119**; `clear` with a line
or text selection, `draw`, `label` and `outside` get `baseCapabilities` = **1055**. So
`Edit > Clear` returns two different flag words depending on the selection it was clicked
with, which no other row in this port does.

**3. `ROI_REQUIRED`, and it is the runner's job rather than this class's.** Every arm
returns it, and `label` *subtracts* it (`:43-44`) when a particle range is set. Nothing here
tests the roi for null — which is why driving `run` without the runner in front of it throws,
and `filler-reference.tsv` has one declared `THREW` row that is exactly that.

**4. A text selection at an angle, which is `DONE` before anything else** (`:24-28`).
~~*"the angle the arm forks on is not carried at all. `setup` refuses there by name."*~~ —
**built by [#636](https://github.com/aseeber/PyFiji/issues/636)**, and the refusal had been
wrong about its own premise. PyFiji has no `TextRoi` class, so `subtype` is the field that
says a decoded selection was one; but `Roi.angle` has existed since
[#378](https://github.com/aseeber/PyFiji/issues/378) and `roi_decoder` **kept** it as of
#636, so `getAngle()!=0.0` is a question this port can answer. The arm itself is `IJ.error`
with a keyboard hint and `return DONE` — no drawing at all — so it is transcribed rather
than refused, and the unrotated case falls through to the refusal that was always below it.

WHY `Analyze > Label` IS A REFUSAL AND NOT A DRAWING
====================================================

`label`'s first statement is `if (!IJ.isMacro()) { IJ.error("Label", ...); return; }`
(`:124-127`). **`IJ.isMacro()` is false on a click**, in ij1 and here: `macroRunning` is set
around `IJ.run` (`IJ.java:324-327`, `executer.run`) and a menu click goes through
`Executer.run` directly, which sets nothing. So every one of the eight `label` rows of the
reference leaves the pixels alone and carries the same sentence in its `note` cell, and
PyFiji reproduces the row by reproducing the refusal.

That makes `Analyze > Label` the only one of these five whose menu row never reaches a
pixel — and it is *built* rather than refused by PyFiji, because what a click does is
exactly what ij1's click does. The macro arms (`_draw_particle_labels` and
`draw_label`, `:151-204`) are now also transcribed via `image_processor.get_string_width`,
`image_processor.draw_string`, `fonts.java_font_metrics`, and `results_table`
(`X_CENTROID`, `Y_CENTROID`).

WHAT THE REFERENCE MEASURED
===========================

`docs/wayfinder/filler-reference.tsv` is ij1 1.54p answering for itself under `jjs` with no
Fiji running, built by `tools/filler_reference.js` and diffed cell for cell by
`tools/filler_survey.py --compare`. Findings in `docs/wayfinder/filler-rows.md`.
"""
from __future__ import annotations

from pyfiji.ij1 import (
    fonts,
    image_processor,
    plugin_filter,
    roi as roi_module,
    roi_decoder,
    text_roi,
    toolbar,
)

#: `Filler.java:30` — `int baseCapabilities = DOES_ALL+ROI_REQUIRED`, which is **1055**.
#:
#: Written as ij1's sum rather than as the number, for `filters.Filters`' reason: the number
#: is meaningful only beside the 1119 three of these arms add `SUPPORTS_MASKING` to, and
#: beside `Filters`' 93, which subtracts `DOES_8C` where this subtracts nothing. An
#: indexed-colour image reaches every one of these five rows and is refused by none of them.
BASE_CAPABILITIES = plugin_filter.DOES_ALL + plugin_filter.ROI_REQUIRED

#: `Filler.java:33` and `:50` — the same two-word message under two different titles, which
#: is what makes it two refusals rather than one. `IJ.error(title, msg)` puts the title in
#: the dialog and aborts a macro on it (`IJ.java:850-851`), so the pair is observable.
POINT_REFUSAL = "Area selection required"

#: `Filler.java:212`, and it is `IJ.error(String)` — the **one-argument** form, so ij1 titles
#: it `"ImageJ"` rather than `"Clear Outside"` (`IJ.java:823-829`, `:836`). The other four
#: refusals in this class pass a title. Transcribed as the asymmetry it is: a user sees three
#: dialogs headed `Clear`, `Fill` and `Label` and one headed `ImageJ`.
OUTSIDE_LINE_REFUSAL = '"Clear Outside" does not work with line selections.'

#: `Filler.java:125-126`, the sentence every clicked `Analyze > Label` produces. **The
#: newline is ij1's and is inside the string**, splitting `Analyze>` from `Set Measurements`
#: — so the dialog shows two lines and any cell carrying this message carries the break.
#: `tools/filler_reference.js` replaces it with a space on the way into the table, which is
#: `cell()`'s rule for every column, and `LABEL_REFUSAL_CELL` below is that spelling.
LABEL_REFUSAL = ('To label a selection, enable "Add to overlay" in Analyze>\n'
                 "Set Measurements and press 'm' (Analyze>Measure).")

#: `LABEL_REFUSAL` with its newline flattened, which is the form the reference's `note`
#: column holds. Derived rather than typed a second time, because two spellings of one
#: sentence is how the two drift apart.
LABEL_REFUSAL_CELL = LABEL_REFUSAL.replace("\n", " ")

#: `Filler.java:129` — the second `label` refusal, and it is unreachable from a click
#: because the first one returns before it. Measured by nothing and transcribed for the
#: reason `filters.get_sd` is: the arm exists and a caller that reached it should get ij1's
#: answer rather than silence.
LABEL_COUNTER_REFUSAL = "Measurement counter is zero"


class Filler:
    """`Filler implements PlugInFilter, Measurements`, with six fields (`:11-16`).

    `arg`, `roi`, `imp` and `isTextRoi` are set by `setup`; `sliceCount` and `mask` are
    **written by nothing**. `sliceCount` (`:14`) has no reader and no writer anywhere in the
    class, and `mask` (`:15`) is written only by `makeMask` (`:221-231`), which nothing in
    ij1 calls — a public method left behind by whatever used to call it. Both are
    transcribed as the dead fields they are rather than dropped, because a reader checking
    this file against the Java needs the count to match.

    `Measurements` is an interface of constants and this class reads none of them; it is on
    the `implements` list beside `PlugInFilter` and contributes nothing. `ij1/measurements.py`
    already names this class as one of the several that inherit `AREA` and never use it.
    """

    def __init__(self):
        self.arg = ""                                        # :11
        self.roi = None                                      # :12
        self.imp = None                                      # :13
        self.slice_count = 0                                 # :14, no reader, no writer
        self.mask = None                                     # :15, written only by makeMask
        self.is_text_roi = False                             # :16

    def setup(self, arg: str, imp) -> int:
        """`setup(String, ImagePlus)`, Filler.java:18-54 — **five arms and three refusals.**

            this.arg = arg; this.imp = imp;
            if (imp!=null) roi = imp.getRoi();
            isTextRoi = roi!=null && (roi instanceof TextRoi);
            if (isTextRoi && (arg.equals("draw")||arg.equals("fill"))
                    && ((TextRoi)roi).getAngle()!=0.0) { IJ.error(...); return DONE; }
            IJ.register(Filler.class);
            int baseCapabilities = DOES_ALL+ROI_REQUIRED;
            if (arg.equals("clear")) { ... }
            else if (arg.equals("draw")) return IJ.setupDialog(imp, baseCapabilities);
            else if (arg.equals("label")) { ... }
            else if (arg.equals("outside")) return IJ.setupDialog(imp, baseCapabilities);
            else if (roi!=null && roi.getType()==Roi.POINT && arg.equals("fill")) { ... }
            else return IJ.setupDialog(imp, baseCapabilities+SUPPORTS_MASKING);

        **`fill` has no arm of its own.** It falls through every `else if` to the terminal
        `else` at `:52-53`, and the only thing that catches it on the way is the point test
        at `:49` — which is written as `roi!=null && roi.getType()==POINT && arg.equals("fill")`
        and therefore catches *any* argument that reached that far with a point selection,
        `notanarg` included, while naming `fill` in its own condition. `tools/macro_fork.py`
        reads that terminal `else` as moving five rows; the `setup` group of the reference
        is where the sixth argument's answer is a cell.

        **`IJ.register` is before the chain and on every arm**, unlike `Filters`', which is
        inside one. It keeps the class off `Menus.updateImageJMenus()`'s fresh class loader;
        PyFiji has no class loader to reset, so `ij.IJ.register` records the call.

        The `roi` this stores is read by `run`, `clear`, `fill`, `draw` and `label`, and
        **never re-read from `imp`** — except at `:217`, where `clearOutside` asks
        `imp.getRoi()` again for the same selection it already has. That asymmetry is ij1's
        and is transcribed at `_clear_outside`.
        """
        from pyfiji.ij1.ij import IJ, setup_dialog

        self.arg = arg                                       # :19
        self.imp = imp                                       # :20
        if imp is not None:                                  # :21
            self.roi = imp.roi                               # :22
        # `roi instanceof TextRoi`. PyFiji's `Roi` is one class, so the question is asked of
        # `subtype` — `roi_decoder`'s field, which exists because a `TextRoi` reports type
        # `RECTANGLE` and is otherwise indistinguishable from plain geometry (`roi.py`'s own
        # note on the field).
        self.is_text_roi = (self.roi is not None                                  # :23
                            and self.roi.subtype == roi_decoder.SUBTYPE_TEXT)
        # `:24`'s third term is `((TextRoi)roi).getAngle()!=0.0`. ~~**PyFiji cannot ask
        # it**~~ — it can, and could have since
        # [#378](https://github.com/aseeber/PyFiji/issues/378) put `angle` on `Roi` for
        # `ScaleBar`'s vertical label. What made the question unanswerable in practice was
        # one layer down: `roi_decoder._text_roi` read the angle off the blob
        # (`RoiDecoder.java:477`) and dropped it, so every decoded text selection arrived
        # here reporting 0.0 whatever the file said.
        # [#636](https://github.com/aseeber/PyFiji/issues/636) kept it, and this arm is
        # ij1's own three statements rather than a refusal: an `IJ.error` and a `DONE`,
        # with no drawing in it anywhere.
        if (self.is_text_roi and arg in ("draw", "fill")                          # :24
                and self.roi.angle != 0.0):
            # `:25-26`. The hint names the **Add Selection** route, which is the one that
            # would draw rotated text — through the overlay and `TextRoi.drawText`, which
            # `text_roi.draw_text` now is. So ij1 is sending the user at a mechanism this
            # port has, which is why reproducing the message is worth more than refusing it.
            key = "command+b" if IJ.is_mac_osx() else "ctrl+b"                    # :25
            IJ.error("Draw rotated text by pressing " + key                       # :26
                     + " (Image>Overlay>Add Selection).")
            return plugin_filter.DONE                                         # :27
        IJ.register(Filler)                                                       # :29
        if arg == "clear":                                                        # :31
            if self.roi is not None and self.roi.type == roi_module.POINT:        # :32
                IJ.error("Clear", POINT_REFUSAL)                                  # :33
                return plugin_filter.DONE                                         # :34
            if self.is_text_roi or self._is_line_selection():                     # :36
                return BASE_CAPABILITIES                                          # :37
            return setup_dialog(imp, BASE_CAPABILITIES                            # :39
                                + plugin_filter.SUPPORTS_MASKING)
        if arg == "draw":                                                         # :40
            return setup_dialog(imp, BASE_CAPABILITIES)                           # :41
        if arg == "label":                                                        # :42
            from pyfiji.ij1 import analyzer

            if analyzer.first_particle < analyzer.last_particle:                  # :43
                return BASE_CAPABILITIES - plugin_filter.ROI_REQUIRED             # :44
            return BASE_CAPABILITIES                                              # :46
        if arg == "outside":                                                      # :47
            return setup_dialog(imp, BASE_CAPABILITIES)                           # :48
        if (self.roi is not None and self.roi.type == roi_module.POINT            # :49
                and arg == "fill"):
            IJ.error("Fill", POINT_REFUSAL)                                       # :50
            return plugin_filter.DONE                                             # :51
        return setup_dialog(imp, BASE_CAPABILITIES                                # :53
                            + plugin_filter.SUPPORTS_MASKING)

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, Filler.java:56-69 — six arms and no `else`.

            if (arg.equals("clear")) clear(ip);
            else if (isTextRoi && (arg.equals("draw")||arg.equals("fill"))) draw(ip);
            else if (arg.equals("fill")) fill(ip);
            else if (arg.equals("draw")) draw(ip);
            else if (arg.equals("label")) label(ip);
            else if (arg.equals("outside")) clearOutside(ip);

        **The second arm is why `draw` is tested twice.** A text selection makes `fill`
        behave as `draw` — the glyphs are stroked rather than the box filled — so the pair
        is caught before `fill`'s own arm and routed to `draw`. `Filler` is the only class
        in this port whose argument is overridden by the *selection*.

        **An argument that names none of the five returns the plane unchanged**, exactly as
        `Shadows.run` and `Filters.run` do: `:68` is the end of the method with no
        fall-through. `setup` has given it 1119 by then, so the click is enabled, runs and
        touches nothing — which the `notanarg` rows of the reference measure over all eight
        selections.

        `plugin_filter_runner`'s contract: a `Plane` in, a `Plane` out, with the roi, the
        mask and the snapshot as parameters where ij1 keeps them on the processor.
        **`mask` and `snapshot` are accepted and not read.** `SUPPORTS_MASKING` means the
        runner restores the outside of a non-rectangular selection after the filter returns
        (`PlugInFilterRunner.java:271`), and the mask each arm here needs it takes off
        `self.roi` rather than off the processor — which is ij1's arrangement too, because
        `ip.fill()` reads the mask `setRoi(Roi)` put there from the same selection.
        """
        if self.arg == "clear":                              # :57
            return self._clear(plane, roi)
        if self.is_text_roi and self.arg in ("draw", "fill"):        # :59
            return self._draw(plane)                         # :60
        if self.arg == "fill":                               # :61
            return self._fill(plane, roi)                    # :62
        if self.arg == "draw":                               # :63
            return self._draw(plane)                         # :64
        if self.arg == "label":                              # :65
            return self._label(plane)                        # :66
        if self.arg == "outside":                            # :67
            return self._clear_outside(plane)                # :68
        return plane                                         # :69, no else

    def _clear(self, plane, roi):
        """`clear(ImageProcessor)`, Filler.java:79-91 — **and one of its four arms draws on
        the wrong processor.**

            ip.setGlobalBackgroundColor();
            if (isLineSelection()) {
                if (isStraightLine() && roi.getStrokeWidth()>1)
                    ip.fillPolygon(roi.getPolygon());
                else
                    roi.drawPixels();
            } else if (roi!=null && roi instanceof TextRoi)
                ((TextRoi)roi).clear(ip);
            else
                ip.fill();
            ip.setGlobalForegroundColor();

        **`roi.drawPixels()` at `:85` is the no-argument form**, and it is deprecated
        (`Roi.java:1478-1485`): it draws on `imp.getProcessor()` rather than on the `ip` the
        runner handed this method. So `Edit > Clear` with a thin line or a polyline
        selection writes into the `ImagePlus`' own processor and the runner then writes its
        own copy back over the top — and the row leaves the image **unchanged**. That is not
        an inference: `filler-reference.tsv`'s `row`/`clear`/`line` and `row`/`clear`/`polyline`
        cells have `out_md5` equal to `in_md5`, and `row`/`clear`/`wideline` — the arm above
        it, which passes `ip` — moves pixels.

        So this arm is transcribed as *returning the plane unchanged*, which is what the
        measurement says the row does, with ij1's own call named at the line.

        The `TextRoi` arm is `TextRoi.clear(ip)` (`TextRoi.java:663-683`), which measures each
        line with `getStringWidth` (preserving `:672`'s stray semicolon so `w` ends as the
        last line's width rather than the widest), widens the roi rectangle to `w` when it is
        wider, and fills **once** rather than per glyph box.

        `ip.setGlobalForegroundColor()` at `:90` puts the fill value back for whoever draws
        next — bookkeeping a value-passing port has nothing to keep, the third such pair
        this class has.
        """
        value = image_processor.global_background_value(plane)        # :80
        if self._is_line_selection():                                 # :81
            if self._is_straight_line() and self.roi.stroke_width > 1:        # :82
                xs, ys = roi_module.line_polygon(self.roi)            # :83
                return image_processor.fill_polygon(plane, roi_module.to_int_r(xs),
                                                    roi_module.to_int_r(ys), value)
            # `:85`, `roi.drawPixels()` — the deprecated no-argument form, which draws on
            # `imp.getProcessor()` and not on this plane. Measured as a row that moves
            # nothing; see the docstring.
            return plane
        if self.roi is not None and self.is_text_roi:                 # :86
            if self.roi.text_font is None:                            # TextRoi.java:664
                return self._fill_selection(plane, roi, value)        # :665
            _, style, size = self.roi.text_font                       # :666
            style = (text_roi._STYLE_NAMES[style]
                     if isinstance(style, int) else style)
            aa = image_processor.antialiased_text(plane, size,
                                                  self.roi.anti_alias)  # :667
            w = 0                                                     # :668
            for line in text_roi.split_lines(self.roi.text or ""):    # :669-670
                w2 = image_processor.get_string_width(                # :671
                    plane, line, size, style, aa)
                # `TextRoi.java:672` has `if (w2>w);` with a stray semicolon, so
                # `w = w2` executes unconditionally and `w` ends as the last line's width.
                w = w2                                                # :672-673
            rx, ry, rw, rh = image_processor.set_roi(plane, self._rect(roi))  # :675
            if w > rw:                                                # :676
                rw = w                                                # :677
            return image_processor.fill(plane, (rx, ry, rw, rh), value)  # :678
        return self._fill_selection(plane, roi, value)                # :89

    def _fill(self, plane, roi):
        """`fill(ImageProcessor)`, Filler.java:97-110 — `@deprecated`, *"replaced by
        ImageProcessor.fill(Roi)"*, and still what the menu row calls.

            if (!IJ.isMacro() || !ip.fillValueSet())
                ip.setGlobalForegroundColor();
            if (isLineSelection()) {
                if (isStraightLine() && roi.getStrokeWidth()>1 && !(roi instanceof Arrow)) {
                    Roi roi2 = Roi.convertLineToArea(roi);
                    ip.setRoi(roi2); ip.fill(roi2.getMask()); ip.setRoi(roi);
                } else
                    roi.drawPixels(ip);
            } else
                ip.fill();

        **The guard at `:98` has two disjuncts and PyFiji lacks the same mechanism behind
        both.** `IJ.isMacro()` is false without a macro interpreter and `fillValueSet()` is
        false without one too — `fillColorSet`'s only writers are the macro functions at
        `ij/macro/Functions.java:772`, `:790` and `:816`. So the foreground colour is always
        taken, for one reason rather than two, and `image_processor.fill_value_set`'s note
        is the whole of it.

        **`drawPixels(ip)` here takes the processor**, where `clear`'s `:85` does not. Same
        class, same selection, two lines apart, and one of them draws on the image the row
        was given. That pair is the finding `docs/wayfinder/filler-rows.md` §4 is about.

        The wide-straight-line arm is `Roi.convertLineToArea` — a `RotatedRectRoi` whose
        four vertices are floats — and it is what made the float arm of `PolygonFiller` a
        built mechanism rather than a named absence (`roi.line_area_mask`).

        `!(roi instanceof Arrow)` is the third term, and PyFiji answers it off `sub_type`
        for the reason `setup`'s text test does.
        """
        from pyfiji.ij1.ij import IJ

        value = None
        if not IJ.is_macro() or not image_processor.fill_value_set(plane):    # :98
            value = image_processor.global_foreground_value(plane)            # :99
        if value is None:
            value = image_processor.foreground_value(plane)
        if self._is_line_selection():                                         # :100
            if (self._is_straight_line() and self.roi.stroke_width > 1        # :101
                    and self.roi.subtype != roi_decoder.SUBTYPE_ARROW):
                x0, y0, mask = roi_module.line_area_mask(self.roi)            # :102
                rect = (x0, y0, mask.shape[1], mask.shape[0])                 # :103
                return image_processor.fill(                                  # :104
                    plane, rect, value,
                    image_processor.set_roi_mask(plane, rect, mask))
            return roi_module.draw_pixels(plane, self.roi, value)             # :107
        return self._fill_selection(plane, roi, value)                        # :109

    def _draw(self, plane):
        """`draw(ImageProcessor)`, Filler.java:116-121 — `@deprecated`, three statements.

            ip.setGlobalForegroundColor();
            roi.drawPixels(ip);
            if (IJ.altKeyDown()) drawLabel(ip);

        **`IJ.altKeyDown()` is false for every PyFiji gesture**, which `ij.Ij.alt_key_down`
        says in as many words: `executer` builds no modifier state, so the arms that read it
        are unreachable from a click. It is transcribed rather than folded away for that
        method's own reason — the day `ui/` reports modifiers there is one place to fill in.

        The arm behind `alt_key_down()` is `_draw_label`.
        """
        from pyfiji.ij1.ij import IJ

        value = image_processor.global_foreground_value(plane)        # :117
        out = roi_module.draw_pixels(plane, self.roi, value)          # :118
        if IJ.alt_key_down():                                         # :119
            return self._draw_label(out)                              # :120
        return out

    def _label(self, plane):
        """`label(ImageProcessor)`, Filler.java:123-149 — a refusal on non-macro clicks or
        zero counter, and otherwise particle labels or ROI draw + count label.

            if (!IJ.isMacro()) { IJ.error("Label", "To label a selection, ..."); return; }
            if (Analyzer.getCounter()==0) { IJ.error("Label", "Measurement counter is zero"); return; }
            if (Analyzer.firstParticle<Analyzer.lastParticle) drawParticleLabels(ip);
            else { ip.setColor(Toolbar.getForegroundColor()); ... roi.drawPixels(ip);
                   ip.setLineWidth(1); drawLabel(ip); }

        **The first statement is the whole of what a click does.** `IJ.isMacro()` is false
        on the click path in ij1 and in PyFiji alike — see the module docstring — so all
        eight `label` rows of the reference leave the pixels alone and carry that sentence.
        The macro arms below dispatch to `_draw_particle_labels` or draw the selection at
        magnification-scaled line width and call `_draw_label`.
        """
        from pyfiji.ij1 import analyzer
        from pyfiji.ij1.ij import IJ

        if not IJ.is_macro():                                # :124
            IJ.error("Label", LABEL_REFUSAL)                 # :125-126
            return plane                                     # :127
        if analyzer.get_counter() == 0:                      # :128
            IJ.error("Label", LABEL_COUNTER_REFUSAL)         # :129
            return plane                                     # :130
        if analyzer.first_particle < analyzer.last_particle:         # :132
            return self._draw_particle_labels(plane)         # :133
        fg_val = image_processor.color_value(                # :135
            plane, toolbar.get_foreground_color())
        ic = self.imp.get_canvas() if self.imp is not None else None  # :136
        line_width = 1
        if ic is not None:                                   # :137
            mag = ic.get_magnification()                     # :138
            if mag < 1.0:                                    # :139
                line_width = int(1.0 / mag)                  # :140
        out = roi_module.draw_pixels(plane, self.roi, fg_val, line_width)     # :142, :144
        return self._draw_label(out)                         # :146

    def _draw_particle_labels(self, plane):
        """`drawParticleLabels(ImageProcessor)`, Filler.java:151-167.

        Reads the system `ResultsTable`, reports an error when `X_CENTROID` is absent, and
        draws one numbered label per particle in `firstParticle..lastParticle` via
        `draw_label(imp, plane, i + 1, (x, y, 0, 0))`.
        """
        from pyfiji.ij1 import analyzer, float_processor, results_table
        from pyfiji.ij1.ij import IJ

        rt = analyzer.get_results_table()                    # :152
        count = rt.size()                                    # :153
        first = analyzer.first_particle                      # :154
        last = analyzer.last_particle                        # :155
        if count == 0 or first >= count or last >= count:    # :156
            return plane                                     # :157
        if not rt.column_exists(results_table.ResultsTable.X_CENTROID):      # :158
            IJ.error("Label", '"Centroids" required to label particles')     # :159
            return plane                                     # :160
        for i in range(first, last + 1):                     # :161
            x = int(float_processor.java_int(                # :162
                rt.get_value_as_double(results_table.ResultsTable.X_CENTROID, i)))
            y = int(float_processor.java_int(                # :163
                rt.get_value_as_double(results_table.ResultsTable.Y_CENTROID, i)))
            plane = self.draw_label(self.imp, plane, i + 1, (x, y, 0, 0))    # :164
        return plane

    def _draw_label(self, plane):
        """`drawLabel(ImageProcessor)`, Filler.java:169-173."""
        from pyfiji.ij1 import analyzer

        count = analyzer.get_counter()                       # :170
        if count > 0 and self.roi is not None:               # :171
            return self.draw_label(self.imp, plane, count, self.roi.bounds_rect())  # :172
        return plane

    def draw_label(self, imp, plane, count, r):
        """`drawLabel(ImagePlus, ImageProcessor, int, Rectangle)`, Filler.java:175-204.

        Nine pixels of `SansSerif` scaled by canvas magnification (upgraded to 12 px when
        width and height exceed 50), a background box sized from `fonts.java_font_metrics`,
        and `image_processor.draw_string(plane, str(count), x, y, size, "PLAIN")`.
        """
        foreground = toolbar.get_foreground_color()          # :176
        background = toolbar.get_background_color()          # :177
        if foreground == background:                         # :178
            foreground = (0, 0, 0)                           # :179
            background = (255, 255, 255)                     # :180
        size = 9                                             # :182
        ic = imp.get_canvas() if imp is not None else None   # :183
        if ic is not None:                                   # :184
            mag = ic.get_magnification()                     # :185
            if mag < 1.0:                                    # :186
                size = int(size / mag)
        rx, ry, rw, rh = r
        if size == 9 and rw > 50 and rh > 50:                # :188
            size = 12                                        # :189
        label = str(count)                                   # :191
        w = image_processor.get_string_width(plane, label, size, "PLAIN")    # :192
        x = rx + int(rw / 2) - int(w / 2)                    # :195
        y = ry + int(rh / 2) + max(int(size / 2), 6)         # :196
        _, _, _, h = fonts.java_font_metrics(size, "SansSerif")              # :197-198
        bg_val = image_processor.color_value(plane, background)              # :199
        plane = image_processor.fill(
            plane, (x - 1, y - h + 2, w + 1, h - 3), bg_val)                 # :200-201
        out, _ = image_processor.draw_string(                # :202-203
            plane, label, x, y, size, "PLAIN", color=foreground)
        return out

    def _clear_outside(self, plane):
        """`clearOutside(ImageProcessor)`, Filler.java:210-219 — `synchronized`, and **three
        of its four statements are bookkeeping.**

            if (isLineSelection()) { IJ.error("\\"Clear Outside\\" does not work with line
                                              selections."); return; }
            double fgValue = ip.getForegroundValue();
            ip.setGlobalBackgroundColor();
            ip.fillOutside(imp.getRoi());
            ip.setValue(fgValue);

        The read at `:215` and the write at `:218` save and restore the processor's fill
        value around the one statement that draws, and a port that passes the value as an
        argument has nothing to save — `image_processor.foreground_value`'s note is that
        account, and this is the method it names.

        **`imp.getRoi()` and not `this.roi`** (`:217`), the only place in the class that
        re-asks. The two are the same selection on every path a runner can produce, because
        `setup` read `imp.getRoi()` into the field and nothing between them writes it; it is
        transcribed as ij1 wrote it so that a future path where they differ shows here.

        `synchronized` is on the method in ij1 and on nothing else in the class. It guards a
        field this method does not touch, which is to say it guards nothing; PyFiji's
        runner is single-threaded and `plugin_filter_runner`'s own notes already say so.

        The refusal at `:212` is the one `IJ.error(String)` in the class — the single-argument
        form, so the dialog is headed `ImageJ` where the other four are headed by their row.
        """
        from pyfiji.ij1.ij import IJ

        if self._is_line_selection():                                 # :211
            IJ.error(OUTSIDE_LINE_REFUSAL)                            # :212
            return plane                                              # :213
        # `:215`'s `getForegroundValue()` and `:218`'s `setValue(fgValue)` — read and write
        # of a field a `Plane` does not have, and the pair cancels.
        value = image_processor.global_background_value(plane)        # :216
        roi = self.imp.roi if self.imp is not None else None          # :217, imp.getRoi()
        return image_processor.fill_outside(plane, roi, value)

    def _fill_selection(self, plane, roi, value):
        """`ip.fill()` — `clear`'s `:89` and `fill`'s `:109`, which are the same statement.

        **`fill()` takes no mask, and that is the whole reason these rows declare
        `SUPPORTS_MASKING`.** `ImageProcessor.fill()` is `process(FILL, 0.0)`
        (`:1718-1720`), and `process` walks `roiX..roiX+roiWidth` with no mask anywhere in
        it — ij1's own javadoc says so: *"Fills the image or ROI bounding rectangle with the
        current fill/draw value. Use fill(Roi) or fill(ip.getMask()) to fill non-rectangular
        selections."* So `Edit > Clear` over an oval fills the oval's **bounding box**, and
        what puts the corners back is `PlugInFilterRunner` restoring the outside of the mask
        after `run` returns (`PlugInFilterRunner.java:271`).

        That is why `setup` adds `SUPPORTS_MASKING` to exactly the three arms that call
        `fill()` and to none of the three that draw — and it is measured rather than read:
        a first version of this method passed `roi_mask(...)` through and disagreed with ij1
        on twelve `clear` and `fill` rows, every one of them a non-rectangular selection.
        The mask never reaches this class, in ij1 or here.
        """
        return image_processor.fill(plane, self._rect(roi), value)

    def _rect(self, roi):
        """The rectangle `ip.fill()` fills — the roi's bounding box, or the whole plane.

        `fill()` is `process(FILL, 0.0)` over the processor's *current* roi (`:1718-1720`),
        which `PlugInFilterRunner` set from the selection and which is the whole image when
        there is none. `image_processor.fill` takes it as an argument, and `None` is the
        spelling `set_roi` already gives the whole-image case.
        """
        if roi is not None:
            return roi
        return self.roi.bounds_rect() if self.roi is not None else None

    def _is_line_selection(self):
        """`isLineSelection()`, Filler.java:71-73 — `roi!=null && roi.isLine()`.

        `Roi.isLine()` is the contiguous range `LINE..ANGLE`, so it takes in the angle tool
        and leaves out `POINT` — which is why a point selection reaches `clearOutside`'s
        `fillOutside` and is stopped there by `isArea()` instead, with no message. The
        `row`/`outside`/`point` cell is that silence.
        """
        return self.roi is not None and self.roi.is_line()

    def _is_straight_line(self):
        """`isStraightLine()`, Filler.java:75-77 — `roi!=null && roi.getType()==Roi.LINE`.

        Narrower than `isLineSelection` by three types, and the pair is what sends a
        two-point line to `fillPolygon` and a polyline to `drawPixels` in `clear`, and to
        `convertLineToArea` and `drawPixels` in `fill`.
        """
        return self.roi is not None and self.roi.type == roi_module.LINE


#: The five rows, keyed by the label the command table draws and valued by the argument the
#: `Menus` entry carries. **None of the five is in `IJ_Props.txt`**: all five are
#: `Menus.addPluginItem` calls written straight into the menu bar (`Menus.java:148-151` and
#: `:214`), which is why `menus.py` is their citation and no props line is.
#:
#: Four in `Edit` and one in `Analyze`, which is what #142's *spanning* clause is for and is
#: why this class earned a ticket rather than a submenu doing.
MENU_ROWS = {
    "Clear": "clear",                                        # Menus.java:148
    "Clear Outside": "outside",                              # :149
    "Fill": "fill",                                          # :150
    "Draw": "draw",                                          # :151
    "Label": "label",                                        # :214
}
MENU_COMMAND = Filler

#: Every row in `MENU_ROWS`, because a click on every one of them reaches what ij1's click
#: reaches — `Label` included, whose click is a refusal in both. A label in `MENU_ROWS` and
#: not here classifies as `an unbuilt arm` and stays in the backlog
#: (`command_survey.classify_row`), which is what this tuple is for.
BUILT_LABELS = tuple(MENU_ROWS)
