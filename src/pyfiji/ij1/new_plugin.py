"""TRANSCRIPTION — ij/plugin/NewPlugin.java, the class behind all nine `New` rows.

One class, nine menu rows, and all nine open in `ij.plugin.frame.Editor`. `File ▸ New ▸ Text
Window` is `new03` in `IJ_Props.txt` and the other eight are `new_01`-`new_10` under
`Plugins ▸ New `; [ADR 0018](../../../docs/adr/0018-refusal-classes.md)'s #169 addendum credits
this class with exactly those **9** rows, having taken the four `Help ▸ Examples ▸ Java ▸
Plugin*` rows off it — those send their own filename as an action command and take
`Executer.runCommand`'s example rung instead.

`run(arg)` is a nine-way `if`/`else if` on the argument (`:27-64`) that decides two things and
nothing else: a `type` and a `name`. Everything observable then follows from the name, which is
why this module computes the name, the editor options, and the template text for all nine rows
and hands them to `editor.open_editor` and `ed.create(name, text)` (`:81-101`).

IJ1'S `createMacro` VS FIJI'S `ij1-patcher`
===========================================

In the measured Fiji install (`jars/ij1-patcher-1.2.6.jar`), `ij1-patcher` rewrites
`NewPlugin.createMacro` so `.txt`/`.ijm` names (`text`, `macro`, `macro-tool`) divert to
Fiji's Script Editor instead of `new Editor(...)` (`docs/wayfinder/empty-cells.tsv`,
[#172](https://github.com/aseeber/PyFiji/issues/172)). In vanilla ImageJ 1.x (`NewPlugin.java:81-101`),
all nine rows open in `ij.plugin.frame.Editor`:

| arg | the name `:99-100` gets | options (`:82-86`) |
| --- | --- | --- |
| `text` | `Untitled.txt` (`Untitled.ijm` with Alt) | `MENU_BAR` |
| `macro` | `Macro.ijm` | `MENU_BAR | RUN_BAR | INSTALL_BUTTON` |
| `macro-tool` | `Circle_Tool.txt` | `MENU_BAR` |
| `javascript` | `Script.js` | `MENU_BAR | RUN_BAR` |
| `plugin` | `My_Plugin.java` | `MENU_BAR` |
| `filter` | `Filter_Plugin.java` | `MENU_BAR` |
| `frame` | `Plugin_Frame.java` | `MENU_BAR` |
| `plugin-tool` | `Prototype_Tool.java` | `MENU_BAR` |
| `text+dialog` | `Untitled` (dialog default) | `MENU_BAR` (from checkbox) |

PyFiji transcribes ij1's `createMacro` (`:81-101`) directly for all nine rows, using PyFiji's
`Editor` (`ij1/editor.py` + `ui/editor.py`), which opens, edits, and runs `.ijm`/`.py` scripts.

WHAT RUNS HERE
==============

`show_dialog` is real: `New Text Window` is a `GenericDialog` this repo has had since
[#37](https://github.com/aseeber/PyFiji/issues/37), and its four fields, its two clamps and the
two statics it writes back are transcribed and asserted. `editor_options` and `macro_file_name`
are the arithmetic of `:82-86` and `:91-98` lifted out as functions. `create_plugin` builds its
Java source in full and opens it in `Editor`.

**`create_plugin` is unreachable from all nine rows**, and that is measured off the dispatch
rather than assumed: `:69`'s `type==-1` arm needs an argument that matched no branch of
`:27-64`, and `:77`'s `else` needs `PLUGIN`, `PLUGIN_FILTER` or `PLUGIN_FRAME`, which nothing in
`:27-64` ever assigns — the four `plugin`-ish arguments all set `TEMPLATE`. It is transcribed
anyway because `IJ.runPlugIn("ij.plugin.NewPlugin", …)` can reach it from outside the menu, and
because a class transcribed only as far as its menu rows go is the shape ADR 0008 warns about.

**All five template resources are available**: the four `.src` files live in `ij1/editor.py`'s
`MACRO_RESOURCES`, and `Circle_Tool.txt` (`build/ij1src/ImageJ-1.54p/macros/Circle_Tool.txt`)
is carried inline as `CIRCLE_TOOL_TEMPLATE` so `Plugins ▸ New ▸ Macro Tool` opens the standard
ImageJ Circle Tool macro template.

TWO THINGS MEASURED IN ij1 AND NOT REPRODUCED, BOTH UNREACHABLE
===============================================================

* **`IJ.altKeyDown()` at `:29`** picks `Untitled.ijm` over `Untitled.txt`. `ij.py`'s
  `alt_key_down` is permanently false because `executer` builds no modifier state, so the arm
  is transcribed and dead — its own docstring's rule, applied at a second call site.
* **`Editor.getOptions` (`Editor.java:177-186`) computes the same bitmask and disagrees.** It
  always sets `MENU_BAR`, never sets `MONOSPACED`, and gives `RUN_BAR` to `.bsh` and `.py` as
  well. `createMacro` is the one this class calls and the disagreement is unreachable from these
  nine rows, none of which produces a `.bsh` or a `.py` name — recorded because the two methods
  drifting further apart is the kind of thing a transcription of one of them would hide.
"""
from __future__ import annotations

