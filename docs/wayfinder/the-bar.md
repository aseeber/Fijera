# The unit is the stage, so the bar is bytes

Findings from [The bar the port has to clear against the reference: exact, or a stated
tolerance](https://github.com/aseeber/PyFiji/issues/120), on
[map #77](https://github.com/aseeber/PyFiji/issues/77).

The ticket asked five questions. The first two turned out to be **one** question, and the
measurement that showed it also inverted #84's recommendation for the third.

> **Each stage is run against the reference's own input files, and each of its 15 outputs is
> compared by digest.** No tolerance anywhere, except on the one file that has no bytes to
> compare — `_mapping.json`, the affine fit — where the bar is **188 of 199 spots on the
> same `(int)`**.
>
> The pipeline still runs end to end. It is a **smoke** run, not a comparison.

---

## 1. `portable` answers a different question from the one the bar asks

The ticket's premise was that 13 of 15 outputs have portable digests, so *"byte-equality is
available for these"*. The `portable` column says whether a digest travels between
**machines**. It says nothing about whether the **port** can reproduce those bytes, and the
two diverge sharply.

`run.tsv` records the stages chaining through files —
`stage2.params … mappingFile=<run>/hel1_mapping.json` and
`stage3.params spotJSONFile=<run>/hel1_spotf_finding.json` — so the dependency is not a
reading of the Java, it is in the reference:

| | files |
| --- | --- |
| computed **before** the fit | `_mapping_average_image.tif`, `_average_source.tif`, `_average_target.tif` |
| **is** the fit | `_mapping.json` |
| **downstream** of the fit | `_mapping_qc_image.tif`, all 6 stage-2 outputs, all 4 stage-3 outputs |

`_mapping_qc_image.tif` is downstream because its blue channel *is* the warp —
`convertToGray8(transformedSource)`, `smFRETChannelMapper:325-334`, which
[`affine-fit.md`](affine-fit.md) §3 established. **It stays in that row and is downstream of
the fit and of nothing else**: handed TurboReg's own affine the port reproduces its 264 116
bytes exactly (#131), so every step below the map — resample, mask, both conversions, the
palettes, the composite writer — is settled and cannot be what a red row is about. #125 is
what closed the last gap in that sentence; §2's subsection has the bar it produced.

So **run the pipeline end to end from `hel1.tif` and byte-equality is available for ~~3~~ 4 of
15, not 13.** Run each stage against the reference's own inputs and it is available for ~~13~~
**12** — everything but `_mapping.json`, the QC image, and `_fret_source_bg.tif`.

**The fourth is `_spotf_finding.json`**, measured at [#138](https://github.com/aseeber/PyFiji/issues/138)
and not guessable from this paragraph's own reasoning: it records the eight thresholds, the slice
bounds and five paths, and nothing the stage **found**, so its canonical digest cannot move with the
fit. §5's last subsection is why that is the most useful green row of an end-to-end run rather than
a rounding of this count.

The third of those is [#135](https://github.com/aseeber/PyFiji/issues/135)'s and it is a
different kind of unreachable from the other two, which is why it is a correction to this
sentence rather than a footnote to it. The first two depend on stage 1's own **fit**, so the
per-stage unit fixes them; `_fret_source_bg.tif` is downstream of the **warp**, and the warp
is a *substitution* — `scipy.ndimage` where TurboReg was — that agrees to 3.86149e-06 counts
and not to zero. On one plane that rounds away and #84 measured it doing so. On thirty planes
it does not: §5's subsection has the one voxel it costs.

**That is why the unit and the bar are one question.** The unit is what decides whether
exactness is available at all — and #135 adds that the *number of planes* is a second thing
that decides it, for any output a substituted computation touches more than once.

**12 survives #136, and the reason it does is a third thing.** `.traces` is downstream of the
same warp, thirty times over, and it is byte-exact — because what a substitution's residue has
to clear before it moves a byte is the **quantiser** at the end of the chain, not zero. The
`.tif` writes a warped integer straight out and one ULP decides it; the `.traces` writes an
`int16` of a blurred difference and needs half a count. Same substitution, two budgets, and
§5's subsection measures the second one at exactly one pixel of margin.

### What the stage unit cannot catch, stated rather than discovered later

Every stage is handed correct input, so an error that lives **only** in the seam between two
stages — a port that writes a mapping file stage 3 would misread, but writes it
self-consistently — passes every digest. The end-to-end smoke run is the only thing that
sees it, and it is not a byte comparison.

## 2. 0.079 px is not below the threshold of mattering, and #84's own units hid it

[#84](https://github.com/aseeber/PyFiji/issues/84) priced the candidate fits in **spot
displacement** and concluded that neither serious candidate *"can change a sampled pixel"*,
because `spotSigma` is 2.0 and `smFRETSpotFinder` samples at `(int)` coordinates.

The first half is right. The second is about the sampled **coordinate**, and the coordinate
is exactly what a sub-pixel map shift moves across an integer boundary.

Recovering each candidate's affine from the three landmark correspondences it reported — an
affine is exactly determined by three pairs, and the recovery reproduces
`affine-fit-python.tsv`'s committed `M0`/`M1` to every digit — and mapping the reference's
own 199 spots through it against TurboReg's:

| candidate | displacement (max) | spots on a different `(int)` |
| --- | --- | --- |
| `SimpleITK` `MeanSquares` | **0.079 px** | 11 of 199 |
| `cv2.findTransformECC` | 0.131 px | 11 of 199 |
| `scipy.least_squares` + pyramid | 0.344 px | **9 of 199** |
| `skimage.AffineTransform.estimate` | 4.352 px | 199 of 199 |

**5.5% of the spots read a different pixel of the source channel** under the best fit
anybody has. `_spotf_fg_smooth.tif` and `_spotf_bg_smooth.tif` are float32 planes derived
from the warped source, so those move too, in every pixel rather than 11 of them.

### The two rules rank the candidates in opposite orders

`SimpleITK` and `cv2` differ by **66%** in displacement and tie **exactly** on crossings;
the scipy-only fit is worst on displacement and best on crossings. At this scale
displacement has no predictive power over the thing that moves a byte.

That is [`CONTEXT.md`](../../CONTEXT.md)'s *"name which specimen would fail if the rule were
the other plausible one"* satisfied out of data that was already committed, and it is why
the bar on the fit is stated in **spots** and not in pixels:

> The port's map must put **at least 188 of the reference's 199 spots on the same `(int)`**
> as TurboReg's.

All three serious candidates clear it. `skimage.estimate` fails it at 0. The number is
measured rather than chosen, and #84's px figures stay in `affine-fit.md` as evidence
**about** the bar rather than as the bar.

**What this bar is bound to.** 199 spots of one microscope's channel map. A second specimen
would need it re-measured, where a px figure would have transferred unchanged. That is the
price of stating it in the unit a byte is in, and it is the right price here because there
is exactly one specimen and #84 already showed the px reading misleads on it.

### The QC image gets no bar of its own, and [#125](https://github.com/aseeber/PyFiji/issues/125) is the measurement that says why

The residue #120 left was `_mapping_qc_image.tif`: the one output nobody had priced against a
re-fit, and the ticket's guess was that it would need its own tolerance — *"the natural
candidate being a differing-pixel count, in the same spirit as #120's 188-of-199"*. Measured
per candidate, it does not, and the reason is that the count has no discriminating power.

**Bytes stays its bar, and its redness is `_mapping.json`'s redness passed through one
integer.** Handed TurboReg's own affine the port reproduces the file exactly (#131), so the
fit is the only free variable; and the 8-bit cast scales by `256/(max-min+1)` off the warped
plane's own extreme, so whether that extreme survives the re-fit decides everything. It is a
step rather than a slope — the two candidates that miss it by one count have 16-bit planes
differing by a factor of nearly three and land nine pixels apart at 98.8%, while the one that
hits it differs on exactly the 4 661 pixels its 16-bit plane already did. `affine-fit.md` §3
has the table and the arithmetic.

So a tolerance in that unit would be a number that cannot tell a good re-fit from a bad one,
which is §2's own objection to displacement arriving on a third rule. What #125 adds instead
is a **name for the two kinds of red**: `display_max` agrees and the difference is the warp's,
or it does not and the difference is a rescale. Both are red and only one is about the
science. Making the comparator *say* which is [#138](https://github.com/aseeber/PyFiji/issues/138)'s
`--per-stage` vocabulary rather than a second tolerance here.

**#138 did, and the name is `display-rescale`** — the second of the two kinds above, since
`display_max` does *not* survive the port's re-fit. It is a committed prediction on
`1 / bytes / _mapping_qc_image.tif` in both tables. What this subsection got wrong is only the
inference §5 drew from its title: **no bar of its own** is not **no license**, and the row needed
the second without ever needing the first.

## 3. One rule reaches both unportable files, and it makes only one of them comparable

> **Corrected by [#137](https://github.com/aseeber/PyFiji/issues/137).** This section
> originally read *"One rule makes the two unportable files comparable, and it needs no
> reader."* The rule does reach both files and does need no reader. On the `.h5` it does not
> make the digest a **bar**, for a reason that is a property of the format and was measurable
> the whole time — see [the subsection below](#the-rule-is-length-changing-and-an-h5-records-its-own-lengths).

`_spotf_finding.json` (938 bytes) and the `.h5` (67 440 bytes) embed absolute paths, so
neither has a portable digest and the `.h5` is not committed in any form. Reading the `.h5`'s
bytes directly shows the damage is small and structured:

| offset | field | content |
| --- | --- | --- |
| 2348 | `spot-json-file` | the absolute path to the finding JSON |
| 3036 | `spot-json-file-contents` | **the finding JSON's verbatim text**, carrying its five paths |

Everything else — `spots`, `spots-fields`, `background-average-n-frames`, `target-traces`,
`source-traces` — is path-free. (**Five**, not four. This paragraph read *"everything else"*
and then listed four; the fifth is `spots`, the 199x4 double matrix at `smFRETAnalyzer.java:206`,
and #137's port docstring is the first place in the repository it is named. Reading a file's
bytes for the fields that carry paths finds every field that carries a path and is not a census.)
So **one** rule covers both files:

> Replace the run directory with `<run>`, in its plain, forward-slash and JSON-escaped
> spellings. Touch nothing else. Digest.

`output-manifest.tsv` gains a `canonical_sha256` column and **every** row carries one.
On a path-free file the rule is the identity, so the two columns agree on exactly the 13
portable rows — the invariant a test asserts in both directions, because a tool that copied
the raw digest into both columns would pass the equality half alone and hand the port two
rows it could never fail.

```
_spotf_finding.json    938b -> 383b    0c6b909d11cdfe84…
.h5                  67440b -> 66784b  0b530e46aa500c19…
```

Two properties worth naming. The canonical form is a **digest input and not a file** — the
token is shorter than the path, so an `.h5`'s internal offsets stop describing its contents,
and nothing opens it. And it needs **no HDF5 reader and no JSON parser**, so `tools/` takes
no `h5py` dependency for a file only the *port* reads.

### The rule is length-changing, and an `.h5` records its own lengths

That first property was written down as a fact about *reading* the canonical form. It is also a
fact about **comparing** it, and [#137](https://github.com/aseeber/PyFiji/issues/137) is where
that came due.

`<run>` is five characters and the path it replaces is not. The substitution therefore corrects
the *text* of every path and leaves behind the object sizes, offsets and end-of-file address the
original lengths produced — because HDF5 is a self-describing container and records all three.
So two runs of the same plugin over the same data, in directories of different lengths,
canonicalise to **different** digests.

Measured on three specimens written by `jhdf5-19.04.1.jar` itself
(`tools/hdf5_writer_reference.js`, table in
[`hdf5-writer.tsv`](hdf5-writer.tsv)'s `canonical` group):

| specimen | run directory | chars | canonical bytes | digest |
| --- | --- | --- | --- | --- |
| `pathlen_a` | `C:/aaa/bbb` | 10 | 14 377 | `4c11a29530e02450…` |
| `pathlen_c` | `C:/aaa/ccc` | 10 | 14 377 | `4c11a29530e02450…` — **same** |
| `pathlen_b` | `C:/aaa/bbbb` | 11 | 14 374 | `8b9d966338f41d0a…` — **different** |

Two same-length directories agree, so the rule is not simply broken; one character longer and it
is. **#79's run directory is redacted**, so its length is not on record and the manifest's
`0b530e46aa500c19…` is a target nothing can aim at — including a byte-perfect writer.

**And the writer is not byte-perfect either, which is the second reason and the smaller one.**
An HDF5 file's container is the writing library's. Measured on the minimal specimen — one
`int32` dataset, same name, nothing else:

| writer | bytes | first difference | differing runs |
| --- | --- | --- | --- |
| `jhdf5-19.04.1` (twice, to check) | 2 552 | — | 0 |
| `h5py` 3.16 / HDF5 2.0.0 | 2 052 | offset 40 | 62 |
| `h5py`, with JHDF5's `__DATA_TYPES__` replicated by hand | 2 548 | offset 40 | 46 |

500 of those bytes are `__DATA_TYPES__`, a group holding a committed `Enum_Boolean` and a
committed variable-length string type that JHDF5 writes into every file it opens and
`saveToHDF5File` never asks for. Replicating it closes most of the gap, which is the honest
reading: the bytes are **close and closable with more work**, and the work would be fidelity to
JHDF5 rather than to smFRETanalyzer. Every other row of this reference is fidelity to ij1 or to
the plugin's own arithmetic.

**So this row's bar is its datasets, and they need no new artifact.** Five of the seven are
path-free and four of those are already committed in another form — `spots` is
`hel1_spotf_spots.csv`'s own 199x4, `spots-fields` is that file's header in Java's list spelling,
`background-average-n-frames` is `run.tsv`'s `30`, and the two trace matrices are the `.traces`'
own numbers through `(float)` instead of `(short) Math.round`. The two that are not path-free are
the finding JSON's name and its verbatim text, and the second is *already* judged by the finding
JSON's own row. `tools/smfret_reference.py`'s `_NOT_COMPARABLE` is where the comparator says this
in the cell a digest used to occupy, and the port's own suite is where the seven datasets are
asserted — which is also where the acceptance criterion asked for them.

**What this cost and what it bought.** The rule stays exactly as it was for
`_spotf_finding.json`, where it is sound, and `tools/` still takes no `h5py` dependency: the one
reader in the repository is `tools/hdf5_writer_survey.py`, which reads a *specimen* to produce a
table rather than reading an output to judge it. What was lost is a row that was never winnable.
What was bought is knowing which.

### The committed copy stopped being sorted, and that is a real change

`hel1_spotf_finding.redacted.json` was re-dumped `sort_keys=True`, on the sound reasoning
that the raw file's key order is Jackson's and carries no meaning. Still true about the
*meaning*. It stopped being the right artifact when the bar became bytes: the order is a
byte the port has to reproduce whether or not it means anything, and the sorted copy was the
only record of this file and did not preserve it.

`hel1_spotf_finding.canonical.json` replaces it — same content, the plugin's own key order,
and its **own `sha256` is its manifest row's `canonical_sha256`**, so the artifact and the
column that describes it are joined rather than asserted separately.

The cost to the port: it must emit sixteen keys in an order Java's `HashMap` chose. Writing
down an arbitrary order is what this repository does to ij1 constantly, so this is in
character rather than a new kind of demand — but it is the one file where a parsed
comparison would have been kinder, and the implementing ticket may say so.

## 4. Two tiers per stage, because the likely failure is the unreadable one

Under §1 the counts the ticket asked about — 199 spots, 30 frames, 398 traces — are *inside*
the bytes. A structural check can never add a failure a digest misses. It earns its place on
the **failure** path.

The case that decides it is stage 3. A port producing 198 molecules fails the `.traces`
digest *and* the canonical `.h5` digest, and neither says the word `198`: two opaque byte
mismatches on a 23 KB and a 65 KB file. So:

1. **Structural**, first — the traces header's 30 / 199 / 398, the spots CSV's row count,
   and the per-stage file list.
2. **Bytes** — `canonical_sha256` per output.

The property that makes tier 1 more than a restatement: **199 is recorded twice, in two
files neither of which knows the other** — `_spotf_spots.csv` and the `.traces` header, which
[#79](https://github.com/aseeber/PyFiji/issues/79) found agreed independently. So the
structural tier can check the port's outputs **against each other**, which is a check that
still works on data the reference has never seen.

The hazard, kept in view: a tier that cannot fail independently of the one below it is a
tier nothing tests, and writing the same three counts a second time is how a reference and a
bug come to agree.

## 5. Where the verdict lives, which the ticket did not ask

[ADR 0020](../adr/0020-python-plugin-contract.md) §1 of the #98 addendum is categorical:
*"nothing in the repository can import the port: no test may reference it, and every caller
that wants it skips and says why."* So `tests/test_smfret_port.py` cannot exist.

A comparison over a **run directory** imports nothing — it reads files — which is not a dodge
but the same fact as §1: the bar is over outputs, not over code. But it needs a port run
directory *and* `hel1.tif`, which is untracked and local-only, so **this bar can never be
green by default on a checkout**.

The answer is the repository's own AFK-round idiom, the one `menutree` and
`tools/qt_origins.py` already use: the tool measures where the data is, and a **committed
verdict table** is what the suite carries. `tools/smfret_reference.py` gains a `--compare`
arm producing one row per (stage, output, tier) with its verdict; the table is committed;
`tests/` asserts it says everything passed.

The reason to carry an artifact at all: map #77's destination is *"outputs compared against
the Java plugin's"*. That is a claim, and without a committed verdict the map ends with
nothing in this repository showing it was ever true.

The hazard is the **thirty-first caution for the third time in this ticket** — a committed
"all passed" table asserted by a test can only confirm the table says what it says. The
corroboration is re-running the tool, and unlike the reference re-take that costs a Fiji
launch, this one is pure Python over a directory.

### It is built, and the self-comparison is green

[#126](https://github.com/aseeber/PyFiji/issues/126) landed all of the above:

```
python tools/smfret_reference.py --compare <a directory> --label "what it is"
```

writes `docs/wayfinder/smfret-verdict.tsv` — **23 rows**, one per (stage, tier, subject) —
plus `smfret-verdict-env.tsv`, which dates the table and pins the manifest digest it was
judged against. `tests/test_smfret_verdict.py` asserts every row says `pass`.

**Pointed at #79's own run directory, all 23 pass.** That is the arm's own unit test and it
was available before any port existed, which is what separates *the comparison is wrong* from
*the port is wrong* on a first red run. Its one honest limit is the `fit` row, which reads
`199 of 199`: a map compared with itself puts every spot on its own pixel, so the third tier
is the one thing the self-comparison cannot exercise. What exercises it instead is committed
too — the four candidate fits of `affine-fit-python.tsv`, re-scored from their own reported
landmarks, reproducing §2's 199 / 9 / 11 / 11 exactly, with `cv2`'s **188** run through
`--compare` as the specimen that pins the bar's comparator at its boundary.

The tool takes **no third-party import**: recovering an affine from three correspondences is
Cramer's rule on a 3×3, so the bar a port is judged by is checkable with a Python nobody had
to provision. Reproducing `affine-fit-python.tsv`'s `M0`/`M1` from the reference's own file is
what says that recovery is the same arithmetic `numpy` did.

### And it has been pointed at a port, which the run half now makes a two-command round

[#128](https://github.com/aseeber/PyFiji/issues/128) built the other half —
`tools/smfret_port_run.py`, the one file this repository gains for the port. It names **menu
labels** and never a class, which is what ADR 0020's #98 addendum §1 permits, and it is what
gives the committed table a committed way to be regenerated:

```
python tools/smfret_port_run.py  --plugins <imagej dir>/plugins --input hel1.tif \
                                 --out <a directory> [--stage 1|2|3]
python tools/smfret_reference.py --compare <that directory> --label "the port"
```

**`--stage`'s presence is the mode, and that is a constraint rather than a convenience.**
With it, the reference's own input for that one stage is put in the directory first — this
section's unit. Without it, all three run against each other's output, which is a smoke run.
The two cannot be combined, because **a planted input is some earlier stage's output**:
`hel1_mapping.json` is stage 1's product and stage 2's input, `hel1_spotf_finding.json` is
stage 2's and stage 3's. Measured before the port computed anything — a directory holding the
reference's mapping file scores stage 1's structural row `pass` and its `fit` row **199 of
199**, three green rows out of a run that produced none. `--compare` reads a directory and
cannot be told which files its caller put there, which is the same property that lets it judge
a port it may not import, so the discipline lives at the writing end. One stage per directory.

**And the constraint has a cost nobody had priced: there is no way to get one green table.**
`--compare` judges one directory and writes one committed file, so three per-stage directories
produce three tables that overwrite each other, never a single 23-row `pass`. The two path-
bearing outputs are what make merging them hard rather than tedious — `_spotf_finding.json`
and the `.h5` record the directory they were written into, so copying a stage's outputs
somewhere else to be judged together breaks the canonicalisation that makes their digests
comparable at all. So #127's *"Done is `smfret-verdict.tsv` saying `pass` on all 23 rows"* is
today only reachable through the **end-to-end** run — the mode this section calls a smoke run
and expects to be red on every stage-2 and stage-3 byte row. That is a real gap between the
unit the bar is stated in and the artifact the bar is recorded in, it was surfaced by building
#128 rather than by reading. It is decided by
[#139](https://github.com/aseeber/PyFiji/issues/139), below.

### The verdict is two artifacts, and the round grows a `--per-stage` mode

[#139](https://github.com/aseeber/PyFiji/issues/139) settled it in four parts. The tension was
never between a good answer and a bad one: it was between the **unit** §1 fixed — the stage, so
13 of 15 outputs are byte-reachable rather than 3 — and the **artifact** #126 fixed, one
committed table. Neither ticket could see it, because until #128 there was no run half to see
it with.

**1. Two artifacts, not one.** `smfret-verdict.tsv` stays the per-stage bar: 23 rows,
~~all `pass`, `compared` naming the port, so #127's definition of done survives verbatim and
`tests/test_smfret_verdict.py` is unchanged~~ — **and that half of the sentence is what
[#137](https://github.com/aseeber/PyFiji/issues/137) broke.** Two of the 23 rows cannot say
`pass` for reasons neither the port nor a better writer can move, so the criterion is restated
in *The done criterion is agreement with a prediction* at the end of this section and the test
gains a column. The rest holds: 23 rows, one table, `compared` naming the port.
Beside it, `smfret-smoke.tsv` records the
**end-to-end** run with its expected reds. The reason for the second file is that the first one
makes a claim no single run ever made: a 23-row green table assembled from three per-stage runs
says the port reproduces the reference while the pipeline was never run whole, which is exactly
the seam failure #138 §1 exists to catch. One artifact cannot be both the bar and the witness.

**2. The smoke table's reds are a prediction, so they are asserted in both directions.** Each
row carries an `expected` verdict and the test asserts `verdict == expected`. A predicted-green
row going red fails, and a predicted-**red** row going **green** fails too — the second is the
half that earns its keep, because an unexpectedly-green byte row means the affine turned out
reproducible after all, which is a real find about #84 that a one-directional assertion
swallows. Same ratchet shape as the silent-row count and ADR 0015's `Reference: NONE`, so it
costs no new idiom.

**3. `--per-stage` is a flag on both halves, and the mode is never inferred.**

```
python tools/smfret_port_run.py  --plugins <imagej dir>/plugins --input hel1.tif \
                                 --out <root> --per-stage
python tools/smfret_reference.py --compare <root> --per-stage --label "the port"
```

The driver writes `<root>/stage1`, `stage2`, `stage3`, planting each stage's own reference
input in its own directory; the comparator reads all three and canonicalises **each row against
the subdirectory that row was written into**. So nothing is ever copied, which is what would
have broken the two path-bearing outputs — the merge is of *verdicts*, not of files. The round
stays two commands. And the flag's **presence** is the mode, the same idiom `--stage` already
set: a layout-sniffing `--compare` that noticed a `stage1/` subdirectory would be reading the
mode off the directory contents, which is the one thing this section established `--compare`
must never do.

**4. One table, one *round* — enforced, not noted.** Three subdirectories can be produced hours
apart from different port code, and the merged table would read green for a port that never
existed in one piece. So `--per-stage` writes a **stamp** into the root — round id and the port
directory's digest — and `--compare --per-stage` **refuses** a root whose three stages disagree
about it. Recording the vintage in the env file instead was declined on the evidence of
[#124](https://github.com/aseeber/PyFiji/issues/124): the stale-reference habit was caught 2 of
9 by luck, so a mismatch visible only to someone who opens a file is not a defence. Running all
three stages in one process would have made three vintages unrepresentable rather than
detected — the stronger move, and the one #128 took for the illegal `--stage` combination — but
it costs the ability to re-run a single stage against the same root, which is the per-stage
mode's whole convenience during a build.

**The first table with a port in it reads 23 rows, 0 pass** — 20 `missing` and 3 `fail`. The
three are the per-stage `files` rows, which are a *count* and so always have an answer:
`0 files (missing …)`. That is the deliverable #128 wanted, not a disappointment — every part
of the host contract exercised before any analysis exists, so the first genuinely red row is
about arithmetic and not about wiring. It is **not committed**: `smfret-verdict.tsv` still
carries #79's all-`pass` self-comparison, because a table saying nothing works is not the
evidence the suite is asserting.

### The first three green rows are §1's first line, and they are green under both modes

[#129](https://github.com/aseeber/PyFiji/issues/129) built stage 1's averaged planes. Run
2026-08-09 against `hel1.tif`:

```
23 rows, 3 pass, 20 not
  1 structural files   fail: 3 files (missing _mapping.json _mapping_qc_image.tif)
```

The three are `_mapping_average_image.tif`, `_mapping_average_target.tif` and
`_mapping_average_source.tif` — §1's *computed before the fit* row, and therefore the **3 of
15** that survive a full run from the specimen. Every other output waits on
[#130](https://github.com/aseeber/PyFiji/issues/130)'s fit.

**They are byte-identical under `--stage 1` and end to end, and that follows from §1 rather
than from luck.** Stage 1 reads only the specimen, so per-stage mode has nothing to plant —
`NEEDS[1]` is empty — and the two modes hand that row the same inputs by construction. So
stage 1 is the one stage where the unit this section spent four subsections choosing makes no
difference at all: every row of it means the same thing in `smfret-verdict.tsv` and
`smfret-smoke.tsv` alike, and these three are the first of them. That is why #129 was the
ticket to take first — it is the only place a green row could not be an artefact of which
mode produced it.

**Nothing was transcribed to get it, and the prediction being right is the finding.** The
projection is PyFiji's `ZProjector` at `AVG_METHOD`, the split is `setRoi` +
`ImagePlus.crop()`, and the writing is `FileSaver`. [`affine-fit.md`](affine-fit.md) §7 had
already measured all three against ij1 on this specimen — `838085c3…` for the projection —
and concluded that *"stage 1's preprocessing is not a port question at all"*. It was checked
there on planes and here on **files**, which is a second thing: a correct projection written
by a wrong writer passes §7 and fails this. Both hold.

The `structural / files` row is the one that reads differently from every other red row, and
deliberately: `3 files (missing _mapping.json _mapping_qc_image.tif)` names the two rather
than reporting a bare count, so a stage part-way through its ticket chain says which part.
This table is **not committed** either, for the same reason as #128's.

### The fit lands on 188 exactly, and §2's one unmeasured claim is now measured

[#130](https://github.com/aseeber/PyFiji/issues/130) built the affine.
`cv2.findTransformECC(MOTION_AFFINE)` on the two averaged planes, run 2026-08-09 against
`hel1.tif`, under `--stage 1` and end to end alike:

```
23 rows, 5 pass, 18 not
  1 structural files   fail: 4 files (missing _mapping_qc_image.tif)
  1 fit        _mapping.json   pass: 188 of 199
```

**This section stated the bar before anything had cleared it.** §2 measured 188 by recovering
each candidate's affine from the landmarks it *reported* into `affine-fit-python.tsv` — the
port had not been written, so no fit had run against the specimen end to end in Python. The
port now runs one, and it reproduces the survey's `cv2` row **to every printed digit**: same
recovered landmarks, same mean square, same 11 crossings. So the bar is confirmed by the
thing it was set for, rather than by a second measurement of the same table.

**Clearing it by nothing is the shape of the answer, not a near miss.** The bar was measured
*from* this candidate and the port takes this candidate, so 188 is arithmetic — it could not
have come out anywhere else. What that costs is margin: there is none. An OpenCV whose ECC
converges a little differently, or a second specimen, puts stage 1 under the bar; and §2's own
closing paragraph already says a second microscope's channel map needs the number re-measured.
If that day comes, the finding is about how tight 188 is on one specimen and it goes back to
[map #77](https://github.com/aseeber/PyFiji/issues/77), not into a loosened comparator.

**The port's answer is now a fifth candidate in `affine-fit-python.tsv`, scored beside the
four libraries.** It is put there by `--port-mapping`, which reads a stage 1 run directory's
`_mapping.json` and never imports the port — ADR 0020's #98 addendum §1 forbids the second and
says nothing about the first, which is the same door `--compare` goes through. Two consequences
worth stating plainly. `tests/test_smfret_verdict.py` now applies the bar to the port's own fit
on a checkout with nothing installed and no port present, because the row is committed. And
`tools/affine_fit_survey.py` is no longer re-runnable by somebody holding only the specimen and
the probe dumps — it needs a port run too, and says so and writes nothing when it has none.
That is the price of the row existing, taken deliberately over a fifth row nobody could
regenerate.

`_mapping.json` is also the one output judged on **two tiers at once**, which §4's structural-
before-bytes split did not anticipate having a third case for. Its dimensions and `target
points` are derivable from the image, so they are compared exactly and pass structurally; its
`source points` are the fit and have no bytes to compare, so they are §2's spots. Half a file
in each tier, and the half that can be exact is.

### Stage 1 is complete at 5 of 5, and the QC image answers #125 the other way round

[#131](https://github.com/aseeber/PyFiji/issues/131) built `_mapping_qc_image.tif`, the fifth
and last of stage 1's outputs. Same run, same specimen, `--stage 1` and end to end alike, and
all five stage 1 files byte-identical between the two directories:

```
23 rows, 6 pass, 17 not
  1 structural files                 pass: 5 files
  1 bytes      _mapping_qc_image.tif fail: 694e7a91… against 8754795d…
  1 fit        _mapping.json         pass: 188 of 199
```

**The red row was predicted and it is the fit's, not the image's.** Handed *TurboReg's own*
affine — read back out of the reference's `_mapping.json`, which is the step the plugin itself
takes — the port reproduces the reference's file **byte for byte**: 264 116 bytes,
`8754795d…`. So the resample, the spline's boundary condition, the mask, `convertToShort`,
`convertToGray8`, the two channel palettes and the composite writer are all settled, and the
only free variable left in that file is the affine.

**§6's caution below asked whether `convertToGray8` quantises a re-fit's difference away. It
does the opposite, and the mechanism is one pixel.** The 8-bit cast scales by the warped
plane's display range, which nothing in the plugin sets and `findMinAndMax` therefore decides
— and that range's top is **52** counts under TurboReg's map and **51** under `cv2`'s. One
count on one extreme pixel rescales every other pixel, so a 16-bit plane differing on 6% of
its area becomes an 8-bit channel differing on 98.8% of it, at a mean of 2.1 counts.

> **That is `cv2`'s sentence and not the cast's**, which #125 measured afterwards by running
> the same chain under each candidate: a fit that keeps the extreme at 52 differs on exactly
> the pixels its 16-bit plane does, and the cast turns out to be a 4.83x *gain* that cannot
> lose a difference at all. §2's subsection has the bar that follows from it.

That is worth stating in the units of §4's two tiers: **the QC image is more sensitive to the
fit than the fit's own consumer is.** 11 of 199 spots cross an `(int)` under this map, which
is the bar; 129 529 of 131 072 pixels move in the file whose job is to be looked at. A `bytes`
tier that treated the two as the same kind of red would be reading a display convention as an
analysis divergence. Recorded here, and the row stays red rather than being excused.

### Stage 2's first three, and the first row judged by canonicalising rather than by bytes

[#132](https://github.com/aseeber/PyFiji/issues/132) is the first ticket to use the per-stage
unit for what §1 built it for: it is handed the **reference's own** `hel1_mapping.json` and
never computes a fit, so nothing upstream of it is a flat optimum and every byte is reachable.
Three rows turn green in one run — the two smoothed planes and the parameter record:

```
23 rows, 5 pass, 18 not
  2 structural files                 fail: 3 files (missing _spotf_qc_image.tif
                                            _spotf_masks.tif _spotf_spots.csv)
  2 bytes      _spotf_finding.json   pass: 0c6b909d…
  2 bytes      _spotf_fg_smooth.tif  pass: 83af3689…
  2 bytes      _spotf_bg_smooth.tif  pass: a5d2086a…
```

**`_spotf_fg_smooth.tif` is fourteen ij1 operations deep and that is the point of the unit.**
Between `hel1.tif` and its 131 291 bytes sit the projection, the split, the spline warp,
`convertToShort(false)`, an 8-bit `add create`, `MaximumFinder.getMaxima` finding 804 maxima,
two `fillRect`s, 804 `fillOval`s, `threshold(190)`, `multiply(1/255)`, two inpainting loops of
30 and 33 Gaussian blurs apiece, a `subtract create` and two more blurs. One disagreement
anywhere in that changes the digest. Under the end-to-end mode the same two files come back
`b3770133…` and `d0d45b5f…` — red, for §5's #131 reason and not for one of stage 2's, since a
fit that moves 11 spots across an `(int)` gives a different neighbourhood mask.

Two things the run measured that a reading had got wrong:

* **`spotFilterSNR:471` takes its background processor from `fgSmooth`.** So the foreground is
  blurred twice at sigma 2 and the background is never blurred, despite both titles and the
  comment above them. It is in the reference's bytes: the version a careful reader writes
  produces two different files. The same two planes feed the SNR every spot is judged by, so
  the typo is in the science and not only in the pictures — which is #133's to price.
* **`threshold(190)` is a real edge, not the slack number it looks.** Two rectangles of 100
  each suggest a sum of 0, 100 or 200 and any level in 100..199 doing the same job. The warp
  breaks that: it resamples a step edge with a cubic spline, so the sum comes back as a full
  ramp overshooting to **217**, and every level gives a different mask — 189 keeps three more
  pixels than 190 and 191 five fewer.

**And the finding JSON is the first row where §3's rule does work.** The other twelve green
rows so far have been plain `sha256`; this one carries five absolute paths, has no portable
digest, and passes only because `_canonicalise` replaces the run directory in both. It is also
the corroboration §6 asked for below — see there.

### Stage 2 reaches 5 of 6, and the structural tier fires before the bytes tier does

> **Six of six now** — [#134](https://github.com/aseeber/PyFiji/issues/134) writes the
> QC image and the subsection below this one has it.

[#133](https://github.com/aseeber/PyFiji/issues/133) adds the 199 spots and the two files that
carry them. Three more rows turn green — one of them §4's *structural* tier, and it is the
first time that tier has answered for a file at all:

```
23 rows, 8 pass, 15 not
  2 structural files                 fail: 5 files (missing _spotf_qc_image.tif)
  2 structural _spotf_spots.csv      pass: x,y,snr,prominence x199
  2 bytes      _spotf_spots.csv      pass: e10ce7a2…
  2 bytes      _spotf_masks.tif      pass: e2300aaf…
```

**804 maxima in and 199 out, through four filters none of which removes a row.** Each clears a
keep flag in column 0 of a `double[n][…]`; the counts ij1 logs are 774, 474, 254 and 199. That
shape is what let #132 exist: `:584` builds the background mask from the **unfiltered** list,
so both smoothed planes are computable with none of the four filters written. It is a property
of the plugin, not a convenience of the port.

**The CSV came out byte-exact on the first probe run and the masks stack was two bytes short.**
Both slices of `_spotf_masks.tif` matched — all 524 288 bytes of them — and the whole
difference was `ImageDescription`: ij1 wrote `max=255.0` where the port wrote `max=1.0`, over a
mask whose pixels are 0 and 1. The cause is [`image-math.md`](image-math.md) §5's asymmetry
reaching a file for the first time: `ShortProcessor.threshold` ends in `findMinAndMax` and its
`process` does not, so `multiply(1/255)` rewrites every pixel and leaves the range describing
pixels that no longer exist; `Concatenator` takes the result's range from `images[0]`, which is
that mask, and `FileSaver` copies it into the header. **A mechanism documented at #95 as a
curiosity turns out to be two bytes of an output**, which is the bar working as intended — the
port had discarded the range on its write-back and nothing but a digest would have said so.

**Run end to end the CSV is `76239bf9…` at 4122 bytes and 198 rows**, and the masks stack is
`6655d038…`. Both red, for §5's #131 reason and not for stage 2's — but the row count is a
new fact and it closes a §6 caution; see there.

**And this is the row #133 was blocked on [#122](https://github.com/aseeber/PyFiji/issues/122)
for.** The CSV's format is `ResultsTable`'s: `x` and `y` bare on 199 of 199 rows because `d2s`
sends an integral value through `d2s(n, 0)`, `snr` and `prominence` at exactly three decimals
with the zeros kept because the first fractional value pinned each column. The port calls
`save_as` and formats nothing itself, so the two ways to lose the file — `f"{v:.3f}"` writing
`35.000` at row 1, and *"integral prints bare"* writing `2` for `2.000` thirty rows later — are
not reachable from the port's own code at all.

### Stage 2 is complete, and the last file was blocked on a class no census could find

[#134](https://github.com/aseeber/PyFiji/issues/134) writes `_spotf_qc_image.tif` — the sum
image under 199 green boxes — and **every stage-2 row is green**:

```
23 rows, 10 pass, 13 not
  2 structural files                 pass: 6 files
  2 structural _spotf_spots.csv      pass: x,y,snr,prominence x199
  2 bytes      _spotf_qc_image.tif   pass: d4d1b447…
  ...and the four #132 and #133 turned
```

It cost [#123](https://github.com/aseeber/PyFiji/issues/123) first, and that is the whole
interest of the ticket. `ij.io.RoiEncoder` appears in **none** of #78's 159 call sites,
because the plugin never names it — `FileSaver` calls it on the plugin's behalf at
`:117-118`. A census of a program's own calls cannot see what its host does *for* it, and
here the invisible thing decided 199 blobs and blocked a whole stage.
[`roi-encoder.md`](roi-encoder.md) is the findings doc.

**One number in the evidence was wrong and the digest is what said so.**
[`plugin-mechanisms.md`](plugin-mechanisms.md) §3 decoded all 199 blobs at #96 and tabulated
six header fields; five were right and `roundedRectArcSize` read **0** where it is **8**.
`getSpotOverlay` calls the `double` five-argument `Roi` constructor with `(int)(2*size)` as
the corner diameter — read off the class file's constant pool, because the jar ships no
sources — and that constructor also sets `subPixel`, which is where the `options: 128` the
same table *did* record comes from. Building the plain `Roi(x,y,w,h)` §3 describes gives a
blob differing in **nine of 128 bytes** that decodes to the right rectangle at the right
place in the right colour. §4's structural tier would have said nothing; only the bytes tier
could.

The general form, and it is the sharper half: **the cell that was wrong is the one that read
zero**, which is also what a decoder reading the wrong offset returns. A zero in a decoded
table deserves more suspicion than any other value, because it is the value a bug produces.

**The QC image came out byte-exact on the first run** — 157 599 bytes, `d4d1b447…` — which
makes one digest a statement about `RoiEncoder`, `FileSaver.getOverlay`, `getSpotOverlay`,
the four filters' surviving 199 and every one of the fourteen ij1 operations under the sum
image.

### Stage 3's background planes, and the first output a bytes bar cannot reach

[#135](https://github.com/aseeber/PyFiji/issues/135) writes the two largest outputs in the
reference — 3.9 MB and 7.9 MB of 30-frame background estimate — and they split:

```
23 rows, 7 pass, 16 not
  3 structural files                 fail: 2 files (missing .h5 .traces)
  3 bytes      _fret_target_bg.tif   pass: 47e3f506…
  3 bytes      _fret_source_bg.tif   fail: 615b973f…
```

`_fret_target_bg.tif` is **byte-exact on the first run**, and that one digest answers for
`Filters3D.MEAN` over the whole movie, thirty channel crops, and sixty warm-started inpainting
loops of up to 200 Gaussian blurs each. **`_fret_source_bg.tif` differs in exactly one 16-bit
voxel of 3 932 160** — frame 7 at `(232, 110)`, where the reference is one count higher — and
the rest of its 7 868 530 bytes are the reference's.

**That one voxel is the substituted spline's last ULP, and it was predicted before it was
found.** `affine-fit-python.tsv`'s `warp` group prices the port's `map_coordinates` against
TurboReg's own output at `float32_max_abs_diff` = **3.86149e-06** counts, rms 6.30772e-07, and
`convertToShort_mismatched_px` = **0** — on the one averaged plane #84 had. Stage 3 warps thirty
planes. Compute, from the specimen and the committed affine alone, every pixel the inpaint holds
exactly whose warped `float32` sits within that 3.86149e-06 of `convertToShort(false)`'s `.5`,
and there are **twelve**: five one float32 step from the boundary and seven two steps. One of
the twelve came out on the other side of it in Java. The rms, which describes the typical pixel
rather than the worst, predicts **zero** — so one flip in thirty planes is where the answer
should sit, and #84's single plane coming out exact was the same fact seen once.

**The claim is checkable because a flip stays one voxel wide.** `maskInpaint` resets every
`mask == 1` pixel to its input after each blur, so a doubly-held pixel's estimate *is* the
warped integer and a one-count change is one byte-pair of output; measured, a `+1` at one site
moves exactly 1 of 3 932 160 voxels. That is what lets the port's own suite assert *"raise this
one voxel by one count and the digest is the reference's"* rather than a `!=` that would pass
just as well if half the plane had moved.

> **No tolerance, and no bar of its own — but the row's redness now has a name.** Bytes stays
> the bar. What #135 adds is the same move [#125](https://github.com/aseeber/PyFiji/issues/125)
> made for the QC image: a **name for the two kinds of red.** A differing voxel is either one of
> the twelve the boundary analysis predicts — in which case it is the reference's float noise
> and nothing about the port — or it is not, in which case something in thirty warps or sixty
> inpaints has moved. The discriminator is computable from committed inputs and cannot be
> satisfied by a wrong algorithm, which a differing-voxel *count* could.

~~Deciding whether `--compare` should say that is [#138](https://github.com/aseeber/PyFiji/issues/138)'s,
beside the `--per-stage` vocabulary; #125 left the same question in the same place, and it is
now the same question twice rather than two.~~ **It says it: `reference-noise`, the committed
prediction on this row in `smfret-verdict.tsv`.** Not in `smfret-smoke.tsv` — end to end this row
is downstream of the port's own fit, so its prediction there is `fit-divergence` and the one-voxel
residue is not what the digest is failing on. Which is the point: a license belongs to a row **in a
round**. The question parked alongside it by
[#125](https://github.com/aseeber/PyFiji/issues/125) got its own answer rather than a shared one —
`display-rescale` — so the two were one question and two answers, which is what §5 could only find
out by naming both.

**And it is a prediction about #136 and #137.** `measureTimeTraces` samples the warped planes at
199 spot coordinates over 30 frames in two channels — 11 940 more reads of the same noise, each
rounded to an `int16` by `Math.round` — so the `.traces` and the `.h5` should be expected to
carry the same kind of residue, and their tickets should measure it rather than be surprised by
it.

### Stage 3's traces, where the prediction came true and the quantiser absorbed it by one pixel

[#136](https://github.com/aseeber/PyFiji/issues/136) writes `<stem>.traces` and the stage moves
from 7 rows to 11:

```
23 rows, 11 pass, 12 not
  3 structural files                        fail: 3 files (missing .h5)
  3 structural .traces                      pass: 30/199/23880b
  3 structural .traces body                 pass: 23880b
  3 structural _spotf_spots.csv vs .traces  pass: 199 == 199
  3 bytes      .traces                      pass: 6e7f0688…
```

**All 23 886 bytes, on the first run, off a background plane that is one count wrong.** The
prediction above was right about the mechanism and wrong about the outcome, and the reason is
worth more than either: `blurGaussian(2.0)` on a **float32** plane builds a kernel of radius
`ceil(2*sqrt(-2*ln(0.0002))) + 1 = 10`, so offsets 0..9 carry weight and offset 10 carries none;
the blur is separable; and the nearest of the 199 spots sits at a Chebyshev distance of
**exactly 10** from `(232, 110)`. Measured, the flipped count moves all 398 traces by `0.0` —
not by a small number, by zero.

So the row is green **and** the margin is one pixel wide. Those are different facts and only
measuring separates them: a digest that matched would not distinguish *this residue cannot reach
a trace* from *this residue happened to round away*, and the two behave differently on the next
specimen. The port's own suite asserts the distance and the kernel radius side by side rather
than resting on the digest.

**The eighty-ninth caution generalises it**: a quantiser is part of the fidelity budget, and a
byte-exact output can sit on a value that is not. The 8-bit accuracy would have given radius 9
and the same voxel would have been two pixels clear; a wider sigma, or one spot placed a pixel
differently, and this row is red for a reason nothing in `analyzer.py` did wrong.

**Two Java behaviours had to be measured for this row, and neither had a reference.**
`docs/wayfinder/traces-quantiser.tsv` (86 rows, `tools/traces_quantiser_reference.js` under
`jjs`) prices both:

| behaviour | the reading a port would take | what ij1 and `java.lang.Math` do |
| --- | --- | --- |
| `Math.round(double)` on a tie | Python's `round`, half-to-even | **half-up** toward +∞ — six of the thirteen measured ties disagree |
| `Math.round(0.49999999999999994)` | `floor(a + 0.5)` gives 1 | **0** — Java 7 replaced that implementation |
| `(short)` after it | a clamp to 32767 | a **narrowing** conversion: low 16 bits, wrapping, so `32767.5` is `-32768` |
| `getValue` off the image | `getPixel`'s `0` | **`Double.NaN`**, from one arm declared on `ImageProcessor` and overridden by none of the four processors |

The last row is a hazard whose blast radius here is **zero**, and that too is a measurement
rather than a hope: signal and background are the same size, so off-image both reads are NaN,
`NaN - NaN` is NaN, and `Math.round(NaN)` is `0` — the same byte a 0-returning port writes. The
plugin uses *both* accessors, in two classes, on coordinates out of the same spots file, so a
port that gave them one bounds rule is wrong in one of the two places and gets away with it on
this specimen only.

**`_spotf_spots.csv vs .traces` is the first row that judges the port against itself.** 199 is
recorded in a stage 2 file and again in a stage 3 header, in two files neither of which knows the
other, so the row needs no reference at all — it needs the pipeline to have carried the count.
It read `missing` from #126 until now.

### Stage 3's `.h5`, where the row was written and the bar had to be taken away

[#137](https://github.com/aseeber/PyFiji/issues/137) writes `<stem>.h5` and the stage moves from
11 rows to 12:

```
23 rows, 12 pass, 11 not
  3 bytes      .h5     fail: 9a1491084410b0ea… — not comparable: canonicalising is
                             length-changing and an .h5 records its own offsets, so this
                             digest is only comparable between runs whose directory paths
                             are the same length — hdf5-writer.tsv's `canonical` group,
                             the-bar.md §3
```

`structural / files` reads **4 of 4** — it prints nothing here because only the red rows are
listed, and that row went green. `bytes / .h5`
cannot go green, and §3's subsection above is the measurement that says so — the digest is
length-sensitive, #79's directory length is redacted, and the container is JHDF5's rather than the
data's. The row keeps its `fail` and gains a sentence, which is the same choice the
*"a path survived canonicalising"* arm already made in that function: a red row that says which
kind of red it is costs one cell and saves the next reader the measurement.

**So stage 3 is complete in outputs and one row short of green**, and the shortfall is a property
of the format rather than of the port. The seven datasets are asserted in the port's own suite
against four artifacts that were already committed; the `.h5` is the only one of the fifteen with
no copy in the repository, and it turns out to need none.

The two files are **67 336 bytes and 67 440** — 104 apart on 66 KB, which is worth stating so the
gap is not read as larger than it is, and worth not over-reading either: the comparison is not
clean, because the embedded finding JSON is 953 bytes in this run and 938 in #79's and the
`spot-json-file` string differs in length with it. Two writers, two path lengths, one set of
numbers. Only the datasets are comparable, which is the point.

**The unmeasured thing #136 left, measured.** #136 predicted this file would inherit the
one-pixel margin, since the `.h5` carries the same traces through `(float)`. It does inherit the
values and **not** the margin: `float32` has no half-count to hide a residue in, so the two files
have different error budgets over one set of numbers. On this specimen the flipped voxel
contributes exactly `0.0` and both budgets are satisfied by the same zero — but the general claim
is `CONTEXT.md`'s ninetieth caution rather than a property of `float32` being generous.

### The done criterion is agreement with a prediction, and `expected` was already taken

#137's row is the second red the port cannot own, and two is enough to break the sentence #127
stated done in: *"`smfret-verdict.tsv` saying `pass` on all 23 rows"*. Twenty-one of the 23 can
say it. The other two cannot, for measured reasons in two different places, so the criterion is
restated as **agreement between what the comparison found and what this document predicted**:

> Done is `docs/wayfinder/smfret-verdict.tsv` with 23 rows and `compared` naming the port, every
> row's `verdict` agreeing with its committed `predicted`, and ~~**exactly two**~~ **exactly
> three** rows predicting other than `pass`.

**~~Two~~ Three, and why a single word for all of them would have been too weak.** They are not
the same kind of red, and that is the whole reason this needed settling rather than a column:

| row | `predicted` | what licenses it | the discriminator |
| --- | --- | --- | --- |
| `1 / bytes / _mapping_qc_image.tif` | `display-rescale` | #125, #131 | whether `display_max` **survives the re-fit**: 52 under TurboReg's map, 51 under the port's, and the 8-bit cast scales off that extreme |
| `3 / bytes / .h5` | `not-comparable` | #137 | the row's own identity — the rule is length-changing and the format records its lengths, so **nothing** finer exists to check |
| `3 / bytes / _fret_source_bg.tif` | `reference-noise` | #135 | **which** voxels differ: one of the twelve sites the boundary analysis computes from committed inputs |

A bare `fail` would have been the whole story for the `.h5` and thrown the other two away —
#135's own subsection says so in as many words, *"a `!=` that would pass just as well if half
the plane had moved"*. So the prediction records **the name of the discriminator that licenses
the red**, and `actual` keeps holding what the run produced: a digest on two of the three rows, and
on the `.h5` the sentence that replaces one, since there is no digest a writer could aim at. The
*evidence* behind a name — the site, the count, the display maximum — lives where it was measured
and is cited from the prediction in code, which is the thirty-first caution being obeyed rather
than worked around. Three words, and the bar for a fourth is the one each of these paid: a
measurement and a citation, not a judgement that a row looks close enough.

> **The third row is #138's own finding, and the both-ways assertion is what found it.** This
> subsection was written with two, from a reading of §2's *"the QC image gets no bar of its own"*
> that took **no tolerance** to mean **no license**. The first per-stage round the predictions were
> pointed at reported `! 1 bytes _mapping_qc_image.tif says fail, predicted pass` — the direction
> that reads as a bug in the port until you look, and #125 had already coined the name in the very
> subsection the misreading came from: *"`display_max` agrees and the difference is the warp's, or
> it does not and the difference is a rescale."* Stage 1 is where this bites because `NEEDS[1]` is
> empty: per-stage mode has no fit to plant, so stage 1 computes its own in **either** mode and the
> row is red in both tables. A criterion asserted one way would have shipped with the row
> unexplained and the count wrong.

**Which retires the question this document has parked three times.** #125 left it, #135 left it
*"the same question twice rather than two"*, and #137 made it four. The answer is that there is
**no taxonomy of reds** to enumerate in advance: three of the four instances produce a row needing
a license — only #136's residue came out green — and all three need *different* licenses, checked
by different things. A `kind` column with four fixed values would have been an enumeration written
before the measurements it claims to sort, and on the two rows it mattered for it would have been
weaker than what #125 and #135 already compute. What replaces it is one name per measurement, in
code, with its citation beside it.

**`predicted`, not `expected`, because this table's `expected` column is already the reference's
own value** — the digest or the count the row is judged against, with `actual` holding what the
run produced. #139's §2 wording, *"each row carries an `expected` verdict"*, was written for
`smfret-smoke.tsv` and would collide here; `predicted` is #139's own prose word for the same
thing (*"the smoke table's reds are a prediction"*), so both tables can use it and neither word
does two jobs. `CONTEXT.md`'s ninety-first caution is the general form.

**Asserted in both directions, and it costs the committed self-comparison.** A predicted-`pass`
row going red fails, and a predicted-red row going **green** fails too — the half that earns its
keep, because a green `.h5` row would mean somebody's run had a path the same length as #79's and
the digest is not the evidence it looks like. The predictions are unconditional, which has a
consequence worth stating before it is discovered: **the reference's self-comparison stops being
a committable table.** Pointed at #79's own directory both of these rows pass, so a table
carrying predictions about a port cannot also be the arm's own unit test. That test is where it
always was — pointing `--compare` at the reference directory, which a checkout does not have —
and this document is where its result is recorded.

~~Where the predictions live is settled by what is already there: `_NOT_COMPARABLE` in
`tools/smfret_reference.py` holds the `.h5` sentence today, keyed by suffix, so the prediction
table is that dictionary grown a second entry and a `predicted` value.~~ **Building it split that
dictionary in two, for a reason worth keeping.** `_NOT_COMPARABLE` is a sentence that replaces a
**digest**, and it is true in *both* rounds — the `.h5`'s digest is unreachable whatever read what.
A prediction is about a row **in a round**, and the same file is predicted red end to end for a
second reason as well. So the `.h5` needs both entries, and the other two licensed rows need only a
prediction, because their digests are perfectly reachable and simply differ. One dictionary would
have had to be two things. Moving a prediction is a code change under review either way, which is
the ratchet shape the silent-row count and `Reference: NONE` already use.

### It has been pointed at the port, and both tables are committed

[#138](https://github.com/aseeber/PyFiji/issues/138) built the `--per-stage` mode on both halves,
the `predicted` column on both tables, and ran the round. 2026-08-10, against `hel1.tif`:

```
python tools/smfret_port_run.py  --plugins <imagej dir>/plugins --input hel1.tif \
                                 --out <root> --per-stage
python tools/smfret_reference.py --compare <root> --per-stage --label "the port, per stage"
23 rows, 20 pass, 3 not
  1 bytes      _mapping_qc_image.tif  fail (predicted display-rescale): 694e7a91…
  3 bytes      .h5                    fail (predicted not-comparable): fc345088…
  3 bytes      _fret_source_bg.tif    fail (predicted reference-noise): 615b973f…
23 of 23 rows agree with their prediction
```

**The two digests reproduce the tickets that measured them exactly** — `694e7a91…` is #131's and
`615b973f…` is #135's, from a different round in a different directory. The `.h5`'s does not and
cannot, which is §3's finding rather than a discrepancy. Twenty rows are byte-exact against the
Java plugin's own outputs, the `fit` row reads **188 of 199**, and `compared` names the port. That
is map #77's destination, as an artifact.

The end-to-end round is committed beside it as `smfret-smoke.tsv` — 23 rows, 11 `pass`, 12 licensed
reds, 23 of 23 agreeing. Ten of the twelve are `fit-divergence`, one cause with one measurement
behind it, and the two the bar also licenses arrive with the same names. **Its three green rows are
the ones worth having it for**: `.traces body` and `_spotf_spots.csv vs .traces` stay green on
**198** molecules — #133's finding, a fit inside §2's tolerance costing one spot at
`smFRETSpotFinder`'s thresholds — because they judge the port against itself and need no reference
at all; and `bytes / _spotf_finding.json` is **byte-exact**, so the eight thresholds and five paths
crossed the stage-1-to-stage-2 seam unaltered while everything downstream of them moved. That is
§1's seam failure tested rather than argued.

**And that fourth green byte row is a correction to §1.** *"Byte-equality is available for 3 of 15
outputs from `hel1.tif`"* counted stage 1's averaged planes, computed before the fit. The finding
JSON is the fourth, and the reason is that it records what the stage was **asked** to do and
nothing it found — which is also why #132 could corroborate that digest from a different run
directory at all (§6). So 4 of the 14 digested outputs, not 3.

[`port-divergences.md`](port-divergences.md) is where the round's three substitutions, its costs,
and what it leaves unmeasured are written down.

## 6. What is measured, what is not, and what expires

~~**Not measured: whether `_mapping_qc_image.tif` survives a re-fit.**~~ **Measured, twice.**
#131 found that it does not survive the port's own, and named the display range rather than
the warp as the amplifier. [#125](https://github.com/aseeber/PyFiji/issues/125) then ran the
same chain under every candidate and found the answer is **per fit**: one of the three serious
candidates keeps the display maximum and its QC image differs on exactly the pixels its 16-bit
plane does, while the cast itself is a gain that can lose nothing. §2's own subsection carries
the bar that follows, and the `qc` group of `affine-fit-python.tsv` carries the rows.

**What the pair of them is worth as a pattern**: #131 measured one candidate and wrote the
finding as a property of the conversion, which is the shape a sample of one always has. The
second candidate was what said which half of the sentence was about `convertToGray8` and which
was about `cv2`.

~~**Not measured: whether the 199 itself can move.**~~ **It moves, and it moved at
[#133](https://github.com/aseeber/PyFiji/issues/133).** Handed the reference's own map the
port writes 199 rows; run end to end on its own `cv2` fit it writes **198**, in a 4122-byte
file. So a fit within §2's tolerance does change how many maxima survive
`smFRETSpotFinder`'s four thresholds, and by one spot on this specimen.

That is the §4 structural tier catching exactly what it was built for, and it is worth being
precise about which claim survives: the bar is still a bytes bar, and a 198-row file was
always going to be red. What §4 adds is that the row **says `x,y,snr,prominence x198`
expected 199** rather than reporting an unreadable digest mismatch — a reader learns that one
molecule went missing rather than that a hash differs. The paragraph above guessed this would
be an argument for §4; it is, and now with a number.

~~**Not corroborated: the two canonical digests.**~~ **One of the two is corroborated at
[#132](https://github.com/aseeber/PyFiji/issues/132).** They were computed from the one run's
bytes, which is [ADR 0015](../adr/0015-evidence-for-another-implementation.md)'s thirty-first
caution exactly. `_spotf_finding.json`'s has now been reached a second way: a different
implementation, on a different day, writing into a **different run directory**, canonicalises
to `0c6b909d…`. That is the strongest form the corroboration could take, because the two runs
do not share the string being replaced — the rule is what agrees, not the path.

**The `.h5`'s is uncorroborated and will stay that way, and #137 is where that stopped being a
deadline.** This paragraph expected #137 to corroborate it or to find non-determinism, with
*"that failure is the measurement"*. The failure arrived and it is neither: JHDF5 **is**
deterministic — the same one-`int32` file twice is byte-identical — and the digest is still
unreachable, because the canonicalisation is length-changing on a self-describing format and #79's
directory length is redacted. So there is nothing to corroborate the digest *against*: a re-take
in a different directory would produce a different canonical digest from the same data, which is
the property §3's subsection measures rather than a fault in either run.

What replaces it is better evidence than a corroborated digest would have been. Five of the seven
datasets are path-free and four of those already have a second committed record — the spots CSV,
its header, `run.tsv`'s frame count, and the `.traces`' own numbers — so the file is judged
against artifacts that were taken independently of it. The digest stays in the manifest as the
record of what #79 wrote, which is what a manifest is for.

~~**Not measured: whether a bytes bar is reachable at all where a computation was
substituted.**~~ **It is not, and [#135](https://github.com/aseeber/PyFiji/issues/135) is where
that stopped being a question.** §1 said byte-equality was available for 13 of 15 per stage;
the true count is 12, because `_fret_source_bg.tif` is thirty warps deep and the warp is
`scipy.ndimage` standing in for TurboReg. §5's subsection has the voxel and the arithmetic.

The general form is worth more than the file: **a substitution's error budget is per sample, and
a digest is over all of them.** #84 priced the warp at 3.86149e-06 counts against a rounding
boundary and measured zero mismatched pixels — on 131 072 samples. At 3 932 160 the same budget
buys twelve candidates and spends one. So *"exact on the reference's own input"* is a claim about
a **sample size** as much as about an implementation, and a port that reaches a digest once has
not shown it reaches that digest thirty times. Nothing here was wrong; the number of planes was
the variable nobody had varied.

**And the sentence needs one more clause, which [#136](https://github.com/aseeber/PyFiji/issues/136)
supplied.** A substitution's residue does not have to clear zero. It has to clear whatever the
**quantiser** at the end of the chain rounds away — one ULP for a `.tif` that writes a warped
integer, half a count for a `.traces` that writes an `int16` of a blurred difference. So the same
warp, over the same thirty planes, is unreachable in one output and byte-exact in another, and
the difference is not in the arithmetic. Measure the margin rather than the digest: #136's is
**one pixel** of blur kernel, which is green today and is not a property of the port.

~~**Not measured: whether a bytes bar is the right bar for every format.**~~ **It is not, and
[#137](https://github.com/aseeber/PyFiji/issues/137) is the file that shows why.** §1 chose bytes
as the unit and that choice has been right fourteen times. On the fifteenth the unit is wrong for
a reason that has nothing to do with the science in the file: HDF5 is a **container**, so its
bytes are a joint product of the data and the library that wrote it, and no amount of care in the
port makes h5py into JHDF5. The general form: *a bytes bar prices the writer as well as the
computation, and that is free only where the port owns the writer.* It did for the `.tif` (#89
transcribed `TiffEncoder`) and for the `.traces` (six bytes of header and `struct`), and it does
not here. The tell is asking whether the format has a **specification the port implements** or a
**library the port calls** — and the second one cannot be transcribed, only substituted.

**What expired to get here.** The `.h5` is committed nowhere, so its canonical digest was
derivable only from #79's throwaway run directory, which survived in a session scratchpad and
was on a cleanup list. Recomputing it after that directory goes needs a Fiji launch. Its
being available at all was luck, and the general form is worth keeping: a derived artifact
that exists only in a scratch directory has a deadline nobody wrote down.

## 7. What this does not decide

**Which fit the port takes.** #84 recommended `cv2` on its own ordering and this ticket does
not overturn it — all three serious candidates clear 188 of 199, so the bar does not
discriminate between them either. It only says that the px figures should not be read as a
ranking.

**Whether the port is built, or when.** This is the bar it clears, not a commitment to
running it.

**What a failure means.** A red row says the port and the reference disagree. Whether the
answer is to fix the port, to record a divergence, or to re-take the reference depends on
what moved — the same qualification ADR 0015 makes about a Pillow upgrade.
