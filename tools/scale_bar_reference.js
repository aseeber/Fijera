// What ij1 makes of `Analyze > Tools > Scale Bar...`, measured by ij1 itself with no Fiji
// running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/scale_bar_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/scale_bar_reference.js
//   .venv/Scripts/python.exe tools/scale_bar_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess. Neither lock: a bare JVM with one jar on the classpath.
//
// Writes `docs/wayfinder/scale-bar-reference.tsv` and `-env.tsv`, which
// `tools/scale_bar_survey.py --compare` diffs PyFiji against cell by cell. Findings in
// `docs/wayfinder/scale-bar-rows.md` ([#378](https://github.com/aseeber/PyFiji/issues/378)).
//
// WHAT IS BEING MEASURED, AND THE TWO DEFECTS IT IS POINTED AT
// ============================================================
// `ScaleBar` lays six rectangles out from two numbers — a bar length and a string width —
// and both come from somewhere a reading would get wrong.
//
// **`config`/`persist`** are pointed at `ScaleBarConfiguration.updateFrom:800-818`, which
// copies sixteen fields from its model and writes the seventeenth, `location`, from a
// constant (`:805`). That method is both the copy constructor's body and
// `persistConfiguration`'s, so the Location choice cannot survive the dialog. Both groups
// mutate **every** field of a model and read **every** field back, so the claim measured is
// not "location is lost" but "fifteen of sixteen are kept and one is not" — a table that
// would also catch a second field going the same way.
//
// **`typo`** is pointed at `:296` and `:418`'s `"SanSerif"`, a family Java does not have.
// It measures the consequence through `ImageProcessor.getStringWidth` itself rather than
// through the font configuration, because what a scale bar is laid out by is the width and
// not the family name. Three spellings, every size the port has a table for, both styles.
//
// **`bytype`** is the group that says the width is not a property of the font.
// `setAntialiasedText` grants antialiasing only to an 8-bit processor at display range
// 0..255 or to an RGB one (`ImageProcessor.java:1592-1595`), and `setupFontMetrics` takes it
// away from 16- and 32-bit (`:1406-1407`) — so the same label in the same font measures
// differently depending on the image under it, and an 8-bit image whose contrast has been
// adjusted measures as a 16-bit one does.
//
// NOTHING IS OPENED, BECAUSE `ij.io.Opener` LOADS THE PREFERENCES
// ==============================================================
// #89's rule. Nothing in `ScaleBar` reads a preference — the configuration is a JVM static,
// not a `Prefs` key — so this row cannot measure the team's settings by accident the way
// `ZProjector` can; the witness is recorded anyway, because "this class does not read
// preferences" is a reading and `prefs.loaded` is a measurement.
//
// THE STATIC IS THE HAZARD INSTEAD, AND IT IS `final`
// ===================================================
// `private static final ScaleBarConfiguration sConfig` (`:26`) is written in place by
// `persistConfiguration`, so a case that did not restore it would measure the case before
// it. `final` stops a field *assignment*, not a `Field.set` after `setAccessible` — but
// restoring by `updateFrom` would hit the very defect being measured, so `resetStatics`
// writes each of the sixteen fields back individually from the values read at startup.
//
// NASHORN, ES5.1 -- no `String.endsWith`, no arrow functions, no `Math.trunc`, and a JS
// array is not a Java one (`Java.to`). `docs/agents/measuring.md` §1 has the list.
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var Font = Java.type("java.awt.Font");
var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var WindowManager = Java.type("ij.WindowManager");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var Roi = Java.type("ij.gui.Roi");
var TextRoi = Java.type("ij.gui.TextRoi");
var Calibration = Java.type("ij.measure.Calibration");
var ScaleBar = Java.type("ij.plugin.ScaleBar");
var CFG = Java.type("ij.plugin.ScaleBar$ScaleBarConfiguration");
var UTILS = Java.type("ij.plugin.ScaleBar$Utils");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var Double_ = Java.type("java.lang.Double");
var Objects_ = Java.type("java.util.Objects");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/scale-bar-reference.tsv";
var ENV = REPO + "/docs/wayfinder/scale-bar-env.tsv";

function step(msg) { System.out.println("[scale-bar] " + msg); }

var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
function prefKeyCount() {
    var t = IJPREFS_FIELD.get(null);
    var n = 0, e = t.keys();
    while (e.hasMoreElements()) { e.nextElement(); n++; }
    return n;
}
var PREF_KEYS_BEFORE = prefKeyCount();

