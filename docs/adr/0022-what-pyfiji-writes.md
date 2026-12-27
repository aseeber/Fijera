---
status: accepted
date: 2026-11-05
deciders: aseeber
supersedes:
superseded-by:
---

# 22. PyFiji writes exactly two things: its own preferences file, and a plugin the user chose to install

## Context

[ADR 0011](0011-preferences.md) decides that PyFiji reads `~/.imagej/IJ_Prefs.txt` and never
writes it. The reasons it gives for the read-only half are measured and are not in question
here: a PyFiji save would rewrite the file Fiji reads during exactly the transition the
fidelity target exists for, and ij1's own save is lossy in ways that ADR measured — it drops
undotted keys no saver owns and rewrites `prefs.options` to a fixed point nobody chose.

What this record reopens is the **other** clause, two paragraphs down:

> **No PyFiji file either.** Layering one on top would mirror ij1's props-over-prefs chain,
> but nothing yet needs to persist anything, and inventing a precedence order for the dotted
> namespace — which ij1 has no equivalent of — is a decision with no evidence behind it.

That clause rests on an *if*, and the if has expired. Three rows now need to persist
something, and the mechanism queue had been holding all three behind one name,
`a preference write`:

| row | what it writes | ij1 |
| --- | --- | --- |
| `Help ▸ Examples ▸ Open as Panel` | `Control_Panel.@Main`, `Control_Panel.Help.Examples` | `SimpleCommands.java:189-190` |
| `Plugins ▸ Shortcuts ▸ Remove Shortcut...` | a receipt out of `Menus.pluginsPrefs` | `Menus.java:1529-1543` |
| `Plugins ▸ Utilities ▸ Monitor Memory...` | `.memory.loc` | `MemoryMonitor`'s close |

And a fourth row needs to write a *file* rather than a preference —
`Plugins ▸ Install...`, whose whole purpose is to put a `.class`, `.jar` or `.txt` where the
plugin scanner will find it next launch. It is not a preference and it is not ADR 0011's, but
it is the same question one level up — *what may PyFiji write* — and answering it in a
different record would leave two half-answers and no place to look.

