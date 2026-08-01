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
`scijava` 103, `ij1-source` 89, `examples` 85, `none` 44, `recent` 15 = 1065 — which is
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
