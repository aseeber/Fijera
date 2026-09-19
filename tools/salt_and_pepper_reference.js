// What ij1 1.54p itself makes of `ij.plugin.filter.SaltAndPepper` — the one row of
// `Process ▸ Noise ▸ Salt and Pepper`, the two public methods under it, and the
// `java.util.Random` method neither this port nor any other row has needed before.
//
// Run:
//   .venv/Scripts/python.exe tools/salt_and_pepper_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/salt_and_pepper_reference.js
//   .venv/Scripts/python.exe tools/salt_and_pepper_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which
// is the census refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes `docs/wayfinder/salt-and-pepper-reference.tsv` and `-env.tsv`, which
// `tests/test_salt_and_pepper.py` reads back and compares cell for cell against PyFiji's
// own `salt_and_pepper` and `java_random`. Findings in
// `docs/wayfinder/salt-and-pepper-rows.md`
// ([#432](https://github.com/aseeber/PyFiji/issues/432)).
//
// THE ROW CANNOT BE SEEDED AND THIS ORACLE SEEDS IT, WHICH IS NOT A CONTRADICTION
// ------------------------------------------------------------------------------
// `docs/wayfinder/sampled-cells.tsv:13` measured this row's cell as a **draw** and left a
// standing instruction: *assert the call and the 0.05 fraction, not `img.px`*, because
// *"`SaltAndPepper.r` is a field initialiser"* — `ImageProcessor.setRandomSeed` reaches
// `ImageProcessor.rnd` (`:117`), a different generator, so no macro and no dialog can put a
// known number into this class's own `Random`.
//
// That is a fact about **what a user can reach**, and it stays true. It is not a fact about
// what an instrument can reach: `measuring.md` §1's *"Reflection reaches ij1's
// package-private statics"* applies to a package-private **instance field** in exactly the
// same way, and `Field.set` changes the seed without touching a line of the method under
// measurement. So every `add` and `row` row here installs `new Random(seed)` in that field
// and the answers are pixel-exact — which is the whole difference between #93's seeded
// `noise` reference and a table of statistics.
//
// The `unseeded` group is what keeps the two claims apart: two `add` calls on the same
// specimen through the **shipped** field initialiser, with only *whether they agreed* as the
// committed cell. `cell-reproducibility.tsv:269` said `img.px` moves; this says it from a
// second instrument, and says it in a cell a re-run reproduces.
//
// AND THE END STATE IS A COLUMN, BECAUSE THE DRAW COUNT IS DATA
// ------------------------------------------------------------
// `java.util.Random.seed` is a `private final AtomicLong`, and reading its 48 bits after a
// row says exactly how many times the generator stepped. That is the observable this class
// needs and `out_md5` cannot supply: a pixel written twice is invisible in the image and
// visible in the state, and `nextInt`'s rejection loop consumes a draw whose only trace is
// there. The `rng` column is those 48 bits, and PyFiji's side reproduces it from the same
// seed — so a transcription that drops the retry disagrees on a column even where every
// pixel agrees.
//
// NOTHING IS OPENED, AND NOTHING PUTS A WINDOW ON THIS DESKTOP
// -----------------------------------------------------------
// `measuring.md` §3 explains why `jjs` with `ij-1.54p.jar` on the classpath measures
// `ij/plugin/filter` without a Fiji anywhere, and #89 found the sharp edge: resolving
// `ij.io.Opener` runs a static initialiser that reaches `Prefs.load`, so a reference that
// opens a TIFF has loaded this machine's preferences before it measures anything. **So no
// file is opened** — every specimen is a constructor call — and the env table records
// `ijPrefs` before and after to say the run stayed preference-free rather than promise it.
//
// **One dialog was available to this oracle and it is not shown.** `SaltAndPepper.setup:13`
// is `IJ.setupDialog(imp, DOES_8G+DOES_8C+SUPPORTS_MASKING)`, whose stack arm is a modal
// `YesNoCancelDialog` (`IJ.java:1271`). `Macro.getOptions()` gates on the *thread's name*
// (`Macro.java:86-95`), so the thread is renamed `Run$_saltandpepper` and an options string
// is installed before the first row; `IJ.java:1262`'s `macroOptions!=null` arm then returns
// the flags unchanged. That is the arm `docs/wayfinder/the-macro-fork.md` is the account of.
//
// NASHORN, ES5.1 — no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS
// array is not a Java one (`Java.to`). `measuring.md` §1 has the list.

var SaltAndPepper = Java.type("ij.plugin.filter.SaltAndPepper");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var IJ = Java.type("ij.IJ");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var Random = Java.type("java.util.Random");
var Integer = Java.type("java.lang.Integer");
var Long = Java.type("java.lang.Long");
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/salt-and-pepper-reference.tsv";
var ENV = REPO + "/docs/wayfinder/salt-and-pepper-env.tsv";

