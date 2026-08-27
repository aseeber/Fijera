# There is no transitive half: six readings of "which rows does this mechanism gate" — #166

**[The derived reach table map #140 asked for](https://github.com/aseeber/PyFiji/issues/166).**
[#150](https://github.com/aseeber/PyFiji/issues/150) ruled the 38-mechanism table a **sketch** and
recorded three ways a per-class name scan miscounts. #166 asked for the table that would not: a
mechanical **transitive** half — which classes a row's class can reach — and an authored **gating**
half, the way [#148](https://github.com/aseeber/PyFiji/issues/148) authored `kind`.

The answer is that **the transitive half does not exist**. Not "is expensive", not "needs more
engineering": reachability over ij1 is a *constant function*, and the more nearly complete the walk
the more exactly constant it gets. `tools/mechanism_reach.py` is the measurement that says so, and
the one derived thing that survives it.

> **AMENDED BY [#193](https://github.com/aseeber/PyFiji/issues/193), and it strengthens the ruling
> rather than qualifying it.** #166 recorded one exception -- the `sealed` reading, which appeared
> to tell the seven mechanisms apart, and which it read as escaping the constant by asking a *port*
> question instead of an ij1 one. The port question is real. Its honest answer is **also a
> constant**: #166's `sealed` sealed at `claim_audit.transcribes`, which answers for one `def` and
> so sealed on boundaries the port has not closed. Sealed where the port really does answer
> (`tools/port_barrier.py`), the seven mechanisms separate by about one row. So the exception was
> the instrument, exactly as §4 says, and there is now **no exception**. §5 is rewritten around
> that; §§1-4 and 6-7 stand as measured.

## 1. The decision

> **Reachability is a constant, so the gate is authored per row inside the mechanism's own ticket —
> which ADR 0014's #150 addendum already requires. What a query derives is not the verdict but the
> *citation*: the shortest call path from the row's own guarded arm to the mechanism's site.**

So, to #166's four questions in its own order:

* **One tool with an authored column, or two artifacts?** Neither. **One tool and no authored
  column**, because the column it would carry is a constant and a committed table of two thousand
  `yes` cells reads as coverage. The authored ruling lives where ADR 0014 already puts it — in the
  mechanism ticket that pays for the mechanism — and this tool hands that author their candidate
  citation as a **query** (`--witness`), computed when it is wanted.
* **What may `--check` assert, and what must it print that it cannot?** It asserts the site
  vocabulary against `command_survey.MECHANISM_NAMES` in both directions, that every site is a
  class and method the tree really holds, the giant strongly-connected component (twice — see §3),
  the three completions of §4, that no row-backing class is left without an arm, and that the
  calibration re-derives — plus, since #193, the witness `sealed` must keep, the port's own refusal
  rulings read against this walk, and the inequality saying a correct boundary *flattens* this
  reading. It **cannot** assert that a row is gated, and §5.3 is the measured reason: it says so on
  every run.
* **Is `macro_fork.arg_reach` the engine or a cautionary tale?** **Neither — it is the vocabulary.**
  `mechanism_reach` reuses `dispatch_names`, `_arg_test` and `_GUARD_OWNERS`, so the two tools
  cannot disagree about what a guard on a row's argument *is*, and does not reuse the walk, which
  is intra-class by construction and therefore cannot see `Writer` reach `FileSaver` — the
  blindness-through-a-helper failure inside the tool written after it. Both findings that stood
  against it ([#179](https://github.com/aseeber/PyFiji/issues/179),
  [#190](https://github.com/aseeber/PyFiji/issues/190)) are avoided here *by construction* rather
  than fixed there, and §6 says what that is worth to `macro_fork` — measured, and the answer is
  "almost nothing", which is a result about `macro_fork`'s honesty rather than about this tool.
  **#179 has since been fixed there** and the traffic went the other way: it found four line shapes
  that are not branch conditions — a negated test, an assignment's right-hand side, a test passed as
  an argument, a test in a comment — and a guard line whose disjunction kept only its first literal.
  `_edges` here reads its guard with `pattern.search` and so carries all five. They are harmless in
  this tool's direction, because a guard only narrows a candidate list it publishes as saturated;
  a query that ever *excluded* on one would want `macro_fork._guard_tests`.
* **What fraction of the 331-row hole does the tool close?** **None of it, by derivation** — that is
  the finding. The queue's blind spot is not a missing query; it is a per-row judgement, and the
  tool's contribution is to make each judgement cheap by deriving its citation and to stop the next
  three sessions from trying to derive the verdict.

## 2. The six readings

Same population — the effect reference's 424 rows less its two control rows, so **422** — and the
same seven mechanisms of `MECHANISM_NAMES`. Each reading is asked how many rows it can **rule out**,
because a reading that rules nothing out has answered nothing.

| reading | what it walks |
| --- | --- |
| `name` | the row's own class file names the mechanism at all — *this is the sketch* |
| `class` | class-to-class mention graph, transitive |
| `method` | per-method call graph from the class's entry methods |
| `guarded` | the same, admitting only the edges this row's own argument admits |
| `partial` | `guarded` with this walk's three completions removed (§4) |
| `sealed` | `guarded`, stopping where PyFiji has built the method **and everything it needs** (§5) |

Read the numbers off `python tools/mechanism_reach.py`, never off this file:
`docs/wayfinder/mechanism-reach.tsv` is the asset and `--check` pins its digest. Three facts about
it are the ruling, and they are assertions in `tests/test_mechanism_reach.py` rather than rows in
the table:

1. **`class` rules out nothing at all — zero rows, for every one of the seven.**
2. **`method` rules out one row and `guarded` rules out two.** Per-method precision plus
   per-statement argument guards buy two rows out of 422. That is the constant function, measured.
3. **`name` and `guarded` disagree on `ij.io.SaveDialog` by a factor of more than twenty**, which is
   #150's own *"84 and 242 are the same method with two regexes"* reproduced by better instruments
   on a different mechanism.

## 3. Why: ij1 is one blob, and `ij.IJ` is in it

**352 classes, one strongly-connected component of 288, and 64 singletons.** `ij.IJ` is inside the
component, which is the whole of the explanation: nearly everything calls `IJ.something`, and `IJ`
calls nearly everything. So the class-level closure of almost any class is almost the whole tree.

`--check` pins the component's size, because if ij1 ever stops being a blob this ruling is worth
re-reading and nothing else in the repo would notice. It pins it **twice** — off a component walk,
and off `ij.IJ`'s own forward-and-backward reachability, which is the same set by definition and
needs none of the component walk's machinery. That free control is here because **it fired**: the
first walk answered 193 and the control said 288. The sixty-ninth caution again — a control is only
a control if something checks it — and this one caught its own tool.

## 4. The `partial` column, which is the finding worth taking away

An earlier draft of this walk had **no constructor spans, no one-line method bodies and no
inherited entry methods**. It ruled out up to 55 rows of 422 and read like a working instrument.
Adding the three took it to **two**:

* **147 classes have a constructor** and `macro_fork._SIGNATURE` reads `public Foo() {` as a method
  named `Foo` with return type `public`, so `new Foo(` resolved to a node called `<init>` that no
  span was ever named — every constructor was a **sink**. A `ij.plugin.frame.*` does its whole job
  in its constructor.
* **62 one-line method bodies contain a call.** `macro_fork._signature` requires the line to *end*
  in `{`, so a method whose whole body sits on its signature line is not a span at all — 258 of
  them, 94 non-empty. Missing them loses an edge *source*, which narrows reach, and narrowing is
  the direction that hides a gate.
* **Twelve row-backing classes declare no entry method the framework's signature matches**, all of
  them `ij.plugin.frame.*` — and **eight** of those declare no `run` or `setup` at all, inheriting
  `PlugInFrame.run`. The other four are caught by a name fallback; the eight need the superclass.
  Seeding nothing for them makes every mechanism read as unreachable *for the wrong reason*
  — a filter in the walk becoming a silence in the output, which
  `docs/agents/measuring.md` forbids by name and which looks exactly like an answer. #164's caution
  already names this shape at `ij.plugin.frame.ThresholdAdjuster`; this is its population.

`partial` is that draft, kept as a **reading** rather than as a paragraph, so what it prices is
checkable:

> **A static walk's apparent discrimination is a measure of its own incompleteness, not of the
> program's structure.** The more nearly complete the graph, the more exactly constant the answer —
> so a reachability table that *does* separate the mechanisms is evidence about the tool.

`test_an_incomplete_walk_looks_more_discriminating_than_a_complete_one` asserts `partial > guarded`
on every mechanism, as an inequality rather than a count, so it survives a tree bump.

## 5. `sealed` was the only reading that discriminated, and #193 measured that as the defect

A call into code PyFiji has already transcribed cannot gate a row -- #150's *"a mention is not a
gate"* as a **derived** rule rather than an authored one. The hard part is what *already
transcribed* means, and #166 got it wrong in a way that looked like a result.

### 5.1 What #166 shipped, and the row it deleted

`claim_audit.transcribes` answers for one `def`. Sealing there cut the rows with a path by up to
four fifths and was the only reading here that told the seven mechanisms apart -- and it **deleted
the `Tiff...` witness**. `FileSaver.saveAsTiff` *is* transcribed; `file_saver.save_as_tiff`'s
no-path arm calls `get_path`, which raises `NotTranscribed` naming `ij.io.SaveDialog`. So the walk
sealed a boundary that is not closed and lost the single gap map #140 leads with -- *"no image can
be saved"* -- the same row the name scan was blind to, lost again by the opposite error.

### 5.2 The boundary [#193](https://github.com/aseeber/PyFiji/issues/193) built

**Transcribed, and no refusal reachable from it inside PyFiji.** `tools/port_barrier.py` owns it
and its docstring is the ruling; the short of it is a second source reading, over a graph two
orders of magnitude smaller than ij1's, with a **three-valued** answer:

| verdict | means | a barrier? |
| --- | --- | --- |
| `built` | every call behind it resolved, and none refuses | **yes** |
| `refuses` | a `raise NotTranscribed` is reachable | no |
| `unresolved` | the walk met a dispatch it cannot follow, and found no refusal | no |
| `absent` | `transcribes` says PyFiji has not built it | no |

`unresolved` is **counted, not folded**. Folding it into `built` would be the same defect one
level down -- a filter in the walk becoming a silence in the output. Read the three populations off
`python tools/port_barrier.py`, never off this file.

The witness comes back **identical to its unsealed form**, `FileSaver.java:87` and
`SaveDialog.java:73` and all, which is #150's citation character for character. `SEALED_KEEPS`
pins that, and it *replaces* `SEALED_LOSES` -- the pin that used to assert the shape of the
failure. Same pair of names, opposite sense.

### 5.3 And then the reading stopped discriminating, which is the result

Sealed at `transcribed`, the seven mechanisms spread across hundreds of rows. Sealed at the
barrier they spread by about one -- the same order as `method` (1) and `guarded` (2). Read both off
`python tools/mechanism_reach.py --delta`, which reports the move per mechanism and names the rows.

So §4's rule turns out to have **no exception**:

> `sealed`'s apparent discrimination was a measure of its own incompleteness, exactly as
> `partial`'s was. The difference is only that `partial`'s incompleteness was in the **graph** and
> `sealed`'s was in the **boundary** -- and a boundary is easier to be wrong about, because being
> wrong about it looks like a result rather than like a gap.

That completes §4's pattern rather than breaking it: every narrowing that makes this reading look
useful also makes it wrong, and every correct one makes it a constant. #166's own words for the
`sealed` column were *"the observation that the discriminating question was a port question all
along"*; the port question is real, and its honest answer is as flat as the ij1 one.
`findings`' `discrimination:` clause asserts the flattening as an **inequality**, so a future
boundary that sharpens the reading again has to argue for itself.

### 5.4 A second reading agrees, and it found a row #193 did not know about

`executer.MECHANISM_GAPS` is PyFiji telling a user which mechanism a row waits on, written by hand
by whoever built the arm. A row this walk rules out and the port says is waiting is a
contradiction, and the two share no input but the port's own tree.

Of the **seventeen** live refusals (`command_survey.live_refusals`, the owner), the old boundary
contradicted **two**:

| row | mechanism | the old boundary |
| --- | --- | --- |
| `Tiff...` | `ij.io.SaveDialog` | ruled out -- the case #193 was written for |
| `Magic Montage Tools` | the toolbar's macro-tool slots | ruled out -- **nothing had ever asked** |

The new boundary contradicts **none of the seventeen**, and `findings`' `second-reading:` clause
holds it there. The second row is the argument for having a second reading at all: a pin catches
the row it names, and only a reading catches the row nobody thought to name.

### 5.5 What the barrier still cannot do, measured so that nobody re-derives it

The obvious next thought is that the barrier can now *replace* `MECHANISM_GAPS`: it knows, per
transcribed method, which mechanisms the refusals behind it name (`mechanisms_behind`), and
`MECHANISM_GAPS` is seventeen labels somebody wrote by hand. **It cannot, and the reason is
[#150](https://github.com/aseeber/PyFiji/issues/150)'s own third failure mode arriving on the port
side.**

Measured. Of the unbuilt rows whose class PyFiji has transcribed, filtered to those whose entry
method the barrier calls `refuses` and whose refusals name a mechanism `MECHANISM_NAMES` declares,
twenty-five are not in `MECHANISM_GAPS` -- and **all twenty-five are wrong in the same way**. They
name `IJ.getDirectory`'s unbuilt arms because *something* in the class reaches it, not because the
row's own arm does: `Converter.run` has **46** refusals behind it, unioned over nine `Image ▸ Type`
arguments, and `16-bit`'s gap is the conversion rather than a directory. A class over-counts the
arm, exactly as #150 said, one graph over.

The arm-aware alternative is worse, and it is worse for §5.3's reason: the *sealed* walk is a
near-constant, so it reaches most mechanisms for most rows and singles out nothing. So this
question is **not derivable from either graph** -- it is the authored per-row judgement ADR 0014's
#150 addendum already assigns to the mechanism's own ticket, and `mechanisms_behind` is a **query
for that author**, like `--witness`, rather than a table waiting to be committed.

Recorded here rather than raised as a ticket, which is #166's own closing argument: the tool's
contribution is to make each judgement cheap and to stop the next three sessions from trying to
derive the verdict.


## 6. What is derivable: four of #150's five hand-written citations

The `guarded` walk reproduces, from source alone, four of the five per-arm citations #150 wrote by
hand while measuring *"a class over-counts the arm"*:

| row | mechanism | derived witness |
| --- | --- | --- |
| `Tiff...` | `ij.io.SaveDialog` | `Writer.run:22 > FileSaver.saveAsTiff > FileSaver.getPath:87 > SaveDialog:73` |
| `Reset... ` | a modal message box | `Options.run:29 > Options.reset > IJ.showMessageWithCancel:259` |
| `Remove Shortcut...` | a modal message box | `Hotkeys.run:21 > Hotkeys.removeHotkey > IJ.showMessageWithCancel:107` |
| `Stack to Images` | a modal message box | `StackEditor.run:27 > StackEditor.convertStackToImages > IJ.showMessageWithCancel:255` |

`FileSaver.java:73` is #150's citation, character for character, and `Writer.java` names
`SaveDialog` nowhere. `--check` asserts the **hop** each citation turns on rather than the whole
path, because BFS may legitimately route round a tie and the hop is what a reader cites.

**The fifth is the one that cannot be derived, and it is the ruling.** #150 read
`ij.plugin.frame.ContrastAdjuster`'s three rows as reaching **zero** modal questions, because both
of its `showMessageWithCancel` sites are `case APPLY` — a button inside a window that has to exist
first. Every reading here reports a path, at three hops, and `Options ▸ Reset... `, which genuinely
*is* gated, sits at two: no depth cap separates them. The site is guarded by **state**, and a call
graph cannot see state.

`test_the_verdict_contrastadjuster_was_authored_still_cannot_be_derived` asserts the disagreement,
so the day some future walk *does* reproduce the authored zero the check goes red and somebody reads
whether it is an advance or a lost edge. A tool whose refusal to answer lives only in a docstring
has not refused.

## 7. What this is worth to `macro_fork`, measured rather than assumed

The three completions of §4 are all things `macro_fork` also cannot see, so the obvious next thought
is that its asset is wrong. **Measured: it is not.** Of `macro-fork.tsv`'s 424 rows, the twelve on
the entry-less classes land in `needs a reading` (4), `no fork site` (7) and `refused` (1) — never in
a wrong answer — because `macro_fork`'s `class-level:` basis is exactly the honest bound for a class
it cannot resolve, and `needs a reading` is a *counted* column rather than a silence. And row-backing
classes hold only **five** one-line bodies with a call in them, over two classes.

So the completions matter to a reading whose output is a **boolean per row** and barely at all to one
whose output is a **basis per row**. That is a fact about the two designs and not about the two
authors: a tool that publishes what it could not resolve is robust to its own blind spots, and one
that publishes a verdict is not. Nothing here moves `macro_fork`'s figures; #179 was closed there
on 2026-08-22 and #190 remains its ticket.

## 8. Verification

```
python tools/mechanism_reach.py --check
python tools/mechanism_reach.py --witness "Tiff..."
python tools/mechanism_reach.py --delta            # what #193's boundary moved, per row
python tools/port_barrier.py --check
python tools/port_barrier.py --census              # how every call in the port resolves
python tools/port_barrier.py --method FileSaver.saveAsTiff
python -m pytest tests/test_mechanism_reach.py tests/test_port_barrier.py
```

Read the test counts off the run. Between the two modules: the vocabulary and the two constants
offline, planted specimens firing the guard, the brace-scoped guard, the cross-class hop and the
signature line in both directions, the two ground truths, and -- #193's -- the two boundaries
planted side by side on one specimen so the comparison cannot quietly become an assertion that the
walk stopped sealing at all, plus one fault-planting test per tagged `findings` clause. On the port
side: one planted package per resolution rule, so a rule that stopped working cannot pass by being
subsumed by another.

No Fiji launch, no JVM -- both graphs are source readings. `--check` re-derives where
`build/ij1src` is present and says the re-derivation was skipped where it is not.

**`mechanism_reach --check` costs about a quarter of a minute and used to cost eight seconds.**
#193's two new clauses walk the whole population twice more, and the walk is now memoised per
`(arm, boundary)` because `witness` had been recomputing one walk per mechanism -- seven identical
walks over every arm. Without the memo the check took a minute. The memo's key includes the
boundary *function*, resolved by `walk` before it delegates: a `boundary=None` key would name
whatever `barrier` was bound to on the first call and answer every later one from it, which cost a
real failure before it cost a comment -- the clause test that monkeypatches `barrier` read the
previous test's answer and reported the clause as not firing.
