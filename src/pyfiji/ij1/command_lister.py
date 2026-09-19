"""TRANSCRIPTION — ij/plugin/CommandLister.java, `Plugins ▸ Shortcuts ▸ List Shortcuts`.

85 lines, one row, and the row's whole observable is one window:
`docs/wayfinder/command-effects.tsv:384` recorded `wins=Results|Keyboard Shortcuts` on both
specimens, 48 ms and 41 ms, and not one other field. So
[#338](https://github.com/aseeber/PyFiji/issues/338) files this row under the window it ends
at, and everything above that window is here —

    :35-39  listShortcuts       the entries, then the (macro) pass    transcribed
    :43-52  getShortcuts        two Menus tables into one list        transcribed
    :54-76  addShortcutsToVector the decode, the fold, the space      transcribed
    :79     showList            Arrays.sort CASE_INSENSITIVE_ORDER    transcribed
    :83     showList            new TextWindow(...)                   the row's mechanism

— which makes every line the window would draw computable without it.
`docs/wayfinder/command-lister-reference.tsv`'s `window` group is those lines as **ij1
produced them**, and `tests/test_command_lister.py` grades this module against every one.
How many there are is the install's business rather than this class's — one per key in the
two `Menus` tables — so it is derived in
`test_the_window_is_the_two_measured_tables_and_nothing_else` and not written down here.

THE OTHER `listCommands` IS IN ANOTHER CLASS, AND ONLY THAT ONE HAS A ROW
========================================================================
`run`'s `else` at `:16-17` reaches `CommandLister.listCommands` (`:20-32`), which builds
`index\\tcommand\\tplugin` lines and shows them in a `TextWindow` titled *Commands*. **No menu
row reaches it.** `docs/wayfinder/command-inventory.tsv:735` is the one entry in the whole
command table naming this class and it is `ij.plugin.CommandLister("shortcuts")`, so the
`else` is dead from every row in the bar.

The row a reader would expect to find there — `Plugins ▸ Utilities ▸ List Commands` — belongs
to `ij.plugin.Hotkeys("list")`, and `Hotkeys.listCommands` (`Hotkeys.java:127-137`) builds a
`ResultsTable` and calls `rt.show("Commands")`. Two classes, two methods of the same name,
one window title, **different widgets**, and the one with a row is the one whose class is not
called `CommandLister`. `hotkeys.NOT_TRANSCRIBED["list"]` is that row's mechanism and it says
*a displayed ResultsTable*; this module's says *a non-image top-level window*, and the two
sentences differ because the two windows do.

WHY THE ORACLE NEVER CALLS THE TWO PUBLIC METHODS
=================================================
`getShortcuts` opens with `Menus.getShortcuts()`, and that method is `return shortcuts;`
with **no lazy build** (`Menus.java:1350-1352`): the field is declared at `:66` with no
initialiser and filled by `addMenuBar`. `getMacroShortcuts` is the lazy one of the pair
(`:1356-1359`). So on a JVM where no menu bar was ever built, the class behind this row
returns null from the first call and `addShortcutsToVector`'s `shortcuts.keys()` throws
NullPointerException — and asking `Menus` anything at all initialises it, which reaches
`IJ.isWindows()` at `Menus.java:80`. `tools/command_lister_reference.js` therefore calls
`addShortcutsToVector` by reflection with tables of its own and records `menus.loaded=false`
out of the class loader, so *"the reference measured ij1 and not this desktop"* is a reading
somebody can check rather than a promise.

**PyFiji cannot reproduce that null**, and the divergence is one this package already made:
`menus.shortcuts()` builds the bar on first ask where ij1's accessor does not. `get_shortcuts`
below is therefore total where ij1's can throw, and the throw is named here rather than
reproduced, because the state it needs — a live `Menus` class with no bar — has no PyFiji
counterpart.

FOUR THINGS ONLY READING `addShortcutsToVector` SAYS
====================================================
1. **The `(macro)` suffix is a test on the COMMAND, and the table it came from is already
   gone.** `:37` is `shortcuts[i].contains("\\t^")` over the joined `shortcut\\tcommand`
   entry, so what it matches is the command's first character. Provenance was lost two
   methods earlier: `getShortcuts` pours `Menus.shortcuts` and `Menus.getMacroShortcuts`
   into **one** `Vector` (`:46`, `:48`) and nothing marks which came from which. It works
   because every macro entry's value is `^` plus the macro's name
   (`menus.macro_shortcuts` says so, and `MacroInstaller.java:369-370` is why the tables are
   separate at all) — so ij1 recovers by convention what it discarded by construction, and
   a menu command beginning with `^` would be labelled a macro. The reference's `macrotag`
   group is the measurement, caret-elsewhere and caret-only cases included.

2. **The leading space at `:72-73` is a sort key.** `if (shortcut.length()>1) shortcut = " "
   + shortcut;` fires for every multi-character key name — `Close Bracket`, `F1`-`F12`, the
   sixteen `NumPad` ones — and `showList` then sorts the whole line case-insensitively, so a
   space puts those entries above every digit and letter. On the team's install exactly one
   entry has it and it is the window's first line.

3. **The +200 unpacking is one-way, and the fold under it is the other way.** `:59-62` takes
   265-290 down to a letter and sets `upperCase`, so a shifted shortcut keeps its capital;
   `:64-71` lowercases anything else that came back a single A-Z. So `a` and `A` are two
   distinct lines of this window, which is the visible form of `Menus.shortcutInUse` treating
   them as two shortcuts — `convertShortcutToCode:1587` adds the 200 and
   `shortcutInUse:1638` asks through it.

4. **A function key's command is not the command.** `Menus.installPlugin` appends
   `" [F"+n+"]"` to the label before it puts the entry in `shortcuts` (`Menus.java:1507-1508`)
   because a function key takes no `MenuShortcut`, so that row's line in this window reads
   ` F1\\tFoo [F1]` — the only lines in the table whose command column is not a command-table
   key. Nothing on the team's install has one.

NOT TRANSCRIBED
===============
* `:80-82`, the `ArrayList` copy between the sort and the constructor. `TextWindow` takes an
  `ArrayList` and `Arrays.sort` takes an array, so ij1 converts; a Python list is both.
* `:29-30` and `:49-50`, the two `Vector.copyInto(new String[size])` pairs, for the same
  reason one layer up.
"""
from __future__ import annotations