// ------------------------------------------------------------------ ambient state
// **Read before anything else** (#89's first rule): `ij.Prefs.ijPrefs` is empty until
// something loads it, and knowing it stayed empty is the whole claim that this run measured
// ij1 rather than this machine.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
var IJPREFS_SIZE_BEFORE = IJPREFS_FIELD.get(null).size();
var IJ_INSTANCE = IJ.getInstance();

function step(msg) { System.out.println("[saltandpepper] " + msg); }

// ------------------------------------------------------------------ the two reflected doors
// `SaltAndPepper.r` — `Random r = new Random();` at `SaltAndPepper.java:10`, package-private
// and assigned by a **field initialiser**, so a click cannot reach it and this can. Every
// seeded row installs a generator here; the `unseeded` group leaves the constructor's.
var SP_R = SaltAndPepper.class.getDeclaredField("r");
SP_R.setAccessible(true);

// `java.util.Random.seed` — `private final AtomicLong`. The 48 bits are the generator's whole
// state, so reading them after a row is how the draw count becomes a cell.
var RANDOM_SEED_FIELD = Random.class.getDeclaredField("seed");
RANDOM_SEED_FIELD.setAccessible(true);

function rngState(rnd) {
    var s = RANDOM_SEED_FIELD.get(rnd).get();
    var h = Long.toHexString(s);
    while (h.length < 12) h = "0" + h;
    return h;
}

function seededPlugin(seed) {
    var sp = new SaltAndPepper();
    var rnd = new Random(seed);
    SP_R.set(sp, rnd);
    return {plugin: sp, rnd: rnd};
}

// ------------------------------------------------------------------ the macro fork
// Installed once, for the whole run — see the header. The trailing space is
// `Macro.getOptions`' convention and is reproduced exactly; the string **names no key**, so
// nothing in it can be read by a `Macro.getValue` this class does not call anyway.
var MACRO_OPTIONS = "saltandpepperreference=1 ";
Thread.currentThread().setName("Run$_saltandpepper");
Macro.setOptions(Thread.currentThread(), MACRO_OPTIONS);

// ------------------------------------------------------------------ the specimens
// **The same fill recipe as `tools/salt_and_pepper_survey.py`'s `SPECIMENS`**, and `in_md5`
// is what says the two agree. A fill is [y0, y1, x0, x1, value].
//
// Nine 8-bit shapes, and the dimensions are the experiment rather than decoration —
// `rand(min,max)` is `min + r.nextInt(max-min)`, so the **roi's width and height are the
// bounds** `nextInt` is asked for, and `nextInt` has two arms selected by whether its bound
// is a power of two:
//
//   * `pow8` is 16x16, so both bounds take the multiply-and-shift arm.
//   * `plain8` is 24x16, so x takes the modulo arm and y the multiply arm in the same call.
//   * `thin8` and `wide8` have a bound of **1**, which is a power of two and always answers
//     0 — the degenerate arm, and the only one whose answer is not a draw's worth of entropy.
//   * `small8` is exactly 40 pixels, which is the smallest selection this row writes to at
//     all: `n = (int)(0.05*w*h)` has to reach 2 before `n/2` reaches 1.
//   * `under8` is 32 and `tiny8` is 15, both of which write **nothing**.
//   * `odd8` is 70 pixels, so `n` is 3 and `n/2` is 1 — the pixel integer division drops.
//   * `big8` is 1200, 30 iterations, enough for the same pixel to be drawn twice.
//
// The three non-8-bit specimens exist for the `type` group only: `add` casts
// `ip.getPixels()` to `byte[]`, so they are where `DOES_8G+DOES_8C` stops being a number.
var SPECIMENS = {
    plain8: {bits: 8, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 10], [0, 16, 8, 24, 200], [4, 5, 3, 4, 255],
        [0, 1, 0, 1, 255], [15, 16, 23, 24, 0], [8, 12, 12, 18, 60]]},
    pow8: {bits: 8, h: 16, w: 16, fills: [
        [0, 16, 0, 16, 128], [0, 8, 0, 8, 33], [8, 16, 8, 16, 222],
        [7, 8, 7, 8, 0], [0, 1, 15, 16, 255]]},
    odd8: {bits: 8, h: 10, w: 7, fills: [
        [0, 10, 0, 7, 44], [3, 6, 2, 5, 180], [9, 10, 6, 7, 255]]},
    small8: {bits: 8, h: 8, w: 5, fills: [
        [0, 8, 0, 5, 90], [2, 3, 2, 3, 7]]},
    under8: {bits: 8, h: 4, w: 8, fills: [
        [0, 4, 0, 8, 150], [1, 2, 3, 4, 20]]},
    tiny8: {bits: 8, h: 5, w: 3, fills: [
        [0, 5, 0, 3, 20], [1, 2, 1, 2, 250]]},
    thin8: {bits: 8, h: 64, w: 1, fills: [
        [0, 64, 0, 1, 66], [10, 20, 0, 1, 199], [63, 64, 0, 1, 0]]},
    // The two fills are at 30..40 where `thin8`'s are at 10..20, **so the two specimens have
    // different digests**. With the same recipe transposed they do not: 64 bytes in C order
    // are the same bytes whether the shape is 1x64 or 64x1.
    wide8: {bits: 8, h: 1, w: 64, fills: [
        [0, 1, 0, 64, 66], [0, 1, 30, 40, 199], [0, 1, 63, 64, 0]]},
    big8: {bits: 8, h: 30, w: 40, fills: [
        [0, 30, 0, 40, 12], [0, 15, 0, 20, 240], [10, 20, 15, 25, 77],
        [29, 30, 39, 40, 255], [0, 1, 0, 1, 0]]},
    s16: {bits: 16, h: 12, w: 12, fills: [[0, 12, 0, 12, 1000], [5, 6, 5, 6, 65535]]},
    f32: {bits: 32, h: 12, w: 12, fills: [[0, 12, 0, 12, 1.5], [5, 6, 5, 6, -2.25]]},
    rgb: {bits: 24, h: 12, w: 12, fills: [
        [0, 12, 0, 12, 0xFF204060], [5, 6, 5, 6, 0xFFFFFFFF]]}
};

