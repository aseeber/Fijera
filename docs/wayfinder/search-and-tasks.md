# Fiji's search field and task monitor, measured

The evidence behind [ADR 0013](../adr/0013-search-and-tasks.md), for
[Make Fiji's search field and task monitor actually work](https://github.com/aseeber/PyFiji/issues/15).

[#8](https://github.com/aseeber/PyFiji/issues/8) measured both widgets' geometry and
the search field's prompt text and stopped there, so four things this ticket needed had
never been measured. Three probes, all regenerable, all writing to `build/searchbar/`:

| probe | what it answers | committed dump |
|---|---|---|
| `tools/searchbar.js` | the field's own look, the surface it opens, the Tasks window, which row owns Ctrl+L | [`search-reference.tsv`](search-reference.tsv) |
| `tools/taskmonitor.js` | whether a running ij1 command registers as a task | [`task-monitor-reference.tsv`](task-monitor-reference.tsv) |
| `tools/startup_line.js` | Fiji's assembled startup status line | [`startup-line-reference.tsv`](startup-line-reference.tsv) |

## 1. The field's own look

`fiji-vs-imagej1.md` §2 said this was *"not measured, and so is not claimed"*. It is
now:

```
net.imagej.legacy.search.SearchBarHacker$1LegacySearchBar
  extends org.scijava.ui.swing.search.SwingSearchBar
  extends javax.swing.JTextField
  bounds       447,0  142x26
  font         Segoe UI 12, plain
  foreground   rgb(150,150,150)
  background   rgb(255,255,255)
  border       javax.swing.border.CompoundBorder, insets 5,5,5,5
  opaque       false
  getText()    "Click here to search"
  isEditable() true
  caret        rgb(0,0,0)      selection  rgb(38,117,191)
  listeners    focus: MutableCaretEvent, SwingSearchBar$2, FlatCaret,
                      FlatUIUtils$RepaintFocusListener
               key:   SwingSearchBar$SearchBarKeyAdapter
  document     javax.swing.text.PlainDocument
```

Two mechanisms rather than colours. **The prompt is real text**: `getText()` returns it
and the field is editable, so it is content in the document shown in grey, and
`SwingSearchBar$2` clears it on focus. Qt's `setPlaceholderText` looks identical at rest
and differs the moment there is a caret. And **Segoe UI is FlatLaf's face, not ij1's** —
Fiji themes its Swing surfaces FlatLaf Light while leaving ij1's AWT windows alone, so
this widget is set differently from the status label beside it.

## 2. What typing opens — a dialog, not a popup

```
javax.swing.JDialog @ 1552,117  816x339          title "Quick Search"
  FlatTitlePane                        800x31
  SwingSearchBar$SwingSearchPanel      800x300
    JSplitPane
      JScrollPane > JViewport > JList  256x300    9 elements for "8-bit":
          SearchResultHeader                        4 headers
          ModuleSearchResult                        3 results
          DefaultSearchOperation$SearchAttempt$1     1 in-flight
      JPanel                           539x300
        JLabel     <html><h2><u>8-bit</u></h2>
        JLabel/JTextArea pairs:
          Menu path    Image › Type › 8-bit
          Identifier   legacy:ij.plugin.Converter("8-bit")
          Location     /C:/Utility/Fiji.app/jars/ij-1.54p.jar
        JButton  Run  /  Help  /  Source
```

The main window is at `1552,0 625x116`, so `1552,117` is immediately below it. Every
class is `org.scijava.ui.swing.search` or FlatLaf. The menu-path separator is **U+203A
`›`**, where ij1's `CommandFinder` uses a plain `>`.

Two windows exist from startup and stay invisible: `Tasks` (216×304, a `JScrollPane`
over a 2-column `JTable`, 0 rows) and `Console` (576×478).

## 3. An ij1 command is not a task

The load-bearing measurement, and **the control is half of it**. A 120-slice 2048²
stack through `Gaussian Blur... sigma=8 stack`, sampled every 100 ms:

| t (ms) | ij1 `showBar` | ij1 `slowX` | monitor value | indeterminate | Tasks rows |
|---|---|---|---|---|---|
| 2 | false | 0 | 0 | false | 0 |
| 175 | **true** | 0.0042 | 0 | false | 0 |
| 406 | true | 0.0417 | 0 | false | 0 |
| … | true | … | 0 | false | 0 |
| 5996 | true | **0.9875** | 0 | false | 0 |
| 6102 | false | 0 | 0 | false | 0 |

55 samples. ij1's own bar moved through its whole range; the monitor never moved and
the task list never gained a row. Fiji's monitor tracks SciJava `Task`s and a legacy
ij1 command never creates one — so **it is inert for every operation PyFiji has or
plans**, and an empty bar is the faithful state.

`ij.gui.ProgressBar` exposes no value; the readouts are its private `showBar`, `slowX`
and `fastX` (`ProgressBar.java:20,29,30`), the box and dot of its dual display.

**The first attempt at this proved nothing** and is worth recording. It guessed a field
name (`percent`, which does not exist) and used a single 4096² plane that finished in
1.5 s, so it sampled a monitor at 0 while nothing was running — the exact failure
`docs/agents/measuring.md`'s *"a reference asset nobody diffs against is not evidence"*
warns about, in its other form: a reading with no control.

## 4. Which row owns Ctrl+L

`IJ_Props.txt` inside `ij-1.54p.jar`, so ij1's own bindings:

```
utilities02="Find Commands...[l]",ij.plugin.CommandFinder      -> Ctrl+L
utilities03="Commands...[L]",ij.plugin.frame.Commands          -> Ctrl+Shift+L
popup10=Find Commands...                                        (image popup too)
```

and `Plugins ▸ Utilities ▸ Search...` is `ij.plugin.SimpleCommands("search")`, which is
`IJ.runMacroFile("ij.jar:Search", …)`. So **ij1 ships three search surfaces.**

Fiji's live menu bar, measured:

| row | command | shortcut |
|---|---|---|
| `Plugins ▸ Utilities ▸ Focus Search Bar` | `command:net.imagej.legacy.search.FocusSearchBar` | **Ctrl+L** (76) |
| `Plugins ▸ Utilities ▸ Commands…` | `ij.plugin.frame.Commands` | Ctrl+Shift+L (276) |
| `Plugins ▸ Utilities ▸ Find Commands…` | `ij.plugin.CommandFinder` | **none** |
| `Edit ▸ Options ▸ Search Bar…` | `command:net.imagej.legacy.search.SearchOptions` | none |
| `Plugins ▸ Utilities ▸ Find Ops…` | `command:net.imagej.ui.swing.ops.FindOps` | none |

So Fiji does not take `Find Commands…`'s shortcut so much as **add a row that owns it**
and leave the old row unbound.

> **Corrected by [#109](https://github.com/aseeber/PyFiji/issues/109): it takes it, and
> it does so on purpose.** That reading was the only one the measurement supported — a
> row with no accelerator and a table entry naming a different row is equally consistent
> with *"nobody rebound it"*. The bytecode is explicit:
> `SearchBarHacker.addSearchBar` calls `nullShortcut(helper, "Plugins", "Utilities",
> "Find Commands...")`, which finds that row by label and calls `deleteShortcut()` on it,
> and then writes `"Focus Search Bar"` at key 76 in a **separate** statement. Two
> deliberate acts behind one `overrideShortcut` flag, not one act with a side effect —
> and the table entry is an *overwrite* of ij1's, which is why the table stays 57.
> `fiji-vs-imagej1.md` §6a has the disassembly and
> `pyfiji.fiji_hooks.add_search_bar` the port.
>
> This is `CONTEXT.md`'s forty-ninth caution from the other side: there, a patch that
> *would* explain a row turned out not to have; here, a mechanism nobody had looked for
> turned out to be doing exactly what the rows looked like.

## 5. The startup status line, called rather than reconstructed

`fiji-vs-imagej1.md` recorded this as *"not captured"*, because `--run` replaces the
label with `Running command: …` before any script can read it, and reconstructed it
from measured substitutions. **The reconstruction was wrong twice.**
`ImageJ.version()` is private (`ImageJ.java:416`), so calling it by reflection is the
measurement:

```
ImageJ.VERSION                      1.54p
ImageJ.BUILD                        (empty)
IJ.getVersion()                     2.14.0/1.54p
Menus.nPlugins                      843
Menus.nMacros                       17
Menus.getCommands().size()          913
ImageJ.version() [reflected]        (Fiji Is Just) ImageJ 2.14.0/1.54p; Java 1.8.0_322 [64-bit];
reassembled via IJ.getVersion()     ImageJ 2.14.0/1.54p; Java 1.8.0_322 [64-bit];
version() == reassembled?           false

startup.line   (Fiji Is Just) ImageJ 2.14.0/1.54p; Java 1.8.0_322 [64-bit]; 843 commands; 17 macros
click.readout  (Fiji Is Just) ImageJ 2.14.0/1.54p; Java 1.8.0_322 [64-bit]; 256MB of 98086MB (<1%)
```

Two corrections. **The count is `getPluginCount()`, not the command table's size** —
`ImageJ.java:247` reads `m.getPluginCount()`, which is why stock ij1's line said `414`
where its table held 416, a discrepancy `fiji-vs-imagej1.md` recorded as unexplained.
Fiji's figure is **843**, not the 913 the reconstruction used. And Fiji patches
`version()` bodily, so the line carries the **`(Fiji Is Just) `** prefix — the same
string as the window title — which neither `ImageJ.VERSION` nor `IJ.getVersion()`
contains.

Both counts are `private static int` on `Menus` (`:65`) behind *instance* getters
(`:1223,1227`), so a static call throws. That threw in the first run, before
`w.close()`, and a `FileWriter` only flushes on close — **a five-minute launch that
wrote 0 bytes.** Hence the flush-per-row and the guard round every read in
`tools/startup_line.js`.

## 6. What PyFiji does with all of it

[ADR 0013](../adr/0013-search-and-tasks.md) holds the decisions. In short: the field
works and opens ij1's `CommandFinder` over the ten commands `executer.COMMANDS` holds;
`Ctrl+L` focuses it; the monitor stays inert because inert is faithful; and the status
line keeps `ImageJ.java:417`'s shape with PyFiji's own name, Python's version, and
`IJ.freeMemory`'s formatter over numbers `ctypes` reads from the OS.
