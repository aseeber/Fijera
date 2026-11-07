"""TRANSCRIPTION — ij/plugin/Hotkeys.java, the seven rows of `Plugins ▸ Shortcuts`.

`Hotkeys` is the class behind every row of that submenu bar one: `IJ_Props.txt`'s
`shortcuts01`, `02`, `03` and `05` are `ij.plugin.Hotkeys("install")`, `("install2")`,
`("remove")` and `("list")`, and `shortcuts04` is `ij.plugin.CommandLister("shortcuts")`,
which is [#338](https://github.com/aseeber/PyFiji/issues/338)'s row and not this class's.
The other three rows are the **install's** — `plugin00`, `plugin01` and `plugin02` of the
team's `IJ_Prefs.txt`, read back by `Menus.installPlugins` at startup as `*Z Project...`,
`*Tile` and `*PNG...`, each an `ij.plugin.Hotkeys("<a command name>")`
(`docs/wayfinder/ij-prefs-audit.md:31-33`).

WHAT #306 FOUND: THREE OF THE SEVEN ROWS ARE NOT THIS CLASS'S BEHAVIOUR
======================================================================
`run`'s ladder is four `equals` tests and an `else`, and the `else` is two lines:
`new Executer(arg); e.run();`. So a row installed by `Add Shortcut...` is a **label
bound to another label**, and everything it does is the other row's. The effect
reference says so rather than this docstring inferring it: `*Z Project...`
(`command-effects.tsv:386`) recorded `nimg=2>3`, `titles=…|MAX_s.tif` and
`img.px=d3ad2131>e37aeaca` — `Image ▸ Stacks ▸ Z Project...`'s own cell; `*PNG...`
(`:388`) wrote `o.tif` as PNG bytes; and `*Tile` (`:387`) moved one image window and
nothing else. Three rows, three target commands, and not one observable that belongs to
`Hotkeys`.

That is why those three are declared through `MENU_ANY_ARGUMENT` below rather than
through a `MENU_ROWS` table: their label *and* their argument come out of an install,
which is the one shape `executer.ANY_ARGUMENT` exists for
([#181](https://github.com/aseeber/PyFiji/issues/181)). `*Z Project...` runs end to end
here, because `Z Project...` is built. `*PNG...` reaches `Executer` and is refused by
**its target row's** ruling — `ij.plugin.filter.Writer("png")` — which
`executer.report_shortfall` says in the shape
[#99](https://github.com/aseeber/PyFiji/issues/99) built for exactly this: *the sentence
names the raiser when that is not the row*. Counting it as unbuilt would put one gap in
the backlog twice.

**`*Tile` stopped being one of those and nothing here changed to make it so.**
[#326](https://github.com/aseeber/PyFiji/issues/326) built `ij.plugin.WindowOrganizer`'s
four arms, so this row now moves windows end to end for the second of the three — and the
whole of what that demonstrates is the claim above it: a label whose behaviour is another
label's follows that label without a line of this module being touched. (~~*"`*Tile` and
`*PNG...` reach `Executer` and are refused by their target rows' rulings"*~~ was true when
#306 wrote it and is now true of one row.)

FIVE THINGS ONLY READING THE SOURCE SAYS
========================================
1. **`getAvailableShortcuts` builds a `CommandLister` and throws the answer away.**
   `:156` is `String[] existingShortcuts = (new CommandLister()).getShortcuts();` and
   `existingShortcuts` is never read again — the four loops under it ask
   `Menus.shortcutInUse` instead, which reads `Menus.shortcuts` directly. The
   constructor is not a side effect either: `CommandLister.getShortcuts` walks
   `Menus.getShortcuts()` and `Menus.getMacroShortcuts()` into a fresh `Vector`
   (`CommandLister.java:43-52`). So the class behind `List Shortcuts` is *constructed*
   by this one and decides nothing in it, and #338's row is not underneath any of these
   seven. Asserted in `test_the_command_lister_at_156_decides_nothing`.

2. **`:145`'s `!shortcuts.contains(cmd)` is a test on the VALUES.**
   `java.util.Hashtable.contains` is `containsValue` — `containsKey` is the other one —
   and `Menus.shortcuts` is `code -> label`, so the test asks *does this command already
   have a shortcut* and not *is this string a key code*. The choice `Add Shortcut...`
   offers therefore omits every command that already has one, matched **by label**: a
   command whose accelerator came from a props-file `[b]` is out of the list on the
   strength of its own name.

3. **`Add Shortcut by Name...`' measured cell is a THROW, and the three-probe ladder is
   why.** Under macro options `showDialog` returns without showing and `getNextString`
   gives `""` (`GenericDialog.java:1509-1512`), so `:49-59` probes `""`, then `" "`,
   then `"..."`, finds none of the three in `Menus.getCommands()`, restores `command` to
   `""` and calls `IJ.error("Command not found:\\n \\n   " + "\\"\\"")`. That call carries a
   **title**, so `IJ.error` aborts the macro (`IJ.java:843,852`) — which is the
   `threw=java.lang.RuntimeException: Macro canceled` in `command-effects.tsv:382`, and
   it is ij1 doing what it is told rather than the harness failing. The row's other arm,
   the one a click takes, is the one nothing has measured — and it **runs** as of
   [#515](https://github.com/aseeber/PyFiji/issues/515), so it is now unmeasured rather
   than unbuilt: `tests/test_live_menu_bar.py` drives it with the `command=` key the
   reference did not supply and watches the install the reference never saw.

4. **`installPlugin` and `uninstallPlugin` are not two halves of one thing.** Install
   adds a live `MenuItem` with its accelerator (`Menus.java:1504-1521`) and *then*
   appends a receipt to `pluginsPrefs` (`:1524`); uninstall touches **only**
   `pluginsPrefs` (`:1531-1538`), which is why `removeHotkey`'s own dialog says
   *"Shortcuts are not removed\\nuntil ImageJ is restarted"* (`:98`). Two rows, two
   mechanisms, and neither waits on the other. **Demonstrated rather than argued as of
   [#515](https://github.com/aseeber/PyFiji/issues/515)**: that ticket paid the install's
   mechanism and `Remove Shortcut...` did not move a step, which is the strongest form
   this claim can take — and [#655](https://github.com/aseeber/PyFiji/issues/655) paid
   this one without the install row moving either, which is the same claim from the other
   end. `remove_hotkey` below draws no menu row and removes none: what it writes is the
   list the *next* `install_plugins` reads.

5. **`Remove Shortcut...`'s reference removes `*PNG...` and not the first entry
   installed.** `options-census.pristine.a.tsv` reads `n=4>n=3` on the `shortcuts` term,
   which is `Menus.pluginsPrefs` itself; under macro options `gd.addChoice("Shortcut:",
   shortcuts, "")` selects nothing (`java.awt.Choice.select` is a no-op for an absent
   item) so `getNextChoice` returns index 0, and `getShortcuts` sorts
   `CASE_INSENSITIVE_ORDER` — which puts `*PNG...` ahead of `*recent commands`, `*Tile`
   and `*Z Project...`. That reading is #174's, and #655 drove it: the census's own
   `n=4>n=3` is four receipt strings before and three after, and PyFiji produces the same
   three from the same four. **It is the sharpest grading this row can get and it is not
   in `command-effects.tsv` at all** — `:383` is `OK` with `-` in `after` and `obs` on
   both specimens, because the harness's twenty-five terms cannot see a `Vector`.

NOT TRANSCRIBED
===============
* `IJ.register(Hotkeys.class)` (`:28`) — ij1's guard against its own class loader
  unloading a class whose statics matter, which is `command`/`shortcut` at `:14-15`.
  Python has no unloading to guard against; `url_opener` and `analyzer` decline it in
  the same words.

Nothing else. **This class is whole as of #655**, which is the first state it has been in
since #306 declared four of its rows at once; `MENU_GAPS` below is empty and kept, for the
reason its own comment gives.
"""
from __future__ import annotations

