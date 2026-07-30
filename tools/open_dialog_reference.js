// Which file dialog `File > Open...` actually shows, measured through the click path.
//
//     "C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple \
//         --run tools/open_dialog_reference.js
//
// Writes three panes under `docs/wayfinder/`:
//
//   open-dialog-env.tsv     key/value: the two preference flags, every conjunct of the
//                           startup override, the three fields that say whether the
//                           override's enclosing block ran at all, and what Fiji's
//                           command table maps `Open...` to.
//   open-dialog-arm.tsv     one row per value of `Prefs.useJFileChooser`: what window
//                           `IJ.doCommand("Open...")` put on screen.
//   open-dialog-win32.tsv   written by `tools/native_filedialog.py`, not here — see
//                           WHAT THIS CANNOT REACH below.
//
// #61's first acceptance criterion is that the arm is **measured through the click
// path, not read from source**. That is possible exactly because of what
// `IJ.doCommand` is:
//
//     public static void doCommand(String command) { new Executer(command, null); }
//                                                                 -- IJ.java:287-289
//     ...
//     new Executer(cmd, imp);                              -- ImageJ.java:383, in
//                                                             actionPerformed
//
// The same constructor, the same thread, the same `resetEscape`. A click differs from
// this call in two things and neither reaches the fork: the modifier keys
// `actionPerformed` presses down first (`:376-379`), and `imp`, which is non-null only
// for a click on the image canvas's popup menu (`:368-372`). So driving `doCommand` is
// not a stand-in for the click path; it **is** the click path, one argument short.
//
// THE FORK, AND WHY A SOURCE READING GETS IT WRONG
//
//     } else if (cmd.equals("open")) {                      -- Commands.java:23-27
//         if (Prefs.useJFileChooser && !IJ.macroRunning())
//             new Opener().openMultiple();
//         else
//             new Opener().open();
//
// and `Opener.open()` goes on to `new OpenDialog("Open", "")`, which forks *again*:
//
//         if (Prefs.useJFileChooser)                        -- OpenDialog.java:48-51
//             jOpen(title, getDefaultDirectory(), null);
//         else
//             open(title, getDefaultDirectory(), null);
//
// One flag, two forks, and on Windows ij1 **overrides the stored preference at
// startup**:
//
//     if (IJ.isWindows() && (size.height>108||IJ.javaVersion()>=10)) {
//         IJ.wait(10);                                     -- ImageJ.java:208-214
//         pack();
//         if (!Prefs.jFileChooserSettingChanged)
//             Prefs.useJFileChooser = true;
//     }
//
// Every conjunct of that holds on this desktop, so a reading concludes Swing. An
// earlier probe measured `false`. Both cannot be right about the same JVM, so this
// script records the *discriminators* rather than the conclusion:
//
//   * `ImageJ.embedded` (`:122`, private) is
//     `applet==null && (mode==EMBEDDED||mode==NO_SHOW)` (`:158`) -- the readable end of
//     the constructor's `mode` argument, which is a parameter and not a field.
//   * The override's enclosing block is `if (mode!=NO_SHOW)` (`:198-221`), and three of
//     its statements leave a trace that survives to now:
//       `setResizable(false)` (`:200`) -- the ONLY setResizable call in ImageJ.java, and
//           `java.awt.Frame` defaults to resizable TRUE, so `isResizable()` is false iff
//           the block ran;
//       `setIcon()` (`:199`), whose body is `setIconImage(img)` (`:293`) -- so a non-null
//           `getIconImage()` says the same thing a second way;
//       `setAlwaysOnTop(Prefs.alwaysOnTop)` (`:201`).
//
// So if the block ran and the flag is nevertheless false, the override fired and
// something *later* unset it -- and the install says who. A scan of all 545 jars for the
// identifier finds `net.imagej.legacy.OptionsSynchronizer` and
// `net.imagej.options.OptionsInputOutput` beside ij1's own five classes. This script
// records their declared methods from the **running** classpath, which turns that scan
// into a measurement of this install rather than a string match in a zip.
//
// AND THE FLAG IS READ TWICE, WITH A WAIT BETWEEN
//
// measuring.md's rule: sample a change with a control. If Fiji's options layer runs
// lazily rather than at startup, the flag would move under a probe that reads it once,
// and a single reading cannot tell a settled value from a value about to change. So the
// env pane carries `t0`, `t_after_wait` and `t_after_command` for the same field.
//
// BOTH ARMS ARE DRIVEN, WHICH IS WHAT PINS THE FORK
//
// Recording one arm says what happened; recording both says what the flag *does*. The
// second row sets `Prefs.useJFileChooser = true` in memory and runs the same command --
// the boundary rather than a sample, the same discipline `tools/dragdrop_rule.js` used
// on a comparison operator. It is safe because `Prefs.savePreferences()` has two call
// sites in the whole tree (`ImageJ.quit()` and `ij.plugin.ImageJ_Updater`) and this
// script exits through `Runtime.getRuntime().halt(0)`, which reaches neither. The
// ambient value is restored anyway.
//
// The second row also answers a question #61 scoped out "unless the measurement puts
// PyFiji on that arm": `openMultiple` is a **multi-select** chooser, and
// `JFileChooser.isMultiSelectionEnabled()` is readable off the live component, so the
// row says which of `openMultiple` and `jOpen` was reached and not merely that Swing was.
//
// WHAT THIS CANNOT REACH
//
// If the answer is a native `java.awt.FileDialog`, then on Windows the thing on screen
// is a Win32 shell common dialog: AWT owns a handle and nothing else. Java can report
// its `getSize()` and `getTitle()` and that is the end of what Java knows -- no
// component tree, no layout, and neither kind of Java reference pixel reaches it, exactly
// as `fiji-vs-imagej1.md` §3 records for the native menu bar. So this script writes a
// marker file while the dialog is up and waits for `tools/native_filedialog.py` to ask
// Windows (measuring.md technique 4) before cancelling.
//
// The marker carries the **pid only**. `RuntimeMXBean.getName()` is `"pid@hostname"` and
// the hostname is a redaction leak that arrives looking like a diagnostic.
//
// HOW A NATIVE FILE DIALOG IS CANCELLED
//
// It has no reachable button, so `setVisible(false)` then `dispose()` -- which makes
// `fd.getFile()` null, and every ij1 caller reads null as a cancel (`OpenDialog.java:182`
// -> `Macro.abort()`). measuring.md carries the recipe; `command_effects.js` is the prior
// art. A Swing chooser is cancelled through `cancelSelection()` on the EDT, which fires
// the real listener, because `dispose()` alone leaves the caller believing it was OK'd.
//
// PREFERENCES, AND THE ONE VALUE THAT IS NOT WRITTEN DOWN
//
// `OpenDialog.getDefaultDirectory()` and `Prefs.get("dir.image")` are this machine's own
// folders. They are recorded as a **shape** -- null, or a length and whether it ends in a
// separator -- and never as a string, for the reason `tools/redaction_sweep.py` exists.
// The fact under test is whether the dialog is handed a directory at all, and a length
// settles that.

