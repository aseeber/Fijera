// Java2D's GREYSCALE glyph coverage -- the table `VALUE_TEXT_ANTIALIAS_ON` rasterises
// through, measured by Java2D itself with no Fiji running, no file opened and no window
// shown.
//
// Run:
//   .venv/Scripts/python.exe tools/glyph_grey_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/glyph_grey_reference.js
//   .venv/Scripts/python.exe tools/glyph_grey_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs -- a script whose header names no command line reads as UNMARKED, which
// is the census refusing to guess. Neither lock: this is a bare JVM with one jar on the
// classpath.
//
// Writes `src/pyfiji/ij1/glyph_pixels_grey.txt`, a run-time asset in the shape
// `glyph_pixels.txt` takes; `docs/wayfinder/drawstring-grey-reference.tsv`, which is what
// `pyfiji.raster_painter.RasterPainter.draw_string` is graded against; and
// `docs/wayfinder/glyph-grey-env.tsv`. Findings in `docs/wayfinder/drawstring-rows.md`
// ([#629](https://github.com/aseeber/PyFiji/issues/629)).
//
// WHY A SECOND ATLAS AND NOT A THIRD ARM ON glyph_pixels_reference.js
// ===================================================================
// `glyph_pixels.txt`'s `aa=true` arm is `VALUE_TEXT_ANTIALIAS_LCD_HRGB`, which is what
// `ij.util.Java2.setAntialiasedText` sets (`Java2.java:26`) and what every row reaching
// `ImageProcessor.drawString` therefore gets. Two rows reach Java2D's text through a
// `Graphics2D` instead and never touch that helper: `LutViewer.java:50` names the greyscale
// `VALUE_TEXT_ANTIALIAS_ON` literally, and `ImagePlus.flatten:3233` sets `KEY_ANTIALIASING`
// ON and leaves `KEY_TEXT_ANTIALIASING` at `VALUE_TEXT_ANTIALIAS_DEFAULT`, which follows it
// down to the same greyscale rasteriser. Sub-pixel coverage and greyscale coverage are two
// tables, not two readings of one.
//
// THREE THINGS THE LCD SIBLING HAD TO WORK AROUND AND THIS ONE DOES NOT
// ====================================================================
// All three are measured below rather than assumed, and all three are why this asset is a
// different shape from its sibling rather than a copy of it:
//
//   1. **Every pixel is a grey.** The LCD arm needs a three-level `c` mode because its
//      three channels disagree; `nonGrey` counts the channels that disagree here and is
//      written into the env table.
//   2. **The decoding background is exact.** The LCD blend is gamma-corrected, its faintest
//      coverage level composites over 255 to 255 -- indistinguishable from no coverage --
//      and that atlas has to carry the background it was decoded over (254) as part of the
//      asset. Here a glyph drawn WHITE ON BLACK leaves `255*a/255`, which is `a` with no
//      division to round, so the coverage comes back whatever the compositing rule turns
//      out to be and the asset needs no key background at all.
//   3. **The blend is a formula and not a table**, which is the exact opposite of
//      `text_blend.txt`'s own finding one rasteriser over. `blend` below sweeps every
//      background 0..255 against four candidate formulas and writes each one's worst
//      residual, so the claim is a measurement with a number behind it and the losing
//      candidates are named.
//
// NASHORN, ES5.1 -- no `String.endsWith`, no arrow functions, no `Math.trunc`. Two edges
// cost a run each in the sibling and both apply here: `g.drawString(s, 0, y)` is ambiguous
// between the `(String,int,int)` and `(String,float,float)` overloads because Nashorn hands
// the third argument over as a Double, so the signature is named in brackets; and
// `new Color(v,v,v)` resolves to the **float** constructor for the same reason and throws
// `Color parameter outside of expected range`, so every component is coerced with `| 0`.
var System = Java.type("java.lang.System");
var Font = Java.type("java.awt.Font");
var Color = Java.type("java.awt.Color");
var BufferedImage = Java.type("java.awt.image.BufferedImage");
var RenderingHints = Java.type("java.awt.RenderingHints");
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");
var Random = Java.type("java.util.Random");
var MessageDigest = Java.type("java.security.MessageDigest");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var ATLAS = REPO + "/src/pyfiji/ij1/glyph_pixels_grey.txt";
var GRADE = REPO + "/docs/wayfinder/drawstring-grey-reference.tsv";
var ENV = REPO + "/docs/wayfinder/glyph-grey-env.tsv";

function step(msg) { System.out.println("[glyph-grey] " + msg); }

// Nashorn pays a dynamic dispatch for every `getRGB(x, y)`. One call per image instead.
function raster(bi, w, h) { return bi.getRGB(0, 0, w, h, null, 0, w); }

