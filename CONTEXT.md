# PyFiji — domain glossary

Terms PyFiji itself invented or narrowed. This is a glossary, not a spec: no
implementation detail, no decisions. Decisions live in `docs/adr/`; ImageJ1's own
vocabulary is defined, cited to source, in
[`docs/wayfinder/imagej1-ui-inventory.md`](docs/wayfinder/imagej1-ui-inventory.md).

## ij1 / ImageJ2 / Fiji

**ij1** — ImageJ 1.x, the Java codebase whose windows the team actually looks at.
Pinned to 1.54u for transcription purposes; the team's install runs 1.54p.

**ImageJ2** — the later architecture (ImgLib2, SciJava, ops, SCIFIO) that *wraps*
ij1. It is what the team launches, but it runs in **legacy mode**, meaning the UI
on screen is ij1's. PyFiji reproduces what is on screen, so its fidelity target
is ij1's; ImageJ2's value is in the backend, which PyFiji serves with the Python
scientific stack rather than by porting Java.

**Fiji** — the ImageJ2 distribution the team runs: ImageJ2 plus a launcher, an
updater, the Script Editor, and a bundled plugin set.

## PyFiji's own terms

**Fidelity target** — the exact appearance PyFiji must match. Fixed by
[ADR 0001](docs/adr/0001-fidelity-target.md): Windows ij1 at `gui.scale` 1.0,
rendered identically on every OS, judged by eye. Not "looks like ImageJ" — a
named, single, testable appearance.

**Transcription** — code in `src/pyfiji/ij1/` that reproduces ij1 behaviour
read from ij1 source, with every constant cited to a file and line. A
transcription is *evidenced*: a reader can check any value against the pinned
upstream revision. Contrast **scaffolding**.

**Scaffolding** — code that works but is not evidenced against ij1. It renders
something plausible and will be replaced once the corresponding ij1 class is
transcribed. Every module says in its docstring which of the two it is, so the
distinction never has to be guessed.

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