from pyfiji.ij1 import editor, generic_dialog, macro, save_dialog, text_window
from pyfiji.ij1.ij import IJ

#: `:13-14` — the ten type constants. `TABLE` and `TEMPLATE` are the two that matter to the
#: nine rows: `TEMPLATE` is what all four `plugin`-ish arguments set, and `TABLE` is reachable
#: only from `arg=="table"`, which no row of this class carries.
MACRO = 0
JAVASCRIPT = 1
PLUGIN = 2
PLUGIN_FILTER = 3
PLUGIN_FRAME = 4
TEXT_FILE = 5
TABLE = 6
MACRO_TOOL = 7
PLUGIN_TOOL = 8
TEMPLATE = 9

#: `Editor.java:62` — `MONOSPACED=1, MENU_BAR=2, RUN_BAR=4, INSTALL_BUTTON=8`. **Re-exported
#: from `ij1/editor.py` as of [#495](https://github.com/aseeber/PyFiji/issues/495)**, which is
#: the correction this comment predicted: it used to read *"here rather than in an `editor.py`
#: because there is no `editor.py`"*, and there is one now. Re-exported rather than deleted for
#: `set_extension`'s reason one screen down — `editor_options` below is the arithmetic these
#: four bits are the alphabet of, and a reader of it should not have to leave the file to find
#: out what a 6 means.
MONOSPACED = editor.MONOSPACED
MENU_BAR = editor.MENU_BAR
RUN_BAR = editor.RUN_BAR
INSTALL_BUTTON = editor.INSTALL_BUTTON

#: `rows`, `columns`, `:15-16` — **statics**, so the `New Text Window` dialog opens on whatever
#: the last click left. Held at module scope for `simple_commands.choice_index`' reason: ij1's
#: statics outlive the command object and a per-instance copy would reset the dialog between
#: clicks. Read no preference here; `prefs.load` has an ordering guard and this module is walked
#: at import by `executer.command_modules`.
_rows = 24
_columns = 80

#: `tableWidth`, `tableHeight`, `:17-18` — the same, for the `New Table` dialog. No row of this
#: class reaches it: `arg=="table"` is `SimpleCommands`' argument on `File ▸ Import ▸ Table... `,
#: not this class's, and nothing in `IJ_Props.txt` sends `table` here.
_table_width = 350
_table_height = 250


def reset():
    """Not ij1's — four statics have no reset in a JVM that restarts, and tests need one.

    `animator.reset`'s shape and its argument: a static read and written by a dialog is
    observable across clicks on purpose, so a test that asserts the second click has to be able
    to get back to the first.
    """
    global _rows, _columns, _table_width, _table_height
    _rows, _columns = 24, 80                                  # :15-16
    _table_width, _table_height = 350, 250                    # :17-18


