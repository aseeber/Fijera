# Four provenances between smFRETanalyzer and a Python port, and only one of them is settled by a file

Evidence for [Four licences between this plugin and a port, and one of them is not an OSS
licence](https://github.com/aseeber/PyFiji/issues/80), the licence ticket of
[the plugin-mechanism map](https://github.com/aseeber/PyFiji/issues/77). The decision it
produced is [ADR 0019](../adr/0019-port-provenance.md);
[ADR 0004](../adr/0004-lgpl-compliance.md) is the precedent for the method — read the terms,
write down the consequence.

Everything below was read from the upstream repositories on 2026-07-31 through the GitHub API,
so the quotations are the projects' own words rather than a summary of them.

**This is not legal advice.** Two of the four questions turn on judgements — whether an
unaccompanied `pom.xml` declaration grants anything, and whether four lines of glue are
copyrightable expression — and both are named as judgements rather than answered.

## The four, at a glance

| # | What is copied, and where it lands | What states the terms | What the terms are | What the port owes |
|---|---|---|---|---|
| 1 | **The whole plugin** — a Python port is a translation, so a derivative of all of it | `pom.xml` only; **no `LICENSE` file** | `<name>Unlicense</name>`, `license.copyrightOwners = N/A` | Unresolved. Only the authors can settle it |
| 2 | `getSpotOverlay` — 8 lines, in the spot finder | upstream `pom.xml` + a retained file header | **BSD 2-clause**, © Regents of the University of California | Carry the notice and the licence text |
| 3 | `saveTempImageFile` — 4 lines, in the channel mapper | upstream `pom.xml` + the file's own header | `<name>None</name>`, over EPFL's research-use terms | **Nothing — the method does not survive the port** |
| 4 | **TurboReg**, not copied but *called* | `LICENSE.txt` + its own `pom.xml` | EPFL/BIG. Its pom says `Not an OSS license!` | Do not read its source; cite it while it is used |

Two of the four (rows 1 and 4) can gate the map. Rows 2 and 3 are notice-sized.

## 1. smFRETanalyzer's own licence, which is a declaration with nothing behind it

**The repository has three files at its root and none of them is a licence** —
`.gitignore`, `README.md`, `pom.xml`, and `src/`. Confirmed against `pushed_at`
`2026-07-30T21:25:23Z`, the tip as of this reading; GitHub's own licence endpoint returns
`404`, and `repos/TJHaLab/smFRETanalyzer` reports `"license": null`.

What `pom.xml` says, and it says it twice:

```xml
<licenses>
    <license>
        <name>Unlicense</name>
        <url>https://unlicense.org/</url>
        <distribution>repo</distribution>
    </license>
</licenses>
```
— `pom.xml:26-32`, plus `<license.licenseName>unlicense</license.licenseName>` and
`<license.copyrightOwners>N/A</license.copyrightOwners>` at `:70-71`.

**The same pom was plainly not read through.** `<url>`, both `<scm>` connections, the
`<scm><url>` and `<issueManagement><url>` are all still `https://github.com/[MY-ORG]/[MY-REPO]`
(`:20`, `:55-58`, `:62`), the developer URL is
`https://imagej.net/User:[MY-IMAGEJ-WIKI-ACCOUNT]` (`:38`), and
`<license.projectName>` is still ImageJ's own boilerplate — *"ImageJ software for
multidimensional image processing and analysis."* (`:72`).

**Two fields were edited, which is why the placeholders are not decisive.** `<organization>`
is `taekjip-ha-lab` with the lab's own URL (`:22-25`) and `<developers>` names Hazen Babcock
(`:36-37`) — so the file is not untouched template, and `copyrightOwners = N/A` is at least
consistent with a deliberate public-domain dedication rather than an unfilled blank. The
`README.md` says nothing about licensing; its only relevant line is a link to
`imagej.net/plugins/turboreg` under Dependencies — the page §4 shows to be wrong.

**The history is short and clean.** 21 commits, all by Hazen Babcock, single root
`640ae9c` on 2026-07-18 (*"Initial commit of channel mapping portion of the plugin."*) — so the
second commit message reading `Initial commit.` on 2026-07-30 is a re-used message, not a
rewritten history. The project is thirteen days old at this reading and still
`1.0.0-SNAPSHOT`.

#### The commit the port was read at, which [ADR 0015](../adr/0015-evidence-for-another-implementation.md) asked this file to record

**`ced76bd60c2000b1f37997fa16d7ea18d2c8954e`, committed 2026-07-30T21:25:04Z** — the tip
behind the `pushed_at 2026-07-30T21:25:23Z` above, and therefore what was in front of every
reading in this file, `smfret-calls.md` and `reference-run.md`. ADR 0015's #83 addendum coined
`PORT — smFRETanalyzer 1.0.0-SNAPSHOT at <commit>, …` and left `<commit>` open with *"whoever
writes the first `PORT` module records it, in the module and in `provenance.md`"*;
[#128](https://github.com/aseeber/PyFiji/issues/128) wrote the first four and this is that
record. Every module of the port quotes the short form and its own suite asserts it.

**Upstream has already moved, which is why the pin is not "the tip".** As of 2026-08-08 the
default branch is at `c7669fc18ba78ea93e261d769654625c98f2b00f`, a merge of `v1.1.0_updates`
pushed 2026-08-07 — nine days after the reading and eight after the reference run. Pinning
whatever `HEAD` returns would claim the port answers to a version it has never seen, and would
have done so silently; the 1.0.0-SNAPSHOT jar on the desktop and #79's outputs are both from
before it. **Nothing here is a judgement about v1.1.0** — it has not been read, and whether it
changes anything the port reproduces is unmeasured.

### The two readings, and why the choice is not ours to make

- **The Unlicense governs.** It is a real public-domain dedication with a permissive fallback
  grant, and a declared licence in the project's build file is the authors' statement of
  intent. Under this reading the plugin's own code may be translated, published and
  relicensed freely, and no notice is owed for it.
- **Nothing governs.** Absent a licence file, the default is exclusive rights reserved, and
  the pom's `<licenses>` block is aspirational — a thing the SciJava archetype fills in and
  nobody removed.

**A Python port is a translation, so it is a derivative work of the Java under the second
reading.** That makes this the one item on the list that can stop the port from being
published — not from being written, and not from being run.

**The cheap action is to ask, and it is a person's action rather than an agent's.** The
authors can settle in one commit what no amount of reading can:
[Ask the smFRETanalyzer authors for a LICENSE file](https://github.com/aseeber/PyFiji/issues/97)
holds it.

### Asked and answered on 2026-08-04 — in person, and about use rather than about the file

**The answer did not arrive in the repository.** `aseeber`, who knows the author personally,
reports that Hazen Babcock — smFRETanalyzer's sole committer — asked for the plugin to be used
as a trial PyFiji plugin. So the grant comes from the rights holder, by the one route this
section said was open, and #97 is closed on `aseeber`'s direction rather than on a commit.

**What that settles is the whole of what this map needs.** ADR 0019 §4 allowed the port to be
written and run under *either* reading and held back only publishing. The grant turns writing and
running from a working assumption into a permission from the person who can give one, so the
map's destination — discovery, registration, and three stages end to end on the lab's own data —
is clear of this question entirely.

**What it does not change is a single measured fact above.** The repository still has no
`LICENSE` file, GitHub still reports `"license": null`, and the pom still declares the Unlicense
from inside a file of archetype placeholders. A personal grant for one use is not a licence and
does not travel with a copy — an artifact handed to a third party still arrives carrying no
terms. So the residue sits exactly where
[#98](https://github.com/aseeber/PyFiji/issues/98) already put it: *"the home decides how much
the licence question costs"*, and it costs nothing on the local arm and the same as before on the
public-commit arm. ADR 0019's own trigger — escalate to whoever owns legal/IP before the port
reaches anyone outside this work — is what governs there, and a closed ticket does not retire it.

## 2. `getSpotOverlay`, which is BSD 2-clause and is copied nearly verbatim

The comment retained above `smFRETSpotFinder.java:230` names the author, the copyright and the
licence family (`:213-229`), and is accurate. Two things it does not give: **which upstream
file**, and **which BSD**.

**The upstream file is `algorithm/Utils.java`**, in
[`nicost/spotIntensityAnalysis`](https://github.com/nicost/spotIntensityAnalysis), where
`GetSpotOverlay` sits at `:74`. The header smFRETanalyzer pasted is that file's own header
boilerplate — the same block appears on `algorithm/FindLocalMaxima.java`, there with
`PROJECT: SpotCounter` filled in, which is where the boilerplate came from.

**The BSD is 2-clause, and the copyright owner is the Regents.** From that project's
`pom.xml`: `<license><name>BSD 2-clause</name>` with
`<url>https://opensource.org/licenses/bsd-license.php</url>`, and
`<license.copyrightOwners>Regents of the Univeristy of California</license.copyrightOwners>`
(the typo is upstream's). The file header's `COPYRIGHT` line reads *University of California,
San Francisco 2015*.

**The header's claim that the licence text ships with the source is not true of the
repository.** There is no `LICENSE` in `nicost/spotIntensityAnalysis` — its root is
`README.md`, `cpjar.sh`, `pom.xml`, `src/`. So the licence's *identity* comes from the pom and
the *conditions* have to be supplied from SPDX's canonical BSD-2-Clause text, exactly as
ADR 0004 sourced LGPLv3 and GPLv3 from SPDX rather than gnu.org.

### How close the copy is

Upstream, `Utils.java:74-87` — `Polygon`, integer arithmetic:

```java
public static Overlay GetSpotOverlay (Polygon spots, int radius, Color symbolColor) {
   Overlay ov = new Overlay();
   int diameter = 2 * radius;
   for (int i = 0; i < spots.npoints; i++) {
      int x = spots.xpoints[i];
      int y = spots.ypoints[i];
      Roi roi = new Roi(x - radius, y - radius, diameter, diameter, diameter);
```

smFRETanalyzer, `smFRETSpotFinder.java:230-243` — `double[][]`, a keep-flag gate, half-pixel
centring:

```java
public static Overlay getSpotOverlay (double[][] spots, int radius, Color symbolColor) {
    Overlay ov = new Overlay();
    double diameter = 2.0 * (double)radius;
    for (int i = 0; i < spots.length; i++) {
        if (spots[i][0] > 0.5) {
            double x = spots[i][1] + 0.5;
            double y = spots[i][2] + 0.5;
            Roi roi = new Roi(x - radius, y - radius, diameter, diameter, (int) diameter);
```

Same structure line for line, retyped and gated. **This is a modification of BSD-2 code, not
an independent implementation**, and a Python translation of it is the same thing again. The
notice travels. It is called once, at `smFRETSpotFinder.java:595`, for the diagnostic overlay.

BSD-2's first condition binds source redistributions: retain the copyright notice, this list
of conditions, and the disclaimer. That is a notice at the site plus the canonical text
alongside — the shape `licenses/NOTICE.md` already implements for Qt and Liberation Sans.

## 3. `saveTempImageFile`, whose chain is the strictest of the four and costs nothing anyway

The comment at `smFRETChannelMapper.java:148-149` credits
[`miura/MultiStackRegistration`](https://github.com/miura/MultiStackRegistration). Following
it produces the worst licence position on this page and then a way out of it.

**That project declines to name a licence, in the file where a licence would be named:**

```xml
<licenses>
    <license>
        <name>None</name>
        <!--<name>GNU General Public License v3+</name>-->
        <!--<url>https://www.gnu.org/licenses/gpl.html</url>-->
    </license>
</licenses>
```
— `pom.xml:33-39`, with the GPL lines commented out rather than absent, and
`license.licenseName` / `license.copyrightOwners` both `N/A` at `:150-151`. There is no
`LICENSE` file.

**`MultiStackReg_.java` carries EPFL's terms in its own header**, because MultiStackReg is
StackReg with additions and StackReg is TurboReg's client:

> You'll be free to use this software for research purposes, but you should not redistribute
> it without our consent.

— `:55`, under an `EPFL/STI/IOA/LIB` / Philippe Thévenaz block at `:22`. Then Brad Busse's
additions, *"released into the public domain, so go by their ^^ guidelines for distribution"*
(`:62-63`), then Kota Miura's *"Modified for scripting and minor debuggings"* (`:66-67`).
Its `pom.xml` depends on `sc.fiji:TurboReg_` version `2.0.0`. So the chain is
**EPFL's non-OSS terms → a public-domain patch that defers back to them → an unlicensed
fork** — the strictest of the four, and the only one whose upstream explicitly declines to
license.

### The obligation is extinguished by a design fact, not by a reading

The method is four lines:

```java
String saveTempImageFile(ImagePlus sourceimp){
    FileSaver sourceFile = new FileSaver(sourceimp);
    String sourcePathAndFileName = IJ.getDirectory("temp") + UUID.randomUUID().toString() + sourceimp.getTitle();
    sourceFile.saveAsTiff(sourcePathAndFileName);
    return sourcePathAndFileName;
}
```
— `MultiStackReg_.java:1598-1603`. smFRETanalyzer's copy differs only in the separators it
puts around the UUID.

**It exists only because TurboReg's API is `-file <path>`.** Every use is a TurboReg call
site, and there are exactly three:

| Site | Why a temp file exists |
|---|---|
| `smFRETChannelMapper.java:240` | writes the target average, to pass `-align` a `-file` |
| `:251` | writes the source average, same reason |
| `:53` + `:170-173` | the `workingImagePathAndFileName` scratch tif, to pass `-transform` a `-file` |

The neighbouring comment says so outright — *"so save images to temporary files following
MultiStackReg_"* (`:233`), after describing a fight with TurboReg over image titles.

**Once the port computes its own affine in Python there is no temp file and no method to
port.** A `numpy` array is passed by reference; nothing is serialised to `%TEMP%` on the way.
So row 3 does not need a licence answer — it needs
[The affine transform TurboReg supplies, and what computes it in
Python](https://github.com/aseeber/PyFiji/issues/84) to land, which the map already requires
for other reasons. Whether four lines of `FileSaver` glue are copyrightable expression at all
is a judgement this repository never has to make.

## 4. TurboReg, where two Fiji-official sources disagree and the project settles it itself

**The terms are 427 bytes and identical in both repositories Fiji points at.** `LICENSE.txt`,
byte-identical in [`fiji/TurboReg`](https://github.com/fiji/TurboReg) and
[`fiji-BIG/TurboReg`](https://github.com/fiji-BIG/TurboReg):

> You'll be free to use this software for research purposes, but you must not transmit and
> distribute it without our consent. In addition, you undertake to include a citation or
> acknowledgment whenever you present or publish results that are based on it. EPFL makes no
> warranties of any kind on this software and shall in no event be liable for damages of any
> kind in connection with the use and exploitation of this technology.

Three obligations, and they are of different kinds: a **use** grant limited to research, a
**distribution** prohibition, and a **citation** condition that attaches to publishing
results rather than to code.

**The project says of itself that this is not an open-source licence.** From
`fiji/TurboReg`'s `pom.xml:46-53`:

```xml
<licenses>
    <license>
        <name>BIG</name>
        <url>http://fiji.sc/BIG_License</url>
        <distribution>manual</distribution>
        <comments>Not an OSS license!</comments>
    </license>
</licenses>
```

`<distribution>manual</distribution>` is Maven's way of saying the artifact is not to be
fetched from a repository, which matches.

### CORRECTION (#84): the GPLv3+ label is RIGHT, and EPFL relicensed in 2023

**The section below is wrong, and it is wrong by a date rather than by a misreading.** Every
byte it quotes is still accurate about the two GitHub repositories; what it did not do was ask
the rights holder's own page, and the answer there is different.

`bigwww.epfl.ch/thevenaz/turboreg/` §IX *Conditions of Use*, read 2026-08-08, is the **GNU
General Public License v3 or later**, followed by the citation undertaking and the warranty
disclaimer. Those last two sentences are **verbatim** the last two of `LICENSE.txt`, so §IX is
that file with *"you must not transmit and distribute it without our consent"* replaced by a
GPL grant — one deliberate edit rather than two unrelated texts. The Internet Archive dates it:
the old terms at **2023-03-19**, the GPL grant at **2023-07-14**.

Both repositories were last pushed **2017-05-09** and `LICENSE.txt` was added **2017-03-22**,
so they are mirrors that predate the change. GitHub still reports `NOASSERTION` for each,
which is what a licence file it cannot classify produces — not a statement that none exists.

**What moves, and what does not.** *"Committing the jar: no"* was decided on a distribution
prohibition that has been withdrawn, so that bullet is now a question rather than an answer,
and it is [#98](https://github.com/aseeber/PyFiji/issues/98)'s rather than this page's — the
jar is a *reference's* dependency (`CONTEXT.md`'s sense 3) and nothing needs it committed.
*"Deriving a Python replacement by reading its source: do not"* **stands, under a second and
independent reason**: GPLv3 is copyleft, a translation is a derivative, and the ported
plugin's home is undecided. So the route is now closed by a licence that permits reading and
constrains the result, where before it was closed by one that constrained reading. Both of the
clean routes named below were taken and neither depended on which reading governs —
[`affine-fit.md`](affine-fit.md) is where they landed.

**The citation obligation survives**: §IX still carries it, and it still attaches to results
rather than to code.

### The GPLv3+ label on imagej.net — the reading this page made, kept for the record

`_pages/plugins/turboreg.md` in
[`imagej/imagej.github.io`](https://github.com/imagej/imagej.github.io) reads, in full
front matter:

```yaml
source-url: https://github.com/fiji-BIG/TurboReg
artifact: sc.fiji:TurboReg_
license-label: GPLv3+
license-url: /licensing/gpl
update-site: BIG-EPFL
```

It names two things and appears to contradict both: the `source-url` repository carries EPFL's
`LICENSE.txt`, and the `artifact`'s own pom says `Not an OSS license!`. ~~Treat
`license-label: GPLv3+` as a site-template error.~~ **It is not an error** — see the
correction above; the label matches EPFL's own page and the two repositories are the stale
side. It matters because smFRETanalyzer's `README.md` sends readers to exactly that page, and
it now sends them somewhere right.

**The sentence this page got right anyway is the general one**: *a site's metadata field is
not a grant* — only the copyright holder's terms are. What went wrong was deciding which of
three documents was the holder's, on the strength of two that agreed with each other and were
both mirrors. The tiebreak that was available and not taken is the same one
`CONTEXT.md`'s [#108](https://github.com/aseeber/PyFiji/issues/108) caution names: **when two
instruments disagree, go to the one that is not a copy.** Two 2017 GitHub mirrors are not a
majority over the project's own live page.

### What this permits, and the one route it closes

- **Installing it to produce the reference: yes.** Research use is the grant. Done in
  [the reference-run ticket](https://github.com/aseeber/PyFiji/issues/79) —
  `TurboReg_-2.0.1.jar`, 96 387 bytes, taken as a plain static file from the BIG-EPFL update
  site's directory, recorded in [`reference-run.md`](reference-run.md).
- **Committing the jar to this repository: no** — and under the corrected licence that is a
  *choice* rather than a prohibition. The distribution ban this bullet rested on was
  withdrawn in 2023; GPLv3 permits redistribution on its own conditions. Nothing needs the
  jar committed either way, since it is a **reference's** dependency and not the port's
  (`CONTEXT.md`'s sense 3), so it stays behind `PYFIJI_FIXTURE_DIR` with the specimen and
  [#98](https://github.com/aseeber/PyFiji/issues/98) owns any reopening.
- **Committing the reference *output*: yes.** Digests and derived artifacts are results, not
  the software. The terms restrict distributing *this software*; they say nothing about
  images that came out of it.
- **Deriving a Python replacement by reading its source: do not** — and the correction above
  gives this a second, independent reason rather than removing the first. Under the 2017
  terms, a translation is a derivative and distributing one runs straight into *"must not
  transmit and distribute it without our consent"*. Under the 2023 terms it is a GPLv3
  derivative, so the port would have to ship under GPLv3 — and the ported plugin's home is
  [#98](https://github.com/aseeber/PyFiji/issues/98)'s open question. Neither reading needed
  testing, because two clean routes exist and
  [#84](https://github.com/aseeber/PyFiji/issues/84) took both:
  1. **The published paper.** Thévenaz, Ruttimann & Unser, *A Pyramid Approach to Subpixel
     Registration Based on Intensity*, IEEE Transactions on Image Processing 7(1):27-41,
     January 1998 — the description both TurboReg's own site and MultiStackReg's credits
     dialog point at. Implementing from a paper is not deriving from source.
  2. **Measured output**, which is the stronger rung anyway under
     [ADR 0014](../adr/0014-evidence-tiers.md) and why
     [#84](https://github.com/aseeber/PyFiji/issues/84) was blocked on the reference run.
     Both routes landed: the page's own published description plus TurboReg's measured output
     reproduce the warp **bit-identically** on 131 072 pixels, and the fit to within 0.08 px
     of spot displacement. [`affine-fit.md`](affine-fit.md).

### The citation obligation is a use obligation, and the Java plugin does not meet it

`grep` over all four Java files and the `README.md` finds **no** citation, acknowledgment or
mention of Thévenaz — while `smFRETChannelMapper.java:3` states the dependency outright
(*"It depends on the TurboReg plugin (version 2.0.1)"*) and the README links the plugin page.
That is the plugin's obligation, not PyFiji's, and it is unmet upstream.

It matters here for one reason: **the obligation attaches to results while TurboReg is in the
pipeline.** The reference run's outputs are produced by it. Nothing is being published from
them today, and once the port computes its own affine the obligation lapses for new results —
but for as long as a result traces back through TurboReg, presenting it carries the citation.

## What may be copied, what must be reimplemented, and what notices go where

| Code | Route into Python | Notice owed |
|---|---|---|
| smFRETanalyzer's own code (the great majority) | direct translation | none for writing and running it — the author granted that in person (§1). Redistribution terms are still unstated |
| `getSpotOverlay` | direct translation | **yes** — BSD-2 notice + canonical text |
| `saveTempImageFile` | **not ported at all** — no temp file survives | none |
| TurboReg's affine | reimplemented from the 1998 paper, verified against measured output | citation while in use; no code notice |

**Which artifact carries the notice is not yet decided**, because the ported plugin does not
have a home yet. It is a third-party plugin dropped into `<imagej dir>/plugins/` — not part of
PyFiji — so on today's shape the BSD-2 notice belongs to *the plugin*, and `licenses/NOTICE.md`
gains nothing. If the port's source lands in this repository instead, it joins ADR 0004's
accounting.
[Where the ported plugin's source lives, and which artifact carries its
notices](https://github.com/aseeber/PyFiji/issues/98) holds that.

## What this does not say

- **It does not decide whether the Unlicense governs smFRETanalyzer**, and neither does §1's
  answer. That is still a legal judgement over an authors' declaration with no file behind it.
  What the author granted in person is permission to *use* the plugin as a trial PyFiji plugin,
  which is the only thing this map needs; what a redistributed copy would carry is unstated.
- **It does not claim four lines of `FileSaver` glue are protected expression.** It removes
  the need to decide.
- **It says nothing about the *other* direction** — whether PyFiji's own transcription of
  ij1 is affected. It is not: ImageJ 1.x is public domain, per `licenses/NOTICE.md`.
- **It does not read TurboReg's source to describe its algorithm.** Nothing on this page
  was learned from `src/` in either TurboReg repository; the licence files, the poms and the
  imagej.net page are the whole evidence base, and that is deliberate.
