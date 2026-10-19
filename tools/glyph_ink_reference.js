// The rasterized ink box of every glyph ij1 can measure a string with, measured by ij1
// itself with no Fiji running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/scale_bar_survey.py --measure-ink
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/glyph_ink_reference.js
//   .venv/Scripts/python.exe tools/scale_bar_survey.py --compare
//
// The middle line is what `--measure-ink` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess. Neither lock: this is a bare JVM with one jar on the
// classpath.
//
// Writes `src/pyfiji/ij1/glyph_ink.txt`, a **run-time asset** in the shape
// `font_advances.txt` takes for the same reason, and `docs/wayfinder/glyph-ink-env.tsv`.
// Findings in `docs/wayfinder/scale-bar-rows.md` §2
// ([#378](https://github.com/aseeber/PyFiji/issues/378)).
//
// WHY A SECOND FONT TABLE EXISTS, WHEN #18 ALREADY SHIPPED ONE
// ============================================================
// `font_advances.txt` is `FontMetrics.charWidth` — the **advance**, how far the pen moves.
// `ImageProcessor.getStringWidth` does not return that. It returns
//
//     Rectangle2D rect = getStringBounds(s);                            // :1602-1609
//     return (int)Math.max(fontMetrics.getStringBounds(s, fmGraphics).getWidth(),
//                          rect.getX() + rect.getWidth());
//
// and `getStringBounds` is `font.createGlyphVector(...).getPixelBounds(...)` (`:1613-1618`)
// — the box the glyphs' **rasterized pixels** occupy. ij1's own comment says why: the
// advance box "often underestimates the width" and the pixel box "does not include the full
// character width of e.g. the '1' character", so it takes the larger.
//
// Measured over the 144 (size, style, label) combinations of #378's first probe, the ink
// term is the larger on **71** of them — so a port that computed the advance sum alone
// would be wrong, by one or two pixels, about half the time. `tests/test_scale_bar.py` is
// what derives that 71 and this comment is not; an earlier draft said 33, off a scratch
// probe that had set a font without then calling `setAntialiasedText`, so it measured the
// two smallest sizes in the wrong half of this table.
// Every horizontal position of a scale bar is derived from this number.
//
// WHAT MAKES IT SHIPPABLE RATHER THAN A REFUSAL: IT DECOMPOSES
// ===========================================================
// A pixel box is a rasterizer's output, and #18 declined to reimplement the hinting engine
// for exactly that reason. It does not have to be reimplemented, because the box of a
// string is the union of the boxes of its glyphs placed at integer advances:
//
//     inkRight(s) = max over i of (sum of advances before i) + inkRight(char i)
//     inkLeft(s)  = min over i of (sum of advances before i) + inkLeft(char i)
//
// exactly — glyphs with no ink at all (the space) take no part in either. That is a claim
// about this face and this rasterizer rather than a theorem, so it is **measured**: the
// `decompose` group below rebuilds both edges from the per-character table for 400 random
// strings per (size, style, antialiasing) and counts the disagreements. It is 0 of 9600 on
// the pinned target, and `--compare` refuses the asset if it is ever not.
//
// THE VERTICAL HALF IS THE SAME MEASUREMENT AND WAS THROWN AWAY UNTIL #570
// ========================================================================
// `getStringBounds` returns a `Rectangle` and this table kept two of its four numbers,
// because `getStringWidth` — the only caller #378 had — reads `getX()+getWidth()` and
// nothing else. `ij.gui.Plot` reads the other two at both of its text sites:
// `drawAxesTicksGridNumbers:2622-2623` places every y-axis number at
// `-rect.y-rect.height/2` off the bounds of the literal `"0169"`, and `stringToPixels:2873`
// sizes and crops the box each axis label is rendered into out of `rect.height` and the
// whole of `bigBounds`. A port with the horizontal half alone can measure a plot's text and
// cannot place it.
//
// The vertical union needs no advance — glyphs do not move in y — so the decomposition is
// `top(s) = min over inked glyphs of top(c)` and `bottom(s) = max of bottom(c)`, and it is
// graded by the same 400 strings per row rather than assumed. The origin is
// `getPixelBounds(null, 0f, -descent)`'s (`ImageProcessor.java:1614`), so these numbers are
// relative to a baseline shifted up by the font's descent, which is what every reader of
// them is also written against.
//
// ANTIALIASING IS A KEY OF THIS TABLE AND OF NO OTHER FONT TABLE HERE
// ==================================================================
// The glyph vector is built from `fmGraphics.getFontRenderContext()` (`:1615`), and
// `setupFontMetrics` puts `Java2.setAntialiasedText(fmGraphics, antialiasedText)` into that
// context (`:1411`). So the *rasterized* box moves with the antialiasing flag while the
// advance does not — measured, **all 224 code points** move at size 14 and above and none of
// them at 12 and below, which is not a property of antialiasing but of `setFont`'s own
// `if (font.getSize()>=14) antialiasedText = true` (`:1572-1573`) being the only thing that
// had been setting the flag in the first probe. Driven explicitly here, both values are
// reachable at every size.
//
// NASHORN, ES5.1 -- no `String.endsWith`, no arrow functions, no `Math.trunc`, and a JS
// array is not a Java one (`Java.to`). `docs/agents/measuring.md` §1 has the list.
var System = Java.type("java.lang.System");
var Font = Java.type("java.awt.Font");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var Random = Java.type("java.util.Random");
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/src/pyfiji/ij1/glyph_ink.txt";
var ENV = REPO + "/docs/wayfinder/glyph-ink-env.tsv";

