"""TRANSCRIPTION — ij/gui/Roi.java, the selection and its outline.

Two parts: the `Roi` value object ADR 0007 settled on, and the drawing the
canvas does with it.

**A Roi holds no reference to its image or canvas**, where ij1's holds three —
`imp`, `imageID` and `ic` (`Roi.java:91-94`) — because ij1's Roi draws itself and
reads `mag` and the canvas offset off itself to do it. Here the image owns the
Roi, the canvas turns image coordinates into screen ones, and `draw_roi` is
handed the result. That keeps the eleven Roi subclasses transcribable as pure
geometry and keeps the cycle out of the object graph.

**Eleven subclasses and eleven type constants are two different elevens, and
they agree by coincidence.** The constants are the `int` a `Roi` carries,
transcribed from `Roi.java:51-52` a few lines below; the subclasses are the
class hierarchy, six extending `Roi` directly and five through `PolygonRoi` or
`Line`. Neither count implies the other, and this file already records a case
where they do not line up: `is_area` below notes that `COMPOSITE` was *"bolted
on at 9 because `ShapeRoi` arrived later"* — a constant added after its class,
which is only possible because the two are maintained apart. So do not read one
number as evidence for the other.

The subclass figure said *"~40"* here and in seven other places until
[#152](https://github.com/aseeber/PyFiji/issues/152) counted it out of the jar.
Read it off `tools/class_census.py`, which is the census that owns it; this
sentence names it only because that tool lists this file as a site quoting it,
and goes red if the number moves and this line does not.
"""
import itertools
import math
import struct
from dataclasses import dataclass, field, replace

import numpy as np

from pyfiji.ij1 import blitter, prefs
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.painter import Painter

# Roi.java:51-52 — the type constants, all eleven on two lines. (This comment used
# to cite `:63-74`, which is `bounds` and `cornerDiameter`; corrected by #54.)
#
# It also used to carry only the two that are *drawn*, saying "the rest of the eleven
# arrive with the tools that make them". #54 is the other way in: `roi_decoder` reads
# a type off a TIFF tag rather than from a tool, so it needs the whole table, and the
# table belongs here rather than beside the decoder because these are the numbers
# `ovlStr` and every future canvas share.
#
# **Not the same numbering the file format uses.** `RoiDecoder` has its own, and three
# values collide with a different meaning — see `roi_decoder.STORED_RECT`.
RECTANGLE = 0
OVAL = 1
POLYGON = 2
FREEROI = 3
TRACED_ROI = 4
LINE = 5
POLYLINE = 6
FREELINE = 7
ANGLE = 8
COMPOSITE = 9
POINT = 10

# Roi.java:50 — `public static final int CONSTRUCTING=0, MOVING=1, RESIZING=2,
#                    NORMAL=3, MOVING_HANDLE=4; // States`
#
# A *different* five-value space from the eleven types above, and the two are easy to
# confuse because both are small ints on a Roi: `CONSTRUCTING` is 0 and so is
# `RECTANGLE`. Measured off the running instance rather than read
# (`docs/wayfinder/roi-popup-env.tsv`), because a transcription that swapped two of these
# would silently change which arm of `image_canvas.popup_for` a click takes.
#
# The state a Roi is *born* in depends on which constructor made it, which is the whole
# reason `image_canvas.popup_for` can distinguish a finished polygon from one still being
# clicked out: `Roi(x,y,w,h)` sets NORMAL (`:163`) and `Roi(sx,sy,imp)` — the one a drag
# uses — sets CONSTRUCTING (`:215`). Both measured, 3 and 0.
CONSTRUCTING = 0
MOVING = 1
RESIZING = 2
NORMAL = 3
MOVING_HANDLE = 4

# `Roi.java:54` — `public static final int NOT_PASTING = -1;`
#
# **A fourth small-int space, and the only one whose values are not an enumeration**: it is
# `pasteMode`'s space with one sentinel bolted on. `getPasteMode` below answers either a
# `Blitter` transfer mode (0..14) or this, so `-1` has to be outside `Blitter`'s range and
# is; the two ij1 readers are `ImagePlus.trimProcessor` (`ImagePlus.java:1000`) and
# `ImagePlus.draw(int,int,int,int)` (`:296`), both of which ask only *"is a paste in
# progress"* and neither of which looks at the mode it gets back.
#
# Arrived with [#642](https://github.com/aseeber/PyFiji/issues/642), which is the ticket
# that gave a `Roi` a `clipboard` to answer the question about.
NOT_PASTING = -1

# `Roi.java:55-56` — `public static final int FERET_ARRAYSIZE = 16;` and
# `public static final int FERET_ARRAY_POINTOFFSET = 8;`.
FERET_ARRAYSIZE = 16
FERET_ARRAY_POINTOFFSET = 8

# `ij.gui.RoiListener`'s six transition ids, RoiListener.java:9-14. **A third small-int
# space on a `Roi`, after the eleven types and the five states above**, and the one most
# worth keeping apart from `MOVING`: `MOVING` is 1 as a *state* and `MOVED` is 2 as an
# *event*, so a transcription that reused one for the other would be wrong by one at the
# only site that reads both (`Roi.handleMouseDrag:1298`, `state==MOVING?MOVED:MODIFIED`).
# The names a listener prints are `event_listener.ROI_EVENT_NAMES`, which is keyed on these.
CREATED = 1
MOVED = 2
MODIFIED = 3
EXTENDED = 4
COMPLETED = 5
DELETED = 6

#: `Roi.listeners` (`Roi.java:75`), `private static Vector` — the `RoiListener` registry,
#: shared by every selection in the application, which is why `notify_listeners` below is an
#: *instance* method over a module global: ij1's is an instance method over a `static`, and
#: the listener is handed `roi.imp` rather than the roi, so one registry hears about all of
#: them.
_listeners: list = []

# Roi.java:71 — `protected static Color ROIColor =
#                    Prefs.getColor(Prefs.ROICOLOR, Color.yellow);`
# (`:72` until #302, which read the line while building the setter below. `:72` is
# `pasteMode`, and `prefs.ROICOLOR`'s own `load` had `:71` right all along.)
# A *preference* with yellow as its default, and one that genuinely persists:
# live load through Prefs.getColor (Prefs.java:809) and live save at
# Prefs.java:499. Read through the registry rather than hard-coded, so the seam
# is where it will be needed; `prefs` reads no file yet, so the value is still
# the default — which the team's own install keeps (roicolor=#FFFF00).
#
# Note ij1 reads it in a *static initialiser*, so a change to the *file* mid-session
# does not reach the field and a Fiji already running keeps the colour it launched
# with. That is ij1's behaviour, not an accident to fix.
#
# **A change to the field is the other direction and it does reach every ROI.**
# `Roi.java:1302` picks `ROIColor` up at *draw* time — `strokeColor!=null?strokeColor:
# ROIColor` — so `Roi.setColor` below repaints selections that already exist, and
# `prefs.ROICOLOR`'s own note has said so since the key was written. The sentence above
# used to read "a mid-session change does not reach ROIs already made", which is true of
# the file and false of the field; #302 is the ticket that built the setter and had to
# tell the two apart.
#
# Static, solid, 1 px. ij1 has NO "marching ants": there is no dash pattern and
# no timer anywhere in Roi's drawing path, so animating the outline would itself
# be the fidelity bug. This is trap #1 in the UI inventory.
ROI_COLOR = prefs.get(prefs.ROICOLOR)

# ---------------------------------------------------------------------------
# The statics `Edit ▸ Options ▸ Roi Defaults...` writes — Roi.java:77-83
# ---------------------------------------------------------------------------
# Six module globals where ij1 has six private statics, and `ROI_COLOR` above is the
# seventh. `roi_defaults_dialog` (#302) reads five of the seven before it builds anything
# — every one but `group_color`, which only `set_default_group` writes and only ij1's
# constructors read — and **nothing that runs writes any of them**: that row refuses on the
# dialog's geometry, so what is here is the *state* half of a class whose writer is named
# rather than built.
#
# `defaultGroup` and `defaultStrokeWidth` have no reader in PyFiji at all, and that is
# recorded rather than hidden. In ij1 both are read by the two `Roi` constructors
# (`:171,177-179` and `:225,233-235`) to give a new selection its group, its group colour
# and its stroke width; PyFiji's `Roi` is a dataclass with a `stroke_width` and **no
# `group` field**, so the group has nowhere to land yet. `options.py`'s ruling is the
# precedent and the reason this is the faithful arrangement: *"writing the value ij1
# writes is the row's job, and having a reader for it is the other row's job. A row that
# refused to store a setting because nothing consumed it would be less faithful, not
# more."*

#: `Roi.defaultGroup` (`:77`) — "zero is no specific group", ij1's own comment.
default_group: int = 0

#: `Roi.groupColor` (`:78`), which `setDefaultGroup` recomputes and the constructors read.
#: `None` is ij1's — an uninitialised `Color` static — and it is what a session that has
#: never opened the dialog has.
group_color: tuple[int, int, int] | None = None

#: `Roi.glasbeyLut` (`:79`) — the palette `getGroupColor` reads group colours out of,
#: loaded once per session and cached in a static (`Roi.java:1904`). `None` is ij1's
#: uninitialised static, and tests reset this attribute to get the load back.
_glasbey_lut = None

#: `Roi.defaultStrokeWidth` (`:79`). A `double`, and 0.0 rather than 1.0: `defaultStrokeWidth()`
#: at `:1386-1390` is the one that substitutes a width, not this field.
default_stroke_width: float = 0.0

#: `Roi.lineWidth` (`Roi.java:73`), `protected static int lineWidth = 1` — **the default width
#: of a *line* selection**, which is a different question from `default_stroke_width` above and
#: is stored on a different field for a reason worth stating: its two public accessors are
#: `ij.gui.Line.getWidth`/`setWidth` (`Line.java:605-626`), **static methods on the subclass**.
#: So the storage is `Roi`'s and the interface is `Line`'s, which is why
#: `set_default_stroke_width` below cannot assign it and has to go through `ij1/line.py` — a
#: subclass's static method is the only public writer of its superclass's protected field.
#:
#: Read by `Roi.java:1172`'s clip-rect widening and by both `Line` constructors (`:37`, `:64`),
#: and written only through `line.set_width`. Arrived with
#: [#406](https://github.com/aseeber/PyFiji/issues/406), whose row is the one widget in ij1
#: that moves it.
line_width: int = 1

#: `Roi.pasteMode` (`Roi.java:72`), `protected static int pasteMode = Blitter.COPY` — the
#: transfer mode `Edit ▸ Paste` blits with, and the one field `Edit ▸ Paste Control...`
#: exists to write. Declared one line above `line_width` in ij1 and one line above it here,
#: because the two are the same shape read twice: an application-wide selection default whose
#: storage is `Roi`'s and whose interface is somewhere else.
#:
#: **Write-only until [#527](https://github.com/aseeber/PyFiji/issues/527), and it was
#: `options.py`'s ruling for the fourth time in this file** — *"writing the value ij1 writes
#: is the row's job, and having a reader for it is the other row's job"*. ij1's two readers
#: are `Roi.endPaste` (`:1762`) and `ImagePlus.paste` (`ImagePlus.java:2972`), both on the
#: clipboard path. The second is now built: `get_current_paste_mode` below is called from
#: `ImagePlus.paste`'s macro arm and the value reaches `image_processor.copy_bits`, so
#: `Edit ▸ Paste Control...`'s fourteen choices became fourteen different pastes in one
#: ticket. **The first arrived at [#642](https://github.com/aseeber/PyFiji/issues/642)**,
#: which built `Roi.update_paste` — so this static now has two readers in this tree as it has
#: two in ij1, and the clipboard path it was written for is the live one rather than the
#: named one.
#:
#: That makes this the **other** row's job getting done, which is the half of `options.py`'s
#: ruling nothing in this file had yet recorded. The ruling is cited twice here — at the
#: `defaultGroup`/`defaultStrokeWidth` block above and in this comment — and both citations
#: were written to excuse a static with no PyFiji reader; this is the first of them to stop
#: needing the excuse. The other block's two fields still have none.
#:
#: Spelled as `blitter.COPY` rather than as `0` because `Roi.java:72` spells it that way and
#: because the number is load-bearing: `Blitter`'s fifteen values are the `switch` labels of
#: four blitters, not an enumeration of convenience (`ij1/blitter.py`).
paste_mode: int = blitter.COPY

#: `Roi.groupNamesString` (`:81`) — the whole of the 255 group names as one comma-delimited
#: string, read from the preference **at class load**, which is what this module-level call
#: is. `prefs.GROUP_NAMES` carries the citations and the note that the team's file has no
#: such line, so this is `None` on this desktop.
group_names_string = prefs.get(prefs.GROUP_NAMES)

#: `Roi.groupNames` (`:82`) — the same names split, built lazily by `get_group_name` and
#: **thrown away** by `save_group_names`. Two representations of one fact, and which one is
#: live is the whole of `get_group_names`' behaviour.
group_names: list[str] | None = None

#: `Roi.groupNamesChanged` (`:83`). Read by `get_group_names` and cleared there.
group_names_changed = False

#: `Roi.java:59`'s modification states for Shift/Alt selection combine (`Roi.update`).
NO_MODS = 0
ADD_TO_ROI = 1
SUBTRACT_FROM_ROI = 2

#: `Roi.previousRoi` (`Roi.java:86`) — **one slot for the whole application**, which is
#: `undo.py`'s shape and not a coincidence: both are ij1 statics that survive switching
#: windows, and `undo.py`'s own docstring warns that `Undo.ROI` and this are *"easy to
#: conflate; #33's own text did"*. They are different mechanisms. `Undo.setup(Undo.ROI,…)`
#: arms `Edit ▸ Undo`; this arms `Edit ▸ Selection ▸ Restore Selection`, and a row can do
#: one, the other, or both — `ij.plugin.RoiScaler.run` does both (`:35`, `:38`) and
#: `ij.plugin.RoiEnlarger.run` does only this one (`:38`).
#:
#: **Written since [#314](https://github.com/aseeber/PyFiji/issues/314) and still read by
#: nothing**, which is `options.py`'s ruling applied for the third time in this file:
#: *writing the value ij1 writes is the row's job, and having a reader for it is the other
#: row's job*. The reader is `Restore Selection`, which is `ij.plugin.Selection`'s ticket
#: and not this one — and it reads through a **third** class: `Selection.run:48-49`
#: delegates to `ImagePlus.restoreRoi` (`ImagePlus.java:2261-2283`), which is where the
#: `getPreviousRoi` call and the will-it-fit test live.
previous_roi = None


def add_roi_listener(listener):
    """`Roi.addRoiListener(RoiListener)`, Roi.java:2920-2922.

        listeners.addElement(listener);

    `static` in ij1 and module-level here for `previous_roi`'s reason: one registry for the
    application, so a listener registered before any selection exists hears about every
    selection made afterwards — which is what `Monitor Events...` needs, since it subscribes
    at click time and the user draws later.
    """
    _listeners.append(listener)                                      # :2921


def remove_roi_listener(listener):
    """`Roi.removeRoiListener(RoiListener)`, Roi.java:2924-2926.

        listeners.removeElement(listener);

    The membership test is `Vector.removeElement`'s `false`-on-absent; `ij.Ij
    .remove_event_listener` carries the argument for all four registries.
    """
    if listener in _listeners:                                       # Vector.removeElement
        _listeners.remove(listener)                                  # :2925


def get_roi_listeners():
    """`Roi.getListeners()`, Roi.java:2928-2930 — `return listeners`, the live `Vector`.

    Named `get_roi_listeners` and not `get_listeners` because `image_plus.get_listeners` is
    the `ImageListener` one and the two are module-level functions in a port where ij1 has
    two same-named statics on two classes. #195's overload rule is about one class's
    methods; this is the cross-class case `silent_arms.RULED` records, and the rename is
    stated rather than silent so a reader of `ImagePlus.getListeners` finds its twin.
    """
    return _listeners                                                # :2929


def set_previous_roi(roi):
    """`Roi.setPreviousRoi(Roi)`, Roi.java:2701-2708 — **it clones, and it un-attaches.**

        if (roi!=null) {
            previousRoi = (Roi)roi.clone();
            previousRoi.setImage(null);
        } else
            previousRoi = null;

    The clone is the whole point: `RoiScaler.run:36` hands over a clone it made itself and
    `RoiEnlarger.run:38` hands over the live selection, so without one of the two copies
    the enlarger's saved selection would be the object the image is still holding — and
    ij1's own `Roi.setLocation` mutates in place. Two callers, two different assumptions,
    and this line is why both are safe.

    `setImage(null)` has **no counterpart here** and does not need one: ADR 0007 §6 gives
    `Roi` no reference to an `ImagePlus` at all, so the field ij1 is clearing does not
    exist. Said rather than skipped, because the clearing is not decoration in ij1 — a
    saved selection holding its image would keep a closed window's `ImagePlus` alive for
    the rest of the session.
    """
    global previous_roi
    previous_roi = roi.clone() if roi is not None else None       # :2703-2707


def get_previous_roi():
    """`Roi.getPreviousRoi()`, Roi.java:2710-2713 — the field, uncloned.

    So the caller gets the object in the slot, and `ImagePlus.restoreRoi:2268-2274` relies
    on that: it clones what it reads before installing it, which is what lets *Restore
    Selection* be pressed twice and get the same selection both times.
    """
    return previous_roi                                           # :2712


def get_color():
    """`Roi.getColor()`, Roi.java:1949-1951 — `return ROIColor`."""
    return ROI_COLOR


def set_color(c):
    """`Roi.setColor(Color)`, Roi.java:1937-1943 — `ROIColor = c`, and one line of ij1.

    ~~**Reaches every selection and neither of the two toolbar icons that show the same
    colour**~~ — it reached neither from
    [#302](https://github.com/aseeber/PyFiji/issues/302) to
    [#539](https://github.com/aseeber/PyFiji/issues/539), because `ij1/toolbar.py` did
    `from pyfiji.ij1.roi import ROI_COLOR` at import and resolved the value *into* its op
    tables there — `TOOL_ICONS[7]`'s `("C", ROI_COLOR)` for the wand, and `_point_ops`,
    which builds both point icons — so a rebind here could not move them and repainting
    drew the colour the process launched with.

    That is exactly the pair `RoiDefaultsDialog.java:50-51` repaints
    (`Toolbar.repaintTool(Toolbar.POINT)`, `(WAND)`). The prediction this docstring carried
    — *"the op vocabulary already has the shape a fix would take ... what is wanted is
    `("C", "ROI")` beside them plus a repaint hook, and not a rebuild of the tables"* —
    **paid out exactly as written**: #539 is three tuples and a listener, and the only thing
    it added to the prediction is that `ui/toolbar.py`'s whole-strip `paintEvent` was never
    in the way, because Qt clips a paint to the region it schedules.

    `tests/test_roi_defaults.py` measured the divergence in both directions rather than
    asserting it was harmless, which is what let the fix be graded against the same test.

    The readers this *does* reach all resolve the global at call time: `Roi.color`
    (`:1302`'s fallback), `draw_roi`, and `overlay_commands`' `Add Selection...`.
    """
    global ROI_COLOR
    ROI_COLOR = c                                                # :1942


def get_default_stroke_width():
    """`Roi.getDefaultStrokeWidth()`, Roi.java:1786-1788."""
    return default_stroke_width


def set_default_stroke_width(width):
    """`Roi.setDefaultStrokeWidth(double)`, Roi.java:1791-1796 — three statements, and the
    two PyFiji cannot make are both unreachable from the identity arm.

    **`Line.setWidth(1)` for a width above 1 (`:1793-1794`) is transcribed as of
    [#406](https://github.com/aseeber/PyFiji/issues/406)**, and what it replaced was a named
    absence that had been reasoned rather than read: *"PyFiji has no `ij.gui.Line` class — a
    line is a `Roi` with `type == LINE` — so `Line.lineWidth` and `Line.widthChanged`
    (`Line.java`'s statics …) do not exist here."* Half of that is wrong at the source.
    `lineWidth` is **not** `Line`'s static — it is `Roi.java:73`, this class's own protected
    field, and `Line` contributes only the two accessors and `widthChanged` (`Line.java:21`).
    So the absence was never the field; it was the two methods, and #406 built them
    (`ij1/line.py`) because `Image ▸ Adjust ▸ Line Width... ` is the widget that writes them.

    The arm stays **unreachable from the one row that calls this**, which is why the
    correction changes no cell: ij1 caps this field at 0 from below and only a value *above
    1* takes the branch, so a dialog accepted at its own default of 0 never reaches it.
    `docs/wayfinder/empty-cells.tsv`'s ruling for the row is that arm, and it is unmoved.
    What did move is that a value above 1 now really does reset the line width, so the arm is
    a *dormant* transcription rather than a missing one.

    `resetDefaultHandleSize()` (`:1795`) is a **memo clear that cannot change an answer**,
    which is why nothing here models `defaultHandleSize`. `getDefaultHandleSize`
    (`:1414-1431`) derives its size from `Prefs.getGuiScale()` **only** — the local
    `defaultWidth` starts at 1.0 and is overwritten from the scale, never from this field —
    so with ADR 0001 pinning `gui.scale` at 1.0 the recomputation returns 7 every time.
    ij1's other caller of the same clear is `Prefs.setGuiScale` (`Prefs.java:731`), which is
    the one that can move it, and `handle_size_for`'s docstring already says 7 is pinned.
    """
    from pyfiji.ij1 import line  # imports this module; see line.py

    global default_stroke_width
    default_stroke_width = 0.0 if width < 0.0 else float(width)   # :1792
    if default_stroke_width > 1:                                  # :1793
        line.set_width(1)                                         # :1794


def get_default_group():
    """`Roi.getDefaultGroup()`, Roi.java:1799-1801."""
    return default_group


def set_default_group(group):
    """`Roi.setDefaultGroup(int)`, Roi.java:1810-1815 — and it sets a *colour* too.

    ij1's own javadoc: *"Sets the group value assigned to newly created ROIs, and also sets
    the default ROI color to the group color."* Two fields from one argument, which is why
    `group_color` exists here at all.

    Raises `ValueError` where ij1 raises `IllegalArgumentException` (`:1811-1812`) — the
    range is 0..255 inclusive, and it is *not* the range `get_group_name` answers `None`
    outside of: that one starts at 1, thirteen lines away in the same class, and the
    difference is what makes group 0 nameable-by-default and unnameable-in-fact.
    """
    global default_group, group_color
    if group < 0 or group > 255:                                 # :1811
        raise ValueError(f"Invalid group: {group}")              # :1812
    default_group = group                                        # :1813
    group_color = get_group_color(group)                         # :1814


POINT_TYPES = ("Hybrid", "Cross", "Dot", "Circle")                # PointRoi.java:24
POINT_SIZES = ("Tiny", "Small", "Medium", "Large", "Extra Large", "XXL", "XXXL")  # :23
POINTWISE_POSITION = -2                                           # PointRoi.java:27


def get_group_color(group):
    """`Roi.getGroupColor(int)`, Roi.java:1900-1918 — the ROI colour for group 0 and the
    **Glasbey LUT** for every other group.

    Group 0 is `ROIColor` and needs nothing (`:1902`). Above 0, ij1 reads
    `IJ.getDir("luts") + "Glasbey.lut"` through `LutLoader.openLut("noerror:" + path)`,
    caches the result in a static, retries the lower-case spelling, and logs *"LUT not
    found"* if both miss — then takes `glasbeyLut.getRGB(group)` as the colour.

    **The branch is built as of this ticket**, on the two halves
    [#372](https://github.com/aseeber/PyFiji/issues/372) and #70 left here:
    `lut_loader.open_lut` reads the file (the `noerror:` prefix included, and its silence
    on a missing one is `test_a_missing_lut_file_is_silent_because_noerror_covers_that_arm`)
    and `ij.get_directory("luts")` answers the directory. What this adds is ij1's other
    three lines — the module-level cache `_glasbey_lut` where ij1 has a `static`, the
    lower-case retry, and the `IJ.log("LUT not found: ...")` when both spellings miss.

    **Where the palette comes from is still the install, not this repository**, which is
    why nothing here invents a colour: with no `luts/Glasbey.lut` on the machine both
    `open_lut` calls answer `None`, the log line goes out, and the answer falls back to
    `ROI_COLOR` exactly as `:1902` left it. That is the arm the tests drive; a test that
    wants a palette supplies one by setting `_glasbey_lut`, so no assertion in this tree
    reads a number out of somebody's `Fiji.app/luts/` (ADR 0017).

    `getRGB(group)` is `glasbeyLut`'s entry `group`, returned as the `(r, g, b)` triple
    every other colour in this module is stored as (`ROI_COLOR`, `stroke_color`). A
    palette shorter than `group+1` entries cannot index — ij1's `IndexColorModel` is
    always 256 entries and `lut_loader` pads to `SIZE` — so a short one falls back rather
    than raising.

    Called from `set_default_group` (`:1814`) and from the instance `set_group` (`:1892`).
    """
    color = ROI_COLOR                                            # :1902
    global _glasbey_lut
    if group > 0:                                                # :1903
        from pyfiji.ij1 import ij as ij_module, lut_loader
        from pyfiji.ij1.ij import IJ

        if _glasbey_lut is None:                                 # :1904
            path = (ij_module.get_directory("luts") or "") + "Glasbey.lut"   # :1905
            _glasbey_lut = lut_loader.open_lut("noerror:" + path)            # :1906
            if _glasbey_lut is None:                             # :1907
                path = (ij_module.get_directory("luts") or "") + "glasbey.lut"  # :1908
                _glasbey_lut = lut_loader.open_lut("noerror:" + path)        # :1909
            if _glasbey_lut is None:                             # :1911
                IJ.log("LUT not found: " + path)                 # :1912
        if _glasbey_lut is not None:                             # :1914
            palette = _glasbey_lut.palette
            if group < len(palette):
                entry = palette[group]                           # :1915
                color = (int(entry[0]), int(entry[1]), int(entry[2]))
    return color                                                 # :1917


def get_current_paste_mode():
    """`Roi.getCurrentPasteMode()`, Roi.java:2300-2303 — `return pasteMode`, the static one.

    **Not `getPasteMode()`** (`:2293-2298`), which is the *instance* method and answers
    `NOT_PASTING` when the selection holds no clipboard. That one carried this function's
    account of its own absence for 115 issue numbers — *"PyFiji has no `startPaste` to park
    one"* — and [#642](https://github.com/aseeber/PyFiji/issues/642) built both, so the pair
    is `Roi.get_paste_mode` above and this function below it, exactly as ij1 declares them
    seven lines apart. The split the sentence predicted held: the static was transcribable
    the day `Edit ▸ Paste`'s macro arm landed and the instance one waited on the **clicked**
    arm, which is `Roi.start_paste`.

    That sentence used to say *"PyFiji has no `Edit ▸ Paste`"*, and
    [#527](https://github.com/aseeber/PyFiji/issues/527) narrowed it rather than deleting
    it: ij1's two callers of this function are `ImagePlus.paste` (`ImagePlus.java:2972`) and
    `ij.macro.Functions` (`:2940`), and the first one is now a live caller here. So this
    stopped being a reader with no reader of its own, and the value it hands back reaches
    `image_processor.copy_bits` — which is why `blitter`'s `SHORT_REFUSED`,
    `FLOAT_REFUSED` and `COLOR_REFUSED` became reachable at run time in the same ticket.
    """
    return paste_mode                                            # :2302


def set_paste_mode(transfer_mode):
    """`Roi.setPasteMode(int)`, Roi.java:2162-2169 — and **the guard is the finding.**

        public static void setPasteMode(int transferMode) {
            if (transferMode==pasteMode) return;
            pasteMode = transferMode;
            ImagePlus imp = WindowManager.getCurrentImage();
            if (imp!=null)
                imp.updateAndDraw();
        }

    `:2163`'s early return is not an optimisation, it is what makes
    `PasteController.java:46`'s `Roi.setPasteMode(Blitter.COPY)` **do nothing on the first
    open of that window and something on every later one**: the field starts at
    `Blitter.COPY`, so the constructor's one model statement is dead in a fresh session and
    live once a user has picked *Blend* and closed the window. `ij1/paste_controller.py`'s
    `run` is where that is asserted, and it is the one behaviour of that row a test can see
    without a screen.

    The redraw is ij1 repainting a paste that is already in progress under a new transfer
    mode — `ImageCanvas.paint` blits through `Roi.endPaste`'s `pasteMode` — so with no
    clipboard in this port it repaints an image that looks the same. Transcribed anyway:
    `imp.update_and_draw()` is a real call with a real cost, and skipping it because the
    pixels happen not to move would be this module deciding a row's observable.

    Takes no `Blitter` validation because ij1 takes none: any `int` lands in the field and
    the four blitters' `switch` statements fall through to their `default` arms.
    """
    global paste_mode

    if transfer_mode == paste_mode:                              # :2163
        return
    paste_mode = transfer_mode                                   # :2164
    imp = WindowManager.current_image                            # :2165
    if imp is not None:                                          # :2166
        imp.update_and_draw()                                    # :2167


def get_group_name(group_number):
    """`Roi.getGroupName(int)`, Roi.java:1823-1836 — five ways to answer `None`.

    The **1-based** index is the trap: names are stored `groupNames[groupNumber-1]`
    (`:1832`), so group 1 is entry 0 and group 0 has no entry at all — it is rejected by
    the range test at `:1824`, which is `<1`, not `<0`. An empty string is `None` too
    (`:1835`), so a group whose name was cleared reads exactly like one that never had one.

    Splits `groupNamesString` on the way past (`:1828-1829`) and leaves the list in
    `group_names`, which is what makes this a *lazy* reader rather than a pure one.
    """
    global group_names
    if group_number < 1 or group_number > 255:                   # :1824-1825
        return None
    if group_names is None and group_names_string is None:       # :1826-1827
        return None
    if group_names is None:                                      # :1828
        group_names = group_names_string.split(",")              # :1829
    if group_number > len(group_names):                          # :1830-1831
        return None
    name = group_names[group_number - 1]                         # :1832
    if name is None:                                             # :1833-1834
        return None
    return name if len(name) > 0 else None                       # :1835


def set_group_name(group_number, name):
    """`Roi.setGroupName(int, String)`, Roi.java:1838-1854 — the **only** thing that sets
    `groupNamesChanged` true, and therefore the only way `get_group_names` ever flushes.

    (`save_group_names` has a second caller that needs no flag at all —
    `RoiDefaultsDialog:41`, guarded by that class's own `nameChanges`. So the flag gates the
    *getter's* save and not the save.)

    Three ways to get a list, in ij1's order: allocate `groupNumber` empty slots when
    neither representation exists (`:1841-1842`), split the string when only that exists
    (`:1843-1844`), and grow a short list to fit (`:1845-1850`). The grow keeps the old
    entries and leaves the new tail `None`, which `save_group_names` writes as `""`.

    Out of range is a **silent return** (`:1839-1840`) where `set_default_group` raises —
    two range tests on the same 1..255 in the same class, one throwing and one not. Group 0
    is out of range here, so *"0 = no group"* can never be stored as a name.

    Reached from `RoiDefaultsDialog:65`, which is below that row's refusal — so this is the
    arm `docs/wayfinder/empty-cells.tsv` asks somebody to re-drive (*"drive the row with
    `group=1 name=foo` and assert prefs reads `+group.names=...`"*), and PyFiji can now walk
    it from a test even though the row cannot.
    """
    global group_names, group_names_changed
    if group_number < 1 or group_number > 255:                   # :1839-1840
        return
    if group_names_string is None and group_names is None:       # :1841
        group_names = [None] * group_number                      # :1842
    if group_names is None:                                      # :1843
        group_names = group_names_string.split(",")              # :1844
    if group_number > len(group_names):                          # :1845-1850
        group_names = group_names + [None] * (group_number - len(group_names))
    group_names[group_number - 1] = name                         # :1852
    group_names_changed = True                                   # :1853


def save_group_names():
    """`Roi.saveGroupNames()`, Roi.java:1856-1871 — the one write in this class that
    reaches a preference, and it **discards the list**.

    `groupNames = null` at `:1869` is not tidying: it is what makes `get_group_name` split
    the string again on the next read, so the string is the truth after a save and the list
    is the truth before one. A `None` entry is written as `""` (`:1861-1863`), which
    `get_group_name` then reads back as `None` — the round trip is lossy in name only.

    `prefs.set` is session-scoped (ADR 0011 rules writing the file out), so PyFiji's half of
    `Prefs.set(NAMES_KEY, ...)` is the value being in force for this session and not on
    disk. `prefs.GROUP_NAMES` is the key and carries that whole argument.
    """
    global group_names_string, group_names
    if group_names is None:                                      # :1857-1858
        return
    group_names_string = ",".join(                               # :1859-1868
        "" if name is None else name for name in group_names)
    group_names = None                                           # :1869
    prefs.set(prefs.GROUP_NAMES, group_names_string)             # :1870


def get_group_names():
    """`Roi.getGroupNames()`, Roi.java:1874-1879 — a getter that **saves**.

    If a name changed and the list is still live it calls `save_group_names` first
    (`:1875-1876`), so asking for the names is what flushes them to the preference — and
    the flag is cleared whether or not that happened (`:1877`). `RoiDefaultsDialog:16`
    calls this to snapshot the names before showing its dialog, which means the snapshot
    itself can write.
    """
    global group_names_changed
    if group_names_changed and group_names is not None:          # :1875
        save_group_names()                                       # :1876
    group_names_changed = False                                  # :1877
    return group_names_string                                    # :1878


def set_group_names(names):
    """`Roi.setGroupNames(String)`, Roi.java:1882-1885 — the string, and **`groupNames =
    null`** so the next read re-splits it. `RoiDefaultsDialog:34`'s undo on Cancel."""
    global group_names_string, group_names
    group_names_string = names                                   # :1883
    group_names = None                                           # :1884


