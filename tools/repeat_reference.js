// What a click on `Process > Repeat Command` actually resolves to, in the team's own Fiji.
//
//     ImageJ-win64.exe -- --allow-multiple --run F:/PyFiji/tools/repeat_reference.js
//
// Written for PyFiji issue #113 -- the map's one silent row. The claim under test is a
// *source read* this repo has stated three times and, on this reading, stated wrongly:
// `tools/command_survey.py:113-116`, `ij1/executer.py`'s `else_branch` docstring and the
// ticket itself all say the row is answered by `Executer.runCommand`'s `repeatingCommand`
// rung (`Executer.java:176-181`), and therefore needs a macro interpreter. It is not.
// `Executer(String, ImagePlus)` -- the CLICK constructor -- tests the label FIRST:
//
//     if (cmd.startsWith("Repeat")) {          // :37-41
//         command = previousCommand;
//         IJ.setKeyUp(KeyEvent.VK_SHIFT);
//         repeatingCommand = true;
//     } else {
//         command = cmd;
//         if (!(cmd.equals("Undo")||cmd.equals("Close")))
//             previousCommand = cmd;           // :43-44
//     }
//
// so the click re-dispatches the PREVIOUS LABEL through the ordinary table, and the rung
// is reached only when that label is not a command at all -- which happens when the
// Script Editor's *Assign to Repeat Command* has put macro TEXT in the slot
// (`Editor.java:792`, the one caller of `setAsRepeatCommand`). Two different mechanisms
// behind one row, and only the second needs an interpreter.
//
// THE INSTRUMENT IS A LISTENER, NOT A CLICK WITH CONSEQUENCES
// ===========================================================
// `Executer.run` runs every registered `CommandListener` before it dispatches (`:57-62`),
// hands each the command it is ABOUT to run, and returns without running anything if one
// returns null (`:60`). So a listener reads the resolution of a click exactly, and
// cancels it -- no image opens, no dialog blocks, no `IJ.error` modal waits for an
// operator who is not there. `tools/roi_popup_reference.js` established the idiom; here
// it is the whole measurement rather than a witness beside one.
//
// Three things that makes possible and clicking does not:
//
//   * `IJ.run("Repeat Command")` can be measured. It reaches the OTHER constructor
//     (`IJ.java:325`, single-argument), which has no repeat branch, so it falls through
//     the ladder to `IJ.error("Unrecognized command: ...")` -- a modal dialog on a live
//     instance, i.e. a hung launch. Cancelled before it opens, the divergence between
//     the two doors is one row of a table.
//   * A label nothing can claim is a usable CONTROL. `previousCommand` is written in the
//     constructor, before any table lookup, so a probe string becomes the thing to be
//     repeated -- which pins the recording and gives every later case a value no Fiji
//     command could have produced.
//   * `IJ.setKeyUp(VK_SHIFT)` is separable from the click's own key handling. `run`'s own
//     `setKeyUp(ALL_KEYS)` is at `:70-72`, AFTER the dispatch, so a cancelled command
//     never reaches it and the only thing that can have cleared shift is the branch.
//
// The one thing it cannot see is a case that never reaches `run` at all -- and that is
// the point of case `A`: with nothing to repeat, `command` is null and `run` returns at
// `:55-56` BEFORE the listeners. A silent probe is the reading there, so the control
// exists to prove the probe was not merely broken.
//
// FIJI IS ALREADY LISTENING, AND IT IS THE ROW UNDER TEST
// ======================================================
// `fiji.util.Recent_Commands` -- the class behind `Plugins > Utilities > Repeat a Recent
// Command` -- installs its own `CommandListener` at startup and writes each label into
// the preferences (`tools/command_effects.js:123-127` measured this as `.recent.command*`
// noise). Ours is appended, so Fiji's runs first and every probe label lands in that
// list. In memory only: the exit is `Runtime.getRuntime().halt(0)`, which bypasses
// ij1's `quit()` and so `Prefs.savePreferences()`. Back `IJ_Prefs.txt` up and compare it
// anyway -- measuring.md's rule, and this run has a *known* preference writer in it
// rather than a suspected one.
//
// And that same class is why case `E` is the sharpest question here: `startsWith` is a
// PREFIX test, and `Repeat a Recent Command` starts with `Repeat`. If the prefix wins,
// Fiji's own Recent Commands dialog is unreachable from its own menu row, and PyFiji
// registering that row against `fiji.util.Recent_Commands` is wrong about what a click
// does.
//
// `expected` holds the source read and `verdict` says AS READ or DIVERGES, so a surprise
// is loud rather than a cell somebody has to compare by eye.

