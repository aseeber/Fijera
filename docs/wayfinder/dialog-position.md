# Where a `GenericDialog` lands

What [Place a GenericDialog where Fiji places it](https://github.com/aseeber/PyFiji/issues/42)
found. The reference is four TSVs — `dialogpos-env.tsv`, `dialogpos-center.tsv`,
`dialogpos-shown.tsv`, `dialogpos-quirks.tsv` — written by
[`tools/dialog_position_reference.js`](../../tools/dialog_position_reference.js) in one
Fiji launch, read back by [`tools/dialogpos_survey.py`](../../tools/dialogpos_survey.py)
and asserted by [`tests/test_dialog_position.py`](../../tests/test_dialog_position.py).

## 1. The rule, and the divisor that is not 2

```java
public static void center(Window win, Component target) {           // GUI.java:24-34
    if (win == null) return;
    Rectangle bounds = getMaxWindowBounds(target);
    Dimension window = win.getSize();
    if (window.width == 0) return;
    int left = bounds.x + Math.max(0, (bounds.width  - window.width ) / 2);
    int top  = bounds.y + Math.max(0, (bounds.height - window.height) / 4);
    win.setLocation(left, top);
}
```

**Horizontally centred, vertically quartered.** That single character is the whole
answer to the ticket's question, and it explains both of #36's numbers at once: on a
`0,0 2560x1392` work area a 262×187 dialog lands at `(2560-262)/2 = 1149` and
`(1392-187)/4 = 301`, and a 586×435 one at `987` and `239`.

`GenericDialog.showDialog` calls it under a flag, in a fixed order:

```java
pack();                                                  // :1560
setup();                                                 // :1564
if (centerDialog) GUI.centerOnImageJScreen(this);        // :1565-1566
resetCounters();
setVisible(true);                                        // :1568
```

So the size it divides is the **packed frame** — title bar and borders included — and
the position is set before anything is visible.

## 2. Reading it was the cheap half; the sweep is what settles it

`/4` was legible in ten seconds. It was still worth 40 measurements, because #36 had
**one** specimen and `1149,301` is reproduced equally well by `/4`, by a fixed 301 px
bias, by `(H-h)/4.6` and by a clamp against some rectangle nobody had recorded. Those
candidates diverge by hundreds of pixels over a range of heights and by nothing at all
at 187.

The sweep drives the **real static method** rather than reproducing its arithmetic:
`GUI.center` takes any `Window` and never shows one, so a single unshown `Frame`,
resized in a loop, reaches everything.

| what | rows | the finding |
| --- | --- | --- |
| heights 1…2000 at w=262 | 18 | y runs 347 → 0; `/2` would have given 646 at h=100 where the measurement says 323 |
| widths 1…5000 at h=187 | 11 | x runs 1279 → 0, and `2559`, `2560`, `2561` all give 0 |
| `w=0` | 2 | **the window is not moved at all** — it stayed at the sentinel `-9999,-8888` |
| bigger than the screen | 3 | both `Math.max(0, …)` clamps, on each axis and both together |
| the ImageJ frame on each monitor | 3 | `bounds.x` becomes 2560 and the dialog goes to 3709 |
| `target = null` | 1 | the default screen device, which is `\Display1` |

All 40 agree with the formula, and so do five real dialogs measured *as shown* —
heights 187, 435, 462, 225 and 425, where #36 had two. The two dialogs #36 measured
came back at exactly `1149,301` and `987,239` in a different launch by a different
script, with the ImageJ frame at a position #36 never recorded and this reference does.

## 3. Four premises, and where each ended up

**"Whether the y rule is read from `GUI` or measured."** Both, and in that order — the
read gave the rule, the sweep gave it 45 specimens. The ticket's suggested discriminator
(dialogs of several heights) was right and is what the height sweep is.

**"Whether the ImageJ main window's own position enters it."** It does not. `center`
reads `target.getGraphicsConfiguration()`, so the frame's **screen** enters and its
coordinates never do. Measured by moving the frame to `2660,100`, `100,100` and
`2248,100` and watching the dialog track the *monitor* and ignore the offset. The
straddling case is a fact about AWT rather than ij1: a 625-wide frame at `2248` spans
both monitors and reports `\Display0`.

**"A reference that cannot be re-derived from what is on disk."** True of #36's rows,
and now false: `ij_frame` is a column of `dialogpos-shown.tsv`, per row rather than per
file, so a step that moved the frame and failed before restoring it could not silently
reinterpret the rows above it. The frame's own position was `1552,0 625x116`.

**"Whether PyFiji reproduces it at all, or declares the divergence."** Reproduces it —
`ij1/gui.py` — with one residual named rather than removed. See §4.

## 4. The two decorations, and why x is exact where y is not

The rule divides the frame, and the frames differ:

| | title bar | left | bottom | right | frame around a 226×128 client |
| --- | --- | --- | --- | --- | --- |
| AWT, all five measured dialogs | 41 | 18 | 18 | 18 | 262×187 |
| Qt, the dialog PyFiji builds | 31 | 0 | 0 | 0 | 226×159 |

Fed each toolkit's own frame, the same rule puts the ZProjection **client** at:

```
Fiji     (1392-187)//4 + 41 = 342          x: (2560-262)//2 + 18 = 1167
PyFiji   (1392-159)//4 + 31 = 339          x: (2560-226)//2 +  0 = 1167
```

**x is exact, and not by luck.** Halving distributes over a symmetric border: whatever
the left and right margins are, the client's centre lands on the work area's centre. **y
is 3 px high, and cannot be otherwise**, because quartering does not distribute over the
border — a quarter of the 28 px decoration difference is 7, of which 10 px of title bar
gives back 3.

The alternative was to compute with AWT's measured frame size and then offset by both
toolkits' insets, which lands the client exactly on `1167,342`. #42 chose the
transcription: the correction term appears in no line of ij1, and `ui/generic_dialog.py`
already refuses to dress a fitted formula as a transcription. The residual is asserted
against Fiji's own client position rather than against zero, so a regression has to move
it.

## 5. Six smaller findings

**`centerDialog` defaults to true, and `setLocation` turns it off for good** (`:78`,
`:1691`). Measured by reflecting the private field before and after, because the visible
consequence of missing the second half is a dialog that appears centred exactly once —
which no screenshot distinguishes from correct.

**The javadoc is wrong.** `centerDialog(boolean)` is documented *"Display dialog
centered on the primary screen"* (`:1683`). The primary screen never enters it; moving
the ImageJ frame onto `\Display0`, which is **not** the primary, moved the dialog with
it. Recorded as a quirk row rather than a comment, because it is a measurement.

**`GUI.center(win)` on an unshown window does not throw**, which is the opposite of what
the probe was written expecting. `java.awt.Window`'s constructor initialises
`graphicsConfig` from the default screen device before any peer exists, so the
one-argument overload centres on the default screen. The row that contradicted the
comment asking for it is the reason to run a probe at all.

**Qt's `availableGeometry()` is Java's `getMaxWindowBounds()`**, for both monitors:
`0,0 2560x1392` and `2560,0 2560x1392`, with the taskbar's 48 px accounted the same way.
That equality is the seam's whole premise — if the toolkits disagreed about the taskbar,
every position would be wrong for a reason no arithmetic could show — so it has its own
test rather than being assumed.

**Qt's frame margin depends on the window it is read from.** A dialog parented to the
main window reports a 31 px title bar; a *parentless* one reports 30, and a parentless
one that is then shown reports a different frame *size* again (232×176 against 226×159).
The application's dialog is parented, so 31 is the number the residual is computed from
— and the first version of the residual test read the margin off a parentless probe,
passed alone, and failed in the full suite. It was right about a window PyFiji never
shows.

**The `bounds.y +` term has no specimen on this desktop.** Both monitors sit at y=0 and
the taskbar is at the bottom, so `shrinkByInsets` never lifts the work area's origin off
zero — no script here can produce a case that distinguishes `bounds.y + …` from `…`. The
`bounds.x +` term does have one. So the y origin is pinned by a test that says in its
name that its evidence is a source read, and the survey prints `NO SPECIMEN` rather than
omitting the row: a term that vanishes from the table reads as a term that was checked.

## 6. What the measurement cost, and the two mistakes it caught

**`Math.trunc` is ES6 and Nashorn is ES5.1.** The first launch died on it in three
places, losing steps 3 and 4 entirely — the same class of edge `docs/agents/measuring.md`
already records for `String.prototype.endsWith`, met again by someone who had read the
note. The sweep rows survived as `THREW` rows with their coordinates dropped, which is
worse than a clean failure: a file that looks populated and says nothing.

**Between opening a modal dialog and cancelling it, do nothing that can fail.** The same
throw landed inside the prediction *between* measuring each dialog and clicking its
Cancel button, so five modal dialogs were left open with nothing left to close them.
Only `halt(0)` ended the launch. The order is now measure → cancel → compute, and the
comment at the site says why.

## 7. Mutation testing

Seventeen mutations, **whole suite, no `-x`** — `CONTEXT.md`'s harness caution, earned on
#41 where a five-file subset with `-x` produced two rounds that disagreed about six
mutations. Every original string is verified back in the tree afterwards by a checker
that tests only for the original, never for the replacement.

| mutation | verdict |
| --- | --- |
| x divisor `2` → `4` | KILLED |
| y divisor `4` → `2` | KILLED |
| y divisor `4` → `3` | KILLED |
| drop the x clamp | KILLED |
| drop the y clamp | KILLED |
| drop `bounds.x +` | KILLED |
| drop `bounds.y +` | KILLED — by the source-read test, the only thing that can |
| the guard tests `h` instead of `w` | KILLED |
| the early return gives `0, 0` instead of "no move" | KILLED |
| `center_dialog` defaults to False | KILLED |
| `set_location` leaves centring on | KILLED |
| no `create()` before reading the frame | KILLED |
| flip the `center_dialog` test | KILLED |
| compute the position and never move | KILLED |
| flip the `_parent is not None` test | KILLED |
| never call `place` from `_open` | KILLED |
| `set_location` does not move | KILLED |

**17/17.** Two of these exist only because writing the tests exposed them: the
`create()` mutation is invisible to the obvious test — one that reads `frameGeometry()`
after `place` and computes its expectation from it agrees with itself whether or not the
native window was ever made — and "never call `place`" is invisible to every test of
`place` itself.

## 8. Absences

**The 20 other windows `GUI.center` places.** There are **21 call sites in 21 files**
outside `GUI.java` itself, and `GenericDialog.java:1566` is one of them:
`MessageDialog`, `YesNoCancelDialog`, `HTMLDialog`, `SaveChangesDialog`,
`WaitForUserDialog`, `TextWindow`, `ControlPanel` and eleven `PlugInFrame`s account for
the rest, and PyFiji has none of them. The rule is in `ij1/gui.py` where the next one
will find it.

**The image window's own placement.** `ImageWindow.java:143` calls `GUI.center(this)`
only under a static flag a plugin sets; the ordinary path is `setLocationAndSize`, a
different rule with a cascade and a `Prefs` key. Neither ij1 rule is transcribed, and
`ui/image_window.py` says so.

**`Prefs.getGuiScale() != 1`.** Every `GUI.scale*` method is an early return on this
install, and a scale other than 1 would also re-derive the dialog's font and so its
packed size (`:1556-1558`) — so the whole geometry would move, not just the position.

**A dialog that is resized after it opens.** The real dialog is resizable;
`GridBagLayout` would re-centre its grid and nothing measured shows what happens to the
window's position. PyFiji's is fixed-size, which is the divergence #37 already named.