// #89's rule, and #426's sharpening of it: the witness is the KEY SET and not the size,
// because a class can write a default back into an empty table without having read the file.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
function prefKeys() {
    var t = IJPREFS_FIELD.get(null);
    var out = {}, e = t.keys();
    while (e.hasMoreElements()) out["" + e.nextElement()] = true;
    return out;
}
var PREF_KEYS_BEFORE = prefKeys();

// THE THREE HINT SETTINGS, AND THE TWO THAT MATTER ARE THE TWO THE ROWS SET.
// `showlut` is `LutViewer.java:49-51`: one hint, `KEY_TEXT_ANTIALIASING` ON, with
// `KEY_ANTIALIASING` left at Java2D's own `VALUE_ANTIALIAS_OFF`. `flatten` is
// `ImagePlus.java:3233-3234`: `KEY_ANTIALIASING` ON with the text hint never named, so it
// stays at `VALUE_TEXT_ANTIALIAS_DEFAULT` and follows. `lcd` is `Java2.java:26`, carried
// only so the env table can say how far it is from the other two.
function applyHints(g, mode) {
    if (mode === "showlut") {
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING,
                           RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
    } else if (mode === "flatten") {
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING,
                           RenderingHints.VALUE_ANTIALIAS_ON);
    } else if (mode === "lcd") {
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING,
                           RenderingHints.VALUE_TEXT_ANTIALIAS_LCD_HRGB);
    }
}

function colorOf(rgb) {
    return new Color(((rgb >> 16) & 0xff) | 0, ((rgb >> 8) & 0xff) | 0, (rgb & 0xff) | 0);
}

// `BufferedImage.TYPE_INT_ARGB` is `ImagePlus.flatten:3231`'s own type and the layout
// `pyfiji.raster_painter.RasterPainter.buffer` holds. TYPE_INT_RGB is measured beside it
// in the `surface` group, because `LutViewer.java:48` draws into an `IJ.getInstance()
// .createImage` offscreen rather than into a `BufferedImage` and nothing here can show
// that the two rasterise alike unless it asks.
function render(w, h, type, mode, font, text, x, y, bgRGB, fgRGB) {
    var bi = new BufferedImage(w, h, type);
    var g = bi.createGraphics();
    g.setFont(font);
    applyHints(g, mode);
    g.setColor(colorOf(bgRGB));
    g.fillRect(0, 0, w, h);
    g.setColor(colorOf(fgRGB));
    g["drawString(java.lang.String,int,int)"](text, x | 0, y | 0);
    g.dispose();
    return raster(bi, w, h);
}

var FAMILY = "SansSerif";
var STYLES = [["PLAIN", Font.PLAIN], ["BOLD", Font.BOLD]];
// The sibling's grid, for the sibling's reason -- `ij1/fonts.py` answers `None` outside it
// and the caller raises, so the two atlases having one domain is what lets one rule in that
// module cover both. 12 is `LutViewer.java:51` and `CalibrationBar.java:43`'s default
// `fontSize`; the other four are `HistogramPlot.java:34`, `SurfacePlotter.java:15`,
// `StackLabeler`'s 18 and #571's measured 15, and the overlay's 9.
var SIZES = [9, 12, 14, 15, 18];
var FIRST_CHAR = 32;
var LAST_CHAR = 255;

// ---------------------------------------------------------------------------
// 1. Do the two hint settings resolve to one rasteriser?
// ---------------------------------------------------------------------------
// #629 asks for this in as many words: *prove that the two hint combinations give
// byte-identical rasters, or keep two tables if they don't.* One table only if this is 0.
//
// AND THE LCD ARM IS MEASURED ON BOTH KINDS OF SURFACE, BECAUSE IT IS ONLY LCD ON ONE OF
// THEM. `SurfaceData.canRenderLCDText` requires `getTransparency() == Transparency.OPAQUE`;
// a `TYPE_INT_ARGB` image is `TRANSLUCENT`, so `SunGraphics2D.getTextPipe` quietly falls
// back to the greyscale renderer and `VALUE_TEXT_ANTIALIAS_LCD_HRGB` draws the same pixels
// as `VALUE_TEXT_ANTIALIAS_ON`. That is not a detail: `ImagePlus.flatten:3231` makes
// exactly a `TYPE_INT_ARGB`, so **no overlay element drawn through `flatten` can be LCD
// text whatever hint its drawing code sets**, and `glyph_pixels.txt`'s sub-pixel arm --
// measured on `TYPE_INT_RGB` -- is unreachable from there. The first draft of this script
// measured the LCD arm on `TYPE_INT_ARGB` only and reported 0 differing pixels, which reads
// as *the two rasterisers agree* and is the opposite of what is happening.
var HINT_FONTS = [[Font.PLAIN, 9], [Font.PLAIN, 12], [Font.PLAIN, 14], [Font.PLAIN, 15],
                  [Font.PLAIN, 18], [Font.BOLD, 9], [Font.BOLD, 12], [Font.BOLD, 14],
                  [Font.BOLD, 15], [Font.BOLD, 18]];
