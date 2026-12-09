"""TRANSCRIPTION — ij/plugin/frame/Editor.java, the third class behind one mechanism name.

`a non-image top-level window` is `command_survey`'s largest mechanism entry and
[#406](https://github.com/aseeber/PyFiji/issues/406) derived what it actually covers: **one
vocabulary name over seven window classes**. #406 built `ij.plugin.frame.PlugInFrame`,
[#483](https://github.com/aseeber/PyFiji/issues/483) built `ij.text.TextWindow`, and
[#495](https://github.com/aseeber/PyFiji/issues/495) builds the third and **largest** group,
`ij.plugin.frame.Editor` — ten labels of the entry's thirty-one.

This module is the *statics, arithmetic and entry point* half, the shape
`ij1/text_window.py` has; `ui/editor.py` is the window and the text area. The split is
ADR 0009's and ADR 0002's: `ij1/` names no toolkit, so a class that is a `Frame` in ij1 is
two files here and the seam is `show_listener` below.

WHAT THE COMMITTED CELLS ACTUALLY OBSERVE, WHICH IS THE TITLE AND NOTHING ELSE
==============================================================================
`docs/wayfinder/command-effects.tsv` records six rows of this class on both ADR 0014
specimens and every one of the six is one `wins=` term:

    JavaScript       wins=Results|Script.js            57 / 54 ms
    Plugin           wins=Results|My_Plugin.java       64 / 56 ms
    Plugin Filter    wins=Results|Filter_Plugin.java   60 / 56 ms
    Plugin Frame     wins=Results|Plugin_Frame.java    59 / 49 ms
    Plugin Tool      wins=Results|Prototype_Tool.java  57 / 54 ms
    Text Window...   wins=Results|Untitled             45 / 40 ms

`wins` is `WindowManager.getNonImageTitles()` joined by `|`, so what the reference graded is
**a registered window answering to a name**. Not its text, not its menus, not its font. That
is why this ticket builds the window, the title and the registration to the letter and files
the interpreter, the compiler, the debugger and the clipboard as named absences below: an
arm no cell reaches is a claim no reference can grade, and ADR 0018 §1 says such an arm says
which arm it is rather than pretending.

THE TITLE IS `getTitle()` AND NOT `PlugInFrame.title`, AND THIS IS THE FIRST CLASS THAT CARES
==============================================================================================
`ui/plug_in_frame.PlugInFrame.get_title` returns the `:15` field, and its docstring says why
and then says *"No subclass here renames."* — **this one does.** `setWindowTitle` (`:279-282`)
is `Menus.updateWindowMenuItem(getTitle(), title)` followed by `setTitle(title)`, and in AWT
`setTitle` moves the peer's title where `PlugInFrame.title` is a plain field nothing rewrites.
So after `create("Script.js", …)` ij1's `getTitle()` is `Script.js` and its `this.title` is
still `Editor`, the string `:134`'s `super("Editor")` passed up.

`ui/editor.Editor.get_title` therefore overrides the base class and returns Qt's window title,
and the field is left at `Editor` exactly as ij1 leaves it. Every one of the six cells above
depends on that: reading the field would have put `Results|Editor` in `wins` six times and the
row would have looked landed.

THE FOUR TEMPLATES ARE SHIPPED, AND THE DECISION CHANGED BECAUSE THE WINDOW ARRIVED
====================================================================================
`new_plugin._template` used to return `None` for every name, with a paragraph pricing the
alternative and closing *"Not taken here because it moves no row's outcome; the row would
still refuse."* That was true and it stopped being true on this commit: `NewPlugin.java:99`
is `if (text!=null) ed.create(name, text)`, so a null template skips the constructor's own
`create` and **no window opens at all**. With the window built, the resource is the whole of
the difference between four rows running and four rows doing nothing observable.

So `My_Plugin.src`, `Filter_Plugin.src`, `Plugin_Frame.src` and `Prototype_Tool.src` are
shipped beside `IJ_Props.txt` and `dicom_dictionary.txt`, byte for byte out of
`build/ij1src/ImageJ-1.54p/macros/`, and `template` below is `Tools.openFromIJJarAsString`'s
answer for the four names any row of `NewPlugin` can ask for. `Circle_Tool.txt` is **not**
shipped: `Macro Tool` is one of the three rows ij1-patcher diverts to Fiji's Script Editor
(`new_plugin.py`'s table), so its resource is below a window this port does not owe.

`ij.jar` holds fifty-odd files under `/macros/`; four are shipped and the rest are not,
because four is what the menu can ask for. `MACRO_RESOURCES` is that set and `template`
returns ij1's own not-found value — `None` — for everything else, which is what
`openFromIJJar:426`'s `if (is==null) return null` does for a name the jar lacks.

WHAT IS NOT HERE, AND EVERY ITEM IS BELOW A STATEMENT NO COMMITTED CELL REACHES
===============================================================================
The block `tools/silent_arms.py` counts as this class's exposure. `NOT_TRANSCRIBED` below is
the machine-readable half; this is the reading.

* ~~**`ij.macro.Interpreter`'s Debugger interface** (`debug:1706-1776`)~~ — wired via
  `ij1/debugger.MacroDebugger` and `Editor.run_macro_text(debug=True)` / `do_include`.
  `runMacro:1139-1217`, `runMacro(boolean):483-520`, `evaluateMacro:551-556`, and
  `evaluateLine:633-652` are built.
* **`ij.plugin.JavaScriptEvaluator`** (`evaluateJavaScript:558-591`) and the BeanShell arm
  behind `evaluateScript:592-625`, which end in `Macro_Runner.downloadJar` — a network
  fetch of a jar, which is `Update ImageJ...`' shape and ADR 0018's named absence rather
  than a gap. The Python (`.py`) arm of `evaluateScript:592-625` runs in-process via
  `Macro_Runner.run_python`.
* **`ij.plugin.MacroInstaller`** (`installMacros:366-388`) is built on `ui/editor.py`.
* **the compiler** (`compileAndRun:471-522`), which is `ij1/compiler.py`'s `javac` sentence
  and below no row of this install.
* **printing** (`print:654-738`) and **text clipboard** (`copy:757-767`, `cut:769-777`,
  `paste:795-811`, `copyToInfo:827-841`) are built on `ui/editor.py` (`detabLine` here,
  clipboard text via `ij1/clipboard.py`, printing via `QPrinter`/`QPainter`).
* ~~**`ij.macro.FunctionFinder`** (`showMacroFunctions:996-1060`)~~ — built via
  `ij1/function_finder.FunctionFinder` and `ui/editor.Editor.show_macro_functions`.
* **`Menus.getExamplesMenu(this)`** (`:258`), the fifth menu of the bar. `ij1/menus.py` builds
  the *application's* Examples submenu and this is a second copy of it hung on every editor;
  `MENU_CENSUS` below records it as one entry rather than expanding it, which is
  `ui/text_window.MENU_CENSUS`' rule.
* **`save`/`saveAs`/`revert`** (`:442-470`, `:1315-1344`, `:1345-1360`), the file half. It is
  `ij.plugin.TextWriter`'s second gate (`text_writer.py`) and it is the reason `Text...`
  stays in the queue after this ticket: `TextWriter.saveText:22` wants an `Editor` **and**
  `Editor.saveAs`, and only the first arrives here.

THE PREFERENCES ARE READ AS THEIR DEFAULTS, AND THAT IS `text_window.remembered_geometry`'S RULE
================================================================================================
Six keys — `editor.font.size`, `editor.font.mono`, `editor.case-sensitive`, `editor.dir`,
`editor.spaces`, `editor.tab-inc` — are static initialisers (`:79`, `:95`, `:98`, `:114-115`)
and none of them is in `prefs.REGISTRY`. `docs/wayfinder/ij-prefs-fixture.txt` has no
`editor.` line at all, so on the install every reference in this repo was taken against, every
one of the six reads its ij1 default; the constants below **are** those defaults and the read
is the divergence, named here rather than smoothed over. A user whose file says
`editor.font.size=0` gets a 9-point editor from ij1 and a 16-point one from here.
"""
from __future__ import annotations

