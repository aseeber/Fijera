"""TRANSCRIPTION — ij/plugin/MacroInstaller.java, the **menu half only**.

`MacroInstaller` does two jobs and this module does one of them. It reads a macro file,
and for every `macro "name" { … }` it declares it (a) adds a row to `Plugins ▸ Macros` or
a toolbar slot, and (b) keeps the code so a click can run it. **(a) is here; (b) is the
macro interpreter, which PyFiji has not got** — so every row this module adds refuses by
naming that gap, which is what
[ADR 0018](../../../docs/adr/0018-refusal-classes.md)'s `NeedsMechanism` is for.

WHERE THE DECLARED NAMES COME FROM, AND THE ONE DIVERGENCE
=========================================================
ij1 finds them by **tokenising the program**: `Tokenizer.tokenize(text)` builds a
`Program`, and `install()` walks its code array looking for `token==MACRO` followed by a
`STRING_CONSTANT`, reading the name out of the symbol table (`:94-100`). PyFiji has no
tokeniser, so `macro_names` below scans for the declaration with a regex.

**That is a declared divergence and it is narrower than it looks.** ij1's walk sees a
`macro` keyword the *lexer* recognised, so a `macro "…"` inside a comment or a string
literal is invisible to it and visible to a regex. What makes the divergence tolerable is
that the consequence is confined to the *set of names*, and both this module's callers
assert that set against a real file — Fiji's own, whose 14 declarations the measurement
pins, and the fixture's, whose 3 this repo wrote. A tokeniser arrives with the
interpreter, which is the same ticket that would make these rows run; until then a regex
that agrees with the tokeniser on every file anybody reads is the honest stand-in, and
`CONTEXT.md`'s rule is that a divergence is declared rather than hidden.

`installLibrary` (`:266-270`) is *not* here for a sharper reason than scope: it hands the
text to `Interpreter.setAdditionalFunctions` and adds no row at all. It is counted, though
— see `install_startup_macro_set` on why `Menus.nMacros` is 17 rather than 14.

THE ROW ARRIVED FOUR TICKETS AFTER THE CLASS
============================================
`install` has been here since [#65](https://github.com/aseeber/PyFiji/issues/65) and has had
exactly one caller: `menus.install_startup_macro_set`, which ij1 calls from
`ImageJ.java:193` at boot. **`Plugins ▸ Macros ▸ Install...` is this class's own row and
nothing had ever opened its door** —
[#320](https://github.com/aseeber/PyFiji/issues/320) is where `run`, `show_dialog` and
`open_file` below were written, and it is the ticket's finding that the row cost three
methods because the fourth was already paid.

So of that ticket's three rows this is the one that **runs**: its siblings `Run...` and
`Record...` are `ij1/macro_runner.py` and `ij1/recorder.py`, both refusals. The asymmetry
is not about difficulty — `ij.plugin.Macro_Runner` is 354 lines against this file's 586 —
it is that the thing under this row is a *menu*, which PyFiji has, and the thing under the
other two is an interpreter and a window, which it has not.

NOT TRANSCRIBED, and each of these is on the row's own path
===========================================================
The block below is what `tools/silent_arms.py` counts as this row's exposure. Every item is
reachable from a click on `Install...`; none of them is reachable from
`install_startup_macro_set`, which is why the marker arrives with the row rather than with
the class.

* ~~**A modal message box, twice.**~~ **Once, and it is not the box.**
  [#509](https://github.com/aseeber/PyFiji/issues/509) built `IJ.showMessage`, so
  `showDialog:391-393` is transcribed — it refuses a file whose name does not end `.txt` or
  `.ijm` the way ij1 does, with a notice and a `return None`. The entry used to say both sites
  were `IJ.showMessage`, *"which `ij.py`'s own ruling calls a raw modal `java.awt.Dialog` with
  no stand-in here"*; that ruling is about `ij.gui.MessageDialog` and the method has an
  `ij==null` arm the class cannot have. The `IJ.error` half stands and is why neither site
  could be redirected: `error` aborts the macro and `showMessage` does not.

  **`install:188-190` is still a named absence and the box was never its reason.** The notice
  is guarded on `shortcutsInUse != null`, and `shortcutsInUse` is the string
  `installTool`/`install` accumulate at `:373-380` when a shortcut loses to an existing entry
  — which `macro_installer.py:628` **returns** on without collecting. So the arm is absent
  because nothing here builds its argument, not because nothing here can show it, and the
  entry had the two sites filed under one cause for eight tickets because they shared a call.
* **The anonymous-name fallback**, `install:191-206`: a file that declares no macro and no
  tool gets **one** row named after the file with its extension stripped. `install`'s own
  docstring has said since #65 that this arm needs `fileName`, *"which `installFile` sets and
  this signature does not carry"* — and as of this ticket `show_dialog` does carry it, so the
  arm is one argument away rather than unreachable. Not taken here: the arm also wants
  `toolCount`, which `install`'s loop discards, and rearranging that loop is `install`'s work
  and not the row's.
* **The toolbar block**, `install:166-183`, and the status line, `install:207-209`. The first
  is the macro-tool slots, a mechanism `command_survey.MECHANISM_NAMES` declares; the second
  is `IJ.showStatus` on the string *"N macros installed"*, which PyFiji could write and does
  not, because it is inside a method this ticket did not widen.
* **The `instance` static, `install:184-187`.** ij1 keeps the macro names on the *installer
  object* and `IJ.runPlugIn` builds a fresh one per click, so installing a second file
  replaces the set `isMacroCommand` answers from — and, when the new file declares nothing,
  deliberately does **not**, because `:184` is guarded on `nMacros>0`. PyFiji merged the
  object's list and the static into one module-level list (`menus.macro_names`), which
  predates this row, so a second `Install...` **appends** where ij1 replaces. Named rather
  than repaired: the statement that decides it lives in `install`'s body, and PyFiji has no
  second structure for it to write.
"""