def editor_options(name, monospaced=False, menu_bar=True):
    """`createMacro`'s bitmask, `NewPlugin.java:82-86`.

        int options = (monospaced?Editor.MONOSPACED:0)+(menuBar?Editor.MENU_BAR:0);
        if (name.endsWith(".ijm") || name.endsWith(".js")) options |= Editor.RUN_BAR;
        if (name.endsWith(".ijm")) options |= Editor.INSTALL_BUTTON;

    **Not** `Editor.getOptions`, which is a different bitmask; the module docstring has the
    three ways they disagree.
    """
    options = (MONOSPACED if monospaced else 0) + (MENU_BAR if menu_bar else 0)   # :82
    if name.endswith(".ijm") or name.endswith(".js"):                             # :83
        options |= RUN_BAR                                                        # :84
    if name.endswith(".ijm"):                                                     # :85
        options |= INSTALL_BUTTON                                                 # :86
    return options


#: `SaveDialog.setExtension` (`SaveDialog.java:81-93`), **and it has moved out of this
#: module**. It lived here from [#221](https://github.com/aseeber/PyFiji/issues/221) because
#: `createMacro` is one of its two callers (`:94`, `:97`) and PyFiji had no `save_dialog.py`;
#: the docstring said *"when one arrives this moves and this docstring goes with it"*, and
#: [#482](https://github.com/aseeber/PyFiji/issues/482) built the class. Re-exported under the
#: old name rather than re-spelled, so that `createMacro`'s three call sites and
#: `SaveDialog.save`'s own `:211` cannot drift apart: there is one function and `compiler.py`'s
#: `:164` note about hosting a foreign static where its live caller is now names a host that
#: kept nothing.
set_extension = save_dialog.set_extension


def macro_file_name(type, name):
    """`createMacro`'s renaming, `NewPlugin.java:91-98` — what `ed.create` is finally handed.

    Three rewrites in ij1's order, and the order is load-bearing: `.src` becomes `.java`
    **before** the `type` tests, so the four template rows never reach either of them.

    `:96`'s `if (name.equals("Macro")) name = "script"` is reachable only through the dialog —
    a `JAVASCRIPT` type whose name is exactly `Macro` means somebody typed it into
    `New Text Window`'s Name field, and no argument of this class produces it. Transcribed
    live rather than as a comment, which is `macro.py`'s rule for a branch nothing here can
    currently press.
    """
    if name.endswith(".src"):                                         # :91
        name = name[:-4] + ".java"                                    # :92
    if type == MACRO and not name.endswith(".ijm"):                   # :93
        name = set_extension(name, ".ijm")                            # :94
    elif type == JAVASCRIPT and not name.endswith(".js"):             # :95
        if name == "Macro":                                           # :96
            name = "script"
        name = set_extension(name, ".js")                             # :97
    return name


def plugin_source(class_name, methods):
    """`createPlugin`'s generated Java, `NewPlugin.java:114-128` — the string, exactly.

    Fourteen `text +=` lines and then `text.replaceAll("\\\\t","    ")`, which turns the two
    tab-indented lines into four spaces each and leaves `methods` — whatever the caller passed
    — subject to the same substitution. That last part is why this is a function and not a
    template constant: the replacement runs over the **joined** string, so a `methods` argument
    containing a tab is re-indented too, and a constant with the body interpolated afterwards
    would not do that.
    """
    text = ""
    text += "import ij.*;\n"                                          # :115
    text += "import ij.process.*;\n"                                  # :116
    text += "import ij.gui.*;\n"                                      # :117
    text += "import java.awt.*;\n"                                    # :118
    text += "import ij.plugin.*;\n"                                   # :119
    text += "\n"                                                      # :120
    text += "public class " + class_name + " implements PlugIn {\n"   # :121
    text += "\n"                                                      # :122
    text += "\tpublic void run(String arg) {\n"                       # :123
    text += methods                                                   # :124
    text += "\t}\n"                                                   # :125
    text += "\n"                                                      # :126
    text += "}\n"                                                     # :127
    return text.replace("\t", "    ")                                 # :128