Thread.currentThread().setName("Run$_scale_bar");
function setOptions(s) { Macro.setOptions(Thread.currentThread(), s); }

var MACRO_RUNNING = IJ.class.getDeclaredField("macroRunning");
MACRO_RUNNING.setAccessible(true);
function setMacroRunning(v) { MACRO_RUNNING.set(null, v); }

// ---------------------------------------------------------------------------
// Reflection. Every field and method this row is made of is package-private or private.
var CFG_FIELD_NAMES = ["showHorizontal", "showVertical", "hBarWidth", "vBarHeight",
                       "hDigits", "vDigits", "barThicknessInPixels", "location", "color",
                       "bcolor", "boldText", "hideText", "serifFont", "useOverlay",
                       "fontSize", "labelAll"];
var CFG_FIELDS = {};
for (var ci = 0; ci < CFG_FIELD_NAMES.length; ci++) {
    var cf = CFG.class.getDeclaredField(CFG_FIELD_NAMES[ci]);
    cf.setAccessible(true);
    CFG_FIELDS[CFG_FIELD_NAMES[ci]] = cf;
}
var CFG_CTOR = CFG.class.getDeclaredConstructor();
CFG_CTOR.setAccessible(true);
var CFG_COPY = CFG.class.getDeclaredConstructor(CFG.class);
CFG_COPY.setAccessible(true);
var CFG_UPDATE_FROM = CFG.class.getDeclaredMethod("updateFrom", CFG.class);
CFG_UPDATE_FROM.setAccessible(true);

var SCONFIG = ScaleBar.class.getDeclaredField("sConfig");
SCONFIG.setAccessible(true);
var SCONFIG_START = {};
(function () {
    var s = SCONFIG.get(null);
    for (var i = 0; i < CFG_FIELD_NAMES.length; i++)
        SCONFIG_START[CFG_FIELD_NAMES[i]] = CFG_FIELDS[CFG_FIELD_NAMES[i]].get(s);
})();

var SB_FIELDS = {};
var SB_FIELD_NAMES = ["imp", "config", "previousScaleBar", "hBarWidthInPixels",
                      "vBarHeightInPixels", "roiX", "roiY", "roiWidth", "roiHeight",
                      "userRoiExists", "hBackground", "hBar", "hText", "vBackground",
                      "vBar", "vText"];
for (var fi = 0; fi < SB_FIELD_NAMES.length; fi++) {
    var sf = ScaleBar.class.getDeclaredField(SB_FIELD_NAMES[fi]);
    sf.setAccessible(true);
    SB_FIELDS[SB_FIELD_NAMES[fi]] = sf;
}
function sbMethod(name, types) {
    var m = types === undefined
        ? ScaleBar.class.getDeclaredMethod(name)
        : ScaleBar.class.getDeclaredMethod(name, types);
    m.setAccessible(true);
    return m;
}
var M_COMPUTE = sbMethod("computeDefaultBarWidth", java.lang.Boolean.TYPE);
var M_SET_ELEMENTS = sbMethod("setElementsPositions",
                              Java.type("ij.process.ImageProcessor").class);
var M_CREATE_OVERLAY = sbMethod("createScaleBarOverlay");
var M_PERSIST = sbMethod("persistConfiguration");
var M_H_LABEL = sbMethod("getHLabel");
var M_V_LABEL = sbMethod("getVLabel");
var M_PARSE_ROI = sbMethod("parseCurrentROI");
var M_H_UNIT = sbMethod("getHUnit");
var M_V_UNIT = sbMethod("getVUnit");

var U_ROUND = UTILS.class.getDeclaredMethod("round", java.lang.Double.TYPE);
U_ROUND.setAccessible(true);
var U_DIGITS_D = UTILS.class.getDeclaredMethod("getDigits", java.lang.Double.TYPE);
U_DIGITS_D.setAccessible(true);
var U_DIGITS_S = UTILS.class.getDeclaredMethod("getDigits", java.lang.String.class);
U_DIGITS_S.setAccessible(true);

// `sConfig` is `final`; restoring by `updateFrom` would run the very defect being
// measured, so each field goes back on its own.
function resetStatics() {
    var s = SCONFIG.get(null);
    for (var i = 0; i < CFG_FIELD_NAMES.length; i++)
        CFG_FIELDS[CFG_FIELD_NAMES[i]].set(s, SCONFIG_START[CFG_FIELD_NAMES[i]]);
    setOptions(null);
    setMacroRunning(false);
    WindowManager.setTempCurrentImage(null);
}