[#646](https://github.com/aseeber/PyFiji/issues/646) is where both answers were ruled. The
owner delegated ten mechanism rulings on 2026-11-05 and the campaign operator made them; R3
and R4 are the two that decide what this port writes, and this record is them.

**One fact decided the shape of R3 and it is worth stating before the decision.** `Prefs.set`
has been in `ij1/prefs.py` since [#30](https://github.com/aseeber/PyFiji/issues/30), and
`Prefs.set(String,String)` — the overload all three rows above go through — was one function
when this ticket started. Nothing was missing. What stood in front of those rows was a
sentence in an ADR, which is why the queue entry for them could sit at *the broadest site
`mechanism_reach.SITES` has ever held* and still be a true account of where they stopped.

## Decision

### 1. PyFiji writes its own preferences file, in ij1's format, under the user's home

`~/PyFiji/PyFiji_Prefs.txt`. `prefs.pyfiji_prefs_dir` and `prefs.pyfiji_prefs_path` are the
two halves, and they are `Prefs.getPrefsDir`'s **third rung only**: ij1's first two look for
an existing `IJ_Prefs.txt` beside the working directory or in the ImageJ directory, which is
how a portable Fiji keeps its settings with it, and PyFiji is installed nowhere
([ADR 0020](0020-python-plugin-contract.md)) so there is no second place for it to be
portable to. A search with one rung is written as one rung.

**The format is `java.util.Properties.store`, transcribed.** `prefs.save_convert` is
OpenJDK's `saveConvert` and `prefs.store_properties` is `store0`, so the file is the same
`key=value` grammar `prefs.parse_properties` has read since #30 and a row's `prefs=` cell is
graded on the same key and value lines ij1 would have written. Two divergences, both declared
at the function:

* **the stamp is an argument where Java calls `new Date()`**, so a test can assert the whole
  file rather than every line but one;
* **the keys are sorted where `Properties` iterates a hash table**, because `Properties`
  extends `Hashtable` and nothing in Python reproduces that order. It is unobservable in a
  `prefs=` cell, which is a diff of keys and values. The committed
  [`ij-prefs-fixture.txt`](../wayfinder/ij-prefs-fixture.txt) *looks* sorted only because
  `tools/prefs_audit.py --fixture` sorts it, and is not evidence about ij1's order.

**`IJ_Prefs.txt` stays read-only, and that is now enforced rather than observed.**
`prefs.save` refuses any destination whose *name* is `IJ_Prefs.txt`, at the only statement in
the port that can write a preferences file. A name test and not a path test on purpose: a
path test would pass for an `IJ_Prefs.txt` anywhere but the three rungs, and it is the file
Fiji reads wherever a portable install put it. `test_the_registry_never_writes` has been
rewritten from *there is no save* to *the save will not write that file*, which is the claim
ADR 0011 section 1 was always making.

**The file is not named `IJ_Prefs.txt`, and the reason is `prefs_path`'s first rung.** Both
ij1 and this port look for `IJ_Prefs.txt` in the current directory before anywhere else, so a
PyFiji launched from its own preferences folder would read its own file as Fiji's. One
character of distinctness buys that back and the format is identical either way. Rejected:
the same filename, which would have made *"the format is ij1's"* structural at the cost of a
real confusion a user could reach by `cd`.

### 2. Read order: PyFiji's file wins, `IJ_Prefs.txt` supplies the rest

`prefs.load` reads ij1's file into the table exactly as it did, then layers PyFiji's own over
it. A key PyFiji's file does not hold still comes from `IJ_Prefs.txt`, under ADR 0011 section
2's existing key list, unchanged.

This is `Prefs.java:207-208`'s chain with the ends swapped, and the swap is the decision:
there the **shipped** `IJ_Props.txt` wins over the user's file, here the file the user's own
last PyFiji session wrote wins over the one a Fiji beside us wrote. ADR 0011 called inventing
a precedence *"a decision with no evidence behind it"*, and the evidence it was short of is
what a row needs: `Open as Panel` writes `Control_Panel.@Main` and the next launch has to
read back what PyFiji stored, not what Fiji stored, or the row does not persist at all. There
is exactly one sensible order once something writes, which is why the clause could not be
settled before anything did.

`prefs.pyfiji_loaded_path` is the second accessor. `loaded_path` still answers ij1's file,
because that is what it has always meant and what every caller reads.

### 3. Only keys with a transcribed save site are written

`prefs.save` is `Prefs.savePreferences` (`Prefs.java:491-534`) in ij1's statement order. Each
statement is either executed — because this port has the producer ij1 calls — or named in
`prefs.SAVE_GAPS` with the ij1 line and what is in the way. This is
[ADR 0007](0007-image-data-model.md) section 7's `persisted` rule finally having a file to be
true about: a key with no live save site cannot claim to persist, and now a key with no
*transcribed* save site cannot silently appear in a file either.

Built: `dir.image`, `jpeg`, `fps`, `div-by-zero`, `noise.sd`, `savePluginPrefs`' whole dotted
namespace, and the `ParticleAnalyzer`, `Analyzer`, `ImportDialog` and `NewImage` delegates,
all four of which this port already had and nothing called.

Named in `SAVE_GAPS`: the four colours (`ij.util.Tools.c2hex` has no counterpart), the two
packed option words (`saveOptions` packs 31 live statics and this port keeps the word rather
than the fields), `threads` (`Prefs.threads` is a static `getThreads` fills lazily and
`get_threads`' own docstring declines to keep), `ImageJ.savePreferences`' window locations,
`PlotWindow`'s, and `Menus.savePreferences`' three groups.

**`new Properties()` at `:495` is reproduced, so a save is lossy and the layering is what
makes that affordable.** ij1's own save drops every undotted key no delegate re-puts;
PyFiji's drops those and the `SAVE_GAPS` entries besides — **eleven** as of #655, and the
figure is read off `len(prefs.SAVE_GAPS)` rather than counted here, because this sentence
said *eleven* while the dict held **twelve** from the day it was written, and #655's own
first draft of this correction said *ten*. Two readings of one number, two errors, and both
were the same mistake: a count written beside a dict instead of taken from it. Because
section 2 falls through to `IJ_Prefs.txt`, a key PyFiji does not write is not a key PyFiji
forgets.

**`Menus.pluginsPrefs` is kept and saved, and this record said so without building it.** The
field had no counterpart in `ij1/menus.py` — `menus.py:2203` was the statement that declined
it — so `plugin00` was a `SAVE_GAPS` entry rather than a written key, and
[#655](https://github.com/aseeber/PyFiji/issues/655) and
[#656](https://github.com/aseeber/PyFiji/issues/656) were named as the tickets that would
fill it. What this decision settled for them is that there is somewhere to put it: a shortcut
installed through `Plugins ▸ Shortcuts ▸ Add Shortcut...` may leave a receipt, and
`uninstallPlugin` may take one out.

### Addendum (#655, 2026-11-07): the receipt is written, and `Menus.savePreferences` is one
### statement of three

[#655](https://github.com/aseeber/PyFiji/issues/655) built it. `menus._plugins_prefs` is the
`Vector`, `menus.save_preferences` is `Menus.java:1684-1703`, and `prefs.save`'s `:515` slot
is a call rather than a comment — so `plugin00`, `plugin01`, … are keys PyFiji writes, and
`SAVE_GAPS` falls **twelve → eleven**, derived with `len()` rather than counted.

**Two of that method's three statements stay in `SAVE_GAPS` and neither is this ticket's
doing.** `recent<NN>` is read off `openRecentMenu.getItemCount()` and PyFiji builds no
`Open Recent` submenu; `menu.size` is the static `Menus.setFontSize` writes, which this port
does not keep — `menus.menu_font_size` reads the preference itself, so a save there would
echo the key it had just loaded. The partition is kept in **one** table, `prefs.SAVE_GAPS`,
rather than split between the two modules, because the test that grades *every key ij1's
save writes* reads one table and reading two would let a key fall between them.

**What the round trip costs, stated where the decision is.** A PyFiji launched beside a
configured Fiji reads that install's `pluginNN` keys, keeps the receipts its own
`install_plugins` accepted, and writes **those** back at quit — so a receipt ij1 would have
kept and PyFiji drops (`Menus.java:621`'s `found` test, for a plugin class PyFiji cannot
find) is gone from PyFiji's file for good. It is still in `IJ_Prefs.txt`, which PyFiji never
writes, so Fiji is unaffected; what diverges is PyFiji's own copy. That is section 2's
layering doing exactly what it was decided to do, and it is the first key family where the
layering can **lose** a row rather than merely shadow one.

**The cost of `savePluginPrefs` being faithful is worth naming.** It copies every dotted key
in the table back, loaded plugin or not — 144 of the team's 196 keys survive a save on that
rule alone — so the first quit of a PyFiji launched beside a configured Fiji inherits that
install's whole dotted namespace, and section 2 then makes PyFiji's copy win for ever after.
A change the user later makes in Fiji stops reaching PyFiji for those keys. That is ij1's
behaviour reproduced ([ADR 0005](0005-fiji-window-target.md)) and it is the known cost rather
than an oversight; see *What would overturn this* below.

### 4. The save happens at quit, and no test may write under the real home

`imagej.run` calls `prefs.save()` at `ImageJ.java:864`'s slot — after both cancel returns, so
a cancelled *Are you sure* or a cancelled `closeAllWindows` writes nothing, and before
`IJ.cleanup()` and the dispose. ij1's `catch (Throwable)` at `:535-542` is **not**
reproduced: it swallows a failed save into a `TextWindow` and a four-second wait, and
[ADR 0018](0018-refusal-classes.md)'s narrowing applies — a save that silently did nothing is
the one outcome this decision exists to make impossible.

`prefs.set_pyfiji_prefs_dir` redirects the file and
`tests/conftest._pyfiji_preferences_go_to_a_temporary_directory` is a session-scoped autouse
fixture that points it at a `tmp_path`. **`prefs.reset()` deliberately does not clear the
redirect**, which is the whole of its safety: several hundred tests call `reset`, and a reset
that restored the real home would re-arm the hazard mid-session with nothing to notice. It is
the sibling of `_the_install_is_left_as_it_was_found` and was written for the same reason
[#236](https://github.com/aseeber/PyFiji/issues/236) gives — a write going somewhere nobody
is looking is cheapest to prevent and dearest to detect.

### 5. `Install...` writes the user's chosen file into the plugins directory PyFiji loads from

R4, recorded here so that one record says what PyFiji writes.

`PluginInstaller.install` (`PluginInstaller.java:86`) writes the file the user chose into the
directory the user confirmed in ij1's own chooser. That is a user's explicit act whose whole
purpose is that write, like `File ▸ Save As`; it is not silent shared state, which is what
ADR 0011 guards against. The directory is `Menus.getPlugInsPath`'s counterpart — the plugins
directory PyFiji already scans (ADR 0020) — and nowhere else. Tests write into a temporary
install.

Implemented by [#656](https://github.com/aseeber/PyFiji/issues/656), not here. What is
decided now is the rule, so that ticket argues about `PluginInstaller` and not about whether
PyFiji may write at all.

## Consequences

**`Help ▸ Examples ▸ Open as Panel` runs, and its cell reproduces on the first drive.**
`command-effects.tsv:420` is
`prefs=(+.Control_Panel.Help.Examples=144 107 261 373,~.Control_Panel.@Main=1212 247 136 402>51 22 136 426)`
and the port produces both terms. The `@Main` value is the interesting one:
`SimpleCommands.java:189` writes a width of **92** and Fiji leaves **136** behind, because
`ControlPanel.restoreGeometry` hands the rectangle to a decorated frame and Win32 declines a
tracking width below its minimum. `image_window.MIN_FRAME_WIDTH` is that number, measured at
[#295](https://github.com/aseeber/PyFiji/issues/295) from two specimens computing 122 and 90
and both coming back 136 — so **three independent records agree on it**: that measurement,
`ij-prefs-fixture.txt:7`'s `136 402` from a different session at a different origin, and this
cell. `ui/control_panel.TreePanel.set_bounds` applies the floor, where the window is.

**Four listeners are wired that ADR 0011 had kept named.**
`ControlPanel`'s `ComponentListener` (`:772-781`), its `windowClosing` (`:945-950`),
`clearProperties` (`:435-442`) and `recordGeometry`'s own write (`:503`). The first of those
is what makes the cell reproduce, and wiring it needed one measurement rather than one
reading: **Qt delivers no `moveEvent` to a widget that has never been shown**, so
`set_bounds` calls the adapter's body explicitly. AWT fires `COMPONENT_MOVED` from `setBounds`
whether or not the frame is showing, so the explicit call is ij1's behaviour and not a
workaround; on a shown window both doors fire and `recordGeometry` is idempotent.

**`ij.plugin.SimpleCommands` has no refusing row left.** `simple_commands.MENU_GAPS` is empty
— the hub [#147](https://github.com/aseeber/PyFiji/issues/147) raised twenty refusals on, at
zero — and the last one left **without a line of ij1 being transcribed for it**. The test
pinning that pair had said, one landing earlier, that *the one left cannot be paid*. It was
true of code and false of the tree.

**`a preference write` is the first name `command_survey.MECHANISM_NAMES` has lost to a
ruling rather than to a transcription**, and `mechanism_reach.SITES` shows why no instrument
could have said so: its site set was `("ij.Prefs", "set")`, a method the port had built 619
tickets earlier. A `(class, method)` pair records where a row reaches a mechanism and never
whether the thing in the way is code. Two entries were filed as *a decision rather than a
thing* and the other one — `the plugins directory PyFiji may write into` — is still queued,
which is section 5's row.

**One sentence in `ij1/imagej.py` lost one of its two reasons.**
`docs/wayfinder/empty-cells.tsv:12` excludes `File ▸ Quit` from the effect reference because
it *ends the JVM* **and** because `Prefs.savePreferences` *"rewrites IJ_Prefs.txt"*. The
second is now a fact about Fiji that PyFiji does not share. The row is still excluded, on one
reason instead of two.

**What this does not decide.** The window-geometry keys — `imagej.save_window_locations` still
answers titles and writes nothing, and `ImageWindow.LOC_KEY`'s suppression at
`ImageJ.java:863` stays a comment, because removing a key nothing writes is a statement with
no effect dressed as a transcription. [#657](https://github.com/aseeber/PyFiji/issues/657) is
the ticket.

> ## Addendum, #657: the location family is built, and the remaining geometry keys arrive
> with their windows
>
> [#657](https://github.com/aseeber/PyFiji/issues/657) is the ticket the clause above named,
> and it answers the question in two halves rather than one.
>
> **`Prefs.saveLocation` and `Prefs.getLocation` are transcribed** (`Prefs.java:639-642` and
> `:647-671`), with `gui.get_screen_bounds(point)` — `GUI.getScreenBounds(Point)` — built
> under them for `:657`'s offscreen guard, and `prefs.DO_NOT_SAVE_WINDOW_LOCS_BIT` for
> `:640`'s gate. `Plugins ▸ Utilities ▸ Monitor Memory...` writes `.memory.loc` through them
> at its own `close()` and reads it back at its own open, which is `command-effects.tsv:394`.
> The key is dotted, so `savePluginPrefs` carries it to the file under section 3's existing
> round-trip rule and no `SAVE_GAPS` entry moved.
>
> **The remaining geometry keys stay where section 3 put them**, and the rule is now stated
> rather than implied: *a geometry key arrives with the window that writes it*. That is the
> same clause this section already applied to `ThresholdAdjuster`'s six, `ContrastAdjuster`'s
> one, `TextWindow`'s three, `Recorder`'s mode, `Editor`'s six and `Commands`' two — #657
> extends it to the two it had left open, and gives each a reason that is no longer *"there
> is no location family"*:
>
> * **`imagej.save_window_locations`'s five windows** (`ImageJ.java:872-896`). The method
>   answers which of the five titles is registered and writes nothing, because the non-image
>   window protocol is `get_title()` and `to_front()` and neither of those is a position.
>   Giving `ui/plug_in_frame.PlugInFrame` a `location()` would make all five writable at once
>   and would land five keys on a quit whose cells no reference grades — which is the false
>   green `CLAUDE.md` exists to prevent, five times over.
> * **`SAVE_GAPS["ij.x"]`**, the main window's own position (`ImageJ.java:719-723`). `ij1/`
>   has no seam for it: `gui.max_window_bounds` and its two siblings answer about *screens*,
>   and none of them answers where the application put itself. It is the same absence
>   `prefs.get_location` declares from the reading side — `:659-668`'s `locKeys` arm is the
>   one clause of that method this port does not make, and it needs
>   `IJ.getInstance().getLocation()`.
>
> **What that costs, stated rather than left to be found.** A PyFiji that quits does not
> remember where its main window or any of those five were; a Fiji started afterwards reads
> its own `IJ_Prefs.txt` for them and is unaffected, because section 2 falls through and
> section 1 keeps that file read-only. And `prefs.get_location` accepts one class of point
> ij1 would refuse: a location on a secondary monitor, read by a session whose main window is
> on the primary one. It is on a screen either way — `:658` has already said so — so the
> divergence is a window appearing where the user left it in a case ij1 declines to.
>
> **What would overturn this.** A fourth seam for the main window's location, which would
> make `ij.x`, `ij.y` and `:659-668` all payable at once, and whose cost is one more thing
> `ui/main_window` installs. The reason not to take it here is that nothing needs it: no row
> reads those keys and the `locKeys` arm is unreachable on a one-monitor desktop. If a ticket
> ever drives a two-monitor launch and finds a window opening where ij1 would have centred
> it, that is the measurement, and `docs/wayfinder/ij-prefs-audit.md` is where the keys are
> censused. `ThresholdAdjuster`'s six keys, `ContrastAdjuster`'s one, `TextWindow`'s three,
`Recorder`'s mode, `Editor`'s six and `Commands`' two are each named at their own absence and
each arrives with the window that writes it. `Edit ▸ Options ▸ Reset... `'s delete arm
(`Prefs.java:527-532`) is `options.NOT_TRANSCRIBED["reset"]` and nothing in this port sets the
flag.

**What would overturn this.** Section 3's `savePluginPrefs` round-trip is the clause most
likely to be wrong, and the measurement that would say so is a user reporting that a setting
they changed **in Fiji** stopped reaching PyFiji after a quit. The place to read it is a diff
of `~/PyFiji/PyFiji_Prefs.txt` against `~/.imagej/IJ_Prefs.txt` on a machine that has run
both: if PyFiji's copy is masking keys no PyFiji code path writes, the answer is to narrow
the round-trip to keys this session actually set. That is a divergence from
`savePluginPrefs`, which ADR 0005 would otherwise forbid, so it needs its own ruling and is
not a repair anybody should make quietly. Committed to the current reading:
`prefs.save_plugin_prefs`, `prefs.load`'s layering, `tests/test_prefs.py`'s round-trip
assertions, and `Open as Panel`'s cell — which is produced by two dotted keys and would
survive the narrowing, because both of them are keys this session set.

Section 1's filename is the other reversible choice, and what would overturn it is the
opposite of what motivated it: if a ticket ever wants ij1 itself to read PyFiji's file — a
migration, or a Fiji started from the same folder on purpose — the distinct name is in the
way and `PYFIJI_PREFS_NAME` is the one constant to move.

## Addendum (#684, 2026-12-27): moving the home directory to `~/Fijera/Fijera_Prefs.txt` with one-way read-only fallback

With the project renamed to **Fijera**, user-visible home-directory files move from
`~/PyFiji/` to `~/Fijera/`:

- **Preferences:** `~/Fijera/Fijera_Prefs.txt` (`prefs.FIJERA_PREFS_FOLDER_NAME = "Fijera"`,
  `prefs.FIJERA_PREFS_NAME = "Fijera_Prefs.txt"`, with `PYFIJI_PREFS_FOLDER_NAME` and
  `PYFIJI_PREFS_NAME` retained as aliases pointing to the active Fijera names so existing
  callers stay compatible, and `SAVE_COMMENTS = "Fijera Preferences"`).
- **Crash logs:** `pyfiji.ui.crash_log.default_crash_log_path()` resolves directly through
  `prefs.pyfiji_prefs_dir()`, so `crash.log`, `crash-native.log`, and `crash-previous.log`
  move into `~/Fijera/` automatically (with `FIJERA_CRASH_LOG` continuing to override).

**One-way read-only migration from legacy `~/PyFiji/PyFiji_Prefs.txt`.** On `prefs.load()`,
`IJ_Prefs.txt` is still loaded first (and stays strictly read-only). Next, if
`~/Fijera/Fijera_Prefs.txt` exists, it layers on top and loading stops. Only when
`~/Fijera/Fijera_Prefs.txt` does **not** yet exist — and only when the test directory
override (`prefs.set_pyfiji_prefs_dir(...)`) is **not** active — `prefs.load()` checks for
legacy `~/PyFiji/PyFiji_Prefs.txt` and layers it read-only without modifying or deleting
the legacy folder. On the next quit, `prefs.save()` creates `~/Fijera/` as needed and writes
exclusively to `~/Fijera/Fijera_Prefs.txt` (still refusing any destination named
`IJ_Prefs.txt`). Every launch after that reads only `~/Fijera/Fijera_Prefs.txt` over
`IJ_Prefs.txt`, so stale keys in an abandoned `~/PyFiji/` folder cannot shadow newer
`IJ_Prefs.txt` values indefinitely.

**Rejected alternatives:**
- *Clean break with no fallback:* would silently drop saved themes and plugin prefs for users
  upgrading from pre-rename builds.
- *Permanent three-layer read (`IJ_Prefs.txt` < `PyFiji_Prefs.txt` < `Fijera_Prefs.txt`):*
  would let removed or stale legacy keys resurface even after `Fijera_Prefs.txt` exists.
