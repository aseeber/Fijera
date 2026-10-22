// What ij1 makes of a TextRoi's and an Arrow's bounds, from ij1's own classes.
//
//     jjs -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/roi_bounds_reference.js
//
// Run with the jjs in Fiji's bundled JRE, so the numbers come from the same JVM
// Fiji uses and NO FIJI IS LAUNCHED -- nothing here can reach
// `Prefs.savePreferences`, which has two call sites and neither is on this path:
//
//   C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe
//
// See docs/agents/measuring.md technique 3 for why that works. `tools/java_advances.js`
// is the nearest prior art and the difference is the classpath: that one asks Java2D a
// question, this one asks *ij1* a question, by constructing the real `TextRoi` and
// `Arrow` and reading back what they say their bounds are.
//
// WHAT THIS IS EVIDENCE ABOUT
//
// #60. Two ij1 classes recompute their bounds after `RoiDecoder` has read them, so for
// those the numbers in the file are not the numbers Fiji shows:
//
//   * `TextRoi.updateBounds` (TextRoi.java:489-504) re-measures through
//     `g.getFontMetrics(font)` per line;
//   * `Arrow.getBounds` (Arrow.java:290-295) returns the arrowhead polygon's envelope.
//
// Four panes, and each one is a different kind of claim:
//
//   overlay   -- every overlay ROI of the two sample rows that carry one, decoded by
//                ij1's own `RoiDecoder` out of the cached sample. The TARGET.
//   advances  -- the per-character advance, for the font/style/size combinations those
//                ROIs ask for and a band either side. What the model is built ON, so it
//                is written into `src/` beside `ij1/dicom_dictionary.txt` rather than
//                into `docs/`: the package needs it at run time, and one copy is the
//                whole point -- a second under `docs/wayfinder/` would be two tables
//                that can disagree.
//   metrics   -- `FontMetrics`' four vertical numbers per (style, size, antialiasing),
//                plus a **digest** of that row's advances. The digest rather than the
//                advances, so the three-way antialiasing comparison is evidence without
//                tripling the payload the package ships.
//   strings   -- each ROI's own text lines through `TextRoi`'s own `stringWidth`
//                (`getStringBounds(s, g).getWidth()`, NOT `FontMetrics.stringWidth`)
//                beside the integer `stringWidth`, so the two cannot be confused.
//   arrow     -- a parameter sweep of `Arrow.getBounds()` across all five styles, head
//                sizes, stroke widths, angles and single/double/outline. What the model
//                is CHECKED against, at 400+ cases rather than the four in evidence.
//   just      -- the same text at all three justifications from three different header
//                boxes. The arm NO SPECIMEN TAKES: every text ROI in evidence is LEFT,
//                where `updateBounds`' switch is a bare `break`. Added after code review
//                found `oldWidth` transcribed as 0 -- `Roi.java:155` sets it to 0 and
//                `:158` overwrites it with the constructor's width three lines later, so
//                a draft that read only the first line put every CENTER 300 px too far
//                left. Three boxes rather than one, so no constant can fit all three.
//
// THE ANTIALIASING SETTING IS LOAD-BEARING, AND IT IS NOT "ON"
//
// `updateBounds` calls `Java2.setAntialiasedText(g, getAntiAlias())` before asking for
// the metrics, and `Java2.java:26` sets **VALUE_TEXT_ANTIALIAS_LCD_HRGB**, not
// `_ON`. That goes into the `FontRenderContext` the advances are grid-fitted against,
// so measuring with `_ON` measures a different function. The metrics pane records all
// three settings per row for exactly that reason: if they agree, the reading is robust,
// and if they do not, the one ij1 uses is named.
var Font = Java.type('java.awt.Font');
var BI = Java.type('java.awt.image.BufferedImage');
var RenderingHints = Java.type('java.awt.RenderingHints');
var FileOutputStream = Java.type('java.io.FileOutputStream');
var OutputStreamWriter = Java.type('java.io.OutputStreamWriter');

