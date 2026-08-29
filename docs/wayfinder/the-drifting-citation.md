# The drifting citation

The working for [#182](https://github.com/aseeber/PyFiji/issues/182). `tools/line_citations.py` is
the instrument, `tests/test_line_citations.py` the per-clause suite, and `CONTEXT.md`'s
hundred-and-twenty-eighth caution the ruling. Every figure here is `python tools/line_citations.py`
or `--shifts`; nothing below is retyped from a run that has since expired.

## 1. Why one class of claim about ij1 is checkable when the general one is not

[#152](https://github.com/aseeber/PyFiji/issues/152) is the general case and it is closed: a number
written in prose about ij1 has no oracle in this repository. Its own measurement is the argument —
the tightest honest rule it could state found **710 disagreements over 132 comment blocks, of which
2 were real** — so the rule is *"do not write a count next to a value that can be read"* and there
is no instrument.

This is the exception, and what makes it one is not that the claim is smaller:

```python
add_plug_in_item(file, "Close", 'ij.plugin.Commands("close")', VK_W, False)   # :131
```

The statement says **two things at once**, and the second decides the first: `Menus.java:131` either
contains `"Close"` or it does not. So the test for a checkable class of claim is whether the
evidence sits *inside* the claim, not how precise the claim looks.

## 2. The rule, and the four gates that are the actual work

The rule is one sentence. A citation is **checked** when its comment is a bare `# :NNN`, its
function's (else module's) docstring first paragraph names an `<Name>.java` the vendored tree holds,
its own lines pass a literal and call something, and some name it calls is a name ij1 calls too.
Then every literal that file writes anywhere must occur inside the cited range.

Each of the four gates removed a class of invented disagreement, and each was measured before it
was written:

| gate | what it stops | what it cost while missing |
| --- | --- | --- |
| **own lines** — a statement's extent minus every nested statement's | `if path is None:  # :223` spanning its whole body, so the body's literals read as the header's claim | dozens; the single largest source |
| **java's quotes and escapes** — `'_'` for a char, `"\\"` for one backslash, `"\""` for one quote | `name.replace("_", " ")  # :972` reading the line that does exactly that as silent | 5 over 4 files |
| **implicit concatenation is one literal, an f-string's pieces are none** | a long argument wrapped across two lines read as two half-literals ij1 never writes | 2, both `Help ▸` rows |
| **the anchor is the docstring's first paragraph** | a long docstring naming another file in prose thirty lines down | 1 — and in the *other* direction |

That last row is the one worth carrying. It did not remove a false positive; it **revealed a real
disagreement**. `url_opener.open_url_image` opens with a bare `` `:83-103` `` and names
`Opener.java` deep in its prose, so every citation in it was being checked against the wrong file
— where the wrong file's answers happened to read as agreement, and one genuine slip in a sibling
function was invisible. **Imprecision fails in both directions, and the direction that hides a
defect is the one you will not notice.**

A fifth defect of the same family is not a gate but a **double read**: the walk visits every
function, so a nested one's statements were read twice — once against its own anchor and once
against the enclosing function's, which is a different file whenever the two docstrings disagree.
`command_finder.command_paths`' inner `parse` is the case, and two anchors for one citation is two
verdicts.

Precision, end to end: the readings ran **307**, then **145**, then **102** as the gates went in,
and every one of the 102 was then judged by hand against the java. **Zero false positives
survived** -- 88 of them `Menus.addMenuBar`'s drift and 14 real slips in six other files.

## 3. What `Menus.addMenuBar` actually had: three slips, not eighty-eight

The ticket said *"55 of 58 citations name the wrong line"* and framed it as one mistake propagated.
Both halves needed correcting.

**The population is wider than 58.** The oracle checks 226 citations in `menus.py`, because
`get_menu("File>Open Samples", True)` and `Menu("Show Folder")` carry a label exactly as
`add_plug_in_item` does. 88 of them disagreed.

**The drift is three slips and it does not run to the end of the function.**

| region | shift | why |
| --- | --- | --- |
| the head, through `file.add(showFolderMenu)` | 0 | read directly; the three the ticket named are here |
| the `Show Folder` loop to `Calibrate...` | **one line late** | the loop's seven rows are `:122-128` and were cited `:123-129` |
| `Histogram` to `About ImageJ...` | **two lines late** | a second line goes missing at the `if (IJ.isMacOSX())` branch |
| `Lena`/`Bridge`, the error accumulation | 0 | read directly again, so the drift **recovers** |

That recovery is what rules out the other hypothesis. A vendored file of the wrong version shifts
*monotonically*; a head and a tail that both land with a drifting middle is somebody counting
forward from the previous comment. The vendored tree is 1.54p (`ImageJ.java`'s own `VERSION`), the
seven loose `.java` copies beside it are byte-identical to their counterparts in it, and the jar
Fiji runs carries no sources at all — so there is one oracle and this is it.

`Menus.addSubMenu` had a fourth run of its own, one line late from `new Menu` to `addPluginItem`,
and it is corrected in the same commit because half a file agreeing is worse than none of it.

**142 lines changed in `menus.py`, every one of them a citation** — 108 trailing citations derived
from the oracle, 24 in prose and in the two docstrings read by hand, 11 in `addSubMenu`. The
method's own extent was cited `95-283`: the signature is 96 and `return error;` is 283, so only the
start was wrong, and the file's own convention (`addSubMenu` is cited `467-489` with its brace at
490) says the end stands.

## 4. The residue, and why it was a debt rather than a partial pass

> **Paid off by [#217](https://github.com/aseeber/PyFiji/issues/217).** `DRIFT_DEBT` is empty and
> the table below is what it held. §4.1 is what paying it measured; §5 is corrected there rather
> than here, because the reading it names was wrong and the table is not.

The oracle sees **13** disagreements in six other files, and every one is real:

| function | what it is |
| --- | --- |
| `folder_opener.show_dialog` | the dialog's rows read one line late |
| `macro_installer.install` | an off-by-one run through the `AutoRun` arms |
| `macro_installer.add_shortcut` | **not a slip**: its own docstring cites a declaration line that is not the declaration, so the whole function was read against another copy of the file |
| `executer.is_example` | `Editor.openExample` is at `:959`, cited `:1227-1232` |
| `generic_dialog.add_string_field` | a range one line short of the `replace` it names |
| `image_plus.crop_options` | the option parser reads two lines late |
| `opener.convert_gray_jpeg_to_8_bits` | cites the javadoc above the method |
| `url_opener.open_sample` | the mid-slice jump reads one line late |

None of those functions is *only* the citations the literal oracle can see. Ask the weaker
question — does the cited line hold a **call** the statement makes — and `--shifts` finds **50
functions and 113 citations** that land elsewhere, `menus.install_popup_menu` among them at three
citations the literal oracle cannot reach. So correcting the 13 would leave eight functions each
half-converted, and a reader could no longer tell which convention a comment follows.
`line_citations.DRIFT_DEBT` names each function and pins its count instead — red when it grows,
red when it falls — and [#217](https://github.com/aseeber/PyFiji/issues/217) is the residue.

## 4.1 What paying it measured: eleven functions, four shapes, and one oracle short

#217 corrected **151 sites in eleven functions** — the eight debted, two siblings `install`'s
docstring cites (#182's `addSubMenu` precedent: half a file agreeing is worse than none of it),
and `menus.add_item`, which §5 sent it to. `python tools/line_citations.py` derives the rest.

Four more sites are outside those eleven and outside this tool: `executer.is_example`'s guard is
cited by name from `menus.py` and twice from `tests/test_menus.py`, in the **qualified** form only
`range_citations` reads, and its `CITATION_DEBT` had `Editor.openExample@1226-1262` pinned with a
reason naming #217. Both debts are paid in the one commit, and the moral is in that module's
docstring: *the overlap between two instruments is where the confirmation is; the union is where
the work is.*

**The first finding is about the debt's own shape and it does not flatter the ticket.** Those
eleven functions carry **197** citations; the literal oracle reaches **22**. The other 175 are
docstring ranges and inline comments, judged one at a time against the pinned tree, and *nothing
in this repository can check one of them* — not before the correction and not after. So the
debt's pin was never a measure of the work, only of the part that could be seen: the four
`folder_opener.show_dialog` disagreements it counted were 4 of the 50 citations that function
carries. **A pinned count of the checkable part is not a pinned count of the claim.**

**The second is that the eight had four different shapes**, and `line_citations.CORRECTED` records
one per function because the shape is the part a later reader can re-derive:

| shape | functions | what it means |
| --- | --- | --- |
| a **run**, slipping one line at a time | `folder_opener.show_dialog`, `macro_installer.install`, `image_plus.crop_options`, `url_opener.open_sample` | #182's drift again, and it recovers as often as it accumulates |
| a **constant** offset over the whole function | `macro_installer.add_shortcut` (−19, over 15 citations), `opener.convert_gray_jpeg_to_8_bits` (+4), `executer.is_example` (−267) | read against another copy — but see below |
| **no run at all** | `generic_dialog.add_string_field` | four separate slips of one and two lines in one method whose own extent was right |
| **both directions at once** | `url_opener.open_sample` | seven citations one line late, two prose citations one line **early**, and a two-citation island between them that was right. No single copy explains that |

`folder_opener.show_dialog`'s boundary is the one to carry away. Its head reads two lines early and
its tail one line late, and the pivot is the comment naming the **untranscribed** `:588-600`
TextListener block — whose range had swallowed the `Scale:` field on line 601. Every citation after
it inherited exactly the one line that comment took. **The place a transcription skips ij1 is where
its citations start drifting**, because the skipped block is the one span nobody re-counts.

And the constant shapes are weaker than they look. `add_shortcut` has 15 citations agreeing on −19
and that is a reading worth having. `is_example` has **two adjacent citations** agreeing on −267,
which is one hand-written pair and no evidence at all — §7's order test cannot run on it either.
Both are corrected to the pinned tree regardless, which is what the tree being the only oracle
means; the difference is what you are entitled to say afterwards.

**What is left.** The weak oracle's residue fell from *50 functions and 113 citations* to **41 and
64**, and every one of the eleven corrected functions left the list entirely — which is the only
after-the-fact check any of those 151 sites has, and `tests/test_line_citations.py` asserts it
rather than this paragraph. Of what remains, **29 functions are LONE**: one row apiece, and §5 says
why that is closer to nothing than to a finding. The candidates worth a ticket are the CONSTANT
and RUN entries and the six MIXED ones. Every figure in this section moves with the tree — read
them off `python tools/line_citations.py --shifts`, which derives all of them, and not off here.

## 5. The weaker oracle, and how to read it

`nearest_landing` asks for a call rather than a value. It is a **report and never a gate**: `get(`,
`add(` and `size(` are everywhere, so a lone citation can land on a coincidence forty lines away.
`python tools/line_citations.py --shifts` prints the per-function histogram and, since
[#217](https://github.com/aseeber/PyFiji/issues/217), the partition below — because a total that
adds real slips to collisions is a number nobody can act on, and this section had been telling
readers to do that partition in their heads since #182.

`shape_of` is that reading, derived. **Each name is a description and not a conclusion**, which is
the correction #217 made here:

* **CONSTANT** — two or more citations land elsewhere, all at the same offset, and none lands at 0.
  It *suggests* another copy of the file and it does not establish one: §7 measured that passing
  its order test is only the absence of the evidence that would refute it, and a constant shift of
  **one** is indistinguishable from a single slip. Read the size before you say "copy".
* **RUN** — two or more land elsewhere and no two consecutive answered landings differ by more
  than one line. That is the mechanism and not a threshold: counting forward from the previous
  comment slips one line at a time, so `0, 1, 2` and a block of `−1` that recovers to `0` and
  slips again are both this. `folder_opener.show_dialog` read `{-1: 19, 0: 12, 1: 1}`.
* **LONE** — exactly one citation in the whole function lands elsewhere. The weakest evidence of
  anything, and most of today's residue is this.
* **MIXED** — none of the three fits. Nobody has read it, and that is the honest answer rather
  than the nearest label.

The first of those is a **diagnosis**, and §7 gives it the test it went four tickets without.

**The partition is bounded by how few citations the weak oracle can answer, and `add_shortcut` is
the demonstration.** Its whole function is a flat −19 against the pinned tree — that is the hand
reading over all 15 of its citations, and it is right. But `nearest_landing` answered on **two** of
them and read `{-19: 1, -18: 1}`, because one of the two cited a range one line short of the lines
it names. Two values one apart is `RUN`, not `CONSTANT`. So the classifier disagreed with the truth
on the clearest alternate-copy case in the tree, and it disagreed for the honest reason: it was
shown two rows out of fifteen. **Read the shape as a question to ask, never as an answer** — the
answer is in `Menus.java`, and §4.1's whole point is that reaching it is hand work.

### 5.1 This section's own worked example was wrong from the day it was written

Until #217, the paragraph above read *"a lone citation can land on a coincidence forty lines away —
`menus.add_item {8: 3}` is exactly that."* It is not. Every citation in `menus.add_item` that
counts into `Menus.addItem` is **eight to twelve lines early**, and the four in the same docstring
that name *other* methods of the same file — `:1587`, `:542`, `:782`, `:800` — are exactly right.
So the drift is real, it is confined to one method, and the confinement **refutes the alternate
copy at the same time**: no single copy puts `addItem` ten lines earlier while leaving
`convertShortcutToCode` and `installJarPlugin` where the pinned tree has them.

Three things follow, and the third is the one that generalises past this file.

**The `0` was the collision, not the `8`s.** `add_item`'s histogram was `{0: 1, 8: 3, None: 2}`,
and the `0` is `# :417-427` landing on `new MenuItem(path)` at `:418` — inside
`addOpenRecentSubMenu`, a different method. That one row is what made the three agreeing `8`s look
like noise, because a constant shift with a `0` in it is refuted (see CONSTANT above) and there
was nothing left to call it.

**A collision that lands at 0 is the expensive kind.** Every warning in this section is about a
collision landing *elsewhere* and inventing a disagreement. This one landed *home* and hid one —
the same asymmetry §2's anchor gate found, and the same conclusion: **imprecision fails in both
directions, and the direction that hides a defect is the one you will not notice.**

**An example offered to teach you to discount evidence is the one to re-take first.** It is load
bearing in a way a worked example of a real finding is not: a reader who accepts it stops looking,
and nothing downstream will ever contradict them. This one survived from #182 into #217's own
issue body — *"a lone citation can land on a coincidence forty lines away (`menus.add_item` reads
`{8: 3}` and is one)"* — and was still the ticket's advice on the day it was taken.

## 7. The alternate-copy reading has a test, and it does not always pass

[#230](https://github.com/aseeber/PyFiji/issues/230) asked whether *citations that agree with each
other and disagree with the tree by a constant* is a detectable pattern. It is, and detecting it
cost the diagnosis some of its territory.

**One copy of a file shifts a method's lines; it does not reorder the methods.** A block inserted
above pushes everything below it down and a block deleted pulls it up, but neither swaps two
methods round. So take the disagreements of one document against one class, sort them by the line
they *cite*, and ask whether the lines they really are at rise in the same order. Under any single
alternate copy they must, whatever the deltas do. An inversion is a citation no copy explains.

`python tools/range_citations.py --clusters` runs it. Over the 29 `METHOD` disagreements it finds
18 (document, class) clusters and **2 fail**:

| where | deltas, in cited order | verdict |
| --- | --- | --- |
| `menus.py` / `Menus` | +8, +8, +74, +75, −25 | order preserved — one copy remains possible |
| `calibration.py` / `Calibration` | −3, −4 | order preserved |
| `image_plus.py` / `ImagePlus` | −87, −1041, +44, +479, +127, +7 | **2 pairs out of order** |
| `image_plus.py` / `ImageProcessor` | +179, −1007 | **1 pair out of order** |

So the reading survives where it was first made — the `Menus` pairs #182 and
[#235](https://github.com/aseeber/PyFiji/issues/235) both quote are in the file's own order — and
it does not survive where it was later extended to. The `ImagePlus` citations are individually
wrong, and `range_citations.CITATION_DEBT` said "another copy of the file" of them until #230.

Two things follow for anyone reading a histogram in §5. The order test needs **two disagreements
against one class in one document**, and only 4 of those 18 clusters have them — the other 14 are
a single citation, so the test is silent over most of the population it is offered. And a constant
shift *passing* the test is not proof of an alternate copy: it is the absence of the one piece of
evidence that would have refuted it.

Every figure in this section moves with the tree and with `CITATION_DEBT`. Read them off
`--clusters`, which derives all of them, and not off this table.

## 6. One figure that had already gone stale, found by adding to it

`CLAUDE.md` and `docs/agents/testing-instruments.md` both said *"45 tools take `--check`"*. At the
commit before this one the tree held **46**. Nothing was red, because nothing in this repository
evaluates to 46 — the same asymmetry #152 measured, in the document that exists to record it. Both
sentences now name the census that partitions them (`check_clauses`' `CLAUSE_DEBT`, `SEAM_OWED`,
`NO_TEST_FIRST` and `NO_TEST_MODULE`) and say what they said while the tree disagreed. The middle
two were one pin called `INLINE_CHECK` until [#214](https://github.com/aseeber/PyFiji/issues/214)
split it, for a reason this section is about: a count over a population whose members are owed
different things cannot go stale in a way anybody notices.

## 8. The other index into a moving thing: a position in a list, and what checking it needs

[#216](https://github.com/aseeber/PyFiji/issues/216) asked the same question about a different
index. A bare `# :NNN` names a line in a file this repo does not write; a phrase like
*`ROW_DECLARATIONS`, bullet 4* names a position in a list this repo edits every week. Both
resolve after the target moves, and neither goes red.

**The measurement.** `tools/bullet_citations.py` derives the population over `git ls-files`
with `caution_numbers`' wrap-tolerant gap between the two words, so the one site that puts them
either side of a `#:` continuation is not invisible the way #215's two were. #216's body listed
**12** sites by hand; the derived population on the day it was resolved was **19** over 14
files, and the difference is not a disagreement — seven of them were written after the ticket
was. **Derive the query, quote the answer as a figure, and the ticket's own list becomes a
cross-check rather than the population** (`docs/agents/testing-instruments.md`'s #227 rule,
which is what caught this one: the ticket's list and the ticket's query are two populations).

**Three of the nineteen were already wrong, and no two the same way.**

* `CONTEXT.md`'s citation of the hundred-and-fourteenth caution at `:4281` said **first** and
  its own next clause states what that caution's **second** item says. One character wrong, in
  the caution about comparisons that cannot fail, in a file with an instrument over its numbers
  that has nothing to say about positions inside them.
* `docs/wayfinder/smfret-calls.md:157` counted inside a `§3` of a document whose sections have
  never been numbered. It resolved to nothing at all and had since it was written.
* `docs/wayfinder/the-key-and-the-column.md:316` counted inside `§4`, which is a **table**. The
  position was real, the list was not.

Nothing in this repository could see any of the three. Six more carried no evidence of what
they meant, and the remaining ten were correct — which is the ratio worth keeping: a form that
is right two times in three and cannot be told apart from the third.

### 8.1 A count-the-items check is the obvious instrument and it is worthless

#216's body says so and it is right, which is why this is worth writing down rather than
discovering twice. [#181](https://github.com/aseeber/PyFiji/issues/181) inserted a fourth entry
into `executer.ROW_DECLARATIONS` and broke five citations of its **bullet 4**; a checker that
verifies the position exists would have passed every one of them, because after the insertion
a fourth entry existed. §4's *"a dangling pointer is loud; a wrong one is not"* is the same
sentence one subject over.

**What works is the anchor.** Require the citing sentence to carry, within reach, a quotation
or code span the item itself contains, and the ordinal stops being the claim: the quotation is,
and the position is only how you get there. Then an insertion moves the item, the quotation
goes with it, and the check reads the two against each other. It is `line_citations`' own
argument — *the oracle is inside the claim* — and it needed no new idea, only a second subject.

Priced on this tree: the anchor takes the checked population from **2 sites to 9**, and every
one of the three defects above is inside the region it covers. The residue is a ticket body
(no offline oracle, ever) or a sentence naming no target, and both are counted rather than
dropped.

### 8.2 The word order is the trap, and it caught this tool in its own docstring

A tool whose corpus is `git ls-files` reads its own source, so it cannot explain the pattern it
hunts by writing the pattern. `tools/range_citations.py` shipped with exactly that defect —
fourteen findings, one of them its own docstring and three of them sites its worked examples
had added to debts the ticket had already pinned. This one had **ten** in its own file on the
first run: `§7`'s items cited inside a `.py` that has no numbered sections, and a worked example
of the wrong form quoted as prose.

`tests/test_prose_pins.py` defers the backtick to run time and `redaction_sweep` spells its
search terms in halves. Neither move is available to a **docstring**, which is static text that
has to read as English. What is available is the inverse order: this repository now writes
**`bullet 3`** and never the other way round wherever a document is explaining the rule rather
than using it. Same information, cannot match, and it reads better in a table.

The one worked example kept in the tool's own word order is a *true* citation — it quotes
`browser_launcher.py`'s live one — so it is checked exactly like the original rather than
exempted from the check. **That is the property to want from a worked example**: not that the
sweep skips it, but that the sweep is right about it.