from functools import cmp_to_key

from pyfiji.ij1 import menus
from pyfiji.ij1.folder_opener import compare_ignore_case
from pyfiji.ij1.shortfall import NotTranscribed

#: `KeyEvent.getKeyText` for every key code a `Menus` shortcut table can hold whose answer is
#: not the character itself. Measured — `docs/wayfinder/command-lister-reference.tsv`'s
#: `keytext` group, produced by calling the method under `jjs` — and pinned rather than
#: derived, because these names are not constants of AWT: `getKeyText` reads
#: `Toolkit.getProperty("AWT.numpad", "NumPad")` and its siblings out of the
#: `sun.awt.resources.awt` bundle, so a localised JVM would legitimately contradict every one
#: of them. `fiji_menubar.ACCEL_KEY_TEXT` carries the same caution over an overlapping set
#: keyed by ij1's own bracket token instead of by key code.
#:
#: **Exhaustive over what can reach it**, which is what makes `get_key_text` safe to leave
#: total. `ij/Menus.java` holds six `shortcuts.put` sites and between them they can put only
#: `Menus.convertShortcutToCode`'s output — letters, digits, `F1`-`F12`, the keypad — plus
#: `KeyEvent.VK_CLOSE_BRACKET`, which `:234` passes by hand for `Window ▸ Show All` and is the
#: tree's one punctuation accelerator:
#:
#:     :222              addMenuBar, behind if (IJ.isMacOSX()) — VK_H, unreachable here
#:     :434, :437        addItem, the shifted and unshifted arms
#:     :540              addPluginItem's function-key arm, which is the only way an F-key
#:                       reaches this table at all: keyCode is zeroed two lines later, so
#:                       the row gets no MenuShortcut and keeps its [F1] in the label
#:     :1508, :1511      installPlugin, the run-time writer
#:
#: `SHORTCUT_PUT_SITES` below is that count, and `tests/test_command_lister.py` re-derives it
#: out of the tree rather than trusting this list.
KEY_TEXT = {
    93: "Close Bracket",
    96: "NumPad-0", 97: "NumPad-1", 98: "NumPad-2", 99: "NumPad-3", 100: "NumPad-4",
    101: "NumPad-5", 102: "NumPad-6", 103: "NumPad-7", 104: "NumPad-8", 105: "NumPad-9",
    106: "NumPad *", 107: "NumPad +", 108: "NumPad ,", 109: "NumPad -", 110: "NumPad .",
    111: "NumPad /",
    112: "F1", 113: "F2", 114: "F3", 115: "F4", 116: "F5", 117: "F6",
    118: "F7", 119: "F8", 120: "F9", 121: "F10", 122: "F11", 123: "F12",
}

