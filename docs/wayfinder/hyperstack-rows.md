# `Image ▸ Hyperstacks`' last three rows — one statement, two verdicts, and a class that was never the wall

[#317](https://github.com/aseeber/PyFiji/issues/317). Three rows, two ij1 classes, and the
submenu's whole answer turns on **where each row's committed cell can see**. No Fiji was
launched and no reference was taken: what decided all three is
`docs/wayfinder/command-effects.tsv:209-211`, already committed, read beside 523 lines of Java.

The modules are `src/pyfiji/ij1/hyper_stack_converter.py` and
`src/pyfiji/ij1/hyper_stack_reducer.py`; the evidence is `tests/test_hyperstack_rows.py`.

> **Two rows of one class end at the same statement and land on opposite sides**, and the
> class the other row's four waiting callers had been naming since #335 turned out not to be
> in front of any of them.

| row | argument | verdict at #317 | verdict today |
| --- | --- | --- | --- |
| `Hyperstack to Stack` | `hstostack` | **runs** | **runs**, and its hidden arm is built (§10) |
| `Stack to Hyperstack...` | `stacktohs` | `NeedsMechanism`, `ij.gui.ImageWindow.close` | **runs** ([#580](https://github.com/aseeber/PyFiji/issues/580)) |
| `Reduce Dimensionality...` | `(none)` | `NeedsMechanism`, `GridBagLayout's column-growth pass` | **runs** ([#502](https://github.com/aseeber/PyFiji/issues/502)) |

**All three run.** §10 is #580's and is where the two converter rows stop being two answers.

---

## 1. One statement, two rows, two verdicts — and the cells are what separate them

`ij.plugin.HyperStackConverter` backs two of the three rows (`IJ_Props.txt:186`, `:187`), and
each of its two methods ends at the same line of Java:

    new StackWindow(imp2);      // convertStackToHS, :229
    new StackWindow(imp2);      // convertHSToStack, :311

In both, `imp2` is `imp` for the ordinary case, and `imp` already has a window. That is ij1's
**replacing** constructor — `ImageWindow.java:107-131` builds a second window over the same
`ImagePlus`, adds it to the manager, and closes the first at `:125`. PyFiji has the manager
half of that close (`ImagePlus.close`) and not the screen half, and the screen half is
`ij.gui.ImageWindow.close`, a mechanism `File ▸ Close`, `File ▸ Close All` and
`Image ▸ Stacks ▸ Stack to Images` were already waiting on.

So the two rows need the same thing. What separates them is `ij1/channel_splitter.py`'s rule,
written one submenu over for exactly this shape: *"What made #388's row refuse was that its
cell measured the source's window going away; this row's cell measures an error message, so
the divergence is not one this row's oracle can see."*

* **`Stack to Hyperstack...`'s cell measures the swap and nothing else.**
  `command-effects.tsv:209` moves one term on each specimen — `undo=1>0` — and `Undo.reset()`
  has exactly two call sites on the path through that constructor:
  `WindowManager.java:431` inside `removeWindow`, which `previousWindow.close()` reaches, and
  `WindowManager.java:48` inside `setCurrentWindow`, which `ImageWindow.java:131` calls. No
  statement of `convertStackToHS` above `:229` touches the undo slot. A transcription that
  stopped in front of the swap would match **none** of the one key the cell moved while
  presenting as a finished row.
* **`Hyperstack to Stack`'s cell is a proof of silence.** `:210` is `-` on both specimens,
  1 ms and 0 ms, because `:297-298` turns the image away:

        if (!(imp.isHyperStack()||imp.isComposite()))
            return;

  Both committed specimens are plain z-stacks — `1,17,1` and `1,16,1` — so `getNDimensions()`
  is 3 and neither predicate holds. That guard **is** the measured click, it is transcribed,
  and it reproduces the cell exactly. The replacement is behind it, on an arm no committed
  measurement reaches.

One class, one missing method, two rows, and the reference puts them in different buckets.

## 2. The row that runs has a real composite arm, and one arm of `new StackWindow` is a plain show

`convertHSToStack`'s work is not all behind the replacement. When `imp.isComposite()`, `:302`
builds a **new** `ImagePlus` and `:311` opens a window for an image that has never had one —
which takes ij1's `previousWindow==null` branch (`ImageWindow.java:132`) and does what
`ImagePlus.show` does, because `ImagePlus.java:509-515` picks `StackWindow` for any image whose
stack is longer than one and a `CompositeImage` always is. So on that arm `imp2.show()` is the
transcription rather than an approximation of one, and the row does its whole job:
`createImagePlus` and the `setStack` after it, the dimensions copied back, the colour model
reverted to `lut.grayscale()` (`ImageProcessor.java:2668-2681`'s `r[i]=g[i]=b[i]=i`), the
overlay handed across, and `imp.hide()` — not `close()`.

The one arm that refuses is the narrow one: a **non-composite** hyperstack that is on screen,
where `imp2 is imp` and the constructor replaces a live window. Named where it is, in
`convert_hs_to_stack`.

## 3. What a recorded `Hyperstack to Stack` replays is not what the click does

`convertHSToStack:236-237` writes `HyperStackConverter.toStack(imp);` into the Recorder under
script mode, and `toStack` (`:99-105`) is a different code path:

    if (imp.isHyperStack()||imp.isComposite()) {
        imp.setDimensions(1,imp.getStackSize(),1);
        imp.draw();
    }

`setDimensions(1, n, 1)` is a statement the clicked row never executes — the click's
non-composite arm sets `openAsHyperStack` false and rebuilds the window, leaving c/z/t where
they were. Two doors onto one command that do not agree, with the *recorder* selecting the
other door where `ij1/commands.py` records a modifier key doing it. `to_stack` is transcribed
for that audience even though nothing in PyFiji calls it.

## 4. The reducer is transcribed whole and the row still refuses, on the layout

`ij.plugin.HyperStackReducer` is 198 lines and every one of them is in
`ij1/hyper_stack_reducer.py`: `run`, `reduce`, the private overlay reducer, `showDialog`,
`dialogItemChanged`, `getNewDimensions`. Every widget the dialog asks for is built. The row is
a `MENU_GAPS` entry anyway, and what refuses it is one layer down:

    GenericDialog gd = new GenericDialog("Reduce");        // :160
    gd.addMessage("Create image with:");                   // :162
    if (channels1!=1) gd.addCheckbox("Channels ("+channels1+")", true);
    ...
    gd.addMessage(getNewDimensions()+"      ");            // :170
    gd.addCheckbox("Keep source", keep);                   // :172

ij1 gives every widget `gridwidth = 2` except a label/field pair, and this dialog has **no**
label/field pair — no `addNumericField`, no `addStringField`, no `addChoice`. So both of
`GridBagLayout`'s columns stay 0 px wide while every cell spans two, and
`generic_dialog.arrange_grid` raises. Measured under all three measurers
(`tests/test_hyperstack_rows.py`): **34 px needed against 0** under the zero-width one — the
insets alone — 160 against 0 at seven pixels per character, 250 against 0 at twelve.

That makes it the **sixth dialog** `arrange_grid` turns away and the **third row** filed in the
queue under that name, beside `Process ▸ FFT ▸ FFT Options...` and
`Edit ▸ Options ▸ Roi Defaults...`. The gap between six and three is `ij1/profiler.py:127-135`'s
rule: `Plot Profile`, `Profile Plot Options...` and `File ▸ Page Setup...` each stop on a
**widget** the layout never gets to price, so they are filed under the widget. This dialog has
no unbuilt widget in front of it, so here the layout is the answer.

**And that is why the row refuses rather than running on its guard.** Its cell is reproducible
— `:211` is `Reducer: HyperStack required` on both specimens, which `run:32-35` produces to the
log line — but the row cannot do its job on **any** image, ever, until that pass lands. `runs`
would have claimed otherwise. `Process ▸ FFT ▸ FFT Options...` and `File ▸ Page Setup...` set
the precedent from the other end: both of their cells are `-` (`command-effects.tsv:319`,
`:88`) and both are `NeedsMechanism`.

### `&&` is not `||`

    if (!imp.isHyperStack() && imp.getNChannels()==1) {

A **single-slice, multi-channel** image gets through: `isHyperStack()` is false for `3,1,1` and
the channel count is 3. So the row's guard admits an image its own name excludes, `showDialog`
draws one checkbox instead of three, and `reduce` copies three channels of one plane each.
Read from the source; no committed cell is that shape.

## 5. The reducer was never what the four callers were waiting on

`ij1/channel_splitter.py`, `ij1/filters3d.py`, `ij1/binner.py` and `ij1/channel_arranger.py`
each refused an arm naming `ij.plugin.HyperStackReducer`, and
`docs/wayfinder/hyper-stack-maker-rows.md` §8 counted *four callers waiting*. The class is now
here and **not one of the four moved**.

All four reach it through one function — `ChannelSplitter.split` (`ChannelSplitter.java:78`,
`:87`) — and that function has a statement of its own that PyFiji cannot write:

    if (imp.isComposite() && ((CompositeImage)imp).getMode()==IJ.GRAYSCALE)
        IJ.run(imp2, "Grays", "");                      // :89

The three-argument `IJ.run(ImagePlus, String, String)` runs a command against an image that is
not the current one by parking it with `WindowManager.setTempCurrentImage` and putting the
previous one back. `ij1/batch_measure.py:44` already named that door for `Analyze ▸ Measure`.
The `Grays` command itself is built (`ij1/lut_loader.py`), so what is missing is the door.

The other candidate wall came down on the way past. `:80-83` is

    ImageStack stack2 = new ImageStack(width, height, size);   // create empty stack
    stack2.setPixels(imp.getProcessor().getPixels(), 1);       // can't create ImagePlus will null 1st image
    ImagePlus imp2 = new ImagePlus("C"+c+"-"+imp.getTitle(), stack2);
    stack2.setPixels(null, 1);

— a stack of `size` **null** slots, with one real plane pushed in and taken straight back out
because the constructor refuses an empty first slice. ADR 0007's dense volume has no null
plane. But `ImagePlus.createHyperStack` (`ImagePlus.java:2668-2687`) is the *identical* three
lines, this ticket needed it for `HyperStackReducer.run:56`, and it is answered there: allocate
zeroed planes and record what that costs. The cost is one fork —
`HyperStackReducer.java:112-115`:

    if (stack2.getPixels(n2)!=null)
        stack2.getProcessor(n2).insert(ip, 0, 0);
    else
        stack2.setPixels(ip.getPixels(), n2);

With nulls, ij1 takes `setPixels` and the destination **aliases** the source's pixel arrays;
with zeros it takes `insert` and copies. The pixels are identical either way — `reduce` visits
every slot exactly once and inserts a full-width, full-height plane at `(0,0)` — and the
aliasing is unobservable on both paths that reach it, because each closes its source within
three statements (`HyperStackReducer.java:77-80`, `ChannelSplitter.java:21`). **ij1 itself
takes the `insert` arm on `run`'s other path**, where `IJ.createImage` allocates real black
planes; PyFiji collapses the fork to the arm a click selects.

So `split`'s hyperstack arm is **one call** from working, and this ticket did not build it: the
four rows behind it belong to other tickets and **no committed cell reaches `split` at all**
(`Split Channels` and `Arrange Channels...` both record the type guard;
`filters3d-reference.tsv` measures the static `Filters3D.filter` only; `Bin...`'s cell runs at
`zshrink=1`). There would be nothing to grade the build against.

`ij1/filters3d.py` needs one thing more even then: `ImagePlus.setImage(ImagePlus)`
(`Filters3D.java:136`), which reads `CompositeImage.getLuts()` at `ImagePlus.java:717` — an
accessor no file of this tree holds. `HyperStackReducer.run:70` is its other caller.

### The general form

Three tickets have now named three different mechanisms for one arm, each the furthest thing
its author could see: #88 named `RGBStackMerge.mergeHyperstacks`, #335 named
`ChannelSplitter.split` and then `HyperStackReducer` inside it, and #317 names
`IJ.run(ImagePlus, String, String)`. **A refusal that names the furthest class it can see
measures the reader's reach and not the distance.** `tools/claim_audit.py` catches the sentence
that goes *false*; nothing catches the sentence that is true and points too far.

## 6. The macro-fork table's arm is one no committed specimen can reach

`docs/wayfinder/macro-fork.tsv:209` files `Stack to Hyperstack...` as `checkbox`, site
`arg:checkbox@HyperStackConverter.convertStackToHS:183`, verdict *one arm of two*. That site is

    if (rgb) {
        gd.setInsets(15, 0, 0);
        gd.addCheckbox("Convert RGB to 3 Channel Hyperstack", splitRGB);   // :183
    }

so the widget exists **only for a 24-bit image**. Both committed specimens are 8-bit and
16-bit (`command-effects.tsv:209`), so neither run added the checkbox and neither arm of that
fork was taken. The `arg:` prefix already says the site is argument-dependent; what the cell
adds is that on these two arguments there is no fork at all. Row `:210` reads `no fork site`
and is the same answer reached statically.

## 7. Two `ImagePlus` methods this submenu needed

* **`getBytesPerPixel`** (`ImagePlus.java:1401-1407`) — and it is **not** `bit_depth()/8`.
  RGB is 24 bits and **four** bytes, because ij1 stores it one `int` per pixel with the alpha
  byte unused, so the obvious arithmetic is wrong by a third on exactly the type where a size
  estimate matters most. `HyperStackReducer.run:38` reads it to price the dialog's `(nMB)`
  label.
* **`createHyperStack`** (`:2668-2687`) — §5. ij1's own comment says it *"has been replaced by
  `IJ.createHyperStack()`"*, and the two are not interchangeable: `IJ.createHyperStack` wraps
  its result in a `CompositeImage` at `IJ.COMPOSITE` and copies no calibration, where this one
  does neither and does.

## 8. The numbers, and one that did not move

* **The destination moves by three** — `destination_check.py 317` is green: one row runs and
  two refuse by a mechanism the survey recognises.
* **The backlog moves by one**, 242 → 241, which is the smallest ratio any submenu ticket has
  posted here: a `NeedsMechanism` row stays in the backlog by
  [#147](https://github.com/aseeber/PyFiji/issues/147)'s precedent, so two of the three stay.
  `BACKLOG_GROUPS` does not move; `Image ▸ Hyperstacks @ invariant` survives on those two.
* **The mechanism queue moves by two**, 88 → 90, and **the vocabulary does not move at all**.
  Both refusals join queues that already existed: `ij.gui.ImageWindow.close` goes from three
  rows to four and `GridBagLayout's column-growth pass` from two to three. A whole submenu's
  refusal costing no new name is the case worth recording, because
  [#148](https://github.com/aseeber/PyFiji/issues/148)'s rule is written for the other one.
* **`port_barrier`'s three pins move 174 → 176, 204 → 208, 55 → 57** — and the third row
  contributes **nothing to any of them**. Its class is transcribed whole, so it adds no `def`
  that refuses; what stops it is a raise that was already in `generic_dialog.arrange_grid` and
  already counted. The two pins have spent three consecutive entries saying a *rise* cannot be
  read as coverage lost; this is the other direction and the sharper half — **coverage can be
  gained with no movement in either**.
* **`silent_arms`' `ROW_EXPOSURE` moves 99 → 100**, and the one row is `Hyperstack to Stack` —
  the ticket's only label declared outside a gap table, on a module that leaves four things
  out. It is a bound: the absence a click can reach there needs a hyperstack that is **not**
  composite and **is** on screen, so an ordinary composite takes the built arm and a windowless
  one takes neither. **And it is the pin that moved when the files were *staged*.** Both new
  modules were untracked while every ratchet ran green; `git add` is what put them in
  `git ls-files` and this count at 100. `prose_pins` and `range_citations` each learned that
  about their own test files; this is the same lesson on a third tool and from the other
  direction — not a fixture read as a claim, but a real module invisible until it was staged.
* **`claim_audit`'s residue does not move**, 44 either side. Two `MENU_GAPS` sentences arrived
  and neither added a class the tool cannot lift out — the first drafts of both did, at six
  between them, and trimming the call-site detail out of the *refusal* and into this document
  is what took it back to 44.
* **And the tool then found two findings in this ticket's own prose**, which is worth recording
  because both were true by its rule and false in fact. §5's heading and the
  `docs/map/decisions.md` entry each put *waiting on* immediately in front of a backticked
  `HyperStackReducer` — past tense in one and a negation in the other, the two idioms
  `tests/test_claim_audit.py`'s `LEGITIMATE` set already names — and `CLAIM`'s regex reads the
  verb and the target and nothing between them. The corpus is `git ls-files --cached --others`,
  so an **untracked** new document is already in it: the tool caught both before the commit,
  which is the opposite of what `prose_pins` and `range_citations` each learned the hard way.
  Both sentences were reworded rather than exempted.

## 9. What is not done

> Written at #317 and corrected in place at #580; a struck bullet is one a subsequent ticket
> paid, kept because the ticket's own estimate of what the submenu owed is part of its record.

* ~~**`ij.gui.ImageWindow.close`**, now four rows deep~~ — built at
  [#501](https://github.com/aseeber/PyFiji/issues/501), and this row was the one of the four
  it did not free. See §10.
* ~~**`GridBagLayout`'s column-growth pass**, now three rows deep~~ — no row is filed under it
  at all since [#502](https://github.com/aseeber/PyFiji/issues/502), which measured that
  `GenericDialog.showDialog` returns before `pack()` under macro options. The pass is still
  absent and `generic_dialog.arrange_grid` still refuses; what changed is that no measured
  click reaches it. #580's `Convert to HyperStack` dialog is the control on the other side:
  it lays out under the real measurer, which is what a *click* uses.
* **`IJ.run(ImagePlus, String, String)`**, which `ChannelSplitter.split:89`,
  `HyperStackReducer.run:67` and `ij1/batch_measure.py` all name, and whose parts are all here:
  `window_manager.set_temp_current_image` plus `executer.run`.
* **`ImagePlus.setImage(ImagePlus)`** (`:704-733`), for `filters3d.filter_hyperstack` and for
  `HyperStackReducer.run`'s windowless-and-not-keeping arm. ~~It needs
  `CompositeImage.getLuts()`.~~ — `ImagePlus.get_luts` landed with #580 and carries both
  arms, so what `setImage` still wants is its own eleven statements.
* ~~**`HyperStackConverter.toHyperStack` (`:33-97`), `shuffle` (`:251-294`)**~~ — `shuffle`
  landed at #580, and the clause this bullet used to carry about `toHyperStack` —
  ~~*"`toHyperStack` reads `imp.getLuts()` too"*~~ — is paid with it. **And the other half
  of what #317 said about that method was false when it was written**: `nothing in ij1 calls
  it either` is contradicted by `Projector.java:220`, which `ij1/projector.py` has named as
  its own refusal since #376 while quoting this file's reason for leaving the method out.
  See §10 and `projector.TO_HYPERSTACK_ABSENT`. **`reorderVirtualStack` (`:107-160`)** is
  still absent and needs `VirtualStack.setIndexes`, which PyFiji's two virtual stacks do not
  have — and `:207`'s own condition makes it unreachable, because nothing in this tree
  builds a virtual stack.
* **`src/pyfiji/ij1/__init__.py`'s prose census.** Re-run of `import-rows.md` §8's one-liner:
  **148 modules, 86 unnamed**. #316 read 142 and 80, #301's four modules and this ticket's two
  are the six between — so both figures are exactly where the arithmetic puts them, and both
  of this ticket's modules went unnamed as the last fifteen landings' did.
  [#351](https://github.com/aseeber/PyFiji/issues/351) ruled that adding a line per ticket
  hides the lapse, so the number is the only thing that moves.

---

## 10. #580: one statement, and both rows stop needing an answer

[#580](https://github.com/aseeber/PyFiji/issues/580) built `ImageWindow.java:107-131` and
`HyperStackConverter.convertStackToHS` whole. `Stack to Hyperstack...` runs on both committed
cells; the vocabulary entry `ij.gui.ImageWindow's replacing constructor` retires with one
label to its whole life.

### The committed cell is one key, and the other twenty are the assertion

`command-effects.tsv:209`'s `obs` is `undo=1>0` on both specimens and nothing else, which §1
read correctly three tickets before anything could be done about it. What that makes the test
is a claim about **absence of movement**: the undo slot empties, and the pixels, the labels,
the selection, the overlay, the threshold, the dimensions, the slice, the position, the
title, the display range, the calibration, the LUT, the properties, the image count and the
image order all stay where the reference left them.

Three of the unmoved terms are the replacing constructor's own behaviours rather than
incidental state, and they are why the cell is a sharper oracle than its one moved key looks:

* `img.chg=1` is `:123-126`. `changes` is cleared before `previousWindow.close()` and put
  back after, so the window being destroyed provably cannot raise a *"Save changes?"* dialog
  — and the image keeps the flag a filter gave it.
* `img.lock=0` is `:127-128` releasing what `:122` took.
* `titles=second|s.tif` is the list the close takes the image out of and `:131` puts it
  back into.

### Twenty-five statements is twenty-three paid and two named

`:110-111` is the arm that **inherits** the outgoing window's canvas instead of fitting a new
one, selected by `newCanvas` being false at `:87`. That needs a caller passing an
`ImageCanvas`, and ij1 has exactly four — `Converter.java:62`, `:65`, `:68` and `:71`, all
named absent in `ij1/converter.py` since #353. Neither of this class's two call sites is one
of them, so the arm has no door in this port and is named rather than built.

**A refusal's statement *count* is no better a price than #571 found its statement *number*
to be.** That ticket found `drawstring-rows.md` pricing a row off where it stops; this is the
same error one axis over, and #501's own entry made it: *"`:107-131` is twenty-five
statements of which the close is one"* was the right reading of the Java and two statements
too wide as a price on this port.

### The row that already ran had a refusal three statements below its guard

`convertHSToStack:311` is the same `new StackWindow(imp2)`, and for a non-composite
hyperstack that is on screen it is the *replacing* constructor exactly as `:229` is. So
`Hyperstack to Stack` ran from #317 with a `NotTranscribed` on an arm its own cell cannot
reach — `:210` is `-` on both specimens because `:297-298` turns a plain z-stack away — and
nothing in this repo could have said so. That is `ij1/channel_splitter.py`'s rule quoted in
§1, read from the side where it costs something: **a row whose cell measures a guard is a row
whose body is ungraded.**

### `new StackWindow(imp2)` is not `imp2.show()`

The two spellings are four statements apart in ij1 (`:226-229`) and they are different doors.
`ImagePlus.show:493` returns at once for an image that already has a window — which is the
input the replacing constructor exists for — so a port that reached for the nearest-looking
method would ship a silent no-op on exactly the case the statement was written for.
`image_plus.new_window` is the constructor seam and `ui/main_window.open_image`, which has
called itself this constructor's body since #38, is where `:84` and `:92` are read.

### Two readings the transcription produced that reading the Java does not give

* **`:213-217`'s LUT carry is dead for every plain stack.** `ImagePlus.getLuts` answers with
  exactly one LUT for a non-composite image (`:410-420`), `:212` requires `nChannels>1`, and
  `:214` discards an array shorter than `nChannels`. So the palettes survive a conversion
  **only when the source was already a composite**, whose override pads from `lut[0]` and
  cannot return a short array (`CompositeImage.java:575-587`). The code reads like a carry
  with a guard; it is a guard that always fires.
* **`static-writers.tsv:24` records the conditional write and not the unconditional one.**
  `:193` writes `splitRGB` inside `if (rgb)`, which neither committed specimen can draw;
  `:187` writes `ordering` on every click, and the table has no row for it. Both readers are
  inside `convertStackToHS`, so both reader sets are closed under any row set and the
  recorded verdict — *no later reader* — is right about the write it recorded and would have
  been right about the one it did not. It is the **harmless** half of
  [#577](https://github.com/aseeber/PyFiji/issues/577)'s finding and is asserted as its
  control.

### A docstring was wrong about ij1's call graph and a later module cited it

§9's `toHyperStack` bullet said two things at #317 and both were false by #580: that the
method reads a LUT accessor *no file of this tree holds* (`ImagePlus.get_luts` landed with
this row), and that **nothing in ij1 calls it**. `Projector.java:220` calls the five-argument
overload, and `ij1/projector.py` has carried `TO_HYPERSTACK_ABSENT` since
[#376](https://github.com/aseeber/PyFiji/issues/376) — *quoting this file's reason
approvingly*, inside its own refusal message.

Nothing in this repo could have caught either half. `claim_audit` reads **which class a
sentence names** and has no opinion on whether its explanation is true;
[#572](https://github.com/aseeber/PyFiji/issues/572) wrote that down for refusal *messages*
and this is the same blind spot reached through a **docstring a second module quoted**. The
general form is worth more than the incident: a refusal that borrows another module's reason
inherits that reason's defects, and the borrowing is invisible to every instrument here
because both sentences name the same class correctly.

### One divergence, named rather than left to be found

ij1's `:451` is `WindowManager.removeWindow(this)` and removes the **outgoing window** from
an `imageList` that already holds the incoming one, so the image never leaves the list.
`WindowManager` here keys on *images*, so `remove_image` takes the image out and `:131` puts
it back — at the **end**. An image that was not already last therefore moves in
`WindowManager.get_image_titles()`. Invisible on this row's cell, where `s.tif` is last on
both specimens; asserted in `tests/test_hyperstack_rows.py` with a third image so that it is
recorded rather than rediscovered.

### The other seven construction sites, and two sentences they made stale

`grep -rn "new StackWindow(\|new ImageWindow("` over the pinned tree gives **eight** outside
`StackWindow.java`. Two are this class's; two are `ImagePlus.show`'s own choice, which is not
a replacement at all (`:493` guarantees the field is null); and the remaining four plus
`GelAnalyzer.java:485` are replacements this port still does not make.

Two of their refusal sentences went stale on this landing and are re-pointed:

* `ij1/image_plus.set_stack` called `:867-878` *"a constructor `ij1/` has no toolkit to
  call"*. It has one — `image_plus.new_window` — so what keeps that arm out is a missing
  **oracle**, not a missing mechanism: neither of its two branches is reachable from a row
  that keeps the slice count on both sides of one, so nothing in `command-effects.tsv`
  grades it.
* `ij1/converter.py` said the four `new ImageWindow(imp, imp.getCanvas())` lines *"would owe
  a window constructor `ij1/` has no toolkit to call"*. They owe **one statement of it**,
  `:110-111`, and they are ij1's only callers of it beside `GelAnalyzer.java:485`.

And `ImagePlus.setDimensions`' own `new StackWindow(this)` (`:1275-1289`) becomes live for
the first time, because `:206` is the first statement in this port to call that method on an
image that **has a window**. It is false on both committed specimens — `isDisplayedHyperStack()`
needs `openAsHyperStack`, which a plain z-stack has unset — and it is not unreachable in
general: on an already-displayed hyperstack ij1 builds two windows where this port builds
one. Named in `convert_stack_to_hs` with the derivation rather than left for the next reader.

### The numbers

Mechanism queue 46 -> 45 and the vocabulary 25 -> 24, a **one-and-one**. `BACKLOG_ROWS`
86 -> 85 with `BACKLOG_GROUPS` 31 -> 30 — a third consecutive landing emptying a group, where
the eight before #570 could not move that pin at all. `TICKETS` 28 -> 27 off the **submenu**
half (16 -> 15) with `TICKETS_BY_CLASS` flat at 12, which **ends a seven-landing class-half
streak**: this row's cell is `invariant`, so `ij.plugin.HyperStackConverter` was never
`measuring` and `ticket_rule`'s class clause never fired for it. `span_only` 26 -> 25 with
the gap flat at 2, the eleventh no-op and the first where the clause did not fire at all
rather than firing invisibly. `REFUSING_DEFS` 312 -> 311 with `MODULES` and
`WHOLE_BODY_REFUSALS` flat; the barrier census 849/1016/4 -> 850/1018/4 with three arrived,
none left and **none flipped** — and the method that paid the mechanism is in neither census,
because `claim_audit.transcribed_classes()["ij.gui.ImageWindow"]` is `None`.
`mechanism-reach.tsv` reads `0 6`, six rows out and no surviving entry's reading changed, for
the second time this digest has moved that way. `claim_audit`'s residue loses **four names on
one deleted sentence**, its largest single-sentence departure. `silent_arms.ROW_EXPOSURE`
194 -> 195 with the corpus **flat** at 542 over 174 files, by cancellation: two absences built, two named in their place, two sentences re-pointed.

No Fiji was launched, no `jjs` round was run, and no reference was taken.