@dataclass
class Roi:
    """A selection: geometry, appearance, and which plane it belongs to.

    **Coordinates are integer image pixels, never calibrated** — calibration is
    applied at measurement time only. `Roi.java:30-45` pins two *different*
    conventions in the one class, and they are half a pixel apart:

      * **area ROIs** — an integer coordinate is the **top-left corner** of that
        pixel, so pixel (0,0) is the rectangle spanned by (0,0) and (1,1);
      * **line and point ROIs** — an integer coordinate is the **pixel centre**,
        so a line from (0,0) to (1,0) runs through the middle of both pixels.

    `bounds` carries subpixel resolution where a type supports it; rectangles
    and non-rotated ovals do not support it at all (`Roi.java:45-46`). One dead
    preference sits here: `Prefs.subpixelResolution` "has no effect any more"
    since 1.52t, so a PyFiji that read it would be reproducing a setting ij1
    ignores — `CONTEXT.md`'s tenth caution.

    `channel`/`slice`/`frame` are ij1's (`Roi.java:117`), one-based, and are how
    an *overlay* Roi knows which plane to appear on. Zero means "every plane",
    which is what a Roi made without a position gets.

    `xs`/`ys` are the polygon family's vertices, absolute image pixels, and empty
    for every other type — #54, which is what first needed them. For those types
    `x`/`y`/`width`/`height` are **derived** from these rather than stored beside
    them: `PolygonRoi` builds a `java.awt.Polygon` and takes its bounds
    (`PolygonRoi.java:570-575`), so the vertices are the truth and the box is a
    summary of them.
    """
    x: int = 0
    y: int = 0
    width: int = 0
    height: int = 0
    type: int = RECTANGLE
    bounds: tuple[float, float, float, float] | None = None
    channel: int = 0
    slice: int = 0
    frame: int = 0
    name: str | None = None
    stroke_color: tuple[int, int, int] | None = None
    fill_color: tuple[int, int, int] | None = None
    xs: tuple[int, ...] = ()
    ys: tuple[int, ...] = ()
    #: `Roi.state` (`Roi.java:50`), one of the five constants above. **Not a type** — see
    #: the comment on them.
    #:
    #: Here because two of `handlePopupMenu`'s four arms read it (#104), and it is the
    #: field that says whether a selection is *finished*. What PyFiji's canvas can put in
    #: it is `NORMAL` and nothing else: `ui/canvas.py` builds its selection from a
    #: finished drag, so `CONSTRUCTING` and `MOVING_HANDLE` are reachable through
    #: `image_canvas.popup_for`'s and `long_click_outcome`'s own parameters and not from a
    #: gesture. That is a narrower claim than *"the arm is dead"* — the rule is asserted
    #: over every state, the wiring can only supply one — and saying which half is which
    #: is the point (`CONTEXT.md`'s twelfth caution).
    state: int = NORMAL
    #: `Roi.java:116`'s `private int position` — a **flat stack index**, and it is a
    #: *fourth* position field beside `channel`/`slice`/`frame` above.
    #:
    #: **ADR 0007 §6's account of this is incomplete and #94 is where it showed.** It says
    #: an overlay Roi "carries its own one-based `channel`/`slice`/`frame`, zero meaning
    #: every plane", which is three of the four. `Overlay.crop(int,int)` reads **only**
    #: `getPosition()` and `Overlay.crop(c,z,t)` reads **only** the triple
    #: (`Overlay.java:246-289`), so an overlay whose ROIs use different kinds is the one
    #: input that tells the two overloads apart — and with three fields the flat overload
    #: had nothing to read.
    #:
    #: **The two kinds are mutually exclusive**, enforced by the setters rather than by the
    #: type: `setPosition(n)` zeroes the triple (`:2200-2205`) and `setPosition(c,z,t)`
    #: zeroes this (`:2221-2230`). `set_position` below is both.
    position: int = 0
    #: `Roi.java:118`'s `protected boolean hyperstackPosition`, set by `setPosition(c,z,t)`
    #: and cleared by `setPosition(n)`. It is not decoration: `z_position()` reads
    #: `position` **only** when `slice == 0` **and** this is false, so a ROI given
    #: `setPosition(0,0,0)` reports Z as 0 where an untouched one reports its flat index.
    hyperstack_position: bool = False

    # -- what the file format carries and #60 had no writer for (#123) ---------
    #
    # These five arrived with `roi_encoder`, and every one of them is a field the
    # *decoder* was already reading past. A writer cannot round-trip what the reader
    # discarded, so #123's "round-trip against the decoder" is what turned each of
    # them from a byte in a blob into a field here.

    #: `Roi.java:120`'s `private int cornerDiameter`, the rounded rectangle's arc size
    #: — written at `RoiEncoder.java:202-206`, read back at `RoiDecoder.java:242-244`.
    #:
    #: **#96 §3 said no such field was needed and the bytes disagree.** Its table
    #: records `roundedRectArcSize: 0` for all 199 of `_spotf_qc_image.tif`'s ROIs;
    #: `smFRETSpotFinder.getSpotOverlay` calls `Roi.<init>(DDDDI)` with `(int)(2*size)`
    #: as the fifth argument, so the value is **8**, and the `spotbox` row of
    #: `roi-encoder-reference.tsv` is ij1's own answer. See `docs/wayfinder/roi-encoder.md`.
    corner_diameter: int = 0
    #: `Roi.getStrokeWidth`, `:2112-2114` — and **zero means no stroke at all**, not a
    #: zero-width one: `getStroke()` returns null (`:2124-2129`) and `RoiEncoder` then
    #: writes 0.0 into header2 rather than the width. So this one field is both of
    #: ij1's two questions, which is why `roi_encoder` never asks a second one.
    stroke_width: float = 0.0
    #: `Roi.java:132`'s `private boolean scaleStrokeWidth`. Not decoration either:
    #: `setStrokeWidth(w)` sets it for any `w>0` (`:2076-2078`) and it becomes options
    #: bit 8192, so a blob written without it differs from ij1's in the options word
    #: while agreeing on the width.
    scale_stroke_width: bool = False
    #: `Roi.getGroup`, `:1818` — one **byte** at the end of header2, and ij1 gates
    #: reading it on `version>=228` (`RoiDecoder.java:388-389`).
    group: int = 0
    #: `Roi.getProperties`, `:2559` — header2's second variable-length tail, a
    #: `Properties`-style string (`"kind: spot\n"`). Written at
    #: `RoiEncoder.putProps` and read back at `RoiDecoder.java:530-531`.
    properties: str | None = None
    #: `Roi.java:121`'s `protected boolean subPixel`, reported by `subPixelResolution()`
    #: (`:2366-2368`) — **a separate field from `bounds`, exactly as ij1 has them.**
    #:
    #: It was implicit until #123 and could not stay so. `bounds` carries two different
    #: meanings keyed by type (the sub-pixel box for a rect or an oval, the endpoints for
    #: a line), and a **polygon** can be sub-pixel with no `bounds` at all — its float
    #: copy lives in a second coordinate array. So `bounds is not None` answers the
    #: question for two of the three families and silently says "no" for the third, which
    #: is how a spline-fitted polygon would have been re-encoded 32 bytes short.
    #:
    #: Every line reports `True` and no byte depends on it: `RoiEncoder.java:162`'s gate is
    #: `subPixelResolution() && (type==rect || type==oval)`, and a line fails the second half.
    #:
    #: **But not because `Line` sets this field**, which is what this comment said until
    #: [#450](https://github.com/aseeber/PyFiji/issues/450) and is the opposite of the
    #: mechanism: `Line`'s constructors reach the *integer* `Roi` one (`Line.java:33-42`) and
    #: never touch `subPixel`, so the field is `False` on every line ij1 builds and
    #: `Line.java:654-657` overrides the **reader** with a literal `return true`.
    #: `PointRoi.java:614-617` is the second such override. Read them through
    #: `sub_pixel_resolution` below and this field only where ij1 reads the field.
    sub_pixel: bool = False
    #: `RoiDecoder`'s subtype (`:93-98`), kept because two subtypes decode to an
    #: **inherited** runtime type and are otherwise indistinguishable from plain
    #: geometry — an `Arrow` reports `LINE` and a `TextRoi` reports `RECTANGLE`.
    #:
    #: Without it `roi_encoder` would re-encode a decoded arrow as a plain line and a
    #: decoded text ROI as a plain rectangle: a confident wrong answer of exactly the
    #: kind `roi_decoder`'s own docstring refuses to give. With it, both refuse by name.
    subtype: int = 0
    #: `Roi.java:110`'s `protected boolean wideLine`, set by `update_wide_line` below and by
    #: `Line.setStrokeWidth` (`Line.java:630-634`). Two readers in ij1 and PyFiji has one of
    #: them: `:2083`'s cap/join choice inside `getStroke()`, which `set_stroke_width` already
    #: names as absent (there is no `BasicStroke` here). The other is the field itself, which
    #: is what a later `Line.setStrokeWidth` tests, so keeping it is not bookkeeping for its
    #: own sake — it is the flag that says *this width came from the Line Width widget and not
    #: from the blob*. Arrived with [#406](https://github.com/aseeber/PyFiji/issues/406).
    wide_line: bool = False

    # -- what a TextRoi in an overlay carries, and #378 had no writer for ------
    #
    # `subtype` above says a decoded text ROI *is* one and nothing said what it said.
    # That was enough while every text ROI in evidence arrived from a `.roi` blob and
    # was refused on the way out; `ij.plugin.ScaleBar` **builds** one
    # (`ScaleBar.java:327`, `:332`) and puts it in the image's overlay, so the label has
    # to live somewhere. Same shape as `corner_diameter`'s arrival with #123: a field
    # here because something now produces the value rather than reading past it.

    #: `TextRoi.java:20`'s `private String[] theText = new String[MAX_LINES]`, joined.
    #: Stored as the original string rather than the split array because
    #: `text_roi.split_lines` is the splitter and owns the `StringTokenizer` rule that
    #: makes `str.split` wrong; splitting at construction would bake in a second spelling.
    text: str | None = None
    #: `TextRoi.java:21`'s `private Font font`, as `(family, style, size)` — ADR 0007's
    #: rule that a `java.awt.Font` is three values and not an object. `None` for a ROI
    #: that is not text; `text_roi.DEFAULT_FAMILY`/`DEFAULT_STYLE`/`DEFAULT_SIZE` are
    #: `init`'s fallbacks (`TextRoi.java:103-107`) and are applied by the caller, because
    #: ij1 applies them in the constructor and not in the field.
    text_font: tuple[str, str, int] | None = None
    #: `TextRoi.java:31`'s `private int justification = LEFT` — **the instance field and not
    #: the `globalJustification` static one line above it.** `setJustification` (`:409-416`)
    #: is the only writer and it also re-runs `updateBounds`, which is why
    #: `text_roi.update_bounds` takes this as a parameter; the value has to be stored as
    #: well as consumed because `drawText:310-321` reads it a second time, at draw time, to
    #: place each line inside the box the first read decided.
    #:
    #: Here since [#636](https://github.com/aseeber/PyFiji/issues/636), which built
    #: `drawText`. `roi_decoder._text_roi` had been computing it off the blob's
    #: `styleAndJustification` word and dropping it (`RoiDecoder.java:396`), so a reopened
    #: `CENTER` label would have drawn its lines flush left in a correctly centred box —
    #: one of the two reads kept and the other thrown away. `CalibrationBar.java:371` and
    #: `ScaleBar.java:329` both leave it `LEFT`, so the bar rows exercise `LEFT` alone and
    #: `AboutBox.java:62-66` is the one producer in this port's reach that sets `CENTER`.
    justification: int = 0
    #: `Roi.java:127`'s `private boolean antiAlias = true`, read by `getAntiAlias`
    #: (`:2010-2012`) and written by `setAntiAlias` (`:2006-2008`). **Not inherited from the
    #: static**: `TextRoi.init:108` copies `antialiasedText` into it at construction, so a
    #: label built while `Edit ▸ Options ▸ Fonts...` had *Antialiased* ticked keeps
    #: antialiasing after the box is unticked.
    #:
    #: `drawText:276` is what reads it (`Java2.setAntialiasedText(g, getAntiAlias())`), so
    #: the field arrived with that method at #636 and is the gate on
    #: `raster_painter.draw_string`'s un-antialiased arm — which had declared itself
    #: unreachable on the ground that every caller resolved the hint to on. It is reachable
    #: now, through that checkbox, and it still refuses.
    #:
    #: `true` for every Roi and not only for a text one, which is ij1's own default at
    #: `:127`; `Roi.getStroke`'s `:2016` is the other reader and is the `BasicStroke`
    #: `set_stroke_width` names as absent.
    anti_alias: bool = True
    #: `TextRoi.java:32`'s `private double angle`, in degrees, set by `setAngle`
    #: (`:704-708`). **Not a no-op field:** `setAngle` also forces antialiasing on for a
    #: non-zero angle, and `ScaleBar.java:334` is the one caller here — a vertical scale
    #: bar's label is the same TextRoi turned 90 degrees.
    #:
    #: The *rotation itself* is `text_roi.draw_text`'s refusal since
    #: [#636](https://github.com/aseeber/PyFiji/issues/636) — ~~a named absence in that
    #: module's docstring~~ until the drawing it belonged to existed to put it in. So this
    #: still records what was asked for and no geometry depends on it, and the split is
    #: sharper than it was: the overlay carries ij1's value, the method that would use it
    #: raises at `TextRoi.java:295`, and the raise cites the measured table that has no row
    #: for a rotated grid. A field whose consumer refuses is the honest shape; a field whose
    #: consumer silently ignores it is the shape this one was one landing away from.
    #:
    #: **`ImageRoi.java:15` declares a second `private double angle`** and
    #: [#519](https://github.com/aseeber/PyFiji/issues/519) gave it this field rather than
    #: a sixth one. Two classes, one field, and the merge is safe for the reason the value
    #: object exists at all: a `Roi` carries `SUBTYPE_TEXT` or `SUBTYPE_IMAGE` and never
    #: both, so no `Roi` has two angles to keep apart. The two setters differ and are
    #: transcribed where they live — `TextRoi.setAngle` forces antialiasing,
    #: `image_roi.set_angle` assigns and `image_roi.rotate` **adds**
    #: (`ImageRoi.java:88-94`), which is ij1's only accumulating rotation.
    #: `Roi.java:108`'s `protected boolean nonScalable` — fixed screen placement/size for
    #: `TextRoi` overlays (`Roi.java:2058-2060`).
    non_scalable: bool = False
    #: `Roi.java:80`'s `private float minStrokeWidth` (`Roi.java:2097-2099`).
    min_stroke_width: float = 0.0
    angle: float = 0.0

    # -- what an ImageRoi carries, and #519 is what produced one ---------------
    #
    # `subtype` above said a decoded image ROI *is* one and `roi_decoder` refused it on the
    # way in, so nothing here ever held the pixels. `Image > Overlay > Add Image...` and
    # `Edit > Selection > Image to Selection...` **build** one
    # (`OverlayCommands.java:235-239`), which is `text`/`text_font`'s arrival with #378 for
    # the same reason: a field here because something now produces the value.

    #: `ImageRoi.java:17`'s `private ImageProcessor ip` — an `image_processor.Plane` here.
    #:
    #: **ij1's `img` field (`:12`, a `java.awt.Image`) has no counterpart and needs none on
    #: any path this port can take.** The constructor from an `ImageProcessor` sets *both*
    #: (`:29-30`), `getProcessor` hands this one straight back whenever it is non-null
    #: (`:133-134`), and the arm that rebuilds a processor out of `img` (`:136-137`) is
    #: reachable only from the `BufferedImage` constructor, which nothing in PyFiji calls:
    #: `RoiDecoder.getImageRoi` is the one caller in ij1 and it goes through the processor
    #: form too (`RoiDecoder.java:502`). `img` is otherwise read by `draw` alone, which is
    #: `image_roi`'s named Java2D absence.
    processor: object | None = None
    #: `ImageRoi.java:14`'s `private double opacity = 1.0`, in 0.0-1.0, written by
    #: `setOpacity` (`:67-75`) and read by `getOpacity` (`:84-86`) and by
    #: `RoiEncoder.saveImageRoi`. ij1 keeps the `AlphaComposite` beside it (`:13`); that is
    #: a Java2D object `draw` installs on a `Graphics2D`, so the number is the state and
    #: `image_roi.set_opacity` names the composite where it would build one.
    opacity: float = 1.0
    #: `ImageRoi.java:16`'s `private boolean zeroTransparent`, options bit `ZERO_TRANSPARENT`
    #: in a `.roi` blob and the `Zero transparent` checkbox of `Add Image...`. Its setter is
    #: not an assignment: `:97-100` rebuilds the pixels through `makeZeroTransparent` when
    #: the value *changes*, which is why `image_roi.set_zero_transparent` is a function and
    #: not this field.
    zero_transparent: bool = False

    # -- what a ShapeRoi carries, and #548 is what produced one -----------------
    #
    # One field, where `ImageRoi` took three and `TextRoi` took three — because the type
    # constant was already here. `COMPOSITE` has been `9` since #54 and the module docstring
    # above has said since then that it *"was bolted on at 9 because `ShapeRoi` arrived
    # later"*; this is the thing that was behind it.

    #: `ShapeRoi.java:50`'s `private Shape shape` — an `ij1/shape_roi.py:Path` here, which is
    #: `java.awt.geom.GeneralPath` reduced to its segment list and the two `Path2D` rules the
    #: constructor reads off one.
    #:
    #: **Stored in the selection's own coordinates and not the image's**, which is
    #: `ShapeRoi.java:93-95`: the constructor translates the caller's shape by `(-x, -y)`, so
    #: `x`/`y` above are the shift and `shape` starts at the origin. `getShapeAsArray` is the
    #: method that adds it back (`:751-753`, `getXBase()`/`getYBase()`), and it is one of this
    #: port's named absences — so every reader here undoes the shift itself and
    #: `shape_roi.get_shape`'s own note says which two they are.
    #:
    #: `None` for every `Roi` that is not a composite, which is every `Roi` this port made
    #: before #548.
    shape: object | None = None

    #: `Roi.listenersNotified` (`Roi.java:126`), `private boolean` — **a latch, and the only
    #: per-object state any of ij1's four registries keeps.**
    #:
    #: `notifyListeners(CREATED)` returns without doing anything when it is already set and
    #: sets it otherwise (`:2883-2887`), so one selection announces its own creation **at
    #: most once in its lifetime** however many times something asks. The other five ids are
    #: not latched and may repeat without limit. The one writer outside that method is
    #: `clone()` at `:850`, which clears it on the copy — so a cloned selection is new again
    #: and may announce itself, which is what makes `Edit ▸ Selection ▸ Restore Selection`'s
    #: `MODIFIED` and a fresh drag's `CREATED` two different events rather than one.
    #:
    #: Nothing in this port can set it yet, because `CREATED` is fired from
    #: `ImagePlus.setRoi:2094` and `createNewRoi:2184` and neither exists here —
    #: `ImagePlus.delete_roi`'s docstring is where that is accounted for. The field is
    #: transcribed anyway because `notify_listeners` below reads it on every call and a
    #: method whose first branch has no field to test would be a different method.
    listeners_notified: bool = False

    #: `Roi.clipboard` (`Roi.java:95`), `private ImagePlus clipboard` — **the floating
    #: paste**, and the one field that makes a selection a *verb*. `start_paste` parks the
    #: internal clipboard here, `update_paste` blits it at this selection's `x`,`y` on every
    #: repaint, and `end_paste` commits it and puts the field back to `None`.
    #:
    #: Not part of the selection's identity: `compare=False` and `repr=False`, because
    #: `Roi.equals` in ij1 does not exist at all (selections compare by reference) and every
    #: `==` in this tree is a test of *geometry*. A paste in progress must not make a
    #: rectangle unequal to the same rectangle, and `tests/test_roi_bounds.py` compares
    #: decoded selections against literals built with no clipboard.
    #:
    #: Absent until [#642](https://github.com/aseeber/PyFiji/issues/642), and
    #: `get_current_paste_mode`'s docstring is where the absence was recorded from #527 on.
    clipboard: object | None = field(default=None, compare=False, repr=False)

    #: **The port's home for `ImageProcessor.snapshotPixels`, and it is here because ij1's
    #: processor is mutable and `Plane` is not.**
    #:
    #: `startPaste:1744` is `imp.getProcessor().snapshot()` and `updatePaste:1754` is
    #: `ip.reset()` — in ij1 the undo buffer lives on the `ImageProcessor` the image holds,
    #: so the pair needs no argument. ADR 0007 froze the pixels into a `Plane` on the
    #: `ImagePlus` and made the snapshot a **value the caller threads**:
    #: `image_processor.snapshot` returns `(plane, pixels)` and `image_processor.reset` takes
    #: the pixels back. The two statements that produce and consume this one are both on this
    #: class, so this class is where it goes.
    #:
    #: **The divergence that buys, said plainly**: in ij1 a `snapshot()` taken by *anything
    #: else* between `startPaste` and `endPaste` replaces what `updatePaste`'s `reset()` puts
    #: back, so a filter that snapshotted mid-paste would make the paste restore its own
    #: output. Here nothing can reach this array but the four methods below, so that
    #: interference is impossible. It is not reachable on either door this port has:
    #: `Benchmark.analyzeParticles:98`'s `IJ.setAutoThreshold` takes no snapshot
    #: (`ImageProcessor.setAutoThreshold:682` converts a *copy* to byte and measures it), and
    #: `:99`'s blur ends the paste at `PlugInFilterRunner.java:56` before the runner's own
    #: `SNAPSHOT` flag is honoured. Named rather than argued away, because the day a third
    #: door arrives it is the first thing to re-check.
    paste_snapshot: object | None = field(default=None, compare=False, repr=False)

    #: `PolygonRoi.xSpline` / `ySpline` (`PolygonRoi.java:21`), stored in absolute image
    #: coordinates when spline-fitted and `None` otherwise.
    x_spline: tuple[float, ...] | None = None
    y_spline: tuple[float, ...] | None = None

    #: `Roi.xcenter` / `ycenter` (`Roi.java:124-125`), persisted by `RoiRotator`.
    x_center: float = field(default=float("nan"), compare=False, repr=False)
    y_center: float = field(default=0.0, compare=False, repr=False)

    #: `RotatedRectRoi.rectWidth` (`RotatedRectRoi.java:14`), preserved across `getParams`.
    rect_width: float | None = field(default=None, compare=False, repr=False)

    #: `Roi.java:66` (`modState`) and `Roi.java:112` (`flattenScale`).
    mod_state: int = field(default=NO_MODS, compare=False, repr=False)
    flatten_scale: float = field(default=1.0, compare=False, repr=False)

    #: `PointRoi.java` counter/position arrays and delete-prompt state.
    point_counters: tuple[int, ...] | None = field(default=None, compare=False, repr=False)
    point_positions: tuple[int, ...] | None = field(default=None, compare=False, repr=False)
    point_counter: int = field(default=0, compare=False, repr=False)
    n_point_counters: int = field(default=1, compare=False, repr=False)
    prompt_before_deleting_flag: bool = field(default=False, compare=False, repr=False)
    prompt_before_deleting_called: bool = field(default=False, compare=False, repr=False)
    n_markers: int = field(default=0, compare=False, repr=False)
    point_type: int = field(default=0, compare=False, repr=False)
    point_size: int = field(default=1, compare=False, repr=False)
    show_labels: bool = field(default=False, compare=False, repr=False)

    #: `EllipseRoi.aspectRatio` (`EllipseRoi.java:15`) and `Arrow` attributes (`Arrow.java:18-26`).
    aspect_ratio: float = field(default=0.6, compare=False, repr=False)
    arrow_style: int = field(default=0, compare=False, repr=False)
    head_size: float = field(default=10.0, compare=False, repr=False)
    double_headed: bool = field(default=False, compare=False, repr=False)
    outline: bool = field(default=False, compare=False, repr=False)

    #: `Roi.oldX`/`oldY`/`oldWidth`/`oldHeight` (`Roi.java:93`), `clipX..clipHeight` (`:94`),
    #: `handleSize` (`Roi.java:1397`), and `ImageRoi` buffered-image fallback (`ImageRoi.java:12`).
    old_x: int | None = field(default=None, compare=False, repr=False)
    old_y: int | None = field(default=None, compare=False, repr=False)
    old_width: int | None = field(default=None, compare=False, repr=False)
    old_height: int | None = field(default=None, compare=False, repr=False)
    clip_x: int = field(default=0, compare=False, repr=False)
    clip_y: int = field(default=0, compare=False, repr=False)
    clip_width: int = field(default=0, compare=False, repr=False)
    clip_height: int = field(default=0, compare=False, repr=False)
    handle_size: int = field(default=-1, compare=False, repr=False)
    image: object | None = field(default=None, compare=False, repr=False)

    @property
    def is_arrow(self) -> bool:
        """True when this ROI is an `Arrow` (`SUBTYPE_ARROW`)."""
        return self.type == LINE and self.subtype == 2

    @property
    def counters(self) -> tuple[int, ...] | None:
        """Per-point counter categories (`PointRoi.counters`)."""
        return self.point_counters

    @property
    def xpf(self) -> list[float] | None:
        """Sub-pixel x coordinates relative to bounding-box origin."""
        if not self.sub_pixel or self.xs is None:
            return None
        bx = float(self.bounds[0]) if self.bounds is not None else float(self.x)
        return [_f32(float(v) - bx) for v in self.xs]

    @property
    def ypf(self) -> list[float] | None:
        """Sub-pixel y coordinates relative to bounding-box origin."""
        if not self.sub_pixel or self.ys is None:
            return None
        by = float(self.bounds[1]) if self.bounds is not None else float(self.y)
        return [_f32(float(v) - by) for v in self.ys]

    def get_point_type(self) -> int:
        """`PointRoi.getPointType()`, `PointRoi.java:555-557`."""
        return int(self.point_type)

    def set_point_type(self, ptype: int) -> None:
        """`PointRoi.setPointType(int)`, `PointRoi.java:549-552`."""
        if 0 <= int(ptype) < len(POINT_TYPES):
            self.point_type = int(ptype)

    def get_size(self) -> int:
        """`PointRoi.getSize()`, `PointRoi.java:584-586` — index 0..6."""
        return int(self.point_size)

    def set_size(self, psize: int) -> None:
        """`PointRoi.setSize(int)`, `PointRoi.java:578-581` — index 0..6."""
        if 0 <= int(psize) < len(POINT_SIZES):
            self.point_size = int(psize)

    def get_show_labels(self) -> bool:
        """`PointRoi.getShowLabels()`, `PointRoi.java:530-532`."""
        return bool(self.show_labels)

    def set_show_labels(self, show: bool) -> None:
        """`PointRoi.setShowLabels(boolean)`, `PointRoi.java:526-528`."""
        self.show_labels = bool(show)

    def get_counters(self) -> list[int] | None:
        """`PointRoi.getCounters()`, `PointRoi.java:657-666`."""
        n_pts = len(self.xs) if self.xs is not None else 0
        if n_pts > 65535:                                         # :658-659
            return None
        temp = [0] * n_pts                                        # :660
        if self.point_counters is not None:                       # :661
            pos = self.point_positions
            for i in range(n_pts):                                # :662
                c = self.point_counters[i] & 0xFF if i < len(self.point_counters) else 0
                p = pos[i] if (pos is not None and i < len(pos)) else 0
                temp[i] = c + (p << 8)                            # :663
        return temp                                               # :665

    def set_counters(self, counters) -> None:
        """`PointRoi.setCounters(int[])`, `PointRoi.java:672-688`."""
        if counters is None:                                      # :673
            return
        ctrs = []
        poss = []
        max_n = self.n_point_counters
        for val in counters:                                      # :677
            iv = int(val)
            c = iv & 0xFF                                         # :678
            p = iv >> 8                                           # :679
            ctrs.append(c)                                        # :681
            poss.append(p)                                        # :682
            if c < 100 and c > max_n - 1:                         # :683-684
                max_n = c + 1
        self.point_counters = tuple(ctrs)
        self.point_positions = tuple(poss)
        self.n_point_counters = max_n

    def get_position(self) -> int:
        """`Roi.getPosition()` / `PointRoi.getPosition()`, `PointRoi.java:731-741`."""
        if self.type == POINT:
            n_pts = len(self.xs) if self.xs is not None else 0
            if self.point_positions is None or n_pts < 1:         # :732-733
                return 0
            pos = int(self.point_positions[0])                    # :735
            for i in range(1, min(n_pts, len(self.point_positions))):  # :736
                if int(self.point_positions[i]) != pos:           # :737
                    return POINTWISE_POSITION                     # :738
            return pos                                            # :739
        return int(self.position)

    def get_point_position(self, index: int) -> int:
        """`PointRoi.getPointPosition(int)`, `PointRoi.java:744-749`."""
        n_pts = len(self.xs) if self.xs is not None else 0
        if self.point_positions is not None and 0 <= index < n_pts and index < len(self.point_positions):
            return int(self.point_positions[index])
        return 0

    def _sync_arrow_bounds(self) -> None:
        if self.is_arrow and self.bounds is not None and len(self.bounds) == 4:
            from pyfiji.ij1 import arrow as arrow_mod

            x1, y1, x2, y2 = self.bounds
            ax, ay, aw, ah = arrow_mod.bounds(
                x1, y1, x2, y2,
                self.arrow_style, self.head_size,
                self.stroke_width if self.stroke_width > 0 else 1.0,
                self.double_headed,
            )
            self.x, self.y, self.width, self.height = ax, ay, aw, ah

    def get_style(self) -> int:
        return int(self.arrow_style)

    def set_style(self, style: int) -> None:
        """`Arrow.setStyle(int)`, `Arrow.java:324-326`."""
        self.arrow_style = int(style)
        self._sync_arrow_bounds()

    def get_head_size(self) -> float:
        return float(self.head_size)

    def set_head_size(self, head_size: float) -> None:
        """`Arrow.setHeadSize(double)`, `Arrow.java:361-363`."""
        self.head_size = float(head_size)
        self._sync_arrow_bounds()

    def get_double_headed(self) -> bool:
        return bool(self.double_headed)

    def set_double_headed(self, b: bool) -> None:
        """`Arrow.setDoubleHeaded(boolean)`, `Arrow.java:377-379`."""
        self.double_headed = bool(b)
        self._sync_arrow_bounds()

    def get_outline(self) -> bool:
        return bool(self.outline)

    def set_outline(self, b: bool) -> None:
        """`Arrow.setOutline(boolean)`, `Arrow.java:393-395`."""
        self.outline = bool(b)

    def update_wide_line(self, width):
        """`Roi.updateWideLine(float)`, Roi.java:2045-2054 — what the Line Width slider does
        to the selection under it.

            if (isLine()) {
                wideLine = true;
                setStrokeWidth(width);
                if (getStrokeColor()==null) {
                    Color c = getColor();
                    setStrokeColor(new Color(c.getRed(),c.getGreen(),c.getBlue(), 77));
                }
            }

        Three of the four statements are here. **The fourth is a named absence with a visible
        consequence, and it is stated rather than approximated**: ij1 gives a selection that
        has no colour of its own a *translucent* copy of the ROI colour — alpha 77 of 255, so
        a band twenty pixels wide still shows the pixels beneath it. `stroke_color` above is a
        three-tuple (`:483`) and `ui/painter.py` has no alpha channel for a stroke, so there
        is nowhere to put the 77. Assigning the opaque colour instead would hide the pixels
        the widget exists to let you see, which is the wrong half of the divergence to take,
        so this arm assigns **nothing** and the selection keeps `stroke_color is None` — which
        `color()` above already answers with the ROI colour. The result on screen is the same
        hue at the wrong opacity either way; what differs is whether the file records a colour
        the user never chose, and ij1's own `RoiEncoder` would write it.

        `isLine()` is the whole guard and it is ij1's: an *area* selection is not widened by
        this widget at all, which is why dragging the slider with a rectangle selected does
        nothing and is not a bug.
        """
        if not self.is_line():                                # :2046
            return
        self.wide_line = True                                 # :2047
        self.set_stroke_width(width)                          # :2048
        # `:2049-2052` — the alpha-77 stroke colour. See the docstring: named, not assigned.

    def set_stroke_width(self, width, imp=None):
        """`Roi.setStrokeWidth(float)`, Roi.java:2071-2089 — the two fields it moves, and
        **the only `RoiListener` firing site in this class the port can reach.**

        Transcribed for the one thing a plain assignment would miss: any width above
        zero also sets `scaleStrokeWidth`, which is options bit 8192 in the blob. ij1's
        `setUnscalableStrokeWidth` (`:2105-2108`) is the same call followed by clearing
        it, and is not transcribed because nothing here calls it.

        **The range read `:2071-2084` until
        [#538](https://github.com/aseeber/PyFiji/issues/538)** and the method ends at
        `:2089`; the five lines it stopped short of are the `notify` test and the call.

        THE PREDICATE IS THREE TERMS AND IS TAKEN BEFORE THE WRITE
        =========================================================
            boolean notify = listeners.size()>0 && isLine() && getStrokeWidth()!=strokeWidth;
            ...assign...
            if (notify) notifyListeners(RoiListener.MODIFIED);

        Every term earns its place. `listeners.size()>0` is the empty-registry guard —
        the fourth and last site in the four files to carry one, and the only one outside
        `ImagePlus`. `isLine()` means **an area selection never reports a width change at
        all**, which is `update_wide_line`'s guard arriving from the other side: the Line
        Width widget does nothing to a rectangle, so there is nothing to announce. And the
        inequality means an idempotent write is silent, so dragging the widget back to the
        width it already had reports nothing.

        The predicate is evaluated **above** the assignment and read **below** it, which is
        why it is a local and not an `if` around the call: by the time ij1 asks, the field
        already holds the new value and the comparison would be against itself.

        `imp` is `notify_listeners`' parameter, for its reason — ij1 reads `this.imp` and
        this port's `Roi` has no such field. `line_width_adjuster.item_state_changed` is the
        one PyFiji path that reaches a width change, through `update_wide_line`, and it has
        no image to pass at that point either, so the default stands and a listener is
        handed `None` — which `EventListener.roi_modified` prints as the empty string, by
        `EventListener.java:90`'s own null test.

        NOT TRANSCRIBED: the `usingDefaultStroke` early return (`:2073-2074`) and the
        `wideLine` cap/join choice — PyFiji has no default stroke and no `BasicStroke`.
        """
        width = max(float(width), 0.0)                        # :2072-2073
        if width > 0.0:                                       # :2076-2078
            self.scale_stroke_width = True
        # `:2080`. `getStrokeWidth()` (`:2112-2114`) is `stroke.getLineWidth()` or `0f` —
        # ij1 keeps no width field at all and reads it back off the `BasicStroke` — and
        # `stroke_width` here is that reading, which `getStrokeWidth`'s own note above
        # (*"zero means no stroke at all"*) is why. So this is the same comparison, and it
        # is taken while the field still holds the outgoing value.
        notify = (bool(_listeners) and self.is_line()          # :2080
                  and self.stroke_width != width)              # :2080
        self.stroke_width = width                             # :2081-2086
        self._sync_arrow_bounds()
        if notify:                                            # :2087
            self.notify_listeners(MODIFIED, imp)              # :2088

    def set_non_scalable(self, non_scalable: bool) -> None:
        """`Roi.setNonScalable(boolean)`, `Roi.java:2058-2060`."""
        self.non_scalable = bool(non_scalable)                # :2059

    def is_non_scalable(self) -> bool:
        """Return whether `non_scalable` is set (`Roi.java:108`)."""
        return self.non_scalable

    def set_min_stroke_width(self, min_width: float) -> None:
        """`Roi.setMinStrokeWidth(double)`, `Roi.java:2097-2099`."""
        self.min_stroke_width = float(min_width)              # :2098

    def get_min_stroke_width(self) -> float:
        """Return minimum scaled stroke width (`Roi.java:80`)."""
        return self.min_stroke_width

    def set_fill_color(self, colour):
        """`Roi.setFillColor(Color)`, Roi.java:1984-1988 — **and it clears the other one.**

            fillColor = color;
            if (fillColor!=null && (isArea()&&!(this instanceof TextRoi)))
                strokeColor = null;

        Two fields, not one, and the second assignment is the whole reason this is a method:
        **an area selection cannot carry a fill colour and an outline colour at the same
        time.** A line can — `isArea()` is false for it — so the same two setters in the same
        order leave two different objects behind depending on what was drawn.

        That is a byte and not a display detail. `RoiEncoder.java:296-301` writes
        `STROKE_COLOR` and `FILL_COLOR` as two independent `putInt`s, so a `Roi` carrying both
        produces a blob ij1 can make for a line and **cannot** make for a rectangle — which is
        what a plain `roi.fill_color = …` assignment was quietly able to build here until
        [#430](https://github.com/aseeber/PyFiji/issues/430) measured the pair.
        `fill` and `linefill` in `docs/wayfinder/roi-writer-reference.tsv` are the two cases.

        NOT TRANSCRIBED: the `instanceof TextRoi` exemption, for `text_roi.py`'s reason —
        PyFiji's one `Roi` has no text subclass to be an instance of, and `roi_decoder`
        refuses the subtype on the way in.
        """
        self.fill_color = colour                                  # :1985
        if colour is not None and self.is_area():                 # :1986
            self.stroke_color = None                              # :1987

    def color(self):
        """Roi.getStrokeColor falling back to Roi.getColor — the per-Roi colour
        when one is set, otherwise the preference."""
        return self.stroke_color if self.stroke_color is not None else ROI_COLOR

    def is_drawing_tool(self):
        """`Roi.isDrawingTool()`, `Roi.java:2323-2326` — **`false`, and the real test is
        commented out one line above it.**

            public boolean isDrawingTool() {
                //return cornerDiameter>0;
                return false;
            }

        Transcribed with the dead line kept, because the method reads as a predicate and
        is a constant: a rounded rectangle has `cornerDiameter>0` and would have answered
        true under the commented version, and in 1.54p it does not.

        `Arrow.isDrawingTool` (`Arrow.java:311`) and `TextRoi.isDrawingTool`
        (`TextRoi.java:659`) are the only two overrides in ij1, and **neither has a class
        here to override it on**: `ij1/arrow.py` and `ij1/text_roi.py` are module-level
        geometry, not `Roi` subclasses (ADR 0007 §4). So this port's answer is `False` for
        every selection it can make, which is ij1's answer for every selection a drag
        makes and is wrong only for the two a drawing tool makes.

        Four callers in ij1 and [#612](https://github.com/aseeber/PyFiji/issues/612) built
        the first one here: `Toolbar.setRoiColor` (`:1005`), which is why changing the
        foreground colour recolours an arrow and leaves a rectangle alone.
        """
        return False                                              # :2325

    def on_plane(self, c, z, t):
        """Whether this Roi shows on plane (c, z, t). Zero means every plane."""
        return ((self.channel in (0, c)) and (self.slice in (0, z))
                and (self.frame in (0, t)))

    def contains(self, x, y):
        """`Roi.contains(int,int)`, Roi.java:1525-1532 — test the half-open bounds.

        `OvalRoi.java:355-362` overrides the box test for ovals. The half-pixel
        offset puts the ellipse centre in pixel-centre coordinates. Empty bounds
        contain no pixels and must be rejected before dividing by either radius.

        NOT TRANSCRIBED: `cornerDiameter`'s `RoundRectangle2D` refinement
        (`:1528-1531`), tested at `x+0.4999, y+0.4999`. PyFiji has no rounded
        rectangle and no field to set, so the branch has no way to be reached.

        First needed by `maximum_finder`, which filters its coordinate list on
        `roi.contains(x, y)` (`MaximumFinder.java:764`); it is also the gate on
        `handlePopupMenu`'s ROI-popup arm (#104), where the half-open box means a right
        click on the outline's *right or bottom* edge gets the image popup and one on the
        left or top edge gets the ROI popup. Measured at all eight neighbours of a
        `Roi(8,8,20,16)` in `docs/wayfinder/roi-popup-env.tsv`.
        """
        if self.width <= 0 or self.height <= 0:
            return False
        if not (self.x <= x < self.x + self.width
                and self.y <= y < self.y + self.height):
            return False
        if self.type == OVAL:                                     # OvalRoi.java:355-362
            a = self.width * 0.5
            b = self.height * 0.5
            cx = self.x + a - 0.5
            cy = self.y + b - 0.5
            dx = x - cx
            dy = y - cy
            return (dx * dx) / (a * a) + (dy * dy) / (b * b) <= 1.0
        return True

    def is_line_or_point(self):
        """`Roi.isLineOrPoint`, Roi.java:2317-2319 — `isLine() || type==POINT`.

        `isLine()` is `LINE || POLYLINE || FREELINE` plus `ANGLE`, and the union is the
        set that reads an integer coordinate as a **pixel centre** rather than as a
        pixel's top-left corner. That is the half-pixel this class's docstring names, and
        `int_bounds` is where it costs a whole pixel of width.
        """
        return self.type in (LINE, POLYLINE, FREELINE, ANGLE, POINT)

    def is_line(self):
        """`Roi.isLine`, Roi.java:2311-2313 — `type>=LINE && type<=ANGLE`.

            return type>=LINE && type<=ANGLE;

        `is_line_or_point` above already spelled this union out in prose and then folded
        `POINT` in, so the four types were reachable here and the predicate ij1 actually
        names was not. A **range and not a set**, `is_area`'s shape one family over: the
        four constants are contiguous (`LINE` 5 to `ANGLE` 8) and `POINT` at 10 is
        deliberately outside it.

        One caller so far and it decides a refusal rather than a pixel:
        `Profiler.getPlot:33` admits a line, a rectangle or a `RotatedRectRoi`, and
        anything else gets *Line or rectangular selection required*
        ([#325](https://github.com/aseeber/PyFiji/issues/325)). `ANGLE` being inside the
        range is what makes an angle tool selection a plottable profile in ij1, which is
        not obvious from the menu and is why this is transcribed as the range rather than
        as the three line types a reader would guess.
        """
        return LINE <= self.type <= ANGLE

    def type_as_string(self):
        """`Roi.getTypeAsString()`, Roi.java:2333-2359 — the `Type` column of `List Elements`.

        A `switch` over eleven type constants whose five interesting arms are
        `instanceof` tests, and **every one of the five is a `subtype` here**: ij1 asks
        `EllipseRoi`, `RotatedRectRoi`, `Arrow`, `TextRoi` and `ImageRoi`, and
        `roi_decoder`'s subtype word carries exactly those five classes (`:202-206`). So
        this method is the one place the ADR 0007 §6 value object and ij1's subclass tree
        line up term for term, and it needs no `isinstance` at all.

        **Two of the five arms are unreachable and are transcribed anyway.**
        `SUBTYPE_ELLIPSE` and `SUBTYPE_ROTATED_RECT` are the two `roi_decoder`
        `_REFUSED_SUBTYPE` entries that no decode can produce and no PyFiji gesture
        builds, so no `Roi` in this port can reach the `"Ellipse"` or
        `"Rotated Rectangle"` strings. Written out because the day one of them lands the
        column is already right, and named here so nobody reads their presence as
        evidence that a `Roi` can carry them.

        **The `default` arm is where a rectangle, a text ROI and an image ROI meet**, and
        that is why `Image > Overlay > Add Image...` and
        `Edit > Selection > Image to Selection...` both record `RECTANGLE` in the effect
        reference while this column would have said `Image`: `getType()` is 0 for all
        three and only this method tells them apart.
        """
        from pyfiji.ij1 import roi_decoder

        if self.type == POLYGON:                                  # :2336
            s = "Polygon"                                         # :2336
            if self.subtype == roi_decoder.SUBTYPE_ELLIPSE:       # :2337
                s = "Ellipse"                                     # :2337
            if self.subtype == roi_decoder.SUBTYPE_ROTATED_RECT:  # :2338
                s = "Rotated Rectangle"                           # :2338
            return s                                              # :2339
        if self.type == FREEROI:                                  # :2340
            return "Freehand"                                     # :2340
        if self.type == TRACED_ROI:                               # :2341
            return "Traced"                                       # :2341
        if self.type == POLYLINE:                                 # :2342
            return "Polyline"                                     # :2342
        if self.type == FREELINE:                                 # :2343
            return "Freeline"                                     # :2343
        if self.type == ANGLE:                                    # :2344
            return "Angle"                                        # :2344
        if self.type == LINE:                                     # :2345
            return ("Arrow" if self.subtype == roi_decoder.SUBTYPE_ARROW
                    else "Straight Line")                         # :2345
        if self.type == OVAL:                                     # :2346
            return "Oval"                                         # :2346
        if self.type == COMPOSITE:                                # :2347
            return "Composite"                                    # :2347
        if self.type == POINT:                                    # :2348
            return "Point"                                        # :2348
        if self.subtype == roi_decoder.SUBTYPE_TEXT:              # :2350
            return "Text"                                         # :2351
        if self.subtype == roi_decoder.SUBTYPE_IMAGE:             # :2352
            return "Image"                                        # :2353
        return "Rectangle"                                        # :2355

    def size(self):
        """`Roi.size()`, Roi.java:2697-2699 — `getFloatPolygon().npoints`.

        The **vertex** count, not an area and not a byte size. Its one caller here is the
        long click's `unchanged` test (`ImageCanvas.java:1260-1262`), which uses it to
        tell a polygon that gained a point in place from one that did not move at all.

        Three answers, because `getFloatPolygon` is overridden per family and PyFiji's one
        class carries a `type` where ij1 has subclasses:

          * the polygon family returns its own `nPoints`, which is `xs` here;
          * `Line.getFloatPolygon` returns the **two** endpoints;
          * the base `Roi` — rectangle, oval — returns the box's four corners, which is
            the `4` measured for `new Roi(8,8,20,16)`.

        A `POINT` roi is in the polygon family (`PointRoi extends PolygonRoi`), so a
        one-point selection answers 1 through the first arm — which is what makes
        `size2<=1` at `:1264` mean *"a click, not a drag"*.
        """
        if self.x_spline is not None:                             # PolygonRoi:1602
            return len(self.x_spline)
        if self.xs:
            return len(self.xs)
        if self.type == LINE:
            return 2
        return 4

    def get_length(self, cal=None):
        """`Roi.getLength()` (`Roi.java:340-354`), `Line.getLength()` (`Line.java:430-437`),
        `OvalRoi.getLength()` (`OvalRoi.java:428-438`), and `PolygonRoi.getLength()`
        (`PolygonRoi.java:1255-1486`).

        `pw` and `ph` are the ROI's own image's pixel dimensions (`Roi.java:342-346`,
        `Line.java:432-434`), read through a back-reference ADR 0007 §6 declines — a
        `Roi` here does not know which image it is on — so callers that need calibration
        pass `cal` explicitly, while uncalibrated callers (`equals` below) omit it and
        get `1.0`.
        """
        pw = cal.pixel_width if cal is not None else 1.0
        ph = cal.pixel_height if cal is not None else 1.0
        if self.type == LINE:
            x1d, y1d, x2d, y2d = line_ends(self)
            return math.sqrt(
                (x2d - x1d) * pw * (x2d - x1d) * pw
                + (y2d - y1d) * ph * (y2d - y1d) * ph
            )
        if self.type == OVAL:                                     # OvalRoi.java:428-438
            a = 0.5 * self.width * pw
            b = 0.5 * self.height * ph
            return math.pi * (3.0 * (a + b) - math.sqrt((3.0 * a + b) * (a + 3.0 * b)))
        if self.type in (POLYGON, FREEROI, TRACED_ROI, POLYLINE, FREELINE, ANGLE):
            return _polygon_length(self, pw, ph)
        perimeter = 2.0 * self.width * pw + 2.0 * self.height * ph   # :347
        if self.corner_diameter > 0:                                  # :348
            a = 0.5 * min(self.corner_diameter, self.width) * pw      # :349
            b = 0.5 * min(self.corner_diameter, self.height) * ph     # :350
            perimeter += (math.pi * (3 * (a + b) - math.sqrt((3 * a + b) * (a + 3 * b)))
                          - 4 * (a + b))                              # :351
        return perimeter                                              # :353

    def get_ferets_diameter(self, imp=None) -> float:
        """`Roi.getFeretsDiameter()` (`Roi.java:358-361`).

        Returns Feret's diameter (greatest distance between any two points along the
        ROI boundary), or `0.0` when `get_feret_values()` returns `None`.
        """
        a = self.get_feret_values(imp=imp)                            # :359
        return a[0] if a is not None else 0.0                         # :360

    def get_feret_values(self, imp=None) -> list[float] | None:
        """`Roi.getFeretValues()` (`Roi.java:384-466`) and `OvalRoi.getFeretValues()`
        (`OvalRoi.java:44-68`).

        Returns a 16-element float list `[Feret, FeretAngle, MinFeret, FeretX, FeretY,
        0.0, 0.0, 0.0, FeretX1, FeretY1, FeretX2, FeretY2, MinFeretX, MinFeretY,
        MinFeretX2, MinFeretY2]`, or `None` when the convex hull is empty.

        Calibration follows IJ1 1.54p literally: only `pixel_width` and `pixel_height`
        are read (`Roi.java:385-390`, `OvalRoi.java:46-51`); neither `xOrigin`/`yOrigin`
        nor `Analyzer.isInvertY()` is applied. For `OVAL`, `a[3]`/`a[4]` are scaled by
        `pw`/`ph` (`OvalRoi.java:56-57`); for all other ROI types, `Roi.java:417` writes
        unscaled pixel coordinates `xf1, yf1` into `a[3], a[4]`.

        Because a `Roi` here holds no `imp` back-reference (ADR 0007 §6), callers pass
        `imp` (an `ImagePlus` or `Calibration`) explicitly; if `imp` is omitted, any
        attached `self.imp` is checked and otherwise `pw = ph = 1.0`.
        """
        pw, ph = _feret_pixel_scale(self, imp)                        # :385-390
        if self.type == OVAL:                                         # OvalRoi.java:44-68
            a = [0.0] * FERET_ARRAYSIZE                               # OvalRoi.java:45
            x = float(self.x)
            y = float(self.y)
            w = float(self.width)
            h = float(self.height)
            high_aspect = ph * h > pw * w                             # OvalRoi.java:52
            a[0] = h * ph if high_aspect else w * pw                  # OvalRoi.java:53
            a[1] = 90.0 if high_aspect else 0.0                       # OvalRoi.java:54
            a[2] = w * pw if high_aspect else h * ph                  # OvalRoi.java:55
            a[3] = (x + (0.5 * w if high_aspect else 0.0)) * pw       # OvalRoi.java:56
            a[4] = (y + (h if high_aspect else 0.5 * h)) * ph         # OvalRoi.java:57
            i = FERET_ARRAY_POINTOFFSET                               # OvalRoi.java:58
            a[i] = x + (0.5 * w if high_aspect else 0.0)              # OvalRoi.java:59
            a[i + 1] = y + (h if high_aspect else 0.5 * h)            # OvalRoi.java:60
            a[i + 2] = x + (0.5 * w if high_aspect else w)            # OvalRoi.java:61
            a[i + 3] = y + (0.0 if high_aspect else 0.5 * h)          # OvalRoi.java:62
            a[i + 4] = x + (0.0 if high_aspect else 0.5 * w)          # OvalRoi.java:63
            a[i + 5] = y + (0.5 * h if high_aspect else h)            # OvalRoi.java:64
            a[i + 6] = x + (w if high_aspect else 0.5 * w)            # OvalRoi.java:65
            a[i + 7] = y + (0.5 * h if high_aspect else 0.0)          # OvalRoi.java:66
            return a                                                  # OvalRoi.java:67

        hx, hy = self.get_float_convex_hull()                         # :392
        n = len(hx)
        if n == 0:                                                    # :393
            return None

        a = [0.0] * FERET_ARRAYSIZE                                   # :395
        p1 = 0                                                        # :397
        p2 = 0
        diameter_sqr = 0.0                                            # :398
        for i in range(n):                                            # :399
            for j in range(i + 1, n):                                 # :400
                dx = (hx[i] - hx[j]) * pw                             # :401
                dy = (hy[i] - hy[j]) * ph                             # :402
                dsqr = dx * dx + dy * dy                              # :403
                if dsqr > diameter_sqr:                               # :404
                    diameter_sqr = dsqr
                    p1 = i
                    p2 = j
        if hx[p1] > hx[p2]:                                           # :407-409
            p1, p2 = p2, p1
        xf1, yf1 = hx[p1], hy[p1]                                     # :410
        xf2, yf2 = hx[p2], hy[p2]                                     # :411
        angle = (180.0 / math.pi) * math.atan2(
            (yf1 - yf2) * ph, (xf2 - xf1) * pw
        )                                                             # :412
        if angle < 0.0:                                               # :413
            angle += 180.0                                            # :414
        a[0] = math.sqrt(diameter_sqr)                                # :415
        a[1] = angle                                                  # :416
        a[3] = xf1                                                    # :417
        a[4] = yf1                                                    # :417
        i = FERET_ARRAY_POINTOFFSET                                   # :418
        a[i] = hx[p1]                                                 # :419
        a[i + 1] = hy[p1]                                             # :419
        a[i + 2] = hx[p2]                                             # :420
        a[i + 3] = hy[p2]                                             # :420

        x0 = hx[n - 1]                                                # :428
        y0 = hy[n - 1]                                                # :429
        min_feret = float("inf")                                      # :430
        xy_end = [0.0, 0.0, 0.0, 0.0]                                 # :431
        xy_ei = [0.0, 0.0, 0.0, 0.0]                                  # :432
        for i in range(n):                                            # :433
            xprev = x0                                                # :434
            yprev = y0                                                # :435
            x0 = hx[i]                                                # :436
            y0 = hy[i]                                                # :437
            xnorm = (y0 - yprev) * ph                                 # :438
            ynorm = (xprev - x0) * pw                                 # :439
            norm_len = math.sqrt(xnorm * xnorm + ynorm * ynorm)       # :440
            max_dist = 0.0                                            # :443
            if norm_len != 0.0:
                norm_factor = 1.0 / norm_len                          # :440
                xnorm *= norm_factor * pw                             # :441
                ynorm *= norm_factor * ph                             # :442
                for j in range(n):                                    # :444
                    x1 = hx[j]                                        # :445
                    y1 = hy[j]                                        # :446
                    dx = x1 - x0                                      # :447
                    dy = y1 - y0                                      # :448
                    dist = dx * xnorm + dy * ynorm                    # :449
                    if dist > max_dist:                               # :450
                        max_dist = dist                               # :451
                        xy_ei[0] = x1                                 # :452
                        xy_ei[1] = y1                                 # :453
                        xy_ei[2] = xy_ei[0] - (xnorm / pw * dist) / pw  # :454
                        xy_ei[3] = xy_ei[1] - (ynorm / ph * dist) / ph  # :455
            if max_dist < min_feret:                                  # :458
                min_feret = max_dist                                  # :459
                xy_end = xy_ei[:]                                     # :460
        a[2] = min_feret                                              # :463
        a[FERET_ARRAY_POINTOFFSET + 4:FERET_ARRAY_POINTOFFSET + 8] = xy_end  # :464
        return a                                                      # :465

    def get_float_convex_hull(self):
        """`Roi.getFloatConvexHull()` (`Roi.java:478-481`) via `FloatPolygon.getConvexHull()`
        (`FloatPolygon.java:155-218`), and `ShapeRoi.getFloatConvexHull()`
        (`ShapeRoi.java:1175-1178`).

        Returns `(xs, ys)` of float convex hull vertices in image pixel coordinates. For
        `OVAL`, flattens `Ellipse2D.Double(x-0.0004, y-0.0004, w+0.0008, h+0.0008)` directly
        (`OvalRoi.java:337-339`, `ShapeRoi.FLATNESS`) while leaving `float_polygon()`'s
        refusal intact for `xy_writer` callers.
        """
        if self.type == OVAL:
            xs, ys = _oval_float_polygon(self.x, self.y, self.width, self.height)
        elif self.type == COMPOSITE:                                  # ShapeRoi.java:1175-1178
            from pyfiji.ij1 import shape_roi
            res = shape_roi.get_float_polygon(self, 0.1, False, False, True)
            if res is None:
                return [], []
            xs, ys, n = res
            xs, ys = xs[:n], ys[:n]
        elif (
            self.type in (POLYGON, FREEROI, TRACED_ROI, POLYLINE, FREELINE, ANGLE, POINT)
            and not self.xs
            and self.x_spline is None
        ):
            return [], []
        else:
            xs, ys = self.float_polygon()
        return _convex_hull(xs, ys)

    def get_convex_hull(self):
        """`Roi.getConvexHull()` (`Roi.java:471-474`) — rounded integer convex hull `(xs, ys)`."""
        fx, fy = self.get_float_convex_hull()
        return to_int_r(fx), to_int_r(fy)

    def get_inverse(self, imp=None):
        """`Roi.getInverse(ImagePlus)`, Roi.java:1549-1556.

            if (!isArea()) return null;
            Roi fullImage = (imp == null) ? new Roi(0,0, 2000000000, 2000000000)
                                          : new Roi(0,0, imp.getWidth(), imp.getHeight());
            ShapeRoi s = (this instanceof ShapeRoi) ? (ShapeRoi)(this.clone()) : new ShapeRoi(this);
            if (s == null) return null;
            ShapeRoi inverse = s.xor(new ShapeRoi(fullImage));
            return inverse.trySimplify();

        Builds the symmetric difference of this area selection against the full-image rectangle
        ``(0, 0, w, h)`` (or ``2_000_000_000`` square when ``imp is None``) as an even-odd
        ``shape_roi.Path`` and simplifies via ``shape_roi.try_simplify`` (plus exact single-edge
        rectangle complements and duplicate full-image subpath cancellation so double-inversion
        round-trips to the original selection).
        """
        from pyfiji.ij1 import shape_roi

        if not self.is_area():                                    # :1550
            return None
        fw, fh = ((2000000000, 2000000000) if imp is None         # :1551
                  else (max(int(imp.width), 1), max(int(imp.height), 1)))
        if self.type == RECTANGLE:
            rx, ry, rw, rh = (self.float_bounds() if (self.sub_pixel and self.bounds is not None)
                              else (float(self.x), float(self.y), float(self.width), float(self.height)))
            if self.corner_diameter > 0:
                rr_path = _round_rect_path(rx, ry, rw, rh, float(self.corner_diameter))
                rxs, rys, _ = shape_roi.get_float_polygon(
                    shape_roi.new(rr_path), shape_roi.FILL_FLATNESS, False, False, True)
                path = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
                path.append_polygon([0.0, float(fw), float(fw), 0.0],
                                    [0.0, 0.0, float(fh), float(fh)], 4)
                path.append_polygon(rxs, rys, len(rxs))
                shape = shape_roi.new(path)
                if len(_split_path_subpaths(shape.shape.segments)) > 1:
                    return shape
                return shape_roi.try_simplify(shape)
            if rx == 0.0 and ry == 0.0 and rw == float(fw) and rh == float(fh):
                return shape_roi.new(shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD))
            if rx == 0.0 and rw == float(fw):
                if ry == 0.0 and 0.0 < rh < float(fh):
                    return (Roi(0, int(rh), fw, fh - int(rh)) if rh.is_integer()
                            else of_doubles(0.0, rh, float(fw), float(fh) - rh))
                if ry > 0.0 and ry + rh == float(fh):
                    return (Roi(0, 0, fw, int(ry)) if ry.is_integer()
                            else of_doubles(0.0, 0.0, float(fw), ry))
            if ry == 0.0 and rh == float(fh):
                if rx == 0.0 and 0.0 < rw < float(fw):
                    return (Roi(int(rw), 0, fw - int(rw), fh) if rw.is_integer()
                            else of_doubles(rw, 0.0, float(fw) - rw, float(fh)))
                if rx > 0.0 and rx + rw == float(fw):
                    return (Roi(0, 0, int(rx), fh) if rx.is_integer()
                            else of_doubles(0.0, 0.0, rx, float(fh)))
            xs, ys = [rx, rx + rw, rx + rw, rx], [ry, ry, ry + rh, ry + rh]
            path = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
            path.append_polygon([0.0, float(fw), float(fw), 0.0],
                                [0.0, 0.0, float(fh), float(fh)], 4)
            path.append_polygon(xs, ys, 4)
            return shape_roi.try_simplify(shape_roi.new(path))    # :1554-1555
        if self.type == OVAL:
            xs, ys = _oval_float_polygon(self.x, self.y, self.width, self.height,
                                         flatness=shape_roi.FILL_FLATNESS)
            path = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
            path.append_polygon([0.0, float(fw), float(fw), 0.0],
                                [0.0, 0.0, float(fh), float(fh)], 4)
            path.append_polygon(xs, ys, len(xs))
            shape = shape_roi.new(path)
            if len(_split_path_subpaths(shape.shape.segments)) > 1:
                return shape
            return shape_roi.try_simplify(shape)
        if self.type in (POLYGON, FREEROI, TRACED_ROI):
            if not self.xs:
                return Roi(0, 0, fw, fh)
            xs, ys = self.float_polygon()
            path = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
            path.append_polygon([0.0, float(fw), float(fw), 0.0],
                                [0.0, 0.0, float(fh), float(fh)], 4)
            path.append_polygon(xs, ys, len(xs))
            shape = shape_roi.new(path)
            if len(_split_path_subpaths(shape.shape.segments)) > 1:
                return shape
            return shape_roi.try_simplify(shape)
        if self.type == COMPOSITE:
            if self.shape is None or not isinstance(self.shape, shape_roi.Path):
                return None
            if self.shape.winding != shape_roi.WIND_EVEN_ODD:
                if imp is not None:
                    return shape_roi.xor_(self.clone(), Roi(0, 0, fw, fh))
                fxs, fys, _ = shape_roi.get_float_polygon(
                    self, shape_roi.FILL_FLATNESS, True, False, True)
                path = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
                path.append_polygon([0.0, float(fw), float(fw), 0.0],
                                    [0.0, 0.0, float(fh), float(fh)], 4)
                sub_x: list[float] = []
                sub_y: list[float] = []
                for px, py in zip(fxs, fys, strict=False):
                    if math.isnan(px) or math.isnan(py):
                        if sub_x:
                            path.append_polygon(sub_x, sub_y, len(sub_x))
                            sub_x.clear()
                            sub_y.clear()
                    else:
                        sub_x.append(px)
                        sub_y.append(py)
                if sub_x:
                    path.append_polygon(sub_x, sub_y, len(sub_x))
                shape = shape_roi.new(path)
                if len(_split_path_subpaths(shape.shape.segments)) > 1:
                    return shape
                return shape_roi.try_simplify(shape)
            shifted = self.shape.translated(self.x, self.y)
            subpaths = _split_path_subpaths(shifted.segments)
            full_corners = {(0.0, 0.0), (float(fw), 0.0), (float(fw), float(fh)), (0.0, float(fh))}
            removed = False
            kept = []
            for sp in subpaths:
                if not removed and _is_axis_rect_subpath(sp, full_corners):
                    removed = True
                    continue
                kept.append(sp)
            path = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
            if not removed:
                path.append_polygon([0.0, float(fw), float(fw), 0.0],
                                    [0.0, 0.0, float(fh), float(fh)], 4)
            for sp in kept:
                path.segments.extend(sp)
            shape = shape_roi.new(path)
            if len(_split_path_subpaths(shape.shape.segments)) > 1:
                return shape
            return shape_roi.try_simplify(shape)
        return None

    def get_raw_length(self):
        """`Line.getRawLength()` (`Line.java:440-442`) — uncalibrated pixel length."""
        x1d, y1d, x2d, y2d = line_ends(self)
        return math.sqrt((x2d - x1d) * (x2d - x1d) + (y2d - y1d) * (y2d - y1d))

    def get_float_angle(self, x1, y1, x2, y2, cal=None):
        """`Roi.getFloatAngle(x1, y1, x2, y2)` (`Roi.java:1926-1935`)."""
        dx = x2 - x1
        dy = y1 - y2
        if cal is not None:
            dx *= cal.pixel_width
            dy *= cal.pixel_height
        return (180.0 / math.pi) * math.atan2(dy, dx)

    def get_angle(self, cal=None):
        """`Line.getAngle()`, `PolygonRoi.getAngle()`, and `Roi.getAngle()`
        (`Line.java:425-427`, `PolygonRoi.java:776-788, :1489-1491`, `Roi.java:1921-1923`).
        """
        if self.type == LINE:
            x1d, y1d, x2d, y2d = line_ends(self)
            return self.get_float_angle(x1d, y1d, x2d, y2d, cal=cal)
        if self.type == ANGLE:
            xs = self.x_spline if self.x_spline is not None else self.xs
            ys = self.y_spline if self.y_spline is not None else self.ys
            if not xs or not ys or len(xs) < 3 or len(ys) < 3:
                return float("nan")                               # PolygonRoi.java:25
            angle1 = self.get_float_angle(xs[0], ys[0], xs[1], ys[1], cal=cal)  # PolygonRoi.java:780,783
            angle2 = self.get_float_angle(xs[1], ys[1], xs[2], ys[2], cal=cal)  # PolygonRoi.java:781,784
            degrees = abs(180.0 - abs(angle1 - angle2))           # PolygonRoi.java:786
            if degrees > 180.0:                                   # PolygonRoi.java:787
                degrees = 360.0 - degrees                         # PolygonRoi.java:788
            return degrees
        x, y, width, height = self.bounds_rect()
        return self.get_float_angle(x, y, x + width, y + height, cal=cal)

    def get_pixels(self, plane, interpolate=None):
        """`Line.getPixels()` (`Line.java:447-473`) — sampled values along a line."""
        if self.stroke_width > 1:                                 # :449, :452-471
            from pyfiji.ij1 import profile_plot
            from pyfiji.ij1.straightener import Straightener

            carrier = _PlaneCarrier(plane)
            ip2 = Straightener().straighten_line(carrier, self, 0)  # :454
            if ip2 is None:                                       # :455
                return np.empty(0, dtype=np.float64)              # :456
            return profile_plot.get_column_average_profile(
                (0, 0, ip2.width, ip2.height), ip2
            )                                                     # :459-460
        if interpolate is None:
            from pyfiji.ij1 import plot_window
            interpolate = plot_window.interpolate
        from pyfiji.ij1 import image_processor
        x1d, y1d, x2d, y2d = line_ends(self)
        return image_processor.get_line(plane, x1d, y1d, x2d, y2d, interpolate=interpolate)

    def equals(self, other):
        """`Roi.equals(Object)`, Roi.java:2403-2412 — **three fields, not the whole object.**

            if (type!=roi2.getType()) return false;
            if (!getBounds().equals(roi2.getBounds())) return false;
            if (getLength()!=roi2.getLength()) return false;
            return true;

        A **method and not `__eq__`**, which is the one decision in it. This class is a
        dataclass and `==` is the generated field-by-field comparison, which half the suite
        reads — `imp.overlay == [Roi(1, 1, 2, 2)]` and its kin — and which is a stronger
        test than ij1's: two ROIs with the same box and different stroke colours are `==`
        here and `equals` there. Overriding `__eq__` would quietly widen every one of those
        assertions, so ij1's question gets ij1's name and Python's keeps Python's.

        `RoiManager.addRoi:398` is the one caller in this tree and it is what the difference
        is about: the manager stores a **clone** with a position and a name written onto it
        (`:413-418`), so a field-by-field `==` against the image's live selection answers
        false and the duplicate test would never fire.
        """
        if not isinstance(other, Roi):                            # :2404
            return False                                          # :2411
        if self.type != other.type:                               # :2406
            return False
        if self.bounds_rect() != other.bounds_rect():             # :2407
            return False
        return self.get_length() == other.get_length()            # :2408-2409

    # -- geometry and position, as Duplicator uses them (#94) ---------------
    def is_area(self):
        """`Roi.isArea`, Roi.java:2306-2308.

            return (type>=RECTANGLE && type<=TRACED_ROI) || type==COMPOSITE;

        A **range plus one**, not a set, so the five area types are the first five constants
        and `COMPOSITE` is bolted on at 9 because `ShapeRoi` arrived later. Everything
        between — `LINE`, `POLYLINE`, `FREELINE`, `ANGLE` — is not an area, and neither is
        `POINT` at 10.

        `Duplicator` asks it three times and each time to decide whether a **crop rectangle**
        exists at all (`:236`, `:353`, `:405`): a line selection duplicates the whole plane.
        `run(String)` asks a fourth time for a different purpose (`:103`) — whether to put
        the shape on the *output* — and there the answer is combined with
        `getType()!=RECTANGLE`, so only the three non-rectangular area types reach it.
        """
        return (RECTANGLE <= self.type <= TRACED_ROI) or self.type == COMPOSITE

    def bounds_rect(self):
        """`Roi.getBounds()` as `(x, y, width, height)` — the tuple `image_processor.set_roi`
        and `overlay` take.

        A method rather than four attribute reads because ij1's is a method whose subclasses
        override it, and because the polygon family's box is **derived** from `xs`/`ys`
        rather than stored beside them (see the class docstring). Nothing here derives it
        yet: `roi_decoder` writes both, so the two agree by construction, and a `bounds_rect`
        that recomputed would be a second spelling of one rule."""
        return self.x, self.y, self.width, self.height

    def float_bounds(self):
        """`Roi.getFloatBounds()`, Roi.java:499-504 — `bounds` if there is one, else the box.

            if (bounds!=null)
                return new Rectangle2D.Double(bounds.x, bounds.y, bounds.width, bounds.height);
            else
                return new Rectangle2D.Double(x, y, width, height);

        Returned as `(x, y, width, height)` of floats, which is `bounds_rect`'s tuple with
        the type it is named for. **A base-class method with no override in the tree** — the
        polygon family keeps `bounds` in step with `xs`/`ys` rather than recomputing here,
        which is the arrangement the class docstring above describes — so this one reading
        answers for every selection type, including the three `float_polygon` refuses.

        `ij.plugin.Coordinates:45` is the caller [#316](https://github.com/aseeber/PyFiji/issues/316)
        built it for, and it reads the **width and height** rather than the corners: a
        selection whose box is `0x0` puts that row in its *Point Coordinates* mode
        (`Coordinates.java:46-47`), so the difference between a `bounds` of `None` and one
        of zero size decides which of three dialogs a click gets.
        """
        if self.type == LINE:
            # Line.java:350-364 builds the rectangle returned by Roi.java:499-504.
            # PyFiji stores the ordered endpoints in bounds, so derive it on read.
            x1, y1, x2, y2 = map(float, line_ends(self))
            return min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1)
        if self.bounds is not None:                               # :500
            bx, by, bw, bh = self.bounds
            return float(bx), float(by), float(bw), float(bh)     # :501
        return (float(self.x), float(self.y),                     # :503
                float(self.width), float(self.height))

    def sub_pixel_resolution(self):
        """`Roi.subPixelResolution()`, Roi.java:2367-2369 — **and the two classes that
        answer it with a literal instead of the field.**

            Roi.java:2367-2369       return subPixel;
            Line.java:654-657        return true;      // "Always returns true."
            PointRoi.java:614-617    return true;      // "Always returns true."

        So this is not `sub_pixel` under another name, and a caller that reads the field
        where ij1 calls the method gets the wrong answer for two of the eleven selection
        types. It is not a distinction with no consequence: `Line`'s own constructors never
        touch the field — `Line(int,int,int,int)` delegates to the double form, which opens
        `super((int)(ox1+0.5), (int)(oy1+0.5), 0, 0)`, the **integer** `Roi` constructor
        (`Line.java:27-42`) — so every line in the tree carries `subPixel == false` and
        reports `true`, and `PointRoi` reaches the field-setting float constructor but would
        report `true` either way.

        [#450](https://github.com/aseeber/PyFiji/issues/450) is the ticket that needed it.
        `XYWriter.saveXYCoordinates:48` forks the whole row on this one call, so a line drawn
        at whole pixels on an uncalibrated image writes `1.0000\\t1.0000` where a rectangle at
        the same coordinates writes `1\\t1` — measured as `line` against `rect` in
        `docs/wayfinder/xy-writer-reference.tsv`, and `env.roi.line` is `true` beside
        `env.roi.rect`'s `false`.

        **`roi_encoder.py:279` reads the field and is right to**, which is worth stating
        because it looks like the drift this method exists to stop. `RoiEncoder.java:162`'s
        gate is `subPixelResolution() && (type==rect || type==oval)`, and neither class that
        lies about the predicate can pass the second half — `POINT` is refused by name at
        `roi_encoder.py:294-299` and `LINE` is not in the pair — so the two spellings cannot
        disagree about a byte. The field is also what `:82-83`'s overflow promotion writes,
        and that is a field and not a method.

        The `sub_pixel` field's own comment used to say *"`Line` sets it in its own
        constructor"*. The outcome it drew from that was right and the mechanism was not, and
        the difference is this method: nothing sets it, and `Line` overrides the reader.
        """
        if self.type in (LINE, POINT):                            # Line:655, PointRoi:616
            return True
        return self.sub_pixel                                     # :2368

    def enable_sub_pixel_resolution(self):
        """`Roi.enableSubPixelResolution()`, Roi.java:2638-2641 — two assignments.

            bounds = new Rectangle2D.Double(getXBase(), getYBase(),
                                            getFloatWidth(), getFloatHeight());
            subPixel = true;

        The four getters are `getFloatBounds`' four fields read one at a time
        (`:2611-2623`, `:2596-2606`), so `float_bounds` above answers all of them and the
        first statement is a promotion of the integer box **only when there is no float box
        already** — on a selection that has one it rewrites `bounds` with itself.

        **Its one caller in the tree is a writer, and that is the whole reason this method is
        worth having as a method.** `RoiEncoder.java:82-83` calls it on any selection whose
        box reaches past 60000, where the format's signed shorts would wrap — so *saving a
        ROI changes the ROI*, and a port that promoted into a local would write ij1's bytes
        and leave a different selection behind. `roi_encoder._write` calls this, and the
        `huge` case of `docs/wayfinder/roi-writer-reference.tsv` is the measurement: it grades
        the selection after the save as well as the file
        ([#430](https://github.com/aseeber/PyFiji/issues/430)).
        """
        # RoiEncoder needs the original line endpoints even after promotion.
        self.bounds = line_ends(self) if self.type == LINE else self.float_bounds()  # :2639
        self.sub_pixel = True                                     # :2640

    def polygon(self):
        """`Roi.getPolygon()`, Roi.java:558-570 — **the outline as ints**, and its three
        overrides.

            Roi.java:558-570          the four corners of the *integer* box
            OvalRoi.java:317-334      the mask, traced by a Wand
            PolygonRoi.java:1549-1571 its own vertices, rounded if they are floats
            Line.java:498-501         toIntR of getFloatPolygon

        `float_polygon` below is the other half and the two are **not** one outline at two
        precisions. `Roi.getPolygon` on a sub-pixel rectangle answers the corners of the
        enclosing int box, so `new Roi(3.25,2.5,7.5,5.25)` gives `3,2;11,2;11,8;3,8` where
        its float polygon gives `3.25,2.5;10.75,2.5;…`; an oval's int outline is a staircase
        of mask corners and its float one is an ellipse through `ShapeRoi`. Both readings are
        `env.poly.<kind>` and `env.fpoly.<kind>` in `docs/wayfinder/xy-writer-env.tsv`, eleven
        selections apiece, and `tools/xy_writer_survey.py --compare` grades every one.

        **The polygon family's two arms differ by more than a rounding**, which is the arm
        that would have been guessed wrong: ij1 keeps `xpf` *relative to `getXBase()`* and
        `getPolygon` rounds the relative value and then adds the **integer** `x`, so the two
        offsets are not the same number. PyFiji keeps `xs`/`ys` absolute (see the class
        docstring), so the relative value has to be reconstructed before it is rounded —
        `toIntR(abs - base) + x` and never `toIntR(abs)`. `polyf` is the case that tells them
        apart: `2.5, 11.25, 6.75` off a base of `2.5` and an `x` of `2` answers `2, 11, 6`,
        where rounding the absolute values answers `3, 11, 7`.
        """
        if self.type == OVAL:                                     # OvalRoi:317-334
            return oval_polygon(self.x, self.y, self.width, self.height)
        if self.type == LINE:                                     # Line:498-501
            xs, ys = line_polygon(self)
            return to_int_r(xs), to_int_r(ys)
        if self.x_spline is not None:                             # PolygonRoi:1552-1555
            base_x, base_y = self._float_base()
            return ([int(v - base_x) + self.x for v in self.x_spline],
                    [int(v - base_y) + self.y for v in self.y_spline])
        if self.xs:                                               # PolygonRoi:1549-1571
            if self.sub_pixel:                                    # `xpf!=null`, :1556-1558
                base_x, base_y = self._float_base()
                return ([v + self.x for v in to_int_r([v - base_x for v in self.xs])],
                        [v + self.y for v in to_int_r([v - base_y for v in self.ys])])
            return [int(v) for v in self.xs], [int(v) for v in self.ys]   # :1560-1562
        x, y, w, h = self.x, self.y, self.width, self.height       # :560-568
        return [x, x + w, x + w, x], [y, y, y + h, y + h]

    def _float_base(self):
        """`(getXBase(), getYBase())`, Roi.java:2611-2623 — `bounds` if there is one, else
        the integer origin.

        Two readers, both of them the polygon family's: `polygon` above subtracts it to get
        back the relative `xpf` ij1 stores, and `float_polygon` below adds it back. A private
        rather than a pair of methods because `float_bounds` above already answers the same
        question for every other caller and this is the one place the *origin* alone is
        wanted.
        """
        if self.bounds is not None:
            return float(self.bounds[0]), float(self.bounds[1])
        return float(self.x), float(self.y)

    def float_polygon(self):
        """`Roi.getFloatPolygon()`, Roi.java:572-593 — **the outline, as `(xs, ys)` floats.**

            if (cornerDiameter>0) { ShapeRoi s = new ShapeRoi(this); return s.getFloatPolygon(); }
            else if (subPixelResolution() && bounds!=null) { ... the four float corners ... }
            else { Polygon p = getPolygon(); return new FloatPolygon(toFloat(p.xpoints), ...); }

        Three arms in the base class and **an override per family**, which is why this reads
        the `type` where ij1 dispatches on the class:

          * `Roi.getPolygon()` (`:558-570`) is the four corners of the box — the arm a
            rectangle takes, and the one `RoiScaler` scales for `Overlay.scale`;
          * `PolygonRoi.getFloatPolygon()` (`:1575-1596`) returns its own vertices, which
            are `xs`/`ys` here — absolute on this side and `xpf + getXBase()` on ij1's, which
            is the same number by two routes (`polygon` above is where the two routes part);
          * `OvalRoi.getFloatPolygon()` (`OvalRoi.java:337-339`) is **not** the mask trace its
            `getPolygon` is: it builds a `ShapeRoi` from an `Ellipse2D.Double` grown by
            `0.0008` on each axis and flattens that, so ij1 answers a 24-point ellipse where
            the int accessor answers a 20-point staircase. Refused, and refused by the right
            name — `env.fpoly.oval` is the measurement of what is missing, and the oval is the
            one selection whose two accessors disagree about the *shape* and not the
            precision;
          * `Line.getFloatPolygon()` (`Line.java:509-539`) is the two endpoints, or the four
            corners of the band when the stroke is wider than one — `line_polygon` below, and
            the arm this method reaches first because a decoded line carries `xs` as well.

        The `cornerDiameter>0` arm needs `ShapeRoi` too, which ADR 0007 declines; PyFiji's
        `corner_diameter` is only ever written by `roi_encoder`'s round trip.

        **The class dispatch runs before the base's three arms**, which is what ij1's virtual
        call does and what this method got wrong until
        [#450](https://github.com/aseeber/PyFiji/issues/450): a `LINE` reached the `xs` arm
        whenever `roi_decoder` had given it vertices, and answered its *vertices* where ij1
        answers `x1d,y1d,x2d,y2d` off `bounds`. `RoiScaler` could not see it — `roi_scaler.py:169`
        refuses `LINE` and `POINT` three statements above its call — so the defect had no
        reader until `XYWriter.saveXYCoordinates:49` became one.
        """
        if self.type == OVAL:                                     # OvalRoi:337-339
            return _oval_float_polygon(self.x, self.y, self.width, self.height)
        if self.type == LINE:                                     # Line:509-539
            return line_polygon(self)
        if self.type == COMPOSITE:                                # ShapeRoi:1187-1189
            from pyfiji.ij1 import shape_roi

            res = shape_roi.get_float_polygon(self, shape_roi.FLATNESS, False, False, True)
            if res is None:
                return [], []
            return list(res[0]), list(res[1])
        if self.corner_diameter > 0:                              # :574-576
            from pyfiji.ij1 import shape_roi

            rr_path = _round_rect_path(
                float(self.x), float(self.y),
                float(self.width), float(self.height),
                float(self.corner_diameter),
            )
            res = shape_roi.get_float_polygon(
                shape_roi.new(rr_path), shape_roi.FLATNESS, False, False, True)
            if res is None:
                return [], []
            return list(res[0]), list(res[1])
        if self.x_spline is not None:                             # PolygonRoi:1581-1585
            return [float(v) for v in self.x_spline], [float(v) for v in self.y_spline]
        if self.xs:                                               # PolygonRoi's override
            return [float(v) for v in self.xs], [float(v) for v in self.ys]
        if self.type != RECTANGLE:
            return [], []
        if self.sub_pixel and self.bounds is not None:            # :577-588
            bx, by, bw, bh = (float(v) for v in self.bounds)
            return ([bx, bx + bw, bx + bw, bx], [by, by, by + bh, by + bh])
        # :590-591 over `Roi.getPolygon()`'s four corners (`:558-570`), which are the box's
        # and are therefore **one pixel wider than the pixels the selection covers** — the
        # far corner is `x+width`, not `x+width-1`. That is the same half-open box
        # `contains` above is about, and it is what makes a scaled rectangle's polygon
        # enclose the same area.
        x, y, w, h = self.x, self.y, self.width, self.height
        return ([float(x), float(x + w), float(x + w), float(x)],
                [float(y), float(y), float(y + h), float(y + h)])

    def copy_attributes(self, other):
        """`Roi.copyAttributes(Roi)`, Roi.java:2021-2027 — five fields, one of them a setter.

            this.strokeColor = roi2.strokeColor;
            this.fillColor = roi2.fillColor;
            this.setStrokeWidth(roi2.getStrokeWidth());
            this.setName(roi2.getName());
            this.group = roi2.group;

        **The stroke width goes through its setter and the other four do not**, so copying
        attributes from a ROI with a width also sets `scaleStrokeWidth` on the copy — options
        bit 8192 in a saved blob (`set_stroke_width` above). Two of `RoiScaler.scale`'s
        callers then overwrite the width again with `width*xscale` (`RoiScaler.java:117-119`),
        which is why the copy has to happen first.

        The stroke *colour* is the raw field rather than `setStrokeColor`, so no listener
        fires and a null stays null — which is the difference between *"this ROI has no
        colour"* and *"this ROI is the preference's colour"* (`color` above).
        """
        self.stroke_color = other.stroke_color                    # :2022
        self.fill_color = other.fill_color                        # :2023
        self.set_stroke_width(other.stroke_width)                 # :2024
        self.name = other.name                                    # :2025, `setName`
        self.group = other.group                                  # :2026

    def set_group(self, group):
        """`Roi.setGroup(int)`, Roi.java:1887-1898 — the group, **and the stroke colour**.

        ij1's own javadoc: *"Sets the group of this Roi, and updates stroke color
        accordingly."* The two writes are not symmetric: a group above 0 takes
        `getGroupColor(group)` (`:1892`), and only a move *from* a non-zero group back to 0
        clears the colour (`:1893-1894`) — so setting group 0 on a ROI that was already in
        group 0 leaves a hand-set stroke colour alone.

        The range is 0..255 inclusive and `ValueError` stands in for ij1's
        `IllegalArgumentException` (`:1889-1890`), the same substitution
        `set_default_group` above makes.

        The colour goes to the field rather than through a setter, which is what
        `copy_attributes` above does too, and for the same reason: PyFiji's `Roi` has no
        `setStrokeColor` listener to fire.

        NOT TRANSCRIBED: `if (imp!=null) imp.draw()` (`:1896-1897`). ADR 0007's `Roi` holds
        no `ImagePlus`, so there is no image here to repaint.
        """
        if group < 0 or group > 255:                              # :1889
            raise ValueError(f"Invalid group: {group}")           # :1890
        if group > 0:                                             # :1891
            self.stroke_color = get_group_color(group)            # :1892
        if group == 0 and self.group > 0:                         # :1893
            self.stroke_color = None                              # :1894
        self.group = group                                        # :1895

    def set_location(self, x, y):
        """`Roi.setLocation(int,int)`, Roi.java:255-270 — the part that moves the box.

        `Duplicator` calls it once, at `:108` and `:580`, to put a cropped non-rectangular
        selection on the output **at the origin** — because the output's pixels start where
        the selection's bounds did, so the shape has to move by the same amount.

        NOT TRANSCRIBED: the `cachedMask` invalidation and the `startX`/`oldX` drag
        bookkeeping at `:258-259` — PyFiji has no mask cache and no drag state. The
        `bounds` translate (`:260-269`) and the `LINE` endpoint shift
        (`Line.java:659-666`) are transcribed; the `xs`/`ys` vertices **are** moved,
        because they are the truth for the polygon family and leaving them behind would put
        the box in one place and the outline in another.

        **The citation said `:1017-1035` until [#447](https://github.com/aseeber/PyFiji/issues/447)**,
        which is inside `getMask` in the pinned 1.54p tree. Nothing read it, which is the
        point: a line number no test can check is a claim with no oracle, and
        `tests/test_translator.py::test_the_overlay_and_roi_citations_name_the_methods_they_quote`
        is now the oracle for this one and for the three beside it.
        """
        if self.type == LINE:                                     # Line.java:659-666
            x1d, y1d, x2d, y2d = line_ends(self)
            bx = min(x1d, x2d)
            by = min(y1d, y2d)
            nx1 = float(x) + (x1d - bx)
            ny1 = float(y) + (y1d - by)
            nx2 = float(x) + (x2d - bx)
            ny2 = float(y) + (y2d - by)
            nbx, nby = min(nx1, nx2), min(ny1, ny2)
            nbw, nbh = abs(nx2 - nx1), abs(ny2 - ny1)
            self.x, self.y, self.width, self.height = int_bounds(nbx, nby, nbw, nbh, True)
            self.bounds = (nx1, ny1, nx2, ny2)
            return
        dx, dy = x - self.x, y - self.y
        old_bx, old_by = self._float_base()
        self.x, self.y = x, y                                     # :256-257
        if self.bounds is not None:                               # :260-269
            from pyfiji.ij1.java_math import cast_int
            dx_f = x - old_bx
            dy_f = y - old_by
            if cast_int(old_bx) != old_bx or cast_int(old_by) != old_by:  # :261
                self.width = int(math.ceil(self.bounds[2]))       # :263
                self.height = int(math.ceil(self.bounds[3]))      # :264
            self.bounds = (float(x), float(y), float(self.bounds[2]), float(self.bounds[3]))  # :266-267
            if self.xs:
                self.xs = tuple(v + dx_f for v in self.xs)
                self.ys = tuple(v + dy_f for v in self.ys)
            if self.x_spline is not None:
                self.x_spline = tuple(v + dx_f for v in self.x_spline)
                self.y_spline = tuple(v + dy_f for v in self.y_spline)
            if self.type in (POLYGON, FREEROI, TRACED_ROI, POLYLINE, FREELINE, ANGLE, POINT):  # :268
                self.x, self.y, self.width, self.height = int_bounds(
                    *self.bounds, self.is_line_or_point()
                )
            return
        if self.xs:
            self.xs = tuple(v + dx for v in self.xs)
            self.ys = tuple(v + dy for v in self.ys)
        if self.x_spline is not None:
            self.x_spline = tuple(v + dx for v in self.x_spline)
            self.y_spline = tuple(v + dy for v in self.y_spline)

    def set_location_double(self, x: float, y: float) -> None:
        """`Roi.setLocation(double, double)` (`Roi.java:273-291`),
        `PolygonRoi.setLocation(double, double)` (`PolygonRoi.java:1689-1693`), and
        `Line.setLocation(double, double)` (`Line.java:664-666`).
        """
        x = float(x)
        y = float(y)
        if self.type == LINE:                                     # Line.java:664-666
            x1d, y1d, x2d, y2d = line_ends(self)
            bx = min(x1d, x2d)
            by = min(y1d, y2d)
            nx1 = x + (x1d - bx)
            ny1 = y + (y1d - by)
            nx2 = x + (x2d - bx)
            ny2 = y + (y2d - by)
            nbx, nby = min(nx1, nx2), min(ny1, ny2)
            nbw, nbh = abs(nx2 - nx1), abs(ny2 - ny1)
            self.x, self.y, self.width, self.height = int_bounds(nbx, nby, nbw, nbh, True)
            self.bounds = (nx1, ny1, nx2, ny2)
            return
        from pyfiji.ij1.java_math import cast_int
        ix, iy = cast_int(x), cast_int(y)
        if ix == x and iy == y:                                   # Roi.java:275
            old_bx, old_by = self._float_base()
            if self.bounds is not None:                           # Roi.java:260-269
                dx_f = x - old_bx
                dy_f = y - old_by
                if cast_int(old_bx) != old_bx or cast_int(old_by) != old_by:
                    self.width = int(math.ceil(self.bounds[2]))
                    self.height = int(math.ceil(self.bounds[3]))
                self.bounds = (float(ix), float(iy), float(self.bounds[2]), float(self.bounds[3]))
                self.x, self.y = ix, iy
                if self.xs:
                    self.xs = tuple(v + dx_f for v in self.xs)
                    self.ys = tuple(v + dy_f for v in self.ys)
                if self.x_spline is not None:
                    self.x_spline = tuple(v + dx_f for v in self.x_spline)
                    self.y_spline = tuple(v + dy_f for v in self.y_spline)
                if self.type in (POLYGON, FREEROI, TRACED_ROI, POLYLINE, FREELINE, ANGLE, POINT):
                    self.x, self.y, self.width, self.height = int_bounds(
                        *self.bounds, self.is_line_or_point()
                    )
            else:
                self.set_location(ix, iy)
            return
        old_bx, old_by = self._float_base()
        dx_f = x - old_bx
        dy_f = y - old_by
        if self.bounds is not None:                               # Roi.java:274,277-284
            self.bounds = (x, y, float(self.bounds[2]), float(self.bounds[3]))
        else:                                                     # Roi.java:285-288
            self.bounds = (x, y, float(self.width), float(self.height))
        self.x, self.y = ix, iy
        if self.xs:
            self.xs = tuple(v + dx_f for v in self.xs)
            self.ys = tuple(v + dy_f for v in self.ys)
        if self.x_spline is not None:
            self.x_spline = tuple(v + dx_f for v in self.x_spline)
            self.y_spline = tuple(v + dy_f for v in self.y_spline)
        if self.type in (POLYGON, FREEROI, TRACED_ROI, POLYLINE, FREELINE, ANGLE, POINT):  # :289
            self.x, self.y, self.width, self.height = int_bounds(
                *self.bounds, self.is_line_or_point()
            )
        self.sub_pixel = True                                     # Roi.java:290

    def get_rotation_center(self) -> tuple[float, float]:
        """`Roi.getRotationCenter()` (`Roi.java:2680-2689`) and `Line.getRotationCenter()` (`Line.java:668-674`)."""
        if self.type == LINE:                                     # Line.java:668-674
            x1d, y1d, x2d, y2d = line_ends(self)
            return _f32(x1d + (x2d - x1d) / 2.0), _f32(y1d + (y2d - y1d) / 2.0)
        rx, ry, rw, rh = self.float_bounds()                      # Roi.java:2682
        if math.isnan(self.x_center):                             # Roi.java:2683
            self.x_center = rx + rw / 2.0                         # Roi.java:2684
            self.y_center = ry + rh / 2.0                         # Roi.java:2685
        return _f32(self.x_center), _f32(self.y_center)           # Roi.java:2687

    def set_rotation_center(self, x: float, y: float) -> None:
        """`Roi.setRotationCenter(double, double)` (`Roi.java:2691-2694`)."""
        self.x_center = float(x)                                  # :2692
        self.y_center = float(y)                                  # :2693

    def exit_constructing_mode(self) -> None:
        """`PolygonRoi.exitConstructingMode()` (`PolygonRoi.java:602-607`)."""
        if self.type == POLYLINE and self.state == CONSTRUCTING:  # :603
            self.state = NORMAL

    def is_spline_fit(self) -> bool:
        """`PolygonRoi.isSplineFit()` (`PolygonRoi.java:1015-1017`)."""
        return self.x_spline is not None

    def remove_spline_fit(self) -> None:
        """`PolygonRoi.removeSplineFit()` (`PolygonRoi.java:1009-1012`)."""
        self.x_spline = None
        self.y_spline = None

    def fit_spline(self, evaluation_points: int | None = None, *, mag: float = 1.0) -> None:
        """`PolygonRoi.fitSpline()` / `fitSpline(int)` (`PolygonRoi.java:926-1007`)."""
        if evaluation_points is None:                             # :996-1007
            length = self.get_length(cal=None)                    # :997, getUncalibratedLength()
            evaluation_points = int(length / 2.0)                 # :998
            if mag < 1.0:                                         # :1001-1002
                evaluation_points = int(evaluation_points * mag)
            if evaluation_points < 100:                           # :1004-1005
                evaluation_points = 100
        xs, ys = _compute_spline(self, evaluation_points)         # :927
        _apply_spline(self, xs, ys)                               # :928

    def fit_spline_for_straightening(self) -> None:
        """`PolygonRoi.fitSplineForStraightening()` (`PolygonRoi.java:1022-1027`)."""
        eval_pts = int(self.get_length(cal=None) * 2.0) + 1       # :1024
        xs, ys = _compute_spline(self, eval_pts)                  # :1024
        xs_eq, ys_eq = _get_equidistant_points(xs, ys, len(xs), 1.0)  # :1025
        _apply_spline(self, xs_eq, ys_eq)                         # :1026

    def get_interpolated_polygon(
        self, interval: float = 1.0, smooth: bool = False
    ) -> tuple[list[float], list[float]]:
        """`Roi.getInterpolatedPolygon(double, boolean)` (`Roi.java:626-736`) and
        `PolygonRoi.getInterpolatedPolygon(double, boolean)` (`PolygonRoi.java:1605-1620`).
        """
        if self.type == LINE:                                     # Roi.java:627
            x1, y1, x2, y2 = line_ends(self)
            px = [_f32(x1), _f32(x2)]
            py = [_f32(y1), _f32(y2)]
        elif self.type == OVAL:                                   # OvalRoi.java:337-339
            px, py = _oval_float_polygon(self.x, self.y, self.width, self.height)
        else:
            px, py = self.float_polygon()
            px = [_f32(v) for v in px]
            py = [_f32(v) for v in py]
        if smooth and self.type in (TRACED_ROI, FREEROI, FREELINE):  # PolygonRoi:1607-1618
            n_p = len(px)
            for i in range(1, n_p - 2):
                px[i] = _f32((px[i - 1] + px[i] + px[i + 1]) / 3.0)
                py[i] = _f32((py[i - 1] + py[i] + py[i + 1]) / 3.0)
            if self.type != FREELINE and n_p >= 2:
                px[0] = _f32((px[n_p - 1] + px[0] + px[1]) / 3.0)
                py[0] = _f32((py[n_p - 1] + py[0] + py[1]) / 3.0)
                px[n_p - 1] = _f32((px[n_p - 2] + px[n_p - 1] + px[0]) / 3.0)
                py[n_p - 1] = _f32((py[n_p - 2] + py[n_p - 1] + py[0]) / 3.0)
        return _get_interpolated_polygon(px, py, interval, self.is_line())

    def translate(self, dx, dy):
        """`Roi.translate(double,double)`, Roi.java:293-302 — **two arms and one predicate.**

            boolean intArgs = (int)dx==dx && (int)dy==dy;
            if (subPixelResolution() || !intArgs) {
                Rectangle2D r = getFloatBounds();
                setLocation(r.getX()+dx, r.getY()+dy);
            } else {
                Rectangle r = getBounds();
                setLocation(r.x+(int)dx, r.y+(int)dy);
            }

        **`Overlay.translate`'s two overloads both land here**, so the `int` one is not the
        integer arm: `translate(int,int)` (`Overlay.java:188-191`) widens its arguments and
        this predicate decides again, and a **subpixel** ROI therefore takes the *float*
        `setLocation` even for a whole-pixel move. That is the arm
        [#447](https://github.com/aseeber/PyFiji/issues/447) found `ij1/overlay.py` answering
        wrongly: it called `set_location(roi.x + dx, roi.y + dy)` for every ROI, which is
        this method's `else` branch unconditionally.

        `subPixelResolution()` is `Roi.java:2367-2369`, a plain `return subPixel`, and
        `set_location` above is what *sets* that flag in ij1's float overload (`:290`) — so
        one float move makes every later move a float one.

        The float arm calls `set_location_double` (`Roi.setLocation(double,double)`,
        `:272-291`) to update `bounds`, `sub_pixel`, and float/polygon/line coordinates.
        """
        from pyfiji.ij1.float_processor import java_int  # Java's `(int)`

        int_args = (java_int(dx) == dx and java_int(dy) == dy)        # :294
        if self.sub_pixel_resolution() or not int_args:               # :295
            rx, ry, _rw, _rh = self.float_bounds()                    # :296
            self.set_location_double(rx + dx, ry + dy)                # :297
            return
        bx, by = self.x, self.y                                       # :299, `getBounds()`
        self.set_location(bx + java_int(dx), by + java_int(dy))       # :300

    def set_position(self, *args):
        """`Roi.setPosition(int)` (`:2200-2205`) and `setPosition(int,int,int)`
        (`:2221-2230`) — **two methods, and each one erases what the other set.**

            setPosition(int n)                setPosition(int c, int z, int t)
              if (n<0) n=0;                     if (channel<0) channel=0;   (× 3)
              position = n;                     this.channel = channel;     (× 3)
              channel = slice = frame = 0;       position = 0;
              hyperstackPosition = false;       hyperstackPosition = true;

        One Python method, because ij1's two differ only in arity and a caller that had to
        pick `set_position_n` or `set_position_czt` would be choosing on ij1's behalf.

        Both clamp negatives to zero and neither has an upper bound, so a position past the
        end of the stack is legal — which is what `Overlay.crop(int,int)` removes rather than
        rejects."""
        if len(args) == 1:
            n = int(args[0])
            if self.type == POINT:                                # PointRoi.java:712-724
                if n < 0 and n != POINTWISE_POSITION:             # :713-714
                    n = 0
                if n == 0:                                        # :715-716
                    self.point_positions = None
                else:                                             # :717-722
                    n_pts = len(self.xs) if self.xs is not None else 0
                    length = n_pts * 2 if self.point_counters is None else len(self.point_counters)
                    if self.point_positions is None:
                        fill = 0 if n == POINTWISE_POSITION else n
                        self.point_positions = (fill,) * length
                    elif n != POINTWISE_POSITION:
                        self.point_positions = (n,) * len(self.point_positions)
                self.hyperstack_position = False                  # :723
            else:
                self.position = max(n, 0)                         # :2201-2202
                self.channel = self.slice = self.frame = 0        # :2203
                self.hyperstack_position = False                  # :2204
        elif len(args) == 3:
            c, z, t = args
            self.channel = max(int(c), 0)                     # :2222-2223
            self.slice = max(int(z), 0)                       # :2224-2225
            self.frame = max(int(t), 0)                       # :2226-2227
            self.position = 0                                 # :2228
            self.hyperstack_position = True                   # :2229
        else:
            raise TypeError("Roi.setPosition takes 1 or 3 arguments, "
                            f"not {len(args)} (Roi.java:2200, :2221)")

    def set_position_from_image(self, imp):
        """`Roi.setPosition(ImagePlus)`, Roi.java:2238-2248 — **the third overload, and the
        one that picks between the other two.**

            if (imp==null) return;
            if (imp.isHyperStack()) {
                int channel = imp.getDisplayMode()==IJ.COMPOSITE?0:imp.getChannel();
                setPosition(channel, imp.getSlice(), imp.getFrame());
            } else if (imp.getStackSize()>1)
                setPosition(imp.getCurrentSlice());
            else
                setPosition(0);

        Its own method rather than a fourth arm of `set_position` above, because it is a
        *different* signature in ij1 and because the thing it does is choose: the other two
        are assignments and this one is the rule for which assignment a stack position makes.

        **A composite hyperstack gets channel 0 and not its channel** (`:2242`), which is ij1
        saying *every channel* for a ROI added while all of them are displayed at once —
        the one place in this class where a display mode changes what is stored.

        `isHyperStack()` is `getNDimensions()>3` (`ImagePlus.java:1296-1298`), which ADR
        0007's shape answers directly; it is spelled out here rather than called because
        `ij1/image_plus.py` has no such method and adding one for a single caller would put
        the test on the wrong class.

        [#537](https://github.com/aseeber/PyFiji/issues/537) is what needed it:
        `RoiManager.addRoi:418` is its one caller in this tree, and the position it writes is
        what `RoiManager.restore` reads back to move the image to the right slice.
        """
        from pyfiji.ij1.composite_image import COMPOSITE

        if imp is None:                                           # :2239
            return                                                # :2240
        dimensions = 2                                            # ImagePlus.java:1302
        for extent in (imp.n_channels, imp.n_slices, imp.n_frames):    # :1304-1306
            if extent > 1:
                dimensions += 1
        if dimensions > 3:                                        # :2241, isHyperStack()
            c = 0 if imp.display_mode == COMPOSITE else imp.position[0]   # :2242
            self.set_position(c, imp.position[1], imp.position[2])        # :2243
        elif imp.stack_size() > 1:                                # :2244
            self.set_position(imp.current_slice)                  # :2245
        else:
            self.set_position(0)                                  # :2247

    def c_position(self):
        """`Roi.getCPosition`, Roi.java:2253-2255 — the field, plainly."""
        return self.channel

    def z_position(self):
        """`Roi.getZPosition`, Roi.java:2259-2261 — **and it is not the field.**

            return slice==0 && !hyperstackPosition ? position : slice;

        The flat stack index doubles as the Z position for a ROI that was never given a
        (c,z,t) triple, which is how a plain stack's overlay works at all — and it means a
        ROI put at `setPosition(0,0,0)` answers **0** where an untouched one at
        `setPosition(4)` answers **4**. `Overlay.crop(c,z,t)` reads this getter and then
        writes back through `setPosition(c,z,t)`, so one pass through it converts a flat
        position into a triple; a second pass sees the triple. Measured both ways in the
        `ovl` group.
        """
        return self.position if (self.slice == 0
                                 and not self.hyperstack_position) else self.slice

    def t_position(self):
        """`Roi.getTPosition`, Roi.java:2265-2267 — the field, plainly."""
        return self.frame

    def clone(self):
        """`(Roi)roi.clone()`, Roi.java:840-856 — a shallow field copy with **one field
        deliberately not copied**.

        **This docstring cited `:2549-2560` and described a method that is not there**, both
        corrected by [#538](https://github.com/aseeber/PyFiji/issues/538). `:2549-2560` is
        `setProperties`/`getProperties`, seventeen hundred lines down; and the claim that
        clone *"also nulls the cached mask, the clipboard and the listener list on the copy"*
        is false of all three — `:841-853` is `super.clone()`, `setImage(null)`, the stroke,
        the fill and stroke colours, `imageID`, `listenersNotified = false` and a `bounds`
        clone, and it touches no mask, no clipboard and no listener list (the listener list
        is `static`; there is one for the application and a copy could not have its own).
        Found by building the registry, which is what gave `listenersNotified` a reader.

        That one line is now reproduced rather than absent: `listeners_notified` is cleared
        on the copy (`:850`), so **a clone may announce `CREATED` even when its original
        already has**. `Duplicator` clones in three places (`:94`, `:107`, `:579`) and
        `Overlay.crop` (`:233`) in a fourth, every one of them so that moving the copy to the
        origin does not move the selection the user can still see — and every one of them
        therefore hands out a selection that is new to the bus.

        `r.setImage(null)` at `:843` has no counterpart: PyFiji's `Roi` carries no back
        reference to an image, which is why `notify_listeners` below takes the image as an
        argument where ij1 reads `this.imp`.

        The tuples in `xs`/`ys` are immutable, so the copy shares them safely where ij1's
        would share the arrays unsafely."""
        return replace(self, listeners_notified=False)                # :850

    # -- the RoiListener bus, Roi.java:75, :2882-2930 ----------------------
    def notify_listeners(self, event_id, imp=None):
        """`Roi.notifyListeners(int)`, Roi.java:2882-2892.

            public void notifyListeners(int id) {
                if (id==RoiListener.CREATED) {
                    if (listenersNotified) return;
                    listenersNotified = true;
                }
                synchronized (listeners) {
                    for (int i=0; i<listeners.size(); i++) {
                        RoiListener listener = (RoiListener)listeners.elementAt(i);
                        listener.roiModified(imp, id);
                    }
                }
            }

        **The latch is the first four lines and it is asymmetric**: `CREATED` is at most
        once per object and the other five ids are unlimited, so a selection dragged ten
        times reports ten `MOVED`s and one `CREATED`. See `listeners_notified` above for the
        one writer that undoes it.

        `imp` is a parameter here where ij1 reads its own `this.imp` field (`:2890`). ij1's
        `Roi` holds a back reference to the image it was put on, set by `setImage` and
        nulled by `clone`; this port's `Roi` is a value object with no such field — which is
        why `roi_decoder` can build one with no image at all — so the caller supplies it.
        The default is `None`, which is a reachable value in ij1 too: `roiModified`'s own
        null test (`EventListener.java:90`) prints the **empty string** for it, and that is
        the sentence `event_listener.roi_modified(None, ...)` produces.

        The index loop is `ij.Ij.notify_event_listeners`'s and for its reason.
        """
        if event_id == CREATED:                                       # :2883
            if self.listeners_notified:                               # :2884
                return                                                # :2885
            self.listeners_notified = True                            # :2886
        i = 0                                                         # :2889
        while i < len(_listeners):                                    # :2889
            listener = _listeners[i]                                  # :2890
            listener.roi_modified(imp, event_id)                      # :2891
            i += 1                                                    # :2889

    def get_paste_mode(self):
        """`Roi.getPasteMode()`, Roi.java:2293-2298 — *"the current paste transfer mode, or
        `NOT_PASTING` (-1) if no paste operation is in progress"*.

            if (clipboard==null) return NOT_PASTING; else return pasteMode;

        **A question about this selection answered with an application-wide value**, which
        is worth saying because the two halves live in different places: whether a paste is
        in progress is per-selection (`clipboard` above), and the mode it will blit with is
        the module global `paste_mode` that `Edit ▸ Paste Control...` writes. So two
        selections cannot be mid-paste in two different modes, and ij1's own
        `setPasteMode:2163-2169` repaints the front image for exactly that reason.

        `get_current_paste_mode` above is the static that answers the second half alone and
        skips the guard; its docstring carried this method's absence from
        [#527](https://github.com/aseeber/PyFiji/issues/527) to
        [#642](https://github.com/aseeber/PyFiji/issues/642).
        """
        if self.clipboard is None:                                    # :2294
            return NOT_PASTING                                        # :2295
        return paste_mode                                             # :2297

    def clip_rect_margin(self) -> int:
        """`Roi.clipRectMargin()`, `Roi.java:1276-1278`."""
        return 0

    def get_handle_size(self) -> int:
        """`Roi.getHandleSize()`, `Roi.java:1397-1402`."""
        if self.handle_size >= 0:                                 # :1398
            return self.handle_size                               # :1399
        return DEFAULT_HANDLE_SIZE                                # :1401

    def update_clip_rect(self, imp=None) -> tuple[int, int, int, int]:
        """`Roi.updateClipRect()`, `Roi.java:1259-1274`."""
        ox = self.x if self.old_x is None else self.old_x
        oy = self.y if self.old_y is None else self.old_y
        ow = self.width if self.old_width is None else self.old_width
        oh = self.height if self.old_height is None else self.old_height
        cx = self.x if self.x <= ox else ox                       # :1260
        cy = self.y if self.y <= oy else oy                       # :1261
        cw = (self.x + self.width if self.x + self.width >= ox + ow else ox + ow) - cx + 1   # :1262
        ch = (self.y + self.height if self.y + self.height >= oy + oh else oy + oh) - cy + 1  # :1263
        hs = self.get_handle_size()                               # :1264
        ic = imp.get_canvas() if imp is not None else None
        mag = ic.get_magnification() if ic is not None else 1.0   # :1265
        m = int(hs / mag) if mag < 1.0 else hs                    # :1266
        m += self.clip_rect_margin()                              # :1267
        sw = float(self.stroke_width)                             # :1268
        if sw == 0.0:                                             # :1269
            sw = get_default_stroke_width()                       # :1270
            if sw <= 1.0:
                from pyfiji.ij1 import prefs

                gs = float(prefs.get(prefs.GUI_SCALE))
                if gs > 1.0:
                    sw = max(1.5, gs)
        m = int(m + sw * 2.0)                                     # :1271
        self.clip_x = cx - m                                      # :1272
        self.clip_y = cy - m                                      # :1272
        self.clip_width = cw + m * 2                              # :1273
        self.clip_height = ch + m * 2                             # :1273
        return self.clip_x, self.clip_y, self.clip_width, self.clip_height

    def start_paste(self, clipboard, imp):
        """`Roi.startPaste(ImagePlus)`, `Roi.java:1741-1748` — **the paste starts floating.**

            IJ.showStatus("Pasting...");
            IJ.wait(10);
            this.clipboard = clipboard;
            imp.getProcessor().snapshot();
            updateClipRect();
            imp.draw(clipX, clipY, clipWidth, clipHeight);
        """
        from pyfiji.ij1 import image_plus, image_processor
        from pyfiji.ij1.ij import IJ

        IJ.show_status("Pasting...")                          # :1742
        IJ.wait(10)                                           # :1743
        self.clipboard = clipboard                            # :1744
        # `:1745`, `imp.getProcessor().snapshot()`. ij1 parks the undo buffer on the
        # processor; ADR 0007 makes it a value, and `paste_snapshot` above is where it goes.
        _, self.paste_snapshot = image_processor.snapshot(imp.processor())
        self.update_clip_rect(imp)                            # :1746
        if imp is not None:                                   # :1747
            imp.draw()
            if (getattr(imp, "win", None) is not None
                    and imp.roi is not None
                    and imp.roi.get_paste_mode() != NOT_PASTING
                    and image_plus._listeners):               # ImagePlus.java:301-302
                imp.notify_listeners(image_plus.UPDATED)

    def update_paste(self, imp):
        """`Roi.updatePaste()`, Roi.java:1750-1768 — **reset, blit, re-mask**, every repaint.

            if (clipboard!=null) {
                imp.getMask();
                ImageProcessor ip = imp.getProcessor();
                ip.reset();
                int xoffset=0, yoffset=0;
                Roi croi = clipboard!=null?clipboard.getRoi():null;
                if (croi!=null) { Rectangle r = croi.getBounds();
                                  if (r.x<0) xoffset=-r.x; if (r.y<0) yoffset=-r.y; }
                ip.copyBits(clipboard.getProcessor(), x+xoffset, y+yoffset, pasteMode);
                if (type!=RECTANGLE) ip.reset(ip.getMask());
                if (ic!=null) ic.setImageUpdated();
            }

        **`ip.reset()` first is what makes the paste float rather than smear.** ij1 calls
        this once per repaint while the user drags the selection, so every call has to undo
        the previous one before it blits; the snapshot `start_paste` took is the image as it
        was before the paste began, and `image_processor.reset` copies it back in place.
        Drop that statement and a dragged paste leaves a trail.

        **The offsets are the clipboard's own selection hanging off the origin**, not this
        one's: `ImagePlus.copy:2913` clones the source `Roi` whole and a `Roi` is not clipped
        by being assigned to an image, so a clipboard carrying a selection with a negative
        origin pastes shifted by exactly that much. `ImagePlus.paste:2977-2978` computes the
        same pair from the same field for the macro arm, and `tests/test_clipboard.py`
        asserts it by construction there.

        **`x` and `y` are the fields, not the bounds.** `ImagePlus.paste` uses
        `roi.getBounds()` at `:2976` and this method uses `x`/`y` directly — the same numbers
        for every selection this port can build (`bounds_rect` reads the fields unless
        `bounds` is set) and two different statements, kept apart.

        `imp.getMask()` (`:1752`) is called for its **side effect**: `ImagePlus.java:1065-1074`
        installs the selection's mask and bounding box on the processor so `:1764`'s
        `ip.reset(ip.getMask())` has something to read. PyFiji's equivalents are pure —
        `plugin_filter_runner.mask_of`, `image_processor.set_roi` and `set_roi_mask` — so the
        two statements are assembled here in ij1's order, which is the arrangement
        `image_plus.paste`'s non-rectangular arm already uses and for its reason.

        `:1766`'s `if (ic!=null) ic.setImageUpdated()` has no counterpart: PyFiji's `Roi`
        carries no `ImageCanvas` (`start_paste`'s docstring says why there is no back
        reference at all), and the arm is unreachable anyway because `start_paste` refuses
        every image that has a window. Named rather than approximated with a `draw()`, which
        would repaint where ij1 only marks the canvas dirty.
        """
        from pyfiji.ij1 import image_processor
        from pyfiji.ij1.plugin_filter_runner import _reset_outside_mask, mask_of

        if self.clipboard is None:                            # :1751
            return
        # `:1752`'s `imp.getMask()`, as the two pure calls that stand in for its side
        # effect. Asked here, where ij1 asks: `mask_of` raises for the polygon family and
        # this is the statement ij1 puts first, so the order needs no argument.
        mask = mask_of(imp) if self.type != RECTANGLE else None
        ip = imp.processor()                                  # :1753
        out = image_processor.reset(ip, self.paste_snapshot)  # :1754
        x_offset = 0                                          # :1755
        y_offset = 0
        c_roi = self.clipboard.roi                            # :1756
        if c_roi is not None:                                 # :1757
            c_bounds = c_roi.bounds_rect()                    # :1758
            if c_bounds[0] < 0:                               # :1759
                x_offset = -c_bounds[0]
            if c_bounds[1] < 0:                               # :1760
                y_offset = -c_bounds[1]
        out = image_processor.copy_bits(out, self.clipboard.processor(),   # :1762
                                        self.x + x_offset, self.y + y_offset,
                                        paste_mode)
        if self.type != RECTANGLE:                            # :1763
            rect = image_processor.set_roi(out, self.bounds_rect())        # :1752
            mask = image_processor.set_roi_mask(out, self.bounds_rect(), mask)
            if mask is not None:                              # `reset(null)` returns
                out = _reset_outside_mask(out, self.paste_snapshot, rect, mask)   # :1764
        # `:1766`'s `ic.setImageUpdated()` — see the docstring.
        imp.plane()[...] = out.pixels
        if out.dmin is not None and out.dmax is not None:
            # ADR 0007, and `image_plus.paste`'s own `_store_range` note is the argument:
            # `ShortProcessor.reset` calls `findMinAndMax` (`:204`) and that method does not
            # touch the threshold, so a range found here must not go through
            # `set_display_range`, which ends in `resetThreshold()`.
            imp._store_range(out.dmin, out.dmax)

    def end_paste(self, imp):
        """`Roi.endPaste()`, Roi.java:1770-1777 — **the paste stops floating and lands.**

            if (clipboard!=null) { updatePaste(); clipboard = null;
                                   Undo.setup(Undo.FILTER, imp); }
            activeOverlayRoi = false;

        **This method was two provably inert statements from
        [#304](https://github.com/aseeber/PyFiji/issues/304) to
        [#642](https://github.com/aseeber/PyFiji/issues/642)**, and the sentence that said
        so named its own expiry correctly on the second try. It first predicted the block
        stops being dead *"the day `Edit ▸ Paste` lands"*; #527 landed that row without
        waking it, because the arm it built blits through `ImageProcessor.copyBits` and
        parks nothing on a selection. The replacement sentence said *"it stops being one the
        day `Roi.startPaste` lands"* — and this is that day.

        `Undo.setup(Undo.FILTER, imp)` (`:1774`) is the second half of a pair that spans two
        classes: `ImagePlus.paste:2989` arms `Undo.PASTE` when the paste *starts*, and this
        re-arms it as `Undo.FILTER` when it lands. So `Edit ▸ Undo` during a floating paste
        aborts it (`Undo.java:168-171` → `abort_paste` below) and after it reverts the
        pixels, which are two different undos of the same gesture.

        **`activeOverlayRoi` (`:1776`) is still not written, and it is still a dead private
        field**: `Roi.java:121` declares it and `:1776` is the only other mention of the name
        anywhere in 1.54p, so nothing in ij1 can observe its value. Re-grepped rather than
        read off this sentence by `test_end_paste_writes_a_field_ij1_never_reads`, which is
        the one claim in this docstring that survived the method being built.

        **`paste_snapshot` is deliberately left in place.** ij1 leaves `snapshotPixels` on
        the processor too — nothing in `endPaste` clears it — and the statement that does
        drop it is `ImagePlus.trimProcessor:1002`'s `ip2.setSnapshotPixels(null)`, which
        `image_plus.trim_processor` now transcribes onto this field. A method here that
        nulled it would make that one a no-op again.
        """
        from pyfiji.ij1.undo import FILTER, Undo

        if self.clipboard is not None:                        # :1771
            self.update_paste(imp)                            # :1772
            self.clipboard = None                             # :1773
            Undo.setup(FILTER, imp)                           # :1774
        # `:1776`'s `activeOverlayRoi = false` — see the docstring.

    def abort_paste(self, imp):
        """`Roi.abortPaste()`, Roi.java:1779-1783 — **the paste is thrown away.**

            clipboard = null;
            imp.getProcessor().reset();
            imp.updateAndDraw();

        `Undo.java:170` is the only caller: `Edit ▸ Undo` while a paste is still floating
        drops the clipboard and puts the snapshot back, where the same command after the
        paste has landed takes `Undo.FILTER`'s path instead (`end_paste` above re-arms it).

        **It resets unconditionally**, where `update_paste` resets only when the clipboard is
        non-null — so calling this twice restores the snapshot twice, which is harmless
        because the second restore is a copy of pixels that already match. Transcribed as
        ij1 writes it rather than guarded, because the asymmetry between the two methods is
        real and a reader checking `Undo`'s path needs to see it.

        `imp.updateAndDraw()` (`:1782`) is `ImagePlus.update_and_draw`, which on this port is
        `draw()` for the three reasons that method's docstring gives.
        """
        from pyfiji.ij1 import image_processor

        self.clipboard = None                                 # :1780
        if self.paste_snapshot is not None:
            # `:1781`, `imp.getProcessor().reset()`. The guard is the port's and not ij1's:
            # ij1's `reset()` on a processor that was never snapshotted returns at
            # `ByteProcessor.java:176`'s `if (snapshotPixels==null) return;`, and that null
            # test is the one this `is not None` stands for.
            out = image_processor.reset(imp.processor(), self.paste_snapshot)
            imp.plane()[...] = out.pixels
            if out.dmin is not None and out.dmax is not None:
                imp._store_range(out.dmin, out.dmax)          # see `update_paste`
        imp.update_and_draw()                                 # :1782

    @staticmethod
    def xor(rois):
        """`Roi.xor(Roi[])`, `Roi.java:2896-2918` — sequential exclusive-or of ROIs."""
        from pyfiji.ij1 import shape_roi

        if rois is None:
            return None
        s1 = None                                                 # :2897
        for r in rois:                                            # :2898
            if r is None:                                         # :2900-2901
                continue
            if s1 is None:                                        # :2902
                s1 = r.clone()                                    # :2903-2906
                if s1 is None:                                    # :2907
                    return None
            else:                                                 # :2908
                s2 = r.clone()                                    # :2909-2912
                if s2 is None:                                    # :2913
                    continue
                s1 = shape_roi.xor_(s1, s2)                       # :2914
        return shape_roi.try_simplify(s1) if s1 is not None else None  # :2917

    def set_flatten_scale(self, scale):
        """`Roi.setFlattenScale(double)`, `Roi.java:2878-2879`."""
        self.flatten_scale = float(scale)

    def get_n_counters(self):
        """`PointRoi.getNCounters()`, `PointRoi.java:451-457`."""
        if self.point_counters is None:
            return 1 if len(self.xs) > 0 else 0
        n_ctrs = max(self.n_point_counters, max(self.point_counters, default=0) + 1)
        n = 0
        for c in range(n_ctrs):
            if any(pc == c for pc in self.point_counters):
                n += 1
        return n

    def prompt_before_deleting(self, prompt=None, imp=None):
        """`PointRoi.promptBeforeDeleting()`, `PointRoi.java:637-647`."""
        if prompt is not None:                                    # :644-647
            self.prompt_before_deleting_flag = bool(prompt)
            self.prompt_before_deleting_called = True
            return None
        if self.prompt_before_deleting_called and self.get_n_counters() == 1:  # :638-639
            return self.prompt_before_deleting_flag
        if imp is None:
            from pyfiji.ij1.window_manager import WindowManager

            imp = WindowManager.current_image
        return (
            (self.n_markers > 8 or self.get_n_counters() > 1)
            and imp is not None
            and imp.win is not None
        )                                                         # :641

    def add_point(self, imp, ox, oy):
        """`PointRoi.addPoint(ImagePlus, double, double)`, `PointRoi.java:342-365`."""
        fxs = (*(_f32(v) for v in self.xs), _f32(ox))
        fys = (*(_f32(v) for v in self.ys), _f32(oy))
        bx, by = min(fxs), min(fys)
        bw, bh = max(fxs) - bx, max(fys) - by
        ix, iy, iw, ih = int_bounds(bx, by, bw, bh, True)
        self.xs = fxs
        self.ys = fys
        self.sub_pixel = True
        self.x, self.y, self.width, self.height = ix, iy, iw, ih
        self.bounds = (float(bx), float(by), float(bw), float(bh))
        is_stack = imp is not None and imp.stack_size() > 1
        if self.point_counter != 0 or is_stack or self.point_counters is not None:
            ctrs = list(self.point_counters) if self.point_counters is not None else [0] * (len(fxs) - 1)
            poss = list(self.point_positions) if self.point_positions is not None else [0] * (len(fxs) - 1)
            ctrs.append(int(self.point_counter))
            poss.append(imp.current_slice if is_stack else 0)
            self.point_counters = tuple(ctrs)
            self.point_positions = tuple(poss)
            if self.point_counter + 1 > self.n_point_counters:
                self.n_point_counters = self.point_counter + 1
        return self

    def contains_point(self, px, py):
        """`Roi.containsPoint(double, double)`, `Roi.java:1537-1551`."""
        if not self.is_area():
            return False
        if self.type == RECTANGLE:
            if self.bounds is not None:
                bx, by, bw, bh = self.bounds
                ok = bx <= px < bx + bw and by <= py < by + bh
            else:
                ok = self.x <= px < self.x + self.width and self.y <= py < self.y + self.height
            if not ok or self.corner_diameter <= 0:
                return ok
            rx = self.corner_diameter / 2.0
            if rx <= 0:
                return ok
            cx0 = self.x + rx
            cx1 = self.x + self.width - rx
            cy0 = self.y + rx
            cy1 = self.y + self.height - rx
            if px < cx0 and py < cy0:
                return ((px - cx0) ** 2 + (py - cy0) ** 2) <= rx * rx
            if px > cx1 and py < cy0:
                return ((px - cx1) ** 2 + (py - cy0) ** 2) <= rx * rx
            if px < cx0 and py > cy1:
                return ((px - cx0) ** 2 + (py - cy1) ** 2) <= rx * rx
            if px > cx1 and py > cy1:
                return ((px - cx1) ** 2 + (py - cy1) ** 2) <= rx * rx
            return True
        if not (self.x <= px < self.x + self.width and self.y <= py < self.y + self.height):
            return False
        mask = get_mask(self)
        if mask is None:
            return True
        mx = int(math.floor(px)) - self.x
        my = int(math.floor(py)) - self.y
        if 0 <= my < mask.shape[0] and 0 <= mx < mask.shape[1]:
            return bool(mask[my, mx])
        return False

    def subtract_points(self, area_roi):
        """`PointRoi.subtractPoints(Roi)`, `PointRoi.java:477-503`."""
        if area_roi is None or not area_roi.is_area():
            return None
        kept_x = []
        kept_y = []
        for px, py in zip(self.xs, self.ys, strict=False):
            if not area_roi.contains_point(px, py):
                kept_x.append(px)
                kept_y.append(py)
        if not kept_x:
            return None
        roi2 = polygon_roi_from_points(kept_x, kept_y, POINT, sub_pixel=True)
        roi2.copy_attributes(self)
        return roi2

    def update(self, add, subtract, imp=None):
        """`Roi.update(boolean, boolean)`, `Roi.java:1701-1711`."""
        if previous_roi is None:                                  # :1702
            return
        if add:                                                   # :1703-1705
            previous_roi.mod_state = ADD_TO_ROI
            self.modify_roi(imp=imp)
        elif subtract:                                            # :1706-1708
            previous_roi.mod_state = SUBTRACT_FROM_ROI
            self.modify_roi(imp=imp)
        else:                                                     # :1709-1710
            previous_roi.mod_state = NO_MODS

    def modify_roi(self, imp=None):
        """`Roi.modifyRoi()`, `Roi.java:1633-1673`."""
        from pyfiji.ij1 import roi_manager, shape_roi
        from pyfiji.ij1.window_manager import WindowManager

        if imp is None:
            imp = WindowManager.current_image
        if previous_roi is None or previous_roi.mod_state == NO_MODS or imp is None:  # :1634
            return
        if self.type == POINT or previous_roi.type == POINT:      # :1636
            if self.type == POINT and previous_roi.type == POINT:  # :1637-1638
                previous_roi.mod_state = NO_MODS                  # :1681
                if self.xs and self.ys:
                    previous_roi.add_point(imp, self.xs[0], self.ys[0])  # :1684
                imp.set_roi(previous_roi)                         # :1685
            elif (self.is_area() and previous_roi.type == POINT
                  and previous_roi.mod_state == SUBTRACT_FROM_ROI):  # :1639-1640
                previous_roi.mod_state = NO_MODS                  # :1689
                p2 = previous_roi.subtract_points(self)           # :1691
                if p2 is not None:                                # :1692-1693
                    imp.set_roi(p2)
                else:                                             # :1694-1695
                    imp.delete_roi()
            return
        original_roi = previous_roi.clone()                       # :1643
        previous = previous_roi.clone()                           # :1644
        previous.mod_state = NO_MODS                              # :1645
        if previous_roi.mod_state == ADD_TO_ROI:                  # :1656-1657
            roi2 = shape_roi.or_(previous_roi, self)
        else:                                                     # :1658-1659
            roi2 = shape_roi.not_(previous_roi, self)
        previous_roi.mod_state = NO_MODS                          # :1660
        if roi2 is None:                                          # :1662
            return
        roi2.copy_attributes(previous_roi)                        # :1664
        imp.set_roi(roi2)                                         # :1665
        rm = roi_manager.get_raw_instance()                       # :1666
        if rm is not None and rm.get_count() > 0:                 # :1667
            rois = rm.get_selected_rois_as_array()                # :1668
            if rois is not None and len(rois) == 1 and rois[0] == original_roi:  # :1669
                rm.run_command("update")                          # :1670
        set_previous_roi(previous)                                # :1672

    def __repr__(self) -> str:
        """Concise Python representation."""
        kind = self.type_as_string()
        name_part = f" {self.name!r}" if self.name else ""
        return f"<Roi {kind}{name_part} ({self.x}, {self.y}, {self.width}, {self.height})>"


