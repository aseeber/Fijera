// What ij1's own canvas path makes of a colour image and a 32-bit float image.
//
//     jjs -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/canvas_pixels_reference.js
//
// Run with the jjs in Fiji's bundled JRE, so the pixels come from the same JVM Fiji uses
// and NO FIJI IS LAUNCHED:
//
//   C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe
//
// `docs/agents/measuring.md` technique 3 for why that works, and #60's
// `tools/roi_bounds_reference.js` for the nearest prior art. The difference from that one
// is how far up the stack it reaches: this drives **ij1's own `Opener`** on the real
// specimen files and then calls **`ImagePlus.getImage()`** -- `ImagePlus.java:597-601`,
// the exact door `ImageCanvas` goes through -- so what is recorded is the whole chain
// from bytes on disk to a `BufferedImage`, with ij1 as the authority at every step.
//
// #63's second acceptance criterion asks for the widget reference pixel "inside the
// running Fiji". This is the same reference at less risk and it is worth saying why the
// substitution is sound rather than convenient: `ColorProcessor`, `FloatProcessor` and
// `Opener` need no `ij.ImageJ` instance -- the `env` pane proves the classes came out of
// the pinned `ij-1.54p.jar` -- and nothing on this path can reach
// `Prefs.savePreferences`, which has two call sites in the whole tree and neither is
// here. A launch would put `~/.imagej/IJ_Prefs.txt` at risk for no extra evidence.
//
// WHAT THIS IS EVIDENCE ABOUT
//
// #63. `ui/canvas.py` builds one `QImage` with `Format_Grayscale8` and
// `ImagePlus.display_plane` had arms for three of ij1's five image types, so a colour
// image could be *read* and not *shown*. Six panes, each a different kind of claim:
//
//   env      -- where the classes came from, and the reflection answer to criterion 1
//               (below). The provenance, so no other pane has to assert it.
//   rgb      -- `rgb.tif`'s whole 64x64 raster in hex, one text row per image row.
//               The TARGET for COLOR_RGB, small enough to commit entire.
//   float    -- `float.tif`'s whole 64x64 8-bit raster, likewise, plus the display range
//               ij1 read out of the file. The TARGET for GRAY32.
//   big      -- `cardio.dcm.zip` at 1000x1000, which is 1e6 pixels and cannot be
//               committed entire: a digest of the full raster plus probe pixels chosen
//               by scanning to the EXTREMES rather than taking the first matches
//               (measuring.md), so a mismatch is localisable and not merely detected.
//   sweep    -- a synthetic `FloatProcessor` over values no specimen has -- negatives,
//               NaN, both infinities, exactly the range ends, past the top -- at seven
//               ranges including the two degenerate ones. What the arithmetic is CHECKED
//               against; `float.tif` alone cannot separate `255/(max-min)` from
//               `256/(max-min+1)` convincingly, and it has no NaN at all.
//   nan      -- the same processor with the range UNSET, so `findMinAndMax` runs. ij1
//               skips NaN there (`FloatProcessor.java:95-115`); numpy's `.min()` does
//               not, so this pane is the one that says which answer is ij1's.
//
// CRITERION 1, MEASURED RATHER THAN READ
//
// The ticket asks which of `create8BitImage` / `createImage` the canvas path reaches,
// "with the other refused by name". The answer is not one method for both types:
//
//   * `ColorProcessor` DOES NOT DECLARE `create8BitImage` AT ALL. The base
//     `ImageProcessor.create8BitImage` is a stub returning null (`:2808`), overridden by
//     `ByteProcessor` (`:1310`), `ShortProcessor`, `FloatProcessor` (`:211-212`) and
//     `IntProcessor` -- not by `ColorProcessor`. Invoked on one by reflection it returns
//     **null**, and the `env` pane records both facts.
//   * `ColorProcessor.createImage` (`:64-65`) is four lines into `createBufferedImage`
//     (`:68-80`), which wraps the packed `int[]` in a
//     `DirectColorModel(24, 0xff0000, 0xff00, 0xff)` and applies **no display range**.
//     The `env` pane drives that too: writing the private `min`/`max` fields and drawing
//     again leaves every pixel where it was, where `setMinAndMax` moves them -- because
//     it rewrites the pixels themselves (`ColorProcessor.java:181-185`, #55's finding).
//   * `FloatProcessor.createImage` (`:157-186`) DOES reach `create8BitImage` -- but the
//     PRIVATE `create8BitImage(boolean)` at `:190-207`. The no-arg override at
//     `:211-212` is `TypeConverter`'s door (`TypeConverter.java:78,97`), not the
//     canvas's, and it is `create8BitImage(false)`.
//
// So one door for both -- `createImage` -- and the 8-bit step exists only under
// `FloatProcessor`'s. The `env` pane lists every declared method of all six processors
// so that claim is a measurement and not a reading.
var FileOutputStream = Java.type('java.io.FileOutputStream');
var OutputStreamWriter = Java.type('java.io.OutputStreamWriter');
var MessageDigest = Java.type('java.security.MessageDigest');
var Class = java.lang.Class;

