"""PyFiji's side of `docs/wayfinder/pfr-reference.tsv` — the runner, cell for cell.

    python tools/pfr_survey.py --compare

Drives `ij1/plugin_filter_runner.PlugInFilterRunner` over the same six groups
`tools/pfr_reference.js` drove ij1's, builds the same rows, and diffs them. Findings in
`docs/wayfinder/plugin-filter-runner.md` (#106).

THE SYNTHETIC FILTER IS THE POINT
=================================

The reference's instrument is a `PlugInFilter` written in JavaScript whose `setup` returns
a swept flag word; `Recorder` below is the same filter in Python. So a flag no transcribed
filter sets — `CONVERT_TO_FLOAT`, `STACK_REQUIRED`, `FINAL_PROCESSING`, `NO_UNDO_RESET` —
is still driven on both sides and its answer compared, rather than being a branch that
exists because the source has one. `CONTEXT.md`'s fifteenth caution is about the other
shape: coverage that cannot fail.

TWO THINGS THIS FILE HAD TO GET RIGHT TO COMPARE AT ALL
======================================================

**`csv.DictReader` eats a leading double quote.** Three of the reference's `error` cells
begin with one — `"Cmd" requires an image of type:` — and the default `quotechar` strips
it, so the survey was comparing `Cmd requires…` against ij1's own `"Cmd" requires…` and
would have reported a disagreement in PyFiji's transcription of a string PyFiji had right.
`QUOTE_NONE` everywhere below, and `test_plugin_filter_runner` asserts the quotes survive
the read, because the failure mode is a *silent* correction of the reference.

**The digest has to mean the same thing on both sides.** The reference writes one float32
per pixel from `ip.getPixelValue(x, y)`, and a packed 24-bit int for RGB — masked, because
a `ColorProcessor`'s alpha byte is 0 or 0xff depending on how it was built and is not a
fact about the pixels. `planes_md5` reproduces exactly that, big-endian, and nothing else:
a survey that digested numpy's own bytes would have compared two layouts.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pyfiji.ij1 import (image_plus, image_processor, macro, maximum_finder,  # noqa: E402
                        plugin_filter, prefs, undo)
from pyfiji.ij1.generic_dialog import GenericDialog  # noqa: E402
from pyfiji.ij1.ij import IJ  # noqa: E402
from pyfiji.ij1.image_converter import NotTranscribed  # noqa: E402
from pyfiji.ij1.plugin_filter_runner import PlugInFilterRunner  # noqa: E402
from pyfiji.ij1.roi import OVAL, RECTANGLE, Roi  # noqa: E402
from pyfiji.ij1.window_manager import WindowManager  # noqa: E402

#: A `show()` that registers the image the way a window would, and nothing else.
#:
#: **Not `macro.set_batch_mode(True)`, which is what the reference used.** ij1's batch mode
#: puts a shown image in `Interpreter.imageTable`, which `WindowManager.getImage(title)`
#: searches — so `MaximumFinder`'s title-collision test at `:240` still sees it and the
#: reference's `maxima twice` row really does collide. PyFiji's batch arm returns before any
#: registration (`addBatchModeImage` is a named absence in `ij1/macro.py`), so under batch
#: mode the collision could not happen and that row would disagree for a reason that is
#: about the *measuring* mode rather than about the runner. Registering as a window is the
#: path a click takes anyway.
class _Window:
    """Stands in for whatever `ui/main_window` returns, which `ImagePlus.win` only ever
    tests for truthiness on this path."""


def install_show():
    def show(imp):
        WindowManager.set_current_image(imp)
        return _Window()

    image_plus.show_listener = show


REFERENCE = ROOT / "docs" / "wayfinder" / "pfr-reference.tsv"
TRACE = ROOT / "docs" / "wayfinder" / "pfr-trace.tsv"

W, H = 12, 9

SPECIMEN_BITS = {"g8": 8, "lut8": 8, "g16": 16, "f32": 32, "rgb": 24, "st8": 8}


def cell(value):
    """The reference's own `cell()`, so the two spellings of "nothing" agree."""
    if value is None:
        return "-"
    if isinstance(value, bool):
        return "true" if value else "false"
    text = str(value)
    if text == "":
        return "<empty>"
    return text.replace("\t", "\\t").replace("\r\n", "\\n").replace("\n", "\\n")


def rows(path):
    """`QUOTE_NONE`, for the reason the module docstring gives."""
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE))


# ---------------------------------------------------------------------- specimens
def fill(kind, slice_number):
    """The reference's `fill`, vectorised. Same arithmetic, same order."""
    ys, xs = np.mgrid[0:H, 0:W]
    v = (xs * 31 + ys * 17 + slice_number * 53) % 241
    if kind == "f32":
        return (v + 0.25).astype(np.float32)
    if kind == "rgb":
        return ((v << 16) | ((v * 3 % 256) << 8) | (v * 7 % 256)).astype(np.uint32)
    if kind == "g16":
        return (v * 137).astype(np.uint16)
    return v.astype(np.uint8)


def colour_palette():
    """The reference's `colourModel` — a ramp that is not the grey one, so `image_type`
    answers `COLOR_256` and `DOES_8C` is reachable."""
    i = np.arange(256, dtype=np.uint8)
    return np.stack([i, (255 - i).astype(np.uint8), ((i.astype(int) * 5) % 256)
                     .astype(np.uint8)], axis=1)