import os
import pathlib

from pyfiji.ij1.shortfall import NotTranscribed

#: `:61` — `MAX_SIZE=28000, XINC=10, YINC=18`. `MAX_SIZE` is read by nothing in this class;
#: `Opener.java:133` is its one live reader, where a text file of 28,000 characters or more
#: goes to a `TextWindow` instead of an `Editor`. Kept because it is `public static final` and
#: because `ij1/opener.py`'s reader will want it under its own name.
MAX_SIZE = 28000
XINC = 10
YINC = 18

#: `:62` — the four option bits, **and they are declared twice in this port**.
#: `new_plugin.py:127-130` has them too, with a comment saying they are there *"because there
#: is no `editor.py`"*. There is one now, so these are the declaration and that block
#: re-exports these; the comment is corrected in the same commit.
MONOSPACED = 1
MENU_BAR = 2
RUN_BAR = 4
INSTALL_BUTTON = 8

#: `:63` — `MACROS_MENU_ITEMS = 15`, and ij1's own comment above the menu it counts says
#: *"MACROS_MENU_ITEMS must be updated if items are added to this menu"* (`:307`). It is a
#: hand-maintained count of a list one screen away, which is the shape this repo writes
#: `--check` tools for; `tests/test_editor.py` §2 asserts it against `MENU_CENSUS["Macros"]`
#: so that the two cannot part company here the way they can there.
MACROS_MENU_ITEMS = 15

#: `:64` — the title `create:346` tests for before entering interactive mode, and the window
#: title `command-effects.tsv:379` grades the row on.
#:
#: This read *"`Fiji`'s `Plugins ▸ Scripting ▸ Interactive Interpreter...` does **not** reach
#: it: that label is one of the four the mechanism queue files under Fiji's Script Editor"*,
#: and **there is no such label**. `command-inventory.tsv` has exactly one row whose name is
#: `Interactive Interpreter...` — `:723`, `Plugins ▸ Macros`, `Ctrl+J`, backed by
#: `ij.plugin.SimpleCommands("interactive")` — and `Plugins ▸ Scripting`'s console is
#: `Script Interpreter` (`:1127`), a SciJava command with no ij1 class behind it. The
#: sentence was true of a menu nobody has, and it kept
#: [#607](https://github.com/aseeber/PyFiji/issues/607)'s row looking unreachable from two
#: files at once; `ui/editor.Editor.create`'s docstring carried the same claim.
INTERACTIVE_NAME = "Interactive Interpreter"