var FileOutputStream = Java.type('java.io.FileOutputStream');
var OutputStreamWriter = Java.type('java.io.OutputStreamWriter');
var Thread = Java.type('java.lang.Thread');
var File = Java.type('java.io.File');
var EventQueue = Java.type('java.awt.EventQueue');
var AwtWindow = Java.type('java.awt.Window');
var Dialog = Java.type('java.awt.Dialog');
var FileDialog = Java.type('java.awt.FileDialog');
var Container = Java.type('java.awt.Container');
var JFileChooser = Java.type('javax.swing.JFileChooser');
var Runtime = Java.type('java.lang.Runtime');
var ManagementFactory = Java.type('java.lang.management.ManagementFactory');

var IJ = Java.type('ij.IJ');
var Prefs = Java.type('ij.Prefs');
var Menus = Java.type('ij.Menus');
var OpenDialog = Java.type('ij.io.OpenDialog');

var REPO = 'F:/PyFiji';
var OUT = REPO + '/docs/wayfinder/';
var MARKERS = REPO + '/build/open-dialog/';

// ------------------------------------------------------------------ output
// UTF-8 explicitly (a FileWriter writes the platform charset, windows-1252 here) and
// flush per row, so a throw leaves a partial dump rather than the 0 bytes a
// close()-only flush once produced.
function writer(name) {
    var w = new OutputStreamWriter(new FileOutputStream(OUT + name), 'UTF-8');
    return {
        row: function () {
            var parts = [];
            for (var i = 0; i < arguments.length; i++) parts.push(String(arguments[i]));
            w.write(parts.join('\t') + '\n');
            w.flush();
        },
        close: function () { try { w.close(); } catch (e) {} }
    };
}