def specimen(kind):
    from pyfiji.ij1 import lut as lut_module

    if kind == "st8":
        arr = np.stack([fill("g8", n) for n in (1, 2, 3)])[None, :, None]
        imp = image_plus.ImagePlus("st8", image_plus.ArrayPlanes(arr))
        imp.set_dimensions(1, 3, 1)
        return imp
    if kind == "lut8":
        # **GRAY8 with a colour palette, which is what ij1 makes of it.** The first version
        # built a `COLOR_256` and disagreed with the reference in *both* directions at once
        # — `DOES_8G` passing where ij1 refused and `DOES_8C` refusing where ij1 passed.
        # `ImagePlus`'s `imageType` starts at GRAY8 and `setProcessor`'s `ByteProcessor` arm
        # never changes it, so `isColorLut()` being true buys nothing; see the reference's
        # header. `DOES_8C` therefore passes in none of the thirty gate cells.
        palette = colour_palette()
        imp = image_plus.ImagePlus.from_array("lut8", fill("g8", 1))
        imp.luts = [lut_module.Lut(palette)]
        imp.color_model = lut_module.Lut(palette)
        return imp
    return image_plus.ImagePlus.from_array(kind, fill(kind, 1))


def planes_md5(imp):
    """The reference's `planesMd5`: one big-endian float32 per pixel in stack order, or a
    masked packed int for RGB."""
    out = bytearray()
    rgb = imp.bit_depth() == 24
    for n in range(1, imp.stack_size() + 1):
        c, z, t = imp.position_from_index(n)
        plane = np.asarray(imp.plane(c, z, t))
        if rgb:
            for value in (plane.astype(np.uint32) & 0xFFFFFF).ravel():
                out += struct.pack(">i", int(value))
        else:
            for value in plane.astype(np.float32).ravel():
                out += struct.pack(">f", float(value))
    return hashlib.md5(bytes(out)).hexdigest()


# ------------------------------------------------------------- the synthetic filter
def write_value(xs, ys):
    """The reference's `writeValue`, over a grid rather than a pixel."""
    return ((xs * 29 + ys * 11 + 200) % 256)


class Recorder:
    """The reference's JavaScript filter, in Python. `setup` returns whatever it was told.

    `run`'s signature is `plugin_filter_runner`'s keyword contract, and the `dialog_answer`
    argument is what makes this an `ExtendedPlugInFilter` — the runner tests for **both**
    `show_dialog` and `set_n_passes`, so `Extended` below adds them together.
    """

    def __init__(self, flags, writes=False):
        self.flags = flags
        self.writes = writes
        self.steps = []

    def setup(self, arg, imp):
        self.steps.append(("setup", f"arg={arg} imp={'null' if imp is None else imp.title}"))
        return self.flags

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        if plane is None:
            self.steps.append(("run", "ip=null"))
            return None
        # A placeholder the runner's own detail replaces in `_merge`. Without it the
        # sequence had no slot for `run` and it was appended at the end, so
        # `final processing`'s `setup>run>setup` came back as `setup>setup>run`.
        self.steps.append(("run", ""))
        if not self.writes:
            return None
        x, y, w, h = roi
        ys, xs = np.mgrid[y:y + h, x:x + w]
        pixels = np.array(plane.pixels, copy=True)
        pixels[y:y + h, x:x + w] = write_value(xs, ys).astype(plane.pixels.dtype)
        return plane.like(pixels)


class Extended(Recorder):
    def __init__(self, flags, dialog_answer, writes=False):
        super().__init__(flags, writes)
        self.dialog_answer = dialog_answer

    def show_dialog(self, imp, command, pfr):
        # `pfr=true`, not `pfr=True` — the reference is Java's spelling of a boolean and
        # `cell()` only lowercases a real `bool`, not one already inside an f-string.
        self.steps.append(("showDialog",
                           f"command={command} pfr={cell(pfr is not None)}"))
        return self.dialog_answer

    def set_n_passes(self, n_passes):
        self.steps.append(("setNPasses", f"n={n_passes}"))