// ---------------------------------------------------------------------------
// The specimens. `[bits, w, h, pixelWidth, pixelHeight, unit]`, pixels by the rule in
// `valueAt`, mirrored character for character in the survey with `in_md5` as the join.
var SPECIMENS = {
    "cal8":   [8, 120, 90, 0.25, 0.25, "micron"],
    "px8":    [8, 64, 48, 1.0, 1.0, "pixel"],
    "wide8":  [8, 400, 60, 0.01, 0.01, "mm"],
    "tiny8":  [8, 20, 16, 2.0, 2.0, "inch"],
    "cal16":  [16, 120, 90, 0.25, 0.25, "micron"],
    "cal32":  [32, 120, 90, 0.25, 0.25, "micron"],
    "rgb":    [24, 120, 90, 0.25, 0.25, "micron"],
    "aniso":  [8, 120, 90, 0.5, 0.125, "micron"]
};
var SPECIMEN_ORDER = ["cal8", "px8", "wide8", "tiny8", "cal16", "cal32", "rgb", "aniso"];

function valueAt(name, x, y) {
    if (name === "cal32") return (x * 0.25) - (y * 0.5) + 3.0;
    if (name === "cal16") return (x * 97 + y * 13) % 65536;
    if (name === "rgb") return ((x * 7 % 256) << 16) | ((y * 5 % 256) << 8) | ((x + y) % 256);
    return (x * 5 + y * 11) % 256;
}

function build(name) {
    var s = SPECIMENS[name];
    var bits = s[0], w = s[1], h = s[2];
    var ip;
    if (bits === 8) ip = new ByteProcessor(w, h);
    else if (bits === 16) ip = new ShortProcessor(w, h);
    else if (bits === 32) ip = new FloatProcessor(w, h);
    else ip = new ColorProcessor(w, h);
    for (var y = 0; y < h; y++)
        for (var x = 0; x < w; x++) {
            if (bits === 32) ip.setf(x, y, valueAt(name, x, y));
            else ip.set(x, y, valueAt(name, x, y) | 0);
        }
    var imp = new ImagePlus(name, ip);
    var cal = new Calibration(imp);
    cal.pixelWidth = s[3];
    cal.pixelHeight = s[4];
    cal.setUnit(s[5]);
    imp.setCalibration(cal);
    return imp;
}

// ---------------------------------------------------------------------------
var COLUMNS = ["group", "specimen", "bits", "w", "h", "case", "field", "value",
               "outcome", "note"];
var rows = [];
function row(r) {
    var cells = [];
    for (var i = 0; i < COLUMNS.length; i++) {
        var v = r[COLUMNS[i]];
        v = (v === undefined || v === null || v === "") ? "-" : "" + v;
        v = v.split("\t").join("\\t").split("\n").join("\\n");
        cells.push(v);
    }
    rows.push(cells.join("\t"));
}
function d2s(v) { return "" + Double_.toString(v); }
function jstr(v) { return v === null ? "null" : "" + Objects_.toString(v); }

var okCount = 0, threwCount = 0, raisedCount = 0;
function emit(base, fields) {
    base.outcome = "OK";
    for (var i = 0; i < fields.length; i++) {
        base.field = fields[i][0];
        base.value = fields[i][1];
        if (i > 0) base.note = "";
        row(base);
    }
    okCount++;
}
function emitThrew(base, e, expected) {
    base.outcome = expected ? "RAISED" : "THREW";
    base.field = "exception";
    base.value = ("" + e).split(":")[0].split("(")[0];
    row(base);
    if (expected) raisedCount++; else threwCount++;
}
function baseFor(group, name, extra) {
    var b = {group: group};
    if (name !== null) {
        var s = SPECIMENS[name];
        b.specimen = name; b.bits = s[0]; b.w = s[1]; b.h = s[2];
    }
    if (extra) for (var k in extra) b[k] = extra[k];
    return b;
}

