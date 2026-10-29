# `Image ▸ Adjust ▸ Threshold...` — one label, one window, and a number that is the roi's

[#555](https://github.com/aseeber/PyFiji/issues/555). `Threshold...` (`IJ_Props.txt:124`,
`adjust04`, spelled `Threshold...[T]`) is `ij.plugin.frame.ThresholdAdjuster`, filed since
[#452](https://github.com/aseeber/PyFiji/issues/452) under *a non-image top-level window*.
It runs. **No Fiji was launched, no `jjs` was run and no reference was taken**: every figure
below comes off `docs/wayfinder/command-effects.tsv`, `docs/wayfinder/ij-prefs-fixture.txt`,
`tools/command_effects.js` and the pinned 1.54p tree under `build/ij1src/`.

The modules are `src/pyfiji/ij1/threshold_adjuster.py` and
`src/pyfiji/ui/threshold_adjuster.py`; the evidence is `tests/test_threshold_adjuster.py`.

| | before | after |
| --- | --- | --- |
| rows of this class that are answered | 0 of 1 | **1 of 1**, running |
| new mechanism names | — | **0** — `a non-image top-level window` keeps twelve other labels |
| `ij.plugin.frame.PlugInDialog`'s group of that entry | 1 | **0** — and the row leaves the table |
| mechanism queue, labels | 57 | **56** |
| `AutoThresholder` algorithms built | 0 of 17 | **2 of 17**, plus `bilevel` |
| committed cells asserted | 0 | **2** — one row × two specimens |

---

## 1. The cell is specimen-dependent and the deciding statement is `baseCM`'s nullity

`command-effects.tsv:158` watches three terms and no pixel key:

    wins   Results -> Results|Threshold     WindowManager.addWindow(this) (:95)
    dlg    ThresholdAdjuster[Threshold]     show() (:279)
    thr    51-199 -> 98-255    on specimen a    autoSetLevels (:470)
           61259-62009 -> unchanged on b        the same call, not reached

Both specimens arrive with a threshold set the same way — `tools/command_effects.js:2221`
is `ip.setThreshold(lo, hi, ImageProcessor.NO_LUT_UPDATE)` — so the difference is not in the
inputs. `ThresholdAdjuster.java:452-453` is where it is made, and it carries ij1's only
self-doubting comment:

    boolean isThreshold = minThreshold != ImageProcessor.NO_THRESHOLD
            && ip.getCurrentColorModel() != ip.getColorModel(); //does not work???

The second conjunct is `cm != baseCM`, which asks *has this processor's LUT ever been
forked*, and the three processors fork it under different rules — **one missing early
return** is the whole of it:

| | `NO_LUT_UPDATE` returns before the fork? | `baseCM` after | `:452` answers |
| --- | --- | --- | --- |
| `ByteProcessor` (`:480-486`) | **yes**, inherited from `ImageProcessor.java:521-522` | `null` | false → `autoSetLevels` |
| `ShortProcessor` (`:1129-1162`) | **no**, the override has no such line | set | true → round trip |
| `FloatProcessor` (`:1061-1092`) | **no**, same shape | set | true → round trip |

So the 8-bit specimen is auto-thresholded and the 16-bit one is not.
`ImagePlus.base_color_model` is the field this port grew for it, and
`threshold_adjuster.is_threshold` is the predicate it exists for.

**The corroboration is one line of Java and is now also a measurement.**
`ImageProcessor.scaleAndSetThreshold:763-765` sends an upper level of exactly `255.0` to
**65535** on a 16-bit image, so had `autoSetLevels` run on specimen b its upper bound could
not have stayed at 62009. Driving that specimen through
`ImagePlus.set_auto_threshold("Default dark no-reset")` directly answers **61710-65535**.

---

## 2. `98` is the roi's number, and a blank specimen could not have found it

The 8-bit half grades `auto_thresholder.default_iso_data` end to end, and one statement
beside it: `IJ.setAutoThreshold`'s `ip.setRoi(imp.getRoi())` (`IJ.java:1496`). The
specimen's recipe is `(x*4 + y*7 + z*11) % 256` with four pixels patched into slice 1
(`tools/command_effects.js:1928-1929`) and `roi=32,32,16,16`, and the two answers are:

| histogram | `Default` returns | `+1` (dark background, non-inverted LUT) |
| --- | --- | --- |
| the whole 64×64 plane | 127 | 128 |
| the 16×16 roi | **97** | **98** |

A transcription that dropped the `setRoi` would have produced a plausible pair of numbers
and failed the cell by one bin, which is why `tests/test_threshold_adjuster.specimen` is the
first in this tree to build the reference's *pixels*. Every other suite says *"the pixels
are not the reference's (nothing here grades a pixel)"* and builds an `image_stack.create`
blank; this row grades one. A blank 8-bit image's roi histogram has **one** occupied bin, so
`AutoThresholder.bilevel` answers it in a branch and no algorithm runs at all.

---

## 3. Two of seventeen algorithms, and the split is where an *oracle* stops

`AutoThresholder.java` is 1,390 lines and seventeen algorithms behind one dispatch.
[#154](https://github.com/aseeber/PyFiji/issues/154) took the names and refused the
arithmetic; #555 moved the split by exactly two:

* `Default` → `defaultIsoData` (`:100-123`), which damps the mode bin at 2×/1.5× and then
  calls `IJIsoData`;
* `IJ_IsoData` → `IJIsoData` (`:126-163`), which zeroes the first and last bins for the
  duration and restores them on **both** exits;
* `bilevel` (`:166-188`), which is not one of the seventeen and is not optional — `:46-48`
  runs it before the switch on every call.

The other **fifteen** refuse by name inside the switch. The rule is not *how hard* but
*what grades it*: `command-effects.tsv:158` is the only reference in this tree for any of
the seventeen and it drives one. Porting all of them would be seventeen opportunities for a
silent arithmetic defect and one opportunity to catch one.

Three near-identical names are worth keeping apart: `defaultIsoData` damps, `IJIsoData` does
not, and `IJDefault` (`:188-224`, `public static`, **no caller anywhere in ij1**) is
`IJIsoData` without the two sentinel bins being zeroed. Only the first two are transcribed.

---

## 4. The threshold *painting* layer landed, and ADR 0007's #154 addendum is why it had to

That addendum ruled that `set_threshold`'s three painting modes *"build a second palette and
install it, which is the threshold display layer and a mechanism of its own"*. That is a
correct description and it was the whole row: `ThresholdAdjuster` passes `lutColor` —
`RED_LUT` on a fresh preferences file — on **every** path, so a refusal there is a refusal
for every click.

What landed is four bodies rather than one, because ij1 has four:

* `ImageProcessor.setThreshold:510-580` — the base, three painting loops over a 256-entry
  table, and `baseCM = cm` at `:526`;
* `ByteProcessor.java:480-486` — `super()` then two clamps, and the second
  (`!= NO_THRESHOLD`) is what stops the −808080 sentinel being clamped to 0;
* `ShortProcessor.java:1129-1162` and `FloatProcessor.java:1061-1092` — their own bodies,
  which clamp the *argument* rather than the stored field, hand `OVER_UNDER` back to the base
  *scaled into 0-255*, and paint with `getThresholdColorModel` (entry **255 only**, red)
  rather than with the base's band table.

`resetThreshold` grew its second half at the same time (`cm = baseCM; baseCM = null`), which
is what makes `Reset` take the red off. The sentence that stood on it — *"`baseCM` is only
ever set by one of the painting arms `set_threshold` refuses, so there is nothing here to put
back"* — was true while they refused and would have been the first thing to go wrong.

**And giving `resetThreshold` its missing statement broke a second function within the hour,
which is [#554](https://github.com/aseeber/PyFiji/issues/554)'s finding repeated one method
along.** `image_processor.set_color_model` was calling `imp.reset_threshold()` as a stand-in
for `ImageProcessor.java:196`'s single `minThreshold = NO_THRESHOLD`, with its own docstring
saying *"the difference is unobservable for the reason that method's docstring gives"*. True
of a method that cleared two fields; false the moment it cleared four — ij1's `setColorModel`
**clears** `baseCM` (`:193`) where `resetThreshold` **restores** it (`:778-781`), so
installing a LUT on a 16-bit image put the old palette straight back.

Thirteen cells of `tests/test_lut_loader.py` said so, **all of them specimen b and none of
them specimen a**, which is the same partition `baseCM`'s nullity makes in §1 and is the proof
it was that and not the palette: an 8-bit image's `NO_LUT_UPDATE` threshold never forks, so
there was nothing to put back. `_clear_threshold_caches` is the four statements spelled out,
and the rule it leaves behind is: **two methods that happened to agree are not one method**.

---

## 5. The five preferences are named absences and the measured install carries the five defaults

`:97`, `:211`, `:220`, `:221` and `:229` read five keys and `close()` (`:937-942`) writes
six. `ij1/prefs.py` has a `Key` for none of them and ADR 0011 forbids writing
`IJ_Prefs.txt`, so this window reads ij1's **defaults** and saves nothing. That costs the
cell nothing, and the reason is measured rather than assumed:

| key | ij1's default | `ij-prefs-fixture.txt` |
| --- | --- | --- |
| `.threshold.dark` | `Prefs.blackBackground` (`:211`) | `true` — and `black_background()` is `True` |
| `.threshold.mode` | `RED` (0) | `0` |
| `.threshold.no-reset` | `true` | `true` |
| `.threshold.raw` | `false` | `false` |
| `.threshold.16-bit` | `false` | *absent* |

Five keys, five agreements, so `"Default dark no-reset"` is the option string both the
reference and this port compose. `.threshold.dark` is the one that could have gone either
way, because its default is **another preference** rather than a literal. The table is
asserted against the fixture rather than restated, which is what makes the divergence
*checked*: the day somebody's file disagrees, the test says so and the cell is what moved.

`.threshold.loc` is the sixth and is `contrast_adjuster.LOC_KEY`'s absence exactly.

---

## 6. `IJ.setAutoThreshold` was paid in full by a ticket that was not its row's

The mechanism queue has carried `IJ.setAutoThreshold` since
[#527](https://github.com/aseeber/PyFiji/issues/527) with exactly one label,
`Plugins ▸ Utilities ▸ Benchmark`. [#539](https://github.com/aseeber/PyFiji/issues/539)
batched it as a *"small statement"* and declined it;
[#556](https://github.com/aseeber/PyFiji/issues/556) measured it as nineteen lines over five
overloads and a 1,390-line thresholder and declined it again, writing that *"building the
nineteen lines alone would turn one refusal into a deeper one and move no row"*.

Both readings were right, and #555 paid it anyway — because
`ThresholdAdjuster.autoSetLevels:509` is `imp.setAutoThreshold("Default dark no-reset")` and
a *different* row's committed cell grades the number at the far end. `Benchmark` moves two
statements, from `:98` to `:101`, and stops at `ParticleAnalyzer.analyze`.

That is #545's rule — *a refusal names the obstacle a walk can find rather than the one that
binds the row* — measured from the **paying** side for the first time. `report_mechanism_queue`'s
sentence *one label here is one label that runs the day that mechanism lands* is false here
in the loudest available way: the mechanism landed and the label did not move.

**The entry is not re-pointed, and the price is written down.** The honest successor is
`ParticleAnalyzer.analyze` (`ij1/particle_analyzer.ANALYSIS_ABSENT` was the same sentence
from that class's side; [#564](https://github.com/aseeber/PyFiji/issues/564) retired both the
constant and the absence, and `particle-rows.md` §8 is what `Benchmark` reaches instead). It
was tried on this branch and `mechanism_reach --check` refused it in one line:

    second-reading: 1 row(s) the port says are waiting on a mechanism,
    which the `sealed` walk rules out: ['Benchmark -> ParticleAnalyzer.analyze']

because `Benchmark.analyzeParticles:101` is `IJ.run(imp, "Analyze Particles...", …)` and **a
command string is not an edge in ij1's call graph**. So the re-filing costs a vocabulary
swap, a `SITES` entry for an overload pair, and a ruling on whether a command-string dispatch
counts as reaching — which is `Benchmark`'s ticket and not this one. #549's arrangement:
obey the ruling, and leave a number behind.

---

## 7. The barrier census flipped three classes this ticket never opened, and it is the SCC

`built` 773 → 780 and `refuses` 806 → 810, derived against a `git worktree` of HEAD.
`arrived` is **eleven** and every one is an `ImagePlus` method — eight built, three refusing;
`left` is empty; `flipped` is five. **Eleven methods arrived and the two columns moved by
seven and four**, which is the clearest statement that pair has of why neither is a count of
anything a landing did: three of the five flips are in files this landing never opened.

| method | before | after | nearest refusal `--method` reports |
| --- | --- | --- | --- |
| `Binary.dialog_item_changed` | built | refuses | `Ij.set_auto_threshold` |
| `ResultsTable.clone` | built | refuses | `Ij.set_auto_threshold` |
| `StackWindow._animate_changed` | built | refuses | `Ij.set_auto_threshold` |
| `ImagePlus.set_threshold` | refuses | **built** | — the painting arms |
| `ImagePlus.set_binary_threshold` | refuses | **built** | — the same |

This is **not** #538's cross-class homonym a fourth time. `mechanism_reach.SCC_MEMBER` is
`ij.IJ` and `SCC_SIZE` is 288, so a refusing `def` added to `Ij` is reachable from every
member of that component at once. The risk the ledger has been pricing as *a homonym added
without a caller* has a bigger sibling: **a refusal added to a class inside the SCC flips an
arbitrary number of unrelated verdicts, and nothing about the landing predicts which.**

`ThresholdAdjuster.run` reads `refuses` on **both** sides — #546's, #548's, #552's, #556's
and #554's verdict a sixth time, and the first where the method reaches a refusal it put
there itself.

---

## 8. Declared and not paid

* **`Stack histogram`** refuses by name. `ThresholdPlot.setHistogram:1081-1087` builds a
  `StackStatistics` over the whole stack (or over one channel of a hyperstack through
  `ChannelSplitter.getChannel`) and `:1090-1095` writes it back as the display range;
  `IJ.setStackThreshold` (`IJ.java:1512-1550`) is the second half. Neither specimen ticks it.
* **`Apply` on a 32-bit image** refuses by name: ~~`ij.gui.YesNoCancelDialog`, a third modal
  shape, and~~ — the box is built as of
  [#620](https://github.com/aseeber/PyFiji/issues/620), so the entry names what the
  answer reaches instead of the widget that asks — its *Set to NaN* answer runs
  `ij.plugin.filter.NaNBackgrounder`, a row that is not in this tree, and its other arm
  is the 8-bit mask conversion, a whole class away as well.
* **Fifteen of the seventeen methods** refuse inside `get_threshold`'s switch (§3). The
  drop-down lists all seventeen because ij1's does.
* **`Apply` on a stack reaches `Thresholder.convertStack`'s dialog**, not the mask — which
  `apply`'s **empty** `catch (Exception e) {}` (`:856`) would have swallowed silently. The
  test asserts the stack-ness rather than the pixels for exactly that reason, and drives the
  mask on a single image instead.
* **The two `TextField`s do not respond to `VK_UP`/`VK_DOWN`** (`:337-352`). Qt delivers
  arrow keys to a focused `QLineEdit` as cursor movement, and intercepting them needs an
  event filter whose behaviour nothing here measures.
* **`IJ.altKeyDown()`/`shiftKeyDown()`** have no key-state table, so
  `adjustMinThreshold`'s width-preserving drag (`:694-707`) is unreachable.
* **No geometry reference**, #201's shape: the `Insets` are transcribed constants and
  nothing grades them.
* **`Prefs.saveLocation` and `Prefs.getLocation`** are both named absences (§5).