# --------------------------------------------------------------------- one driven row
def drive(group, name, **opts):
    """The reference's `drive`, and the trace it produces is the runner's own.

    One asymmetry, deliberately: the reference's recorder pushes a `run` step from inside
    the filter, while here the *runner* appends it (`PlugInFilterRunner.trace`). Both
    record the same call with the same fields, and having the runner do it is what lets a
    filter that raises still leave a trace — which is how `write masking`'s refusal is
    compared rather than lost.
    """
    imp = opts.get("imp") or specimen(opts["specimen"])
    if opts.get("roi") == "oval":
        imp.roi = Roi(2, 1, 7, 6, type=OVAL)
    elif opts.get("roi") == "rect":
        imp.roi = Roi(2, 1, 7, 6, type=RECTANGLE)
    elif opts.get("roi") == "line":
        from pyfiji.ij1.roi import LINE
        imp.roi = Roi(1, 1, 7, 5, type=LINE)
    before = planes_md5(imp)
    undo.Undo.reset()
    if opts.get("prior_undo"):
        undo.Undo.setup(undo.FILTER, imp)
    IJ.show_status("")
    IJ.get_error_message()                      # clear, as the reference's rows do
    if opts.get("dialog_answer") is not None:
        the_filter = Extended(opts["flags"], opts["dialog_answer"],
                              bool(opts.get("writes")))
    else:
        the_filter = Recorder(opts["flags"], bool(opts.get("writes")))
    WindowManager.set_temp_current_image(None if opts.get("no_image") else imp)
    outcome, runner = "OK", None
    try:
        runner = PlugInFilterRunner(the_filter, opts.get("command") or name,
                                    opts.get("arg", ""))
    except NotTranscribed as exc:
        outcome = f"REFUSED {exc}"
    except Exception as exc:                                        # noqa: BLE001
        outcome = f"THREW {type(exc).__name__}: {exc}"
    produced = WindowManager.current_image
    WindowManager.set_temp_current_image(None)
    calls = [step[0] for step in the_filter.steps]
    trace = list(the_filter.steps)
    if runner is not None:
        # The runner's own trace holds the `run` details; the filter's holds `setup`,
        # `showDialog` and `setNPasses`. Merged in the order the runner made them, which is
        # what the reference's single list is.
        trace = _merge(the_filter.steps, runner.trace)
        calls = [step[0] for step in trace]
    return {
        "group": group, "case": name,
        "specimen": opts.get("specimen", "-"),
        "bits": SPECIMEN_BITS.get(opts.get("specimen")),
        "flags": opts["flags"], "roi": opts.get("roi") or "none",
        "black_bg": opts.get("black_bg"), "outcome": outcome,
        "calls": ">".join(calls) or "",
        "locked": imp.locked, "changes": imp.changes,
        "undo": undo.Undo.what,
        "out_md5": planes_md5(imp), "in_md5": before,
        "title": "null" if produced is None else produced.title,
        "error": IJ.get_error_message(),
        "note": opts.get("note"),
        "_trace": trace,
    }


def _merge(filter_steps, runner_steps):
    """Interleave the filter's own steps with the runner's `run` records.

    The filter records everything except `run`'s detail (it does not know the mask or the
    snapshot); the runner records `run` and `setup("final")`. Both lists are in call order
    and `run` is the only method in both, so replacing the filter's `run` entries with the
    runner's in sequence reconstructs one list.
    """
    runs = [s for s in runner_steps if s[0] == "run"]
    finals = [s for s in runner_steps if s[0] != "run"]
    out, i = [], 0
    for method, detail in filter_steps:
        if method == "run" and i < len(runs):
            out.append(runs[i])
            i += 1
        else:
            out.append((method, detail))
    out.extend(runs[i:])
    out.extend(finals)
    return out


# ============================================================== the six groups
NO_CHANGES = plugin_filter.NO_CHANGES
DOES_ALL = plugin_filter.DOES_ALL

TYPE_GATE = (("DOES_8G", plugin_filter.DOES_8G), ("DOES_8C", plugin_filter.DOES_8C),
             ("DOES_16", plugin_filter.DOES_16), ("DOES_32", plugin_filter.DOES_32),
             ("DOES_RGB", plugin_filter.DOES_RGB), ("DOES_ALL", DOES_ALL))
TYPES = ("g8", "lut8", "g16", "f32", "rgb")

ROUTES = (
    ("plain", DOES_ALL | NO_CHANGES, "g8", None),
    ("rect", DOES_ALL | NO_CHANGES, "g8", "rect"),
    ("oval", DOES_ALL | NO_CHANGES, "g8", "oval"),
    ("line", DOES_ALL | NO_CHANGES, "g8", "line"),
    ("masking oval", DOES_ALL | NO_CHANGES | plugin_filter.SUPPORTS_MASKING, "g8", "oval"),
    ("masking rect", DOES_ALL | NO_CHANGES | plugin_filter.SUPPORTS_MASKING, "g8", "rect"),
    ("snapshot", DOES_ALL | NO_CHANGES | plugin_filter.SNAPSHOT, "g8", None),
    ("snapshot roi", DOES_ALL | NO_CHANGES | plugin_filter.SNAPSHOT, "g8", "rect"),
    ("done", DOES_ALL | NO_CHANGES | plugin_filter.DONE, "g8", None),
    ("no image required", DOES_ALL | NO_CHANGES | plugin_filter.NO_IMAGE_REQUIRED,
     "g8", None),
    ("roi required", DOES_ALL | NO_CHANGES | plugin_filter.ROI_REQUIRED, "g8", "rect"),
    ("stack required single", DOES_ALL | NO_CHANGES | plugin_filter.STACK_REQUIRED,
     "g8", None),
    ("stack required stack", DOES_ALL | NO_CHANGES | plugin_filter.STACK_REQUIRED,
     "st8", None),
    ("stack no does_stacks", DOES_ALL | NO_CHANGES, "st8", None),
    ("single does_stacks", DOES_ALL | NO_CHANGES | plugin_filter.DOES_STACKS, "g8", None),
    ("stack does_stacks", DOES_ALL | NO_CHANGES | plugin_filter.DOES_STACKS, "st8", None),
    ("stack does_stacks roi", DOES_ALL | NO_CHANGES | plugin_filter.DOES_STACKS,
     "st8", "rect"),
    ("stack parallel", DOES_ALL | NO_CHANGES | plugin_filter.DOES_STACKS
     | plugin_filter.PARALLELIZE_STACKS, "st8", None),
    ("stack parallel images", DOES_ALL | NO_CHANGES | plugin_filter.DOES_STACKS
     | plugin_filter.PARALLELIZE_STACKS | plugin_filter.PARALLELIZE_IMAGES, "st8", None),
    ("convert to float", DOES_ALL | NO_CHANGES | plugin_filter.CONVERT_TO_FLOAT,
     "g8", None),
    ("convert to float rgb", DOES_ALL | NO_CHANGES | plugin_filter.CONVERT_TO_FLOAT,
     "rgb", None),
    ("convert to float f32", DOES_ALL | NO_CHANGES | plugin_filter.CONVERT_TO_FLOAT,
     "f32", None),
    ("final processing", DOES_ALL | NO_CHANGES | plugin_filter.FINAL_PROCESSING,
     "g8", None),
    ("no image no required", DOES_ALL | NO_CHANGES, "g8", None),
)

