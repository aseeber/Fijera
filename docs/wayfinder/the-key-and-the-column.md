# The join was sound in one file and wrong in the one beside it: 88 keyed lookups, and the one that stays

Findings from [23 joins key on a column of a committed table, and the column is not always a
key](https://github.com/aseeber/PyFiji/issues/192), on map
[#140](https://github.com/aseeber/PyFiji/issues/140).

Read `tools/join_keys.py` and `tests/test_join_keys.py`; this is the part that belongs in neither.
Every figure below is that tool's output at this ticket's commit — run `python tools/join_keys.py`
for the live ones. **No number here is retyped from the ticket**, and §1 is why.

## 1. Three of the ticket's own numbers had already moved, which is the argument for deriving them

#192 carried a calibration table so its resolver could reproduce the readings rather than re-derive
them. Re-measured, four of its six inventory figures are stale by four rows and one is wrong by
four labels:

| table / key | #192 said | measured now |
| --- | --- | --- |
| `command-inventory.tsv` raw, `label` | 1274 rows, 1111 distinct, 51 colliding | **1278 / 1115 / 51** |
| `command-inventory.tsv` raw, `path` | 1274 rows, 1219 distinct, 30 colliding | **1278 / 1223 / 30** |
| via `leaves()`, `label` | 1066 / 1024 / 32 | **1069 / 1027 / 32** |
| via `leaves()`, `path` | 1066 / 1066 / 0 | **1069 / 1069 / 0** |
| `pane_tier`'s `iface_of` | "14 labels at more than one path" | **10** |

The **collision** counts held — 51, 30, 32 — and the row counts and the `iface_of` figure did not.
That is `CONTEXT.md`'s thirty-second caution arriving inside the ticket that would have consumed it:
a calibration is a reading with a date on it. So `join_keys` derives every figure it prints and pins
only the ones a change should have to argue with.

## 2. The population is 88 sites, not 23 — and the shape over-counts as well as under-counts

The ticket described the population as *"23 sites of the shape `{r["<column>"]: … for r in
<table>}` across 15 tools"*, greppable and bounded. Walked as an AST rather than grepped:

| | |
| --- | --- |
| lossy column-keyed builds in `tools/` | **88** in **28** files |
| groups, joining sites that differ only by line | **64** |
| as a comprehension | 79 |
| as `for r in T: d[r["k"]] = r` | 9 |
| as `dict((r["k"], v) for r in T)` | 0 — read for anyway |
| composite keys, `(r["a"], r["b"])` | 8 |
| counters excluded | **5** |

Two spellings a one-line grep cannot see account for the four-fold difference: a comprehension whose
`{` and whose `for` sit on different lines, and the loop-assignment form. Two of the nine loop sites
are **nested** — `per[row["mechanism"]][row["reading"]] = ...`, in `mechanism_reach`, keyed on the
same pair in opposite orders — and a reader that took only the outer subscript would miss both.

And a comprehension may have more than one `for`. `{r["k"]: v for group in groups for r in group}`
keys on the **last** target, so reading `generators[0]` calls it keyless and reading `generators[-1]`
calls the other arrangement keyless. `_scan` tries every generator and records the iterable of the
one the key names, because the rows come from that loop and the outer one is not the table. Measured:
this tree holds **one** multi-generator dict comprehension and **none** keyed on a later target, so
the reading moves no figure here — it was written because #192's mutation pass flipped the index and
no test could tell.

**And the shape is not the hazard.** `d[row["tier"]] = d.get(row["tier"], 0) + 1` has the shape and
cannot lose a row, because the row it would overwrite is in the value. Five sites in five tools are
that, and `join_keys` excludes them by reading the assigned expression rather than by name:
`tiers`, `groups`, `classes`, `tally` and `by_reading` are five names for one accumulator and a
sixth would have slipped past a list.

| the five counters | keyed on |
| --- | --- |
| `command_effects_join.summarise` | `tier` |
| `qt_origins.report` | `verdict` |
| `roi_bounds_survey.pane_overlay` | `class` |
| `stackwindow_survey.check` | `class` |
| `tiff_writer_survey.report` | `group` |

## 3. Uniqueness is a property of (file, column, filter) — and of the line

The ticket's triple is right and short by one term. Measured over `command-inventory.tsv`, whose two
candidate keys fail in opposite directions:

* **`label` is not a key under any filter**: 51 colliding keys over the file, 32 over the leaves.
* **`path` is a key over the leaves and not over the file**: 29 of its 30 raw collisions are
  separator paths (`File > New > -` and friends) which `leaves()` drops. So a future edit deleting
  that filter would silently collide thirty paths, and `backlog_rows` — which keys on `path` since
  #165 — would start answering with another row.

The fourth term is **where in the function the build runs**. `menupopup.drive_fiji_dropdowns` keys
`sizes` on `menu` over `rows`, and `menu` is unique there only because the comprehension runs
*before* two `rows.extend(...)` calls. Cut the table it writes as finely as it can be cut — one
park, one case — and two keys still collide. No `(file, column, filter)` triple is true of that
site, so it resolves `line:` with the collision measured beside the reason rather than asserted.

`join_keys`' spec grammar therefore has a grouping term as well as a filter:
`asset:menubar-fiji-dropdown-clicked-park.tsv|message@park` measures `menu` **per park** — 8 rows,
8 distinct, in each of three parks — where over the whole table it collides on all 8 keys across 24
rows. The scope the site actually holds is one park, and averaging the three would have hidden it.

## 4. The two inert collisions, and only one of them was safe

Of the 60 groups that resolve to a committed table, two keyed on a column that is not a key. Both
were doing zero harm the day this ticket was written, and the reasons have nothing in common:

| | `pane_tier`'s `iface_of` | `pane_pyfiji`'s `by_label` |
| --- | --- | --- |
| table | the ij1 leaves | `reference_leaves()` |
| colliding keys / rows | 10 / 20 | 36 / 83 |
| the column the caller reads | `iface`, and `klass` | `path` |
| colliding rows that **agree** on it | **10 of 10** | **0 of 36** |
| why it did no harm | the duplicates agree | nothing is misplaced, so the branch is dead |
| verdict | **kept**, with the reason at the line | **re-keyed** |

`iface_of` asks what a command's interface is, and a command has one interface however many paths it
sits at — so the duplicates agreeing *is* the answer, not a near miss. `by_label` was read for one
thing only: printing *"Fiji: `<path>`"* beside a PyFiji row whose label Fiji has somewhere else. For
any of its 36 collisions that line would have named whichever of Fiji's paths loaded last.

`command_survey.paths_by_label` answers with all of them now — `{label: (path, ...)}` — because
*"Fiji has this label here, and here"* is a true sentence about a label at two paths and picking one
of the two is not.

**A count of the harm today cannot tell those two apart**, and that is this ticket's caution. So
`COLLIDES` pins **both halves** of the one that stays: that the 10 keys still collide, *and* that
all 10 still agree on `iface` and `klass`. A collision that stops colliding is a finding too.

## 5. What #165's collision actually cost, and why a unique key is not sufficient

`NOT_A_KEY` pins the readings for keys this tree was joined on and must not be again — because
fixing a join otherwise deletes the only evidence that its column was never a key, and the next
author writes the same comprehension against the same table with nothing to trip over. The
`leaves()`/`label` entry carries the ticket's own defect, and measuring its second half corrected
the story:

| | |
| --- | --- |
| colliding labels over `leaves()` | 32, over 74 rows, `Sphere` at five paths |
| of those, agreeing on `klass`, `arg` and `iface` | **32 of 32** |

So the collision itself cost nothing: the twelve rows that took a class off the other row of a label
pair took the **right** one. What cost three rows a tier of `(no reference row)` was a **miss** — a
popup item's label is not its command's label, so the lookup found nothing at all. **A unique key is
necessary and is not sufficient**: `backlog_rows` was wrong about which two tables to join, and no
uniqueness check would ever have said so. That boundary is why `join_keys` is a key check and not a
join check, and it is the honest limit of this ticket.

## 6. `Plugins > Utilities`, twice, as a submenu title

The one non-separator path collision in the tree, and the instance `CONTEXT.md`'s seventy-sixth
caution is about — the caution that says *"give a subject an index key where it is enumerated and
let the label be a column nothing joins on"*. Nothing in `tools/` joins on a submenu path today;
`test_the_path_is_a_key_over_the_leaves_and_not_over_the_file` names the pair by value so that a
join that starts to has a failing test waiting rather than a paragraph.

## 7. Four sites already carried the rule at the line, which is where it belongs

`command_survey.effects_by_path`, `command_survey.backlog_rows`, `mechanism_reach.check` and
`qt_origins.predict` each say in their own docstring why they key the way they do. The fourth is the
strongest: `predict` keys on an **index path it assigns** rather than on any label at all, which is
the seventy-sixth caution applied rather than quoted. The rule was written down three times before
#165 and applied at none of the sites that got it wrong, so #192's answer is not a fifth sentence —
it is a reading that fails.

## 8. What `--check` ratchets, and the direction that matters

Thirteen clauses, every one with a fault planted for it alone, so
`CLAUSE_DEBT["join_keys"]` is **0** on the commit that adds the tool:

| tag | fires when |
| --- | --- |
| `structural` | `command_survey` is unimportable, or its `STRUCTURAL` no longer matches the copy |
| `population` | any of the six derived counts moves, in **either** direction |
| `unclassified` | a join exists that `KEYED` does not resolve |
| `stale` | `KEYED` resolves a join the tree no longer has, or whose filter changed |
| `collides` | a measured key is not a key, and `COLLIDES` does not say why |
| `colliding` | the number of colliding sites moves |
| `unexcused` | `COLLIDES` excuses a site that is gone |
| `excused-moved` | an excused collision's key count moves — including to zero |
| `disagrees` | an excused collision's rows stop agreeing on what the caller reads |
| `not-a-key` | a ruled-out key became unique, so the ruling has expired |
| `ruled-moved` | a ruled-out key's reading moves |
| `ruled-agrees` | a ruled-out key's agreement moves |

The interesting directions are the *downward* ones. `excused-moved` at zero and `not-a-key` both
say **a reason has expired** rather than a rule has been broken, which is the shape
`CONTEXT.md`'s hundred-and-forty-fifth caution asked for and the reason
`test_a_collision_that_stopped_colliding_is_a_finding` exists.

## 9. The mutation pass, and what is measured and not fixed

**28 distinct mutants over five rounds, 37 runs, and every one killed by the end — no equivalent
mutant recorded.** Round one was 24 and killed 19; the five survivors split two ways, and the split
is the useful part.

*One was a defect*, not an untested branch: `_scan` read `generators[0]`, and flipping it to `[-1]`
left all 24 tests green. §2 has the reading that replaced it. **Rounds two to four then killed the
fix's own `break`s**, one per shape, and the reason they survived is worth writing down: the key
names one loop variable, so at most one generator can match *unless two generators bind the same
name*, which is legal Python and absent from this tree. That is exactly the discriminating case, so
it is planted — `two_generators_binding_one_name` and `a_dict_call_binding_one_name` — rather than
recorded as equivalent, and the tests assert the property the `break`s are for: **one build yields
at most one site.** Round three also took the loop from the other end, `[:1]`, because a case that
catches one shortcut does not catch its mirror: the planted comprehension keyed on the *last*
generator could not tell `[-1:]` from the whole loop, so a second was planted keyed on the *first*.

*Four were readings nothing could distinguish*, each for a different reason, and each is now planted:

| survivor | why the suite could not tell | what was planted |
| --- | --- | --- |
| `_accumulates` without its subscript arm | all five counters in `tools/` are `d.get(k, 0) + 1` | the `d[k] + 1` spelling |
| `measure` counting rows, not distinct keys | `distinct` is printed and no clause reads it | the full `(rows, distinct, colliding)` triple |
| `agreement`'s `all` weakened to `any` | `iface_of`'s ten agree on **both** read columns, and the other read list is one column long | a pair agreeing on one column and not the other |
| `parse_tsv` letting `csv` interpret a quote | no key cell in any joined table carries a quote today | a quoted key, read both ways |

The last is the one to notice: the docstring already *said* the choice moves nothing today. A comment
that is true is not a test, and the mutation pass is what turns the first into the second.

**And one defect the pass could not have found, because it was in the report.** The whole-tree
listing printed *"3 counter(s) excluded"* where the population clause counted five: two of the five
live in tools that hold no lossy build at all, and the per-tool filter was narrowing the unfiltered
report as well. `--check` was right throughout — the clause reads `accumulators()` and not the
listing — so nothing here was red, and no mutant of the derivation could have shown it. It was found
by reading the output. The fix is one line, the round-five mutant that restores the narrowing is
killed, and the lesson is the one `docs/agents/testing-instruments.md` already states from the other
side: a figure no test asserts is a figure nothing can tell from a wrong one.

Two things are measured here and deliberately left:

**The typed half is 64 rows and it is typed.** `KEYED` names, per group, which table the join keys
over — and the population it is checked against is derived, so a new join fails until someone
resolves it. What is *not* derived is the resolution itself: nothing computes that
`_read_tsv(EFFECTS)` is `command-effects.tsv`. That could be done by evaluating each iterable
expression in its module's namespace, which would import 28 tool modules into a `--check` that
currently imports one, and would answer *"whatever that expression evaluates to today"* where the
table wants naming. The trade is recorded rather than taken.

**Four groups have no committed table to check**, each with its reason at the entry:
`menupopup.drive_fiji_dropdowns` (`line`), `qt_origins.predict` (`live` — PyFiji's own QMenus),
and `write_census.control` and `write_census.write_env` (`run` — a run's own tables, which
`write_census` itself says are not committed and why). #192's last acceptance criterion asked for
exactly that answer where the key cannot be judged for free, rather than for a guess.

**`tests/` and `src/` are out of this population.** The shape is there too — a test that joins
wrongly is a false green rather than a wrong cell — and the ticket's subject is *"a tool builds a
lookup"*. Widening it is a separate reading with a separate population, and it is not smuggled in
under a pin that says `tools/`.