#: The codes `get_key_text` answers by returning the character itself — digits and capitals,
#: where the key code *is* the ASCII of the character. Measured for all thirty-six, not
#: assumed: the same `keytext` group holds one row each.
KEY_TEXT_LITERAL = frozenset(range(48, 58)) | frozenset(range(65, 91))

#: The number of `shortcuts.put` sites in `ij/Menus.java`, which is what `KEY_TEXT`'s
#: exhaustiveness claim is a claim about. Pinned here and re-derived from the tree by
#: `test_the_table_covers_every_writer_of_the_table_it_reads`, so a 1.54q that grew a seventh
#: writer fails rather than quietly widening the set this module has measured.
SHORTCUT_PUT_SITES = 6

#: `:59` — `if (keyCode>=200+65 && keyCode<=200+90)`, the range a shifted letter is encoded
#: into by `Menus.addItem:434` and `installPlugin:1509`. `menus.SHIFT_ENCODED` is the same
#: range under the name the encoder's side uses; spelled again here because `:59` writes the
#: bound as arithmetic and a reader of this file should not have to find the other one to see
#: that they agree. `tests/test_command_lister.py` asserts they do.
SHIFT_ENCODED = range(265, 291)

#: `:61` — what `:59`'s window subtracts. The same 200 `Menus.convertShortcutToCode:1587` adds.
SHIFT_OFFSET = 200

#: `:37-38`. The mark is matched against the whole joined entry and the suffix is appended to
#: it, leading space included. Both measured: the reference's `literal` group.
MACRO_MARK = "\t^"
MACRO_SUFFIX = " (macro)"

#: `:40` and `:31`, the two `showList` call sites. `COMMANDS_HEADINGS`' first column is one
#: space and that is ij1's: the index column has no name.
SHORTCUTS_TITLE = "Keyboard Shortcuts"
SHORTCUTS_HEADINGS = "Shortcut\tCommand"
COMMANDS_TITLE = "Commands"
COMMANDS_HEADINGS = " \tCommand\tPlugin"

#: `:83` — `new TextWindow(title, headings, list2, 600, 500)`. Declared although the refusal
#: is above them, for `thread_lister.WINDOW_WIDTH`'s reason: a later reader finding them
#: absent would have to guess whether that was a reading or an oversight.
WINDOW_WIDTH = 600
WINDOW_HEIGHT = 500

#: The mechanism this row waits on. One sentence, because
#: `tests/test_command_registry.py`'s `test_the_patterns_are_disjoint_over_every_live_refusal`
#: requires exactly one `MECHANISM_NAMES` entry to match a live refusal — so the reading about
#: the *content* stays in this module's docstring and never inside the refusal, which is
#: `thread_lister.NOT_TRANSCRIBED_SENTENCE`'s rule.
#:
#: **It says what paying the window would buy**, which `tools/command_survey.py`'s
#: `GenericDialog.enableYesNoCancel` entry is the precedent for: here the answer is *the whole
#: row*, because every line the window draws is built below and graded against ij1's own.
NOT_TRANSCRIBED_SENTENCE = (
    "a non-image top-level window for ij.text.TextWindow, which CommandLister.showList "
    "constructs at :83 as TextWindow(title, headings, list, 600, 500) after sorting the "
    "lines at :79 — and it is the whole of what this row waits on, because shortcut_lines() "
    "below builds every line that window would draw and "
    "docs/wayfinder/command-lister-reference.tsv grades all of them against ij1's own")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `thread_lister._refuse`'s contract, repeated for its reason: `MENU_GAPS` hands its value
    to `NeedsMechanism`, which wraps it in *"PyFiji has no ... yet"*, and a second spelling
    inside a method body is how the two drift apart.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


