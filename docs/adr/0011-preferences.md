---
status: accepted
date: 2026-07-27
deciders: aseeber
supersedes:
superseded-by:
---

# 11. PyFiji reads ij1's IJ_Prefs.txt, never writes it, and only for keys the registry names

## Context

[Decide whether PyFiji reads IJ_Prefs.txt, and which keys are behaviour](https://github.com/aseeber/PyFiji/issues/30)
asked three questions in order: which file, which keys, and when. `ij1/prefs.py`
already held the *shape* — `Key(name, default, load, save)` with `persisted` computed
from a live load and a live save both existing ([ADR
0007](0007-image-data-model.md)) — and deliberately read nothing.

Four facts constrain the answer, and three of them were not in the ticket.

**`Prefs` reads two files through one chained lookup.** `Prefs.java:207-208` is
`ijPrefs = new Properties()` and `props = new Properties(ijPrefs)`, so `props` holds
`IJ_Props.txt` — 378 keys, shipped inside `ij.jar` — with the user's file as its
*fallback*. `getInt`/`getColor`/`getString` therefore see both files with the shipped
one winning, while `Prefs.get(key, …)` reads only `ijPrefs` under `"." + key` and
cannot see `IJ_Props.txt` at all. Both halves are measured
([`prefs-reference.txt`](../wayfinder/prefs-reference.txt)): `props_own_size: 378`,
`ijPrefs_size: 196`, `getInt("prefs.options")` returning the user's value through the
chain, and `Prefs.get("images.location")` returning `<absent>`. **Overlap between the
two files today: zero keys**, so the precedence is real in the code and unexercised in
practice.

**The dot decides which namespace, and it decides persistence too.** `savePluginPrefs`
(`Prefs.java:674-680`) copies every dot-prefixed key straight back, whether or not its
plugin is even loaded, so **144 of the team's 196 keys round-trip on the leading dot
alone**. The other 52 survive only because a named saver owns them; an undotted key no
saver owns is silently dropped on the next save.

**Of 196 keys, 10 hold a value the team chose** — the whole audit is
[`ij-prefs-audit.md`](../wayfinder/ij-prefs-audit.md), regenerable with
`tools/prefs_audit.py`, one row per key with the ij1 read site and the literal default
at it so `is_default` is computed rather than asserted. The categories:

| category | keys | what it can change |
| --- | --- | --- |
| recent-commands | 101 | Fiji's own list; [#15](https://github.com/aseeber/PyFiji/issues/15)'s |
| behaviour | 34 | a setting a command reads |
| bio-formats | 24 | nothing — no JVM, so no `loci.plugins` |
| recent-files | 15 | `File ▸ Open Recent`'s rows |
| geometry | 13 | where a window opens |
| hotkey | 4 | **menu rows and accelerators** |
| last-path | 3 | which folder or file a dialog starts at |
| bitfield | 2 | 46 packed bits, 11 of them inert |

**And `prefs.options` is not configuration.** The team's `549601296` differs from ij1's
default in four of 31 bits, and `loadOptions` reads **none** of the four:

    549457938 - (1<<1) - (1<<12) + (1<<14) + (1<<17) == 549601296

which is ij1's own default put through exactly one save. One of the four is a live
trap: the file has `ANTIALIASED_TOOLS` **clear** while the running Fiji reports
`Prefs.antialiasedTools: true`, so a reader reproducing the file bit by bit would
switch off the toolbar antialiasing [#16](https://github.com/aseeber/PyFiji/issues/16)
and [#17](https://github.com/aseeber/PyFiji/issues/17) spent two tickets matching.
That is now `CONTEXT.md`'s thirteenth caution.

Nothing in the file reaches milestone 1: `useInvertingLut: false`,
`ImageConverter.getDoScaling: true`, `Prefs.getGuiScale: 1`, `Menus.getFontSize: 15`,
`Roi.getColor: #FFFF00` — every one a default, every one measured.

## Decision

**1. Read `~/.imagej/IJ_Prefs.txt`. Never write it.** `prefs.load(path=None)` runs
ij1's own search (`Prefs.getPrefsDir`, `Prefs.java:411-440`) minus the ImageJ-directory
rung PyFiji has not got; the current-directory rung *is* reproduced, because that is
how a portable install works and skipping it would make PyFiji read a different file
from a Fiji launched beside it. There is no `save`, and `test_the_registry_never_writes`
pins its absence. Writing was rejected twice over: a PyFiji save would rewrite the file
Fiji reads during exactly the transition the fidelity target exists for, and ij1's own
save is lossy in ways now measured — it drops undotted keys no saver owns and rewrites
`prefs.options` to the fixed point above.

**No PyFiji file either.** Layering one on top would mirror ij1's props-over-prefs
chain, but nothing yet needs to persist anything, and inventing a precedence order for
the dotted namespace — which ij1 has no equivalent of — is a decision with no evidence
behind it.

**2. Read the keys a built surface consumes, plus the four hotkeys.** Six keys are read
— `roicolor`, `showcolor`, `fcolor`, `bcolor`, `menu.size`, `gui.scale` — and the three
`prefs.options` bits PyFiji already cited. Everything else stays a registry entry with
no `parse`, which is the audit's line drawn in the type: `Key.read_from_file` is
`parse is not None and load is not None`, so a key ij1 does not load cannot be read
here whatever parser it carries.

> **A seventh key as of [#61](https://github.com/aseeber/PyFiji/issues/61), and it is
> the one this decision's *other* half was written for.** `File ▸ Open...` needs
> `dir.image` — the folder the dialog opens on, read through
> `OpenDialog.getDefaultDirectory`'s preference arm (`OpenDialog.java:236-237`). The
> count in the paragraph above is left as it was written and corrected here rather than
> silently edited, because `CONTEXT.md`'s thirty-second caution is about exactly this
> sentence shape; `tests/test_prefs.py` asserts the set and is the authority.
>
> Two things make it worth naming rather than adding quietly. It is the first read key
> whose value is **a teammate's own absolute path**, so it is the sharpest case for the
> read-never-write rule: ij1 rewrites it from `savePreferences()` on every quit, and a
> PyFiji that wrote preferences would move a committed line on any run that happened to
> open a file. And #61's measurement had to record it as a **shape** — `set:len=26,
> sep=true` — rather than a value, which is the same reason `ij-prefs-fixture.txt`
> carries `C\:\\fixture\\dir\\` in its place.
>
> The same ticket added two `prefs.options` bits, and one of them makes a point about
> this decision's audit rather than about the dialog: `JFILE_CHOOSER` (bit 5 of
> `options`) decides which file dialog `File ▸ Open...` shows, and `USE_FILE_CHOOSER`
> (bit 1 of **`options2`**) is one character away in the field name, defaults **on**,
> and is read by nothing in the whole install but the checkbox that sets it. Two
> similarly-named preferences with opposite values on the team's machine —
> `prefs.USE_FILE_CHOOSER_BIT`'s note is where a later reader meets that, and it is
> #33's dead-preference lesson recurring.

The hotkeys earn their place by being **the only part of this file visible in a
screenshot**. `plugin00`–`plugin03` add four rows to `Plugins ▸ Shortcuts` with
`Ctrl+U`, `Ctrl+Shift+J`, `Ctrl+0` and `Ctrl+9`, so that submenu has ten rows on the
team's machine and six on a fresh one — and since a popup is as wide as its widest
item and an accelerator sits inside that width ([#26](https://github.com/aseeber/PyFiji/issues/26)),
the rows are a pixel fact rather than a nicety. A row nothing backs is already the norm:
PyFiji's menu has some 900 of them.

**3. Reproduce both of ij1's read timings, and make the ordering loud.** `Key.timing`
is `CLASS_LOAD` or `CALL_SITE`, cited against the `load` site. Almost every core key is
a static initialiser read once at class load — `Roi.ROIColor` (`Roi.java:71`),
`Toolbar.foregroundColor` (`:102`), `Analyzer` (`:40`), `NewImage` (`:26-30`) — while
the dotted plugin keys are read per invocation, `ZProjector.method` being an *instance*
field initialiser (`ZProjector.java:27`) whose dialog writes the choice back with
`Prefs.set` (`:174`).

`ImageJ.java:160` calls `Prefs.load` as the opening statement of its constructor, ahead
of `Menus` (`:162`) and `Toolbar` (`:168`), so in ij1 every static initialiser runs
after the file is in memory *by construction*. Python has no such guarantee: a module
body runs at import, and `roi.py` and `toolbar.py` both read there. So `get` records
what it has served and **`load` raises `PrefsLoadedTooLate` if the file arrives after a
read** — the message names the keys that were already served from their defaults. It
fired twice while this was being built, once in a test.

**4. The Java `Preferences` store is not read** — `HKCU\Software\JavaSoft\Prefs`. Not a
new ruling but a derivation from two on the map: every key in it (`net.imagej.legacy`,
`net.imagej.ops`, `net.imagej.updater`, `firstRun-2.14.0\1.54p`) belongs to ImageJ2's
backend or its SciJava UI, both already out of scope. Recorded here so the derivation is
findable rather than re-done.

## Consequences

**Five docstrings stop hand-copying facts about a file nothing read.** `menus.py:54`
(`menu.size=15`, no `gui.scale`), `toolbar.py` (bit 23), `undo.py` and
`window_manager.py` (bit 30) and `executer.py` (`options2`) each asserted something
about the team's install in prose. `menu.size` and bit 23 are now read; the rest point
at the registry entry that carries the evidence.

**`gui.scale` refuses rather than diverges.** ADR 0001 pins it at 1.0 and every size in
the UI is derived there, so a file asking for 1.5 can be neither honoured nor ignored
quietly: `load` raises `NotTranscribed`, and `strict_gui_scale=False` is the explicit
way to proceed at 1.0 anyway.

**The application is machine-dependent and the test suite is not.** `prefs.load` is
called from `pyfiji.__main__` and nowhere else, with `--no-prefs` to skip it — which is
what a fidelity review on a differently-configured machine wants. The tests read a
committed fixture, [`ij-prefs-fixture.txt`](../wayfinder/ij-prefs-fixture.txt): the
team's file with the 18 filesystem-path values replaced and every other value intact,
so the parser meets all 196 keys and every escape without the repository carrying a
listing of anyone's drive.

**One defect of ij1's is reproduced deliberately.** `getColor` reads the key with
`getInt(key, 0xaaa)` and treats `0xaaa` as "absent" (`Prefs.java:810-811`) — but
`0xaaa` is a reachable colour, so a file saying `roicolor=#000AAA` gets the default
instead. ADR 0005 reproduces Fiji's defects rather than improving on them, and this one
costs a branch.

**A Properties file is not an INI file**, and `split("=")` gets the team's own file
wrong in four ways: escaped `#` `=` `:` and leading whitespace, double-escaped Windows
paths, three legal separators, and backslash line continuation. `parse_int` is
`Integer.decode`, which means a leading zero is **octal** — `jpeg=085` would be 69.

**The bracket-shortcut grammar exists now**, for one source of rows.
`menus.shortcut_code` is `convertShortcutToCode` verbatim and `parse_plugin_entry` is
`addPluginItem`, including the cases nothing in the team's file exercises: a function
key takes no menu accelerator and keeps its bracket, an unparseable bracket stays in the
label, and `lastIndexOf(',')` means a label may contain a comma where a class name may
not. `ij1/menus.py`'s table still does **not** use the grammar and its 25 hand-written
shortcuts are still a known gap.

**`main_window._build_menus` grew a shared row builder.** Accelerator handling was the
top-level branch's alone; the four hotkey rows are the first accelerators inside a
submenu, and a submenu that ignored the suffix would have rendered `*Tile ^^J` as
literal text and measured the popup too wide.

**597 tests pass** (595 before this ticket's last two), **55 of 55 mutants caught**.
Four survived a first pass and all four were plain test gaps rather than inert code —
notably the separator branch of `parse_plugin_entry`, which looked redundant because the
fallthrough finds the same label and differs only in the **class name**: ij1 returns
before `pluginsTable.put`, so a separator must not register a command.

**What this does not decide.** Whether PyFiji ever persists anything of its own, and
where; window geometry as a feature, which needs an image window that survives a
restart; the recent-commands list and the recent-files rows, which belong to
[#15](https://github.com/aseeber/PyFiji/issues/15) and to `File ▸ Open Recent`; and the
behaviour keys still unread, each of which arrives with the command that reads it.

**Which one arrived first was predicted wrong, and it is worth keeping.** This ADR named
`.zproject.method` — milestone 2's dialog default, the team's value **Max Intensity**
where a PyFiji reading nothing offers Average. What actually landed first was **`fps`**,
because [#38](https://github.com/aseeber/PyFiji/issues/38) made the play-pause icon
animate before the ZProjection dialog existed to have a default. So the count fell to
**27**, and the lesson is that "which key next" follows whichever *command* a map reaches,
not which key looks most consequential — `.zproject.method` was still unread after #38,
and even after #37 built the dialog, because the choice's default arrives as an argument
and it is `ZProjector` that reads the key.

**And it arrived in [#39](https://github.com/aseeber/PyFiji/issues/39), which is where
this ADR's *never write it* clause first meets a command that writes.** So the count is
**26**, and `.zproject.method` brings three firsts with it.

It is the first **dotted** key in the registry, so it is the first to exercise the
namespace split `ij1/prefs.py`'s docstring describes rather than merely documenting it:
`Prefs.get(key,double)` (`Prefs.java:276-287`) reads `ijPrefs` under `"." + key` and
cannot see `IJ_Props.txt` at all, which is why `Key.name` carries the leading dot and why
`Key.dotted` existed before anything needed it. The `parse` is `parse_double` because that
is the overload ij1 calls; `ZProjector` casts to `int`, so a hand-edited `1.7` selects Max
there too.

It is the first key read at a **call site** rather than at class load. `ZProjector.method`
is an *instance* field initialiser (`ZProjector.java:27`), so a second projection in one
session sees the first one's answer where a second ROI would not see a re-read file — the
`CALL_SITE` timing this registry has carried since #30 with nothing using it.

And it is the first key any command **sets**: `Prefs.set(METHOD_KEY, method)` on every run
(`:174`), before the projection rather than after, so it records what was asked for and
not what succeeded. **Decision 1 stands and is now a live divergence rather than a
precaution.** `prefs.set` stores in the session and nothing reaches the file, so PyFiji
never commits a method over the team's own `.zproject.method=1` where their Fiji does on
quit. That is the safe direction — and #35 showed Fiji's own exposure is real, since a
normal exit mid-sweep writes 5 over their 1 — but it is a difference, and it is declared in
the key's own `note` rather than left to be inferred from the absence of a `save`.

**A fourth first arrived in [#40](https://github.com/aseeber/PyFiji/issues/40), and it is
the last of the shapes this registry had never held: a key whose value is a *string*.**
`.import.sequence.dir` is what `File ▸ Import ▸ Image Sequence…` opens on
(`FolderOpener.java:569`), so the count is **25**. It is read through
`Prefs.get(key,String)` (`Prefs.java:265-271`), which differs from the `double` overload
by having nothing to parse: there is no fallback-on-unparseable arm, so any bytes in the
file are the answer, and `parse_string` is deliberately **not** `str.strip()` — the
`double` overload trims because `Double.valueOf` does, and a trailing space in a path is a
trailing space in a path.

Two things about it are worth keeping beyond the type.

Its **default cannot be transcribed**: ij1's is `IJ.getDir("downloads")+"stack/"`, which
resolves a per-user folder, so the registry carries `""` and names the divergence rather
than inventing a path. Unreachable with the team's file present, which is what makes that
acceptable rather than a gap.

And decision 1's divergence is *smaller* here than for `.zproject.method`, for a reason
worth writing down: this key is written **after a successful open** (`:162`) and not by
the dialog, where `Z Project…` writes on every run before doing the work. So a
session-scoped `set` diverges only for a user who imports a folder and then quits, rather
than for anyone who opens the dialog at all. Two keys, one clause, two sizes of
consequence — which is the argument for declaring the divergence per key in its own `note`
rather than once in this ADR.

What decision 1 rejected has not changed: a PyFiji save would rewrite the whole file from
a registry that names 30-odd of 196 keys, and ij1's own save is lossy in ways this ADR
already measured. A single-key write would need `savePluginPrefs`' round-trip and a merge
against a file a Fiji beside us may have rewritten meanwhile. Neither is this ticket's, and
the one command that would want it is now the evidence for what it would cost.

**Decision 1's "minus the ImageJ-directory rung PyFiji has not got" is no longer true, and
[#46](https://github.com/aseeber/PyFiji/issues/46) is what changed it.** Recorded here
rather than edited above, because a decision record should show what it was decided on.
`File ▸ Open Samples` caches every sample under `<imagej dir>/samples`, so PyFiji needed
an answer to *where am I installed*; `prefs.imagej_dir` transcribes
`Prefs.getImageJDir`'s ladder (`Prefs.java:380-392`) and the search now asks it instead of
skipping.

Three things about that are worth keeping, and the first is the one a reading nearly got
wrong.

**Rung 2 is a snapshot, and transcribing it as a live read was a real divergence caught in
review.** `ImageJDir` is assigned at exactly two lines in `Prefs.java` — `:305`, guarded by
`if (ImageJDir==null)`, and `setHomeDir`'s `:447`, which only `-ijpath` reaches
(`ImageJ.java:741-744`). Java has no `chdir` either, so `user.dir` is fixed at JVM start
and the guard then freezes it again: **ij1 answers the same string for a whole session, no
matter what.** A `return os.getcwd() + separator` would therefore have let a mid-session
directory change silently relocate the sample cache — a thing ij1 cannot do, and invisible
until a sample failed to be found. `prefs.imagej_dir` captures once instead, and the
divergence in *where* the capture lives (first ask, not `Prefs.load`) is declared: they
coincide in a normal launch, because `load` reaches `prefs_path`, which asks. `prefs.reset`
clears the capture, which is what lets a test model a second *launch* rather than a
directory change within one — the distinction the criterion "run from two different working
directories" turns on.

**The rung PyFiji reaches is not the one that ladder appears to end at.** Because rung 2 is
never null in a launched ImageJ, the `plugins.dir` and `user.dir` rungs below it are
unreachable, and they are transcribed as comments rather than as live branches.

**And deriving the rung is faithful and inert, which is the point rather than an
apology.** Inside the preferences search, `getImageJDir()` cannot reach rung 1 — `Menus`
is not constructed until `ImageJ.java:162` — so it gets `user.dir`, the same string the
current-directory rung already tested. In ij1 too, then, this rung is a re-check of the
one above it unless `-ijpath` was passed. What the change buys is not a new answer but the
removal of a *silent* skip: the two notions of the ImageJ directory are now one function,
and a later ticket that gives PyFiji a real installation directory moves both at once. The
suite drives the rung the only way PyFiji can — by moving the shared function's answer —
which is the same door `-ijpath` opens in ij1.

> **That later ticket landed** ([#75](https://github.com/aseeber/PyFiji/issues/75), 2026-07-30):
> PyFiji has `--ijpath`, so the last sentence above is no longer the only way. The rung
> is now driven through the flag itself, and *both* notions did move at once, which is
> what the paragraph predicted. `prefs.imagej_dir` also reaches **rung 1** now — the
> claim two paragraphs up, that the rungs below 2 are unreachable, still holds for rungs
> 3 and 4 and is what makes rungs 1 and 2 provably agree here.

One non-reproduction stays named rather than closed: `getPrefsDir` memoises its own answer
in `prefsDir` (`:413`) and `prefs_path` recomputes per call. Unobservable today, since the
one caller is `load` and it is called once, and caching it would be a behaviour change to
an existing function that #46 did not ask for. `imagej_dir`'s capture is transcribed
because *there* the divergence was reachable; this one is not.

## Amendment (#86, 2026-08-01): the first key that reaches a pixel

`div-by-zero` is in the registry as of
[#86](https://github.com/aseeber/PyFiji/issues/86), and it is the first entry here whose
value changes **pixel data** rather than a size, a colour, a dialog default or a folder.
`Process ▸ Image Calculator...`'s Divide writes it where the divisor is zero on 32-bit
pixels; the load site is `FloatBlitter.java:14-18`, a `static {}` **block** rather than a
field initialiser, which is also the first of those.

Decision 2's list of *read* keys grows to eight, and three things about this one are worth
recording in the ADR rather than only in the registry note:

* **The default disables the feature the key names.** `FloatBlitter` reads it with
  `Float.POSITIVE_INFINITY` as the fallback and `DIVIDE` branches on
  `!Float.isInfinite(divideByZeroValue)`, so at the default the special case is *off* and
  float division runs IEEE-style. The team's own file records that default, so their
  install and a bare one behave identically — which is why the 1040-row reference,
  measured under `jjs` with **no preferences file loaded at all**, describes both.
* **One specific stored value is silently rewritten into the sentinel.**
  `if (divideByZeroValue==Float.MAX_VALUE) divideByZeroValue = Float.POSITIVE_INFINITY`
  (`:16-17`), so `3.4028235E38` and `Infinity` cannot be told apart from the pixels.
  `blitter.divide_by_zero` carries the line.
* **Decision 1's no-write rule is inert here and the timing matters instead.** ij1 reads
  this key once, in a static initialiser, and never re-reads it — so a teammate who changes
  it in `Edit ▸ Options ▸ Misc...` does not change a *running* session's division either.
  PyFiji's session-scoped `set` is therefore not a divergence on this key at all, which is
  the first time that has been true of an entry here.

The **other arm is unmeasured**: no `IJ_Prefs.txt` in this repo carries a finite value, so
the branch that writes a sentinel pixel is asserted from unit tests and not from ij1's own
bytes. `docs/wayfinder/image-calculator.md` names it as a specimen gap rather than leaving
it to be discovered.

## Amendment (#89, 2026-08-02): the first key that reaches a *file*, and the first whose declared default is a trap

`prefs.options` bit 13, `INTEL_BYTE_ORDER`, joined the registry with
[#89](https://github.com/aseeber/PyFiji/issues/89)'s `File ▸ Save As ▸ Tiff...`. It sits one
step further out than the amendment above: `div-by-zero` changes a pixel's *value* on 32-bit
divisions, and this changes the **layout of every value** in every TIFF and raw file PyFiji
writes — `II` or `MM` in the header, and the order of each 16- and 32-bit sample.
`TiffEncoder` reads it once per instance (`TiffEncoder.java:27`) and `ImageWriter` reads
`fi.intelByteOrder` for the same purpose.

Three things it adds to this decision rather than merely illustrating it.

**A field initialiser is not a default.** `Prefs.java:94` is
`public static boolean intelByteOrder = true;` and `loadOptions` overwrites it from the bit
(`:568`), which is absent from ij1's own `defaultOptions` and clear in the team's word. So
the value in force in **any** running Fiji is `false` and the declaration says the opposite.
The registry's `default` for a `Bit` has always meant *"the value ij1 uses when `loaded` is
false"*; this is the second entry where that is not the declaration either — `AUTO_RUN_EXAMPLES`
was the first — and the first where the difference is visible in a file. A `Bit` entry's
`default` is therefore the **loaded** default, always, and a reader who wants the declaration
has to go to `Prefs.java`.

**And the declaration is reachable, which makes it a measuring hazard and not only trivia.**
`loadOptions` runs inside `Prefs.load` alone, so any JVM that never loads the preferences
keeps `true`. Under `jjs` the thing that loads them is resolving `ij.io.Opener` — see
[`measuring.md`](../agents/measuring.md) §3's correction. So *which* default is in force is a
property of the session, and a reference that does not record it describes one of two
configurations without saying which. `docs/wayfinder/tiff-writer-env.tsv` carries both
readings from one JVM.

**Session-scoped `set` is the right divergence here too, and for a different reason from
`div-by-zero`'s.** That key is read once per JVM in a `static {}` block, so ij1 itself
ignores a mid-session change. This one is read per `TiffEncoder`, so ij1 *does* honour a
mid-session change — and PyFiji's session-scoped `set` reproduces that exactly. What it
still does not do is persist, which is this ADR's rule: a teammate who ticks the box in
`Edit ▸ Options ▸ Input/Output...` in PyFiji finds their `prefs.options` unchanged next
launch, and `tools/tiff_writer_survey.py` writes the bit through that same door rather than
around it.

## Amendment (#122, 2026-08-08): the thirteenth read key, and the first with no PyFiji class behind it

`precision` joined the registry with
[#122](https://github.com/aseeber/PyFiji/issues/122)'s `ResultsTable`. It is
`Analyzer.precision`'s static field initialiser (`Analyzer.java:42`,
`Prefs.getInt("precision", 3)`), and its one reader here is `ResultsTable.init`
(`ResultsTable.java:88-94`), which raises a **new table's** precision to it only if it is
higher than the table's own 3. So a file saying 5 puts five decimals in every fractional
cell of every CSV `results_table.save_as` writes, and a file saying 1 changes nothing. The
team's file says 3, which is ij1's default and why
`docs/wayfinder/smfret-reference/hel1_spotf_spots.csv` is at three places.

Two things it adds rather than illustrates.

**The key is the initialiser, because there is no class to hold it.** Every other entry
here names a `Prefs` field or a PyFiji module that transcribes the ij1 class reading it —
`Roi.ROIColor`, `Toolbar.foregroundColor`, `NewImage`'s five. PyFiji has no `Analyzer` and
[ADR 0020](0020-python-plugin-contract.md)'s #96 addendum keeps it out of scope, so
`prefs.PRECISION` stands in for the field itself and `results_table` reads the preference
directly. That is a shape this registry did not have: an entry whose *consumer* in ij1 is a
class PyFiji has declined. It is admissible because the value is a plain number with one
reader and one writer, and the note says so; it would not be admissible for a key whose
meaning depended on the declined class's own state.

**Two more `Bit`s land with it, and both are write-only.** `DONT_SAVE_HEADERS` (26) and
`DONT_SAVE_ROW_NUMBERS` (27) are *saved* by `saveOptions` (`Prefs.java:616-617`) and never
loaded — `:578-579` are commented out — so both fields hold their declared `false` at every
process start however `IJ_Prefs.txt` is set. They gate whether a saved CSV carries a header
row and a row-number column, which is to say they gate the bytes of a file, and the fact
that ij1 cannot read them back is what makes those bytes predictable. The registry already
had this shape (`ANTIALIASED_TOOLS`, #16's trap); what is new is that it now decides an
output rather than a widget.

## Amendment (#649, 2026-11-05): decision 1's second paragraph is superseded, and its first is not

[ADR 0022](0022-what-pyfiji-writes.md) is the record. It carries
[#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 and R4, and it moves **one
paragraph of this one**: decision 1's *"No PyFiji file either."* PyFiji now writes
`~/PyFiji/PyFiji_Prefs.txt`, in `java.util.Properties.store` format, with its keys winning
over `IJ_Prefs.txt`'s for anything it holds.

Recorded here rather than edited above, which is this file's own rule from the #46 paragraph:
*a decision record should show what it was decided on*.

**Decision 1's first half is untouched and is now enforced rather than observed.**
`~/.imagej/IJ_Prefs.txt` is still read-only, and both of the reasons this ADR gave for that
are still the reasons — a PyFiji save would rewrite the file Fiji reads during exactly the
transition the fidelity target exists for, and ij1's own save is lossy in ways measured here.
What changed is that there is now a statement in the port that could write a preferences
file, so `prefs.save` refuses any destination **named** `IJ_Prefs.txt` and
`test_the_registry_never_writes` has been rewritten from *there is no save* to *the save will
not write that file*. The pin is stronger than it was: the old one would have passed on a
tree with a `prefs.write_preferences` that overwrote the team's file.

**The reason the second paragraph fell is in its own words.** It rested on two things:
*"nothing yet needs to persist anything"*, and *"inventing a precedence order for the dotted
namespace … is a decision with no evidence behind it."* The first expired — three rows need
it, and `Help ▸ Examples ▸ Open as Panel` is the one that landed. The second turned out to
be **answerable only once something wrote**: a row that stores `Control_Panel.@Main` has to
read back what PyFiji stored and not what Fiji stored, so there is exactly one sensible
order, and it could not have been argued for in the abstract. A clause that declines to
decide for want of evidence is a clause whose repair is the evidence arriving, and that is
the shape rather than an error in it.

**And decision 1's `.zproject.method` paragraph is now half true.** It says `prefs.set`
stores in the session and *"nothing reaches the file"*, which was a statement about both
files and is now a statement about `IJ_Prefs.txt` alone: `prefs.set` — the typed registry
door — is still session-scoped, and `prefs.set_string` — `Prefs.set(String,String)`, the
dotted namespace — reaches PyFiji's file at the next quit. The two doors were always two in
ij1 as well; what had hidden the difference here is that neither of them wrote anything. ADR
0022 section 3 is which keys go out through which.

**`Menus.pluginsPrefs` is in scope again.** This ADR's hotkey paragraph calls `plugin00`–
`plugin03` *"the only part of this file visible in a screenshot"*, and
`menus.install_plugin` has declined to keep the receipt since #30 on the ground that PyFiji
writes no preferences. ADR 0022 section 3 keeps the field and names
[#655](https://github.com/aseeber/PyFiji/issues/655) and
[#656](https://github.com/aseeber/PyFiji/issues/656) as the tickets that fill it; until they
do, `plugin00` is a `prefs.SAVE_GAPS` entry and a shortcut added in a PyFiji session still
does not survive a restart.
