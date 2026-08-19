# The ticket unit: one submenu at one tier, or one class

[#142](https://github.com/aseeber/PyFiji/issues/142). [ADR
0014](../adr/0014-evidence-tiers.md):141-149 chose **one submenu at one tier** and gave an
argument for it. This scores that choice and three rivals against the backlog it was chosen for,
and adopts a different one.

The instrument is `tools/command_survey.py --pane tickets`, whose `--check` asserts the two
invariants the answer turns on. Every number below re-derives from it; none is typed twice.

## 1. The answer

> **A class gets one ticket, covering all its rows at every tier, when it appears in more than one
> `(submenu, tier)` group or any of its rows is specimen-dependent. Everything else is one submenu
> at one tier.**
>
> **106 tickets** — 79 class, 27 submenu × tier. No ij1 class split across two tickets, and no
> ticket owing more than one purpose-built reference.

Two clauses, two separate measurements, and neither subsumes the other. `ij.plugin.LutLoader` (14
rows) and `ij.plugin.NewPlugin` (9) are earned by the first clause alone — both are wholly
invariant. `ij.plugin.filter.Writer` (11 rows) and `ij.plugin.ScreenGrabber` (3) by the second
alone — neither spans.

## 2. Every number in the ticket had moved

#142 was written while map #140 was being charted, before [#141](https://github.com/aseeber/PyFiji/issues/141)
made `is_built` per-arm and before [#146](https://github.com/aseeber/PyFiji/issues/146) measured
the hand-off graph. So its census was stale on arrival:

| #142 says | live |
| --- | --- |
| 58 of 72 groups share an ij1 class | **61 of 77** |
| 28 classes span more than one group | **30** |
| 153 group pairs | **147** |
| 14 groups free of a class edge | **16** |
| 31 of 39 submenu paths appear at both tiers | **32 of 41** |
| 20 of those 31 share a class across the tier boundary | **23** |
| `SimpleCommands` ties 14 groups, 91 of the 153 pairs | 14 groups, **91 of 147** (62%) |

The direction of every correction is the same and it is not flattering to the ticket's case: the
coupling it complained about is slightly *worse* than it said, and its own recommended fix is
worse still.

## 3. `× tier` was the error

#142's recommendation was *class × tier for the 28 spanning classes, submenu × tier for the 14
clean groups*. **20 of the 30 spanning classes hold rows at more than one tier**, so `class ×
tier` splits back up the class it was meant to keep whole:

| class | groups | rows | tiers |
| --- | --- | --- | --- |
| `ij.plugin.SimpleCommands` | 14 | 24 | 2 |
| `ij.plugin.Commands` | 5 | 7 | **3** |
| `ij.plugin.Selection` | 4 | 22 | 2 |
| `ij.plugin.filter.RankFilters` | 4 | 10 | 2 |
| `ij.plugin.Clipboard` | 4 | 6 | 2 |
| `ij.plugin.OverlayCommands` · `ij.plugin.filter.Analyzer` | 3 each | 13 · 5 | 2 |
| thirteen more, two groups each | 2 | 2–17 | 2 |

Scored on the two axes the decision used:

| unit | tickets | largest | median | residual pairs |
| --- | --- | --- | --- | --- |
| submenu × tier, as ADR 0014 has it | 77 | 21 | 4 | **147** |
| class × tier + submenu × tier (#142's recommendation) | **96** | 21 | 3 | 22 |
| pure class × tier | 169 | 21 | 1 | 22 |
| submenu, tier dropped | 41 | 25 | 8 | 86 |
| pure class, tier dropped | 148 | 24 | 1 | 0 |
| class spans both tiers + submenu × tier | 75 | 24 | 4 | 0 |
| **the rule adopted** | **106** | 24 | 2 | **0** |

`pure class` is the instructive rival: it also reaches zero pairs, and it does it by fragmenting
the 16 clean groups the submenu unit holds together for nothing.

## 4. A ticket's size is the evidence it owes, not the rows it names

This is the finding, and it is what moved the answer from 75 tickets to 106.

ADR 0014:141 concedes in passing that *"at the specimen-dependent tier a reference is per
class."* Take that seriously and it stops being a footnote: a ticket holding N specimen-dependent
classes owes N purpose-built references. At 75 tickets, **eleven owe more than one**:

| rows | references owed | ticket |
| --- | --- | --- |
| 10 | **8** | `Image ▸ Stacks @ specimen-dependent` |
| 6 | **6** | `Analyze ▸ Tools @ specimen-dependent` |
| 15 | **5** | `File ▸ Save As @ specimen-dependent` |
| 7 · 4 · 4 | 4 each | `Image ▸ Transform` · `Image ▸ Color` · `Image ▸ Stacks ▸ Tools` |
| 3 | 3 | `Process ▸ Filters @ specimen-dependent` |
| 4 · 2 · 2 · 2 | 2 each | `Image ▸ Adjust` · `Process` · `Process ▸ FFT` · `Analyze` |

Against the landed precedent: every reference ticket that has actually shipped — #86 through #95 —
was **one class, one purpose-built reference, one session** of six to nine sub-tasks, and each left
a `<name>-reference.tsv` under `docs/wayfinder/` named after its class. `Image ▸ Stacks @
specimen-dependent` reads as ten rows and is eight of those.

So 51 of the 106 tickets being a single row is not fragmentation. It is what one purpose-built
reference costs, priced honestly instead of hidden inside a submenu.

## 5. The two questions #142 asked itself

**"Who owns a module while two tickets want it."** Nobody, by construction: the first invariant is
that no class is split across two tickets, and ADR 0008 puts one module per ij1 source file. It is
asserted rather than promised, because a property stated in a docstring and checked nowhere is
[#141](https://github.com/aseeber/PyFiji/issues/141)'s exact failure — `is_built`'s docstring named
a tuple no code read and eleven rows sat wrong behind it.

**"Whether a class ticket spanning two tiers carries two evidence bars."** It carries as many bars
as it has rows, because the bar was never per ticket. ADR 0014:144-145 is per row — *"PyFiji's
observable on specimen A equals the reference's value for A, and likewise B"* — and the tier is a
**measured property of a row**. What differs by tier is which reference a row is asserted against,
and whether a findings doc and a mutation pass are owed (:124); both per row too. `--pane tickets`
prints the tier per row, so the ticket says which without anybody deciding a convention.

## 6. The third candidate unit, and why it is not one

#146 measured that `klass` is the class the *menu* names and that for 121 of the 424 rows that
class hands the work to another. So "the class that does the work" was a third candidate, and
resolving it might have merged tickets the `klass` graph shows as distinct. It does not:

* **70 of the 370 backlog rows hand off**, reaching **31 distinct classes**;
* exactly **three** of those are wanted by more than one ticket.

| wanted by | target | what it is |
| --- | --- | --- |
| 2 tickets | `ij.plugin.frame.Editor` | the Script Editor — map #140's standing fog |
| 2 tickets | `ij.plugin.BrowserLauncher` | spawn a detached process — #147's mechanism |
| 2 tickets | `ij.plugin.frame.RoiManager` | a non-image top-level window |

All three are **mechanisms**, which the map already counts separately, and a class ticket refuses
by name against a mechanism ticket rather than building one (ADR 0014's own *"~60 command tickets
plus ~20 mechanisms"*). Resolving the label-named half of the graph — `IJ.run("Select None")` names
a menu label, not a class, so it resolves through the command table rather than by regex, which is
the half #146 left here — added exactly one of the three, `RoiManager`.

Seven hand-off targets resolve to neither an ij1 class nor a menu label: `Compiler` (4 sites),
`Jython` (3), `bsh` (2), `Reload Plugins`, `ROI Manager Action`, and two that are string
concatenations the regex caught mid-expression. The first three are script-engine runtimes, which
map #140 rules out of scope.

## 7. A shared file is not a shared line

The fear ran the other way, so it is worth stating what the line-level measurement says. Using
#144's `arg_reach` to ask, per pair of rows in different groups on the same class, whether they
reach a common method:

* **606 cross-group row pairs** sit on a shared class;
* **42** reach a common argument-gated method;
* **312** once rows whose whole body is unguarded are counted — the honest figure, since such a
  row *is* the shared method.

And the worst tangle in the graph is the cleanest case. `ij.plugin.SimpleCommands` generates 251
cross-group pairs and **none of them share a method**: every one of its 24 rows is its own `else
if` branch calling its own helper. Where the sharing is real it is real for a reason — `Shadows`'
demo row reaches all eight direction kernels; `Zoom`'s eight rows all funnel through one helper —
and in both cases one ticket for the class is the right answer anyway.

Separately: **shared-module editing is already this repo's norm and has never conflicted.**
Measured from git, `executer.py` has been touched by 23 resolving tickets, `image_plus.py` by 12,
`url_opener.py` by 11, `prefs.py` by 10. #143 fixed the one case that was a genuine conflict, and
it was a shared *line* — the registry funnel — not a shared file.

## 8. A bug in `macro_fork.py`, found by using it — closed by #157

`tools/macro_fork.py`'s dispatch gate hardcoded the parameter's **name**:

```python
_ARG_TEST = re.compile(r'\barg\s*\.\s*(?P<kind>equals|equalsIgnoreCase|startsWith|contains)'
                       r'\s*\(\s*"(?P<lit>[^"]*)"')
```

`ij/plugin/Commands.java:18` opens `if (cmd.equals("new"))`, so the class read as having **no
argument gate at all** and all eight of its methods became `structural`. For #144's purpose that
erred safe, and its docstring says why: a wider reach widens the `one arm of two` bucket rather
than letting a fork hide. For a coupling question it errs the other way — it says "these two
tickets share these lines" where they are disjoint. One of the 30 spanning classes here; the count
across all 424 rows was unmeasured, and this section's *"filed as its own ticket, because
re-deriving `macro-fork.tsv` moves a pinned digest and two pinned counts"* is the reason it was not
fixed in place.

**[#157](https://github.com/aseeber/PyFiji/issues/157) measured that count and it is 10 `(class,
row)` pairs, all of them this class, over one site.** The gate now reads the name off the signature
being scanned *and* off any `String` field the parameter is stored in — the second rule is not
optional, because `ij.plugin.filter.ImageMath` dispatches on the field from another method and a
signature-only fix would have widened nineteen rows. Nothing this section relies on moved: the
verdict partition is identical row for row and no other class's coupling changed. The §7 figures
above were computed with exactly that corrected reading and stand as written.

## 9. Verification

```
python tools/command_survey.py --pane tickets --check
python -m pytest tests/test_menus.py -k "ticket_unit or both_clauses or beats_the_three"
```

`--check` asserts three things: that the 106 tickets partition all 370 backlog rows keyed by path
(not merely by count — the rows come from a walk over PyFiji's widget tree and the keys from the
effect reference's `tier` column, so a label spelled differently in one would drop a row from every
ticket while leaving it in the backlog); that no ij1 class is split across two tickets; and that no
ticket owes more than one purpose-built reference.

The suite adds the part `--check` cannot: that **both clauses of the rule are load-bearing**. A
two-clause rule invites exactly one bug, a clause that never fires, so each is dropped in turn and
the count has to move — dropping `measures` returns 75 tickets with eleven owing up to eight
references, and dropping `spans` loses `LutLoader` and `NewPlugin`, named so a rule change that
quietly re-covered them is still visible. And it keeps the §3 scoreboard as a test, so a future
backlog that made a rival better shows up in a failure rather than in a memory of a resolved
ticket.
