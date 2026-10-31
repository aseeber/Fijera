"""TRANSCRIPTION — ij/plugin/Colors.java, the colour name table and its two converters.

**ONE METHOD OF THIRTY, AND THE MODULE EXISTS BECAUSE THE METHOD IS A CLAMP.**
`Colors.toColor(int,int,int)` (`:241-245`) is four statements and every one of them is a
saturation, which is the kind of arithmetic a caller inlines wrongly: `IJ.setColor`
(`IJ.java:1675`) is this port's only caller, it is reached from the macro built-ins
`setForegroundColor(r,g,b)` and `setBackgroundColor(r,g,b)`, and
`Functions.setColor:784-785` does the **same** clamp a second time on a different path.
Two spellings of one rule is exactly what `CONTEXT.md` says to name rather than repeat.

`ij.plugin.Colors` is also a `PlugIn` (`Image ▸ Color ▸ Color Picker...`'s neighbour,
`Edit ▸ Options ▸ Colors...`) and a `DialogListener`; none of that is here. What is
declared absent is the part a reader will come looking for:

* **`getColor(String,Color)`** (`:109-137`) and **`decode(String,Color)`** (`:139-160`),
  the name-and-hex parser behind every `setColor("red")` and every `Overlay` colour
  string. `Functions.getColor` (`Functions.java:651-685`) reaches it from its `#` arm,
  which is why the
  **string** arm of the macro `setColor` refuses and the numeric arm runs
  ([#612](https://github.com/aseeber/PyFiji/issues/612)).
* **`colorToString(Color)`** (`:162-176`) and `colorToString2`, the inverse —
  `ColorPicker.update:73` is its caller and that body is named absent in
  `ij1/color_picker.py`.
* **`getColors(String...)`** (`:178-196`), the `Choice` contents for every colour
  drop-down in the tree.

The colour **name table** itself (`:20-40`'s `colors`/`colorNames`) is not here either,
and it is the thing all three of those read.

[#612](https://github.com/aseeber/PyFiji/issues/612).
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed


def to_color(red, green, blue):
    """`Colors.toColor(int,int,int)`, `Colors.java:241-245`.

        if (red<0) red=0; if (green<0) green=0; if (blue<0) blue=0;
        if (red>255) red=255; if (green>255) green=255; if (blue>255) blue=255;
        return new Color(red, green, blue);

    **Six `if`s on three lines and no `else`**, so each channel is clamped twice and
    independently; a channel is never wrapped and never errors. `new Color(int,int,int)`
    would have thrown `IllegalArgumentException` on any of the six values this method
    exists to prevent, which is the whole of why it exists.

    A `(r, g, b)` tuple rather than a `java.awt.Color`, because that is what every colour
    in `ij1/` is — `prefs.FCOLOR`'s `parse_color`, `toolbar.FOREGROUND_COLOR` and
    `roi.stroke_color` all carry the triple.
    """
    if red < 0:                                                   # :242
        red = 0
    if green < 0:
        green = 0
    if blue < 0:
        blue = 0
    if red > 255:                                                 # :243
        red = 255
    if green > 255:
        green = 255
    if blue > 255:
        blue = 255
    return (red, green, blue)                                     # :244


def get_color(name, default_color):
    """`Colors.getColor(String,Color)`, `Colors.java:109-137` — the name table and the
    hex fallback, and this port has neither.

    ij1 lowercases the argument, walks its own eight-name table (`black`, `blue`, `cyan`,
    `gray`, `green`, `magenta`, `orange`, `pink`, `red`, `white`, `yellow`), and hands
    anything it does not recognise to `decode` (`:139-160`), which reads `#rrggbb` and
    `0xrrggbb` and falls back to the caller's default.
    """
    raise NotTranscribed(
        "Colors.getColor (Colors.java:109-137) and the decode it falls through to "
        "(:139-160) — ij1's colour-name table and its hex parser, which is what a macro "
        f"spelling a colour by name ({name!r}) asks for. The whole table is absent; see "
        "this module's docstring")