var HINT_TEXT = ["0", "2", "5", "255", "e", "W", "@", "8", "g", "%", "1.5", "-12"];
var HINT_BGS = [0, 64, 128, 200, 237, 255];

var hintPixels = 0, hintDiff = 0, surfaceDiff = 0, nonGrey = 0;
var lcdTranslucentDiff = 0, lcdOpaqueDiff = 0, lcdOpaqueNonGrey = 0;
for (var hf = 0; hf < HINT_FONTS.length; hf++) {
    var hfont = new Font(FAMILY, HINT_FONTS[hf][0], HINT_FONTS[hf][1]);
    for (var ht = 0; ht < HINT_TEXT.length; ht++) {
        for (var hb = 0; hb < HINT_BGS.length; hb++) {
            var bgv = HINT_BGS[hb], bgRGB = (bgv << 16) | (bgv << 8) | bgv;
            var A = render(72, 32, BufferedImage.TYPE_INT_ARGB, "showlut", hfont,
                           HINT_TEXT[ht], 4, 24, bgRGB, 0);
            var B = render(72, 32, BufferedImage.TYPE_INT_ARGB, "flatten", hfont,
                           HINT_TEXT[ht], 4, 24, bgRGB, 0);
            var C = render(72, 32, BufferedImage.TYPE_INT_ARGB, "lcd", hfont,
                           HINT_TEXT[ht], 4, 24, bgRGB, 0);
            var D = render(72, 32, BufferedImage.TYPE_INT_RGB, "showlut", hfont,
                           HINT_TEXT[ht], 4, 24, bgRGB, 0);
            var E = render(72, 32, BufferedImage.TYPE_INT_RGB, "lcd", hfont,
                           HINT_TEXT[ht], 4, 24, bgRGB, 0);
            for (var hi = 0; hi < A.length; hi++) {
                hintPixels++;
                var a24 = A[hi] & 0xffffff;
                if (a24 !== (B[hi] & 0xffffff)) hintDiff++;
                if (a24 !== (C[hi] & 0xffffff)) lcdTranslucentDiff++;
                if (a24 !== (D[hi] & 0xffffff)) surfaceDiff++;
                if ((D[hi] & 0xffffff) !== (E[hi] & 0xffffff)) lcdOpaqueDiff++;
                var rr = (a24 >> 16) & 0xff, gg = (a24 >> 8) & 0xff, bb = a24 & 0xff;
                if (rr !== gg || gg !== bb) nonGrey++;
                var er = (E[hi] >> 16) & 0xff, eg = (E[hi] >> 8) & 0xff, eb = E[hi] & 0xff;
                if (er !== eg || eg !== eb) lcdOpaqueNonGrey++;
            }
        }
    }
}
step("hints: showlut vs flatten " + hintDiff + "/" + hintPixels + " differ; lcd on a "
     + "translucent surface " + lcdTranslucentDiff + ", on an opaque one " + lcdOpaqueDiff
     + " (" + lcdOpaqueNonGrey + " non-grey); ARGB vs RGB surface " + surfaceDiff
     + "; non-grey " + nonGrey);

// ---------------------------------------------------------------------------
// 2. The blend: a formula, with the losing candidates named
// ---------------------------------------------------------------------------
// COVERAGE IS RECOVERED WHITE ON BLACK, AND THAT IS NOT THE OBVIOUS CHOICE. Black on white
// looks equivalent and is not: every candidate formula below reduces to `255*a/255` when the
// background is 0 and the ink is 255, which is an exact integer for every `a` and therefore
// cannot round, while `255 - 255*a/255` over white depends on which way the rasteriser
// breaks a tie. The first draft of this script recovered over white and every one of the
// four candidates came back with a worst residual of **1** -- not because the blend is
// non-linear but because the coverage it was fed was off by one wherever the recovery
// rounded. `coverRoundTrip` below counts the pixels where the two recoveries disagree, so
// that is a measurement in the asset rather than a paragraph.
//
// With `a` exact, each candidate is evaluated at every background 0..255 and at four inks
// and its worst residual is recorded. A candidate whose residual is 0 everywhere reproduces
// Java2D's compositing; one that is not is written down with its worst cell so that the next
// reader does not re-try it.
//
//   roundHalfUp   round(bg + (fg-bg)*a/255)          -- Math.round's rule
//   roundHalfEven Python's builtin round, same expression
//   truncDiv      bg + ((fg-bg)*a)/255 truncated     -- the naive integer form
//   mul8          bg + (((fg-bg)*a + 128) >> 8)      -- libawt's MUL8 approximation
var BLEND_FONTS = [[Font.PLAIN, 9], [Font.PLAIN, 12], [Font.PLAIN, 18], [Font.BOLD, 12]];
var BLEND_TEXT = "e@W8g%025";
var BLEND_INKS = [0x000000, 0xffffff, 0xff0000, 0x808080];
var BW = 96, BH = 30, BBASE = 22;

