# The claim and the row

[#153](https://github.com/aseeber/PyFiji/issues/153): five prose claims that were true when
written and false when found, and whether the shape is checkable. The rules and their
measurements live in `tools/claim_audit.py`'s docstring, which is their owner — this document
is the part a tool cannot hold: **what the sweep found, and which instrument found it.**

## 1. Three sub-shapes, and the one that lands

| | #153's proposal | answer |
| --- | --- | --- |
| 1 | a prose count beside a table with a `len()` | **refused**, measured at three widths |
| 2 | a comment naming the class a row refuses at | **lands**, with the row as the pivot and not the module |
| 3 | a superlative over a measured set | **refused as prose**, and the superlative was never the false half |

The ticket ordered them by how likely each was to be checkable and the order was right.

## 2. Sub-shape 1, refused, and locality is not the axis

[#152](https://github.com/aseeber/PyFiji/issues/152) measured the loose form — a number inside
the `#:` block that *owns* a sized collection — at **132 blocks, 710 disagreements, 2 real**.
#153 asked for a tighter rule: a number *within a few tokens of the table's name*. Three
strict narrowings, each inside the one above it:

| the rule | sites | disagree | read | real |
| --- | --- | --- | --- | --- |
| within 40 chars of the name, any file | 198 | 140 | 30 | 0 |
| ... and in the file that **defines** the collection | 52 | 40 | 40 | **0** |
| ... and inside the `#:` block that defines it | 16 | 13 | 13 | **0** |

Fifty-three disagreements read line by line and not one a defect. **Tightening the scope
twelve-fold cuts the noise eleven-fold and moves the true positives from zero to zero**,
because the false positives are not distant — they are adjacent:

* `generic_dialog.PEER_ROW_HEIGHTS` disagrees with `len()` **on its own definition line**,
  `{10: 21, 11: 22, ...}`.
* `animator.BUILT_LABELS`' own block says *"clicks each one"* — a pronoun.
* `rgb_stack_merge.MENU_ROWS`' says *"`filters3d.MENU_ROWS`' five"*: a **different module's**
  collection of the same name. `BUILT_LABELS` exists in **nine** modules at five distinct
  lengths, so a backticked bare name does not identify a collection at all.
* `simple_commands.NOT_TRANSCRIBED`' says *"the eleven sites"* — call sites, not entries.

  > **AND THE NUMBER WAS ALSO WRONG, WHICH THIS READING DID NOT ASK.**
  > [#289](https://github.com/aseeber/PyFiji/issues/289) counted `self.refuse("` on `beded33`,
  > the commit that wrote the sentence: **fifteen**. So this specimen is not a false positive at
  > all — the noun is right, *call sites* is what it counts, and the count was never true. It is
  > §4's *"a count is also a claim about the population it counted over"* with the population
  > correct and the arithmetic wrong, which is the one combination neither §2 nor §4 considered.
  > The sentence is **deleted rather than corrected**, which is this section's own prescription;
  > the specimen is kept here because the reading it records is the reading #289 corrected.
* `auto_thresholder.METHODS`' says `Thresholder.methods[0]` — an index.

The number's **noun** is the axis, and no rule reads nouns. That is #152's `fiji_hooks.py:137`
union case generalised: a count can be right and be the count of something else in the same
sentence. The replacement stands unchanged — write *"read it off `len()`"* and stop; where a
number must be written, pin it and check the sites (`tools/class_census.py`'s `CLAIMS`).

**#153's conditional criterion is therefore unspent, and correctly.** *"If sub-shape 1 lands,
point it at `OPEN_SAMPLES_GAPS` first"* — it does not land, and #152 answered that table by
**deleting** its counts rather than checking them. A pin is worth authoring only where a
number must be written at all, and both tables sit in `executer.py` beside their own `len()`.

## 3. Sub-shape 2 lands, and #143 is why the pivot moved

#153 proposed reading each module's own `NotTranscribed` messages and flagging a comment that
names a class those messages do not. **That locality does not hold.** The live cluster this
ticket found is one row's claim in **five files** — `animator.py`, `calibration.py`,
`opener.py`, `ui/stack_window.py`, `tests/test_stack_window.py` — and only one of them raises
anything at all. #143 moved the reasoning *into* the modules; it did not move each claim into
the module that raises.

What holds is `claim_audit`'s existing rule with the **row** supplying its second half:

> A named row cannot need a mechanism unless a live refusal table says so.

`rows_in_view` finds the row three ways, each a convention the repo already has rather than a
guess about English — a backticked label nearby (prose), the `register("...")` call the
comment sits above (pre-#143), the enclosing module's own `MENU_ROWS` (post-#143). Every step
is derived: `MECHANISM_GAPS` is filled from the modules' `MENU_GAPS` at registration, so
nothing is edited when a gap opens or closes.

## 4. Sub-shape 3, and the half that was actually wrong

*"the only one of the fifty-three that does anything"* has two halves and only one of them
can go stale by counting. #143 already fixed the ordinal — it reads *"one of the two"*, and
two is what `is_built` says over the submenu today. What three files still had wrong was the
**denominator**: `import-menu.tsv`'s 53 rows are **49 items, three separators and one
submenu**, and `command-inventory.tsv` splits the same submenu the same way, which is two
references agreeing rather than one being quoted. A separator cannot do anything, so *"of the
fifty-three that do anything"* quantified over a set four of whose members were never
eligible.

That is the **third** instance of one shape in two tickets. #152 found `469` to be 468 classes
plus a module descriptor, and its own first query read 427 rows where the document said 436
because `kind == "item"` silently dropped nine checkbox leaves. **A count is also a claim
about the population it counted over, and that is the half nobody writes down.**

## 5. Fourteen defects, and which instrument found each

| | where | what was false | since | found by |
| --- | --- | --- | --- | --- |
| 1 | `animator.py` | *"that dialog needs `GenericDialog`"* | #37 | the row gate, `label` |
| 2 | `calibration.py` | the same sentence | #37 | the row gate, `label` |
| 3 | `ui/stack_window.py` | the same, **plus #37 named as pending** | #37 | the row gate, `label` |
| 4 | `tests/test_stack_window.py` | the same, eleven lines above `match="Animator.run"` | #37 | the row gate, `label` |
| 5 | `opener.py` | *"shows a `GenericDialog` PyFiji has not got"* | #37 | hand read of the residue |
| 6 | `gaussian_blur.py` | three sentences: the row refuses, `MECHANISM_GAPS` carries it, the dialog is owed | #145 | the row gate, **`MENU_ROWS`** |
| 7 | `image_math.py` | three sentences, the same shape | #145 | `image-math.md`'s copy |
| 8 | `filters3d.py` | three rows named as waiting; one is | #106, #145 | the one-off `MECHANISM_GAPS` sweep |
| 9 | `rgb_stack_merge.py` | the second copy of that sentence | #106, #145 | the same sweep |
| 10 | `opener.py` | *"needs `Calibration.setFunction` to mean something"* | 6 days after it was written | hand read of the residue |
| 11 | `tiff_writer_reference.js` | *"expected to REFUSE ... only the reading half"* | #123 | hand read of the residue |
| 12 | `folder_opener.py` | 53 as the population a row can act in | never true | §4 |
| 13 | `url_opener.py` | the same denominator | never true | §4 |
| 14 | `tests/test_folder_opener.py` | the same denominator | never true | §4 |

> **Defects 1–4 are one row, and [#303](https://github.com/aseeber/PyFiji/issues/303) built it.**
> All four said `Animation Options...` was waiting on something, and each correction #153 made
> replaced *"needs `GenericDialog`"* with *"`Animator.run`'s `options` branch raises"* — a true
> sentence about a row that has since stopped raising, so all four were corrected again. That is
> the shape this section is about arriving one turn later: a claim sharpened onto the real gap is
> still a claim with an expiry, and the only difference is that the second wording named a branch
> a build ticket had to touch. The test at row 4 is gone entirely, replaced by assertions against
> `command-effects.tsv`'s cell.

**Five sentences said `GenericDialog` was absent three weeks after it landed, in five
files, and every one of them was about one menu row.** That is #96's finding restated with a
number on it: a comment about a class's behaviour, placed anywhere but where the behaviour is,
is a copy, and copies move apart.

**The `gaussian_blur.py` case is the specimen this ticket most wanted.** Three false sentences
in a docstring at `:25-30`, and the file's **own** correction at `:1057`, above `MENU_ROWS`. Not a
claim that disagreed with a table somewhere else — one that disagreed with the same file. It
is also the only finding that arrived through the `MENU_ROWS` source, which is the post-#143
shape #153's *"why now rather than later"* section is about.

## 6. What the gate cannot see, and it is the verb

`image_math.py`'s docstring says *"a click goes **through** `PlugInFilterRunner`"*. The gate
reads *"wants"* and *"needs"*, so it did not see it; what found it was
`docs/wayfinder/image-math.md`'s copy of the same claim, which does say *"needs"*. The finding
arrived one file away, in the direction that is useful.

Widening to *"goes through"* was measured and refused: that is how this repo describes **ij1's**
control flow, which is description and not owed work — the same reason the deferral idiom is
triaged and never gated. Three of the fourteen came instead from **one-off sweeps**, and that
split is worth stating rather than glossing: a rule can be unusable as a gate and productive
as a single human read. #152 recorded the same split for its 710.

The other residue is counted and named in `claim_audit`'s docstring: **25 sites read by hand,
7 real defects, 18 in six shapes** — names no row (6), a part of the class rather than the
class (4), standing under its own correction (3), wrong subject (2), an instance rather than a
mechanism (1), a wrapped sentence boundary (2).

> **CORRECTED BY [#171](https://github.com/aseeber/PyFiji/issues/171): both guards below went
> on the verb this ticket widened and neither on the verb already there.** `WANT` got
> `corrected_above` and the row gate; `CLAIM` — *"waits on"*, *"refuses at"* — got neither, so
> for a ticket the identical sentence was exempt at one verb and a finding at the other.
> `audit` is one loop over both now, differing in the single clause whose argument is per verb:
> `WANT` requires a row, `CLAIM` judges the class alone. That is `CONTEXT.md`'s
> hundred-and-seventeenth caution, and it is this section and §3 read as a rule rather than as
> one verb's residue.

## 7. Two things the tool learned about its own reading

**A `def` that only raises is not a transcription.** `auto_thresholder.get_threshold` exists
so *"that a citation into `AutoThresholder` lands somewhere true"*, and its whole body is one
`raise`. `transcribes` used to read the `def` and credit seventeen histogram algorithms nobody
wrote. `refusing_functions` closes it, and the payoff is that *"wants `AutoThresholder`"* can
be **sharpened rather than exempted**: it names `AutoThresholder.getThreshold` now, and the
tool answers correctly. A claim answerable at the granularity it is written at is the trade
this tool wants.

**A correction quotes the sentence it retires.** ADR 0007's `~~"~40"~~` is the house form, so a
correction written in this repo's own style *contains* the false claim verbatim — every one of
#153's own fixes tripped the gate on its own strike. And a findings document is a **record of
a moment**: `docs/wayfinder/gaussian-blur.md` keeps the paragraph #145 falsified and says so
above it, *"Kept as written because the reasoning it records is the reasoning #145 corrected"*.
Both were findings of the row gate's first run, and both must not be. `CORRECTED` reads the
three markers live in the tree — a `>` blockquote, a `~~…~~` strike, a parenthesis naming the
ticket — and requires a ticket number in all three, so an ordinary quotation is not an
exemption. **A check that demanded those paragraphs be current would be demanding the record
be destroyed.**

## 8. What this does not settle

* **The verbs.** *"goes through"*, *"shows"*, *"is expected to"* each carried a defect here and
  none is gated. The measured reason is in §6; the honest summary is that the gate covers the
  two verbs that name a wait and not the many that imply one.
* **The claims that name a ticket instead of a symbol.** #153's second specimen — *"wants the
  watershed half #85 named"* — lands in no pane, and an issue-state check would have flagged
  it *for the wrong reason*: #85 closed without building the watershed, which #107 did. A
  triage idiom for the shape was measured at **44 candidates**, nearly all attribution
  (*"built by #106"*, *"#52 was never what that row waited on"*), and refused: 44 for one
  specimen is the
  trade #124 built this tool to avoid.
* **The `note` column of `tiff-writer-reference.tsv`** still carries *"expected to refuse this
  row by name"* twice. It is a record of what was measured and is deliberately not retyped —
  `claim_audit` reads no `.tsv`, and that exclusion is measured (138 files, 31,575 lines,
  **zero** findings) rather than assumed.
* **The gate is per row, so a claim about a mechanism with no row is invisible.** Six of the
  twenty residue sites are that shape and every one was correct, so nothing is owed today —
  but the population that could hide a defect there is not bounded by anything here.

  > **THE OTHER HALF IS BOUNDED BY [#289](https://github.com/aseeber/PyFiji/issues/289), AND IT
  > HAD A DEFECT IN IT.** #171's bound below is over the **row-keyed** tables, which is the only
  > corpus every instrument here reads: `MECHANISM_GAPS` is filled from each module's
  > `MENU_GAPS`, a table of labels, and `owed_by_a_prose_ruling` iterates it. A refusal raised by
  > an arm **no menu row can carry** is in neither table, and `audit`'s own row exemption
  > (`:965-966`) cannot reach it either — so this bullet's *"not bounded by anything here"* was
  > about exactly that population.
  >
  > Taking every module-level string in `pyfiji.*` that carries a `Class.java:NN` citation and
  > subtracting the row-keyed tables gives **18 sentences over 7 modules** — `browser_launcher`,
  > `gel_analyzer`, `ij`, `new_plugin`, `options`, `rank_filters`, `simple_commands` — naming
  > **10 identifiers `transcribes` credits**. Nine are legitimate for the reasons the census
  > below already records; the tenth was `simple_commands`' `install` saying *"PyFiji has no
  > `ij.plugin.BrowserLauncher`"* over a class `browser_launcher.py:153` transcribes in full and
  > four rows run through. **First real defect this shape has produced**, and no `--check` in the
  > tree could see it.
  >
  > The corpus rule is derived and **not complete**: `ij._UNBUILT_ARMS` has ten sentences and one
  > carries a `.java:` citation, so it enters with one member. Widening
  > `owed_by_a_prose_ruling`'s corpus stays #171's decision to take, because that ticket refused
  > several designs for it after measuring them and a row ticket choosing one in an hour is how a
  > false green gets made. What #289 leaves is the number above and
  > `claim_audit.names_pyfiji_transcribes(sentence)` — the per-sentence reading lifted out of
  > `owed_by_a_prose_ruling` with no behaviour change, so the widening is a corpus and not a
  > reimplementation of the three parts whose agreement is the measurement.
  > `docs/wayfinder/simple-commands.md` §10.

  > **BOUNDED BY [#171](https://github.com/aseeber/PyFiji/issues/171), and the bound is two.**
  > That ticket asked whether `MENU_GAPS` should carry a machine-readable mechanism beside its
  > ruling, and the answer turned on this bullet: of the 28 identifier-shaped tokens inside the
  > sixteen prose rulings, exactly **two** resolve to something `transcribes` answers yes for,
  > and **zero** sites in the tree name either. `claim_audit.owed_by_a_prose_ruling()` is the
  > derivation and `report` prints it even at zero, so the population is bounded by a `len()`
  > rather than by a sentence. The other 26 are English words a menu path capitalised
  > (`Folder`, `Show`, `Image`) or classes this project has not transcribed — which is also why
  > parsing the rulings was refused: all 28 would land in an *exemption* set.
