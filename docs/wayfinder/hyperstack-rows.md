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

| row | argument | verdict | what it waits on |
| --- | --- | --- | --- |
| `Hyperstack to Stack` | `hstostack` | **runs** | nothing on the measured arm |
| `Stack to Hyperstack...` | `stacktohs` | `NeedsMechanism` | `ij.gui.ImageWindow.close` |
| `Reduce Dimensionality...` | `(none)` | `NeedsMechanism` | `GridBagLayout's column-growth pass` |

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

* **`ij.gui.ImageWindow.close`**, now four rows deep, and `Stack to Hyperstack...` is the one
  that would also need `ImageWindow`'s replacing constructor above it. A window that can leave
  the screen is the whole of it; `docs/wayfinder/port-divergences.md` records what
  `ImagePlus.close` does instead.
* **`GridBagLayout`'s column-growth pass**, now three rows deep, and `Reduce Dimensionality...`
  is the cheapest of the three to turn green: no widget and no engine is missing behind it,
  only the pass. `generic_dialog.arrange_grid`'s docstring says what closing it wants — a
  measured dialog geometry, which no committed reference has.
* **`IJ.run(ImagePlus, String, String)`**, which `ChannelSplitter.split:89`,
  `HyperStackReducer.run:67` and `ij1/batch_measure.py` all name, and whose parts are all here:
  `window_manager.set_temp_current_image` plus `executer.run`.
* **`ImagePlus.setImage(ImagePlus)`** (`:704-733`), for `filters3d.filter_hyperstack` and for
  `HyperStackReducer.run`'s windowless-and-not-keeping arm. It needs
  `CompositeImage.getLuts()`.
* **`HyperStackConverter.toHyperStack` (`:33-97`), `shuffle` (`:251-294`) and
  `reorderVirtualStack` (`:107-160`)**, which only the refused row and the untranscribed
  public static reach. `toHyperStack` reads `imp.getLuts()` too; the virtual pair needs
  `VirtualStack.setIndexes`, which PyFiji's two virtual stacks do not have.
* **`src/pyfiji/ij1/__init__.py`'s prose census.** Re-run of `import-rows.md` §8's one-liner:
  **148 modules, 86 unnamed**. #316 read 142 and 80, #301's four modules and this ticket's two
  are the six between — so both figures are exactly where the arithmetic puts them, and both
  of this ticket's modules went unnamed as the last fifteen landings' did.
  [#351](https://github.com/aseeber/PyFiji/issues/351) ruled that adding a line per ticket
  hides the lapse, so the number is the only thing that moves.
