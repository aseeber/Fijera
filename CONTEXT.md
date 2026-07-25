# PyFiji — domain glossary

Terms PyFiji itself invented or narrowed. This is a glossary, not a spec: no
implementation detail, no decisions. Decisions live in `docs/adr/`; ImageJ1's own
vocabulary is defined, cited to source, in
[`docs/wayfinder/imagej1-ui-inventory.md`](docs/wayfinder/imagej1-ui-inventory.md).

## ij1 / ImageJ2 / Fiji

**ij1** — ImageJ 1.x, the Java codebase whose windows the team actually looks at.
Pinned to **1.54p**, the version the team's install runs, by
[ADR 0005](docs/adr/0005-fiji-window-target.md) — because the spec has to be
something that can be measured. The inventory was written against 1.54u, so its
line numbers run one release ahead until each is re-cited.

**ImageJ2** — the later architecture (ImgLib2, SciJava, ops, SCIFIO) that *wraps*
ij1. It is what the team launches, but it runs in **legacy mode**, so nearly every
window on screen is ij1's — drawn by ij1's own classes. Not *all* of it, which is
the distinction ADR 0005 turns on: Fiji patches two widgets into ij1's status bar
and replaces the script editor outright. ImageJ2's value is otherwise in the
backend, which PyFiji serves with the Python scientific stack rather than by
porting Java.

**Fiji** — the ImageJ2 distribution the team runs: ImageJ2 plus a launcher, an
updater, the Script Editor, and a bundled plugin set.

## PyFiji's own terms

**Fidelity target** — the exact appearance PyFiji must match. Not "looks like
ImageJ" but a named, single, measurable appearance, fixed by two decisions:
[ADR 0001](docs/adr/0001-fidelity-target.md) sets the *platform* — Windows, at
`gui.scale` 1.0, rendered identically on every OS, judged by eye — and
[ADR 0005](docs/adr/0005-fiji-window-target.md) sets the *application*: the **Fiji
window a teammate sees**, at Fiji 2.14.0 / ij1 1.54p, not stock ij1.

**Transcription** — code in `src/pyfiji/ij1/` that reproduces ij1 behaviour
read from ij1 source, with every constant cited to a file and line. A
transcription is *evidenced*: a reader can check any value against the pinned
upstream revision. Contrast **scaffolding**.

**Scaffolding** — code that works but is not evidenced against ij1. It renders
something plausible and will be replaced once the corresponding ij1 class is
transcribed.

**Measured** — values read out of the **running** install rather than out of
source: `pyfiji.fiji_toolset` and `pyfiji.fiji_status_bar`. A third provenance
alongside the two above, and the strongest of the three, because it is what the
documents get corrected *against* when they disagree. It exists because some of
what a teammate sees has no ij1 source to cite — Fiji injects it at run time — and
because measuring caught two errors reading could not: a base-24 digit table
mistaken for hexadecimal, and a triangle transcribed one pixel low.

Every module says in its docstring which of the three it is, so the distinction
never has to be guessed.

**Appearance spec** — the transcribed subset that decides pixels: colours,
geometry, icon paths, coordinate transforms, display-range maths. It imports no
GUI toolkit, so it can be tested without a display.

**Painter** — the interface the appearance spec draws through, in *Java*
semantics (`drawRect` spans w+1 pixels, `drawString` takes a baseline). Two
adapters exist: `pyfiji.ui.painter.QtPainter` draws, and the tests'
`RecordingPainter` appends operations to a list. The second is what makes
appearance assertable with no window on screen.

**Slice** — one real workflow belonging to one real teammate, chosen as the unit
of work PyFiji must make run end to end. Scope is defined by a slice, not by
feature area.
