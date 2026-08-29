# The count was never the finding: hundreds of readers, and the 46 pointers that named nothing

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
`CONTEXT.md` once. (24 by the time #181 un-hid a wrapped citation, and the heading says it now:
[#183](https://github.com/aseeber/PyFiji/issues/183) added the ordinal its author had already used in
prose, §11.) Its citers all agree on what it says (*a line can be redundant in the original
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

> **WRONG, AND IT IS #183'S OWN FINDING — §11.**
> [#183](https://github.com/aseeber/PyFiji/issues/183) measured that `:828` is not where
> the thirty-ninth's caution sits; it is where the *summary paragraph* restates it, 964
> lines earlier than the heading. With the real positions, document order recovers three
> of the five ordinals exactly and 37 of the 46 citations were right all along. The
> argument above is valid and one of its premises was a text match against a restatement,
> which is why this ruling stood for two tickets.

Three of the five dangling ordinals do have a trace, and it is the wrong namespace: the unnumbered
cautions carry a **`(#N)` ticket tag**, and `(#26)`, `(#27)` and `(#41)` sit on the paragraphs those
citations mean.
**Two of the three, measured by #183.** `(#41)` sits on a paragraph about a mutation
harness, and not one of the three citations of the forty-first means it — one means the
folder-scan caution the ordinal now numbers and two mean the forty-third. A trace that
points at the right paragraph twice out of three is not a trace, it is a coincidence with a
good hit rate. One site spells the citation that way outright —
`docs/wayfinder/smfret-calls.md:453`'s *"caution #88 raised and #90 sharpened"*. **Two identifier
namespaces, one word, overlapping in the range that matters.** The tool counts that form and
refuses to resolve it, because resolving it would mean deciding which namespace the writer meant.

## 4. The gaps are reserved, not free, and that is what `--next` is for

It is tempting to fill a gap; it must not be done. **Five of the ten were cited 46 times**, so
numbering a caution `twenty-seventh` would retarget two existing citations onto a caution that has
nothing to do with what they describe. #183 paid all five off without filling one, and there are
seven gaps now, none of them cited — §11. A dangling pointer is loud. One that resolves to the wrong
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

**45 dangling citations in 35 files, and 15 ambiguous ones** — 46 and 18 when the tool next
looked, both figures short for reasons the two tickets below found. Both are censused rather than
repaired, and both need a job of their own: the dangling ones want either five ordinals authored into
reserved gaps (which retargets nothing only if the target paragraph is identified correctly, and one
of the five has no identifiable target at all) or 45 sentences reworded. The ambiguous ones are the
80–83 renumber the note has now owed three times. **What changed is that both jobs are checkable**:
the tool lists every citation each must revisit, which is what #159 asked the instrument to be for.
[#183](https://github.com/aseeber/PyFiji/issues/183) and
[#184](https://github.com/aseeber/PyFiji/issues/184). **Both are done: #184 in §10, #183 in §11.**
Neither took the option this section offered. #184 gave its four duplicates fresh ordinals rather
than choosing between them, and #183 filled no reserved gap either — it numbered three cautions
that were already there and moved two paragraphs onto fresh ordinals. *Five ordinals authored
into reserved gaps* was on this list for two tickets and was never the answer to any of them.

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
are named instead — go and read them. The placeholders stay after
[#215](https://github.com/aseeber/PyFiji/issues/215), for a weaker reason: the forms are counted
now, so an example here would cost a printed total rather than a hidden one.)*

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

### That 25 was stale 83 minutes after it was written, and nothing could have said so

#215 closed all three forms. `caution_numbers._GAP` is the one expression that admits a wrap, a
join and a peel, and `caution_numbers.gap_form` says which of the four a site used; run against the
tree at `514d0dc` it returns **8 / 6 / 11** — the split above, site for site. That reproduction is
the only reason the paragraph above and the census now shipping can be called the same reading, and
it is worth more than the number: a hand count with no oracle can only be confirmed by re-deriving
it at the commit it was taken on.

Which is what turned it up. **The paragraph above was already wrong when the session that wrote it
ended.** `d15a989` — the very next commit, 83 minutes later — italicised an ordinal at the end of a
line in `CONTEXT.md` and left the word alone at the start of the next, and the population was 26.
The sentence measuring the hidden citations was invalidated by a commit in its own session, and
**nothing in the tree could tell**, because the census that would have caught it was the census that
could not see the form. That is the hundred-and-first's shape at its sharpest: a count in prose is
unfalsifiable by construction, and a count *of an invisible population* is unfalsifiable twice over.

The live figure is not written here. `python tools/caution_numbers.py` prints the split and lists
every site, which is what a count is supposed to look like in this repository. And the prediction in
#215's own body — that widening would move `CLAIMS` — did not hold: all 26 name an ordinal
`CONTEXT.md` defines exactly once, so `dangling` and `ambiguous` stayed at 0 and only the printed
totals grew. The pins were never what was at risk; the completeness of the oracle was.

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

## 11. The dangling citations (#183): 46 pointers, two defects, and a wrong line number under both

`caution_numbers` reported **46 citations of five ordinals `CONTEXT.md` defined nowhere**, in 35
files. The ticket asked for a decision per ordinal, because the evidence differs per ordinal. It
does — and it splits 37 to 9, not 5 to 0.

| ordinal | citations | what the citers meant | verdict |
| --- | --- | --- | --- |
| 39 | 24 | *transcribe the redundant line, name it redundant, never assert it* | its own paragraph, unnumbered — **numbered** |
| 40 | 10 | *a condition PyFiji adds needs the same justification as a divergence* | its own paragraph — **numbered** |
| 41 | 3 | one meant *what is read must be read the way the running Fiji reads it* | its own paragraph — **numbered**; the other two meant the forty-third |
| 26 | 7 | *a value measured twice can still be measured once* | never this ordinal — the paragraph took 134 |
| 27 | 2 | *nothing executes a comment* | never this ordinal — the paragraph took 135 |

### The register never skipped 39, 40 or 41; three headings were a word short

Three readings agree and they are independent of each other. **Content**: the claim each of the 37
citations states is the claim one of three paragraphs makes, and the parser lists exactly three
bold-open headings between the thirty-eighth caution and the forty-second. **Position**: those three
sit in document order between them, the property this file has everywhere except #184's
block. **Date**: `git log -S` puts each paragraph's commit between the thirty-eighth's commit and the
forty-second's, all inside two days.

And then the fourth reading, which is the one that settles it: **two of the three were cited by
ordinal in the very commit that wrote them.** The first citation of the thirty-ninth anywhere in the
tree is in `087a9fe`, the commit that added the paragraph; the first of the forty-first is in
`5d51fe2`, likewise. The author knew the number, wrote it in prose, and did not put it in the
heading. So the fix is three words, it moves no citation at all, and `--check` had been reporting
those 37 as *citations of nothing* for a month when the defect was three definitions of something.

### 26 and 27 were a ticket number read as an ordinal

The paragraphs those nine citations mean are in the early prose, and each carries a bare
parenthesised ticket number: the one at `:859` is about `POPUP_WIDTH_PAD` and its tag names the
ticket *"Find the rule behind Windows' popup width pad, which is not one constant"*; the one at
`:873` is about a style hint that does not exist and its tag names *"Decide whether PyFiji draws the
separators Qt collapses"*. Both tags are the ticket that produced the caution.

That the two identifier spaces are distinct is measured, not inferred, and there are three
independent measurements of it:

* **20 numbers carry a tag and 14 of them are also a defined ordinal** — and at none of the 14 does
  the tag sit inside the paragraph the same-numbered caution occupies. The tag on *the precision
  regime can change between two lines of one loop body* names 88; the eighty-eighth caution is about
  an error budget being per sample.
* **No ordinal was granted by the same-numbered ticket.** For thirteen ordinals that collide with a
  tag, the commit that introduced the heading was working on other tickets entirely — ordinal 88's
  commit names 84, 128 and 135; ordinal 108's names 140, 155 and 185.
* **Neither paragraph could be the twenty-sixth or twenty-seventh by position or by date.** Both sit
  about a hundred lines *before* the ninth caution, and both were committed on 2026-07-25, a day
  before the ninth's commit and three days before the twenty-second's and the twenty-eighth's.

So they took 134 and 135 from `--next` and the nine citations were re-pointed. Numbering them 26 and
27 was the tempting move — nine citations resolve untouched, and the gaps existed for exactly that —
and it is the hundred-and-thirty-third caution's error one ticket later: **picking a plausible value
instead of reading the register.** An ordinal records when it was *granted*; inserting one into the
middle of the sequence makes *26 was granted between 25 and 28* false, and it would have left a
heading whose ordinal and whose tag were the same number, teaching the next author the exact
confusion that produced the nine.

Counting was not the alternative either: `:859` is the **81st** bold-open line in the file, not the
26th, so nothing but the tag can be where *twenty-sixth* came from.

### The two that were neither: an off-by-two nothing but reading could find

`docs/wayfinder/image-popup.md:49` and `src/pyfiji/ij1/menus.py:794` both say *forty-first* and both
state the **forty-third's** claim in the same sentence — *a props family's grammar belongs to its
reader* against *a data file's grammar belongs to its reader, and a family may have two*. The
forty-first is about a folder scan's order and neither sentence mentions one. Both were re-pointed
to 43, and this is the pair a reader might want to disagree with. Note what it costs: both ordinals
resolve now, so **no ratchet will ever have an opinion about this pair again** — which is the whole
argument for reading all 46 rather than substituting by rule. #184 said the same thing about 20.

### The census's five line numbers were all wrong, and one of them changed a ruling

Recorded against measured, over the census's own positions:

| recorded | what is actually there | out by |
| --- | --- | --- |
| the tag at `:568` | `:572` | 4 |
| the tag at `:593` | `:597` | 4 |
| the tag at `:579` | `:583` | 4 |
| the tag at `:854` | `:859` (the heading), `:860` (the tag) | 5 |
| the tag at `:868` | `:873` | 5 |
| the thirty-ninth's target at `:828` | `:1792` | **964** |

Four are ordinary drift. The fifth is not drift at all: at the commit that wrote the census, `:828`
held **the summary paragraph** — *"The standing cautions, summarised"* — which restates *a line can
be redundant in the original and still worth transcribing* in a list of one-liners, while the
caution itself sat at `:1788`. The census located the claim by searching for its words, and the file
contains those words twice.

**That wrong line is why this ticket existed in the shape it did.** #159's argument was: the
thirty-ninth's target is at `:828` and the twenty-seventh's at `:868`, so numbering in document
order would have to put 39 before 27, therefore *"no positional rule produces both"*, therefore the
ordinals cannot be recovered from the file, therefore report rather than repair. Valid, and one
premise was a text match against a restatement. With the true positions, document order recovers
three of the five exactly and 37 of the 46 citations were correct all along. That is `CONTEXT.md`'s
hundred-and-thirty-seventh caution, and the eighty-sixth is the other end of it: this restatement
did not merely repeat its subject, it stood in for it and took an instrument with it.

The tool records no position for anything now — `definitions()` returns them, `tag_lines` derives
them, and the report prints them live beside each gap.

### `CITED_GAPS` is deleted rather than emptied, and its clause fired five times going out

Same shape as #184's `KNOWN_DUPLICATES`, one ticket later, and for the same reason: a list nobody
has to edit is how a census stops describing the file, which is what its own dead-entry clause
exists to catch. The clause reported all five entries as the re-pointing landed — that is the
ticket's third criterion satisfied out loud — and then went with the dict. `findings()` is **8
clauses down to 6, all 6 still firing**, `check_clauses`' debt for this tool still 0, its sweep
total 395 to 393. A citation of an undefined ordinal is now a finding with nothing that can excuse
it.

Two tests kept their teeth rather than going quiet, which is the same lesson #184 recorded: the
dangling list is empty *because the job is done*, which reads identically to empty because the query
broke, so the finding is fired at a planted citation of a dead ordinal. And the tag measurement is
asserted over all fourteen collisions, because a caution written on a measurement is worth exactly
what still checks it.

### The repair made the fourteenth collision itself

Numbering the forty-first put an ordinal on a number a tag already names. A citation read off that
tag used to dangle and be caught; it now resolves, to the folder scan's order rather than to the
mutation harness the tagged paragraph is about. It buys 37 citations that resolve correctly against
one that would resolve wrongly if anybody ever wrote it — the right trade, and a trade. Recorded in
the caution and in `tag_lines`' own docstring rather than tidied away.

## 12. The tag namespace (#218): the notation was the defect, and the ruling had never been tested

[#218](https://github.com/aseeber/PyFiji/issues/218) was left by #183 as a decision rather than a
task: 20 numbers carried a bare parenthesised ticket tag, 14 of them were also a defined caution
ordinal, and a citation written off one of those 14 **resolves** — to the wrong caution, with
nothing able to say so. The nine #183 repaired were caught only because their five numbers happened
to be undefined. Three ways were on the table: convert the tags to links, keep them and add a
check, or keep them and rely on the ruling in the hundred-and-thirty-sixth caution.

**The answer is convert, and it is not the obvious argument that decides it.** The obvious one —
*option 1 removes a defect class rather than documenting it* — is true and weak, because the class
had stopped producing instances. What decides it is that conversion **exchanges an uncheckable
hazard for a checkable one**. Option 2 had nothing to offer in the tag's notation: a number read
out of the wrong space produces a reference that resolves, so there is no observation to gate on.
In the link's notation the same fact is stated twice — as the text a reader sees and as the issue
the URL opens — so a check reads one against the other. That is what a repair looks like when the
defect is a *shape*: you do not add a rule, you make the two shapes differ and then check the
difference.

### The three readings, and the one that surprised

| reading | value | how |
| --- | --- | --- |
| tags in `CONTEXT.md` | 20 numbers over 35 sites, on 32 lines | `caution_numbers.tag_lines()` at `4c23e33` |
| of those, also a defined ordinal | 14 | the same, against `by_ordinal` |
| last number to gain a tag | **2026-08-06** | first commit whose `CONTEXT.md` holds it, over all 165 |
| the ruling that governs them written | 2026-08-23 | `git log -S` on the caution's heading |
| links already in `CONTEXT.md` | 242, on 147 numbers | `caution_numbers.ticket_links()` |
| of those numbers, also a defined ordinal | 87 | six times the collision count, and harmless |
| links whose text and target disagree | **0** of 242 | the clause starts green over 277 after the conversion |

**The surprise is the third row.** The convention did not stop because #183 ruled on it — it
stopped seventeen days *before* #183 ruled on it, and not one tag has been written since. So the
strongest-sounding argument for leaving things alone, *nothing has gone wrong since the ruling*,
turns out to be a statement about a habit that ended on its own, credited to a sentence that was
written afterwards. Generalise it: **before crediting a ruling with an absence, date the absence.**
A ruling nothing checks and nothing has tested is indistinguishable from a ruling that does not
work, and the way to tell them apart is a timestamp rather than an argument.

The seventh row is the reason the trade is not merely a swap. It also says the collisions were
never the danger: 87 numbers are simultaneously a link in this file and a caution ordinal, six
times the fourteen that made the tag dangerous, and not one of the 87 is a hazard.

### What the conversion actually did, and the property that made the diff reviewable

The substitution replaces the **number inside a tag** with a link to its issue, and nothing else —
not the parentheses, not the separators, not a line break. Nothing was re-wrapped, so no line in
`CONTEXT.md` moves and no derived position in the census changes. That buys a check stronger than
the word-sequence comparison the ticket asked for: fold every `[#N](issues/N)` in both texts back
to its bare number and the two files are **byte-identical**. `build/convert218.py` asserts exactly
that before it writes, and the reading is reproducible against the commit pair by re-running the
same fold.

The cost is 32 long lines, one of them 231 characters against the file's previous maximum of 155.
That is the second decision and it went the other way from the ticket's expectation, which
anticipated about twenty paragraphs re-wrapped. Re-wrapping is worth having and it is worth having
in **its own commit**: a diff that both re-flows twenty paragraphs and rewrites a notation cannot
be reviewed for either.

### What retired, and why retiring beats emptying

`tag_numbers` and `tag_collisions` — the two `CLAIMS` pins — and
`test_a_tag_is_a_ticket_and_never_the_ordinal_it_shares_a_number_with`, whose own failure message
had specified this exact ending: *"if that was deliberate the hazard is gone and this test should
go with it… do not just delete the assertion."* Same rule as `KNOWN_DUPLICATES` and `CITED_GAPS`
two sections up, one level out: a pin on a population that no longer exists is a pin at a constant
zero, which is what a `findings()` clause is for. `findings()` is **6 clauses to 9, all 9 firing**,
`check_clauses`' debt for this tool still 0.

And the `BARE TAG` clause went out through the population it was built for: run against the tree
before the substitution it reported all 20 numbers by name, which is the same going-out witness
`CITED_GAPS`' dead-entry clause gave when it fired five times as the re-pointing landed.

### Found while retiring them: a stale figure no pin could reach

`tag_lines`' own docstring said **seventeen** numbers tagged and **eleven** collisions. Measured at
`d15a989`, the commit that wrote that sentence, the file held **20 and 14** — so it was wrong on
arrival, and it stayed wrong for six days without anything noticing. The two `CLAIMS` pins covering
the same two figures were correct in the same commit.

The reason is worth carrying to every `CLAIMS`-style table in this repo:
`test_every_figure_this_tool_writes_down_is_its_own_output` asserts each pin's phrase against
`module.__doc__`, and a **function's** docstring in the same file is not in that string. §7's rule
— *the pin is the phrase, not the number* — has a companion: **the pin is the phrase in the
docstring the test actually reads**, and every other docstring in the file is unpinned prose that
looks exactly as authoritative.

### The mutation pass, and the two survivors that were both wiring rather than logic

19 hand-authored mutants over the link reader and the three new clauses (`build/mutate218.py`,
takes indices, has `--verify`), scored against `tests/test_caution_numbers.py` alone at ~15 s a
run. First pass **17 killed, 2 survived**, and neither survivor was in a clause:

* **`[#N]` losing its `#`.** `[41](…)` would then be read as a ticket link. Nothing in the corpus
  is a bracketed bare number, so the narrowing was individually deletable with the module green —
  #219's shape exactly, and the fix is one planted near miss.
* **`audit()` passing `{}` instead of the tag reading.** The population is empty either way, so
  nothing observed it: the *wiring* between the derivation and the clause was untested, which an
  empty-by-design population makes invisible in a way an empty clause does not. The fix plants a
  fake reader and asserts the audit carries what it said. Worth generalising — **when you empty a
  population on purpose, the call that fetches it becomes untestable at the same moment the clause
  that reads it becomes untestable, and only the clause is obvious.**

Second pass is 19 of 19.

### Residue, measured and not fixed

`ticket_links` reads one file. Tree-wide there are **1954** `[#N](…)` links over 304 files, and
they are in the same state `CONTEXT.md`'s were: **0** text-against-target disagreements. Nine of
them wrap the URL onto the next line behind a comment marker or an indent, which is the form a
narrower pattern would silently miss — the reader here already admits it, and
`test_the_link_reader_sees_a_url_that_wrapped_onto_the_next_line` plants one, because none of the
nine is in this tool's corpus. Widening the clause to the tree is a separate ticket: the check is
the same three lines, and the argument that has to be made first is whether a `[#N]` outside
`CONTEXT.md` is always this repo's issue.

The eight `caution #N` sites are untouched and are still counted and never resolved, which is what
#183 ruled and what the *not in scope* section of #218 asked for. They are the only bare-number
form left in the tree that names a ticket, and they carry their own tell: the number comes **after**
the word, where every citation of an ordinal puts it before.