// ------------------------------------------------------------------ 1. statics
step("statics");
resetStatics();
// `static final String[] locations` and its three siblings are declared with **no access
// modifier** (`ScaleBar.java:19-23`), so they are package-private and Nashorn cannot read
// them as properties — `ScaleBar.locations` is `undefined`, not an error, which is the
// quiet failure this comment exists to stop someone rediscovering.
function staticArray(name) {
    var f = ScaleBar.class.getDeclaredField(name);
    f.setAccessible(true);
    return f.get(null);
}
(function () {
    var def = CFG_CTOR.newInstance();
    var locations = staticArray("locations"), colors = staticArray("colors");
    var bcolors = staticArray("bcolors"), checks = staticArray("checkboxLabels");
    var f = [["locations.length", "" + locations.length],
             ["colors.length", "" + colors.length],
             ["bcolors.length", "" + bcolors.length],
             ["checkboxLabels.length", "" + checks.length],
             ["SCALE_BAR", "" + staticArray("SCALE_BAR")],
             ["defaultBarHeight", "" + (function () {
                 var d = CFG.class.getDeclaredField("defaultBarHeight");
                 d.setAccessible(true);
                 return d.get(null);
             })()]];
    var arrays = [["locations", locations], ["colors", colors],
                  ["bcolors", bcolors], ["checkboxLabels", checks]];
    for (var ai = 0; ai < arrays.length; ai++)
        for (var j = 0; j < arrays[ai][1].length; j++)
            f.push([arrays[ai][0] + "[" + j + "]", "" + arrays[ai][1][j]]);
    for (var i = 0; i < CFG_FIELD_NAMES.length; i++)
        f.push(["default." + CFG_FIELD_NAMES[i], jstr(CFG_FIELDS[CFG_FIELD_NAMES[i]].get(def))]);
    emit(baseFor("statics", null, {"case": "defaults",
         note: "ScaleBar.java:19-24 and the no-argument ScaleBarConfiguration, :775-791"}), f);
})();

// ------------------------------------------------------------------ 2. config
//
// A model with **every** field moved off its default, then the copy constructor and
// `updateFrom` over a fresh object. Sixteen fields read back per case, so a second field
// going the way `location` goes would show here rather than in a sentence.
step("config");
var MUTATED = {showHorizontal: false, showVertical: true, hBarWidth: 12.5,
               vBarHeight: 7.25, hDigits: 3, vDigits: 2, barThicknessInPixels: 9,
               location: "Upper Left", color: "Red", bcolor: "Blue", boldText: false,
               hideText: true, serifFont: true, useOverlay: false, fontSize: 24,
               labelAll: true};
function mutatedModel() {
    var m = CFG_CTOR.newInstance();
    for (var i = 0; i < CFG_FIELD_NAMES.length; i++)
        CFG_FIELDS[CFG_FIELD_NAMES[i]].set(m, MUTATED[CFG_FIELD_NAMES[i]]);
    return m;
}
(function () {
    var model = mutatedModel();
    var cases = [["copyConstructor", CFG_COPY.newInstance(model)],
                 ["updateFrom", (function () {
                     var t = CFG_CTOR.newInstance();
                     CFG_UPDATE_FROM.invoke(t, model);
                     return t;
                 })()]];
    for (var k = 0; k < cases.length; k++) {
        var got = cases[k][1];
        var f = [];
        var kept = 0, lost = 0;
        for (var i = 0; i < CFG_FIELD_NAMES.length; i++) {
            var n = CFG_FIELD_NAMES[i];
            var v = CFG_FIELDS[n].get(got);
            f.push([n, jstr(v)]);
            if (("" + v) === ("" + MUTATED[n])) kept++; else lost++;
        }
        f.push(["fieldsKept", "" + kept]);
        f.push(["fieldsLost", "" + lost]);
        emit(baseFor("config", null, {"case": cases[k][0],
             note: "ScaleBarConfiguration :796-798 and :800-818; every field moved first"}), f);
    }
})();