var log = new OutputStreamWriter(new FileOutputStream(MARKERS + 'run.log'), 'UTF-8');
function say(s) {
    try { log.write(String(s) + '\n'); log.flush(); } catch (e) {}
    try { IJ.log(String(s)); } catch (e) {}
}

// Every read is guarded: one bad accessor must cost its own cell and not the launch.
function safe(fn) {
    try {
        var v = fn();
        return v === null ? 'null' : String(v);
    } catch (e) {
        return 'THREW:' + e;
    }
}

// A path is never written down; its shape is. `sep` is whether it ends in the platform
// separator, which is the one property of the string any caller cares about.
function shape(fn) {
    try {
        var v = fn();
        if (v === null) return 'null';
        var s = String(v);
        var last = s.length === 0 ? '' : s.charAt(s.length - 1);
        return 'set:len=' + s.length + ',sep=' + (last === '\\' || last === '/');
    } catch (e) {
        return 'THREW:' + e;
    }
}

function field(clsName, name, instance) {
    try {
        var f = Java.type(clsName).class.getDeclaredField(name);
        f.setAccessible(true);
        var v = f.get(instance);
        return v === null ? 'null' : String(v);
    } catch (e) {
        return 'THREW:' + e;
    }
}

function methodNames(clsName, filter) {
    try {
        var ms = java.lang.Class.forName(clsName).getDeclaredMethods();
        var names = [];
        for (var i = 0; i < ms.length; i++) {
            var n = String(ms[i].getName());
            if (filter === null || n.toLowerCase().indexOf(filter) >= 0) names.push(n);
        }
        names.sort();
        return names.length === 0 ? 'none' : names.join(',');
    } catch (e) {
        return 'ABSENT:' + e;
    }
}

// Where a class was loaded from, by file name only -- a jar name is a public artefact,
// its directory is this machine's.
function origin(clsName) {
    try {
        var cs = java.lang.Class.forName(clsName).getProtectionDomain().getCodeSource();
        if (cs === null) return 'no code source';
        var loc = cs.getLocation();
        // ij1's own classes come back with a **null location** under Fiji's launcher,
        // which is why an unguarded `loc.toURI()` threw here on the first run. A null is
        // itself informative — the class was defined from bytes rather than from a file
        // URL — so it is reported and not swallowed.
        if (loc === null) return 'code source with a null location';
        return String(new File(loc.toURI()).getName());
    } catch (e) {
        return 'THREW:' + e;
    }
}

// ------------------------------------------------------------------ quit guard
// A close on the ImageJ window reaches `ImageJ.quit()` -> `Prefs.savePreferences()`
// (`:665-669`, `:864`), which rewrites the file every measurement in this repo is
// verified against. `halt(0)` governs the exit this script takes and not that one, so
// ij1's own listener comes off and a logging one goes on in its place.
function guardAgainstQuit() {
    var ij = IJ.getInstance();
    if (ij === null) return 'no ImageJ instance';
    var removed = 0;
    var ls = ij.getWindowListeners();
    for (var i = 0; i < ls.length; i++) {
        if (ls[i] === ij) { ij.removeWindowListener(ls[i]); removed++; }
    }
    ij.addWindowListener(new (Java.type('java.awt.event.WindowAdapter'))({
        windowClosing: function (e) { say('QUIT ATTEMPT REFUSED on the ImageJ window'); }
    }));
    return removed + ' ij1 listener(s) removed';
}

