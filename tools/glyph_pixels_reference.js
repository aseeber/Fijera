// The PIXELS of every glyph ij1 can draw a string with, and the arithmetic that composites
// them onto an image -- measured by Java2D itself with no Fiji running, no file opened and
// no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/glyph_pixels_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/glyph_pixels_reference.js
//   .venv/Scripts/python.exe tools/glyph_pixels_survey.py --check
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs -- a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess. Neither lock: this is a bare JVM with one jar on the
// classpath.
//
// Writes `src/pyfiji/ij1/glyph_pixels.txt` and `src/pyfiji/ij1/text_blend.txt`, two
// **run-time assets** in the shape `font_advances.txt` and `glyph_ink.txt` take for the same
// reason; `docs/wayfinder/drawstring-reference.tsv`, which is what the port's `drawString` is
// graded against; and `docs/wayfinder/glyph-pixels-env.tsv`.
// Findings in `docs/wayfinder/drawstring-rows.md`
// ([#563](https://github.com/aseeber/PyFiji/issues/563)).
//
// THE THIRD TABLE, AND WHAT THE FIRST TWO COULD NOT SAY
// ====================================================
// `font_advances.txt` is how far the pen moves. `glyph_ink.txt` is the box the ink lands in.
// Neither says which pixels inside that box are inked, and `ImageProcessor.drawString`
// (`ImageProcessor.java:1425-1435`, into `drawString2` at `:1439-1467`) needs exactly that:
// it draws the string into a `BufferedImage` through a `Graphics2D` and copies the result
// back. Five menu rows end in a digest of pixels that include text, so a near miss is a miss.
//
// IT DECOMPOSES, AND THAT IS THE MEASUREMENT THIS SCRIPT EXISTS TO TAKE
// ====================================================================
// A per-character table is only enough for a string if Java2D composites glyphs
// independently at integer origins. `glyph_ink.txt` measured that for the *boxes*; this
// measures it for the *pixels*, which is a strictly stronger claim and was not safe to
// assume -- the antialiased arm resolves to `VALUE_TEXT_ANTIALIAS_LCD_HRGB`
// (`Java2.java:26`), and an LCD filter kernel spans its neighbours, so adjacent glyphs could
// have bled into each other. The `decompose` group draws whole strings both ways and diffs
// every pixel; it is 0 differing pixels on the pinned target and `--check` refuses the asset
// if it is ever not.
//
// THE COVERAGE IS QUANTISED, AND THAT IS WHAT MAKES THE ASSET SMALL
// ================================================================
// Java2D does not hand out a glyph's coverage, so it is recovered from what the glyph draws.
// Rendering one glyph over all 256 backgrounds gives each subpixel a 256-long curve, and the
// number of DISTINCT curves is the number of coverage levels the rasterizer can emit. It is
// derived below rather than assumed -- a scratch probe at PLAIN 12 found eight, and found
// the same eight in `e` and in `W`, but that is two glyphs at one size and this script
// re-derives it over the whole grid.
//
// THE BLEND IS A TABLE AND NOT A FORMULA, WHICH IS font_advances.txt's OWN FINDING ONE LEVEL
// DOWN. `drawString2`'s antialiased arm composites the glyph over the CROPPED DESTINATION
// (`:1458-1462`), so reproducing it needs the blend as well as the coverage. The blend is not
// linear in the background -- Java2D gamma-corrects LCD text -- and no power law fits it: a
// scratch sweep of gamma from 1.0 to 2.2 left a worst residual of 4 at every gamma tried.
// So `text_blend.txt` ships the arithmetic as measured values.
//
// THE FOREGROUND IS BLACK AND THE ASSET SAYS SO. Every row that reaches `drawString` on the
// pinned target draws black ink (`HistogramPlot.java:242`, `SurfacePlotter.java:266` and
// `:394`), so the blend is measured for a black foreground over all 256 backgrounds, which is
// complete for those rows and for nothing else. A caller with another ink colour gets a
// refusal naming this file, by #18's rule that a missing row is not the nearest one.
//
// NASHORN, ES5.1 -- no `String.endsWith`, no arrow functions, no `Math.trunc`, and a JS
// array is not a Java one (`Java.to`). Two edges cost a run each here and both are in
// `docs/agents/measuring.md` §1: `g.drawString(s, 0, h - descent)` is ambiguous between the
// `(String,int,int)` and `(String,float,float)` overloads because Nashorn hands the third
// argument over as a Double, so the signature is named in brackets; and `new Color(v,v,v)`
// resolves to the **float** constructor for the same reason and throws
// `Color parameter outside of expected range`, so every component is coerced with `| 0`.
var System = Java.type("java.lang.System");
var Font = Java.type("java.awt.Font");
var Color = Java.type("java.awt.Color");
var BufferedImage = Java.type("java.awt.image.BufferedImage");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var Java2 = Java.type("ij.util.Java2");
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");
var Random = Java.type("java.util.Random");
var MessageDigest = Java.type("java.security.MessageDigest");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var ATLAS = REPO + "/src/pyfiji/ij1/glyph_pixels.txt";
var BLEND = REPO + "/src/pyfiji/ij1/text_blend.txt";
var GRADE = REPO + "/docs/wayfinder/drawstring-reference.tsv";
var ENV = REPO + "/docs/wayfinder/glyph-pixels-env.tsv";

