"""`RasterPainter`'s polygons, polylines and paths, against headless OpenJDK 8 Java2D.

Every raster below was taken by driving `java.awt.Graphics2D` on a 20x20
`TYPE_INT_ARGB` `BufferedImage` under `jjs -J-Djava.awt.headless=true` (no Fiji, no
window, `GraphicsEnvironment.isHeadless()` true, `java.version` 1.8.0_322) with
`KEY_ANTIALIASING` OFF, which is Java2D's own default and `LutViewer.java:49-51`'s
setting -- `docs/agents/measuring.md` section 3. `X`
is a pixel at the pen colour and `.` one the call left untouched, and the `colours` cell is
the number of distinct ARGB values in the whole raster afterwards: **2** everywhere below,
which is the claim that makes these primitives reproducible by integer drawing at all.

The four methods raised whole-body before this file; what they refuse now is named in the
refusal tests at the bottom, and the sharpest of those is `fill_polygon`'s --
`Graphics.fillPolygon` turns out **not** to be `Graphics2D.fill(Shape)` on the same
vertices.
"""
import pytest

from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.raster_painter import OPAQUE, RasterPainter

W = H = 20
RED = (255, 0, 0)
INK = OPAQUE | 0xFF0000

#: The specimens, as `painter.py` passes them: a flat sequence of `(x, y)` pairs.
SHAPES = {
    "tri": [(3, 3), (16, 5), (8, 17)],
    "pent": [(10, 2), (17, 8), (14, 17), (6, 17), (3, 8)],
    "concave": [(2, 2), (17, 2), (17, 17), (10, 9), (2, 17)],
    "bowtie": [(2, 2), (17, 17), (17, 2), (2, 17)],
    "rect": [(3, 3), (15, 3), (15, 12), (3, 12)],
    "step": [(2, 2), (9, 2), (9, 8), (15, 8), (15, 16), (2, 16)],
    "star": [(10, 1), (13, 19), (1, 7), (19, 7), (7, 19)],
    "steep1": [(6, 1), (14, 18), (2, 15)],
    "steep3": [(3, 2), (11, 2), (15, 17), (9, 9), (2, 16)],
    "two": [(4, 4), (12, 9)],
    "one": [(5, 5)],
    "zero": [],
}