from __future__ import annotations

import io
import re

from pyfiji.ij1 import menus
from pyfiji.ij1.ij import IJ

#: `MacroInstaller.MACROS_MENU_COMMANDS`, `:22` — *"number of commands in Plugins>Macros
#: submenu"*. **Exactly the size of `IJ_Props.txt`'s `macros` family**: `macros01` through
#: `macros07`, the last of which is `-`. So `reset_menu` below trims back to the props
#: rows and nothing else, and the constant is a hard-coded copy of a count the props file
#: owns — change the family and ij1 starts deleting real rows.
MACROS_MENU_COMMANDS = 7

#: `MacroInstaller.commandPrefix`, `:30`. Every shortcut this module registers is stored
#: with a `^` in front of the label, which is how `Executer` tells a macro shortcut from a
#: menu one. `docs/wayfinder/startup-line-reference.tsv` measures ij1's own table as
#: `74 -> ^Save As JPEG... [j]`.
COMMAND_PREFIX = "^"

#: `showDialog:387`'s title, and it is also the **macro key** `OpenDialog`'s three-argument
#: constructor looks up (`OpenDialog.java:70`). That constructor has no `path=` fallback, so
#: an options string that does not spell `Install Macros=` puts a real file dialog on screen —
#: which is what `command-effects.tsv:375` measured and what `ij1/macro_runner.py`'s module
#: docstring reads against this row's sibling.
DIALOG_TITLE = "Install Macros"

#: `showDialog:391`, the two suffixes a file must carry. The test is `endsWith` on the **file
#: name** the dialog returned, so a directory ending `.txt` is irrelevant and a file with no
#: extension is refused.
MACRO_EXTENSIONS = (".txt", ".ijm")

#: `:42`, `private static String defaultDir, fileName` — two **statics**, so the dialog opens
#: where it opened last and on the name chosen last, for the whole session. Module-level here
#: for `contrast_enhancer._g_saturated`'s reason: ij1's are statics and only `showDialog`
#: reads or writes them (`:386`, `:394-395`), so they are this dialog's memory between clicks
#: and nothing else touches them.
_default_dir: str | None = None
_file_name: str | None = None


def default_dir() -> str | None:
    """`defaultDir`, `:42` — a reader, so a test can assert where the dialog would open."""
    return _default_dir


def file_name() -> str | None:
    """`fileName`, `:42`. ij1 also exposes it through `getFileName` (`:545-547`) and lets the
    Script Editor write it through `setFileName` (`:540-543`); neither caller exists here, so
    this is the reader alone."""
    return _file_name


def reset() -> None:
    """NOT ij1's — there is no way to clear these in ij1, because a JVM is one session.

    Two module-level slots that survive between tests are two ways for one test to decide
    another's outcome; `open_dialog.reset` carries the same shape for the same reason.
    """
    global _default_dir, _file_name

    _default_dir = None
    _file_name = None


#: The declaration ij1's lexer recognises. `macro` at the start of a statement followed by
#: a double-quoted name; ij1 allows any whitespace between the two (`Tokenizer`), so this
#: does too.
_MACRO_DECL = re.compile(r'(?:^|[;{}\s])macro\s+"([^"]*)"', re.MULTILINE)

#: The listener this class attaches to every popup row it builds: `mi.addActionListener(this)`
#: (`MacroInstaller.java:317`), where a props-built row gets `ij` instead
#: (`menus.LISTENER_IMAGEJ`). **The two are what `#65` measured per row**, and the reason
#: all 13 of Fiji's popup rows reported this one is that this class's `installPopupMenu`
#: had thrown the props rows away. See `menus.MenuItem.listener`.
LISTENER = "ij.plugin.MacroInstaller"

#: `newMenu(name, array)` as it appears in a macro file. **A scan where ij1 has an
#: interpreter** — see `menu_declarations` for why that is a wider divergence than
#: `macro_names`' and what bounds it.
_NEW_MENU_DECL = re.compile(
    r'newMenu\s*\(\s*"([^"]*)"\s*,\s*newArray\s*\((.*?)\)\s*\)', re.DOTALL)

#: One string literal inside a `newArray(...)`. Anything that is not a literal — a
#: variable, a concatenation, a call — is **not** matched, and `menu_declarations` refuses
#: the whole declaration rather than dropping the element: a popup silently one row short
#: is the failure mode `measuring.md` calls a filter becoming a silence.
_ARRAY_ELEMENT = re.compile(r'\s*"([^"]*)"\s*')