function roundHalfUp(v) { return Math.floor(v + 0.5); }

// Python's builtin, spelled out: ties go to the even integer. Written here because the
// difference between it and `Math.round` is exactly the kind of thing that reproduces every
// pixel of a test string and then misses one on a real row -- `lut_viewer.scaled_x`'s
// docstring is this tree's other instance of it.
function roundHalfEven(v) {
    var fl = Math.floor(v);
    var frac = v - fl;
    if (frac > 0.5) return fl + 1;
    if (frac < 0.5) return fl;
    return (fl % 2 === 0) ? fl : fl + 1;
}

// `MUL8` is libawt's `MultiplyAlpha` -- `(x*y + 127) / 255`, integer. The candidate that
// wins is the one that applies it TWICE and adds, which is `SrcOver` composing a premultiplied
// source over a premultiplied destination rather than interpolating between two colours:
//     out = MUL8(fg, a) + MUL8(bg, MUL8(255, 255-a))
// and `MUL8(255, t)` is `t`, so the second term is `MUL8(bg, 255-a)`. The difference from a
// single rounded lerp is one unit and it is not rare -- `roundHalfUp` is out by one at
// coverage 19 over a background of 1 with a mid-grey ink, which is exactly the sort of cell
// a glyph's edge is made of.
var blendNames = ["roundHalfUp", "roundHalfEven", "truncDiv", "mul8", "srcOverMul8"];
var blendWorst = [0, 0, 0, 0, 0];
var blendWorstAt = ["", "", "", "", ""];
var blendCells = 0;
var coverageSeen = {};
var coverRoundTrip = 0, coverPixels = 0;

for (var bf = 0; bf < BLEND_FONTS.length; bf++) {
    var bfont = new Font(FAMILY, BLEND_FONTS[bf][0], BLEND_FONTS[bf][1]);
    var onBlack = render(BW, BH, BufferedImage.TYPE_INT_ARGB, "showlut", bfont, BLEND_TEXT,
                         2, BBASE, 0x000000, 0xffffff);
    var onWhite = render(BW, BH, BufferedImage.TYPE_INT_ARGB, "showlut", bfont, BLEND_TEXT,
                         2, BBASE, 0xffffff, 0x000000);
    var cover = [];
    for (var ci = 0; ci < onBlack.length; ci++) {
        var a = onBlack[ci] & 0xff;
        cover.push(a);
        coverageSeen[a] = true;
        coverPixels++;
        if ((255 - (onWhite[ci] & 0xff)) !== a) coverRoundTrip++;
    }
    for (var ik = 0; ik < BLEND_INKS.length; ik++) {
        var ink = BLEND_INKS[ik];
        for (var bg = 0; bg < 256; bg++) {
            var got = render(BW, BH, BufferedImage.TYPE_INT_ARGB, "showlut", bfont,
                             BLEND_TEXT, 2, BBASE, (bg << 16) | (bg << 8) | bg, ink);
            for (var pi = 0; pi < got.length; pi++) {
                var cov = cover[pi];
                for (var ch = 0; ch < 3; ch++) {
                    var sh = ch * 8;
                    var f = (ink >> sh) & 0xff;
                    var out = (got[pi] >> sh) & 0xff;
                    var exact = bg + (f - bg) * cov / 255.0;
                    var cand = [roundHalfUp(exact),
                                roundHalfEven(exact),
                                bg + (((f - bg) * cov / 255) | 0),
                                bg + (((f - bg) * cov + 128) >> 8),
                                (((f * cov + 127) / 255) | 0)
                                    + (((bg * (255 - cov) + 127) / 255) | 0)];
                    blendCells++;
                    for (var cc = 0; cc < cand.length; cc++) {
                        var d = Math.abs(cand[cc] - out);
                        if (d > blendWorst[cc]) {
                            blendWorst[cc] = d;
                            blendWorstAt[cc] = "size=" + BLEND_FONTS[bf][1] + " ink="
                                + ink + " bg=" + bg + " a=" + cov + " got=" + out
                                + " said=" + cand[cc];
                        }
                    }
                }
            }
        }
    }
    step("blend " + BLEND_FONTS[bf][0] + "/" + BLEND_FONTS[bf][1] + " done");
}
var blendReport = [];
for (var brn = 0; brn < blendNames.length; brn++)
    blendReport.push(blendNames[brn] + "=" + blendWorst[brn]);
