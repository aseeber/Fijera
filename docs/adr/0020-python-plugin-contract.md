---
status: accepted
date: 2026-07-31
deciders: aseeber
supersedes:
superseded-by:
---

# 20. A third-party Python plugin is a directory declared by `pyfiji.config`, and its rows are ordinary commands

## Context

[The plugin-mechanism map](https://github.com/aseeber/PyFiji/issues/77)'s destination is a
third-party Python plugin PyFiji discovers, registers and runs out of
`<imagej dir>/plugins/`. [How PyFiji finds, registers and invokes a `.py` under
`plugins/`](https://github.com/aseeber/PyFiji/issues/81) is that map's central decision —
its own body says *"everything else in it is either a fact this needs or a consequence of
the shape chosen here"* — and it is the one this ADR records.

Four facts reshaped the question before it could be answered, and three of them correct
premises the ticket was written on.

**PyFiji already discovers the `.py`. It throws it away at a gate Fiji patched off.**
`valid_macro_name` accepts `.py` outright (`menus.py:1886`, transcribing
`Menus.java:1151-1154`) and `get_plugins` collects it into `_macro_files`
(`menus.py:1989`), at the top level and one level down through `check_subdirectory`. What
is missing is not the walk. It is that `install_macros()` is deliberately never called,
because `LegacyExtensions.suppressIJ1ScriptDiscovery` rewrites `validMacroName` to
`return false` — so under the running Fiji ij1's own script scan contributes nothing.
Reusing that arm would also get the label wrong: `installMacro` trims and
[#71](https://github.com/aseeber/PyFiji/issues/71) measured that SciJava does not, which
is why `Examples/chess_.py` is on Fiji's bar as `chess ` with a trailing space.

**Fiji's route for a `.py` under `plugins/` is the SciJava script service**, whose search
path #71 derived exactly — `plugins/Scripts/<path>`, `plugins/<path>`,
`<jar>!/scripts/<path>` (`tools/bridge_rows.DERIVATION`). Those are the `scijava` rows,
and PyFiji serves them from a **committed table** precisely because their order was not
derivable: of the 20 bridge blocks holding two or more rows, 16 are in `String.compareTo`
order and 4 are not. A third-party plugin can never be in a committed table, so this arm
is a live read whatever else is decided.

**`.py` already means Jython on PyFiji's bar.** `SCRIPT_LANGUAGES[".py"]` is
`"Python (Jython) interpreter"` (`executer.py:929`), the 16 `.py` rows refuse through
`NeedsMechanism`, and the map's **Out of scope** keeps them refused — *"Python 2 with JVM
imports and stay refused"*. So the contract this ADR fixes is not only *what makes a file
invocable*; it is **what tells a PyFiji plugin apart from a Jython script in the same
directory**. Getting that wrong replaces an honest refusal with an `ImportError` on
`from java.lang import Math`, which is the failure mode
[#15](https://github.com/aseeber/PyFiji/issues/15) and
[#39](https://github.com/aseeber/PyFiji/issues/39) both rejected, arriving from the other
side.

**Two premises are simply miscounted, and correcting them removes work rather than
adding it.** The ticket says *"the inventory's four values"* for `generator`; measured off
`command-inventory.tsv` there are **seven** leaf generators — `jar` 383, `props` 346,
`scijava` 103, `ij1-source` 89, `examples` 85, `none` 44, `recent` 15 = 1065 (**384, 106
and 1069 as re-measured by [#170](https://github.com/aseeber/PyFiji/issues/170)**; the seven
generators are the claim here and they are unchanged) — which is
also ADR 0018's own *"the weakest of the seven"*. And `generator` appears in `src/` **only
in prose**: it is a column of a measurement of Fiji, and PyFiji's own survey rows are
`{path, label, …}` with no such key. So there is no eighth value to choose.

## Decision

### 1. The unit is a plugin **directory**, and `pyfiji.config` inside it declares its rows

Not a single `.py` and not an archive. The thing being ported decides it: smFRETanalyzer
is four Java files and three commands, so the port is several modules that import each
other, and Python's import system needs a package root where ij1's classloader needed
none. A directory is also ij1's own relationship with the directory playing the jar's
part — a declaration **inside** the artifact it describes, which is what
`get_configuration_file` reads out of a jar — and `check_subdirectory` already walks
exactly one level down.

**One declaration per plugin, inside the plugin.** Never one shared file per install:
that is the thing config-inside-the-jar exists to prevent.

The single-file case survives as the degenerate form — a directory holding one module —
so there is one mechanism rather than two.

### 2. The declaration is the discriminator, and its absence is what keeps Jython refused

A `.py` named by a `pyfiji.config` is a PyFiji plugin. A `.py` with no declaration above
it is a Jython script and **keeps refusing by name**, unchanged. This is what makes the
map's Out-of-scope promise survive contact with a live `.py` reader, and it is why the
discriminator is structural rather than a marker inside the file.

**The cost is stated rather than hidden: a `.py` sitting directly in `plugins/` can never
be a plugin.** That is narrower than #81's own title implies. It is the right trade,
because the alternative is a second convention for the single-file case whose only job is
to disagree with the first one.

`pyfiji.config` is **inert under Fiji**: no `_`, not `.class`/`.jar`/`.zip`, failing
`validMacroName`, it falls to `checkSubdirectory`'s `else` and is discarded when it turns
out not to be a directory (`menus.py:2074-2077`). Fiji cannot show a row because of it.

### 3. The name is `pyfiji.config`, and the *format* is `plugins.config`'s

The format is what a third party reuses; the filename is not. A name that says which host
reads the file prevents the one confusion that costs debugging time, and it keeps
`plugins.config` meaning exactly one thing in this codebase — `get_configuration_file`
already reads that name out of archives.

### 4. Discovery reads bytes and never executes; the import happens on click

A menu build decides a label and a path for ~1000 rows at startup. Executing arbitrary
third-party Python there is a startup cost and a fragility PyFiji has nowhere else — and
it is not even possible for the file the reader most needs to *not* run, since a Jython
script cannot be imported to find out it is not ours.

**This forces where a broken plugin is reported.** A declared row whose module will not
import cannot be detected at discovery, so the row appears and the failure is on the
click. Not a design preference; a consequence of the line above.

### 5. The rows get command-table entries under their own shape, and are ordinary commands

Fiji does exactly this for scripts — `script:Examples/chess_.py` *is* a table entry, which
is how `IJ.run`, the command finder and macros reach those rows. A plugin row gets a fifth
entry shape beside `ij.*` class, any other class, `command:`, `script:` and nothing at
all, and it is **the first shape that means _runs_**.

Menu-only was the alternative and it fails on a rule already in force: ADR 0018 §5's
partition — every leaf is built, or refuses, or is silent — is asked of the command table,
so a row on the bar the partition does not cover is the silent-row shape the ratchet
exists to forbid.

`register_menu_rows` needs no new branch. It registers **only into gaps**
(`if label in COMMANDS: continue`, `executer.py:892`), so a plugin that registers its
commands first is untouched by every refusal branch — the guard written to make a second
call safe turns out to be the whole protection.

### 6. Any menu path, all three of `installJarPlugin`'s arms

`Plugins>Name` routes through `getPluginsSubmenu`; a bare quoted label takes the
directory's own name; anything else is a menu path `get_menu` **creates whatever is
missing** (`menus.py:2338-2346`). smFRET's `Plugins>smFRET>…` takes the first arm and
lands where it would anyway.

Third parties inserting rows into `File` is not a hypothesis this licenses — it is the
**majority arm**, 178 of the install's 397 config lines, already on the team's bar as
`File ▸ Import`'s 35 Fiji rows and `File ▸ Save As`' 22. Restricting to `Plugins` would
be a restriction ij1 has not got, which is the divergence direction
[ADR 0005](0005-fiji-window-target.md) does not license, and it would leave the format
looking like `plugins.config` while refusing two of its three arms.

### 7. The plugin never sits in the install `--check` measures

It lives behind `PYFIJI_FIXTURE_DIR`, where [#79](https://github.com/aseeber/PyFiji/issues/79)
already put the TurboReg jar and the specimen for licence reasons — the same gate, no new
concept.

Two `--check` gates make this necessary rather than tidy, and #81 named only the first:

- `invented` is a row whose label appears in no committed snapshot
  (`command_survey.py:652`).
- **every label in `executer.COMMANDS` must exist in Fiji's menu bar**
  (`command_survey.py:676`), which a registered plugin command would fail on its own.

**Re-measuring is not the escape, and not merely because it is expensive.** PyFiji shows
one row per **declared command**; Fiji's script service shows one row per **script file it
discovers**. For a port with three commands across several modules those numbers cannot
coincide, so an inventory measured with the plugin present would disagree with PyFiji by
construction. Teaching `--check` a fourth category was the other option and it loosens the
one assertion that matters: *every label PyFiji shows exists in Fiji's menu bar* would
become *…exists, or something declared it*.

## Consequences

- **No fourth refusal class, and ADR 0018 needs an addendum rather than an amendment.**
  §1's rule — the target decides, not the generator — survives intact; what grows is the
  set of entry shapes. What does change is that §2's justification for `NotIj1`'s name,
  *"the namespace is not `ij.`"*, stops being **sufficient** on its own: it was always
  evaluated after `label in COMMANDS`, and that guard now carries real weight instead of
  only shielding built ij1 commands.
- **A mishandled plugin row would say something worse than #81 predicted.** `NotIj1`
  requires `jar is not None` (`executer.py:915`), so a non-`ij.` entry with no jar falls
  through to `NotBuilt` — *"ij1 answers this row with …"*, naming ij1 for a row ij1 has
  never heard of. The entry shape in §5 is what keeps that unreachable.
- **A broken plugin gets ij1's sentence, not PyFiji's.** ADR 0018 §3 diverged from
  `Plugin or class not found` on the grounds that *"in ij1 it means a jar is absent … 
  PyFiji's is a **ruling** — permanent"*. A declared module that will not import is an
  **accident** a reader should go and fix, so that reasoning does not apply and this
  sentence is not a refusal class. Its home is the plugin arm.
- **No eighth `generator` value**, because PyFiji's rows carry no generator anywhere in
  `src/`. The column stays what #65 built it for.
- **The plugin arm has no tier-3 evidence under [ADR 0014](0014-evidence-tiers.md)**, and
  that is the price of §7. The running Fiji cannot be the oracle for a row Fiji does not
  have, so this arm's evidence comes from the fixture tier — which is where ADR 0017 §6
  already put the reader.
- **The silent-row ratchet does not move and `invented` stays 0.** #81 required both and
  §7 is how they are met: no tool learns a new category.
- **`install_macros()` stays uncalled and the 16 `.py` rows stay refused.** This decision
  adds an arm beside ij1's suppressed one rather than un-suppressing it, so
  `menus.install_plugins`' four measured facts and their tests are untouched.
- **This is a third-party-facing contract, so `pyfiji.config`'s format is now
  expensive to change.** It needs documenting where a third party reads it without
  reading PyFiji — the reason §3 chose the name it did.

## Considered options

**Hang the Python arm off ij1's transcribed macro path.** The walk already finds the file
and `valid_macro_name` already accepts `.py`, so this is the smallest diff by far.
Rejected on two measured grounds: Fiji patches that gate to `return false`, so using it
diverges from the *running* Fiji that [ADR 0001](0001-fidelity-target.md) makes the
target; and `installMacro`'s label rule trims where SciJava's does not, so it would put
the row on the bar under the wrong name.

**A marker inside the `.py` — a `run(arg)` function, or an import from `pyfiji`.**
Discovered by scanning source text, since importing is ruled out by §4. Rejected: it gives
a third party less to read than a declaration does, and it makes the Jython discriminator
a substring match on someone else's file.

**A distinct extension, `.pyfiji.py` or similar.** Solves the Jython collision in one
stroke. Rejected because the destination is *a `.py` dropped into `plugins/`*, and because
`getPlugins`' arms key on the real extension — which #71 measured, and which is exactly
the rule that puts `chess ` on the bar with a trailing space.

**An archive — a zip or a wheel.** The most literally faithful to ij1, since the
declaration would really be inside the artifact, and `zipimport` is in the standard
library. Rejected: it takes the plugin off the bar as a file a third party can open and
edit, which is what `plugins/Scripts` exists for, and it buys no fidelity a directory does
not already have.

**Restrict plugins to the `Plugins` menu.** Safer-sounding. Rejected in §6: it is a
restriction ij1 has not got, and §7 already retires the per-menu-count worry that was the
stated reason to want it.

**Re-measure `command-inventory.tsv` with the plugin installed.** Rejected in §7 as
unreconcilable rather than costly — one row per declared command against one row per
discovered script.

## Addendum, #82: the plugin builds its own dialog, and `pyfiji.config` carries no parameters

#82 asked who builds a plugin's dialog: the host harvesting one from declarations, the way
SciJava's `@Parameter` annotations are harvested without running the command, or the plugin
building a `GenericDialog` the way ij1 plugins do. **A prototype built smFRET Spot Finder's
13 parameters both ways against the real transcribed module** and the two arms produced
identical 27-cell trees and the identical `782x449` frame — so the decision was never about
the dialog. `docs/wayfinder/plugin-dialog.md` holds it.

- **The plugin builds its own `GenericDialog`.** It is what every ij1 plugin does, what all
  three built PyFiji commands do (`folder_opener.py:479`, `url_opener.py:569`,
  `z_projector.py:533`) and what every Jython example in the install does. So
  `pyfiji.config` stays a **menu-row declaration only** and §3's promise — the format is
  `plugins.config`'s — survives without a typed parameter grammar bolted beside it. The
  harvesting arm would have had to be readable as bytes under §4, which means PyFiji
  inventing a parameter framework to serve one plugin, against the Notes' rule that smFRET
  is the example and not the goal.
- **`add_file_field` gets built, as an ordinary ij1 transcription** —
  [#103](https://github.com/aseeber/PyFiji/issues/103), on the same footing as the eleven
  rows #78 filed, and not #99's to build. Four of the 18
  parameters are `File` with `style = "open"` and the method is one of
  `generic_dialog.py:109`'s named absences. It is the cheapest of the three gaps: the
  chooser already exists — [#61](https://github.com/aseeber/PyFiji/issues/61) measured that
  Fiji takes `OpenDialog`'s AWT arm and `ui/open_dialog.py` shows it — `BROWSE_LABEL` is
  already shared with `addDirectoryField`, and `Cell.browse` is already a `(label, mode)`
  tuple whose Qt half reads `"a Folder" if mode == "dir" else "a File"`
  (`ui/generic_dialog.py:313`). The mode was foreseen; only `getExistingDirectory` was
  wired. It also lands on **better** fidelity than the directory field, whose Qt-against-
  Swing difference is a declared divergence: a file chooser is the shell's own `#32770` from
  either toolkit.
- **`min` is dropped at the dialog and checked by the plugin.** Eleven of Spot Finder's 13
  carry one, SciJava enforces them and `GenericDialog` validates nothing beyond
  parseability. Growing validation here would be PyFiji doing what Fiji does not, which
  [ADR 0005](0005-fiji-window-target.md) does not license, on the one class whose value is
  that it is asserted against measured AWT metrics. The constraint is real, so it lives in
  the port's own `run()` — and it is a declared divergence from SciJava rather than a loss.
  `invalid_number` gains no readers.
- **The macro-key discipline is documented, not enforced.** Because the plugin writes its
  own labels it also owns its macro keys, and the prototype shows what a naive author
  ships: `macro.trim_key` cuts at the first space, so `Spot threshold:`,
  `Spot tolerance:`, `Spot prominence:`, `Spot sigma:`, `Spot spacing:` and `Spot margin:`
  all key on `spot` and `_save_label` uniquifies them **positionally** — `spot`, `spot_0`
  … `spot_4`. ij1's own escape hatch fixes it for free: write `Spot_threshold:` and the key
  is `spot_threshold` with the displayed label byte-identical, because `add_numeric_field`
  replaces `_` with a space for display only. The contract states the rule with this
  six-way collision as the worked example. Enforcing it would mean a check PyFiji invented
  firing inside a transcribed class — and §4 puts it out of discovery's reach anyway, since
  the labels do not exist until the plugin has built its dialog.
- **The mechanism holds no state between a plugin's commands, because ij1 holds none.**
  Two of the four `File` parameters are an earlier stage's outputs, so the three commands
  chain through the filesystem. The one thing the host supplies is already transcribed:
  `OpenDialog`'s `defaultDirectory` and `lastDir` are **module-level, one slot per
  application**, so stage 2's chooser opens where stage 1's landed. That is ij1's whole
  answer to chaining; the plugin's own is the `"root name"` it reads back out of its
  spot-finder JSON.

**What this addendum opens.** A plugin that builds its own dialog **imports
`pyfiji.ij1.generic_dialog`**, and today every module under `pyfiji.ij1` is internal and
free to move. That is the map's API-promise fog, and this decision is what made it sharp:
it is now [#102](https://github.com/aseeber/PyFiji/issues/102) rather than a patch.

## Addendum, #98: the port lives behind the fixture gate, and the format gains nothing

[Where the ported plugin's source lives, and which artifact carries its
notices](https://github.com/aseeber/PyFiji/issues/98) asked the three questions §1 and §7 left
downstream of themselves. Two of them were already answered by records this ADR did not cite, and
the third had a deadline: §193's *"`pyfiji.config`'s format is now expensive to change"* means a
field wanted for provenance is cheapest to refuse **before**
[#99](https://github.com/aseeber/PyFiji/issues/99) publishes it.

### 1. Nothing of the port is committed here; it is `CONTEXT.md`'s **first** fixture pattern

The port lives in a plugin directory behind `PYFIJI_FIXTURE_DIR`, beside the specimen and the
TurboReg jar. Three records agree and none of them is about licences:

- **§7 already put it there**, for a survey reason — `invented` and *every label in
  `executer.COMMANDS` exists in Fiji's menu bar* are both `--check` gates a registered plugin
  command fails on its own.
- **`CONTEXT.md`'s test for the two fixture patterns is *who wrote the bytes*.** A translation of
  someone else's program is the first pattern by that test, whatever the translation's own
  copyright is.
- **[ADR 0019](0019-port-provenance.md) §4's publishing boundary stands.** #97's answer was a
  personal grant to *use*, which does not travel with a copy, so 0019's standing trigger —
  escalate to whoever owns legal/IP before the port reaches anyone outside this work — governs any
  arm that commits it.

**Committing it was a real option and it was declined on the third point rather than the first
two.** The port's Python is PyFiji's own expression, this repository is private, and an in-tree
port would get review, the suite and every ratchet — which is a genuine loss to accept. What
decided it is that a commit is durable and travels, and the derived-work question about a
translation is exactly the one 0019 declined to answer.

**So `PYFIJI_FIXTURE_DIR` holds code for the first time.** Its two existing occupants are data —
1.6 GB of microscope specimen, a 96 KB jar. A directory of importable Python behind the same gate
is new, and the consequence is that **nothing in the repository can import the port**: no test may
reference it, and every caller that wants it skips and says why, which is that pattern's own rule
rather than a new one.

### 2. The mechanism's tests use the synthetic install that already exists

This ticket's own sharp edge was that a fixture-only port *"pulls a toy plugin back into the test
suite — which this map's Notes deliberately refused"*. It does not, and the reason is that the toy
is already there and already sanctioned. `docs/wayfinder/ij-fixture/` is a whole synthetic ImageJ
install — jars the repo zips, `.lut` files, a macro — built and digest-checked by
`tools/ij_fixture.py --check`, and it is [ADR 0017](0017-menu-row-sources.md) §6's middle tier,
whose wording is *"a few zips holding known `plugins.config` text … no third-party binary
committed"*. It gains a **plugin directory**, which is one more artifact of the second fixture
pattern: bytes this repo writes, committed precisely so they cannot go missing, so nothing reading
them may skip.

The Notes refused a toy as **the proof the mechanism is real**, not as reader evidence, and those
are two of ADR 0017 §6's *three different claims*. The port stays the first; the fixture proves the
**reader**. Nothing about the ratchets moves: the fixture install is built into a temporary
directory for the test and is never the install `--check` measures, so `invented` stays 0 and the
silent-row count is untouched — the same answer §7 gave, for the same reason, one tier down.

### 3. `pyfiji.config` gains **no** provenance field, because the format already carries provenance

The format is `plugins.config`'s (§3), and `plugins.config` already has the mechanism: **`#`
comments**, which third parties overwhelmingly already use for exactly this. Measured over this
install's `plugins/`:

| | jars |
| --- | --- |
| carry a `plugins.config` | 94 |
| whose config carries a `#` comment block | **86** |
| with an explicit copyright line | 43 |
| with an author line | 63 |

`AnalyzeSkeleton_-3.4.2.jar` is the shape: a 20-line GPL header block delimited `#%L` … `#L%`,
then `# Name:`, `# Author:`, `# Version:`, `# Date:`, `# Requires:`. So a plugin's licence travels
in the declaration today, as prose in comments, and inventing a key would break §3's promise to
reach a convention that already exists.

Three things converge on refusing the field. §4's *reads bytes and never executes* means PyFiji
never interprets comments, so the data would be parsed for nobody. #82's addendum already refused
a typed parameter grammar for the same reason and left §3's promise intact. And
[#83](https://github.com/aseeber/PyFiji/issues/83) decided that **no host surface displays a
hosted plugin's provenance**, so there is no consumer to serve — a field would be write-only
metadata whose first effect would be a third party expecting PyFiji to show it somewhere.

**A required field was the strongest-sounding option and it is the one to name as rejected.**
Refusing to load a plugin whose config declares no licence would make the host the enforcer of a
legal question 0019 deliberately left to a person, and it is PyFiji doing what Fiji does not,
which [ADR 0005](0005-fiji-window-target.md) does not license.

**What #99 owes as a result.** §195 already requires the format documented *"where a third party
reads it without reading PyFiji"*; that document now has one more thing to say — provenance goes
in `#` comments at the top, the way 86 of 94 configs on a real install do it, and PyFiji does not
read them. Naming it here is the whole point of answering before the format is published.

### 4. What this does not move

- **`licenses/NOTICE.md` still gains nothing.** 0019 said so because PyFiji ships none of the
  port, and §1 above does not change that; where the notice the port owes actually sits is
  0019 §3's business, and its note now names the artifact.
- **The declared-dependency question is sharpened, not answered.** Map
  [#77](https://github.com/aseeber/PyFiji/issues/77)'s fog asks what the mechanism does about a
  plugin needing a Java plugin, and observes that `pyfiji.config` is now *a place such a
  dependency could be declared*. This addendum narrows the ground: **any new key breaks §3's
  promise**, so that question is a choice between an inert comment and a deliberate format break —
  and unlike a provenance field, a dependency field would have a real consumer, which is why it
  stays open rather than falling to the same argument.

## Addendum, #100: a plugin gets the command layer by not being special-cased, and the one sentence that comes out wrong is named

[Whether a plugin gets PyFiji's command layer, or runs on its caller's
thread](https://github.com/aseeber/PyFiji/issues/100) asks four things about
[ADR 0009](0009-command-threading.md) and a third-party plugin, and §5's *ordinary commands*
answers all four the same way: **by not special-casing anything.** The addendum sits here rather
than in 0009 because what grew is the plugin contract and not the threading decision; 0009 gains a
note recording that its guarantees now serve code this repository does not own.

**Two measured facts reshape the ticket before it can be answered, and one of them corrects it.**
There is no JDK on this desktop — Fiji ships a JRE — so the three command classes' constant pools
and their `Code` / `LineNumberTable` attributes were parsed straight out of the jar behind
`PYFIJI_FIXTURE_DIR`. The parser agrees exactly with three counts recorded independently and not
by it: `IJ.handleException` **9** (`smfret-calls.md`), `LogService.info` **44** (map #77's Notes),
`UIService.show` **5** (`smfret-calls.md`).

| | sites | where |
| --- | --- | --- |
| `IJ.showProgress(double)` | **2** | `smFRETAnalyzer.backGroundEstimation:85` and `measureTimeTraces:145` — both inside a backward branch |
| `IJ.showStatus(String)` | **3** | `smFRETAnalyzer:77`, `:122`, `:138` — none inside a loop |

**The plugin's opinion about the progress bar belongs to one of its three commands.**
`smFRETChannelMapper` and `smFRETSpotFinder` reference neither symbol, so the ticket's *"the plugin
has an opinion and it is measured"* is true of stage 3 and of nothing else. Neither call appears in
#78's 44-API enumeration at all, which is why this was worth measuring rather than reading — and
the smaller lesson is that a fact measured over an artifact is not a fact about each of its parts.

**And the plugin creates no thread and polls nothing cancel-shaped.** `java/lang/Thread`,
`Executor`, `SwingWorker`, `invokeLater`, `interrupt`, `isInterrupted`, `escape` and `Macro` appear
in none of the three classes. So the ticket's *"a plugin that drives the progress bar from its own
thread is either using the layer or fighting it"* has no second horn: there is no other thread for
it to fight from.

### 1. Invocation goes through `executer.do_command`, because there is no second path to build

§5 made a plugin's rows ordinary registered commands, and `Executer.run`'s whole body is
`COMMANDS.get(label)` → `factory()` → `plugin.run(arg)`. A menu click reaches `do_command`
**before** it reaches the table, so a plugin row gets ADR 0009's thread, its `IJ.reset_escape()`,
its per-thread temp current image and its global recovery by nothing at all being written. The
fifth entry shape §5 specifies is the only new code, and it sits below the decision this ticket
asked about.

**A caller's-thread arm was the real alternative and its cost is a second dispatch path whose only
job is to disagree with §5.** What it would buy — third-party code that cannot block the command
thread — it does not actually buy, because a synchronous plugin would block whichever thread
called it, and for a menu click that is the GUI thread. So the arm trades a live menu bar for a
frozen window.

**What going through `Executer` buys is measured rather than argued.** `run`'s `except Exception`
(`Executer.java:74-118`) clears the status, calls `show_progress(1.0)`, unlocks the current image
and logs the traceback. A plugin that dies halfway through one of stage 3's two loops therefore has
**the half-drawn bar finished for it**, by ij1's own handler, in the place ij1 has it. That is the
most valuable thing in this decision and it is free.

### 2. Nothing is enforced about a plugin that never returns, and the residue is four things

**Enforcement is not on the menu, and the reason is not a preference.** ij1 enforces nothing here;
Java cannot safely kill a thread; **Python cannot kill one at all.** A watchdog would be PyFiji
inventing a restriction ij1 has not got, which is the direction
[ADR 0005](0005-fiji-window-target.md) does not license, and its threshold would be unmeasurable —
stage 3's per-frame loop is legitimately long. A declared timeout in `pyfiji.config` fails twice
over: it breaks §3's format promise *and* the host still could not act on the answer.

So the mechanism documents, and what it documents is the residue. **The rest of PyFiji stays
usable** — `do_command` returned the moment the worker started, and a second click starts a second
worker. What a hung plugin leaves behind is exactly the four things `run`'s recovery and its
`finally` never reach:

- the **status line** holding whatever the plugin last set;
- the **progress bar** frozen mid-draw, since nothing calls `show_progress(1.0)`;
- the **current image locked**, and by ADR 0009's own bullet its stack sliders greyed — the one
  visible effect PyFiji marshals;
- the **temp current image** still keyed to a thread that will never finish. This one is harmless
  and it is worth saying so rather than listing it as a cost: `current_image` ignores another
  thread's temp entry, which is asserted, so a stale slot is invisible to everyone but the hung
  worker itself.

**ADR 0009's daemon divergence earns its keep here for the first time.** It was declared with a
reason about a half-run command PyFiji cannot show anyone; a third-party plugin that never returns
is that case arriving for real, and because the worker is a daemon, Qt's exit does not wait for it.
The *other* declared divergence on that path — no thread priority — is untouched: a plugin's worker
runs at whatever priority Python gives, exactly as every built row's does.

### 3. Escape reaches a plugin already, and for a port the rule's referent moves

The flag is `IJ.escape_pressed()` and `IJ.reset_escape()` on the singleton, and it reaches a plugin
row **whether or not the plugin looks at it**: `Executer.start` resets it before the worker starts,
which `test_the_threaded_entry_point_resets_escape_and_the_synchronous_one_does_not` pins today. A
plugin polls under the rule ADR 0009 already carries — poll where the Java polls, one decision per
site, since ij1's own two sites disagree about what stopping means.

**For this plugin that rule answers *nowhere*.** Nothing in the three classes polls anything, so
stage 3's two loops are **uncancellable in PyFiji exactly as they are in Fiji** — which is the
`stack_converter` case ADR 0009 already reproduced deliberately, arriving a second time in code
this repository did not write.

**And the rule's referent moves, which is the part worth writing down.** *Poll where ij1 polls*
presumes an ij1 method to check. A port has none — its subject is the upstream Java — so the rule
reads, for a `PORT` module, *poll where the upstream polls*, and
[#83](https://github.com/aseeber/PyFiji/issues/83)'s version pin is what makes that a checkable
claim rather than a memory.

**The name stays snake_case.** An `escapePressed` alias would be the first camelCase name in
`pyfiji.ij1` and would make the package bilingual for one method; the general question — which of
`pyfiji.ij1`'s names a third party reads, and what the version promise on them is — is
[#102](https://github.com/aseeber/PyFiji/issues/102)'s, and this decision deliberately does not
pre-empt it.

### 4. The progress bar is the plugin's to drive, and two drivers interleave as ij1's do

A plugin drives it through `IJ.show_progress`, on its own worker, unmarshalled — and `ui/`
marshals at the boundary with the 90 ms throttle running on the **emitting** side, which is where
ij1 has it and what makes a per-frame loop affordable. Nothing about a plugin's call is different
from a built row's.

**Two concurrent drivers interleave in one state machine, and that is ij1's behaviour rather than a
new hazard.** `Marshal` holds one `pbar_state` per application; ij1 holds one
`ImageJ.progressBar`, and `ProgressBar.show` is not synchronized either. The last writer wins and
the reading is nonsense, in both. Giving each command its own bar state would show the user a bar
Fiji never shows — ADR 0005's forbidden direction, and untestable against the running Fiji.
Serialising commands would remove the interleaving by removing the concurrency, along with ij1's
own whitelist behaviour where the interactive display commands stay usable while something else
runs.

**What plugins do change is reachability, and it is measured on both sides.** ADR 0009 recorded the
team's last 101 commands as eleven labels with nothing slow in them, so two commands overlapping
has been nearly unreachable through built rows; all three of smFRET's are long. So the quirk is
reproduced *and* becomes gettable for the first time, which is a thing to have written down before
someone reports it as a bug.

### 5. The shortfall sentence names the mechanism rather than the row, and #99 builds it

Adopting `_run_reporting` adopts its refusal wording, and that wording is measurably wrong for a
plugin. `run` re-raises `NotTranscribed` by identity on purpose; `_run_reporting` catches it and
`report_shortfall` puts **`Not built yet: <the label that was clicked>`** on the status line.

Until now the raiser was always the clicked row's own code, so the row and the shortfall were the
same thing. **A third-party row breaks that identity for the first time**, and it breaks on day one
of the port: `IJ.getDirectory("temp")` is a named refusal today and smFRET needs it twice for
TurboReg's scratch files, so a click on stage 1 would say *"Not built yet: smFRET Channel
Mapper"* — a row that **is** built, refusing on behalf of one ij1 function that is not. The log
line carries the exception text and so does name the gap; the status line does not, and the status
line is what a reader sees.

So the sentence names the **raiser** when the two differ. This is the failure mode
[#15](https://github.com/aseeber/PyFiji/issues/15) and
[#39](https://github.com/aseeber/PyFiji/issues/39) both refused, arriving from a third side: not a
silent row and not an `ImportError`, but a refusal that misattributes itself. The change lands in
`executer.py`, a built module rather than the plugin arm, so the decision is this ticket's and the
code is [#99](https://github.com/aseeber/PyFiji/issues/99)'s.

### 6. What this does not decide

- **The log window.** Map #77's fog asks whether the host owes a *window* for `LogService` and
  `IJ.log`. This addendum touches the log only as the place a traceback and a shortfall go, which
  is where ADR 0009 already put them.
- **Headless.** [#101](https://github.com/aseeber/PyFiji/issues/101) owns it, and
  `smfret-calls.md` already warns that the plugin is inconsistent about its own
  `headless = true`. Nothing here assumes a display.
- **Which of `pyfiji.ij1`'s names a plugin may read**, which is #102's — §3 above answers it for
  exactly one method and says why it stops there.
- **Whether a plugin's *own* long loop should report progress at all.** That is the port's fidelity
  question: the Java reports twice and PyFiji will report twice, and whether the numbers agree is
  the bar #77's fog still holds.

## Addendum, #101: no headless declaration, because the display-free run PyFiji has belongs to the run rather than to a command

[#101](https://github.com/aseeber/PyFiji/issues/101) asked whether the mechanism owes a headless
run, and what one would mean to a Qt host. The answer is that **PyFiji already has a display-free
run, it works end to end for a port-shaped command, and none of it is a headless mode** — the two
switches are ij1's own, they are properties of the *run* rather than declarations by a *command*,
and that is why the format needs no key.

**Measured in one process, with `PySide6` absent from `sys.modules` before and after** — a real
display-free run rather than a simulated one. Two synthetic commands: a *plugin-shaped* one
(status, five progress reports, then `imp.show()`) and a *port-shaped* one (a `GenericDialog` with
a numeric field, then work, then `imp.show()`), because #82 settled that the plugin builds its own
dialog and so meets `show_dialog` **before** `show`.

| command | flags | outcome |
| --- | --- | --- |
| plugin-shaped, `executer.run` | none | **raises** at `show()`; recovery logs the traceback, status `''`, progress ends `1.0` |
| plugin-shaped, `do_command` | none | **identical** — same status list, same progress list, same log |
| plugin-shaped, either door | `batch_mode` | **runs clean**: empty log, `win = None`, the image in the temp current image slot |
| port-shaped, `executer.run` | `set_options("spot=7 ")` + `batch_mode` | **runs end to end**: `7.0` read out of the options string, `win = None`, temp slot held |
| port-shaped, `do_command` | the same two | **fails** — options are thread-keyed, the worker has none, so the dialog lays out |

Status and progress are recorded in full with no listener attached
(`['Estimating background...', '']`, `[0.0, 0.2, 0.4, 0.6, 0.8, 1.0]`), which is what `ij1/ij.py`'s
class docstring already claims and what makes a display-free run *observable* rather than merely
quiet.

**And the plugin's own declaration was measured too, because #100's lesson was not to take this
ticket's premise on trust.** Parsed off the jar with the class-file parser #100 built and
cross-checked: all three commands hold an `isHeadless` **boolean field**, `putfield`-assigned in
`<init>` from `GraphicsEnvironment.isHeadless()` (`smFRETAnalyzer:56`,
`smFRETChannelMapper:49`, `smFRETSpotFinder:81`). Of the five `UIService.show` sites,
`smFRETChannelMapper`'s two (`:338`, `:339`) and `smFRETSpotFinder`'s one (`:599`) sit behind an
`ifne` on that field; `smFRETAnalyzer`'s two (`:291`, `:292`) have **no branch and no read of the
field**. So the ticket's *"two of its five sites run regardless"* is exactly right, and its account
of the mechanism is one step off: `smFRETAnalyzer` **does** call `isHeadless()` and store the
answer, then never reads it. A forgotten read rather than an absent notion — which makes the
plugin evidence that its author found headless broken and guarded two classes of three.

### 1. `pyfiji.config` carries no headless declaration, and this is §3's argument with a new leg

The #98 addendum's §3 refused a provenance field on three grounds and left a *dependency* field open
on one distinction: a dependency would have a real consumer. A headless declaration has none, and
the reason is the shape of the thing being declared.

`plugins.config`'s format has no key-value grammar at all — `Menu>Sub, "Label", class` lines and
`#` comments — so any headless key breaks §3's promise outright. §4 never executes, so a comment
is parsed for nobody. And the state PyFiji can enter is entered by **a flag on the run**, set by
whoever starts it; there is nothing for a per-command boolean to gate, because PyFiji never refuses
to run a command on the grounds that it might want a display. An inert `#` comment was the middle
option and it fails the same test #98 applied: prose in a file whose only reader ignores it.

**A required, honoured key was the strongest-sounding option and it is the one to name as
rejected.** PyFiji would be gating on a state it cannot compute — `GraphicsEnvironment.isHeadless()`
has no analogue a Qt host can answer honestly, which is the shape `prefs.py` already declines for
`plugins.dir` — and enforcing a restriction Fiji has not got is the direction
[ADR 0005](0005-fiji-window-target.md) does not license. The map's own customer is the argument
against trusting such a key anyway: it declares `headless = true` on all three commands and then
shows two windows regardless.

### 2. What PyFiji has instead is ij1's macro protocol, and the difference is what the notion belongs to

**SciJava's `headless` is a property of a command. ij1's batch mode and macro options are
properties of a run.** PyFiji is ij1's, so a per-command declaration has nowhere to live, and the
question rebases onto two seams that already exist, one per surface:

- **`macro.set_options(...)`** — `show_dialog` shows nothing (`GenericDialog.java:1509-1512`) and
  every `get_next_*` reads its value out of the options string by the field's label. This is why
  field order and label text are load-bearing, which `ij1/macro.py` has said all along.
- **`macro.batch_mode`** — `show()` registers the image as the temp current one and returns
  without a window (`ImagePlus.java:496-503`). `ij1/window_manager.py`'s opening line already
  calls the temp current image *the headless path*, and the measurement above is what makes that
  a demonstrated claim rather than a description.

Neither is new and neither is PyFiji's invention: both halves are transcribed, `set_options` is
thread-keyed exactly as `Macro.table` is, and every effect reference in this repository already
drives the Java side this way. **So the mechanism owes nothing.** What it owes instead is the
sentence above written down, because *"PyFiji has no headless mode"* — true of a launch — reads as
denying a display-free run that demonstrably works.

**No setter is added.** `IJ.setBatchMode` is a macro function and PyFiji has no interpreter behind
it, so transcribing it would put an entry point where ij1 reaches one only from a macro; the flag
is an assignable module attribute already, which is all the measurement needed.

### 3. Macro options are a *fourth* thing the two entry points disagree about

`ij1/executer.py` has walked three — the thread, `resetEscape`, and `previousCommand`. Options are
the fourth, and it is ij1's own property rather than a divergence: `Executer(cmd, imp)` spawns the
thread at `Executer.java:47-48` and never touches `Macro.table`, so the worker has no options in
Fiji either. A macro drives `IJ.run`, which is the synchronous door.

The consequence a plugin meets: **a display-free run must go through the synchronous entry point**
— which is `IJ.run(label)`, and which §5 above already gives a plugin's rows without anything
being built for it. The threaded door is the click, and a click has a display by construction.

### 4. Three seam-not-installed messages now have a third-party audience

The display-free measurements reached three messages written for whoever is *assembling* PyFiji:

- `ImagePlus.show has no way to open a window: image_plus.show_listener is unset. …`
- `GenericDialog.show_dialog has no way to show anything: … no macro options are set for this
  thread. …`
- `GenericDialog.layout needs a text measurer: measure(text) -> px. …`

All three say *install `ui/…`* or *a test does*, and hosted third-party code can now reach every
one of them. **Nothing changes.** They are not [ADR 0018](0018-refusal-classes.md) refusals — an
absent window system is not an unbuilt ij1 function — and the application never enters the state:
`python -m pyfiji` installs both listeners. The messages already name precisely what is missing,
which is more than a refusal class would.

**One known consequence is recorded rather than fixed:** the third fires *before* the second, because
`show_dialog` lays out before it checks for a listener, exactly as ij1 packs before
`setVisible`. So a display-free caller who forgot the options is told about a font metric rather
than about options. Reordering was the alternative and it diverges from ij1's order of operations to
improve a message in a state the application never enters.

### 5. What this does not decide

- **A headless PyFiji** — a `--headless` launch, a display-free front end, or honouring a declared
  `headless` — is **out of scope** for map [#77](https://github.com/aseeber/PyFiji/issues/77) rather
  than refused here. [ADR 0002](0002-gui-toolkit.md) makes Qt the only front end, and the map's
  destination is satisfied by a click.
- **The log window** stays map #77's fog. §4's messages travel by exception, and where the
  traceback lands is [ADR 0009](0009-command-threading.md)'s already.
- **Which of `pyfiji.ij1`'s names a plugin may read** is
  [#102](https://github.com/aseeber/PyFiji/issues/102)'s, and §2 names two module attributes
  without licensing them: they are how a *caller* configures a run, not part of what a plugin
  imports.
- **Whether the port should carry the plugin's own `isHeadless` field.** That is the port's
  fidelity question — a field read nowhere in one of three classes is exactly the kind of
  reproduced quirk the map's Notes put in scope, and nothing here rules on it.

## Addendum, #102: what a plugin may import, and a promise inherited rather than versioned

[#102](https://github.com/aseeber/PyFiji/issues/102) asked which of `pyfiji.ij1`'s modules a
third-party plugin may import and what promise that import carries across versions. **There is
no facade and there is no version number.** A plugin imports `pyfiji.ij1.<module>` directly,
and the surface it reaches splits in two: the names that **transcribe** an ij1 name are
promised, and the handful that are **PyFiji's own** are enumerated below and are not.

**The surface was measured before it was promised.** Eight modules answer everything the port
needs — 172 module-level public names, out of the package's 74 modules and 1274 — and
`GenericDialog` alone is 31 public methods. Then the same history was walked at both
granularities. All 71 commits that have touched `src/pyfiji/ij1`: **1306 public names ever
introduced, 1274 live, 32 removed or renamed — and none of the 32 in any of the eight modules
the port needs.** The removals cluster in `menus.py` (14), `filters3d.py` (5) and `opener.py`
(3), which a plugin never imports. At method level, on the four classes a plugin's call sites
actually land on:

| class | commits | public methods at HEAD | added | removed | signature changes |
| --- | --- | --- | --- | --- | --- |
| `GenericDialog` | 9 | 31 | 20 | **0** | **0** |
| `ImagePlus` | 25 | 75 | 49 | 1 | **0** |
| `Ij` | 16 | 24 | 18 | **0** | **0** |
| `Roi` | 6 | 12 | 10 | **0** | **0** |

The one removal is `ImagePlus.display_plane` → `display_image` (`76f6ff8`, #63), a rename of a
display helper `ui/` calls. **The honest caveat is the sample**: this repository is 129 commits
and fourteen days old (2026-07-24 to 2026-08-07), so *"it has held still"* on its own would be
a claim about the future dressed as a measurement. What makes it a promise is the next section.

### 1. No facade, because the citation rule is what keeps the surface honest

A curated `pyfiji.plugin` re-exporting the names a plugin may use buys one import line and one
place to hang the promise. It costs three things. It is a Middle Man over 172 names. It breaks
`ij1/__init__.py`'s **one module per ij1 source file** rule — the rule that makes every citation
in this package resolve to exactly one file, which is the whole reason a reader can check a
constant. And it needs re-curating every time [#96](https://github.com/aseeber/PyFiji/issues/96)
concedes a mechanism, so the facade becomes a second place for the surface to be wrong.

So the import a plugin writes is the ordinary one, and it names the ij1 file it is reaching
into:

    from pyfiji.ij1.generic_dialog import GenericDialog
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.image_plus import ImagePlus

### 2. Tier one: a transcribed name is promised, and PyFiji is not the one promising it

`add_numeric_field` **is** `addNumericField`. The name is not PyFiji's to choose — renaming it
breaks the citation it carries, and a citation that no longer resolves is the one defect this
package's whole convention exists to prevent. Which is why the measurement above came out
purely additive rather than merely lucky: **growth toward `GenericDialog.java` cannot subtract,
because the thing being grown toward has been fixed for twenty years.** A transcription's
public surface is inherited, and so is its stability.

**The promise therefore attaches to the pin, not to `pyfiji.__version__`.** A transcribed name
lasts as long as the ij1 **1.54p** method it transcribes does — [ADR 0005](0005-fiji-window-target.md)'s
spec revision. Semver over PyFiji's own version cannot carry this: `0.0.1` → `0.1.0` will mean
*more rows built*, so the major-version bump semver reserves for a break would never fire, and
a plugin author reading it would learn nothing about compatibility. And the one event that
could retire a promised name — moving the pin — **already has a rule**, in `ij1/__init__.py`:
moving it means re-checking every citation, and not doing it casually. No deprecation window is
introduced, because there are no releases for a window to be counted in and the measured
removal count on this tier is zero.

### 3. Tier two: five things in these modules are PyFiji's own, and none of them is promised

The module-level **TRANSCRIPTION** label cannot express this, which is the find worth carrying
forward: a transcription module's public surface holds a few names that transcribe nothing.
They exist because ij1 reached something PyFiji reaches differently — a native peer, a static
initialiser, a Java exception hierarchy — and they are the names a plugin might come to depend
on without noticing they are local.

- **`generic_dialog.measurer` and `GenericDialog(measure=...)`** — the text-measuring seam. AWT
  has native Win32 peers and no analogue to cite. See §5.
- **The four listener seams** — `image_plus.show_listener`, `generic_dialog.show_listener`,
  `IJ.status_listener`, `IJ.progress_listener`, and their siblings. They are how `ui/` installs
  itself; ij1 calls its own components directly.
- **`macro.batch_mode` and `macro.set_options`** — the two seams [#101](https://github.com/aseeber/PyFiji/issues/101)
  measured a display-free run through. The *protocol* is ij1's and the thread-keying is
  `Macro.table`'s, but the Python spelling and the assignable module attribute are PyFiji's.
- **`NotTranscribed`, `NeedsMechanism` and `executer.NotIj1`** — [ADR 0018](0018-refusal-classes.md)'s,
  and ij1 has no exception for a shortfall because ij1 has no shortfalls. §6.
- **`image_processor.Plane`** — the parameter object [ADR 0007](0007-image-data-model.md) chose
  instead of the `ImageProcessor` class it declined. Its own docstring says it is *not* the class
  ij1 has.

Unpromised does not mean off limits: a plugin that sets `macro.batch_mode` is doing exactly what
#101 measured, and a port that catches `NotTranscribed` is doing the right thing. It means the
name may move without the pin moving, and a plugin that relies on one has taken on that risk
knowingly.

### 4. `pyfiji.config` carries no API-version key, and this is the first of the three refusals with a consumer

The provenance field ([#98](https://github.com/aseeber/PyFiji/issues/98)) and the headless key
(#101) were both refused partly for having **no consumer**. This one would have had one — PyFiji
reading a declared version and refusing to load a plugin it cannot serve — which is why it
needed its own answer rather than a third restatement.

It fails anyway, and the reason is §2: **there is no version number for the key to name.** The
promise is against the pin, and a plugin declaring *written against ij1 1.54p* is declaring
something about ImageJ rather than about PyFiji — a fact every ij1 call it makes already
implies. §3's format argument still stands (`plugins.config` has no key-value grammar, so any
key breaks the promise ADR 0020 §3 made), §4 still never executes, and a load gated on a
declared version means PyFiji refusing to run a plugin Fiji would have run, which is
[ADR 0005](0005-fiji-window-target.md)'s forbidden direction.

**And the real fact already has a home.** ADR 0015's `PORT` convention, from
[#83](https://github.com/aseeber/PyFiji/issues/83), gives a port's first docstring lines a named
upstream version and a line saying what has actually been checked. That is where *this port was
written against that thing* belongs — in the port, not in the host's config.

### 5. The `measure` seam: a plugin passes nothing, and `ui/` already says why

`GenericDialog(title, measure=None)` is optional at construction and required by `layout`, and
the module-level `measurer` is installed by `ui/generic_dialog.install`. That install's own
comment is the contract line, written for #37 and true of a plugin for a reason it did not know
about: *"the measurer, which #37 left to callers and no **command** is one"*. A plugin's rows
are ordinary registered commands ([#81](https://github.com/aseeber/PyFiji/issues/81),
[#100](https://github.com/aseeber/PyFiji/issues/100)), so a plugin is not a caller either. It
leaves `measure` unset and gets the host's measurer, which is correct by construction because
that host is what is running it.

**Passing one is a divergence rather than an error**: the dialog would lay out in a font the
host is not using, and silently. Nothing enforces this, for the reason §3 gives — the name is
unpromised, not forbidden. The *constructed-before-install* case that looked like the other
hazard is unreachable: §4 never executes, the plugin class is imported on the click, and by then
the main window has installed both seams. This is #101 §4's answer for the same reason, and no
message changes.

### 6. One refusal, and it turned out to be eleven classes

`except NotTranscribed` is a sentence a plugin author writes, because ADR 0020's contract lets
hosted code call a row that refuses. Measured: the name is bound in **31** of this package's
modules and resolves to **11 distinct classes**, whose only common ancestor was `RuntimeError`.
`except image_converter.NotTranscribed` — the best single clause available — caught **8 of 11**.

That was not only a plugin-facing wart, and the whole finding is in
[ADR 0008](0008-command-layer.md)'s #102 addendum. The three classes outside the hierarchy have
been brought inside it, so the clause now catches 11 of 11 and six raise sites reach the refusal
path instead of the `catch (Throwable)` recovery. `tests/test_refusal_hierarchy.py` holds the
invariant over whatever the package binds, so a module added later is covered by construction.

### 7. What this does not decide

- **What a plugin gets *below* the command level** stays [#96](https://github.com/aseeber/PyFiji/issues/96)'s.
  Tier one is a rule rather than a list, so whatever #96 concedes is promised or not by the same
  test — does the name transcribe an ij1 name — and this addendum needs no amendment when it
  lands. What #96 may add is tier-two entries, and those it must enumerate.
- **The home of the unified refusal base.** ~~It is `image_converter.NotTranscribed`, in a module
  about conversions, with a docstring about conversions, imported for the general case by 21
  others. Moving it re-points those plus `executer.py`'s two catch-by-identity sites; that is a
  refactor with its own review and it is named here as residue rather than done.~~ Done by
  [#118](https://github.com/aseeber/PyFiji/issues/118): it is **`shortfall.NotTranscribed`**,
  in `src/pyfiji/ij1/shortfall.py`, a module about the gap between ij1 and PyFiji that imports
  nothing. So the line a plugin author writes above their `except` clause is

      from pyfiji.ij1.shortfall import NotTranscribed

  and it no longer says a refusal comes from the conversion machinery.
  `image_converter.UnsupportedConversion` stayed put — ij1 declining rather than PyFiji
  falling short — and [ADR 0008](0008-command-layer.md)'s #118 addendum has the naming
  argument and what else moved with it.
- **Publishing `pyfiji` as a package**, and any versioning policy that would come with it. §2
  decides what the promise attaches to, not how PyFiji would ship.
- **Whether a plugin may open a *refused* arm** — §6 only makes the refusal catchable, not
  permitted. This deferred `IJ.getDirectory("temp")` to #96, which found the question had no
  case behind it: the port needs that arm **zero** times, because #119 put TurboReg on the
  reference's side and #80 left `saveTempImageFile` unported. The general question is
  undecided; the example that motivated it is gone.

## Addendum, #99: the mechanism is built, and every decision it needed was already here

[Build the plugin mechanism ADR 0020 specifies, from `pyfiji.config` to the
click](https://github.com/aseeber/PyFiji/issues/99) is the execution of everything above.
**The headline is that nothing above needed revising**: §1's directory, §2's discriminator,
§3's name and format, §4's read-bytes-never-execute, §5's entry shape and ordinary commands,
§6's three arms and §7's fixture tier all survived contact with a working reader. What
follows is what the build had to *choose*, and three things it measured that reading could
not have settled.

The arm is `src/pyfiji/plugins.py`, the third-party document §195 asked for is
[`docs/plugins.md`](../plugins.md), and `tests/test_plugins.py` holds 38 assertions across a
temporary install per test and the committed synthetic one. (Written as 33 mid-build and
corrected under the #119 addendum, which takes it to 40.)

### 1. The arm lives outside `ij1/`, and it runs last — which is the whole of the registry story

`ui/main_window` calls `plugins.install(menus)` after every Fiji mechanism and immediately
before `executer.register_menu_rows()`. Both halves of that position do work no code has to:

- **A declared row registers its own command first**, so `register_menu_rows`' `if label in
  COMMANDS: continue` leaves it alone and no refusal branch ever sees it. §5 predicted
  exactly this — *"the guard written to make a second call safe turns out to be the whole
  protection"* — and the ticket asked for it asserted rather than assumed, so
  `test_a_plugin_registers_before_register_menu_rows_and_so_is_never_refused` pins both
  directions: with the arm first the factory is `Declared`, and with the entry removed the
  same row takes `NotIj1`.
- **Running last means the arm cannot perturb a measured order.** `fiji_bridge`'s 106 rows
  and `fiji_hooks`' five are readings of one install on one day; a plugin's rows are nobody's
  measurement. It is also Fiji-shaped by accident: a `.py` reaches Fiji's bar through the
  SciJava script service, which registers after ij1 has finished, which is why those rows sit
  at the tail of their submenus too.

`ij1/` may not import it, which is `fiji_bridge.install`'s rule from the same caller, so
`menus` arrives as a parameter. A row goes on through **`menus.add_plug_in_item`** — ij1's own
`addPlugInItem`, the function that writes a row *and* its command — so the accelerator
bookkeeping, the plugin count and the command table are ij1's rather than reimplemented, and
the only thing that differs is the string in the table.

### 2. The entry shape is `plugin:<directory>/<dotted target>`

Mirroring `script:<path inside the install>`: **relative**, so no home directory can leak into
a refusal pasted into an issue, and carrying both halves the click needs. Two plugins
declaring the same dotted target stay distinct because the directory is in the key.

The bare dotted name was the obvious alternative and it fails on a measurement rather than on
taste: `register_menu_rows` tests `entry.startswith("ij.")`, so a bare dotted name is
indistinguishable from *any other class* and would take `NotIj1` — which is the exact
mishandling this ADR's second Consequence says §5 exists to keep unreachable.

**The parenthesised argument is supported, because §3's promise is the whole format.**
`mod.Cls("arg")` is parsed by ij1's own rule — `endsWith("\")")` then `lastIndexOf("(\"")`,
`Menus.java:634-637` — and 383 of this install's jar rows use it, for the reason `Converter`
is registered nine times.

### 3. A private parent package, and the directory name is unconstrained except for a dot

A plugin directory is imported as `pyfiji._plugins.<directory>`, under a synthetic parent
`plugins.py` owns. So **every `sys.modules` key a third party creates starts with that
prefix** — a module called `stages` in one plugin cannot be the `stages` in another, and
neither can collide with PyFiji's own. Intra-plugin imports are relative and no `__init__.py`
is needed, because a directory without one is a namespace package.

**Two probes inverted what the contract was about to promise.** The first was going to say the
directory name must be a Python identifier. It does not: `importlib.import_module` does a
filesystem lookup on the name, so `plugins/my plugin/` imports, so does `plugins/import/`, and
a relative import *inside* them works — because a plugin never writes an `import` statement
naming its own directory. The second found the single real exception: a **dot** is read as a
package boundary, so `plugins/smFRET-1.0.0/` would be asked for as
`pyfiji._plugins.smFRET-1`.

That constraint was then checked against the target rather than argued about: **all 7
subdirectories of this desktop's `plugins/` are plain identifiers**, none with a dot or a
space. So it is a constraint Fiji's own install has never needed, and the answer is to state
it and report it at discovery. Mangling the name was the alternative and it costs the thing
the private parent is *for*, which is a traceback that says which plugin.

A third probe result is worth recording because it decides a failure mode: a plugin module
that raises at import leaves **nothing** in `sys.modules`, so a second click genuinely
re-imports rather than serving a half-built module.

### 4. Three sentences, and only one of them is the one §4 owed

- **`Plugin or class not found: "<target>"`** — this ADR's third Consequence, now built.
  ij1's words through `IJ.error` with one argument (`IJ.java:248-252`), so no title and no
  macro abort. **ij1's underscore gate is not transcribed**, for ADR 0018 §3's reason: it
  reports only `if (className.contains("_"))`, and a row enabled, clickable and completely
  silent is worse than a row that is not there.
- **A duplicate label leaves the first claimant alone, and says so once.** That is
  `installJarPlugin`'s own `duplicateCommand` answer reached from outside, the way
  `IJ1Helper.addCommand`'s `containsKey` guard is. Because the arm runs last, every host row
  wins, so a plugin cannot shadow `File ▸ Open...`. The log line is the one divergence from
  ij1's silence and it is deliberate: unlike ij1's case there is a third-party author to
  tell, and §4 means this is the only moment PyFiji can tell them.
- **A misplaced or dotted declaration is reported at discovery**, for the same reason
  inverted. §4 forces every *other* failure onto the click; these two produce **no row at
  all**, so there is nothing to click and silence would make them invisible. A
  `pyfiji.config` in `plugins/` itself is §1's *one shared file per install* and is ignored.

**Lookup failure and execution failure are deliberately different.** A module that is not
*found* is a declaration a reader should fix; a module that raises while *executing* is the
plugin failing, and gets ij1's `catch (Throwable)` recovery. `ModuleNotFoundError` is claimed
only when `exc.name` is the module the declaration asked for — a plugin whose own
`import numpy` fails raises the same class, and reporting *that* as `Plugin or class not
found` would be a refusal naming the wrong gap.

### 5. #71's label rule does not apply, and that is the answer rather than an omission

[#71](https://github.com/aseeber/PyFiji/issues/71) measured what Fiji does to a **script
path**: `_` to a space on every component, the real extension stripped, and no trim — which
is why `Examples/chess_.py` is on Fiji's bar as `chess ` with a trailing space. A
`pyfiji.config` label is **quoted text**, so `parse_plugin_item` takes what is between the
quotes and nothing rewrites it. The ticket asked which, because the neighbouring `.py` rows on
the bar were labelled by the other rule.

**The directory's name is verbatim too**, which is a rule *not* firing where two neighbours do
fire: `addLuts` and `autoGenerateConfigFile` both rewrite `_` to a space, and
`getSubmenuName` does not. So the fixture's plugin directory is called `Fixture_Plugin` while
its arm-1 lines declare `Plugins>Fixture Plugin`, and the two land in **two different
submenus** — one artifact witnessing both readings, which one name could not.

### 6. One thing `installJarPlugin` does that the arm does not, named rather than hidden

**`addSorted` is not reproduced.** Its middle arm sets it so a pathless jar row is *inserted*
in alphanumeric order; the flag is `Menus.addItem`'s insertion policy rather than part of the
routing §6 names, it is module-private to `menus`, and reaching it from here would mean
writing another module's private, which nothing in `src/` does.

The cost is close to nil and the reason is measurable: `getSubmenuName` on a declaration one
level down **always** names the directory, so arms 1 and 2 land in the same submenu and differ
only in order, which an author sets by line order. `add_item`'s `addItemSorted` half — the one
that inserts among the user's plugins at `userPluginsIndex` — is therefore unreachable from a
plugin, and that is asserted rather than argued. The one input that reaches
`getSubmenuName`'s `equals("plugins")` guard is a plugin directory literally called `plugins`;
absurd, reachable, and written.

**`addPluginSeparatorIfNeeded` *is* reproduced, and this arm is where it stops being inert.**
`menuSeparators` is created one line before `installPlugins` (`Menus.java:261`), so every
call above that line answers 0 and the props-built tree has no separator anybody has to
account for. The plugin arm runs long after it, so the map is live: a row declared into a
menu that already has items gets a **separator ahead of it**, and a row opening a fresh
submenu does not, because `getItemCount() > 0` is the test. A plugin's row in `File ▸ Import`
therefore sits below the same line a jar row does. A mutation pass is what surfaced it —
deleting the call survived, because the arm test only asked whether the row arrived — which
makes it the second instance in this ticket of `CONTEXT.md`'s fortieth caution inverted: a
surviving mutant meant thin tests, not a dead line. The first was the `isfile` guard, whose
absence would have logged a line per undeclared subdirectory, and six of this install's seven
are undeclared.

**Two lines survived the pass and are named rather than asserted**, per the thirty-ninth
caution: the `length()>=3` floor, which cannot decide an answer because the shortest line that
produces a row is `"",` at three characters, and the argument split's `arg_start > 0`, which
would need a target beginning with `("`. They join `install_jar_plugin`'s third
`addSorted = false` and `auto_generate_config_file`'s `indexOf("_")>0` as lines ij1 spells and
does not need.

### 7. The shortfall sentence now names the raiser, which was #100's decision and this ticket's code

The #100 addendum §5 predicted the case and it is built. A refusal row keeps *"Not built yet:
`<label>`"* unchanged; a **built** row whose dependency refuses gets *"`<label>`: `<the
exception>`"*. The false clause was *"Not built yet"* applied to the row, not the naming of the
row, so both halves stay — a reader needs which click *and* which gap, the more so now that
three long plugin commands can be running at once.

**The discriminator is `executer.REFUSALS`, the same set `command_survey.is_built` tests
first**, so the two cannot disagree about it; it is added here as classes while the tool keeps
its own tuple of names, and a test asserts they name the same three. (The tool grew a *second*
half in [#141](https://github.com/aseeber/PyFiji/issues/141) — a per-label `BUILT_LABELS`
lookup — which `report_shortfall` deliberately does not have: it runs after the arm has already
raised and its sentence names the arm, so it needs no table to predict which arms will.) A label with **no** table entry counts as
*the row is the gap*, which is what `ui/main_window`'s `<popup>` caller needs.

### 8. Two things the arm made reachable that were latent

- **`plugin = factory()` moved inside `Executer.run`'s `try`**, which is where ij1 has it:
  `runCommand` does the lookup *and* the instantiation inside `run`'s `catch (Throwable)`
  (`:74`). Nothing built could tell the difference, because a PyFiji factory is a class with
  no constructor to fail. A third party's is `plugins.Declared`, which imports somebody else's
  module there — so a plugin raising on import now gets the recovery instead of dying on a
  worker thread's stderr.
- **`ij_fixture.read_tree` skips `__pycache__`.** The fixture install now holds importable
  Python, and CPython writes a `.pyc` beside any source it imports — so the very act the
  plugin fixture exists to witness left bytes `--check` reported as *"third-party bytes?"*.
  The provenance claim is unweakened: a `.pyc` is derived from a file that is already
  digest-checked, it is git-ignored, and nothing reads it as evidence.

### 9. What this does not decide

- **What a plugin gets below the command level** stays
  [#96](https://github.com/aseeber/PyFiji/issues/96)'s. Nothing here concedes a mechanism.
- **The declared-dependency question** stays map [#77](https://github.com/aseeber/PyFiji/issues/77)'s
  fog. `pyfiji.config` is now published, so §195's *"expensive to change"* has become the
  ordinary cost of a third-party format rather than a deadline — and the three refused keys
  (provenance, headless, API version) are the standing argument any fourth has to beat.
- **The fidelity bar for the port** stays fog, and the mechanism deliberately measures
  nothing about what a plugin computes.
- **Whether a plugin directory may be a wheel, a zip, or a `pip`-installed package.** §1
  chose a directory and the Considered options rejected an archive; nothing here reopens it,
  and `PACKAGE`'s private parent is the seam a later answer would move.

---

## Addendum, #119: a declared dependency is a comment, and the fourth key is refused on the third's argument

[Whether `pyfiji.config` declares a dependency PyFiji cannot satisfy, and what the host does
about it](https://github.com/aseeber/PyFiji/issues/119) is the last of the format questions,
and it is the fourth key in a row to be refused. What makes this one different is that the
refusal is not a judgement about grammar: **a convention for exactly this already exists in
the format, and third parties already use it.**

### 1. `# Requires:` is measured, not invented

Read out of this install's 101 jars, of which 94 carry a `plugins.config`:

| | configs |
| --- | --- |
| carry a `plugins.config` | 94 |
| whose config carries a `Requires:` line | **19** |
| naming ImageJ or ImageJA **and a version** | 17 |
| naming **other plugins** | 2 |
| naming a language-level library | 0 |

The two that name other plugins are the interesting ones, because they are the shape this
ticket was written about. `panorama_-3.0.2.jar` asks for *"ImageJA 1.43b, mpicbg.jar 0.5b
panorama"*; `Volume_Calculator-2.0.3.jar` asks for *"Fiji, AnalyzeSkeleton, Skeletonize3D,
ImageViewer"*. So **a plugin declaring that it needs another plugin is already expressible in
`plugins.config` as it stands**, by a convention two third parties on this desktop use today.

It is prose. No two of the nineteen agree on a grammar — `ImageJ` and `ImageJA`, a bare name
and a name with a version, `mpicbg.jar 0.5b panorama` running a jar, a version and a word
together in one field. ij1 parses none of it (`Menus.java:749` drops every `#` line before
anything looks at it), which is exactly the property that let it stay this loose.

### 2. `pyfiji.config` gains no dependency field, and this is §3's argument a second time

The reasoning is [the #98 addendum §3](#3-pyfijiconfig-gains-no-provenance-field-because-the-format-already-carries-provenance)'s,
transplanted whole: the format is `plugins.config`'s (§3), `plugins.config` already has the
mechanism, and inventing a key would break §3's promise in order to reach a convention that
already exists. The provenance field fell to a measured 86 of 94; this one falls to a
measured 19 of 94, which is a thinner majority and the same argument, because the question is
whether the *mechanism* exists rather than how popular it is.

**Four keys have now been refused, and they did not all fail for the same reason** — which is
worth stating, because "PyFiji refuses keys" is not a principle and should not become one:

| key | why it failed |
| --- | --- |
| provenance ([#98](https://github.com/aseeber/PyFiji/issues/98)) | the format already carries it, and §4 gave it no consumer |
| headless ([#101](https://github.com/aseeber/PyFiji/issues/101)) | the state is a property of a *run*, not of a *command*, so a command could not declare it |
| API version ([#102](https://github.com/aseeber/PyFiji/issues/102)) | its consumer was real, but there is no version to name and gating would refuse a plugin Fiji would run |
| dependency (this) | the format already carries it — **and** the consumer that would have justified it is the one #102 refused |

The fourth is the first to fail on *two* of the three grounds at once, which is why it needed
no new argument. #98 left it open on the reasoning that a dependency field *would* have a real
consumer, unlike provenance; #102 then established that having a consumer no longer saves a
key, because the consumer it would have — PyFiji deciding whether to load — is
[ADR 0005](0005-fiji-window-target.md)'s forbidden direction.

### 3. Declining at discovery is unreachable, which is stronger than declining to do it

The ticket asked which of the mechanism's two demonstrated behaviours a declared dependency
would get: *show the rows and let the click fail*, which a broken import gets, or *decline the
plugin at discovery*, which a dotted directory name gets. **The question dissolves once §2 is
answered.** Nothing parses the line, so there is no branch that could refuse — the second
behaviour is not rejected, it is unreachable.

That distinction is the point rather than a technicality. Declining at discovery would mean
PyFiji refusing to show a row on the strength of a claim in a file, and a claim in a file is
not a measurement: a plugin may name a dependency it no longer uses, or fail to name one it
does. *Not reading the claim* is a guarantee; *reading it and choosing not to act* would be a
policy, and policies acquire exceptions.

### 4. The unit is anything the plugin names, because the failure surface already is

The ticket asked whether *a Java plugin* is the right unit, given that
[#78](https://github.com/aseeber/PyFiji/issues/78) sends 97 of smFRETanalyzer's 159 call
sites to `scipy` / `skimage` / `h5py`. It is not, and the reason is measured rather than
tidy-minded: the host's answer for a missing dependency is already uniform. A click on a row
whose module cannot import gives `ModuleNotFoundError: No module named 'turboreg'` and
`ModuleNotFoundError: No module named 'h5py'` in the same words, through the same line.

A field naming only Java dependencies would have drawn a distinction the failure path does
not draw. `docs/plugins.md` therefore says *name whatever you need, in one list* — another
plugin, a Python package, a version — **and PyFiji draws no line between them because it
reads none of them.**

### 5. The example carries a version line, and says what PyFiji does not do with it

Seventeen of the nineteen `Requires:` lines name ImageJ and a version, so a document that
showed only dependency names would be documenting a tidied convention rather than the one
that exists. `docs/plugins.md` shows `# Requires: ImageJ 1.54p, TurboReg, h5py` and states,
next to it, that PyFiji does not read that number, does not gate the load on it, and does not
undertake to match it — with #102's finding that there is no PyFiji version for a third party
to name either.

This is the one place this addendum could have quietly re-opened #102. A published contract
that displays a version field without disclaiming it is an implied promise, and the disclaimer
belongs beside the example rather than three sections away, because the reader tempted to rely
on it is the one reading the example.

### 6. A missing dependency's only surface is stderr, and that is the log window's problem

Measured by clicking real rows on a real install: `Executer.run`'s recovery clears the status
bar (`:75`) and sends the traceback to `IJ.log`, whose sink is `main_window._log`, which is
`print(s, file=sys.stderr)`. ij1 opens a `TextWindow("Exception")` there. So the answer a user
gets today for a missing dependency is **invisible to anyone who launched PyFiji from a
shortcut** — as is `Plugin or class not found`, and as is every discovery-time log line the
#99 addendum §4 built.

**This addendum fixes none of it, deliberately.** The finding is not plugin-specific: every
command's exception traceback is equally dark, and giving one exception class a status-bar
sentence would make the surface less uniform rather than more. It sharpens map
[#77](https://github.com/aseeber/PyFiji/issues/77)'s standing log-window patch, which already
holds the question of whether the host owes a window, and it is a third thing waiting on that
answer rather than a new question.

The contrast that makes it concrete: a plugin reaching a **named PyFiji refusal** — smFRET's
`IJ.getDirectory("temp")`, which it needs twice — gets *"Refused: `IJ.getDirectory('temp')`
needs the `java.io.tmpdir` system property…"* on the **status bar**, because
`report_shortfall` writes there. One channel a user sees, one they do not, decided by which
kind of gap was hit.

### 7. The ticket's own case dissolved: TurboReg is the reference's dependency, not the port's

The ticket opens *"TurboReg is the case and it will not be the last"*. On inspection it is not
the case at all. [#80](https://github.com/aseeber/PyFiji/issues/80) settled that TurboReg's
source is **never read** and the affine comes from Thévenaz et al. (1998) plus measured
output, so the ported smFRET **replaces** TurboReg rather than calling it. Its `# Requires:`
line will name `numpy`, `scipy`, `skimage` and `h5py`, and not TurboReg.

TurboReg remains a dependency of [#79](https://github.com/aseeber/PyFiji/issues/79)'s
reference run, which is Fiji's side of the comparison and always was — which is why
`TurboReg_-2.0.1.jar` sits in the desktop's `plugins/` and must not be committed. The two
facts have different audiences and different homes:

- **what the port was written against** goes in [ADR 0015](0015-evidence-for-another-implementation.md)'s
  `PORT` docstring, where #83 put it and where #102 sent the API-version fact — it is read by
  someone reading the code;
- **what has to be installed for it to run** goes in the `# Requires:` comment — it is read by
  someone installing it.

They do not overlap, and the case that prompted this ticket belongs to neither: it belongs to
the reference.

### 8. What this does not decide

- **Whether the host owes a Log window.** §6 sharpens map #77's fog patch and answers none of
  it.
- **What a plugin gets below the command level** stays
  [#96](https://github.com/aseeber/PyFiji/issues/96)'s.
- **Whether a future PyFiji version number exists to be named.** #102 refused the key because
  there is none; if one is ever minted, the `# Requires:` convention already has somewhere to
  put it and this addendum's §5 disclaimer is what would need revising.
- **Nothing about `plugins.config`'s grammar.** The format is unchanged and remains ImageJ's;
  §3's promise has now survived four attempts on it.

## Addendum, #96: what a plugin gets below the command level is decided by a test, and the test selects only things PyFiji already owed

[#96](https://github.com/aseeber/PyFiji/issues/96) is the ticket
[#78](https://github.com/aseeber/PyFiji/issues/78) raised against map #77's own rule. That
rule — *look the operation up in `command-inventory.tsv`; a row means file an issue for the
row, no row means `scipy`* — has two buckets, and #78 measured that **97 of smFRETanalyzer's
159 ij1 call sites fall between them**, going to `ij.*` classes no menu row names. The
*"no row, so scipy"* arm fires on all 97 and is wrong about most of them.

Findings in [`docs/wayfinder/plugin-mechanisms.md`](../wayfinder/plugin-mechanisms.md).
[ADR 0007](0007-image-data-model.md) is the record this addendum sits under rather than
beside: it declined an `ImageProcessor` object outright, and nothing here reopens it.

### 1. The third bucket is a question about bytes, and it has two halves

> **Does the mechanism decide a byte in an output the reference can check?**
> If yes, PyFiji builds it. If no, the port writes numpy.
>
> The test says **whether**. The existing two buckets say **who files it**.

The alternative test — *"is it ij1 semantics?"* — selects all 26, because all 26 are ij1
through and through. It would resurrect the class ADR 0007 declined and hand a Python author
an object model no Python author asked for. `putPixel`, `getPixel`, `getProcessor`,
`getStack`, `setRoi`, `updateAndDraw`, `setColor` and `setLineWidth` are **52 of the 97
sites** and are accessors: `arr[y, x] = v` is the same byte through either door.

The test also has to be about the **byte** and not about the **call site**, and one case
forces it. `ij.io.RoiEncoder` appears in none of #78's 26 because the plugin never names it —
`FileSaver` calls it, on the plugin's behalf, and
[`file_saver.py`](../../src/pyfiji/ij1/file_saver.py) refuses it by name. It decides 199 ROI
blobs in `_spotf_qc_image.tif`, a documented output whose digest is committed. A bucket
scoped to what the plugin calls would have left that file 199 ROIs short and discovered it at
the port's first run.

### 2. Everything the test selects is already PyFiji's own gap, and that is the finding

Three mechanisms pass. Each has a consumer inside PyFiji **refusing today**, reachable by a
user with no plugin installed:

| passes the test | non-plugin consumer refusing today |
| --- | --- |
| [`oval_mask`](https://github.com/aseeber/PyFiji/issues/121) — **built** | `plugin_filter_runner.mask_of` — Find Maxima's `SUPPORTS_MASKING`, which now answers |
| [`results_table`, the format](https://github.com/aseeber/PyFiji/issues/122) — **built** | `maximum_finder` — the `LIST` and `COUNT` outputs, which now refuse on `Analyzer`'s displayed table rather than on the format |
| [`RoiEncoder`](https://github.com/aseeber/PyFiji/issues/123) | `file_saver` — on the already-built `File ▸ Save As ▸ Tiff...` row |

So the third bucket is **not a new category of work**. It is a new way of *discovering* work
the existing two buckets already route, which is why all three are filed as ordinary
`ready-for-agent` PyFiji issues rather than as children of map #77 — the same treatment
#78's eleven rows got. The port waits on them or does not, which is
[#83](https://github.com/aseeber/PyFiji/issues/83)'s decision; the difference here is that
`RoiEncoder` blocks stage 2 outright, so waiting means the map's destination waits.

That table is offered as a **prediction**, not a tally of three: a mechanism that decides a
byte decides it in a *file*, and a file is something a PyFiji row can produce. What would
falsify it is a mechanism that passes the test and has no PyFiji consumer — an ij1 class
writing an output no row of the 1065 can reach. None of the 26 is one. Meeting one is the
case where the bucket really does open a category, and that entry would belong on the map.

### 3. Two of the three collapse under measurement, and one grows

**`fillOval` is not a rasteriser to transcribe.** It is `OvalRoi.getMask()` painted —
identical on every box probed — and that mask is the plain analytic ellipse, byte-identical
across **153 boxes** to the predicate `skimage.draw.ellipse` implements. #78's *"ij1's oval
rasterisation and `skimage.draw.disk` will not agree at the boundary"* is false. What does
not agree is the **centre convention**: `(w−1)/2`, half a pixel left of the box's geometric
middle, which is the reading ADR 0007 §6's top-left-corner rule invites. Take the wrong one
and every one of the 21 square boxes is wrong, by 1 to 29 pixels — 9 on the plugin's own r=3
spot, times 199 spots, silently.

So it is built for the **checking**, not for the arithmetic. A one-line predicate whose only
risk is a convention is exactly the thing that must live where a test reads it, and it
returns a **mask** rather than drawing — which is what `PolygonFiller` already established a
rasteriser returns here, and what keeps `Plane` frozen.

**`ResultsTable` is built as the format, not the class.** What decides bytes in the
stage-2 → stage-3 contract file is `d2s`'s auto rule (an integral value prints bare, so `35`
and not `35.000`), the CRLF, and the absent row-number column. The *window* decides nothing
and is not built — the same shape [`overlay.py`](../../src/pyfiji/ij1/overlay.py) has, where
three reached methods are built and the other thirty are declined by name. The honest cost of
the word *format*: `incrementCounter`/`addValue` really are a growable table, so this is a
small object with state and not a function pair.

> **Built (#122), and the boundary held exactly where this paragraph drew it.**
> [`results_table.py`](../../src/pyfiji/ij1/results_table.py) is the table, `d2s` and the
> `saveAs`/`open` pair; `show`, `update`, `Analyzer` and the `TextWindow` are declined by
> name in its header. What the word *format* bought is visible in what `Find Maxima`'s
> `List` and `Count` rows still refuse on: not a class, but one process-wide **displayed**
> table and `rt.show("Results")` — §6's line below, now with a PyFiji consumer waiting on
> it.
>
> One thing the paragraph above understates. *"An integral value prints bare, so `35` and
> not `35.000`"* is the rule per value, and ij1's is per **column**: `addValue` pins a
> column to `precision` on its first non-integral value *while `counter<25`*
> (`ResultsTable.java:214-216`) and `setValue` pins with no guard (`:587-588`), after which
> every value in that column prints at that precision. The committed spots file shows both
> readings in one table — `x` row 0 is `35` and `prominence` row 24 is `2.000`, and both
> are integral. The promised names are `results_table.d2s`, `ResultsTable.add_value`,
> `increment_counter`, `get_counter`, `get_value`, `save_as`, `open` and `open2`; the
> `line_separator` keyword on `save_as` is PyFiji's own and is named as such, because ij1's
> `println` has no such parameter.

**`RoiEncoder` is the one that grows**, because it was on no list.

### 4. Two hazards #78 raised have no referent, and the reason is the test's own logic

**`getValue` is not `getPixel`** — a ~10³⁸ error the plugin's own author hit, and the
sharpest warning on #78's page. It is a property of ij1 having two accessors, not of the
arithmetic: a `float32` ndarray has no bit-reinterpreting read, so `arr[y, x]` is the value
and the bits take a deliberate `.view()`. The trap leaves with the API. This is the test
working rather than the test getting lucky — reproducing the accessors would have imported
the hazard along with them.

**`IJ.getDirectory("temp")`** was #78's *"cheapest unblock on this page"*, needed twice. It
is needed zero times: #119 settled that the port replaces TurboReg rather than calling it,
and #80 settled that `saveTempImageFile` is not ported. The refusal in
[`ij.py`](../../src/pyfiji/ij1/ij.py)'s `_UNBUILT_ARMS` stays and leaves this map's critical
path.

### 5. Nothing here changes what a plugin may import

[#102](https://github.com/aseeber/PyFiji/issues/102)'s answer stands unaltered: a plugin
imports `pyfiji.ij1.<module>` directly, a transcribed name is promised, and the five things
that are PyFiji's own are not. The three mechanisms above land in `ij1/` under exactly those
terms — `oval_mask` and the results-table format transcribe ij1 names and are therefore
promised; nothing about them is a plugin-facing special case. **A plugin gets what PyFiji's
own transcription gets**, which was never in doubt once ADR 0007 and #102 were both read;
what #96 decides is what that surface should *contain*.

> **One thing building `oval_mask` made precise (#121).** The promised name is
> `oval_mask.get_mask`, because `get_mask` **is** `getMask`. The **module** name is PyFiji's
> own and is not promised: `ij1/__init__.py`'s rule is one module per ij1 source *file, named
> after it*, and this one is named after a method, because the file is `OvalRoi.java` and
> ADR 0007 declined the `Roi` subclass tree. So a citation still resolves to exactly one
> module, by a route the rule did not anticipate. That is a third kind of entry in that
> table, alongside `awt_image.py` and `shortfall.py`, which are not ij1 files at all — and it
> is the shape any *method* of a declined class will take next.

### 6. What this does not decide

- **Whether the three tickets get built, or when.** They are ordinary queue items.
- **Whether the host owes a `ResultsTable` window**, or a Log window. Both are host surfaces
  PyFiji has none of, both decide no bytes, and both stay in map #77's fog.
- **Anything about non-square ovals in a caller.** The rule is swept over 132 oblong boxes so
  that it is measured rather than extrapolated, but nothing in this repo draws one.
- **Whether the predicate is `≤ 1` or `< 1`.** Unobservable on every integer box, for a
  stated reason, and pinned by a test rather than resolved.