from functools import cmp_to_key

from pyfiji.ij1 import menus
from pyfiji.ij1.folder_opener import compare_ignore_case
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.results_table import ResultsTable

#: `Hotkeys.java:13` — `private static final String TITLE = "Hotkeys"`, the caption on two
#: of `installHotkey`'s three error boxes. The third (`:80`) has none, which is ij1's and
#: is transcribed as ij1 spells it; see `install_hotkey`.
TITLE = "Hotkeys"

#: `Hotkeys.java:14-15` — `private static String command` and `shortcut`, and they are
#: **statics**, so what one click chose is the next click's default. `command` is the
#: `addChoice` default at `:41` and `shortcut` is cleared at `:83` on a successful install
#: and kept on a failed one, which is ij1 offering the shortcut back after a collision.
#:
#: Module-level here for `binary`'s reason — a Java static is process state, and a pytest
#: process is one process — and `reset_statics` below is the class initialiser
#: `tests/conftest.py` calls, exactly as it calls `binary.reset_statics`.
command = ""
shortcut = ""


def reset_statics():
    """`Hotkeys.command` and `Hotkeys.shortcut` back to `""` — a fresh class initialiser.

    PyFiji's own, and `binary.reset_statics`' contract word for word: ij1 gets this from a
    JVM per launch and a pytest process does not, so the suite would otherwise let one
    test's chosen command become another test's dialog default.
    """
    global command, shortcut
    command = ""
    shortcut = ""


