# The count was never the finding: a numbering scheme with hundreds of readers and 45 dead pointers

Findings from [CONTEXT.md numbers its own cautions and nothing reads the
numbers](https://github.com/aseeber/PyFiji/issues/159), on map
[#140](https://github.com/aseeber/PyFiji/issues/140).

Read `tools/caution_numbers.py` and `tests/test_caution_numbers.py`; this is the part that belongs in
neither. Every figure below is the tool's output at this ticket's commit — run
`python tools/caution_numbers.py` for the live ones. The figures in the **tool's own docstring**
are pinned in its `CLAIMS` table and checked, because a file whose subject is a count nothing reads
may not write one; the figures **here** are a record of one reading, which is the distinction §7
turns on.

## 1. What the ticket asked for, and the one clause that could not survive being written down

#159 asked for a check that parses *"both heading spellings"* case-sensitively and reports the
definitions, the distinct ordinals, the range, the duplicates and the gaps. All of that is built.
**The file has three heading spellings, not two,** and the third holds every caution from the
hundredth on:

| frame | definitions | ordinals |
| --- | --- | --- |
| `**The eighty-sixth caution: …` | 23 | 69–91, lowercase |
| `**Ninety-third: …` | 62 | 9–68, 80–83, 92–99, capitalised |
| `**One hundred and third: …` | 8 | 100–107, spaced rather than hyphenated |

A parser built to the ticket's letter would report **85** definitions of the 93, span 9 to 99, and be
blind to the last eight — two of which were written the week the ticket was read. The ticket is not
wrong for it; the third spelling was authored after the ticket. **That is this note's own defect one
turn out: a hand-written spec for the instrument that replaces a hand count goes stale exactly like
the count did.**

The fix is not a third pattern. The **frame** and the **ordinal** are parsed separately — one
permissive regex finds a bold-open heading with a colon, and `parse_ordinal` decides whether the
words in front of the colon are a number. A fourth frame costs one alternative; a fourth way of
spelling *one hundred and eighth* costs nothing.

## 2. Case was never the axis either, and the recorded diagnosis is half of it

The note in `CONTEXT.md` blamed the 73-against-80 disagreement on case — *"a parser that lowercases
before matching sees `Eightieth` and `eightieth` as one definition rather than two"*. True, and the
defect underneath is a **set keyed by the ordinal's spelling**. Case is only the spelling difference
that happened to be there; two definitions spelling their ordinal identically would collapse in a
case-sensitive parser just the same.

So nothing here is keyed by spelling. Every heading is one `Definition`, they are grouped by parsed
**value**, and the verbatim spelling rides along only so the report could show that the two
eightieths differed in case. `test_case_is_not_the_axis` folds the case of the entire file in both
directions and asserts that **no number moves** — which is the property the two hand counts did not
have, and it is stronger than the case-sensitivity the ticket asked for.

**§10 renumbered the pair away, and the test now plants it.** After
[#184](https://github.com/aseeber/PyFiji/issues/184) no ordinal is spelled two ways in `CONTEXT.md`,
so folding its case would pass over a file that never had such a pair — the property would read as
held when it was merely untested. The pair is asserted directly instead. A property that holds
because of how the tree happens to look is not the property.

## 3. The finding: the numbers have readers all over the tree, and 45 of them point at nothing

Just before this ticket's own files entered the walk the tool read **402** citations of a caution
by ordinal in **158** files, and `CONTEXT.md` held only 60 of them. **The numbering is a repo-wide
index, not one file's tidiness** — ADRs, findings docs, `src/`, `tests/` and `tools/` all point into
it. Nobody had counted the readers, and the readers are where the damage is:

| | |
| --- | --- |
| citations of an ordinal defined **nowhere** | **45**, over 5 ordinals, in **35 files** |
| citations of an ordinal defined **twice** | **15**, over the 80–83 block |

The worst single case is **the thirty-ninth, cited 23 times** — in ADR 0020, eight findings docs,
four modules, five test files and two tools — and the string `thirty-ninth` does not appear in
`CONTEXT.md` once. Its citers all agree on what it says (*a line can be redundant in the original
and still worth transcribing*), so the caution is real, canonical and **unnumbered**; the number its
readers use was never assigned to anything. The other four dangle 7, 2, 10 and 3 citations: the
twenty-sixth, the twenty-seventh, the fortieth and the forty-first.

*(This page names those five ordinals without the word that follows them in a citation, on purpose.
Spelled the other way, each mention would make the tool count this page as a reader and every figure
on it stale as it was written. An instrument that reads prose has to be written about carefully,
which costs one parenthesis and is worth saying once.)*

> **A count of a numbering scheme audits the definitions. The defect lives in the pointers.**

The two are one layer apart, and no amount of re-counting the definitions could have reached this.
Three sessions argued about which count was right; the question that mattered was never asked.

### The numbering cannot be recovered, which is why the tool reports rather than repairs

`git log -S'**Fortieth'` and its siblings say **no definition for any of the ten gaps was ever
committed** — they are skips at authoring time, not deletions. And the ordinals the citers use cannot
be reconstructed from the file: ordinal 39's target sits at `CONTEXT.md:828` and ordinal 27's at
`:868`, so any scheme numbering cautions in document order would have to put 39 *before* 27. No
positional rule produces both.

Three of the five dangling ordinals do have a trace, and it is the wrong namespace: the unnumbered
cautions carry a **`(#N)` ticket tag**, and `(#26)`, `(#27)` and `(#41)` sit on the paragraphs those
citations mean. One site spells the citation that way outright —
`docs/wayfinder/smfret-calls.md:453`'s *"caution #88 raised and #90 sharpened"*. **Two identifier
namespaces, one word, overlapping in the range that matters.** The tool counts that form and
refuses to resolve it, because resolving it would mean deciding which namespace the writer meant.

## 4. The gaps are reserved, not free, and that is what `--next` is for

It is tempting to fill a gap; it must not be done. **Five of the ten are already cited 45 times**, so
numbering a caution `twenty-seventh` would retarget two existing citations onto a caution that has
nothing to do with what they describe. A dangling pointer is loud. One that resolves to the wrong
thing is the defect this repository spends most of its ratchets on.

So `--next` answers with exactly one number, `max + 1`, and the report labels the gaps *reserved*.
**This ticket's own caution was numbered by running `--next`** — the operation #142 got wrong by
hand, performed by the instrument on the first day it existed.

## 5. A fourth citation form, hidden by a plural, and invisible in both directions

Four sites share one `cautions` — plural — between two ordinals: *"`CONTEXT.md`'s twelfth and
forty-second cautions"*. It is worth its own section because of **how** it hides:

- A pattern requiring a word boundary after `caution` misses all four sites **outright**. This
  tool's first draft did exactly that and came out eight citations short.
- A pattern with no boundary matches *inside* `cautions` and sees only the **second** ordinal,
  silently dropping the first.

So a hand count of the readers can be eight low, or eight short of a *different* eight, and one of
the hidden halves is a citation of the dangling twenty-sixth. `parse_ordinals` tries the phrase whole
first and only then splits on `and`, because `and` does two jobs — it joins two ordinals here and it
is *inside* one in `One hundred and first`.

## 6. What `--check` ratchets, and both directions fired on the authoring commit

`KNOWN_DUPLICATES`, `KNOWN_GAPS` and `CITED_GAPS` are a census beside a bound —
`claim_audit.TRIAGE_ADMITS`' shape — so the state is recorded and a widening shows in a diff.
`--check` fails on a new duplicate, gap, dangling citation or forward citation, **and equally on a
census entry that no longer holds**, because a list nobody must edit when the file changes is the
original defect one level up. *(Two of the three are left. The dead-entry clause fired four times
for `KNOWN_DUPLICATES` the moment the renumber landed, and §10 deleted the census rather than
emptying it, which is the same distinction one turn further out.)*

The `CLAIMS` ratchet fired on this ticket, against its author: adding the hundred-and-seventh caution
moved six pinned figures at once — definitions, distinct ordinals, the span, the spaced frame's
count, and the citation totals — and `--check` named all six with the sentence to correct. **A tool
that reports its own docstring as stale within the hour of writing it is the cheapest possible
demonstration of what the ticket was about.**

## 7. The pin is the phrase, not the number

The first draft asserted `str(value) in docstring` and it **passed for the wrong reason**: the pin
for *88 distinct ordinals* was satisfied by the `caution #88` two sections away, while the docstring
said nothing about 88 of anything. Each claim now carries an `in_prose` phrase — the sentence
fragment that must contain the number — and the test asserts both halves.

That is [#152](https://github.com/aseeber/PyFiji/issues/152)'s exception applied to the file that
serves it: a claim naming a value *inside its own statement* carries its own oracle, and a loose
number in a long docstring does not. It is also the same rule as
[#182](https://github.com/aseeber/PyFiji/issues/182)'s — `# :NNN` beside a label is checkable
because the line and the value are in one statement — arriving from the other side.

### And a total is not a finding, which the pins taught by going red

The first draft pinned the citation totals as well. **Staging this ticket's own three files moved five
of them at once** — the tool, its test and this page all *quote* the citation forms as examples, and
the walk cannot tell a sentence about the notation from a sentence using it. A check that goes red
because somebody wrote a sentence is a check somebody switches off, which is `claim_audit`'s own
argument against flagging all 4,633 issue references.

> **Pin the figures whose movement is a finding. For the rest, say "read it off the tool" and stop.**

Ten are pinned: the definitions, what a two-frame parser sees of them, the distinct ordinals, the
span, the three frame counts, and the two populations a reader can actually be harmed by — the
dangling citations and the ambiguous ones. The totals are printed and not pinned. Three of the
ambiguous eighteen were in this tool's own files and were **kept**, because a census entry naming
the eightieth block is a sentence the renumber has to revisit too — which is what §10 did with them.

## 8. The mutation pass, and the one survivor is genuinely equivalent

35 mutants over the tool. First run **31 killed**; three of the four survivors were real holes and
all three are closed:

* **`parse_ordinal`'s two refusals were unexercised.** Letting a tens word stand alone (`twenty` →
  20) and dropping the guard that stops *One hundred hundredth* from computing 200 both survived,
  because no phrase in the tree or the tests is either shape. Both are real distinctions — *the
  twentieth caution* is English and the same phrase shorn of its `-eth` is not — so they are
  asserted now rather than deleted.
* **The `CLAIM MOVED` branch of `findings()` was asserted by nothing.** The claims test reads
  `CLAIMS` directly, so deleting the branch left the suite green while `--check` stopped reporting a
  stale docstring. **Two readers of one table is not two checks of it** — the same shape as the
  sixty-ninth caution, a control that nothing checks.

Second run: **34 killed of 35, and the survivor is equivalent.** Replacing `HEADING.match` with
`HEADING.search` changes nothing, because the pattern also begins with `^` and the scan is
line-by-line — the two anchors are redundant with each other, so mutating either alone cannot move a
number. That is `CONTEXT.md`'s twelfth caution (a surviving mutant can mean the line does nothing),
and both stay, with a comment in the code so the next reader does not delete one hunting a hole.

Fourth per-ticket mutation pass in four sessions, and the second with a declared equivalent —
evidence for [#180](https://github.com/aseeber/PyFiji/issues/180), which is still the human's.

## 9. What is measured and not fixed here

**45 dangling citations in 35 files, and 15 ambiguous ones.** Both are censused rather than
repaired, and both need a job of their own: the dangling ones want either five ordinals authored into
reserved gaps (which retargets nothing only if the target paragraph is identified correctly, and one
of the five has no identifiable target at all) or 45 sentences reworded. The ambiguous ones are the
80–83 renumber the note has now owed three times. **What changed is that both jobs are checkable**:
the tool lists every citation each must revisit, which is what #159 asked the instrument to be for.
[#183](https://github.com/aseeber/PyFiji/issues/183) and
[#184](https://github.com/aseeber/PyFiji/issues/184). **#184 is done — §10 — and the dangling
ordinals are still #183's.**

**The hand count outside the note.** `CONTEXT.md` opened its caution summary with *"Eighty-six
standing cautions."* — a hand figure the ticket did not look for, in a paragraph that is itself the
target of the 23 thirty-ninth citations. Deleted rather than corrected, like the note's own.

**`tools/caution_numbers.py --check` is not in the pre-commit hook.** Nothing in `tools/` is except
`tracked_size`; the checks run from `tests/`, and this one runs there. Said out loud because
*"hook-runnable"* is one of #159's criteria and it is satisfied by the tool being offline and about a
second long, not by the hook naming it.

**A citation to an ordinal above the highest defined** is a finding with no instances — a forward
reference to a caution nobody has written. Planted in the tests so the branch is not dead.

## 10. The renumber (#184): four duplicates, and all four descend from one repair

[#184](https://github.com/aseeber/PyFiji/issues/184). `CONTEXT.md` defined 80 through 83 twice. The
capitalised `**Eightieth:`-`**Eighty-third:` block is the one that moved, onto 129-132, and **which
block moves was measured rather than chosen**: `git log` over the file's 150 commits, each revision
parsed with this tool's own `definitions()`, prints where every duplicate entered.

| commit | ticket | what it did | duplicated after it |
| --- | --- | --- | --- |
| `fe19cdc` | #143 | authored the caution as `**Sixty-ninth:` while the highest in use was 91 | 69 |
| `dbb52f4` | #146 | **repaired** that to `**Eightieth:` — also taken — and appended `**Eighty-first:` | 80, 81 |
| `1dd63fb` | #145 | appended `**Eighty-second:` | 80, 81, 82 |
| `df28187` | #141 | appended `**Eighty-third:` | 80, 81, 82, 83 |
| `4e567ea` | #144 | appended `**Eighty-seventh:` | 80, 81, 82, 83, 87 |
| `60b69ce` | — | repaired 87 by taking `max + 1`, so `**Ninety-second:` | 80, 81, 82, 83 |

The three appends each read the heading above them and added one. That convention is right for
exactly as long as the heading above is right, so **one bad repair became four**, and the lowercase
block at `:2740` — in document order between the seventy-ninth and the eighty-fourth since `9144468`
— was never the anomaly. The last two rows are the control: the same defect, one week apart, repaired
once by picking a plausible number and once by reading the register. Only the second ended it.
`tools/caution_numbers.py --next` is that read, which is why it answers with one number and no list.

### The oracle said 18 and the population is 20

Two citations of ordinal 82 are invisible to `CITATION`, and both are real citations:

* `tools/samples_survey.py:281` puts *eighty-second* at the end of one `#:` line and *caution* at
  the start of the next, which is the form [#181](https://github.com/aseeber/PyFiji/issues/181)
  tripped over and [#215](https://github.com/aseeber/PyFiji/issues/215) owns;
* `tools/write_census.py:410` **hyphenates the join**, so the ordinal and the word are one token —
  a **third** form, and #215's measured table of four hidden sites is the marker form only. A wider
  scan over `git ls-files` finds a fourth: `the **Nth** caution`, where the emphasis markers sit
  between the two words.

*(Neither hidden form is spelled out here, and the fourth is written with a placeholder ordinal, for
§3's reason: a page about a citation form that contains one makes itself a citation. The two sites
are named instead — go and read them.)*

Both were re-pointed by hand here; the pattern was **not** widened, because widening moves counts in
`CITED_GAPS` and `CLAIMS` and that is #215's ticket. The direction this fails in is the bad one: a
citation form the census cannot see is reported as *absent*, so the oracle for a renumber reads
complete when it is short.

The scan that found the two is worth its numbers, and they are on #215 as well: **25 hidden citations
over three forms** — emphasis 11, comment-marker continuation 8, hyphenated join 6 — against the four
sites #215's own table names. Two of its eight continuation sites use `//` rather than `#`, because
two of the tools that cite `CONTEXT.md` are JavaScript and the walk reads them. **None of the 25 is a
dangling ordinal**, so what a widening moves is `CLAIMS`, not `CITED_GAPS`: ordinal 15 alone gains 6.
And the largest form fails for a different reason than #215's does — `CITATION` wants whitespace
immediately before the word and `**` is not whitespace, so the markers have to be *peeled* rather
than joined. One character class does not close all three.

### The split is 12 / 5 / 3, and no rule produces it

Of the 20, **12 meant the capitalised block** and moved, **5 meant the lowercase block** and were
left where they were, and **3 are sentences about the collision itself** in `caution_numbers.py`,
which the census rewrite handled rather than a substitution. Each had to be read: the ordinal cannot
say which of two cautions its writer meant, and the two are unrelated claims.

One citation disagrees with itself, and it is the reason the criterion says *read the sentence*.
`write_census.py:410` calls a stale count in prose the shape of the caution numbered 82 — and
**neither** caution numbered 82 is about counts. The lowercase one is about an instrument that
cannot tell its subject's output from its own input, the capitalised one about a refusal nothing
tests until a lift. Its sentence is the count-and-coverage caution, #141's, so it went to the
hundred-and-thirty-second. Named here because that is the one edit in the twenty a reader might want
to disagree with.

The renumber also let one sentence say what it meant. `CONTEXT.md`'s `checkExec` bullet declined to
cite its own ordinal *because* it was one of the four defined twice — a citation suppressed by the
ambiguity, and therefore invisible to a tool that counts citations. It names the
hundred-and-thirty-second now.

### The block kept its place, so the ordinals are no longer in document order

91, then 129-132, then 92. That is deliberate. An ordinal is an identity and a position is a date:
those four cautions sit where they were written and carry the numbers that were free when the debt
was paid. Anything that reads this file by counting headings, or by trusting the last ordinal it
passed, is wrong here by construction — which is the argument for `--next` from the other end, and
the reason no ordering check was added.

### `KNOWN_DUPLICATES` is deleted rather than emptied, and that is a clause fewer

An empty census is a list nobody has to edit, which is the defect its own dead-entry clause existed
to catch. So the dict is gone, the `DEAD CENSUS: KNOWN_DUPLICATES` clause with it, and a repeated
ordinal is now a finding with nothing that can admit it — `findings()` is 9 clauses down to 8, all 8
still firing, `check_clauses`' debt for this tool still 0. The dead-entry clause fired four times
before it was removed, once per ordinal, which is the ticket's own criterion satisfied out loud.

### Found while re-pinning: this file's own hand count

The tool's docstring said *"a parser written to the ticket's letter reports 86 of the 114
definitions"* and the arithmetic beside it never gave 86 — a two-frame parser sees the definitions
whose ordinal is spelled without a space, and there were 85. It is 81 of 115 now and it is pinned
(`CLAIMS["two_frame"]`), which is the only reason anybody will know if it moves again. The sentence
it sits in is about the cost of hand counts.