// ------------------------------------------------------------------ windows
function snapshot() {
    var seen = {};
    try {
        var ws = AwtWindow.getWindows();
        for (var i = 0; i < ws.length; i++) seen[String(ws[i].hashCode())] = true;
    } catch (e) {}
    return seen;
}

function newShowingWindow(before) {
    var ws = AwtWindow.getWindows();
    for (var i = 0; i < ws.length; i++) {
        var w = ws[i];
        if (before[String(w.hashCode())]) continue;
        var showing = false;
        try { showing = w.isShowing(); } catch (e) {}
        if (showing) return w;
    }
    return null;
}

function findChooser(c) {
    var kids;
    try { kids = c.getComponents(); } catch (e) { return null; }
    for (var i = 0; i < kids.length; i++) {
        var k = kids[i];
        if (k instanceof JFileChooser) return k;
        if (k instanceof Container) {
            var found = findChooser(k);
            if (found !== null) return found;
        }
    }
    return null;
}

// ------------------------------------------------------------------ env pane
var env = writer('open-dialog-env.tsv');
env.row('key', 'value');

env.row('WHAT THIS MEASURES',
        'which arm of OpenDialog.java:48-51 File > Open... reaches, driven through ' +
        'IJ.doCommand -- the same Executer(cmd, imp) constructor ImageJ.actionPerformed ' +
        'uses (IJ.java:287-289, ImageJ.java:383)');
env.row('WHAT AGREED WITH THIS TABLE',
        'nothing independent yet for the flag itself -- one JVM, read three times with a ' +
        'wait between. What corroborates the ARM is the win32 pane: Windows names the ' +
        'window class of the thing on screen, and #32770 (a shell common dialog) and ' +
        'SunAwtDialog (Swing) are different answers from a different authority');
env.row('ij.jar', origin('ij.Prefs'));
env.row('ij.getFullVersion', safe(function () { return IJ.getFullVersion(); }));
env.row('java.version', safe(function () { return java.lang.System.getProperty('java.version'); }));
env.row('pid', String(ManagementFactory.getRuntimeMXBean().getName()).split('@')[0]);

say('env: opened');
// Once. An earlier version called it bare and then again inside `env.row`, so the row
// recorded the *second* call finding nothing left to remove — a cell that read
// "0 listeners removed" while the guard was in fact installed.
env.row('quit guard', guardAgainstQuit());

// --- the STORED bit, which is where the value comes from before any override.
// `options` is a local inside `loadOptions` (`Prefs.java:554`), so the readable end is
// the `Properties` object it was parsed out of — package-private static, reachable by
// reflection (measuring.md). If bit 5 is clear, `Prefs.load` leaves the flag false and
// the override at `:214` is the only thing that could make it true.
function storedOption(key) {
    var f = Java.type('ij.Prefs').class.getDeclaredField('ijPrefs');
    f.setAccessible(true);
    return f.get(null).getProperty(key);
}
env.row('IJ_Prefs.txt prefs.options',
        safe(function () { return storedOption('prefs.options'); }));
env.row('IJ_Prefs.txt prefs.options2',
        safe(function () { return storedOption('prefs.options2'); }));
env.row('JFILE_CHOOSER (1<<5) in the stored options',
        safe(function () {
            var v = storedOption('prefs.options');
            return v === null ? 'key absent' : ((parseInt(String(v), 10) & 32) !== 0);
        }));

// --- is the class being cited the class that ran? ij1-patcher rewrites ij1's bytecode
// at load time (`net.imagej.patcher.LegacyExtensions` is in the classpath and references
// `setIconImage`), so "ImageJ.java:198-221" is a claim about the jar and not necessarily
// about this JVM. Recorded as data: the loader, and a method count Python can compare
// against the jar's own class file.
env.row('ij.ImageJ classloader',
        safe(function () { return Java.type('ij.ImageJ').class.getClassLoader(); }));
