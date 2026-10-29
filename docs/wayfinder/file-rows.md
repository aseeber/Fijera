# `File`'s one invariant row

[#334](https://github.com/aseeber/PyFiji/issues/334). One row, one class, and a cell that is
**a dialog about the image the row is leaving** rather than about the one it was asked for.

| row | class | measured arm | answer |
| --- | --- | --- | --- |
| `Open Next` | `ij.plugin.NextImageOpener` | `open:92`, `YesNoCancelDialog` | ~~`NeedsMechanism`, *a modal message box*~~ → **runs**, [#620](https://github.com/aseeber/PyFiji/issues/620) |

> **[#620](https://github.com/aseeber/PyFiji/issues/620) BUILT THE BOX AND THE ROW RUNS ON
> BOTH SPECIMENS.** Everything below stands as #334 measured it — the cell, the arm, the
> message, the reading of *which* image the question is about — and the one thing that
> changed is the answer column. `a modal message box` retired from
> `command_survey.MECHANISM_NAMES` with this label, which was the last it held; §6 below is
> the part that aged, and the paragraph at the end of §5 is the part that did not.
> `docs/wayfinder/the-message-box.md` §10 has what building it found about the mechanism's
> own site set.

`src/pyfiji/ij1/next_image_opener.py` is the module; `tests/test_file_rows.py` is the
evidence. No Fiji was launched, no `jjs` was run and no purpose-built reference was taken — an
invariant row's evidence is already committed in `docs/wayfinder/command-effects.tsv` and, for
this row, in `docs/wayfinder/macro-fork.tsv` as well.

## 1. The cell is one term, and it is not the row's own question

`command-effects.tsv:10`, both specimens, 131 ms and 204 ms:

```
outcome=OK   dlg=YesNoCancelDialog[(Fiji Is Just) ImageJ]
```

Every other term is `-`. The obvious reading of a three-button box on a command called
`Open Next` is *which file next?* — and it has the arm backwards. By the time the box appears
the class has already listed the directory, chosen the next name, opened the file and got an
`ImagePlus` back. What it is asking is whether to **save the image it is about to replace**:

```java
if (imp0.changes) {
    String msg;
    String name = imp0.getTitle();
    if (name.length()>22) msg = "Save changes to\n" + "\"" + name + "\"?";
    else                  msg = "Save changes to \"" + name + "\"?";
    YesNoCancelDialog d = new YesNoCancelDialog(imp0.getWindow(), "ImageJ", msg);
```
`NextImageOpener.java:85-92`

ADR 0014's precondition edits one pixel of the specimen and sets `changes`
(`command_effects.js:1289-1294`), so `:85` is true on both passes and `:92` is the arm.

## 2. Four facts decide it, and all four belong to the precondition

That is why the cell is invariant: nothing on the path to `:92` reads the specimen's
dimensions, depth or pixels.

1. **The working directory holds two files.** `reset` wipes `W` and copies `s.tif` and `o.tif`
   into it (`command_effects.js:2174-2177`). `getNext` sorts the two names, finds `s.tif` at
   index 1, wraps past the end to index 0 and returns `o.tif`. **With one file the row does
   nothing at all** — `thisfile` is 0, the wrap lands back on itself, the `while` at `:139`
   never runs and `run` returns at `:52`.
2. **The front image is the specimen and its `FileInfo` names that directory.** `second` is
   shown *before* the specimen (`:2198-2203`), so `IJ.getImage()` is `s.tif`, and the file it
   was opened from gives `fi.directory` — so `:41`'s null test is false and the titled
   `IJ.error` at `:42` is not the arm either.
3. **`o.tif` opens.** It is an 8×8 `ByteProcessor` holding `x*8+y`, saved once and
   deliberately specimen-independent (`:1973-1979`), so `IJ.openImage` returns non-null and
   `open`'s `imp2==null` arm at `:78` is skipped.
4. **`changes` is set**, per §1.

## 3. The dismisser pressed Cancel, and the empty cell is the proof

`macro-fork.tsv:10` pins it as `reference_arm = yes-no-cancel=cancelled`, and the cell is what
makes that checkable rather than asserted. `CANCEL_ORDER` (`command_effects.js:807`) is

```js
["cancel", "don't save", "no", "ok", "yes", "close"]
```

and `YesNoCancelDialog.java:33-36` gives a message beginning *"Save"* the buttons `Save` /
`Don't Save` / `Cancel` — so the dialog offers the **second** entry of that list as well as the
first, and the order is what decides between them. Cancel returns `"Canceled"` at `:94`
without touching either image. Had *Don't Save* been pressed, `:100` would have cleared
`changes` and `:108` would have replaced the specimen's pixels with `o.tif`'s, and the cell's
`after` side would carry a new image rather than `-`.

## 4. The title in the cell is not the title in the source

`:92` passes the literal `"ImageJ"` and the reference recorded `(Fiji Is Just) ImageJ`. That is
`imagej-legacy`'s app-name patch rewriting the same literal wherever ij1 spells it —
`IJ.java:842`'s `title2 = title!=null?title:"ImageJ"` is the other side of it, which is why
every untitled `IJ.error` in the table logs `(Fiji Is Just) ImageJ: <msg>`
(`docs/wayfinder/binary-rows.md`).

So the `dlg=` term names **which class ij1 built** and **not which call site** — one submenu
over, [#336](https://github.com/aseeber/PyFiji/issues/336) found the same thing about
`dlg=MessageDialog[Stack Inserter]`, where four arms of one method shared one title. Here the
ambiguity crosses a class boundary: `ImageWindow.java:438` raises the same class with the same
patched title and a message that also begins *"Save changes to"*. **Only the precondition says
which**, and that is the reusable half of this row.

## 5. Where the port stops, and why it is a mechanism rather than a ruling

Every statement down to `:92` is transcribed and runs — the front image, the `FileInfo`, the
unsorted listing, the sort, the ring walk, the file-type sniff, the TIFF decode, the window
re-count. `tests/test_file_rows.py` drives the whole of it on `command_survey.precondition`,
on both specimens.

What is missing is the box. `ij.gui.YesNoCancelDialog` is a raw modal `java.awt.Dialog`
(`YesNoCancelDialog.java:8`), and unlike `IJ.showMessage` it has **no default to accept**:
three answers, and they write the file, discard it, or stop the row. So the row joins
`a modal message box` — and it is the first label behind that entry to arrive through
`ij.gui.YesNoCancelDialog.<init>`, the third of the mechanism's three declared sites
(`tools/mechanism_reach.py`). The other three labels all name `IJ.showMessage`. A queue entry
that looked like one absent widget is two, filed together because both are a raw modal dialog —
and the site list said so before any row arrived to prove it.

> **CORRECTED BY [#509](https://github.com/aseeber/PyFiji/issues/509), 2026-10-02 — and this
> row is now the entry's only label.** The other three left, because `IJ.showMessage` is not
> `ij.gui.MessageDialog`: `IJ.java:816-817` is `else System.out.println(msg)` under a javadoc
> promising it at `:803`, so a headless PyFiji takes that arm. **The clause above named the
> right difference for the wrong reason.** It is not the number of buttons or the absence of a
> default — `showMessage` has no default either, it has a *headless arm*, written into ij1 at
> a line `YesNoCancelDialog`'s constructor has no equivalent of. The queue did **not** split:
> `the-message-box.md` §8 declined a split in #194 on the arithmetic that the entry holds one
> row, and three labels landing made that true again rather than making a rename worth doing.
> `next_image_opener.NOT_TRANSCRIBED_SENTENCE` carries the corrected distinction.

> **PAID BY [#620](https://github.com/aseeber/PyFiji/issues/620), 2026-10-29.** The
> corrected sentence above was true in every clause right up to the commit that deleted it,
> and the whole bill was the 142-line class and **nothing of `open`'s tail**:
> `FileSaver.save` has run since #517 and `ImagePlus.setImage` since `File ▸ Revert`, so
> once the box existed all three of ij1's answers ran on the first drive. What the entry
> could not say — because `command_survey.mechanism_named` grades a refusal's *lead* and
> nothing after it — is that the two statements *below* the box were already here. The
> sentence and the raiser are deleted rather than struck: a raiser nothing calls is a door
> `tools/silent_arms.py` still counts, which is `stack_inserter`'s precedent at #509.

**The class's other refusal is built.** `:42` is `IJ.error("Next Image", ...)` with a title,
which is a stored message, a log line and a `Macro.abort`, and `ij1/ij.py` has all three — so
an image with no file behind it is answered here exactly as ij1 answers it. The split inside
one class is [#336](https://github.com/aseeber/PyFiji/issues/336)'s split between two classes,
and it falls on the same line: which notice call the author reached for.

## 6. Three names this class writes and never reads

* **`closeCurrent` (`:21`) is a field with two writers and no reader.** `:29` and `:33` set it
  false for the `backwardsc` and `forwardsc` arguments and nothing in the file tests it — so
  ij1's own comment at `:7`, *"It can leave the previous file open, or close it"*, describes a
  behaviour 1.54p does not have.
* **`newTitle` (`:84`) is a local assigned and never read.**
* **`:119`'s message misnames its own condition.** `File.list()` returns null for an I/O
  error; an empty directory returns a zero-length array, finds no `thisfile`, and leaves by
  `:131`. *"getNext directory empty"* is a line no empty directory can produce, and the test
  drives an empty directory to show nothing is logged.

## 7. What the ticket built outside the row

* **`ij.util.StringSorter.sort`** (`folder_opener.sort`, with `already_sorted`, `compare_to`
  and the partition). `getNext:122` is its first caller. Its two siblings — `getPaddedNames`
  and `sortNumerically` — had been in that module since `File ▸ Import ▸ Image Sequence...`;
  this is the third and the first with a caller. It is transcribed rather than delegated to
  `list.sort()` because ij1's is an unstable Hoare quicksort over a **UTF-16 code-unit**
  comparator, and Python's `<` is neither. No measured row can tell the two apart, which is
  precisely why the algorithm is here rather than a call that happens to agree.
  `control_panel.py`'s *"what is absent here is the sorter and the path builder"* is corrected
  in place: the sorter is not absent any more.
* **`IJ.openImage(String)`** (`ij.py`), `IJ.java:1982-1987` — a door this port had never built,
  with ij1's unconditional `macroRunning = false` kept and named. `next_image_opener` does not
  reuse `folder_opener._listing`, which sorts: handing an already-sorted list to `:122` would
  make the one line this row's answer depends on inert.
* **`o.tif` in `command_survey.precondition`.** The port's transcription of `reset` had been
  staging one of the reference's two files. It was invisible until a row read the working
  directory as a **listing** rather than as a place, and `Open Next` is the first that does —
  one arm short of the dialog both specimens recorded. Every row measured before it took the
  directory as somewhere to put a file.

## 8. The numbers

Backlog unmoved at **224** — a row that names a mechanism stays in it — and undischarged
119 → **118**. Mechanism queue 103 → **104** on **no new name**, `a modal message box` gaining
its fourth label and its first through a second site. `port_barrier` 200/230/69 → **201/231/70**,
the second lockstep entry in that ledger and the first to record what the ledger cannot see:
five transcribed functions landed in two existing modules on this commit and not one of the
three pins can count them. `claim_audit`'s declared residue gains `NextImageOpener.open`, which
is the answer to the assertion sitting directly under that literal — `Printer.print` is absent
from the residue *because the port renamed it around a Python builtin*, and this is the same
collision resolved the other way, because a method shadows nothing.