def of_doubles(x, y, width, height, corner_diameter=0):
    """`Roi(double, double, double, double, int)`, Roi.java:183-188 — and its int parent.

        public Roi(double x, double y, double width, double height, int cornerDiameter) {
            this((int)x, (int)y, (int)Math.ceil(width), (int)Math.ceil(height),
                 cornerDiameter);
            bounds = new Rectangle2D.Double(x, y, width, height);
            subPixel = true;
        }

    A **function rather than a second `Roi` signature**, because the dataclass takes the
    integer box and this is the ij1 constructor that derives one — truncating the origin,
    ceilinging the size, keeping the exact rectangle in `bounds` and setting `subPixel`.
    `roi_decoder`'s sub-pixel rect arm open-codes the same four lines against the file's
    floats; this is the door a *caller* uses.

    **It is not a convenience.** The difference between this and `Roi(int,…)` is nine bytes
    of the ROI blob, across three fields — four float32s at 18..33, the options word and
    the arc size, most of each float being zero — and
    `smFRETSpotFinder.getSpotOverlay` calls exactly this constructor, which is what makes
    `_spotf_qc_image.tif` reproducible at all. See `roi_encoder`'s docstring.

    The parent's **width and height floor at 1** (`:147-148`) comes with it, and is
    reachable: a zero-width box is what `Roi(x, y, 0, 0)` asks for and 1x1 is what ij1
    makes of it.

    NOT TRANSCRIBED: the same constructor's `xMax`/`yMax` ceilings (`:149-150`). Those
    statics (`Roi.java:88-89`) are set by `setImage` and left at `Integer.MAX_VALUE` for a
    ROI made with no image — which is every ROI PyFiji builds, since ADR 0007's `Roi` holds
    no reference to one. So the clamp cannot fire, and a parameter for it would be a hook
    with no caller.
    """
    ix, iy = int(x), int(y)                                      # :184
    iw, ih = math.ceil(width), math.ceil(height)                 # :184-185
    iw = max(iw, 1)                                              # :147-148
    ih = max(ih, 1)
    return Roi(ix, iy, iw, ih, type=RECTANGLE,
               corner_diameter=corner_diameter,                  # :152
               bounds=(float(x), float(y), float(width), float(height)),   # :186
               sub_pixel=True)                                   # :187