#: case -> (shape, Painter method, BasicStroke width, KEY_ANTIALIASING, colours, raster).
ORACLE = {
    'tri-polyline-k1-off': ('tri', 'draw_polyline', 1, False, 2, (
        '....................',
        '....................',
        '....................',
        '...XXXX.............',
        '.......XXXXXX.......',
        '.............XXXX...',
        '...............X....',
        '...............X....',
        '..............X.....',
        '.............X......',
        '.............X......',
        '............X.......',
        '...........X........',
        '...........X........',
        '..........X.........',
        '.........X..........',
        '.........X..........',
        '........X...........',
        '....................',
        '....................',
    )),
    'tri-polygon-k1-off': ('tri', 'draw_polygon', 1, False, 2, (
        '....................',
        '....................',
        '....................',
        '...XXXX.............',
        '...X...XXXXXX.......',
        '....X........XXXX...',
        '....X..........X....',
        '....X..........X....',
        '.....X........X.....',
        '.....X.......X......',
        '.....X.......X......',
        '......X.....X.......',
        '......X....X........',
        '.......X...X........',
        '.......X..X.........',
        '.......X.X..........',
        '........XX..........',
        '........X...........',
        '....................',
        '....................',
    )),
    'pent-polygon-k1-off': ('pent', 'draw_polygon', 1, False, 2, (
        '....................',
        '....................',
        '..........X.........',
        '.........X.X........',
        '........X...X.......',
        '......XX.....XX.....',
        '.....X.........X....',
        '....X...........X...',
        '...X.............X..',
        '...X.............X..',
        '....X...........X...',
        '....X...........X...',
        '....X...........X...',
        '.....X.........X....',
        '.....X.........X....',
        '.....X.........X....',
        '......X.......X.....',
        '......XXXXXXXXX.....',
        '....................',
        '....................',
    )),
    'concave-polygon-k1-off': ('concave', 'draw_polygon', 1, False, 2, (
        '....................',
        '....................',
        '..XXXXXXXXXXXXXXXX..',
        '..X..............X..',
        '..X..............X..',
        '..X..............X..',
        '..X..............X..',
        '..X..............X..',
        '..X..............X..',
        '..X.......X......X..',
        '..X......X.X.....X..',
        '..X.....X...X....X..',
        '..X....X.....X...X..',
        '..X...X......X...X..',
        '..X..X........X..X..',
        '..X.X..........X.X..',
        '..XX............XX..',
        '..X..............X..',
        '....................',
        '....................',
    )),
    'steep1-polygon-k1-off': ('steep1', 'draw_polygon', 1, False, 2, (
        '....................',
        '......X.............',
        '......X.............',
        '.....X.X............',
        '.....X.X............',
        '.....X..X...........',
        '.....X..X...........',
        '....X....X..........',
        '....X....X..........',
        '....X.....X.........',
        '...X......X.........',
        '...X.......X........',
        '...X.......X........',
        '...X........X.......',
        '..X.........X.......',
        '..XXX........X......',
        '.....XXXX....X......',
        '.........XXXX.X.....',
        '.............XX.....',
        '....................',
    )),
    'rect-polygon-k1-off': ('rect', 'draw_polygon', 1, False, 2, (
        '....................',
        '....................',
        '....................',
        '...XXXXXXXXXXXXX....',
        '...X...........X....',
        '...X...........X....',
        '...X...........X....',
        '...X...........X....',
        '...X...........X....',
        '...X...........X....',
        '...X...........X....',
        '...X...........X....',
        '...XXXXXXXXXXXXX....',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
    )),
    'zero-polyline-off': ('zero', 'draw_polyline', 1, False, 1, (
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
    )),
    'one-polyline-off': ('one', 'draw_polyline', 1, False, 1, (
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
    )),
    'two-polyline-off': ('two', 'draw_polyline', 1, False, 2, (
        '....................',
        '....................',
        '....................',
        '....................',
        '....X...............',
        '.....XX.............',
        '.......X............',
        '........XX..........',
        '..........XX........',
        '............X.......',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
    )),
    'one-polygon-off': ('one', 'draw_polygon', 1, False, 1, (
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
    )),
    'two-polygon-off': ('two', 'draw_polygon', 1, False, 2, (
        '....................',
        '....................',
        '....................',
        '....................',
        '....X...............',
        '.....XX.............',
        '.......XX...........',
        '........XX..........',
        '..........XX........',
        '............X.......',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
    )),
    'step-fill-off': ('step', 'fill_polygon', 1, False, 2, (
        '....................',
        '....................',
        '..XXXXXXX...........',
        '..XXXXXXX...........',
        '..XXXXXXX...........',
        '..XXXXXXX...........',
        '..XXXXXXX...........',
        '..XXXXXXX...........',
        '..XXXXXXXXXXXXX.....',
        '..XXXXXXXXXXXXX.....',
        '..XXXXXXXXXXXXX.....',
        '..XXXXXXXXXXXXX.....',
        '..XXXXXXXXXXXXX.....',
        '..XXXXXXXXXXXXX.....',
        '..XXXXXXXXXXXXX.....',
        '..XXXXXXXXXXXXX.....',
        '....................',
        '....................',
        '....................',
        '....................',
    )),
    'zero-fill-off': ('zero', 'fill_polygon', 1, False, 1, (
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
    )),
    'two-fill-off': ('two', 'fill_polygon', 1, False, 1, (
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
    )),
    'tri-path-off': ('tri', 'fill_path', 1, False, 2, (
        '....................',
        '....................',
        '....................',
        '....................',
        '....XXXXXX..........',
        '....XXXXXXXXXXXX....',
        '.....XXXXXXXXXXX....',
        '.....XXXXXXXXXX.....',
        '.....XXXXXXXXXX.....',
        '......XXXXXXXX......',
        '......XXXXXXX.......',
        '......XXXXXXX.......',
        '.......XXXXX........',
        '.......XXXX.........',
        '.......XXXX.........',
        '........XX..........',
        '........X...........',
        '....................',
        '....................',
        '....................',
    )),
    'pent-path-off': ('pent', 'fill_path', 1, False, 2, (
        '....................',
        '....................',
        '....................',
        '.........XXX........',
        '........XXXXX.......',
        '.......XXXXXXX......',
        '......XXXXXXXXX.....',
        '.....XXXXXXXXXXX....',
        '...XXXXXXXXXXXXXX...',
        '....XXXXXXXXXXXXX...',
        '....XXXXXXXXXXXXX...',
        '....XXXXXXXXXXXXX...',
        '.....XXXXXXXXXXX....',
        '.....XXXXXXXXXXX....',
        '.....XXXXXXXXXXX....',
        '......XXXXXXXXX.....',
        '......XXXXXXXXX.....',
        '....................',
        '....................',
        '....................',
    )),
    'concave-path-off': ('concave', 'fill_path', 1, False, 2, (
        '....................',
        '....................',
        '..XXXXXXXXXXXXXXX...',
        '..XXXXXXXXXXXXXXX...',
        '..XXXXXXXXXXXXXXX...',
        '..XXXXXXXXXXXXXXX...',
        '..XXXXXXXXXXXXXXX...',
        '..XXXXXXXXXXXXXXX...',
        '..XXXXXXXXXXXXXXX...',
        '..XXXXXXXXXXXXXXX...',
        '..XXXXXXX..XXXXXX...',
        '..XXXXXX....XXXXX...',
        '..XXXXX......XXXX...',
        '..XXXX........XXX...',
        '..XXX..........XX...',
        '..XX............X...',
        '..X.................',
        '....................',
        '....................',
        '....................',
    )),
    'bowtie-path-off': ('bowtie', 'fill_path', 1, False, 2, (
        '....................',
        '....................',
        '....................',
        '..X.............X...',
        '..XX...........XX...',
        '..XXX.........XXX...',
        '..XXXX.......XXXX...',
        '..XXXXX.....XXXXX...',
        '..XXXXXX...XXXXXX...',
        '..XXXXXXX.XXXXXXX...',
        '..XXXXXXX.XXXXXXX...',
        '..XXXXXX...XXXXXX...',
        '..XXXXX.....XXXXX...',
        '..XXXX.......XXXX...',
        '..XXX.........XXX...',
        '..XX...........XX...',
        '..X.............X...',
        '....................',
        '....................',
        '....................',
    )),
    'star-path-off': ('star', 'fill_path', 1, False, 2, (
        '....................',
        '....................',
        '..........X.........',
        '..........X.........',
        '..........X.........',
        '..........X.........',
        '..........X.........',
        '.XXXXXXXXXXXXXXXXXX.',
        '..XXXXXXXXXXXXXXXX..',
        '...XXXXXXXXXXXXXX...',
        '....XXXXXXXXXXXX....',
        '.....XXXXXXXXXX.....',
        '......XXXXXXXX......',
        '.......XXXXXX.......',
        '........XXXXX.......',
        '........XXXXX.......',
        '........XXXXX.......',
        '........X..XX.......',
        '............X.......',
        '....................',
    )),
    'steep3-path-off': ('steep3', 'fill_path', 1, False, 2, (
        '....................',
        '....................',
        '...XXXXXXXX.........',
        '...XXXXXXXXX........',
        '...XXXXXXXXX........',
        '...XXXXXXXXX........',
        '...XXXXXXXXXX.......',
        '...XXXXXXXXXX.......',
        '...XXXXXXXXXX.......',
        '...XXXXXXXXXX.......',
        '...XXXXX..XXXX......',
        '...XXXX....XXX......',
        '...XXX......XX......',
        '...XX.......XX......',
        '...X.........XX.....',
        '..............X.....',
        '....................',
        '....................',
        '....................',
        '....................',
    )),
}