// Compared against the jar's own `methods_count` by
// `native_filedialog.py --check`. The class file counts constructors and `<clinit>`;
// `getDeclaredMethods` counts neither, so the jar's 54 and this 49 agree once
// `ImageJ`'s four constructors and its static initialiser are accounted for. That
// settles the method *set* and nothing about a body: ij1-patcher inserts hook calls
// inside methods, which no count can see. Recorded so the claim has a size.
env.row('ij.ImageJ getDeclaredMethods().length',
        safe(function () { return Java.type('ij.ImageJ').class.getDeclaredMethods().length; }));
env.row('ij.ImageJ declared constructor count',
        safe(function () { return Java.type('ij.ImageJ').class.getDeclaredConstructors().length; }));
env.row('net.imagej.patcher.LegacyInjector present',
        methodNames('net.imagej.patcher.LegacyInjector', 'inject'));

// --- the two similarly-named flags, and the third that gates the override
env.row('Prefs.useJFileChooser@t0', safe(function () { return Prefs.useJFileChooser; }));
env.row('Prefs.useFileChooser@t0', safe(function () { return Prefs.useFileChooser; }));
env.row('Prefs.jFileChooserSettingChanged',
        safe(function () { return Prefs.jFileChooserSettingChanged; }));

// The wait, and the second reading. Three seconds is longer than the 10 ms
// `ImageJ.java:210` waits and long enough for anything Fiji posted to the event queue
// during startup to have run.
IJ.wait(3000);
env.row('Prefs.useJFileChooser@t_after_3s_wait',
        safe(function () { return Prefs.useJFileChooser; }));

// --- every conjunct of ImageJ.java:208-214
var ij = IJ.getInstance();
env.row('IJ.getInstance()', ij === null ? 'null' : String(ij.getClass().getName()));
env.row('IJ.isWindows()', safe(function () { return IJ.isWindows(); }));
env.row('IJ.javaVersion()', safe(function () { return IJ.javaVersion(); }));
env.row('frame.getSize()', safe(function () { return ij.getSize(); }));
env.row('frame.height>108',
        safe(function () { return ij.getSize().height > 108; }));
env.row('override would fire (all conjuncts)',
        safe(function () {
            return IJ.isWindows() && (ij.getSize().height > 108 || IJ.javaVersion() >= 10) &&
                   !Prefs.jFileChooserSettingChanged;
        }));

// --- did the override's ENCLOSING block run? the three traces it leaves
env.row('ImageJ.embedded (private, :122)', field('ij.ImageJ', 'embedded', ij));
env.row('frame.isResizable() -- false iff :200 ran',
        safe(function () { return ij.isResizable(); }));
env.row('frame.getIconImage()!=null -- iff :199 ran',
        safe(function () { return ij.getIconImage() !== null; }));
env.row('frame.isAlwaysOnTop() -- :201 sets it from Prefs.alwaysOnTop',
        safe(function () { return ij.isAlwaysOnTop(); }));
env.row('Prefs.alwaysOnTop', safe(function () { return Prefs.alwaysOnTop; }));
env.row('frame.isVisible()', safe(function () { return ij.isVisible(); }));
env.row('frame.isShowing()', safe(function () { return ij.isShowing(); }));
// Named in the order they are read, because the first version of this row labelled the
// values NO_SHOW/EMBEDDED/STANDALONE and printed them the other way round — a committed
// cell that invites a reader to conclude NO_SHOW is 0.
env.row('ImageJ.STANDALONE, EMBEDDED, NO_SHOW',
        safe(function () {
            var C = Java.type('ij.ImageJ');
            return 'STANDALONE=' + C.STANDALONE + ', EMBEDDED=' + C.EMBEDDED +
                   ', NO_SHOW=' + C.NO_SHOW;
        }));