def strip_comments(text):
    """`//` to end of line and `/* … */`, outside string literals — the one piece of
    `Tokenizer`'s job that changes an answer here.

    **Found by measurement, not by reading.** A regex over Fiji's own
    `StartupMacros.fiji.ijm` finds **15** declarations where the tokeniser finds 14: line
    30 is `// macro "AutoRunAndHide"`, a commented-out example. The rows were unaffected —
    `AutoRunAndHide` starts with `AutoRun`, so `install` decrements the count and adds no
    item — but `Menus.nMacros` came out one high, and that number is on screen in the
    startup line. So the gap between a scan and a lexer is not hypothetical, and this is
    the part of it worth closing without an interpreter.

    String tracking is why this is a loop rather than a second regex: `"http://x"` holds a
    `//` that starts no comment, and a macro file full of URLs is not unusual.
    """
    out = []
    i = 0
    n = len(text)
    in_string = False
    while i < n:
        c = text[i]
        if in_string:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == '"':
                in_string = False
            i += 1
            continue
        if c == '"':
            in_string = True
            out.append(c)
            i += 1
            continue
        if text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j            # keep the newline: it is a statement break
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            out.append(" ")                  # a block comment separates two tokens
            i = n if j < 0 else j + 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def macro_names(text):
    """Every `macro "name"` this file declares, in source order — PyFiji's stand-in for
    `install()`'s walk over `Program.getCode()` (`Menus`' side sees only the names).

    See this module's docstring for why a scan rather than a tokeniser, and `strip_comments`
    for the one difference between them that was measurable.
    """
    return _MACRO_DECL.findall(strip_comments(text))


def menu_declarations(text):
    """Every `newMenu("name", newArray("a", "b", …))` this file declares — PyFiji's
    stand-in for `Program.getMenus()`, the `Hashtable` `installPopupMenu` reads.

    Returns `{name: [command, …]}`, in source order, and **skips any declaration whose
    array is not all string literals** (see below).

    **This is a wider divergence than `macro_names`', and worth being exact about why.**
    That one substitutes a regex for ij1's *lexer*: ij1 walks a token array and PyFiji
    scans text, and the gap is confined to which `macro "…"` strings are seen.
    This one substitutes a regex for ij1's **interpreter**. `newMenu` is a macro
    *function* (`Functions.java:4837-4849`), and the `Hashtable` it fills is filled by
    running the program's global variable block:

        if (pgm.hasVars() && pgm.macroCount()>0 && pgm.getGlobals()==null)
            new Interpreter().saveGlobals(pgm);          // MacroInstaller.java:90-91

    So in ij1 `var pmCmds = newMenu(...)` is *evaluated*, and its arguments could be
    anything an expression can be — a variable, a concatenation, a `getDirectory` call.
    A scan can only read the literal case.

    What bounds it is that the literal case is the one that exists, and the refusal is
    visible rather than silent:

    * **Fiji's own file is literal**, all thirteen elements
      (`macros/StartupMacros.fiji.ijm:63-66`), and `docs/wayfinder/startup-macros.tsv`
      records the file this is read from.
    * **ij1's own bundled `StartupMacros.txt` declares no `newMenu` at all**, so the
      props-built popup is what a stock install shows — which is `menus.install_popup_menu`,
      already built.
    * **A declaration this cannot read is dropped whole, not partly.** An element that is
      not a literal makes the whole name absent from the dictionary, so
      `install_popup_menu` below takes its `commands==null` branch and **leaves ij1's
      props-built rows standing** — the same thing ij1 does when the tokeniser finds no
      such menu. A popup missing one row would look like a measurement; a popup that is
      still the props one is a state ij1 has.

    The interpreter is the same ticket that would make these rows *run*, so both halves
    of the gap close together.
    """
    out = {}
    for name, body in _NEW_MENU_DECL.findall(strip_comments(text)):
        elements = body.split(",")
        matched = [_ARRAY_ELEMENT.fullmatch(e) for e in elements]
        if not all(matched):
            continue
        out[name] = [m.group(1) for m in matched]
    return out


def install_popup_menu(name, declarations):
    """`MacroInstaller.installPopupMenu(String, Program)`, `MacroInstaller.java:306-323`.

        Hashtable h = pgm.getMenus();          if (h==null) return;
        String[] commands = (String[])h.get(name);   if (commands==null) return;
        PopupMenu popup = Menus.getPopupMenu();      if (popup==null) return;
        popup.removeAll();
        for (int i=0; i<commands.length; i++) {
            if (commands[i].equals("-")) popup.addSeparator();
            else { MenuItem mi = new MenuItem(commands[i]); mi.addActionListener(this); popup.add(mi); }
        }

    **`removeAll()` is the whole finding about `IJ_Props.txt`'s `popup` family.** ij1
    builds that popup from the props file at `ImageJ.java:164` and this method throws it
    away at `:193`, four statements later — so the eleven props entries are live code
    reaching a live method, and dead only because Fiji ships a `StartupMacros` that
    declares a `Popup Menu`. Three guards precede it and each names a real state: no
    `newMenu` anywhere in the file, no `newMenu` by *this* name, and no popup installed
    yet. In all three the props rows stand.

    Returns the rows added, or `[]` when a guard fired — which the caller ignores, exactly
    as ij1's `void` does. What it must **not** do is add a row to `Plugins ▸ Macros`: the
    `Popup Menu` declaration is counted in `nMacros` and shows nowhere, which is the
    asymmetry `install`'s docstring is about.

    Every row's listener is **this class** rather than `ij`, and that is not decoration:
    it sends a click to `MacroInstaller.actionPerformed` (`:549-563`), which starts a
    `MacroRunner` on the file's own `macro "Popup Menu"` block with the label as its
    argument — not to `Executer`. `popup_action_performed` below is that path.
    """
    from pyfiji.ij1 import menus

    commands = declarations.get(name)                                # :308-310
    if commands is None:
        return []
    popup = menus.popup_menu()                                       # :311
    if popup is None:
        return []                                                    # :312
    popup.remove_all()                                               # :313
    rows = []
    for command in commands:                                         # :314
        if command == "-":
            rows.append(popup.add_separator())                       # :315-316
        else:
            # `:318-320` — `new MenuItem(cmd)`, `addActionListener(this)`, `popup.add(mi)`.
            rows.append(popup.add(menus.MenuItem(command, listener=LISTENER)))
    return rows