// ------------------------------------------------------------------ 3. persist
//
// The same defect one statement further out: the field initialiser at `:27` and
// `persistConfiguration:259`, both through the object a click actually holds.
step("persist");
(function () {
    resetStatics();
    var imp = build("cal8");
    WindowManager.setTempCurrentImage(imp);
    var sb = new ScaleBar();
    var fresh = SB_FIELDS.config.get(sb);
    var f = [];
    for (var i = 0; i < CFG_FIELD_NAMES.length; i++)
        f.push(["afterCtor." + CFG_FIELD_NAMES[i],
                jstr(CFG_FIELDS[CFG_FIELD_NAMES[i]].get(fresh))]);
    emit(baseFor("persist", "cal8", {"case": "fieldInitialiser",
         note: "ScaleBar.java:27, config = new ScaleBarConfiguration(sConfig)"}), f);

    // now move every field of the instance's config and persist it
    for (var j = 0; j < CFG_FIELD_NAMES.length; j++)
        CFG_FIELDS[CFG_FIELD_NAMES[j]].set(fresh, MUTATED[CFG_FIELD_NAMES[j]]);
    M_PERSIST.invoke(sb);
    var s = SCONFIG.get(null);
    var f2 = [], kept2 = 0, lost2 = 0;
    for (var m = 0; m < CFG_FIELD_NAMES.length; m++) {
        var nm = CFG_FIELD_NAMES[m];
        var vv = CFG_FIELDS[nm].get(s);
        f2.push(["sConfig." + nm, jstr(vv)]);
        if (("" + vv) === ("" + MUTATED[nm])) kept2++; else lost2++;
    }
    f2.push(["fieldsKept", "" + kept2]);
    f2.push(["fieldsLost", "" + lost2]);
    emit(baseFor("persist", "cal8", {"case": "persistConfiguration",
         note: "ScaleBar.java:258-260, sConfig.updateFrom(config)"}), f2);

    // and what the NEXT invocation in the same session then starts from
    var sb2 = new ScaleBar();
    var carried = SB_FIELDS.config.get(sb2);
    var f3 = [];
    for (var q = 0; q < CFG_FIELD_NAMES.length; q++)
        f3.push(["next." + CFG_FIELD_NAMES[q],
                 jstr(CFG_FIELDS[CFG_FIELD_NAMES[q]].get(carried))]);
    emit(baseFor("persist", "cal8", {"case": "nextInvocation",
         note: "a second ScaleBar in the same session, which is what a user sees"}), f3);
    resetStatics();
})();

// ------------------------------------------------------------------ 4. digits & round
step("digits and round");
var NUMBERS = [0.0, 1.0, -1.0, 1e-9, 1e-5, 0.04, 0.4, 0.5, 1.9999, 2.0, 4.999, 5.0, 9.9,
               20.0, 80.0, 123.4, 1000000.0, 1000001.0, 1e7, 0.001, 12.25, 0.125, 2.5,
               33.333333333, 1e-4, 9.99999e-5];
(function () {
    var f = [];
    for (var i = 0; i < NUMBERS.length; i++) {
        var x = NUMBERS[i];
        var r, g;
        try { g = "" + U_DIGITS_D.invoke(null, x); } catch (e) { g = "THREW"; }
        try { r = d2s(U_ROUND.invoke(null, x)); } catch (e2) { r = "THREW"; }
        f.push(["getDigits(" + d2s(x) + ")", g]);
        f.push(["round(" + d2s(x) + ")", r]);
    }
    emit(baseFor("digits", null, {"case": "doubles",
         note: "ScaleBar.Utils :827-835 and :866-870, both through the private methods"}), f);

    var STRINGS = ["0", "0.0", "1", "1.5", "0.50", "12.250", "1E3", "1.23E10", "-4.5",
                   "1e-9", "100", "0.0001", "", ".5", "1.", "3.14159"];
    var f2 = [];
    for (var j = 0; j < STRINGS.length; j++) {
        var s2;
        try { s2 = "" + U_DIGITS_S.invoke(null, STRINGS[j]); } catch (e3) { s2 = "THREW"; }
        f2.push(["getDigits(\"" + STRINGS[j] + "\")", s2]);
    }
    emit(baseFor("digits", null, {"case": "strings",
         note: "ScaleBar.Utils :837-864, the overload dialogItemChanged:734 uses"}), f2);
})();

// ------------------------------------------------------------------ 5. typo
//
// `"SanSerif"` against `"SansSerif"` against `"Dialog"`, through the method the layout uses.
step("typo");
var LABELS = ["100 pixel", "50 \u00b5m", "1.5 mm", "0.001 inch", "2 cm", "1000000 nm",
              "5 \u00c5", "12.25 units", "1 ", "WWW", "iii", "8 \u00b5m"];