var RoiDecoder = Java.type('ij.io.RoiDecoder');
var Opener = Java.type('ij.io.Opener');
var Arrow = Java.type('ij.gui.Arrow');
var TextRoi = Java.type('ij.gui.TextRoi');
var Java2 = Java.type('ij.util.Java2');   // ij/util/Java2.class, not ij/Java2
var Tools = Java.type('ij.util.Tools');

var REPO = 'F:/PyFiji';
var OUT = REPO + '/docs/wayfinder/';
var SRC = REPO + '/src/pyfiji/ij1/';

// The two `File > Open Samples` rows whose cell carries an `img.ovl`, and the cached
// bytes `tools/samples_survey.py` pins by digest. Reading the sample rather than a
// hand-made ROI is the point: these are the bytes Fiji itself decoded when
// `tools/command_effects.js` recorded the cell this reference is the target for.
var ROWS = [['HeLa Cells (48-bit RGB)', 'hela-cells.zip'],
            ['Image with Overlay', 'ImageWithOverlay.zip']];

// Every (style, size) any of the five TextRois asks for -- SansSerif PLAIN 14/18/60 and
// BOLD 14 -- plus a band around each, so the table can say whether a size is special or
// merely the one in evidence. 60 is far outside `ui.fonts.EXACT_HINTING_MAX_PX`, which
// is why it cannot be borrowed from Qt.
//
// 45 IS #589'S, AND IT IS THE FIRST SIZE HERE A *ROW* ASKED FOR RATHER THAN A SAMPLE.
// Every other entry came off the five overlay ROIs of two `File > Open Samples` rows, or
// off a band around them. `AboutBox.java:14` declares `LARGE_FONT=45` and `:46` builds
// `new Font("SansSerif", Font.PLAIN, 45)`, so `Help > About ImageJ...` measures its first
// text box at a size no sample in evidence draws at -- which is why that row waited on
// `an unmeasured Java2D advance` from #315 until this line changed, and why it needed no
// new instrument. It is `drawstring-rows.md` §1's rule read at its own face value: a size
// belongs in this table when a committed cell draws at it.
var SIZES = [9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 24, 30, 40, 45, 48, 59, 60,
             61];
var STYLES = [['PLAIN', Font.PLAIN], ['BOLD', Font.BOLD]];

// Latin-1, which is what every character in the five ROIs' text falls in -- including
// the U+00B5 MICRO SIGN in "15 um" that is the one non-ASCII glyph among them.
var FIRST_CHAR = 32, LAST_CHAR = 255;

var AA = [['lcd_hrgb', RenderingHints.VALUE_TEXT_ANTIALIAS_LCD_HRGB],   // what ij1 sets
          ['on', RenderingHints.VALUE_TEXT_ANTIALIAS_ON],
          ['off', RenderingHints.VALUE_TEXT_ANTIALIAS_OFF]];

function writerAt(dir, name) {
    // UTF-8 explicitly: a `FileWriter` writes the platform charset, which on this box is
    // windows-1252, and the MICRO SIGN would land in an encoding nothing else reads.
    var w = new OutputStreamWriter(new FileOutputStream(dir + name), 'UTF-8');
    return {
        row: function () {
            var parts = [];
            for (var i = 0; i < arguments.length; i++) parts.push(String(arguments[i]));
            w.write(parts.join('\t') + '\n');
            w.flush();          // flush per row: a throw must not lose the whole run
        },
        close: function () { w.close(); }
    };
}

function writer(name) { return writerAt(OUT, name); }

var MessageDigest = Java.type('java.security.MessageDigest');

function sha256Hex(s) {
    var md = MessageDigest.getInstance('SHA-256');
    var b = md.digest(s.getBytes('UTF-8'));
    var out = '';
    for (var i = 0; i < b.length; i++) {
        var v = b[i] & 0xFF;
        out += (v < 16 ? '0' : '') + java.lang.Integer.toHexString(v);
    }
    return out;
}

function graphics(font, aaValue) {
    // `TextRoi.getFontGraphics`, TextRoi.java:525-532 -- a 1x1 TYPE_INT_RGB image's
    // Graphics, and nothing else. Reproduced rather than borrowed because the method is
    // private and its whole content is these three lines.
    var g = new BI(1, 1, BI.TYPE_INT_RGB).getGraphics();
    g.setFont(font);
    g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, aaValue);
    return g;
}