var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var Runtime = Java.type("java.lang.Runtime");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var StringWriter = Java.type("java.io.StringWriter");
var PrintWriter = Java.type("java.io.PrintWriter");
var CountDownLatch = Java.type("java.util.concurrent.CountDownLatch");
var TimeUnit = Java.type("java.util.concurrent.TimeUnit");
var Collections = Java.type("java.util.Collections");
var ArrayList = Java.type("java.util.ArrayList");
var ActionEvent = Java.type("java.awt.event.ActionEvent");
var KeyEvent = Java.type("java.awt.event.KeyEvent");
var MenuItem = Java.type("java.awt.MenuItem");
var Menu = Java.type("java.awt.Menu");

var IJ = Java.type("ij.IJ");
var Menus = Java.type("ij.Menus");
var Executer = Java.type("ij.Executer");
var CommandListener = Java.type("ij.CommandListener");
var WindowManager = Java.type("ij.WindowManager");

var OUT = "F:/PyFiji/build/repeat-reference";
//: **This probe runs under stock ij1 as well, for free, and that is worth a column.**
//: Nothing here opens an image or shows a window, so `jjs -cp <ij jar> repeat_reference.js`
//: measures the same twelve cases against the same jar with none of Fiji's patches or
//: plugins in the JVM -- measuring.md §1's stock comparison, which usually costs a second
//: install and here costs a second command line. Two of the readings differ **by
//: construction** and only two: Fiji supplies the `Repeat a Recent Command` row, and
//: Fiji's own `Recent_Commands` installs the `CommandListener` already in the chain. Every
//: resolution case must agree, and a disagreement in one of those is Fiji's doing.
var FIJI = false;
try { Java.type("fiji.util.Recent_Commands"); FIJI = true; } catch (e) { FIJI = false; }
var FLAVOUR = FIJI ? "fiji" : "ij1";
var WATCHDOG_MS = 240000;
//: Every case is a latch await, so the whole run is bounded twice over. 5 s is generous
//: for a dispatch that is cancelled before it does anything.
var LATCH_S = 5;

//: A label no Fiji command can claim, and no `.lut`, macro, recent path or example
//: either -- so when it comes back out of the repeat slot it can only have been put
//: there by the constructor. Spelled without a colon or a bracket because ij1's
//: `IJ.run` strips a trailing argument in parentheses (`IJ.java:130-137`).
var PROBE = "PyFiji 113 probe no such command";
//: What the Script Editor puts in the slot -- macro source, not a label. Never run: the
//: listener cancels it, which is also what keeps `print` out of the Log window.
var MACRO_TEXT = 'print("PyFiji 113");';

new File(OUT).mkdirs();

// ---------------------------------------------------------------- step log
var logw = new OutputStreamWriter(
    new FileOutputStream(OUT + "/repeat-log-" + FLAVOUR + ".txt"), "UTF-8");
var step = 0;
function say(msg) {
    step++;
    logw.write("[" + step + "] " + msg + "\n");
    logw.flush();          // a throw after this must not lose the line
    print("[" + step + "] " + msg);
}
function safe(e) { return String(e).replace(/[\t\r\n]+/g, " "); }
function trace(e) {
    var sw = new StringWriter();
    var pw = new PrintWriter(sw, true);
    pw.println("" + e);
    try { e.printStackTrace(pw); } catch (ignored) {}
    pw.flush();
    return String(sw).replace(/[\r\n]+/g, " | ");
}
function tsv(cells) {
    var out = [];
    for (var i = 0; i < cells.length; i++) {
        var c = cells[i];
        out.push(c === null ? "" : String(c).replace(/[\t\r\n]+/g, " "));
    }
    return out.join("\t");
}
function writeTsv(name, rows) {
    var w = new OutputStreamWriter(new FileOutputStream(OUT + "/" + name), "UTF-8");
    w.write(rows.join("\n") + "\n");
    w.close();
    say("wrote " + name + "  (" + (rows.length - 1) + " rows)");
}
function declared(cls, name) {
    var f = cls.class.getDeclaredField(name);
    f.setAccessible(true);
    return f;
}

var watchdog = new Thread(function () {
    Thread.sleep(WATCHDOG_MS);
    try {
        logw.write("WATCHDOG: overran " + WATCHDOG_MS + " ms at step " + step + "\n");
        logw.flush();
    } catch (e) {}
    Runtime.getRuntime().halt(3);
});
watchdog.setDaemon(true);
watchdog.start();