def popup_action_performed(cmd):
    """`MacroInstaller.actionPerformed`'s popup arm, `MacroInstaller.java:549-563`.

        String cmd = evt.getActionCommand();
        ImageJ.setCommandName(cmd);
        MenuItem item = (MenuItem)evt.getSource();
        if (item.getParent() instanceof PopupMenu) {
            for (...) if (macroNames.get(i).equals("Popup Menu")) {
                new MacroRunner(pgm, macroStarts.get(i), "Popup Menu", cmd);
                return; }
        }
        instance.runMacro(cmd);

    **Every row of the popup this class built comes here, and none of them reaches
    `Executer` directly.** The `MacroRunner` runs the file's own `macro "Popup Menu"`
    block with the clicked label as `getArgument()`, and Fiji's block is four lines: a
    `showMessage` for `Help...` and `run(cmd)` for everything else. So the label is
    dispatched by a macro, which is why **all** of these rows wait on the interpreter and
    not only the two with no command-table entry.

    **Shortcutting it to `do_command(label)` would be wrong on a row ij1 was careful
    about.** The macro's `run(cmd)` is `IJ.run`, and `IJ.run` opens with
    `command = convert(command)` (`IJ.java:322`, `:343-375`) — a 30-entry rename table
    holding, among others, `"Capture Screen " → "Capture Screen"`. That entry exists
    *for this popup*: the macro file's own label carries a trailing space
    (`docs/wayfinder/command-inventory.tsv`, `<popup>` idx 7) and the bar's does not, so
    the row works only because the path it takes repairs it. A click on the bar takes
    `Executer(cmd, imp)` (`ImageJ.java:383`), which never calls `convert`. Two paths, and
    the difference is measurable on that one row — which is the argument for naming the
    mechanism instead of borrowing the other path. `IJ.convert`'s table is a further named
    absence; it arrives with `IJ.run`, not here.

    `MacroRunner`'s own first act for this name is to pin the image the popup was raised
    over (`MacroRunner.java:149-158`, `setTempCurrentImage`), the same thing
    `ImageJ.actionPerformed` does for a props-built row by passing `imp` to `Executer` —
    so both arms agree that a popup command acts on *that* canvas's image rather than on
    whatever window is current.
    """
    from pyfiji.ij1 import menus
    from pyfiji.ij1.executer import LADDER_GAPS, NeedsMechanism

    # `:551` — `ImageJ.setCommandName(cmd)`, not transcribed and named rather than stubbed.
    # `ImageJ.commandName` has exactly one reader in the whole tree,
    # `Functions.java:1647`'s `getInfo("command.name")` macro function, so the only thing
    # it can change is what a *macro* sees — the interpreter again, and the same ticket.
    if "Popup Menu" in menus.macro_names():                          # :554-561
        # `new MacroRunner(pgm, macroStarts.get(i), "Popup Menu", cmd)`. PyFiji keeps the
        # names and not the program — `macro_names` is the whole of what survives the
        # scan — so this is the gap, named. Same sentence as `else_branch`'s first rung,
        # deliberately: one interpreter serves both, and two spellings would read as two
        # gaps in the survey.
        return NeedsMechanism().run(LADDER_GAPS["macro"])
    # `:562` — `instance.runMacro(cmd)`, which is the same interpreter by another door.
    # Reachable only for a popup this class built whose `Popup Menu` declaration has since
    # gone from `macroNames`, i.e. after a second file was installed over the first.
    return NeedsMechanism().run(LADDER_GAPS["macro"])


def is_macro_command(cmd):
    """`MacroInstaller.isMacroCommand`, `MacroInstaller.java:482-492` — *"Returns 'true' if
    the macro command 'name' exists."*

        if (instance==null) return false;
        if (name.startsWith(commandPrefixS)) name = name.substring(1);
        for (...) if (name.equals(instance.macroNames.get(i))) return true;
        return false;

    **This docstring named the wrong method for four tickets**, and
    [#320](https://github.com/aseeber/PyFiji/issues/320) is where it was read. It said
    *"`MacroInstaller.runMacroCommand`'s lookup, `MacroInstaller.java:505-517`, without the
    run"* — and ij1 declares that lookup-without-the-run itself, three lines below
    `runMacroCommand` (`:466-479`) and under the name this function already had. So the
    transcription was right, its citation was 39 lines off, and its *sentence* described
    reinventing a method ij1 ships. `tools/range_citations.py` had measured the span as wrong
    since [#235](https://github.com/aseeber/PyFiji/issues/235) and could not see the second
    half: an oracle that asks whether a range points into the method named beside it has
    nothing to say about a *better* method one screen away.

    The two ij1 methods are identical but for the body of the `if`: `runMacroCommand` starts
    a `MacroRunner` on the match (`:473-474`) and this one returns `true`. PyFiji has the
    second and refuses the first — `popup_action_performed` above is where that refusal is.

    **`instance` is a single static `MacroInstaller`** (`:43`), set at `:184-187` only when
    a file installed at least one macro — so before any file is read this returns false for
    everything, which is what makes the first rung of `Executer`'s ladder cheap.
    `menus.macro_names()` being empty is the same condition.

    The `^` strip is why a keyboard shortcut and a click reach the same row: the shortcut
    table stores `^Save As JPEG... [j]` and the menu delivers `Save As JPEG... [j]`.
    """
    if cmd.startswith(COMMAND_PREFIX):                               # :485-486
        cmd = cmd[1:]
    return cmd in menus.macro_names()                                # :487-491