step("blend: " + blendCells + " cells, worst residuals " + blendReport.join(" "));

// ---------------------------------------------------------------------------
// 3. The atlas: one glyph at a time, decoded over white
// ---------------------------------------------------------------------------
var GW = 96, GH = 72, PEN_X = 32, PEN_Y = 48;
var HEX = "0123456789abcdef";
function hex2(v) { return HEX.charAt((v >> 4) & 0xf) + HEX.charAt(v & 0xf); }

var atlasRows = [], atlasChars = 0, clipped = 0, atlasNonGrey = 0;

for (var si = 0; si < SIZES.length; si++) {
    for (var ti = 0; ti < STYLES.length; ti++) {
        var font = new Font(FAMILY, STYLES[ti][1], SIZES[si]);
        var tokens = [];
        for (var cp = FIRST_CHAR; cp <= LAST_CHAR; cp++) {
            atlasChars++;
            var rast = render(GW, GH, BufferedImage.TYPE_INT_ARGB, "showlut", font,
                              String.fromCharCode(cp), PEN_X, PEN_Y, 0x000000, 0xffffff);
            var x0 = GW, y0 = GH, x1 = -1, y1 = -1;
            for (var yy = 0; yy < GH; yy++) {
                var rowoff = yy * GW;
                for (var xx = 0; xx < GW; xx++) {
                    var p = rast[rowoff + xx];
                    var r = (p >> 16) & 0xff, g2 = (p >> 8) & 0xff, b3 = p & 0xff;
                    if (r !== g2 || g2 !== b3) atlasNonGrey++;
                    if ((p & 0xffffff) !== 0) {
                        if (xx < x0) x0 = xx;
                        if (xx > x1) x1 = xx;
                        if (yy < y0) y0 = yy;
                        if (yy > y1) y1 = yy;
                    }
                }
            }
            if (x1 < 0) { tokens.push("-"); continue; }
            if (x0 === 0 || y0 === 0 || x1 === GW - 1 || y1 === GH - 1) clipped++;
            var w = x1 - x0 + 1, h = y1 - y0 + 1, buf = [];
            for (var ry = y0; ry <= y1; ry++) for (var rx = x0; rx <= x1; rx++)
                buf.push(hex2(rast[ry * GW + rx] & 0xff));
            tokens.push((x0 - PEN_X) + "," + (y0 - PEN_Y) + "," + w + "," + h + ":"
                        + buf.join(""));
        }
        atlasRows.push([STYLES[ti][0], SIZES[si], FIRST_CHAR, tokens.join("|")].join("\t"));
        step("atlas " + STYLES[ti][0] + " " + SIZES[si] + " done");
    }
}

// ---------------------------------------------------------------------------
// 4. Does it decompose? Whole strings, drawn both ways, diffed per pixel.
// ---------------------------------------------------------------------------
// A per-character atlas is only enough for a string if Java2D composites glyphs
// independently at integer origins. The LCD sibling had to ask because an LCD filter kernel
// spans its neighbours; this arm has no such kernel, which is a reason to expect the answer
// and not a reason to skip the question.
var ALPHABET = "0123456789.-+Ee (){}[]:/\u00b5mAVWgilo%@#";
var decomposed = 0, decomposeBad = 0;

function drawPieces(font, s, w, h, x, y, bgRGB, fgRGB) {
    var bi = new BufferedImage(w, h, BufferedImage.TYPE_INT_ARGB);
    var g = bi.createGraphics();
    g.setFont(font);
    applyHints(g, "showlut");
    g.setColor(colorOf(bgRGB));
    g.fillRect(0, 0, w, h);
    g.setColor(colorOf(fgRGB));
    var fm = g.getFontMetrics(font), pen = x;
    for (var i = 0; i < s.length; i++) {
        g["drawString(java.lang.String,int,int)"](s.charAt(i), pen | 0, y | 0);
        pen += fm.charWidth(s.charCodeAt(i));
    }
    g.dispose();
    return raster(bi, w, h);
}