var SPECIMEN_ORDER = ["plain8", "pow8", "odd8", "small8", "under8", "tiny8",
                      "thin8", "wide8", "big8", "s16", "f32", "rgb"];

// The nine the `add`, `row` and `unseeded` groups walk. `s16`, `f32` and `rgb` are the
// `type` group's and are not 8-bit, so `add` cannot be asked for them anywhere else.
var BYTE_SPECIMENS = ["plain8", "pow8", "odd8", "small8", "under8", "tiny8",
                      "thin8", "wide8", "big8"];
var TYPE_SPECIMENS = ["s16", "f32", "rgb"];

// `SaltAndPepper.run:17` — `add(ip, 0.05)`, the row's own fraction and the number
// `sampled-cells.tsv:13` says a discharge must assert. The others are `add`'s public door
// being asked for arms no menu row reaches: nothing at all, everything, and a negative,
// where `n/2` is negative and `for (i=0; i<n/2; i++)` never enters.
var PERCENTS = ["0.05", "0", "0.25", "1", "2", "-0.1"];

// The rectangles the `roi` group sets, as `[x, y, w, h]`. **`ip.setRoi` intersects rather
// than refusing** (`ImageProcessor.java:844-882`), so `spill` is committed as the clipped
// rectangle it becomes and is here for exactly that.
//
//   * `inner` starts at x=5, which is the only way to see that `add` indexes with
//     `ip.getWidth()` and not with `roi.width` (`SaltAndPepper.java:37`).
//   * `pow` is 16 wide and 8 tall against a 24-wide image, so the two bounds take different
//     `nextInt` arms inside one iteration.
//   * `unit` is one pixel, where `n` is 0 and nothing is written however long the loop
//     would have run.
var ROIS = {
    inner: [5, 3, 16, 8],
    pow: [2, 4, 16, 8],
    spill: [16, 10, 40, 40],
    unit: [3, 2, 1, 1]
};
var ROI_ORDER = ["inner", "pow", "spill", "unit"];
var ROI_SPECIMENS = ["plain8", "pow8", "big8"];

// `setup`'s third argument, as the `state` column spells it: no image at all, one plane, or
// seventeen. Seventeen because `Shadows`' and `Filters`' references used it and the three
// tables are then comparable on the one thing they share — `IJ.setupDialog`'s stack fork.
var STATE_SLICES = {"null": 0, n1: 1, n17: 17};
var STATE_ORDER = ["null", "n1", "n17"];

// **`SaltAndPepper` has no `arg` field.** `setup(String, ImagePlus)` ignores its first
// parameter entirely (`:12-14`) and `run` takes no argument but the processor, so these two
// spellings have to produce identical rows — which is a cell here rather than a reading.
var ARGUMENTS = ["", "notanarg"];

// ------------------------------------------------------------------ `nextInt(int)`
// The bounds the `nextint` group asks for, and every one of them is a branch:
//
//   * 1, 2, 16, 256, 1024, 1073741824 (2^30) are powers of two — `(bound & (bound-1)) == 0`,
//     so `r = (int)((bound * (long)r) >> 31)` and **no loop**.
//   * 3, 5, 24, 255, 1000 are the modulo arm, and their retry region is so small
//     (`2^31 mod bound` values out of 2^31) that no run of this length can enter it.
//   * 1073741825 (2^30+1) leaves 2^31 mod bound = 1073741823 values in the retry region, so
//     **about half** of its draws are rejected and the loop is the common case.
//   * 1610612736 (3*2^29) rejects about a quarter.
//   * 2147483647 (Integer.MAX_VALUE) is the modulo arm with a retry region of exactly **one**
//     value — the control that says a non-power-of-two bound does not imply a reachable loop.
//
// 0 and -5 are the refusal, which `nextInt` answers with `IllegalArgumentException`.
var BOUNDS = [1, 2, 3, 5, 16, 24, 255, 256, 1000, 1024,
              1073741824, 1073741825, 1610612736, 2147483647];
