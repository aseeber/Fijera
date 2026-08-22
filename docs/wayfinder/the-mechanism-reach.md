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
  calibration re-derives. It **cannot** assert that a row is gated, and §5 is the measured reason:
  it says so on every run.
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
| `sealed` | `guarded`, stopping at any ij1 method PyFiji has already transcribed (§5) |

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

## 5. `sealed` is the only reading that discriminates, and it is wrong about a named row

A call into code PyFiji has already transcribed cannot gate a row — #150's *"a mention is not a
gate"* as a **derived** rule rather than an authored one, and `claim_audit.transcribes` already
answers it, refusals excluded. It cuts the rows with a path by up to four fifths, and it is the only
reading here that tells the seven mechanisms apart.

**It also deletes the `Tiff...` witness.** `FileSaver.saveAsTiff` *is* transcribed, and PyFiji's
transcription still needs `ij.io.SaveDialog` one call further down at `FileSaver.getPath`. So
sealing at the transcription boundary loses the single gap map #140 leads with — *"no image can be
saved"* — which is the same row the name scan was blind to, lost again by the opposite error.

`--check` asserts the **shape** of that failure rather than its size: the `Tiff...` witness must
exist under `guarded` and must vanish under `sealed`. The count drifts every time the port lands a
module; the two named rows do not. The right form of the barrier — transcribed *and* everything it
needs is built, computed over PyFiji's own call graph rather than at the ij1 boundary — is
[its own ticket](https://github.com/aseeber/PyFiji/issues/193), and it was not specifiable before
this reading existed.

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
python -m pytest tests/test_mechanism_reach.py
```

Sixteen tests: the vocabulary and the two constants offline, four planted specimens firing the
guard, the brace-scoped guard, the cross-class hop and the signature line in both directions, and
the two ground truths. No Fiji launch, no JVM. `--check` re-derives where `build/ij1src` is present
and says the re-derivation was skipped where it is not.
