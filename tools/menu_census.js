// Measure the two surfaces `command-effects.tsv` has no key for: the MENU BAR that
// `Help > Refresh Menus` rebuilds, and the TOOLBAR / MACROS MENU / IMAGE POPUP that
// `Image > Stacks > Tools  > Magic Montage Tools` writes.  #175.
//
//   python tools/fiji_locks.py --launch tools/menu_census.js --env PYFIJI_MC_RUN=rm --env PYFIJI_MC_SPECIMEN=a
//   python tools/fiji_locks.py --launch tools/menu_census.js --env PYFIJI_MC_RUN=rm --env PYFIJI_MC_SPECIMEN=b
//   python tools/fiji_locks.py --launch tools/menu_census.js --env PYFIJI_MC_RUN=mr --env PYFIJI_MC_SPECIMEN=a
//   python tools/fiji_locks.py --launch tools/menu_census.js --env PYFIJI_MC_RUN=mr --env PYFIJI_MC_SPECIMEN=b
//   python tools/menu_census.py --check
//
// THE ANSWER TO THE FIRST OF #175'S THREE QUESTIONS IS THAT NEITHER READ IS NEEDED
// -------------------------------------------------------------------------------
// The ticket asks whether the native `MN_GETHMENU` label read can happen inside the harness's
// own launch or whether it needs `menutree.py`'s separate pass. It needs **neither**, and the
// reason is the direction the data flows. ij1's menu bar is a `java.awt.MenuBar`
// (`Menus.java:859`), and on Windows AWT builds the real `HMENU` **from** that object: the
// native side cannot carry a label the Java side does not have. So a *label* read is a walk
// over `MenuBar.getMenuCount()` / `getMenu(i)` / `getItemCount()` / `getItem(j).getLabel()`,
// which is ordinary Java, needs no Win32 binding, and takes neither the desktop lock nor a
// second pass. `MN_GETHMENU` is technique 4's answer to a *geometry* question -- item
// rectangles, which `MenuBar` really does not expose -- and #110/#111 needed it for that.
//
// THE TRAP IS THE DEFENSIVE FIX AND NOT THE NAIVE WALK, AND A DRY RUN IS WHAT SAID SO
// -----------------------------------------------------------------------------------
// `Menus.addMenuBar` sends `Help` through `mbar.setHelpMenu(result)` and every other top-level
// menu through `mbar.add(result)` (`Menus.java:859-863`), which reads exactly like a menu that
// `getMenuCount()` will not count -- so the first version of this file walked
// `getMenuCount()` **and then** `getHelpMenu()`, to avoid omitting the very menu
// `Refresh Menus` lives in. That is the bug. `java.awt.MenuBar.setHelpMenu(m)` calls
// `add(m)` itself when `m` is not already parented, so the help menu IS one of the
// `getMenuCount()` menus and the extra walk counts it **twice**: the dry run printed
// `File|Edit|Image|Process|Analyze|Plugins|Window|Help|Help` and nine top-level menus where
// the bar has eight. Measured directly rather than read -- a three-line `jjs` probe on a bare
// `MenuBar` gives `getMenuCount() == 3` for two `add`s and one `setHelpMenu`, and 2 when the
// help menu was added first.
//
// So the naive walk is COMPLETE, and the reading is joinable: `pyfiji.fiji_menubar` holds the
// eight top-level items measured off the running Fiji's real `HMENU` by
// `tools/native_menubar.py`, and `menu_census.py --check` holds this instrument's Java-side
// labels to them. Two surfaces joined with no launch, which is measuring.md's #111 lesson --
// a reference you already own is cheaper than a launch, and a measured column with no reader
// is an unspent asset.
//
// WHAT THE FOUR LAUNCHES CROSS
// ----------------------------
// `PYFIJI_MC_RUN` is the ORDER the two rows are driven in, not an options string, because the
// question #175 asks second is where in the run order these rows go:
//
//   rm   Refresh Menus first, so ITS cells are taken from a pristine bar and Magic Montage's
//        are taken from a rebuilt one.
//   mr   Magic Montage first, so ITS cells are the reference arm -- and `Refresh Menus` is then
//        driven on top of them, which is the only way to ask whether the rebuild is the OTHER
//        row's repair.
//
// `PYFIJI_MC_SPECIMEN` is #185's rule: one specimen per launch, because a comparison that
// varies two things is partly a reading of the wrong one. Both variables are REQUIRED and
// neither is defaulted -- a default is how a launch silently measures the arm you were trying
// to leave.
//
// THE WALK, AND WHY IT HAS FOUR ROWS THAT DRIVE NOTHING
// ----------------------------------------------------
//   <no command>          CONTROL   reset() and a settle. Anything that moves is the
//                                   instrument's own footprint, and its BEFORE value is the
//                                   baseline every later row is compared against.
//   <first>, <second>     the two rows, in `PYFIJI_MC_RUN`'s order.
//   <reset only>          SENTINEL  the leak: reset() cannot undo a menu-bar rebuild, and this
//                                   row is what says so rather than an argument that it cannot.
//   <reset+restore>       RESTORE   `restoreStatics()` then reset(). The residue is the honest
//                                   cost of the key -- what no repair short of a re-launch
//                                   puts back.
//   <shift> Magic ...     ARM       the fork at `SimpleCommands.java:206`, driven from the
//                                   restored state so it can damage nothing. With shift DOWN
//                                   the row calls `Toolbar.showCode` and installs none of the
//                                   three surfaces; the reference's arm is shift UP.
//
// HAZARDS THIS FILE IS ALREADY SHAPED AROUND
// ------------------------------------------
//   * `File > Open Recent` holds up to fifteen ABSOLUTE PATHS. The walk records its item
//     *count* and does not recurse into it -- both for redaction and because a digest over the
//     operator's recent files is not invariant across launches, which would make every other
//     reading in the cell unreadable. `reset()` opens the specimen with `IJ.openImage`, which
//     does not touch that list; a row driven through `File > Open...` would.
//   * `Prefs.set` writes ij1's in-memory table and `Prefs.savePreferences` writes the file.
//     `Toolbar.setTool` and `installStartupTools` call the former; nothing here calls the
//     latter, and the exit is `Runtime.getRuntime().halt(0)` so ij1's `quit()` never runs.
//     `~/.imagej/IJ_Prefs.txt` is not written by this instrument.
//   * `Menus.updateImageJMenus()` calls `IJ.resetClassLoader()` (`Menus.java:1711`). Every
//     `Java.type` handle in this file is resolved at parse time against the script's own
//     loader, so the reset cannot invalidate one; a handle taken lazily after a rebuild could.
//   * No `close()` loop over `WindowManager.getNonImageWindows()` beyond the one
//     `closeEverything` already has -- see #206 and measuring.md's Hazards. The shift arm's
//     editor window is left where it lands, deliberately, because it is the last row.