def is_tool(name):
    """`install()`'s `isTool`, `MacroInstaller.java:102`.

        boolean isTool = name.contains("-") && (name.contains("Tool")||name.contains("tool"));

    **A hyphen and the word Tool**, because a tool declaration carries its icon after a
    `-`: `"Pencil Tool - C037L494f…"`. Two consequences worth having in one place:

    * **ij1's own bundled `macros/StartupMacros.txt` adds no menu row at all.** Its four
      macros are `Developer Menu Built-in Tool`, `Brush Built-in Tool`,
      `Flood Filler Built-in Tool` and `Arrow Built-in Tool` — and the hyphen this tests
      for is the one in **`Built-in`**, not an icon separator. So all four are tools by
      this rule and none reaches the menu. That is what makes
      `install_startup_macro_set`'s fallback rung invisible on screen rather than wrong.
    * **A macro named `-` is not a tool** — no `Tool` in it — so it takes the row branch,
      and AWT draws `new MenuItem("-")` as a separator. Fiji's file declares exactly one
      (`StartupMacros.fiji.ijm:244`, `macro "-" {} //menu divider`), which is the
      separator the measurement records at `Plugins ▸ Macros` idx 8 and the reason that
      submenu has **five** new items where the ticket said four rows.
    """
    return "-" in name and ("Tool" in name or "tool" in name)


def install(text, macros_menu=None):
    """`MacroInstaller.install()`, `MacroInstaller.java:70-209` — the menu half.

    Returns `(rows, n_macros)`: the `MenuItem`s added, and ij1's `count`, which is
    `nMacros` (`:165`) and feeds the startup line.

    ij1's loop, once the token walk has yielded a name:

        if (!isTool && !name.contains("Tool Options")) count++;
        macroNames.add(name);
        if (isTool)                              → toolbar slot
        else if (name.startsWith("AutoRun"))      → run it, count--
        else if (name.equals("Popup Menu"))       → installPopupMenu
        else if (!name.endsWith("Tool Selected")) → addShortcut, then a row

    **`count++` happens before the branch and `AutoRun` alone undoes it** (`:123-124`), so
    `Popup Menu` is counted and produces no row while `AutoRun` is neither counted nor
    shown. That asymmetry is why `Menus.nMacros` and the row count are different numbers
    and neither is wrong.

    Four of those five arms belong to other tickets and are named rather than stubbed:
    the toolbar slots are `Toolbar.addMacroTool`'s, `AutoRun` needs an interpreter,
    `installPopupMenu` is [#72](https://github.com/aseeber/PyFiji/issues/72)'s, and
    `"… Tool Selected"` is a tool callback with no row by construction.

    `resetMenu` (`:212-223`) runs **before the first row and once**, trimming the submenu
    back to `MACROS_MENU_COMMANDS`; here that is a no-op on a freshly built tree and the
    whole mechanism when a second file is installed over a first, which is what
    `Plugins ▸ Macros ▸ Install...` does.

    The `nMacros==0 && toolCount==0` fallback (`:191-206`) adds one row named after the
    *file* — reachable only for a file declaring nothing, and left out with its reason:
    it needs `fileName`, which `installFile` sets and this signature does not carry.
    """
    if macros_menu is None:
        macros_menu = menus.macros_menu()                            # :229
    rows = []
    count = 0
    menu_reset = False
    # `:91-92` — `if (pgm.hasVars() && pgm.macroCount()>0 && pgm.getGlobals()==null)
    # new Interpreter().saveGlobals(pgm)`, which is what fills `Program.menus` by
    # *evaluating* the file's `newMenu(...)` calls. PyFiji scans for them instead; the
    # divergence is `menu_declarations`', and it is read once here rather than per name so
    # the guard order below stays ij1's.
    declarations = menu_declarations(text)
    for name in macro_names(text):                                   # :94-101
        if not is_tool(name) and "Tool Options" not in name:
            count += 1                                               # :103-104
        menus.macro_names().append(name)                              # :106
        if is_tool(name):
            # `:109-110` — `tools.add(name)`, then `Toolbar.addMacroTool` at `:166-183`.
            # The toolbar's custom slots are not on map #64; a tool declares no menu row.
            continue
        if name.startswith("AutoRun"):                               # :111
            # `:112-124` — `new MacroRunner(...)` runs it, on this thread or another.
            # PyFiji has no interpreter, so nothing runs; `count--` still happens,
            # because it is what keeps `AutoRun` out of `nMacros`.
            count -= 1                                               # :124
            continue
        if name == "Popup Menu":                                     # :125
            # `:126` — `installPopupMenu(name, pgm)`. Counted above and never a row in
            # `Plugins ▸ Macros`, which is ij1's behaviour and not an omission here: the
            # rows it adds go to `Menus.getPopupMenu()` instead.
            install_popup_menu(name, declarations)                   # :126
            continue
        if name.endswith("Tool Selected"):                           # :127
            continue
        if macros_menu is None:
            continue                                                 # :128, the null guard
        if not menu_reset:
            reset_menu(macros_menu)                                  # :133, :156
            menu_reset = True
        add_shortcut(name)                                           # :129
        pos = name.find(">")                                         # :130
        if name.startswith("<") and pos > 1:                         # :131-132
            rows.append(_add_to_sub_menu(macros_menu, name, pos))    # :134-154
            count += 1                                               # :152, a new submenu
        else:
            rows.append(macros_menu.add(menus.MenuItem(name)))       # :157
    return rows, count                                               # :165