def get_key_text(code):
    """`KeyEvent.getKeyText(keyCode)` at `:63`, over the codes a shortcut table can hold.

    A lookup rather than a call, for the reason `KEY_TEXT` gives: the multi-character names
    are resource-bundle strings and the single-character ones are the character. `ValueError`
    for anything else — not ij1's behaviour, which is to answer
    `"Unknown keyCode: 0x" + hex` for a code with no name, but the honest answer for a
    transcription whose table was measured over exactly one set of codes. The reference
    records that unknown form for the four codes either side of `SHIFT_ENCODED`, which is
    where a reader can see what ij1 would have said.
    """
    if code in KEY_TEXT:
        return KEY_TEXT[code]
    if code in KEY_TEXT_LITERAL:
        return chr(code)
    raise ValueError(
        f"no measured KeyEvent.getKeyText for key code {code}; "
        f"Menus.convertShortcutToCode cannot produce it and Menus.java:234 is the only "
        f"hand-written code in the tree")


def add_shortcuts_to_vector(shortcuts, v):
    """addShortcutsToVector, CommandLister.java:54-76 — one table, appended to a list.

        for (Enumeration en=shortcuts.keys(); en.hasMoreElements();) {
            Integer key = (Integer)en.nextElement();
            ...
            v.addElement(shortcut+"\\t"+(String)shortcuts.get(key));
        }

    `v` is appended to rather than returned, which is ij1's arrangement and the reason
    `get_shortcuts` can call this twice into one list.

    **The enumeration order is a `Hashtable`'s and nothing here depends on it**: `showList`
    sorts. PyFiji's dictionaries are ordered and ij1's is not, so a test that read this
    function's output in order would be asserting a property ij1 does not have — which is
    why `tests/test_command_lister.py` compares it as a set and asserts the order only
    after `sorted_lines`.

    The three shapes at `:58-71` are one decision each, in ij1's order: a code in
    `SHIFT_ENCODED` comes down by `SHIFT_OFFSET` and keeps its capital; a single character
    that came back `A`-`Z` is lowercased; anything else is left alone. `:72-73` then prefixes
    a space to every name longer than one character, which is the module docstring's second
    finding.
    """
    for key in list(shortcuts):                              # :55-56
        key_code = key                                       # :57
        upper_case = False                                   # :58
        if key_code in SHIFT_ENCODED:                        # :59
            upper_case = True                                # :60
            key_code -= SHIFT_OFFSET                         # :61
        shortcut = get_key_text(key_code)                    # :63
        if not upper_case and len(shortcut) == 1:            # :64
            c = shortcut                                     # :65
            if "A" <= c <= "Z":                              # :66
                c = c.lower()                                # :67
            shortcut = c                                     # :68-70
        if len(shortcut) > 1:                                # :72
            shortcut = " " + shortcut                        # :73
        v.append(shortcut + "\t" + shortcuts[key])           # :74


def get_shortcuts():
    """getShortcuts, CommandLister.java:43-52 — both tables, in ij1's order, unsorted.

    `Menus.shortcuts` first (`:45-46`), then `Menus.macroShortcuts` (`:47-48`), into one
    list that carries no record of which entry came from which. The module docstring's first
    finding is what that costs two methods later.

    **`hotkeys.get_shortcuts` is a different method with the same name**, one file apart:
    that one returns the *labels* of rows somebody installed, `*`-prefixed and sorted, and it
    is what `Remove Shortcut...` offers. This one returns `shortcut\\tcommand` pairs for every
    accelerator in the bar. `Hotkeys.java:156` builds one of these and throws the answer away,
    which is the whole of this class's part in that one.

    ij1's can throw `NullPointerException` where this cannot — see the module docstring.
    """
    v = []                                                   # :44
    add_shortcuts_to_vector(menus.shortcuts(), v)            # :45-46
    add_shortcuts_to_vector(menus.macro_shortcuts(), v)      # :47-48
    return v                                                 # :49-51


def sorted_lines(lines):
    """`showList`'s first statement, CommandLister.java:79 — and the window's whole order.

        Arrays.sort(list, String.CASE_INSENSITIVE_ORDER);

    Over the **joined** line, tab included, so the shortcut decides and the command breaks
    the tie. `folder_opener.compare_ignore_case` is that comparator; `Hotkeys.java:150,194`
    are its other two ij1 spellings and `hotkeys` uses the same function for them.

    Returns a new list where ij1 sorts in place, because every caller here passes a list it
    just built and no caller reads the argument afterwards. `show_list` is where the in-place
    form is kept, since that one is the transcription of the statement.
    """
    return sorted(lines, key=cmp_to_key(compare_ignore_case))