WRITES = (
    ("write plain", DOES_ALL, "g8", None),
    ("write no undo", DOES_ALL | plugin_filter.NO_UNDO, "g8", None),
    ("write roi", DOES_ALL, "g8", "rect"),
    ("write masking", DOES_ALL | plugin_filter.SUPPORTS_MASKING, "g8", "oval"),
    ("write masking no snapshot flag", DOES_ALL | plugin_filter.SUPPORTS_MASKING
     | plugin_filter.NO_UNDO, "g8", "oval"),
    ("write snapshot", DOES_ALL | plugin_filter.SNAPSHOT, "g8", "rect"),
    ("write keep threshold", DOES_ALL | plugin_filter.KEEP_THRESHOLD, "g8", None),
    ("write 16", DOES_ALL, "g16", None),
    ("write stack", DOES_ALL | plugin_filter.DOES_STACKS, "st8", None),
    ("write stack parallel", DOES_ALL | plugin_filter.DOES_STACKS
     | plugin_filter.PARALLELIZE_STACKS, "st8", None),
)

EXT = (
    ("ext plain", DOES_ALL | NO_CHANGES, DOES_ALL | NO_CHANGES, "g8", None),
    ("ext cancel", DOES_ALL | NO_CHANGES, plugin_filter.DONE, "g8", None),
    ("ext dialog widens", NO_CHANGES | plugin_filter.DOES_8G,
     DOES_ALL | NO_CHANGES | plugin_filter.SNAPSHOT, "g8", None),
    ("ext stack", DOES_ALL | NO_CHANGES | plugin_filter.DOES_STACKS,
     DOES_ALL | NO_CHANGES | plugin_filter.DOES_STACKS, "st8", None),
    ("ext convert to float", DOES_ALL | NO_CHANGES | plugin_filter.CONVERT_TO_FLOAT,
     DOES_ALL | NO_CHANGES | plugin_filter.CONVERT_TO_FLOAT, "rgb", None),
    ("ext stack convert to float",
     DOES_ALL | NO_CHANGES | plugin_filter.DOES_STACKS | plugin_filter.CONVERT_TO_FLOAT,
     DOES_ALL | NO_CHANGES | plugin_filter.DOES_STACKS | plugin_filter.CONVERT_TO_FLOAT,
     "rgb", None),
    ("ext no image required", DOES_ALL | NO_CHANGES | plugin_filter.NO_IMAGE_REQUIRED,
     DOES_ALL | NO_CHANGES | plugin_filter.NO_IMAGE_REQUIRED, "g8", None),
    ("ext setup done", DOES_ALL | NO_CHANGES | plugin_filter.DONE,
     DOES_ALL | NO_CHANGES, "g8", None),
)

REFUSALS = (
    ("refuse no image", DOES_ALL | NO_CHANGES, "g8", True, None),
    ("refuse wrong type one", plugin_filter.DOES_16 | NO_CHANGES, "g8", False, None),
    ("refuse wrong type two", plugin_filter.DOES_16 | plugin_filter.DOES_32 | NO_CHANGES,
     "g8", False, None),
    ("refuse wrong type four", plugin_filter.DOES_8C | plugin_filter.DOES_16
     | plugin_filter.DOES_32 | plugin_filter.DOES_RGB | NO_CHANGES, "g8", False, None),
    ("refuse roi required", DOES_ALL | NO_CHANGES | plugin_filter.ROI_REQUIRED,
     "g8", False, None),
    ("refuse stack required", DOES_ALL | NO_CHANGES | plugin_filter.STACK_REQUIRED,
     "g8", False, None),
    ("refuse wrong type both 8 bit", plugin_filter.DOES_8G | plugin_filter.DOES_8C
     | NO_CHANGES, "g16", False, None),
)