var BAD_BOUNDS = [0, -5];

// Five seeds, all under 2^53 so Nashorn's JS number carries them exactly into `new
// Random(long)`. 0 and 1 because a scrambler that dropped the xor would still look right on
// neither; the rest are arbitrary and are there so a row cannot pass by coincidence.
var SEEDS = [0, 1, 1234, 987654321, 1099511627776];

// How many draws each `nextint` row records. Sixteen is enough that the 2^30+1 bound rejects
// inside almost every row (1 - 0.5^16) and short enough that a cell stays one line.
var DRAWS = 16;

// `rand(min,max)` is `min + r.nextInt(max-min)` (`SaltAndPepper.java:20-22`), so these pairs
// are chosen by what `max-min` is: 24 and 16 are the two arms, 1 is the degenerate bound, and
// the last two are the **refusals a selection cannot produce** — `ip.getRoi()` never returns
// a zero or negative width, so `nextInt`'s throw is reachable only through this public door.
var RAND_PAIRS = [[0, 24], [0, 16], [3, 27], [5, 6], [0, 1], [10, 10], [7, 3]];
var RAND_SEEDS = [1234, 7];

// The `bulk` group's four bounds and its draw count — see the group for what they are for.
//
// **300,000 and not 200,000, and the first attempt is why.** 65535's retry region is 32768
// values out of 2^31, so the *expected* number of rejections in 200,000 draws is 3.05 — and
// at seed 1234 the first one lands at draw **226,535**, so the group ran once with all four
// bounds ending at the same state and looked exactly like a group whose subject has no loop.
// A rate is not a schedule: where a group's finding is that something rare happened, the
// length has to be chosen against the seed it will actually be driven at.
var BULK_BOUNDS = [65535, 65536, 1000, 24];
var BULK_DRAWS = 300000;
var BULK_SEED = 1234;

// The seed installed in `SaltAndPepper.r` for every row of the `add`, `roi` and `row` groups.
// One number for the whole table, and each row installs a fresh `new Random(seed)` so its
// answer is a property of the row rather than of everything that ran before it.
var ROW_SEED = 1234;

function fillValue(v) { return v; }

// A fresh processor per row: `add` writes straight into the pixel array it is handed.
function makeProcessor(name) {
    var s = SPECIMENS[name], n = s.w * s.h, i;
    var js = [];
    for (i = 0; i < n; i++) js.push(0);
    for (var fi = 0; fi < s.fills.length; fi++) {
        var f = s.fills[fi], v = fillValue(f[4]);
        for (var y = f[0]; y < f[1]; y++)
            for (var x = f[2]; x < f[3]; x++)
                js[y * s.w + x] = v;
    }
    if (s.bits == 8) {
        for (i = 0; i < n; i++) js[i] = js[i] > 127 ? js[i] - 256 : js[i];
        return new ByteProcessor(s.w, s.h, Java.to(js, "byte[]"), null);
    }
    if (s.bits == 16) {
        for (i = 0; i < n; i++) js[i] = js[i] > 32767 ? js[i] - 65536 : js[i];
        return new ShortProcessor(s.w, s.h, Java.to(js, "short[]"), null);
    }
    if (s.bits == 32)
        return new FloatProcessor(s.w, s.h, Java.to(js, "float[]"), null);
    for (i = 0; i < n; i++) js[i] = js[i] | 0;
    return new ColorProcessor(s.w, s.h, Java.to(js, "int[]"));
}

// An `ImagePlus` of `slices` copies of the specimen, or null for zero.
function makeImage(name, slices) {
    if (slices === 0) return null;
    if (slices === 1) return new ImagePlus(name, makeProcessor(name));
    var s = SPECIMENS[name];
    var stack = new ImageStack(s.w, s.h);
    for (var i = 0; i < slices; i++) stack.addSlice("" + (i + 1), makeProcessor(name));
    return new ImagePlus(name, stack);
}

// ------------------------------------------------------------------ observables
function md5OfBytes(bytes) {
    var d = MessageDigest.getInstance("MD5");
    d.update(bytes);
    var b = d.digest(), s = "";
    for (var i = 0; i < b.length; i++) {
        var v = b[i] & 0xff;
        s += (v < 16 ? "0" : "") + Integer.toHexString(v);
    }
    return s;
}

// The pixel bytes, little-endian and in C order — the same bytes numpy's `tobytes()`
// produces. **Every put is a bulk put**: reading `px[i]` in Nashorn converts the element to
// a JS `double` and back, which is a round trip this instrument has no reason to make.
function pixelBytes(ip, bits) {
    var px = ip.getPixels();
    var n = px.length;
    var buf = ByteBuffer.allocate(n * (bits == 8 ? 1 : bits == 16 ? 2 : 4))
                        .order(ByteOrder.LITTLE_ENDIAN);
    if (bits == 8) buf.put(px);
    else if (bits == 16) buf.asShortBuffer().put(px);
    else if (bits == 32) buf.asFloatBuffer().put(px);
    else buf.asIntBuffer().put(px);
    return buf;
}