var Opener = Java.type('ij.io.Opener');
var ColorProcessor = Java.type('ij.process.ColorProcessor');
var FloatProcessor = Java.type('ij.process.FloatProcessor');

var REPO = 'F:/PyFiji';
var OUT = REPO + '/docs/wayfinder/';
var SPECIMENS = REPO + '/docs/wayfinder/tiff-specimens/';
// `build/samples/` is where `tools/samples_survey.py` keeps the 36 rows it pins by
// digest, so naming a file there names a public download and not this machine.
var SAMPLES = REPO + '/build/samples/';

function writer(name) {
    // UTF-8 explicitly -- a `FileWriter` writes the platform charset (windows-1252 here)
    // -- and flush per row, so a throw leaves a partial dump rather than 0 bytes.
    var w = new OutputStreamWriter(new FileOutputStream(OUT + name), 'UTF-8');
    return {
        row: function () {
            var parts = [];
            for (var i = 0; i < arguments.length; i++) parts.push(String(arguments[i]));
            w.write(parts.join('\t') + '\n');
            w.flush();
        },
        close: function () { w.close(); }
    };
}

function hex(v, digits) {
    var s = java.lang.Integer.toHexString(v >>> 0);
    while (s.length() < digits) s = '0' + s;
    return String(s);
}

function sha256Hex(bytes) {
    var b = MessageDigest.getInstance('SHA-256').digest(bytes);
    var out = '';
    for (var i = 0; i < b.length; i++) out += hex(b[i] & 0xFF, 2);
    return out;
}

// Nashorn prints a Java double as a JavaScript number, so a 1.0 comes out as `1` and a
// reference parsed back mismatches for a formatting reason while nothing is wrong
// (measuring.md). Write Java's own formatting, which Python's `float()` reads -- NaN,
// Infinity and -Infinity included.
function dbl(v) { return String(java.lang.Double.toString(v)); }