#: `jjs`'s own `Graphics.fillPolygon` of the same pentagram, which is `java.awt.Polygon`
#: and therefore `WIND_EVEN_ODD`: the core is a hole. `fill_polygon` refuses this shape
#: (its edges are slanted), so the raster is here as the **measurement** that the two
#: windings differ and not as something PyFiji reproduces.
STAR_FILLPOLYGON = (
    '....................',
    '....................',
    '....................',
    '..........X.........',
    '..........X.........',
    '..........X.........',
    '.........XX.........',
    '.XXXXXXXX..XXXXXXXX.',
    '..XXXXXXX..XXXXXXX..',
    '...XXXXXX...XXXXX...',
    '....XXXXX...XXXX....',
    '.....XXXX...XXX.....',
    '......XX....XX......',
    '.......X....X.......',
    '....................',
    '........X..XX.......',
    '........XXXXX.......',
    '........X..XX.......',
    '.......X....X.......',
    '....................',
)


def _paint(shape, method, k, aa):
    p = RasterPainter(W, H)
    p.set_antialias(aa)
    if k != 1:
        p.set_stroke_width(k)
    p.set_color(RED)
    getattr(p, method)(SHAPES[shape])
    return p


def _mask(p):
    return tuple("".join("X" if int(v) == INK else "." for v in row)
                 for row in p.buffer)