function step(msg) { System.out.println("[glyph-pixels] " + msg); }

// Nashorn pays a dynamic dispatch for every `getRGB(x, y)`, and this script would take
// tens of millions of them. `getRGB(x,y,w,h,array,offset,scansize)` is one call per image.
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

// THE DOMAIN IS NARROWER THAN ITS TWO SIBLINGS, DELIBERATELY. `font_advances.txt` and
// `glyph_ink.txt` carry 19 sizes because a box is four integers; a glyph's pixels are three
// coverage levels per pixel of that box, which is three orders of magnitude more, so the
// grid here is the sizes the rows that actually RASTERIZE text reach:
//   12  HistogramPlot.java:34 (`Histogram`, `Distribution...`)
//   14  SurfacePlotter.java:15 (`Surface Plot...`)
//   18  StackLabeler's shipped default (`Label...`)
//    9  ij1/fonts.py's SMALL_FONT_SIZE, the overlay/ROI size
// `ij1/fonts.py` returns None outside it and the caller raises, which is the same contract
// the other two tables have; the difference is only where the edge is.
//
// 15 IS #571's, AND IT IS A CORRECTION TO THE LINE ABOVE IT RATHER THAN AN ADDITION.
// 18 is `StackLabeler.java:19`'s `private static int fontSize = 18` and is the size that row
// draws at when nothing is selected -- but `showDialog:50-55` reseeds `x`, `y` and `fontSize`
// off `imp.getProcessor().getRoi()` whenever the selection is smaller than the image, and
// `command-effects.tsv:191` -- the ONLY committed evidence of what this row puts on a pixel --
// sets `roi=32,32,16,16` in its `pre_` column on both specimens. `(int)((16 - 1.10526)/0.934211)`
// is 15, measured at `stack-labeler-reference.tsv`'s `seed` group (`roi=32,32,16,16 | fontSize
// = 15`). So the shipped default is the one size that row's own reference never draws, and a
// grid picked off the field declaration covered every size but the graded one.
//
// 24 IS #370's, AND IT IS A LITERAL IN THE ONLY ROW THAT REACHES IT.
// `HyperStackMaker.java:119-120` is `new Font("SansSerif",Font.PLAIN,24)` followed by
// `ip.setFont(font)`, and `:131`'s `ip.drawString(text, 5, yloc+27)` rasterises at that size
// into every plane of `File > New > Hyperstack...` with `Label images` ticked. No dialog, no
// preference and no roi reseeds it -- unlike 15 above, this size cannot move, so the grid
// grows by exactly one entry. BOLD is measured alongside PLAIN because every other size here
// carries both styles and `fonts.glyph_pixels` is keyed on the pair.
var SIZES = [9, 12, 14, 15, 18, 24];
var STYLES = [["PLAIN", Font.PLAIN], ["BOLD", Font.BOLD]];
var FIRST_CHAR = 32;
var LAST_CHAR = 255;
var FAMILY = "SansSerif";

var AA_FIELD = ImageProcessor.class.getDeclaredField("antialiasedText");
AA_FIELD.setAccessible(true);

// ---------------------------------------------------------------------------
// 1. The blend: how a coverage level, a background and a black ink make a pixel
// ---------------------------------------------------------------------------
// One glyph over all 256 backgrounds gives each subpixel a 256-long curve. Distinct curves
// are distinct coverage levels. Several glyphs at several sizes are swept so the level set
// is the rasterizer's and not one letter's.
var PROBE_W = 40, PROBE_H = 28, PROBE_BASE = 20;

function renderProbe(font, aa, text, bg, fg) {
    var bi = new BufferedImage(PROBE_W, PROBE_H, BufferedImage.TYPE_INT_RGB);
    var g = bi.createGraphics();
    g.setFont(font);
    Java2.setAntialiasedText(g, aa);
    g.setColor(new Color(bg | 0, bg | 0, bg | 0));
    g.fillRect(0, 0, PROBE_W, PROBE_H);
    g.setColor(new Color(fg | 0, fg | 0, fg | 0));
    g["drawString(java.lang.String,int,int)"](text, 2, PROBE_BASE | 0);
    g.dispose();
    return bi;
}

