"""TRANSCRIPTION — ij/process/ColorSpaceConverter.java, CIE XYZ / L*a*b* / sRGB / xyY / HSB.

All 484 lines of `ij.process.ColorSpaceConverter` (D65 default white point and
D50/D55/D65/D75 options), including `RGBToLab(ImagePlus)` and `LabToRGB(ImagePlus)`.

Two details from `ColorSpaceConverter.java` are transcribed verbatim rather than
"improved":

* **`XYZtoRGB` clamps negative sRGB values to 0 and does not clamp above 255**
  (`ColorSpaceConverter.java:384-391`), and `LabToRGB` writes the result via
  `ColorProcessor.putPixel(x, y, int[])` (`ColorProcessor.java:354-357`), which packs
  `(r << 16) + (g << 8) + b` **without** `0xff000000`. In-gamut Lab pixels therefore
  leave `LabToRGB` with alpha `0x00` rather than `0xff`, and out-of-gamut `r > 255`
  carries into the top byte.
* **`RGBToLab` and `LabToRGB` construct a fresh default `ColorSpaceConverter()`**
  (`:436`, `:468`), so both image-level methods always convert under D65 regardless of
  the receiver's `whitePoint`.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import composite_image, float_processor, image_plus, image_stack, java_color
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY32, ImagePlus

# ColorSpaceConverter.java:21-24 — reference white points in XYZ coordinates.
D50 = (96.4212, 100.0, 82.5188)
D55 = (95.6797, 100.0, 92.1481)
D65 = (95.0429, 100.0, 108.8900)
D75 = (94.9722, 100.0, 122.6394)

# ColorSpaceConverter.java:30-33 — reference white points in xyY coordinates.
CHROMA_D50 = (0.3457, 0.3585, 100.0)
CHROMA_D55 = (0.3324, 0.3474, 100.0)
CHROMA_D65 = (0.3127, 0.3290, 100.0)
CHROMA_D75 = (0.2990, 0.3149, 100.0)

# ColorSpaceConverter.java:39-41 — sRGB to XYZ conversion matrix.
M = (
    (0.4124, 0.3576, 0.1805),
    (0.2126, 0.7152, 0.0722),
    (0.0193, 0.1192, 0.9505),
)

# ColorSpaceConverter.java:46-48 — XYZ to sRGB conversion matrix.
MI = (
    (3.2406, -1.5372, -0.4986),
    (-0.9689, 1.8758, 0.0415),
    (0.0557, -0.2040, 1.0570),
)

_WHITE_POINTS = {
    "d50": (D50, CHROMA_D50),
    "d55": (D55, CHROMA_D55),
    "d65": (D65, CHROMA_D65),
    "d75": (D75, CHROMA_D75),
}


def _unpack_triple(first, second, third):
    """Support both `(a, b, c)` positional args and `([a, b, c],)` sequence arg."""
    if second is None and third is None:
        return first[0], first[1], first[2]
    return first, second, third


def _is_scalar(x) -> bool:
    return np.ndim(x) == 0


class ColorSpaceConverter:
    """ColorSpaceConverter, ColorSpaceConverter.java:16-484."""

    def __init__(self, white: str | None = None):
        """ColorSpaceConverter, ColorSpaceConverter.java:53-79."""
        if white is None:                                           # :53-56
            wp, cwp = D65, CHROMA_D65
        else:
            key = white.lower()                                     # :65-78
            if key not in _WHITE_POINTS:
                raise ValueError("Invalid white point")
            wp, cwp = _WHITE_POINTS[key]
        self.white_point = list(wp)                                 # :25
        self.chroma_white_point = list(cwp)                         # :34
        self.M = [list(row) for row in M]                           # :39-41
        self.Mi = [list(row) for row in MI]                         # :46-48

    def hsb_to_rgb(self, h, s=None, b=None):
        """ColorSpaceConverter.HSBtoRGB, ColorSpaceConverter.java:87-98."""
        h, s, b = _unpack_triple(h, s, b)
        scalar = _is_scalar(h) and _is_scalar(s) and _is_scalar(b)
        packed = java_color.hsb_to_rgb(
            float_processor.java_float(h),
            float_processor.java_float(s),
            float_processor.java_float(b),
        )                                                           # :89
        r = (packed >> 16) & 0xFF                                   # :90
        g = (packed >> 8) & 0xFF                                    # :91
        bl = packed & 0xFF                                          # :92
        if scalar:
            return (int(r), int(g), int(bl))
        return (r.astype(np.int64), g.astype(np.int64), bl.astype(np.int64))

    def rgb_to_hsb(self, r, g=None, b=None):
        """ColorSpaceConverter.RGBtoHSB, ColorSpaceConverter.java:177-189."""
        r, g, b = _unpack_triple(r, g, b)
        scalar = _is_scalar(r) and _is_scalar(g) and _is_scalar(b)
        hf, sf, bf = java_color.rgb_to_hsb(r, g, b)                 # :180
        if scalar:
            return (float(hf), float(sf), float(bf))                # :181-184
        return (hf.astype(np.float64), sf.astype(np.float64), bf.astype(np.float64))

    def rgb_to_xyz(self, r, g=None, b=None):
        """ColorSpaceConverter.RGBtoXYZ, ColorSpaceConverter.java:217-264."""
        r, g, b = _unpack_triple(r, g, b)
        scalar = _is_scalar(r) and _is_scalar(g) and _is_scalar(b)
        rf = np.asarray(r, dtype=np.float64) / 255.0                # :221
        gf = np.asarray(g, dtype=np.float64) / 255.0                # :222
        bf = np.asarray(b, dtype=np.float64) / 255.0                # :223

        def _linearize(c):
            return np.where(c <= 0.04045, c / 12.92,
                            np.power((c + 0.055) / 1.055, 2.4))     # :226-243

        rl = _linearize(rf) * 100.0                                 # :245
        gl = _linearize(gf) * 100.0                                 # :246
        bl = _linearize(bf) * 100.0                                 # :247

        m = self.M
        x = (rl * m[0][0]) + (gl * m[0][1]) + (bl * m[0][2])        # :250
        y = (rl * m[1][0]) + (gl * m[1][1]) + (bl * m[1][2])        # :251
        z = (rl * m[2][0]) + (gl * m[2][1]) + (bl * m[2][2])        # :252
        if scalar:
            return (float(x), float(y), float(z))
        return (x, y, z)

    def xyz_to_rgb(self, x, y=None, z=None):
        """ColorSpaceConverter.XYZtoRGB, ColorSpaceConverter.java:352-403."""
        x, y, z = _unpack_triple(x, y, z)
        scalar = _is_scalar(x) and _is_scalar(y) and _is_scalar(z)
        xf = np.asarray(x, dtype=np.float64) / 100.0                # :355
        yf = np.asarray(y, dtype=np.float64) / 100.0                # :356
        zf = np.asarray(z, dtype=np.float64) / 100.0                # :357

        mi = self.Mi
        r = (xf * mi[0][0]) + (yf * mi[0][1]) + (zf * mi[0][2])     # :360
        g = (xf * mi[1][0]) + (yf * mi[1][1]) + (zf * mi[1][2])     # :361
        b = (xf * mi[2][0]) + (yf * mi[2][1]) + (zf * mi[2][2])     # :362

        def _compand(c):
            positive = np.where(c > 0.0031308, c, 0.0)
            curved = (1.055 * np.power(positive, 1.0 / 2.4)) - 0.055
            out = np.where(c > 0.0031308, curved, c * 12.92)        # :365-382
            return np.where(out < 0.0, 0.0, out)                    # :384-386

        rl = _compand(r)
        gl = _compand(g)
        bl = _compand(b)
        if scalar:
            return (
                image_plus.java_round_to_int(float(rl) * 255.0),    # :389
                image_plus.java_round_to_int(float(gl) * 255.0),    # :390
                image_plus.java_round_to_int(float(bl) * 255.0),    # :391
            )
        return (
            image_plus.java_round_to_int_array(rl * 255.0),         # :389
            image_plus.java_round_to_int_array(gl * 255.0),         # :390
            image_plus.java_round_to_int_array(bl * 255.0),         # :391
        )

    def xyz_to_lab(self, x, y=None, z=None):
        """ColorSpaceConverter.XYZtoLAB, ColorSpaceConverter.java:302-343."""
        x, y, z = _unpack_triple(x, y, z)
        scalar = _is_scalar(x) and _is_scalar(y) and _is_scalar(z)
        xf = np.asarray(x, dtype=np.float64) / self.white_point[0]  # :304
        yf = np.asarray(y, dtype=np.float64) / self.white_point[1]  # :305
        zf = np.asarray(z, dtype=np.float64) / self.white_point[2]  # :306

        def _f(t):
            positive = np.where(t > 0.008856, t, 1.0)
            return np.where(
                t > 0.008856,
                np.power(positive, 1.0 / 3.0),
                (7.787 * t) + (16.0 / 116.0),
            )                                                       # :308-325

        fx, fy, fz = _f(xf), _f(yf), _f(zf)
        l_star = (116.0 * fy) - 16.0                                # :329
        a_star = 500.0 * (fx - fy)                                  # :330
        b_star = 200.0 * (fy - fz)                                  # :331
        if scalar:
            return (float(l_star), float(a_star), float(b_star))
        return (l_star, a_star, b_star)

    def lab_to_xyz(self, l_star, a_star=None, b_star=None):
        """ColorSpaceConverter.LABtoXYZ, ColorSpaceConverter.java:126-169."""
        l_star, a_star, b_star = _unpack_triple(l_star, a_star, b_star)
        scalar = _is_scalar(l_star) and _is_scalar(a_star) and _is_scalar(b_star)
        y = (np.asarray(l_star, dtype=np.float64) + 16.0) / 116.0   # :129
        y3 = np.power(y, 3.0)                                       # :130
        x = (np.asarray(a_star, dtype=np.float64) / 500.0) + y      # :131
        x3 = np.power(x, 3.0)                                       # :132
        z = y - (np.asarray(b_star, dtype=np.float64) / 200.0)      # :133
        z3 = np.power(z, 3.0)                                       # :134

        y = np.where(y3 > 0.008856, y3, (y - (16.0 / 116.0)) / 7.787)  # :136-141
        x = np.where(x3 > 0.008856, x3, (x - (16.0 / 116.0)) / 7.787)  # :142-147
        z = np.where(z3 > 0.008856, z3, (z - (16.0 / 116.0)) / 7.787)  # :148-153

        out_x = x * self.white_point[0]                             # :155
        out_y = y * self.white_point[1]                             # :156
        out_z = z * self.white_point[2]                             # :157
        if scalar:
            return (float(out_x), float(out_y), float(out_z))
        return (out_x, out_y, out_z)

    def rgb_to_lab(self, r, g=None, b=None):
        """ColorSpaceConverter.RGBtoLAB, ColorSpaceConverter.java:195-208."""
        if g is None and b is None:
            if isinstance(r, (tuple, list)) and len(r) == 3:
                r, g, b = r                                         # :206-208
            else:
                packed = np.asarray(r, dtype=np.int64)
                r = (packed >> 16) & 0xFF                           # :196
                g = (packed >> 8) & 0xFF                            # :197
                b = packed & 0xFF                                   # :198
                if _is_scalar(packed):
                    r, g, b = int(r), int(g), int(b)
        return self.xyz_to_lab(*self.rgb_to_xyz(r, g, b))           # :199, :207

    def lab_to_rgb(self, l_star, a_star=None, b_star=None):
        """ColorSpaceConverter.LABtoRGB, ColorSpaceConverter.java:107-117."""
        l_star, a_star, b_star = _unpack_triple(l_star, a_star, b_star)
        return self.xyz_to_rgb(*self.lab_to_xyz(l_star, a_star, b_star))

    def xyy_to_xyz(self, x, y=None, big_y=None):
        """ColorSpaceConverter.xyYtoXYZ, ColorSpaceConverter.java:272-293."""
        x, y, big_y = _unpack_triple(x, y, big_y)
        scalar = _is_scalar(x) and _is_scalar(y) and _is_scalar(big_y)
        xf = np.asarray(x, dtype=np.float64)
        yf = np.asarray(y, dtype=np.float64)
        by = np.asarray(big_y, dtype=np.float64)
        safe_y = np.where(yf == 0.0, 1.0, yf)
        out_x = np.where(yf == 0.0, 0.0, (xf * by) / safe_y)        # :274-280
        out_y = np.where(yf == 0.0, 0.0, by)                        # :276, :281
        out_z = np.where(yf == 0.0, 0.0, ((1.0 - xf - yf) * by) / safe_y)  # :282
        if scalar:
            return (float(out_x), float(out_y), float(out_z))
        return (out_x, out_y, out_z)

    def xyz_to_xyy(self, x, y=None, z=None):
        """ColorSpaceConverter.XYZtoxyY, ColorSpaceConverter.java:411-431."""
        x, y, z = _unpack_triple(x, y, z)
        scalar = _is_scalar(x) and _is_scalar(y) and _is_scalar(z)
        xf = np.asarray(x, dtype=np.float64)
        yf = np.asarray(y, dtype=np.float64)
        zf = np.asarray(z, dtype=np.float64)
        total = xf + yf + zf
        safe_total = np.where(total == 0.0, 1.0, total)
        cwp = self.chroma_white_point
        out_x = np.where(total == 0.0, cwp[0], xf / safe_total)     # :413-418
        out_y = np.where(total == 0.0, cwp[1], yf / safe_total)     # :415, :419
        out_big_y = np.where(total == 0.0, cwp[2], yf)              # :416, :420
        if scalar:
            return (float(out_x), float(out_y), float(out_big_y))
        return (out_x, out_y, out_big_y)

    def rgb_to_lab_image(self, imp: ImagePlus) -> ImagePlus:
        """ColorSpaceConverter.RGBToLab, ColorSpaceConverter.java:434-457."""
        converter = ColorSpaceConverter()                           # :436
        pixels = imp.plane()                                        # :435-437
        l_arr, a_arr, b_arr = converter.rgb_to_lab(pixels)          # :448
        volume = np.stack([
            float_processor.java_float(l_arr),                      # :449
            float_processor.java_float(a_arr),                      # :450
            float_processor.java_float(b_arr),                      # :451
        ])
        img2 = ImagePlus("Lab_" + imp.title, volume, image_type=GRAY32)  # :453
        img2.slice_labels = ["L*", "a*", "b*"]                      # :444-446
        img3 = composite_image.wrap(img2, composite_image.GRAYSCALE)     # :454
        composite_image.reset_display_ranges(img3)                  # :455
        return img3                                                 # :456

    def lab_to_rgb_image(self, imp: ImagePlus) -> ImagePlus:
        """ColorSpaceConverter.LabToRGB, ColorSpaceConverter.java:460-482."""
        stack = image_stack.stack_of(imp)                           # :463
        if imp.image_type != GRAY32:                                # :464-466
            raise TypeError(
                "ij.process.ByteProcessor/ShortProcessor cannot be cast to "
                "ij.process.FloatProcessor (ColorSpaceConverter.java:464)")
        l_arr = stack.get_pixels(1)                                 # :464
        a_arr = stack.get_pixels(2)                                 # :465
        b_arr = stack.get_pixels(3)                                 # :466
        converter = ColorSpaceConverter()                           # :468
        r, g, b = converter.lab_to_rgb(l_arr, a_arr, b_arr)         # :476
        # :477 -> ColorProcessor.putPixel(x, y, int[]) (ColorProcessor.java:354-357):
        # `(r << 16) + (g << 8) + b` without `0xff000000`.
        packed = (((r.astype(np.int64) << 16)
                   + (g.astype(np.int64) << 8)
                   + b.astype(np.int64)) & 0xFFFFFFFF).astype(np.uint32)
        return ImagePlus(imp.title, packed, image_type=COLOR_RGB)   # :480-481