def show_list(title, headings, lines):
    """showList, CommandLister.java:78-84 — the sort, then the window.

    Split where the refusal is: `:79` runs and `:83` is the mechanism. That is
    `hotkeys.list_commands`' split one class over, and it is what lets a test read the text
    this row would show without the window that would show it.

    `lines` is sorted in place, as `Arrays.sort` does, so a caller holding the list sees the
    order even though this method goes on to refuse. `title` and `headings` are accepted and
    unused for the same reason `thread_lister.WINDOW_TITLE` exists: dropping the parameters
    would hide that `listCommands` and `listShortcuts` pass different ones.
    """
    lines[:] = sorted_lines(lines)                           # :79
    _refuse()                                                # :83


def shortcut_lines():
    """`listShortcuts`' lines, CommandLister.java:35-39 plus `:79` — what the window draws.

    ij1 has no such method: `:34-41` builds the array, tags the macro entries and hands the
    result straight to `showList`. Naming the span is what `hotkeys.commands_table` did for
    the same reason, and here it is worth more, because this row's committed cell is one
    window and its *content* is the thing nothing else in this repository can state.

    Sorted, because the sort is `showList`'s first statement and a caller asking what the
    window draws is asking for the order too.
    """
    shortcuts = get_shortcuts()                              # :35
    for i, entry in enumerate(shortcuts):                    # :36
        if MACRO_MARK in entry:                              # :37
            shortcuts[i] = entry + MACRO_SUFFIX              # :38
    return sorted_lines(shortcuts)                           # :79, through :40


def command_lines():
    """`listCommands`' lines, CommandLister.java:21-30 — and **no menu row reaches them**.

    `index\\tcommand\\tplugin`, one per command-table entry, with `index` starting at 1 and
    counting the enumeration rather than the sorted output — so the numbers are scattered
    once `showList` sorts. That is ij1's, and it is visible here because the numbering
    happens at `:26-27` and the sort at `:79`.

    Built although the `else` that calls it is dead from every row in the bar
    (`docs/wayfinder/command-inventory.tsv:735` is the one entry naming this class and it
    passes `"shortcuts"`), because `run` reaches it for any other argument and a Python
    caller can pass one. The module docstring says which class the row called *List Commands*
    actually belongs to.
    """
    commands = menus.get_commands()                          # :21
    v = []                                                   # :22
    index = 1                                                # :23
    for command in commands:                                 # :24-25
        v.append(f"{index}\t{command}\t{commands[command]}")  # :26
        index += 1                                           # :27
    return v                                                 # :29-30


class CommandLister:
    """CommandLister, CommandLister.java:11-85. `PlugIn`, and no state at all.

    ij1's javadoc says *"used by the Plugins/Shortcuts/List Shortcuts command"* and is
    right about the only arm a row reaches.
    """

    def run(self, arg):
        """run(String), CommandLister.java:13-18 — one `equals` test and an `else`.

        The `else` is not a catch-all the way `Hotkeys.run`'s is: it answers every argument
        that is not `"shortcuts"` with `listCommands`, and no command-table entry carries
        one. `executer` therefore registers no class for this module at all — `MENU_GAPS`
        below is the whole declaration — so a click reaches `NeedsMechanism` with the same
        sentence this door raises.
        """
        if arg == "shortcuts":                               # :14
            self.list_shortcuts()                            # :15
        else:                                                # :16
            self.list_commands()                             # :17

    def list_shortcuts(self):
        """listShortcuts, CommandLister.java:34-41 — the lines, then the window."""
        lines = shortcut_lines()                             # :35-39
        show_list(SHORTCUTS_TITLE, SHORTCUTS_HEADINGS, lines)  # :40

    def list_commands(self):
        """listCommands, CommandLister.java:20-32 — the other one, and no row reaches it."""
        lines = command_lines()                              # :21-30
        show_list(COMMANDS_TITLE, COMMANDS_HEADINGS, lines)  # :31


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers, and it is a `MENU_GAPS` entry rather than a `MENU_ROWS`
#: one: `MENU_ROWS` is the table of labels a click *runs*, and this one ends at a window.
#: `thread_lister.MENU_GAPS` and `image_info`'s are the precedent for a module that declares
#: gaps and no rows — **and no `MENU_COMMAND`**, which `executer._register_module` reads as a
#: module whose labels all refuse (`calibrator` is where that shape is spelled out).
MENU_GAPS = {
    "List Shortcuts": NOT_TRANSCRIBED_SENTENCE,   # IJ_Props.txt shortcuts04
}
