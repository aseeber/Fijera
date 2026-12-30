# How this repo tests its own instruments

> **Historical note:** The standing meta-ratchet scripts (`tools/check_sweep.py`, `tools/check_clauses.py`, `tools/join_keys.py`, `tools/caution_numbers.py`, `tools/bullet_citations.py`, `tools/prose_pins.py`, and `tools/line_citations.py`) have been retired and removed. `scripts/exec/batch-gate` now runs `pytest` and `tools/redaction_sweep.py --check`, and `scripts/exec/pins-check` runs the surviving census checks (`tools/port_barrier.py --check` and `tools/silent_arms.py --check`). The design notes below are retained for historical context.

`docs/agents/measuring.md` is about measuring Fiji. This file is about the other direction: an
instrument in `tools/` that publishes a committed asset and gates it with `--check` is itself code
nobody measured, and **60 tools here take `--check`** -- read that off `check_clauses`' own census, which partitions them, because this sentence said 45 while the tree held 46 and [#182](https://github.com/aseeber/PyFiji/issues/182) found it while adding the 47th; [#186](https://github.com/aseeber/PyFiji/issues/186) added the 48th, [#188](https://github.com/aseeber/PyFiji/issues/188) the 49th, [#189](https://github.com/aseeber/PyFiji/issues/189) the 50th, [#192](https://github.com/aseeber/PyFiji/issues/192) the 51st, [#196](https://github.com/aseeber/PyFiji/issues/196) the 52nd, [#220](https://github.com/aseeber/PyFiji/issues/220) the 53rd, [#193](https://github.com/aseeber/PyFiji/issues/193) the 54th (`port_barrier`), [#199](https://github.com/aseeber/PyFiji/issues/199) the 55th (`scijava_index`), [#241](https://github.com/aseeber/PyFiji/issues/241) the 56th (`prose_pins`), [#235](https://github.com/aseeber/PyFiji/issues/235) the 57th (`range_citations`) [#216](https://github.com/aseeber/PyFiji/issues/216) the 58th (`bullet_citations`), [#195](https://github.com/aseeber/PyFiji/issues/195) the 59th (`silent_arms`) and [#211](https://github.com/aseeber/PyFiji/issues/211) the 60th (`clipboard_fidelity`), and it was stale every time before the ticket that added it noticed -- except at #193, #199, #241, #235, #216, #195 and #211, which each found the written figure matching the derived one, seven in a row, and that run is the reason to think the reading is the practice rather than the luck. **`prose_pins` is the instrument for the class of claim those three kept getting right by hand**, which is worth noticing: this sentence is not one of the claims it checks, because its number sits beside no symbol — and that is why the figure written here was **47** while the tool derived 48, found by #213 running it over an unrelated edit. It is still no argument for writing the next one down — #196 read it as **31**, which is what a ticket costed from a hand count three weeks old. **There are now two standing
instruments over that population and they ask different questions**, which is the split worth
knowing before reaching for either:

| | asks | costs |
| --- | --- | --- |
| `tools/check_sweep.py --check` | does every `--check` **run**, and is each one what its tool declared? | ~2 min |
| `tools/check_clauses.py --check` | can this repo's tests tell each `check()` clause from being **deleted**? | ~6 min |