for (var ds = 0; ds < SIZES.length; ds++) {
    for (var dt = 0; dt < STYLES.length; dt++) {
        var dfont = new Font(FAMILY, STYLES[dt][1], SIZES[ds]);
        var rng = new Random(6290 + ds * 131 + dt * 17);
        for (var k = 0; k < 150; k++) {
            var n = 1 + rng.nextInt(14), str = "";
            for (var j = 0; j < n; j++)
                str += ALPHABET.charAt(rng.nextInt(ALPHABET.length()));
            var dw = 24 + 12 * n, dh = 40;
            var P = render(dw, dh, BufferedImage.TYPE_INT_ARGB, "showlut", dfont, str,
                           4, 28, 0xffffff, 0x000000);
            var Q = drawPieces(dfont, str, dw, dh, 4, 28, 0xffffff, 0x000000);
            decomposed++;
            for (var vi = 0; vi < P.length; vi++)
                if ((P[vi] & 0xffffff) !== (Q[vi] & 0xffffff)) { decomposeBad++; break; }
        }
    }
}
step("decompose: " + decomposeBad + "/" + decomposed + " strings differ");

// ---------------------------------------------------------------------------
// 5. The grading set: whole strings, both hint settings, four inks, five backgrounds
// ---------------------------------------------------------------------------
// This is what `tools/glyph_grey_survey.py --compare` and `tests/test_glyph_grey.py` drive
// `RasterPainter` against. The digest is over the whole raster as packed ARGB, four
// big-endian bytes per pixel, so the background and the clip are inside the answer as well
// as the glyphs.
function sha256OfInts(vals) {
    var md = MessageDigest.getInstance("SHA-256");
    for (var i = 0; i < vals.length; i++) {
        var v = vals[i] | 0;
        md.update((v >> 24) & 0xff); md.update((v >> 16) & 0xff);
        md.update((v >> 8) & 0xff); md.update(v & 0xff);
    }
    var d = md.digest(), out = "";
    for (var j = 0; j < 4; j++) {
        var bv = d[j] & 0xff;
        out += (bv < 16 ? "0" : "") + java.lang.Integer.toHexString(bv);
    }
    return out;
}

function rgbTriple(rgb) {
    return ((rgb >> 16) & 0xff) + "," + ((rgb >> 8) & 0xff) + "," + (rgb & 0xff);
}

// `"0"`, `"255"` and `"255"` are `LutViewer.java:116-118` exactly; the rest are what a
// `Calibration Bar...` label and a `TextRoi` reach at this face.
var GRADE_STRINGS = ["0", "255", "1.5", "-12.5", "65535", "0.00", "AVWAWA", "g",
                     " ", "Wj", "100 \u00b5m"];
var GRADE_MODES = [["showlut", "false", "true"], ["flatten", "true", "default"]];
var GRADE_BGS = [0xffffff, 0x000000, 0xc8c8c8, 0x4080ff];
var GRADE_FGS = [0x000000, 0xffffff, 0xff0000];
var GW2 = 120, GH2 = 40, GX = 6, GY = 28;

var gradeRows = [];
for (var gm = 0; gm < GRADE_MODES.length; gm++) {
    for (var gs = 0; gs < SIZES.length; gs++) {
        for (var gt = 0; gt < STYLES.length; gt++) {
            var gfont = new Font(FAMILY, STYLES[gt][1], SIZES[gs]);
            for (var gi = 0; gi < GRADE_STRINGS.length; gi++) {
                var gb = GRADE_BGS[(gi + gs) % GRADE_BGS.length];
                var gf = GRADE_FGS[(gi + gt) % GRADE_FGS.length];
                var px = render(GW2, GH2, BufferedImage.TYPE_INT_ARGB, GRADE_MODES[gm][0],
                                gfont, GRADE_STRINGS[gi], GX, GY, gb, gf);
                var ints = [];
                for (var q = 0; q < px.length; q++) ints.push(px[q] | 0);
                gradeRows.push([STYLES[gt][0], SIZES[gs], GRADE_MODES[gm][1],
                                GRADE_MODES[gm][2], rgbTriple(gb), rgbTriple(gf),
                                GX, GY, GW2, GH2, GRADE_STRINGS[gi],
                                sha256OfInts(ints)].join("\t"));
            }
        }
    }
}
step("grade " + gradeRows.length + " rows");