MAXIMA = (
    ("maxima single points", "prominence=10 output=[Single Points]", "g8", None, True),
    ("maxima single points white", "prominence=10 output=[Single Points]", "g8", None,
     False),
    ("maxima in tolerance", "prominence=10 output=[Maxima Within Tolerance]", "g8", None,
     True),
    ("maxima in tolerance white", "prominence=10 output=[Maxima Within Tolerance]", "g8",
     None, False),
    ("maxima prominence 50", "prominence=50 output=[Single Points]", "g8", None, True),
    ("maxima strict", "prominence=10 strict output=[Single Points]", "g8", None, True),
    ("maxima exclude", "prominence=10 exclude output=[Single Points]", "g8", None, True),
    ("maxima light", "prominence=10 light output=[Single Points]", "g8", None, True),
    ("maxima roi", "prominence=10 output=[Single Points]", "g8", "rect", True),
    ("maxima 16", "prominence=10 output=[Single Points]", "g16", None, True),
    ("maxima 32", "prominence=10 output=[Single Points]", "f32", None, True),
    ("maxima rgb", "prominence=10 output=[Single Points]", "rgb", None, True),
    ("maxima stack", "prominence=10 output=[Single Points]", "st8", None, True),
    ("maxima segmented", "prominence=10 output=[Segmented Particles]", "g8", None, True),
    ("maxima point selection", "prominence=10 output=[Point Selection]", "g8", None, True),
    ("maxima count", "prominence=10 output=Count", "g8", None, True),
)


def maxima_row(spec):
    """The real `MaximumFinder` through the real runner, under macro options.

    `Prefs.blackBackground` is set through `prefs.set` and restored, the same sweep the
    reference does and for the same reason: this process has not loaded `IJ_Prefs.txt`
    either, and the bit decides the output mask's LUT.
    """
    name, options, kind, roi, black = spec
    imp = specimen(kind)
    if roi == "rect":
        imp.roi = Roi(2, 1, 7, 6, type=RECTANGLE)
    before = planes_md5(imp)
    was_black = prefs.bit(prefs.BLACK_BACKGROUND_BIT)
    prefs.set(prefs.OPTIONS,
              (prefs.get(prefs.OPTIONS) | 1 << 4) if black
              else (prefs.get(prefs.OPTIONS) & ~(1 << 4)))
    _reset_maxima_statics()
    # The reference clears `Interpreter.imageTable` before each row so that one row's
    # output title cannot decide the next one's; `WindowManager.reset()` is the same act on
    # the same list here. Without it the titles ran `g8 Maxima-1` .. `g8 Maxima-8`, a
    # sequence that says nothing about the row it is on.
    WindowManager.reset()
    undo.Undo.reset()
    IJ.get_error_message()
    macro.set_options(options)
    WindowManager.set_temp_current_image(imp)
    outcome, produced, palette = "OK", None, None
    try:
        PlugInFilterRunner(maximum_finder.MaximumFinder(), "Find Maxima...", "")
    except NotTranscribed as exc:
        outcome = f"REFUSED {exc}"
    except Exception as exc:                                        # noqa: BLE001
        outcome = f"THREW {type(exc).__name__}: {exc}"
    macro.set_options(None)
    # **Clear the temp slot before reading, and the reference is why.** `current_image`
    # prefers the per-thread temp image, which this function set to the *input*; ij1's batch
    # arm of `show()` overwrites that slot, so the reference read the output back out of it.
    # PyFiji's non-batch `show()` registers through `set_current_image` instead, which the
    # temp slot shadows — so reading before clearing gave the input's title on every row.
    WindowManager.set_temp_current_image(None)
    produced = WindowManager.current_image
    prefs.set(prefs.OPTIONS,
              (prefs.get(prefs.OPTIONS) | 1 << 4) if was_black
              else (prefs.get(prefs.OPTIONS) & ~(1 << 4)))
    if produced is not None and produced is not imp:
        title = (f"{produced.title} {produced.bit_depth()}-bit "
                 + ("inverted" if produced.is_inverted_lut() else "normal"))
        out_md5 = planes_md5(produced)
        cal = produced.calibration
        palette = (f"cal={_number(cal.pixel_width)},{_number(cal.pixel_height)},"
                   f"{cal.unit},fn={cal.function}")
    else:
        title, out_md5 = "null", None
    return {"group": "maxima", "case": name, "specimen": kind,
            "bits": SPECIMEN_BITS[kind], "roi": roi or "none", "black_bg": black,
            "outcome": outcome, "calls": options, "locked": imp.locked,
            "changes": imp.changes, "undo": undo.Undo.what, "out_md5": out_md5,
            "in_md5": before, "title": title, "error": IJ.get_error_message(),
            "note": palette, "flags": None, "_trace": []}


def _number(value):
    """Java's `Double.toString` for the two calibration values the note carries — `1.0`
    prints as `1`, which is what the reference's string concatenation produced."""
    return int(value) if float(value) == int(value) else value


def _reset_maxima_statics():
    """Back to `:47-74`'s declared values before each row.

    ij1's statics live for the JVM and the reference's rows therefore inherit each other's
    — except that every row sets every field through its own macro options, so nothing
    carries. Reset here anyway: PyFiji's module state has the same lifetime and a row that
    *stopped* setting one would otherwise read the previous row's value, which is the shape
    of a test that passes because of its neighbour.
    """
    maximum_finder.TOLERANCE = 10.0
    maximum_finder.STRICT = False
    maximum_finder.EXCLUDE_ON_EDGES = False
    maximum_finder.USE_MIN_THRESHOLD = False
    maximum_finder.LIGHT_BACKGROUND = False
    maximum_finder.OUTPUT_TYPE = 0
    maximum_finder.DIALOG_OUTPUT_TYPE = maximum_finder.POINT_SELECTION


