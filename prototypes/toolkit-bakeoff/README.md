# ARCHIVE — Python GUI toolkit bake-off

> **This directory is frozen.** It is kept as the evidence behind
> [ADR 0002](../../docs/adr/0002-gui-toolkit.md), which cites the captures in
> `shots/` and the probe in `probe_menufont.py`. Nothing here is production code
> and nothing here should be extended.
>
> **The code that lived on moved** when
> [Absorb the validated ij1 appearance spec out of the prototype](https://github.com/aseeber/PyFiji/issues/11)
> resolved:
>
> | Was | Is now |
> |---|---|
> | `ij_spec.py` | `src/pyfiji/ij1/` — one module per ij1 source class, plus `src/pyfiji/painter.py` for the Painter protocol |
> | `run_qt.py` | `src/pyfiji/ui/` — run it with `python -m pyfiji --demo` |
> | `shots.py` | `tools/capture.py` |
> | `compose.py` | `tools/compose.py` |
> | `run_tk.py`, `run_wx.py`, `run_dpg.py` | deleted — their findings are recorded below and in ADR 0002 |
>
> Three citations in `ij_spec.py` had drifted against the pinned ij1 commit and
> were corrected during the absorb; see `src/pyfiji/ij1/__init__.py` for the pin.

Throwaway code answering [Choose the Python GUI toolkit by reproducing Fiji's
main window and one image window](https://github.com/aseeber/PyFiji/issues/4).

Four candidates built the **same** target from the **same** instruction stream:
ij1's main window (native-style menu bar, 609×31 toolbar with hand-drawn bevels
and real vector icons, status line, progress bar) plus one independent image
window showing a 2048×2048 16-bit image with working zoom, pan and a yellow ROI
with handles.

**Why one shared instruction stream.** `ij_spec.draw_toolbar()` issued identical
primitives to every toolkit, so the only variable was the adapter. Adapter
awkwardness *was* the measurement — the frictions each toolkit imposed are
recorded below and in ADR 0002.

## Results

Measured on this machine: Windows 11, 96 DPI at 100%, `gui.scale` 1.0 per
[ADR 0001](../../docs/adr/0001-fidelity-target.md). Raw numbers in `shots/*.json`.

| | PySide6 / Qt 6.11 | Tkinter / Tk 8.6 | wxPython 4.2.5 | Dear PyGui 2.3.1 |
|---|---|---|---|---|
| **Native Win32 menu bar** (`GetMenu(hwnd)`) | no — Qt draws it | **yes** | **yes** | no |
| **Menu font settable to ij1's 15 pt** | **yes** | no | no | yes |
| Main-window client width vs ij1's 609 | **609** (723 before stylesheet) | **609** | **609** | n/a |
| Toolbar renders at exactly 609×31 | yes | yes | yes | yes (drawlist) |
| Per-primitive antialiasing | **yes** | no — never antialiases | no on `wx.DC` | no — always on |
| Independent OS top-level image windows | yes | yes | yes | **no — one viewport** |
| ms/frame, 2048² + ROI, mag 1.0 | **3.5** | 34.5 | 17.5 | 6.9 † |
| ms/frame at mag 2.0 | **1.9** | 20.7 | 6.1 | — |
| ms/frame zoomed out (quality path) | **1.7** | 12.5 | 6.1 | — |
| Licence | LGPLv3 / commercial | stdlib | wxWindows (permissive) | MIT |
| Wheel weight | ~120 MB | 0 | ~16 MB | ~2 MB |

† Dear PyGui's figure is **vsync-capped**, not a throughput measure — 6.9 ms is
144 Hz. Its real GPU cost is far lower, and zoom/pan are UV changes on an
already-uploaded texture, so frame cost is independent of image size. Treat it as
"fast enough, ceiling unmeasured", not as slower than Qt.

### The menu bar is the one place no toolkit wins outright

ij1 on Windows puts a **15 pt font on a native AWT menu bar**
(`Menus.java:80, 268-269`). That combination is unavailable in Python:

* **Tk and wx give real Win32 menus but cannot set the font.** Verified in
  `probe_menufont.py`, not assumed: building the identical menu bar with and
  without a 15 pt font produces a byte-identical window height (Tk 625×90 both
  ways). wx's `MenuBar.SetFont()` exists and *returns True* while changing
  nothing — the frame height is 250 px before and after.
* **Qt and Dear PyGui honour the font but draw their own menus.** Qt's default
  item padding is wider than Win32's and pushed the main window to 723 px against
  ij1's 609; a two-line stylesheet brings the client width to exactly **609**.

So Qt's divergence is *tunable* and Tk's/wx's is *permanent*. That asymmetry is
the single most decision-relevant finding here.

### Canvas: Qt wins by 5–10×, and Tk's cost is structural

Tk has no way to blit a numpy array to a Canvas. Every frame must round-trip
through `PIL.Image.resize` → `ImageTk.PhotoImage` → a new canvas image item, which
is where the 34 ms goes. It is not a tuning problem. Tk also keeps every
primitive as a **retained display-list item** — 176 live objects for one toolbar —
so repainting means delete-all-and-rebuild.

wx needs *two* drawing stacks: `wx.DC` for crisp 1 px GDI work and
`wx.GraphicsContext` (different API, float coords) for antialiasing. Qt does both
through one `QPainter`.

### Antialiasing: the toolbar at 4× is the discriminator

`shots/compare-toolbar.png`. ij1 draws the toolbar with `KEY_ANTIALIASING` **on**
(`Toolbar.java:293-294`), but Java2D's default `KEY_STROKE_CONTROL` is
`STROKE_NORMALIZE`, which snaps thin axis-aligned strokes to pixel centres. The
net ij1 look is therefore **crisp 1 px bevels with smoothed diagonal icon
strokes** — and only Qt can produce both in one pass. Tk and wx render everything
crisp (bevels right, icons too hard); Dear PyGui renders everything soft (icons
right, bevels wrong).

*Caveat:* that reading of `STROKE_NORMALIZE` is from the Java2D contract, not from
a running Fiji — there is no Fiji install on this machine. If it turns out ij1's
bevels are soft, the conclusion flips for the bevel half only, and Qt still wins
because it is the only candidate that can go either way.

### Dear PyGui is structurally disqualified

`shots/dpg-main.png` shows it plainly: one OS window titled "ImageJ" containing
*both* ij1 windows as child panels with Dear PyGui's own title bars and close
buttons, dark-themed, in a non-native monospace menu font. ij1 is many
independent top-level windows — Window ▸ Cascade / Tile, Put Behind, and the
per-image `CheckboxMenuItem` list all assume real OS windows. Dear PyGui has a
single viewport by design. Its GPU canvas is genuinely the fastest option, so if
canvas throughput ever becomes the binding constraint the right move is a
GPU-backed canvas *widget* inside a conventional toolkit, not this.

## Fidelity details reproduced (and worth keeping)

These were transcribed to source and are the parts worth lifting into real code:

* Toolbar bevel via `Toolbar.fill3DRect` with its **asymmetric** edge lines —
  left spans full height, top is inset both ends, bottom reaches one further
  right, right stops one short. `ij_spec._bevel`.
* All 12 built-in tool icons as literal vector op-lists from
  `Toolbar.drawButton` (`Toolbar.java:355-475`), including the 3-row red
  "more modes" triangle and the dropper's fg/bg swatch draw order.
* The 9 px dead gap at x 360–368 and the −21 px shift of custom slots.
* `initial_mag` — a 2048² image opens at **50%** on this desktop, titled
  ` (50%)`, because `setLocationAndSize` walks the zoom ladder down until the
  window fits (`>=` on height, `>` on width).
* `to_display` — 16-bit uses `256.0/(max-min+1)`, *not* `255/range`.
* `auto_range` — `ContrastAdjuster.autoAdjust`'s two-ended histogram walk,
  ignoring bins under `pixelCount/5000` and over `pixelCount/10`.
* `off_screen_x` truncating toward zero vs `off_screen_x2` using
  `floor(x+0.5)`; Python's `round()` is wrong for the latter.
* `adjust_source_rect`'s `w++` correction, without which a 1 px seam goes
  unpainted at the canvas edge.
* The info line as a painted band in the frame's top inset, **not** a widget.
* `image_size_string`'s asymmetric suffixes — `K` with no B, but `MB`/`GB`.

## Capture notes

Capturing on this box is awkward and the code reflects it. The desktop is
6400×2160 across three monitors with a browser permanently on top:

* `PrintWindow` returns solid black for **all four** toolkits here, GDI-backed
  ones included.
* PIL's `ImageGrab.grab(bbox, all_screens=True)` treats bbox as offsets from the
  *virtual desktop origin*, not absolute coordinates.
* Each toolkit needs its **own** always-on-top call (`Qt.WindowStaysOnTopHint`,
  Tk `-topmost`, `wx.STAY_ON_TOP`, `dpg.set_viewport_always_top`); an external
  `SetWindowPos` loses to other topmost windows.
* The documented `SetForegroundWindow` unlock — a synthetic ALT keypress —
  **deadlocks** any window with a real Win32 menu bar, because ALT activates the
  menu and parks the app in a modal loop. Removed.
* `shots.grab` therefore validates every capture against a signature colour and
  reports failure rather than saving a wrong window. It caught two bad captures
  during this work that otherwise would have been reported as results.