var TYPO_SIZES = [9, 12, 14, 18, 24, 40];
var TYPO_STYLES = [["PLAIN", Font.PLAIN], ["BOLD", Font.BOLD]];
(function () {
    var f = [];
    var differing = 0, compared = 0;
    var names = ["SanSerif", "SansSerif", "Dialog"];
    for (var n = 0; n < names.length; n++) {
        var ft = new Font(names[n], Font.PLAIN, 14);
        f.push(["family(" + names[n] + ")", "" + ft.getFamily()]);
        f.push(["fontName(" + names[n] + ")", "" + ft.getFontName()]);
    }
    for (var si = 0; si < TYPO_SIZES.length; si++)
        for (var ti = 0; ti < TYPO_STYLES.length; ti++)
            for (var li = 0; li < LABELS.length; li++) {
                var ip = new ByteProcessor(8, 8);
                ip.setFont(new Font("SanSerif", TYPO_STYLES[ti][1], TYPO_SIZES[si]));
                ip.setAntialiasedText(true);
                var a = ip.getStringWidth(LABELS[li]);
                var ip2 = new ByteProcessor(8, 8);
                ip2.setFont(new Font("SansSerif", TYPO_STYLES[ti][1], TYPO_SIZES[si]));
                ip2.setAntialiasedText(true);
                var b = ip2.getStringWidth(LABELS[li]);
                compared++;
                if (a !== b) differing++;
                f.push(["w[" + TYPO_SIZES[si] + "," + TYPO_STYLES[ti][0] + ","
                        + LABELS[li] + "]", "" + a]);
            }
    f.push(["compared", "" + compared]);
    f.push(["differing", "" + differing]);
    emit(baseFor("typo", null, {"case": "SanSerif vs SansSerif",
         note: "ScaleBar.java:296 and :418; the width is what the layout reads"}), f);
})();

// ------------------------------------------------------------------ 6. bytype
//
// The same label, the same font, five different images under it.
step("bytype");
(function () {
    var AA_FIELD = Java.type("ij.process.ImageProcessor").class
                       .getDeclaredField("antialiasedText");
    AA_FIELD.setAccessible(true);
    var cases = [["byte", new ByteProcessor(8, 8)],
                 ["short", new ShortProcessor(8, 8)],
                 ["float", new FloatProcessor(8, 8)],
                 ["rgb", new ColorProcessor(8, 8)],
                 ["byteAdjusted", (function () {
                     var p = new ByteProcessor(8, 8); p.setMinAndMax(10, 200); return p;
                 })()]];
    for (var c = 0; c < cases.length; c++) {
        var ip = cases[c][1];
        // exactly `updateFont`, :415-420
        ip.setFont(new Font("SanSerif", Font.BOLD, 14));
        ip.setAntialiasedText(true);
        var f = [["antialiasedText", "" + AA_FIELD.get(ip)],
                 ["min", d2s(ip.getMin())], ["max", d2s(ip.getMax())]];
        for (var li = 0; li < LABELS.length; li++)
            f.push(["w[" + LABELS[li] + "]", "" + ip.getStringWidth(LABELS[li])]);
        emit(baseFor("bytype", null, {"case": cases[c][0],
             note: "updateFont:415-420 then getStringWidth, one processor kind each"}), f);
    }
})();

// ------------------------------------------------------------------ 7. barwidth
step("barwidth");
var ROI_CASES = [["noRoi", null], ["bigRoi", [10, 12, 60, 40]], ["smallRoi", [3, 4, 8, 6]]];
(function () {
    for (var si = 0; si < SPECIMEN_ORDER.length; si++)
        for (var ri = 0; ri < ROI_CASES.length; ri++) {
            resetStatics();
            var name = SPECIMEN_ORDER[si];
            var imp = build(name);
            if (ROI_CASES[ri][1] !== null) {
                var r = ROI_CASES[ri][1];
                imp.setRoi(new Roi(r[0], r[1], r[2], r[3]));
            }
            WindowManager.setTempCurrentImage(imp);
            var base = baseFor("barwidth", name, {"case": ROI_CASES[ri][0],
                       note: "computeDefaultBarWidth:151-215 on a fresh configuration"});
            try {
                var sb = new ScaleBar();
                SB_FIELDS.imp.set(sb, imp);
                var hasRoi = M_PARSE_ROI.invoke(sb);
                SB_FIELDS.userRoiExists.set(sb, hasRoi);
                M_COMPUTE.invoke(sb, hasRoi);
                var cfg = SB_FIELDS.config.get(sb);
                emit(base, [["userRoiExists", "" + hasRoi],
                            ["hBarWidth", d2s(CFG_FIELDS.hBarWidth.get(cfg))],
                            ["vBarHeight", d2s(CFG_FIELDS.vBarHeight.get(cfg))],
                            ["hDigits", "" + CFG_FIELDS.hDigits.get(cfg)],
                            ["vDigits", "" + CFG_FIELDS.vDigits.get(cfg)],
                            ["hUnit", "" + M_H_UNIT.invoke(sb)],
                            ["vUnit", "" + M_V_UNIT.invoke(sb)],
                            ["hLabel", "" + M_H_LABEL.invoke(sb)],
                            ["vLabel", "" + M_V_LABEL.invoke(sb)]]);
            } catch (e) { emitThrew(base, e, false); }
            WindowManager.setTempCurrentImage(null);
        }
})();