def _add_to_sub_menu(macros_menu, name, pos):
    """`install()`'s `inSubMenu` arm, `MacroInstaller.java:134-154`.

    `<Parent>Child` puts `Child` under a submenu called `Parent`, created on first use and
    found afterwards by `Menu.getName()` — **not** by its label, and the two differ here
    because `setName` and `setLabel` are separate calls (`:139-140`, `:147-148`). Fiji's
    own file declares none of these, so the arm is transcribed and unexercised by the
    measurement; the fixture is where it can be driven.

    The `count++` for a newly created submenu is the caller's, because it is the one line
    in this arm that changes `nMacros`.
    """
    parent_str = name[1:pos].strip()                                 # :136
    child_str = name[pos + 1:].strip()                               # :137
    item = menus.MenuItem(child_str, action_command=name)            # :138-140
    for existing in macros_menu.items:                               # :141-145
        if isinstance(existing, menus.Menu) and existing.label == parent_str:
            return existing.add(item)                                 # :154
    sub_menu = menus.Menu(parent_str)                                 # :147-148
    macros_menu.add(sub_menu)                                         # :151
    return sub_menu.add(item)                                         # :154


def reset_menu(macros_menu):
    """`MacroInstaller.resetMenu`, `MacroInstaller.java:212-222` — trim to the props rows.

        int itemCount = macrosMenu.getItemCount();
        int baseCount = isPluginsMacrosMenu ? MACROS_MENU_COMMANDS : Editor.MACROS_MENU_ITEMS;
        if (itemCount>baseCount)
            for (int i=itemCount-1; i>=baseCount; i--) macrosMenu.remove(i);

    So installing a second macro set **replaces** the first's rows rather than appending,
    and the floor is `IJ_Props.txt`'s `macros` family. `Editor.MACROS_MENU_ITEMS` is the
    other base count, for the editor's own Macros menu, and PyFiji has no editor — the
    `isPluginsMacrosMenu` flag it selects on is `macrosMenu==Menus.getMacrosMenu()`
    (`:88-89`), which is the only case that exists here.
    """
    while macros_menu.item_count > MACROS_MENU_COMMANDS:              # :215-221
        macros_menu.remove(macros_menu.item_count - 1)


def add_shortcut(name):
    """`MacroInstaller.addShortcut`, `MacroInstaller.java:336-382` — the bracket, again.

    A macro's accelerator is written into its **name** — `"Save As JPEG... [j]"` — and
    unlike `addPluginItem` (`Menus.java:529-537`) **this method does not strip it**. That
    is why the label on screen keeps its bracket where every props row's does not, and it
    is measured: `docs/wayfinder/command-inventory.tsv` has `Save As JPEG... [j]` as the
    whole label.

    ij1's rules, in order:

    * no `[` at all, or `]` no further than one past it → no shortcut (`:338-343`)
    * a shortcut longer than one character is upper-cased (`:346-347`)
    * longer than 3, or longer than 1 and not starting `F`, `N` or `&` → rejected
      (`:348-349`), so `F1`-`F12`, the numeric keypad and `&`-doubled digits are the only
      multi-character forms
    * **a one-character shortcut goes in a SEPARATE table** (`:362-368`) —
      `Menus.getMacroShortcuts()`, *"to avoid conflicts with ImageJ menu shortcuts"*. The
      consequence is that `[j]` on a macro and `Ctrl+J` on
      `Plugins ▸ Macros ▸ Interactive Interpreter...` coexist, and the measurement shows
      both.
    * anything else goes in `Menus.getShortcuts()` and **loses to an existing entry**
      (`:373-382`), collecting into `shortcutsInUse` for a dialog rather than overwriting.

    Both tables store `commandPrefix + name`, i.e. `^` then the label including the
    bracket.
    """
    index1 = name.find("[")
    if index1 == -1:
        return                                                       # :339-340
    index2 = name.rfind("]")
    if index2 <= index1 + 1:
        return                                                       # :342-343
    shortcut = name[index1 + 1:index2]                               # :344
    length = len(shortcut)
    if length > 1:
        shortcut = shortcut.upper()                                  # :346-347
    if length > 3 or (length > 1 and shortcut[0] not in "FN&"):
        return                                                       # :348-349
    both_num_keys = shortcut.startswith("&")                         # :350
    if both_num_keys:                                                # :351-354
        shortcut = shortcut.replace("&", "")
        length = len(shortcut)
    code = menus.shortcut_code(shortcut)                             # :355
    if code == 0:
        return                                                       # :356-357
    # `:358-359` — `if (nShortcuts==0) removeShortcuts()`, which drops every `^`-prefixed
    # entry a previous macro set left behind. Nothing here installs twice yet; when
    # `Plugins ▸ Macros ▸ Install...` does, this is the line that makes it a replacement.
    if length == 1 or shortcut in ("N+", "N-"):                      # :362
        menus.macro_shortcuts()[code] = COMMAND_PREFIX + name        # :363-364
        if not both_num_keys:
            return                                                   # :366-367
    if both_num_keys:                                                # :369-372
        code = menus.shortcut_code("N" + shortcut)
    if menus.shortcuts().get(code) is not None:                      # :373-380
        return                        # `shortcutsInUse`; the existing entry wins
    menus.shortcuts()[code] = COMMAND_PREFIX + name                  # :381


