"""The Painter's second adapter: records instead of drawing.

This is what makes `pyfiji.painter.Painter` a real seam rather than a hypothetical
one — and what makes ij1's geometry assertable with no window, no display and no
screenshot. That is not a convenience here: on the development machine
PrintWindow returns solid black for every toolkit tried and a browser sits
permanently on top of the desktop, so capture-and-compare is the unreliable path
and this is the reliable one.

Ops are recorded as plain tuples so a test can assert on exact coordinates:

    ("aa", bool)                    set_antialias
    ("text_aa", bool)               set_text_antialias
    ("color", (r, g, b))            set_color
    ("font", pixel_size, bold)      set_font
    ("fill_rect", x, y, w, h)
    ("line", x1, y1, x2, y2)
    ("rect", x, y, w, h)
    ("oval", x, y, w, h)
    ("polyline", ((x, y), ...))
    ("draw_polygon", ((x, y), ...))     closed outline
    ("polygon", ((x, y), ...))          filled
    ("fill_oval", x, y, w, h)
    ("string", s, x, y)
"""


class RecordingPainter:
    def __init__(self):
        self.ops = []

    # -- Painter --------------------------------------------------------
    def set_antialias(self, on):
        self.ops.append(("aa", bool(on)))

    def set_text_antialias(self, on):
        """`KEY_TEXT_ANTIALIASING`, recorded separately because Java2D keeps it separate.

        Arrived with [#636](https://github.com/aseeber/PyFiji/issues/636), which gave the
        protocol its second caller (`text_roi.draw_text`). A recorder that folded this into
        `("aa", ...)` could not tell `LutViewer.java:50` -- text hint named, shape hint left
        at Java2D's OFF -- from `ImagePlus.flatten:3233`, which is the other way round.
        """
        self.ops.append(("text_aa", bool(on)))

    def set_font(self, pixel_size, bold=False):
        self.ops.append(("font", pixel_size, bool(bold)))

    def set_stroke_width(self, width):
        self.ops.append(("stroke", float(width)))

    def set_color(self, rgb):
        self.ops.append(("color", tuple(rgb)))

    def fill_rect(self, x, y, w, h):
        self.ops.append(("fill_rect", x, y, w, h))

    def draw_line(self, x1, y1, x2, y2):
        self.ops.append(("line", x1, y1, x2, y2))

    def draw_rect(self, x, y, w, h):
        self.ops.append(("rect", x, y, w, h))

    def draw_oval(self, x, y, w, h):
        self.ops.append(("oval", x, y, w, h))

    def fill_oval(self, x, y, w, h):
        self.ops.append(("fill_oval", x, y, w, h))

    def draw_polyline(self, pts):
        self.ops.append(("polyline", tuple(tuple(p) for p in pts)))

    def draw_polygon(self, pts):
        self.ops.append(("draw_polygon", tuple(tuple(p) for p in pts)))

    def fill_polygon(self, pts):
        self.ops.append(("polygon", tuple(tuple(p) for p in pts)))

    def fill_path(self, pts):
        self.ops.append(("fill_path", tuple(tuple(p) for p in pts)))

    def draw_string(self, s, x, y):
        self.ops.append(("string", s, x, y))

    # -- querying ------------------------------------------------------
    def of(self, kind):
        """Every recorded op of one kind, in order."""
        return [op for op in self.ops if op[0] == kind]

    def colors(self):
        """The colours actually set, in order, with runs collapsed."""
        out = []
        for op in self.of("color"):
            if not out or out[-1] != op[1]:
                out.append(op[1])
        return out