def int_bounds(x, y, width, height, line_convention):
    """`Roi.setIntBounds`, Roi.java:531-542 — the integer box under a float one.

        if (useLineSubpixelConvention()) {
            x = (int)Math.floor(bounds.x + 0.5);
            y = (int)Math.floor(bounds.y + 0.5);
            width  = (int)Math.floor(bounds.x + bounds.width + 1.5)  - x;
            height = (int)Math.floor(bounds.y + bounds.height + 1.5) - y;
        } else {
            x = (int)Math.floor(bounds.x);
            y = (int)Math.floor(bounds.y);
            width  = (int)Math.ceil(bounds.x + bounds.width)  - x;
            height = (int)Math.ceil(bounds.y + bounds.height) - y;
        }

    **The two arms are not the same rule with an offset.** The area arm *encloses* the
    float rectangle — floor the origin, ceiling the far edge. The line arm *rounds* the
    origin and then reaches one pixel further, because for a line an integer coordinate is
    the centre of the pixel it names, so the pixels `draw` touches run half a pixel past
    each end. A line from (2,3) to (20,30) is therefore **19×28** and not 18×27, which is
    the pixel `roi_decoder` was short of until #123's round trip found it.

    Takes four numbers rather than a rectangle object because PyFiji has no
    `Rectangle2D`, and takes the convention as a parameter rather than a `Roi` because the
    polygon family reaches it with coordinates it has already reduced — see
    `roi_decoder`'s polygon arm, which applies `PolygonRoi.java:580-582`'s `width++`
    instead and agrees with this on every integer input.
    """
    if line_convention:                                          # :532-537
        ix = math.floor(x + 0.5)
        iy = math.floor(y + 0.5)
        return (ix, iy,
                math.floor(x + width + 1.5) - ix,
                math.floor(y + height + 1.5) - iy)
    ix = math.floor(x)                                           # :538-542
    iy = math.floor(y)
    return ix, iy, math.ceil(x + width) - ix, math.ceil(y + height) - iy


