# Both directions: what closing the tree found

[Close the tree: assert all 1065 rows, in both
directions](https://github.com/aseeber/PyFiji/issues/74), the closing ticket of
[map #64](https://github.com/aseeber/PyFiji/issues/64).

Ten build tickets put Fiji's menu tree on screen. This one asked whether it is *the same*
tree, which turns out to be a different question from the one the survey had been asking for
nine tickets — and asking it found four things, one of them a bug in the application.

## 1. The assertion that was missing, and how big the hole was

`tools/command_survey.py` asserted three things and all three ran **one way**: every label
PyFiji shows exists on Fiji's bar, every row sits where Fiji shows it, every registered
command names a label Fiji has. That asymmetry was chosen and is right — a row PyFiji shows
that Fiji does not is a transcription error, and a row Fiji shows that PyFiji does not was
the backlog — but it means **a PyFiji missing 800 rows passed all three**. The direction
that does not set the exit status was not merely unenforced; nothing measured it, so no
failure could distinguish a tree 40% built from a tree that had stopped building.

What replaced it is one comparison, and it covers four of the ticket's five clauses at once:
a **sequence diff** of the measurement's 1274 rows against PyFiji's, in document order, with
submenu titles and separators in the sequence rather than filtered out of it.

| clause | what the diff says |
| --- | --- |
| every row Fiji shows, PyFiji shows | the deletions, ratcheted at **7** |
| nothing PyFiji invents | the insertions, **0** and always red |
| in the same order | a reordered row cannot be aligned without an insertion, so also 0 |
| with the same separators | a separator is a row in the sequence, so a dropped one is a deletion |

The fifth clause — *the same accelerator, the same checkbox state* — is per row and is asked
only of rows the diff **paired**, because asking it of a missing row would report two faults
for one.

**The two halves need different things and so live at different ADR 0017 tiers.** Zero
insertions and zero reorderings is a claim about PyFiji: with no install it shows 600 of the
1274 rows and they are 600 rows *in Fiji's order with Fiji's separators between them*, which
is assertable on any checkout. The 7-row ratchet is a claim about the machine and needs
`--ijpath`; without one the pane prints the shortfall and says it asserted nothing, which is
the rule against a filter that becomes a silence. Splitting them is what stopped the strong
half waiting for the hard half.

### The result, on the team's install

**1267 of Fiji's 1274 rows**, 0 invented, 0 out of order, 0 drawn differently. The seven are
[#76](https://github.com/aseeber/PyFiji/issues/76)'s, by name:

    File > Open Samples > Tracks for TrackMate (807K)
    File > Import > N5
    Plugins > Shortcuts > *recent commands
    Plugins > Install PlugIn...
    Plugins > Tracking > TrackMate
    Plugins > Tracking > Load a TrackMate file
    Plugins > Tracking > Manual tracking with TrackMate

Named rather than counted, which is the difference between a ratchet and a budget: a build
ticket that lands one row and breaks another would keep the count at seven.

## 2. `difflib` is the whole mechanism, and two of its details are load-bearing

`SequenceMatcher` over `(path, kind)` keys, with:

- **`autojunk=False`.** The heuristic treats any element appearing in more than 1% of a
  sequence longer than 200 as junk to be ignored, and at 1274 rows the threshold is 13 — low
  enough to drop a repeated separator path from the alignment *silently*. A comparison that
  stops comparing is the failure mode the whole ticket is about.
- **`checkbox:off` collapsed to `item` in the key**, and the full kind compared separately.
  Both belong in the assertion, but in different halves: a checkbox drawn unchecked where
  Fiji draws it checked is a *state* disagreement about a row both trees have, and folding it
  into the sequence key reports it as one row deleted and a different row inserted — which is
  the one distinction the comparison exists to make.

**A reorder shows up as an insertion, not as a replacement.** `difflib` prefers
delete-plus-insert to a `replace` opcode, so the property that catches a row in the wrong
place is *"zero insertions"* rather than the replacement field. This is asserted, because it
is a claim about a third-party algorithm's choices and not something to reason about.

## 3. The accelerator comparison found the one divergence, and it was already measured

Both sides go through `QKeySequence`. The measurement records AWT's key code and a shift flag
and its `accel_text` column is *Java's* rendering — `Ctrl+Close Bracket` where Qt writes
`Ctrl+]` — so a string comparison against that column needs a hand-maintained spelling table,
and a table like that is wrong in the case nobody thought of. Rebuilding the sequence from the
**code** leaves one renderer on both sides; the codes coincide because ij1's come from
`convertShortcutToCode`, which emits ASCII (`VK_CLOSE_BRACKET` and `Qt::Key_BracketRight` are
both 93).

Over all 57 measured accelerators there was **one** disagreement, and it is closed:

> `Plugins ▸ Utilities ▸ Find Commands...` — `IJ_Props.txt`'s
> `utilities02="Find Commands...[l]"` gives ij1 a plain `Ctrl+L`, and `Menus.addItem` sets the
> `MenuShortcut` unconditionally (`:417-427`). The running Fiji draws **none** on that row,
> and keycode 76 in `Menus.getShortcuts()` belongs to `Plugins ▸ Utilities ▸ Focus Search Bar`
> — a bridge row which itself draws no accelerator at all.

Measured in [#15](https://github.com/aseeber/PyFiji/issues/15) and recorded in
[`fiji-vs-imagej1.md`](fiji-vs-imagej1.md) §6 as one of the eight things Fiji overrides rather
than adds. **[#109](https://github.com/aseeber/PyFiji/issues/109) read the mechanism and
reproduced it**: `net.imagej.legacy.search.SearchBarHacker.nullShortcut` removes the item, calls
`deleteShortcut()` and inserts it back at the same index, and `addSearchBar` then puts
`"Focus Search Bar"` at key 76 over ij1's entry. §6a has the disassembly. So the allowance list
this section described is **gone rather than shortened** — the accelerator comparison has
nothing allowed for, and a row drawn differently from Fiji's fails.

The second observable is the one that says who took the key, and it needed both tickets to
close: Fiji's shortcut table is 57 entries and PyFiji's was 56, mapping 76 to
`Find Commands...` where Fiji maps it to `Focus Search Bar`. The missing entry was keycode 57,
`*recent commands` — one of the seven rows above, so **the accelerator residue and the row
residue were the same residue counted twice**, and they were closed by two different mechanisms:
[#76](https://github.com/aseeber/PyFiji/issues/76) added the entry, #109 corrected the label at
76. Both tables are 57 now, entry for entry.

Both mechanisms are **install-gated**, on `plugins/Fiji_Plugins-3.1.3.jar` and
`jars/imagej-legacy-1.2.0.jar` respectively, so a bare checkout still shows ij1's `Ctrl+L` and a
56-entry table. That is ADR 0017 §4 rather than a divergence, and `--check` says so in those
words without asserting it — see `command_survey.GATED_WITHOUT_AN_INSTALL`.

## 4. The partition: ADR 0018 asked for three outcomes and the tree has eight

[ADR 0018](../adr/0018-refusal-classes.md) §5 said `File ▸ Open Samples`' partition assertion
generalises to the whole tree — every leaf is built, or refuses through one of three classes,
or is silent. Landing it, the buckets are eight, and the five extra are three later tickets
rather than scope creep:

| rows | outcome | whose |
| --- | --- | --- |
| 56 | runs | |
| 368 | refuses — `NotBuilt` | ADR 0018 |
| 54 | refuses — `NeedsMechanism` | ADR 0018 |
| 427 | refuses — `NotIj1` | ADR 0018, rows since [#69](https://github.com/aseeber/PyFiji/issues/69) |
| 140 | a rung of `Executer.runCommand`'s ladder, no table entry at all | [#70](https://github.com/aseeber/PyFiji/issues/70) |
| 12 | the popup's, answered by `MacroInstaller` whatever the table says | [#72](https://github.com/aseeber/PyFiji/issues/72) |
| 1 | `ImageJ.itemStateChanged` answers it and it is not a command | #70 |
| 1 | **silent** — `Process ▸ Repeat Command` | the standing ratchet |
| **1059** | | |

519 at the vendored floor, with the same eight buckets and `NotIj1` and the popup's empty.
The sum is an assertion rather than a tautology because `classify_row` returns exactly one
bucket per row and `silent` is the fallthrough: the total being right says every row reached a
branch, and `SILENT_ROW_RATCHET` says how many reached the last one.

## 5. The bug: a registry call inside the wrong conditional

**Three rows were labelled, enabled and silent on every checkout without an install**, and
this is the finding the tree-wide partition existed to make.

[#71](https://github.com/aseeber/PyFiji/issues/71) found that
`ui/main_window._build_menus` installed the bridge's 102 rows without registering them, and
added `executer.register_menu_rows()` — inside the `if menus.get_plugins() is not None:` that
gates the bridge. But the reason that call is needed is *"`executer._register_builtins` runs at
import, when the command table is still empty, so every row added after it is invisible to the
registry"*, and that has nothing to do with there being an install. `Menus.installPlugins`
reads `plugin00`-`plugin02` out of `IJ_Prefs.txt` and puts three rows in
`Plugins ▸ Shortcuts` — added after import, never registered, and silent.

**What hid it is worse than a missing test: `python -m pyfiji` is correct.** `__main__` loads
the preferences before importing anything that reads one — ij1's own ordering,
`ImageJ.java:160` — so `_register_builtins` happens to walk a tree that already holds those
three rows. The application is right by import order, the survey's own bare run is right for
the same reason, and a test module that imports `executer` at the top (all of them do) is not.
A registry whose completeness rests on import order is one refactor from three silent rows, and
`prefs.PrefsLoadedTooLate` polices that ordering for preferences and for nothing else.

The call is unconditional now. It is safe to call whatever ran before it — every branch is
guarded by `label in COMMANDS`, so it may only fill gaps, which
`test_registering_the_menu_rows_twice_changes_nothing` asserts because a version that
overwrote would replace `URLOpener` on the four `File ▸ Open Samples` rows PyFiji runs.

## 6. The mutation pass, which ADR 0014 keeps per batch

21 mutants over the four pieces of shared plumbing the ticket named — a props parser, a
`plugins.config` parser, an insertion-order rule, and a label-keyed table whose keys carry
load-bearing trailing spaces. **14 killed by the suite as it stood, 6 survivors, all now
dead**, one mutant not applicable.

The props parser killed all eight of its own, which is what a parser tested against 378
measured entries should do. Every survivor was in the other three, and **five of the six could
not change an answer on this install**:

- `addOrdered`'s `start = addPluginSeparatorIfNeeded(menu)` and the remembered index that
  method returns — two mutants, one cause. `addOrdered` has exactly **two** live callers here,
  both inserting into `Plugins ▸ wrmtrck`, which the loose-class scan creates empty: `start`
  is 0, so the mutant *is* the transcription.
- `<` rather than `<=` in the same loop, which needs two equal labels in one sorted region.
- `if (s.length()>=3)` in `installJarPlugins`' line filter — reachable (the blank lines in
  `TrakEM2_Archipelago`'s GPL header take it) and unable to change a row, because
  `installJarPlugin` returns on a line with no quote in it.
- `addPluginItem`'s `if (lastComma<=0) return`, where `<= 0` and `< 0` agree on all 398 of the
  install's config lines.

So three new tests build the case ij1 has and somebody's `plugins/` folder does not, and a
fourth counts what reaches the filter rather than asserting the line that cannot matter —
naming a redundant line rather than asserting it is `CONTEXT.md`'s thirty-ninth caution.

**One of those needed two attempts, and that is the method finding.** The `<=` mutant survived
the first test written specifically to kill it, because the test compared the resulting label
list and two rows called `Zebra` read the same in either order. A stability property is
invisible to any comparison that is a function of the values; what separates them is *which
object* moved, so the assertion is `menu.items[3] is first`. `CONTEXT.md`'s forty-seventh.

**The sixth survivor was a real gap.** Stripping a jar row's label before keying the command
table takes `TurboReg ` out of the table and leaves the row on screen: the tree stays
byte-identical, 31 trailing-space keys become 30, and one row goes silent. Every test stayed
green because the jar rows exist only at tier 3 and no tier-3 test asked whether a row still
*answered* — which is exactly the hole the tree-wide partition closes, so the fix is the
partition asserted at tier 3 rather than a fifth test here.

## 7. What this ticket did not close

- **The seven rows.** #76's, unchanged by this work and now named by a ratchet instead of by a
  comment.
- **`Find Commands...`' accelerator.** [#109](https://github.com/aseeber/PyFiji/issues/109);
  the mechanism is `imagej-legacy`'s and reading it is a third-party source read.
- **The ROI popup.** [#104](https://github.com/aseeber/PyFiji/issues/104)'s eight hard-coded
  `ImageCanvas.addRoiPopupMenu` rows are a **third surface** and are in no inventory here, so
  they are not in the 1274 and this ticket's completeness claim does not reach them. The claim
  is stated in terms of the two surfaces `command_inventory.js` walks — the menu bar and the
  one popup `Menus` holds — rather than in terms of *"every menu"*, and #104 stays on the
  frontier as its own ticket. Deciding it rather than inheriting it was the ticket's ask; the
  decision is that closing over a surface nobody has measured is a build ticket, not a closing
  assertion.

## Correction from #76: the seven are built, and one of this doc's sentences was too kind

[#76](https://github.com/aseeber/PyFiji/issues/76) closed the residue this document ends on.
`MISSING_ROW_RATCHET` is **0**, `ROWS_WITH_INSTALL` stood at **1274**, and the accelerator
allowance count went 56 → 57 because `*recent commands` was the missing key and the missing row
at once.

**That pin moved twice after #76 and this sentence did not**, which is what
[#241](https://github.com/aseeber/PyFiji/issues/241) was raised by:
[#104](https://github.com/aseeber/PyFiji/issues/104) added the eight ROI-popup rows and
[#170](https://github.com/aseeber/PyFiji/issues/170)'s launch found four the walk predated, so
`ROWS_WITH_INSTALL` is **1286** today. It is stated in the present tense here on purpose —
`tools/prose_pins.py` checks a present-tense claim naming a pin against the pin, and this is
the claim it was built by finding. The **1274** above stays in the past tense because it is
true of #76 and a ratchet must not fire on a dated record.
`tools/menutree.py --check --ijpath` exits 0 for the first time: its five named popups were
these five, and three of them disagreed on a measured **width** as well as a row count, which
is the sharper check a row landing in the wrong menu would have failed.

§4's partition moves with it — `1066` rows, `57 runs / 366 NotBuilt / 54 NeedsMechanism / 435
NotIj1 / 140 ladder / 1 item-state-only / 12 popup / 1 silent` — and the `NotBuilt`/`NotIj1`
line moved for a reason this document did not anticipate: #69's branch tested the *jar* where
ADR 0018 says the axis is the namespace. See that ADR's #76 addendum.

**And §7's scope note about #104 stands unchanged.** What does not stand is the confidence with
which this document repeated the account of the five `jars/` rows. It called them *"five from a
`plugins.config` inside `jars/`"*, which is where they are, and inherited *"they arrive through
`addExtraPlugins`"*, which is not how. The number that disproved it — `Menus.jarFiles size` =
100 — was in `command-inventory-env.tsv` while this was being written. `CONTEXT.md`'s
forty-ninth caution.

## Correction from #237: §1's three assertions ran one way, and for 106 rows they ran no way

[#237](https://github.com/aseeber/PyFiji/issues/237) is the census
[#197](https://github.com/aseeber/PyFiji/issues/197) asked for — *are the 62 it fixed the only
ones?* — over the whole tree, by four modalities: by fixture, by artifact, by assertion text, by
instrument. **9 candidates, 3 confirmed, 6 refuted**, and every one of the nine was settled by
perturbing one side and watching the assertion rather than by reading the code.

The one that matters is not a test. It is §1's own three assertions, the ones this document opens
by calling *"the asymmetry that was chosen and is right"*.

### The chain, and why nothing could see it

`reference_leaves()` reads `command-inventory.tsv`. PyFiji's side reaches the same bytes:

    MainWindow → fiji_bridge.install → src/pyfiji/fiji_bridge_rows.tsv
                                     ← tools/bridge_rows.py, wholly from command-inventory.tsv

`bridge_rows.py --check` holds that table byte-identical to what the inventory implies, which is
what makes the generator trustworthy and is also exactly what closes the loop. So for the **106
leaves** the bridge installs, *"every label PyFiji shows exists in Fiji's menu bar"* was the
inventory agreeing with itself, and the registry assertion over the same 106 labels was closed by
the same chain — one table line writes both the `MenuItem` and the `menus.get_commands()` entry.

**Proved, twice, with the disk actually edited and restored.** Relabel
`Edit ▸ Options ▸ Task Monitor Bar...` to `...BarZZ...` in the inventory, regenerate the way the
repo mandates, run `--pane pyfiji --check --ijpath`: **exit 0**, twelve green assertions, PyFiji's
bar drawing and `Executer` registering a label no Fiji menu anywhere has. Move the same row into
`Plugins ▸ Utilities` — where the bridge already has a contiguous block, so no parent and no
separator moves and the generator's own count ratchet has nothing to refuse — and it is **exit 0**
again with *"ok every row PyFiji shows sits where Fiji shows it"*. The control locates the seam:
the same perturbation on a transcribed row (`Process ▸ Sharpen`) goes red.

A first attempt at the move perturbation is worth recording, because it does **not** reproduce and
the reason is a real guard. Moving the row to `Help ▸` empties its block, `bridge_rows`' count
ratchet refuses to regenerate (*"rows: 142 against 143, separators: 23 against 24"*), the stale
table keeps drawing the row where it was, and `misplaced` fires. **A closed comparison can be
masked by a neighbouring ratchet that refuses the edit**, so a perturbation that comes back red is
not yet evidence the comparison is open — check which assertion went red and why.

### The second opinion existed, was written down, and nothing had asked it

This is the part worth carrying. The hole was not a missing oracle:

| the bridge's | oracle | ticket |
| --- | --- | --- |
| 52 `command:` rows | `scijava_index.menu_paths` — `META-INF/json/org.scijava.plugin.Plugin` in the class-path jars | [#199](https://github.com/aseeber/PyFiji/issues/199) |
| 54 `script:` rows | `bridge_rows.derive` — `plugins/Scripts`, `plugins/<Dir>`, `{jars,plugins}/*.jar!/scripts/` | [#238](https://github.com/aseeber/PyFiji/issues/238) |

Both were already ratcheted by `bridge_rows --check --ijpath` against the **table**. Nobody had
asked them about the rows PyFiji **draws**, and those are two different subjects for a reason
`install` states in its own body: a row whose parent submenu this install has not got is skipped.
`command_survey.install_bridge_paths` joins the two readers, maps the three
`scijava_index.DISAMBIGUATED` rows into the inventory's spelling, and the pane asserts
`bridge_closure` over them. On the team's install: **106 of 106**, at exit 0, and the relabel
perturbation is now the only red assertion in the run.

Without `--ijpath` there is no second opinion to be had, so it declines rather than softening —
`DECLINED bridge:`, the shape [#228](https://github.com/aseeber/PyFiji/issues/228) settled, joined
by `check_sweep`'s `undeclined:`/`unprintable:` pair. **Which is the general form of this whole
finding: a comparison closed over its own derivation is a decline that never declared itself.**

### The second and third, and the one that is somebody else's

**`tests/test_cache_samples.py:141` — 6 of 36.** The autouse `_fiji_rows` fixture writes
`open-samples-menu.tsv`'s own `entry` cell into `menus.get_commands()` and the expected side
re-reads the same column. Exhaustive per-row mutation: 36 runs, 30 fail, **6 pass**, and the six
are the install-supplied rows. [#236](https://github.com/aseeber/PyFiji/issues/236) repairs it at
the layer #197 found — `MainWindow` already builds all 62 — and #237 does not touch it.

**`command_survey.report_backlog`'s partition identity, and a comment that denied it.**
`sum(len(g["rows"])) == len(rows)` over a `groups` built from that same `rows` list one line
above: `backlog_groups` appends every member to exactly one bucket and drops none, so both halves
are properties of the loop. Its `FAIL` branch was unreachable — rewriting every `tier` in
`command-effects.tsv` to a value the tool has never seen leaves the partition bit-for-bit the same
size, deleting every data row of that file leaves it green, and 2000 randomised row lists produce
red=0. The comment above it said the two sides *"are built by different walks"*; by the time
`backlog_groups` runs, `tier` is a plain field `backlog_rows` set. **A comment that explicitly
denies a tautology is what keeps it alive through review** — the same thing #197 found in
`test_zproject.py`'s docstring, and it was mirrored verbatim in `tests/test_menus.py`.

What replaces it is the claim the identity only looked like: `command_survey.TIERS` is ADR 0014's
tier vocabulary named once, and a group key must be a named submenu at one of its four values.
Under the drift perturbation the retired identity is green and **41 of the 71 keys** are named as
unspellable. Under the *emptied* reference both are green — and that one is caught four ways in
`pane_tier`, one pane up, which is where it always was. So the identity was never what protected
anything.

### The six refuted, so nobody re-raises them

`test_bridge_rows.py:330-349` and `:353-394` — the committed table is a materialised seam and a
hand-edit **is** caught. `test_qt_origins.py:122` — 0 of 609, the rule is re-derived from each
row's recorded inputs and never from `rule_x`/`rule_y`. `test_menu_geometry.py:3221` — 0 of 24,
and the latent hole is closed four lines below at `:3225`. `samples_survey.py` and
`url_open_survey.py`'s digest panes — all 37 individually falsifiable by perturbation.

### The open question: this stays a census, and what goes standing is the control

#237 asked whether a standing check is possible. **It is not, in the shape proposed, and the
reason is a property of the predicate rather than of the effort.**
[#192](https://github.com/aseeber/PyFiji/issues/192)'s `tools/join_keys.py` was the model — walk
the AST, find every assertion, refuse to pass until somebody declares what each side's ultimate
source is. `join_keys` works because *"is this column a key in that table under this row filter"*
is **decidable from the table**: a wrong declaration goes red. *"What is this side's ultimate
source"* is a whole-program provenance question across a generator, a committed file and a GUI
boot, and nothing can check the declaration. A ratchet of 77 unverifiable rulings is green the
moment the 77 exist — [#212](https://github.com/aseeber/PyFiji/issues/212)'s residue with only one
of its two directions, and #214's *a count is honest only where every member of it is owed the
same thing* has nothing to say about a list where no member is owed anything checkable.

The census's own arithmetic is the argument against reading, too. The mechanical pass raised **77
hits needing hand reading**; the hand reading raised **9 candidates**; perturbation confirmed
**3**. Three of the six refuted looked stronger than the three that survived, and #197's method
note says the same thing one ticket earlier: seven claims to independent refuters, **six came
back refuted**, and *"what settled each was a perturbation, not a re-read"*. A declaration ratchet
asks 77 sites for exactly the reading that was wrong two times in three.

**What goes standing instead is the positive control on the comparison you already care about**,
and it is decidable, cheap, and already this repo's idiom in three places before this ticket:
`test_bridge_rows.py`'s two hand-edit cases, and
`test_the_comparison_fails_on_a_dropped_row_an_invented_one_and_a_swap` — *"the check that the
check fires"*. #237 adds three more. The oracle is the exit code of the perturbed run, which is
the one thing in this whole area that cannot be argued with.
