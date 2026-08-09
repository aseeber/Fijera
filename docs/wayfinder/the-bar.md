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
[`affine-fit.md`](affine-fit.md) §3 established.

So **run the pipeline end to end from `hel1.tif` and byte-equality is available for 3 of 15,
not 13.** Run each stage against the reference's own inputs and it is available for 13 —
everything but `_mapping.json` and the QC image, both of which depend on stage 1's own fit.

**That is why the unit and the bar are one question.** The unit is what decides whether
exactness is available at all.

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

## 3. One rule makes the two unportable files comparable, and it needs no reader

`_spotf_finding.json` (938 bytes) and the `.h5` (67 440 bytes) embed absolute paths, so
neither has a portable digest and the `.h5` is not committed in any form. Reading the `.h5`'s
bytes directly shows the damage is small and structured:

| offset | field | content |
| --- | --- | --- |
| 2348 | `spot-json-file` | the absolute path to the finding JSON |
| 3036 | `spot-json-file-contents` | **the finding JSON's verbatim text**, carrying its five paths |

Everything else — `target-traces`, `source-traces`, `spots-fields`,
`background-average-n-frames` — is path-free. So **one** rule covers both files:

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
#128 rather than by reading, and it belongs to
[#138](https://github.com/aseeber/PyFiji/issues/138), which owns the end-to-end run and the
verdict that names the port. Nothing here decides it: the candidates are a per-stage verdict
file, a merge that re-canonicalises against each stage's own directory, or accepting that the
committed table is the smoke run's and the per-stage tables are transient.

**The first table with a port in it reads 23 rows, 0 pass** — 20 `missing` and 3 `fail`. The
three are the per-stage `files` rows, which are a *count* and so always have an answer:
`0 files (missing …)`. That is the deliverable #128 wanted, not a disappointment — every part
of the host contract exercised before any analysis exists, so the first genuinely red row is
about arithmetic and not about wiring. It is **not committed**: `smfret-verdict.tsv` still
carries #79's all-`pass` self-comparison, because a table saying nothing works is not the
evidence the suite is asserting.

## 6. What is measured, what is not, and what expires

**Not measured: whether `_mapping_qc_image.tif` survives a re-fit.** Its blue channel is the
warp, so it is downstream of the fit; whether `convertToGray8` quantises the difference away
is a real question with a yes/no answer, and `scipy` is not installed on this checkout, so
the warp cannot be recomputed here. Filed rather than guessed —
[#125](https://github.com/aseeber/PyFiji/issues/125).

**Not measured: whether the 199 itself can move.** 11 spots reading a different source pixel
is a change to sampled values; whether it can change how many maxima survive
`smFRETSpotFinder`'s thresholds is a question about the plugin's internals that this ticket
did not open. If it can, the structural tier of §4 is the thing that catches it, which is an
argument for §4 rather than against it.

**Not corroborated: the two canonical digests.** They were computed from the one run's bytes,
which is [ADR 0015](../adr/0015-evidence-for-another-implementation.md)'s thirty-first
caution exactly. Nothing independent has agreed with them, and the corroboration is a
re-take — two commands, per the README. If HDF5 embeds non-determinism nobody has seen with a
single file, the canonical digest fails on re-take, and **that failure is the measurement**.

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
