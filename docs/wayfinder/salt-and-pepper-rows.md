# `ij.plugin.filter.SaltAndPepper`, one row, and the method that decides which algorithm it runs

[#432](https://github.com/aseeber/PyFiji/issues/432) — forty-four lines of ij1, four methods
and one number, and **the first row in this port whose answer is a draw from a generator no
click can seed.**

| row | tier | arg | measured arm | answer |
| --- | --- | --- | --- | --- |
| `Salt and Pepper` | specimen-dependent | `(none)` | `add(ip, 0.05)`, `SaltAndPepper.java:17` | **runs** |

The module is [`src/pyfiji/ij1/salt_and_pepper.py`](../../src/pyfiji/ij1/salt_and_pepper.py)
and the tests are
[`tests/test_salt_and_pepper.py`](../../tests/test_salt_and_pepper.py). The reference is
`salt-and-pepper-reference.tsv` — **185 rows** measured under `jjs` with no Fiji running, by
`tools/salt_and_pepper_reference.js`, and diffed by
`tools/salt_and_pepper_survey.py --compare`: 1110 cells, all agreeing.

**No Fiji was launched and no lock taken.** `tools/fiji_locks.py --census` puts the oracle in
the *neither* bucket, which is where `docs/agents/measuring.md` §3 says a question about
`ij/process` and `ij/plugin/filter` belongs. `docs/wayfinder/fiji-locks.md` §3 records what
that classification cost here, which for the first time in seven consecutive entries is
nothing at all.

## 1. The generator was already here; the seed never was

`java_random.Random` has been in this tree since
[#93](https://github.com/aseeber/PyFiji/issues/93), because `File ▸ New ▸ Image...`'s `Noise`
fill needed it: the 48-bit LCG, `next(bits)`, `nextInt()`, `nextDouble`'s two draws and
`nextGaussian`'s polar method, with a whole module (`strict_math`) behind the last of them.

What this row needs that none of those did is **`nextInt(int)`** — the bounded overload — and
it is the first method of `java.util.Random` with a branch in it:

    int r = next(31);
    int m = bound - 1;
    if ((bound & m) == 0)                 // a power of two
        r = (int)((bound * (long)r) >> 31);
    else
        for (int u = r; u - (r = u % bound) + m < 0; u = next(31))
            ;

`SaltAndPepper.rand(min,max)` is `min + r.nextInt(max-min)` (`:21`) and `add` hands it a
selection's **width** and **height**. So the bound is a dimension, and which of the two arms
runs is decided by whether the user's rectangle happens to be a power of two wide.

Both arms return a number in range from one draw, so a transcription with only the modulo is
correct in every sense a type checker or a histogram could see. It is not the same *sequence*:
the power-of-two arm takes the draw's **high** bits and the modulo takes its **low** ones.
`tests/test_salt_and_pepper.py` runs that as an experiment rather than stating it —
**107 of 1,110 cells move** when the power-of-two arm is deleted — and none of them is an
`rng` cell, because both arms consume exactly one draw.

## 2. The retry loop is an overflow test, and 161 rows of ordinary widths cannot see it

`u - (r = u % bound) + m < 0` is evaluated as a signed 32-bit `int` and goes negative exactly
when `u` fell in the incomplete final block of `[0, 2**31)`. That block is `2**31 % bound`
values wide. **Python has no overflow**, so written without the narrowing cast the condition is
never true, the loop never runs, and the rejected draw — which still advanced the generator —
is never taken.

The rate is what makes this the most likely place for a transcription to be silently wrong:

| bound | retry region (`2**31 % bound`) | one draw in |
| --- | --: | --: |
| 16, 256, 1024, 65536, 2**30 | 0 | never (the power-of-two arm) |
| 24 | 8 | 268 million |
| 1000 | 648 | 3.3 million |
| 65535 | 32768 | 65,536 |
| 1610612736 (`3 * 2**29`) | 536870912 | 4 |
| 1073741825 (`2**30 + 1`) | 1073741823 | 2 |
| 2147483647 (`Integer.MAX_VALUE`) | 1 | 2.1 billion |

Deleting the retry loop moves **22 of 1,110 cells**, and every one of them is on `2**30+1`,
`3*2**29` or `65535`. Take those three bounds out of the table and the mutant is green on
**174 rows**, including every `add`, every `roi` and every `row`. That is the general shape and
it is the one this reference exists to make visible: *a reference built only from inputs the
menu can produce grades only the arms the menu can produce*, and a rejection at one draw in
65,536 is not one of them until the draws are counted in the hundreds of thousands.

**So the `bulk` group counts them.** 300,000 draws at four bounds, recording only the
generator's end state: 65535 finishes **one step** further along than 65536, 1000 and 24,
which all finish in the same place. 65535 is a legal image width, so the loop is not a
contrivance — it is rare, and rare is not the same as unreachable.

> **300,000 and not 200,000, and the first run of the group is why.** 65535's expected number
> of rejections in 200,000 draws is 3.05, and at seed 1234 the first one lands at draw
> **226,535** — so the group ran once with all four bounds ending at the same state and read
> exactly like a subject with no loop in it. **A rate is not a schedule.** Where a group's
> finding is that something rare happened, the length has to be chosen against the seed it
> will actually be driven at and not against the average.

## 3. The row cannot be seeded, and the instrument seeds it anyway

`docs/wayfinder/cell-reproducibility.tsv:269` recorded this row's `img.px` as **moved** across
two runs of a real Fiji, and `docs/wayfinder/sampled-cells.tsv:13` says why no seed can fix it:

> assert the call and the 0.05 fraction, not `img.px`. This one cannot be seeded even through
> the macro arm — `SaltAndPepper.r` is a field initialiser — so the discharge is the whole
> answer.

That is true and it stays true. `ImageProcessor.setRandomSeed` arms `ImageProcessor.rnd`
(`:117`), a **static** belonging to `noise`; this class constructs its own `Random` at `:10`
in a field initialiser, and no macro, no dialog and no preference reaches it. `Add Noise` one
row above **is** seedable through the macro interpreter and this row is not, and the two sit in
the same submenu.

But it is a fact about **what a user can reach**, not about what an instrument can.
`docs/agents/measuring.md` §1's *"Reflection reaches ij1's package-private statics"* applies to
a package-private **instance field** in the same way, and `Field.set` changes the seed without
touching a line of the method under measurement. So every `add` and `row` row of the reference
is graded pixel for pixel rather than statistically — and PyFiji's own tests reach the same
field with a plain assignment.

**That asymmetry is the whole of it: what costs ij1 a `setAccessible(true)` costs this module
an `=`, and neither is something a click can do.** The reference's `unseeded` group is what
keeps the two claims apart — two `add` calls through the shipped field initialiser, with
`differ` as the committed cell and never the digests, which is the same finding
`cell-reproducibility.tsv` took from a running Fiji, taken again with no Fiji anywhere.

## 4. `rng` is a column because the picture cannot carry the answer

`java.util.Random.seed` is a `private final AtomicLong`, and its 48 bits after a row say
exactly how many times the generator stepped. Three things in this class are invisible in the
pixels and visible there:

* **A coordinate can come up twice.** Nothing excludes a pixel already written, so `big8`'s
  thirty turns make sixty writes and the committed cell says **56** pixels differ. The image
  cannot tell four collisions from four fewer draws.
* **A rejected draw consumed one.** §2.
* **A row that writes nothing still might have drawn.** It does not here, and that is itself
  the measurement — see §5.

The two columns fail **independently**, which the experiments run rather than assert:

| mutant | cells moved | `out_md5` | `rng` |
| --- | --: | --- | --- |
| no retry loop | 22 | no | **yes** |
| modulo arm only | 107 | **yes** | no |
| y drawn before x | 119 | **yes** | no |
| `roi.width` as the index stride | 9 | **yes** | no |
| `n` turns instead of `n/2` | 215 | **yes** | **yes** |

The cleanest demonstration is in the table itself and needs no mutant: `odd8` (7×10),
`small8` (5×8), `thin8` (1×64) and `wide8` (64×1) each take **one** turn — four draws — so all
four end at the same 48-bit state while no two of them have the same pixels. The state is a
function of the draw *count*; the image is a function of the draws' *order* and their
*bounds*.

## 5. Fewer than forty pixels and the row does nothing

`n = (int)(percent*roi.width*roi.height)` and `for (i=0; i<n/2; i++)` are two truncations in
three lines. `n` must reach **2** before `n/2` reaches 1, so at the row's own fraction of 0.05
a selection must reach **40 pixels** before a single pixel is written.

| specimen | pixels | `n` | turns | writes | `changed` |
| --- | --: | --: | --: | --: | --: |
| `tiny8` 3×5 | 15 | 0 | 0 | 0 | **0** |
| `under8` 8×4 | 32 | 1 | 0 | 0 | **0** |
| `small8` 5×8 | 40 | 2 | 1 | 2 | 2 |
| `odd8` 7×10 | 70 | 3 | 1 | 2 | 2 |
| `pow8` 16×16 | 256 | 12 | 6 | 12 | 12 |
| `plain8` 24×16 | 384 | 19 | 9 | 18 | 17 |
| `big8` 40×30 | 1200 | 60 | 30 | 60 | 56 |

Two things a reader would not predict from the four statements:

* **An odd `n` loses a pixel.** `plain8`'s 19 is nine turns and eighteen writes. The count is
  never `n`; it is `2*(n/2)`.
* **The two rows that write nothing leave the generator untouched.** `under8` and `tiny8` come
  back byte-identical *and* their `rng` cell is a fresh `Random(1234)` with no draw taken —
  which is the difference between a click that did nothing and a click that drew and collided.

## 6. Three small facts with an ij1 line each

**`setup` returns 67, and it is `DOES_8G+DOES_8C+SUPPORTS_MASKING`.** `Filters`' six rows are
93 and `Process ▸ Shadows`' nine are 95. What 67 says is that this row takes **one** pixel
type where they take five and four — an 8-bit `ByteProcessor`, with or without a colour model.

**The type test is on the array, not on the processor.** `:27` is `(byte[])ip.getPixels()` and
nothing else checks anything, so a 16-bit, 32-bit or RGB image reaches this method as a
`ClassCastException` rather than a refusal, and an **8-bit colour** image passes because its
`ByteProcessor` holds a `byte[]` like any other. That is what `DOES_8C` is doing in the flags:
the declaration is what keeps the other three types away from a cast that has no opinion about
colour models. `PlugInFilterRunner`'s type check is the refusal a user meets; the reference's
`type` group is what the cast does when nothing checks first.

**`nextInt`'s own refusal is unreachable from `add`, by accident and in a different
statement.** `nextInt` throws when its bound is zero or less, and `rand`'s bound is a
selection's width. A selection wholly off the image becomes `0,0,0,0`
(`ImageProcessor.java:844-882`), which makes `n` zero at `:26` — so the loop at `:34` never
enters and the draw that would have thrown is never taken. The guard is three statements
earlier than the thing it guards and is not a guard at all. The reference reaches the refusal
through `rand`'s **public** door, which is the only door there is.

**And `SaltAndPepper` has no `arg` field.** `setup` ignores its first parameter entirely
(`:12-14`) and `run` takes only the processor, so this is the one class in the port whose
`run` cannot be told which row called it — `Shadows` and `Filters` both dispatch on a stored
`arg`, and this one has a single row to be. The reference drives two spellings of the argument
and gets identical rows, which is a cell rather than a reading of the source.

## 7. What moved in the ledgers, and the one pair of pins that came apart

* `destination_check.py 432` exits 0 — **1 of 1 discharged, 1 run or ruled.**
* Backlog **203 → 202**; backlog groups **55 → 54**, because
  `Process ▸ Noise @ specimen-dependent` held this row and nothing else.
* Tickets **75 → 74**, `TICKETS_BY_CLASS` **54 → 53**, `TICKETS_BY_SUBMENU` **unmoved at 21**.

That last line is the one worth reading twice, and it is the first time these two pins have
moved apart. The obvious reading — the submenu group emptied, so a submenu ticket retired — is
wrong. `ij.plugin.filter.SaltAndPepper` backs one row, so #142's *spanning* clause has no
opinion about it; what lifted it into a **class** ticket is ADR 0014:141, which makes a
purpose-built reference per class for any class holding a specimen-dependent row.
`command_survey.tickets` records that as `why="measures"`, and this is the first entry in the
`TICKETS` ledger retired through that clause alone.

**The backlog's groups and the ticket queue are two different partitions of the same rows**,
and a row lifted into a class ticket is still counted in its submenu's group. Every entry
above this one in `tests/test_menus.py` moves the two pins together and none of them says why
they are allowed to move apart; this is the landing where they do.

`tests/test_menus.py`'s rival scores make the same point from the other side.
[#427](https://github.com/aseeber/PyFiji/issues/427) named
`Process ▸ Noise @ specimen-dependent` as one of three keys *still holding rows of other
classes*; this row was the holder, and under the `(submenu, tier)` rival the key empties and
the rival loses exactly the one line the chosen rule loses. **A one-row class is the only shape
in which every rule agrees**, because there is nothing to disagree about: no span, no
coupling, one unit of work however it is keyed. The rival is blind to the reason the ticket
exists and gets the count right anyway, which is a failure mode a count cannot show.

`tools/port_barrier.py`'s `MODULES` moves **208 → 209** and its two refusal pins do not move
at all — the first landing in that ledger whose new module raises `NotTranscribed` **nowhere**.
Every door this class reaches was already open, and what the ticket added to the tree is one
*method* on a generator. A method that computes is not a method that refuses.