// ------------------------------------------------------------------ 8. geometry
//
// The six rectangles, over every location and the option combinations that move them.
step("geometry");
var GEOM_CASES = [
    ["lowerRight", {}],
    ["upperRight", {location: "Upper Right"}],
    ["lowerLeft", {location: "Lower Left"}],
    ["upperLeft", {location: "Upper Left"}],
    ["bothBars", {showVertical: true}],
    ["bothBarsUpperLeft", {showVertical: true, location: "Upper Left"}],
    ["bothBarsUpperRight", {showVertical: true, location: "Upper Right"}],
    ["verticalOnly", {showHorizontal: false, showVertical: true}],
    ["hideText", {hideText: true}],
    ["background", {bcolor: "Black"}],
    ["backgroundBoth", {bcolor: "Black", showVertical: true}],
    ["plainFont", {boldText: false}],
    ["bigFont", {fontSize: 24}],
    ["smallFont", {fontSize: 9}],
    ["thick", {barThicknessInPixels: 12}],
    ["atSelection", {location: "At Selection"}]
];
var RECTS = ["hBackground", "hBar", "hText", "vBackground", "vBar", "vText"];
(function () {
    for (var si = 0; si < SPECIMEN_ORDER.length; si++)
        for (var gi = 0; gi < GEOM_CASES.length; gi++) {
            resetStatics();
            var name = SPECIMEN_ORDER[si];
            var imp = build(name);
            var wantsRoi = GEOM_CASES[gi][0] === "atSelection";
            if (wantsRoi) imp.setRoi(new Roi(11, 13, 40, 30));
            WindowManager.setTempCurrentImage(imp);
            var base = baseFor("geometry", name, {"case": GEOM_CASES[gi][0],
                       note: "setElementsPositions:513-542, every rectangle"});
            try {
                var sb = new ScaleBar();
                SB_FIELDS.imp.set(sb, imp);
                var hasRoi = M_PARSE_ROI.invoke(sb);
                SB_FIELDS.userRoiExists.set(sb, hasRoi);
                M_COMPUTE.invoke(sb, false);
                var cfg = SB_FIELDS.config.get(sb);
                var over = GEOM_CASES[gi][1];
                for (var k in over) CFG_FIELDS[k].set(cfg, over[k]);
                M_SET_ELEMENTS.invoke(sb, imp.getProcessor());
                var f = [["hBarWidthInPixels", "" + SB_FIELDS.hBarWidthInPixels.get(sb)],
                         ["vBarHeightInPixels", "" + SB_FIELDS.vBarHeightInPixels.get(sb)],
                         ["hLabel", "" + M_H_LABEL.invoke(sb)],
                         ["vLabel", "" + M_V_LABEL.invoke(sb)]];
                for (var ri2 = 0; ri2 < RECTS.length; ri2++) {
                    var rect = SB_FIELDS[RECTS[ri2]].get(sb);
                    f.push([RECTS[ri2], rect.x + "," + rect.y + "," + rect.width + ","
                            + rect.height]);
                }
                emit(base, f);
            } catch (e) {
                emitThrew(base, e, GEOM_CASES[gi][0] === "atSelection" && !wantsRoi);
            }
            WindowManager.setTempCurrentImage(null);
        }
})();