var rows = [tsv(["case", "door", "asked", "previous_before", "resolved", "previous_after",
                 "expected", "verdict", "note"])];
var envRows = [tsv(["what", "value", "expected", "verdict"])];

// ------------------------------------------------------------------ the probe
// Synchronized and Java-side: the listener is called on the Executer's own thread, so a
// plain JS array would be cross-thread mutable state and a plain variable would race the
// latch. The list also records a SECOND fire, which is how a case that dispatches twice
// would show up instead of hiding behind the first value.
var seen = Collections.synchronizedList(new ArrayList());
var latch = null;
var probe = new CommandListener(function (command) {
    try {
        seen.add(command === null ? "null" : String(command));
    } catch (e) {
        try { seen.add("THREW " + safe(e)); } catch (e2) {}
    }
    if (latch !== null) latch.countDown();
    return null;                       // cancel: nothing runs, no dialog opens
});

function armed() {
    seen.clear();
    latch = new CountDownLatch(1);
}
function resolution() {
    // A case whose command is null never reaches the listeners, so the timeout IS the
    // reading -- named rather than left as an empty cell, because "no fire" and "fired
    // with an empty string" are different answers and only one of them is case A's.
    var fired = latch.await(LATCH_S, TimeUnit.SECONDS);
    if (!fired) return "NO LISTENER FIRE";
    var got = String(seen.get(0));
    return seen.size() > 1 ? got + " (+" + (seen.size() - 1) + " MORE)" : got;
}
function previous() {
    var v = Executer.getCommand();
    return v === null ? "null" : String(v);
}
function record(name, door, asked, before, resolved, after, expected, note) {
    var verdict = String(resolved) === String(expected) ? "AS READ" : "DIVERGES";
    rows.push(tsv([name, door, asked, before, resolved, after, expected, verdict, note]));
    say(name + ": " + asked + " -> " + resolved + "  [" + verdict + "]");
}

// The click door: `IJ.doCommand` is `new Executer(command, null)` (`IJ.java:287-289`),
// the same constructor `ImageJ.actionPerformed` reaches at `:383`. Case `WITNESS` below
// drives the real `actionPerformed` to show the two agree, so every other case can use
// the cheaper door without the reading being about the door.
function clicked(name, asked, expected, note) {
    var before = previous();
    armed();
    IJ.doCommand(asked);
    var resolved = resolution();
    record(name, "IJ.doCommand", asked, before, resolved, previous(), expected, note);
    return resolved;
}
// The macro door. Synchronous, and a different constructor.
function ran(name, asked, expected, note) {
    var before = previous();
    armed();
    var threw = null;
    try { IJ.run(asked); } catch (e) { threw = safe(e); }
    var resolved = resolution();
    record(name, "IJ.run", asked, before, resolved, previous(), expected,
           threw === null ? note : note + " -- THREW " + threw);
    return resolved;
}
function env(what, value, expected) {
    var v = value === null ? "null" : String(value).replace(/[\t\r\n]+/g, " ");
    var verdict = expected === null ? "" : (v === String(expected) ? "AS READ" : "DIVERGES");
    envRows.push(tsv([what, v, expected === null ? "" : expected, verdict]));
    say("env " + what + " = " + v + (verdict === "" ? "" : "  [" + verdict + "]"));
}