function step(msg) { System.out.println("[glyph-ink] " + msg); }

// #89's rule. Nothing here reads a preference, but `ij.IJ` is touched for `micronSymbol`
// in the sibling reference and the witness is cheap, so it is recorded either way.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
function prefKeyCount() {
    var t = IJPREFS_FIELD.get(null);
    var n = 0;
    var e = t.keys();
    while (e.hasMoreElements()) { e.nextElement(); n++; }
    return n;
}
var PREF_KEYS_BEFORE = prefKeyCount();

// The domain is **`font_advances.txt`'s own**, character for character, and that is a
// decision rather than a coincidence: a caller needs both tables for the same
// (style, size) or it has half an answer, so a size in one and not the other would be a
// silent hole. `ij1/fonts.py`'s `advances` returns None outside it and `glyph_ink` returns
// None outside the same set, so the two say "unmeasured" together.
//
// 45 ARRIVES WITH #589 BECAUSE THAT DECISION IS A COUPLING AND NOT A PREFERENCE.
// `Help > About ImageJ...` needed a SansSerif PLAIN 45 *advance*, so #589 added 45 to
// `tools/roi_bounds_reference.js`' grid -- and `tests/test_scale_bar.py`'s
// `test_the_ink_table_carries_exactly_the_sizes_the_advance_table_does` went red at once,
// which is the paragraph above working exactly as written. Nothing on that row reads ink
// at 45 (its text is an overlay and is never flattened), so this row is measured to keep
// the two domains equal rather than because a caller wants it. That is the cheaper half of
// the trade the comment above already took: one extra jjs round against a silent hole.
var SIZES = [9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 24, 30, 40, 45, 48, 59, 60,
             61];
var STYLES = [["PLAIN", Font.PLAIN], ["BOLD", Font.BOLD]];
var FIRST_CHAR = 32;
var LAST_CHAR = 255;

// **The family is `SansSerif` and the finding is that it does not matter.**
// `ScaleBar.updateFont:418` asks for `"SanSerif"` — a family Java does not have, so
// `Font.getFamily()` answers `Dialog` — and on the Windows target ADR 0001 pins, both
// `sansserif` and `dialog` resolve to Arial (`ij1/fonts.py`, and
// `docs/adr/0003-font-faces.md`). The sibling reference's `typo` group measures the
// consequence through `getStringWidth` itself rather than through the font configuration,
// and it is 0 cells over 144 combinations. One table serves both spellings.
var FAMILY = "SansSerif";

// An 8-bit processor whose display range is 0..255, which is the one shape
// `setAntialiasedText(true)` will accept (`ImageProcessor.java:1592`) — a ColorProcessor is
// the other and gives the same numbers. Anything else silently records `false`, which is why
// the flag is read back rather than assumed.
var AA_FIELD = Java.type("ij.process.ImageProcessor").class.getDeclaredField("antialiasedText");
AA_FIELD.setAccessible(true);

function processorFor(style, size, wantAA) {
    var ip = new ByteProcessor(8, 8);
    ip.setFont(new Font(FAMILY, style, size));
    ip.setAntialiasedText(wantAA);
    return ip;
}

