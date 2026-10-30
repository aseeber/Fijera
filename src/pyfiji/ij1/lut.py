"""TRANSCRIPTION — ij/process/LUT.java, the palette plus the display range.

ij1's `LUT extends IndexColorModel` and adds two public fields, `min` and `max`
(`LUT.java:11`) — so the display range travels *with* the palette rather than
beside it. That is the arrangement ADR 0007 keeps, and it is why a PyFiji image
holds one `Lut` per channel and nothing else needs a display-range field.

ij1 stores the same range in two further places: `ImageProcessor.min/max` (the
copy the canvas reads) and `ImageStack.min/max` (the copy that seeds a freshly
built processor, `ImageStack.java:268-269`). ADR 0007 collapses all three into
this one, because they exist to serve a single semantic — for a non-composite
image, one range covers every slice, channels included.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

# LUT.java:15,21 — a LUT is 256 entries of 8-bit RGB, and `bits` must be 8.
SIZE = 256

#: `LUT.nameKey`, LUT.java:10 — the `ImagePlus.setProp` key a palette's *name* is stored
#: under, and the string is **not** what a reader guesses from the field name.
#: `LutLoader.saveLUTName` writes it on every applied palette and clears it for `grays`
#: (`LutLoader.java:150-160`); `imageProperties` is the store, so a saved TIFF carries it
#: and `command_survey.prop_string` cannot see it. #372.
NAME_KEY = "CurrentLUT"


def _grayscale_palette() -> np.ndarray:
    ramp = np.arange(SIZE, dtype=np.uint8)
    return np.stack([ramp, ramp, ramp], axis=1)


@dataclass
class Lut:
    """One channel's palette and its display range.

    `min`/`max` are `None` when unset, where ij1 uses a `minMaxSet` flag beside
    0.0/0.0 (`ShortProcessor.java:249,255`). The *sentinel* is still reproduced
    though, because it is behaviour and not merely storage: `setMinAndMax(0, 0)`
    means **reset**, not "an empty range" (`ShortProcessor.java:268-271`), so
    `ImagePlus.set_display_range(0, 0)` resets too.
    """
    palette: np.ndarray = field(default_factory=_grayscale_palette)
    min: float | None = None
    max: float | None = None

    def __post_init__(self):
        self.palette = np.ascontiguousarray(self.palette, dtype=np.uint8)
        shape = self.palette.shape
        # **Up to 256, not exactly 256, and ij1's own second constructor is why.**
        # `LUT(byte[],byte[],byte[])` requires 256 (`LUT.java:15-17`) but
        # `LUT(int bits, int size, ...)` documents *"'size' must be less than or equal
        # to 256"* (`:19-22`), and `ImageProcessor.cm` is a plain `IndexColorModel`
        # whose map size is whatever the file's palette holds. Insisting on 256 here
        # was stricter than ij1 and unobservable until #57: `centipede-mivart.png` is
        # a 2-entry indexed PNG and the effect reference records its palette as
        # `2:47e37c66` — a value `command_survey.lut_string` already digests by
        # `len(palette)` rather than by a constant.
        if len(shape) != 2 or shape[1] != 3 or not 1 <= shape[0] <= SIZE:
            raise ValueError(f"a LUT is 1..{SIZE} x 3 8-bit RGB, got {shape}")

    @property
    def is_set(self) -> bool:
        return self.min is not None and self.max is not None

    def is_inverted(self) -> bool:
        """ImageProcessor.isInvertedLut, ImageProcessor.java:299-319.

        Not "reds[0] > reds[255]", which is the obvious guess and a different
        rule. ij1 sums R+G+B per entry and looks for **any** ascending step:

            for (int i=1; i<255; i++) {
                v1 = icm.getRed(i-1)+icm.getGreen(i-1)+icm.getBlue(i-1);
                v2 = icm.getRed(i)+icm.getGreen(i)+icm.getBlue(i);
                if (v1<v2) { hasAscendingStep = true; break; }
            }
            invertedLut = !hasAscendingStep;

        Two consequences worth keeping. `i<255` means **entry 255 is never
        examined** — a palette flat to 254 that rises only at the last entry
        reads as inverted. And ij1 caches the answer in `inversionTested`, so a
        palette mutated in place keeps its first verdict; nothing here caches,
        which is a deliberate divergence in favour of not lying.
        """
        sums = self.palette.astype(np.int32).sum(axis=1)
        return not bool(np.any(sums[1:255] > sums[0:254]))

    def is_grayscale(self) -> bool:
        """LookUpTable.isGrayscale, LookUpTable.java:67-75.

            boolean isGray = true;
            if (mapSize < 256) return false;
            for (int i=0; i<mapSize; i++)
                if ((rLUT[i] != gLUT[i]) || (gLUT[i] != bLUT[i])) isGray = false;
            return isGray;

        Note it does **not** break out of the loop, which changes nothing, and that
        `mapSize < 256` returns false — so a two-entry palette is "not grayscale" even
        if both entries are grey. `centipede-mivart.png` is such a palette (#57), which
        is why the size test is transcribed rather than assumed unreachable.

        Distinct from `is_default` below on exactly the inverting ramp: white-to-black
        is grey at every entry and is not the identity, and `ImagePlus.get_file_info`
        joins the two with `or` for that reason.
        """
        if len(self.palette) < SIZE:
            return False
        p = self.palette
        return bool(np.all(p[:, 0] == p[:, 1]) and np.all(p[:, 1] == p[:, 2]))

    def is_color(self) -> bool:
        """The palette half of ImageProcessor.isColorLut, ImageProcessor.java:328-347.

            int mapSize = icm.getMapSize();
            ...
            boolean isColor = false;
            for (int i=0; i<mapSize; i++) {
                if ((reds[i] != greens[i]) || (greens[i] != blues[i]))
                    isColor = true;
            }
            return isColor;

        **This is not `not is_grayscale()`**, and the difference is one line of each: this
        loop runs over `mapSize` whatever it is, where `isGrayscale` returns `false` for
        `mapSize < 256` before looking at an entry. So a two-entry grey palette —
        `centipede-mivart.png`'s, #57's specimen — is *neither* grayscale nor colour, and a
        transcription that spelled one as the negation of the other would call it colour.
        The two are complements on 256 entries and on nothing else.

        Its one caller so far is `Thresholder.applyThreshold:227`, where a true answer
        replaces the palette with the default ramp before the mask is written.
        """
        p = self.palette
        return bool(np.any(p[:, 0] != p[:, 1]) or np.any(p[:, 1] != p[:, 2]))

    def is_default(self) -> bool:
        """ImageProcessor.isDefaultLut, ImageProcessor.java:387-410.

        The identity ramp: 256 entries with `reds[i]==greens[i]==blues[i]==i`. ij1
        returns false for any other map size — `mapSize!=256`, not `<256`, so a
        hypothetical larger palette fails too.

        **`cm==null` is not a `false` case.** ij1 calls `makeDefaultColorModel()` first
        (`:388-389`), so an image whose processor has no colour model yet answers
        *true* — which is what makes a freshly built `ByteProcessor` a GRAY8 file and
        not a COLOR8 one. PyFiji has no null palette to reach that branch through:
        `ImagePlus.__init__` seeds `_color_model` from `luts[0]`, whose default is the
        grayscale ramp, so the branch is taken care of by construction rather than
        transcribed.
        """
        if len(self.palette) != SIZE:
            return False
        ramp = np.arange(SIZE, dtype=np.uint8)
        p = self.palette
        return bool(np.array_equal(p[:, 0], ramp) and np.array_equal(p[:, 1], ramp)
                    and np.array_equal(p[:, 2], ramp))

    def is_pseudo_color(self) -> bool:
        """The palette half of ImageProcessor.isPseudoColorLut, ImageProcessor.java:357-383.

            int mapSize = icm.getMapSize();
            if (mapSize!=256) return false;
            ...
            for (int i=0; i<mapSize; i++) {
                r=reds[i]&255; g=greens[i]&255; b=blues[i]&255;
                d=r-r2; sum+=d; sum2+=d*d;
                d=g-g2; sum+=d; sum2+=d*d;
                d=b-b2; sum+=d; sum2+=d*d;
                r2=r; g2=g; b2=b;
            }
            double stdDev = (768*sum2-sum*sum)/768.0;
            stdDev = stdDev>0.0 ? Math.sqrt(stdDev/767.0) : 0.0;
            boolean isPseudoColor = stdDev<20.0;
            if ((int)stdDev==67) isPseudoColor = true; // "3-3-2 RGB" LUT

        **The name is misleading and the default LUT is the specimen that shows it.** The
        statistic is over the 768 *successive differences* rather than over the colours, so
        a grey ramp — 255 steps of exactly one, then a zero — scores `0.0624` and answers
        **yes**. Anything smoothly varying does; what answers *no* is a palette that jumps
        about. [#131](https://github.com/aseeber/PyFiji/issues/131) is where that mattered:
        it decides which of `convertToGray8`'s two 8-bit arms runs, and the intuitive
        reading sends an ordinary grey image down the arm that rebuilds pixels from the
        screen.

        Three details a rewrite loses. The window **wraps into the first iteration** — `r2`
        is seeded from entry 0 and entry 0 is then compared against itself, so the first of
        the 256 iterations contributes three zeros and the sums are over 765 real steps
        under a divisor of 767. The variance is the population form scaled by `768*768`
        before the divide, which is not `np.std` of the differences and is close enough to
        be worth saying. And the `67` line is a **second** rule bolted on for one named
        palette, not a rounding of the first.

        The threshold gate at `:355-356` is *not* here: it reads processor state rather
        than the palette, so it lives at the `ImagePlus` end with `is_pseudo_color_lut`.
        """
        if len(self.palette) != SIZE:
            return False
        p = self.palette.astype(np.int64)
        # `r2, g2, b2` seeded from entry 0 — `np.diff` with entry 0 prepended is the same
        # 256x3 of differences ij1 accumulates, first row included and zero.
        d = np.diff(p, axis=0, prepend=p[:1])
        total, squares = float(d.sum()), float((d * d).sum())
        variance = (768.0 * squares - total * total) / 768.0
        std_dev = np.sqrt(variance / 767.0) if variance > 0.0 else 0.0
        return bool(std_dev < 20.0 or int(std_dev) == 67)

    def get_bytes(self):
        """LUT.getBytes, LUT.java:53-61 — 768 bytes, planar R then G then B.

        `None` for any palette that is not exactly 256 entries, and that null is
        load-bearing: `FileSaver.saveDisplayRangesAndLuts` abandons the **whole**
        `channelLuts` array on the first channel that returns it
        (`FileSaver.java:277-278`'s `{fi.channelLuts=null; break;}`), so one odd-sized
        channel palette means no LUTs are saved for any channel.
        """
        if len(self.palette) != SIZE:
            return None
        p = self.palette
        return np.concatenate([p[:, 0], p[:, 1], p[:, 2]])

    def copy(self) -> "Lut":
        return Lut(self.palette.copy(), self.min, self.max)

    def create_inverted_lut(self) -> "Lut":
        """LUT.createInvertedLut, LUT.java:63-80 — the palette reversed, **range dropped**.

            for (int i=0; i<mapSize; i++) reds2[i] = (byte)(reds[mapSize-i-1]&255);
            return new LUT(8, mapSize, reds2, greens2, blues2);

        **The three-argument constructor, so `min` and `max` are 0.0/0.0** — ij1's
        "unset" for a `LUT`, which is `None` here (see this class's own docstring on the
        sentinel). That is the whole difference from `image_processor.invert_lut`, which
        is `ImageProcessor.invertLut` and reads the range *before* installing the new
        model and writes it back *after* (`ImageProcessor.java:242-244`). The pair are
        two methods with one loop in them and opposite answers about the display window.

        The one caller of this method in ij1 is `LutLoader.invertLut`'s composite arm
        (`LutLoader.java:174`), and `CompositeImage.setChannelLut(LUT)` puts the old
        range straight back (`:645-649`) — so the drop is invisible *there* and would not
        be for any other caller. #372.

        `mapSize` is the palette's own length rather than 256, for `invert_lut`'s reason:
        a two-entry indexed PNG exists (#57).
        """
        return Lut(np.ascontiguousarray(self.palette[::-1]))          # :74-79


def create_lut(imp):
    """ImagePlus.createLut, ImagePlus.java:1678-1684 — and **RGB has no map**.

        public LookUpTable createLut() {
            ImageProcessor ip2 = getProcessor();
            if (ip2!=null) return new LookUpTable(ip2.getColorModel());
            ...

    `ij.LookUpTable`'s constructor keeps the map only when the colour model is an
    `IndexColorModel` (`LookUpTable.java:31-42`); a `ColorProcessor`'s is a
    `DirectColorModel`, so `getMapSize()` is **0** and `getReds()` and its two siblings are
    null. `None` here is that zero, and three callers each turn it into a different answer:
    `FileSaver.saveAsLut:626-629` refuses the row, `BMP_Writer:69` never asks because it has
    already taken the 24-bit arm, and `LutViewer` draws a bar of nothing.

    So this is **not** `ImagePlus.color_model`, which answers a grayscale ramp for an RGB
    image because `_color_model` is seeded from `luts[0]` whatever the type is. The
    difference is one `if` and it is the whole of `File ▸ Save As ▸ LUT...`'s guard
    ([#494](https://github.com/aseeber/PyFiji/issues/494)).
    """
    from pyfiji.ij1.image_plus import COLOR_RGB

    if imp.image_type == COLOR_RGB:
        return None
    return imp.color_model


def map_size(lut) -> int:
    """`LookUpTable.getMapSize()`, `LookUpTable.java:44-46` — 0 for a map that is not there.

    `create_lut`'s `None` and a `Lut`'s palette length, in the one expression every caller
    of the pair writes. `FileSaver.saveAsLut` tests it twice, against 0 and against 256
    (`:626`, `:630`), and the two are different refusals with different messages.
    """
    return 0 if lut is None else len(lut.palette)


def palette_bytes(lut) -> np.ndarray:
    """`getReds()`, `getGreens()`, `getBlues()` as one `(mapSize, 3)` array.

    `LookUpTable.java:48-58` hands back the three arrays **themselves** and not copies, which
    `surface_plotter.py:463` already records as an ij1 hazard; this returns the palette, which
    is the same three columns in the layout `Lut` stores them in. Callers that need the file
    order say so: `FileSaver.saveAsLut` writes R, then G, then B in three blocks of 256 and
    `BMP_Writer.writeBitmapPalette` writes B, G, R, 0 per entry.
    """
    return lut.palette


def draw_color_bar(lut, painter, x: int, y: int, width: int, height: int) -> None:
    """`LookUpTable.drawColorBar`, `LookUpTable.java:82-94` — the bar and its black box.

        double scale = width/(double)mapSize;
        ColorProcessor cp = new ColorProcessor(width, height);
        for (int i = 0; i<mapSize; i++) {
            cp.setColor(new Color(rLUT[i]&0xff,gLUT[i]&0xff,bLUT[i]&0xff));
            int xloc0 = (int)Math.round(i*scale);
            int xloc1 = (int)Math.round((i+1)*scale);
            cp.fillRect(xloc0, 0, xloc1-xloc0, height);
        }
        g.drawImage(cp.createImage(), x+1, y, null);
        g.setColor(Color.black);
        g.drawRect(x, y, width+1, height);

    **The scratch `ColorProcessor` is dropped and its `fillRect`s are addressed at the
    blit's offset instead**, which is a divergence in the statements and in nothing a
    caller can see, for a reason that is arithmetic rather than taste: the bands
    `[round(i*scale), round((i+1)*scale))` tile `[0, width)` without a gap or an overlap
    for every `mapSize >= 1` and every `width >= 0`, so every pixel of `cp` is written by
    exactly one band and the opaque blit at `x+1` is `width` columns of known colour.
    `tests/test_lut_viewer.py` derives that tiling over the whole grid of sizes rather
    than asserting it at 256, because the equality is what licenses dropping the buffer.

    Two details the signature hides. `x` is *"the coordinate of the field for the lowest
    LUT color"* and the bar itself starts one pixel to the right of it (`:91`), so the
    black box at `:93` is `width+1` wide and encloses the colours rather than overlapping
    them on the left. And the box is drawn **after** the bar, so its top edge at `y`
    overwrites the bar's first row — `LutViewer` asks for `height=12` and gets eleven rows
    of colour.

    `drawUnscaledColorBar` is the sibling `HistogramPlot.java:140` reaches and it is not
    here: it draws onto an `ImageProcessor` with `moveTo`/`lineTo` rather than onto a
    `Graphics`, and `ij1/histogram_plot.py:786` names it by itself.
    """
    from pyfiji.ij1.image_plus import java_round_to_int

    size = map_size(lut)
    scale = width / float(size)                                # :83
    palette = palette_bytes(lut)
    for i in range(size):                                      # :85-90
        painter.set_color((int(palette[i][0]),                 # :86
                           int(palette[i][1]), int(palette[i][2])))
        xloc0 = java_round_to_int(i * scale)                   # :87
        xloc1 = java_round_to_int((i + 1) * scale)             # :88
        painter.fill_rect(x + 1 + xloc0, y, xloc1 - xloc0, height)   # :89, :91
    painter.set_color((0, 0, 0))                               # :92
    painter.draw_rect(x, y, width + 1, height)                 # :93


def luts_differ(imp1, imp2) -> bool:
    """LUT.LutsDiffer(ImagePlus, ImagePlus), LUT.java:112-136 — **and it answers `false`
    for every pair that is not two composites**.

        if (!imp1.isComposite() || !imp2.isComposite())
            return false;
        LUT[] luts1 = ((CompositeImage)imp1).getLuts();
        LUT[] luts2 = ((CompositeImage)imp2).getLuts();
        if (luts1==null || luts2==null) return false;
        if (luts1.length!=luts2.length) return true;
        for (int i=0; i<luts1.length; i++) {
            if (luts1[i].min!=luts2[i].min) return true;
            if (luts1[i].max!=luts2[i].max) return true;
            byte[] bytes1 = luts1[i].getBytes();
            ...
        }
        return false;

    Its one caller in the 1.54p tree is `StackCombiner.run:30`, which converts **both**
    images to RGB when it answers true — so a pair of composites whose channel palettes
    disagree is combined as colour and a pair that agrees is combined channel by channel.
    That makes the first three lines the interesting ones: a composite beside a **plain**
    image answers `false` and goes down the channel path with two palettes that are not the
    same, because the predicate never compared them.

    Three things this transcription has to say out loud:

    * **the range is compared before the bytes**, so two channels carrying one palette at
      different display windows count as differing;
    * **`getBytes()` returns `None` for a palette that is not 256 entries** (`:53-61`, and
      `Lut.get_bytes` above), which ij1 then dereferences — `bytes1.length` on a null is a
      `NullPointerException` out of a menu row. Reproduced as the same failure rather than
      as a `False`: a two-entry indexed palette in a composite channel is a crash in ij1 and
      pretending otherwise would be a divergence nothing could see until it mattered;
    * **`luts1==null` is unreachable** from `CompositeImage.getLuts`, which builds the array
      and fills every slot (`CompositeImage.java:575-586`). Transcribed as the empty-list
      test it is here, because PyFiji's `imp.luts` is a list and `None` is not one of its
      values.

    **`Lut.min` is `None` where ij1's is `0.0`** (this module's own sentinel, see `Lut`), so
    two channels whose ranges were never set compare equal here and in ij1 alike, and an
    unset one against a literal 0.0 differs here where ij1 would call them the same. No
    caller can build that pair: `CompositeImage.setupLuts` gives every channel a range.
    """
    if not imp1.composite or not imp2.composite:                      # :113-114
        return False
    luts1 = imp1.luts                                                 # :115
    luts2 = imp2.luts                                                 # :116
    if not luts1 or not luts2:                                        # :117-118
        return False
    if len(luts1) != len(luts2):                                      # :119-120
        return True
    for i in range(len(luts1)):                                       # :121
        if luts1[i].min != luts2[i].min:                              # :122-123
            return True
        if luts1[i].max != luts2[i].max:                              # :124-125
            return True
        bytes1 = luts1[i].get_bytes()                                 # :126
        bytes2 = luts2[i].get_bytes()                                 # :127
        # `bytes1.length` on ij1's null — see the docstring. `len(None)` raises `TypeError`
        # where Java raises `NullPointerException`; both are the same statement failing.
        if len(bytes1) != len(bytes2):                                # :128-129
            return True
        if not np.array_equal(bytes1, bytes2):                        # :130-133
            return True
    return False                                                      # :135


def grayscale() -> Lut:
    """The default: a linear black-to-white ramp, range unset."""
    return Lut()


def inverting() -> Lut:
    """`Prefs.useInvertingLut`'s palette — white to black.

    Applied after a conversion by `ImageConverter.java:51-54`, which inverts the
    **pixels as well as** the LUT. So this is not a display-only change and it
    reaches exported data; see `prefs.USE_INVERTING_LUT`.
    """
    ramp = np.arange(SIZE - 1, -1, -1, dtype=np.uint8)
    return Lut(np.stack([ramp, ramp, ramp], axis=1))