var System = Java.type("java.lang.System");
var Runtime = Java.type("java.lang.Runtime");
var Thread = Java.type("java.lang.Thread");
var JString = Java.type("java.lang.String");
var Integer = Java.type("java.lang.Integer");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var MessageDigest = Java.type("java.security.MessageDigest");
var CountDownLatch = Java.type("java.util.concurrent.CountDownLatch");
var TimeUnit = Java.type("java.util.concurrent.TimeUnit");
var CowList = Java.type("java.util.concurrent.CopyOnWriteArrayList");
var Files = Java.type("java.nio.file.Files");
var Paths = Java.type("java.nio.file.Paths");
var Modifier = Java.type("java.lang.reflect.Modifier");
var JMap = Java.type("java.util.Map");
var JCollection = Java.type("java.util.Collection");
var LinkedHashMap = Java.type("java.util.LinkedHashMap");
var ArrayList = Java.type("java.util.ArrayList");
var JArray = Java.type("java.lang.reflect.Array");
var AwtMenu = Java.type("java.awt.Menu");
var AwtMenuItem = Java.type("java.awt.MenuItem");
var AwtWindow = Java.type("java.awt.Window");
var Dialog = Java.type("java.awt.Dialog");
var Container = Java.type("java.awt.Container");
var AwtButton = Java.type("java.awt.Button");
var FileDialog = Java.type("java.awt.FileDialog");
var EventQueue = Java.type("java.awt.EventQueue");
var ActionEvent = Java.type("java.awt.event.ActionEvent");
var KeyEvent = Java.type("java.awt.event.KeyEvent");
var Color = Java.type("java.awt.Color");

var IJ = Java.type("ij.IJ");
var Menus = Java.type("ij.Menus");
var Prefs = Java.type("ij.Prefs");
var Undo = Java.type("ij.Undo");
var WindowManager = Java.type("ij.WindowManager");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var Roi = Java.type("ij.gui.Roi");
var Overlay = Java.type("ij.gui.Overlay");
var Toolbar = Java.type("ij.gui.Toolbar");
var Executer = Java.type("ij.Executer");
var FileSaver = Java.type("ij.io.FileSaver");

// Taken before any row can redirect it. #174's `Misc...` row moved `System.out` into ij1's Log
// window and never put it back; nothing here does that, and the habit costs one line.
var STDOUT = System.out;
var MD = MessageDigest.getInstance("SHA-256");

var REPO = "F:/PyFiji";
var RUN_DIR = System.getenv("PYFIJI_RUN_DIR");
var OUT = (RUN_DIR !== null && String(RUN_DIR).length > 0)
    ? String(RUN_DIR).replace(/\\/g, "/")
    : REPO + "/build/menu-census";
new File(OUT).mkdirs();
var W = OUT + "/w";
new File(W).mkdirs();
var PRIS = OUT + "/pristine";
new File(PRIS).mkdirs();

// ---------------------------------------------------------------- the two required variables
var RUN = System.getenv("PYFIJI_MC_RUN");
if (RUN === null) RUN = "";
RUN = String(RUN);
if (RUN !== "rm" && RUN !== "mr")
    throw new java.lang.RuntimeException("PYFIJI_MC_RUN must be rm or mr, got " + RUN);

var SPECIMEN = System.getenv("PYFIJI_MC_SPECIMEN");
if (SPECIMEN === null) SPECIMEN = "";
SPECIMEN = String(SPECIMEN);
if (SPECIMEN !== "a" && SPECIMEN !== "b")
    throw new java.lang.RuntimeException("PYFIJI_MC_SPECIMEN must be a or b, got " + SPECIMEN);

var KEY = RUN + "." + SPECIMEN;

// Spelled out, never composed, so `session_witness.py` attributes each table to this file
// without a RENAMED entry -- #172's rule, and #174 paid it too.
var TSV = OUT + "/" + (KEY === "rm.a" ? "menu-census.rm.a.tsv"
                     : KEY === "rm.b" ? "menu-census.rm.b.tsv"
                     : KEY === "mr.a" ? "menu-census.mr.a.tsv"
                                      : "menu-census.mr.b.tsv");
var ENV = OUT + "/" + (KEY === "rm.a" ? "menu-census-env.rm.a.tsv"
                     : KEY === "rm.b" ? "menu-census-env.rm.b.tsv"
                     : KEY === "mr.a" ? "menu-census-env.mr.a.tsv"
                                      : "menu-census-env.mr.b.tsv");

// `command_effects.js`'s two specimens, byte for byte.
var SPEC = {
    a: { w: 64, h: 64, n: 17, bd: 8 },
    b: { w: 96, h: 64, n: 16, bd: 16 }
};
var ROI_X = 32, ROI_Y = 32, ROI_W = 16, ROI_H = 16;
var OPTIONS = "path=" + W + "/o.tif";
var CMD_TIMEOUT_MS = 120000;      // `Refresh Menus` measured 8023 ms in the committed reference
var SETTLE_MS = 400;              // a menu-bar rebuild finishes on the EDT after IJ.run returns

// ---------------------------------------------------------------- the two rows
// `idx` is each label's 0-based data-row index in `docs/wayfinder/command-effects.a.tsv`, which
// is also its leak reach: a term that leaks from row i contaminates 423 - i later cells.
var REFRESH = [421, "Refresh Menus", "ij.plugin.ImageJ_Updater", "menus",
    "ImageJ_Updater.java:17-19 -> updateMenus() :183-190 -> Menus.updateImageJMenus() "
    + "(Menus.java:1705-1713): drops the jar/macro caches, rebuilds the whole bar, re-installs "
    + "the startup macro set, resets the class loader"];
var MAGIC = [198, "Magic Montage Tools", "ij.plugin.SimpleCommands", "magic",
    "SimpleCommands.java:202-211 with shift UP -> MacroInstaller.installFromIJJar "
    + "(:280-298); the path contains Tools so it is install(text), NOT installSingleTool"];

// ---------------------------------------------------------------- output
var HEADER = ["run", "spec", "pos", "idx", "label", "klass", "arg", "how", "outcome", "ms",
              "menubar", "menubarx", "barlabels", "mbgen", "cmds", "tools", "menutool",
              "macros", "popup", "winmenu", "shortcuts", "macroinst", "tool", "frame",
              "moved", "dlg", "note"];
var tsvw = new OutputStreamWriter(new FileOutputStream(TSV), "UTF-8");
var envw = new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8");

function cell(v) {
    return String(v === null || v === undefined ? "" : v)
        .replace(/[\t\r\n]/g, " ").replace(/[\u0000-\u001f]/g, "?");
}
function tsv(cols) {
    var out = [];
    for (var i = 0; i < cols.length; i++) out.push(cell(cols[i]));
    return out.join("\t");
}
tsvw.write(tsv(HEADER) + "\n");
tsvw.flush();
envw.write("what\tvalue\n");
envw.flush();
function writeRow(cols) { tsvw.write(tsv(cols) + "\n"); tsvw.flush(); }
function env(what, value) { envw.write(tsv([what, value]) + "\n"); envw.flush(); }
function say(s) { STDOUT.println("[menucensus] " + s); }
function trace(e) {
    // The exception's own toString, never a Nashorn stack trace: a stack trace names this
    // script's absolute path, which is a redaction leak arriving as a diagnostic.
    try { return String(e); } catch (x) { return "UNPRINTABLE"; }
}