function pixelDigest(ip, bits) {
    return md5OfBytes(pixelBytes(ip, bits).array());
}

function hexPad(v, digits) {
    var s = Integer.toHexString(v | 0);
    if (s.length > digits) s = s.substring(s.length - digits);
    while (s.length < digits) s = "0" + s;
    return s;
}

// `salt_and_pepper_survey.probe_points`: the four corners, the four edge midpoints and the
// centre, deduplicated, y outer and x inner.
function probePoints(w, h) {
    var xs = [0, Math.floor(w / 2), w - 1];
    var ys = [0, Math.floor(h / 2), h - 1];
    var seen = {}, out = [];
    for (var yi = 0; yi < ys.length; yi++)
        for (var xi = 0; xi < xs.length; xi++) {
            var key = xs[xi] + "," + ys[yi];
            if (!seen[key]) { seen[key] = true; out.push([xs[xi], ys[yi]]); }
        }
    return out;
}

// `x,y=<hex>` per probe point, read out of the same little-endian buffer the digest is taken
// from, so the two cells cannot disagree about what the pixels are.
function probe(ip, bits) {
    var buf = pixelBytes(ip, bits), w = ip.getWidth(), h = ip.getHeight();
    var pts = probePoints(w, h), cells = [];
    for (var i = 0; i < pts.length; i++) {
        var x = pts[i][0], y = pts[i][1], p = y * w + x, cell;
        if (bits == 8) cell = hexPad(buf.get(p) & 0xff, 2);
        else if (bits == 16) cell = hexPad(buf.getShort(p * 2) & 0xffff, 4);
        else cell = hexPad(buf.getInt(p * 4), 8);
        cells.push(x + "," + y + "=" + cell);
    }
    return cells.join("|");
}

// `salt=<n>|pepper=<n>|changed=<n>`, counted over the whole plane.
//
// **Three counts and not one**, because the row's own arithmetic makes them disagree: the
// same coordinate can be drawn twice, so `salt` is at most `n/2` and usually less; a pixel
// that was already 255 is salted invisibly, so `changed` is not `salt+pepper`; and a
// specimen whose background is neither 0 nor 255 is the only one on which any of the three
// means anything. `n` itself is **not** a column — it is the subject's arithmetic, and an
// instrument that computed it would be grading a copy of the thing under test. The `rng`
// column is what pins it instead.
function countCell(ip, before) {
    var after = pixelBytes(ip, 8), salt = 0, pepper = 0, changed = 0;
    var n = ip.getWidth() * ip.getHeight();
    for (var i = 0; i < n; i++) {
        var v = after.get(i) & 0xff, b = before.get(i) & 0xff;
        if (v == 255) salt++;
        if (v == 0) pepper++;
        if (v != b) changed++;
    }
    return "salt=" + salt + "|pepper=" + pepper + "|changed=" + changed;
}

// ------------------------------------------------------------------ the table
var COLUMNS = ["group", "specimen", "door", "arg", "state", "roi",
               "w", "h", "bits", "in_md5", "seed", "outcome", "out_md5", "rng",
               "value", "probe", "note"];
var rows = [];

function cell(v) {
    if (v === undefined || v === null || v === "") return "-";
    return ("" + v).replace(/[\t\r\n]/g, " ");
}

function row(r) {
    var out = [];
    for (var i = 0; i < COLUMNS.length; i++) out.push(cell(r[COLUMNS[i]]));
    rows.push(out.join("\t"));
}

// The digest of an untouched specimen, computed once so that every row carrying it is
// carrying the same number rather than a recomputation.
var IN_MD5 = {};
for (var si = 0; si < SPECIMEN_ORDER.length; si++) {
    var sn = SPECIMEN_ORDER[si];
    IN_MD5[sn] = pixelDigest(makeProcessor(sn), SPECIMENS[sn].bits);
}

// A row that runs `body(ip, rnd)` over a fresh specimen and records what the pixels became.
// **The throw is caught into a cell** rather than allowed to end the run: a table with one
// hole and an `outcome=THREW` in it is evidence, and a run that died at row 40 is not.
function pixelRow(base, name, roiName, seed, body) {
    var s = SPECIMENS[name];
    base.specimen = name;
    base.w = s.w; base.h = s.h; base.bits = s.bits;
    base.in_md5 = IN_MD5[name];
    base.roi = roiName === null ? "-" : roiName;
    base.seed = seed === null ? "-" : seed;
    try {
        var ip = makeProcessor(name);
        if (roiName !== null) {
            var r = ROIS[roiName];
            ip.setRoi(r[0], r[1], r[2], r[3]);
        }
        var before = s.bits == 8 ? pixelBytes(ip, 8) : null;
        var rnd = body(ip);
        base.outcome = "OK";
        base.out_md5 = pixelDigest(ip, s.bits);
        base.rng = rnd === null ? "-" : rngState(rnd);
        base.value = before === null ? "-" : countCell(ip, before);
        base.probe = probe(ip, s.bits);
    } catch (e) {
        base.outcome = "THREW";
        base.out_md5 = "-";
        base.rng = "-";
        base.value = "-";
        base.probe = "-";
        base.note = "" + e;
    }
    row(base);
}