// --- who else in this install can write the flag
env.row('net.imagej.legacy.OptionsSynchronizer',
        methodNames('net.imagej.legacy.OptionsSynchronizer', null));
env.row('net.imagej.options.OptionsInputOutput#*JFileChooser*',
        methodNames('net.imagej.options.OptionsInputOutput', 'jfilechooser'));
env.row('OptionsSynchronizer origin', origin('net.imagej.legacy.OptionsSynchronizer'));

// --- what Fiji's own command table says this row is
env.row('Menus.getCommands().get("Open...")',
        safe(function () { return Menus.getCommands().get('Open...'); }));
env.row('Menus.getCommands().get("Open Next")',
        safe(function () { return Menus.getCommands().get('Open Next'); }));
env.row('Menus.getShortcuts().get("O")',
        safe(function () { return Menus.getShortcuts().get(new java.lang.Integer(79)); }));

// --- the directory the dialog is handed, as a shape and never as a string
env.row('OpenDialog.getDefaultDirectory() shape',
        shape(function () { return OpenDialog.getDefaultDirectory(); }));
env.row('Prefs.getDefaultDirectory() shape',
        shape(function () { return Prefs.getDefaultDirectory(); }));
env.row('OpenDialog.getLastDirectory() shape',
        shape(function () { return OpenDialog.getLastDirectory(); }));
env.row('Prefs.commandLineMacro()', safe(function () { return Prefs.commandLineMacro(); }));
env.row('IJ.macroRunning() at script scope', safe(function () { return IJ.macroRunning(); }));

say('env: state recorded, useJFileChooser=' + Prefs.useJFileChooser);

// ------------------------------------------------------------------ arm pane
var arm = writer('open-dialog-arm.tsv');
arm.row('case', 'useJFileChooser', 'macroRunning', 'appeared_ms', 'window_class',
        'is_FileDialog', 'title', 'modal', 'size', 'chooser', 'multi_select',
        'chooser_dir_shape', 'cancelled', 'gone_after_ms', 'log_after');

var ambient = Prefs.useJFileChooser;

function marker(name) { return new File(MARKERS + name); }