#: `build/ij1src/ImageJ-1.54p/macros/Circle_Tool.txt`, shipped inline for `NewPlugin.java:89-90`
#: (`arg == "macro-tool"` -> `type = TEMPLATE`, `name = "Circle_Tool.txt"`).
CIRCLE_TOOL_TEMPLATE = (
    "// This example macro tool creates circular selections.\n"
    "// Press ctrl-i (Macros>Install Macros) to reinstall after\n"
    "// making changes. Double click on the tool icon (a circle)\n"
    "// to set the radius of the circle.\n"
    "// There is more information about macro tools at\n"
    "//   http://imagej.net/ij/developer/macro/macros.html#tools\n"
    "// and many more examples at\n"
    "//   http://imagej.net/ij/macros/tools/\n"
    "\n"
    "var radius = 20;\n"
    "\n"
    'macro "Circle Tool - C00cO11cc" {\n'
    "   getCursorLoc(x, y, z, flags);\n"
    "   makeOval(x-radius, y-radius, radius*2, radius*2);\n"
    "}\n"
    "\n"
    'macro "Circle Tool Options" {\n'
    '   radius = getNumber("Radius: ", radius);\n'
    "}\n"
)


def _template(name):
    """`:90`'s `Tools.openFromIJJarAsString("/macros/"+name)` — `ij1/editor.template` plus
    `Circle_Tool.txt`.

    The four `.src` files live in `ij1/editor.MACRO_RESOURCES`; `Circle_Tool.txt` is held
    inline in `CIRCLE_TOOL_TEMPLATE` so all five template rows of `NewPlugin` open with
    ImageJ 1.54p's template text. Any other name still returns `None`, matching
    `openFromIJJar:426`'s not-found return and keeping `:99`'s null test live.
    """
    if name == "Circle_Tool.txt":
        return CIRCLE_TOOL_TEMPLATE
    return editor.template(name)


#: All nine arguments of `NewPlugin` now open in `Editor`; nothing in this class refuses.
NOT_TRANSCRIBED = {}

#: Empty — all nine `NewPlugin` rows open directly in `Editor`.
_ARGUMENT_BY_NAME = {}