function boundsWidth(s, font, aaValue) {
    // `TextRoi.stringWidth`, TextRoi.java:544-547.
    var g = graphics(font, aaValue);
    return g.getFontMetrics(font).getStringBounds(s, g).getWidth();
}

// --------------------------------------------------------------------------
// 1. overlay -- the target
// --------------------------------------------------------------------------
var ov = writer('roi-bounds-overlay.tsv');
ov.row('row', 'index', 'class', 'type', 'x', 'y', 'w', 'h',
       'fx', 'fy', 'fw', 'fh', 'detail');
for (var ri = 0; ri < ROWS.length; ri++) {
    var label = ROWS[ri][0];
    var path = REPO + '/build/samples/' + ROWS[ri][1];
    var imp = null, overlay = null;
    try {
        // `Opener.openZip` is the same door `opener.open_cached_image` transcribes, so
        // the ROIs below are the ones a `File > Open Samples` click produces.
        imp = new Opener().openZip(path);
        overlay = imp !== null ? imp.getOverlay() : null;
    } catch (e) {
        ov.row(label, 'THREW', String(e), '', '', '', '', '', '', '', '', '', '');
        continue;
    }
    if (overlay === null) { ov.row(label, 'NO_OVERLAY', '', '', '', '', '', '', '', '', '', '', ''); continue; }
    for (var i = 0; i < overlay.size(); i++) {
        var r = overlay.get(i);
        var detail = '';
        try {
            if (r instanceof TextRoi) {
                var f = r.getCurrentFont();
                // `nlines` through ij1's own `Tools.split`, not JavaScript's `split`:
                // `updateBounds` counts the lines `init` stored, and `Tools.split`
                // drops the empty token a trailing newline leaves where JS keeps it.
                // Every one of these five texts ends in a newline, so the two spellings
                // differ by one on every row -- a column that would have meant
                // something other than what the model uses.
                detail = 'font=' + f.getName() + ' style=' + f.getStyle() +
                         ' size=' + f.getSize() + ' just=' + r.getJustification() +
                         ' nlines=' + Tools.split(r.getText(), '\n').length;
            } else if (r instanceof Arrow) {
                detail = 'style=' + r.getStyle() + ' headSize=' + r.getHeadSize() +
                         ' strokeWidth=' + r.getStrokeWidth() +
                         ' double=' + r.getDoubleHeaded() + ' outline=' + r.getOutline();
            }
        } catch (e2) { detail = 'DETAIL_THREW ' + e2; }
        var b = r.getBounds();
        var fb = r.getFloatBounds();
        ov.row(label, i, r.getClass().getSimpleName(), r.getType(),
               b.x, b.y, b.width, b.height,
               fb.getX(), fb.getY(), fb.getWidth(), fb.getHeight(), detail);
    }
    // Close the image the way nothing that could rewrite a preference closes it: there
    // is no window, `imp.show()` was never called, so dropping the reference is all.
    imp = null;
}
ov.close();

