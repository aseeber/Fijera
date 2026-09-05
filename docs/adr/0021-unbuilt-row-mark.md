---
status: accepted
date: 2026-09-04
deciders: aseeber
supersedes:
superseded-by:
---

# 21. PyFiji draws one thing AWT does not: a red label on every row a click will refuse

## Context

[ADR 0006](0006-classic-menu-appearance.md) decides that PyFiji reproduces AWT's classic
owner-drawn menu rather than writing it off as a platform artefact, and
`src/pyfiji/ui/menu_style.py` is that decision as code — a transcription of
`AwtMenuItem::DrawSelf`'s `IsTopMenu()`-false branch, every number in it read off a capture
or off jdk8u's source.

[#285](https://github.com/aseeber/PyFiji/issues/285) is a complaint that decision cannot
answer. PyFiji shows **527** leaves and **71** of them do their work. Nothing on screen says
which. A user browsing the menus discovers a row is unbuilt by clicking it and reading a
refusal, and that is the whole of the complaint. Reproducing AWT exactly is precisely what
makes it unanswerable: Fiji's rows all work, so AWT's menu has no vocabulary for a row that
does not.

So this is a different question from ADR 0006's, which is why it is a different record. ADR
0006 asks *what does a faithful menu look like*. This asks *what may PyFiji draw that Fiji
does not*, and the answer is not "nothing" — it is "one thing, chosen so that it removes
itself".

## Decision

**A row a click will refuse, and that a ticket could still discharge, has its label drawn in
`menu_style.MARK_TEXT` where AWT would draw it in `fiji_menubar.MENU_TEXT`. Always on, no
preference, no stored state. Leaf rows only.**

### 1. The population is `executer.owes_a_ticket`, which is map #140's backlog

**351** rows today, in 71 groups. Not "every row that refuses" and not "every row that is not
built" — the mark means *somebody could build this*, so four things are subtracted, in the
order a click meets them:

* **the repeat slot** (1 row), which re-dispatches whatever it holds;
* **rows with no command-table entry** (100), answered by `else_branch`'s ladder — they owe a
  *mechanism* rather than a transcription, and §4 below counts what that leaves;
* **`NO_TICKET_COMING`** — `NoFaithfulForm` (1 row, `Help ▸ Update ImageJ...`) and `NotIj1`
  (0 today, because there is no install). Map #140's Destination counts a cited refusal as
  answered, so marking these would promise work nobody will ever do;
* **`delegated_to_fiji()`** (2 rows), the labels `IJ_Props.txt` gives an `ij.*` class and
  `MenuRefresher.overrideCommands` retargets to `sc.fiji.compat`. This is
  [#151](https://github.com/aseeber/PyFiji/issues/151)'s finding at the tier where it had not
  been applied: `register_menu_rows` already follows the retarget when an install is loaded,
  and on the bare tree both rows went on refusing in ij1's name.

The consequence that makes it checkable: **the marked count is then exactly the backlog** —
the same number `.claude/ralph/campaign.ps1`'s stall detector and `tools/destination_check.py`
watch. `tests/test_menu_marks.py` asserts the built widgets and
`command_survey.backlog_rows()` name the same set, reached from opposite directions: one asks
PyFiji's registry, the other joins the measured inventory to the measured effects table. A
disagreement is a finding in one of them.

### 2. The predicate is `executer`'s, and the survey delegates to it

`tools/command_survey.py`'s `is_built` was the only implementation, and its docstring argued
that it had to be: *"a survey that asks the registry whether the registry is right is a
tautology"*. That argument was sound while the only consumer was a survey. It is outgrown,
because `ui/menu_style.py` cannot import `tools/` and a `src/`-side copy would be a second
spelling of one predicate — the shape [#141](https://github.com/aseeber/PyFiji/issues/141),
[#168](https://github.com/aseeber/PyFiji/issues/168) and
[#198](https://github.com/aseeber/PyFiji/issues/198) each found, each time after it had
already drifted.

**The cost is real and is not hidden**: grader and graded are one, so `--check`'s partition
can no longer catch a bug *inside* the predicate. §3 is what replaces it.

Nothing is generated from `tools/` into `src/`. That is the shape
[#237](https://github.com/aseeber/PyFiji/issues/237) found producing 105 tautological leaves,
and a table generated between campaign waves would be stale nightly.

### 3. The oracle is a click, in the direction reading cannot answer

For every one of the 351 marked rows, `tests/test_menu_marks.py` invokes the row's command
and requires a `NotTranscribed`. All 351 raise. That is #141's direction — eleven rows read as
running that raised when clicked — and it is the half no reading of a class name settles.

**The other half is asserted narrowly, and the choice was measured rather than preferred.**
#285 offered a harness that tears down or a narrower assertion. Invoking the unmarked half was
tried: `File ▸ Open...` reached `ui/open_dialog.run_open`, a native file dialog, and the
process blocked until a `faulthandler` alarm killed it at 120 s. A teardown harness cannot
unblock a modal dialog, and `tests/conftest.py`'s `_no_leaked_dialog_door` records the same
hazard killing the whole suite once already. So:

* the **105** unmarked rows that cannot do work are invoked, and their outcomes pinned: 103
  raise `NotTranscribed`, and `Process ▸ Repeat Command` and `Help ▸ Examples ▸ Autorun
  Examples` return;
* the **71** rows the predicate calls built are **not** invoked. That is the residue, it is
  exactly the `runs` bucket, and what covers it instead is each module's own ticket against
  measured cells plus `test_command_registry.test_every_label_outside_built_labels_refuses_
  by_name`, which clicks the complement of every `BUILT_LABELS`. 61 of the 74 unmarked rows
  with a registry entry sit in a module that declares one; 13 are single-label modules where
  the class name is the whole claim.

456 of the 527 rows are therefore clicked by this oracle.

### 4. What is still unmarked and still refuses, counted

#285 §1 said the cost was one row. Measured, it is **103**:

| unmarked and refusing | rows |
| --- | --- |
| the ladder — 85 `Help ▸ Examples` rungs and 15 `File ▸ Open Recent` paths | 100 |
| `NoFaithfulForm` — `Help ▸ Update ImageJ...` | 1 |
| delegated to `sc.fiji.compat` | 2 |

As `tools/command_survey.py --pane pyfiji` reports it, with the team's preferences loaded.
`tests/test_menu_marks.py` sees **88** of the same three kinds, because the suite runs with
`prefs.reset()` between tests and a preferences file with no recent paths draws no
`File ▸ Open Recent` rows — which is why the test pins the 85 and the composition rather than
the total. A literal total would be a claim about which preferences file is on disk.

Of the 176 unmarked rows, 71 work, 2 return without doing anything, and 103 refuse. The mark
therefore answers #285's complaint for 351 of the 456 rows that do not work, and a user who
clicks a `Help ▸ Examples` row still meets a refusal with no warning. That is a real
shortfall and it is left standing rather than papered over, because the ladder's four
mechanisms are a different unit of work from a transcription — they are `LADDER_GAPS`, not
tickets — and widening the mark to cover them would break §1's whole property, that the
marked count *is* the backlog. It is raised as its own ticket.

Two further residues, both small and both counted: the mark yields on a **selected** row,
where `MARK_TEXT` on `HIGHLIGHT` measures 1.15:1 and would be unreadable rather than
informative, and on a **disabled** row, where AWT's emboss already says something and no row
in the tree is disabled (0 of 1278, measured).

### 5. It is a red label and not a glyph, because the gap was measured

#285 asked for a red asterisk after the label and asked the measurement that would settle it:
*what is the minimum pixel gap between label end and the accelerator column, across all 351
marked rows?* Answered with real `QFontMetrics` over the real laid-out rects: the minimum is
**1 px**.

It has to be. AWT sizes a drop-down to its widest item and gives every item that width, so the
widest label in a popup ends exactly `POPUP_WIDTH_PAD` short of the accelerator column — and
in eight popups that widest row is a marked one. An asterisk advances 6 px in ij1's menu font
and a space and an asterisk 10, so **12 of the 351 have no room** and 10 have not even 6.
`sizeFromContents` could not be widened to make room:
[#201](https://github.com/aseeber/PyFiji/issues/201)'s driven geometry references hold
PyFiji's rows to Fiji's rect for rect.

#285's own fallback is what that fires — *"if any row has no room, the fallback is red label
text for all 351, consistently, never mixed"* — and consistency is the reason it is all 351
rather than an asterisk on the 339 that would fit. A mark that means one thing on some rows
and another elsewhere is worse than a plainer mark that means one thing everywhere.

The check column was ruled out earlier and by measurement too: it is reserved width on every
row and needs no gap at all, but of the 10 `checkbox:off` rows **7 would be marked**, and all
seven are `Image ▸ Type`, where the check mark carries the image's current type.

`MARK_TEXT` is `(221, 0, 0)` — derived, not picked: the brightest pure red clearing WCAG 2.1
SC 1.4.3's 4.5:1 against the measured `POPUP_BACKGROUND` (4.523; `(222, 0, 0)` gives 4.488).
The threshold is corroborated by the palette rather than imported into it — `HIGHLIGHT_TEXT`
on `HIGHLIGHT`, both transcribed from Windows, measures **4.50**.

### 6. Leaf rows only

Parents are not marked. `Analyze` is 0 of 28 and `Window` 0 of 5, so a user still has to open
those menus to see they are entirely dead; that is a known and accepted cost. The menu bar is
a different style path (`IsTopMenu()`-true, which `menu_style.py` explicitly does not draw)
and #201's driven references are of the bar, which makes it the riskiest surface in the app.

Two of PyFiji's three menu surfaces are marked and the third is not. The ROI popup is
(`ImageCanvas.addRoiPopupMenu`, 7 of its 8 rows), because every row there carries `ij` as its
listener and a click goes to `Executer`. The image popup is not: its rows reach
`MacroInstaller.actionPerformed` with no `Executer` in the path, so whatever `COMMANDS` holds
under a shared label is not what a click there reaches, and marking from the table would be
marking rows on evidence about somebody else's.

## Consequences

**The divergence is self-extinguishing, and that is the justification.** With map #140's
Destination answered, `owes_a_ticket` returns False everywhere, no label is red, and PyFiji's
drop-downs are byte-identical to Fiji's again — #285's own phrasing is *"at 431 of 431
answered"*. The mark is visible in exact proportion to how much work is left, and it removes
itself by being right. No other divergence from ADR 0006 has that property, and one that did
not would need a much stronger argument than this one.

**`sizeFromContents` is untouched**, so no rect moves and #201's seven red geometry references
stay exactly the seven they were. A metric change here would have read as theirs.

**A colour now enters the menu palette that no capture contains.** It is deliberately not in
`pyfiji.fiji_menubar`, which is the measured palette and is compared against captures; it
lives in `ui/menu_style.py` with its derivation beside it, and `relative_luminance` /
`contrast_ratio` are there rather than in the palette module for the same reason.

**Two tickets are now watching one number.** If the mark and `backlog_rows()` ever disagree,
one of them is wrong, and `tests/test_menu_marks.py` is where it surfaces.

## What the first row ticket moved

[#295](https://github.com/aseeber/PyFiji/issues/295) built all eight `Image ▸ Zoom` rows —
the first ticket off the queue since the mark shipped, and therefore the first evidence that
the divergence really does extinguish itself. Recorded here rather than edited into the
Decision above, for ADR 0014's reason: a decision record should show what it was decided on.

Every figure below is one command away. `python tools/command_survey.py --pane backlog` prints
the first two and `--pane pyfiji` the third; the rest are arithmetic over those, and the
arithmetic is written out so a reader can check it rather than trust it.

| §  | figure | was | is |
| -- | --- | --- | --- |
| 1  | marked rows | 351 | **343** |
| 1  | groups they sit in | 71 | **69** |
| 3  | rows the predicate calls built, so not invoked | 71 | **79** |
| 3  | rows this oracle clicks (343 + 105) | 456 | **448** |
| 4  | unmarked rows (527 − 343) | 176 | **184** |
| 4  | of those, rows that work | 71 | **79** |
| 4  | marked, of the rows that do not work (527 − 79) | 351 of 456 | **343 of 448** |

§4's table of 103 does not move: the ladder is still 100 rungs, `Help ▸ Update ImageJ...` is
still the one ruling, and the two `sc.fiji.compat` rows are still delegated. Neither does the
2, nor the 105 that follows from them. **A row ticket takes rows out of the marked half and
puts them in the working half, and touches nothing else** — which is the shape the mark was
designed to have and had not yet been shown to have.

**§5's pixel measurement was not retaken and its population has moved.** The 1 px minimum and
the *12 of the 351 have no room* were read on 2026-09-04 over the rows marked that day; eight
of those rows are no longer marked. Retaking it needs `QFontMetrics` over laid-out rects,
which the suite can do, and it would decide only whether the fallback the measurement chose
is still forced. It is left as the dated reading it is.

**One count in §3 did not reconcile and is flagged rather than corrected.** *"61 of the 74
unmarked rows with a registry entry sit in a module that declares one; 13 are single-label"* —
re-derived over the same 527 leaves it now reads **71 of 82, with 11 single-label**. 74 → 82
is the eight Zoom rows exactly, but 61 → 71 is ten and 13 → 11 is minus two, so one of the two
readings used a different predicate somewhere. #295 did not chase it: nothing asserts the
split, which is why it could drift, and finding out which reading is right is a ticket of its
own rather than a line in this one.