#: `showDialog`'s bad-extension notice, `MacroInstaller.java:392` — **and the title is not
#: `DIALOG_TITLE`.** The `OpenDialog` two lines up is captioned `Install Macros` and this box
#: is captioned `Macro Installer`, which is the class's name with a space; one method, two
#: captions, and ij1 spells both literally. The body's lone space before the full stop is
#: ij1's too (`"...\\".ijm\\" ."`), kept because a transcription that tidied it would change
#: what a windowed run shows. Named as of
#: [#509](https://github.com/aseeber/PyFiji/issues/509), which replaced
#: `NOT_TRANSCRIBED["message"]` with the call it was describing.
MESSAGE_TITLE = "Macro Installer"
BAD_EXTENSION_MESSAGE = 'File name must end with ".txt" or ".ijm" .'


def show_dialog():
    """`MacroInstaller.showDialog`, `MacroInstaller.java:385-398` — ask for the file.

        if (defaultDir==null) defaultDir = Menus.getMacrosPath();
        OpenDialog od = new OpenDialog("Install Macros", defaultDir, fileName);
        String name = od.getFileName();
        if (name==null) return null;
        String dir = od.getDirectory();
        if (!(name.endsWith(".txt")||name.endsWith(".ijm"))) { IJ.showMessage(...); return null; }
        fileName = name; defaultDir = dir;
        return dir+name;

    Returns the path, or `None` for a cancel — which is `name` staying null and is the only
    thing a cancel is here, as `open_dialog.OpenDialog._open` already says.

    **The three-argument constructor, and it is what makes this row's committed cell a
    `THREW`.** `OpenDialog.with_default_dir` reads a **title**-keyed macro option and nothing
    else (`OpenDialog.java:70`), where the two-argument constructor `ij.plugin.Macro_Runner`
    uses falls back to `path=` (`:41`). So under the sweep's one options string this row
    reached a real dialog and its sibling did not; `docs/wayfinder/macros-rows.md` §3 reads
    the pair.

    **`:390`'s `getDirectory()` is below `:388`'s `getFileName()` and that order is
    load-bearing**, though not here: `OpenDialog.getDirectory` *writes* the static `lastDir`
    on every call including one that returns null, and `getFileName` writes `lastName` only
    on success (`open_dialog.py:408-436`). Reading them the other way round would leave the
    application's idea of the last directory moved by a cancel. ij1 returns before the
    directory read on a cancel, so it does not.

    **The bad-extension arm is transcribed as of
    [#509](https://github.com/aseeber/PyFiji/issues/509)**, and it used to read *"refuses by
    name rather than being dropped — `contrast_enhancer.NOT_TRANSCRIBED['message']`'s shape,
    and a raise at the site rather than an entry in `MENU_GAPS`, which would price the whole
    row at a dialog it needs only when somebody picks the wrong file."* The last clause is why
    this landing cost the row nothing: the refusal was never in a gap table, so building
    `ij.show_message` turned it into `:392` and `:393` with no declaration to move.
    """
    from pyfiji.ij1 import open_dialog

    global _default_dir, _file_name

    if _default_dir is None:                                         # :386
        _default_dir = menus.macros_path()                           # :386
    od = open_dialog.OpenDialog.with_default_dir(                    # :387
        DIALOG_TITLE, _default_dir, _file_name)
    name = od.get_file_name()                                        # :388
    if name is None:                                                 # :389
        return None                                                  # :389
    directory = od.get_directory()                                   # :390
    if not name.endswith(MACRO_EXTENSIONS):                          # :391
        IJ.show_message(MESSAGE_TITLE, BAD_EXTENSION_MESSAGE)        # :392
        return None                                                  # :393
    _file_name = name                                                # :395
    _default_dir = directory                                         # :396
    return directory + name                                          # :397


