# `SimpleCommands`: one class, 24 rows, and four that could run — #147

**[SimpleCommands as one owned module: 24 rows, 12 submenus, both tiers](https://github.com/aseeber/PyFiji/issues/147)**,
the largest ticket in [#142](https://github.com/aseeber/PyFiji/issues/142)'s 106-ticket queue and
the worst tangle in the backlog: 24 unbuilt rows across twelve submenu paths and both evidence
tiers, tying 14 backlog groups together and generating **91 of the 147 shared-class group pairs**
in the whole graph.

Read `src/pyfiji/ij1/simple_commands.py` and `tests/test_simple_commands.py`; this is the part
that does not belong in either.

> **COUNTS SUPERSEDED, 2026-10-02.** Four of this page's figures have moved since #147 and the
> page is left as that ticket's record. **Live:** twelve rows run and twelve refuse.
> [#500](https://github.com/aseeber/PyFiji/issues/500) took the three `IJ.getDirectory` arms
> and [#509](https://github.com/aseeber/PyFiji/issues/509) took `About This Submenu...` —
> whose line in §3's table, *"`IJ.showMessage` — a modal message box"*, named a class where
> the code calls a method with an `ij==null` arm (`IJ.java:816-817`). The unlabelled `missing`
> arm went with it. **§4's reading is untouched and is the page's real finding**: a class
> ticket's cost is the number of distinct subsystems its arms touch, and that figure is now
> seven rather than eight. Read every count off
> `tests/test_simple_commands.py`, never off this page; `the-headless-message-box.md` is #509.
>
> **STILL SUPERSEDED, 2026-10-26.** Live: 21 rows run and 3 refuse
> ([#615](https://github.com/aseeber/PyFiji/issues/615), `the-macro-tool-slots.md`), and
> §3's `magic` line is gone — `the toolbar's macro-tool slots` left `MECHANISM_NAMES`
> entirely, which is the only line of that table whose mechanism gated **no other label in
> the whole inventory**. On the same landing this class stopped being a maximal-span class
> in the backlog: three groups against `ij.plugin.Selection`'s four, where #147 measured
> fourteen. The subsystem count §4 is about is now **six**.

## 1. The answer, and the size of it

**Four rows run. Twenty refuse by naming a mechanism. The class stays in the backlog.**

| | before | after |
| --- | --- | --- |
| rows that run (`--pane pyfiji`) | 55 | **59** |
| `NotBuilt` | 358 | 334 |
| `NeedsMechanism` | **1** | **21** |
| the backlog | 370 | 366 |
| total shared-class group pairs | 147 | **123** |
| pairs `SimpleCommands` generates | **91** | **66** |
| groups it spans | 14 | 12 |

The four are `Image ▸ Rename...` (and the ROI popup's row), `Image ▸ Stacks ▸ Tools  ▸ Set
Label...`, `Image ▸ Stacks ▸ Tools  ▸ Remove Slice Labels`, and `Plugins ▸ Utilities ▸ Reset...`.

## 2. Two of this ticket's six acceptance criteria could not be met, and not because of a choice made here

The ticket asked that `--pane tickets --check` still exit 0 **and the ticket's own line disappear
from the queue**, and that `--pane backlog` show the 91 group pairs gone. Neither is achievable,
and the reason is structural rather than a judgement:

> **A refused row stays in the backlog.** `command_survey.is_built` returns `False` for every one
> of ADR 0018's three refusal classes, so a row lifted from `NotBuilt` to `NeedsMechanism` has
> changed *bucket* inside `BACKLOG`, not left it. `--pane tickets`' line for a class is its
> backlog rows, and the pairs are edges between groups holding a backlog row.

So the line would only disappear if all 24 rows **ran**, which needs eight mechanisms — and the
same ticket says, correctly, *"Mechanisms are refused, never built."* The two criteria are
therefore in contradiction with the ticket's own scope, and the honest reading is that they
conflated two different things:

* **owned** — no row answers `NotBuilt` with this class's name; the module is the single place
  every one of the 24 is accounted for. **Delivered, for all 24.**
* **out of the backlog** — the row does its job. **Delivered for four.**

And the survey is right to keep the twenty. Map #140's Destination is *"each row either works, or
refuses with a named, cited ruling that says why no faithful form exists"* — and
`NeedsMechanism` says *not built yet*, which is not that ruling. A `NeedsMechanism` row is
honest, useful, and still owed.

The generalisation is worth stating because the next 78 class tickets will hit it: **on a class
whose arms reach out of the class, "one owned module" and "one fewer ticket in the queue" are
different deliverables, and the ticket template should ask for the first.**

## 3. What decides whether a row runs is not the arm — it is what the arm reaches for

Every arm in this file is short. The longest is 44 lines and most are under ten; the whole class
is 276 lines for 24 rows. Line count predicts nothing here:

| rows | reaches | arms |
| --: | --- | --- |
| 4 | nothing PyFiji lacks | `rename`, `set`, `remove`, `reset` |
| 7 | `Desktop.open` on a directory | `showdir*` |
| 4 | `IJ.runMacroFile` — the macro language | `display`, `invert`, `search`, `measure` |
| 4 | a live `ResultsTable` and its window | `import`, `table`, `itor`, `rtoi` |
| 2 | a non-image top-level window | `fonts`, `interactive` |
| 1 | `IJ.showMessage` — a modal message box | `about` |
| 1 | `ij.plugin.ControlPanel`'s tree window | `opencp` |
| 1 | the toolbar's macro-tool slots | `magic` |

**`SimpleCommands` is not a command, it is a lobby.** Its javadoc claims three commands; it is a
dispatch table whose twenty arms belong to eight different subsystems, four of which PyFiji has
and four of which it does not. The four rows that run are exactly the four whose whole behaviour
stays inside an `ImagePlus`.

That is the finding a ticket author most needs from this session, because it inverts the obvious
sizing heuristic. **A class ticket's cost is not its line count and not its row count — it is the
number of distinct subsystems its arms touch**, which is invisible from the menu, invisible from
the backlog table, and readable in about ten minutes from the `else if` chain.

## 4. Paying the biggest mechanism leaves thirteen of twenty rows where they are

The twenty gaps carry **fourteen distinct sentences** across **eight** mechanisms.
[#158](https://github.com/aseeber/PyFiji/issues/158) — the detached-process launcher — is the
largest single one at seven rows. Paying it leaves **thirteen** of the twenty exactly as they are.

> **#158 landed and the sentence above is true and misleading at once**, which is worth keeping
> because the reason is general. Thirteen did stay. Only **four** of the other seven left: three
> were behind the launcher *and* an `IJ.getDirectory` arm, and a table keyed by label counts a row
> once, so they changed queue instead. A mechanism's rows-gated figure is an **upper bound** on
> what paying it frees — and it is the metric #150 ranked all 38 by.
> `docs/wayfinder/two-doors.md` §4.

This is ADR 0014's own prediction, measurable for the first time on a class this size:
*"the queue behind a mechanism does not empty, it re-forms behind the next one."* Its #106
addendum measured `PlugInFilterRunner` unblocking 105 rows and producing **one** working row. The
same shape, on one class: 20 rows, one mechanism paid, 13 still waiting. It is the argument for
[#150](https://github.com/aseeber/PyFiji/issues/150)'s framing — a mechanism is worth ranking by
the rows it *finishes*, not by the rows it touches.

## 5. Five reasons an empty cell is empty, all five in this one class

Three of the four working rows recorded **no observable at all** on either specimen. They are
three of the 65 rows [#148](https://github.com/aseeber/PyFiji/issues/148) is about, and this class
turns out to hold five distinct causes — which is the fact a single per-ticket rule would flatten.

1. **`Rename...` — the identity arm, accepted.** The title field defaults to `imp.getTitle()`
   (`:109`), so accepting it writes the title onto itself. `img.title` **is** one of the keys
   the instrument watches, so the empty cell is a real negative.
2. **`Set Label...` — the identity arm, declined.** `:150`'s `!label2.equals(label)` fails, so
   *none* of the three writes happens. Not the dialog being cancelled: the dialog was accepted
   and the value was unchanged. Same empty cell, different arm.
3. **`Reset...` — the identity arm, in a different shape.** `choices[0]` is `Locked Image`, and
   `unlock()` on an image that was not locked is `showStatus` and nothing else. The status bar is
   not a watched key.
4. **`Fonts...` — a sampling race.** `showFonts` starts a `Thread` and returns (`:65-68`), so the
   reference sampled before the new thread registered a window. The instrument *can* see
   non-image windows — `Table...` and `Interactive Interpreter...` both record one appearing in
   `wins` — so this is the race, not blindness. **An instrument gap.**
5. ~~**`Search...` — work inside an unwatched subsystem.** 1755 ms and 1885 ms, by far the
   slowest of the 24, and nothing any watched key can see. **A second instrument gap, with a
   different cause from the fourth.**~~ — **false in both halves, and
   [#604](https://github.com/aseeber/PyFiji/issues/604) found it by building the row.**
   The figures are the only ones on this page that do not match
   `command-effects.tsv:392`, which records **2087 and 3273**. And the diagnosis is a
   guess dressed as a finding: `macros/Search.txt:33` is `Dialog.show()`, and under the
   macro options `tools/command_effects.js:2334` sets for **every** row
   (`column-growth-rows.md` §0) it shows nothing, runs on, and exits four lines later at
   `:38-39` with *Search string is empty* — because `addStringField("_", …)` saves an
   empty label and `Macro.java:121-124` refuses to match the `=` inside `path=`. **Not an
   instrument gap**: the cell is exact and this port reproduces it on that arm and on the
   cancel arm both.

   What is still unexplained is the **time**. `:39` does not account for two to three
   seconds; a dismissed modal dialog would, and #502's ruling says there was no dialog.
   Left open rather than resolved, because resolving it needs the reference re-driven —
   and recorded here because the sentence above shows what happens when a timing is
   explained rather than measured. See `macro-language.md` §28.

   Which leaves reason 4 as the only instrument gap of the five, and makes the sentence
   below — *reasons 4 and 5 are the fifteenth caution exactly* — half true.

Reasons 1–3 are #144's fork arriving from the other direction: an invariant cell is one arm of
two, and here the arm it proves is the *identity*. Reasons 4 and 5 are the fifteenth caution
exactly — absence of evidence, not evidence of inertness.

**What this suggests for #148, offered as evidence and not as a ruling:** the triage line has to
distinguish *identity arm* from *instrument gap*, because the discharge is different. An identity
arm needs the **other** arm asserted (against the source, since no cell exists for it), which is
cheap and is what this ticket did. An instrument gap needs the instrument, which is #156's
territory. A rule that asked for "a named second instrument" per row would over-charge the first
three and under-specify the last two.

## 6. Two things that only measuring found

**A built `IJ.getDirectory` arm is not the same as a folder that exists.** `showDirectory`
lowercases the *stripped* argument (`:221`), so `showdirImageJ` asks for `"imagej"` — an arm #46
built — and `showdirHome` asks for `"home"`, one of the ten `ij.get_directory` refuses. Four of
the seven land on built arms, and those four give **three** different outcomes in PyFiji's own
tree:

| arm | `ij.get_directory` | outcome |
| --- | --- | --- |
| `imagej` | `F:/PyFiji/` | exists → reaches the launcher |
| `luts` | `F:/PyFiji/luts/` | no such folder → stops at `:233-236` |
| `macros` | **`None`** | no such name → stops at `:229-231` |
| `plugins` | **`None`** | no such name → stops at `:229-231` |

So exactly **one** of the seven rows gets as far as the mechanism today, and which one depends on
the installation in front of it. `showDirectory` has *two* `IJ.error("Folder not found: ")` lines
four apart, which a reader merges and a caller cannot. That is why all seven name the launcher
rather than trying to be per-row clever about a folder: a refusal that named the folder would be
a statement about this machine.

**`Open as Panel` looks half-built for free and the two visible lines are wrong.** `:189-190` are
two `Prefs.set` calls and `prefs.set` is built, so two of the arm's three lines are one call each.
The reference is what says no: the cell records `Control_Panel.@Main` ending at `51 22 136 426` —
width **136** — where the method writes `"51 22 92 426"`. The Control Panel window opened, resized
itself and wrote the pref back. Reproducing the *cell* means reproducing the window, and writing
the two literals would leave a value Fiji never leaves behind.

That is `CONTEXT.md`'s caution about a line credited with a mechanism it does not implement,
arriving as a **measurement** rather than as a review comment — which is the version that
settles it. Asserted in `test_open_as_panel_is_the_trap_the_reference_caught`, off both the Java
and the cell.

## 7. `arg` means two different things inside one class

`showDirectory`'s parameter is also called `arg`, and it holds the **stripped** `showdir` suffix.
So `arg.equals("image")` appears three times in this file with two meanings: once in `run`'s
dispatch chain for no row at all, and twice inside `showDirectory` (`:224`, `:238`) for
`File ▸ Show Folder ▸ Image`.

The first draft of `test_the_dispatch_answers_every_argument_ij1s_own_chain_does` searched the
whole file and found **twenty** equality arms where `run` has nineteen. The test now slices `run`'s
body and asserts `"image" not in equals`, so the confusion is pinned rather than avoided.

This is [#157](https://github.com/aseeber/PyFiji/issues/157) from the other side.
`tools/macro_fork.py`'s dispatch gate hardcoded the parameter's *name* as `arg`, and
`ij/plugin/Commands.java` calls its `cmd` — so that class read as having no argument gate. Here
the name is right and the *meaning* is not. Two failure modes of the same assumption, in two
classes, found two tickets apart.

**#157 closed its half**, and the fix needed a rule this section's confusion predicts: the name is
read off the signature *and* off the `String` field the parameter is stored in, because
`ij.plugin.filter.ImageMath` dispatches on the field from a different method entirely. The
`showDirectory` case here stays open on purpose — a parameter that is named right and holds a
*stripped* suffix is not something a signature can see.

## 8. Also in this ticket

* **`ImagePlus.set_slice_label(label, n)`** — the setter beside `slice_label`, transcribing
  `ImageStack.java:253-256`'s **silent** bounds guard (the getter four lines away raises; the
  setter does not). Its finding: **a written `None` is stored, and that is not the same as no
  label store.** `slice_labels is None` sends `slice_label` to `derived_slice_label`, so clearing
  the attribute instead of writing `None` into it would let a one-slice image's `Info` re-derive
  the label `Remove Slice Labels` just removed.
* **`claim_audit`'s deferral ceiling, 51 → 52.** Its own advice — *"name the ticket in the
  sentence"* — cannot lower the `#N's question` category, because the regex requires a `#\d` and
  so every candidate has already named one. The bound moved with the reason recorded beside it,
  which is the first time that census has been exercised.
* **A ten-mutant hand pass, 10/10 killed**, over `:150`, `:151-152`, `:166`, `:87`, `:93`, `:76`,
  `:221`, `:55`, the bounds guard and the written-`None` rule.

## 9. Verification

```
python tools/command_survey.py --pane tickets --check
python -m pytest tests/test_simple_commands.py
```

41 tests (39 when #147 landed; #289 added four and retired none). The whole-cell comparison for
`Remove Slice Labels` runs on both specimens and matches the committed digests exactly; the
digests are also **derived** (`dstr("|null" * 17)` and `* 16`) so a coincidence cannot pass. The
three empty cells are asserted as a difference of two 28-key readings, with the pre-reading
asserted non-empty first — without that the comparison would be `"" == ""` and would have
watched nothing.

## 10. #289 came to check the sixteen, found them discharged, and found four false claims past four different blind spots

**[#289](https://github.com/aseeber/PyFiji/issues/289)** is the generated row ticket over the
sixteen labels this class still refuses. Its destination oracle was **green before the iteration
touched it** — all sixteen refuse by a mechanism `command_survey --check` recognises, which
`.claude/ralph/destination_check.py`'s `DISCHARGED_IN_PLACE` counts as discharged. It is the
**only** open row ticket for which that is true: graded against the oracle, 1 of 29, with the
other 28 holding `NotBuilt` or `an unbuilt arm` rows. #289 predates
[#309](https://github.com/aseeber/PyFiji/issues/309), which taught the emitter to stop raising a
ticket that would pass on arrival; it is that fix's single grandfathered survivor.

**Three iterations in a row read it that way and skipped it**, writing *"#289 IS STILL OPEN AND
STILL A NO-OP CLOSE"* into the loop's own progress log once each. The reading was right about
the rows and wrong about the ticket: **a green destination oracle is a statement about sixteen
labels, not about the eight hundred lines of prose behind them, and no ratchet reads that prose
for truth.** The third of those notes is #327's, and it adds *"one more reason to be closed
rather than worked: two of its sentences were rewritten here"* — #327 being also the ticket that
**created** one of the stale claims, by rewriting the two `NOT_TRANSCRIBED` sentences and
leaving the docstring thirty lines under one of them still saying *"PyFiji has no system Results
table"*.

So the ticket's work was not the rows. It was reading the class to check the claim — and the
reading found **four false sentences**.

| | the claim | why it was false |
| --- | --- | --- |
| 1 | `IJ_URL2 = "https://imagej.net/ij"`, citing `IJ.java:29` | `IJ.java:48` is the constant and it is `http://`; `:29` is a **blank line**; and its stated reason — *"`ij.py` has no other use for it yet"* — was false when written, because `ij.py:75` defines `URL2` and two modules import it |
| 2 | `NOT_TRANSCRIBED["install"]`: *"PyFiji has no `ij.plugin.BrowserLauncher`"* | `browser_launcher.py:153` transcribes the class in full and four `Help` rows run through it |
| 3 | *"`isMacintosh` and `isLinux` are not transcribed — `ij.py` has `is_windows` alone"* | all three exist (`ij.py:737`, `:755`, `:776`), and `is_linux`'s own docstring names `SimpleCommands.showDirectory` as its reader — an arm two hundred lines below the comment, **in this file** |
| 4 | *"a method rather than an inline `raise` at each of the **eleven** sites"* | there were **fifteen** on the commit that wrote it (`beded33`) — never true, not drift |

Two of them were **known and handed over**. `gel_analyzer.py:447-453` had found the scheme and
the citation of (1) and deferred them in as many words — *"the pair belongs to whichever ticket
sweeps it"* — and the ticket that swept it was a row ticket over sixteen labels, which is exactly
what that deferral was for. And (4) is quoted verbatim in
`docs/wayfinder/the-claim-and-the-row.md` §2 as a specimen of a number whose **noun** is wrong
(*"call sites, not entries"*); the noun was right and the number was not, which is the case that
measurement did not consider.

### `install` runs now, and `IJ.runPlugIn` was never the gap

`installation` is `:119-128`: a three-arm platform chain and
`IJ.runPlugIn("ij.plugin.BrowserLauncher", url)`. Every part of it is here.
`lut_applier.py:157-162` is the precedent for the last line — *"ij1 resolves the class by name
through the command table's reflection; PyFiji resolves it by import"* — so sharpening the
refusal to name `IJ.runPlugIn` would have replaced one false sentence with another. The arm is
two lines and a chain, and **no row moves**, because `install` is not in Fiji's command table.

**On a Mac it still refuses and the sentence is not this class's.** `open_url` raises
`browser_launcher.MAC_ARM_GAP` at `BrowserLauncher.java:89-90` and `BrowserLauncher.run` catches
`OSError` only. That is `MECHANISM_GAPS`' #95 narrowing arriving *by deletion*: the refusal a Mac
user reads moved to the class whose arm cannot run.

### Four defects, four different blind spots, and every one of them was already written down

The tempting summary — *the rowless arms are the hole* — is wrong, and the four are worth
reading as a set because each went past a **different** documented gap. This repository had
named all four and left them open on purpose; what it had not had was a specimen of each in one
file.

| | why no ratchet saw it | where that gap is recorded |
| --- | --- | --- |
| 1 | *"`ij.py` has no other use for it yet"* is a claim in a verb `claim_audit` does not gate | `the-claim-and-the-row.md` §8: *"the gate covers the two verbs that name a wait and not the many that imply one"* |
| 2 | rowless, so outside **every** oracle over a refusal sentence | §8's *"the gate is per row"* — and the **first real defect that shape has produced** |
| 3 | `silent_arms` is built for this defect and the site did not wear its convention | `silent_arms`' one gated clause, verbatim |
| 4 | a count in a shape `prose_pins` does not read, whose looser form §2 measured and refused | `the-claim-and-the-row.md` §2, three widths, 0 real |

**(2) is the row-keyed one.** Every instrument over a refusal sentence asks the question of a
label: `command_survey.live_refusals()` reads `executer.MECHANISM_GAPS`, which
`register_menu_rows` fills from each module's `MENU_GAPS`, and `report_mechanism_queue` then
grades the sentence against `MECHANISM_NAMES` — a **name table**, so a stale sentence still
matches its pattern and the pane stays green. `claim_audit.owed_by_a_prose_ruling()` iterates
the same two tables (`claim_audit.py:691`). And `claim_audit.audit` exempts any claim about a
row a live gap table carries (`:965-966`), which is how the `results_to_image` docstring — false
since #327 — survived as well. §8 predicted it exactly: *"the gate is per row, so a claim about
a mechanism with no row is invisible … the population that could hide a defect there is not
bounded by anything here"*, and #171 bounded only the row-keyed half, at 28 tokens and 2
credited.

**(3) is the sharpest, because the tool was built for it.** `tools/silent_arms.py`'s single
gated clause is *"a site names an ij1 call as absent, and the same module CALLS that call,
live"* — a word-for-word description of a comment saying `ij.py` has no `is_linux` two hundred
lines above `show_directory`, which calls it. It missed on two counts, both mechanical: the site
carried neither marker (`NOT TRANSCRIBED`, `named absence`), and it spelled the absent calls
`` `isMacintosh` `` and `` `isLinux` `` where `NAMED_CALL` requires the argument list its
`arity` gate needs. **A convention-driven sweep cannot see a site that does not wear the
convention**, and that is a property of every marker-based instrument here, not a defect in
this one.

**#289 bounded the other half of (2)**, and the derivation is a reading rather than a tool:
taking every module-level string in `pyfiji.*` that carries a `Class.java:NN` citation and
subtracting the row-keyed tables gives **18 sentences over 7 modules**
(`browser_launcher`, `gel_analyzer`, `ij`, `new_plugin`, `options`, `rank_filters`,
`simple_commands`), naming **10 identifiers `claim_audit.transcribes` credits**. Nine are
legitimate — a class named as a *condition* (`ByteProcessor`, `ColorProcessor`), as a *reader*
(`DICOM`), or as *where a field lives* (`ImageProcessor`) — and one was a defect: `install`'s.

That corpus rule is derived but not complete: `ij._UNBUILT_ARMS` has ten sentences and only one
carries a `.java:` citation, so it enters with one member. Widening `owed_by_a_prose_ruling`'s
corpus is a **decision** [#171](https://github.com/aseeber/PyFiji/issues/171) spent a whole
ticket refusing designs for, and it is not a row ticket's to take. What #289 leaves is the
number and the function: `claim_audit.names_pyfiji_transcribes(sentence)` is the per-sentence
reading lifted out of `owed_by_a_prose_ruling` with no behaviour change, so the next ticket
widens a corpus rather than reimplementing `PROSE_IDENT`, `_split_target` and `transcribes` —
three parts whose agreement *is* the measurement.

`tests/test_simple_commands.py::test_no_sentence_this_module_raises_names_something_pyfiji_transcribes`
takes that reading over this module's tables **whole**, `missing` included, and pins the two
credited names in both directions with a line on each. It is the derived form of the
hand-written `assert not ca.transcribes(...)` that
[#306](https://github.com/aseeber/PyFiji/issues/306) and #327 added for one mechanism apiece —
the only two of that shape in the tree — and it is derived because a hand-written pair cannot
notice a fifteenth sentence being added.

## 11. #649 empties the table, and the last row left without a line of ij1 being written for it

`Help ▸ Examples ▸ Open as Panel` runs. `simple_commands.MENU_GAPS` is **empty** — the hub
[#147](https://github.com/aseeber/PyFiji/issues/147) raised twenty refusals on has none —
and `tests/test_simple_commands.py`'s pin moves `(23, 1)` to `(24, 0)`.

### What was in the way

Nothing, in the sense every other section of this document uses the word.

`SimpleCommands.java:188-192` is four statements:

    Prefs.set("Control_Panel.@Main", "51 22 92 426");
    Prefs.set("Control_Panel.Help.Examples", "144 107 261 373");
    IJ.run("Control Panel...", "");

`prefs.set` has been in `ij1/prefs.py` since [#30](https://github.com/aseeber/PyFiji/issues/30),
619 tickets back. `ij1/control_panel.py` transcribed the class at
[#321](https://github.com/aseeber/PyFiji/issues/321) and
[#631](https://github.com/aseeber/PyFiji/issues/631) built the window `:191` opens. Both
`Prefs.set` calls were one line each.

What held the row was [ADR 0011](../adr/0011-preferences.md) deciding PyFiji writes no
preferences file, and [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 reversing it.
[ADR 0022](../adr/0022-what-pyfiji-writes.md) is the record.

### Why no instrument could say so

`tools/mechanism_reach.py` sited this mechanism at `("ij.Prefs", "set")` — one class, one
method, no overload, and the port had it. That is a *correct* siting under this tree's own
rule (site a mechanism where the row reaches it) and it is as narrow as a site gets. The
table's departure note calls it the **tenth** way a filing here can be wrong and the first
that is not about the site at all: the nine before it are nine ways to get a `(class,
method)` pair wrong, and a pair has no column for *the thing in the way is a decision*.

The one instrument that came closest said so in prose and nothing read it.
`tools/command_survey.py`'s comment on the entry, written at #631, filed it as **"a decision
rather than a thing"** and it sat there for eighteen tickets.

The repair is not another column. It is that a refusal whose subject is a ruling belongs in
front of whoever can change the ruling, which is what #646 is.

### The cell, which did need the window

`command-effects.tsv:420`:

    prefs=(+.Control_Panel.Help.Examples=144 107 261 373,
           ~.Control_Panel.@Main=1212 247 136 402>51 22 136 426)

`:189` asks for a width of **92** and Fiji leaves **136**. The window opens,
`ControlPanel.restoreGeometry` hands the rectangle to a decorated frame, Win32 declines a
tracking width below its minimum, and the `componentMoved` adapter writes the real bounds
back. `image_window.MIN_FRAME_WIDTH` is that number, measured at
[#295](https://github.com/aseeber/PyFiji/issues/295) from two specimens computing 122 and 90
and both coming back 136 — so **three independent records agree on it**: that measurement,
`ij-prefs-fixture.txt:7`'s `136 402` from a different session at a different origin and a
different height, and this cell. The port applies the floor in
`ui/control_panel.TreePanel.set_bounds`, where the window is, and `record_geometry` reads
whatever the frame says, as ij1 does.

`:190`'s key is not decoration either. With `.Control_Panel.Help.Examples` in the table,
`loadProperties` finds **two** visible panels and `restoreVisiblePanels` builds a child panel
for `Help ▸ Examples` as well as restoring the main one — so the drive opens two windows, and
the cell's `+` on one key against `~` on the other is the record of which one the measuring
machine already had.

### One measurement was needed and it was about Qt

`ControlPanel.addListeners`' `ComponentAdapter` (`:772-781`) could not be wired while ADR
0011 stood, because `componentMoved` ends in `recordGeometry()`. Wiring it found that **Qt
delivers no `moveEvent` to a widget that has never been shown** — measured, not read — so a
`moveEvent` override alone would have recorded nothing in a suite that shows no window.
`set_bounds` therefore calls the adapter's body explicitly, which is ij1's behaviour as well:
AWT fires `COMPONENT_MOVED` from `setBounds` whether or not the frame is showing. On a shown
window both doors fire and `recordGeometry` is idempotent.

### What `prefs.save` writes, and what it refuses

`Prefs.savePreferences` (`Prefs.java:491-534`) in ij1's statement order, each statement built
or named in `prefs.SAVE_GAPS`. Eleven entries are named, and the one worth reading here is
`plugin00`: `Menus.pluginsPrefs` has no counterpart (`menus.py:2203` is the statement that
declines it), so a shortcut installed in a PyFiji session still does not survive a restart.
ADR 0022 §3 keeps the field in scope and [#655](https://github.com/aseeber/PyFiji/issues/655)
and [#656](https://github.com/aseeber/PyFiji/issues/656) are the tickets that fill it.

`prefs.save` refuses any destination whose **name** is `IJ_Prefs.txt`. A name test and not a
path test: a path test would pass for an `IJ_Prefs.txt` anywhere but `prefs_path`'s three
rungs, and it is the file Fiji reads wherever a portable install put it.
`tests/test_prefs.py::test_the_registry_never_writes_ij1s_file` is that claim, and it is
strictly stronger than the `not hasattr(prefs, "save")` it replaces — which would have passed
on a tree whose writer was called something else.