var PROBE_TEXT = ["e", "W", "@", "8", "g", "%"];
var PROBE_FONTS = [[Font.PLAIN, 9], [Font.PLAIN, 12], [Font.PLAIN, 14],
                   [Font.PLAIN, 18], [Font.BOLD, 12], [Font.BOLD, 18]];

// A SUBPIXEL'S LEVEL CANNOT BE READ OFF A WHITE BACKGROUND, AND THAT COST A RUN.
// The obvious key is what the glyph draws over white, and it is wrong: the FAINTEST
// non-zero coverage level composites over 255 to 255, exactly as no coverage does, so a
// white key silently merges it into level 0 and the atlas loses it. That level is not
// invisible everywhere -- over a background of 200 it leaves 199 -- which is how it was
// caught, and only because the grading staged a two-tone background: `drawString`
// reproduced every pixel of every string drawn on white, and was out by one on the single
// row of each box that crossed onto the grey band.
//
// The evidence was already on the bench and unread. The scratch probe that preceded this
// script counted EIGHT levels by keying on the whole 256-long curve; the first version of
// this script keyed on white and counted seven. The missing one is exactly this, and the
// disagreement between the two counts was the finding.
//
// So subpixels are classified by their output at SEVERAL backgrounds, a separating
// background is SEARCHED FOR rather than assumed, and `levelsFit` refuses the run if none
// separates every level. `keyBackground` is written into the table, because that is what
// the atlas was decoded with and a reader of the atlas needs it to decode anything else.
var CLASS_BGS = [0, 32, 64, 96, 128, 160, 200, 224, 255];

// TWO FOREGROUNDS, BECAUSE TWO ARE WHAT THE ROWS DRAW. Black is the common case
// (`HistogramPlot.java:242`, `SurfacePlotter.java:266`, `:394`); white is
// `SurfacePlotter.java:268`, the arm `Fill Plot Background with Black` takes, which
// `docs/wayfinder/surface-plotter-reference.tsv`'s `plot/axisblack` already has a digest
// for. A coverage LEVEL is a property of the glyph and not of the ink, so the levels are
// classified once with black and each level's representative subpixel is then swept again
// with white -- one more table over the same levels rather than a second atlas.
var FGS = [0, 255];

var levels = [[], []];          // levels[aa][i] = 256 outputs, BLACK ink
var levelsWhite = [[], []];     // the same levels, WHITE ink
var byKey = [{}, {}];           // byKey[aa][outputAtKeyBackground] = level index
var keyBg = [-1, -1];
var blendConflicts = 0;