#: `:45-58` — the twelve-line crib `run_macro:1179` prints for the `examples` command, byte
#: for byte including the two lines of parenthetical instruction at the end and the trailing
#: newline every one of them carries.
#:
#: **Below the JavaScript refusal, and the reason is a statement order that is easy to read
#: the wrong way round.** `:1178`'s guard is `isScript && ...`, and `isScript` is
#: `getTitle().endsWith(".js")`, which the Interactive Interpreter window is not — until the
#: `js` command at `:1180-1185` renames it to `Interactive Interpreter.js`. That looks like
#: two keystrokes to this string, and it is not: `:1151-1155` constructs the
#: `JavaScriptEvaluator` **before** any of the nine arms is tested, so in `.js` mode *every*
#: Enter — `examples`, `help`, a blank line — reaches `NOT_TRANSCRIBED["javascript"]` first.
#: A `js` typed into this window makes it refuse on every subsequent keystroke, which is a
#: named consequence of that absence rather than a second one.
#:
#: Shipped anyway, for `ui/editor.Editor.insert_text`'s stated reason — *a computation below
#: a refusal is invisible unless something can reach it without the refusal* — and with the
#: oracle that reason needs: `tests/test_interactive_interpreter.py` diffs this constant
#: against `Editor.java:45-58` in the pinned tree, so a version bump that edits the crib
#: turns it red rather than leaving it agreeing with nothing.
#:
#: `JavaScriptIncludes` (`:24-43`) is **not** here, because its one reader is `:1199`, deeper
#: inside the same refused arm and with no literal anything can grade.
JS_EXAMPLES = (
    'img = IJ.openImage("http://imagej.net/images/blobs.gif")\n'
    'img = IJ.createImage("Untitled", "16-bit ramp", 500, 500, 1)\n'
    "img.show()\n"
    "ip = img.getProcessor()\n"
    "ip.getStats()\n"
    'IJ.setAutoThreshold(img, "IsoData")\n'
    'IJ.run(img, "Analyze Particles...", "show=Overlay display clear")\n'
    "ip.invert()\n"
    "ip.blurGaussian(5)\n"
    "ip.get(10,10)\n"
    "ip.set(10,10,222)\n"
    "(To run, move cursor to end of a line and press 'enter'.\n"
    "Visible images are automatically updated.)\n"
)

#: `:65-70` — the six preference names. Spelled because the module docstring's last section is
#: about them and a reader needs the strings to grep `ij-prefs-fixture.txt` with; **not** read.
FONT_SIZE_KEY = "editor.font.size"
FONT_MONO_KEY = "editor.font.mono"
CASE_SENSITIVE_KEY = "editor.case-sensitive"
DEFAULT_DIR_KEY = "editor.dir"
INSERT_SPACES_KEY = "editor.spaces"
TAB_INC_KEY = "editor.tab-inc"

#: `:71-73` — the language `Choice` the run bar carries, and the extension that selects each.
#: Parallel tuples rather than a dict because `:330-336` walks them by index and stops at the
#: first match, so the **order** is what decides a name ending in more than one of them. None
#: does today; transcribed as the loop it is.
LANGUAGES = ("Macro", "JavaScript", "BeanShell", "Python")
EXTENSIONS = (".ijm", ".js", ".bsh", ".py")

#: `:97` — the font ladder, and `:98`'s index into it. `sizes` is an **instance** field in ij1
#: where `TextWindow`'s is static, so two editors can carry two sizes; `fontSizeIndex` is the
#: preference read the module docstring rules on, and 6 is `Prefs.get(FONT_SIZE, 6)`'s default,
#: which ij1's own comment annotates `// defaults to 16-point`.
SIZES = (9, 10, 11, 12, 13, 14, 16, 18, 20, 24, 36, 48, 60, 72)
DEFAULT_FONT_SIZE_INDEX = 6

#: `:114` — `tabInc = (int)Prefs.get(TAB_INC, 3)`, and `:115`'s `insertSpaces`. Read by
#: `detab:1602-1648`, which is not built, and by **`keyReleased:1129-1133`**, which is — but
#: that arm is not, because `insertSpaces` defaults to `False` and `detab` is behind it. This
#: said `keyPressed`, with the rest of this file; `keyPressed:1086-1088` has an empty body and
#: reads neither constant. Here because the module docstring's ruling is about all six keys
#: and a reader who finds four of them would look for the other two.
DEFAULT_TAB_INC = 3
DEFAULT_INSERT_SPACES = False
DEFAULT_CASE_SENSITIVE = True
DEFAULT_MONOSPACED_PREF = False

#: `:284-333`'s two menu tests, as the extension sets they are.
#:
#: `:289` is `name.endsWith(".txt") || name.endsWith(".ijm")` assigned to `macroExtension`, and
#: `:290` ORs four more tests onto it — `.js`, `.bsh`, `.py`, and **`name.indexOf(".")==-1`**,
#: a name with no dot at all. That last one is why `Text Window...`'s `Untitled` gets a Macros
#: menu: the dialog's Name field has no extension and ij1 reads *no dot* as *a macro*.
#:
#: `:310` then asks the narrower question — not `macroExtension`, but *"is it none of `.js`,
#: `.bsh`, `.py`"* — so a dotless name gets the Debug menu too and a `.js` does not.
MACROS_MENU_EXTENSIONS = (".txt", ".ijm", ".js", ".bsh", ".py")
NO_DEBUG_MENU_EXTENSIONS = (".js", ".bsh", ".py")