// ---------------------------------------------------------------------------
// env -- provenance, and criterion 1
// ---------------------------------------------------------------------------
function paneEnv() {
    var w = writer('canvas-pixels-env.tsv');
    w.row('key', 'value');
    w.row('generator', 'tools/canvas_pixels_reference.js');
    w.row('java.version', java.lang.System.getProperty('java.version'));
    w.row('java.vendor', java.lang.System.getProperty('java.vendor'));
    w.row('ij.version', Java.type('ij.ImageJ').VERSION + Java.type('ij.ImageJ').BUILD);
    w.row('ij.codesource', ColorProcessor.class.getProtectionDomain()
                             .getCodeSource().getLocation());
    w.row('fiji.launched', 'no -- jjs, see the header');

    // Every declared method of the six processors whose name is one of the three in
    // question. An absence is the finding here, so the list has to be able to show a
    // presence: `ColorProcessor` comes out with no `create8BitImage` row at all.
    var names = ['ImageProcessor', 'ByteProcessor', 'ShortProcessor',
                 'FloatProcessor', 'ColorProcessor', 'IntProcessor'];
    for (var i = 0; i < names.length; i++) {
        var c = Class.forName('ij.process.' + names[i]);
        var ms = c.getDeclaredMethods();
        var found = [];
        for (var j = 0; j < ms.length; j++) {
            var m = ms[j];
            var n = String(m.getName());
            if (n == 'create8BitImage' || n == 'createImage' || n == 'createBufferedImage')
                found.push(n + '/' + m.getParameterTypes().length);
        }
        found.sort();
        w.row('declares.' + names[i], found.join(' '));
    }

    // The base stub, invoked on a ColorProcessor. `null` is the whole claim.
    var cp = new ColorProcessor(2, 2, Java.to([0xff112233, 0xff445566,
                                               0xff778899, 0xffaabbcc], 'int[]'));
    var stub = Class.forName('ij.process.ImageProcessor')
                 .getDeclaredMethod('create8BitImage');
    stub.setAccessible(true);
    var got = stub.invoke(cp);
    w.row('ColorProcessor.create8BitImage()', got === null ? 'null' : String(got));

    // The colour model the RGB arm has to reproduce, read off the BufferedImage.
    var img = cp.createImage();
    var dcm = img.getColorModel();
    w.row('rgb.image.class', img.getClass().getName());
    w.row('rgb.cm.class', dcm.getClass().getName());
    w.row('rgb.cm.masks', hex(dcm.getRedMask(), 6) + ' ' + hex(dcm.getGreenMask(), 6)
                          + ' ' + hex(dcm.getBlueMask(), 6));
    w.row('rgb.cm.bits', dcm.getPixelSize());
    w.row('rgb.cm.hasAlpha', dcm.hasAlpha());

    // Does the STORED range move the drawn pixels? Two doors, one control each.
    var fmin = Class.forName('ij.process.ColorProcessor').getDeclaredField('min');
    var fmax = Class.forName('ij.process.ColorProcessor').getDeclaredField('max');
    fmin.setAccessible(true); fmax.setAccessible(true);
    var fields = new ColorProcessor(2, 2, Java.to([0xff112233, 0xff445566,
                                                   0xff778899, 0xffaabbcc], 'int[]'));
    fmin.setInt(fields, 0); fmax.setInt(fields, 64);
    w.row('rgb.range.by_field', hex(fields.createImage().getRGB(1, 1), 8));
    var setter = new ColorProcessor(2, 2, Java.to([0xff112233, 0xff445566,
                                                   0xff778899, 0xffaabbcc], 'int[]'));
    setter.setMinAndMax(0, 64);
    w.row('rgb.range.by_setMinAndMax', hex(setter.createImage().getRGB(1, 1), 8));
    w.row('rgb.range.untouched', hex(0xffaabbcc, 8));

    // The float arm's colour model: the 256-entry grayscale ramp, shared and static.
    var fp = new FloatProcessor(2, 2, Java.to([0.0, 1.0, 2.0, 3.0], 'float[]'), null);
    var fimg = fp.createImage();
    var icm = fimg.getColorModel();
    w.row('float.cm.class', icm.getClass().getName());
    w.row('float.cm.size', icm.getMapSize());
    var isRamp = true;
    for (var k = 0; k < 256; k++)
        if (icm.getRed(k) != k || icm.getGreen(k) != k || icm.getBlue(k) != k)
            isRamp = false;
    w.row('float.cm.is_gray_ramp', isRamp);
    w.close();
}

// ---------------------------------------------------------------------------
// The two whole-raster panes
// ---------------------------------------------------------------------------
function openReal(path) {
    var imp = new Opener().openImage(path);
    if (imp === null) throw new java.lang.RuntimeException('openImage returned null: ' + path);
    return imp;
}

function rasterInts(img, w, h) {
    // `BufferedImage.getRGB` over the whole image. For the DirectColorModel it is the
    // packed pixel with alpha forced to 0xff (`hasAlpha` is false); for the
    // IndexColorModel it is the ramp entry, so the low byte is the 8-bit index itself.
    var out = img.getRGB(0, 0, w, h, null, 0, w);
    return out;
}

function digestOfInts(a) {
    // Big-endian widening, the same layout `tools/command_survey.bytes_of` digests, so a
    // digest here and a digest there are comparable.
    var bb = java.nio.ByteBuffer.allocate(a.length * 4);
    for (var i = 0; i < a.length; i++) bb.putInt(a[i]);
    return sha256Hex(bb.array());
}

function paneRgb() {
    var w = writer('canvas-pixels-rgb.tsv');
    var imp = openReal(SPECIMENS + 'rgb.tif');
    var ip = imp.getProcessor();
    var W = imp.getWidth(), H = imp.getHeight();
    var img = imp.getImage();
    var px = rasterInts(img, W, H);

    // The control: the same raster taken off the processor's own `int[]` instead of off
    // the BufferedImage. They must agree, which is what proves the image WRAPS the
    // pixels rather than copying and converting them.
    var own = ip.getPixels();
    var same = true;
    for (var i = 0; i < px.length; i++)
        if ((px[i] & 0xffffff) != (own[i] & 0xffffff)) same = false;

    w.row('key', 'value');
    w.row('file', 'docs/wayfinder/tiff-specimens/rgb.tif');
    w.row('imp.type', imp.getType());
    w.row('ip.class', ip.getClass().getName());
    w.row('width', W);
    w.row('height', H);
    w.row('ip.min', dbl(ip.getMin()));
    w.row('ip.max', dbl(ip.getMax()));
    w.row('cm.class', img.getColorModel().getClass().getName());
    w.row('raster.sha256', digestOfInts(px));
    w.row('raster.matches_ip_pixels', same);
    w.row('#', 'one row per image row below: y, then `width` pixels as rrggbb');
    for (var y = 0; y < H; y++) {
        var parts = ['row', y];
        for (var x = 0; x < W; x++) parts.push(hex(px[y * W + x] & 0xffffff, 6));
        w.row.apply(null, parts);
    }
    w.close();
}