// A second grading group: the three strings `Show LUT` draws, at the coordinates it draws
// them, on the white its `fillRect` leaves. Narrow on purpose -- it is the row's own text,
// so a failure here is the row failing rather than the atlas failing in general.
var LUT_STRINGS = [["0", 31, 177], ["255", 281, 177], ["255", 7, 24]];
var lutFont = new Font(FAMILY, Font.PLAIN, 12);
for (var ls = 0; ls < LUT_STRINGS.length; ls++) {
    var lpx = render(326, 188, BufferedImage.TYPE_INT_ARGB, "showlut", lutFont,
                     LUT_STRINGS[ls][0], LUT_STRINGS[ls][1], LUT_STRINGS[ls][2],
                     0xffffff, 0x000000);
    var lints = [];
    for (var lq = 0; lq < lpx.length; lq++) lints.push(lpx[lq] | 0);
    gradeRows.push(["PLAIN", 12, "false", "true", rgbTriple(0xffffff), rgbTriple(0x000000),
                    LUT_STRINGS[ls][1], LUT_STRINGS[ls][2], 326, 188,
                    LUT_STRINGS[ls][0], sha256OfInts(lints)].join("\t"));
}

// ---------------------------------------------------------------------------
// 6. Write
// ---------------------------------------------------------------------------
function writer(path) {
    return new BufferedWriter(new OutputStreamWriter(new FileOutputStream(path), "UTF-8"));
}

var wa = writer(ATLAS);
wa.write("# Java2D GREYSCALE glyph coverage, measured. Written by\n");
wa.write("# tools/glyph_grey_reference.js; graded by tools/glyph_grey_survey.py --compare\n");
wa.write("# and tests/test_glyph_grey.py; read by ij1/fonts.py.\n");
wa.write("#\n");
wa.write("# THE SIBLING OF glyph_pixels.txt AND NOT A REPLACEMENT FOR IT. That atlas is\n");
wa.write("# VALUE_TEXT_ANTIALIAS_LCD_HRGB, the hint ij.util.Java2.setAntialiasedText sets\n");
wa.write("# (Java2.java:26) and every ImageProcessor.drawString caller therefore gets. This\n");
wa.write("# one is VALUE_TEXT_ANTIALIAS_ON, which two rows reach through a Graphics2D\n");
wa.write("# instead: LutViewer.java:50 names it, and ImagePlus.flatten:3233 sets\n");
wa.write("# KEY_ANTIALIASING ON and leaves the text hint deferring to it. Measured\n");
wa.write("# " + hintDiff + " of " + hintPixels + " pixels differing between those two\n");
wa.write("# settings, so they are one rasteriser and this is one table.\n");
wa.write("#\n");
wa.write("# AND THE LCD HINT IS ONLY LCD ON AN OPAQUE SURFACE.\n");
wa.write("# SurfaceData.canRenderLCDText requires getTransparency()==OPAQUE, so on a\n");
wa.write("# TYPE_INT_ARGB image SunGraphics2D.getTextPipe falls back to the greyscale\n");
wa.write("# renderer: VALUE_TEXT_ANTIALIAS_LCD_HRGB there differs from\n");
wa.write("# VALUE_TEXT_ANTIALIAS_ON in " + lcdTranslucentDiff + " of " + hintPixels
         + " pixels, and on a\n");
wa.write("# TYPE_INT_RGB one in " + lcdOpaqueDiff + " (" + lcdOpaqueNonGrey + " of them\n");
wa.write("# with their three channels disagreeing). ImagePlus.flatten:3231 makes a\n");
wa.write("# TYPE_INT_ARGB, so no overlay element drawn through flatten is LCD text\n");
wa.write("# whatever hint its drawing code sets.\n");
wa.write("#\n");
wa.write("# COVERAGE IS A BYTE AND NOT A LEVEL INDEX, which is where this asset parts\n");
wa.write("# company with its sibling's encoding. The LCD rasteriser emits 8 distinct\n");
wa.write("# coverage curves, so one base-36 digit indexes a row of text_blend.txt; the\n");
wa.write("# greyscale one emits " + Object.keys(coverageSeen).length + " distinct values\n");
wa.write("# over the probe set, which no single character can index. So each pixel is two\n");
wa.write("# hex digits of coverage, 00..ff, and there is no blend table at all --\n");
wa.write("#\n");
wa.write("# THE BLEND IS A FORMULA, AND IT IS NOT A ROUNDED LERP. Measured over "
         + blendCells + "\n");
wa.write("# (coverage, background, channel) cells at four inks and every background\n");
wa.write("# 0..255, the rule that reproduces every one of them is libawt's MultiplyAlpha\n");
wa.write("# applied TWICE and summed -- SrcOver over premultiplied operands:\n");
wa.write("#     MUL8(x,y) = (x*y + 127) / 255            integer\n");
wa.write("#     out       = MUL8(fg, a) + MUL8(bg, 255 - a)\n");
wa.write("# Worst residuals, measured: ");
for (var bh = 0; bh < blendNames.length; bh++)
    wa.write(blendNames[bh] + "=" + blendWorst[bh] + (bh === blendNames.length - 1
             ? ".\n" : ", "));