#: `Hotkeys.java:145` — the length above which a command is not offered as a shortcut
#: target. A raw number in ij1 with no name and no comment; kept as one here so that the
#: three conditions of that line read as three tests rather than as one with a constant
#: buried in it.
MAX_COMMAND_LENGTH = 35

#: The three character ranges `getAvailableShortcuts` walks, in ij1's own order —
#: `'0'`-`'9'` (`:157`), `'a'`-`'z'` (`:162`), `'A'`-`'Z'` (`:167`). Order is load-bearing
#: and nothing sorts afterwards: the dialog's default is `shortcuts[0]`, so it is the
#: first *free* digit that a macro-driven `Add Shortcut...` installs on.
DIGITS = "0123456789"
LOWERCASE = "abcdefghijklmnopqrstuvwxyz"
UPPERCASE = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

#: `Hotkeys.java:172` — `for (int i = 1; i<=12; i++)`, so `F1` through `F12` and not the
#: `F1`-`F24` that `:77`'s error message promises. The message is ij1's and it is wrong
#: about its own dialog: `Menus.validShortcut` accepts any `F` plus one or two characters
#: (`Menus.java:1630`), so `F24` installs by name and `Menus.convertShortcutToCode` then
#: returns 0 for it — a row with no accelerator at all.
FUNCTION_KEYS = 12

#: `Hotkeys.java:136`'s `rt.show("Commands")` — the title of the window `List Commands`
#: opens, and the whole of what `command-effects.tsv:385` records about the row: its two
#: specimens both read `wins=Results>Results|Commands`.
#:
#: **It is not `"Commands"` by accident of the class's name.** The string decides which arm of
#: `ResultsTable.show` the row takes — anything but `"Results"` builds a window of its own
#: (`ResultsTable.java:1097`) — and it decides whether the window is folded by
#: `text_window.is_results_title`, which it is not.
#: [#493](https://github.com/aseeber/PyFiji/issues/493).
COMMANDS_TITLE = "Commands"

#: What each unbuilt argument is waiting on, in `run`'s own order — the menu rows
#: [#306](https://github.com/aseeber/PyFiji/issues/306) discharged by name. Read by
#: `MENU_GAPS` and raised directly by `run` for a caller that arrives at the class rather
#: than at the row, so a macro, a click and a Python call get the same words:
#: `commands.NOT_TRANSCRIBED`'s contract and `gel_analyzer.NOT_TRANSCRIBED`'s before it.
#:
#: **Two sentences for three arguments**, because `install` and `install2` differ only in
#: how the dialog asks for the command — a `Choice` over `getAllCommands()` or a
#: `StringField` — and converge on the same `Menus.installPlugin` call at `:71`. That is
#: the opposite of `Commands`' seven, where four mechanisms served seven rows because the
#: arms scattered; here two rows share one because they are the same arm twice.
#:
#: It was three sentences for four until
#: [#493](https://github.com/aseeber/PyFiji/issues/493) took `list` out: the window its
#: sentence named is built, so the row runs and `list_commands` below is the caller.
#:
#: **It was one sentence for one argument from
#: [#515](https://github.com/aseeber/PyFiji/issues/515)**, which built the live bar and took
#: `install` and `install2` out together — the pair that #306 declared as *two rows sharing
#: one mechanism because they are the same arm twice*, and they left the same way for the
#: same reason — **and it is empty as of
#: [#655](https://github.com/aseeber/PyFiji/issues/655)**, which built `Menus.uninstallPlugin`
#: and the `Vector` under it on R3's ruling (ADR 0022 §3). The sentence that left said the
#: row was *"still not the install row's other half even now the install row runs"*, and
#: that reading survives its own refusal: see header finding 4.
#:
#: **Kept as an empty dict rather than deleted**, because it is the table `run`'s four
#: arguments are measured against: `tests/test_hotkeys.py` asks of each retired argument
#: that it is *not* in here, and a name that does not exist cannot be asked that. The dict
#: is the one place this module would name a mechanism, and it names none.
NOT_TRANSCRIBED: dict[str, str] = {}