function paneFloat() {
    var w = writer('canvas-pixels-float.tsv');
    var imp = openReal(SPECIMENS + 'float.tif');
    var ip = imp.getProcessor();
    var W = imp.getWidth(), H = imp.getHeight();
    var img = imp.getImage();
    var px = rasterInts(img, W, H);

    w.row('key', 'value');
    w.row('file', 'docs/wayfinder/tiff-specimens/float.tif');
    w.row('imp.type', imp.getType());
    w.row('ip.class', ip.getClass().getName());
    w.row('width', W);
    w.row('height', H);
    // The range is the FILE's, not the data's: `float.tif` carries a saved display range
    // and its pixels run 0..70.875, so a model that fell back to the data min/max would
    // be wrong here in a way a data-derived range could never show.
    w.row('ip.min', dbl(ip.getMin()));
    w.row('ip.max', dbl(ip.getMax()));
    var stats = ip.getStatistics();
    w.row('data.min', dbl(stats.min));
    w.row('data.max', dbl(stats.max));
    w.row('cm.class', img.getColorModel().getClass().getName());
    w.row('raster.sha256', digestOfInts(px));
    w.row('#', 'one row per image row below: y, then `width` 8-bit indices as hex');
    for (var y = 0; y < H; y++) {
        var parts = ['row', y];
        for (var x = 0; x < W; x++) parts.push(hex(px[y * W + x] & 0xff, 2));
        w.row.apply(null, parts);
    }
    w.close();
}

// ---------------------------------------------------------------------------
// big -- the 1000x1000 specimen, by digest and by probes at the extremes
// ---------------------------------------------------------------------------
function probes(px, W, H) {
    // Two kinds, because the two failure modes a digest cannot localise are different.
    //
    // Track the extremes over the WHOLE raster rather than keeping the first pixels that
    // qualify: the first version of #35's probes kept four adjacent background pixels
    // all reading 254-256, a set that cannot distinguish anything (measuring.md). Here
    // the six SIGNED channel differences are the discriminating set -- any permutation
    // of r/g/b moves at least one of them -- where six "brightest channel" scores would
    // collapse onto the same white pixel and prove nothing.
    var out = [];
    var best = {};
    function keep(name, score, x, y) {
        if (!(name in best) || score > best[name].score)
            best[name] = {score: score, x: x, y: y};
    }
    for (var y = 0; y < H; y++) {
        for (var x = 0; x < W; x++) {
            var c = px[y * W + x];
            var r = (c >> 16) & 0xff, g = (c >> 8) & 0xff, b = c & 0xff;
            keep('r_over_g', r - g, x, y);
            keep('g_over_r', g - r, x, y);
            keep('g_over_b', g - b, x, y);
            keep('b_over_g', b - g, x, y);
            keep('r_over_b', r - b, x, y);
            keep('b_over_r', b - r, x, y);
            keep('max_sum', r + g + b, x, y);
            keep('min_sum', -(r + g + b), x, y);
            keep('max_spread', Math.max(r, g, b) - Math.min(r, g, b), x, y);
        }
    }
    var keys = Object.keys(best).sort();
    for (var i = 0; i < keys.length; i++)
        out.push([keys[i], best[keys[i]].x, best[keys[i]].y]);

    // And a fixed geometric set, whose job is the other failure: a stride, origin or
    // row-order error moves these and leaves the channel extremes alone.
    var xs = [0, (W >> 1), W - 1], ys = [0, (H >> 1), H - 1];
    var names = ['lo', 'mid', 'hi'];
    for (var a = 0; a < 3; a++)
        for (var b2 = 0; b2 < 3; b2++)
            out.push(['at_' + names[a] + '_' + names[b2], xs[a], ys[b2]]);
    return out;
}

