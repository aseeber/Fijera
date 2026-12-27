# Fijera (formerly PyFiji) — Domain Glossary & Engineering Cautions

> **Navigation:** This document has two distinct parts:
> 1. **[Part I — Domain Glossary](#part-i-domain-glossary)** (`ij1` / `ImageJ2` / `Fiji` and Fijera/PyFiji domain vocabulary).
> 2. **[Part II — 158 Historical Engineering Cautions Archive](#part-ii-158-historical-engineering-cautions-archive)** (standing engineering lessons preserved verbatim for `tools/caution_numbers.py` and `tools/bullet_citations.py`).
>
> **Related docs:** Architecture decisions live in [`docs/adr/`](docs/adr/); the historical ticket index lives in [`docs/map/decisions.md`](docs/map/decisions.md); user-facing release notes live in [`CHANGELOG.md`](CHANGELOG.md) and [`docs/releases/`](docs/releases/); and ImageJ1's UI vocabulary is cited to source in [`docs/wayfinder/imagej1-ui-inventory.md`](docs/wayfinder/imagej1-ui-inventory.md). Throughout this file, `PyFiji` / `pyfiji` refers to Fijera (originally developed as PyFiji; `fijera` is the public distribution, CLI, and API alias introduced in `v0.5.0`).

## Contents

- [Part I — Domain Glossary](#part-i-domain-glossary)
  - [ij1 / ImageJ2 / Fiji](#ij1-imagej2-fiji)
  - [Fijera (formerly PyFiji) Terms](#fijera-formerly-pyfiji-terms)
- [Part II — 158 Historical Engineering Cautions Archive](#part-ii-158-historical-engineering-cautions-archive)

---

## Part I — Domain Glossary

Terms Fijera (formerly PyFiji) itself invented or narrowed. This is a glossary, not a spec: no
implementation detail, no decisions. Decisions live in `docs/adr/`; ImageJ1's own
vocabulary is defined, cited to source, in
[`docs/wayfinder/imagej1-ui-inventory.md`](docs/wayfinder/imagej1-ui-inventory.md).

### ij1 / ImageJ2 / Fiji

**ij1** — ImageJ 1.x, the Java codebase whose windows the team actually looks at.
Pinned to **1.54p**, the version the team's install runs, by
[ADR 0005](docs/adr/0005-fiji-window-target.md) — because the spec has to be
something that can be measured. The inventory was written against 1.54u, so its
line numbers run one release ahead until each is re-cited.

**ImageJ2** — the later architecture (ImgLib2, SciJava, ops, SCIFIO) that *wraps*
ij1. It is what the team launches, but it runs in **legacy mode**, so nearly every
window on screen is ij1's — drawn by ij1's own classes. Not *all* of it, which is
the distinction ADR 0005 turns on: Fiji patches two widgets into ij1's status bar
and replaces the script editor outright. ImageJ2's value is otherwise in the
backend, which PyFiji serves with the Python scientific stack rather than by
porting Java.

**Fiji** — the ImageJ2 distribution the team runs: ImageJ2 plus a launcher, an
updater, the Script Editor, and a bundled plugin set.

**Headless** — a word this repository uses for **four** different things, and which one is
meant decides the answer to *can PyFiji run without a display*
([#101](https://github.com/aseeber/PyFiji/issues/101)). **SciJava's sense is a property of a
command** — the `headless = true` an ImageJ2 `@Plugin` declares about itself. **ij1's is a
property of a run**: batch mode, and a thread's macro options, both set by whoever starts the
run. PyFiji has the second and not the first, which is why a third party's declaration has
nowhere to live. The two remaining senses are local and looser: *no front end installed*, the
state the whole test suite runs in and the one that leaves a command's status and progress
recorded rather than drawn; and *a display-free launch*, which PyFiji has none of because
[ADR 0002](docs/adr/0002-gui-toolkit.md) makes Qt the only front end. So
`ij1/window_manager.py` calling the temp current image *the headless path* and
`ij1/generic_dialog.py` saying *PyFiji has no headless mode* are both true and not about the
same thing.

### Fijera (formerly PyFiji) Terms

**Fidelity target** — the exact appearance PyFiji must match. Not "looks like
ImageJ" but a named, single, measurable appearance, fixed by two decisions:
[ADR 0001](docs/adr/0001-fidelity-target.md) sets the *platform* — Windows, at
`gui.scale` 1.0, rendered identically on every OS, judged by eye — and
[ADR 0005](docs/adr/0005-fiji-window-target.md) sets the *application*: the **Fiji
window a teammate sees**, at Fiji 2.14.0 / ij1 1.54p, not stock ij1.

**Transcription** — code in `src/pyfiji/ij1/` that reproduces ij1 behaviour
read from ij1 source, with every constant cited to a file and line. A
transcription is *evidenced*: a reader can check any value against the pinned
upstream revision. Contrast **scaffolding**.

**Scaffolding** — code that works but is not evidenced against ij1. It renders
something plausible and will be replaced once the corresponding ij1 class is
transcribed.

**The menu table was the largest piece of it and it is gone**
([#68](https://github.com/aseeber/PyFiji/issues/68)). For nine tickets `ij1/menus.py` opened
with the word and said of its own table *"do not cite this table as ij1 behaviour"*; the tree
is now built by `Menus.addMenuBar` out of the vendored `IJ_Props.txt` and the imperative rows.
So a document that calls that module scaffolding is describing the state it was written in —
several ADRs do, each with a note. Nothing else in `src/pyfiji/ij1/` carries the label today;
what remains are **seams**, which is a different thing: a named absence with a ticket, not a
plausible stand-in.

**Route** — which of the JDK's two front doors a file's bytes went through before ij1 saw
them: `Toolkit.createImage`, reaching `sun.awt.image.*`, or `ImageIO.read`, reaching
`com.sun.imageio.plugins.*`. **The route and not the format is what decides the
representation ij1 ends up with**
([#53](https://github.com/aseeber/PyFiji/issues/53), built by
[#57](https://github.com/aseeber/PyFiji/issues/57)): the same indexed palette with a
transparent entry becomes a 24-bit `ColorProcessor` in a PNG and an 8-bit indexed
`ByteProcessor` in a GIF, because `openUsingImageIO` composites onto white first and
`Toolkit` never asks. The JDK ships **six** decoders for three formats and ij1 uses three of
them — `Toolkit` for JPEG and GIF, `ImageIO` for PNG — so *"the JPEG decoder"* names a choice
ij1 made rather than a property of a JPEG. `ij1/awt_image.py` is the seam, and it is the one
module here whose target is another implementation rather than ij1
([ADR 0015](docs/adr/0015-evidence-for-another-implementation.md)). It is also the one place
**two** libraries decode, since a 4:4:0 JPEG needs an upsampler flag only `simplejpeg` exposes
([ADR 0016](docs/adr/0016-jpeg-chroma-upsampling.md)) — so even *"the library"* names a
per-file choice here, one level down from the same trap as *"the JPEG decoder"*.

**Mechanism** — a thing PyFiji builds **once**, beneath the level of a command, that
several menu rows then wait on: preferences, threading, `GenericDialog`, the readers, the
stack chrome, the reference apparatus.
[ADR 0014](docs/adr/0014-evidence-tiers.md) coined it to fix the ticket arithmetic — of 13
delivery tickets only five transcribed a *command* and the other eight built mechanisms,
which is why the projection is ~200 tickets and not ~1,700 — and it is also the word a
refusal uses. `executer.NeedsMechanism` names what **PyFiji** lacks for a row, as against
`NotBuilt`, which names the ij1 class the row would have reached — see **Refusal** below
for the third, and for the axis all three are chosen on. `NotBuilt` is honest while PyFiji
has no transcription of the class; `NeedsMechanism` is honest whenever the gap is a
mechanism, whether PyFiji has the class or there is **no class to name at all** — the
`File ▸ Open Samples` rows whose ij1 class is `ij.plugin.URLOpener`, which PyFiji built
and now opens **every one** of them with — `OPEN_SAMPLES_GAPS` is empty as of
[#60](https://github.com/aseeber/PyFiji/issues/60), where 25 refused when
[#47](https://github.com/aseeber/PyFiji/issues/47) coined the class (`executer`'s two
dictionaries are the count, and no prose here restates it). The class was `NeedsDecoder`
until [#58](https://github.com/aseeber/PyFiji/issues/58) and
[#57](https://github.com/aseeber/PyFiji/issues/57) is why the word had to change: it built
every remaining row whose gap really was a decoder, leaving two that waited on AWT font
metrics and are now built too. **An empty table is not a dead one** — it is the seam the next
gap-naming ticket reuses, and the rule that no gap's reason may name a decoder is still
armed. The thirty-second caution has what let the drift happen.

[#96](https://github.com/aseeber/PyFiji/issues/96) gave the word a **test**, because
map #77's rule for a third-party plugin had two buckets and 97 of smFRETanalyzer's 159 ij1
call sites fell between them: *does the mechanism decide a byte in an output the reference
can check?* If yes it is a mechanism and PyFiji builds it; if no, the caller writes numpy.
The test is about the **byte**, not the call site — `ij.io.RoiEncoder` decides 199 ROI blobs
in a documented output and the plugin never names it, `FileSaver` does. And the finding
that keeps the word meaning what it already meant: **everything the test selected already
had a PyFiji consumer refusing** — `mask_of`, `maximum_finder`'s `LIST`/`COUNT`,
`file_saver` — so a plugin's mechanism is not a fourth kind of thing beside the six above.
It is the same thing, discovered from the other end. What would break that is a mechanism
passing the test with no PyFiji consumer, which none of the 26 is (ADR 0020's #96 addendum,
`docs/wayfinder/plugin-mechanisms.md`).

**Refusal** — what a menu row answers a click with when PyFiji does not run it. There are
**four**, and the axis is the *promise* the sentence makes rather than the shape of the
row ([ADR 0018](docs/adr/0018-refusal-classes.md)): `NotBuilt` — wait for a ticket,
`NotIj1` — stop waiting, `NeedsMechanism` — wait for a mechanism, `NoFaithfulForm` — stop
waiting, and the class is ours. All four raise
`NotTranscribed`, which `Executer.run` re-raises by identity so PyFiji's own shortfall is
never filed as an ij1 exception report.

**`NoFaithfulForm` is the fourth and the only one whose membership is *authored***
([#151](https://github.com/aseeber/PyFiji/issues/151)). The other three are decided by a
property something can be asked at run time; nothing PyFiji can check distinguishes
`Help ▸ Update ImageJ...` from the other ij1-backed leaves, so its population is
`executer.NO_FAITHFUL_FORM` — a table an author writes, and therefore the one refusal whose
population `command_survey --check` asserts in **both** directions. It is also the only
refusal that **leaves the backlog**: `PARTITION` keeps it and `BACKLOG` does not, so the
Destination reads *431 to build, 432 to answer* — **432 and not 436 since
[#169](https://github.com/aseeber/PyFiji/issues/169)**, which is a re-reading and not a
row leaving the surface: four `Help ▸ Examples ▸ Java` rows had been credited to
`ij.plugin.NewPlugin` off a label they share, and `tools/command_survey.py --pane origin`
owns the live figure. `report_shortfall` gives it its own two
sentences, because *"Not built yet"* would promise a ticket that is never coming.

**That sentence was true of eight of the eleven classes bound to that name, and
[#102](https://github.com/aseeber/PyFiji/issues/102) measured which three it was not.**
`NotTranscribed` is re-exported by 21 of `pyfiji.ij1`'s modules and subclassed by seven, but
`concatenator`, `filters3d` and `rgb_stack_merge` declared their own on `RuntimeError` — so
`Executer.run`'s catch by identity missed them, six raise sites fell into the
`catch (Throwable)` recovery instead, and a refusal was logged as a **traceback**: the shape a
*crash* has. All three subclass it now ([ADR 0008](docs/adr/0008-command-layer.md)'s #102
addendum), so the entry above is true of eleven of eleven and `except NotTranscribed` is one
clause. `executer.NotIj1` is deliberately outside it: its base is `object`, because the three
classes are promises a *row* makes and `NotTranscribed` is the exception all three raise.

**And the class had been living in `image_converter` all along, which #102 named as residue
and [#118](https://github.com/aseeber/PyFiji/issues/118) moved.** It is
`shortfall.NotTranscribed` now — `src/pyfiji/ij1/shortfall.py`, a module about the gap
between ij1 and PyFiji rather than about converting one image's type. The old address was
true when `Converter` was the only command PyFiji had, so a conversion it had not built was
the only shortfall there was; it stayed true of nothing afterwards and stayed the address for
thirty-odd modules. **A third party writes `except NotTranscribed` too**, so the import line
above that clause is surface PyFiji publishes, and the one it published said refusals come
from the conversion machinery. `image_converter.UnsupportedConversion` did **not** move: that
one is ij1 declining, not PyFiji falling short, and the two must stay uncatchable together.
`ij1/shortfall.py` imports nothing at all, so catching a refusal costs one module.

**And a refusal names a *subject*, which has been the clicked row only because the row and
the raiser were always the same thing**
([#100](https://github.com/aseeber/PyFiji/issues/100)). `report_shortfall`'s status line is
`Not built yet: <the clicked label>`, and every raiser so far has been that row's own code.
A third-party plugin's row is the first to break the identity: the row **is** built, and it
refuses on behalf of one ij1 function that is not — `IJ.getDirectory("temp")`, which the
smFRET port needs twice — so the sentence must name the raiser when the two differ. The
general form is that a refusal stays honest only while its subject and its cause coincide,
and nothing checks that they do.

**Which one a row gets is decided by its target — the command-table entry — and never by
what generated the row.** The two disagree on 15 of Fiji's leaves in both directions: six
rows read out of a plugin jar name `ij.*` classes PyFiji already runs, and nine rows the
inventory attributes to `IJ_Props.txt` or to `Menus.java` name third-party ones. So
`generator` stays evidence about how a row got on screen, which is what
[#65](https://github.com/aseeber/PyFiji/issues/65) built it for.

**`NotIj1` is named for a fact, not for a ruling** — the target's namespace is not `ij.`,
or there is no class at all — because [ADR 0008](docs/adr/0008-command-layer.md) makes the
consequence follow, and because *out of scope* is a judgement whose owner is a map that
will close. Its sentence names the class and the **jar's file name**, both from the same
live `plugins.config` read ([ADR 0017](docs/adr/0017-menu-row-sources.md)), so the version
cannot disagree with the install; never the path, since a refusal gets pasted into issues
and `--ijpath` puts the install anywhere.

ij1 has its own two sentences for a target it cannot reach —
`Unrecognized command: "X"` (`Executer.java:179-180`) and
`Plugin or class not found: "X"` (`IJ.java:219-252`) — and PyFiji **cites and diverges**
from both. `not found` describes an accident a reader is meant to go and fix, where
PyFiji's is permanent; and `runUserPlugIn` only reports when the class name contains an
underscore, which on this install would leave **50 rows silent**, the shape
[#15](https://github.com/aseeber/PyFiji/issues/15) and
[#39](https://github.com/aseeber/PyFiji/issues/39) both refused.

**Measured** — values read out of the **running** install rather than out of
source: `pyfiji.fiji_toolset`, `pyfiji.fiji_status_bar` and `pyfiji.fiji_menubar`. A
third provenance alongside the two above, and the strongest of the three, because it
is what the documents get corrected *against* when they disagree. It exists because
some of what a teammate sees has no ij1 source to cite — Fiji injects it at run time
— and because measuring caught two errors reading could not: a base-24 digit table
mistaken for hexadecimal, and a triangle transcribed one pixel low.

**A rule and an inventory are both measured, and they are not equally strong**
([#71](https://github.com/aseeber/PyFiji/issues/71)). The three modules above measure a
**rule** — the popup's insets, the check glyph, the accelerator column — and a rule is a
property of AWT-on-Windows at `gui.scale` 1.0, so re-measuring tomorrow returns the same
number and the sentence above holds. `pyfiji.fiji_bridge_rows.tsv` measures an
**inventory**: which menu rows one install had on one day, with the update sites this team
happens to have enabled. `Help ▸ Update...` can change it without anything in the repo
being wrong, so it is the **weakest** of the measured things here rather than the
strongest, and it outranks no document. It is not scaffolding either — scaffolding waits
for an ij1 class to be transcribed and there is no class here to wait for. Every module
already says which of the three provenances it is; a module carrying an inventory has to
say which *kind* of measured as well, and `pyfiji/fiji_bridge.py` does.

Not everything measured is measured *from Java*. `pyfiji.fiji_menubar` is read from
**Win32**, because ij1's menu bar is a native `java.awt.MenuBar`: Windows lays it
out, `MenuBar` reports no geometry, and a native menu bar is drawn in the window's
non-client area where neither kind of reference pixel reaches. `GetMenuItemRect` on
the real `HMENU` is how its geometry is known. ~~Which makes it the one main-window
surface whose appearance is measurable but never picturable.~~ **It is picturable —
see the third kind of reference below.**

**Port** — the fourth, added by [#83](https://github.com/aseeber/PyFiji/issues/83): code
translated from a **third-party plugin**, whose target is neither ij1's source nor the
running install but *another program's output*. So it is
[ADR 0015](docs/adr/0015-evidence-for-another-implementation.md)'s convention one level out
— a digest against that program's own run, a **named upstream version**, and specimens
chosen to discriminate — rather than a rule of its own. A module carrying it opens
`PORT — smFRETanalyzer 1.0.0-SNAPSHOT at <commit>, <what this module is>.` and carries a
second line saying what has actually been *checked*, because the reference run
([#79](https://github.com/aseeber/PyFiji/issues/79)) is blocked on a human and a port can
exist before it. `Reference: NONE — #79 has not run` is the honest state today, and a
counted ratchet over that form is what keeps it from staying the state.

**A ported plugin's output is not marked anywhere on screen** — not a window, not a title,
and not the log, which is one of the *plugin's* own output surfaces and so the most
expensive of the three. ADR 0001's promise is appearance, its own Consequences say so, and
it never covered the numbers: a badge would break the one axis that ADR does decide in
order to close a gap it never had. The boundary lives in the evidence instead. No **host**
surface carries a plugin's notices either — those travel with the plugin, and which
artifact is [#98](https://github.com/aseeber/PyFiji/issues/98)'s.

**`provenance` is two words in this repository.** This entry and the three above are a
module's *evidence* class. [ADR 0019](docs/adr/0019-port-provenance.md)'s **title** uses the
same word for whose **copyright** the code carries. This sense wins, because 88 modules
declare it; text meaning the other says **licence provenance** in as many words.

Every module says which of these it is in its **first docstring line**, and
[#116](https://github.com/aseeber/PyFiji/issues/116) is what reads it. Of the **101** under
`src/pyfiji/`, **99 declare and 2 are cited exemptions**: 75 `TRANSCRIPTION`, 14
`SCAFFOLDING` (none in `ij1/`, as the scaffolding entry above says), 4 `MEASURED`, 4
`NOT A TRANSCRIPTION`, and 2 compound — `ui/menu.py` and `ui/menu_style.py` both say
*"SCAFFOLDING in structure, MEASURED in content"*, which is legal and is the shape a `PORT`
module with no reference yet takes. `tests/test_provenance.py` walks the tree rather than a
typed list, so a new module cannot escape by not being on one, and the exemptions —
`__init__.py`, which *states* the convention, and `__main__.py`, whose flags cite nothing —
carry their reason in the test.

**The negative went from one module to four, and that is the vocabulary holding rather than
slipping.** `NOT A TRANSCRIPTION` means the module has a target and the target is not ij1's
source: the JDK's decoders (`ij1/awt_image.py`), `java.awt.Graphics` (`painter.py`), another
project's bytecode (`fiji_hooks.py`), nothing upstream at all (`plugins.py`). Three of the
four already said so in prose; what #116 moved was the position. The alternative was a fresh
word per instance, and a vocabulary that grows to fit its instances stops sorting them.

Before that, the first word was a **habit rather than a rule** — 88 of 100, with twelve
saying it further down in prose where a reader could find it and a test could not, which is
how this file came to claim every module while twelve did not. Measured by #83.

**Effect** — everything a command changes. `Converter`'s effect is the pixels, the
display range, the lock, the log line, the `changes` flag, the title and the undo slot;
[ADR 0008](docs/adr/0008-command-layer.md) asserts all of it rather than the pixels
alone. A command's effect decides how much evidence it owes, which is
[ADR 0014](docs/adr/0014-evidence-tiers.md).

**Observable** — the part of an effect the **effect reference**
(`tools/command_effects.js` → `docs/wayfinder/command-effects.tsv`) can see. The gap
between the two earns a word of its own, because that is where the false no-ops live:
`SimpleCommands`' seven `showdir*` rows open a Windows file browser and
`BrowserLauncher`'s 5 open a browser, so both return *nothing moved* with a full
precondition — indistinguishable from a row that genuinely does nothing. An effect with
no observable is printed as `NO INSTRUMENT` and counted, never omitted. Not *probe*: in
this glossary a probe is an artifact of our own construction and the weakest rung, and
the effect reference drives the real Fiji.

The reference has since **found the case that justifies the word**, and it is worse than
the two guessed at above. `Edit ▸ Options ▸ Reset... ` records an observable of `-` —
nothing moved — and what it did was arm `Prefs.resetPreferences()`, so the next JVM exit
that was not `halt(0)` deleted `~/.imagej/IJ_Prefs.txt`. A row with no observable can
destroy the artefact every measurement here rests on, which is why the backup-and-verify
around each launch is the assertion and not the precaution
([command-effects.md](docs/wayfinder/command-effects.md)).

**Invariant** — an observable whose **after-side** is identical across both of the effect
reference's specimens (an 8-bit odd-count square stack against a 16-bit even-count
non-square one). One that differs is **specimen-dependent**.

*After-side* is not a refinement for its own sake. Comparing whole observables made every
one of the first twelve rows measured specimen-dependent, `Edit ▸ Undo` among them,
because a before-value belongs to the **precondition** and the precondition differs by
construction. And it is taken over the union of the fields *either* specimen moved,
because "did not move" and "moved to the value it already held" are the same outcome and
not the same diff: `File ▸ Open...` fronts an 8-bit image, so `img.bd` moves on the 16-bit
specimen and stays put on the 8-bit one while both end at 8.

This is the measured property PyFiji's evidence bar
turns on: an invariant row's evidence *is* the effect reference, and a specimen-dependent
row owes a purpose-built reference whose specimens separate candidate rules. The two
bars are deliberately not named — a named tier is a thing a ticket can claim, and this
one is derived, for the same reason `prefs.Key.persisted` is computed rather than set.

**ImageJ directory** — the one folder ij1 answers *where am I installed* with, ending in
a separator. `Prefs.getImageJDir`'s ladder, which resolves to `user.dir` unless
`--ijpath` named something else; `prefs.imagej_dir` is PyFiji's single notion of it, and
`<imagej dir>` in this file and in the references means its value. **ij1 finds an install
by being launched from inside one, and by nothing else** except that flag — so an
"install PyFiji can read" is a launch property, not a machine property.

**Plugin** — a word this repository inherits from ij1 doing **five** jobs, and
[#99](https://github.com/aseeber/PyFiji/issues/99) added the fifth. Which one is meant is
never obvious from the word, so they are told apart here:

1. **An ij1 `PlugIn` or `PlugInFilter`** — the *interface* a command implements.
   `executer.is_filter` duck-types the two apart on `setup`, because Python cannot tell
   `run(String)` from `run(ImageProcessor)`.
2. **A plugin jar** — one of `plugins/`'s 99 `_`-named archives, whose own
   `plugins.config` `Menus.installJarPlugins` reads for **383** rows.
3. **A loose plugin class** — a `_`-named `.class` under `plugins/`, installed by
   `Menus.installUserPlugin`. One row on this install: `Plugins ▸ wrmtrck ▸ wrMTrck `.
4. **A third-party Python plugin** — PyFiji's own, and the only sense that is not ij1's:
   a **directory** under `plugins/` declared by a `pyfiji.config` inside it
   ([ADR 0020](docs/adr/0020-python-plugin-contract.md), and
   [`docs/plugins.md`](docs/plugins.md) is what a third party reads). Its rows are
   ordinary registered commands under a fifth command-table entry shape,
   `plugin:<directory>/<dotted target>`, and its modules are imported under a private
   parent so nothing a third party names can collide.
5. **`Menus.pluginsTable`** — which is **not a table of plugins at all**. It is the
   *command table*, keyed by the exact menu label, and most of its 1074 entries are ij1's
   own props rows. `menus.get_commands()` is it; `executer.COMMANDS` is the other table —
   what PyFiji can actually **run** — and the two are deliberately separate.

**The fourth sense is the one that has to survive contact with the third.** A `.py` under
`plugins/` is a **Jython script** and refuses by name; the *same bytes* become a plugin
module when a `pyfiji.config` above them names them, and ij1's own scan collects them
either way — the fixture install's two plugin modules really are in `Menus.macroFiles`.
The declaration is the whole discriminator, which is why its **absence** is what keeps map
[#77](https://github.com/aseeber/PyFiji/issues/77)'s Out-of-scope promise about the 16
Jython rows true. See **Promised name** for what such a plugin may import, and **Refusal**
for the one sentence it can be answered with that is *not* a refusal —
`Plugin or class not found`, ij1's words, because a declared module that will not import is
an accident rather than a ruling.

**Dependency** — a word doing **four** jobs across this map, and
[#119](https://github.com/aseeber/PyFiji/issues/119) turned on the difference between two
of them. Its own opening sentence — *"TurboReg is the case"* — was wrong for exactly that
reason.

1. **A plugin's declared dependency** — a `# Requires:` line in `pyfiji.config`. Prose in a
   `#` comment, the convention 19 of this install's 94 `plugins.config` files already use.
   **Read by nobody**: not ij1, not PyFiji. Its audience is the person installing the
   plugin, and it gates nothing (ADR 0020's #119 addendum).
2. **A port's runtime dependency** — what its modules actually `import`: `numpy`, `h5py`.
   Missing one is a `ModuleNotFoundError` on the **click**, in that module's own words,
   which is deliberately *not* `Plugin or class not found`.
3. **A reference's dependency** — what the *Fiji* side of a comparison needs to produce the
   run PyFiji is measured against. `TurboReg_-2.0.1.jar` is this and only this: the ported
   smFRET **replaces** TurboReg rather than calling it
   ([#80](https://github.com/aseeber/PyFiji/issues/80) — the source is never read, the
   affine comes from Thevenaz et al. 1998 and measured output), so TurboReg is sense 3 and
   never sense 2. It lives on the desktop and must not be committed.
   **Delivered by [#84](https://github.com/aseeber/PyFiji/issues/84)**, both routes and no
   reading: `docs/wayfinder/affine-fit.md`. Note that the *reason* the jar must not be
   committed changed underneath this sentence — EPFL relicensed TurboReg to GPLv3+ in 2023,
   so it is now a choice rather than a prohibition (`provenance.md` §4's correction). The
   sense-3 classification is what actually keeps it off the tree, and that is unaffected.
4. **PyFiji's own** — what the package installs to run at all. Not a plugin's business and
   not promised to one; see **Promised name**.

**Senses 1 and 2 answer to different readers, and 3 is not the host's problem at all.** What
a port was *written against* is a fourth thing again and has its own home — ADR 0015's
`PORT` docstring — because it is evidence rather than a requirement. Conflating 2 with 3 is
what made a Java plugin look like the unit a declaration should name; it is not, and the
declaration names whatever the plugin needs without distinguishing.

**Read live / vendored** — where a menu row's *input data* comes from.
**Read live** is out of the ImageJ directory at startup: the 94 `plugins.config` files,
the 36 `.lut` files, the `macros/` listing, and `StartupMacros.fiji.ijm`. **Vendored** is
shipped inside PyFiji's own wheel, and exactly one input is —
`IJ_Props.txt`'s 378 entries ([ADR 0017](docs/adr/0017-menu-row-sources.md)).

Vendored is **not** the opposite of read live, which is the whole point of the pair:
`Prefs.load` (`Prefs.java:307-315`) reads `<imagej dir>/IJ_Props.txt` first and falls
back to the copy inside `ij.jar`, so a vendored input is ij1's *second rung* for that
source. A row whose input is read live is simply **absent** with no install, as ij1
leaves it under `ImageJPath == null` — 537 rows rather than 1065, and not a refusal.

**Sample** — one of the 36 image files `File ▸ Open Samples` fetches, cached under
`<imagej dir>/samples`. ij1's own word, from `URLOpener.getSampleImageNames`.

**Not a specimen**, and the two are one letter of carelessness apart. A sample is a row's
fixed *argument* and is the same on both of the effect reference's specimens; a specimen
is an input chosen so that its **variation** separates candidate rules, which is what
every caution below means by the word. The distinction has teeth rather than being
tidiness: `Bat Cochlea Volume` is **invariant** because opening a sample does the same
thing to an 8-bit odd-count square stack as to a 16-bit even-count non-square one — the
sample is what *makes* the row's observable, and the specimens are what prove the
observable does not depend on them. Written down because "the specimen is invariant
across both specimens" is a sentence one can otherwise reach in three steps.

**Fixture** — an input a test reads rather than computes, and the word does **two
opposite jobs** in this repo. Both are legitimate and confusing them makes a test that
quietly measures nothing, so which one is meant is always the one whose *provenance*
fits:

* **A pointer to bytes that cannot be committed.** `tools/fixture.py` names one folder
  of microscope data — 1.6 GB of a **specimen** that is not ours to redistribute — by
  `PYFIJI_FIXTURE_DIR` or a gitignored `fixture.local`. Per-machine, so a checkout
  cannot carry it; every caller **skips and says why** when it is absent, because a
  green tick that measured nothing is worse than a skip.
* **Bytes this repo writes and commits.** `docs/wayfinder/ij-fixture/` is a whole
  synthetic ImageJ install — jars the repo zips, `.lut` files, a `StartupMacros`-shaped
  macro — built by `tools/ij_fixture.py`, whose `--check` rebuilds it and compares
  digests. Small, ours, and committed precisely so it **cannot** go missing, so nothing
  reading it may skip. `docs/wayfinder/ij-prefs-fixture.txt` is the same pattern for one
  file, with the paths redacted.

The test that tells them apart is not size but **who wrote the bytes**: the first
pattern exists because someone else did and the licence does not travel, the second
because we did and the digest proves it.

**The first pattern is about to hold *code*, which it never has**
([#98](https://github.com/aseeber/PyFiji/issues/98)). Both occupants today are data — 1.6 GB
of specimen and a 96 KB jar — and the ported smFRET plugin behind the same gate is a
directory of importable Python. The consequence is worth stating because it is the natural
thing to reach for: **nothing in this repository may import the port**, no test may reference
it, and every caller skips and says why. The plugin the *mechanism's* tests use is the second
pattern instead — `docs/wayfinder/ij-fixture/` gaining a plugin directory, bytes we wrote and
can digest — which is why a port kept out of the tree does not drag a toy plugin into the
suite. The second is [ADR
0017](docs/adr/0017-menu-row-sources.md)'s middle assertion tier — the vendored floor
proves the tree, this proves the *reader*, and only the team's own install proves the
1065.

**Declared divergence** — a module marked **transcription** whose *internals* are
deliberately not ij1's, with the departure named in its own docstring. Behaviour stays
ij1's and stays cited; only the shape underneath differs, and only where ij1's shape
is invisible. Two exist: the non-native menu bar ([ADR 0002](docs/adr/0002-gui-toolkit.md))
and `ij1/image_plus.py`'s axis layout ([ADR 0007](docs/adr/0007-image-data-model.md)).
Not a licence to improve on ij1 generally — [ADR 0005](docs/adr/0005-fiji-window-target.md)
still says Fiji's *pixel* defects get reproduced.

**Promised name** — a name in `pyfiji.ij1` a third party may rely on, and the test is whether it
transcribes an ij1 name ([#102](https://github.com/aseeber/PyFiji/issues/102),
[ADR 0020](docs/adr/0020-python-plugin-contract.md)). `add_numeric_field` **is**
`addNumericField`, so it is not PyFiji's to rename — the citation it carries would stop
resolving — and the promise attaches to [ADR 0005](docs/adr/0005-fiji-window-target.md)'s **spec
pin** rather than to `pyfiji.__version__`, which measures how many rows are built. The term
exists because the module-level **transcription** label cannot express this: a transcription
module's public surface holds a few names that transcribe nothing and are therefore *unpromised*
— the text-measuring seam, the `ui/` listener seams, `macro.batch_mode`, the refusal classes,
and `image_processor.Plane`. Unpromised is not off limits; it means the name may move while the
pin does not. Distinct from **declared divergence**, which is about a transcription's
*internals* while its behaviour stays ij1's — this is about a name in its *surface* that is
PyFiji's own.

**Plane** — one 2-D image at one (channel, slice, frame). What the canvas paints, and
the unit `PlaneSource` hands out. ij1 calls the object holding it an `ImageProcessor`;
PyFiji has none, because `ij1/short_processor.py` and its siblings are free functions
over arrays, so a plane *is* a `numpy` array. `ImagePlus.plane()` stands in for
`getProcessor()`.

**Canonical order** — `(nT, nZ, nC, H, W)`, always five axes, degenerate ones kept at
length 1. Chosen because ij1's `getStackIndex` is exactly a C-order flat index into it
plus one (`ImagePlus.java:1916-1924`), so the arithmetic is *derived* rather than
transcribed and `c×z×t ≠ stackSize` cannot arise — which is why there is no
`verify_dimensions`, where ij1 needs one on every `getDimensions()` call. ADR 0007.

**PlaneSource** — where planes come from, standing in for `ij.ImageStack`.
`ArrayPlanes` returns a **view** into one in-memory array; `FilePlanes` reads on demand.
The seam is ij1's own — `VirtualStack extends ImageStack` — and it is reachable from the
UI, since `Import Image Sequence` offers "Use virtual stack" (`FolderOpener.java:603`).
**A third subclass landed at [#581](https://github.com/aseeber/PyFiji/issues/581)**:
`virtual_stack.VirtualStack` *is* `ij.VirtualStack`, and it exists beside `FilePlanes`
rather than instead of it because a folder is one path per plane and a multi-IFD TIFF is
one path at many offsets. **`imp.planes.is_virtual()` is this port's
`imp.getStack().isVirtual()`** — `image_stack.stack_of` materialises, so asking the `Stack`
would answer ij1's base-class `false` for an image whose planes are on disk.

**Broadcast display range** — for a non-composite image, setting the display range
writes **every** channel's `Lut`. Not a simplification: ij1 stores one range on one
processor and swaps pixel arrays through it, so one range genuinely covers every slice,
channels included. `CompositeImage` is the only thing that makes it per-channel, so
`composite` is a *mode* rather than a subclass with its own store. ADR 0007.

**Appearance spec** — the transcribed subset that decides pixels: colours,
geometry, icon paths, coordinate transforms, display-range maths. It imports no
GUI toolkit, so it can be tested without a display.

**Painter** — the interface the appearance spec draws through, in *Java*
semantics (`drawRect` spans w+1 pixels, `drawString` takes a baseline). Two
adapters exist: `pyfiji.ui.painter.QtPainter` draws, and the tests'
`RecordingPainter` appends operations to a list. The second is what makes
appearance assertable with no window on screen. "Java semantics" includes Java2D's
*rasterisation* semantics, not just its coordinate conventions: `QtPainter`
normalises stroke geometry the way `STROKE_NORMALIZE` does, which is what makes an
antialiased diagonal weigh the same as Java2D's — see
[ADR 0002](docs/adr/0002-gui-toolkit.md).

Not everything rasterisation-related belongs on the `Painter`, though, and text is
the case that shows why. Which antialiasing a glyph gets is a property of the *paint
target*, not of any drawing call, so it cannot be expressed as a Painter operation:
`pyfiji.ui.painter.text_antialias_on` is a widget-level context manager instead, used
by the surfaces where ij1 asks for greyscale text and by no others.

**Reference pixels** — an image of a widget as *Java2D itself rasterised it*,
obtained by making the real Java component `paint()` into a `BufferedImage`. Not a
screenshot (`java.awt.Robot` and `PrintWindow` both return solid black on this
desktop) and not a snapshot of PyFiji's own output, which is why it can be
*asserted* against rather than merely reviewed: a test that compares to reference
pixels is testing against the target, not against yesterday's behaviour.
Three kinds exist. **Widget references** come from a real ij1 component:
`docs/wayfinder/toolbar-fiji-609x31.png`, compared by `tools/toolbar_diff.py` and
asserted by `tests/test_toolbar_vs_fiji.py`. The technique works for components and
**not** for assembled windows — a heavyweight AWT `Frame` painted this way yields a
uniform fill. **Renderer references** come from driving Java2D directly through
`jjs` in Fiji's bundled JRE, with no Fiji running at all:
`docs/wayfinder/text-java2d-*.png`, from `tools/java_text_ref.js`, compared by
`tools/text_diff.py`. They pin what Java2D *does* — glyph masks, advance widths —
rather than what a widget looks like, so they reach surfaces no component reference
can (there is no widget reference for text).

**Platform references** are the third, and they reach the surface neither of the
others can: what *Windows* draws when ij1 asks it to.
`docs/wayfinder/menubar-native-609x20.png` is a native menu band, from
`tools/menuband.py`, compared and asserted by `tests/test_menu_bar_vs_fiji.py`. Two
things make it possible. `GetWindowDC` + `BitBlt` returns real pixels where
`PrintWindow` returns black — so a menu bar can be captured even though it lives in
the non-client area. And AWT's drawing rule is eight lines of `awt_MenuItem.cpp`, so
what ij1 asks for can be reproduced exactly. The renderer is genuinely the OS; only
the request is transcribed. What makes it evidence rather than a plausible picture is
that it is falsifiable on three axes measured independently of it — the item widths,
the label baseline and the 20 px footprint — and it passes all three.

~~That technique needs a window in our own process.~~ **Wrong, and #20 measured why.**
Ownership is not the gate. Across ten of this desktop's windows, Chrome, UWP and
`Windows.UI.Core` all return solid **black** while a screen read of the same rectangle
has content — so it is not a screen read, it reads a per-window surface — and Fiji's
own menu popup returns real pixels from another process entirely. The rule is **GDI
versus composited rendering**: `GetWindowDC` reads the window's DWM redirection
surface, which holds pixels only for a window that actually draws through GDI, and is
empty for a D3D/DirectComposition renderer. AWT is pure GDI, so *any* AWT window in
any process is capturable — which is how `docs/wayfinder/menupopup-fiji-169x239.png`
exists: Fiji's own drop-down, from `tools/menupopup.py` and `tools/menupopup_fiji.js`,
asserted by `tests/test_menu_popup_vs_fiji.py`. A drop-down has to be *open* to be
measured at all (`GetMenuItemRect` on a closed popup returns TRUE with a degenerate
rect), which is a separate problem those tools solve.

Where the real application cannot be made to show something, the probe form of this
technique is what is left. `docs/wayfinder/menupopup-accel-264x161.png` is an
owner-draw popup of our own carrying a real accelerator column, because an AWT
`PopupMenu` item never has one — `WMenuItemPeer.readShortcutLabel` requires a
`WMenuBarPeer` in the peer's parent chain, deliberately, under JDK bug 6288578 — and no
menu-bar drop-down can be opened from code here. It is weaker evidence than Fiji's own
popup and stronger than nothing: Windows still lays the item out and grants the width,
and only the eight lines that place the string are transcribed.

But reach for the probe *second*, because "the real application cannot be made to show
it" is a claim that has now been wrong twice. A menu popup answers messages: alongside
the `MN_GETHMENU` that recovers its `HMENU`, **`MN_SELECTITEM` and `MN_OPENHIERARCHY`**
open a submenu, cross-process, and that is how
`docs/wayfinder/menupopup-submenu-338x343.png` — Fiji's own popup and its own submenu,
placed by Windows — exists ([#23](https://github.com/aseeber/PyFiji/issues/23)). It is categorically unlike the `keybd_event`,
`WM_SYSCOMMAND`/`SC_KEYMENU` and `java.awt.Robot` attempts that all failed here,
because a message goes to one named window rather than to whatever holds the
foreground, so nothing has to be taken from an always-on-top browser; and it cannot
activate anything, since activation is `MN_BUTTONUP`/`MN_DBLCLK`. **A popup is
transient**, so read everything about *where* it was while it is up — `rect`, `origin`,
`monitor` — or a later `GetWindowRect` returns a silent zero. And validate the *pixels*
too, for a different reason than `tools/capture.py` has: a `#32768` reports its geometry
before it has painted, and until then `GetWindowDC` gives an all-zero surface that looks
exactly like the black a composited window returns.

**And there is a rung between those two, which is to ask a person ([#25](https://github.com/aseeber/PyFiji/issues/25)).** Where a
top-level drop-down sits against its menu-bar item could not be had by any message, and
the reason is in AWT rather than in the technique: `AwtMenu::AddItem` passes the peer
pointer as `lpNewItem` under `MF_OWNERDRAW`, so a Fiji menu item's label is never a
*string* in the `HMENU` and `SC_KEYMENU` has no mnemonic to match, while
`WM_NCLBUTTONDOWN`/`HTMENU` and `SC_MOUSEMENU` do nothing when sent and the `MN_*` family
addresses a window that does not exist until a menu is already open. So `tools/menupopup.py
--dropdown` holds the real application still and measures whatever a human opens. Worth
knowing as a technique rather than as one ticket's workaround: it costs somebody five
seconds, it beats a probe outright, and the setup is what earns it — parking Fiji low on
the screen made one click reach two branches of the rule and confirm three unrelated
constants on the way.

**And when the real application will not show a surface, consider asking it for a bigger
one ([#24](https://github.com/aseeber/PyFiji/issues/24)).** What Windows does with a popup taller than the monitor looked like a probe
question, because nothing Fiji *ships* overflows a 1440-tall screen — its longest menu is
`File ▸ Import` at 53 rows and 1384 px. But `tools/menupopup_fiji.js` already builds the
submenu it measures, so asking it for 70 rows instead of 5 overflowed any monitor here and
#23's message route opened it unchanged. That is a third way past "the real application
cannot be made to show this", after finding a message that works and after asking a person:
**the surface may be one instance away rather than out of reach**, and enlarging what the
application is asked to build costs nothing and stays at rung 1. Worth trying before a
probe of our own, because the answer is then the real renderer's on the real request.

**And sometimes the data carries its own record, which outranks every rung above ([#28](https://github.com/aseeber/PyFiji/issues/28)).**
Whether a pure-Python reader recovers the team's PGM pixels was going to be settled by Fiji
against Python, with no way to break a tie. `zstack_index.csv`, sitting unopened in the same
folder, holds the **acquisition tool's own** `mean` and `max` for each of the 68 files — a
third party that wrote the pixels and is neither of the two under test. 68/68 agree, to two
decimal places on the mean and exactly on the max, and it cost one CSV parse. So before
building a reference, **ask whether the subject already ships one**: instrument logs, sidecar
indices, embedded checksums and provenance files are written by whatever produced the data,
which makes them independent in the one way a reference most needs to be.

---

## Part II — 158 Historical Engineering Cautions Archive

> *Archive boundary:* The entries below are the historical engineering cautions preserved verbatim for provenance and automated ordinal/citation checks (`tools/caution_numbers.py --check`, `tools/bullet_citations.py --check`). Do not renumber, delete, or relocate them; new cautions take the next ordinal from `python tools/caution_numbers.py --next`.

**And when two instruments disagree, the one that is not the subject is the one that can be
wrong ([#108](https://github.com/aseeber/PyFiji/issues/108)).** A drop-down of Fiji's landed 62 px from where the rule said, and the rule was
kept for four tickets because an owner-draw probe of ours agreed with it in seven cases. That
reasoning has the ladder upside down: the probe is rung 2 and Fiji is rung 1, so seven probe
readings are not a majority over one reading of the real application — they are evidence about
a different subject. What settled it was building the probe case to carry the *subject's* own
inputs (the same bar item rect, the same popup height, the same branch) so the two could only
differ for a reason outside the menu, and then driving Windows' positioner directly with a
**control**: with the bar item as `TPMPARAMS.rcExclude` it reproduces Fiji's pixel, without one
it reproduces the probe's. Two corollaries. **An instrument that reaches only part of a rule
must say which part**, or its other coordinate gets quoted too — the same call clamps `y` to
the work area where the subject clamps to the monitor, 48 px apart, and it slides sideways in a
branch where the subject does not. And a *deliberate* disagreement has to be labelled where it
prints and asserted where it is checked, or the next session reads `WRONG` and re-opens a
settled question.

**And "PyFiji cannot reach this arm" is two different claims that want two different
answers ([#104](https://github.com/aseeber/PyFiji/issues/104)).** `CONTEXT.md`'s twelfth caution is about a guard nothing can ever write —
`ImageCanvas.disablePopupMenu`, whose only writer in all of ij1 is a macro function — and a
guard like that is named rather than built, because it cannot change an answer. It reads as
covering a second case that it does not: an arm whose *inputs* are perfectly expressible and
whose only obstacle is that no tool yet produces them. `handlePopupMenu`'s brush and
half-drawn-polygon arms are that: the rule takes the ROI's type and state as parameters, so
every arm is asserted and every one is killed by a mutant, and what is missing is a brush
option and a polygon tool. Transcribe the whole rule, and say which half is which — calling
both "not built" hides that one is a rule with no doorway and the other is a doorway that
leads nowhere. The test is mechanical: can the arm be reached through the function's own
arguments? If yes, build and assert it; if no, name it.

**And the command's own file may contain none of the arithmetic that decides its answer
([#86](https://github.com/aseeber/PyFiji/issues/86)).** `ImageCalculator.java` is 349 lines of option-string parsing, a create-or-in-place
decision and a type promotion; its last act is `ip1.copyBits(ip2, 0, 0, mode)`, which is
**one call and four implementations**, each of which converts its source *differently*
before any arithmetic happens. Transcribing the class top to bottom and treating `copyBits`
as one operation gives answers that are wrong on every RGB source, on 32-bit sources under
two of fifteen modes, and on every 8-bit destination whose source carries a display range
other than its data's — and right on the other thirteen modes, which is the kind of wrong
that passes a spot check. Three habits. **Follow the command's last line into the class it
calls and ask whether that method is polymorphic**, because a virtual call reads like a
function call and is a fork. **Put the transcription in the modules the implementations
belong to**, so a divergence between two of them is structural rather than a comment —
`byte_processor.copy_bits` and `short_processor.copy_bits` differ by one word and that word
is the finding. And **a display range is an input to arithmetic and not only to drawing**:
`byte_processor` and `short_processor` both say a range is *"a LUT rewrite and never a pixel
change"*, which is true of the processor's **own** pixels and false of a *source's* — an
8-bit Image Calculator result is a function of where someone left Brightness/Contrast on the
other image, and no argument of the command mentions it.

**And a class's *static initialiser* is part of what naming it costs ([#89](https://github.com/aseeber/PyFiji/issues/89)).** The
mechanical test for whether a measurement needs a running Fiji is *"grep the method's
transitive calls for `Prefs`, `WindowManager` and `ImageJ`"*, and it is about the method.
Resolving `ij.io.Opener` under `jjs` loads this machine's `IJ_Prefs.txt` before any method
runs: its `static {}` calls `Menus.getCommands()`, which calls `IJ.init()`, which is
`Prefs.load`. That flipped `Prefs.intelByteOrder` from its field initialiser's `true` to the
loaded `false` — big-endian instead of little — and so decided **every byte** of the files a
writer reference was measuring, invisibly, according to the order of the script's
`Java.type` calls. Three habits. **Read any ambient value you depend on at the top of the
script**, because that reading cannot be taken twice in one JVM. **Then set it explicitly
per row and record what you set**, which turns a sample of one configuration into a sweep.
And **extend the grep to the static initialiser of every class the script names**, not only
to the method under test. The general form: a field initialiser and a loaded default can
disagree, and which one is in force is a property of the *session*, not of the code.

**And a constant no code reads is a constant no test defends ([#87](https://github.com/aseeber/PyFiji/issues/87)).** #89 transcribed
`PlugInFilter.NO_CHANGES` as `0x20` — the bit's *position in the list* rather than its
value, which is 128 — and wrote a test asserting the wrong sum. Nothing failed, because the
only consumer of a setup flag is `PlugInFilterRunner` and that row is waiting on exactly
that mechanism; the error surfaced only when a **second** filter needed the same table.
Two habits. **When a transcribed value has no reader yet, give it one home rather than a
better test** — twenty bits with a citation each, in `ij1/plugin_filter.py`, because the
third filter was one ticket away from producing a fourth answer. And **treat "no caller
reaches this yet" as a reason to be more careful with the value, not less**: a constant is
the one kind of transcription a reference cannot check, since nothing observable depends on
it until the mechanism that reads it exists.

**And a NaN's payload can be the compiler's choice, not the platform's ([#87](https://github.com/aseeber/PyFiji/issues/87)).** #89 found
that `0.0/0.0` gives x86's sign-set `0xffc00000` rather than a specified pattern, so a
reference row depending on it measures the CPU. One level down: *which* of two NaNs survives
`a + b` is the JLS's one open question about float arithmetic, and on x86 the answer is
whichever operand the register allocator put in the destination — so **ij1 gives both
answers for one line of source**, `0x7fc0dead` at one output index and `0xffc00000` at
another, in a single method in a single run. Two habits. **Before reproducing a bit pattern,
check whether the original reproduces itself** — two indices of one call disagreeing is
cheaper evidence than any amount of operand-order archaeology, and two attempted fixes were
spent before that check was made. And **excuse an unspecifiable column by a rule over the
row's own data, never by a list of row numbers**: *"the output carries more than one NaN
payload"* covers a specimen added next year, keeps the other columns at full strength, and
prints its own count.

**And the precision regime can change between two lines of one loop body ([#88](https://github.com/aseeber/PyFiji/issues/88)).**
`ArrayUtil.getVariance` accumulates `total += values[i]` and `total2 += values[i]*values[i]`
into two `double`s in the same loop — but `values` is a `float[]`, so the first is a widening
and the second is a **float32 multiply** that only then widens. At 1e7 that makes each
squared term wrong by about 1e7 while `total*total/size` stays exact, and the difference of
the two is the answer: the variance of three voxels whose true variance is 1/3 comes back
**-1046224**. A transcription that squared in float64 would be more accurate and wrong by six
orders of magnitude. So **read the type of every subexpression, not just the accumulator's** —
`double x += a*b` over floats is a float multiply — and where a formula is numerically
unstable, transcribe the instability rather than improving it.

**And Java answers where Python raises, so the degenerate input is a value and not a crash
([#107](https://github.com/aseeber/PyFiji/issues/107)).** `MaximumFinder.make8bit:846` is `factor = 253/(globalMax-minValue)`, and on a uniform
image that denominator is **0**. Java's double division gives `Infinity`; the next line's
`0.0 * Infinity` gives NaN; and `Math.round(NaN)` gives **0**, because the JDK specifies
`Math.round(double)` as a `(long)` cast of `floor(d+0.5)` and a narrowing cast sends NaN to
zero rather than propagating it. So ij1's rescale answers 1 on that image and never notices.
Python's `253/0.0` raises `ZeroDivisionError`, and `np.rint` on NaN is not 0 — so a *verbatim*
transcription of those three lines turns a branch ij1 walks through into a stack trace, and a
tidied one gets a different byte. Two habits. **A division whose denominator can be zero needs
the Java answer written down, not the Python one** — here that is `np.float64` under
`np.errstate` plus an explicit NaN→0, three lines and a citation each. And **the specimen that
reaches it may be the one nobody thinks about**: `flat8` exists to test an *inverted output*
branch, and it was the only input that touched this arithmetic at all. Its 16 rows were the
first thing `--compare` failed on.

**And a public static can consume the object you handed it ([#88](https://github.com/aseeber/PyFiji/issues/88), [#90](https://github.com/aseeber/PyFiji/issues/90)).**
`Filters3D.filter(stack, ...)` on an RGB stack reaches `ChannelSplitter.splitRGB(stack,
false)`, whose `inc = keepSource?1:0` keeps the read index at 1 and calls `deleteSlice(1)`
once per slice — so a call that looks like a pure function returns a new stack and leaves the
argument **empty**. One character decides it. Two habits: before calling a library static,
ask what it does to its arguments and not only what it returns; and give a reference a column
for the **input's state after the call**, on every row rather than only on the rows where it
is expected to move, so the difference is a measurement instead of an expectation.

**The second instance is sharper, because the object then lies about it ([#90](https://github.com/aseeber/PyFiji/issues/90)).**
`RGBStackMerge.mergeChannels(images, false)` — smFRETanalyzer's own call — deletes slice 1
of every source's stack once per plane, and `ImagePlus.getStackSize()` answers **1** rather
than 0 afterwards, because `if (slices<=0) slices = 1` (`ImagePlus.java:1243`). Measured: a
three-slice source comes back reporting a stack size of 1 and only `getStack().size()` says
0. So the column has to be the **reading that can see the damage**, not the one the class
offers: a survey that recorded `getStackSize()` would have shown 1 before and 1 after and
concluded nothing had happened. And `CompositeConverter.makeComposite` is the same rule with
**two arms and two answers** — a one-plane RGB image survives it and a stack does not — so
"does this static consume its argument" can be a property of the *input* rather than of the
method.

**And the second instance of #28's maintenance-comment rule is a `FIXME` ([#88](https://github.com/aseeber/PyFiji/issues/88)).**
`Filters3D`'s own `FIXME` asks two questions — whether the x/y radius should be 0.5, and how
edge slices are handled — and both were answerable by measuring the class rather than by
reasoning about it: 0.5 builds a 27-cell kernel with **one** cell set (so it is the identity,
and so is 0.9), and edge voxels get a **smaller divisor** rather than padded samples. A
source's own FIXME is a list of the questions its author could not settle, which makes it the
cheapest place to point an instrument.

**And two tests of one palette are not two spellings of one test ([#90](https://github.com/aseeber/PyFiji/issues/90)).**
`ImageProcessor.isColorLut` (`:328-347`) and `isInvertedLut` (`:299-319`) read the same 256
entries and answer different questions, and `RGBStackMerge.mergeHyperstacks` asks only the
first. So an **inverting** grey ramp is "not a colour LUT", the merge recolours that channel
red, and the inversion is destroyed — while a cyan ramp is kept, *and* keeping it stops every
other channel from being coloured, because `allGrayLuts` is one scan over all the channels
gating each of them (`:321-332`). Two habits: where a class has more than one predicate over
the same data, find out which one the call site asks before assuming they agree; and where a
per-item decision reads a whole-collection scan, the specimen that changes the answer is a
*different* item from the one whose answer changed.

**The third instance answers a second question: which *way* does it consume ([#91](https://github.com/aseeber/PyFiji/issues/91)).**
`Concatenator` has two concatenation paths and they get rid of their sources differently.
`createHypervol` empties every source's stack (`:218`) and calls `hide()` (`:187`);
`concatenateHyperstacks` deletes nothing at all — `keep` decides only whether each processor
is *copied* — and then calls `close()` (`:310`). So the concatenated stack shares its
sources' arrays on one path and owns them on the other, and `hide` versus `close` is
observable too: `hide` reads the overlay, closes the window and puts it back
(`ImagePlus.java:463-467`) where `close` does not. One class, two paths, and which one a
caller gets is decided by `images[0]` alone (`:120`). So the question is not only *whether* a
static consumes its argument but **how**, and a reference column that recorded "still 3
slices" would have called the second path harmless while it was handing out aliases.

**And a line that reads as bookkeeping can be a pixel edit ([#91](https://github.com/aseeber/PyFiji/issues/91)).**
`Concatenator.createHypervol`'s `:199` is `imp.getProcessor().setMinAndMax(min, max)`. On
three of ij1's four processors that stores a display window. On a `ColorProcessor` it builds a
256-entry table and applies it in place, and `applyTable` writes
`0xff000000 + (r<<16) + (g<<8) + b` — so **slice 1's alpha bytes are forced opaque** and every
later slice keeps its own. #55 had already transcribed that method, from the *other* end
(`Cardio (RGB DICOM)`'s `img.dmax=254` is its truncation's witness), and had it writing the
**whole volume** because its one caller was a single plane and the two were indistinguishable
there. #91's two-slice concatenation is what separated them. Two habits: when a method name
promises metadata, check what it does on every pixel type before believing it; and when a
transcription's one caller cannot distinguish two implementations, say so at the line, because
the second caller arrives without warning.

**And check what a refusal actually protects before writing it ([#91](https://github.com/aseeber/PyFiji/issues/91)).**
`Concatenator` registers itself as an `ItemListener` on its dialog's Choices (`:372-380`) and
`itemStateChanged` disables and rewrites them; PyFiji's `GenericDialog` exposes no widget
objects, so a first draft refused the arm by name. Reading the loop that *consumes* those
selections settled it instead: with All-open ticked the loop ignores the Choices and uses `i`
(`:398-399`), and without it the loop breaks at the first `-- None --` (`:405`) — so both of
the states the listener maintains are ones nothing reads. The wiring is cosmetic **by
construction**, and omitting it with the argument written down is more honest than a refusal
that would have cost the whole click path. #90's lesson was that a refusal can cost the
coverage of everything behind it; this is the same rule from the other side — the arm you
cannot build may not be load-bearing, and the way to find out is to read its readers.

**And several true facts can add up to a false conclusion, which is how a HITL launch outlives
its reason ([#108](https://github.com/aseeber/PyFiji/issues/108)).** Four tickets held that only a person's finger could open a drop-down on
Fiji's native menu bar, and four separate documents said so: AWT's items carry no string in the
`HMENU` so `SC_KEYMENU` has no mnemonic to match, `WM_NCLBUTTONDOWN`/`HTMENU` and `SC_MOUSEMENU`
return instantly, and the `MN_*` family addresses a window that does not exist until the menu is
already open. **Every one of those is true, and every one is about *naming an item* rather than
about *entering the bar*.** `SC_KEYMENU` with `wParam == 0` matches nothing, activates the bar as
F10 does, and the keyboard walks it from there — cross-process, and without the foreground, which
is the one thing `SendInput` could never have here. So the gap in the argument was not a missing
fact but a missing *question*, and a chain of convincing evidence is exactly the shape that stops
one being asked. The habit: when a conclusion is "impossible", check that the evidence addresses
the conclusion's own verb. And the cost is not only the launches — a HITL step gets scheduled
around, so #108 sat open for three days with three-quarters of it already done.

**And a placement sweep must never identify its subject by where the subject landed ([#108](https://github.com/aseeber/PyFiji/issues/108)).**
Which drop-down is on screen was first taken from the popup's rect, and that is circular: the
rect is the measurement. Two passes were thrown away for it, and neither failed loudly — both
returned real drop-downs of Fiji's, plausibly sized, each filed under a *neighbour's* name, in a
table with no empty cells. `MN_GETHMENU` against `GetSubMenu(GetMenu(frame), i)` names the item
with no reference to geometry at all. Generalise past menus: whenever a sweep's row has an
identity and a measurement, ask whether the identity was derived from the measurement — a wrong
attribution reads as a finding where a missing row reads as a gap.

The standing cautions, summarised — their count is `tools/caution_numbers.py`'s and is not
retyped here ([#159](https://github.com/aseeber/PyFiji/issues/159)). A line can be redundant
in the original and still worth transcribing, and mutation testing is how you find out which
— and #92 adds the sharper form: a line can be redundant because the **host language**
already does it, which makes the survivor evidence about numpy rather than about the
transcription. A reference asset nobody diffs against is not evidence.
Reference pixels can contain artefacts of the capture (909 of the toolbar file's are
unpainted background, not ij1) as well as one install's configuration. A reference
only constrains what it actually captures: a glyph's ink extent depends on the
sub-pixel phase of its pen, so it is evidence *in place* and not in general. A
platform reference is only as good as the request it reproduces — its Windows half is
real, its AWT half is a transcription, so it has to keep being checked against
numbers measured some other way. And a pinned platform value may have a
**configurable** source, which makes it evidence about *one* machine in a way even a
platform reference usually is not. Three now, from three layers, and the third is not
about the machine at all: a Qt window's frame margin depends on the **window it is read
from** — a dialog parented to the main window reports a 31 px title bar and a parentless
one reports 30 — so a platform metric can be measured correctly off the wrong specimen
([#42](https://github.com/aseeber/PyFiji/issues/42)). `COLOR_HIGHLIGHT`
follows the user's accent colour, so `fiji_menubar.HIGHLIGHT` is pinned knowing a
re-measure on a themed desktop will legitimately contradict it (see
[ADR 0006](docs/adr/0006-classic-menu-appearance.md)); and the accelerator key names in
`fiji_menubar.ACCEL_KEY_TEXT` come from `Toolkit.getProperty("AWT.closeBracket", ...)`,
so they are `sun.awt.resources.awt` strings and a localised JVM would contradict every
one of them. Neither is a measurement that can be re-run for confirmation, and each has
to say so at the point it is written down.

**One hundred and thirty-fourth: a value measured twice can still be measured once, if both
specimens were the same kind of thing ([#26](https://github.com/aseeber/PyFiji/issues/26)).** `POPUP_WIDTH_PAD` stood at 36 through four tickets on
two measurements — Fiji's own popup and an owner-draw probe — and both popups happened to
contain a **separator**, which is the thing the pad turns out to depend on. The sample was
one kind of specimen measured twice rather than two kinds measured once, and nothing about
the numbers showed it. Two habits follow. When pinning a value, ask what it might depend on
and make the specimens differ in *that*, one thing at a time, which is what
`tools/menupopup.py --width-probe` does. And **never let a test re-derive a constant from
itself**: `popup_width([185]) == 221` read like a confirmation at a second request and was
arithmetic, and its 185 was not even a measurement — it was a request ADR 0006 *computed*
for a popup that cannot show accelerators, quoted back later as though it had been
observed. A number's provenance has to travel with it, because in a table of measurements
one computed row is invisible.

**One hundred and thirty-fifth: nothing executes a comment, so a plausible API name in one is never
checked ([#27](https://github.com/aseeber/PyFiji/issues/27)).** `Ij1MenuStyle` explained a real Qt behaviour by naming a
`SH_Menu_CollapseSeparators` style hint that does not exist; the test suite repeated it, an issue
was written on it, and the wrong mechanism survived two tickets because every claim *around* it was
true and tested. The behaviour is `QMenu::separatorsCollapsible`, a widget property, which a style
could never have reached — so the plan the wrong name implied would have failed outright.
The habit is cheap: when a comment names a symbol from someone else's API, ask the runtime
whether it is there (`hasattr(QStyle.StyleHint, ...)` took one line and is now an
assertion), and prefer citing the source that *implements* a behaviour over the knob that
looks like it should control it. Its sibling is the same fact about assets: the evidence
that settled #27 was already committed, captured by #25 for a different question — so
before reaching for a new measurement, look at what the tree already holds. **That sibling
now has a second instance and is the stronger of the two ([#22](https://github.com/aseeber/PyFiji/issues/22)).** The check-mark glyph was
carried for two tickets as the one thing "not measured", and all 21 of its pixels were in
the popup capture ADR 0006 was written from — the same file whose separator etch, emboss
and check *gutter* were all read off and asserted. One row of it was simply never looked
at. So the habit is not only "look before measuring" but **look at the asset you already
cite, in full**: a reference gets mined for the question that motivated it and then filed,
and what it answers next is not indexed anywhere.

**And a comment can be right and still not run, which is worse ([#28](https://github.com/aseeber/PyFiji/issues/28)).** `Opener.java:30-34`
declares twenty file-type constants and a parallel `types` array of **nineteen** names, with
`// don't forget to also update 'types'` on the same line. Somebody forgot. `"avi"` is
missing, so every name from `AVI` upward is off by one — `getFileFormat` reports an `.avi` as
`"ojj"` and a `.csv` as `"raw"` — and `types[RAW]` throws
`ArrayIndexOutOfBoundsException` outright, in public API a macro can call. This ticket's own
reference script printed `raw` for a table before the constants were counted. Two habits.
**Read the numeric constant, never the name derived from it**, whenever a source keeps an
enumeration in two places. And treat a *maintenance* comment as a live signal rather than
documentation: "don't forget to also update X" is written by someone who expects X to fall
behind, and checking whether it has costs one `len()`.

**And a fixture that cannot separate two candidate rules will pass under the wrong one
([#29](https://github.com/aseeber/PyFiji/issues/29)).** An opened 16-bit stack's display range is slice 1's extent
(`Opener.openTiffStack`, `Opener.java:905-911`). `FileOpener.openStack` has a *different*
rule for a contiguous stack — slice 1's extent, falling back to the **whole stack's** when
slice 1 is uniform (`FileOpener.java:301-303`) — and reading that method is how the wrong
one got transcribed. The milestone fixture agrees with both, because its plane 1 happens to
hold the global minimum *and* the global maximum, so a wrong transcription reproduced the
team's own file byte-for-byte. Three 64×64 specimens separated them in one Fiji run: one
whose second plane is brighter refutes the whole-stack rule, and one whose **first plane is
uniform** refutes the fallback — it opens at `7..7`, so the branch demonstrably never runs.
Two habits. **Before trusting a rule read from source, ask what specimen would fail if the
rule were the other plausible one**, and build that specimen — it is usually a few lines and
one more row in the reference. And when two methods in the same class implement the same
concept differently, the question is not which is right but **which one this input reaches**;
here it is decided by TIFF layout, one `FileInfo` per page versus one with `nImages>1`, which
nothing in the pixel data hints at. This is the measured sibling of #26's caution: there the
two specimens were the same kind of thing, here the one specimen could not distinguish the
two hypotheses.

**And a reference that records a value *after* a transformation cannot test the
transformation ([#29](https://github.com/aseeber/PyFiji/issues/29)).** Fiji's reference stores the display range each conversion actually
scaled by — which is the range **after** `ShortProcessor.setMinAndMax`'s `Math.round`. Pinning
a test to that column and comparing pixels asserts the arithmetic beautifully and asks PyFiji
to round *nothing*: a mutation deleting the rounding survived a suite that compared 23 plane
digests against Fiji. The fix is to drive the *input* the user gives (10.4..200.6) and compare
against the reference's bytes, not to feed the reference's own numbers back in. So when a
reference column is derived, note which side of the derivation it sits on, and keep at least
one test that starts upstream of it.

**And a ticket carries the assumptions of the session that wrote it ([#18](https://github.com/aseeber/PyFiji/issues/18), [#22](https://github.com/aseeber/PyFiji/issues/22), [#27](https://github.com/aseeber/PyFiji/issues/27)).** All
three of these tickets stated their own mechanism, and each was wrong in a way that no
amount of care *inside* the plan would have caught. #27 named a `SH_Menu_CollapseSeparators` style
hint that does not exist, so its written plan would have failed outright. #22 offered three
options — extract the pattern from `awt.dll`, redraw it by hand from the measurement, or
accept Qt's — and every one of them presupposed the pattern had to be obtained from the
JDK, which is the premise that was false. #18 named the two surfaces its divergence
was live on, and both were wrong — one is drawn by Windows rather than by Java2D so the
number it cited was never the target there, and the other is right by a cancellation the
ticket had no way to know about. A ticket is a question worth trusting and a set of answers
worth checking: read its framing as evidence about what was known then, and verify the
load-bearing claim in it before building on it. Every time, one runtime check or one look at
the tree overturned the plan in minutes.

The corollary #18 adds is about *scope* rather than mechanism. A ticket that says "this
bites in exactly two places" has done arithmetic on the reach, and reach is the easiest
thing to get wrong from a reading: enumerate it from the source tree, and then check each
site by rendering it. Two of #18's three claims fell to the second step and not the first.

**[#5](https://github.com/aseeber/PyFiji/issues/5) adds a fourth shape, and it is about the
*layer* rather than the mechanism or the reach.** Its question — "without Bio-Formats, what
can and cannot be opened?" — presupposes that Bio-Formats is what opens files in Fiji. It is
the **third** of four fallbacks: `ij.io.Opener` sniffs 19 types itself and hands off in
exactly four named places, `HandleExtraFileTypes` tries 29 of Fiji's own reader plugins
next, and only then comes `loci.plugins.LociImporter` — whose call site says so in a
comment, `always check this last!`. The component named was real, and was not the one in
the path. So the framing to check is not only *is this mechanism right* and *is this reach
right* but **is this the layer that actually runs**: follow the dispatch from the entry
point the user touches, rather than from the component the ticket names.

**Ninth: measure the other library, never model it — three instances now, and each wore a
different disguise.** ij1's rounding is `floor(x+0.5)` where Python's `round` is banker's,
which `menus.menu_font_size` and `image_canvas.off_screen_x2` both carry a comment about;
[#18](https://github.com/aseeber/PyFiji/issues/18) met it again inside a *test*, where
`round((box - height) / 2)` stood in for Qt's centring and invented four disagreements that
rendering the widget and reading its ink showed were not there; and
[#5](https://github.com/aseeber/PyFiji/issues/5) met it as an **axis order**, where an
ordered plane-by-plane comparison stood in for `bioio`'s layout and scored it 6/30 on a
file it reads perfectly — 6 being exactly what a Z↔C transposition yields on a 5×3 grid, so
the false finding came with corroborating arithmetic. The disguise changes; the shape does
not. Whenever a comparison needs to know what the other side *would* do, make the other
side do it and read the answer — and where the modelled thing is a *convention* rather than
a value, split the question so the convention cannot hide inside the result
(`tools/reader_survey.py` reports plane content as an order-blind multiset and plane order
separately, for exactly this reason).

**Tenth: a feature disabled by commenting it out leaves every other trace intact
([#2](https://github.com/aseeber/PyFiji/issues/2)).** `Edit ▸ Options ▸ Conversions`'
two flags are not persisted in 1.54p, and nothing about the code's surface says so: the
`CALIBRATE_CONVERSIONS=1<<14` bit is still defined (`Prefs.java:62`), the public field is
still declared (`:197`), `ImageConverter.setDoScaling` is still public and still called
from the macro layer, and the dialog still offers both. What is gone is only the *load* and
the *save* — `Prefs.java:600` and `:633` for one, `ImageConverter.java:14` for the other,
all three commented out rather than deleted, with a hard-coded `true` on the next line. A
reading that goes name → field → setter concludes "this is a preference" with four pieces of
corroboration and no contradiction, and `useInvertingLut` beside it loads at `:567` and
saves at `:609` normally, so "options here don't persist" is not available as a shortcut
either. **The check that settles it is grep for the key across the whole tree and count
*live* sites**: a preference must be read somewhere at startup and written somewhere on
save, and if either end appears only inside a comment then it is a session variable wearing
a preference's name. Sibling to the ninth in spirit — don't model the other library — and
the exact inverse of #27's lesson: there, a comment named an API that never existed; here,
real code was moved *into* a comment and left the API around it looking healthy.

**And commenting out is only one of the ways, so run the check rather than pattern-matching
on comments ([#6](https://github.com/aseeber/PyFiji/issues/6)).** Two more turned up while
settling the data model, and neither has a commented-out line anywhere. `Prefs.autoContrast`
is declared at `Prefs.java:154` with **no bit constant, no key, and no load or save at all** —
yet it is read and written by `Edit ▸ Options ▸ Appearance`
(`AppearanceOptions.java:36,120`) and settable from macros (`Functions.java:4767`), so it has
*four* corroborating traces. The "16-bit range" choice in the same dialog is worse: it routes
through `ContrastAdjuster.set16bitRange` (`:1005-1013`) into a private static on `ImagePlus`
(`:98`), touching `Prefs` nowhere. Five instances now, failing the check four different ways —
load commented, both ends commented, never written, never plumbed — which is why the durable
form is **count live load and save sites**, not "look for a comment". Both of these move the
display range, so both change what a 16→8-bit conversion exports; the count of *persisted*
preferences known to reach milestone 1's pixels stays at one, `useInvertingLut`. And a dead
preference is the same shape: `Prefs.subpixelResolution` still exists and "has no effect any
more" since 1.52t (`Roi.java:44-45`). `pyfiji.ij1.prefs` encodes the rule as a type — a
`Key`'s `persisted` is *computed* from a live load and a live save both existing, so a key
cannot assert it.

**Eleventh: a mechanism that coordinates plural things is invisible while PyFiji has one
of them ([#32](https://github.com/aseeber/PyFiji/issues/32)).** Three of ij1's mechanisms
were transcribed correctly-looking and wrongly while there was a single thread, because with
one thread each **collapses to its degenerate case and nothing distinguishes them**:
`ImagePlus.lock` is a reentrant counter owned by a thread (`ImagePlus.java:62-64, 186-249`)
and became a bare boolean; `WindowManager`'s `tempImageTable` is keyed by thread (`:81-97`)
and became a single slot; and `IJ.showStatus`'s protection remembers *which* thread claimed
the bar (`:87-88, 452-462`) and was not noticed at all. None of the three is wrong in a way a
review of the transcription would show — the collapsed form is a faithful rendering of what
the code does when the plural count is one — and each became wrong the moment a second thread
existed. **So before transcribing a mechanism, name the plural thing it coordinates, and check
whether PyFiji has more than one of them yet**; where it does not, write down what the
mechanism will mean when it does, because the transcription itself cannot carry that. Two
tests here asserted a lock refusal ij1 does not give, for exactly this reason: a same-thread
double lock was the only refusal a one-threaded suite could reach, so the assertion looked
like the right one. Sibling to the tenth in shape — a name with corroborating traces and no
contradiction — but the missing evidence is a *second instance* rather than a live call site.

**Twelfth: a surviving mutant sometimes means the line does nothing, not that a test is
missing ([#33](https://github.com/aseeber/PyFiji/issues/33)).** The reflex on a survivor is to
write the test that kills it. Two of nine survivors here could not be killed, because the
mutated code was inert and its comment said otherwise. A Qt event filter guarded on
`watched in (self.label, self.pbar)` and read as the thing scoping the handler to the two
widgets ij1 listens on — but `installEventFilter` had already done that, so the guard could
never be false; the *install list* was the specification and the guard was decoration. And
`undo.py` restored the calibration before the pixels with a comment claiming the order was
load-bearing; it is not, because the saved calibration's `bit_depth` always matches the type
being restored. Both were removed or reworded rather than tested. **So on a survivor, ask
first whether the mutated line can affect anything, and only then write the test** — a
redundant guard reads as a specification without being one, and the comment beside it is
where the untrue claim lives.

The corollary is about tests that pass for the wrong reason, which is the same failure seen
from the other end and which only the mutation exposes. A test here pressed Fiji's search
field and asserted undo survived, reading as a check that the handler is scoped; it passed
because the filter was never installed there at all. Another asserted every image id is
negative and passed under a mutation that gives the process's **first** image id `0` — the
exact value `Undo` uses for an empty slot — because by the time the test runs, a suite has
already walked the shared counter far from its starting point. **A global counter's initial
value cannot be observed from inside a suite that has already used it**, so pin it with the
counter reset, separately from any test of its behaviour thereafter.

[#31](https://github.com/aseeber/PyFiji/issues/31) adds a **third** instance and two ways the
run itself can lie. The instance: `TiffHeader.white_is_zero` was set from a TIFF's photometric
and read by nothing, so inverting its comparison changed no behaviour — dead field rather than
missing test, and the fix was to *use* it (`FileOpener.createColorModel` makes it the fallback
palette's argument). But two of that pass's nine survivors were artifacts of the harness and
not of the code. **A mutant can hang instead of failing**: switching off a tokenizer's comment
branch left a scan that returned an empty token without advancing, so the suite spun rather
than failed and stalled the whole run — a caught mutation that looks exactly like a slow one,
which is why the runner needs a per-mutation timeout. And **a mutation can be a no-op you
wrote yourself**: one meant to *repair* an ij1 defect copied the array and then went on reading
the copy it was mutating, reproducing the defect it claimed to remove, so it "survived" without
ever changing behaviour. **Before believing a survivor, check that the mutation changes what
you think it changes** — the cheapest version is to look at whether the mutated expression is
even the one the code reads.

One more shape, from the same pass: **a test can pass on somebody else's exception.** A guard
raising `ValueError("…the stack has 6")` was asserted with `"6" in str(e)`, and with the guard
deleted numpy's own reshape error — *"cannot reshape array of size 96"* — satisfies it. When a
guard's whole value is its message, assert the message.

[#15](https://github.com/aseeber/PyFiji/issues/15) adds a **fourth** instance of the dead-line
shape and two more ways to be misled. The instance: `command_finder.menu_paths` looked up
`menus.SUBMENU_ITEMS` by the stripped label where the table's keys keep their trailing `>`
(`Type>`), so **the whole branch matched nothing** — and it read as working because a second
block special-cased `TYPE_ITEMS` and supplied the nine paths anyone would check. A mutation on
the dead branch survived; the fix was to repair the key and delete the special case. Note what
made it invisible: the ten commands that reach the function cannot exercise that branch at all,
so the test had to assert the function's own contract rather than the callers' view of it.

The two ways to be misled are both about the *survivor list* rather than the code. **A survivor
can be a redundant line whose comment claims the mechanism**: a `restype = wt.HANDLE` on
`GetCurrentProcess` was credited with fixing a truncated pseudo-handle, and removing it changed
nothing, because the callee's `argtypes` already does the conversion. Deleted, with the comment
moved to the line that works — a comment attached to an inert line is worse than no comment,
which is this caution's own point turned on itself. And **a survivor can be the target list's
fault**: `Undo.reset()` looked untested until the runner was pointed at
`tests/test_undo.py`, which covers it. Before calling a survivor a gap, check that the tests
which would catch it were in the run.

Last, from the same pass: **an assertion containing `or` can be true of every implementation.**
`assert search.hasFocus() or not win.isActiveWindow()` reads as a focus check with an
allowance for headless runs; under a test runner the window is never active, so the second
clause is always true and the assertion tests nothing. A mutation that gutted the focus call
sailed through it. Rewritten against `focusWidget()`, which does not need an active window.
**An `or` added to make an assertion pass in one environment usually removes it in every
environment.**

[#38](https://github.com/aseeber/PyFiji/issues/38) adds a **fifth** instance of the redundant
line, twice over, and re-learned the hang the hard way. Two transcriptions of AWT calls turned
out to be no-ops on Qt: `bar.setFocusPolicy(Qt.NoFocus)`, because `QScrollBar` already defaults
to `NoFocus` where AWT defaults the other way, and a `setEnabled` override forwarding to the
bar, because Qt propagates a parent's disabled state to its children. **The second had a test
comment asserting the opposite in prose** — *"`setEnabled` on a Qt parent does not propagate"* —
which the mutation contradicted; the override is gone and the assertion now pins Qt's
propagation. The `setFocusPolicy` calls stay, because the state they pin is one a future Qt
style could change, but the test was rewritten to assert **Qt's default** rather than the call's
effect, and its name says the survivor is expected. The rule generalises: *when a survivor is a
no-op, decide whether the line pins something or merely restates it, and move the assertion to
whichever is actually load-bearing.*

Two more, both already written above and both hit anyway. The **hang** recurred — two mutants
removed the only condition that ends an animation loop, and an unbounded harness spun for
twenty-five minutes looking exactly like a slow test. The timeout this section already
prescribes went in, but the better fix is upstream: **the tests that can reach an unbounded loop
now cut it off after N iterations**, so the same mutants fail on a recorded slice list instead of
hanging, and the diagnosis is in the assertion rather than in a stopwatch. And one survivor was
the **sixteenth** caution again: `pageStep` set from `blockIncrement` is indistinguishable from a
literal `1` on a 17-slice stack, because `17//10` is 1. A 100-slice case costs one line and kills
it.

[#40](https://github.com/aseeber/PyFiji/issues/40) adds a **new way a mutation can lie about
itself, and a sixth instance of the sixteenth**. The new one: **a mutation can be shadowed by a
guard standing in front of the line it targets.** `peer_row_height` raises on an unswept font
size and then indexes a table; a mutation replacing the index with an interpolating `.get`
survived, because the raise above it fires first and the mutated expression is never evaluated.
It reads exactly like a missing test. Three more survived for the neighbouring reason — the
mutated *input* never reaches the term: `isMatch`'s bracket-literal check, its
not-preceded-by-`=` check and its `i > 1` bound all sit behind a word-boundary test that already
rejected every case in the suite, so `title=[sort b]` proves nothing about brackets and
`mode=sort` nothing about `=`. The discriminating inputs need a space *inside* the construct —
`title=[a sort b]`, `mode= sort`, `= sort`. **So extend "check the mutation changes what you
think it changes" upward as well as sideways: look at what runs before the mutated line, not
only at whether anything reads its result.**

The sixteenth's sixth instance is the whole reason this ticket was worth its size. A **second
dialog killed four coincidences at once** that the first could not touch: which cell sets a
column's width (widest, not last), that `columns -= 2` is one method's and not the layout's,
that `FlowLayout`'s `LEFT` and `CENTER` agree at a panel's preferred width, and that the peer
row height depends on the component's font. All four were latent in a transcription that
reproduced its one measured dialog perfectly. **When a rule has one specimen, the cheapest way
to find out what you got wrong is a second specimen — not a second look.**

Two survivors were real gaps of a shape worth naming too: **a line can be a no-op because every
reachable caller has its term at zero.** `c.insets.left = 0` on a string field and `getInsets`
forcing the right inset to 0 are both faithful transcriptions that no built dialog can
distinguish, because every string row's left inset and every custom row's right inset are
already 0. Kept, with the assertion moved onto the *rule* — `insets(1,2,3,4,custom=(9,8,7))`
directly — rather than onto a dialog that cannot show it. Same resolution as #38's
`setFocusPolicy`, arrived at from the other direction.

**Thirteenth: a value in a config file can be an artifact of the writer rather than a
choice ([#30](https://github.com/aseeber/PyFiji/issues/30)).** The team's
`prefs.options=549601296` differs from ij1's default in four of 31 bits, which reads as four
settings somebody changed. Not one of them is: `Prefs.loadOptions` reads none of the four, so
`549457938 - (1<<1) - (1<<12) + (1<<14) + (1<<17)` is exactly `549601296` and the number is a
**fixed point of ij1's own save**. One of the four is actively dangerous — the file has
`ANTIALIASED_TOOLS` clear while the running Fiji reports `Prefs.antialiasedTools: true`, so a
reader reproducing the file would switch off the toolbar antialiasing
[#16](https://github.com/aseeber/PyFiji/issues/16) and
[#17](https://github.com/aseeber/PyFiji/issues/17) spent two tickets matching. **So before
treating a stored value as a setting, check the program still reads it, and prefer the value
the running program reports to the value on disk.** The two disagree exactly where a load line
has been commented out, which is where a file-reading transcription is most confident. Sibling
to the tenth: there a *name* had corroborating traces and no persistence, here a *persisted
value* has no reader.

Two corollaries. A **default** can itself be a preference — `.threshold.dark`'s is
`Prefs.blackBackground` (`ThresholdAdjuster.java:211`) — so "is this at its default?" is not
always answerable from one line. And **a file can be lossy in the writer's direction too**:
ij1's `savePreferences` builds a fresh `Properties` and only `savePluginPrefs` copies
anything back wholesale, so an undotted key no named saver owns is dropped on the next save
while all 144 dot-prefixed keys survive whether or not their plugin is loaded.

**Fourteenth: what is installed is not what ships, and a dependency's cost is measured
against the manifest ([#31](https://github.com/aseeber/PyFiji/issues/31)).** Two documents
recorded Pillow as *"already a baseline dependency"* and priced it at **0 MB**, on the
strength of its being importable in the repo's `.venv`. At the time it was a `tools` extra
imported nowhere in `src/`, so the real figure was **15.1 MB** — ten times the 1.5 MB of the
package it was being weighed against, which inverted the comparison it was there to inform.

> **Pillow is a baseline dependency as of [#57](https://github.com/aseeber/PyFiji/issues/57),
> and that does not weaken this caution — it is the caution being *applied*.** The figure was
> re-measured (15,393,549 bytes) rather than re-quoted, the named alternative was installed
> into a scratch tree and run rather than read about (`simplejpeg` 1.9.0, 0.83 MiB, exact on
> all eleven JPEG rows), and the reason to pay it is that the sixteen rows ij1 hands to the
> JDK need *something* where PGM needed nothing and TIFF had a better 1.5 MB answer. ADR 0012
> has the weighing. What the caution forbids is pricing a dependency at 0 MB because it is
> importable; what it permits is paying a measured price for a measured gain. #28 had
already met the mirror image and not generalised it: `imageio` is named in #5's table and is
**not** installed here, so those rows describe some other environment.

**So when weighing a dependency, read `pyproject.toml` and grep `src/` — never
`site-packages`.** A development environment accumulates whatever any tool, test or
measurement script ever needed, and every one of those is free to import at the moment you
check. The two errors are the same error: an environment is evidence about what a machine
has, and a manifest is evidence about what a user gets. Sibling to the thirteenth in shape —
there a stored value had no reader, here an installed package had no importer — and the same
fix applies, which is to ask what *reads* the thing rather than what holds it.

**Fifteenth: a widget that does nothing can be finished
([#15](https://github.com/aseeber/PyFiji/issues/15)).** Fiji's task monitor was drawn as an
empty 20×20 progress bar and marked chrome-only, waiting for the long-operation machinery to
exist. It existed by [#32](https://github.com/aseeber/PyFiji/issues/32) — and measuring found
the widget wants nothing from it: through 6.1 s of a real ij1 stack filter, Fiji's monitor held
`value=0` and `indeterminate=false` while ij1's own bar ran 0→1, because it tracks SciJava
`Task`s and a legacy command never creates one. So the honest implementation is *no
implementation*, and wiring it to `executer.do_command` would have made PyFiji **differ** from
the target on the one operation both can do.

**Before building the behaviour a widget's name implies, measure whether the target has it.**
Two habits follow. Distinguish *unbuilt* from *inert* in the docstring, because they look
identical on screen and only one is a gap — a reader who cannot tell will eventually "finish"
the inert one. And **pin inertness with a test that has a control**: `value == 0` after a
command proves nothing unless the same test shows the command ran, which is the same
control-or-nothing rule the measurement itself needed (`docs/agents/measuring.md`). Sibling to
the eleventh — there a mechanism was invisible because PyFiji had only one of the things it
coordinates; here a mechanism is invisible because the *target* never triggers it.

**Sixteenth: a fixture can be blind to the rule you are asserting
([#35](https://github.com/aseeber/PyFiji/issues/35)).** `ZProjector` writes
`(short)(value+0.5f)` — round half **up** — and the milestone's own stack cannot tell that from
round half to **even**. The mean of **17** integers has a fractional part that is a multiple of
1/17, so it lands on 8/17 or 9/17 and never on 0.5; float32 against float64 is invisible for
the same reason. `np.round` therefore reproduces all 12,312,324 pixels of the 17-slice average
exactly, and moves **3,078,775** of a two-slice one. A suite asserting only the real workflow
would have shipped the wrong rounding rule with a green tick.

So **before asserting a rule against a fixture, work out what the fixture can discriminate**,
and where it cannot, add the case that can — here two extra projections over an even slice
count, which cost one line each. The tell is arithmetic, not intuition: ask which inputs would
make the two candidate rules disagree, then check whether the data contains any. This is the
data-side sibling of the control-or-nothing rule: there the *measurement* was null, here the
*fixture* is degenerate, and both read as a passing test. The corollary is that a measured
licence is not a general one — float64 is safe on these slice counts and the reference says so
in those words, rather than concluding that the precision never matters.

**Nineteenth: a difference two coincident colours hide is still a difference
([#36](https://github.com/aseeber/PyFiji/issues/36)).** The play-pause icon on a stack
window returns 12×14 from `getPreferredSize` and fills exactly that white, but
`BorderLayout.WEST` stretches its Canvas to **12×17** and the peer clears the whole box
to the component's *background* before `paint` runs. Three rows are therefore background
and not fill — invisible here only because the window background is also white, and
visible the moment `Prefs.blackCanvas` is set, which this team does not set. A widget
reference painted at the preferred size would have been committed as "the icon" while
being three rows short of the screen, and every test would have agreed with it.

So **measure a widget at the size the layout gives it, not the size it asks for**, and
when two values coincide, say which is which rather than letting the coincidence stand in
for a rule: this reference commits both PNGs and asserts the 12×17 is the 12×14 *plus
three rows of the recorded background*. Sibling to the sixteenth — there a fixture could
not discriminate between two rules, here the *display* cannot — and the same tell applies:
ask what input would separate the two, and if the answer is a preference nobody sets, that
is a finding to write down, not a reason to skip it.

**Twentieth: a rule measured on one surface, written down about all of them
([#38](https://github.com/aseeber/PyFiji/issues/38)).** `ui/painter.py` carried a
comment saying ij1 *"never replaces"* Java2D's default `BasicStroke` at
`gui.scale 1.0`, citing `Toolbar.setStrokeWidth`, which really does only call
`setStroke` when the scale exceeds 1. The citation was sound and the sentence was
false: `ScrollbarWithLabel.Icon` builds `new BasicStroke(2*SCALE)` in a field
initialiser and sets it before every animating repaint, at every scale. So the
adapter had no way to express a 2-wide stroke, and the icon's pause bars came out
48 pixels wrong out of 168 — two solid columns where Fiji has one solid and two
half-covered, and a row short at each end.

**So scope a measured claim to the surface it was measured on.** *"The toolbar never
replaces the stroke"* is worth as much as the version that overreaches and cannot be
falsified by the next widget. The tell is a quantifier that outruns the citation —
`never`, `every`, `the chrome` — attached to a line number from one file. This one
also cost a second mistake in the same hour: reaching for `fill_polygon` to draw a
`Graphics2D.fill(GeneralPath)`, because the names are near-synonyms and the protocol
had only the one. Qt's `drawPolygon` uses the pen as well as the brush, so it fills
*and* outlines, and an exact 24-of-24 solid-pixel match became 28. Both errors are
one shape: **a primitive believed general because only one caller had ever needed
it.** Sibling to the twelfth — there a value stood in for a name — and the fix is
the same, which is to make the distinction a thing the code can say rather than a
thing the comment claims.

**Twenty-first: when a measurement is a *difference*, both terms need provenance
([#37](https://github.com/aseeber/PyFiji/issues/37)).** The AWT peers' preferred sizes
are what `GenericDialog`'s layout is fed, and the rule looked like `advance + 14` — five
strings exact at 12 px, then a sweep over 10–16 px to check it was a rule and not a
value. At **10 px** three of four strings came back at `advance + 13` and two different
advances produced the same peer width, which reads as the pad being size-dependent or
quantised. It is neither. The peer measures with **GDI**, and the number being
subtracted was Java2D's `FontMetrics.stringWidth`, which disagrees with GDI by one pixel
at exactly that size — a divergence
[`docs/agents/measuring.md`](docs/agents/measuring.md) already recorded, for that size,
in a table about something else. Against GDI's advances the pad is 14 at every size.

The ninth caution says measure the other library, never model it. This is the same rule
one level out: the modelled thing was not in the subject but in the **baseline**, so the
comparison was sound in the half being tested and wrong in the half being trusted. A
derived quantity inherits the weakest provenance of its terms, and a pad, an offset, a
residual or a delta is always derived. **So write down where each side of a subtraction
came from, and when a difference misbehaves, suspect the reference before the
subject** — the subject is the thing under scrutiny and therefore the thing already
being checked. The tell here was benign-looking: a constant that held over five sizes and
wobbled at one end, which invites a boundary story rather than a provenance audit.

Two smaller instances from the same ticket, both of cautions already written down.
**The sixteenth gets a fourth instance, and this time it is a layout:** `col_w[col] = w`
— last cell wins — passes every assertion about the ZProjection dialog, because its
widest label *and* its widest field both happen to be **last** in their column, so "last"
and "widest" coincide. A dialog whose longest label comes first separates them in one
line. And **the twelfth gets an instance that is provable rather than argued:**
`Macro.trimKey` truncates at the first space and then at the first colon, and swapping
the two is a mutation that cannot be killed — both orders compute the prefix up to
whichever delimiter comes first, for every input. The comment beside it now says the
order carries no meaning, which is the part that would otherwise have been untrue.

**Twenty-second: a code path only the tests have ever driven is not a code path the
application has ([#39](https://github.com/aseeber/PyFiji/issues/39)).** Three live bugs
in one ticket, and all three are one shape — the **test supplied what the application was
supposed to**, so the seam looked finished from every direction anyone had looked.

- `GenericDialog.layout` needs a `measure(text)` callable, and every dialog for a whole
  ticket was built by a test that passed its own. `ZProjector` is the first *command* to
  construct one, and `Image ▸ Stacks ▸ Z Project…` raised `ValueError` from inside
  `pack()` on the first real click. Sixty-five tests said the dialog was correct.
- `Edit ▸ Undo` was registered, labelled, enabled and **silent from ADR 0010 until here**,
  because `_build_menus` wired only its submenu branch and `Undo` is the one registered
  command sitting directly under a top-level menu. The undo tests drove `executer`; the
  menu tests counted pixels; nothing joined a row to a command *through the widget*.
- `IJ.show_progress_index(0, 0)` divided by zero, because no caller had ever passed a
  zero final index. `Z Project…` does, for a one-slice range — which is a user typing
  the same number into two fields.

The habit is not "write more tests" but **drive the seam the way the application will,
once, and let the convenient shape be the second test rather than the only one**. Each
of these needed a single test written from the outside: a command that builds its own
dialog, a menu row triggered through the `QAction`, a range whose two ends are equal.
The two sweeps that now exist —
`test_every_registered_command_is_reachable_from_the_menu_that_lists_it` and
`test_a_command_built_dialog_finds_a_measurer_without_being_given_one` — are deliberately
sweeps rather than cases, because all three failures were *structural*: one branch of one
loop, one argument nobody defaulted. A case fixes the instance and a sweep notices the
next branch someone adds.

Sibling to the fifteenth, which is about a widget being inert rather than unbuilt: there
the gap is invisible because the *target* never triggers it, here because the *harness*
always supplies it. The shared tell is a component whose every exercise comes from the
same direction — and a test suite is a direction.

**The sixteenth caution gets a fifth instance, from the same ticket
([#39](https://github.com/aseeber/PyFiji/issues/39)).** `StandardDeviation` widens each
value to a **double** before squaring, and the team's own 17 slices cannot tell that from
squaring in float32: their maximum is 2966, so `v*v` is at most 8.8e6 and every square is
exactly representable below 2²⁴. All eight byte-for-byte cases pass either way. Three
near-identical values around 61,000 separate them at once — `v*v` is 3.7e9 there, the
sum-of-squares form's cancellation turns float32's ~430 absolute error into an answer
wrong by a factor of nine on one ray and **zero** on the other three, because the variance
comes out negative and takes ij1's own guard. Same tell as the first four instances: ask
which inputs would make the two candidate rules disagree, then check whether the fixture
contains any.

**The sixteenth caution gets a sixth and seventh instance, and the seventh is a new
shape of it ([#41](https://github.com/aseeber/PyFiji/issues/41)).** The sixth is the
familiar form: `FolderOpener`'s import reaches seventeen slices two different ways, and
the *stack* is identical either way — same count, size, depth, display range, title and
labels. Only the **Log** differs, because one route skips an oddly-sized file and the
other never offers it. A transcription that filtered harder would have passed nine
columns of ten. Same habit as the first five: ask which inputs make the two candidate
rules disagree, then check whether the reference records the column that shows it.

The seventh is about a rule whose *specimens all came from one direction*. `getFilteredList`
was read as "plain substring, **or** the parenthesised regex", and it is neither: the regex
arm is an extra test rather than an alternative, so a name the regex rejects still gets a
substring test against the paren-stripped filter. Every case anyone would think to try —
a plain filter, a regex that matches — agrees with the wrong reading. The case that
separates them is a regex that matches **nothing**, which then keeps eighteen names
anyway. So the tell is not "one specimen" but *"every specimen I chose is one where the
two readings agree"*, and the fix is to look for the input that makes a rule's arms
disagree rather than for another input of the same kind.

**And a name shared by three classes is not a shared class
([#41](https://github.com/aseeber/PyFiji/issues/41)).** `image_converter`, `opener` and
`pgm_reader` each defined an independent `NotTranscribed(NotImplementedError)`, one of them
explicitly "named after" another — and `Executer.run` catches `image_converter`'s *by
identity* to report a PyFiji shortfall in words instead of as an ij1 exception report. So
two of the three silently missed that treatment. It cost nothing for four tickets because
nothing reachable from a command raised them; `Image Sequence...` raises both, and the
defect appeared the moment a decision made a reader's refusal travel up through a running
command. The habit: when a comment says a class is *named after* another that a `catch`
selects on, the comment is describing an inheritance that ought to exist. Sibling of the
hundred-and-thirty-fifth caution — nothing executes a comment — with the twist that here the
comment was accurate about intent and wrong about mechanism.

**And the mutation *harness* can be the thing that is wrong ([#41](https://github.com/aseeber/PyFiji/issues/41)).** Two rounds over the
same 34 mutations both scored 27/34 and disagreed about **six** of them — which is the tell,
because adding tests between rounds can only turn survivors into kills, never the reverse.
The harness was running a five-file subset with `-x`, and both halves of that were deciding
outcomes: `-x` stops at the first failure, so which *file* fails first matters and the
witness for a mutation in one module may sit behind an unrelated failure in another; and a
subset scores a mutation as surviving whenever its only witness lives outside the subset.
The fix is unglamorous — whole suite, no `-x` — and it costs 45 s a mutation instead of 10.
Two habits follow. **Run the same mutation set twice before believing either number**, since
a disagreement is free evidence about the harness. And **when tests share process-global
state** — `IJ.logs`, macro options, preferences, a module-level static a dialog writes — a
subset is not a smaller version of the suite, it is a different fixture.

**And killing a mutation harness leaves the mutation in the tree — repair *all* of them,
not the one the failure points at ([#41](https://github.com/aseeber/PyFiji/issues/41)).** An external kill does not run the `finally` that
restores the file, so the next test failure looks like a genuine defect in code that was
correct ten minutes ago. It happened twice in one session. First `directory` had lost its
trailing separator and a brand-new test failed, which read exactly like a bug in the test.
Then — having "learned" the lesson — only that line was repaired, and a second live mutation
from the same kill sat in the tree for several suite runs: `nFiles == 0` as `nFiles < 0`,
invisible because it is a genuinely dead line, until the next mutation pass reported its own
anchor missing. So the habit is not "diff the file the failure points at" but **assert every
mutation's original text at once**, mechanically, before believing anything.

Its own postscript: the first version of that checker was wrong too. It also tested that the
*replacement* text was absent, which sounds like belt and braces and is worse than useless —
in two of these mutations the replacement is a **substring** of the original (`is_regex =
True`, `return parent`), so it always appears in a clean file. A verifier that cries wolf on
correct code is one you stop trusting exactly when you need it.

**Two more ways a mutation can be a no-op, both from #41's triage.** #40 added the first
— a mutation shadowed by a guard standing in front of the line it targets. These are:

- **A mutation can leave a second copy of the rule behind.** Replacing
  `compareToIgnoreCase`'s `upper()` stage left its `lower()` stage still folding case, so
  a "case-sensitive rank" mutation still sorted case-insensitively. When a rule is a
  two-stage fold, one stage is not the rule.
- **A mutation can be unreachable code.** Adding a `count > nFiles` break beside the
  existing `count >= nFiles` one could never fail, because the original always fires
  first. Check that the mutated line is on a path the original does not already close.

And the reverse failure, twice: **a mutation can survive because the input chosen to catch
it is one where the two rules agree.** `replaceAll(regex,"").length()!=length()` differs
from a `search` only for a pattern that can *only* match the empty string — and `x*`
against `xabcx.tif` deletes real characters, so it does not qualify; `q*` against names
with no `q` does. Likewise a `<=15` bound needs a specimen of exactly fifteen. The habit is
the sixteenth caution's, applied to the mutation rather than to the rule: name the input
that makes the two versions disagree *before* running it, and if none exists the mutation
is not testing what its label says.

**And the check that would have caught that is not the one you reach for
([#85](https://github.com/aseeber/PyFiji/issues/85)): a factor-sensitivity check is not a
discrimination check.** `Find Maxima`'s reference sweeps seven inputs across seven specimens,
and a test asserts that **every** one of them moves ij1's recorded answer somewhere in the
sweep. It passed, for all seven — while **23 of 42 mutations of the transcription survived**,
and after four specimen defects were found and fixed, **22 still did**.
The two questions look alike and are barely related: *"varying this input changes the
output"* says only that the sweep is not constant, where *"this line is load-bearing on
these pixels"* is what a reference has to buy. All four causes were in the **specimens**
rather than the code, and none was visible from the factor check: `sortingError`'s retry loop
was never entered once in 1024 rows, because reaching it needs two separate maxima tying in
one sort bucket with the lower one at the higher pixel offset *and* a saddle inside the
tolerance; the threshold never landed on a value the image actually held, so `<` and `<=`
were indistinguishable; a float EDM quantised to a lattice left `trueEdmHeight` with nothing
to interpolate; and no specimen's range came near a swept tolerance, so a `<=` bound had
nothing to sit on. So the order is: build the reference, assert it, **then mutate — and read
a surviving mutant as a claim about the specimens first and about the code second.**

Its own postscript, and it is the part that generalises: **fixing the four defects killed one
more mutant, not fourteen.** Three of the survivors turned out to be lines that cannot change
an observable at all (a performance guard, a mask spelling reachable only where it is ignored,
a clip on a region the scan never enters), two more become observable only when an absence is
built, and **seventeen are specimen gaps still open** — each named, with the input it wants,
in `docs/wayfinder/find-maxima.md`. A mutation pass is not a gate that goes green; on a
method this size it is a *list of what the reference does not yet discriminate*, and writing
that list down beats reporting a number.

**And the "become observable when an absence is built" category is only honest if the absence
is named ([#107](https://github.com/aseeber/PyFiji/issues/107)).** Two of #85's survivors were filed that way, both naming the watershed;
#107 built it and killed both. That is the category earning its keep — but it is also the
category most available for hiding an untested line behind a plausible sentence, so the rule
is the narrow one: **an inert mutant is tolerable only when the reason it is inert names
something that will change.** Without a named successor it is not a deferred assertion, it is
an untested line wearing a justification. `docs/adr/0014-evidence-tiers.md` carries the same
rule for a *reference cell* that is measured and not asserted, and the four conditions it has
to meet.

**One survivor was left alive on purpose, because the line is genuinely dead.**
`FolderOpener` sets `nFiles = list.length` twice — at `:197-198` under `nFiles==0` and
again at `:227-228` under `nFiles<1` — with nothing between them reading it. Breaking the
first changes no behaviour because the second repairs it. Reproduced with the redundancy
named rather than collapsed, which is the resolution #40 reached for its own two no-op
lines: assert the *rule* the pair enforces, not the line.

**And a guard can be shadowed by the assignment that runs before it
([#41](https://github.com/aseeber/PyFiji/issues/41)).** `FolderOpener`'s `Type:` choice
looked like it was marked by `if (bitDepth!=0) stack.setBitDepth(bitDepth)` — and that
condition is true for *every* import, because a loop 70 lines earlier has already set
`bitDepth` from the first file that opened. The line always runs and therefore
distinguishes nothing; the state the choice actually produces is a later
`bitDepth2!=bitDepth`. Found by the first live run of the method, not by reading it, which
is the twenty-second caution paying out again: a guard written from source and never
driven is a guard nobody has watched fire.

**The sixteenth caution gets an eighth instance, and this time the degenerate fixture is
a *measurement* ([#42](https://github.com/aseeber/PyFiji/issues/42)).** `GUI.center`
divides the free height by **4**, and the one dialog position #36 had recorded —
`1149,301` — is reproduced exactly by `/4`, by a fixed 301 px bias, by `(H-h)/4.6` and by
a clamp against an unrecorded rectangle. All four candidates agree at h=187 and disagree
by hundreds of pixels elsewhere. So the previous seven instances were about *data* being
unable to discriminate; this one is about a **reference** being unable to, which is the
same failure one rung further up: an asset committed by a careful ticket, diffed against
faithfully, and still incapable of separating the rule from three impostors. The fix is
the same question asked of the reference rather than of the fixture — which inputs would
make the candidates disagree, and does the file contain any — and the answer was to sweep
40 window sizes through the real static method, which cost one script and no new
apparatus because `GUI.center` never shows the window it moves.

**Twenty-eighth: a term of a transcribed formula can have no specimen on the machine you
measure on ([#42](https://github.com/aseeber/PyFiji/issues/42)).** `top = bounds.y +
max(0, …)`. Both monitors on this desktop sit at y=0 and the taskbar is at the bottom, so
`shrinkByInsets` never lifts the work area's origin off zero and **no measurement here can
distinguish that line from one without the `bounds.y +`**. Deleting it passes every test
that rests on evidence. The sibling term `bounds.x +` does have a specimen, because the
second monitor is at x=2560 — so the two halves of one line have completely different
standing, which is not something a reader would guess.

Three things follow. Pin the unmeasurable term against the **source read**, on a synthetic
input, and say so in the test's name — `test_the_origin_terms_are_added_on_both_axes_and_the_y_one_is_a_source_read`
is deliberately clumsy. Print it as `NO SPECIMEN` in the survey rather than omitting the
row, because a term that vanishes from a table reads as a term that was checked. And
expect the mutation score to be carried by that test alone for that one line, which is the
opposite of a survivor: the line is live, the evidence is thin, and both facts are
recorded where the next reader is.

**Twenty-ninth: an expectation computed from the subject's own later state cannot see a
mutation that changes both ([#42](https://github.com/aseeber/PyFiji/issues/42)).** `place`
must call Qt's `create()` before reading `frameGeometry()`, or it divides the *client* size
and lands the dialog a quarter of a title bar off. The obvious test — run `place`, read
`frameGeometry()`, compute what `center` should have returned from it, compare — passes
whether or not `create()` was ever called, because removing it changes the expectation and
the result together. It looks like a strong end-to-end assertion and it is a tautology.

The fix is to assert the **precondition separately** and in absolute terms: the frame is
taller than the client, therefore a native window exists. Generalise it as a habit for
writing tests, not only for reading them — whenever an expected value is derived from the
object under test rather than from a reference or a literal, ask which mutations move both
sides. Adjacent to the twelfth caution (a survivor can mean the line does nothing) and
distinct from it: here the line does something, and the test is blind by construction.

**Thirtieth: a category a measuring tool counts and then skips is unmeasured in its
output, and the absence reads as a measurement
([#47](https://github.com/aseeber/PyFiji/issues/47)).**
`tools/command_inventory.js` walks all 1065 menu leaves and does
`if (label === "-") { separators++; continue; }` — so its 183 KB TSV records a separator
**total** in the env table and not one separator *row*. Two documents then read that file
and asserted `File ▸ Open Samples` has *"no separators anywhere in this submenu"*; it has
three, one of them ij1's own unconditional `addSeparator()` at `Menus.java:115`. Nobody
misread anything. The file simply cannot express the fact, and a table with no separator
rows in it looks exactly like a menu with no separators.

Two habits follow. When a tool drops a category, **say so where the output is consumed**,
not only where the filter is written — the header of the TSV, the findings doc, the
docstring of whatever reads it back. And when a claim is an *absence* ("no separators",
"no calibration", "no accelerators"), check that the asset could have shown the presence
before believing the absence. The counter-evidence here was already committed and in
agreement: `fiji-vs-imagej1.md` had this submenu at 32 items in ij1 against 42 measured
leaves, and 32 − 30 − 1 is the separator nobody had looked for.

**Thirty-first: a digest table written from the bytes it verifies is a tautology until
something independent has agreed with it
([#48](https://github.com/aseeber/PyFiji/issues/48)).**
`docs/wayfinder/open-samples-digests.tsv` pins 36 sample files by SHA-256 because the
files themselves are 63.0 MiB against a 5.8 MiB repository. But the table was written by
the same fetch whose result it certifies, so on its own it can only ever say *the bytes I
downloaded are the bytes I downloaded* — a corrupted transfer would be recorded, not
caught, and every later run would agree with it forever.

What breaks the circle is a second copy nobody wrote for the purpose: the team's Fiji
install still holds the 36 files ij1's **own** `Cache Sample Images ` left behind the day
before, and all 36 digests match. Two independent clients, months apart, same
URLs. So the habit is to ask, of any committed digest or checksum table, *what disagreed
with this and did not?* — and if the answer is nothing, say so in the asset rather than
letting the table's precision imply a corroboration it has not got. Saying it *in the
asset* is the operative half, and it is why `open-samples-digests-env.tsv` exists with a
row literally called `WHAT AGREED WITH THIS TABLE`: prose in a findings document travels
away from the numbers, and the next reader of a TSV full of hex digits has no way to know
whether anything ever checked them. Adjacent to the
twenty-ninth (a subject that already ships a reference is independent in the way that
matters most) and to the tautological-test caution above, which is the same failure inside
a test rather than inside an asset.

**A second instance, and it needed the answer written down before anyone asked
([#58](https://github.com/aseeber/PyFiji/issues/58)).** The nine specimens now committed
at `docs/wayfinder/jdk-specimens/` carry digests written by the very probe that generated
the files, which is this caution exactly. What independently agreed is
`tools/jdk_decoders.py --check`, joining the probe's columns onto
[`command-effects.tsv`](docs/wayfinder/command-effects.tsv) — a table a **running Fiji**
wrote on a different day, from a different program, by driving the real menu rows. The
join covers the sixteen rows rather than the nine synthetic specimens, so the honest
statement is that the *method* is corroborated and the nine themselves are not, and
[ADR 0015](docs/adr/0015-evidence-for-another-implementation.md) says so rather than
letting sixteen agreements imply twenty-five.

**Thirty-second: a word that was true when it was chosen goes on being used after its
referents leave ([#58](https://github.com/aseeber/PyFiji/issues/58)).**
`executer.NeedsDecoder` named what PyFiji lacks for a menu row, and when
[#47](https://github.com/aseeber/PyFiji/issues/47) coined it 22 of its 25 entries really
were file-format decoders. [#51](https://github.com/aseeber/PyFiji/issues/51) noticed the
strain — three of seven gaps by then were not decoders — and **declined to act, on a sound
argument**: widening the word would mean two vocabularies for one seam, and the seventh
entry was *"the point at which that trade is worth re-examining rather than the point at
which it fails"*. That was right. What went wrong is that nothing re-examined it: #52, #54
and #55 closed four of the seven, and the docstring went on saying *"seven … three of which
are not decoders"* through all three tickets while the table said five.

Two habits. **A deliberate deferral needs a trigger that fires, not a sentence saying when
it should** — #51's own condition was met and unnoticed, because the condition lived in
prose next to the thing it described rather than in anything that runs. And **when a name
is under strain, ask which direction its referents are moving**: here #57 was about to
remove *every* remaining entry whose gap really was a decoder, so the word was not
becoming imprecise, it was becoming false. Sibling to the thirteenth and fourteenth in
shape — a stored value with no reader, an installed package with no importer, and now a
name with no instance — and the same fix applies, which is to ask what the thing is *true
of* rather than what it is attached to.

**Thirty-third: *"this branch cannot fire"* is a claim about today's inputs, and nothing
tests it ([#57](https://github.com/aseeber/PyFiji/issues/57)).**
`image_window.cascade_base`'s docstring said the `:190-194` clamp *"cannot fire for any
measured row: the widest sample is 121 px"*, and `next_location`'s said of the `:179`
cascade reset *"no measured row reaches this"*. Both were **true when written** — #49's
eleven rows are all small — and both became false the moment `File ▸ Open Samples` grew a
wide image. Four of #57's rows take them: `Embryos` at 1600 px, `Tree Rings` 1796,
`Particles` 2000 and `Nile Bend` 4200, whose recorded `img.win` x-coordinates are 950, 754,
550 and **5** rather than the cascade's 1552. It surfaced as five wrong cells, and nothing
pointed at either sentence.

**So an inertness claim needs the same treatment as a count: put it where it runs, or write
down what would make it fire.** The cheap version is to state the *threshold* rather than
the verdict — "the clamp fires above 1008 px and the widest sample is 121" says when to look
again, where "cannot fire" does not. The expensive version, worth it wherever the branch
reaches pixels, is a test that drives it on a synthetic input, so the code is exercised while
no real row needs it — which is what `test_bat_cochlea_volume.py` now does at both of the
clamp's steps, `Nile Bend` being the only measured row that reaches the second. Sibling to
the twenty-second (a path only the tests have ever driven) read backwards: there the tests
were the *only* driver, here they were not a driver at all, and either way a branch's
behaviour is something nobody has seen.

**Thirty-fourth: a reference key can be *lossy* rather than wrong, and scoping work off it
inherits the loss ([#60](https://github.com/aseeber/PyFiji/issues/60)).**
`command-effects.tsv`'s `img.ovl` emits `type:x,y,w,h` per overlay ROI, and `getType()` is
**inherited**: `TextRoi extends Roi` and a plain `Roi` *is* `RECTANGLE`, so a text box reports
`0`; `Arrow extends Line`, so an arrow reports `5`. Four ij1 classes come out as three
numbers. #54 read both overlay-carrying sample rows off that cell and got both wrong — calling
one *"type 0 = `RECTANGLE`, the simplest case there is"* when it is a `TextRoi` whose width the
file gets wrong by 29 px, and the other's thirteen *"every one type 4 = `TRACED_ROI`"* when
they are three stored types with two subtypes among them. **Nobody misread anything.** The
cell is accurate and the fact is not in it.

**So the habit is: before scoping work off a reference cell, ask what the cell cannot say.**
The tell is a key whose value passes through a *derived* accessor — an inherited method, a
formatted string, a class hierarchy flattened to an integer — where the thing that decides the
value and the thing that reports it are different. Two cheap remedies, both used here:
`roi-bounds-overlay.tsv` carries the runtime **class** as its own column beside the type, and
the arithmetic is what carries the argument (*same origin, different size, so something
re-measured it*) rather than the label. Sibling to the caution about a filter in a sweep
becoming a silence in the output — there the asset omits a category, here it conflates one —
and the same fix applies: name the limit where the asset is **consumed**, not only where it is
written.

**Thirty-fifth: a harness that stands in for a layer makes that layer invisible to every
assertion that runs through it ([#63](https://github.com/aseeber/PyFiji/issues/63)).**
`Cardio (RGB DICOM)`'s **whole observable cell** matched Fiji's own across #51, #52 and #55 —
every key, every digest — while nothing in PyFiji could put the image on screen at all. The
reason is one line of test scaffolding: `command_survey.precondition` installs a *stand-in*
show listener rather than a real Qt window, because the standing rule is that the suite puts
no window on anyone's screen. So `imp.show()` returned, the cell was recorded, and the widget
that would have raised was never built. Three tickets of green over a layer nobody had run.

This is the third member of a family and the one hardest to see, because the other two are
properties of the *asset* and this one is a property of the *harness*. A filter in a sweep
makes the asset omit a category; a derived accessor makes it conflate one; a substituted
layer leaves the asset **complete and correct** about everything it covers and silent about
a layer it never reached. Nothing is wrong anywhere, and no amount of reading the reference
would reveal it.

**So the habit is: for every layer a test harness substitutes, name what that substitution
can no longer witness — and put the naming where the substitution is *installed*, not where
the layer is missing.** The tell is a stand-in, a fake, a `show=False`, or any seam whose
whole job is "do not build the real thing"; ask what the real thing would have refused. The
cheap remedy is a test per substituted layer that drives the real one on one specimen —
`test_canvas_pixels.py` §5 reads back through `QImage.pixel()` for exactly that reason,
where every other assertion in the file compares the transcription's buffer and would pass
with no widget in the process.

**Thirty-sixth: a refusal's stated reason is a claim about the evidence, and a test that
asserts its wording certifies the message rather than the claim
([#56](https://github.com/aseeber/PyFiji/issues/56)).** `opener.open_cached_image` refused a
cache miss for four tickets, and its reason was *"what ij1's cold path produces is
unmeasured: #43's reference ran with the cache full, so every measured cell is
`openCachedImage`'s."* The second half was true and the first was false. One cell in that
same reference takes the cold path — `File ▸ Import ▸ URL...`, whose default URL is not one
of the 36 samples — and records `img.fi=Untitled|<url>`, which is the cold shape exactly.
The sample rows the refusal was written from are **lines 11–47** of `command-effects.tsv`;
the counter-example is **line 55** of the same file, and had been there since the sweep.

> **And those two numbers were wrong here until [#61](https://github.com/aseeber/PyFiji/issues/61),
> which is the caution failing a second time in its own home.** #56's review caught three
> wrong row numbers, and the correction went into the commit message and the findings
> document — not into this paragraph, which went on saying *"rows 11–40"* and *"row 54"*.
> So the sentence prescribing *"name the asset and the column so the claim is falsifiable
> by opening a file"* was itself unfalsifiable-by-habit: nobody opens a caution to check
> its arithmetic. The numbers above are now verified against the file, and
> `tests/test_open_dialog.py` keys its own row by **label** rather than by number for
> exactly this reason.

**What made it durable is the test.** `test_a_cache_miss_refuses_by_name_and_cites_the_
uncached_observable` asserted that the message contained the word `"unmeasured"` — so the
suite went green on the *claim being made*, and reading the test told you the reason was
covered. A refusal is the one construct where the assertion and the thing asserted can drift
in opposite directions: the code is right about what it does not do, and wrong about why.

A refusal differs from a stale count (the thirty-second) in what goes stale. A count is
wrong about *PyFiji*, which the next ticket touching that code trips over. A refusal is
wrong about *the reference*, which nobody re-reads — and it argues for its own permanence,
because "nothing measured this" is also a reason not to go looking.

**So the habit is: when a refusal's reason names an absence of evidence, name the asset and
the column, so the claim is falsifiable by opening a file.** *"No measured cell opens a zip
by URL"* is checkable; *"unmeasured"* is not. And prefer asserting what the refusal
**prevents** — that no image opened, that no window appeared — over asserting the words it
uses, which is what `test_import_url.py` §6 does for the four arms that still refuse.

**Thirty-seventh: when you infer that code ran from a trace it leaves behind, check who
else writes that trace — and record more than one witness, so a contaminated one is
visible instead of decisive
([#61](https://github.com/aseeber/PyFiji/issues/61)).** The question was whether
`ImageJ.java:198`'s `if (mode!=NO_SHOW)` block ran, because the Windows override that
decides `File ▸ Open...`'s dialog sits inside it and the flag it sets measures **false**
with every conjunct of its own condition satisfied. Two statements in that block leave a
trace that survives to measurement time: `setResizable(false)` at `:200` — the only such
call in the file, against `java.awt.Frame`'s resizable-by-default — and `setIcon()` at
`:199`, whose body is `setIconImage`.

**They disagreed.** `isResizable()` reads `true`, so the block did not run; `getIconImage()`
is non-null, so it did. A scan of all 545 jars in the install resolves it: `setIconImage`
also appears in `net.imagej.legacy.IJ1Helper` and `net.imagej.patcher.LegacyExtensions`, so
Fiji sets its own window icon and that witness says nothing about ij1's block at all. The
resizable flag has exactly one author and is the clean one.

**A probe that had recorded only the icon would have concluded the opposite with equal
confidence, and nothing would have looked wrong.** That is the failure mode: a
single-witness inference from a side effect is only as sound as the assumption that the
subject is the side effect's only author — and in a host application patching its guest's
bytecode, that assumption is the least safe thing in the room. This is distinct from
measuring.md technique 1's *"sample a change with a control"*, which is about a **reading**
needing a baseline; here the reading is fine and the **attribution** is what needs
corroborating.

The habit: before treating a trace as evidence that code ran, grep for the other writers of
that state; record two traces where two exist; and when they disagree, say which one you
kept and why rather than picking the convenient one.

**Thirty-eighth: a documented incompatibility between two implementations may be a
*setting* rather than a difference — check what the library lets you configure before you
declare a divergence, and check it in every binding, because the flag and the reach are two
facts ([#59](https://github.com/aseeber/PyFiji/issues/59)).** A 4:4:0 JPEG decoded through
Pillow differed from Fiji's libjpeg 6b by up to **94 in a channel on 99% of pixels**, and
three measurements said it was a real mechanism and not a tolerance: per-channel ordering
B > R > G, both row parities moving equally, magnitude tracking chroma gradient. All of that
was right, and the conclusion drawn from it — that reproducing 6b meant decoding chroma
planes and upsampling by hand, and was therefore *expensive* — was wrong. libjpeg 6b has no
`h1v2` fancy upsampler **at all**, so it replicates by default; libjpeg-turbo added one and
gates it on `do_fancy_upsampling`. The fix was `fastupsample=True`.

**The measurement that mattered was the one that proved the flag must stay gated**, and it is
the same shape as technique 1's control: turning it off is exact on all twenty 4:4:0
specimens and **wrong on all forty** 4:2:0 and 4:2:2 ones, where 6b does have fancy filters
and uses them. Without that second column, *"a flag that fixes this case"* and *"a flag that
should always be off"* look identical, and the second is false and would have broken forty
green specimens to fix twenty.

**And the reach was a second fact, false in two of three bindings.** All three candidates
link libjpeg-turbo, so a reasonable reader concludes they are interchangeable — one ADR in
this repo said so in as many words. They are not: Pillow sets the flag only under a `draft`
path whose flag is the literal `0`, and `imagecodecs` — which this project *already* names as
an optional extra — has no such parameter. Both were established by running them, and the
`imagecodecs` half had stood as *"unknown rather than ruled out"* for three tickets, which was
the right thing to say and eventually the right thing to go and settle.

The habit: when a library's own release notes name a divergence from the thing you are
matching, read them for the **knob** before you cost a reimplementation — the authors usually
kept the old behaviour reachable, because someone needed compatibility before you did. Then
measure the knob's *blast radius*, not only its effect on the case that led you there. Then
check each binding separately: sharing a C library is not sharing an API.

**Thirty-ninth: a line can be redundant in the original.** Porting `Menus.addMenuBar`
([#68](https://github.com/aseeber/PyFiji/issues/68)) produced two mutants that survived
because the lines they broke *do nothing* — in ij1 as well as here.
`addSubMenu`'s `if (count==1) menu.add(submenu)` is unreachable on the path it appears to
guard, because the `break` two lines above fires first; and `addOpenRecentSubMenu`'s
`menu.add(openRecentMenu)` re-attaches a submenu `getMenu` has already attached. Both are
inert only because `java.awt.Menu.add` **moves** rather than copies — which is itself a
line worth transcribing, and the mutant that deletes *it* dies at once.

Three lessons, and the third is the one that generalises. Transcribe the redundant line
anyway: it is in the upstream and a reader following a citation must land somewhere true.
**Say in the docstring that it is redundant**, because the obvious reading credits it with
the behaviour and a later ticket would then build on a false model. And **do not write a
test that asserts the redundant line** — the test would pass, name the wrong cause, and
survive the mutation that matters. What the survivors are evidence of is a docstring that
was wrong, not a test that was missing; the fix is to move the mutant to the line that
does the work (`break` above the attach, `getMenu(path, true)` for the collision) and let
the true claim be what fails.

**[#69](https://github.com/aseeber/PyFiji/issues/69) added three more instances, and with
them a pattern.** `installJarPlugins`' `s.length() >= 3` is **unfalsifiable**: a config line
that produces a row needs a quote *and* a comma, so three characters is already the minimum
and the floor cannot decide anything. `installJarPlugin`'s third `addSorted = false` is inert
because `:765` runs at the top of every call and nothing reads the flag in between.
`autoGenerateConfigFile`'s `indexOf("_") > 0` is inert because `!startsWith("_")`, two
conditions later, rejects every input that would tell them apart. All three survived mutation
and none is a gap.

The pattern is that **ij1's folder-scanning code carries redundant guards** — five of them
across `Menus` now, all in the scan-and-install half — so on a scan, read a surviving mutant
as a candidate *finding* before assuming a missing test. `addLuts`'
`contains("_") && !contains(" ")` being unfalsifiable on Fiji's own 36 filenames is the same
shape from #70, and it took a survivor to see that too.

`CONTEXT.md`'s twelfth caution is the near-inverse — a line that looks dead and is not —
and the two together are why *"which line is load-bearing"* is a question to answer by
experiment rather than by reading.

**Fortieth: a guard PyFiji adds can kill a guard ij1 has.**
[#70](https://github.com/aseeber/PyFiji/issues/70) wrote `Editor.openExample`'s test as
*"the command ends in one of five extensions **and** it is a row in the Examples tree"*. The
second half was PyFiji's own, argued for on the grounds that a plugin row whose command
happened to end `.py` should not be told PyFiji has no script editor. ij1 would tell it
exactly that — it claims the command and then errors on the fetch — so the addition was a
divergence; and because a command outside the tree failed the membership test anyway, it also
made the extension test **unable to change an answer**. Mutation testing found it: the mutant
that deleted ij1's own guard survived.

The general shape is that a well-meant extra condition is two faults at once, and the second
is invisible on a read: it turns the transcribed line into a line credited with a mechanism
it no longer implements (the twelfth caution) *while the docstring still cites it*. The rule
is that **an `and` PyFiji introduces needs the same justification as a divergence**, because
it is one — and if a mutant on the ij1 half survives, the PyFiji half is why.

**Forty-first: a folder scan's order may be Fiji's — not ij1's and not the filesystem's.**
`Menus.getPlugins` does not sort `plugins/`, and `File.list()` on this NTFS volume collates
case-**insensitively**. Yet Fiji's menu is in `String.compareTo` order, uppercase before
lowercase, and 4 of the 32 menus that jar rows land in are provably wrong under the
filesystem's order. **`ij1-patcher` rewrites the call site**:
`net.imagej.patcher.LegacyExtensions.addExtraPlugins` replaces the `java.io.File.list()` call
*inside* `getPlugins` with `$_ = $proceed($$); if ($_ != null) java.util.Arrays.sort($_);`,
read off the bytecode of `jars/ij1-patcher-1.2.6.jar`
([#69](https://github.com/aseeber/PyFiji/issues/69)).

The sixteenth caution says *"it matched on this machine"* is not evidence. This is that hazard
with a third branch nobody had allowed for — not ij1's code, not the filesystem's collation,
but a bytecode patch between them — and the *neighbouring* scan resolves the other way:
`addLuts` has ij1's own `Arrays.sort` guarded off on Windows, so its order really is the
filesystem's. A third case, `checkSubdirectory`'s `f.list()`, is unpatched because the patch
names the enclosing method. Three listings, three answers, none inferable from another.

So: when a row's position comes from a directory listing, **distinguish the orders before
trusting either** — commit the filesystem's order as reference data and assert that the built
order *differs* from it, with the reason in the assertion message, because the day they agree
the test is asserting nothing. And when the built order cannot be explained by ij1's source,
look for a patch before concluding the measurement is wrong.
`net/imagej/patcher/LegacyExtensions.class` holds these rewrites as plain strings, and
[`docs/wayfinder/jar-plugins.md`](docs/wayfinder/jar-plugins.md) has the recipe for reading the
target off the bytecode rather than guessing it from constant-pool adjacency — which matters,
because adjacency put the sort next to the right method name *and* next to two others.

**One caution about the cautions above.** Both of the redundant lines #68 found, and this
one, were found the same way and by nothing else: a mutant that survived. Reading did not
find them and neither did any test that passed. That is the argument for running the mutation
pass on *every* ticket that transcribes a branch, rather than on the ones whose arithmetic
looks risky.

**Forty-second: a surviving mutant may mean the tests are thin, not the line dead — so
delete only after asking which tier never ran.**
[#71](https://github.com/aseeber/PyFiji/issues/71) had three survivors and they wanted three
different answers, which is the whole lesson. One was genuinely redundant and was deleted
(a guard whose own next line already produced the same outcome). One was **unfalsifiable on
this install but not dead** — a data variation a different install could bring — and was
kept, with a synthetic input written so a test could reach it at last. And one was **live
code that no test had exercised**: removing it passed every test in the ticket's own file
and then failed the full suite, because the branch is reached only on ADR 0017's *middle*
tier — the synthetic fixture install, which has a `plugins/` folder but not the jars whose
submenus those rows hang from.

The fortieth caution says a check PyFiji invented that makes another line dead should go.
This is its inverse and the two are told apart by one question: **is there a tier the
mutation run never covered?** #71's three tiers are the vendored floor, the committed
fixture and this desktop's install, and the ticket's own test file ran two of them. A
survivor found on a subset of the tiers is evidence about the subset.

The same ticket found the mirror of this on the *call site* rather than the line: every
direct-call test passed while `if False:` around the whole feature survived, because nothing
walked the real `QMenu` tree. Two mutants on one wiring — the gate and the registration —
and the second turned out to be a real bug: 102 rows on screen answering nothing. **Mutate
the call site, not only the callee.**

**Forty-third: a data file's grammar belongs to its *reader*, and a family may have two.**
[#68](https://github.com/aseeber/PyFiji/issues/68) established that `IJ_Props.txt`'s eleven
`popup` entries do not parse — `popup01=Show Info...` is a bare command name, so
`addPluginItem`'s `lastIndexOf(',')` is -1 and it returns without adding a row — and wrote
that ten of the eleven therefore produce nothing. True of that method and **false of ij1**:
`Menus.installPopupMenu` (`:1189-1208`) reads the same family with `Prefs.getString` and
takes each value *whole* as a label, so all eleven produce rows
([#72](https://github.com/aseeber/PyFiji/issues/72)). Nobody misread anything; the claim was
about a grammar and got quoted as a claim about the file. So when a reading says *"this data
does not parse"*, the sentence needs the reader in it — and before generalising, grep for a
second one. Both assertions now live in one test, because the safest place for a correction
is beside the thing it corrects.

**Forty-fourth: never identify a subject with the rule under test.**
[#73](https://github.com/aseeber/PyFiji/issues/73) measured all 115 of Fiji's menu popups, and
the driver worked out *which* menu the operator had clicked by asking `dropdown_origin` where
each bar item's drop-down would go and taking the item that matched. That is circular, and the
circularity did not merely fail — it produced a confident wrong answer: **55 of `Plugins`'
popups were filed under `Window`'s keys, on two separate passes, reporting a match "by the
rule" both times.** The arithmetic is instructive. `dropdown_origin`'s `y` depends only on the
popup's height and the menu band, which every item shares, so `x` was the only discriminator —
and menu-bar items **abut**, so the `Plugins` item's right edge *is* the `Window` item's left
edge. The one place the rule is wrong is the one place it silently renames the subject.

The repair is to key on something the ticket is not testing. A `MF_OWNERDRAW` `HMENU` answers
two questions about its items — how many, and which are separators — and across the eight
drop-downs that pair is unique (`File` and `Process` are both 23 rows, so the count alone is
not enough and the separators are not decoration). Generalised: **when a harness has to decide
*which* specimen it is looking at, that decision must not consume the thing being measured** —
and where more than one method is available, record which one answered, because `shape`,
`rule` and `nearest-edge` are three different strengths of claim.

Adjacent to the sixteenth caution, and a sharper form of it: there the risk is a rule fitted to
few cases being extrapolated, here the extrapolation is used as the instrument. Also adjacent to
the thirty-seventh — recording two witnesses is what made a contradiction visible — because this
had two available all along and used the weaker one.

**Forty-fifth: a measurement of a moving target needs a manifest, or its staleness arrives as
the subject's fault.** [#105](https://github.com/aseeber/PyFiji/issues/105).
`docs/wayfinder/command-inventory.tsv` is a walk of the team's Fiji, and `plugins/` is not this
repo's folder. Somebody dropped `TurboReg_-2.0.1.jar` into it after the walk, and **five tests
failed accusing PyFiji of inventing a row** — `923 == 922`, *"1 row PyFiji shows with a label no
Fiji menu has"* — when Fiji's bar had a row the reference had not. The exact opposite fault, in
the words of checks written to catch the other one, and every field in the output was populated.

The mechanism is worth separating from the incident. Those checks are **asymmetric on purpose**:
a row PyFiji shows that Fiji does not is a bug and a row Fiji shows that PyFiji does not is a
backlog item, so only the first sets an exit status. An asymmetric check has a *direction*, and
a reference with **one** source cannot say which way a disagreement points — so the direction is
supplied by whichever side happens to be the reference, and it will be wrong exactly when the
reference is the thing that moved.

The repair is a second source that is not the subject: `tools/install_drift.py` compares the
measurement's own `jar` column and `luts-listing.tsv` against the install's `plugins.config`
lines and `luts/`, so a row PyFiji invents appears in neither and still fails. Three properties
make that a classifier rather than a licence — **both sides count contributing jars**, since six
of the install's jars carry no row and a raw listing would grant six phantom rows of allowance
forever; **the allowance is per row and named**, never a slackened count; and **one test's whole
job is to say the measurement has expired**, so an allowance is never spent in silence. Generally:
before pinning a number measured off somebody's machine, ask what would make it move, and commit
the manifest that would tell you it had. Adjacent to the checksum-table rule in
[`docs/agents/measuring.md`](docs/agents/measuring.md) — a table written from the bytes it
certifies has agreed with nothing — and to the forty-fourth above, since the splice that held
`menu-geometry.tsv` together in the meantime read the missing row out of the subject's own tree.

**Forty-sixth: an asymmetric check needs the other direction ratcheted, or the subset case
never fails.** [#74](https://github.com/aseeber/PyFiji/issues/74). Three assertions guarded
PyFiji's menu tree for nine tickets — every label it shows is Fiji's, every row sits where
Fiji's does, every registered command names a label Fiji has — and **a PyFiji missing 800 rows
passed all three**. That was correct while PyFiji was a subset and it is the asymmetry the
forty-fifth caution describes from the other side: the direction that does not set the exit
status is not merely unenforced, it is *unmeasured*, so nobody can tell a tree that is 40%
built from one that has stopped building.

The repair is cheap and worth reaching for early: give the unenforced direction a **falling
ceiling** rather than a note. `MISSING_ROW_RATCHET` is seven, named row by row, checked in both
directions so a build ticket that lands a row must lower it — the same shape ADR 0018 §5 chose
for silent rows, applied to the direction that had only ever been printed. Two properties made
it affordable: the strong half (*"PyFiji's rows are Fiji's rows in Fiji's order"* — zero
insertions, zero reorderings) is assertable with **no install at all**, and only the
completeness half needs the machine, so the two live at different ADR 0017 tiers instead of
both waiting for the harder one. Generally: when you write *"a disagreement this way is a plan,
not a defect"*, write down how big the plan is.

**Forty-seventh: when the rule under test reorders equal keys, a comparison of the keys cannot
see it.** #74's mutation pass, and it survived two rounds. `Menus.addOrdered` inserts before the
first row whose label is *greater*, so a newcomer with a label already present lands **after**
its twin; the `<=` mutant puts it before. A test comparing the resulting label list passes
either way, because two rows called `Zebra` read the same in both orders — and it passed, which
is why the mutant survived the first version of the test written specifically to kill it. What
separates them is *which object* moved, so the assertion is `menu.items[3] is first`. Generally:
a stability property is invisible to any comparison that is a function of the values, and
identity or an injected tag is the only witness. Adjacent to the sixteenth — every specimen
anybody would choose agreeing with the wrong rule — with the sharper edge that here no specimen
can distinguish them, however chosen.

**Forty-eighth: a call added to fix one caller's bug belongs wherever its *reason* holds, not
beside that caller.** #74's tree-wide partition found this and nothing else could have.
[#71](https://github.com/aseeber/PyFiji/issues/71) discovered that `ui/main_window._build_menus`
installed the bridge's 102 rows without registering them, and put
`executer.register_menu_rows()` in — **inside the `if menus.get_plugins() is not None:` that
gates the bridge**. But the reason that call is needed is *"`_register_builtins` runs at import,
when the command table is still empty"*, which has nothing to do with there being an install:
three `Plugins ▸ Shortcuts` rows ij1's own `installPlugins` reads out of `IJ_Prefs.txt` were
labelled, enabled and **silent** on every checkout without one. What hid it is worse than a
missing test — `python -m pyfiji` is *correct*, because `__main__` loads the preferences before
importing anything that reads one (ij1's ordering, `ImageJ.java:160`), so `_register_builtins`
happens to walk a tree that already holds those rows. A registry whose completeness rests on
import order is one refactor away from three silent rows, and `PrefsLoadedTooLate` polices that
ordering for preferences and for nothing else. Generally: when a fix lands inside a conditional,
check whether the condition is the fix's reason or the reporter's circumstance.

**Forty-ninth: a patch that would explain a row is not evidence that it did.**
[#76](https://github.com/aseeber/PyFiji/issues/76), and it cost three tickets. `ij1-patcher`'s
`LegacyExtensions.addExtraPlugins` really does inject a loop over
`ij.IJ._hooks.handleExtraPluginJars()` into `Menus.getPlugins`, and #68, #71 and #76's own body
each recorded that as the source of five rows out of `jars/`. The loop returns an **empty
list** on the team's install: the base hook reads a system property and otherwise
`$HOME/.plugins`, nothing overrides it, and that directory does not exist. The reading of the
code was right and the claim about the machine was wrong, and **the number that says so was
already committed** — `command-inventory-env.tsv`'s `Menus.jarFiles size` is 100, which is what
`plugins/` yields on its own. So was a second one: `Menus.menuEntry2jarFile` names no jar for
any of the five rows, which is a fact about `installJarPlugin` never having seen them.
Generally: a mechanism found by reading is a **candidate**, and the measurement that promotes
it is one of its own side effects — a count it would move, a table it would fill. Adjacent to
the twenty-second (an oracle beats a rule) with the edge that here the oracle's answer was an
*absence*, and an empty column reads as missing data rather than as a finding.

**Fiftieth: a value the subject writes back is evidence of what already happened, not of what
makes it happen.** #76 again. `IJ_Prefs.txt`'s `plugin03` reads
`h,"*recent commands[9]",fiji.util.Recent_Commands`, and three tickets read it as the reason
that row is on Fiji's bar. It is `Menus.installPlugin`'s own last statement — `:1524` appends
the line to `pluginsPrefs`, which `savePlugins` writes at shutdown — so the row was installed
by a Fiji plugin calling that method, and the preferences line is the **receipt** of an earlier
launch. The decisive check is cheap and was never run: `installPlugins`' `:621` `found` test
fails for that class on the *full* install as well as on an empty one, so the reader that owns
the line cannot produce the row. Generally: for any persisted value, ask **who writes it** before
concluding what reads it does. The thirteenth caution is this trap one level down — a value can
be an artifact of ij1's own save rather than a setting anyone chose — and here the artifact was
promoted to a mechanism.

**Fifty-first: a mutation run that can be started twice will be, and its verdicts are then
worthless in a way that looks like success.** #76's pass, and it cost two runs and left a
mutant on disk. Three copies of the script were alive at once — a background launcher plus a
venv shim that re-execs — and they interleaved their mutate/restore pairs, so pytest failed at
**collection** on half-written files. A collection error exits non-zero, which the harness read
as `killed`, in one second; one mutant "timed out" after 1366 s because
`subprocess.run(timeout=)` on Windows kills the shell and not the orphaned grandchild, so
`communicate()` blocks forever. And the `finally` that restores the source cannot run when the
process is killed inside it, which is how `menus.py` ended up committing-ready with
`key_code -= 100`. Generally, a mutation harness needs four things a first draft never has: a
**lock**, a **restore check** after each mutant, a **bounded** run, and a verdict for
*"collection error — not a verdict"* distinct from `killed`. Adjacent to the twenty-ninth
(an expectation that moves with its subject) with the sharper edge that here the *harness*
moved with its subject. And the corollary for mutants that hang: verify one by hand and record
it, rather than letting it take the run down — non-termination is a kill, but not one an
automated pass can collect. **And the harness owns the *test* files too
([#109](https://github.com/aseeber/PyFiji/issues/109)):** editing a target test mid-run taints
every verdict after that point in the same look-like-success way, because a new assertion that
happens to be wrong turns the baseline red and reads as `killed` from there on. Kill and re-run
rather than trust it — and killing is exactly when the `finally` cannot run, so audit the
sources first. The audit that decides it is *"is every original present exactly once"*; the
converse check, *"is any mutant's replacement on disk"*, false-positives on every **subtractive**
mutation, whose replacement is a substring of the correct code.

**Fifty-second: an absence measures as an absence whichever way it got there, and the two ways
port differently.** [#109](https://github.com/aseeber/PyFiji/issues/109).
`Plugins ▸ Utilities ▸ Find Commands...` draws no accelerator in Fiji and `Menus.getShortcuts()`
gives keycode 76 to a different row, which #15 measured and read — reasonably — as Fiji *adding*
a row that owns the key and leaving the old one unbound. The code does something else: it finds
that row by label and calls `deleteShortcut()` on it, then writes the new label at 76 in a
**separate** statement. The measurement could not tell those apart, because a row with nothing
on it looks identical whether nobody set it or something removed it — and the difference decides
the port, since *"the key moved"* needs no code at all while *"the key was taken"* needs a
mechanism, a gate and a place in the build order. Generally: when a measurement records that
something is **not** there, it has told you the state and nothing about the transition, so treat
*"X is absent"* as a question — was it never written, or was it unwritten? — and answer it by
reading the code rather than by measuring harder. The sibling reading is the forty-ninth from
the other side: there a patch that would have explained a row turned out not to have run, and
here a mechanism nobody had looked for turned out to be doing exactly what the rows looked like.
A second habit from the same ticket: two statements can agree about a value **by authorship
rather than by construction** — `nullShortcut` never touches the shortcut table and the `put`
never consults the row, and Fiji's table comes out right only because both name a hard-coded
76. Nothing maintains that agreement, so it is a fact about this version of the class and not an
invariant to lean on.

**Fifty-third: two mappings that read as inverses need not cancel, because something between
them may have destroyed what one of them reads.**
[#92](https://github.com/aseeber/PyFiji/issues/92). `ImageConverter.convertToGray32` takes the
display range through `Calibration.getCValue` before the conversion and hands it back through
`IJ.setMinAndMax` — whose first act is `getRawValue` — after it. Those are inverses for a
straight line, so the pair reads as a no-op and either line looks droppable. It is not: the
conversion reaches `ImagePlus.setType`, which calls `Calibration.setImage`, which **disables the
density calibration for a 32-bit image** — so `getRawValue` is asked of a cleared calibration
and is the identity, and the stored range is the *calibrated* one, matching the calibrated
pixels. Keeping the calibration would have put a signed 16-bit image's range back at 0..65535
over pixels at -32768..32767, and every one of them would have been wrong in the same
direction. Generally: before concluding that a round trip is inert, ask what runs **between**
its halves, and look for a mutation of the state the second half reads rather than of the
values it is passed. The same ticket shows the sharper form — the **same expression**, asked
twenty-three lines apart in `StackConverter.convertToGray32`, answers `true` at `:197` and
`false` at `:220` with no assignment anywhere, because the local is the image's live object and
the line between them mutates it.

**Fifty-fourth: a reference column that is written and never diffed certifies nothing, and the
input side of a join is where that hides.** [#92](https://github.com/aseeber/PyFiji/issues/92).
Its reference records three pre-conversion readings per row — the source type, its display
range and the length of its calibration table — and they sat in `INPUT_COLUMNS`, described as
the recipe half of the join and therefore compared by nobody. A mutation that skipped
`setImage` inside `ImagePlus.set_calibration` left the calibration's bit depth at UNKNOWN, so a
calibrated 16-bit specimen's table came out 256 entries long instead of 65,536 — which
`TypeConverter` answers by **silently taking the uncalibrated arm** — and the pass reported the
mutant as surviving while `--compare` said every cell agreed. The distinction that matters is
not input against output but *recipe* against *reading*: a value the harness constructs is a
recipe, and a value it asks the subject for is an answer, wherever in the row it sits. Same
shape as the twenty-eighth caution's filter-becomes-a-silence, one layer up: there a walk
dropped a category, here a comparison dropped a column.

**Fifty-fifth: numpy may already be applying the cast you transcribed, which makes the line
inert *and* worth keeping.** [#92](https://github.com/aseeber/PyFiji/issues/92).
`Calibration.getRawValue` narrows its argument to `float` before scanning the table
(`:449`), and a mutant that dropped the narrowing survived — because numpy's value-based
casting keeps a Python `float` scalar against a `float32` array in float32 and does the
narrowing itself. So the transcription and the mutant agree, for a reason that belongs to
numpy's promotion rules rather than to either of them. Two consequences. The mutant that tests
the *claim* has to defeat the host language too (`np.float64`, which promotes the array), so a
survivor is not automatically evidence that a line is dead. And the line stays, because the
agreement is not maintained by anything: NEP 50 has already changed scalar promotion once, and
a transcription that leaned on it would break for a reason with no connection to ij1. The
general habit: when reproducing a narrowing, a rounding or an overflow, check whether the host
language is doing it anyway — and if it is, say so at the line, because the next reader will
otherwise take the redundancy for a mistake.

**Fifty-sixth: a getter can have a side effect, and a class with a field *and* a same-named
accessor makes choosing the wrong one look like a naming decision.**
[#94](https://github.com/aseeber/PyFiji/issues/94). `GenericDialog` has a public
`wasCanceled` **field** (`:55`) and a `wasCanceled()` **method** (`:1175-1180`), and only the
method aborts the macro — `if (wasCanceled && !…Script_Macro$) Macro.abort();`. PyFiji had
ported the field, which reads as the same thing and is not: a cancelled dialog left the macro
running, on every one of the eight ij1 plugins that reach it (`Duplicator:503`/`:628`,
`Concatenator:383`, `Filters3D:57`, `FolderOpener:607` …), and **every one of those callers
uses the method**. Generally: when a source offers two spellings of one reading, the port is
decided by a **call-site sweep** and not by which name is tidier — and a reading with a side
effect belongs to the accessor, so treat a getter that only returns as a claim to be checked.
Two corollaries from the same finding. What caught it was the reference column recording
`Macro.aborted()`, which had been **measured and never diffed** — the fifty-fourth caution's
second instance, this time on the *output* side, found by the test that asserts the
reference's own **shape** rather than by any of the twelve that assert its cells. And a
committed comment in `url_opener.py` had asserted the opposite (*"a field, as ij1's is"*),
which is the hundred-and-thirty-fifth caution again: nothing executes a comment, so the wrong
mechanism survived until a column disagreed with it.

**Fifty-seventh: two stores of one quantity can be read one each by a single command, and a
port that collapses them agrees with every reading taken alone.**
[#94](https://github.com/aseeber/PyFiji/issues/94), twice over. `ImagePlus.setCurrentSlice`
(`:1823-1829`) is **three `if`s with no `else` and no fallback**, so a flat index becomes a
`(c,z,t)` triple only when one axis spans the whole stack: on a 1×3×2 hyperstack `setSlice(3)`
leaves `getZ()` answering 1, and `currentSlice` and `position` then mean different things until
something calls `setPosition`. PyFiji derived one from the other — right for every specimen
whose stack *is* one axis and wrong for the three that are not. `Duplicator` is what exposed
it, because one click reads **both**: `duplicateHyperstack` takes its range from the triple
(`:568-569`) and `run(String)`'s tail restores the index (`:113`). The same shape appears one
method away in the display range — `getDisplayRangeMin()` reads `lut[c].min` while
`getProcessor().getMin()` does not, so `:449` hands a single-channel crop `(0.0, 0.0)` from a
`createLutFromColor` LUT while the processor beside it answers `(0.0, 255.0)`, **decided per
channel**. Generally: before collapsing two stores into one, look for a caller that reads each
once — either reading alone will agree, so the specimen that separates them is a *command* and
not a value. Adjacent to the fifty-third (something between two halves destroys what one
reads) with the difference that here nothing is destroyed and nothing is wrong: the two stores
simply never agreed.

**Fifty-eighth: an empty string can mean *absent* rather than *empty*, and the two take
different doors.** [#94](https://github.com/aseeber/PyFiji/issues/94).
`Macro.setOptions("")` **removes** the thread's table entry (`Macro.java:99-100`), so `""` is
*no macro* and not *a macro with no options* — `GenericDialog` then latches `macro=false` in
its constructor (`:120-121`) and shows a **real modal dialog**. That cost a stall on each side
of the port: the reference's `jjs` worker sat inside `setVisible(true)` past its 8 s join, and
PyFiji's suite ran past 600 s and never finished, because another test file had left `ui/`'s
show listener installed. Generally: for any registry keyed on **presence**, ask what its setter
does with a falsy value before treating that value as data — and prefer a sentinel the caller
cannot spell by accident. Two habits followed. A test suite whose subject can open a modal
dialog needs an **autouse fixture** that clears the door, so a leak *raises* instead of
blocking: the failure mode must never be *"the suite never finishes"*. And on the measuring
side a **timed-out join has to be marked** — `WORKERSTUCK` in the answer cell — because "slow"
and "never" are two states and `outcome=NULL` cannot tell either from a command that returned
null.

**Fifty-ninth: the host may rebuild the thing its guest's config file declares, so a vendored
input can be dead on the machine that ships it.**
[#94](https://github.com/aseeber/PyFiji/issues/94). `IJ_Props.txt`'s `popup06` really is
`Duplicate Image...`, so ij1 alone does draw that label on the image popup — and Fiji's
`MacroInstaller` rebuilds that popup out of `macros/StartupMacros.fiji.ijm`'s `pmCmds`, so the
key never runs and the label exists **nowhere on any of Fiji's three surfaces**.
`command-inventory.tsv` had the answer already: its `<popup>` block has thirteen rows and the
third is `<popup> > Duplicate...`. Registering the props label anyway is what
`tools/command_survey.py --check` caught, in the one direction ADR 0005 does not license.
Generally: a vendored input is evidence about **ij1**, and the fidelity target is the running
Fiji — so before porting a row a config file declares, check the surface it lands on in the
inventory, because a second implementation may own that surface outright. Sibling to the
fiftieth (a persisted value can be a receipt rather than a cause) with the twist that here the
file is not a receipt at all: it is a live instruction that something else overrides. The
correction paid for itself — Fiji's popup row carries the **menu bar's** label, so one
registration lights all three surfaces and moved two leaves of the ratchet at once.

**Sixtieth: a clamp can be worse than no clamp, when its target is out of range for the thing
that reads it.** [#93](https://github.com/aseeber/PyFiji/issues/93).
`NewImage.showDialog`'s `if (staticFillWith<OLD_FILL_WHITE||staticFillWith>FILL_NOISE)
staticFillWith = FILL_WHITE;` (`:405-406`) reads as a defensive default and is a guaranteed
crash: `FILL_WHITE` is **4** and the `Fill with:` choice list has **four** entries, so
`fill[staticFillWith]` at `:410` throws `ArrayIndexOutOfBoundsException` *before* the dialog is
built — and the static is left at 4, so every later open throws too and `savePreferences` would
write 4 into the file. An out-of-range `new.fill` preference therefore stops
`File ▸ New ▸ Image...` from opening at all, permanently. The clamp three lines above it is the
control that makes this legible rather than a guess: `staticType` clamps to `GRAY8`, which is 0
and a legal index, so the same author wrote one safe clamp and one fatal one in adjacent lines.
Generally: a clamp is two vocabularies meeting — the value's and the *consumer's* — and checking
that the fallback is legal **for the consumer** is a different question from checking that the
input was in range. The tell is a fallback named after a constant rather than after a position.

**Sixty-first: a *specification* is transcribable where a library is not — and "128 of 132
agreed" is not evidence that the other four were a near miss.**
[#93](https://github.com/aseeber/PyFiji/issues/93). `java.util.Random.nextGaussian` ends in
`StrictMath.sqrt(-2 * StrictMath.log(s)/s)`. `sqrt` is IEEE-required to be correctly rounded so
Python's agrees by construction; `log` is not, and against `math.log` **128 of the reference's
132 gaussian bit patterns agreed and 4 did not** — in two *pairs*, one of them off by 2 ulps.
The pairing is the diagnosis: `nextGaussian` computes two values from one multiplier, so a wrong
`log` moves both and a wrong draw would move one. What made the fix available rather than a
divergence is that `StrictMath`'s contract **names fdlibm**, so transcribing
`__ieee754_log` is following a specification and not modelling a library — the ninth caution's
line, from the permitted side. And the four were not marginal: over 20,000 uniform doubles the
two logs differ on about **7%**, so 128 agreeing was a coin flip that landed well 128 times. Two
habits. When a numeric divergence is small and rare, **measure how often the two disagree at
all** before pricing a tolerance; a rate near zero and a rate near 7% look identical from four
failures. And ask whether the thing you are matching is *specified* — a published algorithm is a
transcription target and a library's output is not.

**Sixty-second: when siblings share a defect's cause, which of them *has* the defect is decided
by a line that has nothing to do with the cause.**
[#93](https://github.com/aseeber/PyFiji/issues/93). `NewImage`'s five creators all end
`if (slices>1) { boolean ok = createStack(...); if (!ok) imp = null; }` — and only
`createShortImage` and `createFloatImage` throw `NullPointerException` on a memory refusal,
because only those two have a line **after** the guard (`:305` and `:354`, both pushing a default
display range). The other three return the null. So the guard is identical in all five and the
bug is in two, and the discriminator is a display-range convention that has nothing to do with
memory. Generally: after finding a defect in one of a family, do not ask *"do the siblings share
the cause"* — they usually do — but *"do the siblings share the line that makes the cause
observable"*. Reproduce it where it is and not where it could have been; ADR 0005 wants Fiji's
defects, which means two of five and not five of five. Adjacent to the twelfth caution from the
other side: there a line looked dead and was live, here a line looks harmless and is what turns
a null into a throw.

**Sixty-third: a specimen built to make something *fail* must fail on both sides of the port, or
it measures the desktop.** [#93](https://github.com/aseeber/PyFiji/issues/93).
`createStack`'s `CHECK_AVAILABLE_MEMORY` arm needs a request that will not fit, and two drafts
chose one that did. 20000×20000×40 **succeeded** for 8-bit, allocating 16 GB on the way, because
each creator allocates plane 1 *before* `createStack` runs — so a shape that overflows by being
enormous in x and y pays for the overflow twice. Then 10000×10000×1000 — 93 GiB — overflowed
ij1's 26.6 GB `-Xmx` heap and **not** PyFiji's ceiling, which is physical RAM and 128 GB on this
desktop: same rule, different ceiling, opposite verdict, and the row would have read as a defect
in the port. Three habits, and the third is the durable one. Keep the *cheap* dimension cheap —
overflow by slice count, not by area. Check the ceiling on **both** sides rather than on the one
you measured. And make the row say when it has expired: the survey now computes the request and
prints `NO SPECIMEN` if `IJ.max_memory()` exceeds it, so a bigger machine gets a named refusal
rather than a silent pass. Sibling of the forty-fifth (a measurement of a moving target needs a
manifest) with the target being the *machine* rather than the install.

**Sixty-fourth: a specimen built to defeat two ceilings is the worst thing in the reference to
run with its guard removed — so bound the *harness*, because the specimen cannot be made safe.**
[#93](https://github.com/aseeber/PyFiji/issues/93). The sixty-third caution above settled the
`mem` group's failing shape at 1000×1000×1000000, and every constraint that chose it also made
it dangerous: the total must exceed both ceilings, and plane 1 must stay inside a signed int
because each creator allocates it before the check runs — which forces **a million
one-megabyte slices**. Every one of those allocations individually succeeds, so a build whose
memory check does not fire **never raises**. It does not fail, it does not time out in any useful
way, it just keeps going a megabyte at a time. The mutation pass disarmed that check and scored
it against the suite: it took the desktop down twice, once from `pytest` and once from
`--compare`, the second time because a killed run had left the mutation live on disk.

There is no safer shape, and that is the point. A request that failed in **one** allocation would
raise instantly and need no guard, but it needs a plane larger than `Integer.MAX_VALUE` bytes,
which ij1 cannot allocate at all — so the row would stop measuring the memory check and start
measuring `NegativeArraySizeException`. Anything that reaches the ceiling by *accumulation*
thrashes when the guard goes. So the bound belongs in the harness that drives the specimen, and
it must be a **budget that reports** rather than a skip: `tools/new_image_survey.py`'s
`_allocation_budget` caps any row at 64 MiB and answers `OVER BUDGET`, which is a row that
disagrees loudly instead of a row that passes quietly. Two corollaries earned the hard way.
**Give the guard no input to parse** — a first draft triggered the budget on the row's computed
size and crashed on the `odd` group, whose whole point is a bit depth `NewImage` cannot size, so
now it simply always applies. And **put the guard where both doors pass**: the tests reach these
rows through the survey's own driver, so one budget covers the suite and `--compare` both.

**Sixty-fifth: a stub pinned to a live reading of a moving quantity fails *statistically*, and a
mutation pass reads that noise as signal.**
[#93](https://github.com/aseeber/PyFiji/issues/93). A test drove the memory check's strict bound
with `max_memory = lambda: current_memory() + wanted`, which looks like a ceiling of exactly the
requested bytes and is not one: `_enough_memory` re-reads `current_memory()` after its `gc`
(ij1's own shape at `:53-58`), the process's resident set has grown a page by then, and
`available` lands under `wanted`. It failed on **roughly half of all runs with no mutation
applied**. The damage was not a red suite, which anyone would have chased — it was **evidence**.
Two mutants the wayfinder doc had named as expected survivors came back `killed` in two seconds
each, so the pass appeared to have found tests where it had found a race, and the round's kills
as a whole became worthless: any of them might have been the flake. A round whose verdicts cannot
be trusted has to be thrown away and run again, which is the fifty-first caution's neighbour —
that one is about a run started twice, this one about a run whose *oracle* is nondeterministic.
So: stub **every** reading the code under test takes, not just the one you were thinking about;
and when a test is the oracle for evidence, prove the stub is not a race by repeating it, with
the bound asserted from both sides so the repeats cannot be vacuous.

**Sixty-sixth: a refusal's stated reason is a claim like any other, and a *plausible* wrong one
costs more coverage than an admitted "unknown" — because nobody re-examines a gap that has a
confident sentence attached.**
[#93](https://github.com/aseeber/PyFiji/issues/93). Two arms were refused at `imp.show()`:
`NewImage.open` and `IJ.newImage`. The reasons given were that
`WindowManager.checkForDuplicateName` is *"a static nothing resets"*, so the mechanism belonged
to `window_manager`, and that `IJ.newImage`'s `macroRunning` bracket *"suppresses"* the
duplicate-name check. Both were **reasoned from the call site rather than read**, and both were
wrong: `WindowManager.java:325` resets the flag one line below the `if`, and grepping all of
`ij/` for `macroRunning` finds two readers on that path, neither about names — a 500 ms wait when
a locked image refuses a lock, and the *save changes?* prompt on close. What the mistake cost was
not correctness but **scope**: the real mechanism was three lines plus a unique-name grammar
[#94](https://github.com/aseeber/PyFiji/issues/94) had already measured, so a row that could have
opened a window stayed refused, and its refusal read as settled.

This is `measuring.md` §2 — *measure values, read rules* — applied to the one place it is easiest
to skip, because a refusal feels like the end of an investigation rather than a claim inside one.
Three habits follow. **Read the rule before refusing on it**, since the refusal is the assertion
that will not be revisited. **Grep for every reader** rather than reasoning from one call site;
one of these two errors was a missing `grep -rn`. And when the reason really is unknown, **say
unknown** — a refusal that admits it invites the next reader to look, and one that explains itself
wrongly forecloses that.

There is a sequel in the same ticket, from the other direction: the *correction* over-claimed too.
Its docstring made much of the reset sitting **outside** the `if`, and the show path's mutation
pass showed that placement is observationally identical to inside it, because clearing an
already-false flag is a no-op. So the reset existing is a fact and where it sits is not, which is
the twenty-eighth and #68's rules meeting: state the part an input can distinguish, and name the
rest as redundant instead of implying a mechanism.

**Sixty-seventh: when one class backs many rows, a table keyed by *class* over-promises — the
unit a refusal is chosen on has to be the unit the work was done in.**
[#95](https://github.com/aseeber/PyFiji/issues/95). `executer.MECHANISM_GAPS`' discipline had
been *"a label lands here when its ij1 class is transcribed and not before"*, written across four
tickets in which one class meant one row. `ij.plugin.filter.ImageMath` is **nineteen**
`Process ▸ Math` rows behind one `arg` string, and #95 built two of its arms. Read literally, the
rule put all nineteen labels in the mechanism table on the strength of `ij1/image_math.py`
existing — seventeen entries claiming *"only the runner is missing"* about arms that are
`NotTranscribed` inside that very file. That is the fifteenth caution's inert-entry-that-looks-like
-coverage, arrived at by following a rule rather than by neglecting one.

So the unit narrowed from the class to the **arm**, and the seventeen keep answering `NotBuilt`
with the class name, which is true of them: the class is where their work would go and it has not
been done. The general form is that a *"has PyFiji got X?"* table inherits its granularity from
whatever X was when the table was coined, and the first subject with a different shape breaks it
silently — because both readings type-check and only one is honest. When a class arrives that
backs more than one row, re-read every table keyed by its name before adding a row to any of them.

A second, smaller thing from the same ticket, and it is the thirty-second caution again: three
*other* test files asserted `len(MECHANISM_GAPS) == 3` as a way of saying "my row is not in that
table". Adding two entries broke all three, in files about `Concatenator`, `Filters3D` and
`RGBStackMerge`. The membership assertion was theirs and the count was not; a count copied into a
file whose subject is something else goes stale on somebody else's work, and the fix is to leave
it where it is read off `len()` once.

**Sixty-eighth: an assertion written to pin one claim also freezes whatever unmeasured value
happened to be beside it, and then correcting that value reads as a regression.**
[#103](https://github.com/aseeber/PyFiji/issues/103).
`tests/test_folder_opener.py::test_under_a_macro_the_preference_is_not_read_at_all` exists to
say *"the remembered directory is not read under a macro"*, and it said so with
`assert dialog.string_field[0].text is None`. The claim is right and `""` satisfies it just as
well; the assertion pinned the **identity**, so PyFiji's `None` — never measured against
anything, and wrong, because `new TextField(null, columns)` runs through
`java.awt.TextComponent`'s constructor and stores `""` — became a fact three tickets' worth of
green suite were defending. Correcting it turned that test red, which is exactly what a
regression looks like.

Two things generalise. The first is what to write: assert the **claim** (*not the
preference*), not the representation that happens to carry it, when the representation is
something nobody has measured. The second is how it was found — not by re-reading
`add_directory_field`, which had been through a review and a mutation pass, but by building
the *other door*. `addFileField` and `addDirectoryField` differ in one token, so transcribing
the second one re-derives every value the first one guessed; the null arm is the one a real
caller reaches (a SciJava `File` parameter has no default) and it was the only input that
separated `None` from `""`. **A pair check is worth most on the member that already exists**,
and the sixteenth caution's "one specimen cannot separate a fact from a value" has a sibling
here: one *door* cannot either.

**And the fifty-fourth caution gets a second instance, on the recipe side.**
[#93](https://github.com/aseeber/PyFiji/issues/93). `title` sat in the reference's *result*
columns only — it is what `imp.getTitle()` answers — while the groups passed four different
titles, so the mirror had no way to know which and **34 rows disagreed about a value the harness
had chosen**. The distinction the fifty-fourth draws is recipe against reading, and this is the
case where one cell is **both**: recipe on the way in, reading on the way out. So it belongs in
both column lists, and the comparison drops it exactly where there was no image to ask — a
throw, a null, or a group whose door answers a `Stack`. Generally: before diffing a column, ask
whether the subject could have answered it; and before joining on one, ask whether the harness
chose it. A cell can need both answers.

**The sixty-ninth caution: a control is only a control if something checks it.**
[#106](https://github.com/aseeber/PyFiji/issues/106). `tools/pfr_reference.js`'s header
documented `Interpreter.batchMode = true` across five paragraphs — why it was set, what it
made `ImagePlus.show()` do, which line of ij1 it reached — and **the assignment was never
written**. Eight groups of measurement ran with the batch arm never taken: seventeen real
`ImageWindow`s opened on the desktop every run, `WindowManager.imageList` accumulated across
rows, and the recorded output titles came back `g8 Maxima-1` … `g8 Maxima-10`, a sequence that
says nothing about the row it is on.

The env table **already recorded the field**. That is the part worth keeping: it is read at
the *end* of the run, so it would have published `false` beside 118 rows measured under the
wrong regime and been believed, because a value in an env table is exactly what a reader
trusts instead of checking. The fifteenth caution asks for a control beside an inert
measurement; this is the other half — a control beside an *active* one, and it has to be an
**assertion at the point the invariant is established**, not a column read afterwards. Both
guards are in the script now, one where batch mode is set and one before the files are
written.

And the first version of the second guard fired on the wrong thing.
`WindowManager.getImageCount()` is `imageList.size() +
Interpreter.getBatchModeImageCount()`, plus a `1` for a temp current image with neither
(`WindowManager.java:133-139`) — so under batch mode it counts the images that were
deliberately *not* given windows, and it reported two windows where there were none. **A
check that fires on the wrong thing is worse than no check**, because its message names a
cause and sends the next reader after it; the guard reads `imageList` now, which is the
window list and nothing else.

**The seventieth caution: running the instrument twice in one process can produce a table of
findings about a subject that is correct.** [#110](https://github.com/aseeber/PyFiji/issues/110).
`menutree.py --check` gained a second reference to compare against, so it called
`report_check` twice — and neither `menus.menu_bar()` nor `MainWindow()` is idempotent in one
process: the second build **appends** to the first. PyFiji's tree came back with **127** popups
instead of 115 and every menu several rows longer, so the second reference reported **36
row-count disagreements** about a tree that is in fact right, one line per menu, every number
plausible. The tests never saw it because each one calls `prefs.reset()` first.

The shape is the fifty-first caution's — three copies of a mutation script running at once, every
verdict junk — and measuring.md's *two probe processes on one output file*, moved inward: not two
processes, one process going round twice. What makes it worth its own number is the **direction of
the accusation**. A stale lock or a truncated file looks like a tool problem; this looks like a
finding, and it names the subject. The fix is not "reset between runs" but **build the shared
state once and pass it in** — a function that quietly re-derives an expensive thing is a function
that will be called twice, and the second call is the one nobody checks.

**The seventy-first caution: a rule's docstring lists its arms, the code lists its conditions,
and the number of branches is the product.**
[#111](https://github.com/aseeber/PyFiji/issues/111). `submenu_origin`'s table has four rows and
reads as four branches; the function is two independent `if`s, so it has **six** combinations and
Fiji's tree reaches four. Nothing in 210 measured submenu origins runs out of room to the right
*and* below, so *all four branches hold* was a claim about arms, and the two interaction cells had
never been seen by anything. Count the product before believing a coverage claim.

Its harder half is about the specimens themselves. **A boundary specimen can be structurally
silent, and a census that classifies by re-testing the condition cannot tell.** Sixteen of those
readings are one-item popups, which are exactly `POPUP_ITEM_H + 2 × POPUP_CLIENT_INSET` tall and
hang off a 26 px row — so the main rule and its vertical mirror return the *same pixel*, by
construction, however Windows places them. Classifying by which formula produced the answer says
so; re-testing `y + height > screen[3]` would have counted all sixteen as evidence for the main
rule, and a test written on the one whose slack is zero would have claimed to settle `>` against
`>=` while passing under either. It is the forty-fourth caution's circularity in a new place: not
identifying a *subject* with the rule under test, but identifying which *branch* of the rule ran
with the rule under test, and a census derived from the conditions it is auditing agrees with
itself.

And the two questions are not the same question. `Plugins ▸ Labkit ▸ Macro Recordable`'s *arm* is
ambiguous and it still settles the condition, because a `>=` sends it down a formula neither of its
coinciding arms uses. Ambiguous-arm and no-evidence are different verdicts; report both.

**The seventy-second caution: "nothing in the tree reaches that branch" is usually a claim about
where the tree is, not about the tree — and where the position is a parameter, the missing specimen
is arithmetic rather than a search.**
[#112](https://github.com/aseeber/PyFiji/issues/112). The caution above named three residues in
`submenu_origin` — two branch combinations with no specimen and two comparisons no reading pinned —
and expected a synthetic probe to be the only way at them. Every one of the three was a fact about
where Fiji's frame **sat**: `park_frame` moves it by whole pixels, a submenu's origin follows its
parent exactly ([#110](https://github.com/aseeber/PyFiji/issues/110)), so *which park puts which submenu in which arm* is solvable. Six parks in
one launch closed all three, and the rule needed no change.

What makes it a caution and not a trick is the order of operations. **Model first, against the
reference you already have, and require the model to reproduce it before believing where it says
the specimen will be** — here all 115 measured origins, or the parks would have been guesses
wearing arithmetic. **Then check the specimen discriminates before spending the launch**, because
the caution above is exactly the specimen that looks decisive and settles nothing. **And require
the specimen's ancestors to be in already-evidenced branches**, or a divergence is a cascade from a
parent rather than a reading of the child — the forty-fourth caution's circularity one generation
up. Where the box does run out, say what bounds it: four of the seven submenus tall enough to reach
one cell need the frame parked past x=2101 and the safe box ends at 1935, so *two specimens* is a
property of where Fiji puts its bar labels and not of how hard anybody looked.

**The seventy-third caution: a residue that names the value it is missing has already assumed the
shape — and where several shapes fit the evidence, ONE specimen cannot pick one out however
decisive it looks. Choose the specimens whose intersection can.**
[#114](https://github.com/aseeber/PyFiji/issues/114). `dropdown_origin`'s third branch had one arm
nobody had measured, and it was recorded for four tickets as *"the third branch's clamp"* — a
phrasing that asks *which value* and quietly assumes the branch absorbs a horizontal overrun the way
the other two do. It does not: it **mirrors** about the bar item, taking the exclusion's other side,
and the clamp is unreachable there by arithmetic. The residue was not unmeasured, it was
mis-specified, and the specification is the part a later session inherits.

The method that fixes it is the caution above run one level up. Enumerate the candidate **rules**
rather than the candidate numbers — here six, and three of them arms of the positioner §2a had
already attributed the behaviour to, so they were predictions and not a list of guesses. Then notice
that every pair of them agrees somewhere: clamping and sliding are the same reading wherever the
slide fits, mirroring and always-flipping are the same wherever it does not, and the two readings of
one comparison differ at exactly one pixel. So **a single specimen leaves a set standing, and the
thing to solve for is a set of specimens whose intersection is a singleton** — verified offline, by
feeding each candidate in as the measured value, before the launch was spent. Three parks, one click
each, unique for all six. The first specimen was the park a committed reference was already taken
at, because a sweep that cannot reproduce a reading it already has is measuring a different desktop;
and the boundary specimen exists because the *answer* created a comparison, which is the mutant #111
left and #112 spent a ticket closing.

Two failures worth carrying, both cheap and both about the difference between a gap and a
disagreement. **A control that never ran is not a control that failed** — an operator's Escape
leaves the keyboard walk unreliable, three drop-downs did not open, and code that counted those as
divergences marked two good parks bad and then crashed the report on a rect that was `None`.
**And never identify the park with where the frame was put**: a window somebody nudges by 68 px
yields an honest reading of a park nobody solved for, so re-read the ambient state per reading, put
the frame back, and name a drifted row rather than crediting it. Both are the forty-fourth
caution's shape — the thing under test must not be the thing you identify the subject by — and
`docs/wayfinder/menu-geometry.md` §2e has the numbers.

**Slice** — one real workflow belonging to one real teammate, chosen as the unit
of work PyFiji must make run end to end. **A slice does not define scope**
([#2](https://github.com/aseeber/PyFiji/issues/2)): the goal is all of Fiji's
functionality, and a slice is the next thing made to run, so nothing is out of scope
merely because the current slice does not touch it. Work is out of scope only on its
own evidence. The earlier reading — that the first slice fixed the scope of the whole
map — is withdrawn; see [`docs/wayfinder/first-milestones.md`](docs/wayfinder/first-milestones.md).

**The seventy-fourth caution: a comment explaining why a number cannot improve is a claim, and it
ages worse than the number it guards. Re-derive the reason before believing the floor.**
[#113](https://github.com/aseeber/PyFiji/issues/113). `command_survey`'s silent-row ratchet sat at
**1** for forty-six tickets, and the literal carried its own explanation: the row was *"answered by
`Executer.runCommand`'s `repeatingCommand` rung … so the floor is not zero and reaching zero means
building that ladder rather than inventing a class"*. That sentence was written by
[#70](https://github.com/aseeber/PyFiji/issues/70), propagated verbatim into `executer.py`'s
`else_branch` docstring and `menus.py`'s `addItem` comment, and repeated in the ticket that finally
came to do the work — four places agreeing, none of them a reading. It was wrong: the row is answered
by the **click constructor**, `Executer.java:37-44`, which swaps the label for the previous one
*before* `runCommand` is reached at all, so what it wanted was one module-level name and four lines
rather than a macro interpreter. A number nobody can move gets checked; a number with a reason
attached gets **quoted**, which is worse, because the reason is what stops the next reader from
opening the file. The ratchet did its job throughout — it never let the count rise — and what
decayed was the prose beside it. So when a literal says why it is stuck, treat that clause as the
oldest and least-tested thing in the file.

Two smaller edges from the same ticket. **A row that is wired but whose state is empty is not an
unwired row**, and the wording of a ratchet will not settle which one you have: on a fresh session
`Repeat Command` genuinely answers a click with nothing, in Fiji too, because `previousCommand` is
null and `run` returns at `:55-56`. The way out is not to argue about the phrasing but to **ask the
reference what IT does in the same state** — case `A_fresh` of
`docs/wayfinder/repeat-command-fiji.tsv` is that reading, and it makes the silence measured rather
than excused. And **two rungs of one ladder can want the same mechanism**, at which point the refusal
*message* stops identifying which rung answered: a mutant that moved the repeat rung above the macro
rung survived a test that matched on the sentence, and what kills it is asking whether the rungs
*between* the two were consulted at all. The forty-fourth caution again — do not identify the thing
under test by the thing under test.

**The seventy-fifth caution: prose that says what a thing IS travels further than prose that says
what a number cannot do — and the answer is usually already a column in something this repo
measured.** [Map #64](https://github.com/aseeber/PyFiji/issues/64)'s `Window` fog patch.
[#27](https://github.com/aseeber/PyFiji/issues/27) classified `Window ▸ Console` and the separator
before it as *"a runtime window-list entry rather than a row of a menu definition"*, and that
sentence went into `menus.py`, `ui/menu.py`, a test docstring and the map itself — where it hardened
into the patch's stated blocker, *"cannot be until the tree is generated"*, and then outlived that
blocker by six tickets. It was wrong, and `command-inventory.tsv` had held the refutation in a
column the whole time: `Window > Console` reads `generator=scijava` with
`command:org.scijava.ui.swing.console.ShowConsole`, so it is one of the bridge's 103 rows,
[#71](https://github.com/aseeber/PyFiji/issues/71) built it, and it is two lines of
`fiji_bridge_rows.tsv` that land on screen on any install. The runtime window list is real, is
`Menus.java:1362-1440`, and holds nothing here because PyFiji has no window to list until the
commands that open one run. The seventy-fourth caution is this same failure one step down: there a
*number* had a reason attached and the reason got quoted instead of checked; here a *thing* had a
**kind** attached, which is worse, because no ratchet sits beside a kind and nothing can fail while
it is false. So before repeating a classification, ask which committed measurement already has a
column for exactly that classification — and then read the cell rather than the sentence.

One smaller edge. **A mechanism can be ruled out by the order it would have produced.** Had
`Console` arrived through `insertWindowMenuItem`, its separator would sit *after* it
(`Menus.java:1369-1376`, and `java.awt.Menu.insertSeparator` appends when the index equals the item
count), so Fiji's two **adjacent** etches are themselves the refutation. That needed no second
instrument — only the shape the alternative implies, checked against a reading already committed.

**The seventy-sixth caution: a port's rule can be right, applied, and still unwitnessable — because
the toolkit underneath sometimes agrees with it anyway.**
[#115](https://github.com/aseeber/PyFiji/issues/115). `submenu_origin` and `dropdown_origin` are
measured against Windows over 852 origins; `Ij1Menu.showEvent` applies them; and the ticket asked the
one question neither of those answers — does a **shown** `QMenu` land there. It does: all 609 popups
of PyFiji's own tree, over seven parks, at the pixel the rules name, with Qt's `geometry()` and
Windows' `GetWindowRect` agreeing on every one. The useful half of the round is the other number.
**168 of the 609 landed on a pixel Qt wanted anyway**, so those readings are equally consistent with
`showEvent` doing nothing at all — and that includes two of the three arms the ticket was raised
about: `submenu_origin`'s horizontal mirror is Qt's own answer on all 178 readings of it, and
`dropdown_origin`'s third branch is Qt's answer on **both** axes, which is the branch
[#108](https://github.com/aseeber/PyFiji/issues/108) and
[#114](https://github.com/aseeber/PyFiji/issues/114) each spent a HITL Fiji launch on. What does
witness the move is `flip-left`+`up`, where Qt goes to the bottom of the screen and Windows to the
bottom of the item — 26 to 603 px, thirteen readings, nine distinct submenus.

This is the seventy-first caution one level up. There two *formulas of one rule* coincided, so a
census that took the first match reported coverage it did not have; here a whole *second
implementation* coincides, and no ratchet in this repo could have seen it, because both sides are
right and the code between them is untested either way. Two rules follow. **Record the other
toolkit's answer per reading, not just yours and the outcome** — one column, `dx`/`dy`, is what
turns "609 agree" into "441 could have disagreed and did not". And **ask which arms the other side
would have got right anyway before pricing a ticket by them**, because the risk in an arm is not how
exotic it is: it is whether anything could tell if you were wrong.

One smaller edge, and it is a hazard this repo had already written down. **A documented hazard is
not a prevented one; the fix has to be in the shape of the data.** `Plugins` holds two submenus both
called `Utilities`, `menutree.origin_case`'s docstring says why that matters and
`docs/agents/measuring.md` carries it from #110 — and the new instrument keyed its predictions on
the **label** path anyway, paired one `Utilities`' size with the other's item rect, and solved a park
for an arm no popup was in. It was caught by the round disagreeing with its own solve, which is luck
dressed as a check. Give a subject an index key where it is enumerated and let the label be a column
nothing joins on.

**The seventy-seventh caution: a decision record's *title* is what was asked; its Consequences are
what was decided — and a dilemma priced against the title can have a horn that does not exist.**
[#83](https://github.com/aseeber/PyFiji/issues/83). The ticket asked whether a ported plugin's
window should say that a Python library computed its numbers, and put it as a genuine dilemma:
*"Marking it violates the fidelity target; not marking it means the target's promise quietly stops
applying somewhere with nothing on screen to say so. Both answers are defensible."* They are not
equally defensible, and the reason was already in the record being cited:
[ADR 0001](docs/adr/0001-fidelity-target.md)'s own Consequences say **"This decides appearance
only … Nothing here licenses numeric drift"**. The promise never extended to the numbers, so
declining to mark them leaves no hole in it, while a badge would break the one axis that ADR does
decide. The ticket reasoned from *the fidelity target* as a title, and so did two later readings of
it. So: before pricing a trade-off against a decision here, read that record's **Consequences** and
its **what this does not decide** — half of what looks like a fresh dilemma is an old scope
statement, and the older it is the more likely it is being cited by its title.

One smaller edge, and it is the same failure in a convention rather than in a record. Every module
here declares its provenance in its **first docstring word**, this file said so in those terms, and
**88 of 100 do** — the other twelve say the same thing further down in prose, and nothing anywhere
reads the position. The sentence had been true in substance and false in position for as long as
anyone had claimed it, and one census found it. A convention holds only where something reads it;
until then a count is the only way to know which kind you have.

**A second instance, one ticket later, and it is the harder version.**
[#98](https://github.com/aseeber/PyFiji/issues/98) called its own third question the sharp edge —
*"a fixture-only port pulls a toy plugin back into the test suite, which this map's Notes
refused"* — and the answer was two entries above in this file, plus ADR 0017 §6's assertion tiers.
Neither was cited by the ticket. So the habit is wider than reading a cited record properly:
**before pricing a question, go looking for the record that already answers it**, because the
expensive case is not the record you misread but the one you never opened. The tell both times was
a ticket describing a tension in its own words rather than quoting a document — #83 paraphrased
*the fidelity target*, #98 paraphrased *the map's Notes*.

**The seventy-eighth caution: three point pairs can be a *parameterisation* rather than a
correspondence, and the tool whose signature they fit will read no pixels at all.**
[#84](https://github.com/aseeber/PyFiji/issues/84). TurboReg's affine takes three landmark pairs in
and returns three landmark pairs out, so the obvious Python answer is
`skimage.transform.AffineTransform.estimate`, which is what the ticket named. But the pairs going
in are **equal** — `(2iw, ih)` in both images, three times — because six numbers are how an affine
is written down here, not because anything matched a feature to a feature. `estimate` on three
coincident pairs returns the identity, in `4 ms`, having looked at neither image; the fit it appears
to perform is the whole thing that was missing, and the ticket's own reading of the plugin's source
could not see it because the source spells the argument `sourcePoints`. What separated them was the
published description — *"the landmarks of the source are then automatically refined to minimize the
mean-square difference"* — and the check that would have caught it without any reading is
mechanical: **ask what a candidate returns when handed the caller's real inputs**, and put
`read_pixels` in the reference as a column. `docs/wayfinder/affine-fit-python.tsv` has it, and the
row that says `no` is the finding.

**And the second half is what to do once you have three answers instead of one.** The three
candidates that *do* read pixels land 0.055, 0.070 and 0.270 px from TurboReg's landmarks — and the
one that is furthest away achieves a **lower** mean square than TurboReg's own answer does on a
common objective. So the criterion is flat at the scale they disagree on, all four sit within 0.6%
of each other, and *"reproduce the reference's numbers"* is a bar that cannot be met and would mean
nothing if it were: it is asserting on the last digits of a plateau. The fix is not a looser
tolerance, it is **a different unit — the consumer's**. A channel map is not an output, it is stage
2's input, so the column that decides anything is how far the reference's own **199 spots** move
under each candidate's map: 0.079 px worst case, against a `spotSigma` of 2.0 and integer sampling.
Generalise it: where a reference value is the argmin of something flat, price the error where it is
*consumed*, and say so at the reference rather than only in the findings, because a tolerance
travels away from the reasoning that set it.

**And a boundary condition on a whole-image filter reaches the middle of the plane.** The same
ticket's warp samples nowhere near an edge — a 3.8 px shift on a 256-wide image — so `mode` reads as
cosmetic. It is not: a cubic B-spline *prefilter* is a recursive filter over the whole array, and
`"reflect"` reproduces TurboReg to `4e-06` counts where `"mirror"`, the other half-sample convention
and one word away in scipy's own documentation, misses 127 pixels outright. Two habits. **Sweep the
argument that looks cosmetic** — six recipes cost one line each here and turned "close enough" into
zero mismatched pixels of 131 072. And **check whether the higher-level call is the same call**:
`skimage.transform.warp` takes a cubic-*convolution* fast path for a 2-D affine, so its `mode`
argument barely moves the answer, which is exactly what a swept column shows and a single
comparison does not.

**The seventy-ninth caution: *"there is no algorithm to transcribe"* is a claim about the
arithmetic, and it is never a reason not to open the file.**
[#121](https://github.com/aseeber/PyFiji/issues/121). #96 measured `OvalRoi.getMask()` across 153
boxes and found it byte-identical to the plain analytic ellipse — a genuine finding, and the ticket
it filed said in its own words that there was no rasterisation to reproduce, only a centre
convention. Both true. A module written from that formula alone would still have been wrong, and
opening `OvalRoi.java` cost about a minute and returned three things the sweep could not:

  * **The convention lives in statement *order*, not in the formula.** `a2=a*a` is `:409` and
    `a -= 0.5` is `:410`, so the semi-axis is `w/2` and the centre is `w/2 - 0.5`. Written as one
    expression the two are indistinguishable; written as ij1 writes them, swapping the lines is a
    visible edit. The predicate is also `<= 1.0` at `:419`, which **no integer box can discriminate
    from `< 1.0`** — so the source is the only evidence for it that exists, and a test now pins that
    the reference cannot check it rather than implying it did.
  * **The mechanism next door was not what the summary said.** `plugin-mechanisms.md` had
    `fillOval` as "this mask painted", measured identical box for box. `ImageProcessor.java:1338-1343`
    is `getPolygon()` → `Wand.autoOutline` → `PolygonFiller` — three mechanisms and a round trip
    whose fixed point was *measured*. The conclusion survives; "one mechanism, not two" was right.
    What changes is that it is a fixed point and not a definition, which is the difference between a
    fact that keeps holding and one that has been checked.
  * **Three documents carried a citation that resolved to the wrong method** — `OvalRoi.java:290-310`
    is `draw`'s handles — copied between them because none of the three needed to open it.

The general rule: a finding that an implementation is *simple* is a finding about its **body**. Its
line numbers, its neighbours, and the guards its callers rely on are not in scope of that finding,
and each of the three above was found by reading rather than by measuring. Cheaper than the sweep
that established the simplicity in the first place.

**And building a gap makes its neighbours reachable, which is where the next transcription is
owed.** `mask_of` answering for an oval put four held reference rows back into the comparison —
1781 cells to 1857, still 0 disagreeing — and one of them, `write masking`'s output digest, is the
first check `ip.reset(mask)` has ever had. It also surfaced a divergence upstream that no reference
row reaches: `ip.setRoi(roi)` sets the mask from the roi's **own** bounds and the rectangle from
`getBounds()` *intersected with the image*, and then **reconciles them in the same method** —
cropping the mask to the intersection (`ImageProcessor.java:866-873`) and dropping it outright if it
still disagrees (`:878-879`). PyFiji had built the two independently, which is right for every
selection inside the image and hands a filter a too-large mask for one that is not.
`image_processor.set_roi_mask` is the missing half. **When a refusal lifts, re-read what was
upstream and downstream of it** — the code that was unreachable is exactly the code nobody has had
a reason to check.

**The near miss inside that is worth more than the fix.** The first reading had the mismatch
surviving as far as `reset`'s size guard — a real line, `Mask size (WxH) != ROI size (WxH)`, in all
four overrides — and transcribed the guard with a test whose premise was *"the case that reaches it
is an oval off the edge"*. Green, cited, and backwards: `setRoi` guarantees the guard never fires
through that door, which is precisely why the crop it does instead had to be built. A **defensive
check that looks reachable is evidence that something upstream is missing**, not evidence that it is
present; the question to ask of any guard being transcribed is not *"is this line real"* but *"what
in the caller makes it unnecessary"*. Reading two lines further up the same method answered it.

**The eightieth caution: a tolerance stated in a unit the consumer does not read can rank
the candidates backwards, and it looks like a ranking either way.**
[#120](https://github.com/aseeber/PyFiji/issues/120).
[#84](https://github.com/aseeber/PyFiji/issues/84) priced four Python replacements for
TurboReg's affine fit in **spot displacement**, in px, and concluded that neither serious
candidate *"can change a sampled pixel"* — because `spotSigma` is 2.0 and
`smFRETSpotFinder` samples at `(int)` coordinates. The first clause is right. The second is
about the sampled **coordinate**, and a sub-pixel shift of the map is exactly what carries a
coordinate across an integer boundary. Measured on the reference's own 199 spots:

| candidate | displacement (max) | spots on a different `(int)` |
| --- | --- | --- |
| `SimpleITK` | **0.079 px** | 11 of 199 |
| `cv2` | 0.131 px | 11 of 199 |
| scipy-only | 0.344 px | **9 of 199** |

Two readings 66% apart in px tie exactly in the unit that moves a byte, and the *worst*
candidate on px is the best on crossings. So the px column was not a weak predictor of the
consumer's behaviour — it was **no** predictor, while reading as a league table with a
winner at the top.

The habit: when you state a bar, state it in the quantity the **consumer** reads, and if you
must use a proxy, check that the proxy orders the candidates the same way before you let
anyone rank on it. A proxy that does not predict is worse than no proxy, because a number
with three decimal places invites exactly the comparison it cannot support — which is the
mistake `affine-fit.md` §4 warns against in its own first column and then makes in its third.

**And the same sentence can be right about one mechanism and wrong about another.** *"Neither
can change a sampled pixel"* covered the blur width and the sampling coordinate at once; the
blur half survives and the coordinate half does not. Adjacent to the twentieth caution (scope
a measured claim to the surface it was measured on) — here the two surfaces are inside one
clause, which is what made it hard to see.

**The eighty-first caution: a rule that is the identity on most of its inputs is untested
until a specimen where it is not — and asserting the invariant at one call site says nothing
about a second.** [#126](https://github.com/aseeber/PyFiji/issues/126).
`_canonicalise` replaces the reference run's directory with a token and touches nothing else,
so on **13 of the 15** outputs it is the identity.
[#120](https://github.com/aseeber/PyFiji/issues/120) knew that and asserted it in both
directions — the manifest's two digest columns are equal on exactly the portable rows and
differ on exactly the other two — which felt like enough, because the invariant is stated the
strong way round and a tool that copied the raw digest into both columns fails it.

Then #126 applied the same rule at a **second** call site, `--compare`'s bytes tier, and every
synthetic specimen the new tests fed it was path-free. Deleting the call —
`canonical = _canonicalise(data, port)` becoming `canonical = data` — left all nineteen tests
green. The kill needed a file with a path really in it: the committed canonical JSON with a
*different* directory substituted back in, JSON-escaped, which is exactly what a port running
somewhere else writes and exactly the case the rule exists for.

The habit: for any transformation with a no-op majority, the test that matters is the one on
the minority, and it has to be fed at the call site rather than at the definition. Related to
the sixty-ninth caution (*a control is only a control if something checks it*) — a branch no
specimen enters is a control nothing checks — but the mechanism here is narrower: count
how many of your specimens exercise the branch that does something, and if the answer is zero,
the branch is decoration. A mutation pass finds this in one run, which is this repository's
argument for spending one on **tools** and not only on ported ij1.

**The eighty-second caution: an instrument that reads only its subject's output cannot tell
that output from its own input, so a fixture planted to make a run possible is scored as a
result.** [#128](https://github.com/aseeber/PyFiji/issues/128).
`tools/smfret_reference.py --compare` judges a **directory**, and that is deliberate — it is
what lets it judge a port [ADR 0020](docs/adr/0020-python-plugin-contract.md)'s #98 addendum
§1 forbids it importing. The same property means it cannot ask where a file came from.

The port's stages chain, so every input after the first *is* an earlier stage's output.
Running stage 2 against the reference's own `hel1_mapping.json` — the point of the per-stage
unit — leaves that file in the directory, and comparing it then reads stage 1's structural row
`pass` and its `fit` row **199 of 199**: a perfect score on a fit nothing computed. Measured
before the port computed anything at all, on a directory whose only two outputs were both
planted: three green rows out of twenty-three.

The fix is not a smarter instrument. Nothing the comparison could read would distinguish the
two, and a manifest of what was planted would be the driver marking its own homework. It is
that **the writing end carries the discipline**: `--stage` takes one number, its presence *is*
the mode, and there is no combination of arguments that plants inputs and then runs three
stages into one directory. An illegal state made unrepresentable rather than documented as
discouraged — which is cheaper here than anywhere downstream, because the alternative is a
green row that nobody has a reason to doubt.

The general form, which is why this is not only about that tool: when an oracle's isolation
from its subject is the thing that makes it trustworthy, that isolation is also what stops it
policing its own inputs. Count what the harness put in the room before reading the score.

**The eighty-third caution: a census of a program's own calls cannot see what its host calls
on its behalf, and the invisible one can block a whole stage.**
[#123](https://github.com/aseeber/PyFiji/issues/123).
[#78](https://github.com/aseeber/PyFiji/issues/78) enumerated every ij1 class smFRETanalyzer
names — 159 call sites, 44 APIs — and `ij.io.RoiEncoder` is in **none** of them, because the
plugin never names it. `FileSaver` calls it, at `FileSaver.java:117-118`. It nonetheless
decides 199 ROI blobs of `_spotf_qc_image.tif`, which is why
[#96](https://github.com/aseeber/PyFiji/issues/96)'s test had to be about the output byte
rather than the call site, and why one item of that residue blocked a stage where the others
degraded a file.

`FileSaver` alone reaches four such classes — `RoiEncoder`, `TiffEncoder`, `ImageWriter` and
`Plot.toByteArray` — and the plugin names not one of them. So the census is not wrong, it is
answering a different question: *what does this program say* rather than *what runs when it
says it*. Ask of every framework entry point what it does for the caller, and expect the
answer to be where the surprises are. The twentieth caution is its neighbour (scope stated in
the caller's terms); this one is about scope stated in the **callee's**.

**The eighty-fourth caution: a zero in a decoded table deserves more suspicion than any other
value, because zero is what a bug returns.**
[#123](https://github.com/aseeber/PyFiji/issues/123).
[`plugin-mechanisms.md`](docs/wayfinder/plugin-mechanisms.md) §3 decoded all 199 of
`_spotf_qc_image.tif`'s ROI blobs and tabulated six header fields. Five were right. The sixth,
`roundedRectArcSize`, read **0** and is **8** — and the two failure modes are
indistinguishable in the artifact: a field that is genuinely zero and a field read at the
wrong offset both produce a zero, and only one of them is a measurement.

What made it findable was not re-reading the table. It was that the *value* is reachable a
second way — `getSpotOverlay` calls `ij/gui/Roi.<init>(DDDDI)` with `(int)(2*size)` as its
fifth argument, which the class file's constant pool settles without any decoder at all — and
that the cost of being wrong was a digest. Nine of 128 bytes; the blob still decodes to the
right rectangle at the right place in the right colour, so every *structural* check passes and
only the bytes tier can see it.

Two rules follow. **Derive a suspicious zero a second way** before recording it, preferring a
route that shares no code with the first. And where a table's cells come from an instrument
written for the occasion, say so in the table — the sixty-ninth caution's shape (a control is
only a control if something checks it), applied to a decoder nobody controlled.

**The eighty-fifth caution: a defect class becomes checkable at its predicate, not at its
symptom — and if the symptom is the dominant correct idiom, checking it is worse than not
checking.**
[#124](https://github.com/aseeber/PyFiji/issues/124).
The ticket asked for a check on **stale issue references**: a file pointing a reader at a
closed ticket for an answer that has already arrived. Measured, that surface is 4633 sites
across 132 numbers in 533 files, and nearly every one is right — because the dominant idiom
here is *attribution*, and a closed ticket is exactly the right thing to attribute a finding
to. A check over the symptom reports thousands of findings and gets switched off, taking the
real ones with it.

What is checkable is the **claim**: *"waits on `X`"*, *"refuses at `X`"* — thirty sites, and
a predicate the tree can evaluate without a network, because a row cannot be waiting on a
mechanism PyFiji has already built. That found five live defects on its first run over a tree
two sessions had swept by hand, plus a sixth of the same family in `shortfall.py`.
[`tools/claim_audit.py`](tools/claim_audit.py) is the tool and its docstring is where the
three shapes are argued.

The move generalises: when a proposed check's surface is mostly correct, stop tuning the
filter and look for the **narrower sentence that asserts something falsifiable**. It will
usually be a hundredth of the size. And say what the narrowing costs — one of the three
defects #124 named lands in no gate at all, because it asserts no predicate any oracle can
evaluate, `gh` included.

**The eighty-sixth caution: the fix for a restatement is to delete it, not to correct
it.**
[#124](https://github.com/aseeber/PyFiji/issues/124).
Every one of the six sites #124 found was prose restating what a live table already owned —
`executer.MECHANISM_GAPS`' values, `OPEN_SAMPLES_GAPS`' emptiness, the census of modules
that narrow `NotTranscribed`. `shortfall.py` is the clearest: it said *"Ten modules narrow
this"* and listed ten by name, correctly, until #123 made it eleven; the list then stayed at
ten for two tickets, because a copy moves only when somebody remembers.

Correcting the copy buys one ticket. Deleting it and naming the owner buys all of them, and
`tests/test_concatenator.py` had already found the wording — *"`MECHANISM_GAPS` is the live
answer and this sentence deliberately does not restate it"*. This is the thirty-second
caution's family (a pointer that no longer resolves) with the subject moved from the pointer
to the claim, and it is why `claim_audit`'s failure message recommends deletion first.

**The eighty-seventh caution: a mechanism measured against one alternative is a fact about
the pair, and only a second alternative says which half belongs to the mechanism.**
[#125](https://github.com/aseeber/PyFiji/issues/125).
[#131](https://github.com/aseeber/PyFiji/issues/131) ran the QC image's blue channel under
the port's `cv2` fit, found 98.8% of the pixels moved where 6% of the 16-bit plane had, and
wrote it down as a property of `convertToGray8` — *"the 8-bit cast amplifies a re-fit rather
than quantising it away"*. Every number in that sentence is right.

Run the same chain under the other two candidates and the sentence splits in half. One of
them keeps the warped plane's maximum at 52, and its 8-bit channel then differs on **exactly**
the pixels its 16-bit plane does — no amplification at all. The cast is a 4.83x *gain*, so it
can never lose a difference; the amplification was `cv2`'s fit moving one extreme pixel and
changing the divisor. A single comparison cannot tell a property of the transform from a
property of the input it happened to be handed, because with one input those are the same
column.

The cheap form of the check is the one #125 used: the second alternative was already
committed, in a table measured for a different purpose, and recovering its matrix cost four
lines. This is the eighty-second caution's neighbour — there an instrument could not see past
its own subject's output; here it could see, and had only been pointed at one thing.

**The eighty-eighth caution: a substitution's error budget is per sample and a digest is over
all of them, so *exact* on one plane is a claim about a sample size.**
[#135](https://github.com/aseeber/PyFiji/issues/135).
[#84](https://github.com/aseeber/PyFiji/issues/84) replaced TurboReg's spline warp with four
lines of `scipy.ndimage` and priced the substitution properly: 3.86149e-06 counts of worst
float32 disagreement, an rms of 6.30772e-07, and **0** pixels differing after
`convertToShort(false)`. Every figure is right, and two stages of byte-exact output rest on
them.

Stage 3 warps the same channel thirty times. Compute which held pixels sit within that same
3.86149e-06 of the cast's rounding boundary and there are **twelve** across the thirty planes,
each one or two `float32` steps from a `.5`; one of them came out on the far side of it in the
Java run, and `_fret_source_bg.tif` differs from the reference in exactly that one voxel of
3 932 160. Nothing regressed and no number was wrong: the *number of planes* was the variable
nobody had varied, and 0 of 131 072 does not extrapolate to 0 of 3 932 160 when the budget is
one ULP wide.

The practical form is a question to ask of any measured-exact substitution before promising a
digest: **how many samples was the exactness measured over, and how many does the artifact
have?** Where the two differ by a factor, the residue is computable in advance — #135's twelve
candidate sites were predicted from the specimen and the committed affine, before the reference
was consulted at all, which is what turned a red row into a located one-voxel fact.

**The eighty-ninth caution: the quantiser at the end of a chain is part of the fidelity budget,
so a byte-exact output can sit on a value that is not — and the margin is the measurement, not
the digest.** [#136](https://github.com/aseeber/PyFiji/issues/136). The eighty-eighth caution's
one wrong voxel is *inside* the data stage 3's traces sample, so the prediction was that
`<stem>.traces` would carry the same residue. All 23 886 bytes agree — and the reason is neither
that the port is exact nor that the difference is small.

`blurGaussian(2.0)` on a **float32** plane builds a kernel of radius
`ceil(2*sqrt(-2*ln(0.0002))) + 1 = 10`, so offsets 0..9 carry weight and 10 carries none; the
blur is separable; and the nearest of the 199 spots sits at a Chebyshev distance of **exactly
10** from the flipped voxel. So the wrong count reaches all 398 traces with weight `0.0`. One
pixel closer, or the 8-bit accuracy of 0.002 with its radius of 9, and the row is red for
something nothing in the port did.

Two things follow, and the second is the reusable one. A residue has to clear the **quantiser**,
not zero: the same warp is unreachable in a `.tif` that writes a warped integer (one ULP decides
it) and byte-exact in a `.traces` that writes an `int16` of a blurred difference (half a count).
And *the digest matched* is a weaker claim than *the digest matched for a reason that survives a
different input* — only the second is worth asserting, and telling them apart means measuring the
margin. Assert the margin beside the digest, or the next specimen finds out for you.

**The corollary about quantisers is that they have to be transcribed, not approximated.** Java's
`Math.round` is half-up towards positive infinity where Python's `round` is half-to-even — six of
the thirteen measured ties disagree, the six whose nearest even integer is the wrong way — `Math.round(0.49999999999999994)` is `0` because Java 7 replaced
`floor(a + 0.5)`, and the `(short)` cast after it is a **narrowing** conversion that wraps rather
than a clamp. `docs/wayfinder/traces-quantiser.tsv` measures all of it, because a rounding rule
taken from memory is how 23 880 bytes go quietly wrong.

**The ninetieth caution: a byte comparison prices the writer as well as the computation, and a
canonicalisation that changes length cannot make a self-describing container comparable.**
[#137](https://github.com/aseeber/PyFiji/issues/137). Two findings that arrived together on the
one output of fifteen whose bytes come out of a third-party library rather than out of a format
the port implements.

**The rule first, because it is the sharper one.** #120's answer to an output that embeds
absolute paths is to replace the run directory with `<run>` and digest — sound on text, and the
finding JSON's canonical digest has since been reached a second way from a different directory.
On an `.h5` it is not, and not by a little: the token is five characters and the path is not, so
the substitution fixes the *text* of every path and leaves behind the object sizes, offsets and
end-of-file address the original lengths produced. Measured on three specimens written by the
reference's own `jhdf5-19.04.1.jar`: two run directories of the same length canonicalise
identically, one character longer does not. The reference run's directory is redacted, so its
length is not on record and its canonical digest is a target nothing can aim at — including a
byte-perfect writer. **Before applying a substitution rule to a format, ask whether the format
records its own lengths.**

**The writer second.** An HDF5 file's container is the writing library's: the same one-`int32`
dataset is 2 552 bytes from JHDF5 and 2 052 from h5py, 500 of the difference being a
`__DATA_TYPES__` group JHDF5 writes into every file and the plugin never asks for. Replicating it
by hand closes most of the gap, which is the honest reading — the bytes are closable, and closing
them would be fidelity to JHDF5 rather than to the plugin. The distinction worth keeping: a
format with a **specification the port implements** (`TiffEncoder` at #89, six bytes and `struct`
at #136) can be judged in bytes for free; a format with a **library the port calls** cannot,
because the library is substituted and a digest prices the substitution. So the replacement bar
is the file's **datasets**, and on this file five of seven are path-free and four of those already
had an independent committed record — which is stronger evidence than a corroborated digest, not
weaker.

**The ninety-first caution: a definition of done stated as a value cannot express a bar that has
legitimate reds. State it as agreement with a committed prediction, and give each prediction the
grain its discriminator has.** [#137](https://github.com/aseeber/PyFiji/issues/137), settling what
[#135](https://github.com/aseeber/PyFiji/issues/135) and
[#125](https://github.com/aseeber/PyFiji/issues/125) had each parked, and
[#138](https://github.com/aseeber/PyFiji/issues/138) building it — where the assertion caught the
prediction rather than the port.

[#127](https://github.com/aseeber/PyFiji/issues/127) stated done as *"`smfret-verdict.tsv` saying
`pass` on all 23 rows"* — the natural form, and unfalsifiable-adjacent in the wrong direction: the
first row that is red for a reason nobody can fix makes the criterion unreachable rather than
unmet, and the pressure is then on the criterion instead of on the port. Three of the 23 are that
row. Restated, done is that every row's `verdict` equals its committed `predicted`, asserted in
**both** directions, with the non-`pass` predictions counted. A predicted-red row going green then
fails too, which is the half that catches a stale record.

**The grain is the part that is easy to get wrong.** The three reds are three kinds. The `.h5`'s
license is the row's own identity — the format is not comparable, so nothing finer exists to
check. `_fret_source_bg.tif`'s license is **which** voxels differ, and #135 computes the twelve
candidate sites from committed inputs; a prediction of bare `fail` there would be satisfied just
as well if half the plane had moved. `_mapping_qc_image.tif`'s is whether one integer —
`display_max` — survived the re-fit. So the prediction records the **name of the discriminator**,
not a severity and not a taxonomy of reds: a fixed `kind` column would have been an enumeration
written before the measurements it claims to sort, and on the two rows it mattered for it would
have been weaker than what #125 and #135 already compute. One name per measurement, in code, with
its citation beside it.

**And the third red was found by the assertion, which is the caution's own best evidence.** #138
committed two predictions and the first round reported *"says fail, predicted pass"* on the QC
image — the direction that reads as a bug in the port until you look. The prediction had been
written from a reading of the phrase *"gets no bar of its own"*, which is true and means **no
tolerance**, not **no license**. Stated as a value the criterion would have shipped with that row
unexplained and the count wrong; stated as agreement it failed loudly on the run that produced it.
**A prediction is worth committing precisely because it can be the thing that turns out wrong.**

**And the vocabulary half, which is the cheap tell.** The column is `predicted`, because that
table's `expected` already holds the reference's own value with `actual` beside it. #139 had
specified *"each row carries an `expected` verdict"* for the sibling table without noticing.
**Before adding a column, check whether its name is already doing a job in that file** — a word
doing two jobs one column apart is the version of this glossary's recurring problem that no
grilling catches, because nobody re-reads a header they wrote.

**One hundred and twenty-ninth: where a table lives is a measurable question, and
`git log -L` is the instrument.** [#143](https://github.com/aseeber/PyFiji/issues/143).
`src/pyfiji/ij1/executer.py` is the most-churned file in `src + tests + tools` at 45 commits, and
the interesting number was not the 45 but its distribution: `git log -L` put **27** inside
`_register_builtins` and **13** inside that function's fifteen-line sorted import block, against
7, 5, 5 and 1 spread over the four data tables beside it. So two tickets each adding a row
conflicted in the same two hunks *by construction*, while two tickets editing two different
tables never met. That is what decided the scope — move the 40, leave the 13 — and it decided it
against the reading a code review would give, which is that all of it is one over-full file.

**The general form is that a merge conflict is a property of a *hunk*, not of a file**, so
"should this move?" answers to per-region churn and not to file size or to taste. Both directions
matter: the same measurement is the argument for leaving `OPEN_SAMPLES_BUILT` where fifteen files
already address it, because a table only its own submenu's tickets touch is not a funnel however
badly placed it looks.

**And the second half is a cost this project keeps paying**: the reason a registration comment
went stale twice — an `ij.plugin.Duplicator` refusal #94 had built, a `SEGMENTED` refusal #107 had
built — is that it sat beside the *registration* rather than beside the *code it described*. That
is the thirty-second caution again, and moving the comments was what found it, because a claim
next to its subject is one a reader checks. Generally: a comment about a class's behaviour placed
in the file that registers it is a copied census with extra steps.

**One hundred and thirtieth: the class a menu row names is not necessarily the class that
does the work, and 121 of the 424 rows sit on one that hands off.**
[#146](https://github.com/aseeber/PyFiji/issues/146). `Apply LUT` was chosen as a tracer
bullet on four properties read off `command-inventory.tsv`'s `klass` column — one class, one
row, a `PlugInFilter` the built runner already serves, and a rich measured cell. Three of the
four hold. The fourth is the whole ticket: `LutApplier.java:28-32` is
`if (ip.isThreshold()) { imp.unlock(); IJ.runPlugIn("ij.plugin.Thresholder", "skip"); return; }`
and ADR 0014's fixed precondition **sets a threshold**, so both recorded cells are
`ij.plugin.Thresholder`'s output and `LutApplier`'s own table loop (`:55-102`) has zero
reference rows. No launch was needed to prove it: `Apply LUT`'s two cells are byte-identical
to `Make Binary`'s and `Convert to Mask`'s — the same class at `arg=""` and `arg="mask"` —
save one term each.

**The general form is that `klass` is what the *menu* names**, which is a fact about
`IJ_Props.txt` and not about where the work happens. `IJ.runPlugIn(`, `IJ.run("` and
`IJ.doCommand(` occur at **131 sites across 41 ij1 classes**, and those classes back **121 of
the 424** effect rows — so a ticket scoped from `klass` alone is scoped to the wrong file for
29% of the backlog, and the largest instances are the ones already assumed cheap
(`URLOpener` 38 rows, `SimpleCommands` 24, `Selection` 20, `Commands` 10). One grep is the
entire instrument and it belongs in the backlog query rather than in a reviewer's memory.

**And the half a reading would not have reached: a delegated row's observable can turn on
object identity across the hand-off.** `Apply LUT`'s two cells differ in exactly one term —
`img.thr` is `none` on the 8-bit specimen and `255-255` on the 16-bit one — because
`PlugInFilterRunner.java:122-123` calls `ip.resetBinaryThreshold()` on the processor it
captured *before* the filter ran, and `Thresholder`'s 16-bit arm replaces the whole stack
(`:317`) where its 8-bit arm edits in place (`:241`). Same threshold value, same call, opposite
outcome, and the only difference is whether the object the runner still holds is still the
image's. [ADR 0007](docs/adr/0007-image-data-model.md) chose value planes with no threshold on
them, which is why `plugin_filter_runner.py:122-125` records that line as a named absence — so
a cell can be blocked by a data-structure decision three files away from the row it is about,
and *"zero shared-class edges"* is not the same claim as *"nothing shared."*

**One hundred and thirty-first: a refusal is a claim, and until a ticket tries to lift the
row nothing tests it — three rows waited two tickets each for a mechanism that already existed.**
[#145](https://github.com/aseeber/PyFiji/issues/145). `Gaussian Blur...`, `Multiply...` and
`Divide...` had their arithmetic asserted against thousands of committed reference cells and
then sat in `executer.MECHANISM_GAPS`, first naming `PlugInFilterRunner` and then, after #106
built it, *"a non-blocking GenericDialog"*. `GUI.newNonBlockingDialog(title, imp)` is a
**two-line body** and both readings stopped at the first line:

    if (Prefs.nonBlockingFilterDialogs && imp!=null && imp.getWindow()!=null) { … }
    else
        return new GenericDialog(title);                              // GUI.java:292

The else-arm returns the dialog PyFiji has built since #86, and its first conjunct is bit 12 of
`options2` — clear in the field's declaration, clear in ij1's own `defaultOptions`
(`Prefs.java:584` sets bit 1 alone), clear in the team's `prefs.options2=2`, and recorded clear
off the running Fiji. **All three rows now run and no mechanism was built.**

The general form is about the *asymmetry of the two errors*. `tools/claim_audit.py` catches a
gap that names something PyFiji has already built — 390 files, every ticket. Nothing catches a
gap that names a branch **ij1 never takes**, because the claim is about the fidelity target and
not about this repository. So the thirty-second caution has a partner: a census copied into a
file that does not own it goes stale, and *a refusal written from a reading of one branch is
never checked at all* until somebody tries to pay it. ADR 0014's *"the queue re-forms one class
deeper"* (#106's finding) therefore has a third case beside *works* and *re-forms*: **the queue
can hold rows that were never blocked**, and the only instrument that finds them is lifting the
row.

Two transcription gaps only the lift could find, both of which passed every test while wrong.
`ImageMath` had **no `set_n_passes`** — ij1's is empty (`ImageMath.java:512-513`), so it read as
nothing to transcribe, but `plugin_filter_runner._is_extended` asks for `show_dialog` *and*
`set_n_passes` because Python cannot see `implements ExtendedPlugInFilter`. Without it the
runner skipped `showDialog` entirely, and a 17-slice stack was filtered on one plane with the
**right digest for the wrong reason**. And `ImageMath.run` ignored the roi, so it multiplied
whole planes where the precondition sets `roi=32,32,16,16`. An empty method is what ij1 has; a
missing one changes the interface, and a cell that matches is not proof that the path to it did.
`docs/wayfinder/non-blocking-dialogs.md`.

**One hundred and thirty-second: a count printed beside a claim is only coverage if something
reads the count. Nothing audits a number.** [#141](https://github.com/aseeber/PyFiji/issues/141).
`tools/command_survey.py`'s `is_built` answered *"does this registration run?"* by asking the
**class** — `factory.__name__ not in REFUSALS` — and two ij1 classes dispatch on the argument:
`ij.plugin.Converter` is registered under nine `Image ▸ Type` labels and reaches the pixels on
two, `ij.plugin.Animator` under six `Image ▸ Stacks` labels and runs two. So **eleven rows read
as running and raise `NotTranscribed` when clicked**, measured by clicking each one, through four
tickets.

The docstring knew. It said, in capitals, *"AND IT OVERSTATES, FOR ONE CLASS, BY SEVEN ROWS"*,
cited `converter.BUILT_LABELS` as counting the overstatement, and called that
`measuring.md`'s rule — *say what was dropped where the output is consumed*. Which is the right
rule and the wrong application: the count sat in a docstring pointing at a tuple **no code read**,
in a file the reader of the count never opens, and `Animator` then arrived and did the same thing
under six more labels without anyone editing the sentence.

The general form is the asymmetry between the two kinds of claim this repository makes. `claim_audit
--check` walks 390 files and catches a **refusal** claim that names a mechanism PyFiji has built —
the hundred-and-thirty-first caution's shape. It cannot catch a **count** claim, because a count is
not a sentence with a subject it can resolve. So the sibling of ADR 0014's fifteenth caution (*an
inert entry that looks like coverage*) is: a number written down beside the thing it qualifies is
documentation, not an instrument, and the only fix is to put it in the path something executes.
`is_built` now takes the label and asks the owning module's `BUILT_LABELS`, every module registered
under more than one label declares it, and
`tests/test_command_registry.py::test_every_label_outside_built_labels_refuses_by_name` **clicks**
every label outside it.

**And the declaration is required rather than defaulted, which is the part worth copying.** A
default of *"all of `MENU_ROWS`"* would read a newly added label as built until somebody
remembered otherwise — silent, and the exact failure that happened. Required, a new label is
outside the tuple until its author puts it there and the test then demands a refusal from it. Four
of the six modules declare every label they register, so four of the tuples look inert; the pair
with the clicking test is what makes them claims. **Choose the spelling whose failure is loud, not
the one whose common case is shorter.**

**And what the fix made visible: the backlog has two shapes.** `an unbuilt arm` is a partition
bucket and deliberately **not** a refusal class beside `NotBuilt`, `NeedsMechanism`, `NotIj1` and
`NoFaithfulForm` (which is the fourth, and #151's — this bucket was the *tenth* when #141 added it
and is not the fourth of anything) — those name classes in `executer`, and this names a row whose class
is registered, transcribed, and raising from inside its own argument's branch. A `NotBuilt` row
needs a class nobody has read; one of these needs one more branch of a class already here with its
tests and its measured cells. Folding them would make the backlog's total right and its **shape**
invisible, which is the error being corrected rather than a nicety.
`docs/wayfinder/the-backlog.md`.

**Ninety-second: a harness that suppresses a prompt has answered it on the user's behalf. Ask
which answer, and write it beside the reference.**
[#144](https://github.com/aseeber/PyFiji/issues/144). `tools/command_effects.js` drives all 424
rows as `IJ.run(label, "path=<tmp>/o.tif")`, and its own header calls that *"the whole dialog
suppression"* — correctly, and that suppression is a **fork in ij1's own code**.
`Macro.getOptions()` answers a string under `IJ.run` and **null** under a click, because `Executer`
names its thread after the command (`Executer.java:47`) and `Macro.getOptions` gates on the thread's
name (`Macro.java:86-95`). So an invariant cell is evidence about one arm, and **174 of the 424
rows** record one arm of two.

The suppression is free for six of `GenericDialog`'s seven readers and not for the seventh, and
that asymmetry is the finding. `getNextNumber`, `getNextString`, `getNextChoice`,
`getNextChoiceIndex`, `getNextRadioButton` and `getNextText` all pass the widget's own text as
`Macro.getValue`'s default, so an absent key yields exactly what a click on OK yields — no fork.
`getNextBoolean` (`GenericDialog.java:1340-1354`) reads `cb.getState()` and then **throws it away**,
answering `isMatch(macroOptions, key+" ")`; `isMatch` skips any position preceded by `=`, so no key
of `path=<tmp>/o.tif` can match and **every checkbox of every dialog in the run read false**. That
is the general form of an instance found once and never generalised — `Set Measurements...`
recording all 24 of its checkboxes false. ADR 0014's own description of its instrument says *"every
`getNext*` reads out of the options string"*, which is true and reads as lossless.

**And the arm the reference took is a real click, which is why this is a ruling and not a
re-measurement.** `IJ.setupDialog`'s three conditions for `return flags` — options without
`stack `, `IJ.hideProcessStackDialog` true, and a user clicking **No** — are the same statement
(`IJ.java:1268-1285`). So the cells are the No answer, exactly, not half a behaviour. Measured
under `jjs` in seconds across ten arms with every arm predicted before it was driven: the reference's
arm returns `flags`, `stack` in the options returns `flags|DOES_STACKS` (which is what
`setupDialog` itself records when a user answers Yes, `:1280-1281`), and a **composite** image in
COMPOSITE mode returns `flags|DOES_STACKS` under the harness's own string — so the fork is
three-way and the third arm goes the other way.

**The reference already held the witness, and one row is what made it evidence.** Nine of the 424
rows record a `dlg=` from the dismisser and none is a "Process Stack?" dialog — an absence, until
`Open Next`'s `dlg=YesNoCancelDialog[…]` proves the dismisser can see one. The eleventh caution's
shape (*a control is only a control if something checks it*), met from the other end: the
measurement was committed and the control was missing.

**And the per-arm pass moved the count the worry rested on.** 90 rows sit on a class holding an
`IJ.setupDialog` site; **78** reach one with their own argument, the twelve that drop out are all
`ij.plugin.OverlayCommands` — whose site is in `flatten()` — and all twelve are invariant. Of the
78, **seven** are both invariant and ran, which is the entire population the `DOES_STACKS` question
can cost. The ticket feared 204. `docs/wayfinder/the-macro-fork.md`, and
`tools/macro_fork.py --check`, whose per-site **basis** column (`structural`/`arg`/`class-level`/`via`)
exists so the file-level bound is a column rather than a caveat — the first draft of that tool
attributed one `SimpleCommands` branch's checkbox to all 24 of its rows, which is the exact failure
it was written to fix.

> **CORRECTED by [#142](https://github.com/aseeber/PyFiji/issues/142): this note was wrong twice
> over, and #142 found out by trying to add the next number.** It claimed *"the highest number
> genuinely in use is eighty-sixth"* — `ninety-first` is defined at the *Consequences* of the
> [#138](https://github.com/aseeber/PyFiji/issues/138) block — and it then took `eighty-seventh`,
> which was **already defined** as *a mechanism measured against one alternative is a fact about
> the pair*. So the caution above was renumbered to **ninety-second**. Renumbering the
> eightieth-through-eighty-third block and its cross-references was
> [#184](https://github.com/aseeber/PyFiji/issues/184), and it is **done**: the capitalised block
> is the hundred-and-twenty-ninth through the hundred-and-thirty-second, `--next` chose the
> numbers, and the hundred-and-thirty-third caution is what the repair cost.
>
> **ANSWERED by [#159](https://github.com/aseeber/PyFiji/issues/159), and every count this note
> used to carry is deleted rather than corrected** — the eighty-sixth caution applied to the note
> that documents it, and the hundred-and-first's *make the number the output of something*. Run
> `python tools/caution_numbers.py`: it reads every heading spelling, prints the definitions, the
> distinct ordinals, the span, the duplicates and the **reserved** gaps, and `--check` goes red on
> a new one of any of them. **Use `--next` before writing a caution.** That single operation is
> what #142 got wrong, and it is the one every future caution performs.
>
> Two things the tool will not do, both on purpose. It will not **fill a gap** — numbering a
> caution into one retargets whatever cites it onto something it does not describe, and a pointer
> that resolves to the wrong thing is worse than one that dangles. **Five gaps were cited and
> [#183](https://github.com/aseeber/PyFiji/issues/183) paid all five off without filling one**: it
> gave three of them the headings their author had already numbered in prose, moved the other two
> onto fresh ordinals from `--next`, and left seven gaps that are dead numbers. And it did not do
> the **renumber**
> above; what it did was list every citation that resolves to two cautions, which was that job's
> oracle. #184 then read all twenty by hand, because a list of ambiguous citations says which ones
> are ambiguous and never which caution each meant — and the list was 18, two citation forms short
> of the population ([#215](https://github.com/aseeber/PyFiji/issues/215)).
>
> **The count was never the finding.** Three sessions read this file and got three answers — #142
> read 73 and #147 read 80 — and the gap between them is a parser lowercasing before matching,
> which sees `Eightieth` and `eightieth` as one definition rather than two. Those two figures
> survive the deletion above because each names a session and a reading, and the past cannot drift.
> What #159 measured is one layer out: **the numbers have readers, most of them in other files, and
> citations of five ordinals this file defined nowhere sat in dozens of them.** The worst was the
> *thirty-ninth*, which several modules, tests, findings docs and an ADR all cite and whose ordinal
> was a string this file did not contain once. A count of the definitions could not have seen any
> of it. **PAID OFF BY [#183](https://github.com/aseeber/PyFiji/issues/183)**, which found that 37
> of the 46 were right and the *heading* was three words short, and that the other nine had read a
> ticket tag as an ordinal — the hundred-and-thirty-sixth caution.
> `docs/wayfinder/the-numbers-and-their-readers.md`, and the hundred-and-seventh caution.
>
> **And the caution in it is about a hand count of the very thing it was numbering.** A file that
> numbers its own entries needs a check that reads the numbers, for the same reason
> [#141](https://github.com/aseeber/PyFiji/issues/141) gave: a count nothing reads drifts silently,
> and this one drifted five times before anything looked.

**Ninety-third: a ticket's size is the evidence it owes, not the rows it names.**
[#142](https://github.com/aseeber/PyFiji/issues/142). The backlog's ticket unit was chosen on rows
and shared files, and on those two axes a 75-ticket answer looked right — median four rows, no two
tickets editing one module. The axis nobody scored was the one [ADR
0014](docs/adr/0014-evidence-tiers.md):141 had already named in passing: *"at the specimen-dependent
tier a reference is per class."* Scored on it, **eleven of those 75 tickets owed between two and
eight purpose-built references each** — `Image ▸ Stacks @ specimen-dependent` reads as ten rows and
is eight references, against a landed precedent (#86–#95) of one class, one reference, one session
of six to nine sub-tasks. So eleven tickets were up to eight sessions and said so nowhere.

The generalisable form is not about tickets. **A unit of work is sized by the thing it must
produce, and a count of the work's *inputs* can be off by a factor of eight without looking odd.**
Rows are inputs; a measured reference is output. When the two disagree, the output wins — and if
the output is not a column somewhere, nobody will notice they disagreed. `tools/command_survey.py
--pane tickets` prints `ref` beside `rows` for exactly that reason, and `--check` fails when any
ticket owes more than one.

This is also the second time in three tickets that a *recommendation inside a ticket body* was the
thing that measured worst. #142 recommended `class × tier`, which computes to 96 tickets against
the 77 it was replacing, because 20 of the 30 classes it wanted to isolate hold rows at more than
one tier — splitting by tier re-fragments them. The thirty-second caution's shape, one level up: a
number that was reasonable when it was written goes on being quoted after the reasoning behind it
has been checked and failed.

**Ninety-fourth: a class ticket's cost is the number of subsystems its arms reach, not its rows
and not its lines.** [#147](https://github.com/aseeber/PyFiji/issues/147). `ij.plugin.SimpleCommands`
was the largest ticket in #142's queue and the worst tangle in the backlog: **24 rows, twelve
submenu paths, both tiers, 91 of the 147 shared-class group pairs.** It is 276 lines. Its longest
arm is 44 lines and most are under ten, so on rows and on lines it reads as a large-but-ordinary
transcription. **Four of the 24 rows landed.** The other twenty stop the moment they leave the
class, at eight different subsystems — a detached-process launcher, the macro interpreter, a live
`ResultsTable`, a non-image window, a modal message box, `ControlPanel`, the toolbar's macro-tool
slots, and the Script Editor — every one of which ADR 0014 counts as a mechanism and none of which
a command ticket may build.

The four that ran are exactly the four whose whole behaviour stays inside an `ImagePlus`. So the
predictor is neither size nor complexity: **it is whether the arm's last call is still in the
class.** That is readable in about ten minutes from an `else if` chain and is invisible from the
menu, from the row count and from `--pane tickets`. A ticket author sizing one of the 79 class
tickets should count the *distinct destinations* of the arms before anything else.

The ninety-third caution's shape again with a different input, and the pair is the useful form:
rows are inputs, references are output, and **reach is the third axis** — how far out of the module
the work has to go before it can finish. A count of any one of the three can be right while the
other two are off by a factor of five.

Two corollaries this ticket had to state because its own acceptance criteria assumed otherwise.
**A refused row stays in the backlog** — `command_survey.is_built` is `False` for all three of ADR
0018's refusal classes, so lifting a row from `NotBuilt` to `NeedsMechanism` changes its bucket
inside the backlog rather than removing it, and the class's queue line shrinks instead of
disappearing. So *"one owned module"* and *"one fewer ticket in the queue"* are different
deliverables, and a class ticket should be asked for the first: **no row answering with the class
name.** And **paying the biggest mechanism does not empty the queue behind it** — #158 serves seven
of these twenty rows and thirteen stay exactly where they are, which is ADR 0014's own #106
prediction measured on one class instead of across a map. (#158 landed and thirteen did stay; only
**four** of the seven left, because three were behind two mechanisms at once. See the
hundred-and-sixth caution — rows-gated is an upper bound.)

**Ninety-fifth: a shared resource is a set, not a bucket, and a serialisation you have not named
is one you are relying on by luck.** [#149](https://github.com/aseeber/PyFiji/issues/149). This
desktop has **two** locks — a running Fiji's singletons and the interactive desktop — and the first
draft of the census gave each instrument one of them. Four instruments hold **both**
(`menubar_fiji.js`, `menupopup_fiji.js`, `roi_popup_reference.js`, `menutree.py --drive`: they open
a real menu *inside* a running Fiji), and a one-bucket model files them under `desktop`, after which
a reader correctly concludes that a Fiji-side sweep may run beside them — which is exactly the
collision the lock was written to prevent. **The moment one resource can be held together with
another, the model has to be a set.**

The second half cost four launches. A **third** serialisation existed and nothing here had named
it: ImageJ2's `SingleInstance` writes `%TEMP%\ImageJ-<user>-<n>.stub`, and a launch without
`--allow-multiple` hands its arguments to whatever that proxy points at. It was only visible
because the recorded launch line put `--allow-multiple` and `--run` *after* a `--`, where
`net.imagej.Main` ignores one and warns about the other — so the command in `measuring.md:17` and
in **26** instrument headers started an interactive Fiji that ran nothing and never exited. From
outside: a launch that took four minutes and left an empty output directory, indistinguishable from
a measurement that ran and found nothing. **A recorded command line that does not work is worse
than none, because it is copied.** The general rule is the reason `tools/fiji_locks.py --check`
exists: put the launch behind one launcher, then fail on every copyable command line in the repo,
because a correct incantation kept only in prose is one paste away from being wrong again.

The cheerful half: `ij/Prefs.java:411-419`'s `// look in current directory` **holds**, measured
under `jjs` and under a real launch, so a Fiji-side agent gets its own `IJ_Prefs.txt` by running
from its own directory and `Prefs.getCustomPrefsPath()` is the one-call witness. The same mechanism
is a footgun — `F:\PyFiji` is every tool run's cwd, so a stray `IJ_Prefs.txt` at the repo root
would silently become the file every instrument reads.

> **CORRECTED by [#160](https://github.com/aseeber/PyFiji/issues/160): the middle paragraph above
> is wrong, and the ninety-sixth caution is why it survived a whole ticket.** The `--` changes
> nothing — the launcher discards it and keeps parsing, so five spellings of that command line
> produce one identical `javaw` invocation, and both the condemned form and its replacement launch
> the script and produce the reading. `--allow-multiple` is decoration in *every* form: it never
> reaches the JVM at all, so `SingleInstanceArgument` always tries the RMI handoff, and a stub whose
> owner is dead costs a stack trace and nothing else. What is left standing is the first half (the
> lock model is a set), the third serialisation as a *named* mechanism, and the rule about copyable
> command lines — which keeps `--check` for the better reason that a raw launch bypasses the pid
> lock however its arguments are spelled.

**Ninety-sixth: a fix that lands beside three others is not a measurement, and the tool you are
measuring will usually answer for free if you ask it instead of running it.**
[#160](https://github.com/aseeber/PyFiji/issues/160). Four launches, three real causes — a
`ReferenceError` on line one, an empty environment variable that made an output path
drive-relative, and a single-instance stub — plus a fourth edit that changed nothing. All four went
in together, the sequence ended green, and **the edit with the tidiest story took the credit**,
became a correction in `measuring.md`, was propagated to 26 instrument headers, and was written into
this file as a caution. Nothing distinguished which change mattered because nothing was varied one
at a time. When several fixes land together, the causal claim is a *hypothesis*, and it wants the
same one-variable discipline as any other reading — ADR 0014's deliberately-disagreeing specimens,
applied to your own debugging.

The cheap half is the more useful half. `ImageJ-win64.exe --dry-run` prints the java command line it
*would* run and exits: two seconds, no JVM, no lock, and it settles the entire question. Two tickets
spent six Fiji launches on an argument-parsing question the parser answers directly, because a
launcher looks like something you run rather than something you interrogate. **Before measuring what
a tool does, check whether it will simply tell you** — and note that this is the thirty-second
caution's shape moved one level out: not *a number nothing reads*, but *a behaviour nobody asked
about*.

**Ninety-seventh: a measurement that can only come out one way is not a measurement, and a
population rule written by hand will omit whatever was added last.**
[#161](https://github.com/aseeber/PyFiji/issues/161) asked which of the Fiji-side instruments need the
session they book, ran all of them without it, and answered **three** — so the queue is shorter by
three and the hoped-for fan-out is not there. Both halves of the caution are about how nearly it
answered something else.

The sweep leaves `build/` alone and searches it for what the run produced, and `build/` holds the
*last launch's* output, which of course matches the committed table. Without a modification-time
filter every instrument would have read `reproduced` — not a wrong number in a suspicious direction
but **exactly the result the ticket was hoping for**, and it would have been written up rather than
checked. The test to apply is not *is this plausible* but **what would this look like if the thing
under test did nothing at all**; if the answer is "the same", the instrument is measuring itself. Two
sibling errors in the same sweep were caught the same way: a guard that read header comments refused
eleven instruments on the strength of a sentence, and re-pointing a `build/` path that turned out to
hold *input specimens* took the inputs away and made a reproducing instrument read as differing. **A
path an instrument names is not necessarily a path it writes.**

And the population: `fiji_locks.instruments()` was *every `*.js`, plus the `*.py` files named in
`DESKTOP`* — so `prefs_isolation.py` and `launch_forms.py`, which each take `Lock("fiji-session")` and
launch Fiji, were **not in the census at all**. Both were written by the two tickets that built the
lock, which is how a hand-written population ends up excluding exactly what it was written to
describe: each ticket added a launcher and neither asked whether the census it had just extended could
see it. Derived now, off the lock the file takes. **When a rule enumerates its own subjects, the newest
subject is the one it is missing.**

**Ninety-eighth: the machinery around a measurement is not the measurement, and when it fails it
fails as if the measurement had.** [#162](https://github.com/aseeber/PyFiji/issues/162). Two ways one
instrument nearly ate its own answer, neither of them about Fiji.

A **precondition built on a guess**: the arm polled for a new single-instance stub as its
readiness signal and gave up after 240 s, because an interactive Fiji does not write one. The failure
arrived as a *timeout* — which reads like *this cannot be measured* rather than *the readiness signal
was wrong* — and it arrived with a tidy explanation to hand: the stale stub is marked read-only, so
surely a new Fiji could not overwrite it. **That explanation turned out to be true and still wrong.**
The read-only bit does block a rewrite — measured, `stubs_from_launch` 0 with the stub present and 1
with it shelved — but the holder was never going to write one either way, so it explained a fact that
was not the question. *A true statement that answers the wrong question is the most expensive mistake
available*, because nothing contradicts it. What dislodged it was a second condition asking what the
reading looks like with the read-only bit gone. Make the guess an *observation* and the arm still runs;
make it a precondition and a wrong guess looks like a wall.

A **cleanup that can raise**: the same arm shelved the stubs and restored them in a `finally`, which
hit a read-only file and threw — discarding a reading that had already cost two Fijis and had already
succeeded. **A `finally` that can fail will throw away the result it was protecting.** Cleanup
reports; it does not raise.

The cheerful half, and it closes a gap rather than opening one: **an operator's own Fiji does not
steal a launch's arguments.** `SingleInstanceArgument.supports()` really does send them before
deciding, but an interactive Fiji never registers the stub that names an address, so there is nothing
to reach — measured with a stale stub present and with every stub shelved. The stub is written by a
`--run` launch, and a `--run` launch is exactly what the pid lock already serialises, so the gap #162
named is empty. `--launch` and `--check` therefore **note** a running Fiji rather than refusing:
refusing would block a legitimate launch on a `tasklist` reading, for a hazard this configuration does
not have.

**Ninety-ninth: when a transcription cannot express an identity, name the rule that stands in for
it — at the line, not in a doc.** [#154](https://github.com/aseeber/PyFiji/issues/154).
`PlugInFilterRunner:122-123` calls `resetBinaryThreshold` on the processor it captured before the
filter ran, and whether that call reaches the *image* depends on whether the two are still the same
object. ADR 0007 gave PyFiji no such object: `ImagePlus.processor()` builds a fresh frozen `Plane` on
every call, so ij1's identity does not exist here at any level. What does exist is the plane **store**,
whose only two mutators are the only two ways ij1's processor goes detached — so
`imp.planes is store_at_capture` is the aliasing expressed as a rule.

Two things follow, and both are the caution rather than the mechanism. **The rule's soundness is an
argument, so it gets written where a reader of the line will find it**: a filter that detached ij1's
processor any other way is covered, one that kept the store while replacing the processor would not
be, and no such path exists in ij1 because `ip` is rebuilt *from* the store rather than held beside it.
And **a rule standing in for an identity needs a control**, or it can be replaced by a constant and
nothing notices: hardcoding *always reset* passes one of the two specimens and hardcoding *never
reset* passes the other, and Fiji recorded one of each. Five of that row's six cells survive either
literal.

The ticket's own two candidate answers were *a guard* or *a per-slice threshold home, which is an ADR
0007 amendment*, and it leaned to the second as possibly cheapest-in-the-end. **The second could not
have worked** — it relocates the pair and leaves the identity exactly as unexpressible — which is the
general shape worth keeping: *before pricing an amendment against a workaround, check the amendment
buys the thing.*

The cheerful half: **ADR 0014's discount was finally priced on a row whose cells were measured**, which
is [#146](https://github.com/aseeber/PyFiji/issues/146)'s unanswered second question. 38 mutants, and
the six committed cells alone kill **25**. The other 13 are click-path and mechanism behaviour — the
population #144 said an invariant cell does not cover — and two of them were tests that could not
fail. One more deleted code instead: an explicit display-range reset that a fresh `Lut` already
produces through `ByteProcessor`'s own field initialiser. *Two spellings of one rule, and the redundant
one was the one that looked load-bearing.*

**An instrument that reads a default by running the code that consumes it can only see the defaults
that code has not already overwritten.** [#155](https://github.com/aseeber/PyFiji/issues/155). The
question was *what does a click's dialog answer*, and ij1 has an instrument for exactly that: with
the `Recorder` open, `GenericDialog.getNextBoolean` writes down the checkbox's state before
discarding it for the macro answer (`GenericDialog.java:1343-1345`), so the macro it produces **is**
the default each widget carries. It works, and 92 rows were re-driven with it. **What it reads is the
`addCheckbox` default and not "what a click would have found"** — on the macro arm the dialog is
disposed unshown (`setVisible(true)` is `!macro`-only, `:1568`), so no click occurs and
`recordCheckboxOption` reads `cb.getState()`, which is still whatever `addCheckbox` stamped (`:562`).
The two coincide unless the plugin seeds the widget differently on the two arms. It is also blind in
three places, and none of the three is a property of a row:

* **The answer can be recorded below the branch that returns.** `IJ.setupDialog`'s two
  `Recorder.recordOption` sites (`IJ.java:1287,1291`) are *after* its `macroOptions!=null` early
  return (`:1263-1268`), so under the door every reference cell was measured through, neither can
  run.
* **The recording can be gated by a flag set after the read happens.** `showDialog()` under macro
  options calls `dispose()` and only then assigns `recorderOn` (`:1509-1512`); `dispose()` runs
  `finalizeRecording()`, which is where a filter's `dialogItemChanged` is invoked (`:1943-1951`,
  `:1573-1590`). So a filter that reads its input only there records nothing — under a click the
  order reverses. **Narrower than the family, and the measurement is what said so:** a plugin that
  re-invokes its own listener *after* `showDialog` records anyway, from `:1511` with the counters
  already reset (`MaximumFinder:147,151`, `Binary:71,77`), and only the ones that do not re-read
  lose their options (`RankFilters`, `GaussianBlur`, `Grid`).
* **The row can clear the default before the widget is built.** `Thresholder:69` forces
  `useLocal = false` on its `IJ.isMacro()` arm and `:76` then builds the checkbox from it, while the
  `!IJ.isMacro()` arm at `:60` seeds the same widget from `staticUseLocal` (declared `true`). So the
  sharpest fork in #144's population is invisible to the one thing that could have read it — and
  the instrument would report `false` there *even if the options string said `calculate`*, silently,
  because `:91-96` have already made `commandOptions` non-null and the placeholder arm at `:1266` is
  skipped.

So the rule is a question to ask of any recorder, before believing it: **where is this default
*assigned*, relative to where the widget is *built* and where the value is *read*?** Three different
answers, three different blindnesses, and all three were readable in the source once the measurement
said the instrument was quiet.

**And the same launch measured the cell that made it worth doing.** `Make Binary`'s click supplies
`black`, so `Prefs.blackBackground` is true for the length of the conversion and
`Thresholder:246`'s guard fails on both disjuncts — `ip.invertLut()` is never called. The committed
invariant cell records a LUT inversion **a click does not perform on this install**, which is
[#154](https://github.com/aseeber/PyFiji/issues/154)'s reading turned into a measurement from the
other side.

*(No ordinal. The numbering above is [#159](https://github.com/aseeber/PyFiji/issues/159)'s subject
and its own note says not to hand-count it a fourth time.)*

**Before concluding an instrument is blind, look for a run of it that was not blind.**
[#148](https://github.com/aseeber/PyFiji/issues/148). Six rows of `command-effects.tsv` whose code
path is `IJ.showMessage` recorded no `dlg=` term, and the obvious reading was that the harness's
dismisser has false negatives for `MessageDialog` — which would have weakened
`tools/macro_fork.py`'s load-bearing claim that *"the dismisser demonstrably sees a
`YesNoCancelDialog` when one appears, and it saw none for the 78"*. It does not. `build/cef/` holds
the effect reference's **own earlier runs**, and `About This Submenu...` reads
`dlg=MessageDialog["About Plugins" Submenu]` in *both* `smoke2.tsv` and `smoke3.tsv`, at 202/104 ms
and 169/189 ms, where the committed cell is empty at 2155/1083 ms. `Fonts...` reads
`wins=Results>Results|Fonts` in `run2-prefsdrift.tsv` on pass **b** only. The term works; the
committed cells are run-order artefacts. Three tables, already in the tree, and nothing had ever
diffed them against the committed one — **the instrument's own discarded runs are a control, and a
control nobody joins is the sixty-ninth caution in a new place.**

Two smaller ones from the same ticket, both about a check rather than a measurement. **A flag
assigned by reading is short by however many rows the reader did not think of**: ADR 0014's
`NO INSTRUMENT` names 12 rows and the same standard measured over the whole reference finds 14 — the
two it missed are `Copy to System`, which writes the OS clipboard, and `Cache Sample Images `, which
spends 5.9 s downloading every sample. And **a planted `--check` case that asserts only an exit code
is not a test of the guard it names**: five of this ticket's mutants survived because a *second*
guard produced the same exit code, which is [#155](https://github.com/aseeber/PyFiji/issues/155)'s
isolation lesson arriving at five times the scale. Assert the sentence.

**A row's class naming a mechanism is not the row waiting on it, and there are three separate
ways that goes wrong.** [#150](https://github.com/aseeber/PyFiji/issues/150), which ranked map
[#140](https://github.com/aseeber/PyFiji/issues/140)'s remaining mechanisms by scanning ij1's
source per class, then measured the scan. It is **blind through a helper** — `Writer.java` has no
mention of `SaveDialog` and its eleven `File ▸ Save As` rows reach it at `FileSaver.java:73`, so
the mechanism gating *"no image can be saved"* was invisible to a scan for its name. **A mention
is not a gate** — 276 backlog rows name the modal-message family and 250 of them name only
`IJ.error`/`IJ.showMessage`, a notice on a *failure* arm that `ij.Ij.error` already answers by
storing `lastErrorMessage` and logging. **And a class over-counts the arm** — `Options` backs
seven rows and one reaches its `showMessageWithCancel`; `ContrastAdjuster` backs three and *none*
do, because both its sites are `case APPLY`, a button inside a window that has to exist first. The
table's largest entry read 263 rows and is one unconditional click arm. The three failures pull in
different directions, so they do not cancel and an average of them is not a number either.

**A refusal that names a mechanism is a measurement; a scan that finds a mechanism is a guess.**
The same ticket, stated as the thing to do instead. A row that refuses by name has had its arm
read *once*, by whoever transcribed it, and what it waits on is recorded where the row lives — so
ranking those needs no scan and no judgement. `tools/command_survey.py --pane mechanism` prints
that ranking. What it cannot see is every row nobody has transcribed, which is most of them, and
saying so is the reading's job rather than a caveat somebody adds later.

**A silent divergence is invisible to every ratchet this repo has, because there is no refusal to
audit.** #150 again, and the instance is `maximum_finder.py:604-616`: the condition is
transcribed, `IJ.showMessageWithCancel` is a declared absence, and the row *proceeds* with
`use_min_threshold` cleared — where ij1, on the first invocation of a session, asks and takes a
Cancel as a veto. `claim_audit`, `MECHANISM_GAPS` and the per-arm ratchets all look at refusals;
none of them can see a row that quietly does something else. Twenty-seven rows' arms were read for
this ticket and exactly one was this shape
([#167](https://github.com/aseeber/PyFiji/issues/167)) — which is a count of one out of
twenty-seven, not a count of one in the tree.

**A mutant that survives because a test asserts the code is order-independent is the assertion
holding, not a gap — but only if the equivalence is declared and re-checked.** #150's mutation
script separates `EQUIVALENT` from `MUTANTS` and fails if a declared-equivalent mutant is ever
*killed*, which is the direction that wants noticing: it means the two vocabulary patterns have
started to compete and the order has become load-bearing while nobody was looking. Deleting the
mutant instead would have lost that alarm.

**One hundredth: a cache keyed on *"have I answered this"* cannot notice the question changed.**
[#151](https://github.com/aseeber/PyFiji/issues/151). ij1 asks `Menus.getCommands()` at **click**
time, so a mechanism that retargets an entry is followed for free. PyFiji keeps a second structure —
`executer.COMMANDS`, read at click time but **written** at registration time — and
`register_menu_rows`' guard was `label in COMMANDS`, which answers *"has anything registered this
label"*. That is the right question for a row that **runs** and the wrong one for a row this loop
refused: `MenuRefresher.overrideCommands` retargets two entries at `sc.fiji.compat` *after* the
refusals were written, and both went on naming ij1's class for fifty-odd tickets. ADR 0018's #76
addendum says those rows *"changed a class rather than adding one"* — true of the menu tree, false
of the registry, and nothing compared the two.

**The premise the guard rested on was a sentence nobody re-read.** `ui/main_window._build_menus`
says the registration is needed because *"the command table was empty at import"*. It is empty of
what an **install** adds and holds ij1's own **416** entries, so 416 refusals are already written
before the first mechanism runs. A comment that explains why a stale value is safe is the
seventy-fourth caution's shape again: it gets quoted rather than checked.

The fix is one predicate, not two `put`s — `REFUSED_FROM` records the entry each refusal was read
from, so the registry becomes a function of the table rather than of when it was read. **And that
is the caution's real payload: it corrected a third row nobody had looked at.**
`Plugins ▸ wrmtrck ▸ Stack Deflicker` enters as `wrmtrck.Stack_Deflicker` and Fiji's script service
then replaces the entry with `script:wrmtrck/Stack_Deflicker.java`; PyFiji had been naming a class
the running Fiji does not use for that row, and the inventory had said so since #65. A two-row
patch would have shipped with it still wrong. *When two structures can disagree, fix the thing that
lets them, not the instances you found.*

The corollary for the tests: **a record that describes another structure has that structure's
lifetime.** `conftest._fresh_menu_bar` restores `REFUSED_FROM` beside `COMMANDS` because a copy of
the record that outlived the registry claims rows the registry no longer holds — found as the
invariant *"every recorded label is a live refusal"* failing in the full suite while every module
passed alone, which is the same way #71 and #74 found their three resets.

**One hundred and first: a count in prose is unfalsifiable by construction, so do not write one —
and where you must, make it the output of something.**
[#152](https://github.com/aseeber/PyFiji/issues/152) asked for a check on stale prose counts. The
answer is that there cannot be one, and it is measured rather than argued. The tightest honest rule
available — a number inside the `#:` block that **owns** a module-level sized collection, against
that collection's live `len()` — finds **710 disagreements over 132 blocks, of which 2 are real**.
The other 708 are numbers that count nothing: `(237,237,237)`, `609` px, `ADR 0001`, and the
ordinary English *"one tuple"*, *"all three"*. That is `claim_audit.py`'s stated failure mode with a
figure attached: a check that flags them all gets switched off, which is worse than none.

**And the rule cannot be sharpened into correctness.** `fiji_hooks.py:137` says *"three
label-to-class pairs"* over a block binding `PLUG_IN_INSTALLER` (one pair) **and** `OVERRIDES`
(two). The count is right, it is the count of their union, and no `len()` in the file equals it. A
rule that keeps that one has to read which noun the number counts — which is the whole problem, not
an edge of it. Every escape (a curated name list, a per-site allowlist, a magic comment) is an
authored table saying *"this number means that value"*, which is the claim restated in a second
place: `claim_audit.py`'s shape 2, refused there for the same recursion.

**The habit, in two sentences.** *Do not write a count next to a value that can be read* — say
"read it off `len()`" and stop. *Where a number must be written, make it the output of something*,
because a count in a `--check` report is re-derived every run and a count in a docstring is
re-derived never.

**Disclaiming a number is not the same as not writing one down**, and this is the caution's sharp
end. `executer.OPEN_SAMPLES_GAPS`' comment says in capitals to read the count off `len()` and lists
the five times it had already drifted — and a parenthesis three paragraphs above it said *"18 now"*
through the **29 commits to that same file** after #60 emptied the table. The most careful prose in
the repository about this failure contained it.

**What *can* have a check is a count with an oracle, and the kind that has none is the kind about
ij1.** *"ij1 has ~40 `Roi` subclasses"* stood in **eight** files for a year because no expression in
this repository evaluates to 11 — the hundred-and-thirty-first caution's asymmetry (a claim about
the fidelity target is not a claim about this repository) applied to numbers instead of refusals. It
has 11. `tools/class_census.py` reads the jar's own bytes for the hierarchy, in pure Python and with
no JVM, and its rule is the one shape that survives the 710: **do not scan prose for numbers — pin
the number, and check the sites you authored for it.** An authored `CLAIMS` table, both directions
asserted, exactly as ADR 0018 §2 did for `NO_FAITHFUL_FORM`. The cost is that a ninth site quoting
the number is unchecked until somebody adds a line, and the benefit is no false positives at all.

A last corollary, from a query written *while* fixing this one: **a count is also a claim about the
population it counted over**, and that half is the half nobody writes down. The frame-row split here
read 427 rows where the document said 436, which looked like a document disagreeing with a tool and
was `kind == "item"` silently dropping nine `checkbox:*` leaves. `docs/wayfinder/the-stale-count.md`
is the working.

**One hundred and second: a comment saying what a row waits on is a copy of a table, and the
table is one import away.** [#153](https://github.com/aseeber/PyFiji/issues/153) restored five
prose claims that were true when written and false when found, and swept for their live
siblings. **Fourteen defects, and five of them were one sentence.** *"needs `GenericDialog`"*
stood in `animator.py`, `calibration.py`, `opener.py`, `ui/stack_window.py` and
`tests/test_stack_window.py` for three weeks after
[#37](https://github.com/aseeber/PyFiji/issues/37) built it — five files, one menu row, and one
of the five sat **eleven lines above an assertion that already named `Animator.run`**. This is
the sixty-ninth caution's mechanism with a count on it: a comment about a class's behaviour,
placed anywhere but where the behaviour is, is a copy, and copies move apart.

**The checkable form is the row, not the module, and not the class.** #153 expected each module's
own refusal messages to be the oracle; they are not, because #143 moved the *reasoning* into the
modules and left each claim wherever a reader would want it. What is checkable is one sentence —
**a named row cannot need a mechanism unless a live refusal table says so** — and
`tools/claim_audit.py`'s row gate is that sentence, with `MECHANISM_GAPS` derived from the
modules' own `MENU_GAPS` so nothing is edited when a gap opens or closes.

**Two things a reader of this caution owes the tree.** *Name the part you mean*: **a `def` whose
whole body is a `raise` is not a transcription**, so *"wants `AutoThresholder`"* reads as a claim
about seventeen algorithms nobody wrote and *"wants `AutoThresholder.getThreshold`"* is answerable.
And *strike rather than retype*: a correction quotes what it retires, and a findings document is a
**record of a moment** — `docs/wayfinder/gaussian-blur.md` keeps the paragraph #145 falsified and
says so above it. A check that demanded those be current would be demanding the record be
destroyed, which is why the gate reads the `~~…~~`, the `>` and the parenthesis before it judges.

**And the honest half: the verb is where this leaks.** *"goes through"*, *"shows"* and *"is
expected to"* each carried a defect here and none is gated, because they are how this repository
describes **ij1's** control flow rather than PyFiji's owed work. Three of the fourteen came from
one-off sweeps instead — a rule can be unusable as a gate and productive as a single human read,
which is the hundred-and-first caution's split arriving a second time.
`docs/wayfinder/the-claim-and-the-row.md` is the working.

**One hundred and third: a populated cell is what an audit trusts, so the reference's worst cell is
a full one.** [#156](https://github.com/aseeber/PyFiji/issues/156) asked whether the twelve rows
whose effect leaves the JVM can be measured, and the instrument is refused by the JDK rather than by
this desktop: a real `SecurityManager` — Javassist builds one, so the missing `javac` is not the
obstacle — records `checkExec(cmd=rundll32)` and `AWTPermission showWindowWithoutWarningBanner`.
**The hook sees that the process left and never where it went.** A census cannot help either:
`Desktop.open` on a folder Explorer already shows spawns nothing at all, so the seven rows a census
would be built for are invisible to it. The rule is therefore that **a row whose effect leaves the
JVM closes on the argument it hands the boundary, resolved at build time from the accessor the row
itself calls** — never recorded as a cell, because `IJ.getDir("plugins")` and `"temp"` are constants
of this install and this machine, and a committed cell holding them expires when the install moves
and blames PyFiji for it.

**The finding is a row the flag never had, and it was hiding inside a cell that was full.**
`File ▸ New ▸ System Clipboard` reads the **operating system's** clipboard and `Edit ▸ Copy to
System` writes it, while `reset()` clears only ij1's internal one — so one row of the run fed
another through a channel nothing watched. Both cells record `img.px=…>ef51ed10`, and reproducing
`getTransferData` through the harness's own digest shows **specimen A's cell holds specimen B's
pixels**; B's reading reproduces bit for bit, which is the control that makes A's `3cbc0a77` a
reading rather than a guess. Its `invariant` tier *is* the contamination, and `invariant` is the
tier that says no new measurement is needed. Both audits were blind for the same reason:
`empty_cells.py` looks only at empty cells, and `noInstrument` names two classes by hand.

**And the general form is that a flag needs a query beside it and the query needs the flag beside
it.** ADR 0014:675 asked for the query; `tools/outside_jvm.py` is it, reading **ij1** for the four
device doors rather than re-reading the rows — 93 candidate rows over 9 classes narrowed to 14.
Against the authored ruling it **disagrees in both directions**: the query has the clipboard row
nobody flagged, and it cannot see `Cache Sample Images `, whose door is a write outside the working
directory and therefore has no pattern at all. Each caught what the other missed, so neither
replaces the other, and the fifth door is declared with a standing instance rather than left looking
covered. `docs/wayfinder/the-door-and-the-argument.md` is the working.

**One more thing a reader owes this tree, and it is about tickets rather than cells.** A ticket
number written into an asset as a discharge is an assignment nobody reviewed: #156's body asks about
twelve rows and `empty-cells.tsv` had made it the owner of **thirty-nine**, across fifteen instrument
groups and several launches. Check what an asset has assigned to a ticket before sizing it.

**One hundred and fourth: a check that pins a partition cannot see a row change basis inside it.**
[#157](https://github.com/aseeber/PyFiji/issues/157) fixed a scan whose dispatch gate hardcoded the
variable's name as `arg`, so `ij.plugin.Commands` — which spells it `run(String cmd)` — read as
having no argument gate at all, and all eight of its methods as reached by all ten of its rows.
**Ten `(class, row)` pairs moved and not one verdict changed.** The six-bucket partition the check
asserts is over *rows*; the defect lives in a column those rows carry. The only clause that noticed
was the asset digest, and a digest says that *something* moved, never what — so the reachability
basis is now pinned per attribution, one dict read by both the tool and the test. **Match the
granularity of a ratchet to the granularity of the claim**, or the ratchet is a re-pinning ritual.

**And reading a name off a signature turned out to be two rules rather than one.** ij1 also stores
the argument in a field: `ij.plugin.filter.ImageMath` takes it in `setup(String arg, ImagePlus imp)`
and dispatches on `this.arg` from `showDialog`, so the obvious fix — read the signature of the
method you are scanning — would have *widened* nineteen rows, the direction the tool exists to
narrow. A **local** of the same shape is deliberately not a dispatch name, because a spurious gate
narrows reach and narrowing is what lets a fork hide. `docs/wayfinder/the-macro-fork.md` §10.

**One hundred and fifth: one cell can hold a finding and a prescription that contradict it, and the
prescription is what gets read.** [#158](https://github.com/aseeber/PyFiji/issues/158). Its own body
asked for *"one mechanism that spawns a detached process and does not wait"*, and every clause of
that is wrong on the platform this project targets: the seven `File ▸ Show Folder` rows leave
through `Desktop.open` and spawn nothing — the `Runtime.exec` beside it is inside
`if (IJ.isLinux())` — while the five `BrowserLauncher` rows **block** on `process.waitFor()` with
ij1's own reason in a comment above the line. The wording came from `empty-cells.tsv`, whose
discharge for those five asks PyFiji to assert *"the no-wait property"* four fields away from an
evidence column that says *"blocks on it (:98-100)"*. **A cell is not one claim.** When an asset's
prescription and its evidence disagree, the evidence is the half that was measured — and a ticket
written from the other half inherits the error with a citation attached, which is what makes it hard
to see. `docs/wayfinder/two-doors.md` §2.

**And an unbuilt row's argument is checked by nothing, which is where the one wrong URL lived.**
`Help ▸ Dev. Resources...` was registered on a host ij1 does not use, with a citation to a line
that says nothing of the kind — while `ij1/ij.py`'s constant, `command-inventory.tsv` and
`empty-cells.tsv`'s own margin all had it right. Nothing was red because the label, the path and
the class were correct and **no code read the argument**: for a row whose effect leaves the JVM the
argument *is* the whole observable, so the one fact it has was unasserted and wrong at once. The
check is PyFiji's command table against the measured inventory **entry for entry** — 416 labels,
two expected disagreements named — and 412 other rows got it for free.

**One hundred and sixth: a mechanism's rows-gated count is an upper bound on what paying it frees.**
A row can be behind two mechanisms and a table keyed by label counts it once, so it changes queue
instead of leaving. #158 freed **four** of the seven rows its gap named; the other three needed a
second thing as well, and their refusal had named only the launcher — true, and misleading, which
is the shape a single-mechanism gap sentence has whenever a row waits on two. What each of them
waits on now is `executer.MECHANISM_GAPS`, and this sentence deliberately does not copy it:
`tools/claim_audit.py` reported the first draft of this paragraph, which did.
[#150](https://github.com/aseeber/PyFiji/issues/150) ranked all 38 mechanisms by this figure.

**A related exception to the hundred-and-first, and it is worth the sentence.** #152's lesson is
that a count written in prose is unfalsifiable, so *"there is no general check"*. A citation that
names a line **and** a value in the same statement is the exception: `add_plug_in_item(menu,
"Close", …)  # :131` can be checked by asking whether `Menus.java:131` contains `"Close"`, and
**55 of `menus.py`'s 58 such comments fail it** — 39 off by one, 16 by two, all of it one
mis-anchored line propagated forward through a hand-maintained sequence.
[#182](https://github.com/aseeber/PyFiji/issues/182) owns it. Write the check where the claim
carries its own oracle.

**One hundred and seventh: a number's readers are its cross-references, and counting the definitions
says nothing about whether they resolve.**
[#159](https://github.com/aseeber/PyFiji/issues/159). This file numbers its own cautions, three
sessions had counted them and each got a different answer, and the argument about *which count is
right* ran for three tickets. What none of the counts could see is that the numbering is a
**repo-wide index** — most of its citations are in other files — and that citations of five
ordinals this file defined nowhere sat in dozens of them. The *thirty-ninth* was cited by modules,
tests, findings docs and an ADR while its ordinal was a string this file did not contain once — the
heading said *a line can be redundant in the original* and stopped, which
[#183](https://github.com/aseeber/PyFiji/issues/183) repaired by adding the ordinal its author had
already used in prose. A count audits the **definitions**; the defect was in the **pointers**, one
layer out, and the two disagree without either being stale.

Generalise past cautions: wherever something here is identified by a number a human assigns — an
ADR, a caution, a `# :NNN` line citation — the check worth writing is *does every use resolve to
exactly one definition*, and it is never the check anybody writes first. The exception above is the
same rule on the other numbering scheme: 55 of `menus.py`'s 58 line citations resolve to the wrong
line. And a weaker half worth one sentence, because it caught this ticket: **a hand-written spec for
the instrument that replaces a hand count goes stale exactly like the count did.** #159's body asked
for a parser over *"both heading spellings"* and the file had three, the third one holding every
entry from the hundredth on — including two written the week the ticket was read.
`tools/caution_numbers.py` answers both sides, and pins the figures in its own docstring whose
movement would be a finding rather than all of them, which is the same rule one turn down.
`docs/wayfinder/the-numbers-and-their-readers.md` is the working.
**One hundred and eighth: a comparison is a reading of the variable you meant only if the two
sides differ in nothing else, and "nothing else" includes how many times the code has already
run.** [#163](https://github.com/aseeber/PyFiji/issues/163). ADR 0014's evidence tier is
*measured*: drive a command against two deliberately-disagreeing specimens and ask whether the
observable differs. The harness drives pass a then pass b in one JVM, so pass a is a row's **first**
invocation there and pass b is its **second** — and a command whose first invocation opens a
singleton dialog, creates a preference key or fills a static cache therefore differs between the
passes for a reason that has nothing to do with the specimens. Rows of the committed reference are
tiered `specimen-dependent` on that, and a tier is what decides whether a ticket owes a
purpose-built reference, so the reading was being *charged* as well as believed.

Three things generalise past the tier, and the third is the one that keeps catching people:

* **A control that isolates the cause does not supply the corrected reading.** The four rows'
  `again` pass drives the same specimen twice, which proves the invocation count is the cause — and
  it holds that count at *second*, a state a click on a fresh install never has. Three of the 2×2's
  four cells exist and the missing one is the one the answer needs. So the honest verdict is
  **unlicensed**, not *known to be the other value*: naming a defect in a measurement does not hand
  you the measurement.
* **A machine built to remove one false difference can re-admit it from a third place.** The
  harness compares the after-value of every field *either* pass touched, precisely so that "did not
  move" and "moved to the value it already held" stop reading as a difference. A field then enters
  that union because some pass moved it, and its value is read on a pass that did not — so the
  comparison shows each specimen's own precondition on a field neither compared pass wrote. The
  rule was being broken by the machinery built to keep it.
* **"The precondition cannot know every plugin's internals" was a description of a bug, not of a
  limit.** The reset closes a window by testing `instanceof PlugInFrame` and these dialogs are
  `PlugInDialog`s, so they were disposed behind ij1's back and their own `close()` — the only thing
  that clears the singleton — never ran. One branch, calling the class's own teardown, fixes every
  such class there will ever be. Before pricing a repair as unbounded, check whether the thing you
  need already has a method for it.

Both directions are live and only one is visible: a row whose first-invocation effect an *earlier*
row had already spent shows nothing on either pass, agrees with itself, and is tiered `invariant`
over a cell that understates what a click does. One invocation order is one reading.
`tools/run_order_tiers.py` is the screen, it prints beside the tier in
`command_survey --pane tier`, and `docs/wayfinder/the-tier-and-the-second-invocation.md` is the
working.

**One hundred and ninth: a default that works is indistinguishable from a value that arrived, so a
handover across a process boundary is not evidence until the receiver says what it received.**
[#185](https://github.com/aseeber/PyFiji/issues/185). `fiji_locks.launch` built the child
environment, printed it, and never handed it over — `subprocess.run` was called with no `env=`. So
`PYFIJI_RUN_DIR` reached no instrument for as long as the variable existed; every Fiji-side sweep
wrote to the shared `build/cef` path that [#61](https://github.com/aseeber/PyFiji/issues/61)
introduced the run directory to retire; and #61's *second* defence — the one whose entire purpose
was to make a lost lock harmless — was never armed, while the instrument's own configuration block
went on describing it in the present tense. Nothing failed, no table was wrong, and the lock had
been doing all the work alone. That is the whole difficulty: the fallback is deliberate, dull, and
works, so a broken handover and a working one produce the same output. The fix is two-sided and
neither half is the missing `env=`: the receiver echoes what it received into its own env table,
and the sender checks that the directory it handed over got written to.

Three things generalise, and the third is not about handovers at all — it came from the same two
lost launches.

* **The canonical path is the least cross-checked one.** Three places in this repo launch Fiji with
  an environment. The two ad-hoc ones, inside `prefs_isolation.py` and `launch_forms.py`, both pass
  it correctly; the one that dropped it is the shared wrapper that every docstring,
  `docs/agents/measuring.md` and map #140's own Notes tell you to use. A convenience wrapper is
  where a defect survives longest, precisely because its callers stop reading what it does. Where
  several call sites do the same thing and one of them is the blessed one, audit the blessed one
  first — the copies get read, the abstraction gets trusted.
* **A mode selected by the presence of a file never turns itself off.** `command_effects.js` takes a
  re-drive branch when a plan file exists, and that path sits *outside* the per-run directory, so
  #155's plan was still there three days later. The first launch of the re-take entered the
  re-drive, skipped all 92 rows as already driven, halted, and swept nothing — with nothing in the
  log that reads as wrong. The only reason it was noticed is that a table which should have appeared
  did not. A mode switch keyed on a file needs the other mode's own arguments to *contradict* it, or
  the previous ticket keeps voting.
* **The unbounded call is usually in the callee.** This repo already knew that nothing inside a
  reset may be unbounded, because a reset runs outside the per-command timeout. What it had not
  reckoned with is that the unbounded thing need not be yours: closing a window through ij1's own
  `close()` — which is the correct fix for the singleton problem #163 found — ends in a
  `synchronized/notify` handshake with the plugin's worker thread, and `Window.dispose()` off the EDT
  is itself an `invokeAndWait`. One of those blocks, *intermittently*, which is why no amount of
  reading found it: two launches sat idle until they were killed, with no exception, no timeout, and
  a log whose last line was a row that had succeeded. The answer is not to understand the callee. It
  is to call it on a daemon thread with a bounded join, abandon the thread if it does not return,
  and **record the abandonment with the row and the window it happened on** — which turns a dead
  launch into a measurement with a named flaw. Name it rather than count it: an abandoned close
  leaves its singleton uncleared, so the next row starts dirtier, and two launches that stall in
  different places are asymmetrically contaminated — which is the exact thing one specimen per
  launch was introduced to remove.

**One hundred and tenth: a reading and a measurement of the same thing do not compare themselves, so
a prediction beside its own refutation stays true until something joins them.**
[#164](https://github.com/aseeber/PyFiji/issues/164). `macro_fork._ENTRY_METHODS` was
`{"run", "setup", "showDialog"}`, matched by method **name**, and named the methods the framework
calls with none of a row's own logic in the way. That is right for `run`, right for `setup` on a
`PlugInFilter`, and right for `showDialog` only on an `ExtendedPlugInFilter` — `PlugInFilterRunner`
calls the first unconditionally at `:48` and the second behind an `instanceof` at `:61-63`. For a
plain `PlugIn` whose `showDialog()` is a private helper under an argument guard, the name collision
made every fork site inside it reached by every row of the class: 24 rows over 6 classes, and
`ij.plugin.NewPlugin`'s nine rows were charged with an `addCheckbox("Menu Bar", true)` that eight of
them cannot reach.

**The tool found the guard and threw it away.** `arg_reach` returned
`equals:text+dialog -> {showDialog}` in its per-argument map the whole time; `_basis` tests
`structural` first, and `structural` is decided per `(class, method)` without consulting the
argument, so it won. That is why the defect was silent rather than wrong-looking: **the overlap
cannot be read off the table at all.** Every row of a class agrees on a structural site, so a site
is never structural for one row and gated for another, and the residue is 0 attributions when read
off the committed asset — before the fix and after it. It takes the tree, which is why
`structural_overlap()` is a reading printed beside the basis counts rather than a column.

Three things generalise.

* **A reading and a measurement in the same repo are not a cross-check until something joins them.**
  #155 drove all nine `NewPlugin` rows through a real Fiji with the Recorder on. `Text Window...`
  came back `differs=both` and the other eight came back `differs=nothing recorded` — the answer,
  row for row, in a committed table, for two tickets, three feet from the prediction it refutes. It
  was not read because nothing asked it to be: the reading lived in a source scan, the measurement
  in a launch, and no clause in either instrument mentioned the other. The fix is not to read more
  carefully. It is `recorded_defaults.SCOPE_UNFORKED`, whose every entry must satisfy the scan *and*
  that column, so the two can never again disagree quietly. The sixty-ninth caution says a control
  is only a control if something checks it; this is its sibling — **a corroboration is only a
  corroboration if something joins it.**
* **The worked example is the likeliest place for the error.** The wrong row was in
  `recorded_defaults.SMOKE`, the four-row plan *chosen* so one cheap launch exercises every branch,
  and its comment cites `NewPlugin:158` by line. `Text Window` and `Text Window...` are one ellipsis
  apart on the menu and opposite sides of a guard, and the smoke plan picked the one that cannot
  reach the site it was picked to exercise. A hand-picked specimen carries the author's model of the
  thing rather than a sample of it, so when the model is wrong the specimen agrees with it.
* **The framework calls a signature, not a name.** The fix is `_FRAMEWORK_SIGNATURES` and the
  alternative was a per-class `implements ExtendedPlugInFilter` test. The two were measured against
  each other before one was chosen — **0 disagreements over 155 row-backing classes**, for
  `showDialog` and for `setup` — so the choice was made on soundness and cost rather than on the
  answer: the signature is per method, needs no tree-wide `extends` closure, and cannot be defeated
  by a missing link in one, which would drop a genuine entry point and *narrow* reach. A test
  asserts the two still agree, because the interface is a proxy for the signature and a proxy is
  worth keeping only while it is checked. And the per-class version would have fixed one name: the
  same collision holds for `setup` on 6 classes over 13 rows, which is how
  `ij.plugin.frame.ThresholdAdjuster` — a class with **no** framework entry method at all, its `run`
  inherited from `PlugInFrame` and empty — had a 24-method closure read as structural.

**One hundred and eleventh: a column is a key in a file, not in a schema — so a join that is sound
in one of the two tables it joins can be wrong in the other, and the wrongness need not show.**
[#165](https://github.com/aseeber/PyFiji/issues/165). `command_survey.backlog_rows` joined both of
its references on the row's **label**. In `command-effects.tsv` the label is a key — 424 labels for
424 rows, because that file measures a *command* and carries its paths as a column. In
`command-inventory.tsv` beside it, **32 labels sit at more than one path**, 42 rows in all, `Sphere`
at five. One function, one key, two files, and the answer was right in one of them.

**It cost three rows visibly and twelve rows invisibly, and the ratio is the lesson.** The visible
three were the ROI popup: `ImageCanvas.addRoiPopupMenu` writes
`addPopupItem("Add to Overlay", "Add Selection...")`, so a popup item's label is *not* its command's
label, and those three looked up nothing at all. They were tiered `(no reference row)` — this pane's
strongest claim about a row's evidence, *"nobody has ever driven this"* — while their commands sat
measured in the same file and two of the three had moved something. The other twelve took their
class, argument and interface from the **other row of a label pair**: `Plugins ▸ Utilities ▸
Search...` from `<popup> > Search...`, `Plugins ▸ New ▸ Plugin` from
`Help ▸ Examples ▸ Java ▸ Plugin`, ten more like them. Every one was *right*. So four fifths of the
defect's population produced correct output, and the visible fifth was visible only because a popup
label happens to differ from its command's.

**And they are two kinds of right.** Eight are a menu-bar row and its `<popup>` twin, genuinely one
command at two paths. The other four agree because the *asset* made the same mistake:
`command-inventory.tsv`'s `entry` is `Menus.getCommands().get(label)`, so
`Help ▸ Examples ▸ Java ▸ Plugin` — whose action command is the filename `My_Plugin.java` and which
has no table entry at all — carries `ij.plugin.NewPlugin("plugin")` borrowed off the other row's
label. Two files, one defect, and the second one's agreement is what made the first one's look
harmless. It also grows [#169](https://github.com/aseeber/PyFiji/issues/169)'s population from two
rows to six.

Three things generalise, and the first is the cheap one.

* **The check is `len(set(keys)) == len(rows)`, per file, per key.** It is one line, it needs no
  population study, and it would have found this the day the join was written. The population study
  is what actually found it — by hand, one ticket at a time, after the wrong table had been quoted
  in a map, a findings document and a test. **The rule was already written down**: the seventy-sixth
  caution's tail says *"give a subject an index key where it is enumerated and let the label be a
  column nothing joins on"*, recorded from #110 and #115, and this is the third instance. A
  documented hazard is not a prevented one — so it now has an assertion (`report_backlog` refuses
  unless the ROI popup's join is total) instead of a sentence.
* **The population of a join defect is not the population of its symptoms.** Sizing this one by what
  looked wrong would have given three rows on one surface and a popup-shaped fix; the join was
  wrong on fifteen and the surface was a coincidence. Twelve inert instances are not twelve
  non-instances: they are the ones that will bite when a thirteenth pair turns out to be two
  different commands, with nothing in the output to say so. Ask what a wrong join *would* produce
  before deciding it produced nothing.
* **A queue line that names no class is a queue line nobody can pick up.** The group this fixed was
  `<roipopup> @ (no reference row)`, three rows with `klass` reading `(not in the inventory)` — the
  only line in 97 tickets that no session could have taken, because it said neither what to build
  nor where to look. `BACKLOG_ROWS` did not move and `BACKLOG_GROUPS` went 72 to 71: a group can be
  wrong without any row being in the wrong place, which is #163's fifth shape (a derived value
  wrong over honest cells) for the third time. **When a derived column reads as an absence, check
  the join before believing the absence** — the fifteenth caution says the two absences are
  different facts, and a broken join manufactures the stronger one.

**One hundred and twelfth: a static walk's apparent discrimination is a measure of its own
incompleteness, not of the program's structure — so a reachability table that separates its subjects
is evidence about the tool.**
[#166](https://github.com/aseeber/PyFiji/issues/166). Map #140's 38-mechanism table ranked
mechanisms by *rows gated*, #150 ruled that a sketch, and #166 was to build the query that would
replace it. It built six readings of the same question over the same 422 rows and the same seven
mechanisms, and the answer is that **there is nothing to rank**: a transitive class-level closure
rules out **zero** rows for every mechanism, a per-method call graph rules out one, and the same
graph with per-statement guards on the row's own argument rules out two. ij1's 352 classes hold a
single strongly-connected component of **288** with `ij.IJ` inside it, so the closure of almost any
class is almost the whole tree.

**The lesson is not that number, it is the one beside it.** An earlier draft of the same walk had no
constructor spans, no one-line method bodies and no inherited entry methods. It ruled out **up to 55
rows of 422** and read like a working instrument. Adding those three — 147 constructors, 62 one-line
bodies with a call in them, and the twelve `ij.plugin.frame.*` classes that declare no `run` — took
it to **two**. The discrimination was the tool's blindness, measured and mistaken for a property of
ij1. It is kept as a column (`partial`) and asserted as an inequality against the complete walk, so
it cannot decay into a sentence nobody re-derives.

Three things generalise past this instrument.

* **The direction of an error decides whether it can be seen, and an incomplete walk fails in the
  invisible direction.** A missing edge *narrows* reach, and a narrow answer looks like a finding —
  *"these 55 rows are not gated"* — while a wide one looks like a failure. So the safe-looking
  choice, "err towards fewer edges", is the one that manufactures results. `macro_fork`'s
  `_SELF_CALL` docstring argues the opposite trade and is right for its own output; #190 is the
  case where it was not.
* **A tool that publishes what it could not resolve is robust to its own blind spots; one that
  publishes a verdict is not.** Measured on the same three blind spots: `macro-fork.tsv`'s twelve
  rows on entry-less classes land in `needs a reading`, `no fork site` and `refused` — never in a
  wrong answer — because its `class-level:` basis is the honest bound and `needs a reading` is a
  counted column. The same incompleteness that moved a boolean by 53 rows moves a basis by none.
* **Where a walk stops must be a recorded decision, never an absence.** Twelve row-backing classes
  declare no entry method the framework's signature matches and **eight** of them declare none at
  all, inheriting `PlugInFrame.run`; seeding nothing for those made every mechanism read as
  unreachable *for the wrong reason*, which looks exactly like an answer.
  `docs/agents/measuring.md`'s rule — a filter in the walk becomes a silence in the output — is the
  general form, and a boundary is a place the walk *stops*, not a place it goes blind: both barriers
  in `mechanism_reach` record the node they refuse to expand.

**And the thing that survived is worth the whole reading.** The verdict is not derivable — #150's
authored **zero** for `ij.plugin.frame.ContrastAdjuster` cannot be reproduced at any granularity,
because its sites sit behind `case APPLY` and a call graph cannot see state — but the **citation**
is: the guarded walk reproduces four of #150's five hand-written per-arm citations from source
alone, `FileSaver.java:73` among them, on a row whose class names `SaveDialog` nowhere. So the split
#166 asked for was real and the halves were misnamed. **Derive the citation, author the verdict.**
`docs/wayfinder/the-mechanism-reach.md`, ADR 0014's #166 addendum.

**One hundred and thirteenth: an absence that never becomes a refusal is invisible to every
ratchet, and a refusal placed where a value is stored refuses uses that never happen — so
where an absence *fires* is as much a decision as what it names.**
[#167](https://github.com/aseeber/PyFiji/issues/167). `IJ.showMessageWithCancel` was named as
a missing mechanism in **three** modules' docstrings — *"a modal dialog with two buttons
PyFiji has no equivalent of"* — and in none of them as a `MECHANISM_GAPS` entry. So
`--pane mechanism` ranked *"a modal message box"* at **one** row, which is a different class
(`ij.gui.MessageDialog`, via `IJ.showMessage`, and genuinely absent), while **29 of 422** rows
sat on a class that calls this one. [#145](https://github.com/aseeber/PyFiji/issues/145)'s
caution — *a refusal is a claim, and until a ticket tries to lift the row nothing tests it* —
has a case *below* it — **a claim that is
not even a refusal**, so `claim_audit` has nothing to audit and the queue has nothing to
count. `Find Maxima...` ran the whole time, silently taking one arm of a question it never
asked, and that is exactly why nothing noticed.

Measured, the mechanism is four lines over a `GenericDialog` PyFiji has had since #86
(`IJ.java:876-881`), and the residue is one `java.awt.Canvas`.

**The second half is the sharper rule, and it is why the transcription did not land on the
first try.** `add_message` refused a message containing a newline, because ij1 builds an
`ij.gui.MultiLineLabel` for one and its height is not the peer's. True — and the refusal was
in the wrong place. It fired where the **text is stored**, and the thing missing is a
**height**; under macro options `showDialog` disposes at `GenericDialog.java:1509-1512`,
before the buttons and before `layout`, so nothing is ever measured. All three of ij1's
multi-line messages were therefore refused on the arm where ij1 shows nothing at all. Moved
to the first line of `layout` — above the measurer, since the component is missing whether or
not a toolkit is installed — and the same absence now refuses exactly the uses that need it.

Three things generalise.

* **Refuse where the absence bites, not where its input arrives.** A refusal at the input
  boundary is cheap to write and over-broad by construction: it cannot see which callers
  will reach the missing part. This is the hundred-and-twelfth caution's *"where a walk stops
  must be a recorded decision"* on a different surface — where a refusal stops is a decision
  too, and putting it early is the version that looks safe.
* **A prose absence and a raised refusal are not the same artefact, and only one of them is
  measured.** The habit that follows: an absence named in a docstring owes either a raise
  that cites it or a sentence saying which arm the code takes instead. `maximum_finder` had
  the sentence and the sentence was wrong about its own reason, which is the failure mode a
  raise does not have.
* **A mechanism *name* can cover two mechanisms.** *"A modal message box"* is `MessageDialog`
  and `showMessageWithCancel`, one absent and one four lines long, and the queue's ranking
  cannot tell them apart. `tools/mechanism_reach.py` already holds them as two sites of one
  name, which is the vocabulary the split needs and the reason the split is cheap.
  **[#509](https://github.com/aseeber/PyFiji/issues/509) found the sharper form of this and it
  is not about two mechanisms, it is about one name straddling a class and the method that
  reaches it.** `IJ.showMessage` builds `ij.gui.MessageDialog` *only when there is an
  application* — `IJ.java:816-817` is `else System.out.println(msg)` — so thirteen call sites
  across seven modules were refusing for a class because they had read a ruling about the
  class as a ruling about the method, one of them by quoting a module that had quoted
  `ij.py`. Six rows ran the day the method was transcribed and no dialog was built. The
  caution to carry forward: **a refusal that names a class must be raised where the class is
  constructed**, not where a method that might construct it is called.

`docs/wayfinder/the-message-box.md`, `docs/wayfinder/message-box.tsv`, ADR 0014's #167
addendum.

**One hundred and fourteenth: an assertion whose expected value the work is *supposed* to
change goes red when the work succeeds — so assert what the reference can adjudicate and
print the rest.**
[#168](https://github.com/aseeber/PyFiji/issues/168). `tools/import_survey.py --check` had
three mismatches and two were **progress figures typed into a fidelity instrument**:
`built == ["Image Sequence..."]` and `refused == 11`, both true when #41 wrote them and both
falsified by rows *landing* — `URL...` by #56, and `Results... ` and `Table... ` by #147
moving them onto `NeedsMechanism`. Nothing broke on either day. A check of that shape has
the worst failure mode available to a check: it fires on success, so the first reading of a
red run is *"the expectation is stale again"* — and twice, that reading was right. The
partition is printed now and asserted nowhere; what is asserted is the twelve rows and
their order against the measurement, which no build ticket can move.

**The third mismatch had a different cause and a much older date, and that is the half worth
carrying.** `row count` compared PyFiji's live `File ▸ Import` against Fiji's 53 rows and
went red at **#68**, three weeks earlier, when `add_menu_bar` began building the vendored
floor (ADR 0017 §4) instead of reading a hand-listed table that held all 53. The ticket read
three failures as one cause and named the two recent ones; the oldest had been red long
enough that its redness *was* the normal state.

Four things generalise.

* **A gate's expected values must be things its reference can adjudicate.** This one's
  reference is a measurement of Fiji, and Fiji has no opinion about how much of PyFiji is
  built — so the built/refused split was the one claim in the pane that nothing on the other
  side of the comparison could settle. That is the test to apply before typing an expected
  value into an instrument: *whose answer is this?*
* **A comparison whose two sides come from one file is not a comparison.** The 53-row form
  looked like the stronger check and was the weaker one: `tests/fiji_rows.install` replays
  Fiji's 41 rows out of the very file they are then compared against, so 41 of those 53
  comparisons were the reference against itself and only ij1's twelve — which come from a
  vendored `IJ_Props.txt` through `addSubMenu`'s own loop — ever compared PyFiji to Fiji.
  Losing 41 vacuous comparisons and keeping 12 real ones reads as a regression in every
  count anybody would print.
  **CENSUSED BY [#237](https://github.com/aseeber/PyFiji/issues/237), and the worst instance
  was not a test but a live ratchet.** Four modalities over the whole tree raised 9
  candidates and perturbation confirmed 3. `command_survey.py --pane pyfiji --check --ijpath`
  had been green over **106 of its 1077 leaves** and the same 106 of its 917 registrations,
  because the subject reaches the reference's own bytes through a generator:
  `command-inventory.tsv` → `bridge_rows.py` → `fiji_bridge_rows.tsv` → `fiji_bridge.install`
  → `MainWindow`. Relabelling one bridge row in the inventory and regenerating the way the
  repo mandates left the pane at **exit 0** with PyFiji's bar drawing and `Executer`
  registering a label no Fiji menu anywhere has. Three things it settles.
  **(a) The general form is a decline that never declared itself** — a `DECLINED` line says
  *this run could have compared and did not*, and a closed comparison says nothing because it
  believes it did; the fix is the `DECLINES` entry plus the real comparison, not a new kind of
  check. **(b) Generating an asset from a reference is what makes the generator trustworthy
  and what closes the loop, and those are one fact** — ask it of a generator before adding a
  check that reads its output. **(c) The second opinion was already built and pointed one
  subject over**: `scijava_index.menu_paths` and `bridge_rows.derive` were ratcheted against
  the *table* and had never been asked about the rows PyFiji **draws**, which differ because
  `install` skips a row whose parent submenu is absent. And the standing form of the census is
  a **positive control**, not a declaration ratchet — `docs/agents/testing-instruments.md`
  has the decidability argument and `docs/wayfinder/tree-closed.md` the whole account.
* **The class is not the predicate, and one predicate has one home.** `command_survey.is_built`
  asks the class and *then* the module's `BUILT_LABELS`, which is #141's finding; the second
  rung is the one that answers for one of these twelve — `URL...`, because `url_opener`
  registers 38 labels through two doors — and it agrees with the class-level answer today by
  coincidence: the day a `url_opener` arm is registered before it is built, a hand-rolled
  class-level half calls it built. A tool that hand-rolls that half is not a simpler version
  of the test, it is a different question that currently has the same answer. Exactly two tools have ever split
  the registry this way and both call the one function now.
  **A THIRD INSTANCE, and it is the harder half of the same rule** —
  [#198](https://github.com/aseeber/PyFiji/issues/198). There the predicate had exactly one
  home and the defect was still the same shape: `executer.answers` was *written* because
  `label in COMMANDS` had become the wrong question, the survey's ratchet was moved to it, and
  `ui/main_window._connect_command` — the other reader, and the one a user actually clicks
  — was not. **126 rows were enabled, labelled and inert** while `--pane pyfiji` reported
  zero silent rows and was right to, because the two facts sat on either side of a `QAction`
  and nothing compared them. So the rule needs its second clause: **one home is necessary and
  not sufficient — when a predicate's *question* changes, the obligation is to its callers,
  and the list of callers is not visible from the predicate.** The general form of the check is
  to put the two facts in one row: `tree_rows` now carries `registered` and `connected` side by
  side, and `command_survey.inert_rows` is the comparison.
* **An instrument is only a check if something runs it** — the sixty-ninth caution one level
  up, applied to the instruments rather than to their controls. **The population is derived
  nowhere**, which is how three weeks passed unread, and the sweep that produced this bullet's
  figures was a scratch script rather than a standing check.
  **PAID BY [#196](https://github.com/aseeber/PyFiji/issues/196), and every figure in the
  sentence this bullet used to end with was wrong by then.** It said 31 tools take `--check`
  and 28 answer a bare one; derived, it is **52**, and running every one found what the count
  could not: `menutree --check` **exits 1**, and it was invisible because the only thing
  invoking that command monkeypatches its derivation before asserting exit 0. Read the
  population off `python tools/check_sweep.py`, which derives it and runs it; what a tool that
  cannot answer a bare `--check` declares is `BARE_CHECK`, beside the tool. The other half of
  the old sentence — *"exactly five had their `--check` driven from the suite"* — was wrong
  in both directions: `line_citations` was a sixth, `import_survey`'s is driven with a narrowed
  `--pane`, and `menutree`'s is stubbed. **A `--check` driven with its derivation stubbed is
  not a green `--check`**, which is a fourth shape beside
  `docs/agents/testing-instruments.md`'s three.

`docs/agents/measuring.md`'s *Claims about PyFiji's own refusals*.
**One hundred and fifteenth: the key a table is keyed on and the key a click *sends* are two
keys — and where they differ, a lookup returns another row's answer and it reads as agreement.**
[#169](https://github.com/aseeber/PyFiji/issues/169). `command-inventory.tsv`'s `entry` column is
`Menus.getCommands().get(label)`, and what ij1 dispatches on is `getActionCommand()`
(`ImageJ.java:358` → `:383`). They are the same string for every row but the **85** `Help ▸
Examples` rows, where `Menus.addExample` sets the action command to the script's *filename*
(`:406-411`) — and six of those 85 share a label with a row that has a real table entry, so six
`entry` cells hold another row's target. Four of the six are `Help ▸ Examples ▸ Java ▸ Plugin`
and its siblings, wearing `ij.plugin.NewPlugin(...)`: a class this project intends to build, so
the day it lands those four rows would have *run the wrong command* rather than said the wrong
thing. `ui/main_window.py` has sent the action command since #70 and the reference had not
caught up.

Three things generalise, and the first is the one that cost the time.

* **Two references agreeing is evidence only if their keys are independent.**
  [#165](https://github.com/aseeber/PyFiji/issues/165) measured this exact collision, found the
  twelve rows a label join lands wrong, and concluded it *cost nothing* — because it compared
  `klass`, `arg` and `iface`, and the second file had taken all three off the first file's
  label. The second reference agreed with the first by committing the same defect. It also
  wrote the ratchet that caught it, in the one column the copy did not reach: *"asserted so
  that the four stop being counted as evidence of harmlessness once it is."*
* **A check whose two sides are the same lookup cannot fail, and a check that cannot fail reads
  as a check that passed.** ADR 0018 §72 established that *"not one duplicate disagrees on its
  table entry"* — true by construction, since the entry **is** the lookup under the label. The
  pair that can disagree is the label and the action command, and **22 of the 32** duplicated
  labels do. This is the hundred-and-fourteenth caution's second bullet — *"a comparison whose
  two sides come from one file is not a comparison"* — moved from the file to the key: there
  both sides came from one file; here both sides come from one lookup.
* **A set keyed differently from the rows it is derived from needs the guard inside the
  derivation.** The scope floor is a set of *labels* built by asking each *row* whether ij1
  backs it, so a row must not vote on a label it is not about — without that, four
  `Help ▸ Examples` rows evict `Plugins ▸ New ▸ Plugin` and its siblings from the backlog, which
  is four rows of real work removed by rows that are not about them. The formula had been
  spelled out inline in two test modules, so the guard would have had to be got right twice;
  it is `command_survey.scope_floor()` now — the hundred-and-fourteenth caution's third bullet,
  *"the class is not the predicate, and one predicate has one home"*, arriving for the third
  time.

`docs/agents/measuring.md`'s *What a row sends is not what it is called*, ADR 0018's #169
addendum, `docs/wayfinder/command-effects.md`'s *Four premises the run moved*.
**One hundred and sixteenth: a sweep that asserts an absence must also assert that it read
the field — or a broken parse is indistinguishable from the absence, and passes hardest.**
[#170](https://github.com/aseeber/PyFiji/issues/170). `tests/test_bridge_rows.py` established
that 49 SciJava classes appear in no annotation index anywhere in the install, over **131 index
files and 2418 entries**, and both of those numbers were true. The claim was not: the sweep
matched `{[^{}]*}`, a brace group with no nested brace, and a SciJava index entry is
`{"class": ..., "values": {...}}` — so all 2421 matches were the inner `values` object, **0 of
them carried a `class` key**, and `assert cm is None or cm.group(1) not in want` never once
evaluated the half that was the claim. Read with `json.JSONDecoder().raw_decode` in a loop, the
same files name **all 52** of those classes and carry their menu paths.
**NARROWED BY [#199](https://github.com/aseeber/PyFiji/issues/199), which built the check and
found the correction's own arithmetic was a third reading of the same mistake**: *"43 of 52
character for character, all 52 once whitespace is collapsed"* was the measurement's own
`replace(">", " > ")` applied to a flat `menuPath` that **already** writes `" > "`, so nine
rows read as needing a normalisation that does not exist. `org.scijava.MenuPath`'s constant pool
carries `split`, `>`, `trim` and `PATH_SEPARATOR` = `" > "`; transcribing that rule lands **49
of 52** exactly with nothing to collapse, and the residue is **3** rows where ij1's flat command
table appended a disambiguating trailing space the annotation cannot carry. A sweep that
over-reports its own residue hides the mechanism behind it, which is this caution one turn on.

Three things generalise, and the third is what it actually cost.

* **For every field an assertion reads, assert that the field was found.** `files > 100 and
  entries > 2000` reads as a coverage guard and is not one: both figures grow with the
  population and neither touches whether the tested field was ever present. `with_class > 0`
  beside them is one line and turns this defect into a red exit on the first run. Sibling of
  the hundred-and-fourteenth caution's *"an expected value whose subject is not the reference's
  content"* — there the expectation had the wrong subject, here it had no subject at all.
* **A regex over a nested format does not fail, it succeeds on the wrong thing.** `[^{}]*`
  cannot express nesting, so on nested input it matches the innermost object and returns
  something plausible. Same shape as the sixty-seventh caution's `extends Roi` grep: a pattern
  that cannot express the structure answers about a different population and says so nowhere.
* **An absence, once measured, becomes a licence to stop looking — so it is load-bearing and
  needs a test that fails when its own method does.** *"No second opinion exists for these
  rows"* is why `install_drift.py` reads `plugins.config` and nothing else, why ADR 0017 wrote
  *"not derivable live"*, and why a jar that arrived on 2026-08-01 added four menu rows that no
  check reported for three weeks — PyFiji does not read that index either, so the committed
  table and PyFiji's tree agreed with each other while both disagreed with the install, which
  is the exact third state `tools/bridge_rows.py` exists to catch. **#199 closed this one**:
  `tools/scijava_index.py` reads the index, `install_drift.py` has it as a third mechanism, and
  the licence to stop looking is now a `--check`. This is the hundred-and-fourteenth caution's
  second bullet — *"a comparison whose two sides come from one file is not a comparison"* — at
  one remove: there a comparison's two sides came from one file, here both sides are blind in
  the same way and the agreement is the symptom. (It said **first** until
  [#216](https://github.com/aseeber/PyFiji/issues/216), which is the defect that ticket was
  raised about, sitting in the caution that ticket's instrument now checks four citations of.)

`docs/agents/measuring.md`'s *A sweep that asserts an absence owes a count of what it read*,
ADR 0017's #170 correction, `tools/install_drift.py`'s *what this cannot see*.

**One hundred and seventeenth: a rule with two branches gets its guards added to the branch
somebody is working in — and a missing guard produces findings, which is the direction that
looks like the check working.**
[#171](https://github.com/aseeber/PyFiji/issues/171). `tools/claim_audit.py` gates two verbs:
`CLAIM` (*"waits on"*, *"refuses at"*) was the original rule, and #153 added `WANT` (*"wants"*,
*"needs"*) after measuring that the second is how this repo actually writes a refusal. Reading
that verb's residue by hand bought two guards — exempt a claim standing under its own
correction, and exempt a claim whose row a live refusal table already carries — and **both
went on the verb being widened and neither on the verb already there.** So the older branch kept
judging the two shapes the newer one had learned to excuse, for a ticket, and the ticket that
found it was chartered to ask a different question entirely: whether `MENU_GAPS` should carry a
machine-readable mechanism beside its human-readable ruling.

Three things generalise.

* **A missing guard is invisible because it fails toward output.** The hundred-and-sixteenth
  caution's parse broke and found nothing, and an absence reads as a measurement; this is the
  same invisibility in the opposite direction — an ungated branch finds *more*, and a check
  producing findings is what a working check looks like. Neither shape is caught by asking
  whether the tool ran.
* **A guard's argument is about the sentence, not about the verb that introduced it.**
  *"A correction quotes the sentence it retires"* is true of every verb this repo writes a
  refusal with, because it is a fact about ADR 0007's strike idiom, not about the word before
  the backtick. When a guard's reason is stated at the level of the rule, the branch it lands on
  is an accident of who was editing. So the two loops became one over both verbs, and the single
  clause they still differ in is the one whose argument *is* per verb.
* **Price the hole before redesigning the artifact.** All three shapes that ticket offered were
  priced against a hole read off the sixteen prose rulings, which name a dozen classes. Asking
  `transcribes` says **two**, one of which is a different caution's shape, and **zero** sites in
  the tree name either — `claim_audit.owed_by_a_prose_ruling()` is the derivation and `report`
  prints it. A declaration protocol was being weighed against a population nobody had counted.

`tools/claim_audit.py`'s *#171* section holds the measurement for each refused shape;
`docs/wayfinder/the-claim-and-the-row.md` is the record of the ticket that left the guards
behind.

**One hundred and eighteenth: a term built on a registry measures who registered, not what
exists — so read the population and use the registry only to exclude, and then declining to
register is what puts a thing in view rather than what hides it.**
[#172](https://github.com/aseeber/PyFiji/issues/172). The effect reference's `wins` and `nwin`
are `WindowManager`'s `nonImageList` and nothing else, so a window that never joins that list is
invisible to them — and Fiji replaces ij1's editor with a Script Editor that never joins it.
**Six rows open a real window on a real screen and the reference records `OK` with an empty
observable**, which is `CONTEXT.md`'s fifteenth caution six times over on one term. The fix is
not a longer registry: it is `java.awt.Window.getWindows()` filtered on `isShowing()`, with
`WindowManager` used only to take windows *out*. Over 30 committed rows `wins` reads `none`
before and after every pass while the new term moves fourteen times.

Four things generalise, and the first is the inversion.

* **The exclusion direction is what makes a census unhideable.** Sourced from the registry, the
  term answers *"who registered"*; sourced from the population with the registry as an exclusion,
  it answers *"what is here that nothing else records"*, and the thing that was hiding is now the
  only thing left. `ij.*` was the exclusion the ticket proposed and it is a guess about who wrote
  a class standing in for a fact about what is already recorded; the ticket's own sentence — *a
  window ij1 did not open* — is the predicate, and it is a membership test.
* **A population accessor may never forget, and then it is not a diff.**
  `java.awt.Window.getWindows()` keeps a `dispose()`d window for the life of the JVM: on the same
  seven-row walk, the arm that closes nothing ends at 8 entries and the arm that disposes before
  every pass ends at **22**, with the showing set down to 2. So a census carrying `isVisible` as a
  *field* records every disposal for the rest of the run and differs from itself on every row for a
  reason that is not the row's. The liveness filter is what makes it an observable at all.
* **A before/after pair cannot tell "never happened" from "happened and was undone", and a
  sampler can.** Three discharges rested on the reading that `NewPlugin.java:88` constructs an ij1
  `Editor`, `Editor.java:135` registers it, and the row then undoes it. A daemon reading both
  registries every 2 ms for the length of every call saw `wins` non-empty on **no row of either
  arm**: it never happens, because ij1-patcher replaces `createMacro`'s whole body and its `.ijm`
  arm returns before the constructor. Two hundred samples cost nothing and retired a residue three
  rulings had been carrying.
* **A term that closes an instrument gap can leave the artefact underneath it.** With the census
  live, `Macro Tool` still reads `-` — because `Macro` ran one row earlier and left the shared
  Script Editor's tab titled the same thing. Closing the gap did not fill the cell, it revealed
  which cause was really holding it, and the row's `kind` moved from `instrument gap` to
  `run-order artefact` as a result. Discharging it needs the editor closed between rows, and that
  is refused: a disposed Script Editor makes `Startup Macros...` stop opening its file, so the
  reset would put the row before's residue into the row after's cell.

`tools/window_census.js`'s header holds the four filters and the measurement behind each;
`docs/wayfinder/the-window-census.md` is the record of what the ticket asked for and which of its
premises the measurement moved.

**One hundred and nineteenth: before a reading becomes a column, ask what puts it back — a field
the precondition does not restore records the walk's history rather than the row's, and its cost
is counted in the rows downstream, not in the key.**
[#173](https://github.com/aseeber/PyFiji/issues/173). Nine rows of the effect reference mutate
image state no watched key reads, and six accessors answer all nine. Five of the six sit on an
object `reset()` rebuilds every row — the `ImagePlus`, its `StackWindow`, its `ImageCanvas`, its
`Overlay`. The sixth, `ij.plugin.filter.Analyzer.drawLabels`, is a **private static**, and
`reset()` restores files, preferences, window positions and windows: **not one of those is a Java
static.** So `Image — Overlay — Overlay Options...` flips it at row 245 of 424 and it stays
flipped for the **178 rows after it**. Added to `KEYS` as it stands, the key would read `1` for
rows 1—244, `1>0` on row 245, and `0` on every row after — a column that changes once,
mid-table, for a reason that is not the row's. The key costs one line; the reset costs a re-take of
the whole reference, and only the second number is the price.

**A before/after pair on one row cannot see this, and a row that runs nothing can.** The
instrument drives a `<no command>` control before the walk and a `<reset only>` sentinel after it,
and the gap between them is the leak: `1` against `0`, in all four launches. The other five terms
are asserted *restored* across the same pair, because a leak finding that named the wrong term
would still be green if the check only looked at the one term it named.

Three things generalise.

* **The reset is the thing to price, not the accessor.** #172's version of this was a population
  accessor that never forgets; this one is a precondition that never restores. Same symptom — one
  column, one mid-table step, a reason that is not the row's — and a different repair, because
  the fix is not a filter on the term but a change to the thing all 424 rows share. Ask what
  restores a field *before* asking what reads it.
* **A ruling that prescribes its own instrument fix is stating an untested prediction, and
  building it is the only test.** `Edit — Selection — Properties...`'s discharge said `img.roi`
  had to carry name, position, group, stroke, fill and stroke width *before any cell could witness
  the write*. The widening was built and driven and **the cell is still empty**: every write puts
  back what the roi already held, so the emptiness was never the instrument's. That reversed the
  row's `kind` back to `identity arm` — which is where it sat before a refutation pass moved it
  on the grounds that kind 5 needs the instrument to have been watching. The objection was correct
  and only a built key could answer it.
* **Widening an existing key and adding a new one are different costs, and they land in different
  places.** A new key moves the anchor a committed corpus is parsed with, so it is dear where the
  parser is. A widening leaves the anchor alone and restates the *value* — 114 cells for
  `img.roi`, 90 for `img.ovl` — and **none of those 204 is one of the nine rows the widening was
  for**. The cheap option is paid for by rows it does not help. A widening also inherits a
  constraint the new key does not: the value must never spell the next key's marker, and a roi's
  name is user text.

`tools/image_census.js`'s header holds the six terms and the arm each was measured in;
`docs/wayfinder/the-image-census.md` is the record of the two premises the measurement refused.

**One hundred and twentieth: before writing a restore, look for the one the subject already has
— a serialiser usually has a matching loader, and the loader is the restore.**
[#174](https://github.com/aseeber/PyFiji/issues/174). Seven rows of the effect reference write a
Java static or a preference key nothing watches, and the hundred-and-nineteenth caution asks what
puts each one back. For 41 of the fields the answer was already in ij1: `Prefs.saveOptions` packs
them into two integers and **`Prefs.loadOptions()` unpacks them from the very table `reset()`'s
`restorePrefs()` already restores.** One reflective call, package-private, no arguments — and
it cannot drift from the saver, because it is the same class's other half. The alternative was 41
hand-written field writes, which is 41 chances to miss one and no way to notice.

Three things generalise, and the second is the one that costs a launch to learn.

* **Look for the loader before writing the restore.** A class that can serialise its state can
  usually rebuild it, and the rebuild is the restore. Grep for the counterpart of whatever you
  found the writer in, and prefer it even when it does more than you need: the subject's own code
  cannot fall out of step with the subject.
* **Then diff the loader against the saver, because they disagree.** `ij.macro.Functions` holds
  the macro language's own `saveSettings()`/`restoreSettings()` pair — the closest thing to an
  authoritative list of the statics ij1 thinks a caller must be able to put back — and it
  reaches **7 of the 15** products these seven rows have and **9 of the 41** booleans. Worse,
  `saveSettings()` captures two fields, `Prefs.requireControlKey` and `Prefs.pointAutoMeasure`,
  that `restoreSettings()` never writes back, and one of the two is a field these rows write. A
  pair is not a proof of coverage: the two halves are two lists, and they have to be diffed.
* **And prove the restore in the same launch that measured the leak.** The instrument drives a
  `<no command>` control before the walk, a `<reset only>` sentinel after it — 5 terms of 10
  leak in the reference's arm and 8 in the other — and then a `<reset+restore>` row, which is
  the repair applied and re-read. Every term back at the control's reading, four launches out of
  four. A restore asserted in prose is a prediction; a restore with its own row is a measurement.

**One term refused all of that, and its shape is worth a name of its own: something puts
`IJ.debugMode` back that is neither the row nor the reset.** It survives one reset and is false by
the next row's before-value, while `IJ.hideProcessStackDialog` — set by the same method of the
same row — is not. The only writer in the v1.54p tree is `IJ.setDebugMode`, its three live
callers are named in the census, and which one ran is not measured and not guessed at. A column
that steps for a reason no row owns and un-steps for a reason no reset owns is worse than a leak,
because a leak at least stays put.

`tools/options_census.js`'s header holds the ten terms and the two arms;
`docs/wayfinder/the-options-census.md` is the record of the digest the ticket proposed and why it
reaches one row of the seven.

**One hundred and twenty-first: a restore that writes references undoes assignment and nothing
else — the object behind the reference may have been mutated in place, and only a residue
will tell you.** [#175](https://github.com/aseeber/PyFiji/issues/175). Two rows of the effect
reference rebuild the menu bar and the toolbar, and the hundred-and-twentieth caution's method
worked: `ij.Menus`' dozen reassigned statics were put back by enumerating the class's own
non-final static fields by reflection, which cannot go stale the way a hand-written list can. It
was still wrong twice, in the same session, and both times the `<reset+restore>` row is what said
so.

* **`Menus.getShortcuts()`.** `MacroInstaller.addShortcut` puts F1-F5 into the table ij1 was
  holding at the time; `Menus.updateImageJMenus` then swaps in a fresh table. Restoring the
  static's old *reference* brought the mutated table back with it, and the residue read
  `shortcuts`.
* **`Toolbar.menus[i]`.** `Toolbar.resetTools` calls `menus[i].removeAll()` **without nulling
  `menus[i]`**, so copying the array back returns the same, now empty, `PopupMenu` objects. The
  residue read `menutool`, and the same line is why a rebuild leaves an orphaned empty popup on a
  tool that no longer has a menu.

Three things generalise.

* **Assignment and mutation are two leaks and a reference restore answers one of them.** For every
  static you put back, ask whether anything reaches *through* it: a `Map`, a `Collection`, an
  array, or an AWT container whose children are the state. Where it does, copy the contents at
  capture time and refill the object in place. #174 found this once, on
  `Menus.pluginsPrefs`, **by reading** — `savePreferences` and `installPlugins` close over
  that Vector. The two above were found by residue, which is the cheaper detector and the one
  that does not depend on having read the right method.
* **A residue is only visible if the control, the sentinel and the restore are in the same
  launch.** Neither of these would have surfaced from a restore asserted in prose, and neither
  showed up in four clean rung-3 dry runs — the first because the mutation needs the row's
  own arm, the second because a bare `jjs` has no `Toolbar` instance at all, so the branch that
  copies the arrays was dead code four dry runs vouched for and never entered. **A dry run
  exercises the rungs it can reach and silently vouches for nothing else**, so a branch guarded on
  a GUI singleton wants reading rather than running.
* **The repair is not a repair until the residue is empty against the CONTROL.** A
  `<reset+restore>` row that agrees with the sentinel has restored nothing and will pass every
  per-term equality written against a hand-made table. `tools/menu_census.py`'s check asserts both
  — residue empty against the control, **and** the restore differing from the sentinel
  somewhere.

`tools/menu_census.js`'s header holds the fourteen terms and the two run orders;
`docs/wayfinder/the-menu-census.md` is the record, including the one finding that is not about
restores at all: `IJ.run` sets `IJ.macroRunning` and `Executer.run()` does not, so
`Help ▸ Refresh Menus` parks the startup set's AutoRun program on a user's click and not
on the harness's, and 132 of the 424 corpus rows are backed by a class that reads that flag.

**One hundred and twenty-second: a generalisation drawn from one instance of a category is a claim
about the category, and the instance you tried first is the one you had a reason to try.**
[#176](https://github.com/aseeber/PyFiji/issues/176). #156 needed to know where a row's effect
went, tried a `SecurityManager`, watched `File ▸ Show Folder` go out through
`checkExec(cmd=rundll32)`, and wrote down that *"the JVM's only hook names the door and never the
destination"*. Every word of that is true about `checkExec`, which gets a command line because
that is all a command line is. It is false about `checkWrite`, which is handed a **path** —
and `checkWrite` is the hook for the one door the same ticket had just declared out of reach. The
generalisation closed the question for four months and the counter-example was one method along in
the same class.

**And the same session did it again, one level in, which is why this has a number rather than a
footnote.** Having established that `checkWrite` names the destination, the census counted its
events and called the total *writes*. `java.io.File.canWrite()` calls `checkWrite`; so do
`createTempFile`, `setWritable` and `setReadOnly`. So `Process ▸ Batch ▸ Measure...`
— thirty lines with no writer in them — recorded three events outside the working
directory and put no bytes anywhere, because its first statement opens a `DirectoryChooser` and a
Swing chooser asks `canWrite()` about what it lists. **A gate is not an effect**, and the
discriminator is not the count but the *caller*: `getClassContext()` is protected on
`SecurityManager`, so the recorder can name its own caller, and a `java.io.FileOutputStream` frame
is bytes while a bare `java.io.File` frame is a question.

Three things generalise, and the third is the cheap one.

* **Name the instance in the sentence.** *"`checkExec` names the door and never the destination"*
  would have cost one word and closed nothing. This repo already has the caution that says a
  count in prose is unfalsifiable by construction; this is the same shape for a negative
  result, which is worse, because nobody re-derives a no. Its ordinal went uncited here while it
  was one of the four this file defined twice;
  [#184](https://github.com/aseeber/PyFiji/issues/184) renumbered that block, so it can be
  named — the hundred-and-thirty-second, *a count printed beside a claim is only coverage if
  something reads the count*.
* **An oracle placed at a gate over-counts by exactly the queries that gate serves**, and the
  over-count is invisible in the total. Ask what *else* calls the hook you are reading before
  reading the count as an effect. The same question applies to a `checkConnect` census (a
  `getHostAddress` is not a connection) and to any listener that fires on intent.
* **A negative result deserves the same discharge a positive one gets.** #156's refusal was
  recorded in three places — the module docstring, `empty-cells.tsv`'s discharge and ADR 0014's
  addendum — and none of the three carried the *thing that would falsify it*. Where a ticket
  concludes that something cannot be measured, write down what would have to be true for that to
  be wrong; here it was one sentence long, *"unless some other check names its argument"*.

`tools/write_census.py`'s header holds both queries and the split between asking and writing;
`docs/wayfinder/the-fifth-door.md` is the record.

**One hundred and twenty-third: an always-on component has no output when it is working and none
when it is dead, so its failure is measured as a property of whatever ran next.**
[#177](https://github.com/aseeber/PyFiji/issues/177). The effect reference's dialog dismisser is a
daemon that sweeps every 120 ms and answers whatever modal box a row puts up; it is what makes 424
rows drivable at all. At corpus row 340 it meets the walk's one Swing `JFileChooser`, whose three
buttons all answer `getText() == null`, so no label it knows can match and it takes its no-button
branch: hide and dispose. `Window.dispose()` off the EDT **is** an
`EventQueue.invokeAndWait` (`Window.doDispose`, `Window.java:1210`), and that wait never came back.
The thread was still parked there at the end of the launch, and the **last 84 rows of every launch**
ran with nothing answering a dialog.

Nothing in the output said so. The rows after it record an empty observable and a plausible `ms`,
which is ADR 0014's fifteenth caution one layer up — *an empty cell is absence of evidence* said
about the instrument rather than about a command. What it produced instead was three separate
puzzles that had been carried as three tickets' worth of reading: a row that times out at 300 s on
both specimens, a row that takes 73 s and 99 s where it used to take 5, and a row whose box is
recorded by a nineteen-row smoke run and by no full walk. One dead thread, and the readings differ
because *whatever else happened to dispose the box* differs.

Three things generalise.

* **A component with no output needs a witness, not a promise.** A count of sweeps in the env
  table, or a thread report, costs one line and turns *"the dismisser is running"* from an
  assumption into a column. The same applies to any watchdog, poller, listener or retry loop:
  ask what it writes down when it is alive, and if the answer is nothing, that is the defect.
* **Drive a second, unrelated instance of the thing you think is broken.** What separated *the
  sweep* from *the row* was not more reading about the row — it was driving a different message box
  two hundred rows earlier and watching it time out in the same arm. A ruling about the row would
  have had to explain that one too, and it could not.
* **Keep the defect runnable.** The fix is kept beside the fault behind a flag the reference walk
  never sets, because a fix whose before-state cannot be re-run is a fix nobody can re-measure —
  and the before-state here is what every committed cell of that reference was taken with.

`tools/settle_and_sweep.py` holds the two arms and the joins;
`docs/wayfinder/the-settle-and-the-sweep.md` is the record, including the second, smaller finding
that shares the shape: a settle that is a **constant** rather than a condition is an instrument
asserting how long somebody else's thread takes.

**One hundred and twenty-fourth: a state you did not set is a precondition, and a witness you own
is a witness of your own object.** [#178](https://github.com/aseeber/PyFiji/issues/178) asked what
an instrument owes a channel it cannot reset — the operating system's clipboard, which outlives
every JVM that touches it. The recorded prescription was to *normalise the channels you cannot
clear*; the answer is that you cannot, and that you already have what you need. Three parts, all
measured over two committed tables and no launches.

* **A channel with another writer cannot be normalised, only recorded.** It was replaced from
  outside the JVM *inside a measured window* twice, on rows whose classes hold no door to it, and a
  read of it threw once because a foreign process had it open. So a value established at the start
  of a run is not a value that holds at the row that needs it, and the honest instrument records the
  channel per row and lets the cell say what it depended on. That is the general form of the
  previous caution's shape with the polarity reversed: there the always-on component had no witness;
  here it had one on every row and no **reader**, because the joined table's union is *what a row
  moved* and the one row that only ever reads a channel is the row that cannot show it.
* **A read of a resource you own does not reach the resource.** Java hands back the very object that
  was published, and ij1's renders lazily from an image the harness later closes, so half the
  readings in the reference said *there is an image and it is null* while the bytes were perfectly
  good — proved by the next launch, another process, reading them back digest for digest. A witness
  must name the object that answered it rather than assert a state.
* **Measure the objection before refusing on it.** The refusal looked like *a save-and-restore would
  lose formats*; measured, a plain-text clipboard here offers 28 flavours and Java's own flavour map
  names a native for all 28. The refusal stands on other ground — a human said no, and the read that
  must come first can throw — but the reason first given for it was wrong, and a refusal resting on
  an unmeasured objection is the thing this file keeps catching.

`tools/unreset_channel.py` is the reader; `docs/wayfinder/the-unreset-channel.md` is the record.

**One hundred and twenty-fifth: a reading you sharpen makes every input it was allowed to be wrong
about decisive.** [#179](https://github.com/aseeber/PyFiji/issues/179) fixed a reachability walk
that decided whether a menu row reaches a fork site by asking which *method* holds it, when ij1
writes those sites into the branches **inside** the method. Asking the site's own line instead
dropped 35 wrong attributions and reclassified 8 more, and moved two rows to a stronger verdict
than they had.

The transferable half is what the sharpening cost. Four line shapes in the same source are not
branch conditions at all — a negated test, a test on an assignment's right-hand side, a test passed
as an argument, a test inside a comment — and a fifth reading kept only the first literal of a
disjunction. **Every one of the five was harmless while the answer came from the method**, because a
mis-read guard could only ever widen a *helper's* reach and every helper there is reached by some
argument. Read per statement, each becomes a false **exclusion** — and an exclusion hides exactly
the thing the instrument is looking for. So a coarse reading is not simply a less precise version of
a fine one: it is **tolerant of errors in its own inputs**, and refining it converts that tolerance
into wrong answers. Before sharpening a reading, re-read every input the coarse form was allowed to
be wrong about.

Two rules fell out and both generalise. Make the accept rule an **allowlist** — a test may sit
behind an `if`'s parenthesis, a `&&` or a `||` — so a shape nobody has read reads as *no constraint*
and widens. And **pin the population each reading was decided on**, because *"the union is exact
because both of the two lines parenthesise their pair"* is true of two lines and expires at the
third. Ask the rule of the **statement** and not of the neighbouring character, too: the
second term of an assignment's disjunction sits behind a `||` exactly like a conjunct of a
real condition.

Note, finally, what the measurement said about all five: **not one of them moved a committed
cell.** The population that mattered was the lines a site could land on, not the cells that had
already moved — which is the ninety-third caution's shape pointed at a fix rather than at a claim.

`docs/wayfinder/the-macro-fork.md` §13 is the working, `macro_fork.GUARD_SHAPES` the pinned
populations, and `docs/agents/measuring.md` carries the two rules beside the hazard that predicted
the defect.

**One hundred and twenty-sixth: a proxy can be a ratchet only where one direction of it is a
proof.** [#180](https://github.com/aseeber/PyFiji/issues/180) had to choose between a mutation
harness for this repo's own `--check` clauses and something cheaper. Two passes had each found the
same defect by hand — a test asserting a non-zero exit cannot tell one clause from another, so a
planted fault trips *a* clause and the suite reports success at catching it — and the honest cost of
the harness is one full suite run per clause, over 390 clauses.

The cheap substitute is a single question: does the clause's append ever *execute* while the tool's
own tests run? That is not a restatement of the mutation verdict and it does not have to be. **One
direction of it is a proof**: a clause that never executes cannot be killed by deleting it, because
there is no observation for the deletion to change. So the proxy reports *guaranteed* survivors
rather than suspects, and a gate built on it can never fail a clause that is genuinely tested. The
other direction is only an argument — a clause could fire into a list a test then ignores — and it
was measured rather than assumed: against 32 real mutants over the two tools whose score was already
known, the proxy agreed **32 times out of 32**.

The general form is the part worth keeping. A cheap proxy is usable as a **gate** when its errors
all fall on the side of passing something it should have failed, because then a red is always real
and the only cost of the weak direction is coverage. A proxy that merely *correlates* with the
expensive measurement cannot be a gate at any accuracy, because every red has to be adjudicated by
hand and a gate whose reds are arguable is one that gets switched off. Ask which direction is a
proof before asking how accurate it is.

Two smaller rules fell out. **Price a proxy against the expensive thing on a specimen where the
expensive answer is already known**, and price both directions: the same pass that found 13 real
survivors in one tool found 17 true negatives in another, and a measurement of only the first would
have looked identical for a proxy that flags everything. And **a ratchet that fails only upward
absorbs progress silently** — a count that *falls* is a finding too, or the pin stops being read and
the debt stops being one.

`tools/check_clauses.py` is the instrument and `docs/agents/testing-instruments.md` the practice,
including the rules twenty-six untracked mutation harnesses in `build/` had accumulated, two of
whose cited ancestors are already gone from disk.

A third rule arrived later and it is about the proxy's **population** rather than its accuracy.
[#214](https://github.com/aseeber/PyFiji/issues/214) had to rule on 28 tools the sweep could not
reach, held as one pin called `INLINE_CHECK`, and the ruling turned on the fact that the proxy's
question already names its unit: *did this append run while the tool's own test module ran* is a
statement about a **pair**, so 21 of the 28, having no test module, could not be observed whatever
they grew. **A count is honest only where every member of it is owed the same thing.** Those 28
were in two states that move in opposite directions — owed a seam, and not reachable yet — so one
number could not tell a conversion from an arrival, and the pin is a named queue plus a counted
residue now. Ask what the members of a population are each owed before pinning its size.

**One hundred and twenty-seventh: where neither direction is a proof, make the population
authored rather than derived.** [#181](https://github.com/aseeber/PyFiji/issues/181) had to decide
how a menu row whose entry names an `ij.` class PyFiji owns stops answering `NotBuilt`. The rule
needs one fact — does this module's command answer *any* argument the command table can hand it —
and the tree carries a free map to derive it from: 72 of the 85 modules under `ij1/` open their
docstring by citing the `ij/**/*.java` file they transcribe.

The derived population is **44 rows over 10 classes and 43 of them are wrong.** `ImageMath` backs
nineteen `Process ▸ Math` rows and answers two; `Writer` backs eleven and answers none. A class is
not a unit of work — the arm is, which `executer.MECHANISM_GAPS` had said since #95 from the other
end. So the derivation is not slightly optimistic, it is *inverted*: the case it was built for is
the only one it gets right.

Then the guard hunt, which is the part that generalises. The obvious derived guard — *only where
every other row of the class already runs* — reads like a proof and is not: it lets four classes and
27 rows through, because a class with some rows running and some refusing is exactly what both
`BrowserLauncher` and `ImageMath` look like from outside. `BUILT_LABELS` does not discriminate
either; `image_math`'s equals all of its `MENU_ROWS`, its seventeen unbuilt arms being outside
`MENU_ROWS` entirely. The property that actually separates them is whether the command's argument
is **data or a selector** — a URL against an opcode — and nothing in the registry can see it.

The general form. The hundred-and-twenty-sixth caution asks which direction of a cheap check is a
proof. When the answer is *neither*, the question is no longer how accurate the derivation is; it
is **who authors the population**. A per-module declaration has a blast radius equal to the
declarations, so a wrong one costs one module's rows and a reader can enumerate the risk by
grepping for the name. A derivation's blast radius is whatever the tree happens to contain, it
grows every time somebody adds a file, and nobody who adds one is thinking about the rule. So spend
the measurement on **what a wrong declaration costs** rather than on how often the derivation would
be right — and where the two errors are asymmetric, that settles it: refusing when it could run
costs a row that says why, and running when it should refuse costs a row that lies. ADR 0018 makes
`NotBuilt` mean *wait for a ticket*, so the second is worse than the thing it replaced.

Two things worth keeping beside it. **Check the half of a declaration that can be checked**, and
say which half that is: whether the command is total in its argument is a claim, but whether the
declaration names the declaring module's own class is derivable from the provenance line, and that
is the failure — a typo, or somebody else's dotted name — that would otherwise retarget rows in
silence. And **a name that has only ever described one case cannot be told from the property it
stands for**: `executer.REFUSED_FROM` held the entry each of the loop's answers was read from, every
one of them a refusal for as long as the loop had no branch that could make a row run, and `tests/`
had committed the narrower reading. One row falsified it, only when an install is read, and on the
vendored floor the old assertion would have gone on passing.

`docs/wayfinder/the-install-only-row.md` is the working and [ADR 0008](docs/adr/0008-command-layer.md)'s
fourth declaration the ruling.

**One hundred and twenty-eighth: where a claim carries its own subject, the scan is a check — and
its precision is then the whole of the work.**
[#152](https://github.com/aseeber/PyFiji/issues/152) closed the general case: a number written in
prose about ij1 has no oracle in this repository, 710 disagreements over 132 comment blocks of
which 2 were real, so *"do not write a count next to a value that can be read"* and no instrument.
[#182](https://github.com/aseeber/PyFiji/issues/182) is the exception, and what makes it one is not
that the claim is smaller. `add_plug_in_item(file, "Close", ...)  # :131` says **two things in one
statement**, and the second decides the first: `Menus.java:131` either contains `"Close"` or it does
not. Nothing is counted and nothing is read out of prose. So the test for whether a class of claim
is checkable is not how precise it looks — it is whether the evidence is *inside* it.

**Then the work is precision, and it is all of the work.** The rule above is one line; four gates
around it are the tool, and every one of them was a measured false positive before it was a gate. A
compound statement's citation spans its whole body, so reading the body's literals as the header's
claim invented disagreements by the dozen. Java writes a char in single quotes and escapes its own
backslash, so `replace("_", " ")` and `endsWith("\\")` both read as citing a silent line. An
implicit concatenation is one literal and an f-string's pieces are none, so a transcription that
wraps a long argument had its own line reported as empty. A nested function's statements belong to
it and not to the function around it, or one citation gets two verdicts against two different
files. The readings ran 307, then 145, then 102 as the
four went in, and the last of them is the one worth carrying: **the
anchor**, the `<Name>.java` a bare `:NNN` counts from, taken from the docstring's first paragraph
rather than from anywhere in it. That gate did not remove a false positive — it *revealed* a real
disagreement, because `url_opener.open_url_image` names `Opener.java` thirty lines into its
docstring and every citation in it was being checked against the wrong file, where the wrong file's
answers looked like agreement. **Imprecision fails in both directions, and the direction that hides
a defect is the one you will not notice.**

**A count of wrong claims is not a count of mistakes.** `Menus.addMenuBar` held 88 disagreements and
**three** slips: the head is right, one line goes missing at the `Show Folder` loop, a second at the
`IJ.isMacOSX()` branch, and everything downstream inherits the total — because a sequence maintained
by counting forward from the previous comment cannot recover. So the 88 overstates the mistakes and
*understates* the exposure: correcting them buys one right file and no defence, and the same drift
re-forms the next time a row is inserted. The check is worth more than the corrections, which is
why it is written first.

**And correct a whole unit or none of it.** The oracle sees 13 more disagreements in six other
files, and none of those functions is *only* the citations the oracle can see — the weaker
name-based reading finds 50 functions and 113 citations that land elsewhere. A file corrected where
the check can see and left alone where it cannot is worse than an untouched one, because a reader
can no longer tell which convention a comment follows. So `line_citations.DRIFT_DEBT` names each
function and pins its count, red when it grows and red when it falls, and the residue is
[#217](https://github.com/aseeber/PyFiji/issues/217) rather than a partial pass. A named debt with a
count on it is a different object from an unfinished job: the count is re-derived every run, so it
cannot quietly stop being owed.

[#217](https://github.com/aseeber/PyFiji/issues/217)'s addendum — **paying a debt like this one is
mostly a hand reading, and the honest version says which part was.** `DRIFT_DEBT` is empty: eleven
functions corrected in full, 151 sites. But those eleven carry **197** citations and the literal
oracle reaches **22** of them, so ~89% of the corrections are docstring ranges and inline comments
that nothing here can check and nothing here will notice going stale. What can be re-derived is
recorded instead of the reading: `line_citations.CORRECTED` names each function and the *shape* its
drift had, and `shape_of` turns §5's four-ticket-old reading of the weak oracle's histogram into a
partition anybody can re-run. **A reading nobody can re-derive is not a finding, it is a memory.**

The reading also cost §5 its own worked example. `menus.add_item {8: 3}` had been offered since
#182, and in #217's own issue body, as the case where a lone histogram row is *a collision on
`add(`, not a slip* — and every one
of its citations into `Menus.addItem` is eight to twelve lines early, while the four in the same
docstring that name **other** methods of the same file are exactly right. The `0` in its histogram,
the reading that refuted a constant shift, was itself the collision. So: **an example offered to
teach you to discount evidence is the one to re-take first**, and a citation that agrees is only
evidence if you have checked *what* it agrees with.

`docs/wayfinder/the-drifting-citation.md` is the working, and
`docs/agents/measuring.md`'s *Claims about ij1's shape* now carries the exception beside #152's rule.

**One hundred and thirty-third: a wrong identifier is repaired by reading the register, not by
picking another plausible value — and a convention that takes the next value from the last entry
carries one bad entry into every entry after it.**
[#184](https://github.com/aseeber/PyFiji/issues/184). This file defined four ordinals twice, and
`git log` over the 150 commits that touch it says all four descend from one repair.
[#143](https://github.com/aseeber/PyFiji/issues/143)'s caution was authored as `**Sixty-ninth:`
while the highest in use was the ninety-first; [#146](https://github.com/aseeber/PyFiji/issues/146)
found that collision, *repaired* it to `**Eightieth:` — also taken — and appended `**Eighty-first:`;
[#145](https://github.com/aseeber/PyFiji/issues/145) and
[#141](https://github.com/aseeber/PyFiji/issues/141) then appended the eighty-second and the
eighty-third. Each of those three read the heading above it and added one, which is the convention
and is right only for as long as that heading is right.

**The other repair is the control, and it is the same week.** A fifth collision, on the
eighty-seventh, was fixed by taking `max + 1` rather than a plausible number, and it is not in this
block. One file, one defect, two repairs — and only the one that read the register ended it.
`tools/caution_numbers.py --next` is that read and it is one command, which is the whole reason it
answers with a single number.

**The repair is the expensive half.** The sixty-ninth was one wrong heading; the eightieth through
eighty-third were four, and by the time an instrument looked, **20 citations across 13 files**
pointed at an ordinal that resolved to two different cautions — so each had to be read to say which
one it meant. **12 meant the newer caution, 5 the older, and 3 were sentences about the collision
itself**; no rule produces that split, which is why this renumber could not be scripted and the
reading was the work. The hundred-and-twenty-eighth caution's corollary holds a second time: 20
wrong pointers, one bad repair.

**And the block kept its place while taking new numbers, so this file's ordinals are no longer in
document order.** That is deliberate and it is not a defect to tidy. An ordinal is an identity and a
position is a date: those four cautions sit where they were written, between the ninety-first and
the ninety-second, and they are numbered 129 through 132 because that is what was free when the
collision was finally paid. Anything that reads this file by counting headings, or by trusting the
last one it passed, is wrong here by construction — which is the argument for `--next` restated from
the other end.

`docs/wayfinder/the-numbers-and-their-readers.md` is the working, and `tools/caution_numbers.py`
has no `KNOWN_DUPLICATES` any more: after #184 a repeated ordinal is a finding with no census to
admit it.

**One hundred and thirty-sixth: where two identifier spaces share a range, only a hole tells you a
reference was read out of the wrong one.** [#183](https://github.com/aseeber/PyFiji/issues/183).
Forty-six citations named a caution this file defined nowhere, and the repair split cleanly in two
because the two halves had nothing in common but the symptom.

**Thirty-seven of them were right and the heading was missing.** The three paragraphs between the
thirty-eighth caution and the forty-second are the thirty-ninth caution, the fortieth caution and
the forty-first caution, and three readings agree on it (spelled one at a time because a list of
three ordinals under one plural `cautions` is a citation form the census cannot see, which is
[#215](https://github.com/aseeber/PyFiji/issues/215)'s and was in this paragraph's first draft):
the claim each citation states is the claim each paragraph makes, the
paragraphs sit between those two ordinals in document order, and `git log -S` puts each one's commit
between the thirty-eighth's commit and the forty-second's. Two were cited **by the very commit that
wrote them** — the author knew the number, said it in prose, and never put it in the heading. So the
register did not skip three ordinals; three headings were incomplete, and 37 citations pointed at
nothing for a month while `--check` reported them as citations of nothing rather than as three
cautions missing a word. Numbering them moved no citation at all.

**Nine of them read a ticket number as an ordinal, and that is the general case.** This file's early
convention tagged a caution with the ticket it came out of — a bare parenthesised hash and number,
sometimes two or three of them at once, which is the first tell that it cannot be an ordinal. **Read
off `tag_lines`: 20 numbers were tagged that way, 13 of the 20 are also a defined ordinal, and in not
one of the 13 do the tag and the ordinal mean the same caution.** So the two identifier spaces
overlap on thirteen numbers and agree on none of them, which is not an inference but thirteen
counterexamples — and `git log` adds a different kind by showing that no ordinal in the file was
granted by the same-numbered ticket. The nine citations meant the two tagged paragraphs that now
carry the hundred-and-thirty-fourth and the hundred-and-thirty-fifth. Both predate the *ninth*
caution by a day, so 26 and 27 were never theirs by position or by date, and taking those numbers
would have been the hundred-and-thirty-third's error one ticket later: picking a plausible value
instead of reading the register. `--next` answered.

**The numbers in the paragraph above are not spelled in their own notation, and that is the rule
rather than fastidiousness.** A first draft wrote three example tags out, and `tag_lines` counted
all three: a page about a defect that contains the defect is a false positive for every sweep that
ever looks. Same rule as `docs/wayfinder/the-numbers-and-their-readers.md`, which declines to spell
a dangling ordinal, and as the encoding note in `docs/agents/issue-tracker.md`, which names its
damaged sequences by codepoint.

**The half that matters is the half that did not happen.** Those nine were found because 26 and 27
are undefined — a citation of nothing is loud. Thirteen ordinals collided with a tag when this
ticket read them and they carried **45** citations, every one of which was read by hand and every
one of which means the numbered caution; had any been read off the tag instead it would have
resolved, to the wrong caution, in silence. The population a hole exposes is not the population at
risk. So the habit is the sixteenth caution's applied to a namespace: when a document numbers its
own parts, do not write a second number beside them in the same shape — and where one already is,
the only check that exists is a reference that resolves to nothing.

**And this repair made the fourteenth collision itself, which is the caution paying out on the
ticket that wrote it.** A tag names 41, and 41 was one of the three gaps — so a citation read off
that tag used to dangle and be caught. Numbering the forty-first makes it resolve, to the folder
scan's order rather than to the mutation harness the tag's paragraph is about. That is the right
trade, because it buys 37 citations that resolve correctly against one that would resolve wrongly if
anybody ever wrote it, but it is a trade and not a free repair: the loud case was converted into a
silent one on purpose, and this sentence is the only thing that will say so.

**And the repair was to spend the notation, not to keep the ruling: a shared range is harmless and
a shared shape is not.** [#218](https://github.com/aseeber/PyFiji/issues/218). Every one of the 35
tags is a markdown link to its issue now, `tools/caution_numbers.py` fails on a bare one, and the
paragraphs above are a historical reading rather than a live measurement. Three readings decided it
against the option of leaving them and relying on this caution. **This ruling has no measured
effect**, because the convention had already stopped: the last number to gain a tag did so on
2026-08-06 and this caution was written on 2026-08-23, so *"nothing has gone wrong since"* is not
evidence about the ruling — it is seventeen days of a habit that had ended before anybody wrote it
down, credited to the writing. **The check that could not exist in the one notation is trivial in
the other**, and that is the trade rather than a bonus: a number read out of the wrong space
*resolves*, so there is no observation to gate on, while a link states its number twice — as the
text a reader sees and as the issue it opens — so the two can be read against each other, and every
link in this file now is. The hazard is not removed. It is moved somewhere an instrument can stand.
**And the collisions were never the danger.** Of the 147 numbers this file linked before the
conversion, 87 are also a defined ordinal — six times the fourteen that made a tag dangerous — and
not one of the 87 is a hazard, because the notation says which space a reader is in.

**What it cost, so the next person can weigh it rather than inherit it.** The twenty-and-fourteen
measurement is historical; the test that asserted the two spaces disagree at every collision
retires with it, deliberately, because a measurement whose population is gone is not a measurement
that has gone quiet. And 32 lines here grew by the length of a URL apiece rather than being
re-wrapped, one of them to 231 characters: fold every link back to its bare number and this file is
byte-for-byte what it was, which is a stronger claim than the unchanged wording that was asked for
and the only reason a diff touching twenty paragraphs of prose is reviewable at all. Re-wrapping is
still available to anybody who would rather have short lines than that property.

**And the rule two paragraphs up binds this one twice over now.** The numbers here are not spelled
in the notation they describe, for the reason given there — and for a second reason since #218,
which is that `--check` reads this file for a bare tag and for a link that opens an issue other
than the one it names. A page that spelled either defect out would be the first finding of the
check that exists to describe it.

Two smaller rulings the repair had to make, recorded so the next author does not re-derive them.
**An ordinal is granted on demand**, which is why two paragraphs out of forty in that early prose
have one and the rest do not: a claim nobody cites needs no name, and a claim somebody cites needs
one that resolves. And **a gap is a dead number** — nothing is ever numbered into one, so a citation
of a gap is a defect rather than a thing to admit. `tools/caution_numbers.py` has no `CITED_GAPS`
any more: after this ticket a citation of an undefined ordinal is a finding with no census to excuse
it, the way a repeated ordinal became one after #184.
`docs/wayfinder/the-numbers-and-their-readers.md` §11 is the working, and the two citations that
said *forty-first* while their own sentence stated the forty-third's claim are in it — an off-by-two
nothing but reading could have caught, because both ordinals resolve.

**One hundred and thirty-seventh: find a claim by the structure that defines it, never by the words
it contains, because every restatement of it matches too — and a scoping decision built on where the
match landed inherits the error whole.** [#183](https://github.com/aseeber/PyFiji/issues/183).
#159's census recorded where each dangling ordinal's caution sat, and for the thirty-ninth it
recorded `:828`. Measured against the commit that wrote it, `:828` held the *summary* paragraph —
"the standing cautions, summarised", which repeats *a line can be redundant in the original and
still worth transcribing* in a list of one-line restatements — while the caution itself was at
`:1788`, nine hundred and sixty lines further on. The search was for the claim's words. Both
paragraphs contain them. Nothing in the match said which one it was.

**The cost was not the wrong line; it was the ruling built on it.** With the thirty-ninth's target
at `:828` and the twenty-seventh's at `:868`, any numbering in document order would have had to
place 39 before 27, and *"no positional rule produces both"* followed — so #159 ruled that the
ordinals could not be recovered from the file and scoped its own ticket to **reporting** the
dangling citations rather than repairing them. The argument was valid and one of its premises was a
text match. With the true positions, document order recovers three of the five ordinals exactly:
`:1792`, `:1830` and `:1846` sit between the thirty-eighth and the forty-second, in order, and 37 of
the 46 citations were correct all along. Two tickets and a month were spent on the strength of one
wrong line number, and the eighty-sixth caution is the other end of it — *the fix for a restatement
is to delete it, not to correct it* — because this restatement did more than repeat itself. It stood
in for its own subject and took an instrument with it.

So when something records a **position**, ask what found it. A heading a parser returned is a
structural answer and carries its own oracle; a line number from a grep for the prose is a reading
of whichever copy came first, and the file's own habit of restating each caution in a summary block
guarantees there is another copy. `tools/caution_numbers.py` no longer records a position for
anything — `definitions()` returns them and `tag_lines` derives them — which is the
hundred-and-twenty-eighth caution applied to a line number instead of a count.

**One hundred and thirty-eighth: a witness that records a change cannot witness the state it
changed from.** [#186](https://github.com/aseeber/PyFiji/issues/186). The effect reference records
the OS clipboard as a **value** and the preferences file as a **delta**, and that one difference
decided which of two channels could be measured at all. `sysclip` sits in `after_all` on every
snapshotting row, so the two launches' control rows read `text:404dd7b1` against
`image:16x16:3cbc0a77` and the leak between them is visible at row 1, before either launch had run
a command. `prefs` reports what moved since the startup snapshot, so it reads `-` at both control
rows — and it would read `-` however far apart the two `IJ_Prefs.txt` files were, because the
snapshot it is a delta from is the thing under question. **A delta is a witness of its own
subtraction.**

The same defect has a weaker form: a witness that records a **size**. `props=378` in both halves,
and two different property sets of the same size read as identical. The env table carried the shape
one level up — `196 keys snapshotted at startup`, a count — which is why this ticket's whole change
to the harness is a digest beside that count, and why it cost nothing to read: `join_env` already
renders a disagreement between the halves as `a: X | b: Y`, so the joined env table was already the
differ for launch-level facts and this fact simply was not one of them.

**The weaker form has an escape the delta does not, and
[#219](https://github.com/aseeber/PyFiji/issues/219) took it.** A size is only dishonest where
something can change the table without changing its size, so the answerable question is *which
rows can* — and over the pinned 1.54p tree the answer is none. `ij.Prefs.props` is written at
three sites, all three are `IJ_Props.txt` arriving through `Properties.load`, and the one method
holding them has no call site behind a row: `IJ.init()` is the near miss, since `IJ.run` is the
harness's own driver, and its guard's second conjunct is falsified by the env table's own
`Menus.getCommands().size()`. So the column keeps its size and costs one citation rather than a
digest, and the emptiness is ten `props-*` clauses in `tools/interlaunch.py` instead of a
sentence. **A witness weaker than its subject is a defect only where the subject can move**, and
deriving the population that could move it is cheaper than the instrument that would watch it.
The other 49 writes of an identifier spelled `props` in that tree are why the derivation had to be
a list with a ruling per member rather than a count: six of them are `props.put` lines inside
package `ij` itself, and every one of the six means `System.getProperties()`.

The hundred-and-twenty-third caution is the neighbouring shape and the two are worth keeping apart.
There, a component's failure had no output of its own; here the output exists, is recorded on every
row of both halves, and still cannot answer the question, because of what it is an output *of*. So
ask of every witness whether it records a value or a change in one — and if a change, name the
thing it is a change from and say how *that* is recorded.

**One hundred and thirty-ninth: a channel needs a name the other end can say, so a survivor nothing
can name is a leak and not a channel.**
[#186](https://github.com/aseeber/PyFiji/issues/186). *Survives a JVM and a row can write it* looks
like the whole predicate for a value one launch can hand the next, and measured against six
channels it selects three that cannot move a cell. `File ▸ Save As ▸ AVI... ` leaves seventeen
`imageio*.tmp` files outside the working directory through `javax.imageio`, and every one of them is
a fresh `File.createTempFile` name: even a survivor could not be read, because nothing in the next
launch can say which file it was. That row is out for two independent reasons — none of the recorded
names is on the machine now, and the names are unrepeatable — and it matters which reason, because
only one of them could ever change.

The fourth clause is the one that decides a *tier*: did the two launches actually see different
values? A channel both of them inherit unchanged from before either started is symmetric, and a
symmetric channel cancels in the comparison a tier is. The single-instance stub is in that position
because it predates both launches and no row writes it; the sample cache is in it for a better
reason — the directory has a **fixed point**, so `Cache Sample Images `'s own write returns it to
the value it already held, which is why that row's empty observable and its `invariant` tier are
readings of a warm cache rather than of a download. A survival test by timestamp would have called
that a leak: the content is identical every drive and the mtimes move every time.

And the answer to a channel the precondition cannot reset is not a reset. There are two ways to make
one harmless — **closed at the writer**, where nothing the walk drives can write it, or **recorded
at the reader**, where the value is in the table and a difference is therefore a finding — and where
the record lives follows the channel's grain: per row for one a row can write, once per launch for
one only a launch can leave. `tools/interlaunch.py` is the enumeration and
`docs/wayfinder/interlaunch.tsv` the table.
**One hundred and fortieth: a fingerprint over a tuple cannot say which member moved.**
[#188](https://github.com/aseeber/PyFiji/issues/188). `cell_reproducibility` asks whether a cell of
the effect reference can be measured twice, and answers it by digesting `outcome + "\x00" + obs` per
row and diffing two sweeps of one specimen. 406 rows agreed and 18 did not, and the 18 were read as
*cells that are a sample*. **Four of them are not.** Three `GelAnalyzer` rows have a byte-identical
observable across the two runs — empty both times — and moved their `outcome` from `TIMED OUT` to
`OK`; `Copy to System` has a byte-identical *after*-value and moved its precondition. So the digest
was right about the tuple and wrong about every reading anybody took off it, and the reading it
invited was the one a build ticket needs.

The recovery is the useful half. A fingerprint is not opaque when a member's **domain is small**:
`obs` is committed in full for every differing row and the outcome vocabulary has six members, so
six candidate digests recover run one's outcome exactly — uniquely for all 18 — with no re-run and
no new artifact. That is how the census's own prose about three rows *"timing out on the first run
and returning on the second"* became a derived column, and how a fourth row's unrecorded
`TIMED OUT` was found at all.

So digest the members separately, or keep one member's domain small enough to invert. And when a
composite witness moves, never name the mover until you have asked which member did — the
hundred-and-thirty-eighth caution is the same family one step earlier, where the witness could not
answer at all.

**One hundred and forty-first: where the original could have removed a non-determinism and did not,
the non-determinism is the specification.**
[#188](https://github.com/aseeber/PyFiji/issues/188). Three rows fill pixels from a `Random` nothing
seeds, so their cells are one draw, and the obvious repair is to seed it and re-take. ij1 has the
hook: `ImageProcessor.setRandomSeed`. **And ij1 uses it** — `ij/plugin/Benchmark.java:41-43` seeds
`12345`, creates its 16-bit noise image, and clears the seed again, which is why `Benchmark` is a
row of the effect reference, reads `invariant`, and is absent from the irreproducibility census at
all. A row with pseudo-random pixels whose cell reproduces exists, and it reproduces because ij1
asked for it.

ij1 does not ask for it on `Add Noise`, `Add Specified Noise...` or `Salt and Pepper`. So a port
that seeded those rows would agree with a reference it had changed the meaning of, and disagree
with the program it is transcribing — the divergence would be *introduced by the fix*. What the
reference owes such a row is not a better value but a different assertion: the call and its
arguments, which is what [#156](https://github.com/aseeber/PyFiji/issues/156) already ruled for an
effect that leaves the JVM.

The general form cuts both ways and the second way is the one that costs. Before removing a
non-determinism from a measurement, look for the place the original removed it, and if the original
could have and did not, **the measurement is correct and the expectation is wrong**.
`docs/wayfinder/sampled-cells.tsv` is where each such row's assertion is recorded, and ADR 0014's
#188 section is the ruling.

**One hundred and forty-second: a sweep that resumes across launches carries a different
precondition on either side of the break, and no column records where the break was.**
[#189](https://github.com/aseeber/PyFiji/issues/189). The effect reference's `Image ▸ Type ▸ 8-bit`
cell moved between two takes with the input digest and the display range byte-identical on both
sides, and the cause was not in the row. `Edit ▸ Options ▸ Conversions...` writes
`ImageConverter.doScaling`, a static nothing persists and nothing resets; the replaced reference's
env table records **132 rows already recorded before this launch**, so the launch that measured
`8-bit` began fifteen rows *after* the write and carried the JVM default instead. The write and the
read were in different JVMs. So the value that cell records is a fact about where a sweep happened
to stop, which is not a property of the row, the specimen, or the run order — the three things the
table has columns for.

Two rules follow, and the second is the cheerful one. **A resumable sweep needs the resume points in
its own env table**, because a `done[]` list makes the JVM's age per row unknowable from the output
alone. And **before overwriting a resumed reference, read the boundary**: it is a natural experiment
nobody paid for. Here it gave 292 rows measured under two values of every static written before the
break, and subtracting `cell_reproducibility`'s census of cells that do not reproduce left exactly
one — which is how the exposure of this whole class of contamination came to be a measurement rather
than an estimate. `tools/static_writers.py`.

**One hundred and forty-third: "nothing persists it" is not "nothing writes it", and the
session-scoped setting is the one most likely to be inherited.**
[#189](https://github.com/aseeber/PyFiji/issues/189), and three committed claims in this repository
had made the slip in the same field. `ImageConverter`'s `doScaling` has its
`Prefs.getBoolean` load **commented out** (`ImageConverter.java:14-15`), so it is absent from
`IJ_Prefs.txt` and PyFiji is right not to read a key for it. From that, two of this repo's own notes
concluded that nothing assigns it, and a third concluded that `Prefs.calibrateConversions` — whose
load *and* save are both commented out (`Prefs.java:600`, `:633`) — can never be true at all.
`Options.java:186-191` assigns both, from the *Scale when converting* and *Calibrate* checkboxes.
Not persisted, and not never true: **not true at startup**.

The inversion is the part worth keeping. A persisted setting is restored by whatever restores
preferences — the effect harness's `restorePrefs` puts the whole map back before every row. A
session-scoped one has **no restorer at all**, precisely because it has no file to be restored from.
So the property that makes a setting look harmless is the property that makes it outlive the row
that wrote it. Read *"session-scoped"* as *"nothing will reset this"* and ask who writes it.

**One hundred and forty-fourth: a zero from a one-defect-at-a-time measurement is not evidence
that the defect is harmless — two defects reaching the same place by different paths each measure
zero.** [#190](https://github.com/aseeber/PyFiji/issues/190), and the rule it dents is one this
repository leans on hard. #163, #185 and #190 each refused to bundle a second fix into a commit,
because a moved cell has to be attributable to one cause; #189 refused to let a needed reset ride
#209's drive for the same reason. That discipline is right and it stays. What #190 found is that
its *converse* does not hold.

`tools/macro_fork.py` charged `ij.plugin.Compiler.open`'s `open-dialog` site to every row of the
class. Two separate defects put it there: the terminal `else` of an argument dispatch chain, which
is guarded by the negation of the literals above it and no guard in that file could spell a
negation, and the collapse of a name's overloads onto one span, which walks `edit()`'s body as if
it were `run`'s. Neither fix alone empties the overlap; both together do, and the site is the last
thing in it that is not genuinely called both ways. A programme that prices a defect by what
removing it moves would have ruled each of these harmless, in turn, on a correct measurement.

So the reading to distrust is a *zero*, not a number. When a fix measures nothing, that is a
question — is anything else reaching the same site? — and not a discharge. The cheap check
is the one that found this: name what the site is reached **by**, path by path, rather than
asking what the table does when one path goes away.

**[#225](https://github.com/aseeber/PyFiji/issues/225) landed the pair and corrected this
caution's own arithmetic, in the direction that weakens it.** The claim that *each* moves nothing
was measured with a probe, and the probe modelled the terminal `else` as an **edge in the call
graph** — so eight of its twelve regions, the ones reaching a fork site directly rather than
through a call, were invisible to it. That half moves five attributions alone. The **collapse**
moves zero alone, exactly as stated, so the caution keeps its specimen and gets a sharper
statement: it takes only **one** defect of a masking pair to score zero for the pair to be
discharged, and a pair is the smallest case rather than the shape of the rule. A counterfactual
measured by a probe is a claim about the probe until the fix lands and reproduces it.
`docs/wayfinder/the-macro-fork.md` §15 and §17.

**One hundred and forty-fifth: a decision *not* to change something is only as durable as the
number it was taken on, so pin the counterfactual.**
[#191](https://github.com/aseeber/PyFiji/issues/191) declined to make a constructor a framework
entry point in `tools/macro_fork.py`, and the reason was a measurement rather than a principle: the
constructor genuinely *is* the framework's unconditional call for the twelve row-backing classes
that declare no entry method, and seeding the reach closure there would move `structural` 459 to
473 and `class-level` 28 to 14 — fourteen attributions, all on one row, every one of them false.
The tool would read as more resolved and be less correct.

Written as a comment, that reason expires in silence: the day the closure is fixed the fourteen go
to zero and the comment still says *no*. So the number is a pin — `CTOR_SEED_PRICE`, from
`ctor_seed_price()` — and `--check` fails **in both directions**, growth and zero alike. Zero is
the interesting one, because nothing else in this repo would ever say *the change you declined is
now free*. [#226](https://github.com/aseeber/PyFiji/issues/226) tripped it: the price reached zero, the
seed was taken, and the pin was **re-pointed rather than retired** — it now compares the two seed
readings, so it still goes red on the event the argument turns on. A pin retired because its road was
taken is this caution read from the other side.

The general shape is that this repository already pins what it *did* — `BASIS_COUNTS`, `OVERLAP`,
`SITE_COUNTS`, `GUARD_SHAPES` are all ratchets on a change that landed — and pins nothing about
what it decided against, which is the larger set. A rejected alternative whose price is measured is
cheap to hold and it holds the reasoning, not the conclusion. Where a ticket says *"we are not
doing this, because it would cost X"*, X belongs in a pin. The hundred-and-forty-fourth caution is
the companion and the two are one rule from two sides: a zero is not a discharge, and a price is
not a permanent one. `docs/wayfinder/the-macro-fork.md` §16, `docs/agents/measuring.md`.

**One hundred and forty-sixth: a lookup keyed on a column that is not a key does no harm for one of
three reasons, and only the first of them survives an edit — so record the reason, because the
count cannot tell them apart.**
[#192](https://github.com/aseeber/PyFiji/issues/192). `{r["label"]: r for r in rows}` keeps
whichever row loaded last, silently. Of the 88 such builds in `tools/`, two keyed on a column that
is not a key, and **both were doing zero harm** the day they were measured:

* `command_survey.pane_tier`'s `iface_of` collides on 10 labels over 20 rows, and **all 10 agree**
  on `iface` and `klass`, the columns it reads. A command has one interface however many paths it
  sits at, so the duplicates agreeing *is* the answer. Safe, and safe permanently.
* `command_survey.pane_pyfiji`'s `by_label` collided on 36 labels over 83 rows, and **not one of
  the 36 agreed** on `path`, the only column it was read for. It was harmless because the branch
  that reads it fires once per *misplaced* PyFiji row and nothing is misplaced. Unexercised, not
  safe — wrong the first day the branch runs.
* `menupopup.drive_fiji_dropdowns` keys on a `menu` that is unique **only because the comprehension
  runs before two `rows.extend(...)` calls**. Three lines further down, two keys collide, and the
  table that round writes proves it. Correct, and correct by position rather than by argument.

Uniqueness is a property of `(file, column, row filter)` — the hundred-and-eleventh caution — and
the third case is why it wants a fourth term: *where in the function the build runs*. None of the
three is visible in a count of the harm, so `tools/join_keys.py` pins **both halves** of the one it
kept: that the keys still collide, and that the colliding rows still agree on what the caller reads.
A collision that stops colliding is a finding, the same way an exemption nothing revokes outlives
its reason.

And the boundary, which the same ticket measured: **a unique key is necessary and not sufficient.**
#165's own collision, over `leaves()`, has 32 colliding labels whose rows agree on all three columns
the caller read — so the collision cost nothing, and the join was still wrong. What cost three rows
their tier was a *miss*: a popup item's label is not its command's label, so the lookup found
nothing at all. No uniqueness check would ever have said so.
`docs/wayfinder/the-key-and-the-column.md`.

**Addendum ([#227](https://github.com/aseeber/PyFiji/issues/227)): the miss was measured, and the
answer is that a default which *names itself* is honest about every row it touches and silent
about how often it is taken.** The read side of every lossy build in `tools/` is 129 reads in
three shapes — `d[k]` (92, a miss raises, the safe spelling), `d.get(k)` (25, a miss becomes a
branch) and `d.get(k, <default>)` (12 over 11 groups, a miss becomes a **value**, and a value
printed or written is a claim). Six of the twelve defaults #227 found were claims. The one ruled
`named` is the one to read twice: `pane_tier`'s
`iface_of.get(r["label"], "(not in the inventory)")` cannot mislead a reader about any single
row — it says exactly what happened — and if the join broke *entirely* the pane would print a
full column of it and stay green, because nothing was watching the **rate**. It misses 2 of 424
and both are the harness's own controls, so `join_keys.MISSES` pins the pair. *An honest label on
one row is not a measurement of how many rows are wearing it.*

Two more things the same reading settled. **The unit is the site, not the pair**: #192 declined
the pair because the keys "come from somewhere else entirely", which is true of the general read
(23 of the 37 `.get`s key on a local) and false of the ones that can lie — six of the twelve
defaults key on a *literal*, where a set difference degenerates to one membership question that
names the row instead of counting a gap. And **`fires` is not the same as safe**: three of the
five defaults whose miss makes a clause complain do so only because some *other* value in the
comparison happens to be a non-empty string. Empty `window_census.CONTAMINATION`'s own term and
the same miss goes silent — the hundred-and-forty-sixth caution's second bullet, *"Unexercised,
not safe — wrong the first day the branch runs"*, one layer along.

**One hundred and forty-seventh: a findings document lends its measured asset's authority to
the prose beside it, and a ticket written from the prose inherits the error without inheriting
the doubt.**
[#194](https://github.com/aseeber/PyFiji/issues/194). `docs/wayfinder/the-message-box.md` is
half a committed table and half an argument, and nothing in the reading distinguishes them.
Its §5 described `ZProjector.lutMessage` as a *single-line message* beside
`LutApplier`'s *three lines* — a descriptive aside, in a paragraph whose neighbours were all
measured. #194 was written from that sentence and made the difference its **shape**: *"one row
is complete in both arms and one is not"*, and *"that difference should be visible where the
row's state is recorded"*. There is no difference. `ZProjector.java:33-36` is two newlines over
three lines, every one of the three `IJ.showMessageWithCancel` messages PyFiji has is
multi-line, and all three build the same `ij.gui.MultiLineLabel`. A third of the ticket was
scoped around a fact nobody had measured.

**What makes this its own caution rather than the hundred-and-first again** is where the error
sat. That one is about numbers in prose going stale; this one is about a *qualitative* claim
that was never true, sitting inside the document whose job is to be the evidence — so the
usual defence, *read it off the instrument*, points at a file that did not carry the fact. The
table had six rows and none of them was about a message's shape.

The fix is #182's amendment applied one surface over: **the claim could have carried its own
oracle, so it should have.** *Single-line* is `msg.count("\n")`, and the thing it is a proxy
for — which component `addMessage` builds — is one call: `gd.getMessage().getClass()`
(`GenericDialog.java:792-796`, `:1651`). Measuring the component rather than counting the
newlines is what makes the row a claim about ij1's behaviour instead of about a string, and it
cost no window and no launch. Five rows of `docs/wayfinder/message-box.tsv` are that, and the
ticket's premise died on the first of them.

So: **before a ticket's scope turns on a distinction, ask which committed cell holds it.** If
none does, that is the first thing the ticket measures, not a thing it assumes.
`docs/wayfinder/the-message-box.md` §8.

**One hundred and forty-eighth: a bound is not derived until it has been scored against the
answers you already have, and both times somebody skipped that step the bound returned zero
for every one of them.**
[#223](https://github.com/aseeber/PyFiji/issues/223) and
[#220](https://github.com/aseeber/PyFiji/issues/220), filed the same day and landed hours apart,
on two unrelated censuses and two unrelated tables. #223's **ticket** proposed bounding a static
write's reach by asking which later rows' classes **name** the field; run against the two writes
that had actually been measured, it scored both unreachable, because a `private static` read
through a getter is named by no file. #220's ticket proposed no screen at all -- the **agent**
reached for `outside-the-jvm.tsv`'s `reaches` column, because it was committed, derived and next
to the subject; run against the two rows the reproducibility census had measured under that cause,
it scored both `no`, because that column greps its five doors **inside the row's own class** and
`URLOpener`'s exit is one call out. **That the two arrived by different routes is the point**: a
ticket can propose one and a reader can reach for one, and neither route carries a control with it.

Neither column is wrong. Both are sound answers to the question they were built for, and in both
cases the ticket reached for one because it was committed, derived and near the subject. That is
the whole hazard: **a bound made of derived parts looks derived**, and a reader has no way to
tell it apart from one that works. Shipping either would have traded an honest *unmeasured* for
a derived-looking claim that is false, which is strictly worse than the gap it closed.

The control is free and it is already on disk: a census exists precisely because somebody
measured some of the population. **Score the candidate bound against those rows before writing
anything else.** A bound that returns them is worth its prose; a bound that misses them is
a finding about the bound, and reporting *that* is what both tickets ended up delivering instead.
`tools/cause_bounds.py`'s `depth` clause and its `--loose` arm, which prints the predicates *that
module* refused with the count that refused each; #223's equivalent is the reading its census
keeps beside the verdict, including its zero.

**What makes this its own caution rather than the hundred-and-first again** is direction. The
hundred-and-first is about a *number in prose* being unfalsifiable and says make it the output of
something. This one is about a number that already **is** the output of something and is still
wrong, because the something answers a neighbouring question. Deriving it is what makes it
dangerous rather than what makes it safe.
**One hundred and forty-ninth: when a ticket names the cause and prices it alone, the residue after
fixing it is a measurement and not a rounding error — read what is left before crediting the
fix.**
[#226](https://github.com/aseeber/PyFiji/issues/226). The ticket had done the costing properly. It
named three candidate causes of `CTOR_SEED_PRICE`, priced each one alone against
`ctor_seed_price()`, and concluded that cutting `RoiManager.runCommand`'s outgoing edges was
*"necessary and sufficient on its own"* — the other two measured zero. That table was right about
the two zeros and wrong about the word *sufficient*: the honest fix takes the constructor's reach
from **6 fork-site methods to 2**, not to 0. The difference is that the ticket's probe **deleted**
the dispatcher's edges, and the fix **gates** them, and the two are only the same where the gate can
be computed.

The residue was two names, `saveOne` and `saveMultiple`, and reading them found a third defect that
nothing in the repo knew about: `_guard_walk` closed a guard at the depth the *line* was entered
with, so on `} else if (cond) {` — where the leading `}` and the trailing `{` cancel — the guard was
cleared on the branch body's **second** line. 71 lines over 11 of the 155 row-backing classes, in a
walk three tickets had already read closely. It was invisible because a lost guard reads as an
*unguarded* line, which is the widening direction: it invents reach rather than hiding it, so no
verdict was ever wrong and no ratchet could go red. It surfaced only because something finally
needed those lines to be guarded.

The pair is then the hundred-and-forty-fourth caution's shape one level up: the dispatcher gate and
the guard closing each leave the constructor reaching a fork site without the other, and neither
alone gets the price to zero. What is new here is not the masking — it is **where the second defect
was found**. Not by a sweep, not by a census, but by asking why a number that was supposed to be 0
was 2.

So the rule is about the arithmetic of a fix rather than about any one instrument:

* **A cause priced alone is priced against the tree's other defects still in place.** The ticket's
  *sufficient* was measured with a blunt cut standing in for the real change, and a stand-in that
  over-removes will always look sufficient.
* **Take the number the fix actually produces and subtract the number it was supposed to produce.**
  If the remainder is not zero, it has a cause, and that cause is a thing nobody has named.
* **The remainder is smallest exactly when it is most tempting to round.** Two of six looks like
  noise beside four of six; it was a tree-wide defect in the guard walk.

The same ticket found a second one the same way and it is worth recording beside this, because the
mechanism is identical: `constructor_seed` read the class's name with `_CLASS_DECL`, a pattern built
for `_superclass` that requires an `extends` clause. For every class declaring no superclass it
returned `None`, the seed was silently empty, and — a missing seed being a *narrowing* — nothing
went red. What caught it was a test that asserted the name against `path.stem` over all 155
row-backing classes rather than over the one class the ticket was about. The hundred-and-forty-eighth
caution is the neighbour: a part that derives correctly for the question it was written for is not
thereby correct for the question you are asking it.

`docs/wayfinder/the-macro-fork.md` §19, `docs/agents/testing-instruments.md`.

**One hundred and fiftieth: an ordinal is an identifier when nothing renumbers and an index when
something does, and the two look identical in prose — so the question to ask of any numbered
reference is which of those the number is.**
[#216](https://github.com/aseeber/PyFiji/issues/216). This file's own caution numbers and a
citation to a list position are the same sentence shape. They have opposite hazards, and the
difference is entirely in what the target does when somebody adds to it.

* A caution ordinal **names**. `caution_numbers --next` is `max + 1` and never fills a hole, so
  writing a new caution moves no existing number and no citation of one. What can go wrong is a
  duplicate, a gap or a citation of neither, and `tools/caution_numbers.py` is the instrument for
  exactly those three.
* A list position **indexes**. Inserting an item above one retargets every reference below it,
  the reference still resolves, and the resolution is now wrong.
  [#181](https://github.com/aseeber/PyFiji/issues/181) did this to five sentences at once by
  adding a fourth entry to `executer.ROW_DECLARATIONS`; they were found by a grep run on a hunch.

**The obvious check is worthless and the ticket said so before it was built.** Verifying that the
Nth item exists would have passed all five of #181's, because after the insertion a fourth item
existed. What works is requiring the citing sentence to quote something the item itself says:
the ordinal becomes navigation and the quotation becomes the claim, which is `line_citations`'
*the oracle is inside the claim* on a second subject. `tools/bullet_citations.py` resolves a
caution, a `§N` and a `` `module.SYMBOL` `` and reads the quotation against the item the ordinal
lands on; the rule and its price are in `docs/agents/testing-instruments.md`.

Derived over `git ls-files`, the tree held 19 of these where the ticket had listed 12 by hand,
and **three were already wrong in three different ways** — one off by one inside this very file
(the hundred-and-fourteenth caution, cited as its first item while the same clause states its
second), one counting inside a `§3` of a document whose sections have never been numbered, and
one counting inside a `§4` that is a table. The anchor takes the checked population from 2 to 9.

**And the one entry in `bullet_citations.RULED` is the file that tells the agent to apply the
rule.** `.claude/ralph/PROMPT.md` carries an unanchored one, correct today, and the harness
refuses at the permission layer to let the loop edit its own prompt — the same mechanism as the
desktop refusal, working as intended. It is named and pinned rather than routed around, because
excluding a path from a sweep is the one exemption `tools/redaction_sweep.py` forbids.

`docs/wayfinder/the-drifting-citation.md` §8, `docs/agents/testing-instruments.md`'s *Cite the
position and quote the thing*.

**One hundred and fifty-first: when a ticket's own discriminator sorts the whole population into
one bin it has not been refuted, it has been asked at the wrong unit -- and the unit one layer
down held a defect class nothing in the tree could see.**
[#195](https://github.com/aseeber/PyFiji/issues/195). The hundred-and-thirteenth caution said an
absence that never becomes a refusal is invisible to every ratchet, and asked how many rows take
an arm in silence. The discriminator it proposed -- *does the same method both name the call and
return normally* -- derives, and the answer is **146 sites of 146 run, 0 refuse**. The marker is
never written on a refusal, because a refusal already has its own artefact. A predicate that
partitions a population into itself and the empty set is a fact about the unit, not about the
population, and `tools/silent_arms.py` keeps it derived and pinned at zero anyway: a measurement
that discriminates nothing today is the one thing that speaks up when it changes.

**The unit that discriminates is the polarity `claim_audit` cannot read.** That tool asks *you
said you wait on X, and X is built*; the mirror -- *you said X is absent, and this module calls
X* -- had never been asked, for the reason the hundred-and-thirty-first caution already recorded
about a different verb: *"shows"* is not a verb it reads, and neither is the absence idiom.
Sixteen raw candidates over `src/pyfiji`, and **one live defect**:
`maximum_finder.py`'s `show_dialog` called `ip.resetBinaryThreshold()` a named absence while the
first line of its own body called it, under the citation of the very line it said was missing.
#167 built it; the sentence outlived it by a ticket. Fifteen were not defects and each is
derivation rather than exemption -- the marker's subject is its **bullet item** and not a window
of lines; a list item's subject is its **bolded lead** and not everything the reason mentions;
and Java overloads by arity and by type where Python does not. Two residual readings are pinned
by name with the argument that settles them.

Four things generalise.

* **A sweep will report the correction as the defect it corrects, unless it knows the strike.**
  This one fired on `maximum_finder.py:565` correctly, the fix struck the old sentence and named
  the ticket in this tree's own correction idiom, **and the tool then fired on its own fix.**
  The gate was found by applying the repair and re-running, not by designing for it. Before
  pinning a prose sweep's findings at zero, fix one and run it again: a green that depends on
  nobody having corrected anything yet expires on the first repair. A strike carrying no ticket
  number stays a live claim on purpose -- that is a deletion, and a deletion loses the reading.
* **Derive the residue your bound excludes, and pin what a pin at zero rests on.** The `arity`
  gate rejects nothing over this tree because an earlier gate reaches its only candidate first;
  rather than delete it, `ARITY_NEAR_MISS` names that candidate and a test asserts it is still
  produced *and still taken by the earlier gate*, so the day the earlier one stops matching the
  pin moves. #226's vacuous-pin rule, answered at its cheapest.
* **Ask whether any two of your derived units came back identical -- no clause will.** Four
  sites in `ij1/__init__.py` share one item text, because that file's index is column-aligned and
  a paragraph walk folds the whole table. **A boundary that cannot separate two claims has not
  lost either of them**, so every count stays right and nothing goes red; what is lost is which
  call each site is about. Pinned in `COLLIDING_ITEMS` with the direction of the error stated --
  a too-wide unit makes the gates more permissive, so a real defect there is still printed.
* **The row question keeps its upper bound in the open.** 47 rows sit on a module that names an
  absence and **31 are declared in neither `MECHANISM_GAPS` nor `OPEN_SAMPLES_GAPS`**. Whether
  the absent call is on any given row's path is `mechanism_reach`'s question, so the figure is
  printed as a bound on every run rather than quietly used as a count -- #150's rule that a
  per-class name scan is an upper bound, one layer out. The interesting event is it **falling**.

`docs/wayfinder/the-message-box.md` §9 -- *"the sentence §6 made false stayed on the page for a
ticket"* -- and `docs/agents/testing-instruments.md`'s *When the ticket's own discriminator
sorts everything into one bin*.

**One hundred and fifty-second: an instrument that records what it is about to break can be
cleared offline, and the argument that clears it is a property of the instrument rather than of
what it met.**
[#210](https://github.com/aseeber/PyFiji/issues/210). #177 measured a sweep thread parking in
`Window.doDispose` and costing the reference the last 84 rows of every launch, and left a sentence
saying the four sibling sweeps could not have hit it because *"every dialog those four recorded
has an OK button, which takes the click branch"*. **Both halves were false.** Three of the four
recorded no dialog at all -- 114 rows over ten committed tables -- so the claim quantified over an
empty set, which is the hundred-and-sixteenth caution's shape one layer up: an absence had
licensed somebody to stop looking. And the fourth's eight sightings all went down the *no-button*
branch, because ij1's OK button is `"  OK  "` and `menu_census.js` compared it untrimmed. It is a
`MessageDialog`; OK is its only answer; `findButton` returned null eight times of eight.

**What clears the four is one line of every one of them: `dialogs.add(desc)` runs before the
dismissal.** A sweep that parks therefore leaves its fingerprint in the very cell it parks on, so a
table with no sighting is a table whose sweep entered neither branch, and a sighting with a later
sighting after it is a dismissal the record witnesses. That is derivable from committed evidence on
a machine with no Fiji on it, and the sentence it replaces was not derivable from anything.
`settle_and_sweep.findings()`' `record-first` clause asserts the order over all five sources,
because every other clause in that section is of the form *the table would have said so*. **Ask of
any instrument you are about to trust an absence from: does it write down what it is about to
destroy, and in which order?**

Three things generalise.

* **Put the count beside the absence, and say which zero it is.** 0 rows follow any table's last
  sighting -- against 84 for the reference -- but ten of the fourteen tables reach that zero by
  having no sighting at all and four by having it in their last row. Two readings, one number;
  `SIBLING_SIGHTED_TABLES` is pinned precisely so `at-risk` cannot be read as the wrong one.
* **Nothing had ever compared the five copies of the copied recipe.** `docs/agents/measuring.md`'s
  modal-dialog recipe is the shared thing and each script carries a citation to it -- that ruling
  stands, five Nashorn scripts have no import mechanism -- but copying by hand five times had
  produced **four spellings of `findButton`**, the one predicate that decides which branch a dialog
  takes. A recipe that is copied deliberately owes an oracle over its copies, and
  `button_matchers()` is it. This is [#226](https://github.com/aseeber/PyFiji/issues/226)'s rule
  that a reused derivation owes a check against the population it is pointed at, arriving from the
  other end: there the reuse was unchecked against a new population, here the copies were
  unchecked against each other.
* **A dropped measurement is not an understated one.** The ticket asked whether
  `recorded-defaults.tsv` is understated because `recordPass` reads its sighting with no settle.
  It is not: `out.dlg` is assigned once and read nowhere, and `RD_HEADER` has no column for it. The
  sighting was never under-sampled evidence, it was never written down -- and the difference
  matters, because the first owes a re-drive on a desktop and the second owes a column.

`docs/wayfinder/the-settle-and-the-sweep.md` §6 and `docs/agents/measuring.md`'s modal-dialog
recipe, which now carries the trim and the record-first order.

**One hundred and fifty-third: a stand-in that stops one statement short of the application makes
tests assert the absence of a feature that shipped.**
[#236](https://github.com/aseeber/PyFiji/issues/236).
[#197](https://github.com/aseeber/PyFiji/issues/197) found the expected half of this — 62 of three
submenus' 125 row comparisons were the reference against itself, because `tests/fiji_rows.install`
replayed the rows out of the very TSVs the tests then compared against, and a perturbation of one
row in each of the three tails was **green** at that commit and is red at this one. Removing the
replay found the other half, and it is the one nobody was looking for: **eight tests in four
modules were asserting, over fourteen rows, that PyFiji does something it has not done since
[#71](https://github.com/aseeber/PyFiji/issues/71).**

The replay appended a label and copied the measurement's `entry` cell where there was one. It did
not call `executer.register_menu_rows()`, which is the statement `MainWindow._build_menus` runs
immediately after `fiji_bridge.install`. So the five `.ijm` rows of `File ▸ Open Samples` read as
*silent*, and a test called `..._registered_against_nothing` asserted `label not in
executer.COMMANDS` for each of them. They have answered with `NeedsMechanism` naming the
interpreter — *"PyFiji has no macro interpreter for File/Open_Samples/Spirals_.ijm yet"* — for a
month. The same shape twice more: `File ▸ Import`'s three named jar rows and `Image ▸ Stacks`' six
were asserted absent from the command table, and every one of them answers with `NotIj1` naming the
class **and the jar**, because their `plugins.config` line is in the install and not in the
measurement.

* **The direction is what makes it worse than the vacuity.** A comparison whose two sides come from
  one file (the hundred-and-fourteenth) is worth nothing and claims nothing. A stand-in that is
  *short* of the product makes a test claim something false, and the docstring then writes the
  falsehood down as a reason: *"nothing names their class"* was true of the replay and false of
  Fiji, and *"no props value names their classes"* — which is true — sat one clause away from it.
* **Ask what the stand-in does not do, not what it does.** `install`'s prose was careful about
  every row it appended and silent about the calls it did not make. The way to see it is to name
  the real caller's statements in order and tick them off: `MainWindow._build_menus` runs **nine**
  after `menus.menu_bar()` returns — the class-path sweep, the popup, the startup macro set, the
  toolbar's tools, the bridge, `runAfterRefreshMenus`, the search bar, `plugins.install` and the
  registration — and the replay stood in for a piece of one of them.
* **A green suite is not evidence the stand-in is faithful; it is evidence nothing compares them.**
  Eight tests held the wrong claim for a month with the suite green, and what surfaced them was
  deleting the stand-in — not reading it.

`tests/fiji_rows.py`, `tests/test_open_samples.py`, `tests/test_zproject.py`,
`tests/test_folder_opener.py`, `tests/test_cache_samples.py`, ADR 0018's refusal classes.

**One hundred and fifty-fourth: before pricing a divergence from the original, count how often the
original does the thing you are diverging to.**
[#211](https://github.com/aseeber/PyFiji/issues/211).
The ticket asked whether PyFiji's system clipboard should be **eager**, like Qt's, or **lazy and
faithful**, like `ij.plugin.Clipboard`'s — which renders from a live `ImagePlus` at read time and
so hands back nothing once that image has closed. It framed the two as *what a user would call
correct* against *what ij1 does*, which prices the answer as fidelity spent on a preference and is
the framing every one of these questions arrives in.

**Measured, the framing is false about ij1.** ij1 publishes to the system clipboard from **nine**
call sites and **seven of them are eager** — they hand `setContents` a `StringSelection`, which
holds its `String` by value. The two that are lazy are both this one class's, and they are the two
overloads of one method — `copyToSystem(ImagePlus)` at `Clipboard.java:42-49` and `copyToSystem()`
at `:102-110`, each handing `setContents` the plugin. And ij1 has **469** classes of which
**exactly one** implements
`java.awt.datatransfer.Transferable`, and it is the same one. So the eager option is not a
divergence from ij1's clipboard behaviour at all; it is a divergence from a single class's way of
not materialising a `BufferedImage`, which the rest of the same program does not take.

* **The count is available and nobody had taken it.** Both halves came off things already in the
  tree: a grep of the pinned source for `setContents`, and `docs/wayfinder/ij1-1.54p-classes.tsv`'s
  `interfaces` column, which has been committed since #150. Neither needed a launch, and the second
  survives a checkout with no ij1 sources at all.
* **A behaviour observed at one site is a sample of the original, not a statement of its style.**
  The ticket read `Clipboard.java:157-173` correctly and generalised it to *ij1's clipboard is
  lazy*. One site out of nine is what that reading was made of.
* **It cuts the other way just as often, and that is why the count is the move rather than the
  conclusion.** Had the split come back seven lazy and two eager, the same measurement would have
  argued *for* option (b) — which is what makes it evidence rather than a rhetorical device. What
  it must not be is skipped because the single site was read accurately.
* **The ticket's second premise was false for a reason the first one hid.** It assumed eagerness
  makes ij1's *"Unable to convert image on system clipboard"* branch unreachable, and so owed a
  named refusal. It does not: a `QMimeData` that offers `application/x-qt-image` and carries bytes
  that do not decode answers `hasImage()` **true** and hands back no image, which is
  `Clipboard.java:117-124`'s exact shape and is a state any application can leave. What eagerness
  closes is one *route* to the branch — the row's own program flushing the image its clipboard
  still pointed at — so the branch is transcribed and no refusal is owed.

`tools/clipboard_fidelity.py`, `docs/wayfinder/clipboard-fidelity.tsv`, ADR 0014's clipboard
addendum, `tools/unreset_channel.py`'s corrected open question.

**One hundred and fifty-fifth: a measurement nobody re-runs is still checkable, because most of
what a committed row says is arithmetic over the tree rather than the reading it took.**
[#203](https://github.com/aseeber/PyFiji/issues/203).
`docs/wayfinder/session-need.tsv` is what every Fiji-side instrument did when the sweep ran it
*without* the session its header books. Re-taking it is a JVM per instrument behind the `desktop`
lock, so nothing re-ran it — and nothing checked it either. `fiji_locks.unmeasured_sessions()` and
`tests/test_session_need.py` asserted that every session instrument **appears** in the table, never
that its outcome is what a sweep would produce now, which is #170's absence lesson (the 116th) one
layer up: an absence licences you to stop looking and a presence licences you to stop re-measuring.
[#172](https://github.com/aseeber/PyFiji/issues/172) found a row that had drifted under exactly that
gap, on the version at `HEAD` as well as the current one.

**Measured, thirty of the thirty-three rows carry a claim that needs no JVM at all.** The outcome
is decided by source for five of them, seventeen state a count of their own committed tables that
`owned_tables()` re-derives, and eight cite a line of the patched copy that still has to carry the
method or the message the detail quotes. `session_witness.py --fresh` is those eleven clauses, and
the residue is three rows and printed.

* **The row that drifted was one of the five the source decides.** `refused` comes out of
  `safe_to_run(repoint(src))` — no JVM, no session, no install — and it sat committed as `differs`
  for two tickets. The most checkable outcome in the vocabulary was the one nothing checked, which
  is what a presence assertion buys: it is uniform over rows that differ enormously in what they
  would cost to re-derive.
* **Ask of a table you are about to stop re-measuring: which of its cells are a reading, and which
  are arithmetic the reading happened to be carrying?** A `threw` row's line number is not a
  measurement of the JVM, it is a fact about a file in the tree. So is *"none of 5 committed
  matched"*. Splitting the two is what turns an expensive re-measurement into a cheap freshness
  check, and the split is per **cell**, not per table.
* **A freshness check is not a re-measurement, and saying so is load-bearing.** Nothing here says
  a JVM would answer the same way today. It says the committed row is still consistent with the
  tree — which is the claim that had no oracle, and it costs no lock.
* **The same defect was one artefact further out and nobody had looked there either.**
  `docs/wayfinder/session-need.md`'s summary table said 13 `differs` and 7 `threw` against a
  committed 12 and 11, and did not mention `refused` in either of its tables while `refused` was
  row 1 of the file it describes. Its counts are read back out of the markdown now. **A findings
  doc that restates a table is a second copy of it, and a second copy is a thing to join, not to
  proof-read.**
* **Detection is a lower bound on a naming, and the naming here had lost two.** `fiji_locks.DESKTOP`
  is authored on a stated argument — what makes an instrument interactive is what it does with the
  pointer, and no grep sees that. True of the pointer, false of the **lock**, which is a call:
  `session_witness.sweep()` and `launch_forms.measure_held()` each take `Lock("desktop")` in their
  own source and neither was declared, so the census filed the sweep as *running beside anything*
  while §6 of its own findings doc said it held the lock. `undeclared_desktop()` asks only the
  question a grep can decide and found the second one on its first run. **Where an authored list
  has a derivable subset, derive that subset and keep the list.**

`tools/session_witness.py`'s freshness clauses, `tools/fiji_locks.py`'s `undeclared_desktop`,
`docs/wayfinder/session-need.md` §7.

**One hundred and fifty-sixth: a query worth adding is one whose findings you would keep, so price
a new term by what it does to the disagreements the query already publishes -- not by what it
finds.** [#204](https://github.com/aseeber/PyFiji/issues/204).
`tools/outside_jvm.py` reads ij1 for the five APIs through which a JVM reaches the machine, and its
product is not the population but two short lists: the rows the query alone has, and the rows the
authored reading alone has. Every entry is a finding. `Window > Main Window [enter]`'s whole effect
is a raise handed to the native window manager, `toFront` is a named API, and #172 left a sixth
door as a buildable open question.

**Built as a scan and joined to the reference before deciding, it admits 41 rows to buy one.** Ten
of the 41 have a cell empty on both arms, and nine of the ten are empty for a cause
`empty-cells.tsv` already names -- an unwatched channel, an identity arm, a checkbox that read
false. Give the door the best narrowing ij1's source can defend and the two lists move together:
`READING_ONLY` 2 -> 1 and `QUERY_FOUND` 3 -> 9. The six arrivals are rows whose cells are **full**,
so the query would be saying their work left the JVM while the reference reads it back.

* **A list of findings and a list of known false positives are not the same object, and only one
  of them is worth pinning.** The pin is what makes a third arrival a finding; six entries that
  are exceptions rather than findings turn it into a bag, which is #203's `refused` one artefact
  out. So the cost of a term is paid in the *output* of the query and not in its population.
* **The precision that matters is over the useful set, not over the crossings.** The five doors
  narrow 93 candidates to 14 live and the authored reading independently calls 11 of the 14
  `outside the JVM`. A raise narrows 41 to 7 and the reading calls **one** of the 7 anything at
  all. Both narrowings are authored from source and both are honest; what separates them is that
  a door is a row's whole business and a raise is usually a garnish on work the reference can see.
* **Ask how many spellings the thing you are about to grep for has.** Each of the five doors is one
  named API. A raise is at least four -- `w.toFront()`, ij1's own `WindowManager.toFront(w)`
  wrapper, a bare `toFront()` on `this`, and `requestFocus()` -- and the candidate set moves
  41 -> 49 -> 52 across the three a scan can spell while the useful set stays at one in all three.
  A population that depends on the reader's choice of synonym and a product that does not is a
  reading wearing a regex, which is the exact thing ADR 0014:675 says a query is supposed to
  replace.
* **The instance is `Commands`, and it cuts the other way too.** The narrow spelling admits that
  class for `Commands.java:40`, whose arm is `"ij"` -- an argument **no reference row carries** --
  and misses `Window > Put Behind [tab]`, which raises through `WindowManager.putBehind()`. So one
  spelling both over- and under-counts in the same class.
* **What replaces the door is a second table, not a term.** A z-order reading is real and cheap:
  `GetForegroundWindow` and `EnumWindows`' own order answer `Main Window [enter]`, `Show All`,
  `Cascade` and `Tile` in one launch, and the oracle is already written. Promoting it to a 43rd
  key of `command_effects.js` would tier all 424 rows on the desktop's state and cost #202's three
  launches; kept beside the reference the way #176 kept `samples-cache.tsv`, it costs one and the
  four cells stay as they are.
* **The refusal is the artefact.** Nothing here is a paragraph: `RAISE_SITES`, `RAISE_ARMS` and
  `RAISE_TRADE` are the measurement, fourteen clauses hold it, and the one that matters says the
  door would buy exactly one row. A re-drive that leaves a second `Window` row empty for the same
  cause turns that clause red and the ruling has to be taken again.

`tools/outside_jvm.py --raises`, `docs/wayfinder/the-sixth-door.tsv`, ADR 0014's #204 addendum.

**One hundred and fifty-seventh: a both-directions oracle is not two assertions of one price.
Measure what invoking the direction that *works* costs before promising it.**
[#285](https://github.com/aseeber/PyFiji/issues/285).
A predicate that partitions rows into *refuses* and *runs* looks symmetric, and a ticket asking for
both directions reads as asking for twice one thing. It is not. The refusing side is free: a
refusal raises by construction, so 351 rows were clicked in under a second with nothing to tear
down. The running side is the program -- `File > Open...` reached `ui/open_dialog.run_open`, a
native file dialog, and the process sat there until a `faulthandler` alarm killed it at 120 s. The
two halves differ by however much work the built rows do, which is unbounded and is the whole point
of their being built.

**The asymmetry is a property of what the predicate divides, not of the rows.** Anywhere a
classifier separates *did nothing* from *did something*, the *did nothing* side is cheap to
exercise and the other side is the application. So the honest move is to run the cheap side in
full, name the expensive side as a set rather than as an apology, and say what else reaches it --
here `test_command_registry` clicks the complement of every `BUILT_LABELS`, which covers 61 of the
74 by declaration and leaves 13 single-label modules where the class name is the whole claim. A
residue named and counted is a different artefact from a residue implied by an absent assertion,
and only the first survives the next reader.

**And the measurement is a two-minute probe, which is why there is no excuse.** The blocking was
found by writing the loop, running it once outside pytest with `faulthandler.dump_traceback_later`
armed, and reading the stack it dumped. Reasoning about which of 71 rows might open a window would
have taken longer and been wrong.

`tests/test_menu_marks.py`, ADR 0021 SS3.

**One hundred and fifty-eighth: to grade a printed number, the check has to be handed the number.
A check that re-derives it grades the derivation and leaves the sentence unguarded.**
[#286](https://github.com/aseeber/PyFiji/issues/286).
`--pane pyfiji` printed `runs 76` and `runs 71` twenty lines apart in one invocation, for as long
as `is_built` has had a per-label answer. The obvious repair is to make the two agree by computing
them once, and that repair is right and is *not* a check: once both read `classify_row`, an
assertion that they agree cannot fail, which is #237's complaint about `report_backlog`'s old
partition claim wearing a fix's clothes. The number that was free to be wrong is the one a
`report.note` interpolates, and nothing that re-derives it can see it.

**So the figures leave the printer as data.** `headline()` returns the four numerals as a dict and
`findings()` takes that dict as an argument, so a test hands it a corrupted copy and the
clause fires -- the `fiji_locks` shape `docs/agents/testing-instruments.md` prescribes, arriving
from the direction that makes it unavoidable rather than tidy. Planted with this ticket's own
defect (`runs` put back to a count of built labels) the clause fires and nothing else does.

**The clause that looked strongest was a theorem, and only a mutation pass said so.** A sixth
clause asserted the unit claim the whole ticket is about -- the built labels, projected onto the
paths that carry them, *are* the running rows. `classify_row` returns `runs` exactly when the row's
command finds a built entry and no earlier branch fired, so the two sets are equal by construction:
`build/mutate286.py` killed six clauses with a test each and this one survived every plant. **A
projection between two units both derived from one function is arithmetic, not a reading.** What
was left worth guarding is the authored tuple underneath it -- `PRE_TABLE`, the buckets decided
before the table -- and that is read off `classify_row`'s own source rather than trusted.

**And the numeral that was wrong for the pane's whole life is not the instructive one.** `registers`
printed `len(commands)`, 425, in a sentence about rows; the rows the drawn registrations sit on are
*also* 425, so it printed the right numeral for the wrong reason and no reading could have caught
it. #286's own body predicted 417 there -- a third unit again, the registered labels that are
drawn. Where two units coincide, the wrong one is invisible until the populations differ, so say
which unit each figure is in rather than trusting the arithmetic to keep agreeing.

`tools/command_survey.py`'s `headline`/`findings`, `tests/test_menus.py`.