#: The menu bar, as a **census** rather than as widgets — `ui/text_window.MENU_CENSUS`' shape
#: and its reason: the bar is `addMenuBar:188-260` plus the two menus `create` adds, every item
#: of it is an `actionPerformed` arm, and `actionPerformed:843-958` is almost entirely below
#: the absences the module docstring lists. A census can be asserted; a menu of dead items
#: would be a stub that satisfies the eye.
#:
#: Five menus are the bar `addMenuBar` builds and two more are `create`'s, conditional on the
#: name — which is why they are keyed separately and why `ui/editor.Editor` records which of
#: the seven a given window got.
MENU_CENSUS = {
    "File": (
        ("New...", "NewPlugin.createMacro, one submenu over"),                       # :193
        ("Open...", "Editor.open:389 through a java.awt.FileDialog"),                # :194
        ("Save", "save:442 — a BufferedWriter over the text area"),                  # :195
        ("Save As...", "saveAs:1315 — ij.io.SaveDialog, then save"),                 # :196
        ("Revert", "revert:1345 — re-reads the file under the caret"),               # :197
        ("Print...", "print:654 — java.awt.PrintJob"),                               # :198
        # `:323-324`, the arm `create` takes when the name is *not* a macro name.
        ("Compile and Run", "compileAndRun:471 — ij1/compiler.py's javac sentence"),
    ),
    "Edit": (
        ("Undo  Ctrl+Z", "undo:739 — the ArrayList undo buffer at :111"),            # :206
        ("Cut  Ctrl+X", "cut:769 — java.awt.datatransfer"),                          # :212
        ("Copy  Ctrl+C", "TextArea.copy, the AWT peer's own"),                       # :217
        ("Paste  Ctrl+V", "paste:795 — java.awt.datatransfer"),                      # :222
        ("Find...", "find:1377 — a GenericDialog and the three statics at :78-80"),   # :227
        ("Find Next", "find:1377 with the remembered searchString"),                 # :228
        ("Go to Line...", "gotoLine:1427 — a GenericDialog"),                        # :229
        ("Select All", "selectAll:1649"),                                            # :231
        ("Balance", "balance:1449 — maskComments/maskQuotes over the text"),          # :232
        ("Detab...", "detab:1602"),                                                  # :233
        ("Tab Key Inserts Spaces", "a CheckboxMenuItem over the static at :115"),     # :234-237
        ("Zap Gremlins", "zapGremlins:1570"),                                        # :238
        ("Copy to Image Info", "copyToInfo:827 — the front image's Properties"),      # :239
    ),
    "Font": (
        ("Make Text Smaller", "fontSizeIndex-- and setFont"),                        # :247
        ("Make Text Larger", "fontSizeIndex++ and setFont"),                         # :248
        ("Monospaced Font", "a CheckboxMenuItem over Prefs editor.font.mono"),        # :250-251
        ("Save Settings", "two Prefs.set calls over editor.font.*"),                  # :254
    ),
    # `:258` — `Menus.getExamplesMenu(this)`. One entry and not its contents; see the module
    # docstring on why this is a second copy of the application's own submenu.
    "Examples": (
        ("<Menus.getExamplesMenu>", "Menus.java's Examples submenu, rebuilt per editor"),
    ),
    # The two `create` adds, `:291-321`. MACROS_MENU_ITEMS above counts the first.
    "Macros": (
        ("Run Macro", "runMacro:1139 — ij.macro.Interpreter"),                       # :292
        ("Evaluate Line", "evaluateLine:633 — ij.macro.Interpreter"),                # :293
        ("Abort Macro", "Macro.abort"),                                              # :294
        ("Install Macros", "installMacros:366 — ij.plugin.MacroInstaller"),           # :295
        ("Macro Functions...", "showMacroFunctions:996 — a second window"),           # :296
        ("Function Finder...", "ij.plugin.frame.Functions"),                          # :297
        ("Enter Interactive Mode", "enterInteractiveMode:1227"),                     # :298
        ("Assign to Repeat Cmd", "assignToRepeatCommand:779"),                        # :299
        ("Evaluate Macro", "evaluateMacro:551 — ij.macro.Interpreter"),               # :301
        ("Evaluate JavaScript", "evaluateJavaScript:558"),                           # :302
        ("Evaluate BeanShell", "evaluateScript(\".bsh\"):592"),                       # :303
        ("Evaluate Python", "evaluateScript(\".py\"):592"),                           # :304
        ("Show Log Window", "showLogWindow:1796"),                                    # :305
    ),
    "Debug": (
        ("Debug Macro", "debug:1706 — the ij.macro.Debugger interface"),              # :312
        ("Step", "step, the Debugger mode"),                                          # :313
        ("Trace", "trace, the Debugger mode"),                                        # :314
        ("Fast Trace", "fast trace, the Debugger mode"),                              # :315
        ("Run", "RUN_TO_COMPLETION"),                                                 # :316
        ("Run to Insertion Point", "runToLine, :107"),                                # :317
        ("Abort", "Macro.abort"),                                                     # :318
    ),
}