# Roi.java:1444-1486 (drawHandle) — a black square with a white square inside.
HANDLE_OUTER = (0, 0, 0)             # Roi.java:1473 — g.setColor(Color.black)
HANDLE_INNER = (255, 255, 255)       # Roi.java:105 — handleColor = Color.white


def handle_size_for(w, h, mag):
    """Roi.drawHandle, Roi.java:1444-1486 — the *drawn* handle size, as
    (outer, inner). Takes the ROI's dimensions in IMAGE pixels.

    Keys off apparent on-screen area, not zoom level (Roi.java:1445-1447):

        int threshold1 = 7500;
        int threshold2 = 1500;
        double size = (this.width*this.height)*this.mag*this.mag;

    So the same selection grows its handles as you zoom in, which reads as a bug
    until you see the source. Trap #10.

    The inner square is always `outer - 2`, centred, which is why the pairs are
    (7,5), (5,3), (3,1) and never anything else.

    KNOWN GAPS, both in the source and not yet transcribed:
      - Line ROIs use length*mag with thresholds 150/50 (Roi.java:1448-1451).
      - A ROI still being dragged out (state==CONSTRUCTING) that is neither a
        rectangle nor an oval forces the largest size (Roi.java:1453-1454).
    Neither is reachable from the rectangle selections currently drawn.

    Distinct from Roi.getDefaultHandleSize() (Roi.java:1421), which scales with
    guiScale and is pinned to 7 px by ADR 0001's gui.scale 1.0.
    """
    size = w * h * mag * mag
    if size > 7500:
        return 7, 5
    if size > 1500:
        return 5, 3
    return 3, 1


def _rounded_rect_points(x: float, y: float, w: float, h: float,
                         diameter: float, steps_per_corner: int = 16) -> tuple[list[int], list[int]]:
    """Sample a rounded rectangle outline into integer polygon vertices."""
    rx = min(float(diameter) * 0.5, float(w) * 0.5)
    ry = min(float(diameter) * 0.5, float(h) * 0.5)
    if rx <= 0 or ry <= 0:
        ix, iy, iw, ih = int(x), int(y), int(w), int(h)
        return [ix, ix + iw, ix + iw, ix], [iy, iy, iy + ih, iy + ih]
    xs: list[int] = []
    ys: list[int] = []
    corners = (
        (x + w - rx, y + ry, -math.pi * 0.5, 0.0),
        (x + w - rx, y + h - ry, 0.0, math.pi * 0.5),
        (x + rx, y + h - ry, math.pi * 0.5, math.pi),
        (x + rx, y + ry, math.pi, math.pi * 1.5),
    )
    for cx, cy, a0, a1 in corners:
        for i in range(steps_per_corner + 1):
            ang = a0 + (a1 - a0) * (i / steps_per_corner)
            xs.append(int(math.floor(cx + rx * math.cos(ang) + 0.5)))
            ys.append(int(math.floor(cy + ry * math.sin(ang) + 0.5)))
    return xs, ys


def _draw_round_rect_painter(p: Painter, sx: int, sy: int, sw: int, sh: int,
                             arc_w: int, arc_h: int) -> None:
    """`Graphics.drawRoundRect`, using painter hook, QtPainter, or polygon fallback."""
    if hasattr(p, "draw_round_rect"):
        p.draw_round_rect(sx, sy, sw, sh, arc_w, arc_h)
    elif hasattr(p, "qp"):
        from PySide6.QtCore import QRectF

        p._stroke(
            lambda: p._outline(lambda: p.qp.drawRoundedRect(
                QRectF(sx + 0.5, sy + 0.5, sw, sh), arc_w / 2.0, arc_h / 2.0)),
            lambda: p._outline(lambda: p.qp.drawRoundedRect(
                sx, sy, sw, sh, arc_w / 2.0, arc_h / 2.0)),
        )
    else:
        xs, ys = _rounded_rect_points(sx, sy, sw, sh, arc_w)
        p.draw_polygon(list(zip(xs, ys, strict=False)))


def _fill_round_rect_painter(p: Painter, sx: int, sy: int, sw: int, sh: int,
                             arc_w: int, arc_h: int) -> None:
    """`Graphics.fillRoundRect`, using painter hook, QtPainter, or polygon fallback."""
    if hasattr(p, "fill_round_rect"):
        p.fill_round_rect(sx, sy, sw, sh, arc_w, arc_h)
    elif hasattr(p, "qp"):
        from PySide6.QtCore import QRectF, Qt

        old_pen = p.qp.pen()
        p.qp.setPen(Qt.NoPen)
        try:
            p.qp.drawRoundedRect(QRectF(sx, sy, sw, sh), arc_w / 2.0, arc_h / 2.0)
        finally:
            p.qp.setPen(old_pen)
    else:
        xs, ys = _rounded_rect_points(sx, sy, sw, sh, arc_w)
        p.fill_polygon(list(zip(xs, ys, strict=False)))


def _draw_rect_roi(p: Painter, roi, sx, sy, sw, sh, mag, show_handles,
                   default_color=None, is_text_box=False):
    """`Roi.draw(Graphics)`, `Roi.java:1301-1368`."""
    colour = roi.stroke_color if roi.stroke_color is not None else (
        ROI_COLOR if default_color is None else default_color)
    if roi.fill_color is not None:
        colour = roi.fill_color
    p.set_color(colour)                                           # :1306
    if roi.stroke_width > 0:                                      # :1323-1324
        p.set_stroke_width(_scaled_stroke(roi, mag))
    p.set_antialias(roi.anti_alias)                               # :1325
    if roi.corner_diameter > 0:                                   # :1326
        arc = int(round(roi.corner_diameter * mag))               # :1327
        if roi.fill_color is not None:                            # :1328
            _fill_round_rect_painter(p, sx, sy, sw, sh, arc, arc)  # :1329
            if roi.stroke_color is not None:                      # :1330-1333
                p.set_color(roi.stroke_color)
                _draw_round_rect_painter(p, sx, sy, sw, sh, arc, arc)
        else:
            _draw_round_rect_painter(p, sx, sy, sw, sh, arc, arc)  # :1335
    else:                                                         # :1336
        if roi.fill_color is not None:                            # :1337
            if not is_text_box:                                   # :1342
                p.fill_rect(sx, sy, sw, sh)                       # :1343
                if roi.stroke_color is not None:                  # :1344-1346
                    p.set_color(roi.stroke_color)
                    p.draw_rect(sx, sy, sw, sh)
            else:
                p.draw_rect(sx, sy, sw, sh)                       # :1349
        else:
            p.draw_rect(sx, sy, sw, sh)                           # :1352
    if show_handles:                                              # :1354
        outer, inner = handle_size_for(sw / mag, sh / mag, mag)
        _rect_handles(p, sx, sy, sw, sh, outer, inner)


def draw_roi(p: Painter, sx, sy, sw, sh, mag, show_handles=True, roi=None,
             default_color=None):
    """`Roi.draw(Graphics)` and subclass overrides, in screen coordinates."""
    if roi is None:
        p.set_color(ROI_COLOR)
        p.draw_rect(sx, sy, sw, sh)
        if not show_handles:
            return
        outer, inner = handle_size_for(sw / mag, sh / mag, mag)
        _rect_handles(p, sx, sy, sw, sh, outer, inner)
        return

    from pyfiji.ij1 import roi_decoder

    if roi.subtype == roi_decoder.SUBTYPE_IMAGE:                  # ImageRoi.java:34-58
        from pyfiji.ij1 import image_roi

        image_roi.draw(roi, p, sx=sx, sy=sy, sw=sw, sh=sh, mag=mag,
                       overlay=not show_handles)
        return

    if roi.subtype == roi_decoder.SUBTYPE_TEXT:                   # TextRoi.java:245-272
        from pyfiji.ij1 import text_roi

        if show_handles:
            # `TextRoi.draw`:249-267: box in `getColor()`, then clipped `drawText`.
            saved_stroke = roi.stroke_color
            roi.stroke_color = get_color()                        # :250
            try:
                _draw_rect_roi(p, roi, sx, sy, sw, sh, mag, True,
                               default_color=default_color, is_text_box=True)
            finally:
                roi.stroke_color = saved_stroke                   # :252
            if roi.angle != 0.0:                                  # :259-260
                text_roi.draw_text(p, roi, sx, sy, sw, sh, mag,
                                   default_color=default_color)
            elif hasattr(p, "qp"):                                # :263-266
                p.qp.save()
                p.qp.setClipRect(int(sx), int(sy), int(sw), int(sh))
                try:
                    text_roi.draw_text(p, roi, sx, sy, sw, sh, mag,
                                       default_color=default_color)
                finally:
                    p.qp.restore()
            elif hasattr(p, "buffer"):                            # :263-266 on RasterPainter
                saved_buf = p.buffer.copy()
                text_roi.draw_text(p, roi, sx, sy, sw, sh, mag,
                                   default_color=default_color)
                bh, bw = p.buffer.shape[:2]
                cx0 = max(0, int(sx))
                cy0 = max(0, int(sy))
                cx1 = min(bw, int(sx) + max(0, int(sw)))
                cy1 = min(bh, int(sy) + max(0, int(sh)))
                if cx1 > cx0 and cy1 > cy0:
                    clipped_patch = p.buffer[cy0:cy1, cx0:cx1].copy()
                    p.buffer[:] = saved_buf
                    p.buffer[cy0:cy1, cx0:cx1] = clipped_patch
                else:
                    p.buffer[:] = saved_buf
            else:
                text_roi.draw_text(p, roi, sx, sy, sw, sh, mag,
                                   default_color=default_color)
            return
        text_roi.draw_text(p, roi, sx, sy, sw, sh, mag, default_color=default_color)
        return

    if roi.is_arrow:                                              # Arrow.java:52-95
        _draw_arrow_roi(p, roi, sx, sy, sw, sh, mag, show_handles,
                        default_color=default_color)
        return
    if roi.type == LINE:                                          # Line.java:367-418
        _draw_line_roi(p, roi, sx, sy, sw, sh, mag, show_handles,
                       default_color=default_color)
        return
    if roi.type == OVAL:                                          # OvalRoi.java:248-300
        _draw_oval_roi(p, roi, sx, sy, sw, sh, mag, show_handles,
                       default_color=default_color)
        return
    if roi.type in (POLYGON, FREEROI, TRACED_ROI, POLYLINE, FREELINE, ANGLE):
        _draw_polygon_roi(p, roi, sx, sy, sw, sh, mag, show_handles,
                          default_color=default_color)
        return
    if roi.type == POINT:                                         # PointRoi.java:208-330
        _draw_point_roi(p, roi, sx, sy, sw, sh, mag, show_handles,
                        default_color=default_color)
        return
    if roi.type == COMPOSITE:                                     # ShapeRoi.java:932-976
        _draw_shape_roi(p, roi, sx, sy, sw, sh, mag, show_handles,
                        default_color=default_color)
        return
    _draw_rect_roi(p, roi, sx, sy, sw, sh, mag, show_handles,
                   default_color=default_color)


def _scaled_stroke(roi, mag):
    """`Roi.getScaledStroke`, Roi.java:2136-2147 — the width the canvas actually sets.

        if (ic==null || usingDefaultStroke || !scaleStrokeWidth)
            return stroke;
        double mag = ic.getMagnification();
        if (mag!=1.0) { ... new BasicStroke(width*mag, cap, join, ...) }

    `ic==null` is the canvas ij1's `Roi` holds and PyFiji's value object does not, and
    `usingDefaultStroke` is the flag `setStrokeWidth` already declines — so the two
    disjuncts PyFiji cannot evaluate both answer *return the stroke unscaled*, which is
    what the magnification arm answers at 1.0 as well.
    """
    if not roi.scale_stroke_width or mag == 1.0:
        return roi.stroke_width
    width = roi.stroke_width * mag
    if width < roi.min_stroke_width:                          # :2142
        width = roi.min_stroke_width                          # :2143
    return width