for (var aai = 0; aai < 2; aai++) {
    var aaFlag = (aai === 1);
    var curveFor = {};           // class key -> array of 256 outputs
    for (var pf = 0; pf < PROBE_FONTS.length; pf++) {
        var pfont = new Font(FAMILY, PROBE_FONTS[pf][0], PROBE_FONTS[pf][1]);
        for (var pt = 0; pt < PROBE_TEXT.length; pt++) {
            // classify every subpixel by what it does at nine backgrounds
            var probes = [];
            for (var ci = 0; ci < CLASS_BGS.length; ci++)
                probes.push(raster(renderProbe(pfont, aaFlag, PROBE_TEXT[pt],
                                              CLASS_BGS[ci], 0),
                                   PROBE_W, PROBE_H));
            var rep = {};        // class key -> [pixelIndex, channelShift]
            for (var i = 0; i < probes[0].length; i++) {
                for (var c = 0; c < 3; c++) {
                    var sh = c * 8, parts = [];
                    for (var pi = 0; pi < probes.length; pi++)
                        parts.push((probes[pi][i] >> sh) & 0xff);
                    var ck = parts.join(",");
                    if (rep[ck] === undefined) rep[ck] = [i, sh];
                }
            }
            var wanted = Object.keys(rep);
            for (var fi = 0; fi < FGS.length; fi++) {
                var fg = FGS[fi];
                var acc = {};
                for (var wi2 = 0; wi2 < wanted.length; wi2++) acc[wanted[wi2]] = [];
                for (var bg = 0; bg < 256; bg++) {
                    var rast = raster(renderProbe(pfont, aaFlag, PROBE_TEXT[pt], bg, fg),
                                      PROBE_W, PROBE_H);
                    for (var wj = 0; wj < wanted.length; wj++) {
                        var r0 = rep[wanted[wj]];
                        acc[wanted[wj]].push((rast[r0[0]] >> r0[1]) & 0xff);
                    }
                }
                for (var wk = 0; wk < wanted.length; wk++) {
                    var key = fg + "|" + wanted[wk], curve = acc[wanted[wk]];
                    if (curveFor[key] === undefined) curveFor[key] = curve;
                    else {
                        // the same nine-background signature must mean the same curve,
                        // whichever glyph and whichever size produced it -- checked
                        for (var cq = 0; cq < 256; cq++)
                            if (curveFor[key][cq] !== curve[cq]) { blendConflicts++; break; }
                    }
                }
            }
        }
        step("blend aa=" + aaFlag + " style " + PROBE_FONTS[pf][0] + " size "
             + PROBE_FONTS[pf][1] + " done");
    }
    // Order by coverage ascending: with black ink, more coverage is a lower output at every
    // background, so sorting the bg=255 column descending and breaking ties on bg=200 puts
    // level 0 at "no ink" and the faint level white cannot see immediately after it.
    // The level ORDER is fixed by the black-ink curves, and the white-ink table is then
    // written in that same order -- so one level index decodes both, which is what lets the
    // atlas stay a single table.
    var ks = [];
    for (var kk in curveFor) if (kk.indexOf("0|") === 0) ks.push(kk.substring(2));
    ks.sort(function (p1, q1) {
        var a = curveFor["0|" + p1], b = curveFor["0|" + q1];
        return (b[255] - a[255]) || (b[200] - a[200]) || (b[128] - a[128]);
    });
    for (var li = 0; li < ks.length; li++) {
        levels[aai].push(curveFor["0|" + ks[li]]);
        levelsWhite[aai].push(curveFor["255|" + ks[li]]);
    }

    // The separating background: one where every level composites to a different value, so
    // one render of a glyph over it decodes that glyph's coverage uniquely. Searched from
    // the top, so the brightest separating background wins and the atlas's ink box stays as
    // tight as a correct decoding allows.
    for (var kb = 255; kb >= 0; kb--) {
        var seen = {}, ok = true;
        for (var lv = 0; lv < levels[aai].length; lv++) {
            var v = levels[aai][lv][kb];
            if (seen[v] !== undefined) { ok = false; break; }
            seen[v] = lv;
        }
        if (ok) { keyBg[aai] = kb; break; }
    }
    if (keyBg[aai] >= 0)
        for (var lv2 = 0; lv2 < levels[aai].length; lv2++)
            byKey[aai][levels[aai][lv2][keyBg[aai]]] = lv2;
}
step("levels: aa=false " + levels[0].length + ", aa=true " + levels[1].length
     + "; keyBackground " + keyBg[0] + "/" + keyBg[1] + "; conflicts " + blendConflicts);

// The encoding is one character per level, so the level count has to fit base 36.
var levelsFit = levels[0].length <= 36 && levels[1].length <= 36
                && keyBg[0] >= 0 && keyBg[1] >= 0;
var DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz";

// ---------------------------------------------------------------------------
// 2. The atlas: one glyph at a time, keyed by what it draws over white
// ---------------------------------------------------------------------------
var GW = 96, GH = 72, PEN_X = 32, PEN_Y = 48;    // room for the largest glyph plus overhang

function renderGlyph(font, aa, ch, bg) {
    var bi = new BufferedImage(GW, GH, BufferedImage.TYPE_INT_RGB);
    var g = bi.createGraphics();
    g.setFont(font);
    Java2.setAntialiasedText(g, aa);
    g.setColor(new Color(bg | 0, bg | 0, bg | 0));
    g.fillRect(0, 0, GW, GH);
    g.setColor(Color.black);     // black, because `byKey` was built from the black curves
    g["drawString(java.lang.String,int,int)"](ch, PEN_X | 0, PEN_Y | 0);
    g.dispose();
    return bi;
}

var atlasRows = [];
var unknownLevel = 0, clipped = 0, atlasChars = 0;

