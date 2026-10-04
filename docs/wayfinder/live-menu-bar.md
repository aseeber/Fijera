# The menu bar after the build: a peer, two rows, and a name that came apart

[#515](https://github.com/aseeber/PyFiji/issues/515). The reading behind
`menus.set_menu_bar_peer`, `ui/main_window.add_item`, `hotkeys.install_hotkey`, and behind
the first `MECHANISM_NAMES` retirement in which **the name itself** is what the ticket
found to be wrong.

The ticket asked for five labels: `Add Shortcut... `, `Add Shortcut by Name... `,
`Refresh Menus`, `Install... ` and `Remove Shortcut...`. Two run, two re-file, one stays
exactly where it was.

## 1. The gap was a moment, and AWT is where the moment lives

`menus.install_plugin` has been complete since
[#76](https://github.com/aseeber/PyFiji/issues/76): the `MenuItem` at `Menus.java:1518`,
the accelerator code at `:1508` or `:1511`, `menu.add(item)` at `:1520`, the
`pluginsTable` entry at `:1522`. #306 named the mechanism *a menu bar that gains a row
after the build* precisely because nothing was missing from the method — *"the gap is
neither the class nor the method but the moment"*.

The moment is one line of `java.awt.Menu`:

```java
public void add(MenuItem item) {
    ...
    MenuPeer peer = (MenuPeer)this.peer;
    if (peer != null) { item.addNotify(); peer.addItem(item); }
}
```

**A `Menu` in AWT is the model and the widget at once**, and `peer != null` is the whole
difference between `Menus.addMenuBar`, where every `add` writes a list, and
`Menus.installPlugin`, where the identical statement puts a row on screen with its key
bound. ij1 never has to know which it is doing. PyFiji did: `ui/main_window._build_menus`
walked `menus.menu_bar()` once and built `QAction`s from what it found, so it was a
*reader* of the model rather than its peer, and a row added afterwards drew nothing.

So the build is the peer, spelled as AWT spells it:

| AWT | here |
| --- | --- |
| `Frame.setMenuBar(mbar)` | `menus.set_menu_bar_peer(self)`, the last line of `_build_menus` |
| `MenuComponent.getPeer() != null` | `menus.showing(menu)` |
| `MenuPeer.addItem` / `insertItem` | `MainWindow.add_item(menu, item, index)` |
| `MenuPeer.delItem` | `MainWindow.remove_item(menu, item, index)` |

`menus._item_added` and `_item_removed` are called from `Menu.add`, `Menu.insert`,
`Menu.remove`, the *move* inside `Menu.add`, and `PopupMenu.remove_all` — the five
statements AWT would notify from.

### `showing` asks identity, and that is load-bearing rather than tidy

`MenuItem` has no `peer` field here. Adding one would put a `__slots__` entry on all 1,069
rows to answer a question three statements ask, so `showing` walks the `parent` chain to a
root `Menu` and asks whether the peered `MenuBar` holds **that object**. A top-level menu's
`parent` is `None`, because `MenuBar.add` does not set one — AWT's own arrangement.

That single choice is why §3 below is a refusal and not a build: `Menus.updateImageJMenus`
constructs a *different* `MenuBar`, whose menus are not in the peered one, so every `add`
inside a rebuild is model-only without anything here having to know what a rebuild is.
`tests/test_live_menu_bar.py` asserts it by identity **and** by label together, because the
two disagree at exactly that point and a label-keyed `showing` would have turned `Refresh
Menus` green by accident.

### Two divergences, both declared

* **PyFiji peers after the walk; ij1 peers inside `addMenuBar`** (`Menus.java:271-273`,
  before `installPopupMenu` and before the bridge). So in Fiji the eight startup mechanisms
  add rows to a bar that is already realised, and in PyFiji they add rows to one that is
  not. Observable only to a mechanism that adds a row and then reads the widget back, and
  none of the eight does — each writes the tree and returns. It is why Fiji's own
  `*recent commands` appears today without any of this.
* **The listener goes on unconditionally**, which is `Menus.java:1521`'s
  `item.addActionListener(ij)`. `_fill` can ask `executer.answers(label)` first because the
  bar is walked *after* `register_menu_rows`; `add_item` cannot, because `installPlugin`
  writes `pluginsTable` at `:1522`, one statement *after* the `add` at `:1520`. ij1 has no
  such problem — `Executer.runCommand` reads the live table when the click arrives — so
  `MainWindow._run_added` asks the same question at the same moment, by calling
  `register_menu_rows()` before dispatching. That function's own docstring has promised
  since #71 that it is *"callable more than once"*; this is the second caller.

## 2. `Add Shortcut... ` and `Add Shortcut by Name... `, and what their cells cannot say

Both are `Hotkeys.installHotkey` (`:31-86`) and `byName` is the whole difference, which is
why #306 gave them one sentence and why they land together.

**The committed cell for `Add Shortcut... ` grades none of it.**
`command-effects.tsv:381` is `OK` with `-` in `after` and `-` in `obs` on both specimens:
of the harness's twenty-five terms, not one moved — while the row installed a menu row, an
accelerator, a command-table entry and a `Menus.pluginsPrefs` receipt.

The receipt **is** watched, by a different instrument. `options-census`' `shortcuts` term
is `Menus.pluginsPrefs` itself, and the first draft of this note read its `n=4` beside
`Remove Shortcut...` as evidence that the reference's `Add Shortcut... ` had installed
nothing. **It is not evidence of anything about this row.** That census drives **seven**
rows (`docs/wayfinder/the-options-census.md` §1) and this is not one of them, so the `n=4`
is its own control's reading. What the reference's `Add Shortcut... ` wrote is
**unmeasured**, by both instruments, in both arms.

So the landing is asserted in two pieces and they are different kinds of claim: the cell as
the invariance it is, read off the file for both specimens, and the install against the
model, the widget and the registry. Writing the second as if the reference agreed with it
would be claiming a reading nothing took.

**Both defaults are derived rather than written down.** Under macro options with neither
`shortcut=` nor `command=` in the string, `getNextChoice` returns each `Choice`'s selected
item, which is its first member: `getAllCommands()[0]` and `getAvailableShortcuts()[0]`.
`java.awt.Choice.select(String)` is a no-op for an absent item, which is how the static
`command = ""` at `Hotkeys.java:14` leaves index 0 selected — the same reading #174 took
for `Remove Shortcut...`' choice, one method down.

Three things only reading the source says, beyond §3 of `docs/wayfinder/shortcuts-rows.md`:

1. **The dialog title counts the commands on one arm only.** `:35` is
   `commands!=null?" ("+commands.length+")":""` and `:33` set `commands` to null for
   `install2`, so one row opens *Add Shortcut (N)* and the other *Add Shortcut*.
2. **`:37` indexes `shortcuts[0]` unguarded**, on both arms. A tree with no free shortcut
   left is an `ArrayIndexOutOfBoundsException`, reproduced as the `IndexError` Python gives
   for the same expression. `getAvailableShortcuts` offers ten digits, 52 letters and
   `F1`-`F12` against a handful of installed accelerators, so it cannot fire here; a guard
   would be a claim about a tree rather than a transcription.
3. **The three `IJ.showMessage` arms of one `switch` do not agree about their own title.**
   `:74` and `:77` pass `TITLE`; `:80` is the one-argument overload, so that box is
   captioned `Message`. All three are now *reachable* for the first time — they need a
   successful install before them — and all three land on `IJ.show_message`, whose
   `ij!=null` fork is `a modal message box`, somebody else's queue entry.

`Add Shortcut by Name... ` is the arm the reference did measure, and only because a macro
drove it: `getNextString` returns `""`, the three-probe ladder at `:49-59` finds none of
`""`, `" "` or `"..."`, and `IJ.error` logs and aborts. The log line reproduces byte for
byte; the `threw=java.lang.RuntimeException: Macro canceled` half is `Macro.abort()`
unwinding on a thread whose name ends `Macro$`, which `ij1/macro.abort` declares as a
divergence and this note does not restate.

## 3. The name came apart, and the entry had written down the clause that did it

`a menu bar that gains a row after the build` carried four labels and was retired whole.
Two ran; two re-file onto **`a menu bar rebuilt and replaced after the build`**, which is
`Menus.updateImageJMenus` on its own.

The split was predicted by the entry itself. #315 added `Refresh Menus` to the name with
this argument, in `imagej_updater.py`'s own words: *"It names the widest form of that
mechanism rather than the narrowest, and the difference is the finding: the two rows
already here add **one** row to a built bar, where this one replaces every row of it."*

**A widest-form name is a bet that the narrow case will not be paid first.** This is that
bet losing, and the vocabulary is the same size afterwards — one name out, one name in,
two rows green, two rows moved. Three consequences worth having:

* **`mechanism_reach.SITES` goes from two members to one.** The set held
  `(ij.Menus, installPlugin)` and `(ij.Menus, updateImageJMenus)`; the first left with the
  rows that reached it. The site's own comment had said *"this site is narrow today and is
  expected to answer a second row the day [#339] is taken"* — and the second row,
  `Plugins ▸ Install... `, is now one of the two under it, exactly where that sentence put
  it.
* **It does not return to `mechanism_reach.NARROW`.** #315 removed it when the second door
  widened the reach past one row; removing the first door again leaves `guarded` at 1 of
  422, but `NARROW`'s derivation also requires `partial == guarded` and `partial` reads 25.
  The membership is derived and `--check` agrees, which is the pin working in the direction
  it exists for: a narrow mechanism that arrived back silently would be a finding nobody
  wrote.
* **`claim_audit`'s residue falls 69 → 68 and nothing replaces the entry.**
  `Menus.installPlugin` was in that list because `transcribes` says the port *has* the
  method a refusal named — which is the same fact `MECHANISM_NAMES` built the whole name
  on. So the entry was the tool correctly reporting a sentence whose argument is *"the
  method is here and the moment is not"*, and it leaves the instant that stops being true.
  The successor sentences name `Menus.updateImageJMenus`, which the port does **not** have,
  so they are resolvable offline and pay no entry. First departure from that set with a
  successor sentence and no successor entry.

### What `Refresh Menus` owes now, and it is not what the old sentence said

Not *"somewhere for the result to go"* — there is one. Two things:

1. **The adoption**, ij1's `ij.setMenuBar(mbar)` at `Menus.java:271-273`: tear the
   `QMenuBar` down, re-walk the new tree, re-run `register_menu_rows`.
2. **A ruling on which of `_build_menus`' eight mechanisms re-run.**
   `Menus.updateImageJMenus` calls none of them, and Fiji's measured answer to that is not
   nothing: `docs/wayfinder/the-menu-census.md` §5 records **105 commands and 126 menu
   leaves gone** until the next restart, with `Menus.getCommands()` 917 → 812 and the
   `Window` menu no longer listing windows that are on screen. A PyFiji `Refresh Menus`
   that re-ran the bridge would be *better* than Fiji and therefore wrong; one that did not
   has to lose the same rows. That is a ruling, not a transcription, and this ticket did not
   take it.

`Install... ` re-files for the same reason and its refusal does not move: `:86`, on the
`Menus.getPlugInsPath()` read, which is where #482 left it and where #500 left it again.
Three tickets have now re-read that row and none has moved the statement.

## 4. `Remove Shortcut...` stays, and the persistence question is stated rather than taken

`Menus.uninstallPlugin` (`:1529-1543`) removes the first element of `Menus.pluginsPrefs`
whose text contains the command (`:1534`) and **touches no menu at all**, which is why
`removeHotkey`'s own dialog reads *"Shortcuts are not removed\nuntil ImageJ is restarted"*
(`Hotkeys.java:98`). So this row was never the install row's other half and is not one now:
the live bar changes nothing about it.

What it waits on is a `Vector` `menus.install_plugin` names at `:1523-1524` and deliberately
does not keep, because PyFiji writes no preferences and
[ADR 0007](../adr/0007-image-data-model.md) §7 leaves persistence undecided. **The question
is whether a session-scoped `pluginsPrefs` would be faithful**, and the arguments run both
ways:

* **For.** The reference's own measurement is session-scoped in effect:
  `options-census.pristine.a.tsv` reads `n=4>n=3` within one launch, and `Menus.savePlugins`
  — the only thing that makes the Vector outlive a process — runs at shutdown, which is a
  path `ij1/prefs.py` does not have. A list that exists for the length of a run reproduces
  every cell anyone has measured.
* **Against.** The receipt's whole purpose is the *next* launch: `installPlugins` reads
  `pluginNN` back at startup, and the three `*` rows on the team's tree exist only because a
  previous session wrote them. A Vector nothing persists reproduces the row's cell and
  misrepresents what the row is for, which is the shape ADR 0007 §7 exists to stop being
  decided by whichever ticket arrives first.

Left to the human, with the row refusing by name. It is one sentence of `hotkeys.py` and a
`MENU_GAPS` entry either way.