// ------------------------------------------------------------------ 9. overlay
//
// What `createScaleBarOverlay` actually puts in the image: how many ROIs, of what class, at
// what bounds, with what colours — which is the whole observable of the default click.
step("overlay");
(function () {
    for (var si = 0; si < SPECIMEN_ORDER.length; si++)
        for (var gi = 0; gi < GEOM_CASES.length; gi++) {
            resetStatics();
            var name = SPECIMEN_ORDER[si];
            var imp = build(name);
            var wantsRoi = GEOM_CASES[gi][0] === "atSelection";
            if (wantsRoi) imp.setRoi(new Roi(11, 13, 40, 30));
            WindowManager.setTempCurrentImage(imp);
            var base = baseFor("overlay", name, {"case": GEOM_CASES[gi][0],
                       note: "createScaleBarOverlay:289-341, the Rois a click adds"});
            try {
                var sb = new ScaleBar();
                SB_FIELDS.imp.set(sb, imp);
                var hasRoi = M_PARSE_ROI.invoke(sb);
                SB_FIELDS.userRoiExists.set(sb, hasRoi);
                M_COMPUTE.invoke(sb, false);
                var cfg = SB_FIELDS.config.get(sb);
                var over = GEOM_CASES[gi][1];
                for (var k in over) CFG_FIELDS[k].set(cfg, over[k]);
                var ov = M_CREATE_OVERLAY.invoke(sb);
                var f = [["size", "" + ov.size()]];
                for (var i = 0; i < ov.size(); i++) {
                    var r = ov.get(i);
                    var b = r.getBounds();
                    // The runtime class, not `instanceof`: a `TextRoi` reports
                    // `Roi.RECTANGLE` as its *type* (`roi.Roi.subtype`'s own reason for
                    // existing), so the class name is the only thing that tells them apart.
                    var kind = ("" + r.getClass().getSimpleName());
                    var fill = r.getFillColor(), stroke = r.getStrokeColor();
                    f.push([i + ".kind", kind]);
                    f.push([i + ".type", "" + r.getType()]);
                    f.push([i + ".bounds", b.x + "," + b.y + "," + b.width + "," + b.height]);
                    f.push([i + ".fill", fill === null ? "null" : "" + fill.getRGB()]);
                    f.push([i + ".stroke", stroke === null ? "null" : "" + stroke.getRGB()]);
                    // `overlay.add(roi, SCALE_BAR)` sets the ROI's own name (`Overlay.java`),
                    // which is why PyFiji can tag a plain list the same way.
                    f.push([i + ".name", jstr(r.getName())]);
                    if (kind === "TextRoi") {
                        f.push([i + ".text", ("" + r.getText()).split("\n").join("\\n")]);
                        f.push([i + ".fontName", "" + r.getCurrentFont().getName()]);
                        f.push([i + ".fontFamily", "" + r.getCurrentFont().getFamily()]);
                        f.push([i + ".fontSize", "" + r.getCurrentFont().getSize()]);
                        f.push([i + ".fontStyle", "" + r.getCurrentFont().getStyle()]);
                        f.push([i + ".angle", d2s(r.getAngle())]);
                    }
                }
                emit(base, f);
            } catch (e) { emitThrew(base, e, false); }
            WindowManager.setTempCurrentImage(null);
        }
})();
resetStatics();

// ---------------------------------------------------------------------------
var w0 = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w0.write(COLUMNS.join("\t") + "\n");
for (var wi = 0; wi < rows.length; wi++) { w0.write(rows[wi] + "\n"); w0.flush(); }
w0.close();

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("specimens", SPECIMEN_ORDER.length);
envRow("geomCases", GEOM_CASES.length);
envRow("roiCases", ROI_CASES.length);
envRow("labels", LABELS.length);
envRow("rows", rows.length);
envRow("rows.ok", okCount);
envRow("rows.raised", raisedCount);
envRow("rows.threw", threwCount);
envRow("prefs.loaded", PREF_KEYS_BEFORE > 0);
envRow("prefs.keysAfter", prefKeyCount());
envRow("ij.instance", IJ.getInstance() !== null);
envRow("thread", Thread.currentThread().getName());
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());
var sEnd = SCONFIG.get(null);
var restored = true;
for (var ei2 = 0; ei2 < CFG_FIELD_NAMES.length; ei2++)
    if (("" + CFG_FIELDS[CFG_FIELD_NAMES[ei2]].get(sEnd))
        !== ("" + SCONFIG_START[CFG_FIELD_NAMES[ei2]])) restored = false;
envRow("sConfig.restored", "" + restored);

var we = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
we.write("key\tvalue\n");
for (var ei = 0; ei < env.length; ei++) { we.write(env[ei] + "\n"); we.flush(); }
we.close();

step("wrote " + rows.length + " rows to " + OUT);
step("cases: " + okCount + " OK, " + raisedCount + " raised, " + threwCount + " threw");

System.exit(0);