// ------------------------------------------------------------------ group: nextint
// `java.util.Random.nextInt(int)` on its own, with no ij1 anywhere. **This group is the
// reason the ticket touched `java_random` at all**: the port already transcribes `next`,
// `nextInt()`, `nextDouble` and `nextGaussian` (#93), and the bounded overload is the first
// method of the class with a branch in it and the first with a loop.
step("nextint group");
(function () {
    for (var bi = 0; bi < BOUNDS.length; bi++)
        for (var si2 = 0; si2 < SEEDS.length; si2++) {
            var bound = BOUNDS[bi], seed = SEEDS[si2];
            var base = {group: "nextint", specimen: "-", door: "Random.nextInt",
                        arg: "-", state: "" + bound, roi: "-",
                        w: "-", h: "-", bits: "-", in_md5: "-", seed: "" + seed,
                        out_md5: "-", probe: "-"};
            try {
                var rnd = new Random(seed), vals = [];
                for (var d = 0; d < DRAWS; d++) vals.push(rnd.nextInt(bound));
                base.outcome = "OK";
                base.rng = rngState(rnd);
                base.value = vals.join(",");
            } catch (e) {
                base.outcome = "THREW";
                base.rng = "-";
                base.value = "-";
                base.note = "" + e;
            }
            row(base);
        }
    for (var xi = 0; xi < BAD_BOUNDS.length; xi++) {
        var bad = BAD_BOUNDS[xi];
        var b2 = {group: "nextint", specimen: "-", door: "Random.nextInt", arg: "-",
                  state: "" + bad, roi: "-", w: "-", h: "-", bits: "-", in_md5: "-",
                  seed: "" + SEEDS[2], out_md5: "-", probe: "-"};
        try {
            var r2 = new Random(SEEDS[2]);
            b2.value = "" + r2.nextInt(bad);
            b2.outcome = "OK";
            b2.rng = rngState(r2);
        } catch (e2) {
            b2.outcome = "THREW";
            b2.rng = "-";
            b2.value = "-";
            b2.note = "" + e2;
        }
        row(b2);
    }
})();

// ------------------------------------------------------------------ group: bulk
// **The retry loop at a bound a selection can actually have.** The `nextint` group proves
// the loop is transcribed by driving it at 2^30+1, where half the draws are rejected and
// sixteen are enough to see it — but 2^30+1 is not a width any image has. This group asks
// for 300,000 draws at four bounds and records only the end state, so the *number* of times
// the generator stepped is the whole cell:
//
//   * 65535 has a retry region of 32768 values out of 2^31, and at this seed the first
//     rejection is draw **226,535** — so the state ends one step past the draw count. A
//     legal image width, and the row that says the loop is not a contrivance.
//   * 65536, 1000 and 24 are the controls: the first is a power of two (no loop at all) and
//     the other two have regions of 0, 648 and 8, so 300,000 draws reject none. Same
//     instrument, four bounds, and the difference between the first and the other three is
//     the finding.
//
// `value` is a sum rather than the draws, because 300,000 integers is not a TSV cell; the
// sum moves if any draw does, and `rng` moves if the *count* does, which is the same
// independence the `add` group's two columns have.
step("bulk group");
(function () {
    for (var bk = 0; bk < BULK_BOUNDS.length; bk++) {
        var bound = BULK_BOUNDS[bk];
        var base = {group: "bulk", specimen: "-", door: "Random.nextInt", arg: "-",
                    state: "" + bound, roi: "-", w: "-", h: "-", bits: "-", in_md5: "-",
                    seed: "" + BULK_SEED, out_md5: "-", probe: "-"};
        try {
            var rb = new Random(BULK_SEED), total = 0;
            for (var d3 = 0; d3 < BULK_DRAWS; d3++)
                total = (total + rb.nextInt(bound)) >>> 0;
            base.outcome = "OK";
            base.rng = rngState(rb);
            base.value = "draws=" + BULK_DRAWS + "|sum=" + total;
        } catch (e6) {
            base.outcome = "THREW";
            base.rng = "-";
            base.value = "-";
            base.note = "" + e6;
        }
        row(base);
    }
})();

