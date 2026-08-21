# The image census: nine rows, six terms, and one of them cannot be a key on its own

[#173](https://github.com/aseeber/PyFiji/issues/173) asked which accessors join the snapshot so
that nine rows of [`empty-cells.tsv`](empty-cells.tsv) stop reading `-`, and what the rows record
once they do. `tools/image_census.js` is the instrument, `tools/image_census.py --check` is the
reader, and the four tables are
[`image-census.pristine.a.tsv`](image-census.pristine.a.tsv),
[`.pristine.b.tsv`](image-census.pristine.b.tsv),
[`.armed.a.tsv`](image-census.armed.a.tsv) and
[`.armed.b.tsv`](image-census.armed.b.tsv).

**In one sentence:** six terms answer all nine rows; four are new keys and two are widenings; the
widenings' whole cost lands on rows they buy nothing for; the alternative the ticket offered buys
nothing at all; and one of the four new keys would poison 178 rows unless `reset()` changes with
it.

## 1. What was asked and what came back

Four launches: two arms crossed with two specimens, one specimen per launch because
`docs/agents/measuring.md`'s *Comparing two arms in one JVM* cost this reference ten evidence tiers
the last time two things varied at once.

| row | pristine | armed | `armed` precondition |
| --- | --- | --- | --- |
| 112 `Properties... ` | `-` | `roi` | roi dressed: name, stroke, fill, sw 3, pos 2, grp 4, corner 6 |
| 123 `Image to Selection...` | `roi` | `roi`, `roi0` | `setRoi(OvalRoi)` |
| 139 `Rounded Rect Tool...` | `roi` | `roi` | options `corner=20` |
| 192 `Stop Animation` | `-` | `animate` | `setAnimate(true)` |
| 230 `Scale to Fit` | `scalefit` | `scalefit` | `setScaleToFit(true)` |
| 235 `Hide Overlay` | `hideovl` | `-` | `setHideOverlay(true)` |
| 236 `Show Overlay` | `-` | `hideovl` | `setHideOverlay(true)` |
| 240 `Toggle Overlay` | `hideovl` | `hideovl` | `setHideOverlay(true)` |
| 245 `Overlay Options...` | `drawlabels`, `ovllab` | `-` | both writes pre-applied |

Six of nine move in the pristine arm, seven in the armed arm, and **every one of the nine moves in
at least one** — so all nine are answered. `pristine` is what the reference would have recorded had
the terms been present; `armed` is each row's own fork taken the other way, which is a reading six
of the nine discharges asked for and none of them had.

**Every cell is invariant.** Specimen a and specimen b agree on every column of both arms except
`spec` and `ms`. That was the expected answer — `reset()` builds the roi and the overlay
identically for both specimens — and it is measured anyway, because
[#163](https://github.com/aseeber/PyFiji/issues/163) spent a ticket on nine tiers that were read
rather than driven.

## 2. Four new keys and two widenings, and they are not the same kind of cost

| term | shape | price |
| --- | --- | --- |
| `img.hide` = `imp.getHideOverlay()` | new key | gated on [#202](https://github.com/aseeber/PyFiji/issues/202) |
| `img.drawlab` = `Analyzer.drawLabels` | new key | #202 **and** a `reset()` change — see §5 |
| `img.fit` = `ImageCanvas.getScaleToFit()` | new key | gated on #202 |
| `img.anim` = `StackWindow.getAnimate()` | new key | gated on #202 |
| `img.roi` widened | widening | 114 committed cells restated |
| `img.ovl` widened | widening | 90 committed cells restated |

A **new key** is gated on #202 because `KEYS` is not only a list of what to read: it is the anchor
`command_effects_join.py`'s `_decompose` parses every committed `after_all` with, key by key,
marker by marker. A 43rd entry makes `--check` refuse on all 424 rows, and
`cell_reproducibility.py`'s census digests against a first run that is not committed. #172 measured
that; #202 owns the three launches.

A **widening** is a different cost and a cheaper one in the place that matters: `KEYS` is unchanged,
so the anchored parse still holds and #202 does not gate it. Two things follow that are easy to get
wrong.

**The blast radius lands entirely on rows the widening buys nothing for.** 114 committed cells carry
`img.roi` and 90 carry `img.ovl`, and **none of those is one of the nine** — all nine read `-` on
both passes, which is why they are in `empty-cells.tsv` at all. So a widening's cost is paid by 204
cells that already had an observable, in exchange for cells on rows that had none.

**And a widening inherits a format constraint a new key does not.** `parse_terms` cuts each value
at the next key's marker and refuses a cell whose earliest and latest cut disagree. `img.roi` is
followed by `img.ovl` and `img.ovl` by `img.thr` — so a value that spells `"; img.ovl="` is a
refusal, and **a roi's name is user text**. The instrument uses `/` as its own term separator and
`safe()` strips `=`, `;` and `/` out of every free-text term. A new key carrying a roi name would
have exactly the same problem; a widening is where it is easy to forget, because the key already
parses.

## 3. `Properties... ` refutes its own discharge, and the refutation needed the widening built

The discharge said: *"img.roi must carry name, position, group, stroke colour, fill colour and
stroke width before any cell can witness :205-283."* The widening was built, the row was driven, and
**it moves nothing** — on both specimens.

So the cell is empty because every write puts back what was there, not because the instrument is
blind. The row is an `identity arm`, which is where [#148](https://github.com/aseeber/PyFiji/issues/148)
had it before its refutation pass moved it to `instrument gap` on the grounds that kind 5 requires
the instrument to have been watching the key that would have moved. That objection was correct and
unanswerable at the time — and building the key is the only thing that could answer it. It answered
it the other way.

The `armed` arm is where the row's real finding is. With the roi dressed first, **exactly one term
moves**: `fill=0xff0000ff` → `fill=null`. That is the macro-forced `fillc="none"` at
`RoiProperties.java:102-104` clearing a real fill colour, measured, and the six other dressed terms
(name, position, group, stroke colour, stroke width, corner diameter) survive untouched. A port owes
that one write and no others.

**A side finding, and it is a port-fidelity one rather than an instrument one.**
`Roi.setFillColor(Color)` writes `null` into the `strokeColor` **field** — not a getter that hides
it, the field, read directly by reflection. So setting a fill colour destroys a stroke colour, and
`img.roi` can see neither today. A port that stores the two independently diverges invisibly.

## 4. The guard-drop alternative buys nothing, and the refusal is falsifiable

`Image to Selection...`'s discharge offered two routes: record the roi's class, **or** drop the
`type != RECTANGLE` guard at `command_effects.js:856` so a mask digest is always taken. The second
buys nothing:

* `Roi(32,32,16,16).getMask()` is `null`;
* `ImageRoi(32,32,ip).getMask()` is `null`, and `ImageRoi`'s constructor calls
  `super(x, y, ip.getWidth(), ip.getHeight())` (`ImageRoi.java:27-28`), which types it `RECTANGLE`.

So with the guard removed the digest would gain no term on **either** side of the row and the cell
would stay empty. Only the class buys it, and the pristine cell reads
`0:32,32,16,16/Roi/name=null/...` → `0:32,32,16,16/ImageRoi/name=second/stroke=0xff000000/...`.

That is an absence, so it owes a demonstration that the method can still see a presence —
`measuring.md`'s [#170](https://github.com/aseeber/PyFiji/issues/170) rule. The `armed` arm is that
demonstration: with an `OvalRoi` precondition, `roi0` — today's digest, carried verbatim in the same
table — **does** move, to `1:32,32,16,16:pxe402be00`. So the guard matters when the roi being
replaced is non-rectangular, which the reference's precondition never is, and `roi0` is a working
column whose silence in the pristine arm is a reading rather than a dead cell.

Two things the class term picks up that the discharge did not predict: the installed `ImageRoi` is
**named after the source image** (`name=second`) and carries a black stroke colour, neither of which
a directly-constructed `ImageRoi` has. `OverlayCommands.java:235-241` sets both.

## 5. `Analyzer.drawLabels` leaks past `reset()`, and that is what stops it being just a key

`Overlay Options...` moves two terms in the pristine arm: `Analyzer.drawLabels` `1>0`, and the
Overlay's own label state `lnb>lnB` — `getDrawBackgrounds()` false→true with `getDrawLabels`,
`getDrawNames`, `getLabelColor` and `getLabelFont` all holding. With both writes pre-applied the row
moves **nothing**, which is what says they are unguarded.

`Analyzer.drawLabels` is a **private static** with a setter and no getter, `true` at class init, and
not preferences-backed. `reset()`'s `restorePrefs()` restores the in-memory `ijPrefs` Properties
object; it does not touch Java statics. So the flip survives every subsequent `reset()`.

Measured, not argued: the instrument drives a `<no command>` control row **before** the walk and a
`<reset only>` sentinel **after** it. In all four launches the control reads `1` and the sentinel
reads `0`. A before/after pair on one row cannot see a leak; a row that runs nothing can.

`Overlay Options...` is row 245 of the 424, and row 0 is the reference's own control — so **178 rows
follow it**. A `img.drawlab` key added to the harness as it stands would read `1` for rows 1–244,
`1>0` on row 245, and `0` on all 178 after it: a column that changes once, mid-table, for a reason
that is not the row's. That is the same shape #172 found in `java.awt.Window.getWindows()` never
forgetting a disposed window. **#202 must extend `reset()` and not only `KEYS`.**

The other five terms are restored, and the check asserts that too — a leak finding that named the
wrong term would still be green if it only looked at the one term.

## 6. Three smaller corrections the tables carry

* **`corner` is inert across all nine rows, in both arms.** `Rounded Rect Tool...`'s discharge asked
  for `cornerDiameter` as one of four widened terms; driving the row with `corner=20` in the options
  string leaves the **existing** roi's `cornerDiameter` at 0. The arc size lands in the
  `toolbar.arc.size` preference (`Toolbar.java:1035-1040`), which the existing 42 keys already read.
  Of the four terms that discharge names, two move: `stroke=null>0xffffff00` and `sw=0>1`.
* **`Stop Animation`'s 517 ms is not the animation.** `ms` reads 517–520 in **all four** launches,
  arm regardless, so it is the `IJ.wait(500 + 1000/animationRate)` and nothing else. A port that
  stops an animation instantly still owes the wait.
* **`Toggle Overlay`'s second reading was taken a better way than asked.** The discharge wanted a
  *second toggle in the same JVM*; that measures the flip and the invocation count at once, which is
  the confound [#185](https://github.com/aseeber/PyFiji/issues/185) spent a ticket removing from this
  reference. Setting `hideOverlay` true as a precondition gets the same reading — `1>0` — with every
  pass still its row's first.

## 7. What #173 did not reach

**The `apply=true` arm of `Overlay Options...`.** The options string carries no `apply` key, so
`getNextBoolean`'s macro arm returns false and `RoiProperties.java`'s third write never lands. Its
`kind` and `sub` are left exactly as #148 set them: #173's data says nothing about which arm the
checkbox chose, and re-opening a precedence call on an argument rather than a measurement is what
`empty_cells.py` exists to refuse. It is the one arm of the nine still unmeasured.

**`Show Overlay`'s RoiManager arm** at `OverlayCommands.java:284-288` — the one that would move
`roiman`, `wins` and `front`, keys the reference already has. That arm needs a precondition
(`imp.getOverlay() == null` plus a RoiManager holding more than one roi), not an instrument.

## 8. A `Properties...` that is not this one

The row is `Properties... ` **with a trailing space**. `Edit ▸ Selection ▸ Properties...` is
`ij.plugin.Selection("properties")` and `Image ▸ Properties...` is
`ij.plugin.filter.ImageProperties`; the corpus separates the two labels by exactly that space, and
twenty labels in `command-effects.tsv` carry one. The first draft of this work read the wrong row's
ruling all the way to a blast-radius count before the plugin name gave it away — and `IJ.run` would
have driven either one without complaint. `image_census.py --check` now asserts each of the nine
labels against its index in the committed corpus, so the substitution cannot happen silently again.
