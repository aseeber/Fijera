# Drag and drop: three surfaces, one listener, and a rule that mixes coordinate spaces

Findings from [#62](https://github.com/aseeber/PyFiji/issues/62) — dropping a file on
PyFiji's main window, toolbar or status bar. Four measurements, three of which moved
something the ticket had asserted — and a review that found four more, none of them in
the arithmetic the measurements went after.

References: [`dragdrop-install.tsv`](dragdrop-install.tsv),
[`dragdrop-rule.tsv`](dragdrop-rule.tsv), [`dragdrop-status.tsv`](dragdrop-status.tsv).
Probes: `tools/dragdrop_reference.js`, `tools/dragdrop_rule.js`,
`tools/dragdrop_status.js`.

## 1. The premise held, for once

Every earlier ticket that read Fiji's behaviour off ij1's source has been corrected by
a launch at least once — the startup line's `(Fiji Is Just) ` prefix (#15), a one-slice
stack's derived label (#55), `Prefs.useJFileChooser` (#61). This one confirmed it:

| surface | drop target | listener | active |
| --- | --- | --- | --- |
| `ij.ImageJ` (the frame) | `java.awt.dnd.DropTarget` | `ij.plugin.DragAndDrop` | true |
| `ij.gui.Toolbar` | `java.awt.dnd.DropTarget` | `ij.plugin.DragAndDrop` | true |
| `java.awt.Panel` (status bar) | `java.awt.dnd.DropTarget` | `ij.plugin.DragAndDrop` | true |

Stock ij1 at the same jar registers the same three. So Fiji adds no drop handling of
its own to the main window, and the fidelity target is ij1's class.

**One instance serves all three.** `System.identityHashCode` was equal on all three
listeners, which is `run` passing `this` three times (`DragAndDrop.java:31-33`). That
makes `openAsVirtualStack` — a plain instance field (`:26`) — shared state *across the
surfaces*: a drag that crosses the toolbar's right edge and then drops on the status
bar drops with the toolbar's answer.

Reflection over the live instance's fields also confirmed the two dead ones:
`iterator,convertToRGB,virtualStack,openAsVirtualStack`, and nothing in the class reads
either static. Not reproduced — a field with no reader is not behaviour.

## 2. The right-edge rule is 40 px on the frame and 24 on the other two

`dragOver` (`:129-139`) reads like a 40 px band: `buttonSize` is 30 and `30 + 30/3`
truncates to 40. It is 40 only on the frame, and **no source reading gets there**,
because the two terms are in different coordinate spaces:

- `e.getLocation()` is the **drop target component's** coordinates;
- `IJ.getInstance().getSize().width` is the **frame's outer** width.

A real OS drag cannot be synthesised in-process, but the rule can be **driven**:
`DropTargetDragEvent` takes a public `DropTargetContext` and a `Point`, so ij1's own
listener can be handed a location and asked what it decided. Walking `loc.x` upward
until the flag flipped, on each surface's own context:

| surface | width | first true `loc.x` | band it can reach |
| --- | --- | --- | --- |
| frame | 625 | **585** | 40 px (585–624) |
| toolbar | 609 at x=8 | **585** | **24 px** (585–608) |
| status bar | 609 at x=8 | **585** | **24 px** (585–608) |

**All three flip at the same `loc.x`**, which is the control: had the width term been
the component's own, the two children would have flipped at 569. The 16 px lost is
exactly `frame.width - toolbar.width`, the left inset off the origin and the right inset
off the far end.

Two readouts per sample, and they never disagreed: the flag, and the status string.
That is what makes the string usable as an independent check on the rule.

Two smaller things the driven probe caught:

- `dragEnter` sets the flag false (`:126`); **`dragExit` does not** (`:141-143`).
  Measured as still true straight after a sweep that ended over the right edge.
  Harmless in ij1 because `dragEnter` runs before any drop, and reproduced rather than
  tidied.
- The comparison is `<=`, so the first true location is at `625-40` and not `625-39`.

### Which width PyFiji feeds it, and why it is Fiji's

PyFiji's window measures **609 outer with the toolbar at x=0**, where Fiji's is 625 with
it at x=8. That difference is not a gap in the window:
`fiji_menubar.FRAME_SIZE`'s own docstring already recorded why — AWT's 8 px side insets
on Windows 11 are the **invisible** resize border, a fixed-size Qt window gets none, and
*the two windows' visible edges coincide*.

Which makes passing PyFiji's own `frameGeometry().width()` the wrong move even though it
is the literal transcription. Fiji's boundary is at widget-local 585, a position
relative to 21 toolbar buttons that are pixel-identical in both applications; feed the
rule 609 and PyFiji's boundary lands at 569 — still "the rule", now 16 px and half a
button from Fiji's answer.

So `ui/drag_and_drop.frame_width()` returns the **measured** 625. A declared divergence
in how the term is *obtained* — a pinned constant where ij1 reads a live frame — taken
so the term's *value* is the one Fiji computes with. Same call `fiji_menubar` makes for
`COLOR_HIGHLIGHT`. What would make reading PyFiji's own width correct is PyFiji growing
AWT's invisible border, and nothing plans to.

## 3. `IJ.showStatus("")` does not clear Fiji's status bar

`dragExit` is one line, `IJ.showStatus("")`, and #62's acceptance criterion said both
drag strings must "clear on drag-exit". They do not, and the ticket was wrong about the
target:

| engine | after `showStatus("<<Drag and Drop>>")` | after `showStatus("")` |
| --- | --- | --- |
| stock ij1, same jar | `[<<Drag and Drop>>]` | **`[]`** |
| Fiji 2.14.0 | `[<<Drag and Drop>>]` | **`[(Fiji Is Just) ImageJ 2.14.0/1.54p; Java 1.8.0_322 [64-bit]; ]`** |

ij1 cannot do that: `ImageJ.showStatus` is `statusLine.setText(s)` and nothing else
(`ImageJ.java:312-314`). So it is Fiji's.

**A substitution, not a timer** — which needed a control to establish. A non-empty
message was sampled at 0, 1.5 s and 4 s and never moved; an empty one was replaced
*immediately*, twice. And the substituted string is `ImageJ.version()`'s exact return,
character for character against the value #15 got by calling that private method
reflectively ([`startup-line-reference.tsv`](startup-line-reference.tsv)) — which rules
out SciJava's own default app title, since that would not carry ij1's trailing `"; "`.

ADR 0005 makes Fiji the target, so PyFiji does the same, in
`ui/status_bar.StatusBar.set_status` — **not** in `ij1/`. Two reasons: a module named
after an ij1 source file must not hold a rule ij1 does not have, and in Fiji the swap
happens between `IJ.showStatus` and the label, which is exactly that position in the
chain. `IJ.statuses` still records the `""` that `dragExit` wrote.

**It reaches beyond drag-and-drop**, and that is stated rather than hidden: every empty
status is covered, including `Executer.run`'s error handler (`Executer.java:75`). In
Fiji that leaves the version line too, so PyFiji was previously blanking the label where
Fiji does not — a pre-existing divergence this ticket closes as a side effect of getting
`dragExit` right.

## 4. What is refused, and the one arm that is built

`openFile` (`:172-207`) forks **six** ways:

| case | ij1 | PyFiji |
| --- | --- | --- |
| a plain file, normal drop | `Opener.openAndAddToRecent` (`:194`) | **built** — `opener.open_image` |
| a directory, normal drop | `openDirectory` → `FolderOpener` (`:182`, `:209-219`) | refused by name |
| a directory, right-edge drop | `IJ.run("Image Sequence...", … sort use)` (`:180`) | refused by name |
| `.tif`/`.TIF`/`.tiff`, right edge | `FileInfoVirtualStack` (`:184-185`) | refused by name |
| `.avi`/`.AVI`, right edge | `IJ.run("AVI...", … use)` (`:186-187`) | refused by name |
| `.txt`, right edge | `TextReader` (`:188-191`) | refused by name |

The extension tests are ij1's own and **not uniformly case-insensitive**: `.tif`,
`.TIF` and `.tiff` are tested but **`.TIFF` is not**, and `.txt` has no upper-case twin.
Transcribed with the gaps, because a `.TIFF` dropped at the right edge falls through to
the plain open in Fiji.

Two **named absences** rather than refusals, because refusing either would break the one
arm this ticket builds: `Recorder.recordOpen` (`:193`), PyFiji having no macro recorder,
and `Menus.addOpenRecentItem` inside `openAndAddToRecent` (`Opener.java:310-315`),
`File ▸ Open Recent` not being built.

A path that does not exist is **logged and nothing else** (`:200-201`) — no dialog, no
status message, and the loop moves on. Normally the shape #15 calls worse than absence;
here it is faithfully ij1's.

`openURL` (`:165-169`) is refused: `IJ.open(url)` needs `Opener.openURL`'s **cold** path
and ADR 0012 built only the warm half.

## 5. The threading, and the ticket's own premise about it

#62 predicted a declared divergence — that a drop "should almost certainly go through
`executer.do_command`-shaped machinery instead of a bare thread". **That was wrong**, and
going through `Executer` would have been the invention rather than the fidelity.

ADR 0009's decision 2 is *"the worker is a `threading.Thread`, made inside `ij1/`"*;
`Executer.start` is merely **where** that happens for a command. A drop is not a
command: no menu label, no `COMMANDS` entry, and `Executer.run`'s whole body is a label
lookup. Forcing one through `do_command` would mean inventing a label ij1 never gave it.

So the thread is at ij1's own site (`:80-82`) and the recovery is at ij1's own catch
(`:203-206`), one level *below* where `Executer`'s lives. The two divergences that remain
are ADR 0009's already: no thread priority, and daemon where ij1's is not. The thread
keeps ij1's typo — `"DrawAndDrop"`, Draw not Drag.

## 5b. What the review caught, and it was not the arithmetic

Four findings survived verification against the Java, and the arithmetic — the part
three probes went to measure — was not among them.

**A file dragged as *text* did not open.** `:73` is `list.add(new File(tmp))`, and the
**type** is what `run` dispatches on one method later: `obj instanceof String` sends an
item to `openURL` and anything else to `openFile` (`:157-160`). Appending the `str` sent
every text-flavour *file path* down the URL arm, where `openURL` is refused. Reachable
from any file manager that offers only a text flavour, and **every other test in the
file passed** — the Qt path supplies local-file URLs, so nothing exercised it. Now a
`pathlib.Path`, with a test on the type and another on the outcome.

**A failed drop died silently on the worker thread.** `openFile`'s catch is
`Throwable` (`:203-206`); PyFiji's caught only `NotTranscribed`. So a drop whose reader
worked but whose *window* could not be built — a colour image, see §7 — raised inside
the worker, and Python printed a traceback to stderr where nobody looks. That is the
shape [#15](https://github.com/aseeber/PyFiji/issues/15) refuses, arrived at from a new
direction, and transcribing ij1's own catch properly is the fix.

**Three method names that do not exist.** `open_dialog.py` called the chooser's two arms
`jOpenDialog` and `openDialog`, in four places including the sentence a caller sees. The
real names are `jOpen` (`:94-102`) and `open` (`:159-188`), and `jOpen` **forks again**
on `EventQueue.isDispatchThread()` into `jOpenDispatchThread` or `jOpenInvokeAndWait` —
so #61's fork is three deep, not two. Six line citations in the same file had drifted by
1–4 lines; corrected against the Java. Every one of the ~45 `DragAndDrop.java` citations
checked out.

**And these tests were putting windows on a teammate's screen.** A drop reaches
`MainWindow.open_image` with `show=True`, and nothing substituted `main_window.display`.
It also made one assertion vacuous — a *shown* window has its final geometry and an
unshown one does not, so the drop's window was being compared at 120×85 against an
unshown reference at 74×85, which says nothing about the drop.

## 6. Mutation testing, and the two survivors

46 mutants over the rule, the flavour walk, `openFile`'s fork, the `OpenDialog` writes,
the Qt filter and the status substitution — re-run after the review changes, since the
earlier pass no longer certified the code. **44 killed, 0 not found.** One deliberate
control (renaming an empty method nothing calls) survived as intended. Two more findings
came out of the first pass and both were real:

**The `+` guard had become a no-op.** `:67` escapes `+` to `%2b` *before* decoding,
because `java.net.URLDecoder` is the `application/x-www-form-urlencoded` decoder and
turns `+` into a space. `urllib.parse.unquote` does not; `unquote_plus` does. Written
with `unquote`, ij1's line was decorative — deleting it changed nothing, which is a
transcription whose citation has stopped meaning anything. Corrected to `unquote_plus`.

The precise statement, because the follow-up mutant is **undistinguishable**: the guard
removes every `+` before the decode, so on guarded input the two decoders are provably
identical, and reverting the decoder *alone* survives every test. What is observable is
the **pair** — `unquote_plus` without the guard fails, `unquote` without it passes by
accident. Recorded rather than covered by an assertion that would pass either way, the
same call #55 made about `getSpatialScale`'s `i > 0`.

**A test that agreed for the wrong reason.** Two right-edge cases matched the refusal
against `"AVI"` — which is also a substring of the *filename* `a.AVI`. So a mutant that
dropped `.AVI` from the suffix list let the file fall through to the plain open, raise
`"a.AVI: getFileType returned …"`, and match anyway. The match strings are now phrases
(`"PyFiji has no AVI reader"`).

A third mutant showed a **test-harness** coupling rather than a product bug: the drain
helper waited by scanning `threading.enumerate()` for ij1's thread *name*, so a rename
would have made the wait vacuous and left the drop tests racing rather than red.
`DropFilter.last_thread` now hands the thread back.

## 7. A colour image could not be drawn — closed by #63

**Closed.** [#63](https://github.com/aseeber/PyFiji/issues/63) gave the canvas a per-type
`QImage` format, so all three of #62's formats now open on all three surfaces and the
matrix in `test_a_real_qt_drop_on_each_surface_opens_the_same_window_open_does` carries
`dcm.zip` beside the TIFF and the PGM. See
[`canvas-pixels.md`](canvas-pixels.md); what follows is what this section recorded while
the gap was open, kept because the *reason* it survived is the reusable part.

`ImagePlus.display_plane` transcribed `create8BitImage` for **GRAY8, COLOR_256 and GRAY16
only**, so `ui/canvas.py` could not draw a 24-bit RGB image and no path in PyFiji put one
on screen — `python -m pyfiji --open cardio.dcm.zip` failed exactly as a drop did. It
predated #62 and was already named in [`dicom.md`](dicom.md), where the row's whole
observable matches Fiji **because the effect reference drives a stand-in show listener
rather than a real Qt window**. That is the reusable part: a reference that stands in for
the widget cannot witness the widget, so a display-only gap can sit behind a completely
green whole-cell assertion for three tickets. #51, #52 and #55 all passed over it.

So #62's criterion *"a TIFF, a PGM and a zipped DICOM each open when dropped on all three
surfaces"* was **met for two of the three formats**, written down here and crossed on all
three surfaces by a test that asserted the *gap*, rather than hidden by quietly dropping
the format from the matrix. What #62 did owe and delivered is that the failure be
**loud**: §6's `Throwable` catch is what made it a logged exception instead of a dead
worker thread — and it is also what let the replacement test assert `IJ.logs == []` rather
than merely observing that nothing crashed.

**It was the first thing a demo would hit**, because most images anyone reaches for are
colour, and it was a `ui/canvas.py` ticket rather than a drag-and-drop one — which is why
#63 rather than a follow-up to this one.

## 8. What is not measured

- **A real OS drag.** Everything here drives the listener directly. What stays a
  *reading* is AWT's choice of which coordinate space `getLocation()` uses — the rule's
  behaviour given a location is measured, the provenance of the location is not. A drag
  performed by a person is the only thing that would close it, and it is not something a
  script on this desktop can synthesise.
- **Whether Qt hands the same `loc.x` AWT would.** `QDropEvent.position()` is documented
  as the receiving widget's coordinates, same as AWT's, and no translation is done. Not
  cross-checked against a real drag for the reason above.
- **The macOS arm** of `drop`'s failure message (`:90-92`) and `fixLinuxString`
  (`:98-103`), both unreachable under ADR 0001's Windows target.
- **What performs Fiji's empty-string substitution.** The observable is pinned on both
  engines and the string is identified as `version()`'s; which patch in
  `net.imagej.legacy` installs it is not established, and nothing in PyFiji depends on
  the answer.

## 9. An aside the probe turned up

Fiji's status **label** measured 334 px wide here, where `fiji_status_bar.LABEL_W`
records 870. Not a drift in the committed value: the label's width is text-driven, and
870 was measured while it held the full startup line (version + counts) against this
probe's shorter `version()`-only string. Worth knowing before anyone treats that 870 as
a constant of the layout — it is a constant of one message. The overhang is painted over
by the three right-hand widgets either way, so nothing visible turns on it, and
`fiji_status_bar` is left alone.