// ------------------------------------------------------------------ group: rand
// `SaltAndPepper.rand(int,int)` — public, and the one method of the class that is pure
// arithmetic over the generator. The pairs are chosen by `max-min`; see `RAND_PAIRS`.
step("rand group");
(function () {
    for (var pi = 0; pi < RAND_PAIRS.length; pi++)
        for (var si3 = 0; si3 < RAND_SEEDS.length; si3++) {
            var pair = RAND_PAIRS[pi], seed = RAND_SEEDS[si3];
            var base = {group: "rand", specimen: "-", door: "SaltAndPepper.rand",
                        arg: pair[0] + "," + pair[1], state: "" + (pair[1] - pair[0]),
                        roi: "-", w: "-", h: "-", bits: "-", in_md5: "-",
                        seed: "" + seed, out_md5: "-", probe: "-"};
            try {
                var made = seededPlugin(seed), vals = [];
                for (var d2 = 0; d2 < DRAWS; d2++)
                    vals.push(made.plugin.rand(pair[0], pair[1]));
                base.outcome = "OK";
                base.rng = rngState(made.rnd);
                base.value = vals.join(",");
            } catch (e3) {
                base.outcome = "THREW";
                base.rng = "-";
                base.value = "-";
                base.note = "" + e3;
            }
            row(base);
        }
})();

// ------------------------------------------------------------------ group: add
// `add(ImageProcessor, double)` over every 8-bit specimen at six fractions, with no
// selection. `0.05` is the row's; the other five are the public door being asked for arms no
// click reaches.
step("add group");
(function () {
    for (var si4 = 0; si4 < BYTE_SPECIMENS.length; si4++)
        for (var pj = 0; pj < PERCENTS.length; pj++)
            (function (n, pct) {
                pixelRow({group: "add", door: "SaltAndPepper.add", arg: pct, state: "-"},
                         n, null, ROW_SEED, function (ip) {
                             var made = seededPlugin(ROW_SEED);
                             made.plugin.add(ip, parseFloat(pct));
                             return made.rnd;
                         });
            })(BYTE_SPECIMENS[si4], PERCENTS[pj]);
})();

// ------------------------------------------------------------------ group: roi
// The same method with a rectangle set on the processor, which is what `PlugInFilterRunner`
// does for a selection. `add` reads `ip.getRoi()` at `:25` and indexes with `ip.getWidth()`
// at `:37`, so a rectangle whose x is not 0 is the only specimen that can tell the two apart.
step("roi group");
(function () {
    for (var si5 = 0; si5 < ROI_SPECIMENS.length; si5++)
        for (var ri = 0; ri < ROI_ORDER.length; ri++)
            (function (n, rn) {
                pixelRow({group: "roi", door: "SaltAndPepper.add", arg: "0.05", state: "-"},
                         n, rn, ROW_SEED, function (ip) {
                             var made = seededPlugin(ROW_SEED);
                             made.plugin.add(ip, 0.05);
                             return made.rnd;
                         });
            })(ROI_SPECIMENS[si5], ROI_ORDER[ri]);
})();

// ------------------------------------------------------------------ group: row
// The click path: `setup(arg, imp)` then `run(ip)`, which is `add(ip, 0.05)` and nothing
// else. Driven at two arguments because `setup` ignores the one it is given, so the two
// spellings have to produce identical cells.
step("row group");
(function () {
    for (var ai = 0; ai < ARGUMENTS.length; ai++)
        for (var si6 = 0; si6 < BYTE_SPECIMENS.length; si6++)
            (function (a, n) {
                pixelRow({group: "row", door: "SaltAndPepper.run", arg: a === "" ? "empty" : a,
                          state: "-"},
                         n, null, ROW_SEED, function (ip) {
                             var made = seededPlugin(ROW_SEED);
                             made.plugin.setup(a, makeImage(n, 1));
                             made.plugin.run(ip);
                             return made.rnd;
                         });
            })(ARGUMENTS[ai], BYTE_SPECIMENS[si6]);
})();

// ------------------------------------------------------------------ group: setup
// `setup` returns `IJ.setupDialog(imp, DOES_8G+DOES_8C+SUPPORTS_MASKING)` and nothing else —
// **67**, where `Filters`' six rows are 93 and `Process ▸ Shadows`' nine are 95. The stack
// states are here to record which arm of `IJ.java:1262` this table was taken on; under the
// options string in force they all return the flags unchanged.
step("setup group");
(function () {
    for (var ai2 = 0; ai2 < ARGUMENTS.length; ai2++)
        for (var ti = 0; ti < STATE_ORDER.length; ti++) {
            var a = ARGUMENTS[ai2], st = STATE_ORDER[ti];
            var base = {group: "setup", specimen: "plain8", door: "SaltAndPepper.setup",
                        arg: a === "" ? "empty" : a, state: st, roi: "-",
                        w: SPECIMENS.plain8.w, h: SPECIMENS.plain8.h, bits: 8,
                        in_md5: IN_MD5.plain8, seed: "-", out_md5: "-", rng: "-",
                        probe: "-"};
            try {
                var sp = new SaltAndPepper();
                base.value = "" + sp.setup(a, makeImage("plain8", STATE_SLICES[st]));
                base.outcome = "OK";
            } catch (e4) {
                base.outcome = "THREW";
                base.value = "-";
                base.note = "" + e4;
            }
            row(base);
        }
})();