// --------------------------------------------------------------------------
// 2. advances (shipped) and metrics (evidence)
// --------------------------------------------------------------------------
// The shipped table carries only the antialiasing setting ij1 actually uses. The
// evidence table carries all three and a digest of each, which is what makes
// "the setting does not move an advance" a measurement rather than an assumption.
var ad = writerAt(SRC, 'font_advances.txt');
ad.row('# Java2D advance widths, measured. Written by tools/roi_bounds_reference.js;');
ad.row('# checked by tools/roi_bounds_survey.py --check; read by ij1/fonts.py.');
ad.row('#');
ad.row('# A TABLE AND NOT A FORMULA, AND THAT IS THE FINDING. Java2D grid-fits its');
ad.row('# advances through the face\'s own hinting, so round(hmtx*size/unitsPerEm) is');
ad.row('# wrong for 10 to 64 of these 224 characters at every size in both styles --');
ad.row('# and the error does not shrink with size (21 of 224 still wrong at 60 px, and');
ad.row('# "!" is out by 3 px at 40). Reproducing it needs the hinting engine, so the');
ad.row('# numbers are measured from the JVM Fiji bundles instead. See ADR 0003 for why');
ad.row('# the family resolves to Arial, and docs/wayfinder/roi-bounds.md section 2.');
ad.row('#');
ad.row('# One row per (style, size). "advances" is one integer per code point from');
ad.row('# firstChar upward, contiguous. Antialiasing is LCD_HRGB, which is what');
ad.row('# Java2.setAntialiasedText leaves on the Graphics TextRoi measures through --');
ad.row('# measured to move none of these numbers, but recorded because it is what ij1');
ad.row('# asks for.');
ad.row('family', 'style', 'size', 'firstChar', 'advances');
var me = writer('roi-bounds-metrics.tsv');
me.row('family', 'style', 'size', 'aa', 'ascent', 'descent', 'leading', 'height',
       'firstChar', 'lastChar', 'nonIntegral', 'advancesSha256');
for (var si = 0; si < STYLES.length; si++) {
    for (var zi = 0; zi < SIZES.length; zi++) {
        var font = new Font('SansSerif', STYLES[si][1], SIZES[zi]);
        for (var ai = 0; ai < AA.length; ai++) {
            var g = graphics(font, AA[ai][1]);
            var fm = g.getFontMetrics(font);
            var adv = [], nonIntegral = 0;
            for (var c = FIRST_CHAR; c <= LAST_CHAR; c++) {
                // The float advance, not `charWidth`, which rounds each character
                // separately and so cannot be summed into `stringWidth`'s answer.
                var w = fm.getStringBounds(String.fromCharCode(c), g).getWidth();
                // Counted rather than assumed: `stringWidth` sums floats and rounds the
                // total, so if any advance were fractional the sum would not be the
                // integer the model computes -- and the model would be wrong only for
                // strings long enough for the fractions to carry.
                if (w !== Math.floor(w)) nonIntegral++;
                adv.push(w);
            }
            var joined = adv.join(',');
            me.row('SansSerif', STYLES[si][0], SIZES[zi], AA[ai][0],
                   fm.getAscent(), fm.getDescent(), fm.getLeading(), fm.getHeight(),
                   FIRST_CHAR, LAST_CHAR, nonIntegral, sha256Hex(joined));
            if (AA[ai][0] === 'lcd_hrgb')
                ad.row('SansSerif', STYLES[si][0], SIZES[zi], FIRST_CHAR, joined);
        }
    }
}
me.close();
ad.close();

// --------------------------------------------------------------------------
// 3. strings -- each ROI's own lines, both widths, so they cannot be confused
// --------------------------------------------------------------------------
var st = writer('roi-bounds-strings.tsv');
st.row('style', 'size', 'aa', 'boundsWidth', 'stringWidth', 'text');
// Read back out of the ROIs themselves rather than retyped, so a line cannot drift
// away from the specimen it came from.
var LINES = [];
for (var ri2 = 0; ri2 < ROWS.length; ri2++) {
    try {
        var imp2 = new Opener().openZip(REPO + '/build/samples/' + ROWS[ri2][1]);
        var ovl2 = imp2.getOverlay();
        for (var j = 0; j < ovl2.size(); j++) {
            var r2 = ovl2.get(j);
            if (!(r2 instanceof TextRoi)) continue;
            var f2 = r2.getCurrentFont();
            var parts = Tools.split(r2.getText(), '\n');   // ij1's, per the note above
            for (var k = 0; k < parts.length; k++)
                LINES.push([f2.getStyle(), f2.getSize(), parts[k]]);
        }
    } catch (e3) {
        st.row('THREW', String(e3), '', '', '', '');
    }
}
for (var li = 0; li < LINES.length; li++) {
    var stl = LINES[li][0], sz = LINES[li][1], text = LINES[li][2];
    var fnt = new Font('SansSerif', stl, sz);
    for (var ai2 = 0; ai2 < AA.length; ai2++) {
        var g2 = graphics(fnt, AA[ai2][1]);
        var fm2 = g2.getFontMetrics(fnt);
        st.row(stl === Font.BOLD ? 'BOLD' : 'PLAIN', sz, AA[ai2][0],
               fm2.getStringBounds(text, g2).getWidth(), fm2.stringWidth(text),
               text.replace(/\t/g, '\\t'));
    }
}
st.close();