for (var si = 0; si < SIZES.length; si++) {
    var size = SIZES[si];
    for (var ti = 0; ti < STYLES.length; ti++) {
        var styleName = STYLES[ti][0], style = STYLES[ti][1];
        for (var ai = 0; ai < 2; ai++) {
            var wantAA = (ai === 1);
            var font = new Font(FAMILY, style, size);
            var tokens = [];
            for (var cp = FIRST_CHAR; cp <= LAST_CHAR; cp++) {
                atlasChars++;
                var kb = keyBg[ai];
                var blank = (kb << 16) | (kb << 8) | kb;
                var rast = raster(renderGlyph(font, wantAA, String.fromCharCode(cp), kb),
                                  GW, GH);
                // ink box, in pen-relative coordinates
                var x0 = GW, y0 = GH, x1 = -1, y1 = -1;
                for (var yy = 0; yy < GH; yy++) {
                    var rowoff = yy * GW;
                    for (var xx = 0; xx < GW; xx++) {
                        if ((rast[rowoff + xx] & 0xffffff) !== blank) {
                            if (xx < x0) x0 = xx;
                            if (xx > x1) x1 = xx;
                            if (yy < y0) y0 = yy;
                            if (yy > y1) y1 = yy;
                        }
                    }
                }
                if (x1 < 0) { tokens.push("-"); continue; }
                if (x0 === 0 || y0 === 0 || x1 === GW - 1 || y1 === GH - 1) clipped++;
                var w = x1 - x0 + 1, h = y1 - y0 + 1;
                // greyscale if every pixel's three channels agree -- true for the whole
                // antialiasing-off grid, and it thirds those rows.
                var grey = true;
                for (var gy = y0; gy <= y1 && grey; gy++) for (var gx = x0; gx <= x1; gx++) {
                    var p = rast[gy * GW + gx];
                    var r = (p >> 16) & 0xff, g2 = (p >> 8) & 0xff, b3 = p & 0xff;
                    if (r !== g2 || g2 !== b3) { grey = false; break; }
                }
                var buf = [];
                for (var ry = y0; ry <= y1; ry++) for (var rx = x0; rx <= x1; rx++) {
                    var pv = rast[ry * GW + rx];
                    if (grey) {
                        var lv = byKey[ai][pv & 0xff];
                        if (lv === undefined) { unknownLevel++; lv = 0; }
                        buf.push(DIGITS.charAt(lv));
                    } else {
                        for (var ci = 16; ci >= 0; ci -= 8) {
                            var lv2 = byKey[ai][(pv >> ci) & 0xff];
                            if (lv2 === undefined) { unknownLevel++; lv2 = 0; }
                            buf.push(DIGITS.charAt(lv2));
                        }
                    }
                }
                tokens.push((x0 - PEN_X) + "," + (y0 - PEN_Y) + "," + w + "," + h + ","
                            + (grey ? "g" : "c") + ":" + buf.join(""));
            }
            atlasRows.push([styleName, size, "" + wantAA, FIRST_CHAR, tokens.join("|")].join("\t"));
            step("atlas " + styleName + " " + size + " aa=" + wantAA + " done");
        }
    }
}

// ---------------------------------------------------------------------------
// 3. Does it decompose? Whole strings, drawn both ways, diffed per pixel.
// ---------------------------------------------------------------------------
var ALPHABET = "0123456789.-+Ee (){}[]:/\u00b5mAVWgilo%@#";
var decomposed = 0, decomposeBad = 0;

function drawWhole(font, aa, s, w, h) {
    var bi = new BufferedImage(w, h, BufferedImage.TYPE_INT_RGB);
    var g = bi.createGraphics();
    g.setFont(font);
    Java2.setAntialiasedText(g, aa);
    g.setColor(Color.white);
    g.fillRect(0, 0, w, h);
    g.setColor(Color.black);
    var fm = g.getFontMetrics(font);
    g["drawString(java.lang.String,int,int)"](s, 0, (h - fm.getDescent()) | 0);
    g.dispose();
    return bi;
}

function drawPieces(font, aa, s, w, h) {
    var bi = new BufferedImage(w, h, BufferedImage.TYPE_INT_RGB);
    var g = bi.createGraphics();
    g.setFont(font);
    Java2.setAntialiasedText(g, aa);
    g.setColor(Color.white);
    g.fillRect(0, 0, w, h);
    g.setColor(Color.black);
    var fm = g.getFontMetrics(font);
    var pen = 0;
    for (var i = 0; i < s.length; i++) {
        g["drawString(java.lang.String,int,int)"](s.charAt(i), pen | 0, (h - fm.getDescent()) | 0);
        pen += fm.charWidth(s.charCodeAt(i));
    }
    g.dispose();
    return bi;
}

