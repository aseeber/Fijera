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

## 10. The read side: a join that misses writes a default, and a default can be a claim (#227)

Everything above is the **build** side — whether the dict lost a row. §5 already says that is not
the whole of it: #165's three visibly wrong rows were wrong because the lookup found *nothing at
all*, and no uniqueness check can see a miss.
[#227](https://github.com/aseeber/PyFiji/issues/227) took the read side, and it is three shapes.
Derived over `tools/` by `join_keys.reads()`, and pinned in `READS`:

| shape | reads | a miss becomes |
| --- | --- | --- |
| `d[k]` | 92 | a `KeyError` — the safe spelling, and the ratio is why it is worth counting |
| `d.get(k)` | 25 | `None`, and a branch |
| `d.get(k, <default>)` | 12 over 11 groups | a **value**, and a value printed or written is a claim |

### The ticket's own table and the ticket's own query were not the same population

#227's method sentence puts a dict *"passed as a parameter"* outside its lower bound. Its table
then lists three sites in `tools/menupopup.py` as three of its eight defaults — which are reached
exactly that way: `sizes` is built in `drive_fiji_dropdowns` and handed to three siblings. The
table was read by eye and the count by query, and they overlapped on four of eight. So `reads()`
follows a lossily-built dict **one hop**, through a call argument into the callee's parameter.

One hop is the tree's depth rather than a limit picked to make a number work, and that is
measured, not asserted: of the 11 lossy dicts handed to a call their module does not define,
**all 11 go to `len`, `set` or `sorted`** and none to a user-defined function. `escapes()` derives
that residue and `READS` pins it, so a second hop arriving tomorrow is a finding.

The ticket's opening figure was 181/21/8 over 19 tools, a grep. Derived it is 92/25/12 over 22 —
**smaller on the safe shape and bigger on both dangerous ones**, which is the opposite direction
from §2's 88-against-23 and worth saying plainly: this tree's `d[k]` reads were over-counted and
its `.get`s under-counted. No relaxation of the derivation reproduces 181 (name-only matching
gives 108, counting writes as reads 101, both together 117), so the grep was reading something
wider than *"a dict a lossy build produced"*, and that residue is not accounted for here.

### The unit is the site, not the pair — and the measurement is what decides it

§2's trade is recorded again one column over. A miss is a property of the **pair** of tables, and
§9 declined the pair because the site names one iterable while the keys come from somewhere else.
That is true of the general read: **23 of the 37 `.get`s key on a local**, and finding where it
came from is dataflow. It is not true of the ones that can lie:

* **six** of the twelve defaults key on a **literal**, where "the set difference in both
  directions" degenerates to one membership question — cheaper than a difference and strictly
  stronger, because it names the row rather than counting a gap;
* **two** join two committed tables, and both differences are free;
* **four** have no committed table on the joined side at all — which is the `run`/`line` answer
  `KEYED` was already giving for the same builds.

So `MISSES` is a column on `KEYED` and not a second table beside it. It inherits each default's
joined side from the build's own group, and `test_every_reads_build_resolves_to_a_keyed_group`
asserts that inheritance is total — **all 129 reads**. A second table of pairs would have been a
second answer to the same question, which is what §5 is about.

### Which defaults are claims: six of twelve, and `fires` is not the same as safe

`MISS_KINDS` is closed, the way `empty_cells.SUBS` is closed and for the same reason — it is what
stops a verdict becoming free text. It borrows `empty_cells`' line, *absent rather than empty*,
for a lookup instead of a cell:

* **`fires`** (5) — the miss cannot be silent, because a clause in the same seam complains. Each
  entry names *which* clause, per #237: a miss caught by the assertion next door is caught, and
  crediting the site for it is how an oracle ends up pointed one subject over.
* **`named`** (1) — the default is a distinct value carried into the output *as* a miss.
* **`claim`** (6) — the default is indistinguishable from a measured answer.

The `named` one is the one to read twice. `pane_tier`'s
`iface_of.get(r["label"], "(not in the inventory)")` cannot mislead a reader about any row it
touches, and if the join broke *entirely* the pane would print a full column of the string and
stay green, because nothing was watching the **rate**. It misses **2 of 424** and both are the
harness's own controls (`<no command>`, `<unrecognised command>`), so the pair is pinned.

And three of the five `fires` verdicts hold only by luck of a neighbouring value.
`window_census`'s two read `first.get((label, "1"), {}).get("moved", "")`, which fires at :308
because `alive not in ""` is true — that is, because `CONTAMINATION[1]` is a **non-empty string**.
Empty the ruling's own term and the same miss goes silent. §4's `by_label` column, one layer
along: the site is not safe, it is unexercised in the direction that would hurt. (It named §4's
second item by position until [#216](https://github.com/aseeber/PyFiji/issues/216); §4 is a
table and has never held a bulleted list at all, so the ordinal was counting inside something
that is not there. Quoting the old spelling here would put it back — `bullet_citations` reads
this file.)

### One removed, five named, and why the split is not laziness

`zproject_survey.check`'s `by_digest.get(d, "?")` was **removed**. A `"?"` never equals a filename,
so a plane `slice-reference.tsv` does not hold lowered the printed `agree` by exactly as much as a
plane it names *differently*, and *"names N/17 slices identically (cross-check, neither reference
judging the other)"* read as two references disagreeing when the truth was that the join found
nothing. It reads `.get(d)` now and counts the `None`s apart.

**It missed 0 of 17 the day it was removed**, which is the whole reason it had to be found by
reading: the default had never once been taken, so no run could have gone wrong and shown it.
Unexercised rather than safe — §4's distinction, again. `REMOVED` keeps the measurement after the
fix, exactly as `NOT_A_KEY` keeps a collision's after its site is re-keyed, and `revived:` fires if
somebody writes that default back.

The other five claims are **named and pinned rather than fixed**, and the reason is the same for
all of them: three are in the drop-down sweep, which holds the `desktop` lock, and two are in
`mechanism_reach`, where the fix is a new clause in *that* tool's seam and therefore a plant in
*that* tool's test module. What naming buys is not nothing — it is the difference between a claim
no ratchet can see and a claim `--check` goes red about — but it is not the fix, and the two
`mechanism_reach` sites are a real follow-up ticket: a missing `partial` or `guarded` empties
`worse` and the clause at :1288 goes quiet, reading as though the comparison *held*.

### `tests/` and `src/` stay out, and now for a measured reason

§9's last paragraph declined them as *"a separate reading with a separate population"*. #227 took
that reading. `tests/` holds **303** of these reads and **301 of them are `d[k]`** — whose miss is
a `KeyError`, which in a test is the assertion failing, i.e. working. Two are `d.get(k)` and
**zero are `d.get(k, <default>)`**: the dangerous shape has an empty population there, so there is
nothing for `MISSES` to rule. `src/pyfiji/ij1/` holds **none of any shape**, because nothing there
reads a committed table. Both are asserted, so the ruling's own basis fails if it stops being true.

There is a second reason and it is worth naming, because it would have been the *wrong* reason on
its own: widening the corpus to `tests/` would put `tests/test_join_keys.py`'s own planted
fixtures into it. That is `PROMPT.md`'s self-sweep trap, which caught `prose_pins` and
`range_citations` in consecutive tickets. It does not bite here — this scanner walks the **AST**,
so a `.get(k, {})` spelled inside the `PLANTED_READS` string literal is a `Constant` and not a
call — and the property is structural rather than an exemption: the fixtures *cannot* be their own
hit even if the corpus widens. But a measurement declined it first.