var rows = [];
var aaRefused = 0;

// The alphabet the decomposition is checked over. Every character a scale bar's label can
// carry — `IJ.d2s` puts out digits, `.`, `-`, `E` — plus the unit strings a calibrated image
// can name and a few whose ink overhangs their advance (`W`, `A`, the micron sign), because
// those are the ones the max in `getStringWidth` exists for.
var ALPHABET = "0123456789.-+Ee \u00b5mcnkpixelinchtsWAVoau";

var decomposed = 0, decomposeBad = 0, decomposeVBad = 0, widthBad = 0;

for (var si = 0; si < SIZES.length; si++) {
    var size = SIZES[si];
    for (var ti = 0; ti < STYLES.length; ti++) {
        var styleName = STYLES[ti][0], style = STYLES[ti][1];
        for (var ai = 0; ai < 2; ai++) {
            var wantAA = (ai === 1);
            var ip = processorFor(style, size, wantAA);
            var gotAA = AA_FIELD.get(ip);
            if (("" + gotAA) !== ("" + wantAA)) { aaRefused++; continue; }
            var fm = ip.getFontMetrics();

            var adv = [], inkTokens = [], inkL = [], inkR = [], empty = [];
            var inkvTokens = [], inkT = [], inkB = [];
            for (var c = FIRST_CHAR; c <= LAST_CHAR; c++) {
                var ch = String.fromCharCode(c);
                var r = ip.getStringBounds(ch);
                adv.push(fm.charWidth(c));
                if (r.width === 0) {
                    inkTokens.push("-");
                    inkvTokens.push("-");
                    empty.push(true); inkL.push(0); inkR.push(0);
                    inkT.push(0); inkB.push(0);
                } else {
                    inkTokens.push(r.x + ":" + (r.x + r.width));
                    inkvTokens.push(r.y + ":" + (r.y + r.height));
                    empty.push(false); inkL.push(r.x); inkR.push(r.x + r.width);
                    inkT.push(r.y); inkB.push(r.y + r.height);
                }
            }
            rows.push([styleName, size, "" + wantAA, FIRST_CHAR,
                       inkTokens.join(","), inkvTokens.join(",")].join("\t"));

            // ---- the decomposition claim, checked where the table is produced ----
            var rng = new Random(9781 + si * 131 + ti * 17 + ai);
            for (var k = 0; k < 400; k++) {
                var n = 1 + rng.nextInt(12);
                var s = "";
                for (var j = 0; j < n; j++)
                    s += ALPHABET.charAt(rng.nextInt(ALPHABET.length()));
                var pos = 0, right = null, left = null, top = null, bottom = null;
                for (var j2 = 0; j2 < s.length(); j2++) {
                    var idx = s.charCodeAt(j2) - FIRST_CHAR;
                    if (idx >= 0 && idx < adv.length) {
                        if (!empty[idx]) {
                            var rr = pos + inkR[idx], ll = pos + inkL[idx];
                            if (right === null || rr > right) right = rr;
                            if (left === null || ll < left) left = ll;
                            if (top === null || inkT[idx] < top) top = inkT[idx];
                            if (bottom === null || inkB[idx] > bottom) bottom = inkB[idx];
                        }
                        pos += adv[idx];
                    }
                }
                if (right === null) { right = 0; left = 0; }
                if (top === null) { top = 0; bottom = 0; }
                var real = ip.getStringBounds(s);
                decomposed++;
                if (real.x !== left || (real.x + real.width) !== right) decomposeBad++;
                if (real.y !== top || (real.y + real.height) !== bottom) decomposeVBad++;
                // and the whole of `getStringWidth`, which is what a caller actually asks
                var advSum = fm.getStringBounds(s, null).getWidth();
                var predW = Math.max(advSum, right);
                predW = predW < 0 ? Math.ceil(predW) : Math.floor(predW);   // Java's (int)
                if (predW !== ip.getStringWidth(s)) widthBad++;
            }
        }
    }
    step("size " + size + " done");
}