class NewPlugin:
    """NewPlugin, NewPlugin.java:11-191. A `PlugIn`: `run(arg)`, four helpers and a getter.

    All nine menu labels are registered in `MENU_ROWS` and open in `ij.plugin.frame.Editor`.
    """

    def __init__(self):
        self.type = MACRO                                             # :19
        self.name = "Macro.ijm"                                       # :20
        self.monospaced = False                                       # :21
        self.menu_bar = True                                          # :22
        self.ed = None                                                # :23
        #: Not ij1's — records the bitmask `create_macro` computed and the Java source
        #: `create_plugin` generated so tests can inspect them alongside the `Editor`.
        self.editor_options = None
        self.source = None

    def run(self, arg):
        """run(String), NewPlugin.java:25-79 — the nine-way chain, in ij1's order.

        **`startswith("text")` is first (`:27`) and it catches two arguments**, which is the
        one place order decides an outcome here: `text+dialog` matches it, so both text rows
        take the `TEXT_FILE` arm and only `:66`'s second test tells them apart. An `equals`
        placed above it would change which branch `text+dialog` lands in, so the chain is
        transcribed in ij1's order rather than as a dictionary.

        **And the chain has no `else`** (`:64`), so an argument matching nothing falls through
        with `type` still `-1` and is handed to `createPlugin` at `:69-70` as
        `Converted_Macro.java` — which is ij1's own answer to an unrecognised argument here and
        is *not* the silent no-op `simple_commands.run` and `image_math.run` have. Transcribed
        as the branch it is.
        """
        self.type = -1                                                # :26
        if arg.startswith("text") or arg == "":                       # :27
            self.type = TEXT_FILE                                     # :28
            if IJ.alt_key_down():                                     # :29
                self.name = "Untitled.ijm"                            # :30
            else:
                self.name = "Untitled.txt"                            # :32
        elif arg == "macro":                                          # :33
            self.type = MACRO                                         # :34
            self.name = "Macro.ijm"                                   # :35
        elif arg == "macro-tool":                                     # :36
            self.type = TEMPLATE                                      # :37
            self.name = "Circle_Tool.txt"                             # :38
        elif arg == "javascript":                                     # :39
            self.type = JAVASCRIPT                                    # :40
            self.name = "Script.js"                                   # :41
        elif arg == "plugin":                                         # :42
            self.type = TEMPLATE                                      # :43
            self.name = "My_Plugin.src"                               # :44
        elif arg == "frame":                                          # :45
            self.type = TEMPLATE                                      # :46
            self.name = "Plugin_Frame.src"                            # :47
        elif arg == "plugin-tool":                                    # :48
            self.type = TEMPLATE                                      # :49
            self.name = "Prototype_Tool.src"                          # :50
        elif arg == "filter":                                         # :51
            self.type = TEMPLATE                                      # :52
            self.name = "Filter_Plugin.src"                           # :53
        elif arg == "table":                                          # :54
            options = macro.get_options()                             # :55
            # `:56` — the macro escape hatch: a scripted `run("Table...", "[Text File]")`
            # asks for a text window instead of a table. `IJ.is_macro` is permanently false
            # here (no interpreter), so the else-arm is the one a PyFiji gesture reaches.
            if IJ.is_macro() and options is not None and "[Text File]" in options:
                self.type = TEXT_FILE                                 # :57
                self.name = "Untitled.txt"                            # :58
                arg = "text+dialog"                                   # :59
            else:
                self.type = TABLE                                     # :61
                self.name = "Table"                                   # :62
        self.menu_bar = True                                          # :65
        if arg == "text+dialog" or self.type == TABLE:                # :66
            if not self.show_dialog():                                # :67
                return
        if self.type == -1:                                           # :69
            self.create_plugin("Converted_Macro.java", PLUGIN, arg)   # :70
        elif self.type in (TEMPLATE, MACRO, TEXT_FILE, JAVASCRIPT):   # :71
            if self.type == TEXT_FILE and self.name == "Macro":       # :72
                self.name = "Untitled.txt"                            # :73
            self.create_macro(self.name)                              # :74
        elif self.type == TABLE:                                      # :75
            self.create_table()                                       # :76
        else:
            self.create_plugin(self.name, self.type, arg)             # :78

    def create_macro(self, name):
        """createMacro, NewPlugin.java:81-101 — in ij1's exact statement order.

        Computes `options` (`:82-86`), opens `Editor` (`:88`) at the remembered `_rows` and
        `_columns`, loads any template resource (`:89-90`), renames `name` (`:91-98`), and
        populates the window via `ed.create(name, text)` (`:99-100`). All nine `New` rows
        (`Text Window`, `Macro`, `Macro Tool`, `JavaScript`, `Plugin`, `Plugin Filter`,
        `Plugin Frame`, `Plugin Tool`, `Text Window...`) run through here into PyFiji's
        `Editor`.
        """
        self.editor_options = editor_options(name, self.monospaced, self.menu_bar)  # :82-86
        text = ""                                                     # :87
        # `:88` — `ed = new Editor(rows, columns, 0, options)`, with the two statics the
        # `New Text Window` dialog writes as its size.
        self.ed = editor.open_editor(_rows, _columns, 0, self.editor_options)   # :88
        if self.type == TEMPLATE:                                     # :89
            text = _template(name)                                    # :90
        name = macro_file_name(self.type, name)                       # :91-98
        self.name = name
        if text is not None:                                          # :99
            self.ed.create(name, text)                                # :100

    def create_table(self):
        """createTable, NewPlugin.java:103-105 — `new TextWindow(name, "", w, h)`.

        One line, and no row of this class reaches it (see `_table_width`). It refused until
        [#495](https://github.com/aseeber/PyFiji/issues/495) and the thing it waited on was
        built one ticket earlier, by [#483](https://github.com/aseeber/PyFiji/issues/483) —
        which is worth saying rather than quietly fixing: a refusal outlived its mechanism by a
        ticket because no row pressed it, and the only reason it is gone today is that this
        ticket read the file for a different reason. `tools/port_barrier.py`'s census is what
        would otherwise have kept counting it.

        `""` is ij1's headings argument and `None` its text, so the window opens empty at the
        `New Table` dialog's remembered size.
        """
        return text_window.open_window(self.name, "", None,           # :104
                                       _table_width, _table_height)

    def create_plugin(self, name, type, methods):
        """createPlugin, NewPlugin.java:107-130 — the source text in full, then the window.

        `:108` asks `IJ.runPlugIn` for the editor and `:109` returns quietly when it is null.
        That paragraph used to say PyFiji refuses instead and why; from
        [#495](https://github.com/aseeber/PyFiji/issues/495) the editor is here and the arm
        runs. **`:109` is kept as the dead branch it now is**: `editor.open_editor` raises when
        the application has not installed its door and returns a window otherwise, so it never
        answers `None` — ij1's null is a class that would not load in a JVM that has it, and
        this port has no class loader to fail. Transcribed rather than dropped, which is
        `macro.py`'s rule for a branch nothing here can currently press.

        `:113`'s `substring(0, length-5)` is taken from `pluginName` **before** `:111-112` can
        change it, so the five characters it drops are `.java`'s — on the one argument that
        reaches this arm from `run`, `Converted_Macro.java`, that is exactly right.
        """
        self.ed = editor.open_editor(options=editor.MENU_BAR)         # :108
        if self.ed is None:                                           # :109
            return                                                    # :109
        plugin_name = name                                            # :110
        if not (name.endswith(".java") or name.endswith(".JAVA")):    # :111
            name = set_extension(name, ".java")                       # :112
        class_name = plugin_name[:len(plugin_name) - 5]               # :113
        self.name = name
        self.source = plugin_source(class_name, methods)              # :114-128
        # **`:129` hands `pluginName` and not `name`**, so the window is titled with the
        # *pre*-rename string — `Converted_Macro.java` either way on the one argument `run`
        # can send here, and `Foo` rather than `Foo.java` for a direct caller. ij1's, and the
        # one place in this class where the two names part company at a call site.
        self.ed.create(plugin_name, self.source)                      # :129

    def show_dialog(self):
        """showDialog, NewPlugin.java:132-184 — and this one **runs**.

        Two dialogs in one method, chosen by `type`: `New Table` for `TABLE` and
        `New Text Window` for everything else, differing in title, in the two unit strings and
        in whether the two checkboxes are added at all.

        **The clamps are asymmetric and both directions are transcribed.** `:168-169` floors
        width and height at 1 for both dialogs; then the text window *ceils* rows at 100 and
        columns at 200 (`:175-176`) while the table *floors* its width at 128 and its height at
        75 (`:180-181`). So a 500-column request comes back 200 and a 10-pixel table comes back
        128, and the two arms clamp in opposite directions.

        **The write-back is to the statics, and it is unconditional here.** ij1 has no
        `IJ.isMacro()` guard on this one — `new_image.py`'s dialog does, which is where that
        distinction is transcribed — so a scripted run moves the remembered size exactly as a
        clicked one does.
        """
        global _rows, _columns, _table_width, _table_height
        if self.type == TABLE:                                        # :136
            title = "New Table"                                       # :137
            self.name = "Table"                                       # :138
            width = _table_width                                      # :139
            height = _table_height                                    # :140
            width_unit = height_unit = "pixels"                       # :141-142
        else:
            title = "New Text Window"                                 # :144
            self.name = "Untitled"                                    # :145
            width = _columns                                          # :146
            height = _rows                                            # :147
            width_unit = "characters"                                 # :148
            height_unit = "lines"                                     # :149
        gd = generic_dialog.GenericDialog(title)                      # :151
        gd.add_string_field("Name:", self.name, 16)                   # :152
        gd.add_message("")                                            # :153
        gd.add_numeric_field("Width:", width, 0, 3, width_unit)       # :154
        gd.add_numeric_field("Height:", height, 0, 3, height_unit)    # :155
        if self.type != TABLE:                                        # :156
            gd.set_insets(5, 30, 0)                                   # :157
            gd.add_checkbox("Menu Bar", True)                         # :158
            gd.set_insets(0, 30, 0)                                   # :159
            gd.add_checkbox("Monospaced Font", self.monospaced)       # :160
        gd.show_dialog()                                              # :162
        if gd.was_canceled:                                           # :163
            return False                                              # :164
        self.name = gd.get_next_string()                              # :165
        width = int(gd.get_next_number())                             # :166
        height = int(gd.get_next_number())                            # :167
        if width < 1:                                                 # :168
            width = 1
        if height < 1:                                                # :169
            height = 1
        if self.type != TABLE:                                        # :170
            self.menu_bar = gd.get_next_boolean()                     # :171
            self.monospaced = gd.get_next_boolean()                   # :172
            _columns = width                                          # :173
            _rows = height                                            # :174
            if _rows > 100:                                           # :175
                _rows = 100
            if _columns > 200:                                        # :176
                _columns = 200
        else:
            _table_width = width                                      # :178
            _table_height = height                                    # :179
            if _table_width < 128:                                    # :180
                _table_width = 128
            if _table_height < 75:                                    # :181
                _table_height = 75
        return True                                                   # :183

    def get_editor(self):
        """getEditor, NewPlugin.java:187-189 — `return ed`.

        Returns the `Editor` created by `create_macro` or `create_plugin`, or `None` before
        `run` creates one.
        """
        return self.ed                                                # :187