function driveOneCase(caseName, flag) {
    say('--- case ' + caseName + ': setting useJFileChooser=' + flag);
    Prefs.useJFileChooser = flag;
    try { IJ.log('\\Clear'); } catch (e) {}

    var before = snapshot();
    var t0 = java.lang.System.currentTimeMillis();
    IJ.doCommand('Open...');                       // the click path, IJ.java:287-289

    // Poll for the new window. A shell common dialog can take seconds the first time.
    var w = null;
    var appeared = -1;
    while (java.lang.System.currentTimeMillis() - t0 < 25000) {
        w = newShowingWindow(before);
        if (w !== null) { appeared = java.lang.System.currentTimeMillis() - t0; break; }
        Thread.sleep(100);
    }
    if (w === null) {
        arm.row(caseName, flag, safe(function () { return IJ.macroRunning(); }),
                'TIMEOUT', 'none', '-', '-', '-', '-', '-', '-', '-', '-', '-',
                safe(function () { return String(IJ.getLog()).replace(/[\r\n]+/g, ' | '); }));
        say('case ' + caseName + ': no window in 25 s');
        return;
    }

    // Measure BEFORE cancelling, and let nothing that can throw sit between the two:
    // measuring.md's rule, learned by leaving five modal dialogs open with nothing to
    // close them. Every read below is inside `safe`.
    var isFd = w instanceof FileDialog;
    var cls = String(w.getClass().getName());
    var title = safe(function () { return w.getTitle(); });
    var modal = safe(function () { return (w instanceof Dialog) ? w.isModal() : 'not-a-Dialog'; });
    var size = safe(function () { return w.getSize(); });
    var chooser = isFd ? null : findChooser(w);
    var chooserSaid = chooser === null ? 'none' : 'JFileChooser';
    var multi = chooser === null ? '-'
        : safe(function () { return chooser.isMultiSelectionEnabled(); });
    var dirShape = chooser === null
        ? (isFd ? shape(function () { return w.getDirectory(); }) : '-')
        : shape(function () { return chooser.getCurrentDirectory(); });

    // Hand the window to Windows before taking it away. The marker names the class Java
    // thinks it is, so the two authorities can be compared row for row.
    try {
        var m = new OutputStreamWriter(
            new FileOutputStream(MARKERS + 'dialog-open.txt'), 'UTF-8');
        m.write('case\t' + caseName + '\n');
        m.write('pid\t' + String(ManagementFactory.getRuntimeMXBean().getName()).split('@')[0] + '\n');
        m.write('java_class\t' + cls + '\n');
        m.close();
    } catch (e) { say('marker write failed: ' + e); }

    var waited = 0;
    while (!marker('win32-done.txt').exists() && waited < 40000) {
        Thread.sleep(250);
        waited += 250;
    }
    say('case ' + caseName + ': win32 probe ' +
        (marker('win32-done.txt').exists() ? 'done after ' + waited + ' ms' : 'TIMED OUT'));
    try { marker('win32-done.txt')['delete'](); } catch (e) {}
    try { marker('dialog-open.txt')['delete'](); } catch (e) {}

    // Cancel. A native FileDialog has no reachable button; a Swing chooser must be
    // cancelled through its own listener, so the caller sees a cancel and not an OK.
    var cancelled;
    if (isFd) {
        try { w.setVisible(false); } catch (e) {}
        try { w.dispose(); } catch (e) {}
        cancelled = 'setVisible(false)+dispose -- FileDialog has no button';
    } else if (chooser !== null) {
        EventQueue.invokeLater(function () {
            try { chooser.cancelSelection(); } catch (e) {}
        });
        cancelled = 'JFileChooser.cancelSelection() on the EDT';
    } else {
        try { w.setVisible(false); } catch (e) {}
        try { w.dispose(); } catch (e) {}
        cancelled = 'setVisible(false)+dispose -- no chooser found';
    }

    var t1 = java.lang.System.currentTimeMillis();
    var gone = -1;
    while (java.lang.System.currentTimeMillis() - t1 < 15000) {
        var still = false;
        try { still = w.isShowing(); } catch (e) {}
        if (!still) { gone = java.lang.System.currentTimeMillis() - t1; break; }
        // A Swing chooser's cancel runs on the EDT, which is inside the modal dialog's
        // own nested pump; that pump dispatches invokeLater, so this is not a deadlock.
        Thread.sleep(100);
    }
    if (gone < 0) {
        try { w.setVisible(false); } catch (e) {}
        try { w.dispose(); } catch (e) {}
        cancelled = cancelled + ' (then forced: still showing after 15 s)';
    }
    Thread.sleep(500);

    arm.row(caseName, flag, safe(function () { return IJ.macroRunning(); }),
            appeared, cls, isFd, title, modal, size, chooserSaid, multi, dirShape,
            cancelled, gone,
            safe(function () { return String(IJ.getLog()).replace(/[\r\n]+/g, ' | '); }));
    say('case ' + caseName + ': ' + cls + ' after ' + appeared + ' ms, gone after ' + gone);
}

try {
    driveOneCase('ambient', ambient);
    env.row('Prefs.useJFileChooser@t_after_command',
            safe(function () { return Prefs.useJFileChooser; }));
    driveOneCase('forced-' + (!ambient), !ambient);
} catch (e) {
    say('SWEEP THREW: ' + e);
}

// Restored even though `halt(0)` means the file is never written: a value left flipped
// is a value the next reader of this JVM's state would have to know about.
Prefs.useJFileChooser = ambient;
env.row('Prefs.useJFileChooser restored to', String(Prefs.useJFileChooser));

env.close();
arm.close();
say('done');
try { log.close(); } catch (e) {}

// `Prefs.savePreferences()` has two call sites in the whole v1.54p tree and `halt(0)`
// reaches neither, which is what makes ~/.imagej/IJ_Prefs.txt safe across this launch.
Runtime.getRuntime().halt(0);