var w0 = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w0.write("# Java2D glyph PIXEL bounds, measured. Written by tools/glyph_ink_reference.js;\n");
w0.write("# checked by tools/scale_bar_survey.py --compare; read by ij1/fonts.py.\n");
w0.write("#\n");
w0.write("# THE OTHER HALF OF A STRING WIDTH, AND THE HALF font_advances.txt IS NOT.\n");
w0.write("# ImageProcessor.getStringWidth (ImageProcessor.java:1602-1609) returns the LARGER\n");
w0.write("# of the advance sum and the right edge of the rasterized ink box. This table is\n");
w0.write("# the second term. It is a table and not a formula for font_advances.txt's own\n");
w0.write("# reason: the numbers come out of the hinting engine and rasterizer, which are not\n");
w0.write("# things to reimplement. See docs/wayfinder/scale-bar-rows.md section 2.\n");
w0.write("#\n");
w0.write("# It decomposes, which is what makes a per-character table enough for a string:\n");
w0.write("# the ink box of a string is the union of its glyphs' boxes placed at integer\n");
w0.write("# advances, with an ink-less glyph taking no part -- of which this face has none:\n");
w0.write("# a space's box is (-1,2) at BOLD 14 antialiased, so the branch is the encoding's\n");
w0.write("# and not this table's. Measured here over 400 random\n");
w0.write("# strings per row -- " + decomposeBad + " disagreements out of " + decomposed + ".\n");
w0.write("#\n");
w0.write("# THE VERTICAL HALF (`inkv`) IS THE SAME RECTANGLE'S OTHER TWO NUMBERS, kept from\n");
w0.write("# #570 onward because ij.gui.Plot reads them: drawAxesTicksGridNumbers:2622-2623\n");
w0.write("# places y-axis numbers at -rect.y-rect.height/2 of the literal \"0169\", and\n");
w0.write("# stringToPixels:2873 sizes and crops each axis label's box out of rect.height and\n");
w0.write("# the whole of the bounds. Glyphs do not move in y, so the union needs no advance;\n");
w0.write("# graded by the same strings -- " + decomposeVBad + " disagreements out of "
         + decomposed + ".\n");
w0.write("# The origin is getPixelBounds(null, 0f, -descent)'s (ImageProcessor.java:1614), so\n");
w0.write("# a top of -13 at PLAIN 14 means 13 px above a baseline already shifted up by the\n");
w0.write("# descent.\n");
w0.write("#\n");
w0.write("# ANTIALIASING IS A KEY. The glyph vector is built from the FontRenderContext that\n");
w0.write("# setupFontMetrics put the antialiasing hint into (ImageProcessor.java:1411), so\n");
w0.write("# every one of these numbers moves with the flag. The advance does not, which is\n");
w0.write("# why font_advances.txt has no such column.\n");
w0.write("#\n");
w0.write("# One row per (style, size, antialiased). `ink` is one token per code point from\n");
w0.write("# firstChar upward, contiguous: `left:right` in pixels relative to the pen, or `-`\n");
w0.write("# for a glyph that rasterizes to nothing; `inkv` is `top:bottom` for the same code\n");
w0.write("# points, with the same `-`. Family is SansSerif; `SanSerif` (ij1's\n");
w0.write("# own typo at ScaleBar.java:296 and :418) resolves to Dialog and measures the same\n");
w0.write("# -- 0 differing cells over 144 combinations, docs/wayfinder/scale-bar-rows.md s2.\n");
w0.write("style\tsize\taa\tfirstChar\tink\tinkv\n");
for (var wi = 0; wi < rows.length; wi++) {
    w0.write(rows[wi] + "\n");
    w0.flush();
}
w0.close();

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("family", FAMILY);
envRow("firstChar", FIRST_CHAR);
envRow("lastChar", LAST_CHAR);
envRow("sizes", SIZES.length);
envRow("styles", STYLES.length);
envRow("rows", rows.length);
envRow("aa.refused", aaRefused);
envRow("decompose.tested", decomposed);
envRow("decompose.failed", decomposeBad);
envRow("decomposeV.failed", decomposeVBad);
envRow("stringWidth.failed", widthBad);
envRow("prefs.loaded", PREF_KEYS_BEFORE > 0);
envRow("ij.instance", IJ.getInstance() !== null);
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());

var we = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
we.write("key\tvalue\n");
for (var ei = 0; ei < env.length; ei++) {
    we.write(env[ei] + "\n");
    we.flush();
}
we.close();

step("wrote " + rows.length + " rows to " + OUT);
step("decompose: " + decomposeBad + "/" + decomposed + " failed (vertical "
     + decomposeVBad + "); getStringWidth: "
     + widthBad + "/" + decomposed + " failed; aa refused " + aaRefused);

System.exit(0);