#: The four `/macros/` resources any row of `ij.plugin.NewPlugin` can ask for, shipped beside
#: `IJ_Props.txt`. The module docstring argues the decision and says why `Circle_Tool.txt` is
#: not among them.
MACRO_RESOURCES = ("My_Plugin.src", "Filter_Plugin.src", "Plugin_Frame.src",
                   "Prototype_Tool.src")


def template(name):
    """`Tools.openFromIJJarAsString("/macros/"+name)` — `MacroInstaller.java:422-436`.

    ij1 pulls the resource out of `ij.jar` with `getResourceAsStream` and returns **`null`**
    when the jar has no such entry (`:426`). PyFiji is the transcription that replaces the
    jar, so the four names the menu can reach are files in this package and every other name
    gets ij1's own not-found value.

    Read as bytes and decoded UTF-8 rather than with the platform default, which ij1's
    `new InputStreamReader(is)` uses: all four files are pure ASCII, so the two agree by
    construction, and a locale that did not is a hazard this port declines rather than
    reproduces.
    """
    if name not in MACRO_RESOURCES:                               # MacroInstaller.java:426
        return None
    return pathlib.Path(__file__).with_name(name).read_text(encoding="utf-8")


def get_options(name):
    """getOptions(String), Editor.java:177-186 — the bitmask `Editor(String)` passes up.

    **Not `NewPlugin.createMacro`'s**, which computes a different one from the same name, and
    `new_plugin.editor_options`' docstring lists the three ways they disagree. Both are here
    now, one per class, so the disagreement is two functions apart rather than a paragraph.

    `name==null` returns `MENU_BAR` alone (`:179-180`), which is the one arm that is not about
    an extension at all.
    """
    options = MENU_BAR                                            # :178
    if name is None:                                              # :179
        return options                                            # :180
    if name.endswith((".ijm", ".js", ".bsh", ".py")):             # :181
        options |= RUN_BAR                                        # :182
    if name.endswith(".ijm"):                                     # :183
        options |= INSTALL_BUTTON                                 # :184
    return options                                                # :185


def wants_macros_menu(name):
    """`create`'s first menu test, Editor.java:289-290.

        boolean macroExtension = name.endsWith(".txt") || name.endsWith(".ijm");
        if (macroExtension || name.endsWith(".js") || ... || name.indexOf(".")==-1)

    A function because `MACROS_MENU_EXTENSIONS`' docstring is about the dotless arm and a
    table cannot carry a test for the *absence* of a character.
    """
    return name.endswith(MACROS_MENU_EXTENSIONS) or "." not in name


def wants_debug_menu(name):
    """`create`'s second menu test, Editor.java:310 — and it is **not** the first negated.

        if (!(name.endsWith(".js")||name.endsWith(".bsh")||name.endsWith(".py")))

    Read inside the `macroExtension` arm, so a name reaches it only if `wants_macros_menu`
    said yes. A dotless name gets both menus and a `.js` gets only the first, which is the
    whole of the difference between `Text Window...`'s `Untitled` and `JavaScript`'s
    `Script.js` in this class.
    """
    return not name.endswith(NO_DEBUG_MENU_EXTENSIONS)


def language_for(name):
    """`create:326-333` — which entry of the run bar's `Choice` a name selects.

        for (int i=0; i<languages.length; i++)
            if (name.endsWith(extensions[i])) { language.select(languages[i]); break; }

    `None` when the name ends in none of the four, which leaves the `Choice` on whatever it
    was — `Macro`, index 0, since `:155-157` adds them in order and AWT selects the first.
    The `break` is why this returns the **first** match and not the last.
    """
    for language, extension in zip(LANGUAGES, EXTENSIONS, strict=False):        # :327
        if name.endswith(extension):                              # :328
            return language                                       # :329
    return None


# ---------------------------------------------------------------------------
# The statics, Editor.java:78-115 — and `reset` for the JVM that does not restart
# ---------------------------------------------------------------------------

#: `:95` — `defaultDir = Prefs.get(DEFAULT_DIR, null)`, written by `setDefaultDirectory` and
#: by `saveAs`. `Compiler.open:251` calls the setter on **every** successful pick, which is
#: the one line of `ij1/compiler.open` that was not transcribed until this commit.
_default_dir: str | None = None

#: `:106` — `instance`, the most recently activated editor. Written by `windowActivated:1288`
#: and nulled by `close:1308`; read by `getInstance:1777`, whose callers are outside this
#: class. Not the same thing as `currentMacroEditor` (`:74`), which `installMacros:387` writes
#: and which this port never reaches.
_instance = None

#: `:81-82` — `xoffset`, `yoffset`, `nWindows`, the cascade `positionWindow` walks. Statics, so
#: the second editor of a session opens ten pixels right and eighteen down from the first, and
#: `close:1307` decrements `nWindows` so a closed one gives its place back.
_xoffset = 0
_yoffset = 0
_n_windows = 0

#: `:78-80`, `:100` — `searchString`, `caseSensitive`, `lineNumber`, `wholeWords`: the Find
#: and Go-to-Line dialogs' memory. Below `find:1377` and `gotoLine:1427`, neither of which is
#: built, and held here because they are statics ij1 shares across every editor and a reader
#: of `MENU_CENSUS["Edit"]` is owed the state those two items would move.
_search_string = ""
_case_sensitive = DEFAULT_CASE_SENSITIVE
_line_number = 1
_whole_words = False