def build():
    """Every row PyFiji can answer, in the reference's order."""
    install_show()
    out = []
    for label, bit in TYPE_GATE:
        for kind in TYPES:
            out.append(drive("flags", f"gate {label} {kind}", specimen=kind,
                             flags=bit | NO_CHANGES, note="checkImagePlus:387-408"))
    for name, flags, kind, roi in ROUTES:
        out.append(drive("flags", name, specimen=kind, flags=flags, roi=roi))
    out.append(drive("flags", "no image at all", specimen="g8",
                     flags=DOES_ALL | NO_CHANGES, no_image=True,
                     note="IJ.noImage at :382"))
    same = specimen("g8")
    same.lock()
    out.append(drive("flags", "locked same thread", imp=same, specimen="g8",
                     flags=DOES_ALL | NO_CHANGES,
                     note="lock() is re-entrant per thread, :197-202"))
    same.unlock()
    other = specimen("g8")
    _lock_on_another_thread(other)
    out.append(drive("flags", "locked other thread", imp=other, specimen="g8",
                     flags=DOES_ALL | NO_CHANGES, note="imp.lock() fails at :57-58"))
    other.unlock()

    for name, flags, kind, roi in WRITES:
        out.append(drive("write", name, specimen=kind, flags=flags, roi=roi, writes=True))
    out.append(drive("write", "write stack clears undo", specimen="st8",
                     flags=DOES_ALL | plugin_filter.DOES_STACKS, writes=True,
                     prior_undo=True, note="Undo.reset() at :125-126"))
    out.append(drive("write", "write stack keeps undo", specimen="st8",
                     flags=DOES_ALL | plugin_filter.DOES_STACKS
                     | plugin_filter.NO_UNDO_RESET, writes=True, prior_undo=True,
                     note="NO_UNDO_RESET skips :126"))
    out.append(drive("write", "prior undo slot", specimen="g8",
                     flags=DOES_ALL | plugin_filter.NO_UNDO, writes=True,
                     prior_undo=True,
                     note=f"undo held FILTER={undo.FILTER} before; :115-121"))

    for name, flags, answer, kind, roi in EXT:
        out.append(drive("ext", name, specimen=kind, flags=flags, dialog_answer=answer,
                         roi=roi))
    for name, flags, kind, no_image, roi in REFUSALS:
        out.append(drive("refuse", name, specimen=kind, flags=flags, no_image=no_image,
                         roi=roi, command="Cmd"))
    for spec in MAXIMA:
        out.append(maxima_row(spec))
    out.append(_maxima_twice())
    out.extend(_dialog_rows())
    return out


def _lock_on_another_thread(imp):
    import threading

    holder = threading.Thread(target=imp.lock)
    holder.start()
    holder.join()


def _maxima_twice():
    """Two clicks, so the second collides. `WindowManager.is_duplicate_name` reads the
    *shown* images, so both have to reach `show()` for the collision to exist at all."""
    imp = specimen("g8")
    WindowManager.reset()
    _reset_maxima_statics()
    titles = []
    macro.set_options("prominence=10 output=[Single Points]")
    prefs.set(prefs.OPTIONS, prefs.get(prefs.OPTIONS) | 1 << 4)
    for _ in range(2):
        WindowManager.set_temp_current_image(imp)
        PlugInFilterRunner(maximum_finder.MaximumFinder(), "Find Maxima...", "")
        WindowManager.set_temp_current_image(None)
        produced = WindowManager.current_image
        titles.append("null" if produced is None else produced.title)
    macro.set_options(None)
    WindowManager.reset()
    return {"group": "maxima", "case": "maxima twice", "specimen": "g8", "bits": 8,
            "roi": "none", "black_bg": True, "outcome": "OK", "calls": "twice",
            "title": " | ".join(titles), "flags": None, "undo": None,
            "note": "the second click collides and goes through "
                    "WindowManager.getUniqueName at :240-241",
            "_trace": []}