try {
    Executer.addCommandListener(probe);
    say("listener installed");

    // ------------------------------------------------------- what the tree says
    // The premise, off the running instance rather than off the committed inventory:
    // one row with no table entry, one row whose entry names Fiji's own class, and the
    // shortcut this map put out of scope but which a label-driven probe must not trip.
    var table = Menus.getCommands();
    env("Menus.getCommands().get(\"Repeat Command\")", table.get("Repeat Command"), "null");
    // One of the two readings that differ by flavour: the row is Fiji's, from
    // `Fiji_Plugins-3.1.3.jar`'s own `plugins.config`, so stock ij1 has no entry for it
    // and case `E` there is a prefix test against a label with no row behind it.
    env("Menus.getCommands().get(\"Repeat a Recent Command\")",
        table.get("Repeat a Recent Command"),
        FIJI ? "fiji.util.Recent_Commands" : "null");
    env("Menus.getShortcuts().get(82)  // R", Menus.getShortcuts().get(new java.lang.Integer(82)),
        "Repeat Command");
    // How many listeners were already in the chain before ours. Non-zero is expected and
    // is Fiji's Recent Commands; a zero here would mean the `.recent.command*` prefs
    // noise `command_effects.js` measured had some other cause.
    try {
        env("listeners before ours",
            declared(Executer, "listeners").get(null).size() - 1, FIJI ? "1" : "0");
    } catch (e) { env("listeners before ours", "THREW " + safe(e), null); }

    // The natural startup value, before anything here touches it. Recorded because case
    // A needs an empty slot and this says whether a fresh Fiji already has one -- and if
    // it does not, that a launch cannot answer case A without being asked to.
    env("Executer.getCommand() at startup", previous(), null);

    // ------------------------------------------------------------ A: nothing to repeat
    // The slot is emptied by reflection rather than by hoping. `previousCommand` is a
    // private static (`:19`) with no setter to null -- `setAsRepeatCommand` cannot clear
    // it -- so this is the only way to put the instance in the state a session has before
    // its first click, which is the state the ticket asks about.
    declared(Executer, "previousCommand").set(null, null);
    env("Executer.getCommand() after clearing", previous(), "null");
    clicked("A_fresh", "Repeat Command", "NO LISTENER FIRE",
            "command==null, so run() returns at :55-56 before the listeners -- ij1 does " +
            "nothing at all, and the row is silent in Fiji too on a fresh session");

    // ------------------------------------------------------------ B: the control
    // Proves the instrument: a label nothing can claim fires the listener with itself,
    // and is cancelled before `IJ.error` can open a modal. Also proves the recording,
    // because the constructor writes `previousCommand` before any table lookup.
    clicked("B_control", PROBE, PROBE,
            "an unknown label: the listener fires with it, and the constructor has " +
            "already made it the thing to repeat");
    env("Executer.getCommand() after the control", previous(), PROBE);

    // ------------------------------------------------------------ C, D: the repeat
    clicked("C_repeat", "Repeat Command", PROBE,
            "command = previousCommand (:38), so the click re-dispatches the previous " +
            "LABEL through the ordinary table -- no interpreter anywhere in it");
    env("Executer.getCommand() after repeating", previous(), PROBE);
    clicked("D_repeat_again", "Repeat Command", PROBE,
            "the if-branch never writes previousCommand, so repeating is idempotent");

    // ------------------------------------------------------------ E: the prefix
    // The sharpest case. `startsWith("Repeat")` is a prefix test and this is the only
    // other row in the tree that starts with it.
    clicked("E_recent_prefix", "Repeat a Recent Command", PROBE,
            "the prefix test wins, so Fiji's own Recent Commands dialog is unreachable " +
            "from its own menu row and the table entry is never looked up");
    clicked("F_prefix_bare", "Repeat", PROBE,
            "not a row at all: the test is a prefix, not a label match");
    clicked("G_prefix_case", "repeat command", "repeat command",
            "startsWith is case-sensitive, so this is an ordinary unknown label");

    // ------------------------------------------------------- H, I: the two exclusions
    // The slot is put back to the control string first, because `G` is itself a recording
    // case: `repeat command` misses the prefix test, takes the else-branch, and becomes
    // the thing to repeat -- even though it is not a command and would have ended in
    // `IJ.error`. That is a finding rather than a nuisance (the slot records the LABEL
    // CLICKED, not the command run), and the first draft of this probe read it as two
    // failed exclusions because the expectations still named the control.
    declared(Executer, "previousCommand").set(null, PROBE);
    clicked("H_undo", "Undo", "Undo",
            "the else-branch runs but :43 excludes Undo, so the slot does not move");
    env("Executer.getCommand() after Undo", previous(), PROBE);
    clicked("I_close", "Close", "Close", "the second name :43 excludes");
    env("Executer.getCommand() after Close", previous(), PROBE);

    // ------------------------------------------------------------ J, K: the other door
    // `IJ.run` reaches `new Executer(command)` (`IJ.java:325`), the single-argument
    // constructor -- no repeat branch and no recording. So the same label means two
    // different things depending on which door asked, and a macro cannot repeat.
    ran("J_run_repeat", "Repeat Command", "Repeat Command",
        "no repeat branch on this door: this falls to the ladder and would have opened " +
        "IJ.error(\"Unrecognized command\") if the listener had not cancelled it");
    env("Executer.getCommand() after IJ.run(Repeat Command)", previous(), PROBE);
    ran("K_run_plain", "Colors...", "Colors...",
        "a real command through the macro door: previousCommand does not move, so the " +
        "slot is a record of CLICKS and not of commands");
    env("Executer.getCommand() after IJ.run(Colors...)", previous(), PROBE);

    // ------------------------------------------------------------ L: the editor's slot
    // `Editor.setAsRepeatCommand(text)` (`Editor.java:792`) is the one caller, and macro
    // TEXT is what it stores -- which is the case, and the only case, where the ladder's
    // `repeatingCommand -> IJ.runMacro(previousCommand)` rung at :176-181 is reached.
    Executer.setAsRepeatCommand(MACRO_TEXT);
    env("Executer.getCommand() after setAsRepeatCommand", previous(), MACRO_TEXT);
    clicked("L_macro_text", "Repeat Command", MACRO_TEXT,
            "the slot holds macro source, so the table lookup and all four ladder rungs " +
            "miss and :177 runs it as a macro -- THIS is the case that needs an " +
            "interpreter, and it needs the Script Editor to have set it up");

    // ------------------------------------------------------------- the shift reading
    // `IJ.setKeyUp(VK_SHIFT)` at `:39` is the branch's third statement and it is there
    // because a shift-click on a macro row OPENS the macro instead of running it
    // (`runCommand`, `:148-149`) -- a repeat must not inherit that. Separable only
    // because the listener cancels before `run`'s own `setKeyUp(ALL_KEYS)` at `:70-72`.
    declared(Executer, "previousCommand").set(null, PROBE);
    IJ.setKeyDown(KeyEvent.VK_SHIFT);
    env("IJ.shiftKeyDown() with shift set", IJ.shiftKeyDown(), "true");
    armed();
    IJ.doCommand("Undo");
    resolution();
    env("IJ.shiftKeyDown() after a NON-repeat click", IJ.shiftKeyDown(), "true");
    armed();
    IJ.doCommand("Repeat Command");
    resolution();
    env("IJ.shiftKeyDown() after a repeat click", IJ.shiftKeyDown(), "false");
    IJ.setKeyUp(IJ.ALL_KEYS);

    // -------------------------------------------------------------- the door witness
    // Every case above used `IJ.doCommand`. This drives `ImageJ.actionPerformed` with a
    // real `ActionEvent` on a real `MenuItem` -- the path a mouse takes (`:383`) -- so
    // the cheap door is shown to be the same constructor rather than assumed to be.
    declared(Executer, "previousCommand").set(null, PROBE);
    var ij = IJ.getInstance();
    if (ij === null) {
        record("M_witness", "actionPerformed", "Repeat Command", PROBE,
               "NO IJ INSTANCE", previous(), "NO IJ INSTANCE",
               "headless: there is no ImageJ instance to dispatch through, so the click " +
               "path is unmeasurable here and the Fiji pass is the one that has it");
    } else {
        // Parented into a throwaway `Menu`, not left detached. `actionPerformed` compares
        // `item.getParent()` against `Menus.getOpenRecentMenu()` first (`:366`), and a
        // detached item's parent is null -- so if that menu were ever null the comparison
        // would pass and the probe would hand "Repeat Command" to `RecentOpener` as a
        // FILENAME. A parent that is neither menu costs one line and removes the arm.
        var item = new MenuItem("Repeat Command");
        new Menu("PyFiji 113 probe").add(item);
        armed();
        ij.actionPerformed(new ActionEvent(item, ActionEvent.ACTION_PERFORMED,
                                           "Repeat Command"));
        var got = resolution();
        record("M_witness", "actionPerformed", "Repeat Command", PROBE, got, previous(),
               PROBE, "the real click path, ImageJ.java:383 -- same constructor as " +
               "IJ.doCommand, so every case above measures the click");
    }

    env("images open at exit", WindowManager.getImageCount(), "0");
    writeTsv("repeat-command-" + FLAVOUR + ".tsv", rows);
    writeTsv("repeat-command-env-" + FLAVOUR + ".tsv", envRows);
    say("done");

} catch (e) {
    say("FAILED: " + trace(e));
    // A partial dump that names what failed beats a launch that wrote nothing --
    // measuring.md's rule, learned from a five-minute run that produced 0 bytes.
    try { writeTsv("repeat-command-" + FLAVOUR + ".tsv", rows); } catch (e2) {}
    try { writeTsv("repeat-command-env-" + FLAVOUR + ".tsv", envRows); } catch (e3) {}
}

try { Executer.removeCommandListener(probe); } catch (e) {}
logw.close();
Runtime.getRuntime().halt(0);