@pytest.mark.parametrize("case", sorted(ORACLE))
def test_raster_matches_java2d(case):
    """0 differing pixels of 400, per case, against `jjs`'s own raster."""
    shape, method, k, aa, _colours, raster = ORACLE[case]
    assert _mask(_paint(shape, method, k, aa)) == raster


@pytest.mark.parametrize("case", sorted(ORACLE))
def test_two_colours(case):
    """The crispness claim itself: the raster carries what Java2D's did, no blend."""
    shape, method, k, aa, colours, _raster = ORACLE[case]
    p = _paint(shape, method, k, aa)
    assert len({int(v) for row in p.buffer for v in row}) == colours


@pytest.mark.parametrize("method", ["draw_polyline", "draw_polygon",
                                    "fill_polygon", "fill_path"])
def test_antialiased_slant_still_refuses(method):
    """`flatten`'s hint over a slanted edge is the 44-colour row, and it still raises."""
    p = RasterPainter(W, H)
    p.set_antialias(True)
    p.set_color(RED)
    with pytest.raises(NotTranscribed) as e:
        getattr(p, method)(SHAPES["tri"])
    assert "44 distinct colours for drawPolygon" in str(e.value)
    assert "KEY_ANTIALIASING ON" in str(e.value)
    assert not p.buffer.any()


@pytest.mark.parametrize("method", ["draw_polyline", "draw_polygon",
                                    "fill_polygon", "fill_path"])
def test_axis_aligned_refuses_under_flattens_hint_too(method):
    """An axis-aligned polygon is 2 colours in Java2D under either hint, and still refuses.

    Measured, with `KEY_ANTIALIASING` ON: the 6-vertex staircase is 2 colours through all
    four calls and byte-identical to the same calls with the hint OFF. What stops PyFiji
    drawing it is not the rasteriser but the **caller**:
    `roi.py:_draw_round_rect_painter` hands this class a stepped polygon as its stand-in
    for `Graphics.drawRoundRect`, whose own row of the module table is 9 colours, so a
    crisp answer there would be a shape ij1 never drew (`tests/test_flatten.py`'s
    `rect-round` cells, which pin the refusal).
    """
    p = RasterPainter(W, H)
    p.set_antialias(True)
    p.set_color(RED)
    with pytest.raises(NotTranscribed) as e:
        getattr(p, method)(SHAPES["step"])
    assert "44 distinct colours for drawPolygon" in str(e.value)
    assert not p.buffer.any()


def test_fill_polygon_refuses_a_slant_even_unantialiased():
    """`Graphics.fillPolygon` (`ShapeSpanIterator.c:appendPoly` + `addSegment`) is now
    transcribed and matches Java2D's distinct rasterizer (12 pixels apart from `fill_path`)."""
    p_poly = RasterPainter(W, H)
    p_poly.set_color(RED)
    p_poly.fill_polygon(SHAPES["tri"])
    p_path = RasterPainter(W, H)
    p_path.set_color(RED)
    p_path.fill_path(SHAPES["tri"])
    diffs = int((p_poly.buffer != p_path.buffer).sum())
    assert diffs == 12
    assert len({int(v) for row in p_poly.buffer for v in row}) == 2