def reset():
    """Not ij1's — nine statics have no reset in a JVM that restarts, and tests need one.

    `new_plugin.reset`'s shape and its argument. `_default_dir` back to `None` is the one
    that matters across files: `ij1/compiler.open` seeds it through `set_default_directory`
    and a test that asserted the seed would otherwise read the previous test's pick.
    """
    global _default_dir, _instance, _current_macro_editor, _xoffset, _yoffset, _n_windows
    global _search_string, _case_sensitive, _line_number, _whole_words
    _default_dir = None                                           # :95
    _instance = None                                              # :106
    _current_macro_editor = None                                  # :107
    _xoffset = _yoffset = _n_windows = 0                          # :81-82
    _search_string = ""                                           # :78
    _case_sensitive = DEFAULT_CASE_SENSITIVE                      # :79
    _line_number = 1                                              # :80
    _whole_words = False                                          # :100


def set_default_directory(directory):
    """setDefaultDirectory(String), Editor.java:1699-1702 — a static, two statements.

        dir = IJ.addSeparator(dir);
        defaultDir = dir;

    `ij1/compiler.open:251` is its live caller and `saveAs:1338` the other. `IJ.addSeparator`
    is `ij.add_separator`, which is why this takes the import rather than spelling the rule.
    """
    from pyfiji.ij1.ij import add_separator

    global _default_dir
    _default_dir = add_separator(directory)                       # :1700-1701


def is_editor(frame):
    """`frame instanceof Editor`, TextWriter.java:22 — as a protocol test.

    [#528](https://github.com/aseeber/PyFiji/issues/528), and
    `text_window.is_text_window`'s shape quoted rather than re-argued: a bare `isinstance`
    would have to import `ui/`, and `ij1/` does not import `ui/` — that is the direction
    ADR 0009 fixes and `editor.show_listener` exists to keep.

    **The member is `get_text_area` and it is as narrow as `instanceof`.**
    `grep -rn "TextArea getTextArea" ij/` finds **one** declaration in the whole tree,
    `Editor.java:427`; the two near misses are `GenericDialog.getTextArea1` and
    `getTextArea2` (`:1639`, `:1644`), which are different names on a class no registry holds.
    So among *frames*, a `getTextArea` is an `Editor` in both languages.

    **It is not `save_as`**, although that is the method the caller is about to use, and the
    reason is `text_window.is_text_window`'s from the other side: `ij.text.TextWindow`'s panel
    has a `saveAs` too, so a test on the writer would admit both classes and the two arms of
    `TextWriter.saveText` would stop being disjoint. The test has to name what the class *is*,
    not what the caller wants.

    What it admits that `instanceof` would not is a test double, which is the point: the suite
    builds `ui/editor.Editor` directly and a listener returns it.
    """
    return callable(getattr(frame, "get_text_area", None))


def set_default_dir(directory):
    """`defaultDir = ...` — the **plain assignment** `saveAs:1319,1323,1325` makes.

    Not `set_default_directory` above, which is `:1699-1702` and runs `IJ.addSeparator` over
    its argument first. `Editor.saveAs` writes this one field four times in one method and
    **only the last of them goes through the setter** (`:1337`), so a path that arrived from
    `Menus.getMacrosPath()` keeps whatever separator that method ended it with and a path that
    arrived from a chooser is normalised. Two writers, one field, and the difference is one
    trailing separator — which is observable the next time `saveAs` runs, because `:1318`
    compares this string against `Menus.getPlugInsPath()` with `startsWith`.

    A function rather than the bare global for `set_instance`'s reason: the class is in `ui/`
    and the static is here, so every assignment has to be a name `ui/` may spell, and one
    function is how the three cannot drift.
    """
    global _default_dir
    _default_dir = directory                                      # :1319, :1323, :1325


def default_directory():
    """`defaultDir`, `:95` — read by `saveAs:1317-1325` and by nothing else in ij1.

    A reader rather than the bare global so that `ij1/compiler.py`'s test can assert the
    write `Compiler.open:251` makes without importing a private name.
    """
    return _default_dir


def get_instance():
    """getInstance(), Editor.java:1777-1779 — `return instance`.

    `instance` is written by `windowActivated` and nulled by `close`, so a session with an
    editor open but not front still answers with it. Its ij1 callers are outside this class
    (`ij.macro.Functions`, `ij.plugin.Macro_Runner`), none of which is built.
    """
    return _instance


def set_instance(editor):
    """`instance = this` (`:1288`) and `instance = null` (`:1308`), as one writer.

    Not ij1's method — ij1 assigns the field from two places inside the class, and this port
    has the class in `ui/` where the static is in `ij1/`. One function so that the two
    assignments cannot drift and so that `reset` has something to be the third caller of.
    """
    global _instance
    _instance = editor