def _draw_oval_roi(p: Painter, roi, sx, sy, sw, sh, mag, show_handles,
                   default_color=None):
    """`OvalRoi.draw(Graphics)`, OvalRoi.java:248-300 — stroke/fill plus eight inset handles.

    Sets `KEY_ANTIALIASING` from `roi.anti_alias` (`Roi.setRenderingHint`, `Roi.java:2014-2017`)
    and delegates to `p.draw_oval` / `p.fill_oval`. `QtPainter` and `RecordingPainter` draw
    both antialiased and crisp ellipses; `RasterPainter` draws crisp ellipses when
    `anti_alias` is `False` and refuses antialiased coverage when `anti_alias` is `True` so
    `flatten-reference.tsv`'s byte-exact Java2D contract is preserved.
    """
    colour = roi.stroke_color if roi.stroke_color is not None else (
        ROI_COLOR if default_color is None else default_color)    # :249
    if roi.fill_color is not None:                                # :250
        colour = roi.fill_color
    p.set_color(colour)                                           # :251
    if roi.stroke_width > 0:                                      # :270-271
        p.set_stroke_width(_scaled_stroke(roi, mag))
    p.set_antialias(roi.anti_alias)                               # :272, setRenderingHint
    if roi.fill_color is not None:                                # :273
        p.fill_oval(sx, sy, sw, sh)                               # :278
        if roi.stroke_color is not None:                          # :279-282
            p.set_color(roi.stroke_color)
            p.draw_oval(sx, sy, sw, sh)
    else:                                                         # :284-285
        p.draw_oval(sx, sy, sw, sh)
    if show_handles:                                              # :286, clipboard==null && !overlay
        outer, inner = handle_size_for(sw / mag, sh / mag, mag)
        sw2 = int(0.14645 * roi.width * mag)                      # :263
        sh2 = int(0.14645 * roi.height * mag)                     # :264
        sx2 = sx + sw // 2                                        # :265
        sy2 = sy + sh // 2                                        # :266
        sx3 = sx + sw                                             # :267
        sy3 = sy + sh                                             # :268
        for hx, hy in (                                           # :287-294
            (sx + sw2, sy + sh2),
            (sx3 - sw2, sy + sh2),
            (sx3 - sw2, sy3 - sh2),
            (sx + sw2, sy3 - sh2),
            (sx2, sy),
            (sx3, sy2),
            (sx2, sy3),
            (sx, sy2),
        ):
            _handle(p, hx, hy, outer, inner)


def _draw_line_roi(p: Painter, roi, sx, sy, sw, sh, mag, show_handles,
                   default_color=None):
    """`Line.draw`, Line.java:367-418."""
    p.set_color(roi.stroke_color if roi.stroke_color is not None else (
        ROI_COLOR if default_color is None else default_color))
    p.set_antialias(True)                                     # :387, setRenderingHint
    is_cbar_stroke = abs(float(roi.stroke_width) - 1.0001) < 0.0001
    cbar = (not show_handles and mag < 1.0 and is_cbar_stroke)    # :388
    if is_cbar_stroke:                                            # :389-392
        p.set_stroke_width(1)
    elif roi.stroke_width > 0 and not cbar:                       # :389-390
        p.set_stroke_width(_scaled_stroke(roi, mag))
    x1, y1, x2, y2 = line_ends(roi)
    x1h = sx + int((x1 - roi.x) * mag)
    y1h = sy + int((y1 - roi.y) * mag)
    x2h = sx + int((x2 - roi.x) * mag)
    y2h = sy + int((y2 - roi.y) * mag)
    p.draw_line(x1h, y1h, x2h, y2h)
    if roi.wide_line and show_handles:                        # :402-406
        p.set_stroke_width(1)
        p.set_color(get_color())
        p.draw_line(x1h, y1h, x2h, y2h)
    if show_handles:                                          # Line.java:407-413
        size = roi.get_raw_length() * mag                     # Roi.java:1441-1444
        if size > 150:
            outer, inner = 7, 5
        elif size > 50:
            outer, inner = 5, 3
        else:
            outer, inner = 3, 1
        x3h = x1h + (x2h - x1h) // 2                          # Line.java:384-385
        y3h = y1h + (y2h - y1h) // 2
        h1_color = roi.stroke_color if roi.stroke_color is not None else ROI_COLOR
        _line_handle(p, x1h, y1h, outer, inner, h1_color)      # :408-409
        _line_handle(p, x2h, y2h, outer, inner, HANDLE_INNER)  # :410-411
        _line_handle(p, x3h, y3h, outer, inner, HANDLE_INNER)  # :412


def _draw_polygon_roi(p: Painter, roi, sx, sy, sw, sh, mag, show_handles,
                      default_color=None):
    """`PolygonRoi.draw` (`PolygonRoi.java:195-267`), `EllipseRoi.draw`, `RotatedRectRoi.draw`."""
    from pyfiji.ij1 import roi_decoder

    colour = roi.stroke_color if roi.stroke_color is not None else (
        ROI_COLOR if default_color is None else default_color)    # :197
    is_line_type = roi.type in (POLYLINE, FREELINE, ANGLE)
    fill = False                                                  # :206
    if roi.fill_color is not None and not is_line_type and roi.state != CONSTRUCTING:  # :208
        colour = roi.fill_color                                   # :209
        fill = True                                               # :210
    p.set_color(colour)                                           # :212
    p.set_antialias(roi.anti_alias)                               # :214
    if roi.stroke_width > 0:                                      # :215-216
        p.set_stroke_width(_scaled_stroke(roi, mag))
    pts_x = roi.x_spline if roi.x_spline is not None else roi.xs
    pts_y = roi.y_spline if roi.y_spline is not None else roi.ys
    if not pts_x or not pts_y:
        return
    scr_pts = [
        (sx + int(math.floor((float(px) - roi.x) * mag + 0.5)),
         sy + int(math.floor((float(py) - roi.y) * mag + 0.5)))
        for px, py in zip(pts_x, pts_y, strict=False)
    ]
    if is_line_type or (roi.state == CONSTRUCTING
                        and roi.subtype != roi_decoder.SUBTYPE_ROTATED_RECT):  # :218, :228
        p.draw_polyline(scr_pts)
        if roi.wide_line and show_handles:                        # :220-224, :229-233
            p.set_stroke_width(1)
            p.set_color(get_color())
            p.draw_polyline(scr_pts)
    else:                                                         # :234-247
        if fill:
            if roi.x_spline is not None and hasattr(p, "fill_path"):
                p.fill_path(scr_pts)
            else:
                p.fill_polygon(scr_pts)                           # :240
            if roi.stroke_color is not None:                      # :241-244
                p.set_color(roi.stroke_color)
                p.draw_polygon(scr_pts)
        else:
            p.draw_polygon(scr_pts)                               # :246
    if show_handles:                                              # :251-259
        outer, inner = handle_size_for(sw / mag, sh / mag, mag)
        if roi.subtype == roi_decoder.SUBTYPE_ELLIPSE and len(scr_pts) >= 72:  # EllipseRoi.java:39-42
            for idx in (0, 18, 36, 54):
                _handle(p, scr_pts[idx][0], scr_pts[idx][1], outer, inner)
        elif roi.subtype == roi_decoder.SUBTYPE_ROTATED_RECT and len(scr_pts) >= 4:  # RotatedRectRoi.java:40-49
            for idx in range(4):
                nxt = idx + 1 if idx < 3 else 0
                hx = scr_pts[idx][0] + (scr_pts[nxt][0] - scr_pts[idx][0]) // 2
                hy = scr_pts[idx][1] + (scr_pts[nxt][1] - scr_pts[idx][1]) // 2
                hcolor = (roi.stroke_color if roi.stroke_color is not None
                          else ROI_COLOR) if idx == 3 else HANDLE_INNER
                _line_handle(p, hx, hy, outer, inner, hcolor)
        elif (roi.x_spline is not None
              or roi.type in (POLYGON, POLYLINE, ANGLE)):         # :198
            h0_color = roi.stroke_color if roi.stroke_color is not None else ROI_COLOR
            _line_handle(p, scr_pts[0][0], scr_pts[0][1], outer, inner, h0_color)  # :256
            for hx, hy in scr_pts[1:]:                            # :257-258
                _handle(p, hx, hy, outer, inner)


def _draw_point_roi(p: Painter, roi, sx, sy, sw, sh, mag, show_handles,
                    default_color=None):
    """`PointRoi.draw(Graphics)` & `drawPoint`, `PointRoi.java:208-329`."""
    pixel_sizes = (1, 3, 5, 7, 11, 17, 25)                        # :31
    idx = max(0, min(len(pixel_sizes) - 1, int(roi.point_size)))
    size = pixel_sizes[idx]
    size2 = size // 2                                             # :243
    ptype = int(roi.point_type)                                   # 0=HYBRID,1=CROSS,2=DOT,3=CIRCLE
    pts_x = roi.xs if roi.xs else (roi.x,)
    pts_y = roi.ys if roi.ys else (roi.y,)
    n_pts = len(pts_x)
    font_size = 9
    if roi.show_labels and n_pts > 1:                             # :210-220
        scale = 2.0 if size >= 17 else 1.5                        # :212
        font_size = int(round(8.0 + scale * idx))                 # :211-214
        p.set_font(font_size, False)                              # :217
        if font_size > 9 and hasattr(p, "set_text_antialias"):    # :218-219
            p.set_text_antialias(True)

    base_color = roi.stroke_color if roi.stroke_color is not None else (
        ROI_COLOR if default_color is None else default_color)    # :253
    for i, (px, py) in enumerate(zip(pts_x, pts_y, strict=False)):
        x = sx + int(math.floor((float(px) - roi.x) * mag + 0.5))
        y = sy + int(math.floor((float(py) - roi.y) * mag + 0.5))
        color = base_color
        color_set = False
        if ptype in (0, 1):                                       # HYBRID or CROSS, :262-275
            if ptype == 0:
                p.set_color((255, 255, 255))                      # :264
            else:
                p.set_color(color)                                # :266
                color_set = True
            if size > 17:                                         # :269-272
                p.set_stroke_width(5)
            elif size > 7:
                p.set_stroke_width(3)
            p.draw_line(x - (size + 2), y, x + size + 2, y)       # :273
            p.draw_line(x, y - (size + 2), x, y + size + 2)       # :274
        if ptype != 1 and size > 3:                               # :276-277
            p.set_antialias(True)
        if ptype in (0, 2):                                       # HYBRID or DOT, :278-293
            if not color_set:
                p.set_color(color)
                color_set = True
            if size > 7:
                p.set_stroke_width(1)
            if size > 7 and ptype == 2:                           # :285-286
                p.fill_oval(x - size2, y - size2, size, size)
            elif size > 7 and ptype == 0:                         # :287-288
                p.fill_rect(x - (size2 - 2), y - (size2 - 2), size - 4, size - 4)
            elif size > 3 and ptype == 0:                         # :289-290
                p.fill_rect(x - (size2 - 1), y - (size2 - 1), size - 2, size - 2)
            else:                                                 # :291-292
                p.fill_rect(x - size2, y - size2, size, size)
        if roi.show_labels and n_pts > 1:                         # :294-310
            xoffset = {7: 3, 11: 4, 17: 5, 25: 7}.get(size, 2)    # :295-299
            yoffset = xoffset - 1 if size >= 7 else xoffset       # :300-301
            if roi.n_point_counters == 1:
                if not color_set:
                    p.set_color(color)
                p.draw_string(str(i + 1), x + xoffset, y + yoffset + font_size)  # :305
            elif roi.point_counters is not None and i < len(roi.point_counters):
                p.draw_string(str(roi.point_counters[i]),
                              x + xoffset, y + yoffset + font_size)  # :308
        if (size > 1 or ptype == 2) and ptype in (0, 2):          # :311-319
            p.set_color((0, 0, 0))
            if size > 7 and ptype == 0:
                p.draw_oval(x - (size2 - 1), y - (size2 - 1), size - 3, size - 3)
            elif size > 3 and ptype == 0:
                p.draw_oval(x - size2, y - size2, size - 1, size - 1)
            else:
                p.draw_oval(x - (size2 + 1), y - (size2 + 1), size + 1, size + 1)
        if ptype == 3:                                            # CIRCLE, :320-326
            scaled_size = size + 1
            p.set_color(color)
            if size > 7:
                p.set_stroke_width(2)
            p.draw_oval(x - scaled_size // 2, y - scaled_size // 2,
                        scaled_size, scaled_size)


def _arrow_outline_width(pts, roi) -> float:
    """`Arrow.getOutlineWidth()`, `Arrow.java:117-125, 251-260`."""
    tail, headback, _left, tip, _right = pts
    shaft_len = math.hypot(tip[0] - tail[0], tip[1] - tail[1])
    head_len = math.hypot(tip[0] - headback[0], tip[1] - headback[1])
    head_shaft_ratio = min(1.0, head_len / shaft_len) if shaft_len > 0 else 1.0
    sw = float(roi.stroke_width) if roi.stroke_width > 0 else 1.0
    return max(1.0, sw / 8.0 + float(roi.head_size) / 7.0 + head_shaft_ratio)


def _draw_arrow_roi(p: Painter, roi, sx, sy, sw, sh, mag, show_handles,
                    default_color=None):
    """`Arrow.draw(Graphics)`, `Arrow.java:52-95`."""
    from pyfiji.ij1 import arrow as arrow_mod

    x1, y1, x2, y2 = line_ends(roi)
    sw_val = float(roi.stroke_width) if roi.stroke_width > 0 else 1.0
    pts = arrow_mod.calculate_points(
        x1, y1, x2, y2, roi.arrow_style, roi.head_size, sw_val, roi.double_headed
    )
    if pts is None:                                               # :60-61
        return
    colour = roi.fill_color if roi.fill_color is not None else (
        roi.stroke_color if roi.stroke_color is not None else (
            ROI_COLOR if default_color is None else default_color))  # :62-63
    p.set_color(colour)                                           # :64
    p.set_antialias(roi.anti_alias)                               # :66

    def _to_scr(ix, iy):
        return (sx + int(math.floor((ix - roi.x + 0.5) * mag + 0.5)),
                sy + int(math.floor((iy - roi.y + 0.5) * mag + 0.5)))

    pairs = [(pts,)]
    if roi.double_headed:                                         # :54-58
        pts2 = arrow_mod.calculate_points(
            x2, y2, x1, y1, roi.arrow_style, roi.head_size, sw_val, True
        )
        if pts2 is not None:
            pairs.append((pts2,))

    for (apts,) in pairs:
        chains = arrow_mod.subpaths(apts, roi.arrow_style)
        if roi.outline:                                           # :75-80
            p.set_stroke_width(_arrow_outline_width(apts, roi) * mag)
            for chain in chains:
                if len(chain) >= 2:
                    sc = [_to_scr(cx, cy) for cx, cy in chain]
                    if len(sc) >= 3 and sc[0] == sc[-1]:
                        p.draw_polygon(sc[:-1])
                    else:
                        p.draw_polyline(sc)
        else:                                                     # :81-84
            p.set_stroke_width(max(1.0, sw_val * mag))
            tail, headback, left, tip, right = apts
            st, shb = _to_scr(*tail), _to_scr(*headback)
            p.draw_line(st[0], st[1], shb[0], shb[1])
            if roi.arrow_style == arrow_mod.OPEN:
                sl, stp, sr = _to_scr(*left), _to_scr(*tip), _to_scr(*right)
                p.draw_polyline([sl, stp, sr])
            elif roi.arrow_style == arrow_mod.BAR:
                sl, sr = _to_scr(*left), _to_scr(*right)
                p.draw_line(sl[0], sl[1], sr[0], sr[1])
            else:
                head_poly = [_to_scr(*pt) for pt in (headback, left, tip, right)]
                p.fill_polygon(head_poly)

    if show_handles:                                              # :85-90
        outer, inner = handle_size_for(sw / mag, sh / mag, mag)
        for hx, hy in (
            _to_scr(x1, y1),
            _to_scr(x2, y2),
            _to_scr(x1 + (x2 - x1) / 2.0, y1 + (y2 - y1) / 2.0),
        ):
            _line_handle(p, hx, hy, outer, inner, HANDLE_INNER)


def _shape_subpaths(shape, flat_sq: float):
    """Yield `(pts, closed)` subpaths from a `shape_roi.Path` in shape-local coords."""
    from pyfiji.ij1 import shape_roi

    if shape is None or not getattr(shape, "segments", None):
        return
    pts: list[tuple[float, float]] = []
    cur_x = cur_y = 0.0
    start_x = start_y = 0.0
    for seg in shape.segments:
        op = seg[0]
        if op == "M":
            if pts:
                yield pts, False
                pts = []
            cur_x, cur_y = float(seg[1]), float(seg[2])
            start_x, start_y = cur_x, cur_y
            pts.append((cur_x, cur_y))
        elif op == "L":
            cur_x, cur_y = float(seg[1]), float(seg[2])
            pts.append((cur_x, cur_y))
        elif op == "Q":
            qx: list[float] = []
            qy: list[float] = []
            shape_roi._flatten_quad(
                qx, qy, cur_x, cur_y, seg[1], seg[2], seg[3], seg[4], flat_sq
            )
            pts.extend(zip(qx, qy, strict=False))
            cur_x, cur_y = float(seg[3]), float(seg[4])
        elif op == "C":
            cx: list[float] = []
            cy: list[float] = []
            shape_roi._flatten_cubic(
                cx, cy, cur_x, cur_y,
                seg[1], seg[2], seg[3], seg[4], seg[5], seg[6], flat_sq,
            )
            pts.extend(zip(cx, cy, strict=False))
            cur_x, cur_y = float(seg[5]), float(seg[6])
        elif op == "Z":
            if pts:
                yield pts, True
                pts = []
            cur_x, cur_y = start_x, start_y
    if pts:
        yield pts, False


def _draw_shape_roi(p: Painter, roi, sx, sy, sw, sh, mag, show_handles,
                    default_color=None):
    """`ShapeRoi.draw(Graphics)`, `ShapeRoi.java:932-976`."""
    from pyfiji.ij1 import shape_roi

    colour = roi.stroke_color if roi.stroke_color is not None else (
        ROI_COLOR if default_color is None else default_color)    # :933
    if roi.fill_color is not None:                                # :942
        colour = roi.fill_color
    p.set_color(colour)                                           # :943
    p.set_antialias(roi.anti_alias)
    if roi.stroke_width > 0:                                      # :946-947
        p.set_stroke_width(_scaled_stroke(roi, mag))
    flat_sq = shape_roi.FLATNESS * shape_roi.FLATNESS
    x_off = shape_roi.x_base(roi) - roi.x
    y_off = shape_roi.y_base(roi) - roi.y
    for sub, closed in _shape_subpaths(roi.shape, flat_sq):
        scr = [
            (sx + int(math.floor((px + x_off) * mag + 0.5)),
             sy + int(math.floor((py + y_off) * mag + 0.5)))
            for px, py in sub
        ]
        if not scr:
            continue
        if roi.fill_color is not None and closed:                 # :956-966
            p.fill_path(scr)
            if roi.stroke_color is not None:
                p.set_color(roi.stroke_color)
                p.draw_polygon(scr)
                p.set_color(colour)
        elif closed:
            p.draw_polygon(scr)                                   # :968
        elif len(scr) == 2:
            p.draw_line(scr[0][0], scr[0][1], scr[1][0], scr[1][1])
        else:
            p.draw_polyline(scr)


def _line_handle(p: Painter, x, y, outer, inner, inner_color):
    """`Roi.drawHandle` (`Roi.java:1449-1486`) with caller-selected `handleColor`."""
    half = outer // 2
    p.set_color(HANDLE_OUTER)
    p.fill_rect(x - half, y - half, outer, outer)
    ihalf = inner // 2
    p.set_color(inner_color)
    p.fill_rect(x - ihalf, y - ihalf, inner, inner)