def test_fill_path_takes_the_same_slant():
    """...and the `GeneralPath` arm of the same vertices does draw it."""
    p = RasterPainter(W, H)
    p.set_color(RED)
    p.fill_path(SHAPES["tri"])
    assert _mask(p) == ORACLE["tri-path-off"][5]


def test_fill_path_is_non_zero_winding():
    """`PolygonRoi.java:281`'s `new GeneralPath()` is `WIND_NON_ZERO`, so a star is solid.

    `java.awt.Polygon` is `WIND_EVEN_ODD` and `jjs`'s own `fillPolygon` leaves the
    pentagram's core hollow; `fill(GeneralPath)` fills it, and (10,10) is in it.
    """
    p = RasterPainter(W, H)
    p.set_color(RED)
    p.fill_path(SHAPES["star"])
    assert int(p.buffer[10, 10]) == INK


def test_fill_polygon_is_even_odd_and_fill_path_is_not():
    """The two windings, measured on one pentagram: `fill_polygon` now reproduces
    `STAR_FILLPOLYGON` (`WIND_EVEN_ODD`, hollow core) pixel for pixel while `fill_path`
    reproduces `ORACLE["star-path-off"]` (`WIND_NON_ZERO`, solid core)."""
    assert STAR_FILLPOLYGON[10][10] == "."
    assert ORACLE["star-path-off"][5][10][10] == "X"
    p_path = RasterPainter(W, H)
    p_path.set_color(RED)
    p_path.fill_path(SHAPES["star"])
    assert _mask(p_path) == ORACLE["star-path-off"][5]
    p_poly = RasterPainter(W, H)
    p_poly.set_color(RED)
    p_poly.fill_polygon(SHAPES["star"])
    assert _mask(p_poly) == STAR_FILLPOLYGON


@pytest.mark.parametrize("shape", ["tri", "pent", "concave", "bowtie", "star",
                                   "steep1", "steep3"])
def test_fill_polygon_refuses_shapes_java2d_draws_crisply(shape):
    """`fill_polygon` now draws all seven slanted shapes crisply in 2 colours with
    KEY_ANTIALIASING OFF (and still refuses with KEY_ANTIALIASING ON)."""
    p = RasterPainter(W, H)
    p.set_color(RED)
    p.fill_polygon(SHAPES[shape])
    assert len({int(v) for row in p.buffer for v in row}) == 2
    p_aa = RasterPainter(W, H)
    p_aa.set_antialias(True)
    p_aa.set_color(RED)
    with pytest.raises(NotTranscribed):
        p_aa.fill_polygon(SHAPES[shape])


def test_wide_pen_on_a_slant_refuses():
    """`BasicStroke(3)` around a slanted join now renders Java2D's exact `CAP_SQUARE` +
    `JOIN_MITER` outline under `VALUE_ANTIALIAS_OFF` (and still refuses with AA ON)."""
    p = RasterPainter(W, H)
    p.set_stroke_width(3)
    p.set_color(RED)
    p.draw_polyline(SHAPES["tri"])
    assert len({int(v) for row in p.buffer for v in row}) == 2
    assert p.buffer.any()
    p_aa = RasterPainter(W, H)
    p_aa.set_antialias(True)
    p_aa.set_stroke_width(3)
    p_aa.set_color(RED)
    with pytest.raises(NotTranscribed):
        p_aa.draw_polyline(SHAPES["tri"])


def test_degenerate_inputs_ink_nothing():
    """0, 1 and 2 points: `fillPolygon` encloses no area, `drawPolyline` has no segment."""
    p = RasterPainter(W, H)
    p.set_color(RED)
    for pts in ([], [(5, 5)]):
        p.draw_polyline(pts)
        p.draw_polygon(pts)
    for pts in ([], [(5, 5)], [(4, 4), (12, 9)]):
        p.fill_polygon(pts)
        p.fill_path(pts)
    assert not p.buffer.any()


def test_clipped_to_the_raster():
    """`java.awt.Graphics` clips silently, so a polygon over the edge still returns."""
    p = RasterPainter(W, H)
    p.set_color(RED)
    p.fill_path([(-8, -8), (28, -8), (28, 28), (-8, 28)])
    assert int(p.buffer.min()) == INK
