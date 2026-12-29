---
status: accepted
---

# The fidelity target is the Fiji window the team sees, not stock ImageJ1

[ADR 0001](0001-fidelity-target.md) named the target "the Windows ij1 appearance",
and every session since has read that as *stock ij1*. It was never actually
decided: ADR 0001's question was **which operating system's** ij1, at a time when
the Fiji delta was unmeasured and believed unmeasurable, because two earlier
sessions had recorded that there was no Fiji install to measure against. There is
one, and [#8](https://github.com/aseeber/PyFiji/issues/8) measured the whole delta
against it.

PyFiji reproduces **the Fiji window**, pinned at **Fiji 2.14.0 / ij1 1.54p**, with
one deliberate exception: the title bar.

The reason is ADR 0001's own bar. It sets fidelity at *perceptual* — "no teammate
notices" — and no teammate has ever looked at stock ij1. Reproducing it does not
risk a divergence being noticed; it guarantees one, in the two most-looked-at
widgets after the menu bar. The delta is also small and now fully measured
(`docs/wayfinder/fiji-vs-imagej1.md`): Fiji adds no top-level menu, removes
nothing, and changes the main window in exactly three ways.

## What this decides

| | stock ij1 | Fiji — the target | PyFiji before | PyFiji now |
|---|---|---|---|---|
| status panel | 609×20 | **609×26** | 609×19 | **609×26** |
| status widgets | label, progress | **+ search field, + task monitor** | label, progress | **all four** |
| custom tool slots filled | 4 | **6** | **0 — seven blank** | **6** |
| toolbar | 609×31 | 609×31 | 609×31 ✓ | 609×31 ✓ |
| toolbar + status | 51 px | **57 px** | 50 px | **57 px** |
| window title | `ImageJ` | `(Fiji Is Just) ImageJ` | `ImageJ` | **`PyFiji`** |

**The status bar.** Fiji's 26 px, carrying the 142×26 "Click here to search" field
(`net.imagej.legacy.search.SearchBarHacker`) and the 20×20 task monitor
(`TaskMonitorButtonHacker`), with ij1's progress bar shoved from x=479 to x=327.
Measured geometry lives in `pyfiji.fiji_status_bar`. Both injected widgets are
switchable from `Edit ▸ Options`, so they are defaults rather than fixtures — but
both were present in the live run against the team's real preferences.

This also settles a 1 px error that had no owner: PyFiji's row was 19 px, from
Qt's `sizeHint` rather than a measured constant.

**The search field and task monitor are drawn now and wired later.** Chrome at the
measured geometry, because that is what makes the window right; behaviour deferred
because neither has a substrate yet — `ij1/menus.py` is scaffolding, so there is no
command table worth searching, and there is no long-operation machinery for the
monitor to track. Tracked in
[#15](https://github.com/aseeber/PyFiji/issues/15). Drawing them inert was
considered and rejected as a *destination*: a search box that returns nothing reads
as broken rather than familiar. As a waypoint it is fine, and the task monitor is a
special case — idle it is an empty progress bar, which is exactly what Fiji's looks
like almost all of the time, so chrome-only is pixel-honest there until something
runs.

> **Both are wired now, and the substrate exists.** #13 built the finder against
> `executer.COMMANDS` and #33 the progress machinery; and
> [#68](https://github.com/aseeber/PyFiji/issues/68) removed the sentence's premise
> entirely — `ij1/menus.py` is a transcription of `Menus.addMenuBar`, so the command table
> the finder searches is `Menus.getCommands()` and holds **422** labels rather than ten.


**The six custom tool icons.** `Dev`, `Stk`, `LUT`, Pencil, Paintbrush, Flood Fill,
in slots 13–18, slot 19 empty. Note this was **not** a choice between filling the
slots and leaving them blank: seven blank slots is nobody's configuration. Stock
ij1 fills four out of the box from resources inside its own jar
(`/macros/DeveloperMenuTool.txt`, `/macros/FloodFillTool.txt`, plus `BrushTool` and
`ArrowTool`). The only question was *which* icons, and Fiji's turned out to be the
cheaper answer — all six are macro tools needing one mechanism, where ij1's four
need that mechanism plus two Java-drawn `PlugInTool` icons.

**The window title is `PyFiji`.** The single deliberate divergence. The title is
the application's identity rather than its appearance, and during a swap both
applications are installed and running: two windows titled `(Fiji Is Just) ImageJ`
are indistinguishable in the taskbar and Alt-Tab, which is a usability trap and not
fidelity. It also avoids PyFiji asserting it is another project by default.

Consequence to carry: ij1's startup line is
`ImageJ 1.54p; Java 1.8.0_322 [64-bit]; 414 commands; 0 macros`, and **no honest
version of it exists** for a pure-Python build — there is no JVM to name. That line
is unresolved rather than decided here.

## Fiji's defects are reproduced, not improved on

Where Fiji's window is measurably worse than ij1's, PyFiji copies it. "Bug or
feature" is not a judgement PyFiji can make about someone else's software, and
every silent fix is a deviation a teammate could notice.

Bounded by one escape hatch: where reproducing a defect costs materially more than
not — emulating AWT z-order occlusion, say — diverge and record it.

The case in hand is Fiji's status label, given **870 px inside a 609 px panel**
where ij1 stops its own at 479. It is transcribed at 870. Reproducing it turned out
to be *cheaper* than not: absolute child geometry is what AWT does, an 870 px child
is not expressible as a `QHBoxLayout` at all, and the 261 px of overhang lands under
the right-hand widgets, which paint over it exactly as AWT's z-order does.

The second known defect — Fiji's `Plugins` menu carrying **two** submenus both
labelled `Utilities` (23 items and 8), where ij1 has no duplicate menu path
anywhere — is menu *content* and belongs to the command layer, not here.

## The version is pinned to what can be measured

**Fiji 2.14.0 / ij1 1.54p.** Not "whatever the team runs", which would be more
faithful to the principle but would cost the project a specification: the target
would move whenever Fiji's updater ran, and no measurement would stay valid. A Fiji
upgrade is now a deliberate re-measurement rather than silent drift.

This resolves a skew the documents were carrying: the inventory was written against
**1.54u** from GitHub while the install runs **1.54p**. Its citations stay usable —
the delta is small — and get corrected to 1.54p where a measurement disagrees,
which was already the map's rule.

## Consequences

- **`src/pyfiji/` gains a third provenance.** `fiji_toolset.py` and
  `fiji_status_bar.py` are **MEASURED** — read from the running install, not from
  source. They sit outside `pyfiji/ij1/` deliberately, so that layer stays purely
  ij1 and a citation there still resolves to one ij1 source file.
- **ij1's icon-string language is now implemented** —
  `pyfiji.ij1.toolbar.draw_icon_string`, transcribed from `Toolbar.java:496-612`.
  Chosen over hand-decoding six icons because it is what ij1 actually does, and it
  generalises to a teammate's own `StartupMacros` and to the `≫` More Tools
  toolsets. Two traps it documents: `v()` is **base-24** (`a`–`n` = 10–23), not
  hexadecimal, and `C123` is a magic value meaning *foreground colour*, not
  rgb(16,32,48).
- **The `Painter` protocol widened** by `fill_oval` and `draw_polygon`, which the
  full icon language needs (`V`/`o` and `G`).
- **A real rendering bug was found and fixed.** Qt has no equivalent of Java2D's
  `STROKE_NORMALIZE`, so with antialiasing on it centred a 1 px pen on the
  coordinate and smeared every axis-aligned line in the icon pass across two rows.
  ij1's "more modes" triangle is pure `(150,0,0)` in Fiji's own render; PyFiji drew
  it as a four-row smear of 170–209. `QtPainter` now suppresses antialiasing for
  axis-aligned lines and rectangles, which is what STROKE_NORMALIZE does. This was
  a pre-existing bug affecting the built-in tools too — it had simply never been
  compared against real pixels. All 81 triangle pixels across the strip now match
  Fiji's render exactly.
- **A transcription error was found the same way.** ij1 leaves `xOffset/yOffset` at
  `(x-1, y-1)` when it draws the Line tool's triangle (`Toolbar.java:392-399`), so
  that one triangle sits at `+15,+15` where every other is at `+16,+16`. PyFiji
  reset the offset and drew it a pixel low.
- **Pixel-exactness is still not the bar, and still not claimed.** After both
  fixes, the icon interiors differ from Java2D's by antialiasing coverage —
  Java2D's is heavier on diagonals. ADR 0001's perceptual bar stands;
  [#14](https://github.com/aseeber/PyFiji/issues/14) is where that comparison is
  judged region by region.
- **ADR 0001 is narrowed, not superseded.** Its OS choice, `gui.scale` 1.0, the
  perceptual bar and the whole Windows-branch table are untouched.
- **Fiji's Script Editor stays undecided, deliberately.** It is in scope but not
  specifiable: whether any of an application-sized IDE is needed depends on the
  slice, which is unchosen. Moved to the map's fog rather than ruled out of
  scope, since out-of-scope work never graduates and this genuinely might be
  needed.

## Considered options

- **Stock ij1, Fiji delta as accepted divergence.** The status quo by inertia.
  Rejected: it makes "no teammate notices" false by construction, in the search
  bar and the toolbar, for a delta measured at 6 px and six icons.
- **A split — ij1's geometry with Fiji's toolbar content.** Rejected as
  unprincipled: it picks the cheap half of a coherent target and leaves the
  window matching neither application.
- **Reproducing Fiji's search behaviour in full**, including the results popup.
  Not rejected, just not now: it also takes ij1's `L` shortcut from
  `Find Commands…`, and it needs a command table that does not exist.
- **Shipping with the search bar switched off**, which is a legal Fiji
  configuration. Rejected because it would keep the panel at ij1's 20 px and make
  the default window differ from every teammate's.
- **Fixing Fiji's defects.** Rejected — see above.
- **Titling the window `(Fiji Is Just) ImageJ`.** The strictly faithful answer,
  rejected on the Alt-Tab collision during rollout.

## Addendum (2026-12-28): renaming the desktop identity strings to `Fijera`

With the project renamed to **Fijera** (see
[ADR 0025](0025-fijera-namespace-and-package-layout.md)), the single deliberate
identity divergence defined above moves from `"PyFiji"` to `"Fijera"` everywhere
that identity appears on screen:

- **Main window title:** `pyfiji.ui.main_window.WINDOW_TITLE = "Fijera"` (was `"PyFiji"`).
- **Status-bar version string:** `pyfiji.ij1.imagej.version()` returns
  `f"Fijera {__version__}/{IJ1_VERSION}; Python {_python_version()}{bits}"`
  (also shown on startup status, status-bar click, and `Image ▸ Show Info...`).
- **About box version line:** `pyfiji.ij1.about_box.current_text()[0]` reads
  `f"Fijera {__version__}/{imagej.IJ1_VERSION}"` while keeping the transcribed
  `"ImageJ is in the public domain"` line (`text[6]`) unchanged.

Every other decision in ADR 0005 — the Fiji 2.14.0 / ij1 1.54p target, status bar
and toolbar geometry, six custom tool icons, and faithful reproduction of Fiji's
layout quirks — stands unchanged.