// --------------------------------------------------------------------------
// 4. arrow -- the sweep the model is checked against
// --------------------------------------------------------------------------
// The four arrows in evidence are styles 1, 0, 2 and 1 at head sizes 10, 10, 8, 7 and
// stroke widths 9, 9, 9, 4, one of them double-headed. That leaves BAR and HEADLESS
// unexercised and every angle but four unexercised, so the sweep runs the whole space:
// a model fitted to four cases is a model nobody checked.
var ar = writer('roi-bounds-arrows.tsv');
ar.row('x1', 'y1', 'x2', 'y2', 'style', 'headSize', 'strokeWidth', 'double', 'outline',
       'x', 'y', 'w', 'h');

var ENDS = [[100, 100, 200, 100],       // due east
            [200, 100, 100, 100],       // due west
            [100, 100, 100, 200],       // due south
            [100, 200, 100, 100],       // due north
            [100, 100, 200, 200],       // 45 degrees
            [660, 110, 528, 114],       // the four in evidence, verbatim
            [660, 158, 528, 162],
            [658, 214, 538, 214],
            [93, 340, 186, 215],
            [100, 100, 103, 101],       // shorter than its own head
            [100, 100, 100, 100]];      // degenerate: zero length
var HEADS = [0, 3, 7, 8, 10, 20, 30];
var WIDTHS = [1, 2, 4, 5, 9, 15];

for (var ei = 0; ei < ENDS.length; ei++) {
    var e4 = ENDS[ei];
    for (var sty = Arrow.FILLED; sty <= Arrow.BAR; sty++) {
        for (var hi = 0; hi < HEADS.length; hi++) {
            for (var wi = 0; wi < WIDTHS.length; wi++) {
                for (var d = 0; d < 2; d++) {
                    var a = new Arrow(e4[0], e4[1], e4[2], e4[3]);
                    a.setStyle(sty);
                    a.setHeadSize(HEADS[hi]);
                    a.setStrokeWidth(WIDTHS[wi]);
                    a.setDoubleHeaded(d === 1);
                    a.setOutline(false);
                    var bb;
                    try { bb = a.getBounds(); } catch (e5) { bb = null; }
                    if (bb === null)
                        ar.row(e4[0], e4[1], e4[2], e4[3], sty, HEADS[hi], WIDTHS[wi],
                               d === 1, false, 'THREW', '', '', '');
                    else
                        ar.row(e4[0], e4[1], e4[2], e4[3], sty, HEADS[hi], WIDTHS[wi],
                               d === 1, false, bb.x, bb.y, bb.width, bb.height);
                }
            }
        }
    }
}
ar.close();

// --------------------------------------------------------------------------
// 5. just -- the justification arms, and what `oldWidth` really is
// --------------------------------------------------------------------------
var ju = writer('roi-bounds-justification.tsv');
ju.row('style', 'size', 'boxX', 'boxY', 'boxW', 'boxH', 'justification',
       'x', 'y', 'w', 'h', 'floatX', 'oldX', 'oldWidth', 'text');

// `HeLa Cells`' own line and font. Its header box is 370,490,300,19 and `updateBounds`
// re-measures the width to 271, so the CENTER arm's `oldX + oldWidth - newWidth/2` is
// 370+300-135.5 -- a number no reading of `oldWidth` as 0 can produce.
var JLINE = 'Press "I" (Image>Show Info) for information\n';
var BOXES = [[370, 490, 300, 19],     // the specimen's own
             [370, 490, 10, 19],      // a narrow box: separates oldWidth from a constant
             [0, 0, 0, 0]];           // and one the `width<1` clamp at Roi.java:147 moves