def open_file(path):
    """`MacroInstaller.open`, `MacroInstaller.java:400-419` — read the file, or report.

        if (path==null) return null;
        try { ...BufferedReader(new FileReader(path)); read every line, append "\\n"... }
        catch (Exception e) { IJ.error(e.getMessage()); return null; }

    **ij1 re-joins the lines with `\\n` rather than returning the file**, so a CRLF file
    arrives at the tokeniser with its carriage returns gone and a file with no final newline
    gains one. Reproduced by reading in text mode and re-joining, which is the same
    normalisation Python's universal newlines already performs on the first half.

    **THE CHARSET IS THE JVM'S DEFAULT AND NOT LATIN-1**, and correcting that is
    [#320](https://github.com/aseeber/PyFiji/issues/320)'s smallest finding. `FileReader`
    takes no charset argument, so `:404` decodes with whatever `file.encoding` is — on the
    target install, a Java 8 on Windows (`docs/wayfinder/command-effects-env.tsv:3` measures
    `1.8.0_322`), that is the ANSI code page and not ISO-8859-1.
    `menus.install_startup_macro_set` read its file as `latin-1` and cited this method for
    it; the citation was lifted from the *other* door onto the same kind of file,
    `Macro_Runner.runMacroFile:135`, which does spell `ISO8859_1`. Two doors, two decodings,
    and that is ij1's rather than a transcription artefact.

    PyFiji reads `latin-1` at both doors and says so rather than reading the machine's own
    code page: a decoder chosen by the desktop's locale would make this function's answer a
    property of whoever ran it, which is the one thing a transcription may not be. The two
    agree on ASCII, and nothing in this repo measures them anywhere else — no committed cell
    has a non-ASCII macro file in it.

    `IJ.error` on a failure rather than a raise, because ij1's `catch` swallows the exception
    and returns null: `run` then does nothing, which is a **different** outcome from a row
    that refuses. `ij.IJ.error` stores the message and logs it (`ij.py:816-878`).
    """
    from pyfiji.ij1.ij import IJ

    if path is None:                                                 # :401
        return None                                                  # :401
    try:                                                             # :402
        with io.open(path, encoding="latin-1") as handle:            # :404
            lines = handle.read().splitlines()                       # :405-411
    except OSError as exc:                                           # :415
        IJ.error(str(exc))                                           # :416
        return None                                                  # :417
    return "".join(line + "\n" for line in lines)                    # :410, :413


class MacroInstaller:
    """MacroInstaller, MacroInstaller.java:17-586 — *"implements the Plugins/Macros/Install
    Macros command"*, and the one row of `Plugins ▸ Macros` that runs.

    A class here, where the rest of this module is functions, because `executer` registers a
    **factory**: `COMMANDS[label]` is `(factory, argument)` and `Executer` calls
    `factory().run(arg)`. ij1's object has eleven instance fields and PyFiji's has none —
    everything ij1 keeps per installer is either module state above (`_default_dir`,
    `_file_name`) or, for `macroNames`, `menus.macro_names`, which this module's docstring
    records as a merge of two ij1 structures into one.
    """

    def run(self, path):
        """MacroInstaller.run(String path), MacroInstaller.java:52-68.

            if (path==null || path.equals("")) path = showDialog();
            if (path==null) return;
            openingStartupMacrosInEditor = path.indexOf("StartupMacros")!=-1;
            String text = open(path);
            if (text!=null) {
                String functions = Interpreter.getAdditionalFunctions();
                if (functions!=null) { ...concatenate... }
                install(text);
            }

        `IJ_Props.txt:385`'s `macros01` is a bare class name, so `arg` is `""` and the dialog
        always opens — the `path!=null` arm exists for `IJ.run("Install...", "path=…")` and
        for the Script Editor, neither of which reaches this method in PyFiji.

        **`openingStartupMacrosInEditor` (`:56`) is not carried**, and it is dead for this
        row by construction: its one reader is `install:112`'s `AutoRun` guard, and PyFiji's
        `install` does not run an `AutoRun` macro at all — it decrements `count` and
        continues. The field exists so that opening `StartupMacros.ijm` *in the editor* does
        not fire its `AutoRun`; with no editor and no interpreter there are two reasons it
        cannot matter, and a field with neither reader would be state pretending to be a
        mechanism.

        **`Interpreter.getAdditionalFunctions` (`:59`) is always null here, and that is a
        proof rather than a guess.** Its only writer in the whole of `ij/` is
        `MacroInstaller.installLibrary:269`, which this module's docstring already records as
        absent — so the concatenation at `:60-65` cannot be entered by any PyFiji path. Named
        rather than stubbed, `CONTEXT.md`'s twelfth caution: a branch transcribed with a
        comment saying it is reachable would be the untrue part.
        """
        if path is None or path == "":                               # :53
            path = show_dialog()                                     # :54
        if path is None:                                             # :55
            return                                                   # :55
        # `:56` — `openingStartupMacrosInEditor`, and `:59-65` — the additional functions.
        # Both named in this docstring; neither has a reader in PyFiji.
        text = open_file(path)                                       # :57
        if text is not None:                                         # :58
            install(text)                                            # :66


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers — `IJ_Props.txt:385`'s `macros01`, whose value is the
#: bare class name `ij.plugin.MacroInstaller`, so the argument is the empty string and `run`
#: takes its dialog arm.
#:
#: **`Plugins ▸ Install... ` is a different row**, one trailing space away and backed by
#: `ij.plugin.PluginInstaller` — `command-inventory.tsv` has both, and `macro-fork.tsv:410`
#: is the other one. A label that differs from another only in whitespace is the kind
#: `executer._claim` exists to keep honest: two modules claiming one label raises rather than
#: overwriting, and these two strings are not equal.
#:
#: **No `BUILT_LABELS`**: `executer.is_built` reads that declaration only from a module
#: registering more than one label, and this one registers one.
MENU_ROWS = {
    "Install...": "",                                    # IJ_Props.txt:385 macros01
}

#: The factory `executer.register` stores beside each label of `MENU_ROWS`.
MENU_COMMAND = MacroInstaller