class Hotkeys:
    """Hotkeys, Hotkeys.java:11-198. `run(arg)` dispatches on the argument."""

    def run(self, arg):
        """Hotkeys.run, Hotkeys.java:17-29 — four `equals` tests and a catch-all.

        **The `else` is the arm that matters and it is the only one with no test.**
        Every argument that is not one of the four named ones is a *command name*, and
        the two lines under it hand it back to the dispatcher a menu click came from. So
        this class answers every argument there is, which is the claim
        `MENU_ANY_ARGUMENT` below makes and the reason it can be made here where
        `ij.plugin.filter.ImageMath` cannot make it.

        `IJ.register(Hotkeys.class)` at `:28` runs on all five paths, including the two
        that returned early inside `installHotkey`. Named in the header, not transcribed.
        """
        if arg in ("install", "install2"):               # :18-19
            self.install_hotkey(arg)
        elif arg == "remove":                            # :20-21
            self.remove_hotkey()
        elif arg == "list":                              # :22-23
            self.list_commands()
        else:
            # Imported here rather than at the top because `executer` imports this
            # module: `command_modules()` walks the package to register rows, so a
            # top-level import would be a cycle through the registry rather than through
            # a transcription. `Executer.run` is the same method a click takes.
            from pyfiji.ij1.executer import Executer

            e = Executer(arg)                            # :25
            e.run()                                      # :26

    def install_hotkey(self, arg):
        """Hotkeys.installHotkey, Hotkeys.java:31-86 — both `Add Shortcut` rows.

        **One method, two rows, and `byName` is the whole of the difference**: `install`
        offers a `Choice` over `getAllCommands()` and `install2` a `StringField`, and the
        two converge on the same `Menus.installPlugin` at `:71`. #306 declared them as one
        mechanism for exactly that reason and
        [#515](https://github.com/aseeber/PyFiji/issues/515) landed them together.

        **The dialog title counts the commands and only on one arm** (`:35`):
        `commands!=null?" ("+commands.length+")"` is `""` for `install2`, because `:33` set
        `commands` to null there. So one row opens *Add Shortcut (823)* and the other
        *Add Shortcut*, and the number is this tree's own offered-command count rather
        than anything measured.

        **`getAvailableShortcuts()` is read on both arms and `:37` indexes it
        unguarded.** `shortcuts[0]` is an `ArrayIndexOutOfBoundsException` on a tree with
        no free shortcut left, which is ij1's and is reproduced as the `IndexError` Python
        gives for the same expression: 74 candidates against 1,069 rows means it cannot
        fire here, and a guard would be a claim about a tree rather than a transcription.

        **What a click does that the committed cell cannot see.**
        `docs/wayfinder/command-effects.tsv:381` is `OK` with `-` in `after` and `obs` on
        both specimens, so not one of the harness's twenty-five terms moved — and the row
        installs a menu row, an accelerator, a `pluginsTable` entry and a `pluginsPrefs`
        receipt. The last of those *is* watched, by a different instrument:
        `docs/wayfinder/options-census.pristine.a.tsv`'s `shortcuts` term is
        `Menus.pluginsPrefs` itself. It drives **seven** rows and this is not one of them
        (`docs/wayfinder/the-options-census.md` §1), so the `n=4` that census reads beside
        `Remove Shortcut...` is its own control's and says nothing about this row. The cell
        this row has is therefore an *invariance* assertion and nothing more, which
        `tests/test_shortcuts_rows.py` asserts as one, with the install asserted against
        the model beside it.

        The `IJ.error` at `:57` is the one arm the reference did measure, and only because
        a macro drove it — see `_resolve_by_name`.
        """
        global command, shortcut

        by_name = arg == "install2"                      # :32
        commands = None if by_name else get_all_commands()   # :33
        shortcuts = get_available_shortcuts()            # :34
        n_commands = "" if commands is None else f" ({len(commands)})"   # :35
        gd = GenericDialog("Add Shortcut" + n_commands)  # :36
        gd.add_choice("Shortcut:", shortcuts, shortcuts[0])   # :37
        if by_name:                                      # :38
            gd.add_string_field("Command:", "", 20)      # :39
        else:
            gd.add_choice("Command:", commands, command)  # :41
        gd.show_dialog()                                 # :42
        if gd.was_canceled:                              # :43
            return                                       # :44
        shortcut = gd.get_next_choice()                  # :45
        if by_name:                                      # :46
            if not self._resolve_by_name(gd):            # :47-61
                return                                   # :58
        else:
            command = gd.get_next_choice()               # :63
            cmds = menus.get_commands()                  # :64
            # `:65-68` — the bracket repair, and it is for a **macro-supplied** value
            # rather than for anything the `Choice` can hand back. Eight command-table keys
            # contain a `[` (`Put Behind [tab]`, `Next Slice [>]`, …), and a recorded macro
            # spells one as `command=[Put Behind [tab]]`; a `Macro.getValue` that stopped at
            # the first `]` would return it one character short, so ij1 retries with the
            # bracket put back. **Today's parser counts nesting** (`Macro.java:132-145`), so
            # on this tree and this parser the arm cannot fire — the `Choice` default
            # returns a whole key and the macro path returns a whole key.
            # `tests/test_live_menu_bar.py` derives both halves rather than quoting them.
            if "[" in command and cmds is not None and cmds.get(command) is None:
                if cmds.get(command + "]") is not None:  # :66
                    command += "]"                       # :67
        plugin = f'ij.plugin.Hotkeys("{command}")'       # :70
        # `:71` — `IJ.getInstance()` is the bar's own listener and `install_plugin` takes
        # `None` for it, which is `menus.MenuItem.listener`'s contract: every row on the
        # bar gets `ij`, and the field records only the rows that get something else.
        err = menus.install_plugin(plugin, menus.SHORTCUTS_MENU,
                                   "*" + command, shortcut, None)
        if err == menus.COMMAND_IN_USE:                  # :73
            IJ.show_message(TITLE, f'The command "{command}" is already installed.')
        elif err == menus.INVALID_SHORTCUT:              # :76
            IJ.show_message(TITLE,
                            "The shortcut must be a single character or F1-F24.")
        elif err == menus.SHORTCUT_IN_USE:               # :79
            # **`:80` is the one-argument overload and the other two are not**, so this box
            # is captioned `Message` and theirs `Hotkeys`. ij1's, and reproduced: the
            # three arms of one `switch` do not agree about their own title.
            IJ.show_message(f'The "{shortcut}" shortcut is in use.')
        else:                                            # :82
            shortcut = ""                                # :83

    def remove_hotkey(self):
        """Hotkeys.removeHotkey, Hotkeys.java:88-125 — `Remove Shortcut...`, whole.

        **The row removes receipts and not rows**, which is the one thing a reader has to
        hold on to: every statement below either reads `Menus.getCommands()` or writes
        `Menus.pluginsPrefs`, and ij1's own dialog says so at `:98` — *"Shortcuts are not
        removed until ImageJ is restarted"*. The `*PNG...` the user picks is still on the
        bar, still bound to its key and still in `pluginsTable` when this method returns.
        That is why the row was never the install row's other half (header finding 4) and
        why it could be built on a ruling about **preferences**
        ([#646](https://github.com/aseeber/PyFiji/issues/646)'s R3, ADR 0022 §3) rather
        than on anything about menus.

        **`:89`'s `null` is the empty case and it is reachable here.** `get_shortcuts`
        answers `None` for a command table with no `*` key, which is every tree that has
        not read a `pluginNN` row and had nobody install one — a bare PyFiji boot. The box
        is captioned `Remove...` and the two other boxes this class shows are captioned
        `Hotkeys`, which is ij1's inconsistency and `install_hotkey`'s note records the
        same shape one method over.

        **The choice's default is `""` and that is not a bug** (`:95`): `java.awt.Choice.
        select` is a no-op for an item that is not in the list, so the dialog opens on
        index 0 — the alphabetically first installed shortcut,
        `CASE_INSENSITIVE_ORDER`. `generic_dialog.add_choice` reproduces it at `:3203-3206`
        by falling to `selected = 0`, which is `GenericDialog.java:767` and not a PyFiji
        convenience. The measured reference turns on exactly this: with four shortcuts
        installed the macro removed `*PNG...`, which is index 0 of the sorted list and
        `plugin02` of the file.

        **`removeAll` leaves `shortcuts` alone and the else arm replaces it** (`:111-114`),
        so the loop at `:116` walks either every installed label or the single chosen one.
        `command = ""` at `:110` is the static being cleared rather than a value anything
        reads — the loop below uses the array.

        **`:118`'s test is why `uninstall_plugin` returns a code at all.** `count` is the
        number of removals that *found* something, not the length of the list walked, so a
        `removeAll` over four labels whose receipts have already gone reports *"No
        shortcuts removed"*. On this tree the two can only differ through `:1533`'s
        substring test, because the labels come out of the same table the receipts were
        written from.

        The status line is ij1's own pluralisation, including the clause that tells the
        user what the dialog already told them.
        """
        global command

        shortcuts = get_shortcuts()                      # :89
        if shortcuts is None:                            # :90
            IJ.show_message("Remove...", "No shortcuts found.")   # :91
            return                                       # :92
        gd = GenericDialog("Remove")                     # :94
        gd.add_choice("Shortcut:", shortcuts, "")        # :95
        if len(shortcuts) > 1:                           # :96
            gd.add_checkbox(f"Remove all {len(shortcuts)} shortcuts", False)   # :97
        gd.add_message("Shortcuts are not removed\nuntil ImageJ is restarted.")   # :98
        gd.show_dialog()                                 # :99
        if gd.was_canceled:                              # :100
            return                                       # :101
        command = gd.get_next_choice()                   # :102
        remove_all = False                               # :103
        if len(shortcuts) > 1:                           # :104
            remove_all = gd.get_next_boolean()           # :105
        if remove_all:                                   # :106
            ok = IJ.show_message_with_cancel(            # :107
                "Remove", f"Remove all {len(shortcuts)} shortcuts?")
            if not ok:                                   # :108
                return                                   # :109
            command = ""                                 # :110
        else:
            shortcuts = [command]                        # :112-113
        count = 0                                        # :115
        for label in shortcuts:                          # :116
            err = menus.uninstall_plugin(label)          # :117
            if err == menus.NORMAL_RETURN:               # :118
                count += 1                               # :119
        if count == 0:                                   # :121
            IJ.show_status("No shortcuts removed")       # :122
        else:
            IJ.show_status(f"{count} shortcut{'s' if count > 1 else ''} removed; "
                           "ImageJ restart required")    # :124

    def _resolve_by_name(self, gd):
        """`Hotkeys.java:47-61` — the three-probe ladder, and `False` means `:58`'s return.

            command = gd.getNextString();
            Hashtable cmds = Menus.getCommands();
            if (cmds==null || cmds.get(command)==null) {
                String command2 = command;
                if (cmds.get(command)==null) command = command+" ";
                if (cmds.get(command)==null) {
                    command = command2 + "...";
                    if (cmds.get(command)==null) {
                        command = command2;
                        IJ.error("Command not found:\\n \\n   "+ "\\""+command+"\\"");
                        return;
                    }
                }
            }

        **`cmds==null` is a guard ij1 then walks straight past.** `:51` dereferences `cmds`
        unconditionally, so the null arm of `:49` is an NPE one line later — ij1's, latent,
        and unreachable from here because `Menus.getCommands` builds the table on demand
        (`Menus.java:1342-1343`, which `menus.get_commands` transcribes). Transcribed as
        ij1 spells it, because a tidied version would be a different method.

        **The two repairs are `IJ_Props.txt`'s two label shapes**: a trailing space, which
        20 of this tree's 416 command-table keys carry, and a trailing `...`, which is how
        ij1 spells *this row opens a dialog*. So a user typing `Add Shortcut` reaches
        `Add Shortcut... ` only through the *first* probe and not the second — the space is
        tried before the dots and `Add Shortcut...` is a different key from
        `Add Shortcut... `. Both counts are derived in `tests/test_live_menu_bar.py` rather
        than trusted from here.

        **This is the arm the committed cell graded.** `command-effects.tsv:382` records
        `THREW` on both specimens with
        `log=…Command not found: \\n   \\n    "" \\n` and
        `threw=java.lang.RuntimeException: Macro canceled`, which is this ladder driven by a
        macro: `getNextString` returns `""` under macro options
        (`GenericDialog.java:1509-1512`), none of `""`, `" "` or `"..."` is a key, and
        `IJ.error` with no title aborts (`IJ.java:823-829`). PyFiji's `macro.abort` sets the
        flag without unwinding — its own declared divergence, a thread-name test ij1 makes
        and this port does not — so the `threw` half is recorded rather than reproduced and
        the log line is byte for byte.
        """
        global command

        command = gd.get_next_string()                   # :47
        cmds = menus.get_commands()                      # :48
        if cmds is None or cmds.get(command) is None:    # :49
            command2 = command                           # :50
            if cmds.get(command) is None:                # :51
                command = command + " "                  # :52
            if cmds.get(command) is None:                # :53
                command = command2 + "..."               # :54
                if cmds.get(command) is None:            # :55
                    command = command2                   # :56
                    IJ.error(f'Command not found:\n \n   "{command}"')   # :57
                    return False                         # :58
        return True

    def list_commands(self):
        """Hotkeys.listCommands, Hotkeys.java:127-137 — the table, then the window.

        Split in two: `commands_table` is `:128-135` and this is `:136-137`. ij1 has one
        method; giving the rows their own name is what lets `tests/test_hotkeys.py` read the
        table this row shows without the window that shows it, and `commands.open` set the
        precedent for naming a span ij1 leaves inline. The split used to be where the refusal
        fell; [#493](https://github.com/aseeber/PyFiji/issues/493) built `ResultsTable.show`
        and it is now only a seam.

        **`"Commands"` is the non-Results arm** (`ResultsTable.java:1097-1122`), so this row
        builds an `ij.text.TextWindow` of its own rather than appending into the Results
        window — which is what `command-effects.tsv:385` recorded as
        `wins=Results>Results|Commands`, one window gained and the existing one untouched.
        """
        commands_table().show(COMMANDS_TITLE)            # :128-136