#: No remaining mechanism gaps in `NewPlugin`: all nine `New` rows (`Text Window`, `Macro`,
#: `Macro Tool`, `JavaScript`, `Plugin`, `Plugin Filter`, `Plugin Frame`, `Plugin Tool`,
#: `Text Window...`) now open in `ij.plugin.frame.Editor`.
MENU_GAPS = {}

#: All nine rows of `ij.plugin.NewPlugin`, `label -> argument`, in `IJ_Props.txt`'s order:
#: `new03` (`File ▸ New ▸ Text Window`) and `new_01`-`new_10` (`Plugins ▸ New `).
#:
#: **Two labels, one class, and the trailing punctuation is the only thing between them.**
#: `Text Window` is `File ▸ New`'s (`IJ_Props.txt` `new03`, with an `N` shortcut, arg `"text"`)
#: and `Text Window...` is `Plugins ▸ New `'s (`new_10`, arg `"text+dialog"`).
MENU_ROWS = {
    "Text Window": "text",                    # IJ_Props.txt new03
    "Macro": "macro",                         # IJ_Props.txt new_01
    "Macro Tool": "macro-tool",               # IJ_Props.txt new_02
    "JavaScript": "javascript",               # IJ_Props.txt new_03
    "Plugin": "plugin",                       # IJ_Props.txt new_05
    "Plugin Filter": "filter",                # IJ_Props.txt new_06
    "Plugin Frame": "frame",                  # IJ_Props.txt new_07
    "Plugin Tool": "plugin-tool",             # IJ_Props.txt new_08
    "Text Window...": "text+dialog",          # IJ_Props.txt new_10
}

MENU_COMMAND = NewPlugin

#: All nine of `MENU_ROWS`, which is `executer.ROW_DECLARATIONS`' `BUILT_LABELS` contract.
BUILT_LABELS = ("Text Window", "Macro", "Macro Tool", "JavaScript", "Plugin",
                "Plugin Filter", "Plugin Frame", "Plugin Tool", "Text Window...")