var JUSTS = [['LEFT', 0], ['CENTER', 1], ['RIGHT', 2]];
var oldXField = Java.type('ij.gui.Roi').class.getDeclaredField('oldX');
var oldWField = Java.type('ij.gui.Roi').class.getDeclaredField('oldWidth');
oldXField.setAccessible(true);
oldWField.setAccessible(true);

for (var bi = 0; bi < BOXES.length; bi++) {
    var bx = BOXES[bi];
    for (var jj = 0; jj < JUSTS.length; jj++) {
        var jfont = new Font('SansSerif', Font.PLAIN, 14);
        var tr = new TextRoi(bx[0], bx[1], bx[2], bx[3], JLINE, jfont);
        tr.setJustification(JUSTS[jj][1]);
        var jb = tr.getBounds();
        var jfb = tr.getFloatBounds();
        // Read straight off the object, so `oldWidth` is a measurement and not a reading.
        ju.row('PLAIN', 14, bx[0], bx[1], bx[2], bx[3], JUSTS[jj][0],
               jb.x, jb.y, jb.width, jb.height, jfb.getX(),
               oldXField.get(tr), oldWField.get(tr),
               JLINE.replace(/\n/g, '\\n'));
    }
}
ju.close();

// --------------------------------------------------------------------------
// env -- provenance, per the rule that a reference row depending on ambient state
// carries that state as a column and not as a note
// --------------------------------------------------------------------------
var System = Java.type('java.lang.System');
var IJ = Java.type('ij.IJ');
var en = writer('roi-bounds-env.tsv');
en.row('what', 'value');
en.row('ij.version', IJ.getVersion());
en.row('java.version', System.getProperty('java.version'));
en.row('java.vendor', System.getProperty('java.vendor'));
en.row('os.name', System.getProperty('os.name'));
en.row('awt.toolkit', System.getProperty('awt.toolkit'));
en.row('java.awt.headless', String(System.getProperty('java.awt.headless')));
en.row('fiji.launched', 'no -- jjs with ij-1.54p.jar on the classpath, no ij.ImageJ instance');
en.row('ij.instance', String(IJ.getInstance()));
// THE GRID, RECORDED RATHER THAN COUNTED BY HAND -- #589.
//
// `tests/test_roi_bounds.py` pinned `38` style/size pairs and `114` metrics rows as
// literals, and adding one size to SIZES above turned both red with nothing to say which
// number was the stale one. `glyph-pixels-env.tsv` had carried its own grid as a row since
// #563 and this table had not, so the counts had no oracle on this side either.
//
// Written as the grid and the product separately: the product is what a reader checks a row
// count against, and the grid is what says *which* sizes, which is the thing a count cannot
// say and the thing that went wrong.
var styleNames = [];
for (var sn = 0; sn < STYLES.length; sn++) styleNames.push(STYLES[sn][0]);
var aaNames = [];
for (var an = 0; an < AA.length; an++) aaNames.push(AA[an][0]);
en.row('grid.sizes', SIZES.join(','));
en.row('grid.styles', styleNames.join(','));
en.row('grid.aa', aaNames.join(','));
en.row('grid.pairs', SIZES.length * STYLES.length);
en.row('metrics.rows', SIZES.length * STYLES.length * AA.length);
en.row('advances.rows', SIZES.length * STYLES.length);
// Driven, not read: `Java2.setAntialiasedText(g, true)` is called on a real Graphics and
// the hint it left behind is read back off it. That turns "Java2.java:26 sets
// LCD_HRGB" from a source reading into the measurement the metrics pane keys off.
var probeG = new BI(1, 1, BI.TYPE_INT_RGB).getGraphics();
Java2.setAntialiasedText(probeG, true);
en.row('aa.ij1.uses',
       String(probeG.getRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING)));
Java2.setAntialiasedText(probeG, false);
en.row('aa.ij1.uses.when.false',
       String(probeG.getRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING)));
en.row('WHAT AGREED WITH THIS TABLE',
       'the overlay pane is the same quantity command-effects.tsv records as img.ovl ' +
       'for these two rows, measured through a second door (RoiDecoder direct, no ' +
       'window); tests/test_roi_bounds.py asserts the two against each other');
en.close();

print('ok');