A tool can be green in the second and never have been run at all, which is
[#168](https://github.com/aseeber/PyFiji/issues/168) — a `--check` red for three weeks that
nothing enumerated. It can be green in the first and check nothing, which is
[#156](https://github.com/aseeber/PyFiji/issues/156)'s eleven deletable clauses. Neither
subsumes the other and both are cheap next to the thing they replace.

Two more things live here — the standing
instrument that checks one specific property, and the rules a mutation pass has to obey, which had
been re-derived by hand twenty-six times before anybody wrote them down.

Decided by [#180](https://github.com/aseeber/PyFiji/issues/180) and
[#196](https://github.com/aseeber/PyFiji/issues/196).

## The population, and what a tool that cannot answer declares

`tools/check_sweep.py` derives the population from the tree — every `tools/*.py` whose source
contains the literal `"--check"` — and **runs each one**. A tool joins the sweep by existing,
so #168's failure cannot recur by omission.

Almost every tool answers a bare `--check` green. The ones that cannot declare it **beside
themselves**, in one module-level string from a closed vocabulary:

```python
#: `tools/check_sweep.py` reads this (#196).
BARE_CHECK = "needs: --ijpath <install>"
```

| kind | claims | the sweep expects |
| --- | --- | --- |
| `needs: <what to pass>` | a bare `--check` has nothing to compare against | a non-zero exit with no traceback |
| `slow: <cost and why>` | green, and expensive enough to be opt-in | not run without `--slow`, and said so |

**A third kind, `reading: <why>`, was retired by
[#229](https://github.com/aseeber/PyFiji/issues/229).** It claimed that a tool's non-zero exit
was a reading rather than a gate, and the sweep expected red. `menutree` was the only tool that
ever declared it — saying its Qt comparison tracked map #140's backlog — and #229 ran both arms
and measured that premise false: the comparison is install-gated, `--check --ijpath` is green
over all 115 popups, and the standing red tracked the absent install. With the declaration gone
nothing wrote the word, `check_sweep`'s own `dead-kind` clause fired, and the kind left
`VOCABULARY` in the same commit. **Prefer a `DECLINES` entry to a standing red.** A red that is
red whatever the run reads carries no bit, and this one hid a green for as long as the only
thing invoking the command was a test with the derivation stubbed out.

**Disagreement is a finding in both directions.** A tool that declared `needs:` and then answered
green has a stale declaration; a tool that declares nothing and is red is #168 arriving on its
first sweep. A traceback is nobody's declaration and fires its own clause whatever the tool said.
`fiji_locks.declared_but_not_needed()` is the shape; what is different is that the declaration
sits with the tool rather than in a list inside the sweeper, which is what
[#161](https://github.com/aseeber/PyFiji/issues/161) found excluding the two files it was written
to describe.

## A check that exits 0 while declining to compare

`BARE_CHECK` says what a **non-zero exit** means. A different thing can go wrong in a green one:
the check started, ran, and **skipped a comparison** while reporting success.
[#228](https://github.com/aseeber/PyFiji/issues/228) settled it, and settled it *against* the
obvious answer — these must **not** exit non-zero. An exit code carries one bit and the reader
needs two things: which comparison, and what would restore it. Turning them red would also have
cost each one a `reading:` declaration, converting a live gate into a standing red — and #229,
named here as the worked example of what a standing red hides, resolved as one: the red hid a
green, and both the declaration and the kind are gone.

So the **run** says it, in one line the sweep reads off the child's own output, and the tool
declares the same tags beside itself:

```python
DECLINED samples: not run — pass --fiji-dir to compare (an omission, not a pass)

#: `tools/check_sweep.py` reads this (#228).
DECLINES = ("samples: the install's own samples/ against this table -- pass --fiji-dir",)
```

**The definition is `samples_survey`'s own sentence**: a comparison this run could have made and
did not, because something it needs was not supplied — and it can name what would restore it.
*Pass `--fiji-dir` to compare* is an omission a reader can undo, and that is the line, because it
is the one a machine can act on. #196 quoted that sentence as the vocabulary the others wanted;
the reusable part turns out to be the **restorer**, not the parenthesis.

Three clauses gate it, and the middle one is why this is not a table:

| clause | fires when |
| --- | --- |
| `undeclined:` | a run printed a tag its tool does not declare — #168's shape for this class |
| `unprintable:` | a tag is declared and `DECLINED <tag>` is nowhere in the tool's source |
| `decline-shape:` | an entry with no tag or no restorer, which is not a declaration |

`unprintable:` is the second direction asked the only way that is answerable. *Did this run
print it* depends on the machine — `mechanism_reach`'s decline fires only where the gitignored
`build/ij1src` is absent — so gating on it would make the sweep's verdict a property of an
untracked directory, which is #180's worktree finding from the other side. *Can this tool print
it at all* has no such dependence. What "did it fire here" gets instead is a census in the
report, derived from the runs, which lists the declared-and-silent tags rather than dropping
them.

**#228 named three tools and measured six, and one of the three was not in the class.** The
three came off one sweep's `tail` column; running every `--check` and reading the whole of each
output found `bridge_rows`, `command_survey` and `menutree` too, and ruled `url_open_survey`
out — its `NOTE independent copy: none` names an absence no argument restores, so it is a
standing caveat and belongs with the tools that print *"NOT checked, and not checkable by any
query"*. **Do not give a `DECLINES` to a tool that declines nothing**: the census is worth
having only while it is short and every line of it is actionable.

**Do not exclude the Fiji-side instruments from a check sweep.** #196 was raised saying a sweep
should skip them by asking `fiji_locks.py --census`. The lock is a property of a **file** and
`--check` is an **arm**: seven lock-holding `tools/*.py` take `--check`, five are an offline
comparison against a committed table, one refuses for an install, and the seventh was the red
one — `menutree`, green since #229 gated its comparison on the install it needs. And
`tests/test_launch_provenance.py` already drives `launch_forms --check` as a subprocess, so the
exclusion skips an instrument the suite is running. `fiji_locks` is still the right question for
scheduling a **launch**.

**A `--check` driven with its derivation stubbed is not a green `--check`**, and it is a fourth
shape beside the failure mode below. `tests/test_menu_geometry.py` asserts
`menutree.main(["--check"]) == 0` with `report_check`, `tree_for`, `predict` and `pyfiji_popups`
all monkeypatched — correct for what it tests, and its docstring says so. The real command
exited 1 for months and nothing saw it, because that test was the only thing invoking it.
`check_sweep --check` is what sees it now, and [#229](https://github.com/aseeber/PyFiji/issues/229)
is what the seeing was worth: run for the first time, the exit-1 turned out to be a comparison
with no install rather than a defect, and the command is green with one. **The cost of a stubbed
check is not that a defect hides in it — it is that nothing about it is known in either
direction**. This one was wrong in the *un*flattering direction, which is why nobody looked:
a red that says the subject is worse than it is reads as honest right up until somebody runs it.

## The failure mode, and it is not weak tests

A `check()` prints a list of complaints and exits non-zero. A test that asserts the non-zero exit
**cannot tell one clause from another**: a planted fault trips *a* clause, and the suite reports
success at catching it. Both mutation passes that have gone looking found this, in two unrelated
tools, and neither tool's suite was weak by any other reading — both green, both with per-clause
intent in their docstrings:

| ticket | tool | first run | what survived |
| --- | --- | --- | --- |
| [#156](https://github.com/aseeber/PyFiji/issues/156) | `tools/outside_jvm.py` | 28 mutants, 13 killed | eleven `check()` clauses individually deletable with the suite green; the missing-arm clause **unreachable**, because `build()` raised first; the tier ratchet satisfied by a different clause |
| [#157](https://github.com/aseeber/PyFiji/issues/157) | `tools/macro_fork.py` | 18 mutants, 11 killed | the new basis clause deletable, because the suite asserts the same numbers *off the asset*; three parameter-parser branches; a regex word boundary |

The fix in both cases was the same and it is the house style now: **make the complaint
addressable**. Split the list out into `findings()` so a test can read it, open every string with a
short tag, and give each clause a test that plants a fault **only it** catches, asserting the tag
rather than the exit code. `tools/outside_jvm.py` and `tests/test_outside_jvm.py` are the worked
pair; `tags()` there is four lines.

```python
def tags() -> set[str]:
    return {f.split(":", 1)[0] for f in oj.findings()}

assert tags() == {"spare"}          # this clause, alone, and no other
```

### Keep the defect's mechanism behind a name, so a test can put it back

A fix that removes a defect removes the evidence that it was one. That is usually fine — the
planted case stands in for it — but not where the finding **is** what the defect did, and least of
all where two defects masked each other and the claim is that either alone leaves the answer
wrong. A planted class cannot say that: it says what the tool does now.

[#225](https://github.com/aseeber/PyFiji/issues/225) is the worked case, and the whole trick is a
naming decision taken before the fix rather than after it. Its two defects were a span rule and a
branch reader, and both were extracted to a named module-level function — `_walk_spans` and
`_branch_opener` — rather than inlined into the walk. The test then restores each with the house
`try/finally` attribute swap and asserts the site goes back to `structural` under either:

```python
mfk._walk_spans = lambda ls: [(n, lo, hi) for n, (lo, hi) in mfk._methods(ls).items()]
assert "helper" in mfk.arg_reach(both)[1], "the collapse alone is still enough"
```

The same handle then pays twice, because a counterfactual anybody *quoted* becomes one anybody can
**run**: #190 had priced the per-signature walk at 802 summed `|structural|` and that figure was
prose for two tickets. Restoring the union lands on 802 exactly, and
`tests/test_macro_fork.py::test_every_declaration_edge_in_the_tree_is_the_line_s_own_name` is
where that stopped being a sentence and became an assertion — it walks all four models and pins
each. Extract before you fix, and prefer one more small function over one more paragraph.

### A pinned count of a limit can be a count of something looser than the limit

A pin is a ratchet on the number, not on the reading behind it, and the reading is where a census
of *what a tool cannot do* goes wrong. If the census is cheaper than the tool — and it usually is,
because that is why it is a census — the population it names can be strictly bigger than the one
the tool is actually blind to, and nothing about a stable number says so.

[#212](https://github.com/aseeber/PyFiji/issues/212) is the worked case.
`macro_fork.GUARD_SHAPES["outside_owner"]` had said **23** for three tickets: dispatch tests in
methods where the statement walk computed no guard. It was measured, pinned, printed in the report
under `THE LIMIT`, and quoted in two documents and a ticket body. The census reads every line
against a **class-wide** pattern, so it could not tell a class's stored field from a helper's own
parameter that happened to share its name — and **12 of the 23 were the field and 11 were another
variable**, one of them a `for (String arg: moreColors)` loop variable in a static helper. Half the
limit was closable in a dozen lines and the other half was never the same defect.

Two rules fall out of it, and both cost about an hour:

* **Derive the population as a list before you pin its size.** A count cannot say that its members
  are two different things; a list with a `(class, method, line, what)` per member says it on
  sight. `outside_owner_tests()` and `--outside` are that list, and building it *is* what found the
  split — nobody re-read the 23, the report printed them next to each other.
* **A residue owes a ruling per member, and `--check` should go red in both directions.** An entry
  with no ruling is a reading nobody has done; a ruling naming a member that has left the residue is
  a ruling about a line nobody can find. `NAME_SCOPE_RULINGS` plus its two clauses is the shape, and
  it is the same move `check_sweep`'s `dead-kind` makes for a retired vocabulary word.

And the corollary for the change itself: when the fix moves **no** committed cell, the thing to pin
is not the movement but the **size of the region the fix covers**. `OUTSIDE_SHARE` derives 222 of
478 sites and 200 of 585 attributions in the widened region, which is what tells a later reader that
the old reading was kept correct by where ij1 happens to put its tests rather than by the walk.
`measuring.md`'s *if no specimen exercises the branch it is decoration* is about the branch, and a
branch with 200 specimens and no failing one is a different finding from a branch with none.

### A narrowing the corpus holds no near miss for is deletable, and one planted tree kills them all

A scan over a fixed corpus is a pile of narrowings — a lookbehind, a word boundary, a line anchor,
a required paren — and **the corpus decides which of them anything can see**. Where the real tree
happens to contain no near miss for a narrowing, that narrowing is individually deletable with the
whole module green, and neither `--check` nor `check_clauses` can say so: the clause still fires,
the count still lands, the asset still matches. Only a mutation pass finds it, and it finds it as a
*run* rather than as one case.

[#219](https://github.com/aseeber/PyFiji/issues/219) is the worked measurement. 17 hand-authored
mutants over `interlaunch.py`'s four new scans, first pass **10 killed and 7 survived**, and
**five of the seven were the same shape** — the write pattern's `(?<![.\w$])`, the qualified
escape's trailing `\b`, the static-import scan's `^\s*`, the loader scan's `\(`, and a guard
compared by `==` rather than containment. Every one is load-bearing on some tree; none is
load-bearing on 1.54p, because ij1 contains no `myprops.clear()`, no `Prefs.propsTable`, no
commented-out import and no guard quoted in a comment.

The fix is **one fixture, not five**: a `planted_tree()` helper writing a three-file corpus where
each line is one near miss, and one test asserting all four scans over it. Second pass is 16 of 17.
Two things generalise:

* **Write the fixture as a corpus, not as a case.** The narrowings share a subject, so they share a
  plant; five separate monkeypatched regexes would have cost five tests and tested the patterns
  rather than the scans.
* **The survivor list is the design review.** Seven survivors read as "the tests are thin"; sorting
  them found that six of the seven were about *what the scan refuses* and only one about what it
  accepts, which is where a scan's defects live. The one genuinely equivalent mutant is recorded
  beside the code with its reason, per #157's rule.

### A recorded timing is not a measurement, and the half of a trade that can be checked is not the timing

A derivation that skips part of its input on a **measured trade** carries two very different claims
in one paragraph, and only one of them rots. *"Sweeping all 576 jars costs 1323 ms against 13 ms for
the two directory roots, and buys exactly one further row"* — the row is an answer and it stayed
true; the milliseconds are a fact about a disk on a day, and when
[#238](https://github.com/aseeber/PyFiji/issues/238) re-took them the same sweep over the same jars
priced at about **770 ms**. Not because the tree moved — that 576 is `rglob`'s 579 less `retro/`'s
three, the same install — so the gap is a cold cache, a busier machine, another disk, and it is
**not recoverable**. Which is the point: nobody could tell whether the exemption was still paying
for itself, and it was not. The pre-test the repo had already measured twice elsewhere answered the
same question in about 240 ms.

Three things generalise, and the first is the one that costs:

* **An exemption justified by a timing has no oracle and therefore no expiry.** Every other claim
  here goes red when it stops being true. A recorded duration goes quietly wrong, and the thing it
  is holding out of reach — here, one row of 106 — stays out of reach on its authority. Where a
  trade gates coverage, give the measurement a **flag** that re-takes it (`--jar-sweep`), so the
  paragraph is reproducible rather than remembered.
* **Split the trade and check the half that can be checked.** The timings cannot be asserted; that
  the fast reader and the slow reader **name the same answer** can be, jar for jar and member for
  member, and that is what makes a pre-test safe rather than merely quick. `--jar-sweep`'s exit code
  is that comparison and nothing else.
* **A pre-test is licensed by an asymmetry, so name the asymmetry, not the speed.** A zip stores
  every member name literally, so a substring test over a jar's bytes can produce a false positive
  and *cannot* produce a false negative — the false positive costs one zip open and a false negative
  would silently drop a row. Which means the needle must never be narrowed independently of the
  prefix the reader anchors: both are one constant, and the test that guards it **moves the
  constant** rather than reading the source for it, because a source-text assertion cannot tell a
  literal from a constant when the two are equal.

The mutation pass is where the corpus gap showed: `fh.read(4096)` instead of `fh.read()` survived
the whole subset, because every real jar on this install answers within its first few kilobytes.
That is the *narrowing the corpus holds no near miss for* shape from the section above, and the fix
was again one planted fixture — a jar with 64 KB of stored padding ahead of its `scripts/` member.

### A `CLAIMS` pin covers one docstring, and every other docstring in the file looks the same

The rule `caution_numbers` established is *the pin is the phrase, not the number*: a claim naming a
value inside its own sentence carries its own oracle, so the test asserts the sentence and not
`str(value) in docstring`. Sound, and it has a blind spot with a name —
`test_every_figure_this_tool_writes_down_is_its_own_output` reads `module.__doc__`, and **a
function's docstring in the same module is not in that string**.

[#218](https://github.com/aseeber/PyFiji/issues/218) found what that costs. `tag_lines`' own
docstring stated the population it derives as *seventeen numbers, eleven of them a defined ordinal*
and the file held **20 and 14** on the day the sentence was written — wrong on arrival, invisible
for six days, in the same commit that pinned the same two figures correctly a hundred lines above.
Nothing was wrong with the pinning rule; the sentence was simply outside every reader the tool had.

So when a tool carries a `CLAIMS`-style table, two things:

* **Figures belong in the pinned docstring.** If a function's docstring wants to state one, state it
  as a *dated* reading — a historical value cannot rot, which is the same exemption `CLAIMS`' own
  comment already grants *"#142 read 73 and #147 read 80"*.
* **A pin at a constant zero is a `findings()` clause wearing a pin's clothes.** When the population
  a pin measures is emptied on purpose, retire the pin and let a clause hold the emptiness — the
  ratchet then reports the number's *return* rather than its movement, and it says which line it
  came back on. Same rule as deleting a census rather than emptying it, one level out.

### A worked example that teaches you to discount evidence outlives one that teaches a finding

[#217](https://github.com/aseeber/PyFiji/issues/217) paid off `line_citations.DRIFT_DEBT` and the
sharpest thing it found was not in the debt. `docs/wayfinder/the-drifting-citation.md` §5 had
carried, since #182, a worked example of *how to discount a row of the weak oracle's report*:
`menus.add_item {8: 3}` is a collision on `add(`, not a slip. It was still the advice #217's own
issue body gave. Every citation in `menus.add_item` was eight to twelve lines early.

**Two kinds of worked example, and they do not decay at the same rate.** One says *here is a
defect and here is how I found it* — a reader who accepts it goes and looks, and looking is what
refutes it if it is wrong. The other says *here is a thing that looks like a defect and is not* —
a reader who accepts it **stops looking**, and nothing downstream will ever contradict them. The
second kind is load bearing in a way the first is not, and it is the one to re-take first.

Two operational rules fall out, and neither is specific to citations:

* **Re-take the discounting examples on a schedule, not the confirming ones.** They are the
  sentences with no natural refuter. This sits beside #218's *date an absence before crediting a
  ruling with it* and #238's *date a timing before you trust the exemption it buys*: all three are
  a claim that something is **not** a problem, held up by nothing that can go red.
* **A reading held in prose across several tickets wants deriving.** §5's three shapes had been a
  skill applied by hand to a histogram since #182; #217 turned them into `shape_of`. The
  derivation did not itself find the defect — it refused the label. Where the prose said
  *coincidence*, the classifier put `add_item` in the bucket that means **nobody has read this**,
  and that is what sent somebody to `Menus.java`. A derivation's first payment is usually not an
  answer but a withheld one, and the cost here was a twenty-line function against a skill four
  tickets had spent re-acquiring. *A reading nobody can re-derive is not a finding, it is a
  memory.*

The mechanism underneath is worth naming too, because it is not about examples at all.
`add_item`'s histogram was `{0: 1, 8: 3, None: 2}` and the `0` was the collision — a weak oracle's
false positive that lands **home** rather than elsewhere. Every warning in §5 is about a collision
inventing a disagreement. This one hid one, and the reading built to be sceptical of the three
agreeing rows had no scepticism left over for the one row that agreed. **When an instrument is
loose, ask what its looseness does in the agreeing direction too.**

### A comparison closed over its own derivation is a decline that never declared itself

`CONTEXT.md`'s hundred-and-fourteenth caution says *a comparison whose two sides come from one
file is not a comparison*. [#197](https://github.com/aseeber/PyFiji/issues/197) found 62 of them
in tests and [#237](https://github.com/aseeber/PyFiji/issues/237) censused the rest of the tree.
The sharpest of the three it confirmed is **not a test**: `command_survey.py --pane pyfiji
--check --ijpath` had been green over 106 of its 1077 leaves for eleven tickets, because the
subject reaches the reference's own bytes through a generator —
`command-inventory.tsv` → `bridge_rows.py` → `fiji_bridge_rows.tsv` → `fiji_bridge.install` →
`MainWindow`. Relabelling one row in the inventory and regenerating left the pane at exit 0 with
PyFiji drawing a label no Fiji menu has.

Three things generalise, and the first is the framing that makes the other two follow.

* **It is the same failure #228 named, arriving from the other side.** A `DECLINED` line says
  *this run could have made a comparison and did not, and here is what would restore it*. A
  closed comparison says nothing, because it believes it made one. So the fix is not a new kind
  of check: it is a `DECLINES` entry for the arm where no second side exists, plus the real
  comparison for the arm where one does. `check_sweep`'s `undeclined:`/`unprintable:` pair then
  polices it, and the exit code stops carrying two different meanings.
* **Generating an asset from a reference is what makes the generator trustworthy and what closes
  the loop, and those are the same fact.** `bridge_rows --check` holds its table byte-identical to
  what the inventory implies — correct, and the reason the pane's two sides could never disagree.
  **Wherever a committed artifact is derived from another committed artifact, every downstream
  comparison against the second one is vacuous for the derived rows.** Ask it of a generator
  before adding a check that reads its output.
* **The second opinion is usually already built.** Both readers #237 wired in existed and were
  already ratcheted — against the *table*, by `bridge_rows --check --ijpath`. Nothing had asked
  them about the rows the application **draws**, which is a different subject, because `install`
  skips a row whose parent submenu is absent. *An oracle that exists and is pointed at the
  neighbouring subject reads exactly like an oracle that is missing.*

**A perturbation that comes back red is not yet evidence the comparison is open.** The first
attempt at #237's second proof moved the row to a submenu with no other bridge rows; the
generator's own count ratchet refused to regenerate, the stale table kept drawing the row where it
was, and a *different* assertion fired. Read which one went red before crediting it.

### The declaration ratchet, and where it stops being decidable

The open question #237 was raised to settle is whether the census could become standing in
[#192](https://github.com/aseeber/PyFiji/issues/192)'s shape — walk the AST, find every assertion,
refuse to pass until somebody declares what each side's ultimate source is. **The ruling is no,
and the line is decidability rather than cost.**

`join_keys` works because *"is this column a key in that table under this row filter"* is
answerable **from the table**: a wrong declaration goes red on its own. *"What is this side's
ultimate source"* is whole-program provenance across a generator, a committed file and a GUI
boot, and nothing can check the declaration — so a ratchet of 77 rulings is green the moment the
77 exist. That is #212's residue with only one of its two directions, and it is the failure #214
named one level out: a count is honest only where every member is owed the same thing, and here
no member is owed anything checkable.

The arithmetic says the same. The mechanical pass raised **77 hits** needing hand reading, which
raised **9 candidates**, of which perturbation confirmed **3** — and three of the six refuted
looked stronger than the three that survived. #197 had already measured the same rate one ticket
earlier: seven claims to independent refuters, **six refuted**, and *"what settled each was a
perturbation, not a re-read"*. **Before proposing a declaration ratchet, ask what makes a
declaration wrong, and whether anything but a human can notice.**

What goes standing instead is the **positive control**, one per comparison you care about: plant
the fault, assert the run goes red, and assert *which* clause went red. Its oracle is an exit code.
The idiom predates the ruling in three places — `tests/test_bridge_rows.py`'s two hand-edit cases
and `test_the_comparison_fails_on_a_dropped_row_an_invented_one_and_a_swap`, whose docstring is
the sentence to reuse: *"a comparison whose green tick has never been earned is `measuring.md`'s
filter-that-became-a-silence"*.

## The standing check: `tools/check_clauses.py`

Run it per tool while you work, and let `--check` gate the population:

```
python tools/check_clauses.py --tool macro_fork   # every clause, named, fires or not
python tools/check_clauses.py --check            # the ratchet over every pair
```

It asks one question — **does this clause's append ever execute while the tool's own test module
runs?** — and one direction of the answer is a proof rather than an estimate: a clause that never
executes cannot be killed by deleting it, because there is no observation for the deletion to
change. So it reports guaranteed mutation survivors, not suspects.

**Why a proxy and not the harness.** #180 priced it against real mutants, 32 of them, over the two
tools whose mutation score was already known: `outside_jvm.py` (17 clauses, all killed) and
`macro_fork.py` (15 clauses, **13 survived** deletion with all 46 tests green). The proxy agreed
**32 times out of 32**, naming exactly the 13 survivors and none of the 19 kills. Against the two
passes' own findings it scores **14 of 14** on check clauses. Cost is one instrumented run per tool
against one full suite run per clause — for `macro_fork` that is 16 s against 219 s, and the ratio
grows with the clause count.

Three things about it are worth knowing before trusting a green:

- **It cannot see a clause that fires into a `findings()` list a test then ignores.** That gap was
  measured and found empty on both known tools, but it is a gap in the argument, not a closed one.
- **It cannot see a defect in a tool's *derivation*.** #157's pass found five — three parameter
  parser branches, an exclusion that looked redundant and was not, a regex word boundary — and the
  proxy would have caught **none** of them. The score is 14 of 14 on `check()` and **0 of 5**
  everywhere else. That is the whole reason the rest of this file exists.
- **The pins were measured where `build/ij1src` is present.** A clause behind `if TREE.exists()`
  reads differently without it.

**An equivalent mutant goes in the source, next to its clause**, so the reason travels with the
thing rather than with a line number:

```python
# unfireable: a NOTE, and `hard` below excludes it from the exit code on purpose. It fires
# only where TREE is absent, and every test that reaches check() skips exactly there.
findings.append(f"NOTE no source tree at {TREE.relative_to(ROOT).as_posix()}; ...")
```

**A red test module makes its own clause verdicts unsound** and `check()` says so rather than
scoring it. #180 hit this: `settle_and_sweep` and `unreset_channel` each read one clause *hotter*
in a worktree missing their `build/` artifacts than in the real tree, because the clause fired from
the environment rather than from a test. A module red on purpose is named in `RED_ON_PURPOSE`, and
when it goes green again *that* is a finding — an exemption nothing revokes outlives its reason.

**Both of those two are at zero now** ([#213](https://github.com/aseeber/PyFiji/issues/213):
44 + 18 clauses, the largest fall this pin has recorded), and the sentence above is why that pair
was taken before the bigger three: a clause that fires from the environment and one that fires
from a test are the same observation to this proxy until some test fires it *on purpose*. Every
one of the 62 plants takes tracked bytes or a monkeypatched value — `unreset_channel`'s
`first-run` clause is planted by pointing `FIRST_RUN_DIR` at the **committed** halves rather than
at `build/cef185` — so neither tool's clause verdict moves with `build/` any more. That is read
off the tests rather than measured on a tree with `build/` deleted, which is the weaker of the two
statements and is why it is said this way.

Two things #213 hit that generalise, and neither is about tags:

- **A complaint that is a statement *about* another complaint's rows has to sit under its
  `else`.** `settle_and_sweep` said both *"the verbatim arm has no row after the chooser"* and
  *"the arm does not drive a SECOND box after the chooser"*, and an arm with no rows fires both —
  so neither was plantable alone, and the second was saying nothing the first had not. Moving it
  under the `else` made the first fireable and cost no coverage. Look for this wherever a guard
  and a comparison over the same collection are siblings.
- **Where a tool's committed asset *is* its derivation, a planted derivation fires the
  re-derivation clause too.** `unreset_channel.table()` is `trajectory()`, so doctoring the
  trajectory to plant one clause also makes the asset disagree with the halves — two tags, and
  the test can honestly assert neither. The plant has to hold `table()` at the real derivation;
  that is what `tests/test_unreset_channel.py:plant_trajectory` is for, and its docstring says so.

And one thing that is about the seam: **`findings()` is the name**, so a tool whose `findings()`
returns something else has no seam under that name however tidy it looks. `unreset_channel`'s
returned the report's titled groups, and its eighteen complaints were all still inline in
`check()` — one of the reasons it sat at 18 for as long as it did. The report generator is
`sections()` now.

### The unit is the pair, so a seam is owed where a test module already sits

[#214](https://github.com/aseeber/PyFiji/issues/214) ruled on the 28 `--check` tools that held
their complaints inline in `main()` with nothing to enumerate: **a `findings()` seam is owed to
the ones with a `tests/test_<tool>.py` beside them — 7 of the 28 — and to no others.** Not the
tool, and not the asset it publishes.

It follows from the question the proxy asks. A clause verdict is *did this append run while the
tool's own test module ran?*, so with no module there is nothing to run and a seam records
nothing. That was **measured, not predicted**: `NO_TEST_MODULE` named the two tools that had had
a seam and no test module since they were written, they hold **7 enumerable clauses** between
them, and those seven had returned **no verdict, ever**. A seam on the other 21 moves them from
one opaque count into that one. What those 21 are owed is a test module, and `NO_TEST_FIRST`
counts them as blocked rather than as ruled safe.

**Both queues are empty as of #214's close, and the emptying is the ruling working rather than
being relaxed.** The six tools in `SEAM_OWED` grew a tagged `findings()` whose pinned populations
are all injectable arguments, with a fault-planting test per tag; the two in `NO_TEST_MODULE` —
`cell_reproducibility` and `ij_fixture` — gained the half that was actually owed, a test module
importing the tool **in-process** under its bare stem. All eight came back at **0 never-firing
clauses on the first run**, which is the only thing that has ever paid this debt down. Two of the
six are the shape the ticket predicted would be expensive: `claim_audit` already had a `report()`
whose twenty prose `out.append` lines and an `audit()` appending `Finding` *objects* each sat one
rename away from the seam, and `class_census` and `jdk_decoders` each had a `check()` already —
renaming any of them would have minted dozens of clauses nothing could plant, so each kept its
name and a narrow `findings()` was added beside it. That is `settle_and_sweep.sections()`'s
precedent, taken again rather than re-argued. At #214's close 21 `--check` tools still had
neither a seam nor a pair; Wave 42 (`batch/next-42-43`) moved the 8 pure-offline ones into the
sweep at 0 never-firing clauses each, so `NO_TEST_FIRST` now counts 13.
Both tuples stay pinned, because an entry in either is still a finding — the clause tests plant
one synthetically for exactly that reason.

**The alternative to name, because it is the one the ticket itself proposed**, is *a tool grows a
seam iff some other thing reads its committed asset* — derivable, greppable, and the same move
#142 made by turning a ticket into a query. It loses on measurement, twice. It selects **25 of
the 28**, eliminating three, so it is a rubber stamp and not a filter; and **19 of those 25 have
no test module**, so most of what it selects still cannot be swept. Its discriminating half never
fires: of **205** committed `docs/wayfinder` assets only **5** are named by no tracked file
outside `tools/`, and not one of the five belongs to an inline tool — two of them belong to
`cell_reproducibility` and `ij_fixture`, which is the same pair again. And it *excludes*
`fiji_locks`, which publishes no asset at all and whose `UNMARKED` clause is what makes the lock
census complete for every unattended session that reads it before refusing the desktop.

**The generalisable half is about what a single count can say.** `INLINE_CHECK = 28` was not
wrong; it was *unable to be wrong in an interesting way*, because the two states it merged —
*owed a seam* and *not reachable yet* — move in opposite directions and a reader watching one
number cannot tell a conversion from an arrival. Splitting it into a named queue and a counted
residue costs one derived predicate and makes both transitions loud. Reach for this wherever a
pin covers a population whose members are in more than one state: **a count is honest only where
every member of it is owed the same thing.** It sits beside #218's *date an absence before
crediting a ruling with it* and #238's *date a timing before you trust the exemption it buys* —
all three are claims that something needs no action, held up by nothing that could go red.

`fiji_locks` is the worked example, and what it cost is the thing to copy: its three complaints
were three `print`s and an `int` counter, so the proxy read **zero** clauses and any one of the
three was deletable with all 29 tests green — `UNMEASURED` had no test anywhere. All three are
silent over the real tree, so `findings()` takes its three populations as arguments and a test
plants one at a time. **And one test plants through the readers instead**, passing nothing, because
#218 found that a seam which ignored its own populations would pass every injected test.

**The pass over the split scored 19/19, and two of the four it had to kill twice were in
`main()`** — `bad = []` and `return 0`. Both survived every test of the seam itself. Splitting
complaints out of `main()` does not remove wiring from `main()`, it *concentrates* it there: the
call, the print and the exit code are now the only things standing between a populated
`findings()` and a green `--check`, and a seam nothing consults reports exactly what no seam at
all reported. **Whenever you convert one of the six remaining tools, assert `main(["--check"])`
end to end in both directions** — planted and clean — and not only the seam.

## Mutation is still a practice, and here are its rules

The proxy covers `check()`. For a tool's derivation — the part that produces the committed cells —
there is no cheap proxy, and a hand-authored pass is still the only thing that has ever found one
of those defects. It is a **per-ticket** obligation, not a standing sweep: reach for it when a
ticket adds or changes a derivation, and say in the resolution what survived.

**Twenty-six of these harnesses sit untracked in `build/mutate*.py`** — 452 KB, across some
twenty-four tickets — and each generation carries its predecessors' rules forward in a docstring:
*"Rules carried from mutate15/37/59/74/76/104/108/109."* **Two of the ancestors every one of them
cites, `mutate37` and `mutate74`, are already gone from disk.** That is why the rules are here and
not there. A `git clone` carries this file; it carries none of them.

- **Check the baseline is green first.** A red baseline makes every mutant look caught. This is the
  first rule for a reason — it is also the one that bit #180 in a worktree, from the other side.
- **A timeout gets its own verdict**, so a hang does not read as slowness, and slowness does not
  read as a kill.
- **A no-op mutation is not a survivor, and a collection error is not a verdict.** Both look like
  data and neither is.
- **Restore after every mutant, and verify the restore.** A killed run leaves the mutation live on
  disk, so the next innocent command inherits it — and *a stale mutation reads as a finding*.
- **Nothing edits a target file while the run is going.** #109's lesson: editing a target test
  mid-run taints every verdict after it, in the same looks-like-success way.
- **Prefer the whole suite to a subset.** #41's caution is that a subset scores a mutant as
  surviving whenever its only witness lives outside it. Where the suite is too slow, say which
  subset was used, because the subset is part of the score.
- **Before scoring a mutant that removes a resource guard, ask what the reference asks that guard
  to refuse.** #93 crashed this desktop twice: the `new-image` reference asks ij1's memory check to
  refuse 931 GiB, which is a million one-megabyte allocations, and disarming the check meant every
  small allocation succeeded until Windows died. 128 GB does not save you. Run the bounded probe
  first and check that it is bounded. `measuring.md`'s Hazards has the full entry.
- **Record an equivalent mutant with its reason rather than pretending to kill it.** #157 had two,
  and one of them disproved a claim in the docstring it was defending: reversing a regex
  alternation cannot change an answer, because `re` backtracks out of a short alternative when the
  tail fails — so the comment saying the order stopped `arg` shadowing `argument` was wrong.

### Staging a mutation pass cheapest-first is not the subset #41 warns about

[#226](https://github.com/aseeber/PyFiji/issues/226). `tests/test_macro_fork.py` takes six and a
half minutes, and twenty-five mutants against it is over two hours — long enough that the honest
choices look like *run a subset and say so* or *do not run one*. There is a third, and it costs
nothing in accuracy:

**Stage the verdict cheapest-first, and let only a mutant that survives every stage — the whole
module included — be reported as a survivor.**

    --check          11 s     killed 18 of 25
    the fixture tests 1 s     the pure-fixture selection, no ij1 tree
    the whole module  6m40s    only for a mutant still alive after both

The rule this preserves is the one that matters: a mutant is scored `SURVIVED` only by the full
suite, so the staging can **cost time and never overstate protection**. It is the opposite of a
subset score, where a mutant survives whenever its only witness lives outside the selection. The
run went from an estimated 2h45m to about 25 minutes with the same verdicts.

Two things make it work and both are worth copying:

* **Order the stages by what they cost, not by what they cover.** `--check` re-derives the whole
  asset and diffs it against the committed digest, so it is the broadest oracle in the tool *and*
  the cheapest thing to run — 11 seconds against 400. A pass that ran the tests first would have
  spent an hour discovering the same 18 kills.
* **Report which stage killed each mutant.** `KILLED by --check` and `KILLED by module` are
  different facts: the second says the digest could not see it and a test could, which is where a
  clause is doing work no ratchet does. #214's finding — that two of four first-pass survivors were
  in `main()` rather than in the seam — is the kind of thing only the attribution shows.

The standing rule is unchanged where the suite is affordable: prefer the whole suite. This is what
to do when it is not, and it is strictly better than naming a subset.

### A pattern written for one question is not thereby right for the question you are asking it

[#226](https://github.com/aseeber/PyFiji/issues/226) needed a class's own simple name and reached
for `_CLASS_DECL`, which was already in the file, already derived, already about class declarations.
It is built for `_superclass`, so it requires an `extends` clause:

```python
_CLASS_DECL = re.compile(r"^\s*(?:public\s+|final\s+|abstract\s+)*class\s+(?P<name>\w+)"
                         r"(?:\s*<[^>]*>)?\s+extends\s+(?P<super>[\w.]+)")
```

For every row-backing class declaring no superclass it returned `None`, `constructor_seed` was
silently empty, and the new seed simply did not apply to most of the tree. **Nothing went red**,
because a missing seed is a *narrowing*: the closure got smaller, no attribution moved, the asset
stayed byte-identical and `--check` stayed green. The figures measured in that state — a summed
structural closure of 864 — were self-consistent and wrong.

What caught it was one line in a test:

```python
assert mfk._own_class(lines) == path.stem, klass    # over all 155, not over the one
```

That is the whole lesson, and it is `measuring.md`'s *prefer measuring to reading* applied to a
helper rather than to a subject: **a reused derivation owes a check against the population you are
reusing it on, not against the case that made you reach for it.** Both defects #226 found in its own
work were found this way, and the second is smaller and sharper — the same test then caught
`_CLASS_NAME` matching a javadoc line, `class to install macros in menus …`, and returning the class
name `to`. Neither would have been visible from `ij.plugin.frame.RoiManager`, which is the one class
the ticket was about and which happens to have both an `extends` clause and no such comment.

The hundred-and-forty-eighth caution is the neighbour from the bound side and the
hundred-and-forty-ninth records this one; what is specific to instruments is that the reused part
was **already ratcheted**. `_CLASS_DECL` has a passing clause, a test and a pinned population. None
of that says anything about whether it answers *your* question.

### An honest label on one row is not a measurement of how many rows are wearing it

[#227](https://github.com/aseeber/PyFiji/issues/227). `command_survey.pane_tier` reads
`iface_of.get(r["label"], "(not in the inventory)")` and prints the result as a row of a grid. The
default is *honest*: a reader who sees it learns exactly what happened to that row — the label is
not in the inventory. It is the best-behaved default in the tree and it was still hiding
something, because **nothing anywhere was watching the rate**. If the join broke entirely, every
row would take the default, the pane would print a full column of a true sentence, and `--check`
would stay green.

The generalisation is the useful half, and it is not about defaults:

> A per-row verdict that names its own failure mode is exactly as silent about the *population* of
> that failure as a verdict that lies. Both are unfalsifiable by reading one row.

So when an instrument answers "no data for this one" — a default, a `(not measured)` tier, an
`n/a` cell, a `DECLINED` line — ask **how many** and pin it. `pane_tier` misses 2 of 424 and both
are the harness's own controls, which is a fact worth a pin precisely because it is boring: the
pin's job is to stop being 2. This sits beside #218's *date an absence* and #238's *date a
timing* — three shapes of a claim that something needs no action, each previously held up by
nothing that could go red.

### A default that has never been taken cannot be found by waiting for it to go wrong

The same ticket, and the reason the six claims it found had to be read for rather than observed.
`zproject_survey` answered `by_digest.get(d, "?")`, and a `"?"` never equals a filename — so a
plane the joined table did not hold lowered a printed agreement figure by exactly as much as a
plane it *named differently*, turning a join miss into what read as a disagreement between two
references. It missed **0 of 17** the day it was removed.

That zero is the point. No run had ever taken the default, so no run could have gone wrong; the
site was **unexercised, not safe**, which is #192's own distinction about collisions arriving
again on the read side. Two consequences worth carrying:

- **A count of the harm today cannot rank these sites.** Five of the twelve defaults do fire a
  clause on a miss — and three of the five fire only because some *other* value in the comparison
  happens to be a non-empty string. Empty it and the same miss goes silent. "It would be caught"
  is a claim about a neighbouring assertion, so **name which assertion**, per #237.
- **Keep the measurement after you delete the site.** `join_keys.REMOVED` holds the pair the fixed
  default answered over, exactly as `NOT_A_KEY` holds a collision after its site is re-keyed. Fix
  the line and you delete the only evidence that the default was a claim; the next author writes
  it back with nothing to trip over, which is what the `revived:` clause is for.

### If your derivation and your hand-read table disagree, the ticket has two populations

#227's method sentence excluded dicts *"passed as a parameter"* from its count, and its table then
listed three sites that are reached only that way — so its 8 and its query's 8 overlapped on four.
Neither figure was wrong; they were answers to different questions, and nothing in the ticket said
so. **Before pinning a ticket's opening figure, re-derive it and check it against the ticket's own
list of members.** A count that agrees on the total while disagreeing on the membership is
invisible to every check that reads the total — #238's finding, arriving from the other side.

The fix was one hop of interprocedural flow, and the limit was made measurable rather than
asserted: of the lossy dicts handed to a call their module does not define, `escapes()` derives
that **all 11 go to `len`, `set` or `sorted`**. One hop is therefore the tree's depth, and a second
hop arriving tomorrow fails a pin instead of being silently skipped. *When you bound an analysis,
derive the residue the bound excludes — otherwise the bound and a bug look identical.*

### Cite the position and quote the thing, because an index is not an identifier

[#216](https://github.com/aseeber/PyFiji/issues/216) ruled on a citation form this repository
uses nineteen times: naming a list item by where it sits. **The ruling is that the form is
allowed and the ordinal may not be the whole of the claim** — the citing sentence has to carry,
within reach, a quotation or code span the item itself contains. Then the position is
navigation and the quotation is the claim, and `tools/bullet_citations.py --check` reads the
two against each other.

The reason it is a rule and not a ban is that the obvious alternative — *never cite a position,
always name the thing* — has nowhere to point when an item leads with a sentence rather than a
symbol, and inventing an anchor for it is a second unchecked pointer. The reason it is a rule
at all is that **an ordinal into a list resolves after the list moves**. A checker that
verifies the position exists would have caught none of #181's five broken citations, because
after the insertion a fourth item existed.

Two things generalise past bullets:

* **Distinguish an index from an identifier before you trust a number that looks like both.**
  `CONTEXT.md`'s caution ordinals and a list position are the same shape of reference and the
  opposite hazard: `caution_numbers --next` is `max + 1` and nothing is ever renumbered, so a
  caution ordinal *names* and inserting one moves nothing. A position *indexes*, and inserting
  above it moves every reference below. One of the two needs a checker over its citations and
  the other needs a checker over its own numbering, which is why the two instruments exist and
  why neither one covers the other's population.
* **A tool that sweeps for a spelling cannot spell it while explaining itself, and a docstring
  cannot defer to run time the way a fixture can.** `tests/test_prose_pins.py` joins its
  backtick in `tick()` and `redaction_sweep` writes its terms in halves; neither move is open
  to English prose. What is open is the **inverse word order** — write `bullet 3`, never the
  other way round — which carries the same information and cannot match. `bullet_citations`
  had ten hits in its own file on the first run and `range_citations` shipped with fourteen of
  which not one was a real defect; this is the cheap fix both wanted. Keep one worked example
  in the real word order and make it a **true** citation, so the sweep is *right* about it
  rather than skipping it.

**The trap has a fourth form and it catches the tool you are writing, not the one you wrote it
about.** #195's new file was green under `bullet_citations` for its whole life and red on the
commit that landed it, because an inline comment in `silent_arms.sites()` described *"a block
whose l-a-s-t bullet is followed by a second marker line"* — prose about source structure, read
as an unanchored citation counting from the end of a list. There is nothing wrong with the
sweep: it cannot tell that sentence from a citation, and #216 ruled that the ordinal may not be
the whole of the claim. **The sentence moves, not the sweep.** Commit your file, then re-run
*every* prose sweep — not only your own, which you have been testing all along, but the ones
whose corpus your file has just joined.

### When the ticket's own discriminator sorts everything into one bin, that is the finding

[#195](https://github.com/aseeber/PyFiji/issues/195) asked how many transcribed rows take one
arm of an unasked question in silence, and proposed the discriminator itself: *whether the same
method both names the call in prose and returns normally*. It derives — `silent_arms.arms()`
derives it, both strictly and weakly — and over the live tree the strict answer is **146 of 146
run and 0 refuse**. The marker is simply never written on a refusal, because a refusal already
has its own artefact.

The temptation at that point is to report *"the population is all of them"* and stop, and it is
the wrong move twice over. **A predicate that partitions a population into itself and the empty
set has not been shown false; it has been shown to be asking at the wrong unit.** The question
had to be re-asked one layer down, and the answer that discriminates turned out to be the
opposite polarity: `claim_audit` asks *you said you wait on X and X is built*; nothing asked
*you said X is absent and this module calls X*. One live defect, found immediately — a
docstring that had called `resetBinaryThreshold` a named absence for a whole ticket after #167
built it.

Two things generalise:

* **Keep the empty measurement and pin it.** `silent_arms` still derives and still reports the
  refusing population at zero, with a clause that fires if it moves. A measurement that
  discriminates nothing today is the thing that speaks up when it changes, and deleting it
  because it is boring is how the next reader has to re-derive it to find out it is still zero.
  Derive **both** halves where a predicate has a strict and a weak reading: 23 of the 150 sit in
  a scope that *can* reach a raise, and reporting only that number would have read as though a
  sixth of the population were covered.
* **Ask whether any two of your derived units came back identical.** None of `silent_arms`' nine
  clauses would have found it, and it is not a count error: four sites in `ij1/__init__.py` share
  one item text, because that file's module index is **column-aligned** — a name at column 4,
  its description indented under it, no blank line between entries — and the paragraph walk folds
  the whole table. **A boundary that cannot separate two claims has not lost either of them**, so
  every count stays right and nothing goes red; what is lost is which call each site is about,
  which is what every gate downstream reads. Pinned in `COLLIDING_ITEMS` with the shape that
  beats it and the direction of the error — a too-wide unit makes the gates *more* permissive, so
  a real defect there is still printed. Precision, not coverage.
* **A pin at zero owes either a live near miss or a fixture, and say which.** `silent_arms`'
  `arity` gate rejects nothing over the tree, because an earlier gate reaches its only
  candidate first. Rather than delete it or leave it unexercised, the near miss is pinned by
  name in `ARITY_NEAR_MISS` and a test asserts it is still produced **and still taken by the
  earlier gate** — so the day the earlier gate stops matching, the pin moves and somebody looks.
  This is #226's vacuous-pin rule with the cheapest honest answer to it.

### A sweep will read the correction as the defect unless it knows the strike

`silent_arms` fired on `maximum_finder.py:565` — correctly. The fix struck the old sentence and
named the ticket, which is this tree's correction idiom, and **the tool then fired on its own
fix**, because the struck text still spells the claim. The gate that resolves it (`corrected`:
the call sits inside a `~~struck~~` span in an item that cites a `#N`) was found by running the
tool over the repair rather than by designing for it, and `claim_audit.CORRECTED` had been
reading the same two marks for the same reason all along.

The rule for any new prose sweep: **before you pin your findings at zero, apply your own fix and
run it again.** A sweep whose green depends on nobody having corrected anything yet is green for
a reason that expires on the first repair — and the strike is not optional, because deleting the
sentence instead loses the reading somebody did. A strike with no ticket number is a deletion
and is deliberately *not* excused: the correction has to say who took it.

### A count that reaches zero has stopped discriminating, and a deleted mechanism reads the same

`settle_and_sweep.SIBLING_SWEEPS` counted the instruments that still disposed on their own sweep
thread. #177 pinned it at four and #210 fixed all four, so it is **0** — and at zero it is the same
number a tree with no dismisser in it at all would produce. That is the failure the *pin at zero*
rule above is about, arriving in a count rather than in a gate, and the cheapest answer is the same
one: derive what the fix *added* beside what it removed. `EDT_DISPOSES` is `{each of the five: 1}`,
so "nobody disposes on the sweep thread" is stated together with "each of them disposes on the EDT
exactly once", and a sweep that lost its hider fails the second while passing the first.

Two smaller rules fall out of the same ticket.

* **A derivation over source has to be able to see a kept defect for what it is.** #177 left the
  pre-fix branch in the harness behind `var HIDE_ON_SWEEP_THREAD = false`, *"because a fix whose
  before-state cannot be re-run is a fix nobody can re-measure"*. A predicate that grepped for a
  dispose would call the one file the whole module is about a defect, so it would have had to be
  given an exemption — and an exemption is the thing nobody re-reads. `_flag_spans` derives the
  flag instead (any `var SCREAMING_NAME = false` in that file), and the count of flagged disposes
  is pinned in its own right, so a *second* kept defect is a finding rather than a silent pass.
* **A test that plants a fault the derivation cannot see has to move both pins.** Cutting the
  helper hop to zero necessarily takes every dispose count with it, so the test that plants it
  moves `EDT_DISPOSES` and `KEPT_DEFECTS` in the same breath and asserts `closure` fires alone.
  That is the same idiom `scijava_index` needed for a synthetic table's length (#199), and it is
  what keeps *one test per clause* honest when the clauses share a derivation.

### A recipe copied on purpose owes an oracle over its copies

Five Nashorn scripts here run a modal-dialog dismisser and there is no import mechanism between
them, so the repo's answer has always been **copy with a citation** — `docs/agents/measuring.md`'s
recipe is the shared thing. #210 measured what that had actually produced: five copies and **four
spellings of `findButton`**, the one predicate deciding whether a dialog is clicked or disposed.
One trimmed the label and reached a `javax.swing.JButton`; one trimmed and did not; one did
neither; two read `getLabel`/`getText` off any component at all. The drift was invisible because
nothing had ever put the five side by side.

The ruling stands — they are still copies — with the missing half added: `button_matchers()`
normalises each copy (comments out, whitespace collapsed) and `findings()` fails when the set of
distinct spellings is not one. **If you deliberately duplicate a predicate, the duplication owes a
derivation that compares the duplicates**, and it costs about fifteen lines. The alternative is
what was there: a document saying they are the same and five files quietly disagreeing.

### A clause that reads the authored dict cannot be told from the clauses that guard it

`clipboard_fidelity` (#211) carries six rows of `ij.plugin.Clipboard` and an authored `RULINGS`
keyed on the row's `arg`. Three clauses guard that dict from both sides — `unruled` for an arg with
no entry, `spare` for an entry no row sends, `vocabulary` for a value outside the closed set — and
a fourth, `arms`, re-derives the same args out of ij1's own `Clipboard.run` and compares them.

Its first draft compared them **to `RULINGS`**, which is the wrong side, and the cost showed up
immediately: every test that plants a fault into that dict made `arms` fire beside the clause under
test, so two of the twenty-one plants came back `{"unruled", "arms"}` and `{"spare", "arms"}`
instead of a single tag. Joined to the **committed table's** args instead, `arms` is a clause about
ij1 and the other three are clauses about the ruling, and all four plant clean.

The general form is worth having, because the draft looked right: an authored table and a derived
one usually agree, so comparing to either *reads* as the same check. They fail differently. A
clause that reads the authored side fires whenever an author is wrong, which is what three other
clauses are already for; a clause that reads the derived side fires when **ij1** moves, which
nothing else here can notice. **Point a source-derived clause at the committed measurement, not at
the ruling beside it** — otherwise the tool has four clauses and three questions.

### A ratchet over a live measurement owes the value that makes it a measurement

The same tool pins a Qt reading it takes on every run: set a `QImage` into a `QMimeData`, overwrite
the source in place, read it back. Three digests, and the pin holds all three:

    set        f286dc31
    source     2a717e56      <- the source, after the overwrite
    read_back  f286dc31

Only the first and the third carry the claim — *the payload is a value copy* — and pinning only
those two is green over a probe whose overwrite silently stopped working, or that never ran one.
The `source` digest is not part of the claim at all; it is the **control**, and without it
`read_back == set` is a tautology about a variable that was never touched. The suite asserts the
inequality separately (`test_the_toolkit_is_eager_and_the_source_moved_underneath_it`) so the
reason survives the pin.

This is `measuring.md`'s *make the model reproduce the existing reference first* pointed at a live
probe rather than at a committed table: **pin what would be true if your measurement had not
happened, so a run that measured nothing is not a run that agrees.**

### An expensive measurement is still checkable, cell by cell, for the part that is arithmetic

A committed table that costs a lock to re-take gets a **presence** ratchet — every subject appears
in it — and then nothing looks again. `docs/wayfinder/session-need.tsv` had one for two tickets and
a row drifted under it; the drift was found by a ticket that happened to re-run the sweep for an
unrelated reason ([#172](https://github.com/aseeber/PyFiji/issues/172)).

**Do not ask whether the table can be re-taken. Ask which of its cells were ever a reading.**
Thirty of that table's thirty-three rows turned out to say something about the tree rather than
about the JVM:

| the cell | what re-derives it | rows |
| --- | --- | --: |
| the outcome, where a source predicate decides it before the JVM starts | `safe_to_run(repoint(src))`, a file extension, an exemption dict | 5 |
| *"none of **5** committed matched"* | `owned_tables()` | 17 |
| *"`menu_census.js`**:163**: PYFIJI_MC_RUN must be..."* | the cited line, which still has to carry that message | 8 |
| nothing — a bare `NullPointerException`, `exit 1` | the outcome vocabulary alone | 3 |

Three things make this a pattern rather than one tool's luck. **The split is per cell, not per
table**: no row here is wholly checkable and no row is wholly opaque. **The residue is counted and
printed**, because a freshness check whose coverage falls to nothing is green in exactly the way
the presence check was. And **the claim has to be named down**: this says the committed row is
still consistent with the tree, not that the JVM would answer the same way — those are two claims
and only the second costs the lock.

The row that had drifted was, of course, one of the five the source decides: a presence assertion
is uniform over rows that differ enormously in what re-deriving them would cost, so the cheapest
cell in the table is exactly as unchecked as the dearest one.

### A findings doc that restates a table is a second copy of it

The same table's `.md` said 13 `differs` and 7 `threw` against a committed 12 and 11, and did not
mention `refused` in either of its two tables while `refused` was row 1 of the file it describes.
Nobody had proof-read it because nobody re-reads a findings doc, which is the same reason nobody
re-ran the sweep.

**Read the markdown back.** A summary table is machine-readable — `| \`differs\` | 12 | ... |` — so
join it to the derivation instead of correcting it, and move every numeral in the prose into the
table so there is one copy to join. A `total` row is worth adding for that reason alone: it gives
the sentences that used to say *"twenty-nine instruments book the session"* somewhere to point.

### Where an authored list has a derivable subset, derive that subset and keep the list

`fiji_locks.DESKTOP` names the instruments that take the screen, on a stated argument: what makes
an instrument interactive is what it does with the pointer, and no grep sees that. True — and not
true of the **lock**, which is a call. Two files took `Lock("desktop")` in their own source and
were in no entry, so the census filed the sweep as *running beside anything* while §6 of its own
findings doc said it held the lock, and `launch_forms.measure_held` was in the `fiji-session`
bucket alone with a docstring saying *"two Fiji windows are on screen for the duration"*.

`undeclared_desktop()` asks only the half a grep can decide and found the second one on its first
run. The other direction is deliberately not asserted — seven of the nine entries grab the pointer
without naming a lock — so this is **detection as a lower bound on the naming**, which is
`structure()`'s shape (*names no committed table and is not in `NO_TABLE`*) and #150's (*a per-class
name scan is an upper bound*). The failure it prevents is the one #161 already had one column over:
that census's *population* rule excluded the same file, for the same reason, five tickets earlier.

### Price a new term by what it does to the query's disagreements, not by what it finds

`outside_jvm.py` reads ij1 for the APIs a JVM leaves through, and what it publishes is not the
population: it is two short lists, `QUERY_FOUND` and `READING_ONLY` -- the rows the query alone has
and the rows the authored reading alone has. Both are pinned as tuples of names so a third arrival
is a finding. That is the output, and so that is where the cost of a new term is paid.

#204 asked whether a sixth door for `toFront` was worth building and answered it by simulating the
door rather than by arguing about it. `RAISE_ARMS` is the narrowing such a door would ship with,
authored from source the way `ARMS` is, and `raise_trade()` runs the same two set differences
`findings()` runs, once with five doors and once with six. The pair comes back
`(3, 2)` and `(9, 1)`: the door buys one name out of `READING_ONLY` and puts six into
`QUERY_FOUND`, and all six have **full** cells -- the query would be asserting their work left the
JVM while the reference reads it back. A list of findings and a list of known false positives are
different objects and only the first is worth pinning.

Two things generalise. **Give the term its best case before you price it** -- the narrowing was
written out in full, thirteen classes with a citation each, so the number being rejected is the
best the term could have done and not the worst. And **ask how many spellings the thing has**: each
of the five doors is one named API, a raise is at least four, and across the three a scan can spell
the candidate set moves 41 -> 49 -> 52 while the product stays at one row. A population that moves
with the reader's choice of synonym and a product that does not is a reading wearing a regex.

The refusal ships as fourteen clauses rather than a paragraph, and `raise-useful` pins the bought
set as a **tuple of names**: a re-drive that leaves a second row empty for the same cause turns it
red and the ruling is taken again at the new price.

## What a ticket owes

- Declining to build something, on a count? **Commit the count and put a clause under it.** A
  refusal is a claim about a population, so it goes stale exactly the way a measurement does --
  and the clause has to name what would reverse it rather than pin its size. #204 declined a sixth
  door in `outside_jvm.py` because it would admit 41 rows to buy one; `raise-useful` holds the
  bought set as a tuple, so a re-drive that buys a second row re-opens the ticket instead of
  leaving the paragraph standing. `python tools/outside_jvm.py --raises` prints the price a reader
  would have to disagree with.
- Adding a `check()` clause? Give it a tag and a test that plants a fault only it catches, then
  `python tools/check_clauses.py --tool <tool>` and confirm the clause fires. If your tool's debt
  is above zero, this is also the cheapest chance to pay some of it down — and the pin comes with
  you, since a count that falls is a finding.
- Adding or changing a **derivation**? A mutation pass, by the rules above, and the survivors named
  in the resolution comment.
- Grading a number a report **prints**? The clause has to be handed the number. A clause that
  re-derives it grades the derivation and leaves the sentence unguarded, which is the state
  `--pane pyfiji` shipped in: it printed `runs 76` and `runs 71` twenty lines apart in one
  invocation, and making both read `classify_row` is the right fix and is *not* a check, because
  from then on the equality cannot fail. So the figures leave the printer as data —
  `command_survey.headline()` returns the four numerals as a dict and `findings()` takes
  that dict as an argument, so a test hands it a corrupted copy (#286). The `fiji_locks` shape
  above, arriving from the direction that makes it unavoidable rather than tidy.
- Asserting that **two units agree** — labels against rows, entries against paths? Ask first
  whether one is computed from the other, because a projection between two units both derived from
  one function is arithmetic and no plant can separate it. #286's most persuasive clause said *the
  built labels, projected onto the paths that carry them, are the running rows*; `classify_row`
  returns `runs` exactly when the row's command finds a built entry, so it was the one survivor of
  a seven-mutation pass that killed the other six. What is left worth guarding in such a pair is
  the **authored** part underneath it — there `PRE_TABLE`, the buckets decided before the table is
  consulted — and it is read off the deciding function's own source rather than trusted.
  And beware the coincidence while you are there: `registers` printed `len(commands)` in a sentence
  about rows and the rows happened to number the same, so the wrong unit printed the right numeral
  and no reading could catch it.
- Building a lookup keyed on a column of a committed table -- `{r["label"]: r for r in rows}` and
  its eight other spellings? **The column has to be a key in that file under that row filter**, and
  it is not enough for the duplicates to be harmless today: `python tools/join_keys.py --check`
  derives the population from the AST, so a new join fails the ratchet until somebody says which
  table it keys over. [#192](https://github.com/aseeber/PyFiji/issues/192) found 88 of them where
  the ticket had costed 23, and two keying on a column that is not a key.
- Naming a **list item by its position** — a caution's, a `§N`'s, a `` `module.SYMBOL` ``'s?
  Quote something the item says in the same sentence, or name the item and drop the ordinal.
  `python tools/bullet_citations.py --check` resolves the three in-tree targets and reads the
  quotation against the item the ordinal lands on (#216).
- Naming an ij1 call as **absent** in a docstring — a `NOT` + ` TRANSCRIBED` item, or the
  inline *named absence* idiom? The absence owes either a raise that cites it or a sentence
  saying which arm the code takes instead, and **the sentence has to still be true**.
  `python tools/silent_arms.py --check` reports any site naming a call the same module makes
  live, and pins the row exposure — 31 rows sit on a module that names an absence and are
  declared in no gap table (#195). Correcting one? Strike the old wording and name the ticket;
  a bare deletion loses the reading and an unstruck rewrite fires the sweep again.
- Adding a tool, or changing what a `--check` needs to run? `python tools/check_sweep.py --check`,
  and if your tool cannot answer a bare one, `BARE_CHECK` beside it saying which of the three
  kinds it is. An undeclared refusal and a crash are the same exit code to a sweep.
- Writing a `--check` that **skips a comparison and still exits 0**? Print `DECLINED <tag>` at
  the head of the line where it happens and put the same tag in a `DECLINES` beside the tool,
  naming what would restore the comparison. A green exit and a green exit that compared nothing
  are the same statement otherwise (#228). Both halves, or the sweep fires: a tag no source
  writes is `unprintable:`, and a tag no declaration names is `undeclined:`.
- Adding a tool? It also owes a `CLAUSE_DEBT` entry, and **`--tool <yours>` will not tell you
  so.** The per-tool lens reads your clauses; the `unpinned:` clause reads the *population*, and
  a swept tool with no pin fires it. #195 had `check_clauses --tool silent_arms` green at 10
  clauses / 10 firing / debt 0 and `check_clauses --check` red, with **eleven**
  `tests/test_check_clauses.py` failures — every test that plants one fault and asserts only its
  own tag fired, because `unpinned` fired beside it. A lens narrowed to your subject cannot
  report a fact about the set your subject just joined.
- Taking a **pinned count down to zero**? It has stopped discriminating, so pin what the fix
  *added* beside it — a zero and a deleted mechanism are the same number otherwise. And if the
  clause it feeds could only ever be planted from the pin's side, plant the *derivation* instead:
  #210's `siblings` test moved from `SIBLING_SWEEPS - 1`, which nothing can now reach, to a sweep
  that regresses.
- **Copying a predicate on purpose**, because the target language has no import mechanism? The
  copies owe a derivation that compares them. Five copies of one dismisser had drifted into four
  spellings of the branch predicate before anything looked (#210).
- Writing a clause that re-derives a fact out of **ij1's own source**, in a tool that also holds an
  authored ruling? Compare it to the committed table, never to the authored dict. #211's `arms`
  clause read `RULINGS` in its first draft and fired beside every plant into that dict, so two of
  its twenty-one plants could not be told apart.
- Pinning a measurement your `--check` **takes live** rather than reads off a table? Pin the
  control as well as the claim. #211's `EAGER` holds three digests and only two of them are the
  claim; the third is the source after the overwrite, and without it a probe that mutated nothing
  is green.
- Leaving a committed table with a **presence** ratchet, because re-taking it costs a lock?
  Go through it cell by cell and re-derive the ones that were never a reading. 30 of
  `session-need.tsv`'s 33 rows were checkable offline, the residue is counted and printed, and
  the row that had drifted was one of the five whose outcome a source predicate decides (#203).
- Maintaining an **authored list** of files with a property? If any part of that property is a
  call, derive that part as a lower bound on the list and leave the list. `fiji_locks.DESKTOP` had
  lost two files that take `Lock("desktop")` in as many words, one of them the sweep this loop's
  own desktop refusal is about.
- Either way: `python tools/check_clauses.py --check` and `python tools/check_sweep.py --check`
  before the commit.