for (var ds = 0; ds < SIZES.length; ds++) {
    for (var dt = 0; dt < STYLES.length; dt++) {
        for (var da = 0; da < 2; da++) {
            var dfont = new Font(FAMILY, STYLES[dt][1], SIZES[ds]);
            var daa = (da === 1);
            var rng = new Random(5630 + ds * 131 + dt * 17 + da);
            for (var k = 0; k < 150; k++) {
                var n = 1 + rng.nextInt(14), str = "";
                for (var j = 0; j < n; j++) str += ALPHABET.charAt(rng.nextInt(ALPHABET.length()));
                var probe = new BufferedImage(1, 1, BufferedImage.TYPE_INT_RGB);
                var pg = probe.createGraphics();
                pg.setFont(dfont);
                Java2.setAntialiasedText(pg, daa);
                var pfm = pg.getFontMetrics(dfont);
                var dw = Java2.getStringWidth(str, pfm, pg) + 24, dh = pfm.getHeight() + 8;
                pg.dispose();
                var A = raster(drawWhole(dfont, daa, str, dw, dh), dw, dh);
                var B = raster(drawPieces(dfont, daa, str, dw, dh), dw, dh);
                decomposed++;
                for (var vi2 = 0; vi2 < A.length; vi2++)
                    if ((A[vi2] & 0xffffff) !== (B[vi2] & 0xffffff)) { decomposeBad++; break; }
            }
        }
    }
}
step("decompose: " + decomposeBad + "/" + decomposed + " strings differ");

// ---------------------------------------------------------------------------
// 4. The grading set: whole strings ij1's OWN drawString drew, on both processors
// ---------------------------------------------------------------------------
// This is the reference the port is graded against, and it is ij1's method rather than
// Java2D's -- so it carries `drawString2`'s justification, its two arms, its ByteProcessor
// `convertToByte(false)` round trip and its `insert`, none of which the atlas knows about.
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

var GRADE_STRINGS = ["0", "255", "N: 4096", "Mean: 127.500", "StdDev: 73.901",
                     "Mode: 0 (16)", "Intensity (weighted)", "Bin Width: 1",
                     "AVWAWA", "illumination", "1.0", "-12.5", "255.0 \u00b5m",
                     "g", " ", "Wj"];
var JUSTIFY = [["left", ImageProcessor.LEFT_JUSTIFY],
               ["center", ImageProcessor.CENTER_JUSTIFY],
               ["right", ImageProcessor.RIGHT_JUSTIFY]];

var gradeRows = [];
var gradeThrew = 0;

for (var gs = 0; gs < SIZES.length; gs++) {
    for (var gt = 0; gt < STYLES.length; gt++) {
        for (var ga = 0; ga < 2; ga++) {
            for (var gp = 0; gp < 2; gp++) {          // 0 = ByteProcessor, 1 = ColorProcessor
                for (var gj = 0; gj < JUSTIFY.length; gj++) {
                    for (var gi = 0; gi < GRADE_STRINGS.length; gi++) {
                        var gsize = SIZES[gs], gstyle = STYLES[gt], gaa = (ga === 1);
                        var s = GRADE_STRINGS[gi];
                        var W = 180, H = 60, PX = 60, PY = 40;
                        var ip;
                        try {
                            if (gp === 0) {
                                ip = new ByteProcessor(W, H);
                                ip.setColor(new Color(255, 255, 255));
                                ip.fill();
                            } else {
                                ip = new ColorProcessor(W, H);
                                ip.setColor(new Color(255, 255, 255));
                                ip.fill();
                            }
                            // a non-uniform background, so the antialiased arm is graded on a
                            // composite and not only on white
                            ip.setColor(new Color(200, 200, 200));
                            ip.fillRect(0, 0, W, 24);
                            ip.setColor(new Color(0, 0, 0));
                            ip.setFont(new Font(FAMILY, gstyle[1], gsize));
                            ip.setAntialiasedText(gaa);
                            ip.setJustification(JUSTIFY[gj][1]);
                            var gotAA = "" + AA_FIELD.get(ip);
                            ip.moveTo(PX | 0, PY | 0);
                            ip.drawString(s);
                            var px = ip.getPixels();
                            var ints = [];
                            for (var q = 0; q < px.length; q++) ints.push(px[q] | 0);
                            gradeRows.push([gp === 0 ? "byte" : "color", gstyle[0], gsize,
                                            "" + gaa, gotAA, JUSTIFY[gj][0],
                                            s.replace(/\t/g, " "),
                                            PX, PY, W, H,
                                            ip.getStringWidth(s),
                                            sha256OfInts(ints)].join("\t"));
                        } catch (e) {
                            gradeThrew++;
                            gradeRows.push([gp === 0 ? "byte" : "color", gstyle[0], gsize,
                                            "" + gaa, "THREW", JUSTIFY[gj][0],
                                            s.replace(/\t/g, " "),
                                            PX, PY, W, H, "", "" + e].join("\t"));
                        }
                    }
                }
            }
        }
    }
    step("grade size " + SIZES[gs] + " done");
}

// ---------------------------------------------------------------------------
// 5. Write
// ---------------------------------------------------------------------------
function writer(path) {
    return new BufferedWriter(new OutputStreamWriter(new FileOutputStream(path), "UTF-8"));
}