def commands_table() -> ResultsTable:
    """`Hotkeys.listCommands`' rows, Hotkeys.java:128-135 — one per command.

    Two string columns and nothing else: `Command` is the label and `Plugin` is the
    command table's own entry for it, which is the `ij.plugin.X("arg")` spelling for an
    ij1 row, a `command:` or `script:` prefix for one of the bridge's, and a bare class
    name for a jar plugin's. `ResultsTable.addValue(String,String)` writes NaN into the
    numeric column and the text beside it (`ResultsTable.java:261-262`), so every cell
    of this table is a string cell and `getValue` on either column is NaN by
    construction.

    `classes.get(commands[i])` cannot miss: `get_all_commands` filters the *same*
    dictionary this line then reads, so the null `addValue` would have to handle does
    not arise here — ij1's own arrangement, not a guard PyFiji dropped.
    """
    commands = get_all_commands()                        # :128
    classes = menus.get_commands()                       # :129
    rt = ResultsTable()                                  # :130
    for command in commands:                             # :131
        rt.increment_counter()                           # :132
        rt.add_value("Command", command)                 # :133
        rt.add_value("Plugin", classes.get(command))     # :134
    return rt


def get_all_commands() -> list[str]:
    """Hotkeys.getAllCommands, Hotkeys.java:139-152 — what `Add Shortcut...` offers.

    Four filters on `Menus.getCommands()`' keys, and the fourth is the one worth
    reading: `!shortcuts.contains(cmd)` is `Hashtable.contains`, which tests **values**,
    and `Menus.shortcuts` is `code -> label` — so a command that already has an
    accelerator is out of the list, matched by its label. The other three drop the
    installed shortcuts themselves (`*`), the labels ij1 pads with a leading space, and
    anything 35 characters or longer.

    The enumeration is a `Hashtable`'s, so its order is unspecified and nothing here
    depends on it: `:150` sorts the result.
    """
    v = []
    command_table = menus.get_commands()                 # :141
    shortcuts = menus.shortcuts()                        # :142
    installed = set(shortcuts.values())
    for cmd in command_table:                            # :143-144
        if (not cmd.startswith("*") and not cmd.startswith(" ")   # :145
                and len(cmd) < MAX_COMMAND_LENGTH and cmd not in installed):
            v.append(cmd)                                # :146
    return sorted(v, key=cmp_to_key(compare_ignore_case))    # :150