def position_window(screen, window):
    """positionWindow(), Editor.java:262-277 — the cascade, as arithmetic over two sizes.

        Dimension screen = IJ.getScreenSize();
        Dimension window = getSize();
        if (window.width==0) return;
        int left = screen.width/2-window.width/2;
        int top = screen.height/(IJ.isWindows()?6:5);
        ...
        if (nWindows<=0 || xoffset>8*XINC) {xoffset=0; yoffset=0;}
        setLocation(left+xoffset, top+yoffset);
        xoffset+=XINC; yoffset+=YINC;
        nWindows++;

    Returns the location or `None` for `:266`'s early return, and moves the three statics
    either way — which is ij1's order: `:267-268` are computed **before** the reset test, and
    `:273-276` run whatever the test decided.

    **`IJ.getScreenSize()` is the caller's**, because `ij1/` names no toolkit and there is no
    `IJ.get_screen_size` in this port; `ui/editor.Editor.position_window` reads Qt's primary
    screen and passes it in. ADR 0001 pins the target at Windows, so `:268`'s divisor is 6 and
    the macOS arm at `:269-270` is not taken — transcribed as the constant it is on this
    desktop, with the other two divisors named here.

    **`nWindows<=0` is a `<=` over a counter `close` decrements** (`:1307`), so opening,
    closing and opening again puts the second window back at the un-offset origin rather than
    ten pixels on. That is the only observable the cascade has and it is why `close` is one of
    this static's two writers.
    """
    global _xoffset, _yoffset, _n_windows
    screen_width, screen_height = screen
    window_width, _window_height = window
    if window_width == 0:                                         # :265
        return None                                               # :266
    left = screen_width // 2 - window_width // 2                  # :267
    top = screen_height // 6                                      # :268, IJ.isWindows()
    if top < 0:                                                   # :271
        top = 0
    if _n_windows <= 0 or _xoffset > 8 * XINC:                    # :272
        _xoffset = 0                                              # :273
        _yoffset = 0                                              # :273
    location = (left + _xoffset, top + _yoffset)                  # :274
    _xoffset += XINC                                              # :275
    _yoffset += YINC                                              # :275
    _n_windows += 1                                               # :276
    return location


def window_closed():
    """`close:1307`'s `nWindows--`, as the one statement `ui/editor.Editor.close` owes here.

    A function rather than a global the window writes, for `set_instance`'s reason: the static
    lives in `ij1/` and the class lives in `ui/`, so every write to it is a named call.
    """
    global _n_windows
    _n_windows -= 1                                               # :1307


_current_macro_editor = None


def get_current_macro_editor():
    """Return `Editor.currentMacroEditor` (`Editor.java:107, 385`)."""
    return _current_macro_editor


def set_current_macro_editor(ed) -> None:
    """Set `Editor.currentMacroEditor` (`Editor.java:385`)."""
    global _current_macro_editor
    _current_macro_editor = ed


def detab_line(s: str) -> str:
    """`Editor.detabLine(String)`, `Editor.java:722-737` — expand tabs to 4 spaces."""
    if "\t" not in s:                                             # :723
        return s                                                  # :724
    return s.replace("\t", "    ")                                # :725-736


def _parse_include_target(raw: str) -> str:
    """Extract path/URL from `#include "..."`, `#include <...>`, or `#include ...`."""
    spec = raw.strip()
    if len(spec) >= 2 and (
        (spec[0] == '"' and spec[-1] == '"')
        or (spec[0] == "<" and spec[-1] == ">")
    ):
        return spec[1:-1].strip()
    return spec


def _resolve_include_path(target: str, base_dir: str | None) -> str:
    """Resolve a non-URL `#include` target against `base_dir` and `IJ.getDirectory("macros")`."""
    from pyfiji.ij1 import ij
    from pyfiji.ij1.macro_runner import is_full_path

    if is_full_path(target) or os.path.isabs(target):
        return target
    candidates: list[str] = []
    if base_dir:
        candidates.append(os.path.join(base_dir, target))
    macros_dir = ij.get_directory("macros")
    if macros_dir:
        candidates.append(os.path.join(macros_dir, target))
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    if candidates:
        return candidates[0]
    return target


def do_include(
    code: str,
    base_dir: str | None = None,
    *,
    _stack: frozenset[str] | None = None,
    _included: set[str] | None = None,
) -> str:
    """`Editor.doInclude(String)`, `Editor.java:523-549` — resolve `#include` / `// include`.

    Supports `#include "..."`, `#include <...>`, bare `#include ...`, and `// include ...`.
    Relative paths resolve against `base_dir` first, then `IJ.getDirectory("macros")`.
    Recursive includes use an active-stack cycle guard (`ValueError` on circular include)
    and de-duplicate repeated diamond includes.
    """
    if "#include " not in code and "// include " not in code:
        return code

    from pyfiji.ij1.ij import IJ

    normalized = code.replace("\r\n", "\n")                      # :525-526
    stack = frozenset() if _stack is None else _stack
    included_set = set() if _included is None else _included

    lines = normalized.split("\n")
    out_lines: list[str] = []
    appended_chunks: list[str] = []
    changed = False

    for line in lines:
        if line.startswith("#include "):
            raw_target = line[9:]                                 # :527
        elif line.startswith("// include "):
            raw_target = line[11:]                                # :527
        else:
            out_lines.append(line)
            continue

        changed = True
        target = _parse_include_target(raw_target)                # :529
        if not target:
            out_lines.append("//")
            continue

        is_url = target.startswith("http://") or target.startswith("https://")  # :530
        if is_url:
            canonical = target
            if canonical in stack:
                IJ.error(f"Circular #include detected:\n{target}")
                raise ValueError(f"Circular #include detected: {target}")
            if canonical in included_set:
                out_lines.append("//")
                continue
            included_set.add(canonical)
            inc_text = IJ.open_url_as_string(target)              # :544
            resolved_dir = base_dir
        else:
            resolved = _resolve_include_path(target, base_dir)    # :532-537
            canonical = os.path.realpath(resolved)
            if canonical in stack:
                IJ.error(f"Circular #include detected:\n{resolved}")
                raise ValueError(f"Circular #include detected: {resolved}")
            if not os.path.exists(resolved):                      # :538-540
                IJ.error(f"Include file not found:\n{resolved}")
                raise FileNotFoundError(f"Include file not found: {resolved}")
            if canonical in included_set:
                out_lines.append("//")
                continue
            included_set.add(canonical)
            inc_text = IJ.open_as_string(resolved)                # :546
            if isinstance(inc_text, str) and inc_text.startswith("Error: "):
                IJ.error(f"Include file error:\n{resolved}\n{inc_text}")
                raise OSError(inc_text)
            resolved_dir = os.path.dirname(resolved)

        resolved_inc = do_include(
            inc_text,
            base_dir=resolved_dir,
            _stack=stack | {canonical},
            _included=included_set,
        )
        out_lines.append("//")                                    # :544, :546
        if resolved_inc:
            appended_chunks.append(resolved_inc)

    if not changed:
        return code

    result = "\n".join(out_lines)
    if appended_chunks:
        if result and not result.endswith("\n"):
            result += "\n"
        result += "".join(
            chunk if chunk.endswith("\n") else chunk + "\n"
            for chunk in appended_chunks
        )
    return result


