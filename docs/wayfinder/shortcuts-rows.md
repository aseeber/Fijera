# `Plugins ▸ Shortcuts`, read row by row

[#306](https://github.com/aseeber/PyFiji/issues/306). The reading behind
`src/pyfiji/ij1/hotkeys.py`, and behind the two mechanisms
`tools/command_survey.py`'s `MECHANISM_NAMES` gained on the same commit.

`ij.plugin.Hotkeys` backs **seven** of this submenu's ten rows on the team's install.
`ij.plugin.CommandLister` backs `List Shortcuts`
([#338](https://github.com/aseeber/PyFiji/issues/338)); `-` at `shortcuts06` is a
separator; and `*recent commands` is Fiji's, installed by `fiji.util.Recent_Commands`
through the same `Menus.installPlugin` this note is mostly about
(`src/pyfiji/fiji_hooks.py:485`).

## 1. Three of the seven rows are another row's, and the reference proves it

`Hotkeys.run` is four `arg.equals` tests and an `else`
(`ij/plugin/Hotkeys.java:17-29`). The `else` is two lines:

```java
else {
    Executer e = new Executer(arg);
    e.run();
}
```

So a row installed by `Add Shortcut...` is a **label bound to another label**. On this
install three such rows exist — `plugin00`-`plugin02` of `IJ_Prefs.txt`
(`docs/wayfinder/ij-prefs-audit.md:31-33`) — and the claim that they do nothing of their
own is checkable without PyFiji in the picture at all: the harness drove both labels and
should have recorded the same observable twice.

It did. `docs/wayfinder/command-effects.tsv` holds these three pairs, and each pair is
equal field for field in `outcome`, `tier`, both passes' `obs` and both passes' `after`:

- `*Z Project...` (`:386`) and `Z Project...` — `nimg=2>3`, `titles=…|MAX_s.tif`,
  `img.px=d3ad2131>e37aeaca`.
- `*Tile` (`:387`) and `Tile` — one window moved and nothing else,
  `img.win=1564,137,170,146>168,94,170,146`.
- `*PNG...` (`:388`) and `PNG...` — `o.tif` rewritten as PNG bytes,
  `files=o.tif:224:ff14f723…>o.tif:1350:00803d13…`.

The only field that differs is `klass`, which is the point: the reference recorded two
different classes producing one observable. Nothing in this repository had put the two
rows side by side before, and `tests/test_hotkeys.py`'s first test is that comparison.

**What that buys PyFiji.** `*Z Project...` runs end to end, because `Z Project...` is
built. `*Tile` and `*PNG...` are transcribed rows that reach the rulings of
`Window ▸ Tile` ([#326](https://github.com/aseeber/PyFiji/issues/326)) and
`File ▸ Save As ▸ PNG...`, reported under
[#99](https://github.com/aseeber/PyFiji/issues/99)'s rule that the sentence names the
raiser when that is not the row. Counting either as unbuilt would put one gap in the
backlog twice — so all three leave it, and two of the three still refuse.

## 2. The two mechanisms are two doors to a post-build menu, and they are not halves

`Menus.installPlugin` and `Menus.uninstallPlugin` are ij1's only run-time writers of a
menu row, and reading them together is what separates the two rulings.

- **`installPlugin` (`ij/Menus.java:1479-1526`) adds a live `MenuItem` and an
  accelerator** — `menu.add(item)` at `:1520`, `pluginsTable.put` at `:1522`, the
  shortcut code at `:1508` or `:1511` — and *then* appends a receipt to `pluginsPrefs`
  at `:1524`.
- **`uninstallPlugin` (`:1529-1543`) touches only `pluginsPrefs`**, removing the first
  element whose text contains the command (`:1534`). It does not go near a menu, which
  is why `removeHotkey`'s own dialog reads *"Shortcuts are not removed\nuntil ImageJ is
  restarted"* (`ij/plugin/Hotkeys.java:98`).

`menus.install_plugin` is transcribed in full and has been since
[#76](https://github.com/aseeber/PyFiji/issues/76), whose one caller is Fiji's own
`*recent commands`. So `Add Shortcut...` is not waiting on a method. It is waiting on a
**moment**: `ui/main_window._build_menus` walks `menus.menu_bar()` once and
`executer.register_menu_rows()` registers once, both before any click, so a row added
afterwards draws no `QAction`, binds no key, and would reach `else_branch` if it were
ever clicked. The mechanism is therefore named *a menu bar that gains a row after the
build*, and `tools/mechanism_reach.py`'s `SITES` seeds it on `ij.Menus.installPlugin` —
the one entry in that table whose site is a method PyFiji has transcribed in full.

`Remove Shortcut...` gets the other name, `Menus.uninstallPlugin`, because there the
method really is absent and the Vector under it is one `menus.install_plugin` names at
`:1523-1524` and deliberately does not keep.

## 3. Four things the source says and nothing else does

1. **`getAvailableShortcuts` builds a `CommandLister` and throws the answer away.**
   `:156` is `String[] existingShortcuts = (new CommandLister()).getShortcuts();` and
   the local is never read; the loops below ask `Menus.shortcutInUse` instead, and
   `CommandLister.getShortcuts` has no side effect to leave behind — it copies two
   `Menus` tables into a fresh `Vector` (`ij/plugin/CommandLister.java:43-52`). So
   #338's class is *constructed* by this one and decides nothing in it. A reader pricing
   `Add Shortcut...` off the classes its arm names would have put #338 underneath it.

2. **`:145`'s `!shortcuts.contains(cmd)` is a test on the VALUES.**
   `java.util.Hashtable.contains` is `containsValue`, and `Menus.shortcuts` is
   `code -> label`, so the line asks *does this command already have an accelerator* and
   matches **by label**. Two of that line's other three filters are inert on the team's
   tree: no command table key begins with a space, and the longest is 26 characters
   against a bound of 35. The offered list is decided by the `*` test and this one.

3. **`Add Shortcut by Name...`' measured cell is a THROW and ij1 is doing as it is
   told.** Under macro options `getNextString` returns `""`
   (`ij/gui/GenericDialog.java:1509-1512`), so `:49-59` probes `""`, `" "` and `"..."`,
   finds none of the three, restores `command` and calls `IJ.error("Command not
   found:…")` at `:57`. That call carries a title, so `IJ.error` aborts the macro
   (`ij/IJ.java:843`, `:852`) — which is the `threw=java.lang.RuntimeException: Macro
   canceled` in `command-effects.tsv:382`. The arm a *click* takes is the one nothing has
   measured.

4. **`Remove Shortcut...`'s reference removes `*PNG...`, and only the sort says so.**
   `gd.addChoice("Shortcut:", shortcuts, "")` selects nothing, so `getNextChoice` returns
   index 0, and `getShortcuts` sorts `CASE_INSENSITIVE_ORDER`
   (`ij/plugin/Hotkeys.java:194`) — which puts `*PNG...` ahead of `*recent commands`,
   `*Tile` and `*Z Project...`. `docs/wayfinder/options-census.pristine.a.tsv` measured
   the removal as `n=4>n=3` on the `Menus.pluginsPrefs` term and #174 read the entry out
   of this ordering. PyFiji produces the same list with the same first member, which is
   what makes the ruling *"the gap is the removal and not the choice"* an assertion
   rather than a hope.

## 4. What the ticket left behind

Four rows, on three mechanisms — `a menu bar that gains a row after the build` (two
rows), `Menus.uninstallPlugin` (one) and `a displayed ResultsTable` (one, `List
Commands`, which builds its whole table and stops at `rt.show("Commands")`).

**Three rows now.** [#493](https://github.com/aseeber/PyFiji/issues/493) built
`ResultsTable.show` and `List Commands` runs — `list_commands` is `commands_table().show
("Commands")` and nothing else, which is what *"builds its whole table and stops at"* had
predicted it would cost. It is the first of this ticket's four to leave, and it left on a
mechanism this ticket did not name: the window was somebody else's class, which is the reason
the third mechanism was free here and the reason the row was cheap there.

The third of those was a name the queue already had, so seven rows cost **two** new
mechanism names. The residue is a shape none of the six class tickets before this one
had: not a collaborator class, a guard, a callee, this project's architecture or a
widget, but a *moment* — nothing in `Hotkeys.java` or `Menus.java` is missing, and two
rows wait on when PyFiji looks rather than on what it has.

## 5. The eighth row

[#338](https://github.com/aseeber/PyFiji/issues/338) took `List Shortcuts` and the submenu is
answered end to end. `docs/wayfinder/command-lister-rows.md` is its note; the mechanism is *a
non-image top-level window*, a **third** name the queue already had, so eight rows cost two
new ones between them.

## 6. The two install rows, and the name that did not survive them

[#515](https://github.com/aseeber/PyFiji/issues/515), and
`docs/wayfinder/live-menu-bar.md` is its note. §2 above said the gap was *"a **moment**"*
and that is what got built: `ui/main_window` is now the tree's peer in
`java.awt.MenuComponent`'s sense, so `Menus.installPlugin`'s `menu.add(item)` draws a row,
binds its accelerator and reaches `Executer`. `Add Shortcut... ` and `Add Shortcut by
Name... ` run.

**They left as a pair, which is §2's claim about them being tested rather than restated.**
#306 gave the two labels one sentence because they *"differ only in how their dialog asks
for a command and converge on the same `Menus.installPlugin` call"*; a reading that was
wrong about that would have landed one of them and left the other refusing. Neither
`hotkeys.MENU_GAPS` entry survives.

**`a menu bar that gains a row after the build` does not survive either**, and §4's count
is now the thing to read against it. That name was retired whole: of its four labels these
two ran, and `Help ▸ Refresh Menus` and `Plugins ▸ Install... ` re-filed onto `a menu bar
rebuilt and replaced after the build`, which is `Menus.updateImageJMenus` alone.
`mechanism_reach.SITES` lost `(ij.Menus, installPlugin)` with them.

`Remove Shortcut...` is exactly where §2 put it and the live bar changed nothing about it
— `uninstallPlugin` still touches only `Menus.pluginsPrefs` — except that the clause *"the
menu it leaves alone is the one `Add Shortcut...` is waiting for"* has gone from its
sentence, because nothing is waiting for that menu any more. What it waits on is a ruling
on whether a session-scoped `pluginsPrefs` is faithful under
[ADR 0007](../adr/0007-image-data-model.md) §7; `live-menu-bar.md` §4 states both sides and
takes neither.

## 7. What §1's reading was worth

§1 above priced that row correctly and this is the check on it. The claim was that
`Hotkeys.java:156` *"decides nothing"* and that a reader pricing `Add Shortcut...` off the
classes its arm names *"would have put #338 underneath it"*. Both held: #338 needed nothing
from this file, and it found the reverse dependency instead — `hotkeys.get_shortcuts` and
`CommandLister.getShortcuts` share a name, one file apart, and answer different questions.
The one thing §1 did not say is the sharper half of it: `CommandLister.getShortcuts` cannot
be *called* at all on a JVM with no menu bar, because `Menus.getShortcuts` at
`Menus.java:1351` has no lazy build and returns null. So the local `:156` throws away is one
ij1 could only ever have obtained after `addMenuBar`.