var wb = writer(BLEND);
wb.write("# Java2D's text compositing arithmetic, measured. Written by\n");
wb.write("# tools/glyph_pixels_reference.js; checked by tools/glyph_pixels_survey.py --check;\n");
wb.write("# read by ij1/fonts.py.\n");
wb.write("#\n");
wb.write("# A TABLE AND NOT A FORMULA, which is font_advances.txt's own finding one level\n");
wb.write("# down. ImageProcessor.drawString2's antialiased arm (:1455-1474) composites the\n");
wb.write("# glyph over the CROPPED DESTINATION, so the port needs the blend as well as the\n");
wb.write("# coverage. Java2D gamma-corrects LCD text, so the blend is NOT linear in the\n");
wb.write("# background and no power law fits it: a sweep of gamma from 1.0 to 2.2 left a\n");
wb.write("# worst residual of 4 at every gamma tried.\n");
wb.write("#\n");
wb.write("# keyBackground is the background src/pyfiji/ij1/glyph_pixels.txt was decoded\n");
wb.write("# over, and the one a reader must decode any further glyph over: it is the\n");
wb.write("# brightest background at which every level composites to a DIFFERENT value, and\n");
wb.write("# white is not one of them -- the faintest level leaves 255 over 255, exactly as\n");
wb.write("# no coverage does, so a white key loses it. Measured " + keyBg[1] + " antialiased\n");
wb.write("# and " + keyBg[0] + " not.\n");
wb.write("#\n");
wb.write("# One row per (aa, level). `out` is 256 values, the result of compositing a glyph\n");
wb.write("# subpixel of that coverage level over backgrounds 0..255 with BLACK ink. Level 0\n");
wb.write("# is no coverage and its row is the identity. The levels are the DISTINCT curves\n");
wb.write("# Java2D emits, derived rather than assumed -- " + levels[0].length + " with\n");
wb.write("# antialiasing off and " + levels[1].length + " with it on.\n");
wb.write("#\n");
wb.write("# TWO FOREGROUNDS, AND THEY ARE THE TWO THE ROWS DRAW. `fg` is the packed RGB of\n");
wb.write("# the ink: 0 is black (HistogramPlot.java:242, SurfacePlotter.java:266 and :394)\n");
wb.write("# and 16777215 is white (SurfacePlotter.java:268, the Fill Plot Background with\n");
wb.write("# Black arm). A coverage LEVEL is a property of the glyph and not of the ink, so\n");
wb.write("# both tables are indexed by the same level and glyph_pixels.txt is one atlas.\n");
wb.write("# Any other ink is unmeasured and ij1/fonts.py answers None rather than\n");
wb.write("# interpolating -- a grey would need its own sweep.\n");
wb.write("keyBackground\t" + keyBg[0] + "\t" + keyBg[1] + "\n");
wb.write("aa\tfg\tlevel\tout\n");
for (var bi2 = 0; bi2 < 2; bi2++) {
    var aaName = (bi2 === 1) ? "true" : "false";
    for (var bl = 0; bl < levels[bi2].length; bl++) {
        wb.write(aaName + "\t0\t" + bl + "\t" + levels[bi2][bl].join(",") + "\n");
        wb.flush();
    }
    for (var bw = 0; bw < levelsWhite[bi2].length; bw++) {
        wb.write(aaName + "\t16777215\t" + bw + "\t"
                 + levelsWhite[bi2][bw].join(",") + "\n");
        wb.flush();
    }
}
wb.close();