// ---------------------------------------------------------------- redaction
var FIJI_DIR = "";
var HOME = "";
try { FIJI_DIR = String(IJ.getDirectory("imagej")).replace(/\\/g, "/").replace(/\/$/, ""); }
catch (e) {}
try { HOME = String(System.getProperty("user.home")).replace(/\\/g, "/"); } catch (e) {}
function path(s) {
    var t = String(s).replace(/\\/g, "/");
    t = t.split(W).join("<tmp>");
    t = t.split(PRIS).join("<tmp>");
    t = t.split(OUT).join("<tmp>");
    t = t.split(REPO).join("<repo>");
    if (FIJI_DIR.length > 3) t = t.split(FIJI_DIR).join("<fiji>");
    if (HOME.length > 3) t = t.split(HOME).join("<home>");
    t = t.replace(/<home>\/[^\r\n]*/g, "<home>/...");
    t = t.replace(/(^|[^A-Za-z0-9])([A-Za-z]:\/)[^\r\n]*/g, "$1<elsewhere>");
    return t;
}
// `|` separates items inside a term and `/` separates a term's fields, so a menu label may
// contain neither -- nor `;` or `=`, which are `command_effects_join.parse_terms`' own markers
// and would make a future key unparseable. #173's rule, paid again.
function safe(s) {
    if (s === null || s === undefined) return "null";
    return path(s).replace(/[;=|]/g, "_").replace(/\//g, "_").replace(/\s+/g, " ");
}
function hex8(bytes) {
    var s = "";
    for (var i = 0; i < 4; i++) {
        var v = bytes[i] & 255;
        s += (v < 16 ? "0" : "") + Integer.toHexString(v);
    }
    return s;
}
function dstr(s) {
    MD.reset();
    MD.update(new JString(String(s)).getBytes("UTF-8"));
    return hex8(MD.digest());
}

// ---------------------------------------------------------------- reflection handles
function field(cls, name) {
    var f = Java.type(cls).class.getDeclaredField(name);
    f.setAccessible(true);
    return f;
}
function getStatic(cls, name) {
    try { return field(cls, name).get(null); } catch (e) { return null; }
}
function getInst(cls, name, obj) {
    try { return field(cls, name).get(obj); } catch (e) { return null; }
}
function setInst(cls, name, obj, v) {
    try { field(cls, name).set(obj, v); return true; } catch (e) { return false; }
}
function getInstInt(cls, name, obj) {
    try { return field(cls, name).getInt(obj); } catch (e) { return -1; }
}
function setInstInt(cls, name, obj, v) {
    try { field(cls, name).setInt(obj, v); return true; } catch (e) { return false; }
}

// ---------------------------------------------------------------- the twelve terms
// The classes whose non-final statics the restore puts back. `ij.Menus` because
// `addMenuBar` reassigns a dozen of them; `ij.plugin.MacroInstaller` because both rows leave
// three armed and nothing in ij1 disarms them.
var STATIC_OWNERS = ["ij.Menus", "ij.plugin.MacroInstaller"];

var TERMS = ["menubar", "menubarx", "barlabels", "mbgen", "cmds", "tools", "menutool",
             "macros", "popup", "winmenu", "shortcuts", "macroinst", "tool", "frame"];

// The whole bar as a label-path digest, plus the three counts that make a move readable
// without the digest. `getHelpMenu()` is walked explicitly -- see the header.
function walkInto(m, prefix, acc) {
    var n = 0;
    try { n = m.getItemCount(); } catch (e) { return; }
    for (var i = 0; i < n; i++) {
        var it = null;
        try { it = m.getItem(i); } catch (e) { continue; }
        if (it === null) continue;
        var lab = "?";
        try { lab = String(it.getLabel()); } catch (e) {}
        if (AwtMenu.class.isInstance(it)) {
            acc.subs++;
            // `Open Recent` holds the operator's absolute paths. Count them, never spell them.
            if (lab === "Open Recent") {
                var rc = 0;
                try { rc = it.getItemCount(); } catch (e) {}
                acc.recent = rc;
                acc.s += "|" + prefix + safe(lab) + "/[" + rc + " paths]";
                acc.sx += "|" + prefix + safe(lab) + "/[" + rc + " paths]";
            } else {
                acc.s += "|" + prefix + safe(lab) + "/";
                acc.sx += "|" + prefix + safe(lab) + "/";
                walkInto(it, prefix + safe(lab) + "/", acc);
            }
        } else {
            acc.leaves++;
            acc.s += "|" + prefix + safe(lab);
            acc.sx += "|" + prefix + safe(lab);
        }
    }
}
function barAcc() {
    var mb = null;
    try { mb = Menus.getMenuBar(); } catch (e) {}
    if (mb === null) return null;
    var acc = { s: "", sx: "", subs: 0, leaves: 0, recent: -1, tops: [],
                added: 0, extra: 0 };
    var nt = 0;
    try { nt = mb.getMenuCount(); } catch (e) {}
    for (var i = 0; i < nt; i++) {
        var top = null;
        try { top = mb.getMenu(i); } catch (e) { continue; }
        if (top === null) continue;
        var lab = safe(String(top.getLabel()));
        acc.tops.push(lab);
        acc.s += "|" + lab + "/";
        acc.sx += "|" + lab + "/";
        // THE WINDOW MENU IS EXCLUDED FROM `sx`, AND THE FIRST FOUR LAUNCHES ARE WHY.
        // ij1 writes each open image's SIZE into its Window-menu label -- the same specimen
        // reads `s.tif 68K` on rung a and `s.tif 192K` on rung b -- so a digest over the whole
        // bar differs across specimens for a reason that is nothing to do with the row. Every
        // other column of this table was invariant; these two were not, and a `menubar` key
        // added to `command_effects.js` in that form would tier all 424 rows
        // `specimen-dependent`, which is the defect #163 and #185 are about. `menubarx`
        // replaces the menu's contents with their count, and `winmenu` keeps the labels, so
        // the pair carries both readings and the comparison is in one row of one table.
        var isWindow = lab === "Window";
        if (isWindow) {
            var wc = 0;
            try { wc = top.getItemCount(); } catch (e) {}
            var keep = acc.sx;
            walkInto(top, lab + "/", acc);
            acc.sx = keep + "[" + wc + " items]";
        } else {
            walkInto(top, lab + "/", acc);
        }
    }
    // `getHelpMenu()` is asked for and walked ONLY if the loop above did not already reach it.
    // It always has on this desktop -- `setHelpMenu` adds -- so `extra` is 0 and the second
    // field of `barlabels` is the assertion that it stayed 0. A build of AWT where
    // `setHelpMenu` did not add would make it 1 and gain a ninth label rather than silently
    // dropping the Help menu, which is the failure this field exists to convert into a reading.
    var help = null;
    try { help = mb.getHelpMenu(); } catch (e) {}
    var already = false;
    for (var j = 0; j < nt; j++) {
        var m2 = null;
        try { m2 = mb.getMenu(j); } catch (e) {}
        if (m2 !== null && help !== null && m2 === help) { already = true; break; }
    }
    acc.added = nt;
    acc.extra = (help !== null && !already) ? 1 : 0;
    if (acc.extra === 1) {
        var hl = safe(String(help.getLabel()));
        acc.tops.push(hl);
        acc.s += "|" + hl + "/";
        acc.sx += "|" + hl + "/";
        walkInto(help, hl + "/", acc);
    }
    return acc;
}
function menubarStr(acc) {
    if (acc === null) return "none";
    return (acc.added + acc.extra) + "/" + acc.subs + "/" + acc.leaves
        + "/recent" + acc.recent + "/" + dstr(acc.s);
}
// The same reading with the Window menu's contents replaced by their count: invariant across
// specimens, and the form a key would have to take.
function menubarxStr(acc) {
    if (acc === null) return "none";
    return (acc.added + acc.extra) + "/" + acc.subs + "/recent" + acc.recent
        + "/" + dstr(acc.sx);
}
function barlabelsStr(acc) {
    if (acc === null) return "none";
    return acc.added + "+" + acc.extra + ":" + acc.tops.join("|");
}

// Which MenuBar OBJECT this is, as a generation number rather than an identity hash: a hash
// varies per launch and would make every cell specimen-dependent for no reading. The second
// field says whether the frame is wearing it, because `Menus.mbar` and
// `ImageJ.getMenuBar()` are two statics that a rebuild sets one at a time (`Menus.java:271`).
var mbSeen = [];
function mbgenStr() {
    var mb = null, fb = null;
    try { mb = Menus.getMenuBar(); } catch (e) {}
    if (mb === null) return "none";
    var gen = -1;
    for (var i = 0; i < mbSeen.length; i++) if (mbSeen[i] === mb) { gen = i + 1; break; }
    if (gen === -1) { mbSeen.push(mb); gen = mbSeen.length; }
    try { fb = IJ.getInstance().getMenuBar(); } catch (e) {}
    return "gen" + gen + "/" + (fb === null ? "noframe" : (fb === mb ? "worn" : "NOTWORN"));
}
function cmdsStr() {
    try {
        var h = Menus.getCommands();
        return h === null ? "none" : String(h.size());
    } catch (e) { return "ERR"; }
}

// The toolbar's macro-tool slots. `names` is a private instance array over
// CUSTOM1..getNumTools()-1 and `nExtraTools` says how many buttons the bar grew by.
function toolSlots() {
    var tb = null;
    try { tb = Toolbar.getInstance(); } catch (e) {}
    if (tb === null) return null;
    var names = getInst("ij.gui.Toolbar", "names", tb);
    if (names === null) return null;
    var c1 = 15;                                // Toolbar.CUSTOM1, a public constant
    try { c1 = Toolbar.CUSTOM1; } catch (e) {}
    var n = 0;
    try { n = tb.getNumTools(); } catch (e) {}
    var out = [], filled = 0;
    for (var i = c1; i < n; i++) {
        var nm = names[i];
        if (nm === null) continue;
        filled++;
        out.push(i + ":" + safe(String(nm)));
    }
    return { filled: filled, extra: getInstInt("ij.gui.Toolbar", "nExtraTools", tb),
             num: n, list: out, tb: tb };
}
function toolsStr(slots) {
    if (slots === null) return "none";
    return "n" + slots.filled + "/x" + slots.extra + "/of" + slots.num
        + (slots.list.length === 0 ? "" : "/" + slots.list.join("|"));
}
// A slot whose name ends " Menu Tool" gets its own PopupMenu built by `Toolbar.installMenu`
// (`Toolbar.java:1787`). A fifth surface, which #175's body does not name.
function menutoolStr(slots) {
    if (slots === null) return "none";
    var menus = getInst("ij.gui.Toolbar", "menus", slots.tb);
    if (menus === null) return "ERR";
    var out = [];
    for (var i = 0; i < menus.length; i++) {
        if (menus[i] === null) continue;
        var c = 0;
        try { c = menus[i].getItemCount(); } catch (e) {}
        out.push(i + ":" + c);
    }
    return out.length === 0 ? "-" : out.join("|");
}

function itemsOf(m) {
    if (m === null) return null;
    var n = 0;
    try { n = m.getItemCount(); } catch (e) { return null; }
    var out = [];
    for (var i = 0; i < n; i++) {
        var it = null;
        try { it = m.getItem(i); } catch (e) {}
        out.push(it === null ? "?" : safe(String(it.getLabel())));
    }
    return { n: n, labels: out };
}
function macrosStr() {
    var got = null;
    try { got = itemsOf(Menus.getMacrosMenu()); } catch (e) {}
    return got === null ? "none" : got.n + ":" + got.labels.join("|");
}
function popupStr() {
    var got = null;
    try { got = itemsOf(Menus.getPopupMenu()); } catch (e) {}
    return got === null ? "none" : got.n + ":" + got.labels.join("|");
}
// The Window menu carries one item per open image window, so a rebuild that does not re-add
// them is a defect this cell can see and the bar digest cannot single out.
function winmenuStr() {
    var w = getStatic("ij.Menus", "window");
    var got = itemsOf(w);
    return got === null ? "none" : got.n + ":" + got.labels.join("|");
}
function shortcutsStr() {
    try {
        var s = Menus.getShortcuts(), ms = Menus.getMacroShortcuts();
        var keys = [];
        if (ms !== null) {
            var e = ms.keys();
            while (e.hasMoreElements()) keys.push(String(e.nextElement()));
            keys.sort();
        }
        return (s === null ? "?" : s.size()) + "/" + (ms === null ? "?" : ms.size())
            + (keys.length === 0 ? "" : "/" + keys.join("|"));
    } catch (e) { return "ERR"; }
}
// `MacroInstaller`'s OWN statics, which neither #175's body nor the empty-cells discharge
// names and which both rows write. Two facts live here.
//
// `install()` sets `instance = this` whenever it installed into a menu (`:184-187`), so the
// static `Menus.runMacroCommand` dispatches through is replaced by whichever macro set went in
// last -- recorded as a generation number rather than an identity hash, for the reason `mbgen`
// gives.
//
// And `Menus.installStartupMacroSet` goes through `installStartupMacros`, which sets
// `autoRunOnCurrentThread` (`:566-570`), so the branch at `:112-121` does NOT start a
// `MacroRunner`: it parks the startup set's program in the statics `autoRunPgm`,
// `autoRunAddress` and `autoRunName` for a later `MacroInstaller.autoRun()`. Only `ImageJ`'s
// constructor calls that, and `updateImageJMenus` does not -- so `Refresh Menus` leaves the
// AutoRun macro ARMED AND NEVER RUN. Worth measuring in both directions: it is three more
// statics nothing puts back, and it is the reason this row does not re-run Fiji's
// `macros/AutoRun/` chain, which reaches `plugins/Scripts/Plugins/AutoRun/`
// `Check_Required_Update_Sites.js` -- so a row that DID re-run it would be a row that touches
// the network, and the 8023 ms the committed reference records for it is the jar scan instead.
var instSeen = [];
function macroinstStr() {
    var inst = getStatic("ij.plugin.MacroInstaller", "instance");
    var gen = "none";
    if (inst !== null) {
        var n = -1;
        for (var i = 0; i < instSeen.length; i++) if (instSeen[i] === inst) { n = i + 1; break; }
        if (n === -1) { instSeen.push(inst); n = instSeen.length; }
        gen = "gen" + n;
    }
    var pgm = getStatic("ij.plugin.MacroInstaller", "autoRunPgm");
    var nm = getStatic("ij.plugin.MacroInstaller", "autoRunName");
    return gen + "/" + (pgm === null ? "unarmed" : "ARMED")
        + "/" + (nm === null ? "-" : safe(String(nm)));
}

// The watched key, spelled the way `command_effects.js` spells it plus the id, because the
// prediction under test is that this one does NOT move.
function toolStr() {
    try { return Toolbar.getToolId() + ":" + safe(String(Toolbar.getToolName())); }
    catch (e) { return "ERR"; }
}
// `Toolbar.addTool` calls `IJ.getInstance().pack()` when it grows the button row
// (`Toolbar.java:1755-1762`), so the main window's own size is a term.
function frameStr() {
    try {
        var d = IJ.getInstance().getSize();
        return d.width + "x" + d.height;
    } catch (e) { return "none"; }
}

function snapshot() {
    var acc = barAcc();
    var slots = toolSlots();
    return [menubarStr(acc), menubarxStr(acc), barlabelsStr(acc), mbgenStr(), cmdsStr(),
            toolsStr(slots), menutoolStr(slots), macrosStr(), popupStr(),
            winmenuStr(), shortcutsStr(), macroinstStr(), toolStr(), frameStr()];
}
function pair(bef, aft) { return bef + ">" + aft; }
function movedOf(before, after) {
    var out = [];
    for (var i = 0; i < TERMS.length; i++) if (before[i] !== after[i]) out.push(TERMS[i]);
    return out.length === 0 ? "-" : out.join(",");
}

// ---------------------------------------------------------------- the baseline and the restore
// Captured AFTER the first reset(), for the reason #174's header gives: a baseline that is only
// right on one rung is a baseline that will be read on the other.
var BASE = null;
function captureBase() {
    var b = { menusStatics: [], toolbar: null, macroItems: null, popupItems: null };

    // Every static field of `ij.Menus`, by name, because `addMenuBar` reassigns a dozen of them
    // and enumerating them here cannot go stale the way a hand-written list can.
    //
    // AND THE CONTENTS OF EVERY MAP OR COLLECTION AMONG THEM, WHICH THE FIRST DRAFT DID NOT DO.
    // Restoring a static REFERENCE does not undo a mutation to the object behind it, and the
    // dry run is what said so: with `Magic Montage Tools` driven before `Refresh Menus`, the
    // reference-only restore left `shortcuts` reading the montage set's F1-F5 -- because
    // `MacroInstaller.addShortcut` put them into the table ij1 was holding at the time, the
    // rebuild then swapped in a fresh table, and putting the old reference back brought the
    // mutated one with it. So each map is refilled IN PLACE from a copy taken here. Exactly
    // #174's `Menus.pluginsPrefs` lesson -- and this is the reason it is a lesson rather than a
    // detail of that one field: `savePreferences` and `installPlugins` closing over an object
    // is the same fact as ij1 reading `getShortcuts()` live.
    for (var c = 0; c < STATIC_OWNERS.length; c++) {
        try {
            var fs = Java.type(STATIC_OWNERS[c]).class.getDeclaredFields();
            var short_ = STATIC_OWNERS[c].split(".").pop();
            for (var i = 0; i < fs.length; i++) {
                var f = fs[i];
                if (!Modifier.isStatic(f.getModifiers())) continue;
                if (Modifier.isFinal(f.getModifiers())) continue;
                f.setAccessible(true);
                var v = f.get(null);
                var rec = { f: f, v: v, map: null, coll: null,
                            name: short_ + "." + f.getName() };
                try {
                    if (v !== null && JMap.class.isInstance(v)) rec.map = new LinkedHashMap(v);
                    else if (v !== null && JCollection.class.isInstance(v))
                        rec.coll = new ArrayList(v);
                } catch (e2) {}
                b.menusStatics.push(rec);
            }
        } catch (e) {}
    }

    // `arr.clone()` IS NOT CALLABLE ON A JAVA ARRAY FROM NASHORN, and only rung 1 could say so:
    // under bare `jjs` there is no `Toolbar` instance, so `toolSlots()` returns null and this
    // whole branch is dead code that four clean dry runs never entered. The first real launch
    // died here with `.clone is not a function` and wrote a table of zero rows. Two rules the
    // next instrument should not have to re-learn: a dry run exercises the rungs it can reach
    // and silently vouches for nothing else, so a branch guarded on a GUI singleton needs
    // reading rather than running; and `java.lang.reflect.Array.newInstance` plus
    // `System.arraycopy` is the copy that does not depend on how Nashorn maps a method.
    try {
        var slots = toolSlots();
        if (slots !== null) {
            var tb = slots.tb;
            b.toolbar = {
                tb: tb,
                names: cloneArray(getInst("ij.gui.Toolbar", "names", tb)),
                icons: cloneArray(getInst("ij.gui.Toolbar", "icons", tb)),
                tools: cloneArray(getInst("ij.gui.Toolbar", "tools", tb)),
                menus: cloneArray(getInst("ij.gui.Toolbar", "menus", tb)),
                extra: getInstInt("ij.gui.Toolbar", "nExtraTools", tb),
                ps: getInst("ij.gui.Toolbar", "ps", tb),
                // AND the items inside each menu-tool popup, because `Toolbar.resetTools`
                // (`:1851-1860`) calls `menus[i].removeAll()` -- it empties the very objects the
                // array above points at. Putting the array back therefore returns three EMPTY
                // popups, and the first real launch named `menutool` as its only residue for
                // exactly that reason. Third instance of one lesson, which is what makes it a
                // lesson: #174's `Menus.pluginsPrefs`, this file's `Menus.getShortcuts()`, and
                // now `Toolbar.menus`. A restore that writes references undoes assignment and
                // nothing else.
                toolMenus: liveMenus(getInst("ij.gui.Toolbar", "menus", tb))
            };
        }
    } catch (e) { b.toolbar = null; b.toolbarErr = trace(e); }

    // The ITEM OBJECTS, not their labels: re-adding the very same `MenuItem` keeps its
    // ActionListener, which a rebuilt-from-labels menu would silently lose. #174's
    // `Menus.pluginsPrefs` lesson -- refill in place -- one layer out.
    b.macroItems = liveItems(safeCall(function () { return Menus.getMacrosMenu(); }));
    b.popupItems = liveItems(safeCall(function () { return Menus.getPopupMenu(); }));
    return b;
}
function safeCall(fn) { try { return fn(); } catch (e) { return null; } }
function cloneArray(a) {
    if (a === null || a === undefined) return null;
    try {
        var t = a.getClass().getComponentType();
        var out = JArray.newInstance(t, a.length);
        System.arraycopy(a, 0, out, 0, a.length);
        return out;
    } catch (e) { return null; }
}
function liveItems(m) {
    if (m === null) return null;
    var out = [], n = 0;
    try { n = m.getItemCount(); } catch (e) { return null; }
    for (var i = 0; i < n; i++) {
        try { out.push(m.getItem(i)); } catch (e) {}
    }
    return { menu: m, items: out };
}
function liveMenus(arr) {
    if (arr === null || arr === undefined) return [];
    var out = [];
    for (var i = 0; i < arr.length; i++)
        if (arr[i] !== null) out.push(liveItems(arr[i]));
    return out;
}
function refill(saved) {
    if (saved === null) return false;
    try {
        saved.menu.removeAll();
        for (var i = 0; i < saved.items.length; i++) saved.menu.add(saved.items[i]);
        return true;
    } catch (e) { return false; }
}

var restoreDetail = [];
function restoreStatics() {
    var ok = 0, bad = 0;
    restoreDetail = [];
    if (BASE === null) return "no baseline";

    var refilled = 0;
    for (var i = 0; i < BASE.menusStatics.length; i++) {
        var s = BASE.menusStatics[i];
        try { s.f.set(null, s.v); ok++; }
        catch (e) { bad++; restoreDetail.push(s.name); }
        try {
            if (s.map !== null) { s.v.clear(); s.v.putAll(s.map); refilled++; }
            else if (s.coll !== null) { s.v.clear(); s.v.addAll(s.coll); refilled++; }
        } catch (e) { bad++; restoreDetail.push(s.name + " contents"); }
    }
    // The bar is a static AND a property of the frame; setting one without the other leaves
    // `mbgen` reading NOTWORN, which is a state no launch ever starts in.
    try { IJ.getInstance().setMenuBar(Menus.getMenuBar()); ok++; }
    catch (e) { bad++; restoreDetail.push("Frame.setMenuBar"); }

    var t = BASE.toolbar;
    if (t !== null && t.names !== null) {
        var w = 0;
        w += setInst("ij.gui.Toolbar", "names", t.tb, t.names) ? 1 : 0;
        w += setInst("ij.gui.Toolbar", "icons", t.tb, t.icons) ? 1 : 0;
        w += setInst("ij.gui.Toolbar", "tools", t.tb, t.tools) ? 1 : 0;
        w += setInst("ij.gui.Toolbar", "menus", t.tb, t.menus) ? 1 : 0;
        w += setInstInt("ij.gui.Toolbar", "nExtraTools", t.tb, t.extra) ? 1 : 0;
        w += setInst("ij.gui.Toolbar", "ps", t.tb, t.ps) ? 1 : 0;
        ok += w;
        if (w < 6) { bad += 6 - w; restoreDetail.push("Toolbar arrays (" + w + "/6)"); }
        var tm = 0;
        for (var j = 0; j < t.toolMenus.length; j++) if (refill(t.toolMenus[j])) tm++;
        ok += tm;
        if (tm < t.toolMenus.length) {
            bad += t.toolMenus.length - tm;
            restoreDetail.push("tool menus (" + tm + "/" + t.toolMenus.length + ")");
        }
        // The button row's width is the frame's width, and only a pack() puts it back.
        try { IJ.getInstance().pack(); ok++; } catch (e) { bad++; restoreDetail.push("pack"); }
    } else { bad++; restoreDetail.push("Toolbar unreachable"
                                       + (BASE.toolbarErr ? ": " + BASE.toolbarErr : "")); }

    if (refill(BASE.macroItems)) ok++; else { bad++; restoreDetail.push("macros menu"); }
    if (refill(BASE.popupItems)) ok++; else { bad++; restoreDetail.push("image popup"); }

    drainEdt();
    return ok + " restored, " + refilled + " refilled in place, " + bad + " failed"
        + (restoreDetail.length === 0 ? "" : " (" + restoreDetail.join("; ") + ")");
}

// ---------------------------------------------------------------- the dismisser
// Neither row opens a dialog in the reference's arm; the shift arm opens an editor, which is a
// window and not a dialog. The watcher is here because a row that DOES block would otherwise
// spend the whole launch, and #187 is the ticket that costs.
//
// COPIED FROM THE HARNESS, CHARACTER FOR CHARACTER, AND THAT IS #210's RULING.
// Five Nashorn scripts, no import mechanism: the shared thing is `docs/agents/measuring.md`'s
// modal-dialog recipe and each copy carries a citation. What copying by hand had produced
// instead was five copies and FOUR spellings of the one predicate that decides which branch a
// dialog takes, so `findButton`, `click` and `hideDialog` here are the harness's verbatim and
// `settle_and_sweep.button_matchers()` fails when any of the five drifts from the others again.
//
// The two defects that ruling fixes here, and THIS is the file where the second one is not a
// hazard but a measurement: the four committed tables record eight `[Message]` sightings on
// `Refresh Menus`, and every one of them went down the branch below rather than the click.
//   1. `hideDialog` POSTS TO THE EDT. `Window.dispose()` off the EDT is an
//      `EventQueue.invokeAndWait` (`Window.doDispose`, `Window.java:1210`), so a sweep thread
//      that calls it can park in the queue it exists to unblock. #177 measured that costing the
//      reference the last 84 rows of every launch. It returned all eight times here; that is a
//      measurement about eight boxes, not a property of the branch.
//   2. THE LABEL COMPARISON TRIMS. ij1's OK button is `"  OK  "` -- four spaces, read straight
//      off `getLabel()` in `docs/wayfinder/stackwin-widgets.tsv` -- so the untrimmed
//      `=== "ok"` that was here could not match it, and a `MessageDialog`, whose only answer IS
//      OK, fell to the branch above instead of being clicked.
//
// `describe` is deliberately NOT brought into line with the harness's: it reports a title where
// the harness reports `class[title]`, and changing it would move a committed cell from
// `[Message]` to `MessageDialog[Message]`. The join that supplies the class is
// `settle-and-sweep.tsv`, whose fixed arm records `MessageDialog[Message]` for this same row.
var dialogs = new CowList();
var watchOn = true;
var CANCEL_ORDER = ["cancel", "don't save", "no", "ok", "yes", "close"];
function describe(win) {
    var t = "";
    try { t = String(win.getTitle()); } catch (e) {}
    return safe(t.length === 0 ? String(win.getClass().getSimpleName()) : t);
}
function findButton(c, want) {
    var kids;
    try { kids = c.getComponents(); } catch (e) { return null; }
    for (var i = 0; i < kids.length; i++) {
        var k = kids[i];
        var text = null;
        try {
            if (k instanceof AwtButton) text = String(k.getLabel());
            else if (String(k.getClass().getName()).indexOf("javax.swing.JButton") === 0)
                text = String(k.getText());
        } catch (e) {}
        if (text !== null && String(text).toLowerCase().replace(/^\s+|\s+$/g, "") === want)
            return k;
        if (k instanceof Container) {
            var found = findButton(k, want);
            if (found !== null) return found;
        }
    }
    return null;
}
function click(b) {
    var isSwing = String(b.getClass().getName()).indexOf("javax.swing.") === 0;
    // On the EDT: the command's thread is blocked inside the modal dialog's own event
    // pump, and that pump still dispatches invokeLater runnables.
    EventQueue.invokeLater(function () {
        try {
            if (isSwing) b.doClick();
            else b.dispatchEvent(new ActionEvent(b, ActionEvent.ACTION_PERFORMED,
                                                 b.getLabel()));
        } catch (e) {}
    });
}
function hideDialog(w) {
    // On the EDT, never here -- see 1 in the header above. `click` already went through
    // `invokeLater` for exactly this reason, which is what made the two halves of one sweep
    // disagree about which thread may touch a window.
    EventQueue.invokeLater(function () {
        try { w.setVisible(false); } catch (e) {}
        try { w.dispose(); } catch (e) {}
    });
}
function sweepDialogs() {
    var ws = null;
    try { ws = AwtWindow.getWindows(); } catch (e) { return; }
    if (ws === null) return;
    for (var i = 0; i < ws.length; i++) {
        var w = ws[i];
        if (!Dialog.class.isInstance(w) && !FileDialog.class.isInstance(w)) continue;
        var showing = false;
        try { showing = w.isShowing(); } catch (e) {}
        if (!showing) continue;
        dialogs.add(describe(w));
        // A native FileDialog has no reachable button; hiding it makes getFile() null, which
        // every ij1 caller treats as a cancel.
        if (FileDialog.class.isInstance(w)) { hideDialog(w); continue; }
        var hit = null;
        for (var k = 0; k < CANCEL_ORDER.length && hit === null; k++)
            hit = findButton(w, CANCEL_ORDER[k]);
        if (hit !== null) click(hit);
        else hideDialog(w);
    }
}
var dismisser = new Thread(function () {
    while (watchOn) {
        try { sweepDialogs(); } catch (e) {}
        try { Thread.sleep(200); } catch (e) { return; }
    }
}, "menucensus-dismisser");
dismisser.setDaemon(true);
dismisser.start();

// ---------------------------------------------------------------- bounded everything
function drainEdt() {
    try {
        EventQueue.invokeAndWait(function () {});
    } catch (e) {}
}
function settle() { try { Thread.sleep(SETTLE_MS); } catch (e) {} drainEdt(); }
function runBounded(label, options) {
    var err = [null];
    var latch = new CountDownLatch(1);
    var th = new Thread(function () {
        try { IJ.run(label, options); } catch (e) { err[0] = trace(e); }
        latch.countDown();
    }, "menucensus-run");
    th.setDaemon(true);
    var t0 = System.currentTimeMillis();
    th.start();
    var ok = false;
    try { ok = latch.await(CMD_TIMEOUT_MS, TimeUnit.MILLISECONDS); } catch (e) {}
    return { ms: System.currentTimeMillis() - t0,
             outcome: !ok ? "TIMED OUT" : (err[0] === null ? "OK" : "THREW"),
             err: err[0] };
}

// THE BRANCH `IJ.run` CANNOT TAKE, AND IT IS NOT A DETAIL OF THIS ROW.
//
// `IJ.run(String, String)` sets `IJ.macroRunning = true` around the `Executer` and clears it
// after (`IJ.java:324-327`), so `IJ.isMacro()` is true for the whole of every row the 424-row
// reference drives. A user's CLICK does not go that way: `ImageJ.actionPerformed` builds an
// `Executer` and starts it, and `Executer.run()` (`:54-84`) never touches `macroRunning`.
//
// `MacroInstaller.install()` reads exactly that flag at `:112` --
// `autoRunCount==0 && !openingStartupMacrosInEditor && !IJ.isMacro()` -- so the startup macro
// set's `AutoRun` macro is parked in `autoRunPgm`/`autoRunAddress`/`autoRunName` on the click
// path and is NOT parked on the harness's path. One row, two arms, and the difference is three
// statics the reference has no key for. This function drives the second arm so the pair is
// measured rather than read off `IJ.java:324`; #198 and #205 are the tickets that own the
// general shape.
function execBounded(label) {
    var err = [null];
    var latch = new CountDownLatch(1);
    var th = new Thread(function () {
        try { new Executer(label).run(); } catch (e) { err[0] = trace(e); }
        latch.countDown();
    }, "menucensus-exec");
    th.setDaemon(true);
    var t0 = System.currentTimeMillis();
    th.start();
    var ok = false;
    try { ok = latch.await(CMD_TIMEOUT_MS, TimeUnit.MILLISECONDS); } catch (e) {}
    return { ms: System.currentTimeMillis() - t0,
             outcome: !ok ? "TIMED OUT" : (err[0] === null ? "OK" : "THREW"),
             err: err[0] };
}

// ---------------------------------------------------------------- the specimen and the reset
function buildSpecimen(p, which) {
    var st = new ImageStack(p.w, p.h);
    for (var z = 1; z <= p.n; z++) {
        var ip;
        if (which === "a") {
            ip = new ByteProcessor(p.w, p.h);
            for (var y = 0; y < p.h; y++)
                for (var x = 0; x < p.w; x++) ip.set(x, y, (x * 4 + y * 7 + z * 11) % 256);
            if (z === 1) { ip.set(0, 0, 0); ip.set(1, 0, 255); ip.set(2, 0, 127);
                           ip.set(3, 0, 128); }
        } else {
            ip = new ShortProcessor(p.w, p.h);
            for (var y2 = 0; y2 < p.h; y2++)
                for (var x2 = 0; x2 < p.w; x2++) {
                    var v = (z === 1) ? 61000 + ((x2 * 5 + y2 * 13) % 2000)
                                      : 60000 + ((x2 * 5 + y2 * 13 + z * 29) % 5536);
                    ip.set(x2, y2, v);
                }
            if (z === 2) { ip.set(0, 0, 65535); ip.set(1, 0, 60000); }
        }
        st.addSlice(which.toUpperCase() + z, ip);
    }
    var imp = new ImagePlus("s", st);
    if (which === "b") imp.setDisplayRange(60000, 65535);
    return imp;
}
function writeSpecimen() {
    var imp = buildSpecimen(SPEC[SPECIMEN], SPECIMEN);
    new FileSaver(imp).saveAsTiffStack(PRIS + "/s.tif");
    var o = new ImagePlus("o", new ByteProcessor(8, 8));
    new FileSaver(o).saveAsTiff(PRIS + "/o.tif");
}
function copyFile(from, to) {
    var opt = Java.type("java.nio.file.StandardCopyOption").REPLACE_EXISTING;
    Files.copy(Paths.get(from), Paths.get(to), opt);
}
function closeEverything() {
    try {
        var ids = WindowManager.getIDList();
        if (ids !== null) for (var i = 0; i < ids.length; i++) {
            var imp = WindowManager.getImage(ids[i]);
            if (imp === null) continue;
            imp.changes = false;
            try { imp.close(); } catch (e) {}
        }
    } catch (e) {}
    try {
        var ws = WindowManager.getNonImageWindows();
        if (ws !== null) for (var j = 0; j < ws.length; j++) {
            try { ws[j].close(); } catch (e) { try { ws[j].dispose(); } catch (x) {} }
        }
    } catch (e) {}
    drainEdt();
}

// `command_effects.js`'s precondition, and it restores not one of the twelve terms -- which is
// the experiment. The two windows it opens are what the `winmenu` term watches.
function reset() {
    closeEverything();
    var fs = new File(W).listFiles();
    if (fs !== null) for (var i = 0; i < fs.length; i++) { try { fs[i]["delete"](); } catch (e) {} }
    copyFile(PRIS + "/s.tif", W + "/s.tif");
    copyFile(PRIS + "/o.tif", W + "/o.tif");
    try { Java.type("ij.io.OpenDialog").setDefaultDirectory(W); } catch (e) {}
    try { Toolbar.getInstance().setTool(Toolbar.RECTANGLE); } catch (e) {}
    try { Toolbar.setForegroundColor(Color.white); } catch (e) {}
    try { Toolbar.setBackgroundColor(Color.black); } catch (e) {}

    var second = new ImagePlus("second", new ByteProcessor(16, 16));
    second.show();

    var imp = IJ.openImage(W + "/s.tif");
    if (imp === null) throw new java.lang.RuntimeException("could not reopen the specimen");
    imp.show();
    drainEdt();
    try { WindowManager.setCurrentWindow(imp.getWindow()); } catch (e) {}
    imp.setSlice(1);
    var ip = imp.getProcessor();
    var st = imp.getStatistics();
    var lo = Math.round(st.min + 0.20 * (st.max - st.min));
    var hi = Math.round(st.min + 0.78 * (st.max - st.min));
    imp.setRoi(new Roi(ROI_X, ROI_Y, ROI_W, ROI_H));
    var ov = new Overlay();
    ov.add(new Roi(4, 4, 8, 8));
    imp.setOverlay(ov);
    ip.setThreshold(lo, hi, ImageProcessor.NO_LUT_UPDATE);
    Undo.setup(Undo.FILTER, imp);
    imp.changes = true;
    drainEdt();
    try { WindowManager.setCurrentWindow(imp.getWindow()); } catch (e) {}
    try { imp.getWindow().toFront(); } catch (e) {}
    drainEdt();
    return imp;
}

// ---------------------------------------------------------------- one driven row
function driveRow(pos, row, how, shift, viaExecuter) {
    reset();
    settle();
    var before = snapshot();
    if (shift) { try { IJ.setKeyDown(KeyEvent.VK_SHIFT); } catch (e) {} }
    var res = viaExecuter ? execBounded(row[1]) : runBounded(row[1], OPTIONS);
    if (shift) { try { IJ.setKeyUp(KeyEvent.VK_SHIFT); } catch (e) {} }
    settle();
    var after = snapshot();
    var dlg = dialogs.isEmpty() ? "-" : String(dialogs.toString());
    dialogs.clear();
    var cols = [RUN, SPECIMEN, pos, String(row[0]), row[1], row[2], row[3], how,
                res.outcome, String(res.ms)];
    for (var t = 0; t < TERMS.length; t++) cols.push(pair(before[t], after[t]));
    cols.push(movedOf(before, after), dlg,
              res.err === null ? row[4] : row[4] + "; threw: " + res.err);
    writeRow(cols);
    say(KEY + " " + pos + " " + row[1] + " " + res.outcome + " " + res.ms + " ms  moved="
        + movedOf(before, after));
    return { before: before, after: after };
}
function driveNothing(pos, label, outcome, note) {
    reset();
    settle();
    var before = snapshot();
    settle();
    var after = snapshot();
    var cols = [RUN, SPECIMEN, pos, "-", label, "-", "-", "-", outcome, "0"];
    for (var t = 0; t < TERMS.length; t++) cols.push(pair(before[t], after[t]));
    cols.push(movedOf(before, after), "-", note);
    writeRow(cols);
    return { before: before, after: after };
}

// ---------------------------------------------------------------- the walk
try {
    env("fiji.version", String(IJ.getVersion()));
    env("java.version", String(System.getProperty("java.version")));
    env("run order", RUN + (RUN === "rm"
        ? " -- Refresh Menus first, from a pristine bar, then Magic Montage onto a rebuilt one"
        : " -- Magic Montage first, from a pristine bar, then Refresh Menus onto its three "
          + "surfaces; this is the order that asks whether the rebuild is the other row's repair"));
    env("specimen", SPECIMEN + " (" + SPEC[SPECIMEN].w + "x" + SPEC[SPECIMEN].h + "x"
        + SPEC[SPECIMEN].n + " " + SPEC[SPECIMEN].bd + "-bit) -- the other specimen is a "
        + "separate launch, so every pass is its row's first invocation");
    env("terms", TERMS.join(", ") + " -- four of them are the surfaces #175 names, `menutool` "
        + "and `macroinst` are two it does not, and `tool` is the one watched key either row "
        + "could reach");
    env("menubar read", "java.awt.MenuBar walked in Java: getMenuCount() + getHelpMenu(), no "
        + "Win32 and no second pass. MN_GETHMENU answers geometry, which this row does not ask.");
    env("row order", "the `idx` column is each label's index in command-effects.tsv; leak reach "
        + "downstream of a row is 423 - idx");

    writeSpecimen();
    env("specimen written", "s.tif and o.tif under <tmp>/pristine");

    reset();
    BASE = captureBase();
    env("baseline statics", String(BASE.menusStatics.length)
        + " non-final static fields over " + STATIC_OWNERS.join(", ")
        + ", captured by reflection; every Map or Collection among them is ALSO copied, because "
        + "putting a reference back does not undo a mutation to the object behind it");
    env("baseline toolbar", BASE.toolbar === null
        ? "UNREACHABLE" + (BASE.toolbarErr ? ": " + BASE.toolbarErr : "")
        : "names/icons/tools/menus copied, " + BASE.toolbar.toolMenus.length
          + " tool-menu popups held for refill-in-place, nExtraTools=" + BASE.toolbar.extra
          + ", ps=" + (BASE.toolbar.ps === null ? "none"
                       : BASE.toolbar.ps.width + "x" + BASE.toolbar.ps.height));
    env("baseline macros menu", BASE.macroItems === null ? "UNREACHABLE"
        : BASE.macroItems.items.length + " MenuItem objects held for refill-in-place");
    env("baseline image popup", BASE.popupItems === null ? "UNREACHABLE"
        : BASE.popupItems.items.length + " MenuItem objects held for refill-in-place");

    var control = driveNothing("control", "<no command>", "CONTROL",
        "reset() and a settle, nothing driven; anything moved here is the instrument's own");
    say("control " + movedOf(control.before, control.after));
    env("control barlabels", control.before[1]
        + " -- getMenuCount() then the count of top-level menus getHelpMenu() reached that "
        + "the first walk did NOT; setHelpMenu adds, so the second figure is 0");
    env("control menubar", control.before[0] + " -- tops/submenus/leaves/recent/digest");
    env("control menubarx", control.before[1]
        + " -- the same walk with the Window menu's contents replaced by their count; this is "
        + "the one a key could use, because the whole-bar digest carries each open image's size");

    var first = RUN === "rm" ? REFRESH : MAGIC;
    var second2 = RUN === "rm" ? MAGIC : REFRESH;
    var r1 = driveRow("first", first, "from the control's state", false, false);
    var r2 = driveRow("second", second2, "after " + first[1], false, false);

    // THE SENTINEL. A row's own before/after says what the row did; only a reset-and-drive-
    // nothing row says what SURVIVED, and that is the leak.
    var sent = driveNothing("sentinel", "<reset only>", "SENTINEL",
        "after both rows; the BEFORE value is the reading -- what reset() restored");
    var leaked = [];
    for (var i3 = 0; i3 < TERMS.length; i3++)
        if (sent.before[i3] !== control.before[i3]) leaked.push(TERMS[i3]);
    say("sentinel leaked: " + (leaked.length === 0 ? "-" : leaked.join(",")));
    env("terms that leak past reset()", leaked.length === 0
        ? "none -- every term reads what the control read"
        : leaked.join(", ") + " -- " + leaked.length + " of " + TERMS.length
          + " terms differ from the control, so reset() does not restore them");

    // THE REPAIR, in the same launch that measured the leak.
    var detail = restoreStatics();
    var rest = driveNothing("restore", "<reset+restore>", "RESTORE",
        "restoreStatics() then reset(); the BEFORE value is the reading -- " + detail);
    var residue = [];
    for (var i5 = 0; i5 < TERMS.length; i5++)
        if (rest.before[i5] !== control.before[i5]) residue.push(TERMS[i5]);
    say("restore residue: " + (residue.length === 0 ? "-" : residue.join(",")));
    env("restoreStatics()", detail);
    env("terms the repair cannot reach", residue.length === 0
        ? "none -- every term is back at the control's reading, so the repair is complete"
        : residue.join(", ") + " -- still differ from the control after restoreStatics()");

    // THE FORK'S OTHER ARM, last, from the restored state so it can damage nothing.
    var arm = driveRow("arm", MAGIC, "shift DOWN: Toolbar.showCode, SimpleCommands.java:206-207",
                       true, false);
    env("shift arm moved", movedOf(arm.before, arm.after)
        + " -- with shift down the row shows the macro text and installs none of the surfaces");

    // AND the arm no `IJ.run` can reach. Last, so the bar it wrecks is nobody's precondition.
    var clickArm = driveRow("click", REFRESH,
        "new Executer(label).run(): the click path, where IJ.macroRunning stays false",
        false, true);
    env("click arm moved", movedOf(clickArm.before, clickArm.after)
        + " -- compare `macroinst` with the `first`/`second` row that drove the same label "
        + "through IJ.run; ARMED here and unarmed there is IJ.java:324 versus Executer.java:54");
    say("complete");
} catch (e) {
    env("FATAL", trace(e));
    say("FATAL " + trace(e));
} finally {
    watchOn = false;
    try { tsvw.flush(); tsvw.close(); } catch (e) {}
    try { envw.flush(); envw.close(); } catch (e) {}
    // `halt(0)`, not `quit()`: ij1's quit rewrites `~/.imagej/IJ_Prefs.txt`, and this launch
    // drove two rows that call `Prefs.set`. See measuring.md's Hazards.
    try { Runtime.getRuntime().halt(0); } catch (e) {}
}
