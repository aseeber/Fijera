---
status: accepted
date: 2026-07-30
deciders: aseeber
supersedes:
superseded-by:
---

# 16. A second JPEG binding, because the one divergence turned out to be a flag

## Context

[#53](https://github.com/aseeber/PyFiji/issues/53) measured whether Python can reproduce the
JDK's own JPEG, GIF and PNG decoders bit for bit and found that it can — on all sixteen
`File ▸ Open Samples` rows and on 140 of 160 synthetic specimens. It also found **one
divergence**, and named it precisely enough to be actionable:

> A **4:4:0** chroma-subsampled JPEG — vertical subsampling only — decoded through Pillow
> differs from what Fiji shows by **45 to 94 in a channel, on 24% to 99% of its pixels**.

It is not a rounding tolerance, and three measurements say so
([`jdk-image-decoders.md`](../wayfinder/jdk-image-decoders.md) §5.2): the per-channel
ordering is consistently B > R > G, which is the Cb/Cr coefficient matrix showing through;
both row parities move equally, so it is not a phase error in row selection; and the
magnitude tracks vertical chroma gradient rather than quality factor. It is two different
vertical **upsampling filters**. libjpeg 6b — which OpenJDK 8 bundles, and which both of its
JPEG front doors load — replicates the chroma row; libjpeg-turbo interpolates it, and names
this as the first of exactly two documented mathematical differences from 6b. Both decoders
conform: T.81 clause A.3.3 is *informative* about even the transform, and upsampling is a
decoder's choice.

[ADR 0001](0001-fidelity-target.md) makes the target a **running** Fiji, so a visible
deviation is a bug — and a user opening their own 4:4:0 JPEG would have seen a wrong image
with no indication anything was wrong. That is the failure mode this repository refuses:
silence.

#53 §11.C proposed three ways out and left the choice to a ticket. Its costing of the third
was **wrong, and finding out why is the whole of this decision**:

> 3. **Reproduce libjpeg 6b's replication.** Only reachable by decoding the chroma planes
>    separately and upsampling by hand, i.e. not with `Image.open`. Expensive.

## The measurement that changed the answer

libjpeg selects an upsampler per component from that component's **upsampling group** — how
far its samples must be stretched to reach the frame's maximum, `max_h/Hi` by `max_v/Vi`.
libjpeg 6b has fancy (triangle-filter) upsamplers for the `h2v1` and `h2v2` groups and **none
for `h1v2`**, so a vertically-subsampled-only frame falls through to plain replication.
libjpeg-turbo *added* an `h1v2` fancy upsampler and gates it on `do_fancy_upsampling`.

**So the documented incompatibility is a flag, not a reimplementation.** Measured over the
80 subsampling specimens against the JDK's own stored arrays
([`jpeg-upsampling.tsv`](../wayfinder/jpeg-upsampling.tsv)):

| luma sampling | specimens | turbo fancy (default) | turbo, fancy **off** |
| --- | --- | --- | --- |
| **4:4:0** (`1x2`) | 20 | 5 exact | **20 exact** |
| 4:2:0 (`2x2`) | 20 | 20 exact | **0** exact, `maxd` to 143 |
| 4:2:2 (`2x1`) | 20 | 20 exact | **0** exact, `maxd` to 114 |
| 4:4:4 (`1x1`) | 20 | 20 exact | 20 exact — nothing to upsample |

Both columns earn their place. The first says the flag fixes 4:4:0 completely; the second
says it **must stay gated**, because 6b does use its fancy filters for `h2v1` and `h2v2` and
replicating there is wrong on all 40 of them. One column alone would leave *"a flag that helps
here"* indistinguishable from *"a flag that helps everywhere"*, and the second is false.

The five 4:4:0 specimens exact under either filter are the `primaries` pattern — vertical
bands, so no vertical chroma variation exists to interpolate. Their exactness under both arms
is what makes this a mechanism rather than a number.

### Which binding exposes the flag, measured rather than read

All three candidates link libjpeg-turbo. Only one reaches the flag, and #53 §12 had recorded
the middle row as *"unknown rather than ruled out"* because nothing could install it — `uv`
made it measurable, and this is the measurement:

| binding | libjpeg-turbo | `do_fancy_upsampling` reachable? |
| --- | --- | --- |
| Pillow 12.3.0 | 3.1.4.1 | **No.** Set only under a `draft` path whose flag is the literal `0` in `JpegImagePlugin.draft`'s `self.decoderconfig = (scale, 0)`, assigned nowhere else. Measured: `draft("RGB", im.size)` leaves `decoderconfig` at `(1, 0)` and returns a **byte-identical** array. |
| imagecodecs 2025.3.30 | 3.1.0 | **No.** `jpeg8_decode(data, tables, colorspace, outcolorspace, shape, out)` — no upsampling parameter and no IDCT parameter at all. |
| **simplejpeg 1.9.0** | statically linked | **Yes**, as `fastupsample`. |

That `imagecodecs` cannot help is worth stating rather than assuming: it is *already* a named
optional extra in `pyproject.toml`, carried for LZW ([ADR 0012](0012-reader-packages.md)), so
the cheapest-looking answer — "use the dependency we already name" — is measurably unavailable.

## Decision

**PyFiji ships `simplejpeg` as a baseline dependency, and routes a JPEG through it if and
only if that file's own SOF marker puts a component in the `h1v2` upsampling group.**
Everything else — every other JPEG, and every GIF and PNG — stays on Pillow, untouched.

`fastupsample=True` is simplejpeg's spelling of `do_fancy_upsampling = FALSE`. The other flag
stays at its default: `fastdct=False` keeps `JDCT_ISLOW`, the accurate integer IDCT both
libraries share and the reason everything except this upsampler already agreed (§5.1).
Turning both off would fix the chroma and move the luma.

The rule is computed from the sampling **ratios**, not matched against the string `1x2`, and
`awt_image.needs_replicated_upsampling` is the single place it lives — `tools/jdk_decoders.py`
imports it rather than restating it.

### The two rejected options, each with its reason

* **Declare the divergence and pin it** (§11.C's option 1, ADR 0005-style). Rejected because
  it was only the cheapest option while the fix was believed to cost a hand-written
  upsampler. It costs one flag, so declaring a 94-magnitude error that a `True` removes would
  be documenting a bug rather than deciding anything. What survives from the option is its
  best part: the divergence *is* documented and pinned, in
  [`jpeg-upsampling.tsv`](../wayfinder/jpeg-upsampling.tsv) and this ADR, as the reason a
  second binding ships.
* **Refuse a 4:4:0 file by name** (option 2). Rejected because it would now mean refusing a
  file this repository has measured it can decode **exactly**. A refusal is the honest answer
  to *"we do not know what ij1 does here"*, and after the measurement above that sentence is
  false. Refusing would trade a fidelity cost for a different fidelity cost and gain only
  simplicity in the dependency list.

## Consequences

**A second copy of libjpeg-turbo ships, for 0.83 MiB.** One `.pyd`, no dependency of its own.
This is additive rather than a reversal of #57: that ticket weighed `simplejpeg` as a
*replacement* for Pillow and declined, because the 13.85 MiB saving bought two hand-written
lossless decoders whose evidence would be one real row and four. Nothing here disturbs that
reasoning — Pillow still decodes everything it decoded before.

**Two libjpeg-turbo versions are now fidelity-relevant, where ADR 0015 named one.** That
ADR's rule is that a digest claim is true of a *named version*, so an upgrade is a fidelity
event; there are two names now, and `tests/test_jdk_decoders.py` is the tripwire for both.
The 4:4:0 half is asserted from three committed specimens rather than from a table, so it
fails on a fresh checkout with no JVM.

**`--digests --stress` went from 154/169 to 169/169**, and the one number that did *not* move
is `jdk-decoders-stress-python.tsv`'s fifteen divergences. That is deliberate and is the
subtlest thing here: that table measures **Pillow**, and it must keep doing so, because those
columns are the divergence this ADR exists to answer. Two numbers, two subjects — the test
that pins the fifteen says so in its docstring, because a reader finding only one of them
would reasonably conclude the other was stale.

**ADR 0015's committed-specimen rule is narrowed rather than excepted.** Three of the 160
synthetic JPEGs now travel in the tree at 56.9 KiB: a 4:4:0 file that diverges, a 4:4:0 file
that does not, and a 4:2:0 file that replication would break. The rule was *"committed when
the bytes hold a property no other specimen can show"*, and until now that was true of
exactly the nine representation traps. The other 157 stay regenerable because their property
is *scale*, and scale was measured once.

**A latent trap was found and closed by the same change.** `jd.is_committed` is a path test,
and through #58 it happened to name exactly the nine representation traps — so two notions,
"is a representation trap" and "has committed bytes", were one set by coincidence. Committing
three JPEGs separated them, and `TRAPS` now uses the label rule the completeness guard
already used. Two tests had disagreed about what a trap was, and neither could fail for it.

**What is still not covered.** `JDCT_FLOAT` is libjpeg-turbo's *other* documented difference
from 6b and is untouched, because neither library's default reaches it and no caller in
evidence sets it (§5.1). A 12-bit, arithmetic-coded or lossless JPEG remains out of scope by
construction — 6b cannot read arithmetic-coded JPEG at all, so a file ij1 refuses is outside
the fidelity target. And the fallback if `simplejpeg` is somehow absent is a named refusal
rather than a silently wrong pixel, which is the one thing all three of #53's options agreed
on.