var wa = writer(ATLAS);
wa.write("# Java2D glyph COVERAGE, measured. Written by tools/glyph_pixels_reference.js;\n");
wa.write("# checked by tools/glyph_pixels_survey.py --check; read by ij1/fonts.py.\n");
wa.write("#\n");
wa.write("# THE THIRD FONT TABLE. font_advances.txt is how far the pen moves; glyph_ink.txt\n");
wa.write("# is the box the ink lands in; this is which pixels inside that box are inked and\n");
wa.write("# by how much. ImageProcessor.drawString (ImageProcessor.java:1425-1467) needs all\n");
wa.write("# three, and five menu rows end in a digest of pixels that include text.\n");
wa.write("#\n");
wa.write("# IT DECOMPOSES, which is what makes a per-character table enough for a string:\n");
wa.write("# Java2D composites glyphs independently at integer origins, so a string's pixels\n");
wa.write("# are its glyphs' pixels placed at the running advance. That was NOT safe to\n");
wa.write("# assume -- the antialiased arm is VALUE_TEXT_ANTIALIAS_LCD_HRGB (Java2.java:26)\n");
wa.write("# and an LCD filter kernel spans its neighbours -- so it is measured: whole\n");
wa.write("# strings drawn both ways and diffed per pixel, " + decomposeBad + " differing out\n");
wa.write("# of " + decomposed + ".\n");
wa.write("#\n");
wa.write("# THE DOMAIN IS NARROWER THAN ITS TWO SIBLINGS, DELIBERATELY. They carry 19 sizes\n");
wa.write("# because a box is four integers; a glyph's pixels are up to three coverage levels\n");
wa.write("# per pixel of that box. The grid is the sizes the rows that RASTERIZE text reach:\n");
wa.write("# 12 (HistogramPlot.java:34), 14 (SurfacePlotter.java:15), 18 (StackLabeler's\n");
wa.write("# shipped default) and 9 (the overlay size). Outside it ij1/fonts.py answers None\n");
wa.write("# and the caller raises, by #18's rule that a missing row is not the nearest one.\n");
wa.write("#\n");
wa.write("# One row per (style, size, antialiased). `glyphs` is one token per code point from\n");
wa.write("# firstChar upward, contiguous, `|`-separated: `-` for a glyph that rasterizes to\n");
wa.write("# nothing, else `x,y,w,h,mode:levels`. x,y are the ink box's top-left RELATIVE TO\n");
wa.write("# THE PEN at the baseline. mode is `g` when every pixel's three channels agree\n");
wa.write("# (one level per pixel) and `c` when they do not (three, in R,G,B order). Each\n");
wa.write("# level is one base-36 digit indexing text_blend.txt's row for the same `aa`.\n");
wa.write("style\tsize\taa\tfirstChar\tglyphs\n");
for (var ar = 0; ar < atlasRows.length; ar++) {
    wa.write(atlasRows[ar] + "\n");
    wa.flush();
}
wa.close();

var wg = writer(GRADE);
wg.write("processor\tstyle\tsize\taa_asked\taa_got\tjustify\tstring\tx\ty\tw\th"
         + "\tstringWidth\tpx\n");
for (var gr = 0; gr < gradeRows.length; gr++) {
    wg.write(gradeRows[gr] + "\n");
    wg.flush();
}
wg.close();

var PREF_KEYS_AFTER = prefKeys();
var selfWritten = [], foreign = [];
for (var pk in PREF_KEYS_AFTER)
    if (!PREF_KEYS_BEFORE[pk]) {
        if (pk.indexOf(".point.") === 0 || pk === ".point.size" || pk === ".point.type")
            selfWritten.push(pk);
        else foreign.push(pk);
    }

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("instrument", "jjs (bundled Zulu 8 JRE), no Fiji running");
envRow("family", FAMILY);
envRow("firstChar", FIRST_CHAR);
envRow("lastChar", LAST_CHAR);
envRow("sizes", SIZES.join(","));
envRow("styles", STYLES.length);
envRow("atlas.rows", atlasRows.length);
envRow("atlas.chars", atlasChars);
envRow("atlas.clipped", clipped);
envRow("atlas.unknownLevel", unknownLevel);
envRow("blend.levels.aaoff", levels[0].length);
envRow("blend.foregrounds", FGS.length);
envRow("blend.levels.aaon", levels[1].length);
envRow("blend.keyBackground.aaoff", keyBg[0]);
envRow("blend.keyBackground.aaon", keyBg[1]);
envRow("blend.conflicts", blendConflicts);
envRow("blend.levelsFitBase36", "" + levelsFit);
envRow("decompose.tested", decomposed);
envRow("decompose.failed", decomposeBad);
envRow("grade.rows", gradeRows.length);
envRow("grade.threw", gradeThrew);
envRow("prefs.keysBefore", Object.keys(PREF_KEYS_BEFORE).length);
envRow("prefs.keysAfter", Object.keys(PREF_KEYS_AFTER).length);
envRow("prefs.selfWritten", selfWritten.length === 0 ? "-" : selfWritten.join(","));
envRow("prefs.foreign", foreign.length === 0 ? "-" : foreign.join(","));
envRow("ij.instance", IJ.getInstance() !== null);
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());

var we = writer(ENV);
we.write("key\tvalue\n");
for (var ei = 0; ei < env.length; ei++) {
    we.write(env[ei] + "\n");
    we.flush();
}
we.close();

step("atlas " + atlasRows.length + " rows, blend " + (levels[0].length + levels[1].length)
     + " rows, grade " + gradeRows.length + " rows");
step("decompose " + decomposeBad + "/" + decomposed + ", unknown levels " + unknownLevel
     + ", clipped " + clipped + ", grade threw " + gradeThrew);

System.exit(0);
