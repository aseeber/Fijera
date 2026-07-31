---
status: accepted
date: 2026-07-31
deciders: aseeber
supersedes:
superseded-by:
---

# 19. The port never reads TurboReg's source, carries BSD-2's notice, and does not inherit MultiStackReg at all

## Context

[The plugin-mechanism map](https://github.com/aseeber/PyFiji/issues/77) ports
[smFRETanalyzer](https://github.com/TJHaLab/smFRETanalyzer) from Java to Python to prove that
PyFiji can host a third-party plugin. A port is a **translation**, so provenance is not a
footnote — it is a precondition, and
[#80](https://github.com/aseeber/PyFiji/issues/80) put it early on the map precisely because it
can invalidate the rest: *"if the affine cannot be reimplemented from a reading and cannot be
measured either, the port has no mapping stage."*

Four provenances meet in one plugin. Full evidence, with per-line citations to each upstream
project's own files: [`docs/wayfinder/provenance.md`](../wayfinder/provenance.md).
[ADR 0004](0004-lgpl-compliance.md) is the precedent for the method — read the terms, write down
the consequence, and name the legal judgements as judgements rather than answering them.

**Three of the ticket's premises moved, and two of the three make the answer easier.**

- **TurboReg's licence status is not contested by anyone who owns it.** The
  `imagej.net/plugins/turboreg` page labels it `GPLv3+`, but its own front matter names
  `source-url: https://github.com/fiji-BIG/TurboReg` and `artifact: sc.fiji:TurboReg_` — and
  that repository carries EPFL's `LICENSE.txt` while that artifact's `pom.xml` says
  `<name>BIG</name>` … `<comments>Not an OSS license!</comments>`. The page contradicts both
  things it points at. A site metadata field is not a grant.
- **The MultiStackReg inheritance costs nothing, because the copied method does not survive the
  port.** `saveTempImageFile` exists only to hand TurboReg a `-file <path>`; all three uses are
  TurboReg call sites. Once the affine is computed in Python, an array is passed by reference and
  there is no temp file to write.
- **`getSpotOverlay` is a closer copy than the ticket assumed** — same structure line for line,
  retyped `int`→`double` with a keep-flag gate added. It is a modification of BSD-2 code, not an
  independent implementation, so the notice travels into any translation of it.

What did *not* move is item 1. smFRETanalyzer declares the Unlicense in `pom.xml` and ships no
`LICENSE` file, and no amount of further reading settles which governs.

## Decision

### 1. TurboReg is reimplemented from its published paper and from measured output — never from its source

EPFL's terms grant research **use** and forbid **transmitting and distributing**. They are
silent on derivative works, but a translation is a derivative and distributing one would run
straight into that prohibition. **So the route is closed by choice, before anyone tests the
reading.** Nobody working on this port reads `src/` in either TurboReg repository.

Two routes remain, and both are stronger evidence anyway:

- **The paper.** Thévenaz, Ruttimann & Unser, *A Pyramid Approach to Subpixel Registration Based
  on Intensity*, IEEE Transactions on Image Processing 7(1):27-41, January 1998 — the description
  TurboReg's own site and MultiStackReg's credits dialog both point at. Implementing from a
  published paper is not deriving from source.
- **Measured output**, which is the top rung under [ADR 0014](0014-evidence-tiers.md) and how
  [#84](https://github.com/aseeber/PyFiji/issues/84) is already built.

This is the one decision here that is genuinely hard to reverse: reading cannot be undone.

### 2. The jar is installed and never committed; its *output* may be committed

Research use covers installing TurboReg to produce the reference — done in
[#79](https://github.com/aseeber/PyFiji/issues/79), taken as a plain static file from the
BIG-EPFL update site's directory rather than through `Help ▸ Update ImageJ...`, which
`docs/agents/measuring.md` forbids. The jar stays behind `PYFIJI_FIXTURE_DIR` with the specimen.

Reference **outputs** — digests and small derived artifacts — are results, not the software, and
are committed as any other measured reference is.

### 3. BSD-2's notice travels with `get_spot_overlay`; MultiStackReg's chain is not inherited

The port's `get_spot_overlay` is a translation of eight lines © **Regents of the University of
California**, BSD 2-clause (named by `nicost/spotIntensityAnalysis`'s `pom.xml`; its file header
is a paraphrase, and the repository has no licence file, so the conditions come from SPDX's
canonical text, exactly as ADR 0004 sourced LGPLv3 and GPLv3 from SPDX). Whichever artifact
contains those lines carries a notice at the site plus the full text alongside.

`saveTempImageFile` is **not ported**. Not because four lines of `FileSaver` glue are or are not
protectable — that judgement is not made — but because the port has no temp file to write. This
removes the strictest chain of the four (EPFL's terms → a public-domain patch deferring back to
them → a fork whose `pom.xml` declares `<name>None</name>`).

### 4. smFRETanalyzer's own licence is asked, not inferred — and until it is answered the port is not published

Two readings stand: the Unlicense governs and the code is dedicated to the public domain, or
nothing governs and rights are reserved by default. **Which is right is a legal judgement about
an authors' declaration with no file behind it, and it is treated as one.**

The port may be **written** and **run** under either reading. **Publishing** it needs the first,
so until [#97](https://github.com/aseeber/PyFiji/issues/97) is answered the port lives where the
specimen and the TurboReg jar already live. That keeps the map moving on the only question the
licence actually gates.

## Consequences

- **[#84](https://github.com/aseeber/PyFiji/issues/84) inherits a hard constraint**: the affine
  is derived from the 1998 paper and verified against #79's measured output. Its being blocked on
  the reference run is now a requirement, not sequencing.
- **[#97](https://github.com/aseeber/PyFiji/issues/97) exists and is HITL.** Contacting a third
  party is a person's action in their own name; an agent must not open it. The evidence and a
  drafted ask are on the ticket.
- **[#98](https://github.com/aseeber/PyFiji/issues/98) exists**, because the notice obligation has
  no home until the port does — and a fixture-only port pulls a toy plugin back into the test
  suite, which this map's Notes deliberately refused.
- **`licenses/NOTICE.md` gains nothing today.** The ported plugin is a third party; PyFiji ships
  none of it. The entry is written when and where the translated lines land — the same
  when-it-actually-ships rule ADR 0004 applied to `OFL-1.1.txt`.
- **The citation obligation is live while TurboReg is in the pipeline**, and the Java plugin does
  not meet it — no mention of Thévenaz in any of its four source files or its README. Nothing is
  being published from #79's reference today, and the obligation lapses for results computed by
  the port's own affine. Until then, presenting a result that traces through TurboReg carries the
  citation.
- **One upstream page is wrong and will keep being cited**, because smFRETanalyzer's own README
  links it. Anyone reading `imagej.net/plugins/turboreg` will see `GPLv3+`;
  `provenance.md` §4 is the correction to point at.
- **This is not legal advice**, and two questions are marked as judgements rather than answered:
  whether an unaccompanied `pom.xml` declaration grants anything, and whether four lines of glue
  are copyrightable expression. Escalate to whoever owns legal/IP before the port reaches anyone
  outside this work — the same trigger ADR 0004 set.

## Considered options

**Read TurboReg's source and port it directly.** Fastest, and the terms never mention derivative
works. Rejected: distributing a translation is distributing a derivative, the prohibition is
explicit and unqualified, and reading is the one step that cannot be walked back. The paper plus
measured output costs a little more and closes the question.

**Treat `imagej.net`'s `GPLv3+` label as authoritative and stop worrying.** It is Fiji's own
documentation. Rejected because it is contradicted by both artifacts its own front matter names,
and a documentation field cannot grant what the copyright holder withheld.

**Infer the Unlicense from the pom and get on with it.** Defensible — `copyrightOwners = N/A` is
consistent with a deliberate dedication, and `<organization>` and `<developers>` were edited, so
the file is not untouched template. Rejected as a *standing* answer: it is a guess about intent
where the authors are reachable, active and one commit away from certainty. Adopted only as the
working assumption for writing and running the port, never for publishing it.

**Reimplement `get_spot_overlay` from scratch to avoid the notice.** Eight lines that draw a
circle per spot; an independent implementation is easy. Rejected as pointless: retaining the
notice costs one comment and one text file, and the upstream author retained the notice honestly
when *they* copied it. Dropping an attribution to save a line is the wrong trade.

**Ask EPFL for consent to distribute a derivative.** Their terms invite it — *"without our
consent"* implies consent is obtainable. Not taken: the port does not need to be a derivative,
so there is nothing to ask for. Revisit only if the paper turns out to be an insufficient
description, which #84 will discover if true.
