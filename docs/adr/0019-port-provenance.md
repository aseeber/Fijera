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

> **The artifact is now named, and the timing is deliberate — [#98](https://github.com/aseeber/PyFiji/issues/98).**
> It is the **plugin directory** behind `PYFIJI_FIXTURE_DIR`, which
> [ADR 0020](0020-python-plugin-contract.md) §1 only just made a candidate: before it, a port had
> nowhere of its own to put a licence file. So the notice is a comment at the `get_spot_overlay`
> site plus SPDX's canonical BSD-2 text as a file inside that directory.
>
> **Written now, not on redistribution**, and that is a narrowing of BSD-2 rather than a reading of
> it: the condition binds redistribution, and a directory on one machine redistributes nothing, so
> strictly nothing is owed today. It is written anyway because the alternative is a step that first
> becomes due on the day it is easiest to forget — `CONTEXT.md`'s **seventy-sixth** caution's
> smaller edge, that a documented obligation is not a discharged one. It costs one comment and one
> text file.
>
> `licenses/NOTICE.md` still gains nothing, for the reason the Consequences already give: PyFiji
> ships none of the port. What #98 settled is where the notice the *port* owes sits, not whether
> PyFiji owes one.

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

> **#97 is answered and closed — read the addendum below before relying on this section.** The
> answer was a personal grant to *use* the plugin, not a `LICENSE` file, so this section's first
> half is now a permission and its second half stands exactly as written.

## Consequences

- **[#84](https://github.com/aseeber/PyFiji/issues/84) inherits a hard constraint**: the affine
  is derived from the 1998 paper and verified against #79's measured output. Its being blocked on
  the reference run is now a requirement, not sequencing.
- **[#97](https://github.com/aseeber/PyFiji/issues/97) exists and is HITL.** Contacting a third
  party is a person's action in their own name; an agent must not open it. The evidence and a
  drafted ask are on the ticket. **Closed 2026-08-04 — and the person, not the agent, is how it
  closed: see the #97 addendum.**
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

## Addendum, #97: the author answered in person, which settles use and not redistribution

[Ask the smFRETanalyzer authors for a LICENSE
file](https://github.com/aseeber/PyFiji/issues/97) is closed. It did not close the way §4
imagined — by a commit adding a file — and the difference is the whole content of this addendum.

**What arrived.** `aseeber`, who knows the author personally, reports that Hazen Babcock — the
plugin's sole committer — asked for the plugin to be used as a trial PyFiji plugin. That is a
grant from the rights holder, from the only party §4 said could give one, and #97 is closed on
`aseeber`'s direction. `provenance.md` §1 carries it with the measured facts it does not disturb.

**§4's first half is now stronger than a working assumption.** *"The port may be written and
run under either reading"* was a bet that neither reading forbade it. It is now a permission.
Every stage of [the plugin-mechanism map](https://github.com/aseeber/PyFiji/issues/77) — a `.py`
discovered under `plugins/`, registered, and run end to end on the lab's own data — is clear of
this question, and it was always the half of §4 that gated the destination.

**§4's second half stands, and closing the ticket does not retire it.** *"Publishing it needs
the first [reading]"* turned on what a **redistributed artifact** carries, and none of the three
facts behind that moved: no `LICENSE` file at
[`TJHaLab/smFRETanalyzer`](https://github.com/TJHaLab/smFRETanalyzer), `"license": null` from
GitHub's own endpoint, and an Unlicense declaration inside a pom of unedited archetype
placeholders. A personal grant for one use is not a licence and does not travel with a copy. So
the boundary §4 drew is unchanged; only the reason for standing on the near side of it is — not
*"we have not asked yet"* but *"what we were given covers this use"*.

**Where the residue lives, and it is not here.**
[#98](https://github.com/aseeber/PyFiji/issues/98) already framed it correctly — *"the licence
question does not decide the home; the home decides how much the licence question costs"* — and
this grant sharpens its second point rather than answering it. A port kept behind
`PYFIJI_FIXTURE_DIR` with the specimen and the TurboReg jar costs nothing, and now costs nothing
for a better reason. A port committed anywhere public costs exactly what it did before, and the
Consequences' standing trigger is what governs that arm: **escalate to whoever owns legal/IP
before the port reaches anyone outside this work.** A closed #97 is not that escalation.

**One thing this addendum deliberately does not do**: change this ADR's status, or record that
the Unlicense governs. Nothing measured supports that, and §4 named the question a legal
judgement rather than answering it — which is still the right shape for it.

**The drafted ask carried two smaller notes that were never sent**, and both are obligations of
this ADR rather than of the ticket, so closing #97 drops neither. `get_spot_overlay`'s BSD-2
notice and canonical SPDX text are §3. TurboReg's citation — Thévenaz, Ruttimann & Unser, *IEEE
Trans. Image Processing* 7(1):27-41 (1998) — is live in the Consequences while the reference
pipeline uses it.