def _rect_handles(p: Painter, sx, sy, sw, sh, outer, inner):
    """`Roi.draw:1355-1362` — eight handles, corners first then the four midpoints."""
    for hx, hy in ((sx, sy), (sx + sw // 2, sy), (sx + sw, sy),
                   (sx + sw, sy + sh // 2), (sx + sw, sy + sh),
                   (sx + sw // 2, sy + sh), (sx, sy + sh), (sx, sy + sh // 2)):
        _handle(p, hx, hy, outer, inner)


def _handle(p: Painter, x, y, outer, inner):
    x -= outer // 2
    y -= outer // 2
    p.set_color(HANDLE_OUTER)
    p.fill_rect(x, y, outer, outer)
    p.set_color(HANDLE_INNER)
    off = (outer - inner) // 2
    p.fill_rect(x + off, y + off, inner, inner)


# ---------------------------------------------------------------------------
# `drawPixels` — the selection burned into the pixels, not painted on the canvas
# ([#426](https://github.com/aseeber/PyFiji/issues/426)).
#
# `draw_roi` above is the *other* drawing: `Roi.draw(Graphics)`, the outline a canvas paints
# over the image with handles on it. This is `Roi.drawPixels(ImageProcessor)`, which writes
# the outline **into** the image and is what `Edit > Draw` does. ij1 keeps both in one class
# and PyFiji keeps both in one module; they share no code in either, and only this one is
# reachable from a menu row.
#
# Six overrides in ij1 and one dispatch here, because `Roi` is one dataclass with a `type`
# field where ij1 has eleven classes. The two that are absent are absent by name.


def _stroke_line_width(roi, line_width: int) -> int:
    """`drawPixels`' opening two lines, which four of the six overrides share.

        int saveWidth = ip.getLineWidth();
        if (getStrokeWidth()>1f)
            ip.setLineWidth((int)Math.round(getStrokeWidth()));
        ...
        ip.setLineWidth(saveWidth);

    A save and a restore around one conditional, and the restore has nothing to restore
    here: `image_processor._Pen` lives for one call and the width is its argument. So this
    returns the width the body would have drawn at, and the save/restore pair is the third
    piece of processor bookkeeping this ticket found with nothing to keep — the others
    being `Filler.clearOutside`'s `getForegroundValue` round trip and `fillOutside`'s own
    mask and roi.

    **`(int)Math.round` and not `(int)`** — `Roi.java:1493`, `OvalRoi.java:308`,
    `PolygonRoi.java:310`. A stroke width of 2.5 draws at 3 where a truncation would draw
    at 2, and `Roi.set_stroke_width` takes any float.
    """
    if roi.stroke_width > 1.0:
        return int(math.floor(roi.stroke_width + 0.5))
    return line_width


def _is_traced_polygon(roi: Roi) -> bool:
    """`PolygonRoi.isTraced()` (`PolygonRoi.java:1420-1448`)."""
    from pyfiji.ij1 import roi_decoder

    if roi.type == TRACED_ROI:
        return True
    if roi.type != POLYGON or roi.subtype == roi_decoder.SUBTYPE_ROTATED_RECT:
        return False
    xs, ys = roi.xs, roi.ys
    if not xs or not ys or len(xs) != len(ys):
        return False
    n = len(xs)
    for i in range(n):
        if xs[i] != int(xs[i]) or ys[i] != int(ys[i]):
            return False
        nexti = 0 if i + 1 == n else i + 1
        if (xs[nexti] - xs[i]) != 0 and (ys[nexti] - ys[i]) != 0:
            return False
    return True


def _traced_perimeter(roi: Roi, pw: float, ph: float) -> float:
    """`PolygonRoi.getTracedPerimeter(ImagePlus)` (`PolygonRoi.java:1348-1385`)."""
    if not roi.xs or not roi.ys or len(roi.xs) != len(roi.ys):
        return float("nan")
    if roi.type == TRACED_ROI and any(v != int(v) for v in (*roi.xs, *roi.ys)):
        return float("nan")
    n = len(roi.xs)
    if n < 4:
        return 0.0
    xs = [int(v) for v in roi.xs]
    ys = [int(v) for v in roi.ys]
    sumdx = 0
    sumdy = 0
    n_corners = 0
    dx1 = xs[0] - xs[n - 1]
    dy1 = ys[0] - ys[n - 1]
    side1 = abs(dx1) + abs(dy1)
    corner = False
    for i in range(n):
        nexti = 0 if i + 1 == n else i + 1
        dx2 = xs[nexti] - xs[i]
        dy2 = ys[nexti] - ys[i]
        sumdx += abs(dx1)
        sumdy += abs(dy1)
        side2 = abs(dx2) + abs(dy2)
        if side1 > 1 or not corner:
            corner = True
            n_corners += 1
        else:
            corner = False
        dx1 = dx2
        dy1 = dy2
        side1 = side2
    return sumdx * pw + sumdy * ph - (n_corners * ((pw + ph) - math.sqrt(pw * pw + ph * ph)))


def _smoothed_line_length(xs, ys, pw: float, ph: float) -> float:
    """`PolygonRoi.getSmoothedLineLength(ImagePlus)` (`PolygonRoi.java:1255-1303`)."""
    n = len(xs)
    w2 = pw * pw
    h2 = ph * ph
    dx = (xs[0] + xs[1] + xs[2]) / 3.0 - xs[0]
    dy = (ys[0] + ys[1] + ys[2]) / 3.0 - ys[0]
    length = math.sqrt(dx * dx * w2 + dy * dy * h2)
    for i in range(1, n - 2):
        dx = (xs[i + 2] - xs[i - 1]) / 3.0
        dy = (ys[i + 2] - ys[i - 1]) / 3.0
        length += math.sqrt(dx * dx * w2 + dy * dy * h2)
    dx = xs[n - 1] - (xs[n - 3] + xs[n - 2] + xs[n - 1]) / 3.0
    dy = ys[n - 1] - (ys[n - 3] + ys[n - 2] + ys[n - 1]) / 3.0
    length += math.sqrt(dx * dx * w2 + dy * dy * h2)
    return length


def _smoothed_perimeter(xs, ys, pw: float, ph: float) -> float:
    """`PolygonRoi.getSmoothedPerimeter(ImagePlus)` (`PolygonRoi.java:1307-1335`)."""
    length = _smoothed_line_length(xs, ys, pw, ph)
    dx = xs[-1] - xs[0]
    dy = ys[-1] - ys[0]
    return length + math.sqrt(dx * dx * pw * pw + dy * dy * ph * ph)


def _polygon_length(roi: Roi, pw: float, ph: float) -> float:
    """`PolygonRoi.getLength(ImagePlus)` (`PolygonRoi.java:1397-1486`)."""
    if _is_traced_polygon(roi):
        return _traced_perimeter(roi, pw, ph)
    if roi.x_spline is not None:                                # PolygonRoi:1409-1410
        xs = roi.x_spline
        ys = roi.y_spline
    else:
        xs = roi.xs or []
        ys = roi.ys or []
    n = len(xs)
    if n > 2:
        if roi.type == FREEROI:
            return _smoothed_perimeter(xs, ys, pw, ph)
        if roi.type == FREELINE and not (roi.width == 0 or roi.height == 0):
            return _smoothed_line_length(xs, ys, pw, ph)
    if n < 2:
        return 0.0
    length = 0.0
    for i in range(n - 1):
        dx = (xs[i + 1] - xs[i]) * pw
        dy = (ys[i + 1] - ys[i]) * ph
        length += math.sqrt(dx * dx + dy * dy)
    if roi.is_area():
        dx = (xs[0] - xs[n - 1]) * pw
        dy = (ys[0] - ys[n - 1]) * ph
        length += math.sqrt(dx * dx + dy * dy)
    return length


def _f32(value: float) -> float:
    return struct.unpack("f", struct.pack("f", value))[0]


def _pt_seg_dist_sq(x1: float, y1: float, x2: float, y2: float,
                    px: float, py: float) -> float:
    """`java.awt.geom.Line2D.ptSegDistSq` for `CubicCurve2D.getFlatnessSq`."""
    x2 -= x1
    y2 -= y1
    px -= x1
    py -= y1
    dotprod = px * x2 + py * y2
    if dotprod <= 0.0:
        projlen_sq = 0.0
    else:
        px = x2 - px
        py = y2 - py
        dotprod = px * x2 + py * y2
        projlen_sq = 0.0 if dotprod <= 0.0 else (dotprod * dotprod) / (x2 * x2 + y2 * y2)
    len_sq = px * px + py * py - projlen_sq
    return 0.0 if len_sq < 0.0 else len_sq


def _oval_float_polygon(x: int, y: int, width: int, height: int,
                        flatness: float = 0.1, limit: int = 10):
    """Flatten `Ellipse2D.Double(x-0.0004, y-0.0004, w+0.0008, h+0.0008)` (`OvalRoi.java:338`)."""
    ex = x - 0.0004
    ey = y - 0.0004
    ew = width + 0.0008
    eh = height + 0.0008
    if ew < 0.0 or eh < 0.0:
        return [], []
    ctrl = 0.5522847498307933
    pcv = 0.5 + ctrl * 0.5
    ncv = 0.5 - ctrl * 0.5
    segments = (
        (1.0, pcv, pcv, 1.0, 0.5, 1.0),
        (ncv, 1.0, 0.0, pcv, 0.0, 0.5),
        (0.0, ncv, ncv, 0.0, 0.5, 0.0),
        (pcv, 0.0, 1.0, ncv, 1.0, 0.5),
    )
    flat_sq = flatness * flatness
    xs: list[float] = [_f32(ex + ew)]
    ys: list[float] = [_f32(ey + 0.5 * eh)]

    def _subdivide(x1, y1, cx1, cy1, cx2, cy2, x2, y2, level):
        d1 = _pt_seg_dist_sq(x1, y1, x2, y2, cx1, cy1)
        d2 = _pt_seg_dist_sq(x1, y1, x2, y2, cx2, cy2)
        if level < limit and max(d1, d2) >= flat_sq:
            x12 = (x1 + cx1) * 0.5
            y12 = (y1 + cy1) * 0.5
            cx = (cx1 + cx2) * 0.5
            cy = (cy1 + cy2) * 0.5
            x21 = (cx2 + x2) * 0.5
            y21 = (cy2 + y2) * 0.5
            cx12 = (x12 + cx) * 0.5
            cy12 = (y12 + cy) * 0.5
            cx21 = (cx + x21) * 0.5
            cy21 = (cy + y21) * 0.5
            mx = (cx12 + cx21) * 0.5
            my = (cy12 + cy21) * 0.5
            _subdivide(x1, y1, x12, y12, cx12, cy12, mx, my, level + 1)
            _subdivide(mx, my, cx21, cy21, x21, y21, x2, y2, level + 1)
        else:
            xs.append(_f32(x2))
            ys.append(_f32(y2))

    curx = ex + ew
    cury = ey + 0.5 * eh
    for c0, c1, c2, c3, c4, c5 in segments:
        nx = ex + c4 * ew
        ny = ey + c5 * eh
        _subdivide(curx, cury, ex + c0 * ew, ey + c1 * eh,
                   ex + c2 * ew, ey + c3 * eh, nx, ny, 0)
        curx, cury = nx, ny
    if len(xs) > 1 and xs[-1] == xs[0] and ys[-1] == ys[0]:
        xs.pop()
        ys.pop()
    return xs, ys


def _feret_pixel_scale(roi, imp=None) -> tuple[float, float]:
    """Read `(pw, ph)` for `get_feret_values()` (`Roi.java:385-390`, `OvalRoi.java:46-51`)."""
    target = imp if imp is not None else getattr(roi, "imp", None)
    if target is None:
        return 1.0, 1.0
    cal = getattr(target, "calibration", None)
    if cal is None and hasattr(target, "get_calibration"):
        cal = target.get_calibration()
    if cal is None and hasattr(target, "pixel_width"):
        cal = target
    if cal is None:
        return 1.0, 1.0
    return float(cal.pixel_width), float(cal.pixel_height)


def _convex_hull(xs, ys):
    """`FloatPolygon.getConvexHull()` (`FloatPolygon.java:155-218`) — Jarvis march."""
    n = len(xs)
    if n == 0:
        return [], []
    smallest_y = min(ys)
    smallest_x = float("inf")
    p1 = 0
    for i in range(n):
        if ys[i] == smallest_y and xs[i] < smallest_x:
            smallest_x = xs[i]
            p1 = i
    pstart = p1
    xx: list[float] = []
    yy: list[float] = []
    while True:
        x1 = float(xs[p1])
        y1 = float(ys[p1])
        p2 = p1
        x2 = 0.0
        y2 = 0.0
        while True:
            p2 = 0 if p2 + 1 == n else p2 + 1
            if p2 == p1:
                break
            x2 = float(xs[p2])
            y2 = float(ys[p2])
            if not (x2 == x1 and y2 == y1):
                break
        p3 = 0 if p2 + 1 == n else p2 + 1
        if p2 != p1:
            while True:
                x3 = float(xs[p3])
                y3 = float(ys[p3])
                det = x1 * (y2 - y3) - y1 * (x2 - x3) + (y3 * x2 - y2 * x3)
                collinear_and_further = False
                if det == 0.0 and p3 != p2:
                    d2sqr = (x2 - x1) * (x2 - x1) + (y2 - y1) * (y2 - y1)
                    d3sqr = (x3 - x1) * (x3 - x1) + (y3 - y1) * (y3 - y1)
                    collinear_and_further = d3sqr > d2sqr
                if det > 0.0 or collinear_and_further:
                    x2, y2, p2 = x3, y3, p3
                p3 = 0 if p3 + 1 == n else p3 + 1
                if p3 == p1:
                    break
        xx.append(x1)
        yy.append(y1)
        if p2 == p1:
            break
        p1 = p2
        if len(xx) > 1 and float(xs[p1]) == xx[0] and float(ys[p1]) == yy[0]:
            break
        if p1 == pstart:
            break
    return xx, yy


def to_int_r(values):
    """`Roi.toIntR(float[])`, Roi.java:2507-2512 — `Math.round` over an array.

    `floor(v + 0.5)`, and **not** Python's `round`, which breaks a tie to even. The two
    disagree on every `.5`, which is most of the coordinates a rotated rectangle produces.
    """
    return [int(math.floor(v + 0.5)) for v in values]


def oval_polygon(x: int, y: int, width: int, height: int):
    """`OvalRoi.getPolygon()`, OvalRoi.java:317-334 — *"outlines the mask"*, and it does so
    by **tracing the mask it would have filled**.

        ImageProcessor mask = getMask();
        Wand wand = new Wand(mask);
        wand.autoOutline(width/2, height/2, 255, 255);
        for (i) { wand.xpoints[i] += x; wand.ypoints[i] += y; }
        return new Polygon(wand.xpoints, wand.ypoints, wand.npoints);

    So an oval's outline is not an ellipse equation: it is `oval_mask`'s array handed to
    `wand`, which is the same composition `image_processor.fill_oval` already makes and the
    same fixed point `docs/wayfinder/plugin-mechanisms.md` §1 measured over 153 boxes.
    Factored out here because [#426](https://github.com/aseeber/PyFiji/issues/426) gave it a
    second caller — `draw_pixels` on an oval selection, where the traced polygon is
    *drawn* rather than refilled, so the two callers exercise the trace in opposite
    directions.

    Returns `(xs, ys)` in absolute image coordinates.
    """
    from pyfiji.ij1 import oval_mask
    from pyfiji.ij1.wand import Wand

    wand = Wand(oval_mask.get_mask(width, height))            # `:325-326`
    wand.auto_outline(width // 2, height // 2, 255, 255)      # `:327`
    xs = [px + x for px in wand.xpoints[:wand.npoints]]       # `:329-331`
    ys = [py + y for py in wand.ypoints[:wand.npoints]]
    return xs, ys


def line_ends(roi):
    """A `Line`'s four endpoint coordinates, `(x1d, y1d, x2d, y2d)`.

    `Line.drawPixels:554` recomputes them as `getXBase()+x1R` and so on, which is ij1
    reassembling the endpoints from a base and four relative doubles. PyFiji's `Roi` keeps
    the pair in `bounds` — the field whose meaning is keyed by type, as the class docstring
    says: the sub-pixel box for a rectangle or an oval, **the endpoints** for a line. A
    line without one falls back to the corners of its integer box, which is what
    `roi_decoder` produces for a blob written before sub-pixel resolution existed.
    """
    if roi.bounds is not None:
        return roi.bounds
    return float(roi.x), float(roi.y), float(roi.x + roi.width), float(roi.y + roi.height)


def line_polygon(roi):
    """`Line.getFloatPolygon()`, Line.java:513-539 — two points, or a four-cornered box.

        if (strokeWidth <= 1) { (x1d,y1d), (x2d,y2d) }
        else {
            dx = x2d-x1d; dy = y2d-y1d; len = length(dx,dy);
            dx *= 0.5/len; dy *= 0.5/len;      // half unit vector along the line
            p1 = (x1d+0.5-dx+dy*w, y1d+0.5-dy-dx*w);   p2 = (x1d+0.5-dx-dy*w, ...);
            p3 = (x2d+0.5+dx-dy*w, ...);               p4 = (x2d+0.5+dx+dy*w, ...);
        }

    **Three different half-pixels are in those four expressions.** The `+0.5` is ij1's own
    comment — *"area vs. line coordinate convention"*, the offset this module's class
    docstring names. The `-dx`/`+dx` extend the box half a pixel past each end. And
    `dy*strokeWidth` is a *half*-width, because `dy` was already scaled by `0.5/len`. Only
    the first of the three is about the convention; the other two are the shape.

    Returns floats. `Line.getPolygon()` (`:498-501`) is this rounded through `to_int_r`,
    and the two callers want different ones — `filler.Filler._clear` and `draw_pixels` take
    the rounded pair, `line_area_mask` needs the floats.
    """
    x1, y1, x2, y2 = line_ends(roi)
    width = roi.stroke_width
    if width <= 1:                                            # `:515-518`
        return [float(x1), float(x2)], [float(y1), float(y2)]
    dx, dy = x2 - x1, y2 - y1                                 # `:520-521`
    length = math.sqrt(dx * dx + dy * dy)                     # `:522`
    dx *= 0.5 / length                                        # `:523-524`
    dy *= 0.5 / length
    xs = [x1 + 0.5 - dx + dy * width,                         # `:525-532`
          x1 + 0.5 - dx - dy * width,
          x2 + 0.5 + dx - dy * width,
          x2 + 0.5 + dx + dy * width]
    ys = [y1 + 0.5 - dy - dx * width,
          y1 + 0.5 - dy + dx * width,
          y2 + 0.5 + dy + dx * width,
          y2 + 0.5 + dy - dx * width]
    # The `(float)` casts at `:533-536`, kept because the result is rounded straight
    # afterwards and a double and its float32 can round to different integers.
    return ([float(np.float32(v)) for v in xs], [float(np.float32(v)) for v in ys])


def get_mask(roi):
    """`Roi.getMask()` and the three subclass overrides of it, as one dispatch on `type`.

    ij1 has four methods here and PyFiji has one `Roi`, so what is a virtual call there is a
    switch here — `roi_decoder`'s arrangement and ADR 0007 §6's consequence:

      * `Roi.getMask()` (`Roi.java:1734-1739`) returns **null**, except for a **rounded**
        rectangle, which it rasterises as a `ShapeRoi` over a `RoundRectangle2D.Float`. Its
        javadoc one line above says *"Always returns null for rectangular Roi's"* and has
        been wrong since `cornerDiameter` arrived; the second arm is what `corner_diameter`
        reaches and it refuses by name below. A line and a point inherit this method.
      * `OvalRoi.getMask()` (`OvalRoi.java:403-425`) — `ij1/oval_mask.py`, built by
        [#121](https://github.com/aseeber/PyFiji/issues/121).
      * `PolygonRoi.getMask()` (`PolygonRoi.java:1236-1251`) — a `PolygonFiller` over the
        vertices **relative to the bounds**, which is `PolygonRoi`'s own storage
        (`:555-568`) where PyFiji's `xs`/`ys` are absolute image pixels. Types `POLYGON`,
        `FREEROI` and `TRACED_ROI`; a freehand selection is `FreehandRoi`, which extends
        `PolygonRoi`, and a traced one comes out of `ij.gui.Wand` as one.
      * `ShapeRoi.getMask()` (`ShapeRoi.java:1034-1060`) — `shape_roi.get_mask`, built by
        [#621](https://github.com/aseeber/PyFiji/issues/621).

    **THIS IS ONE STATEMENT THAT HAD TWO SPELLINGS, AND THE REFUSED ONE WAS THE ij1 ONE.**
    `plugin_filter_runner.mask_of` has raised for the polygon family and the composite since
    [#96](https://github.com/aseeber/PyFiji/issues/96), naming *"three decisions this ticket
    had no reference for"*; and `tools/command_survey.py`'s `roi_string` has answered all
    three since [#314](https://github.com/aseeber/PyFiji/issues/314),
    [#355](https://github.com/aseeber/PyFiji/issues/355) and #621, **graded byte for byte
    against committed cells** — `command-effects.tsv:115`'s `2:48,48,24,24:a240facb` for a
    polygon, `:324`'s `1:16,16,32,32:71889522` and `1:24,8,48,48:b164b938` for two ovals,
    and `:112`'s `9:0,0,64,64:de892129` and `4:0,0,96,64:5aab2559` for a composite and a
    traced one. [#638](https://github.com/aseeber/PyFiji/issues/638) is where the two met:
    the survey's copy is now this function and `mask_of` calls it, so *"they agree"* is
    unnecessary to assert — which is #636's `text_roi.box_from_baseline` repair in a second
    place, and the second time a reading that had been missing from `ij1/` for hundreds of
    tickets turned out to be sitting in `tools/`, measured.

    **The three decisions the old refusal named are answered by the data model and not by a
    new measurement**, which is why the oracle could sit unread for so long:

      * *which arm a `PolygonRoi` takes* — the integer one, because `Roi.xs`/`ys` are
        `tuple[int, ...]`. `buildEdgeTable`'s float arm needs `xpf` and the spline arm needs
        `xSpline`, and ADR 0007 §6's `Roi` carries neither field.
      * *how the mask's box is sized* — `roi.width` by `roi.height`, with the vertices
        shifted by `roi.x`/`roi.y`. That is what the three graded cells check.
      * *`ShapeRoi` for `COMPOSITE`* — built, and `:112` grades it on one specimen while
        grading the traced arm on the other.

    **`cachedMask` is not transcribed**, in any of the four: ij1 keeps the last array on the
    selection and re-uses it when the box has not changed (`PolygonRoi.java:1237-1240`,
    `OvalRoi.java:404-406`, `ShapeRoi.java:1036-1039`), and PyFiji's `Roi` is a value object
    with no mutable cache. A caller that asked twice gets the same answer either way —
    `shape_roi.get_mask`'s docstring already says so for its own arm.

    Returns an `(h, w)` `uint8` array of 0 and 255, or `None` where ij1 returns null.
    """
    from pyfiji.ij1 import oval_mask, shape_roi
    from pyfiji.ij1.polygon_filler import PolygonFiller

    if roi is None:
        return None
    if roi.type == RECTANGLE:
        if roi.corner_diameter > 0:                               # `Roi.java:1735`
            rr_path = _round_rect_path(0.0, 0.0, float(roi.width), float(roi.height),
                                       float(roi.corner_diameter))
            xp, yp, n = shape_roi.get_float_polygon(
                shape_roi.new(rr_path), shape_roi.FILL_FLATNESS, True, False, False)
            filler = PolygonFiller()
            filler.set_polygon_float(xp, yp, n, 0.0, 0.0)
            return filler.get_mask(roi.width, roi.height)
        return None                                   # `Roi.getMask():1738`, ij1's own null
    if roi.type == OVAL:
        return oval_mask.get_mask(roi.width, roi.height)          # `OvalRoi.java:403-425`
    if roi.type == COMPOSITE:
        return shape_roi.get_mask(roi)                            # `ShapeRoi.java:1034-1060`
    if roi.type in (POLYGON, FREEROI, TRACED_ROI, POLYLINE, FREELINE, ANGLE):
        pts_x = roi.x_spline if roi.x_spline is not None else roi.xs
        pts_y = roi.y_spline if roi.y_spline is not None else roi.ys
        filler = PolygonFiller()                                  # `PolygonRoi.java:1241`
        if roi.x_spline is not None or roi.sub_pixel or any(isinstance(v, float) for v in pts_x):
            base_x, base_y = roi._float_base()                    # `PolygonRoi.java:1243-1245`
            filler.set_polygon_float([_f32(v - base_x) for v in pts_x],
                                     [_f32(v - base_y) for v in pts_y],
                                     len(pts_x), base_x - roi.x, base_y - roi.y)
        else:
            filler.set_polygon([v - roi.x for v in pts_x],        # `:1247`
                               [v - roi.y for v in pts_y], len(pts_x))
        return filler.get_mask(roi.width, roi.height)             # `:1248`
    return None                                                   # `Roi.java:1738`


def _split_path_subpaths(segments):
    """Split a ``shape_roi.Path.segments`` list into ``[subpath, ...]`` at each ``M``."""
    subpaths = []
    cur = []
    for seg in segments:
        if seg[0] == "M" and cur:
            subpaths.append(cur)
            cur = [seg]
        else:
            cur.append(seg)
    if cur:
        subpaths.append(cur)
    return subpaths


def _is_axis_rect_subpath(sp, target_corners):
    """Return True if ``sp`` is a closed 4-corner polygon with vertices == ``target_corners``."""
    if len(sp) < 5 or sp[-1][0] != "Z":
        return False
    if any(seg[0] not in ("M", "L") for seg in sp[:-1]):
        return False
    pts = [(float(seg[1]), float(seg[2])) for seg in sp[:-1]]
    if len(pts) == 5 and pts[-1] == pts[0]:
        pts = pts[:-1]
    return len(pts) == 4 and set(pts) == target_corners


def line_area_mask(roi):
    """`Roi.convertLineToArea(roi)` for a straight line, reduced to what its one caller
    wants: `(x, y, mask)`.

    ij1 returns a `RotatedRectRoi` (`Roi.java:2751-2762`):

        double lineWidth = line.getStrokeWidth();
        if (lineWidth<1.0) lineWidth = 1.0;
        if (line.getType()==Roi.LINE) {
            FloatPolygon p = ((Line)line).getFloatPoints();
            roi2 = new RotatedRectRoi(p.x[0],p.y[0],p.x[1],p.y[1],lineWidth);
            line.setStrokeWidth(lineWidth);
        } else { ... a polyline, traced segment by segment ... }

    and `Filler.fill:102-105` uses exactly two things off it — `ip.setRoi(roi2)` and
    `roi2.getMask()`. **So this returns those two and not a `Roi`**, which is a deliberate
    narrowing and the reason is the dataclass: PyFiji's `Roi` carries `xs`/`ys` as
    **integers** and a rotated rectangle's four vertices are not integers
    (`RotatedRectRoi.java:86-93` casts each to `float`). A `Roi` that rounded them would be
    a different selection from ij1's, and one that grew a float vertex pair would move a
    class `roi_encoder` and `roi_decoder` round-trip byte for byte.

    For `roi.type != LINE` (`POLYLINE`/`FREELINE`/`ANGLE`), `convert_line_to_area(roi)`
    builds the union of segment rectangles and joint triangles via `PolygonFiller` and
    `ThresholdToSelection`, and this helper returns `(area_roi.x, area_roi.y, mask)`.
    """
    from pyfiji.ij1.polygon_filler import PolygonFiller

    if roi is None or not roi.is_line():
        raise ValueError("Line selection required")           # `Roi.java:2753`
    line_width = max(roi.stroke_width, 1.0)                   # `:2754-2756`
    if roi.type != LINE:                                      # `:2757`, and its `else`
        area_roi = convert_line_to_area(roi)
        if area_roi is None:
            return roi.x, roi.y, np.zeros((0, 0), dtype=np.uint8)
        mask = get_mask(area_roi)
        if mask is None:
            mask = np.full(
                (max(area_roi.height, 0), max(area_roi.width, 0)),
                255, dtype=np.uint8,
            )
        return area_roi.x, area_roi.y, mask
    x1, y1, x2, y2 = line_ends(roi)
    # `RotatedRectRoi.makeRectangle`, RotatedRectRoi.java:81-98 — four float vertices, half
    # the width perpendicular to the line at each end. `wsa`/`wca` are ij1's own names, and
    # the vertex order below is ij1's: index 0 and 3 at the first end, 1 and 2 at the second.
    length = math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)       # `:82`
    wsa = 0.5 * line_width * (y2 - y1) / length               # `:83`
    wca = -0.5 * line_width * (x2 - x1) / length              # `:84`
    xpf = [float(np.float32(v)) for v in                      # `:86-93`
           (x1 + wsa, x2 + wsa, x2 - wsa, x1 - wsa)]
    ypf = [float(np.float32(v)) for v in
           (y1 + wca, y2 + wca, y2 - wca, y1 - wca)]
    # `makePolygonRelative` (`PolygonRoi.java:1552-1566`) puts the integer box at the floor
    # of the float bounds and makes the vertices relative to the float base, so
    # `getXBase()-x` — the offset `PolygonRoi.getMask:1245` hands the filler — is the
    # fractional part of the base and nothing else.
    xbase, ybase = min(xpf), min(ypf)
    x0, y0 = int(math.floor(xbase)), int(math.floor(ybase))
    width = max(int(math.floor(max(xpf) + 0.5)) - x0, 1)
    height = max(int(math.floor(max(ypf) + 0.5)) - y0, 1)
    filler = PolygonFiller()
    filler.set_polygon_float([v - xbase for v in xpf], [v - ybase for v in ypf], 4,
                             xbase - x0, ybase - y0)          # `PolygonRoi.java:1245`
    return x0, y0, filler.get_mask(width, height)


def _draw_arrow_pixels(plane, roi, value, line_width: int = 1):
    """`Arrow.drawPixels(ImageProcessor)`, `Arrow.java:262-282`."""
    import numpy as np

    from pyfiji.ij1 import (
        arrow as arrow_mod,
        image_plus,
        image_processor,
        polygon_filler,
        threshold_to_selection,
    )

    x1, y1, x2, y2 = line_ends(roi)
    sw_val = float(roi.stroke_width) if roi.stroke_width > 0 else 1.0
    pts_list = []
    pts1 = arrow_mod.calculate_points(
        x1, y1, x2, y2, roi.arrow_style, roi.head_size, sw_val, roi.double_headed
    )
    if pts1 is None:                                              # :264-265
        return plane
    pts_list.append(pts1)
    if roi.double_headed:                                         # :267-271
        pts2 = arrow_mod.calculate_points(
            x2, y2, x1, y1, roi.arrow_style, roi.head_size, sw_val, True
        )
        if pts2 is not None:
            pts_list.append(pts2)

    half = sw_val * 0.5
    polys: list[list[tuple[float, float]]] = []
    for apts in pts_list:
        for chain in arrow_mod.subpaths(apts, roi.arrow_style):
            normals = []
            dirs = []
            for (px, py), (qx, qy) in itertools.pairwise(chain):
                dx, dy = qx - px, qy - py
                seg = math.hypot(dx, dy)
                dirs.append((dx, dy))
                if seg == 0.0:
                    normals.append(None)
                    continue
                nx, ny = -dy / seg, dx / seg
                normals.append((nx, ny))
                polys.append([
                    (px + half * nx, py + half * ny),
                    (qx + half * nx, qy + half * ny),
                    (qx - half * nx, qy - half * ny),
                    (px - half * nx, py - half * ny),
                ])
            for i in range(len(normals) - 1):
                n1, n2 = normals[i], normals[i + 1]
                if n1 is None or n2 is None or n1 == n2:
                    continue
                denom = 1.0 + n1[0] * n2[0] + n1[1] * n2[1]
                if denom <= 0.0:
                    continue
                mx = (n1[0] + n2[0]) / denom
                my = (n1[1] + n2[1]) / denom
                if math.hypot(mx, my) >= arrow_mod.MITER_LIMIT:
                    continue
                (pdx, pdy), (dx, dy) = dirs[i], dirs[i + 1]
                sign = 1.0 if pdx * dy <= pdy * dx else -1.0
                vx, vy = chain[i + 1]
                polys.append([
                    (vx, vy),
                    (vx + sign * half * n1[0], vy + sign * half * n1[1]),
                    (vx + sign * half * mx, vy + sign * half * my),
                    (vx + sign * half * n2[0], vy + sign * half * n2[1]),
                ])
        if roi.arrow_style in (arrow_mod.FILLED, arrow_mod.NOTCHED):
            _t, hb, left, tip, right = apts
            polys.append([hb, left, tip, right])

    if not polys:
        return plane
    all_x = [px for poly in polys for px, _ in poly]
    all_y = [py for poly in polys for _, py in poly]
    x0 = max(0, int(math.floor(min(all_x))))
    y0 = max(0, int(math.floor(min(all_y))))
    x1b = min(plane.width, int(math.ceil(max(all_x))) + 1)
    y1b = min(plane.height, int(math.ceil(max(all_y))) + 1)
    mw, mh = x1b - x0, y1b - y0
    if mw <= 0 or mh <= 0:
        return plane
    mask = np.zeros((mh, mw), dtype=np.uint8)
    for poly in polys:
        pf = polygon_filler.PolygonFiller()
        pf.set_polygon_float([px - x0 for px, _ in poly],
                             [py - y0 for _, py in poly], len(poly))
        mask |= pf.get_mask(mw, mh)

    if roi.outline:                                               # :272-277
        lw = max(1, int(math.floor(_arrow_outline_width(pts1, roi) + 0.5)))
        mask_plane = image_processor.Plane(mask, image_plus.GRAY8)
        traced = threshold_to_selection.convert(mask_plane, 255.0, 255.0)
        if traced is None:
            return plane
        traced = move_roi(traced, x0, y0)
        return draw_pixels(plane, traced, value, lw)
    rect = (x0, y0, mw, mh)                                       # :278-281
    return image_processor.fill(
        plane, rect, image_processor.fill_value(plane, value), mask
    )


def _draw_text_pixels(plane, roi, value):
    """`TextRoi.drawPixels(ImageProcessor)`, `TextRoi.java:213-242`."""
    from pyfiji.ij1 import fonts, image_plus, image_processor, text_roi, toolbar

    if not roi.text:
        return plane
    family, style, size = (
        roi.text_font if roi.text_font is not None
        else (text_roi.DEFAULT_FAMILY, text_roi.DEFAULT_STYLE, text_roi.DEFAULT_SIZE)
    )
    if isinstance(style, int):
        style = text_roi._STYLE_NAMES.get(style, text_roi.DEFAULT_STYLE)
    ascent, descent, _leading, _lh = fonts.java_font_metrics(size, family)
    font_height = ascent + descent                                # :219
    bx, by = roi._float_base()
    xi = int(math.floor(bx + 0.5))                                # :223
    yi = int(math.floor(by + 0.5))                                # :224
    if isinstance(value, tuple):
        color = value
        raw_value = None
    elif isinstance(value, (int, float)) and plane.image_type == image_plus.COLOR_RGB:
        iv = int(value)
        color = ((iv >> 16) & 0xFF, (iv >> 8) & 0xFF, iv & 0xFF)
        raw_value = iv
    elif value is not None:
        color = toolbar.get_foreground_color()
        raw_value = value
    else:
        color = toolbar.get_foreground_color()
        raw_value = None

    yy = 0
    for line in text_roi.split_lines(roi.text)[:text_roi.MAX_LINES]:  # :225
        lx = xi
        if roi.justification == text_roi.CENTER:                  # :230-233
            tw = image_processor.get_string_width(
                plane, line, size, style, roi.anti_alias)
            lx = xi + (roi.width - tw) // 2
        elif roi.justification == text_roi.RIGHT:                 # :234-237
            tw = image_processor.get_string_width(
                plane, line, size, style, roi.anti_alias)
            lx = xi + roi.width - tw
        plane, _ = image_processor.draw_string(
            plane, line, lx, yi + yy + font_height, size, style,
            antialiased=roi.anti_alias, color=color, family=family,
            raw_value=raw_value,
        )
        yy += font_height                                         # :240
    return plane


def draw_pixels(plane, roi, value, line_width: int = 1):
    """`Roi.drawPixels(ImageProcessor)` and subclass overrides, dispatched on `type`/`subtype`."""
    from pyfiji.ij1 import analyzer, image_processor, line as line_module, roi_decoder, shape_roi

    if roi is None:
        # `Filler.draw:118` dereferences this, and ij1 answers with a
        # NullPointerException whenever the runner's `ROI_REQUIRED` has not already stopped
        # the click. `filler-reference.tsv`'s one declared THREW row is exactly that.
        raise AttributeError(
            "Roi.drawPixels on a null selection (Roi.java:1490) — ij1 throws "
            "NullPointerException here, and only the PlugInFilterRunner's ROI_REQUIRED "
            "check stops a menu click from reaching it")
    if roi.subtype == roi_decoder.SUBTYPE_TEXT:                   # TextRoi.java:213-242
        return _draw_text_pixels(plane, roi, value)
    if roi.is_arrow:                                              # Arrow.java:262-282
        return _draw_arrow_pixels(plane, roi, value, line_width)
    width = _stroke_line_width(roi, line_width)
    if roi.type == RECTANGLE:                                     # Roi.java:1490-1505
        if roi.corner_diameter > 0:                               # :1495-1496, :1508-1518
            xs, ys = _rounded_rect_points(
                roi.x, roi.y, roi.width, roi.height, roi.corner_diameter
            )
            return image_processor.draw_polyline(plane, xs, ys, value, width, True)
        if width == 1:                                            # :1497-1498
            return image_processor.draw_rect(plane, roi.x, roi.y, roi.width + 1,
                                             roi.height + 1, value, width)
        return image_processor.draw_rect(plane, roi.x, roi.y, roi.width,   # :1500
                                         roi.height, value, width)
    if roi.type == OVAL:                                          # OvalRoi.java:303-315
        xs, ys = oval_polygon(roi.x, roi.y, roi.width, roi.height)
        if not xs:                                                # :305
            return plane
        return image_processor.draw_polygon(plane, xs, ys, value, width)
    if roi.type == LINE:                                          # Line.java:548-565
        fill_line = roi.stroke_width > 1 and line_module.get_width() <= 1      # :549
        pen = (int(math.floor(roi.stroke_width + 0.5)) if fill_line else 1)    # :550-553
        if roi.stroke_width <= 1 or fill_line:                    # :556
            x1, y1, x2, y2 = line_ends(roi)                       # :555
            xs, ys = to_int_r([x1, x2]), to_int_r([y1, y2])       # :557-558
            return image_processor.draw_line(plane, xs[0], ys[0], xs[1], ys[1], value, pen)
        xs, ys = line_polygon(roi)                                # :560
        return image_processor.draw_polygon(plane, to_int_r(xs), to_int_r(ys),  # :561
                                            value, pen)
    if roi.type == POINT:                                         # PointRoi.java:331-340
        if not roi.xs:
            return plane
        return image_processor.draw_points(
            plane, to_int_r(roi.xs), to_int_r(roi.ys), value, analyzer.mark_width
        )                                                         # :332
    if roi.type in (POLYGON, FREEROI, TRACED_ROI, POLYLINE, FREELINE, ANGLE):
        pts_x = roi.x_spline if roi.x_spline is not None else roi.xs
        pts_y = roi.y_spline if roi.y_spline is not None else roi.ys
        if not pts_x:
            return plane
        close = roi.type in (POLYGON, FREEROI, TRACED_ROI)        # PolygonRoi.java:334-335
        if roi.x_spline is not None or roi.sub_pixel:             # PolygonRoi.java:314-325
            pts_x = [int(math.floor(v + 0.5)) for v in pts_x]
            pts_y = [int(math.floor(v + 0.5)) for v in pts_y]
        return image_processor.draw_polyline(plane, list(pts_x), list(pts_y),
                                             value, width, close)
    if roi.type == COMPOSITE:                                     # ShapeRoi.java:1000-1022
        flat_sq = shape_roi.FLATNESS * shape_roi.FLATNESS
        for sub, closed in _shape_subpaths(roi.shape, flat_sq):
            if not sub:
                continue
            sxs = [roi.x + int(px) for px, _ in sub]
            sys_ = [roi.y + int(py) for _, py in sub]
            if closed:
                sxs.append(sxs[0])
                sys_.append(sys_[0])
            plane = image_processor.draw_polyline(
                plane, sxs, sys_, value, line_width, False
            )
        return plane
    return plane


def _jdiv(numerator: float, denominator: float) -> float:
    """Java `double / double`: returns NaN for 0/0 and +/-inf for x/0."""
    if denominator != 0.0:
        return numerator / denominator
    if numerator == 0.0 or numerator != numerator:
        return float("nan")
    return float("inf") if numerator > 0.0 else float("-inf")


class _FloatSplineFitter:
    """`SplineFitter(float[], float[], int, boolean)`, `SplineFitter.java:30-32, 92-219`."""

    EXTEND_BY = 7                                                 # :17

    def __init__(self, x, y, n: int, closed: bool):
        if closed:                                                # :93-115
            extend_by = self.EXTEND_BY
            if extend_by >= n:
                extend_by = n - 1
            n2 = n + 2 * extend_by
            xx = [0.0] * n2
            yy = [0.0] * n2
            for i in range(extend_by):
                xx[i] = _f32(x[n - (extend_by - i + 1)] - x[n - 1])
                yy[i] = _f32(y[n - (extend_by - i + 1)])
            for i in range(extend_by, extend_by + n):
                xx[i] = _f32(x[i - extend_by])
                yy[i] = _f32(y[i - extend_by])
            for i in range(extend_by + n, n2):
                xx[i] = _f32(x[i + 1 - (extend_by + n)] - x[0] + x[n - 1])
                yy[i] = _f32(y[i + 1 - (extend_by + n)])
            n = n2
            x = xx
            y = yy
        y2 = [0.0] * n                                            # :120
        c_p = [0.0] * n                                           # :121
        new_x = float(x[1])                                       # :131
        new_y = float(y[1])                                       # :132
        cj = float(x[1] - x[0])                                   # :133
        new_dj = _jdiv(float(y[1] - y[0]), cj)                    # :134
        j = 1                                                     # :137
        while j < n - 1:                                          # :138
            old_x = new_x                                         # :139
            old_y = new_y                                         # :140
            aj = cj                                               # :141
            old_dj = new_dj                                       # :142
            new_x = float(x[j + 1])                               # :144
            new_y = float(y[j + 1])                               # :145
            cj = new_x - old_x                                    # :146
            new_dj = _jdiv(new_y - old_y, cj)                     # :147
            bj = 2.0 * (cj + aj)                                  # :148
            inv_denom = _jdiv(1.0, bj - aj * c_p[j - 1])          # :149
            dj = 6.0 * (new_dj - old_dj)                          # :150
            y2[j] = (dj - aj * y2[j - 1]) * inv_denom             # :151
            c_p[j] = cj * inv_denom                               # :152
            j += 1                                                # :153
        while j > 0:                                              # :157
            j -= 1                                                # :158
            y2[j] = y2[j] - c_p[j] * y2[j + 1]                    # :159
        self.y2 = y2
        self.xpoints = x
        self.ypoints = y
        self.npoints = n

    def eval_spline(self, xp: float) -> float:
        """`evalSpline(float[], float[], int, double)`, `SplineFitter.java:198-219`."""
        x = self.xpoints
        y = self.ypoints
        ls = 0                                                    # :203
        rs = self.npoints - 1                                     # :204
        while rs > 1 + ls:                                        # :205
            m = int(math.floor(0.5 * (ls + rs)))                  # :206
            if x[m] < xp:                                         # :207
                ls = m
            else:
                rs = m
        ba = float(x[rs] - x[ls])                                 # :211
        xa = xp - x[ls]                                           # :212
        bx = float(x[rs]) - xp                                    # :213
        ba2 = ba * ba                                             # :214
        lower = xa * y[rs] + bx * y[ls]                           # :215
        c = (xa * xa - ba2) * xa * self.y2[rs]                    # :216
        d = (bx * bx - ba2) * bx * self.y2[ls]                    # :217
        return _jdiv(lower + _jdiv(c + d, 6.0), ba)               # :218


class _PlaneCarrier:
    """Minimal `ImagePlus` duck adapter around a single `Plane` for `Line.getPixels`."""

    def __init__(self, plane):
        self._plane = plane
        self.roi = None

    def processor(self):
        return self._plane

    def bit_depth(self):
        return self._plane.bit_depth

    def draw(self):
        pass


def _compute_spline(roi: Roi, evaluation_points: int) -> tuple[list[float], list[float]]:
    """`PolygonRoi.getSpline(int, float[], float[])`, `PolygonRoi.java:948-993`."""
    if not roi.sub_pixel:                                         # :949-952
        roi.enable_sub_pixel_resolution()
    base_x, base_y = roi._float_base()
    xpf = [_f32(v - base_x) for v in roi.xs]
    ypf = [_f32(v - base_y) for v in roi.ys]
    n_points = len(xpf)
    if n_points < 2 or evaluation_points <= 1:
        return ([_f32(xpf[0] + base_x)] if xpf else [],
                [_f32(ypf[0] + base_y)] if ypf else [])
    is_line = roi.is_line()
    n_nodes = n_points if is_line else n_points + 1               # :958
    node_positions = [0.0] * n_nodes                              # :960
    last_node_pos = _f32(0.0)                                     # :961
    for i in range(1, n_points):                                  # :963
        dx = _f32(xpf[i] - xpf[i - 1])
        dy = _f32(ypf[i] - ypf[i - 1])
        d_len = _f32(math.sqrt(math.sqrt(dx * dx + dy * dy)))     # :966
        if d_len < _f32(0.001):                                   # :967
            d_len = _f32(0.001)
        last_node_pos = _f32(last_node_pos + d_len)               # :968
        node_positions[i] = last_node_pos                         # :969
    if not is_line:                                               # :971
        dx = _f32(xpf[n_points - 1] - xpf[0])
        dy = _f32(ypf[n_points - 1] - ypf[0])
        d_len = _f32(math.sqrt(math.sqrt(dx * dx + dy * dy)))     # :974
        if d_len < _f32(0.001):                                   # :975
            d_len = _f32(0.001)
        last_node_pos = _f32(last_node_pos + d_len)               # :976
        node_positions[n_nodes - 1] = last_node_pos               # :977
        xpf.append(xpf[0])                                        # :979
        ypf.append(ypf[0])                                        # :980
    sfx = _FloatSplineFitter(node_positions, xpf, n_nodes, not is_line)  # :982
    sfy = _FloatSplineFitter(node_positions, ypf, n_nodes, not is_line)  # :983
    scale = float(last_node_pos) / (evaluation_points - 1)        # :986
    xs_out = [_f32(sfx.eval_spline(i * scale) + base_x) for i in range(evaluation_points)]
    ys_out = [_f32(sfy.eval_spline(i * scale) + base_y) for i in range(evaluation_points)]
    return xs_out, ys_out


def _apply_spline(roi: Roi, abs_xs: list[float], abs_ys: list[float]) -> None:
    """`PolygonRoi.setSpline` + `resetSplineFitBoundingRect` (`PolygonRoi.java:932-942, 750-774`)."""
    roi.x_spline = tuple(abs_xs)
    roi.y_spline = tuple(abs_ys)
    if abs_xs and roi.state == NORMAL:                            # :940-941, :750-774
        bx = min(abs_xs)
        by = min(abs_ys)
        bw = max(abs_xs) - bx
        bh = max(abs_ys) - by
        roi.bounds = (float(bx), float(by), float(bw), float(bh))
        roi.x, roi.y, roi.width, roi.height = int_bounds(
            bx, by, bw, bh, roi.is_line_or_point()
        )


def fit_spline(roi: Roi, evaluation_points: int | None = None, *, mag: float = 1.0) -> None:
    """`PolygonRoi.fitSpline()` / `fitSpline(int)` (`PolygonRoi.java:926-1007`)."""
    roi.fit_spline(evaluation_points, mag=mag)


def fit_spline_for_straightening(roi: Roi) -> None:
    """`PolygonRoi.fitSplineForStraightening()` (`PolygonRoi.java:1022-1027`)."""
    roi.fit_spline_for_straightening()


def _get_equidistant_points(
    xpoints: list[float], ypoints: list[float], npoints: int, segment_length: float
) -> tuple[list[float], list[float]]:
    """`PolygonRoi.getEquidistantPoints`, `PolygonRoi.java:1036-1076` (uncalibrated)."""
    if npoints <= 0:
        return [], []
    length = 0.0
    for i in range(npoints - 1):
        length += math.hypot(xpoints[i + 1] - xpoints[i], ypoints[i + 1] - ypoints[i])
    if npoints < 2 or length == 0.0:
        return [xpoints[0]], [ypoints[0]]
    np_out = int(math.floor(length / segment_length + 0.5)) + 1   # :1041, Math.round
    if np_out < 2:
        np_out = 2
    step = length / (np_out - 1)                                  # :1042
    xp_out = [0.0] * np_out                                       # :1043
    yp_out = [0.0] * np_out                                       # :1044
    xp_out[0] = xpoints[0]                                        # :1051
    yp_out[0] = ypoints[0]                                        # :1052
    length_read = 0.0                                             # :1053
    points_written = 1                                            # :1054
    x2, y2 = xpoints[0], ypoints[0]                               # :1056
    for i in range(1, npoints):                                   # :1057
        x1, y1 = x2, y2
        x2, y2 = xpoints[i], ypoints[i]
        dx = x2 - x1
        dy = y2 - y1
        distance = math.hypot(dx, dy)                             # :1062
        length_read += distance                                   # :1063
        dist_over = length_read - points_written * step           # :1064
        while (dist_over >= 0.0 or i == npoints - 1) and points_written < np_out:  # :1065
            frac = 0.0 if distance == 0.0 else dist_over / distance
            xp_out[points_written] = _f32(x2 - frac * dx)         # :1069
            yp_out[points_written] = _f32(y2 - frac * dy)         # :1070
            dist_over -= step                                     # :1071
            points_written += 1                                   # :1072
    return xp_out, yp_out


def _line_circle_intersection(
    ax: float, ay: float, bx: float, by: float,
    cx: float, cy: float, rad: float, ignore_outside: bool
) -> list[float]:
    """`Roi.lineCircleIntersection`, `Roi.java:794-836`."""
    dx_ac = cx - ax
    dy_ac = cy - ay
    len_ac = math.hypot(dx_ac, dy_ac)
    dx_ab = bx - ax
    dy_ab = by - ay
    x_b2 = math.hypot(dx_ab, dy_ab)
    phi1 = math.atan2(dy_ab, dx_ab)
    phi2 = math.atan2(dy_ac, dx_ac)
    phi3 = phi1 - phi2
    x_c2 = len_ac * math.cos(phi3)
    y_c2 = len_ac * math.sin(phi3)
    if abs(y_c2) > rad:                                           # :813
        return []
    half_chord = math.sqrt(rad * rad - y_c2 * y_c2)               # :815
    sect_one = x_c2 - half_chord                                  # :816
    sect_two = x_c2 + half_chord                                  # :817
    coords: list[float] = []
    if (0.0 <= sect_one <= x_b2) or not ignore_outside:           # :820
        coords.append(math.cos(phi1) * sect_one + ax)
        coords.append(math.sin(phi1) * sect_one + ay)
    if (0.0 <= sect_two <= x_b2) or not ignore_outside:           # :826
        coords.append(math.cos(phi1) * sect_two + ax)
        coords.append(math.sin(phi1) * sect_two + ay)
    if half_chord == 0.0 and len(coords) > 2:                     # :832
        coords = coords[:2]
    return coords


def _get_interpolated_polygon(
    px: list[float], py: list[float], interval: float, is_line: bool
) -> tuple[list[float], list[float]]:
    """`Roi.getInterpolatedPolygon(FloatPolygon, double, boolean)`, `Roi.java:639-736`."""
    from pyfiji.ij1.ij import IJ

    allow_to_adjust = interval < 0                                # :640
    interval = abs(interval)                                      # :641
    npoints = len(px)                                             # :645
    if npoints < 2:                                               # :646
        return list(px), list(py)
    if abs(interval) < 0.01:                                      # :648
        IJ.error("Interval must be >= 0.01")
        return list(px), list(py)
    length = 0.0                                                  # FloatPolygon.getLength
    for i in range(npoints - 1):
        length += math.hypot(px[i + 1] - px[i], py[i + 1] - py[i])
    if not is_line:
        length += math.hypot(px[0] - px[npoints - 1], py[0] - py[npoints - 1])
        px = [*px, px[0]]                                         # :653-658
        py = [*py, py[0]]
        npoints += 1
    else:
        px = list(px)
        py = list(py)
    npoints2 = int(10 + (length * 1.5) / interval)                # :660
    try_interval = interval                                       # :662
    min_diff = 1e9                                                # :663
    best_interval = 0.0                                           # :664
    dest_x = [0.0] * max(npoints2, 4)                             # :667
    dest_y = [0.0] * max(npoints2, 4)                             # :668
    n_trials = 50                                                 # :669
    trial = 0                                                     # :670
    dest_ptr = 0
    while trial <= n_trials:                                      # :671
        dest_x[0] = px[0]                                         # :672
        dest_y[0] = py[0]                                         # :673
        src_ptr = 0                                               # :674
        dest_ptr = 0                                              # :675
        x_a = px[0]                                               # :676
        y_a = py[0]                                               # :677
        while src_ptr < npoints - 1:                              # :679
            x_c = dest_x[dest_ptr]                                # :680
            y_c = dest_y[dest_ptr]                                # :681
            x_b = px[src_ptr + 1]                                 # :682
            y_b = py[src_ptr + 1]                                 # :683
            intersections = _line_circle_intersection(
                x_a, y_a, x_b, y_b, x_c, y_c, try_interval, True
            )
            if len(intersections) >= 2:                           # :685
                x_a, y_a = intersections[0], intersections[1]
                dest_ptr += 1
                if dest_ptr >= len(dest_x):
                    dest_x.extend([0.0] * len(dest_x))
                    dest_y.extend([0.0] * len(dest_y))
                dest_x[dest_ptr] = x_a
                dest_y[dest_ptr] = y_a
            else:                                                 # :691
                src_ptr += 1
                x_a = px[src_ptr]
                y_a = py[src_ptr]
        dest_ptr += 1
        if dest_ptr >= len(dest_x):
            dest_x.extend([0.0] * 4)
            dest_y.extend([0.0] * 4)
        dest_x[dest_ptr] = px[npoints - 1]                        # :698
        dest_y[dest_ptr] = py[npoints - 1]                        # :699
        dest_ptr += 1                                             # :700
        if not allow_to_adjust:                                   # :701
            if is_line:
                dest_ptr -= 1
            break
        n_segments = dest_ptr - 1                                 # :707
        last_seg = math.hypot(
            dest_x[dest_ptr - 2] - dest_x[dest_ptr - 1],
            dest_y[dest_ptr - 2] - dest_y[dest_ptr - 1],
        )
        diff = last_seg - try_interval                            # :712
        if abs(diff) < min_diff:                                  # :713
            min_diff = abs(diff)
            best_interval = try_interval
        feedback_factor = 0.66                                    # :717
        try_interval = try_interval + feedback_factor * diff / n_segments  # :718
        if (try_interval < 0.8 * interval or abs(diff) < 0.05 or trial == n_trials - 1) and trial < n_trials:
            trial = n_trials                                      # :721
            try_interval = best_interval
        else:
            trial += 1                                            # :724
    if not is_line:                                               # :726
        dest_ptr -= 1
    return ([_f32(dest_x[j]) for j in range(dest_ptr)],
            [_f32(dest_y[j]) for j in range(dest_ptr)])


def make_rotated_rect_roi(
    x1: float, y1: float, x2: float, y2: float, rect_width: float
) -> Roi:
    """`new RotatedRectRoi(x1, y1, x2, y2, rectWidth)`, `RotatedRectRoi.java:16-22, 81-98, 139-151`."""
    from pyfiji.ij1 import roi_decoder

    length = math.hypot(x2 - x1, y2 - y1)                         # :82
    if length == 0.0:
        wsa = 0.0
        wca = 0.0
    else:
        wsa = 0.5 * rect_width * (y2 - y1) / length               # :83
        wca = -0.5 * rect_width * (x2 - x1) / length              # :84
    xs = (_f32(x1 + wsa), _f32(x2 + wsa), _f32(x2 - wsa), _f32(x1 - wsa))  # :86-93
    ys = (_f32(y1 + wca), _f32(y2 + wca), _f32(y2 - wca), _f32(y1 - wca))
    ix = math.floor(min(xs))                                      # FloatPolygon.calculateBounds:102
    iy = math.floor(min(ys))                                      # :103
    iw = int(max(xs) - ix + 0.5)                                  # :104
    ih = int(max(ys) - iy + 0.5)                                  # :104
    return Roi(
        ix, iy, iw, ih,
        type=POLYGON,
        xs=xs,
        ys=ys,
        sub_pixel=True,
        bounds=None,                                              # :21, :146
        subtype=roi_decoder.SUBTYPE_ROTATED_RECT,
        rect_width=float(rect_width),
    )


def get_rotated_rect_params(roi: Roi) -> tuple[float, float, float, float, float]:
    """`RotatedRectRoi.getParams()`, `RotatedRectRoi.java:211-219`."""
    xs, ys = roi.xs, roi.ys
    hx3 = xs[3] + (xs[0] - xs[3]) / 2.0                           # :62-65, :213
    hy3 = ys[3] + (ys[0] - ys[3]) / 2.0                           # :67-70, :214
    hx1 = xs[1] + (xs[2] - xs[1]) / 2.0                           # :215
    hy1 = ys[1] + (ys[2] - ys[1]) / 2.0                           # :216
    w = roi.rect_width if roi.rect_width is not None else math.hypot(xs[0] - xs[3], ys[0] - ys[3])
    return hx3, hy3, hx1, hy1, float(w)


def polygon_roi_from_points(
    xs, ys, roi_type: int, sub_pixel: bool | None = None
) -> Roi:
    """`new PolygonRoi(int[]|float[], ..., type)`, `PolygonRoi.java:34-69, 552-584`."""
    if sub_pixel is None:
        sub_pixel = any(isinstance(v, float) for v in xs) or any(isinstance(v, float) for v in ys)
    line_conv = roi_type in (POLYLINE, FREELINE, ANGLE, POINT)
    if sub_pixel:
        fxs = tuple(_f32(v) for v in xs)
        fys = tuple(_f32(v) for v in ys)
        bx = min(fxs)
        by = min(fys)
        bw = max(fxs) - bx
        bh = max(fys) - by
        ix, iy, iw, ih = int_bounds(bx, by, bw, bh, line_conv)
        return Roi(
            ix, iy, iw, ih,
            type=roi_type,
            xs=fxs,
            ys=fys,
            sub_pixel=True,
            bounds=(float(bx), float(by), float(bw), float(bh)),
        )
    ixs = tuple(int(v) for v in xs)
    iys = tuple(int(v) for v in ys)
    ix, iy = min(ixs), min(iys)
    iw, ih = max(ixs) - ix, max(iys) - iy
    if line_conv:                                                 # PolygonRoi.java:580-582
        iw += 1
        ih += 1
    return Roi(ix, iy, iw, ih, type=roi_type, xs=ixs, ys=iys, sub_pixel=False, bounds=None)


def convert_line_to_area(line_roi: Roi) -> Roi | None:
    """`Roi.convertLineToArea(Roi)`, `Roi.java:2751-2852`."""
    if line_roi is None or not line_roi.is_line():                # :2752-2753
        raise ValueError("Line selection required")
    line_width = line_roi.stroke_width                            # :2754
    if line_width < 1.0:                                          # :2755-2756
        line_width = 1.0
    roi2 = None                                                   # :2757
    if line_roi.type == LINE:                                     # :2758
        x1, y1, x2, y2 = line_ends(line_roi)                      # :2759
        roi2 = make_rotated_rect_roi(x1, y1, x2, y2, line_width)  # :2760
        line_roi.set_stroke_width(line_width)                     # :2761
    else:                                                         # :2762-2843
        from pyfiji.ij1 import image_plus, threshold_to_selection
        from pyfiji.ij1.image_processor import Plane
        from pyfiji.ij1.polygon_filler import PolygonFiller

        bx, by, bw, bh = line_roi.bounds_rect()                   # :2763
        iw = max(int(math.floor(bx + bw + line_width + 0.5)), 1)  # :2764-2766
        ih = max(int(math.floor(by + bh + line_width + 0.5)), 1)
        arr = np.zeros((ih, iw), dtype=np.uint8)
        pf = PolygonFiller()                                      # :2767
        radius = line_width / 2.0                                 # :2769
        px, py = line_roi.float_polygon()                         # :2770
        n = len(px)                                               # :2771
        if n >= 2:
            dx1 = px[1] - px[0]
            dy1 = py[1] - py[0]
            l = math.hypot(dx1, dy1)
            dx1 = dx1 / l if l != 0.0 else 0.0
            dy1 = dy1 / l if l != 0.0 else 0.0
            dx0, dy0 = dx1, dy1
            xfrom = px[0] - 0.5 * dx1                             # :2783
            yfrom = py[0] - 0.5 * dy1                             # :2784
            for i in range(1, n):                                 # :2786
                xto, yto = px[i], py[i]                           # :2787-2788
                if i == n - 1:                                    # :2789
                    xto += 0.5 * dx1
                    yto += 0.5 * dy1
                xv = [_f32(xfrom + radius * dy1), _f32(xfrom - radius * dy1),
                      _f32(xto - radius * dy1), _f32(xto + radius * dy1)]
                yv = [_f32(yfrom - radius * dx1), _f32(yfrom + radius * dx1),
                      _f32(yto + radius * dx1), _f32(yto - radius * dx1)]
                pf.set_polygon_float(xv, yv, 4, 0.5, 0.5)         # :2801
                np.maximum(arr, pf.get_mask(iw, ih), out=arr)     # :2802
                if i > 1:                                         # :2804
                    right_turn = (dx1 * dy0 > dx0 * dy1)          # :2805
                    xt0, yt0 = xfrom, yfrom                       # :2806-2807
                    if right_turn:                                # :2808
                        xt1 = xfrom - radius * dy0
                        yt1 = yfrom + radius * dx0
                        xt2 = xfrom - radius * dy1
                        yt2 = yfrom + radius * dx1
                        xt0 += 0.5 * (radius * dy0 + radius * dy1)
                        yt0 -= 0.5 * (radius * dx0 + radius * dx1)
                    else:                                         # :2815
                        xt1 = xfrom + radius * dy0
                        yt1 = yfrom - radius * dx0
                        xt2 = xfrom + radius * dy1
                        yt2 = yfrom - radius * dx1
                        xt0 -= 0.5 * (radius * dy0 + radius * dy1)
                        yt0 += 0.5 * (radius * dx0 + radius * dx1)
                    pf.set_polygon_float([_f32(xt0), _f32(xt1), _f32(xt2)],
                                         [_f32(yt0), _f32(yt1), _f32(yt2)], 3, 0.5, 0.5)
                    np.maximum(arr, pf.get_mask(iw, ih), out=arr)  # :2824
                dx0, dy0 = dx1, dy1
                xfrom, yfrom = xto, yto
                if i < n - 1:                                     # :2831
                    dx1 = px[i + 1] - px[i]
                    dy1 = py[i + 1] - py[i]
                    l = math.hypot(dx1, dy1)
                    dx1 = dx1 / l if l != 0.0 else 0.0
                    dy1 = dy1 / l if l != 0.0 else 0.0
        roi2 = threshold_to_selection.convert(Plane(arr, image_plus.GRAY8), 255.0, 255.0)  # :2840-2842
    if roi2 is None:                                              # :2844-2845
        return None
    roi2.stroke_color = line_roi.stroke_color                     # :2846, transferProperties
    roi2.set_stroke_width(0.0)                                    # :2847
    return roi2                                                   # :2851


def crop_points(point_roi: Roi, area_roi: Roi) -> Roi | None:
    """`PointRoi.crop(Roi)`, `PointRoi.java:990-999` — retain points inside `area_roi`."""
    if point_roi is None or point_roi.type != POINT or area_roi is None:
        return None
    if not point_roi.xs or not point_roi.ys:
        return None
    px, py = point_roi.polygon()                                  # :992
    mask = get_mask(area_roi) if area_roi.is_area() else None
    kept_x = []
    kept_y = []
    for i, (ix, iy) in enumerate(zip(px, py, strict=False)):                    # :993
        if not area_roi.contains(ix, iy):                         # :994
            continue
        if mask is not None:
            mx, my = ix - area_roi.x, iy - area_roi.y
            if not (0 <= my < mask.shape[0] and 0 <= mx < mask.shape[1] and mask[my, mx]):
                continue
        kept_x.append(point_roi.xs[i])
        kept_y.append(point_roi.ys[i])
    if not kept_x:
        return None
    cropped = polygon_roi_from_points(
        kept_x, kept_y, POINT, sub_pixel=point_roi.sub_pixel
    )
    cropped.copy_attributes(point_roi)
    cropped.position = point_roi.position
    cropped.channel = point_roi.channel
    cropped.slice = point_roi.slice
    cropped.frame = point_roi.frame
    cropped.hyperstack_position = point_roi.hyperstack_position
    cropped.properties = point_roi.properties
    return cropped


# ---------------------------------------------------------------------------
# Handle hit-testing, move & resize geometry
# (`Roi.java:255-291, 943-991, 1560-1585`, `OvalRoi.java:70-102, 377-401`,
# `Line.java:161-235, 350-364, 585-599`, `PolygonRoi.java:609-644, 692-745, 1219-1234`)
# ---------------------------------------------------------------------------

#: `Roi.HANDLE_SIZE` (`Roi.java:53`) — legacy 5 px constant read by `Line.isHandle` (`Line.java:586`).
HANDLE_SIZE = 5

#: `Roi.getDefaultHandleSize()` (`Roi.java:1423`) — pinned to 7 px at `gui.scale == 1.0`.
DEFAULT_HANDLE_SIZE = 7


def handle_positions(r: Roi, src_x: int, src_y: int, mag: float) -> list[tuple[int, int]]:
    """Screen-coordinate centres `(hx, hy)` of `r`'s resize handles in IJ1 handle order.

    * `RECTANGLE` (`Roi.java:1566-1583`): 8 handles `0=NW, 1=N, 2=NE, 3=E, 4=SE, 5=S, 6=SW, 7=W`.
    * `OVAL` (`OvalRoi.java:382-399`): same 8-handle order with corner handles inset by
      `0.14645` onto the ellipse perimeter, matching `OvalRoi.draw` and `ui/canvas.py`.
    * `LINE` (`Line.java:589-597`): 3 handles `(start, end, midpoint)` via `line_ends(r)`.
    * `POLYGON`, `POLYLINE`, `ANGLE` (`PolygonRoi.java:1219-1234`): vertex screen coordinates.
    * Other types (`POINT`, `FREEROI`, `TRACED_ROI`, `FREELINE`, `COMPOSITE`) or floating
      paste (`r.clipboard is not None`): `[]`.
    """
    from pyfiji.ij1 import image_canvas

    if r.clipboard is not None:                                   # Roi.java:1561
        return []
    if r.type == RECTANGLE:                                       # Roi.java:1566-1583
        rx, ry, rw, rh = r.float_bounds()                         # Roi.java:1566-1569
        sx1 = image_canvas.screen_x(src_x, rx, mag)               # Roi.java:1570
        sy1 = image_canvas.screen_x(src_y, ry, mag)               # Roi.java:1571
        sx3 = image_canvas.screen_x(src_x, rx + rw, mag)          # Roi.java:1572
        sy3 = image_canvas.screen_x(src_y, ry + rh, mag)          # Roi.java:1573
        sx2 = sx1 + int((sx3 - sx1) / 2)                          # Roi.java:1574
        sy2 = sy1 + int((sy3 - sy1) / 2)                          # Roi.java:1575
        return [
            (sx1, sy1),                                           # 0: NW (:1576)
            (sx2, sy1),                                           # 1: N  (:1577)
            (sx3, sy1),                                           # 2: NE (:1578)
            (sx3, sy2),                                           # 3: E  (:1579)
            (sx3, sy3),                                           # 4: SE (:1580)
            (sx2, sy3),                                           # 5: S  (:1581)
            (sx1, sy3),                                           # 6: SW (:1582)
            (sx1, sy2),                                           # 7: W  (:1583)
        ]
    if r.type == OVAL:                                            # OvalRoi.java:382-399
        rx, ry, rw, rh = r.float_bounds()
        sx1 = image_canvas.screen_x(src_x, rx, mag)               # OvalRoi.java:382
        sy1 = image_canvas.screen_x(src_y, ry, mag)               # OvalRoi.java:383
        sx3 = image_canvas.screen_x(src_x, rx + rw, mag)          # OvalRoi.java:384
        sy3 = image_canvas.screen_x(src_y, ry + rh, mag)          # OvalRoi.java:385
        sx2 = sx1 + int((sx3 - sx1) / 2)                          # OvalRoi.java:386
        sy2 = sy1 + int((sy3 - sy1) / 2)                          # OvalRoi.java:387
        sw2 = int(0.14645 * (sx3 - sx1))                          # OvalRoi.java:389
        sh2 = int(0.14645 * (sy3 - sy1))                          # OvalRoi.java:390
        return [
            (sx1 + sw2, sy1 + sh2),                               # 0: NW (:392)
            (sx2, sy1),                                           # 1: N  (:393)
            (sx3 - sw2, sy1 + sh2),                               # 2: NE (:394)
            (sx3, sy2),                                           # 3: E  (:395)
            (sx3 - sw2, sy3 - sh2),                               # 4: SE (:396)
            (sx2, sy3),                                           # 5: S  (:397)
            (sx1 + sw2, sy3 - sh2),                               # 6: SW (:398)
            (sx1, sy2),                                           # 7: W  (:399)
        ]
    if r.type == LINE:                                            # Line.java:589-597
        x1, y1, x2, y2 = line_ends(r)
        sx1 = image_canvas.screen_x(src_x, x1, mag)               # Line.java:589
        sy1 = image_canvas.screen_x(src_y, y1, mag)               # Line.java:590
        sx2 = image_canvas.screen_x(src_x, x2, mag)               # Line.java:591
        sy2 = image_canvas.screen_x(src_y, y2, mag)               # Line.java:592
        sx3 = sx1 + int((sx2 - sx1) / 2)                          # Line.java:593
        sy3 = sy1 + int((sy2 - sy1) / 2)                          # Line.java:594
        return [(sx1, sy1), (sx2, sy2), (sx3, sy3)]
    if r.type in (POLYGON, POLYLINE, ANGLE):                      # PolygonRoi.java:1220-1232
        if not r.xs or not r.ys:
            return []
        return [
            (image_canvas.screen_x(src_x, px, mag),
             image_canvas.screen_x(src_y, py, mag))
            for px, py in zip(r.xs, r.ys, strict=False)
        ]
    return []


def is_handle(
    r: Roi, sx: float, sy: float, src_x: int, src_y: int, mag: float
) -> int:
    """`Roi.isHandle` (`Roi.java:1560-1585`), `OvalRoi.isHandle` (`OvalRoi.java:377-401`),
    `Line.isHandle` (`Line.java:585-599`), and `PolygonRoi.isHandle`
    (`PolygonRoi.java:1219-1234`).

    Returns the hit handle index (`0..len-1`), or `-1` when `(sx, sy)` misses every handle.
    """
    positions = handle_positions(r, src_x, src_y, mag)
    if not positions:
        return -1
    if r.type == LINE:                                            # Line.java:586-598
        size = HANDLE_SIZE + 5                                    # :586
        if r.stroke_width > 1.0:                                  # :587
            size += int(math.log(r.stroke_width))
        half_size = size // 2                                     # :588
        for idx, (hx, hy) in enumerate(positions):
            if idx == 2:                                          # :593-597, midpoint +1 margin
                x0 = hx - half_size - 1
                y0 = hy - half_size - 1
                span = size + 2
            else:                                                 # :589-592, 595-596
                x0 = hx - half_size
                y0 = hy - half_size
                span = size
            if x0 <= sx <= x0 + span and y0 <= sy <= y0 + span:
                return idx
        return -1
    if r.type in (POLYGON, POLYLINE, ANGLE):                      # PolygonRoi.java:1222-1233
        size = DEFAULT_HANDLE_SIZE + 5                            # :1222
    else:                                                         # Roi.java:1563-1565, OvalRoi.java:380-381
        size = DEFAULT_HANDLE_SIZE + 3
    half_size = size // 2
    for idx, (hx, hy) in enumerate(positions):
        x0 = hx - half_size
        y0 = hy - half_size
        if x0 <= sx <= x0 + size and y0 <= sy <= y0 + size:
            return idx
    return -1


def move_roi(r: Roi, dx: int | float, dy: int | float) -> Roi:
    """Pure translation of `r` by `(dx, dy)` in image pixels
    (`Roi.setLocation`, `Roi.java:255-291`; `Line.setLocation`, `Line.java:659-666`;
    `PolygonRoi.setLocation`, `PolygonRoi.java:1689-1693`).

    Returns a new `Roi` preserving all non-geometric attributes; never mutates `r`.
    For `COMPOSITE` (`ShapeRoi`), `r.shape` is stored relative to `(r.x, r.y)`
    (`ShapeRoi.java:93-95`), so shifting `(x, y)` moves the composite without modifying `shape`.
    """
    idx = int(round(dx))
    idy = int(round(dy))
    new_x = r.x + idx                                             # Roi.java:256
    new_y = r.y + idy                                             # Roi.java:257
    if r.type == LINE:                                            # Line.java:664-666
        x1, y1, x2, y2 = line_ends(r)
        new_bounds: tuple[float, float, float, float] | None = (
            float(x1 + dx), float(y1 + dy), float(x2 + dx), float(y2 + dy)
        )
    elif r.bounds is not None:                                    # Roi.java:266-267, 283-284
        bx, by, bw, bh = r.bounds
        new_bounds = (float(bx + dx), float(by + dy), float(bw), float(bh))
    else:
        new_bounds = None
    if r.xs and r.ys:
        new_xs = tuple(v + idx if isinstance(v, int) else float(v + dx) for v in r.xs)
        new_ys = tuple(v + idy if isinstance(v, int) else float(v + dy) for v in r.ys)
    else:
        new_xs, new_ys = r.xs, r.ys
    if r.x_spline is not None and r.y_spline is not None:
        new_x_spline: tuple[float, ...] | None = tuple(float(v + dx) for v in r.x_spline)
        new_y_spline: tuple[float, ...] | None = tuple(float(v + dy) for v in r.y_spline)
    else:
        new_x_spline, new_y_spline = r.x_spline, r.y_spline
    new_xc = r.x_center if math.isnan(r.x_center) else r.x_center + float(dx)
    new_yc = r.y_center if math.isnan(r.x_center) else r.y_center + float(dy)
    return replace(
        r,
        x=new_x,
        y=new_y,
        bounds=new_bounds,
        xs=new_xs,
        ys=new_ys,
        x_spline=new_x_spline,
        y_spline=new_y_spline,
        x_center=new_xc,
        y_center=new_yc,
    )


def resize_roi_by_handle(r: Roi, handle: int, ox: float, oy: float) -> Roi:
    """Pure resize of `r` by dragging `handle` to image coordinates `(ox, oy)`.

    * `RECTANGLE` / `OVAL` (`Roi.java:943-991`, `OvalRoi.java:70-102`): updates the dragged
      edge or corner for handles `0..7` (applying `OvalRoi`'s `0.14645` corner inset on
      `OVAL` corners `0, 2, 4, 6`), normalizes flipped coordinates via `min`/`abs` so
      dragging past the opposite edge flips cleanly, and clamps `width >= 1`, `height >= 1`.
    * `LINE` (`Line.java:161-235, 350-364`): handle `0` moves `(x1, y1)`, handle `1` moves
      `(x2, y2)`, handle `2` translates the whole line so its midpoint lands at `(ox, oy)`.
    * `POLYGON`, `POLYLINE`, `ANGLE`, `FREEROI`, `TRACED_ROI`
      (`PolygonRoi.java:609-641, 692-745`): moves vertex `handle`, recomputes bounding box
      (adding `+1` for `POLYLINE`/`ANGLE` per `PolygonRoi.java:721-723`), and clears any
      stale spline fit.
    """
    if r.type in (RECTANGLE, OVAL):                               # Roi.java:950-990, OvalRoi.java:76-102
        if not (0 <= handle <= 7):
            return replace(r)
        iox = int(round(ox))
        ioy = int(round(oy))
        left, top = r.x, r.y                                      # Roi.java:950
        right, bottom = r.x + r.width, r.y + r.height
        if r.type == OVAL:                                        # OvalRoi.java:77-78
            w2 = int(0.14645 * r.width)
            h2 = int(0.14645 * r.height)
        else:
            w2 = 0
            h2 = 0
        if handle == 0:                                           # NW (Roi:958-960, OvalRoi:85)
            left, top = iox - w2, ioy - h2
        elif handle == 1:                                         # N  (Roi:961-963, OvalRoi:86)
            top = ioy
        elif handle == 2:                                         # NE (Roi:964-966, OvalRoi:87)
            right, top = iox + w2, ioy - h2
        elif handle == 3:                                         # E  (Roi:967-969, OvalRoi:88)
            right = iox
        elif handle == 4:                                         # SE (Roi:970-972, OvalRoi:89)
            right, bottom = iox + w2, ioy + h2
        elif handle == 5:                                         # S  (Roi:973-975, OvalRoi:90)
            bottom = ioy
        elif handle == 6:                                         # SW (Roi:976-978, OvalRoi:91)
            left, bottom = iox - w2, ioy + h2
        elif handle == 7:                                         # W  (Roi:979-981, OvalRoi:92)
            left = iox
        nx = min(left, right)
        ny = min(top, bottom)
        nw = max(1, abs(right - left))                            # Roi.java:983-986
        nh = max(1, abs(bottom - top))                            # Roi.java:987-990
        return replace(
            r,
            x=nx,
            y=ny,
            width=nw,
            height=nh,
            bounds=None,
            sub_pixel=False,
        )

    if r.type == LINE:                                            # Line.java:174-235, 350-364
        x1, y1, x2, y2 = line_ends(r)
        if handle == 0:                                           # Line.java:178-182
            x1, y1 = float(ox), float(oy)
        elif handle == 1:                                         # Line.java:204-208
            x2, y2 = float(ox), float(oy)
        elif handle == 2:                                         # Line.java:230-234
            dx = float(ox) - (x1 + (x2 - x1) / 2.0)
            dy = float(oy) - (y1 + (y2 - y1) / 2.0)
            x1 += dx
            y1 += dy
            x2 += dx
            y2 += dy
        else:
            return replace(r)
        bx, by = min(x1, x2), min(y1, y2)                         # Line.java:355-356
        bw, bh = abs(x2 - x1), abs(y2 - y1)                       # Line.java:357-358
        ix, iy, iw, ih = int_bounds(bx, by, bw, bh, True)         # Line.java:359
        return replace(
            r,
            x=ix,
            y=iy,
            width=iw,
            height=ih,
            bounds=(float(x1), float(y1), float(x2), float(y2)),
        )

    if r.type in (POLYGON, POLYLINE, ANGLE, FREEROI, TRACED_ROI):  # PolygonRoi.java:623-641
        if not r.xs or not r.ys or not (0 <= handle < len(r.xs)):
            return replace(r)
        xs = list(r.xs)
        ys = list(r.ys)
        if r.sub_pixel:                                           # PolygonRoi.java:625-627, 727-745
            xs[handle] = float(ox)
            ys[handle] = float(oy)
            fxs = tuple(float(v) for v in xs)
            fys = tuple(float(v) for v in ys)
            bx, by = min(fxs), min(fys)
            bw, bh = max(fxs) - bx, max(fys) - by
            ix, iy, iw, ih = int_bounds(bx, by, bw, bh, r.is_line_or_point())
            return replace(
                r,
                x=ix,
                y=iy,
                width=iw,
                height=ih,
                xs=fxs,
                ys=fys,
                bounds=(float(bx), float(by), float(bw), float(bh)),
                x_spline=None,
                y_spline=None,
            )
        xs[handle] = int(round(ox))                               # PolygonRoi.java:629-630
        ys[handle] = int(round(oy))
        ixs = tuple(int(v) for v in xs)
        iys = tuple(int(v) for v in ys)
        ix, iy = min(ixs), min(iys)                               # PolygonRoi.java:700-720
        iw, ih = max(ixs) - ix, max(iys) - iy
        if r.is_line_or_point():                                  # PolygonRoi.java:721-723
            iw += 1
            ih += 1
        return replace(
            r,
            x=ix,
            y=iy,
            width=iw,
            height=ih,
            xs=ixs,
            ys=iys,
            bounds=None,
            x_spline=None,
            y_spline=None,
        )

    return replace(r)


def _round_rect_path(rx: float, ry: float, rw: float, rh: float, arc_diam: float):
    """Build a `shape_roi.Path` matching `java.awt.geom.RoundRectangle2D.Double`."""
    from pyfiji.ij1 import shape_roi

    aw = min(rw, abs(arc_diam))
    ah = min(rh, abs(arc_diam))
    acv = (1.0 - 0.5522847498307933) / 2.0
    p = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
    if rw <= 0.0 or rh <= 0.0:
        return p
    p.move_to(rx, ry + 0.5 * ah)
    p.line_to(rx, ry + rh - 0.5 * ah)
    p.curve_to(rx, ry + rh - acv * ah, rx + acv * aw, ry + rh, rx + 0.5 * aw, ry + rh)
    p.line_to(rx + rw - 0.5 * aw, ry + rh)
    p.curve_to(rx + rw - acv * aw, ry + rh, rx + rw, ry + rh - acv * ah, rx + rw, ry + rh - 0.5 * ah)
    p.line_to(rx + rw, ry + 0.5 * ah)
    p.curve_to(rx + rw, ry + acv * ah, rx + rw - acv * aw, ry, rx + rw - 0.5 * aw, ry)
    p.line_to(rx + 0.5 * aw, ry)
    p.curve_to(rx + acv * aw, ry, rx, ry + acv * ah, rx, ry + 0.5 * ah)
    p.close_path()
    return p


def line_roi(x1: float, y1: float, x2: float, y2: float) -> Roi:
    """`new Line(double, double, double, double)`, `Line.java:33-42, :350-364`."""
    bx = min(float(x1), float(x2))
    by = min(float(y1), float(y2))
    bw = abs(float(x2) - float(x1))
    bh = abs(float(y2) - float(y1))
    ix, iy, iw, ih = int_bounds(bx, by, bw, bh, True)
    return Roi(
        ix, iy, iw, ih,
        type=LINE,
        bounds=(float(x1), float(y1), float(x2), float(y2)),
        sub_pixel=True,
    )


def make_arrow_roi(
    x1: float, y1: float, x2: float, y2: float,
    *,
    style: int = 0,
    head_size: float = 10.0,
    stroke_width: float = 2.0,
    double_headed: bool = False,
    outline: bool = False,
) -> Roi:
    """`new Arrow(double, double, double, double)`, `Arrow.java:36-39, :287-292`."""
    from pyfiji.ij1 import arrow as arrow_mod, roi_decoder

    ax, ay, aw, ah = arrow_mod.bounds(
        float(x1), float(y1), float(x2), float(y2),
        int(style), float(head_size),
        float(stroke_width) if stroke_width > 0 else 1.0,
        bool(double_headed),
    )
    return Roi(
        ax, ay, aw, ah,
        type=LINE,
        bounds=(float(x1), float(y1), float(x2), float(y2)),
        sub_pixel=True,
        subtype=roi_decoder.SUBTYPE_ARROW,
        stroke_width=float(stroke_width),
        scale_stroke_width=float(stroke_width) > 0,
        arrow_style=int(style),
        head_size=float(head_size),
        double_headed=bool(double_headed),
        outline=bool(outline),
    )


def make_ellipse_roi(
    x1: float, y1: float, x2: float, y2: float, aspect_ratio: float = 0.6
) -> Roi:
    """`new EllipseRoi(x1, y1, x2, y2, aspectRatio)`, `EllipseRoi.java:18-26, 55-81, 121-132`."""
    from pyfiji.ij1 import roi_decoder

    ratio = min(max(float(aspect_ratio), 0.0), 1.0)               # :20-21
    vertices = 72                                                 # :12
    cx = (float(x1) + float(x2)) / 2.0                            # :56
    cy = (float(y1) + float(y2)) / 2.0                            # :57
    dx0 = float(x2) - float(x1)                                   # :58
    dy0 = float(y2) - float(y1)                                   # :59
    major = math.hypot(dx0, dy0)                                  # :60
    minor = major * ratio                                         # :61
    phi_b = math.atan2(dy0, dx0)                                  # :62
    alpha = phi_b * 180.0 / math.pi                               # :63
    fxs: list[float] = []
    fys: list[float] = []
    for i in range(vertices):                                     # :65-78
        degrees = i * 360.0 / vertices
        beta1 = degrees / 180.0 * math.pi
        dx = math.cos(beta1) * major / 2.0
        dy = math.sin(beta1) * minor / 2.0
        beta2 = math.atan2(dy, dx)
        rad = math.hypot(dx, dy)
        beta3 = beta2 + alpha / 180.0 * math.pi
        fxs.append(_f32(cx + math.cos(beta3) * rad))
        fys.append(_f32(cy + math.sin(beta3) * rad))
    ix = math.floor(min(fxs))                                     # FloatPolygon.calculateBounds:102
    iy = math.floor(min(fys))                                     # :103
    iw = int(max(fxs) - ix + 0.5)                                 # :104
    ih = int(max(fys) - iy + 0.5)
    return Roi(
        ix, iy, iw, ih,
        type=FREEROI,
        xs=tuple(fxs),
        ys=tuple(fys),
        sub_pixel=True,
        bounds=None,                                              # :25
        subtype=roi_decoder.SUBTYPE_ELLIPSE,
        aspect_ratio=ratio,
    )


def get_ellipse_params(roi: Roi) -> tuple[float, float, float, float, float]:
    """`EllipseRoi.getParams()`, `EllipseRoi.java:228-236`."""
    xs, ys = roi.xs, roi.ys
    vertices = 72                                                 # :12
    h0, h2 = 0, vertices // 2                                     # :16
    return (float(xs[h2]), float(ys[h2]), float(xs[h0]), float(ys[h0]), float(roi.aspect_ratio))


def make_point_roi(
    xs, ys=None,
    *,
    point_type: int = 0,
    point_size: int = 1,
    show_labels: bool = False,
) -> Roi:
    """`new PointRoi(...)`, `PointRoi.java:60-115, :549-586`."""
    if ys is None:
        xs, ys = [float(xs[0])], [float(xs[1])]
    fxs = tuple(_f32(v) for v in xs)
    fys = tuple(_f32(v) for v in ys)
    if fxs:
        bx, by = min(fxs), min(fys)
        bw, bh = max(fxs) - bx, max(fys) - by
        ix, iy, iw, ih = int_bounds(bx, by, bw, bh, True)
        bnds = (float(bx), float(by), float(bw), float(bh))
    else:
        ix = iy = iw = ih = 0
        bnds = None
    return Roi(
        ix, iy, iw, ih,
        type=POINT,
        xs=fxs,
        ys=fys,
        sub_pixel=True,
        bounds=bnds,
        point_type=int(point_type),
        point_size=int(point_size),
        show_labels=bool(show_labels),
    )


def from_polygon_points(
    xs, ys, roi_type: int, sub_pixel: bool | None = None
) -> Roi | None:
    """`new PolygonRoi(..., type)` + `finishPolygon` degenerate guard (`PolygonRoi.java:585-588`)."""
    n = len(xs)
    if n < 2 or (roi_type not in (FREELINE, POLYLINE, ANGLE, POINT) and n < 3):
        return None
    out = polygon_roi_from_points(xs, ys, roi_type, sub_pixel=sub_pixel)
    if roi_type not in (FREELINE, POLYLINE, ANGLE, POINT) and (out.width == 0 or out.height == 0):
        return None
    return out