def _dialog_rows():
    """Find Maxima's dialog, built the way `show_dialog` builds it and laid out rather than
    shown — the reference packs it, which is the same thing.

    Built here rather than through `show_dialog` because that method *shows* the dialog and
    then reads it; the geometry is what is being compared, so the rows use the same call
    sequence with no `show_dialog()` at the end.
    """
    measure = measurer()
    out = []
    for name, thresholded, value_unit, float_image in (
            ("dialog plain", False, "Gray Value", False),
            ("dialog thresholded", True, "Gray Value", False),
            ("dialog float", False, "Gray Value", True),
            ("dialog unit", False, "micron", False)):
        gd = GenericDialog("Find Maxima...", measure=measure)
        # **`maximum_finder.prominence_field`, not a second copy of `:130-132`.** The first
        # version of this function had its own transcription of those three lines, so the
        # reference compared the survey's arithmetic against ij1 while the code a click runs
        # went unchecked — two mutants of it survived the pass. A stub `ImagePlus` stands in
        # for the specimen, because all `prominence_field` reads is the bit depth and the
        # calibration's unit.
        digits, unit = maximum_finder.prominence_field(
            _DialogImage(32 if float_image else 8, value_unit))
        gd.add_numeric_field("Prominence >", 10, digits, 6, unit)
        gd.add_checkbox("Strict", False)
        gd.add_checkbox("Exclude edge maxima", False)
        if thresholded:
            gd.add_checkbox("Above lower threshold", False)
        gd.add_checkbox("Light background", False)
        gd.add_choice("Output type:", maximum_finder.OUTPUT_TYPE_NAMES,
                      maximum_finder.OUTPUT_TYPE_NAMES[3])
        gd.add_preview_checkbox(None, "Preview point selection")
        gd.add_message("    ")
        gd.add_help(maximum_finder.HELP_URL)
        # **No button row**, because the reference has none: ij1 adds OK/Cancel/Help inside
        # `showDialog`, which the reference does not call — it packs. #103's `frame` group
        # made the same choice for the same reason, and the button row is already measured
        # as shown on the Import Sequence dialog (#36).
        client = gd.layout()
        out.append({
            "group": "dialog", "case": name,
            "calls": f"checkboxes={len(gd.checkbox)} "
                     f"preview={gd.get_preview_checkbox().text} "
                     f"previewActive={cell(gd.is_preview_active())} "
                     f"message={gd.get_message().text}",
            "title": "x".join(str(v) for v in gd.frame_size()),
            "note": f"client={client[0]} components={_component_count(gd)} "
                    f"digits={digits}",
            "flags": None, "undo": None, "_trace": [],
        })
    return out


class _DialogImage:
    """The two things `prominence_field` reads off an `ImagePlus`, and nothing else.

    A stub rather than a real specimen because the `dialog` group sweeps the *value unit*,
    which no `fill()`-built specimen carries — and building four calibrated images to vary
    one string would put the sweep's subject behind two layers of construction.
    """

    def __init__(self, bit_depth, value_unit):
        self._bit_depth = bit_depth
        self.calibration = type("Cal", (), {"value_unit": value_unit})()

    def bit_depth(self):
        return self._bit_depth


def measurer():
    """`measure(text) -> px` out of the reference's own `advance` group.

    The seam `ij1/generic_dialog.py` is built around, filled from the file rather than from
    a font: `FontMetrics.stringWidth` in `Dialog PLAIN 12`, which is the font
    `MaximumFinder`'s dialog gets and the one the reference set explicitly because
    `IJ.getInstance()` was null. `tools/file_field_survey.py` established this.

    **Raises for a string the reference did not measure** rather than falling back to a
    sum of per-character advances. Java kerns nothing here, so a sum would usually be
    right — and "usually" in a measurer is a value that looks measured, which is the
    twenty-sixth caution's shape.
    """
    table = {r["case"]: int(r["calls"]) for r in rows(REFERENCE)
             if r["group"] == "advance"}
    if "<empty>" in table:                      # only if some widget's text was empty
        table[""] = table.pop("<empty>")

    def measure(text, font=None):
        if text not in table:
            raise KeyError(
                f"pfr-reference.tsv's advance group has no width for {text!r}. Add it to "
                "ADVANCE_STRINGS in tools/pfr_reference.js and re-run the reference")
        return table[text]

    return measure


def _component_count(gd):
    """The reference walks the AWT container tree; a `Cell` tree is the same shape, with a
    `Panel` counted and its children counted inside it."""
    total = 0
    for c in gd.cells:
        total += 1 + len(c.children or ())
    return total


# ================================================================== the comparison
#: Rows the reference records and PyFiji does not answer, each with the reason. **A list
#: with a reason each, not a count**: `--compare` prints both the number and the reasons,
#: so a row that quietly stopped being compared would show up as a shorter list.
DECLARED = {
    "stack parallel images":
        "PARALLELIZE_IMAGES splits the roi into Prefs.getThreads() bands, so ij1's own "
        "call count is the measuring machine's core count (27 on a 24-core box). Named "
        "absence in plugin_filter_runner",
    "write masking":
        "SUPPORTS_MASKING on an oval selection needs Roi.getMask() (#96). PyFiji refuses "
        "by name; ij1 answers",
    "write masking no snapshot flag":
        "the same Roi.getMask() gap as `write masking`, on the pair that would have shown "
        "whether NO_UNDO changes which snapshot the mask reset uses",
    "masking oval":
        "the same Roi.getMask() gap as `write masking`, and the row that shows the mask "
        "reaches run(ip) even under NO_CHANGES — so it is not the masking flag's",
    "oval":
        "an oval selection hands run(ip) a mask **whether or not SUPPORTS_MASKING is "
        "set** — the reference's `oval` row records one on a NO_CHANGES filter with the "
        "flag clear. So no PyFiji filter can run with a non-rectangular selection at all "
        "until Roi.getMask() exists (#96), which is a wider gap than the masking flag",
    "maxima segmented":
        "MaximumFinder's watershed half is not transcribed (#85 named all ten methods)",
    "maxima point selection":
        "POINT_SELECTION's output is an ij.gui.PointRoi; #106 names it and does not build "
        "it. This is the dialog's DEFAULT output type",
    "maxima count":
        "COUNT's output is an ij.measure.ResultsTable, which PyFiji has none of",
}

