# `ij.plugin.filter.Filters`, all six rows, across three submenus

[#427](https://github.com/aseeber/PyFiji/issues/427) — ninety-five lines of ij1 whose `run`
is six `if (arg.equals(...))` blocks, and **four `ImageProcessor` doors underneath them that
disagree about everything except which nine pixels they read.**

| row | tier | arg | measured arm | answer |
| --- | --- | --- | --- | --- |
| `Invert` | specimen-dependent | `invert` | `ip.invert()`, `Filters.java:36` | **runs** |
| `Smooth` | specimen-dependent | `smooth` | `ip.smooth()` -> `filter(BLUR_MORE)`, `:45` | **runs** |
| `Sharpen` | specimen-dependent | `sharpen` | `ip.sharpen()` -> `convolve3x3`, `:52` | **runs** |
| `Find Edges` | specimen-dependent | `edge` | `ip.findEdges()` -> `filter(FIND_EDGES)`, `:59` | **runs** |
| `Add Noise` | specimen-dependent | `add` | `ip.noise(25.0)`, `:65` | **runs** |
| `Add Specified Noise...` | specimen-dependent | `noise` | `GenericDialog` then `ip.noise(sd)`, `:74-83` | **runs** |

The module is [`src/pyfiji/ij1/filters.py`](../../src/pyfiji/ij1/filters.py) and the tests
are [`tests/test_filters.py`](../../tests/test_filters.py). The reference is
`filters-reference.tsv` — **377 rows** measured under `jjs` with no Fiji running, by
`tools/filters_reference.js`, and diffed by `tools/filters_survey.py --compare`: 2262 cells,
all agreeing.

**No Fiji was launched and no lock taken.** `tools/fiji_locks.py --census` puts the oracle in
the *neither* bucket, which is where `docs/agents/measuring.md` §3 says a question about
`ij/process` and `ij/plugin/filter` belongs. `docs/wayfinder/fiji-locks.md` §3 records what
that classification cost here, which is one arm nothing headless can reach.

## 1. Six rows in three submenus is what #142's spanning clause is for

`Edit ▸ Invert`, `Process ▸ Smooth`, `Process ▸ Sharpen`, `Process ▸ Find Edges`,
`Process ▸ Noise ▸ Add Noise` and `Process ▸ Noise ▸ Add Specified Noise...` — one class,
three submenus, one tier. Every ticket before this one that earned a *class* unit earned it
by spanning **tiers**: `ij.plugin.filter.Binary`'s nine rows are eight specimen-dependent and
one invariant, and `ij.plugin.filter.Shadows`' nine are the same shape one submenu over. This
is the first to earn it the other way.

The counterfactual is in `tests/test_menus.py`'s rival scores, run rather than argued. Under a
`(submenu, tier)` rule these six rows would have been split across three tickets — and the
tell is that the rival's *line* count does not move at all when they land, because all three
of those submenu keys still hold rows of other classes. What it loses instead is **three
coupled pairs**, which is the only place a rule keyed on the menu can see that three tickets
were never separable.

## 2. Four doors, nineteen implementations, and the menu says none of it

`Filters.run` is six calls. What they reach is:

    ip.invert()      ImageProcessor.java:2164  process(INVERT, 0.0), the private 256-entry LUT
                     ShortProcessor.java:582   its own, about a range it resets first
                     FloatProcessor.java:524   process(INVERT, 0.0), its own, in float32
    ip.smooth()      ImageProcessor.java:1633  if (width>1) filter(BLUR_MORE)
    ip.findEdges()   ImageProcessor.java:1648  if (width>1) filter(FIND_EDGES)
                     ColorProcessor.java:820   filterRGB(RGB_FIND_EDGES, 0.0) -- no guard
    ip.sharpen()     ImageProcessor.java:1639  if (width>1) convolve3x3({-1..12..-1})
    ip.noise(sd)     ImageProcessor.java:2270  abstract; four overrides

`filter(int)` is abstract with four overrides, `convolve3x3` is abstract with four,
`noise(double)` is abstract with four, and `invert()` has two overrides over a `private`
method. Nineteen implementations behind six menu rows, and the disagreements are not details:

| what | 8-bit | 16-bit | 32-bit | RGB |
| --- | --- | --- | --- | --- |
| `Smooth`'s arithmetic | `(sum+4)/9` in `int` | the same | `sum * 0.11111111f` | `(sum+4)/9` per channel, in a packed word |
| `Smooth`'s border | `filterEdge`, a separate loop | the window clamps | the window clamps | the window clamps |
| `Sharpen`'s border | the window clamps | the window clamps | the window clamps | **the interior only** |
| `Find Edges`' clamp | 255 | 65535 | **none** | 255 per channel |
| `Find Edges`' width | `int` | `double` | `float` | `int` per channel |
| `noise`'s bound | reject-and-redraw at 0..255 | at 0..65535 | **no bound, one draw** | the byte loop, three times |
| `noise`'s range | unchanged | `resetMinAndMax` | `resetMinAndMax` | unchanged |

So `Smooth` and `Sharpen` leave **different borders** on the same RGB image, because one goes
through `filter` and the other through `convolve3x3` — and that is one override's difference
rather than a rule about smoothing or sharpening.

## 3. `Sharpen`'s kernel sums to 4, which is the first time a menu row reaches the rounding term

[#433](https://github.com/aseeber/PyFiji/issues/433) built `convolve3x3` and could not reach
its `(sum + scale/2)/scale` rounding term from any row of the submenu it was built for:

> Every one of them sums to 1. […] with `scale == 1` the `if (scale==0) scale = 1` guard, the
> `(sum + scale/2)/scale` rounding term and Java's truncate-toward-zero division are all dead
> on these nine rows.

That reference therefore carries five kernels no menu row can produce. `ImageProcessor.java
:1641-1643` is `{-1,-1,-1,-1,12,-1,-1,-1,-1}`, which sums to **4**: `scale/2` is 2, every
8-bit and 16-bit pixel is rounded rather than truncated, and dropping the term moves pixels.
`tests/test_filters.py` runs exactly that substitution over the committed rows.

So the two tickets are a pair: one built the door and could not open it from a menu, and the
next opened it with the one kernel in the whole menu whose sum is not 1.

## 4. `columnRGB` overturned a reading, which is the whole argument for measuring a row

`ColorProcessor.findEdges` (`:820-822`) is

    public void findEdges() {
        filterRGB(RGB_FIND_EDGES, 0.0);
    }

— an **override with no `if (width>1)`**, where `ImageProcessor.findEdges` has one. The
transcription read that as a deliberate exemption for RGB: a one-pixel-wide colour image would
find edges where an 8-bit one is returned untouched. It wrote that into four docstrings and
into the specimen table's own note.

The `columnRGB` row of the reference says the answer is the untouched specimen. The arm the
override reaches is

    case RGB_FIND_EDGES:
        r.findEdges(); g.findEdges(); b.findEdges();          ColorProcessor.java:731-735

and `ByteProcessor` inherits the **guarded** method. The exemption cancels itself three lines
later.

What makes this a finding rather than a typo is the comparison beside it: `RGB_MIN`,
`RGB_MAX` and `RGB_MEDIAN` call `r.filter(MIN)` and `r.medianFilter()`, which are *not*
guarded. So `RGB_FIND_EDGES` is the one arm of the twelve whose per-plane call goes through a
wrapper, and there is no rule here to infer — only twelve lines to read, or one row to
measure.

## 5. The two `Process ▸ Noise` rows are not the same row with a dialog

    if (arg.equals("add")) { ip.noise(25.0); return; }                     Filters.java:64-67
    ...
    if (slice==1) { ... sd = gd.getNextNumber(); }                                  :73-82
    ip.noise(sd);                                                                   :83

`Add Noise` is a **literal**. `Add Specified Noise...` is a static initialised from
`Prefs.getDouble(Prefs.NOISE_SD, 25.0)` and overwritten by the dialog. On a fresh install the
two agree; on an install where anyone has typed a number into the dialog they do not — and the
divergence survives a restart, because `Prefs.java:506` writes the static out through
`Filters.getSD()`.

The `sd` group measures it by driving the pair three times, and the `value` cell carries
`getSD()` after each row:

| typed | `noise`'s pixels | `noise`'s `getSD()` | `add`'s pixels | `add`'s `getSD()` |
| --- | --- | --- | --- | --- |
| `standard=40` | moved | 40.0 | moved by 25.0 | 40.0 |
| `standard=0` | **unchanged** | 0.0 | moved by 25.0 | 0.0 |
| no key at all | **unchanged** | 0.0 | moved by 25.0 | 0.0 |

Three things a reader should take from that table. A standard deviation of **0** still draws
one gaussian per pixel and rounds every one to zero, so the pixels do not move and the shared
stream does — which no digest can see and the `value` column can. An options string that names
**no key** leaves the static alone, because `getNextNumber`'s macro branch falls back to the
field's own text and `theText.equals(originalText)` takes the default arm. And `add`'s three
rows are **pixel-identical to each other** while their `value` cells change, which is the
cleanest statement available that the literal cannot see the static.

`Macro.trimKey` (`Macro.java:159-168`) is why the key is `standard` and not
`standarddeviation`: the first word of the label, lowercased, with the colon stripped.

## 6. `IJ.register` is on one arm of one row, and it is there for that static

`Filters.java:84` is `IJ.register(Filters.class)`, on the `noise` arm and on no other.
`ImageJ.register` (`:694-697`) appends the class to a `Vector` that exists so
`Menus.updateImageJMenus()`'s fresh `PluginClassLoader` does not reload the plugin and lose
its statics. The static it is protecting is `sd`.

Two things follow that a transcription would tidy away. It is **outside** the `slice==1`
block, so a 17-slice stack calls it seventeen times and sixteen of those are no-ops inside
`ImageJ.register`'s `if (!classes.contains(c))`. And with `IJ.getInstance()` null the whole
call is `IJ.java:1070`'s guarded nothing — which is every session PyFiji has, and every
session this reference was taken in.

## 7. `noRoi` fires on a selection that is not an area

    Roi roi = imp.getRoi();
    if (roi!=null && !roi.isArea()) noRoi = true;                          Filters.java:22-24
    ...
    if (noRoi) ip.resetRoi();                                                       :32-33

`Roi.isArea` is `(type>=RECTANGLE && type<=TRACED_ROI) || type==COMPOSITE`, so a **line**, a
polyline, a freeline, an angle and a point are all not areas. Click `Smooth` with a line
selection and the whole image is filtered.

The `noroi` group measures it as an identity rather than as a claim: every one of its 28 rows
sets a rectangle on the processor *and* a line on the image, and its `out_md5` equals the
corresponding `row` group cell — the one with no selection at all — while the `roi` group's
`inner` cell does not. The one argument that cannot discriminate is the one that names
nothing, which returns the plane untouched either way; it is excluded from that half of the
assertion and included in the other.

## 8. The `invert` arm's counter fires once per click and only on a 16-bit stack

    ip.invert();
    slice++;
    if (imp.getBitDepth()==16 && imp.getStackSize()>1 && slice==imp.getStackSize())
        imp.resetDisplayRange();                                          Filters.java:36-39

Three conjuncts, so the reset happens **once per click on a 16-bit stack and never
otherwise**. The `stack` group drives three slices over a 16-bit specimen and an 8-bit
control, six rows, and **five of the six do not move**: the sixth is the only place
`resetDisplayRange` is reached.

It is needed because `ShortProcessor.invert` deliberately puts the old window back:

    double min2 = getMin();
    double max2 = getMax();
    resetMinAndMax();                 // <- before the process, not after
    process(INVERT, 0.0);
    setMinAndMax(min2, max2);                                       ShortProcessor.java:592-596

The reset **before** the process is the line a reader skims: it makes the inversion be about
the image's actual pixel extremes rather than about whatever window Brightness/Contrast had
left on screen, and the restore at the end leaves a stack showing every inverted slice through
a window computed for the uninverted one. So ij1 undoes its own restoration at the end of a
stack — and a single 16-bit image is left with the wrong window and nothing fixes it. That is
a behaviour this row has and not an omission here.

`FloatProcessor.invert` does the opposite: it reads the window as it stands (`:450-451`) and
writes it back nowhere, so on 32-bit the window **is** the arithmetic. The `invert16` group
drives both against a window of 100..40000 and the two answer differently for that reason.

## 9. A preference that had no reader for four tickets now has one

`Prefs.fullRange16bitInversions` is declared at `Prefs.java:195`, **never loaded and never
saved**, and has exactly one reader in 1.54p: `ShortProcessor.java:583`. With it set a 16-bit
inversion is taken about a power of two and the range is rescanned afterwards; clear, it is
taken about the image's own extremes and the old window is restored.

`Edit ▸ Options ▸ Conversions...` has written the value since #223, and `options.py`'s
`NOT_TRANSCRIBED` carried a `full` entry naming that method as one PyFiji did not have. That
entry is **gone** rather than reworded, and `tests/test_options.py` is what made removing it
compulsory: it asserts the exact set of non-row entries, so a sentence that stopped being true
could not have stayed in the table unnoticed. A named shortfall being retired by name is the
evidence that naming it was worth doing.

The `if` arm's `range` comes from `ImagePlus.getDefault16bitRange()`, which is
`prefs.DEFAULT_16BIT_RANGE` — the same session value `ImagePlus.reset_display_range` already
reads. `image_processor.invert` reads both, and the `invert16` group drives four combinations
of them against two 16-bit specimens and two 32-bit controls, which is the only way either
branch is reachable at all.

## 10. What the port reaches, and the six things it names instead

Transcribed whole: all six `run` arms, `setup`, the `noRoi` flag, the `slice` counter, the
`canceled` flag, the dialog, `getSD`; `filter(int)`'s `BLUR_MORE` and `FIND_EDGES` on all four
processors, including `ByteProcessor.filterEdge`'s border ring and `ColorProcessor.blurMore`'s
packed-word arithmetic; `invert` on all four, including `ShortProcessor`'s two arms;
`noise`'s roi on all four, including `ColorProcessor.filterRGB`'s three-plane split.

| where | what is named rather than written |
| --- | --- |
| `filters_survey.py`'s docstring | `gd.wasCanceled()` is false under macro options and the flag is written only by the Cancel button's listener, so `Filters.java:77-80` is measured **nowhere**. `tests/test_filters.py` drives it against PyFiji alone and says so. |
| `byte_processor._UNREAD_ARMS` | `MEDIAN_FILTER`, `MIN` and `MAX` — five arms before this ticket and three after it. None has a `Filters` row: the first is `Despeckle`'s and the other two are the **no-argument** `erode()`/`dilate()` pair #412 did not take. |
| `color_processor._UNREAD_RGB_ARMS` | ten of `filterRGB`'s twelve operations. Each is a `ByteProcessor` method applied three times, so none needs new arithmetic — what each needs is a menu row whose reference reaches it. |
| `color_processor.filter_` | ij1 has **no default arm**: its `else` is `blurMore()`, so `filter(CONVOLVE)` on an RGB image is a 3x3 mean. PyFiji answers the reachable half of that `else` and refuses the rest, which is the one place this transcription is deliberately narrower than ij1. |
| `filters.Filters._copy_mode` | `setSnapshotCopyMode` is threaded to `smooth` and `find_edges`, whose door has a `pixels2` parameter, and not to `sharpen`, whose door has none. It is unobservable on every path a `PlugInFilterRunner` call can take, because the runner snapshots immediately before `run` and this filter writes nothing first. |
| `color_processor.filter_rgb` | `setBackgroundValue` and `setInterpolationMethod` are set on all three planes at `:715-721` and no reachable arm reads them; they are for the four geometric operations on the unread list. |

## 11. Two defects this ticket found in code that was already green

Neither had a caller, so neither was ever wrong on a row — and both would have been the
moment `Edit ▸ Invert` was built.

**`INVERT` fell through to `MAXIMUM` on 16- and 32-bit.**
`short_processor.process` and `float_processor.process` both guard on
`op not in image_processor.TABLE_OPS`, and
[#412](https://github.com/aseeber/PyFiji/issues/412) put `INVERT` in that set for the *8-bit*
table's sake — `Binary.outline` inverts the pixels either side of `BinaryProcessor.process`.
So a 16-bit or 32-bit invert passed the door and reached the `else` of each `elif` chain,
which is `MAXIMUM`. Both docstrings said *"INVERT … has no caller in PyFiji"*, which was true
and was load-bearing without saying so.

**`color_processor.apply_table` raised on Windows.** `image_processor.process_table` returns
`int32` there, and `0xFF000000 | (r << 16) | …` does not fit one — `OverflowError: Python int
too large to convert to C long`. The function's only caller widens the table first
(`color_processor.process:257`) and carries a comment saying why, so the bug was live only for
a second caller, and `image_processor.invert` was about to be it. It now goes through
`process` as well.

## 12. Which arm of ij1's own fork these cells are on

Every row of `filters-reference.tsv` was measured with `Macro.setOptions` in force and the
thread renamed `Run$_filters`, which is `Macro.getOptions`' gate (`Macro.java:86-95`). Two
consequences, and both are in the table rather than in this sentence:

* `IJ.setupDialog` takes `IJ.java:1262`'s `macroOptions!=null` arm and returns the flags
  unchanged, so all 21 `setup` rows carry **93** including the seventeen-slice ones. The ten
  arms of `setupDialog` itself belong to `tools/macro_fork_arms.js` and are not re-measured
  here.
* `GenericDialog.showDialog` takes `:1509-1512` and disposes without showing, so the six `sd`
  rows and every `noise` row read their number out of the options string by the field's label.

`docs/wayfinder/the-macro-fork.md` is the account of that fork, and
`tools/command_effects.js` recorded all 424 of its rows on the same arm.