# ---------------------------------------------------------------------------
# What is not transcribed — `tools/silent_arms.py` counts this block
# ---------------------------------------------------------------------------

#: The absent mechanisms this class reaches, keyed by the arm that reaches them. The module
#: docstring is the reading; this is what a caller raises.
#:
#: **No entry of this table is a `MENU_GAPS` value**, which is new for a class of this size
#: and is the whole shape of the landing: the ten labels that named `ij.plugin.frame.Editor`
#: named *the window*, and the window is built, so what is left refuses below a menu item
#: rather than below a row. `tools/silent_arms.py`'s `ROW_EXPOSURE` is where that difference
#: is counted.
NOT_TRANSCRIBED = {
    "javascript": ("ij.plugin.JavaScriptEvaluator, which Editor.evaluateJavaScript:558-591 "
                   "builds by reflection and hands getJSPrefix(arg)+code to; the BeanShell "
                   "arm behind evaluateScript:592-625 ends in Macro_Runner.downloadJar, a "
                   "network fetch of a jar (the Python arm runs in-process via "
                   "Macro_Runner.run_python)"),
}

# ~~`"functions"`~~ — retired by B37-2 (`ij1/function_finder.FunctionFinder`).
# ~~`"save"`~~ — **removed by [#528](https://github.com/aseeber/PyFiji/issues/528)**, which
# built both writers. It read *"ij.io.SaveDialog's editor arm: Editor.saveAs:1315-1344 opens
# one over defaultDir and Editor.save:442-470 writes the text area through a BufferedWriter.
# #482 built the chooser and neither writer is here, which is why ij.plugin.TextWriter's
# File > Save As > Text... still refuses"* — and the clause after the full stop is the one
# worth keeping, because it was the whole reason that row was in the mechanism queue.
# `ui/editor.Editor.save` and `.save_as` are the two methods; the sentence's own prediction
# is what #528 discharged.


def refuse(key):
    """The sentence for one absent arm, raised.

    `commands._refuse`'s shape and its reason: `NOT_TRANSCRIBED` is the one place a mechanism
    is named here, so `tests/test_editor.py` can walk the table instead of grepping raises.

    **Public where `commands._refuse` is private**, because this one has a caller in another
    package: `ui/editor.Editor.create` reaches two of the seven arms and ADR 0002 puts the
    sentence in `ij1/`, so the raiser has to be a name `ui/` is allowed to spell.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[key]} yet")


# ---------------------------------------------------------------------------
# The seam — ADR 0009's, `ij1/text_window.show_listener`'s shape
# ---------------------------------------------------------------------------

#: The application's way of building one, or `None` when there is no application.
#: `(rows, columns, font_size, options) -> ui.editor.Editor`, which is
#: `Editor(int,int,int,int)`'s signature at `:133`.
#:
#: **One listener for every caller**, like `text_window.show_listener` and unlike
#: `line_width_adjuster`'s: this is not a row's window, it is a window seven labels and
#: `ij.io.Opener`'s text arm build. `ui/main_window` installs it; a test installs its own.
show_listener = None


def open_editor(rows=24, columns=80, font_size=0, options=MENU_BAR):
    """`new Editor(rows, columns, fontSize, options)` — `Editor.java:133-176`.

    The defaults are `Editor()`'s (`:125-127`), which is `this(24, 80, 0, MENU_BAR)`, so a
    caller that wants ij1's no-argument constructor calls this with none.

    **A `RuntimeError` and not a `NotTranscribed` when the door is shut**, which is
    `text_window.open_window`'s ruling quoted rather than re-argued: a missing listener is a
    wiring fault in the application, not a shortfall in the port, and filing it as the second
    would put a row in the mechanism queue on a machine that merely forgot to build a window.
    """
    if show_listener is None:
        raise RuntimeError(
            "Editor has no way to open a window: editor.show_listener is unset. "
            "Install ui/main_window (the application does) or build a ui.editor.Editor "
            "directly (a test does).")
    return show_listener(rows, columns, font_size, options)       # :133
