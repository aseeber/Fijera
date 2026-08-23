# The install-only row, and why the class cannot be the unit

[#181](https://github.com/aseeber/PyFiji/issues/181)'s measurements. The ticket asked how a row
whose entry names an `ij.` class PyFiji owns should stop answering `NotBuilt`, and offered three
shapes. Two of them are wrong for the same reason, and the reason is a number: **44 rows, not
one.** The ruling is [ADR 0008](../adr/0008-command-layer.md)'s fourth declaration and
`executer.ANY_ARGUMENT`.

Read this before adding a `MENU_ANY_ARGUMENT` to a module, and before writing any rule that
resolves a dotted ij1 class name to the module that transcribes it.

## 1. The row, and why neither half of it can be declared

| | |
| --- | --- |
| row | `Plugins ▸ Bio-Formats ▸ Help` |
| label | `Help` |
| entry | `ij.plugin.BrowserLauncher("https://docs.openmicroscopy.org/latest/bio-formats/users/index.html")` |
| source | `plugins.config` inside `plugins/bio-formats_plugins-7.0.0.jar` |

A module claims rows by **label**, and both halves of this one belong to the install: the label
does not exist without one, and the URL is another project's to change. So the pair cannot go in
`MENU_ROWS` — not because the mechanism is missing but because **writing it down is the defect
[#158](https://github.com/aseeber/PyFiji/issues/158) found**. That ticket's `Dev. Resources...`
was registered on a URL written out from a reading; nothing was red because the row was unbuilt
and an unbuilt row's argument is read by nothing, and for a row that crosses out of the JVM the
argument is *the whole of the observable* (#156). A hand-copied Bio-Formats URL would be the same
defect on a row nobody can check at all, because the oracle lives in somebody else's jar.

The label is the second reason. It is `Help` — five characters, generic, and unique in this
install's table by luck rather than by design. A `MENU_ROWS` entry keyed on it would claim any row
any future jar labels `Help`.

## 2. The blast radius, per shape, and it is the whole of the risk

The ticket asked for this first and it decides everything: *"If it is one row, this is contained;
if it is fifty, it is a scope change, because every one of them starts running on the commit that
lands the rule."*

**Shape 2 — derive the dotted name from the provenance declaration the docstring already
carries.** 72 of the 85 modules under `ij1/` cite an `ij/**/*.java` file on their first docstring
line, so the map is free. Measured against the install's table, with PyFiji's registry built:

| | |
| --- | --- |
| `ij.` entries answering `NotBuilt` | 322 |
| …whose class some module transcribes | **44** |
| …whose label no module declares | 44 |
| classes involved | 10 |

| class | rows it would start running | module |
| --- | --- | --- |
| `ij.plugin.filter.ImageMath` | 17 | `ij1/image_math.py` |
| `ij.plugin.filter.Writer` | 10 | `ij1/writer.py` |
| `ij.plugin.Commands` | 7 | `ij1/commands.py` |
| `ij.plugin.frame.ContrastAdjuster` | 3 | `ij1/contrast_adjuster.py` |
| `ij.plugin.URLOpener` | 2 | `ij1/url_opener.py` |
| `CompositeConverter`, `MacroInstaller`, `CommandFinder`, `PluginInstaller`, `BrowserLauncher` | 1 each | — |

**43 of the 44 are arms their own class deliberately does not transcribe.** `ImageMath` backs
nineteen `Process ▸ Math` rows and answers two; the other seventeen are `NotTranscribed` inside
the class, which is `executer.MECHANISM_GAPS`' own rule from #95 — *the unit is the arm, not the
class*. `Writer`'s ten are the reason no image can be saved. `Commands`' seven include `Quit`,
`Save` and `Close All`.

**And 17 of the 44 name a module with no `MENU_COMMAND` at all** (`Writer`,
`ContrastAdjuster`, `CompositeConverter`, `MacroInstaller`, `CommandFinder`,
`PluginInstaller`), so for those the derivation finds a class and cannot produce a command. A rule
built on it has to either skip them silently or raise at import.

**Shape 3 — a table in `executer.py` keyed by dotted name, like `FIJI_SAMPLE_ROWS`.** The blast
radius is whatever the table says, so it is not the objection. The objection is that it is a
shared line every claim edits, which is the merge conflict-by-construction
[#143](https://github.com/aseeber/PyFiji/issues/143) removed and measured at 27 of `executer.py`'s
45 commits inside one function. It also makes the same category error as shape 2: the table is
keyed on the class.

**Shape 1 — a fourth declaration, per module.** The blast radius is what the declarations say and
nothing else. Today: one module, one row.

## 3. What a wrong answer costs, which is worse than `NotBuilt`

A row whose class is transcribed but whose *arm* is not does not do nothing when the rule fires —
it raises. `ImageMath.showDialog` raises `NotTranscribed` naming the arm, one step earlier than
`run` does. So the cost is a row that **looks built and raises when clicked**, and
[ADR 0018](../adr/0018-refusal-classes.md) §2 is explicit that `NotBuilt` means *"wait for a
ticket"*. [#141](https://github.com/aseeber/PyFiji/issues/141) is the same defect measured: eleven
rows read as running and raised, and it was the first ticket of map #140's long tail.

That is the asymmetry that settles the shape. A declaration that is too narrow costs a row that
goes on refusing by name. A declaration that is too wide costs a row that lies.

## 4. No predicate over the registry separates the one from the 43

The obvious guard is *"only where every other row of the class already runs"* — a class with a
refusing row is a class with an arm to miss. It was measured and it **fails**:

| class | rows | run | refuse | passes the guard |
| --- | --- | --- | --- | --- |
| `ij.plugin.BrowserLauncher` | 5 | 4 | 1 | yes |
| `ij.plugin.Commands` | 10 | 3 | 7 | **yes** |
| `ij.plugin.URLOpener` | 39 | 37 | 2 | **yes** |
| `ij.plugin.filter.ImageMath` | 19 | 2 | 17 | **yes** |
| `ij.plugin.filter.Writer` | 11 | 0 | 11 | no |
| `ij.plugin.frame.ContrastAdjuster` | 3 | 0 | 3 | no |
| `ij.plugin.SimpleCommands` | 24 | 8 | 16 | no |
| `CommandFinder`, `CompositeConverter`, `MacroInstaller`, `PluginInstaller` | 1 | 0 | 1 | no |

Four classes and 27 rows survive it, so it buys 17 of the 43 and reads as a proof while being
none. `BUILT_LABELS` does not discriminate either: `image_math.BUILT_LABELS` equals all of its
`MENU_ROWS`, because its seventeen unbuilt arms are outside `MENU_ROWS` entirely and its own
comment says so.

The property that actually separates them is **whether the command's argument is data or a
selector** — `openURL` takes a URL, `ImageMath.run` takes an opcode out of an enumerated set — and
that is invisible to the registry, which sees two classes with some rows running and some
refusing. So it is declared, and `CONTEXT.md`'s **hundred-and-twenty-seventh** caution is the
general form: the hundred-and-twenty-sixth asks which direction of a check is a proof, and when
the answer is *neither* the question becomes who authors the population. Here the totality is a
claim and these two are proofs, which is why they are the tests:

* **The declaration names the declaring module's own class** — checked against the module's
  provenance line, so a typo or somebody else's dotted name cannot retarget rows to a command
  that never transcribed them. `tests/test_command_registry.py`.
* **The rule strictly converts `NotBuilt`** — it is the last of the `ij.` answers in
  `register_menu_rows`, below `NO_FAITHFUL_FORM`, `command:`, `script:` and `MECHANISM_GAPS`, so
  it can neither retarget a row anything else answered nor invent an argument.

## 5. Three things the one row moved that the ticket did not ask about

**`executer.REFUSED_FROM` is now `DERIVED_FROM`, and the rename is the finding.** The record maps
a label to the entry the loop read to answer it, and every one of its labels was a *refusal* for
as long as the loop had no branch that could make a row run — so the name and the property were
indistinguishable, and `tests/` had committed the narrower one: *"every recorded label is a live
refusal"*. This row is derived from an entry and **runs**, so it belongs in the record and
falsifies the invariant. It would have gone on passing on the vendored floor and failed only under
`--ijpath`.

**`BUILT_LABELS` needs no change, and `command_survey.is_built` already said so.** Its
`label not in rows` fallthrough returns `True` for a label the module never declared — which is
how `register_open_samples`' 36 `File ▸ Open Samples` rows have always been counted, and
ADR 0014:147's *"a query, not a typed list of 36"*. A row registered by the loop against a
module's command is the same shape one ticket later.

**The ticket queue differed with and without an install, and now does not.** Measured over
`--pane tickets`, as sets and not as counts:

| | backlog rows | tickets |
| --- | --- | --- |
| no install | 352 | 96 |
| `--ijpath`, before #181 | 353 | 97 |
| `--ijpath`, after #181 | 352 | 96 |

The two queues are now **identical as sets**, and the single ticket that used to separate them was
`Plugins ▸ Bio-Formats @ invariant` — a *submenu × tier* ticket, not the
`ij.plugin.BrowserLauncher @ all tiers` class ticket the ticket body and this module's own
docstring both named. `BrowserLauncher` spans no group and holds no specimen-dependent row, so
#142's rule gives it the submenu unit; the class ticket was never in the queue. One more claim
about a queue that is a query, written from a reading — `CONTEXT.md`'s thirty-second caution, and
map #140's own rule that a ticket author quoting a figure owes it a `--check` first.

## 6. The population this can ever serve is six rows, and five are already answered

The whole reason the rule looks like a special case is that it is one. Every `ij.` entry in the
command table, bare against the team's install:

| | |
| --- | --- |
| `ij.` entries on the vendored floor | 419 |
| `ij.` entries with the install | 425 |
| **entries that exist only because an install was read** | **6** |

And the six are:

| row | answered by |
| --- | --- |
| `Centipede Drawing (45KB)`, `Centipede Mivart (43KB)`, `First-instar brain (6.3MB)`, `Malaria Sporozoites (9.2MB)`, `Sintered Alumina (2.6MB)` | `executer.FIJI_SAMPLE_ROWS` — shape 3, and it is already in the file |
| `Plugins ▸ Bio-Formats ▸ Help` | `MENU_ANY_ARGUMENT` |

So shape 3 exists for the other five and was the right answer for them: they are
`File ▸ Open Samples` rows measured off the running Fiji, and `register_open_samples` needs the
label to decide *which arm* — built, gapped, or neither — which is a per-row judgement and
therefore a table. `ij.plugin.URLOpener` could not declare `MENU_ANY_ARGUMENT` even if somebody
wanted it to: `Lena (68K)` and `Bridge (174K)` refuse for a decoder PyFiji has not got, on the
vendored floor, so the class has arms to miss and the claim would be false.

That is the useful bound. `ANY_ARGUMENT` has one entry, the population it could ever grow into is
six rows on this install, and the 43 rows of §2 are the evidence that the common shape is the
other one. It is deliberately not a mechanism looking for work: the 43 are each their own class's
ticket in the ordinary way, unblocked by nothing here.