// ------------------------------------------------------------------ group: type
// `byte[] pixels = (byte[])ip.getPixels()` at `:27`. `DOES_8G+DOES_8C` is what stops a
// 16-bit, 32-bit or RGB image ever reaching this method through the runner, and these three
// rows are what that declaration is worth — the public door has no type check of its own.
step("type group");
(function () {
    for (var si7 = 0; si7 < TYPE_SPECIMENS.length; si7++)
        (function (n) {
            pixelRow({group: "type", door: "SaltAndPepper.add", arg: "0.05", state: "-"},
                     n, null, ROW_SEED, function (ip) {
                         var made = seededPlugin(ROW_SEED);
                         made.plugin.add(ip, 0.05);
                         return made.rnd;
                     });
        })(TYPE_SPECIMENS[si7]);
})();

// ------------------------------------------------------------------ group: unseeded
// The control, and the **only** group that does not reflect on `SaltAndPepper.r`: two `add`
// calls on the same specimen through the class's own field initialiser. The committed cell is
// whether the two digests agreed, never the digests — a re-run has to reproduce the *answer*,
// and the answer is that it does not reproduce the pixels.
//
// `docs/wayfinder/cell-reproducibility.tsv:269` recorded this row's `img.px` as **moved**
// across two runs of a running Fiji; this is the same finding taken with no Fiji at all,
// which is what makes it a property of the class rather than of that desktop. The two
// digests it moved between are draws and no file here may spell one — `sampled_cells --check`
// is the ratchet, and it read this comment before the commit that would have carried them.
step("unseeded group");
(function () {
    var names = ["plain8", "big8"];
    for (var si8 = 0; si8 < names.length; si8++) {
        var n = names[si8], s = SPECIMENS[n];
        var base = {group: "unseeded", specimen: n, door: "SaltAndPepper.add", arg: "0.05",
                    state: "-", roi: "-", w: s.w, h: s.h, bits: s.bits,
                    in_md5: IN_MD5[n], seed: "none", out_md5: "-", rng: "-", probe: "-"};
        try {
            var a1 = makeProcessor(n), a2 = makeProcessor(n);
            new SaltAndPepper().add(a1, 0.05);
            new SaltAndPepper().add(a2, 0.05);
            var d1 = pixelDigest(a1, 8), d2 = pixelDigest(a2, 8);
            base.outcome = "OK";
            base.value = d1 === d2 ? "same" : "differ";
            base.note = "two add calls through the shipped field initialiser";
        } catch (e5) {
            base.outcome = "THREW";
            base.value = "-";
            base.note = "" + e5;
        }
        row(base);
    }
})();

// ------------------------------------------------------------------ write
Macro.setOptions(null);                       // Macro.java:97-103, remove

var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w.write(COLUMNS.join("\t") + "\n");
for (var wi = 0; wi < rows.length; wi++) {
    w.write(rows[wi] + "\n");
    w.flush();
}
w.close();

var IJPREFS_SIZE_AFTER = IJPREFS_FIELD.get(null).size();

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("ij.instance", IJ_INSTANCE === null ? "null" : "" + IJ_INSTANCE);
envRow("macro.options", MACRO_OPTIONS);
envRow("prefs.ijPrefsSizeBefore", IJPREFS_SIZE_BEFORE);
envRow("prefs.ijPrefsSizeAfter", IJPREFS_SIZE_AFTER);
envRow("prefs.loaded", IJPREFS_SIZE_AFTER > 0);
envRow("specimens", SPECIMEN_ORDER.length);
envRow("specimens.byte", BYTE_SPECIMENS.length);
envRow("bounds", BOUNDS.length);
envRow("bounds.bad", BAD_BOUNDS.length);
envRow("seeds", SEEDS.length);
envRow("draws", DRAWS);
envRow("bulk.bounds", BULK_BOUNDS.length);
envRow("bulk.draws", BULK_DRAWS);
envRow("percents", PERCENTS.length);
envRow("rois", ROI_ORDER.length);
envRow("row.seed", ROW_SEED);
envRow("rows", rows.length);
var okCount = 0, threwCount = 0;
for (var ri2 = 0; ri2 < rows.length; ri2++) {
    if (rows[ri2].indexOf("\tOK\t") >= 0) okCount++;
    if (rows[ri2].indexOf("\tTHREW\t") >= 0) threwCount++;
}
envRow("rows.ok", okCount);
envRow("rows.threw", threwCount);

var we = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
we.write("key\tvalue\n");
for (var ei = 0; ei < env.length; ei++) {
    we.write(env[ei] + "\n");
    we.flush();
}
we.close();

step("wrote " + rows.length + " rows (" + okCount + " OK, " + threwCount +
     " threw) to " + OUT);
step("prefs: ijPrefs " + IJPREFS_SIZE_BEFORE + " -> " + IJPREFS_SIZE_AFTER +
     " entries, so the run " + (IJPREFS_SIZE_AFTER > 0 ? "DID" : "did NOT") +
     " load this machine's preferences");

System.exit(0);