def get_available_shortcuts() -> list[str]:
    """Hotkeys.getAvailableShortcuts, Hotkeys.java:154-180 — and `:156` is dead.

        String[] existingShortcuts = (new CommandLister()).getShortcuts();

    is the whole of `CommandLister`'s part in this class: assigned, never read, and the
    four loops below ask `Menus.shortcutInUse` instead. Header finding 1 is that reading
    and this is where it is not transcribed — there is nothing to transcribe, because a
    local nothing reads decides nothing.

    Unsorted, and in ij1's order: digits, then lower case, then upper case, then `F1`
    through `F12`. `Menus.shortcutInUse` maps an upper-case letter to its code **plus
    200** (`Menus.java:1587`), so `a` and `A` are two shortcuts and this list can hold
    both.
    """
    v = []
    for c in DIGITS + LOWERCASE + UPPERCASE:             # :157, :162, :167
        if not menus.shortcut_in_use(c):                 # :159, :164, :169
            v.append(c)
    for i in range(1, FUNCTION_KEYS + 1):                # :172
        shortcut = "F" + str(i)                          # :173
        if not menus.shortcut_in_use(shortcut):          # :174
            v.append(shortcut)
    return v


def get_shortcuts() -> list[str] | None:
    """Hotkeys.getShortcuts, Hotkeys.java:182-196 — the installed rows, or `None`.

    Every command table key beginning with `*`, sorted case-insensitively — and `None`
    rather than an empty list for a table with none, which is the value `removeHotkey`
    tests at `:90` before it builds any dialog at all.

    **Not `CommandLister.getShortcuts`**, which shares the name and answers a different
    question: that one walks `Menus.getShortcuts()` and `Menus.getMacroShortcuts()` and
    returns `shortcut\\tcommand` pairs for **every** accelerator in the bar
    (`CommandLister.java:43-52`). This one returns labels, and only of rows somebody
    installed. Two methods, one name, one file apart.
    """
    v = []
    command_table = menus.get_commands()                 # :184
    for cmd in command_table:                            # :185-186
        if cmd.startswith("*"):                          # :187
            v.append(cmd)                                # :188
    if not v:                                            # :190-191
        return None
    return sorted(v, key=cmp_to_key(compare_ignore_case))    # :194