wa.write("# The four that lost are named so the next reader does not re-try them; each is\n");
wa.write("# out by one on cells a glyph's edge is made of. text_blend.txt's own header\n");
wa.write("# says the opposite about the LCD arm, where Java2D gamma-corrects and no power\n");
wa.write("# law fits: these are two rasterisers and this is the measurement that says so.\n");
wa.write("#\n");
wa.write("# AND THERE IS NO KEY BACKGROUND, because the decoding needs none. The sibling\n");
wa.write("# decodes over 254: its faintest level composites over 255 to 255, exactly as no\n");
wa.write("# coverage does, so white loses it and the asset has to carry the number it was\n");
wa.write("# decoded over. Here a glyph drawn WHITE ON BLACK leaves 255*a/255 under every\n");
wa.write("# candidate above -- an exact integer with nothing to round -- so the coverage\n");
wa.write("# below is Java2D's own mask and not a value recovered through a blend.\n");
wa.write("# Measured: " + coverRoundTrip + " of " + coverPixels + " probe pixels where\n");
wa.write("# the black-on-white recovery disagrees with it.\n");
wa.write("#\n");
wa.write("# One row per (style, size). `glyphs` is one token per code point from firstChar\n");
wa.write("# upward, contiguous, `|`-separated: `-` for a glyph that rasterises to nothing,\n");
wa.write("# else `x,y,w,h:coverage`. x,y are the ink box's top-left RELATIVE TO THE PEN at\n");
wa.write("# the baseline. `coverage` is two hex digits per pixel, row-major.\n");
wa.write("style\tsize\tfirstChar\tglyphs\n");
for (var ar = 0; ar < atlasRows.length; ar++) { wa.write(atlasRows[ar] + "\n"); wa.flush(); }
wa.close();

var wg = writer(GRADE);
wg.write("style\tsize\tshape_aa\ttext_aa\tbg\tfg\tx\ty\tw\th\tstring\tpx\n");
for (var gr = 0; gr < gradeRows.length; gr++) { wg.write(gradeRows[gr] + "\n"); wg.flush(); }
wg.close();

var PREF_KEYS_AFTER = prefKeys();
var foreign = [];
for (var pk in PREF_KEYS_AFTER) if (!PREF_KEYS_BEFORE[pk]) foreign.push(pk);

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("instrument", "jjs (bundled Zulu 8 JRE), no Fiji running");
envRow("family", FAMILY);
envRow("firstChar", FIRST_CHAR);
envRow("lastChar", LAST_CHAR);
envRow("sizes", SIZES.join(","));
envRow("styles", STYLES.length);
envRow("hint.pixels", hintPixels);
envRow("hint.showlutVsFlatten", hintDiff);
envRow("hint.lcdOnTranslucentVsGrey", lcdTranslucentDiff);
envRow("hint.lcdOnOpaqueVsGrey", lcdOpaqueDiff);
envRow("hint.lcdOnOpaqueNonGrey", lcdOpaqueNonGrey);
envRow("hint.argbVsRgbSurface", surfaceDiff);
envRow("hint.nonGrey", nonGrey);
envRow("atlas.rows", atlasRows.length);
envRow("atlas.chars", atlasChars);
envRow("atlas.clipped", clipped);
envRow("atlas.nonGrey", atlasNonGrey);
envRow("blend.cells", blendCells);
envRow("blend.coverageValues", Object.keys(coverageSeen).length);
envRow("blend.coverPixels", coverPixels);
envRow("blend.coverRoundTrip", coverRoundTrip);
for (var bn = 0; bn < blendNames.length; bn++) {
    envRow("blend.residual." + blendNames[bn], blendWorst[bn]);
    envRow("blend.worstCell." + blendNames[bn], blendWorstAt[bn] === "" ? "-"
           : blendWorstAt[bn]);
}
envRow("decompose.tested", decomposed);
envRow("decompose.failed", decomposeBad);
envRow("grade.rows", gradeRows.length);
envRow("prefs.keysBefore", Object.keys(PREF_KEYS_BEFORE).length);
envRow("prefs.keysAfter", Object.keys(PREF_KEYS_AFTER).length);
envRow("prefs.foreign", foreign.length === 0 ? "-" : foreign.join(","));
envRow("ij.instance", IJ.getInstance() !== null);
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());

var we = writer(ENV);
we.write("key\tvalue\n");
for (var ei = 0; ei < env.length; ei++) { we.write(env[ei] + "\n"); we.flush(); }
we.close();

step("atlas " + atlasRows.length + " rows, grade " + gradeRows.length + " rows, "
     + "decompose " + decomposeBad + "/" + decomposed);
System.exit(0);