#: Columns whose value is not comparable, per group, with the reason. `locked` is compared
#: everywhere *except* the two rows whose subject is the lock, because those two leave it
#: held on purpose.
SKIP_COLUMNS = {
    ("flags", "locked same thread"): ("locked",),
    ("flags", "locked other thread"): ("locked",),
}

#: Groups the reference holds and the survey does not build a row for, with the reason.
#:
#: `advance` is not an answer, it is the **instrument**: sixteen `FontMetrics.stringWidth`
#: values that `measurer()` turns into the `measure(text) -> px` seam
#: `ij1/generic_dialog.py` is built around. Comparing PyFiji's advances against them would
#: be comparing the reference to itself.
REFERENCE_ONLY_GROUPS = {
    "advance": "the measurer's own table, consumed by measurer() rather than answered",
}

#: Groups whose **trace** is not compared, with the reason. The scalars still are.
#:
#: `dialog`'s trace is a walk of ij1's AWT container tree — every component with its
#: `getBounds()`, whose origins are the *frame's* coordinates and whose `Panel` nesting is
#: `addNumericField`'s when it has a unit label. PyFiji's `Cell` tree carries client-relative
#: bounds and no peer, so the two describe the same layout in two coordinate systems. What is
#: compared instead is the part that is PyFiji's arithmetic: the client width, the component
#: count, the checkbox count, the preview checkbox's label and the derived digit count — all
#: five in the `dialog` rows' scalars, and all five agreeing is what says the layout matches.
TRACE_NOT_COMPARED = {
    "dialog": "ij1's widget bounds are the frame's coordinates and its Panel nesting is the "
              "peer's; the client width and component count are compared as scalars",
}

#: Rows whose trace is compared as a **multiset** rather than in order, with the reason.
#:
#: `PARALLELIZE_STACKS` starts `threads-1` background threads and then does the rest on the
#: calling thread (`:139-149`), so which slice is recorded first is a race. ij1's own run
#: recorded 3, 1, 2 — the main thread reached its slice before the two it had just started
#: reached theirs. The *set* of calls is the invariant; their order is the scheduler's, and
#: asserting it would be pinning a race.
UNORDERED_TRACE = {
    ("flags", "stack parallel"):
        "PARALLELIZE_STACKS races the main thread against threads-1 background threads",
    ("write", "write stack parallel"): "same as `flags stack parallel`",
}


def compare():
    reference = {(r["group"], r["case"]): r for r in rows(REFERENCE)}
    reference_trace = {}
    for r in rows(TRACE):
        reference_trace.setdefault((r["group"], r["case"]), []).append(r)
    mine = build()
    agree = disagree = 0
    skipped = []
    findings = []
    for row in mine:
        key = (row["group"], row["case"])
        if row["case"] in DECLARED:
            skipped.append(f"{row['case']}: {DECLARED[row['case']]}")
            continue
        want = reference.get(key)
        if want is None:
            findings.append(f"{key}: no reference row")
            continue
        for column, value in row.items():
            if column.startswith("_"):
                continue
            if column in SKIP_COLUMNS.get(key, ()):
                continue
            got = cell(value)
            expected = want[column]
            if got == expected:
                agree += 1
            else:
                disagree += 1
                findings.append(f"{key} {column}: ij1 {expected!r} PyFiji {got!r}")
        if row["group"] in TRACE_NOT_COMPARED:
            continue
        expected_rows = reference_trace.get(key, [])
        if key in UNORDERED_TRACE:
            want_set = sorted((r["method"], r["detail"]) for r in expected_rows)
            got_set = sorted((m, cell(d)) for m, d in row["_trace"])
            if want_set == got_set:
                agree += len(got_set)
            else:
                disagree += 1
                findings.append(f"{key} trace (unordered): ij1 {want_set} "
                                f"PyFiji {got_set}")
            continue
        for index, (method, detail) in enumerate(row["_trace"]):
            if index >= len(expected_rows):
                disagree += 1
                findings.append(f"{key} trace[{index}]: ij1 has no step, "
                                f"PyFiji {method} {detail!r}")
                continue
            want_step = expected_rows[index]
            if (want_step["method"], want_step["detail"]) == (method, cell(detail)):
                agree += 1
            else:
                disagree += 1
                findings.append(
                    f"{key} trace[{index}]: ij1 {want_step['method']} "
                    f"{want_step['detail']!r} PyFiji {method} {cell(detail)!r}")
    reference_only = sum(1 for r in reference.values()
                        if r["group"] in REFERENCE_ONLY_GROUPS)
    print(f"{len(reference)} reference rows, {len(reference_trace)} traced cases")
    print(f"{reference_only} in reference-only groups: "
          + "; ".join(f"{g} ({why})" for g, why in REFERENCE_ONLY_GROUPS.items()))
    print(f"{len(skipped)} recorded and not compared:")
    for line in skipped:
        print(f"  - {line}")
    print(f"cells {agree} agree {disagree} disagree")
    for line in findings:
        print(f"  ! {line}")
    return 1 if disagree else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji's answers against the reference")
    args = ap.parse_args(argv)
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