#: `executer.ANY_ARGUMENT`'s second entry, and the claim it makes is the one that table
#: requires: **`run` answers every argument an entry can carry.** Four arguments have a
#: test and everything else takes the `else` at `:24-27`, which is `Executer` — so there
#: is no argument this class can be handed that falls off the end of the ladder, which is
#: a stronger form of the claim than `browser_launcher`'s and true for the same reason it
#: is false for `ImageMath`: the catch-all is ij1's own.
#:
#: Declared rather than a `MENU_ROWS` table because three of the seven rows have a label
#: *and* an argument that belong to an install — `*Z Project...`, `*Tile` and `*PNG...`
#: are `plugin00`-`plugin02` of the team's `IJ_Prefs.txt`, and a fresh install has none of
#: them. The four rows the vendored `IJ_Props.txt` does spell are all in `MENU_GAPS`
#: below, which `executer.register_menu_rows` reads **before** it reaches this, so the
#: two declarations partition the seven rather than competing for them.
MENU_ANY_ARGUMENT = "ij.plugin.Hotkeys"
MENU_COMMAND = Hotkeys

#: The rows that refuse, `label -> mechanism`
#: ([#306](https://github.com/aseeber/PyFiji/issues/306)) — **and there are none**.
#:
#: **It was four until [#493](https://github.com/aseeber/PyFiji/issues/493)**, which built
#: `ResultsTable.show` and took `List Commands` out, **one since
#: [#515](https://github.com/aseeber/PyFiji/issues/515)** took the two `Add Shortcut` rows,
#: and **empty since [#655](https://github.com/aseeber/PyFiji/issues/655)** took
#: `Remove Shortcut...`. Nothing replaced any of the four: this class's rows are claimed by
#: `MENU_ANY_ARGUMENT` above, which `executer.register_menu_rows` reads *after* this table
#: — so a label removed from here is a label the class answers, and there is no `MENU_ROWS`
#: entry to add. That sentence was written by #306 as a prediction about three labels and
#: is now a reading of all four.
#:
#: **Empty and kept**, which is `executer.ROW_DECLARATIONS`' contract rather than a
#: leftover: `batch_processor`, `clipboard`, `imagej_updater` and `screen_grabber` each
#: spell the same empty dict, and the walk at `executer.py:1666` reads every module's
#: through one `or {}`. What the declaration says here is *this class declines nothing*,
#: which is a stronger claim than its absence would make.
#:
#: **The trailing spaces that used to make two of these labels load-bearing are still
#: load-bearing and are now `install_hotkey`'s business rather than this table's**: they are
#: `IJ_Props.txt`'s own (`shortcuts01="Add Shortcut... "`, `shortcuts02="Add Shortcut by
#: Name... "`), `COMMANDS` is keyed with them, and `_resolve_by_name`'s first probe appends
#: exactly one of them to a typed name. `Remove Shortcut...` and `List Commands` have none.
#: Measured off `menus.get_commands()` rather than assumed, in
#: `test_the_gap_labels_are_the_command_tables_own`.
MENU_GAPS: dict[str, str] = {}
