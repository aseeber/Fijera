# Four small statements, two of which were one statement and one of which was none

[#518](https://github.com/aseeber/PyFiji/issues/518). Four labels in four unrelated places,
batched because none of them deserved a ticket. Two left the mechanism queue, and they left
by **opposite kinds of reason** — one was built and one was refuted. The other two are
accounted for below with the measurement each would need, and one of those measurements is
the most useful thing in this document.

    piece  label                     mechanism                        outcome
    a      Measure Overlay           ImageStatistics.getCentroid      runs      (built)
    b      Put Behind [tab]          IJ.selectWindow                  unchanged (measured)
    c      NaN Background            a processor-level threshold      runs      (refuted)
    d      TIFF Virtual Stack...     TiffDecoder.getTiffInfo          unchanged (re-read)

Queue 87 → 85. `command_survey.MECHANISM_NAMES` 37 → 35, and for once the two deltas agree
for an uninteresting reason: each row carried a name nobody else was using.

## 1. (a) `Measure Overlay` — the guard, and the arm nobody had re-priced

`OverlayCommands.measure` (`OverlayCommands.java:55-97`) loops over the overlay and asks, per
element, whether the area selection contains that element's centroid. On ADR 0014's
precondition the answer is no, so the recorded cell is `-` on both specimens
(`command-effects.tsv:246`) and the row's entire observable is one guard answering false.

The arithmetic is checkable by hand and it held to the digit. The one overlay element is
`4,4,8,8`; `ByteStatistics.getCentroid` sums the absolute `x` of every pixel in the box, so
`xsum` is `(4+…+11) = 60` per row over eight rows, `480/64 = 7.5`, and `:115`'s `+0.5` makes
it `8.0`. `roi0` is `32,32,16,16`. `contains(8, 8)` is false.

**What the bit cost is four overrides of one method, and the entry that named it had the
price right.** `getCentroid` is `ImageStatistics.java:187` (the base, which `ColorStatistics`
calls), `ByteStatistics.java:88`, `ShortStatistics.java:136` and `FloatStatistics.java:172`.
They differ in exactly one term — the threshold test — and `image_statistics.IMPLEMENTED`
gained one bit while the other seven shape and moment options stayed one sentence. That is
this module's standing finding (*the option word is the price, not the class*) arriving a
second time, from a caller that wanted one bit.

### The 16-bit path's `limit` flag is true and has nothing to do with a threshold

`ShortStatistics.getCentroid`'s flag is `minThreshold>0 || maxThreshold<65535`, and
`maxThreshold` reaches it **clamped**: `ShortStatistics.java:38-39` pulls it down to
`hist.length-1`, and `hist` is `getHistogram2()`'s `max(brightest+1, 256)` array on any roi
under 250000 pixels. So on every real 16-bit image the flag is true, the thresholded arm
runs, and `v >= 0 && v <= brightest` admits every pixel in the box by construction. The
answer is the base method's and the path is not — a transcription that read `limit` as *"the
`LIMIT` bit was set"* would take the other branch and agree on every specimen.

### The other arm had been buildable for two tickets and nothing asked

`:86` is `IJ.run(imp, "Measure", "")` — the **three-argument** overload.
[#517](https://github.com/aseeber/PyFiji/issues/517) built it as
`executer.run_with_options(label, options, imp)` one ticket before this one. So the row
arrived with both arms payable where the queue had priced one, and
`tests/test_overlay_commands.py` drives the measuring arm by moving the element onto the
selection — `empty_cells.py:1094` records that no reference cell exists for it.

**Seven modules of `src/pyfiji/ij1/` still say PyFiji has no three-argument `IJ.run`**, and
every one of those sentences stopped being true on #517's commit:

    batch_measure.py:80          a NOT TRANSCRIBED bullet for Analyze > Measure
    binner.py:49                 cites ChannelSplitter.java:89
    channel_arranger.py:44       "stops where ChannelSplitter.split stops"
    channel_splitter.py:30,:116  SPLIT_GREYS_ABSENT, a live refusal sentence
    clipboard.py:367,:394-395    "PyFiji has no three-argument IJ.run"
    filters3d.py:393             filterHyperstack
    hyper_stack_reducer.py:75,:99,:273
    projector.py:110-111         RUN_THREE_ABSENT, a live refusal sentence

`tools/claim_audit.py` cannot see them and that is structural rather than a lapse: its rule
is keyed on `(class, method)` and asks whether PyFiji has transcribed a *method of a class*.
ij1's door is `ij.IJ.run`; PyFiji's is `executer.run_with_options`, a **module function**,
so the pair never joins. That is the third consecutive landing to find something in that
blind spot (#516's two `Opener` statics and #519's `image_roi` module were the first two),
and it is the first where what the blind spot hid was a **false refusal sentence** rather
than a census miscount.

These are **not** corrected here. `channel_splitter.SPLIT_GREYS_ABSENT` says *"the `Grays`
row itself is built, so what is missing is the door and not the command"* — so correcting it
honestly means either building that arm or re-reading what else stops the row, once per
site, and that is a ticket rather than a clause. They are listed so that ticket starts with
the list.

### And it found that `Analyze ▸ Measure` raised on every click

Building `:86` meant running `Measure` through the command table, which nothing had done.
`PlugInFilterRunner._call` invokes `run(plane, roi=…, mask=…, snapshot=…)`
(`plugin_filter_runner.py:733-734`); `Analyzer.run` took **one positional**; the `TypeError`
landed in `Executer.run`'s `catch (Throwable)` and became a log entry. So the row has
partitioned as `runs` since [#508](https://github.com/aseeber/PyFiji/issues/508), reproduced
`command-effects.tsv:347` exactly, and did nothing at all when clicked — because #508's cell
test calls `a.run(imp.processor())`, the one door that worked.

Fixed by giving the method the runner's keywords, with all three ignored and named rather
than starred out. `tests/test_analyzer.py` now drives the row through `executer.run` and
reads `IJ.logs` for a swallowed exception, which is the failure mode a return-value
assertion alone would miss.

## 2. (c) `NaN Background` — a mechanism that was never missing

`ImageMath.setBackgroundToNaN` (`ImageMath.java:178-204`) reads `ip.getMinThreshold()` and
`ip.getMaxThreshold()`. ADR 0007 put the threshold on the `ImagePlus` and its #154 addendum
records that processor identity does not exist in this model, so #307 filed the row under
**`a processor-level threshold`** — the only entry `MECHANISM_NAMES` has ever carried that
was an *ADR consequence* rather than an absent collaborator, and the precedent #318 wrote
`an overlay's label properties` to.

The ticket asked whether reading the image's threshold is faithful. **It is, and the reason
is one statement above the read:**

    if (lower==-1.0 && upper==-1.0) {        // :179
        lower = ip.getMinThreshold();        // :180
        upper = ip.getMaxThreshold();        // :181

`lower` and `upper` are instance fields filled **once**. `ImageMath`'s flags are
`DOES_ALL|SUPPORTS_MASKING|KEEP_PREVIEW|PARALLELIZE_STACKS` (`:11`) with no `DOES_STACKS`, so
`PlugInFilterRunner` starts from `imp.getProcessor()` — in ij1 the very object
`ImagePlus.setThreshold` wrote to (`ImagePlus.java:508-520`). Every later slice of a stack
gets a fresh `ImageStack.getProcessor`, carries no threshold at all, and is never asked.

So ij1 reads the image's threshold too, exactly once, and `image_plus.min_threshold` is that
value under ADR 0007's merge. This is `image_statistics._limit_to_threshold`'s ruling one
class along and with the same shape: the plane cannot answer and **the method is handed the
image**. No ADR moved. `image_statistics.get_statistics` still refuses the `LIMIT` bit,
because its subject really is a bare `Plane`.

The cell (`command-effects.tsv:313`) is `THREW` on both specimens with ij1's own misspelled
`NaN Backround: Thresholded 32-bit float image required:` and
`threw=java.lang.RuntimeException: Macro canceled`. **Both specimens carry a threshold** —
`thr=51-199` and `thr=61259-62009` — so `lower` is 51 or 61259 and `:182`'s *first* disjunct
is false. What fires is the second, `!(ip instanceof FloatProcessor)`. A build that never
read the threshold would print the same message, so the test reads `lower`/`upper` off the
plugin as well as the log line.

### What this does to the vocabulary

`MECHANISM_NAMES` had three ways of losing an entry — the mechanism landed, the name was
re-scoped, or the name named nothing anybody refused on. **This is a fourth: retired for
naming something that was never missing.** The distinction matters to a reader of the queue's
total, because a queue that falls because work was done and a queue that falls because a
sentence was wrong are the same arithmetic and opposite evidence about how much is left.

`an overlay's label properties` was written to this entry's precedent and is **not** in the
same position: ADR 0007 §6 really does decline the five `Overlay` fields that row's cell is
made of, and `ij1/overlay_labels.py` prices them. The precedent was wrong and the thing built
on it is right.

## 3. (b) `Put Behind [tab]` — the whole cell is a call this port already has

Unchanged, and the measurement is the deliverable.

`command-effects.tsv:414` is the widest cell `ij.plugin.Commands` owns: **eighteen keys**,
`front=s.tif>second` and `undo=1>0` and sixteen `img.*` terms that all follow from the
current image changing. The refusal names `WindowManager.setCurrentWindow` and ends
*"`ij1/window_manager` holds that list's image half and no windows"*.

**`WindowManager.set_current_image` reproduces all eighteen keys on both specimens.** That
method has carried the docstring *"setCurrentWindow, reduced to the image half"* since #30,
and `undo=0` comes out of it because `Undo.reset()` (`WindowManager.java:48`) is the
statement that moves that key. Nothing that is missing is in the cell.
`tests/test_commands.py` asserts it with the row's refusal still in place, so the next ticket
starts from an oracle rather than from this paragraph.

What is genuinely absent is the **walk**, not the write:

* `WindowManager.putBehind` (`:500-517`) has no transcription — the backwards index into
  `imageList` and the `do/while` that skips a `HistogramWindow` or a `PlotWindow`. PyFiji has
  neither class, so that filter has nothing to test and the walk is an index step.
* `IJ.selectWindow`'s timeout arm raises instead of calling `set_current_image`
  (`ij1/ij.py`), and its sentence is the one quoted above.
* `setCurrentWindow`'s first statement is a guard this port cannot evaluate in full:
  `win.isClosed()` and `win.getImagePlus()` are `ImageWindow` methods and
  `command_survey._Window` carries `closed` and `imp` as *fields*. `IJ.selectWindow` also
  calls `win.toFront()` and `win.setState(NORMAL)`, which that stand-in does not have at all.
  A build has to settle which of the three implementations of #295's window protocol answers
  them — which is the only part of this row that is a decision rather than a transcription.

**Answered by [#613](https://github.com/aseeber/PyFiji/issues/613)**, and the three bullets
were the whole bill: the row runs, the eighteen keys come back from
`executer.run("Put Behind [tab]")` with the hand-written `set_current_image` call deleted
and nothing else about the assertion changed, and `IJ.selectWindow` is retired from
`MECHANISM_NAMES`. One correction to the first bullet and it is the one worth carrying
forward — *"PyFiji has neither class, so that filter has nothing to test"* is true of
`PlotWindow` and **false** of `HistogramWindow`, which `ui/histogram_window.py` is. Whether
it was already false when this section was written was not established and does not matter
to the repair; what matters is that the clause priced a `do/while` as an index step, and the
skip is live. `window_manager.is_histogram_or_plot_window` is it, and
`tests/test_commands.py` drives three windows through it because two cannot show the skip —
`putBehind:511`'s counter ends the walk first. The third bullet's decision went the way
the sentence implied it would have to: the protocol grew `get_image_plus` and
`set_extended_state` in all three implementations rather than one of them being chosen.
See `put-behind.md`.

## 4. (d) `TIFF Virtual Stack...` — building the transport would move the name, not the row

Unchanged, and the re-reading is that **`getTiffInfo` is not the last thing in front of this
row**. `FileInfoVirtualStack.init:78-82` wants a `FileInfo[]`, one per IFD, and ADR 0012 gave
the IFD walk to tifffile — `opener.read_header` is that half — so the transport really is
small. But `open()` continues, and `:120` is

    ImagePlus imp2 = new ImagePlus(fi.fileName, this);

over this class's **`VirtualStack`** half. `file_info_virtual_stack.py`'s docstring has said
so since #331 and says which seam would take it (`image_plus.FilePlanes`, which exists and
which nothing routes to). So the row has two absences in front of it, the queue counts the
first, and paying the first re-files it onto the second rather than freeing the label. The
mechanism name is unchanged on purpose: a name moves when the walk stops somewhere else, and
this walk still stops at `:82`.

**The caller `getTiffInfo` alone *would* close is one menu away.**
`RoiDecoder.getImageRoi:501` is `new Opener().deserialize(bytes)`, and `Opener.java:1081-1096`
is a `ByteArrayInputStream`, a `TiffDecoder`, `getTiffInfo`, `FileOpener.openImage`,
`setTitle` and `makeComposite` — with `ij.io.FileOpener` built by
[#510](https://github.com/aseeber/PyFiji/issues/510). So `roi_decoder._REFUSED_SUBTYPE`'s
`SUBTYPE_IMAGE` entry, which [#519](https://github.com/aseeber/PyFiji/issues/519) re-aimed
onto `Opener.deserialize`, is the gap a transport closes **without** a virtual stack
underneath it. Whoever takes this should take the decoder for that caller and expect the
menu row to stay where it is.

## 5. What the instruments did

    queue                 87 -> 85      two rows, two kinds of reason
    MECHANISM_NAMES       37 -> 35      one built, one refuted
    mechanism-reach.tsv   37 -> 35 mechanisms, 12 rows out, 0 in, digest re-pinned
    port_barrier          MODULES 266 (unmoved), REFUSING_DEFS 298 -> 299,
                          WHOLE_BODY_REFUSALS 96 (unmoved); method census
                          730 built (unmoved) / 749 -> 750 refuses / 4 unresolved
    silent_arms           ROW_EXPOSURE 167 -> 168, COLLIDING_ITEMS 5 (unmoved),
                          GATED unmoved
    BACKLOG_ROWS          129 -> 127;  BACKLOG_GROUPS 43 -> 42
    the rival's pairs     (43, 36) -> (42, 35), and the hybrid (46, 7) -> (45, 6)
    claim_audit           ceiling 62 (unmoved); four files leave the queue's citation set
    check_sweep           60 tools, unmoved; no correction owed to CLAUDE.md

The method census's `+1` is `ImageMath._set_background_to_nan`, and it is **a method that
raises nothing** — twenty transcribed statements that `port_barrier` files under `refuses`
because 283 refusals sit behind it through the name fallback, none of which it calls. So
that ledger has now recorded the fallback moving a method the landing did not write (#519's
nine), one the landing *unwrote* (#517's `FileSaver.save`), and one the landing wrote with
nothing wrong in it. `built`, unmoved at 730, is the figure to read for whether the port got
more finished.

`BACKLOG_GROUPS` falls by one against two rows, and which row did it is a fact about where
it sat: `Process ▸ Math @ invariant` held `NaN Background` and nothing else, where
`Image ▸ Overlay @ invariant` keeps four rows after `Measure Overlay` leaves. That also
**spent a positive control**: `tests/test_menus.py` asserted
`Process > Math @ specimen-dependent`'s sharing partner was exactly
`Process > Math @ invariant`, and with that group gone the assertion had no specimen. It is
replaced by `File > New @ invariant` ↔ `Plugins > New  @ invariant` — a *cross-submenu*
pair, which is strictly stronger, since the retired one would have survived a mutation that
computed sharing from the submenu name alone.

`port_barrier`'s `+1` is `overlay_commands.measure`'s `PointRoi.crop` arm and **`NaN
Background` moved it by zero** — that row was a `MENU_GAPS` label answered by a table lookup
inside a `def` that keeps refusing for two other args, and
`image_math._set_background_to_nan` is twenty transcribed statements that raise nothing. A
row can leave the queue and move neither pin, which no earlier entry in that ledger says.

`silent_arms`' `+1` is the same `overlay_commands.py` file relation the last three entries
record. What is new is a **sensitivity** reading, taken by accident and then kept: the first
draft of `_set_background_to_nan` carried a stock *not transcribed: nothing* heading over a
sentence naming `resetMinAndMax`, a call that module makes live. That one heading made
`image_math.py` a named-absence module and put all **nineteen** of its rows into the bound —
**167 → 185 for a sentence about something that is present**. The heading came back out and
the sentence stayed as a plain paragraph. One docstring heading in a nineteen-row module is
worth eighteen times one row of real movement, so an 18-point rise and an 18-row regression
are the same figure in that pin.