function paneBig() {
    var w = writer('canvas-pixels-big.tsv');
    var imp = openReal(SAMPLES + 'cardio.dcm.zip');
    var ip = imp.getProcessor();
    var W = imp.getWidth(), H = imp.getHeight();
    var img = imp.getImage();
    var px = rasterInts(img, W, H);

    w.row('key', 'value');
    w.row('file', 'build/samples/cardio.dcm.zip');
    w.row('label', 'Cardio (RGB DICOM)');
    w.row('imp.type', imp.getType());
    w.row('ip.class', ip.getClass().getName());
    w.row('width', W);
    w.row('height', H);
    w.row('ip.min', dbl(ip.getMin()));
    w.row('ip.max', dbl(ip.getMax()));
    w.row('cm.class', img.getColorModel().getClass().getName());
    w.row('raster.sha256', digestOfInts(px));
    // A digest agrees or does not; the probes say WHERE, and they are chosen at the
    // extremes so no two of them are the same kind of pixel.
    w.row('#', 'probe pixels below: probe, name, x, y, rrggbb');
    var ps = probes(px, W, H);
    for (var i = 0; i < ps.length; i++)
        w.row('probe', ps[i][0], ps[i][1], ps[i][2],
              hex(px[ps[i][2] * W + ps[i][1]] & 0xffffff, 6));
    // Row digests every 64th row, so a mismatch narrows to a band without committing
    // 6 MB of hex.
    w.row('#', 'row-band digests below: band, y, sha256 of that single row');
    for (var y = 0; y < H; y += 64) {
        var one = java.nio.ByteBuffer.allocate(W * 4);
        for (var x = 0; x < W; x++) one.putInt(px[y * W + x]);
        w.row('band', y, sha256Hex(one.array()));
    }
    w.close();
}

// ---------------------------------------------------------------------------
// sweep -- the float arithmetic where no specimen reaches
// ---------------------------------------------------------------------------
// Values no file in the tree has, plus the ones `float.tif` does have. NaN and the two
// infinities are here because `create8BitImage` has no guard for them and what it does
// is therefore a measurement; the two straddling pairs are here because a boundary
// separates `+0.5` rounding from truncation where a midpoint sample does not.
var SWEEP_VALUES = [
    -1.0e30, -1.0, -0.5, -0.0, 0.0, 1.0e-30, 0.4999, 0.5, 0.5001,
    1.0, 1.5, 2.0, 3.125, 10.0, 60.2499, 60.25, 60.2501, 70.875,
    100.0, 255.0, 256.0, 1.0e30,
    java.lang.Float.NaN, java.lang.Float.POSITIVE_INFINITY,
    java.lang.Float.NEGATIVE_INFINITY];

// Seven ranges. `(0,255)` is the ordinary one, `(0.5,60.25)` is `float.tif`'s own,
// `(-10,10)` puts the subtraction on the other side of zero, `(0,1)` makes the scale
// enormous, and the last three are degenerate: `(5,5)` divides by zero, `(10,5)` is
// inverted, and `(0,0)` is `setMinAndMax`'s reset sentinel (`FloatProcessor.java:124-126`),
// which does NOT store the pair at all.
var SWEEP_RANGES = [[0.0, 255.0], [0.5, 60.25], [-10.0, 10.0], [0.0, 1.0],
                    [5.0, 5.0], [10.0, 5.0], [0.0, 0.0]];

function paneSweep() {
    var w = writer('canvas-pixels-sweep.tsv');
    w.row('#', 'FloatProcessor.createImage over one row of contrived values, per range.');
    w.row('#', 'ask_min/ask_max are what setMinAndMax was CALLED with; ip_min/ip_max are');
    w.row('#', 'what it stored -- (0,0) resets and the two differ there.');
    w.row('ask_min', 'ask_max', 'ip_min', 'ip_max', 'value', 'drawn');
    for (var r = 0; r < SWEEP_RANGES.length; r++) {
        var lo = SWEEP_RANGES[r][0], hi = SWEEP_RANGES[r][1];
        for (var i = 0; i < SWEEP_VALUES.length; i++) {
            // One processor per value: `pixels8` and `image` are cached on the
            // processor, so reusing one would record the first value's answer forever.
            var fp = new FloatProcessor(1, 1, Java.to([SWEEP_VALUES[i]], 'float[]'), null);
            fp.setMinAndMax(lo, hi);
            var drawn = fp.createImage().getRGB(0, 0) & 0xff;
            w.row(dbl(lo), dbl(hi), dbl(fp.getMin()), dbl(fp.getMax()),
                  dbl(SWEEP_VALUES[i]), drawn);
        }
    }
    w.close();
}

// ---------------------------------------------------------------------------
// nan -- the range ij1 derives when nobody set one
// ---------------------------------------------------------------------------
// Each case is a whole plane, because `findMinAndMax` scans the plane and the answer is
// a property of the set. The NaN cases are the point: numpy's `.min()` returns NaN where
// ij1's loop skips it (`FloatProcessor.java:95-115` -- it walks forward to the first
// non-NaN, seeds min and max from it, and every later comparison is false for a NaN).
var NAN = java.lang.Float.NaN;
var NAN_CASES = [
    ['plain', [1.0, 2.0, 3.0, 4.0]],
    ['leading_nan', [NAN, 2.0, 3.0, 4.0]],
    ['trailing_nan', [1.0, 2.0, 3.0, NAN]],
    ['interior_nan', [1.0, NAN, 3.0, 4.0]],
    ['all_nan', [NAN, NAN, NAN, NAN]],
    ['negatives', [-4.0, -2.0, 0.0, 2.0]],
    ['one_value', [7.0, 7.0, 7.0, 7.0]],
    ['with_infinity', [1.0, java.lang.Float.POSITIVE_INFINITY, 3.0, 4.0]]];

function paneNan() {
    var w = writer('canvas-pixels-nan.tsv');
    w.row('#', 'FloatProcessor with the range UNSET: findMinAndMax runs, then createImage.');
    w.row('case', 'pixels', 'found_min', 'found_max', 'drawn');
    for (var i = 0; i < NAN_CASES.length; i++) {
        var name = NAN_CASES[i][0], vals = NAN_CASES[i][1];
        var fp = new FloatProcessor(vals.length, 1, Java.to(vals, 'float[]'), null);
        var img = fp.createImage();
        var drawn = [];
        for (var x = 0; x < vals.length; x++) drawn.push(img.getRGB(x, 0) & 0xff);
        var shown = [];
        for (var j = 0; j < vals.length; j++) shown.push(dbl(vals[j]));
        w.row(name, shown.join(','), dbl(fp.getMin()), dbl(fp.getMax()), drawn.join(','));
    }
    w.close();
}

// ---------------------------------------------------------------------------
// cast -- what `setMinAndMax` STORES, isolated from what it draws
// ---------------------------------------------------------------------------
// `FloatProcessor.setMinAndMax` takes two `double`s and stores two `float`s
// (`FloatProcessor.java:128-129`), so a 32-bit image quantises its display range on the
// way in exactly as `ShortProcessor` rounds its and `ColorProcessor` truncates its. Every
// range in the `sweep` pane happens to be exactly representable, so that pane cannot see
// the cast at all: these rows are the ones that can. `1.0E40` is the interesting end --
// it overflows float32 and comes back as an infinity, which is not "a big number".
var CAST_RANGES = [[0.5, 60.25], [0.1, 0.2], [1.0 / 3.0, 2.0 / 3.0],
                   [-0.1, 1.0e-40], [-1.0e40, 1.0e40], [16777217.0, 16777219.0]];

function paneCast() {
    var w = writer('canvas-pixels-cast.tsv');
    w.row('#', 'FloatProcessor.setMinAndMax(double,double) then getMin/getMax.');
    w.row('ask_min', 'ask_max', 'stored_min', 'stored_max');
    for (var i = 0; i < CAST_RANGES.length; i++) {
        var fp = new FloatProcessor(1, 1, Java.to([0.0], 'float[]'), null);
        fp.setMinAndMax(CAST_RANGES[i][0], CAST_RANGES[i][1]);
        w.row(dbl(CAST_RANGES[i][0]), dbl(CAST_RANGES[i][1]),
              dbl(fp.getMin()), dbl(fp.getMax()));
    }
    w.close();
}

// ---------------------------------------------------------------------------
var PANES = [['env', paneEnv], ['rgb', paneRgb], ['float', paneFloat],
             ['big', paneBig], ['sweep', paneSweep], ['nan', paneNan],
             ['cast', paneCast]];
for (var p = 0; p < PANES.length; p++) {
    try {
        PANES[p][1]();
        print('ok   ' + PANES[p][0]);
    } catch (e) {
        // Guard each pane: a throw in one must not cost the others, and the pane that
        // failed has to be named rather than merely missing.
        print('FAIL ' + PANES[p][0] + ': ' + e);
    }
}
