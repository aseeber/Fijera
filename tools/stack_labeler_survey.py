"""Compare PyFiji's `Image ▸ Stacks ▸ Label...` against ij1's own answer.

Two commands, in this order:

    .venv/Scripts/python.exe tools/stack_labeler_survey.py --measure
    .venv/Scripts/python.exe tools/stack_labeler_survey.py --compare

The first one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is `circular_roi_maker_survey`'s and
`grid_survey`'s shape: an unattended session cannot type a `jjs` command line, and the same
measurement behind a tool's flag can. **No `--write-synth`**: a specimen here is a shape, a
slice count and a bit depth, and the recipe is one line mirrored between this file and
`tools/stack_labeler_reference.js`. Findings in `docs/wayfinder/stack-labeler-rows.md`
([#445](https://github.com/aseeber/PyFiji/issues/445)).

WHAT IS GATED, AND WHY IT IS THREE FIELDS AND ONE WHOLE GROUP
=============================================================

The row is a `NeedsMechanism` row on `java.awt.Graphics2D's own rasterisation`, and the
statement it stops at is `dialogItemChanged:158`'s `ip.getStringWidth(...)`. So the gate is
**not** the whole class: everything the listener does above `:158` is transcribed and graded,
and what cannot be answered is

    width group           whole      `ImageProcessor.getStringWidth` and both terms of its max
    listener.maxWidth     one field  the value `:158` assigns
    listener.fieldWidth   one field  `:159-163`, three statements below the refusal
    listener.prefs.labelFormat       `:164`, the last statement of the method

`GATED` is keyed on `"group"` and `GATED_FIELDS` on `"group.field"`, and `compare` prints both
censuses — a gate that is not printed is a gate nobody re-examines.

**The three listener fields are the measured price of the refusal**, which is the reason they
are in the reference at all rather than being left out of the drive: `maxWidth` is what
`drawLabel:232` right-aligns every label against, and `docs/wayfinder/stack-labeler-rows.md`
§6 reads the ten-slice case off the `ten` specimen's cell.
"""
from __future__ import annotations

import argparse
import csv
import math
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
REFERENCE = REPO / "docs" / "wayfinder" / "stack-labeler-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "stack-labeler-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "stack_labeler_reference.js"

MISSING = "<absent>"

#: Whole groups PyFiji cannot answer. **Empty since
#: [#571](https://github.com/aseeber/PyFiji/issues/571)**, and kept rather than deleted
#: because `compare` prints its census and an absent dict and an empty one read differently
#: to the next person who needs one: the `width` entry said *"src/pyfiji has no rasteriser"*,
#: which stopped being true at #378 for the measuring half and at #563 for the drawing half.
GATED: dict[str, str] = {}

#: Single cells PyFiji cannot answer, keyed `group.field`. **Empty since #571**: all three
#: named statements of `dialogItemChanged` at or below `:158`, and all three are transcribed.
GATED_FIELDS: dict[str, str] = {}

#: The one thing left in escrow, and it is **not the mechanism** — it is a row of a table.
#: The `width` group drives four font sizes and `src/pyfiji/ij1/font_advances.txt` and
#: `glyph_ink.txt` start at **9**, so the 7 px cases have no measured advances and no measured
#: ink box and `get_string_width` raises by name rather than interpolating (#18's rule). It is
#: reachable from a click: `showDialog:53-55` seeds the font size off a selection and floors it
#: at 7, so a selection seven pixels tall or less gets this size. Widening it means re-running
#: `tools/roi_bounds_reference.js` and `tools/glyph_ink_reference.js`, which is two assets and
#: two surveys' pins, and is not what #571 bought.
GATED_SIZES: dict[int, str] = {
    7: ("font_advances.txt and glyph_ink.txt are measured from 9 px up, so there is no row "
        "for a 7 px face and no nearest one to use (#18)"),
}

#: `[w, h, slices, depth, c, z, t]`, mirrored from `tools/stack_labeler_reference.js`. A
#: non-zero `c` makes it a hyperstack. The join back to the oracle is the `w`/`h`/`n`/`depth`
#: columns themselves.
SPECIMENS: dict[str, tuple] = {
    "a": (64, 64, 17, 8, 0, 0, 0),
    "b": (96, 64, 16, 16, 0, 0, 0),
    "one": (64, 64, 1, 8, 0, 0, 0),
    "hyper": (32, 32, 24, 8, 2, 3, 4),
    "hyperz": (32, 32, 5, 8, 1, 5, 1),
    "big": (16, 16, 120, 8, 0, 0, 0),
    "kilo": (8, 8, 1000, 8, 0, 0, 0),
    "ten": (64, 64, 10, 8, 0, 0, 0),
    "odd": (101, 51, 3, 8, 0, 0, 0),
    "rgb": (64, 64, 5, 24, 0, 0, 0),
    "flt": (32, 32, 4, 32, 0, 0, 0),
    "virt": (40, 30, 6, 8, 0, 0, 0),
}


# --------------------------------------------------------------------- the oracle
def read_env() -> dict[str, str]:
    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def read_reference() -> list[dict[str, str]]:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run --measure first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def measure() -> int:
    """Run the oracle under `jjs` and check the run measured ij1 rather than this machine.

    **The exit status is not the instrument**: the oracle catches a failed case into an
    `outcome` cell and keeps going, so a driver that trusted `subprocess.call` alone would go
    on to `--compare` against a truncated table and report the hole as agreement.
    `rows.threw` is the tell.

    **`prefs.loaded` is read off `keysBefore` and not off the table at exit**, which this row
    forced and which is #426's sharper form of #89: `StackLabeler.java:14` *reads*
    `.label.format` at class load and `dialogItemChanged:164` *writes* it, so a witness taken
    after the drive would have fired on the oracle's own write. `prefs.foreign` is the second
    half — the oracle removes the key in a `finally` and this asserts that nothing was left.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`.

    `windows.open` is checked as well, because this oracle constructs thirty-odd
    `GenericDialog`s and a dialog that reached a shown `showDialog()` would be a modal window
    on somebody's desktop. Every drive sets macro options, which is what makes
    `GenericDialog.showDialog:1509-1512` dispose instead; the assertion is what says so
    afterwards.
    """
    for p in (IJ_JAR, ORACLE, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"absent: {p}", file=sys.stderr)
            return 1
    cmd = [str(JRE / "bin" / "jjs.exe"), "-cp", str(IJ_JAR), str(ORACLE)]
    print(" ".join(cmd))
    status = subprocess.call(cmd, cwd=str(REPO))
    if status != 0:
        return status
    if not ENV.exists():
        print(f"{ENV.name} was not written — the oracle did not reach its writer",
              file=sys.stderr)
        return 1
    env = read_env()
    if env.get("rows.threw") != "0":
        print(f"the oracle recorded {env.get('rows.threw')} THREW rows; see the `value` "
              f"column of {REFERENCE.name}", file=sys.stderr)
        return 1
    if env.get("prefs.loaded") != "false":
        print("the JVM loaded this machine's IJ_Prefs.txt before the drive, so the run "
              "measured this machine and not ij1 (#89) — the reference is not usable",
              file=sys.stderr)
        return 1
    if env.get("prefs.foreign") != "-":
        print(f"the oracle left {env.get('prefs.foreign')} in ijPrefs — its own "
              f"Prefs.set at StackLabeler.java:164 was not removed", file=sys.stderr)
        return 1
    if env.get("ij.instance") != "false" or env.get("windows.open") != "0":
        print(f"the run had an ImageJ instance ({env.get('ij.instance')}) or "
              f"{env.get('windows.open')} window(s) open — it took the desktop",
              file=sys.stderr)
        return 1
    if env.get("macroRunning.final") != env.get("macroRunning.initial"):
        print("the oracle left IJ.macroRunning where it found it — the macroarm group did "
              "not restore the field", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, "
          f"{env.get('rows.raised')} raised, instance={env.get('ij.instance')}, "
          f"headless={env.get('headless')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def _image(name: str):
    """One specimen, built the way the oracle builds it — shape, slice count, depth, axes.

    `virt` is a **file-backed** stack in ij1 and a plain one here with the flag forced: what
    `setup:39` asks is `imp.getStack().isVirtual()`, and PyFiji's answer to that question is
    `image_stack.Stack.is_virtual`. Building a real one would drag a reader and a temporary
    directory into a row whose only use of the flag is a boolean.
    """
    on_path()
    import numpy as np

    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus

    w, h, n, depth, c, z, t = SPECIMENS[name]
    dtype, kind = {8: (np.uint8, GRAY8), 16: (np.uint16, GRAY16),
                   32: (np.float32, GRAY32), 24: (np.uint32, COLOR_RGB)}[depth]
    if c > 0:
        pixels = np.zeros((t, z, c, h, w), dtype=dtype)
    else:
        pixels = np.zeros((1, n, 1, h, w), dtype=dtype)
    imp = ImagePlus(name, pixels, kind)
    if c > 0:
        imp.set_dimensions(c, z, t)
        imp.open_as_hyperstack = True
    from pyfiji.ij1 import image_stack

    stack = image_stack.stack_of(imp)
    for i in range(1, imp.stack_size() + 1):
        stack.set_slice_label(_slice_label(i), i)
    if name == "virt":
        _make_virtual(stack)
    return imp


def _make_virtual(stack):
    """`ImageStack.isVirtual` answering **true**, which nothing in `src/pyfiji` can.

    `image_stack.Stack.is_virtual` is ij1's own base-class `return false`, and `stack_of`
    builds a resident `Stack` even over a lazy plane source — so the arm `setup:39-42` takes
    for a file-backed stack has no input *through this class* at all, which is still true
    after [#581](https://github.com/aseeber/PyFiji/issues/581) built `ij1/virtual_stack.py`
    as a `PlaneSource`. This is
    `tools/pfr_reference.js`' answer to the same problem — *"the synthetic filter is the test
    double on both sides"* — narrowed to one predicate. The oracle drives a real
    `ij.VirtualStack`; this drives a resident stack that answers that one question the same
    way, so what is graded is `StackLabeler`'s arithmetic given the flag and not PyFiji's
    ability to read a file.

    One bound attribute rather than a subclass, because `Stack`'s constructor is `stack_of`'s
    business and a second spelling of it here would be a second thing to keep in step.
    """
    stack.is_virtual = lambda: True
    return stack


def _slice_label(i: int) -> str:
    """`tools/stack_labeler_reference.js`'s `sliceLabel`, mirrored — a name with a
    four-character extension whose last character is not a digit, so
    `getShortSliceLabel` strips it."""
    return f"plane{i}.tif"


_CASES: dict[tuple, dict] = {}


def case_key(row: dict[str, str]) -> tuple:
    return (row["group"], row["specimen"], row["door"], row["state"])


def case_answers(row: dict[str, str]) -> dict:
    """Every field PyFiji answers for one reference case, computed once and cached.

    A case is a drive, not a cell: the reference spends one row per observable and this
    would otherwise run the whole row once for each of them.
    """
    key = case_key(row)
    if key not in _CASES:
        _CASES[key] = _drive(row)
    return _CASES[key]


def _drive(row: dict[str, str]) -> dict:
    group = row["group"]
    if group == "width":
        return _drive_width(row)
    if group == "statics":
        return _drive_statics()
    if group == "setup":
        return _drive_setup(row)
    if group in ("seed", "macroarm", "listener"):
        return _drive_dialog(row)
    if group == "range":
        return _drive_range(row)
    if group == "strings":
        return _drive_strings(row)
    if group == "pad":
        return _drive_pad(row)
    if group == "index":
        return _drive_index(row)
    if group == "label":
        return _drive_label(row)
    raise SystemExit(f"unknown group {group!r} in {REFERENCE.name}")


def _sq(value) -> str:
    """The oracle's `sq` — a string cell is bracketed so that `""` and *absent* are
    different spellings. See `tools/stack_labeler_reference.js`."""
    return "null" if value is None else f"[{value}]"


#: `WIDTH_KINDS`, mirrored from `tools/stack_labeler_reference.js:814`. The reference names a
#: *processor class* and PyFiji names an `image_type`, which is the same four things.
_WIDTH_KINDS = {"byte": 8, "short": 16, "float": 32, "color": 24}


def _drive_width(row: dict[str, str]) -> dict:
    """One case of the `width` group — `getStringWidth` and both terms of its `max`.

    The oracle's case is four statements (`:827-835`): build a processor of the kind, set
    `new Font("SansSerif", Font.PLAIN, size)`, ask `getStringWidth`, and read the two terms
    off the processor's own `fontMetrics` and `getStringBounds`. Here the processor is a
    `Plane` and the font is a triple, and `image_processor.antialiased_text` is the one
    statement of `setFont`/`setupFontMetrics` that decides which measurement comes back —
    which is why the kind is in the state and not just in the `depth` column.

    **`pixelRight` is read off `get_string_bounds` and not recomputed.** The oracle writes
    `wrect.getX() + wrect.getWidth()` of a `java.awt.Rectangle` whose two fields ij1 already
    cast to `int` (`ImageProcessor.java:1619`), so the sum is integral and `d2s` prints it
    with a `.0`; this returns the pair and formats the same way, rather than calling the
    advance table twice and risking the two spellings drifting.
    """
    on_path()
    import numpy as np

    from pyfiji.ij1 import fonts, image_processor
    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32
    from pyfiji.ij1.image_processor import Plane

    state = dict(part.split("=", 1) for part in row["state"].split("|"))
    kind, size = state["kind"], int(state["size"])
    text = state["s"][1:-1]                                    # the oracle's `s=[...]`
    if size in GATED_SIZES:
        return {"gated": GATED_SIZES[size]}
    depth = _WIDTH_KINDS[kind]
    dtype, image_type = {8: (np.uint8, GRAY8), 16: (np.uint16, GRAY16),
                         32: (np.float32, GRAY32), 24: (np.uint32, COLOR_RGB)}[depth]
    plane = Plane(np.zeros((64, 64), dtype=dtype), image_type, None, None, None)

    antialiased = image_processor.antialiased_text(plane, size)          # :829
    total = image_processor.get_string_width(plane, text, size, "PLAIN")  # :830
    metric = fonts.java_string_bounds_width(text, size, "PLAIN")          # :833
    _left, pixel = image_processor.get_string_bounds(                     # :834-835
        plane, text, size, "PLAIN", antialiased)
    return {"outcome": "OK",
            "getStringWidth": total,
            "metricBounds": _js_double(metric),
            "pixelRight": _js_double(pixel),
            "fm.stringWidth": fonts.font_metrics_string_width(text, size, "PLAIN"),
            "antialiased": str(bool(antialiased)).lower(),
            "winner": "pixel" if pixel > metric else "metric"}


def _js_double(value) -> str:
    """The oracle's `d2s`, which is `Double.toString` — so `4` prints as `4.0`.

    `docs/agents/measuring.md` §1's hazard the other way up: a Nashorn script that wrote
    `"" + v` would have printed `4`, and this one calls `Double.toString` on purpose. The
    integral case is the only one these two columns produce, because both terms come out of
    tables of integers, but the `.0` has to be spelled or every cell mismatches on format.
    """
    return repr(float(value))


def _statics(module) -> dict:
    """The ten statics, spelled the way the oracle's `staticFields` spells them."""
    return {"format": module.label_format(),
            "x": module.x,
            "y": module.y,
            "fontSize": module.font_size,
            "start": module.start,
            "interval": module.interval,
            "text": _sq(module.text),
            "decimalPlaces": module.decimal_places,
            "useOverlay": str(module.use_overlay).lower(),
            "useTextToolFont": str(module.use_text_tool_font).lower()}


def _reset(module) -> None:
    """ij1's declared values for the ten statics, put back between cases.

    `stack_labeler.reset()` is the module's own door and this calls it rather than writing
    the ten names a second time — `plot_window.reset`'s contract, and the reason a second
    spelling is worth avoiding is that a static this file forgot would make the *next* case's
    cell wrong rather than this one's.
    """
    module.reset()


def _drive_statics() -> dict:
    on_path()
    from pyfiji.ij1 import stack_labeler

    _reset(stack_labeler)
    answers = {"outcome": "OK"}
    answers.update(_statics(stack_labeler))
    answers["formats.length"] = str(len(stack_labeler.FORMATS))
    for i, name in enumerate(stack_labeler.FORMATS):
        answers[f"formats[{i}]"] = name
    answers["prefs.labelFormatBefore"] = "absent"
    return answers


def _drive_setup(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import stack_labeler

    _reset(stack_labeler)
    imp = _image(row["specimen"])
    plugin = stack_labeler.StackLabeler()
    flags = plugin.setup("", imp)
    return {"outcome": "OK",
            "return": flags,
            "flags": plugin.flags,
            "virtualStack": str(plugin.virtual_stack).lower(),
            "firstFrame": plugin.first_frame,
            "lastFrame": plugin.last_frame,
            "defaultLastFrame": plugin.default_last_frame,
            "baseOverlay": "null" if plugin.base_overlay is None else "?",
            "useOverlay": str(stack_labeler.use_overlay).lower(),
            "stackSize": imp.stack_size(),
            "isHyperStack": str(imp.is_hyperstack()).lower(),
            "nFrames": imp.n_frames,
            "nSlices": imp.n_slices}


#: The `roi=x,y,w,h` states of the `seed` group, parsed back off the reference's own `state`
#: column rather than mirrored as a second list — the recipe mirror is `SPECIMENS` and one
#: mirror per file is enough.
def _seed_roi(state: str):
    if state == "roi=none":
        return None
    return tuple(int(v) for v in state.split("=", 1)[1].split(","))


#: `tools/stack_labeler_reference.js`'s `MACRO_CASES` and `LISTENER_CASES` options strings,
#: mirrored. The oracle writes the case *index* into `state` rather than the string, because
#: an options string with a `|` in it would collide with the state separator; this is the
#: other half of that join and `compare` checks the lengths agree.
MACRO_OPTIONS = [
    " format=0000 starting=3 interval=2 x=1 y=2 font=9 text=[hi] range=2-5 ",
    " interval=0 starting=0 ",
    " format=[00:00] interval=0 ",
    " slice=3 interval=1 ",
    " range=2-9 interval=1 ",
]

LISTENER_OPTIONS = [
    " format=0 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-17 ",
    " format=0 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-16 ",
    " format=0000 starting=1 interval=1 x=5 y=20 font=18 text=[] range=1-17 ",
    " format=[00:00] starting=0 interval=90 x=5 y=20 font=18 text=[s] range=1-17 ",
    " format=[00:00:00] starting=0 interval=3600 x=5 y=20 font=18 text=[] range=1-17 ",
    " format=Text starting=0 interval=1 x=5 y=20 font=18 text=[hello] range=1-17 ",
    " format=Label starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-17 ",
    " format=0 starting=0 interval=0.25 x=5 y=20 font=18 text=[] range=1-17 ",
    " format=0 starting=0 interval=1 x=5 y=4 font=18 text=[] range=1-17 ",
    " format=0 starting=0 interval=1 x=5 y=20 font=7 text=[] range=1-17 ",
    " format=0000 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-120 ",
    " format=0000 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-1000 ",
    " format=0 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-4 ",
    " format=0 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-5 ",
    " format=0 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-17 use ",
    " format=0 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-6 ",
    " format=0 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-10 ",
    " format=0 starting=abc interval=xyz x=5 y=20 font=18 text=[] range=1-17 ",
    " format=0 starting=-125 interval=1 x=5 y=20 font=18 text=[] range=1-17 ",
]

#: The six seeded statics `macroarm` sets before each drive, so an arm that did not run shows
#: as the value surviving. Mirrored from the oracle's own block.
MACRO_SEED = {"format": 3, "decimal_places": 2, "interval": 7.5, "text": "seeded",
              "start": 99.0, "use_overlay": True, "use_text_tool_font": True}


def _drive_dialog(row: dict[str, str]) -> dict:
    """`show_dialog(imp, "Label", None)` under macro options, for all three dialog groups.

    The drive is one method and the three groups differ only in what they set first and what
    they read back, which is the shape the oracle has: `seed` puts a selection on the image,
    `macroarm` forces `IJ.macroRunning` and seeds six statics, `listener` does neither.

    **The refusal is inside this call and it does not come out of it**, which is ij1's own
    arrangement and not a divergence: `GenericDialog.finalizeRecording:1581-1586` catches
    whatever a `DialogListener` throws, beeps and logs it, *"deliberately, because a modal
    dialog covering the input is worse than a logged error"*
    (`generic_dialog.notify_listeners`). So `show_dialog` **returns** here exactly as ij1's
    does, with the same flags and the same seven statics written, and the refusal is an entry
    in `IJ.logs` rather than an exception.

    `refused` is recorded for `tests/test_stack_labeler.py`, which asserts it; `compare` does
    not grade it, because the reference has no cell for a refusal ij1 never makes.
    """
    on_path()
    import threading

    from pyfiji.ij1 import macro, stack_labeler, window_manager
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.roi import Roi

    group = row["group"]
    _reset(stack_labeler)
    # The oracle removes `.label.format` in a `finally` so that a case which never reaches
    # `:164` reads `null` rather than the previous case's answer; `prefs.set` is a session
    # table here, so dropping the entry is the same isolation.
    from pyfiji.ij1 import prefs as _prefs

    _prefs._session.pop(_prefs.LABEL_FORMAT.name, None)
    imp = _image(row["specimen"])
    if group == "seed":
        roi = _seed_roi(row["state"])
        if roi is not None:
            imp.roi = Roi(*roi)
        options = "format=0 text=[]"
        running = False
    elif group == "macroarm":
        parts = dict(p.split("=") for p in row["state"].split("|"))
        running = parts["running"] == "true"
        options = MACRO_OPTIONS[int(parts["opt"])]
        stack_labeler.set_label_format(MACRO_SEED["format"])
        stack_labeler.decimal_places = MACRO_SEED["decimal_places"]
        stack_labeler.interval = MACRO_SEED["interval"]
        stack_labeler.text = MACRO_SEED["text"]
        stack_labeler.start = MACRO_SEED["start"]
        stack_labeler.use_overlay = MACRO_SEED["use_overlay"]
        stack_labeler.use_text_tool_font = MACRO_SEED["use_text_tool_font"]
    else:
        options = LISTENER_OPTIONS[int(row["state"].split("=")[1])]
        running = False

    saved_name = threading.current_thread().name
    saved_running = IJ.macro_running
    logs_before = len(IJ.logs)
    threading.current_thread().name = "Run$_stack_labeler"
    macro.set_options(options)
    IJ.set_macro_running(running)
    window_manager.WindowManager.set_temp_current_image(imp)
    plugin = stack_labeler.StackLabeler()
    try:
        plugin.setup("", imp)
        returned = plugin.show_dialog(imp, "Label", None)
    finally:
        options_after = macro.get_options()
        window_manager.WindowManager.set_temp_current_image(None)
        macro.set_options(None)
        IJ.set_macro_running(saved_running)
        threading.current_thread().name = saved_name
    logged = IJ.logs[logs_before:]
    del IJ.logs[logs_before:]
    answers = {"outcome": "OK",
               "refused": any("getStringWidth" in line for line in logged),
               "return": returned,
               "macroRunning": str(running).lower(),
               "options.after": _sq(options_after),
               "firstFrame": plugin.first_frame,
               "lastFrame": plugin.last_frame,
               "font.name": "null" if plugin.font is None else plugin.font[0],
               "font.size": "null" if plugin.font is None else plugin.font[2],
               "font.style": "null" if plugin.font is None else plugin.font[1],
               "prefs.labelFormat": _label_format_property(),
               "maxWidth": plugin.max_width,
               "fieldWidth": plugin.field_width,
               "ipRoi": _ip_roi(imp)}
    # `:158` through `:164` are one straight line with no branch in them, so a font size the
    # atlas has no row for takes all three of the method's tail cells with it -- the same
    # gate the `width` group's 7 px cases carry, reached from the other direction.
    # `LISTENER_OPTIONS[9]` is ` font=7 `, which is the only option string that asks for one.
    if plugin.font is not None and plugin.font[2] in GATED_SIZES:
        answers["gated_fields"] = dict.fromkeys(
            ("maxWidth", "fieldWidth", "prefs.labelFormat"), GATED_SIZES[plugin.font[2]])
    answers.update(_statics(stack_labeler))
    _reset(stack_labeler)
    return answers


def _label_format_property() -> str:
    """`Prefs.ijPrefs.getProperty(".label.format")` — the **raw property**, as a string.

    The oracle reads the property and not `Prefs.get`, so a key `dialogItemChanged:164`
    never reached comes back `null` rather than as the default. `prefs.set` is the only
    writer PyFiji has and ADR 0011 keeps it out of the file, so the session table is the
    whole of it; `Prefs.java:240`'s `Integer.toString` is why this is `str(int)` and not
    `repr(float)`.
    """
    from pyfiji.ij1 import prefs

    value = prefs._session.get(prefs.LABEL_FORMAT.name)
    return "null" if value is None else str(int(value))


def _ip_roi(imp) -> str:
    """`showDialog:51`'s `ip.getRoi()`, through the module's own door.

    `stack_labeler._processor_roi` and not a second computation here: ij1's rectangle is
    **clipped to the image** where the selection's bounds are not, and a survey that spelled
    the clip itself would agree with the port by construction rather than by measurement.
    The reference's `roi=1,2,20,90` case is where that would have hidden — bounds `1,2,20,90`
    against a clip rectangle of `1,2,20,62`, which moves `fontSize` by a whole clamp.
    """
    from pyfiji.ij1 import stack_labeler

    return ",".join(str(v) for v in stack_labeler._processor_roi(imp))


def _drive_range(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import generic_dialog, macro, stack_labeler

    text = row["state"].split("=", 1)[1][1:-1]
    macro.set_options(None)
    gd = generic_dialog.GenericDialog("Label Stacks")
    gd.add_string_field("Range:", text)
    gd.reset_counters()
    plugin = stack_labeler.StackLabeler()
    try:
        result = plugin.get_range(gd, 1, 17)
    except IndexError:
        return {"outcome": "RAISED", "exception": "java.lang.ArrayIndexOutOfBoundsException"}
    return {"outcome": "OK", "result0": result[0], "result1": result[1]}


def _parse_state(state: str) -> dict[str, str]:
    return dict(p.split("=", 1) for p in state.split("|"))


def _drive_strings(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import stack_labeler

    parts = _parse_state(row["state"])
    _reset(stack_labeler)
    imp = _image(row["specimen"])
    plugin = stack_labeler.StackLabeler()
    plugin.setup("", imp)
    stack_labeler.start = float(parts["st"])
    stack_labeler.decimal_places = int(parts["dp"])
    stack_labeler.text = parts["tx"][1:-1]
    plugin.first_frame = int(parts["ff"])
    plugin.field_width = int(parts["fw"])
    value = plugin.get_string(int(parts["i"]), float(parts["iv"]), int(parts["fmt"]))
    _reset(stack_labeler)
    return {"outcome": "OK", "string": _sq(value), "length": str(len(value))}


def _drive_pad(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import stack_labeler

    plugin = stack_labeler.StackLabeler()
    parts = _parse_state(row["state"])
    if row["door"] == "pad":
        return {"outcome": "OK", "string": _sq(plugin.pad(int(parts["n"])))}
    plugin.field_width = int(parts["fw"])
    return {"outcome": "OK", "string": _sq(plugin.zero_fill(int(parts["n"])))}


def _drive_index(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import stack_labeler

    _reset(stack_labeler)
    imp = _image(row["specimen"])
    plugin = stack_labeler.StackLabeler()
    plugin.setup("", imp)
    n = int(row["state"].split("=")[1])
    position = "-"
    if imp.is_hyperstack():
        c, z, t = imp.position_from_index(n + 1)
        position = f"{c},{z},{t}"
    return {"outcome": "OK",
            "updateIndex": plugin.update_index(n),
            "isHyperStack": str(imp.is_hyperstack()).lower(),
            "position": position}


def _drive_label(row: dict[str, str]) -> dict:
    on_path()
    import numpy as np

    from pyfiji.ij1 import image_stack, stack_labeler
    from pyfiji.ij1.image_plus import GRAY8, ImagePlus

    raw = row["state"].split("=", 1)[1][1:-1]
    text = None if raw == "null" else raw.replace("\\n", "\n")
    imp = ImagePlus("label", np.zeros((1, 1, 1, 8, 8), dtype=np.uint8), GRAY8)
    stack = image_stack.stack_of(imp)
    stack.set_slice_label(text, 1)
    _reset(stack_labeler)
    plugin = stack_labeler.StackLabeler()
    plugin.setup("", imp)
    stack_labeler.set_label_format(stack_labeler.LABEL)
    answers = {"outcome": "OK",
               "short": _sq(stack.get_short_slice_label(1)),
               "getString0": _sq(plugin.get_string(0, 1.0, stack_labeler.LABEL)),
               "getString1": _sq(plugin.get_string(1, 1.0, stack_labeler.LABEL))}
    _reset(stack_labeler)
    return answers


# --------------------------------------------------------------------- the diff
def unescape(value: str) -> str:
    return value.replace("\\t", "\t").replace("\\n", "\n")


def agrees(want: str, got) -> bool:
    """Whether PyFiji's answer is ij1's, with `Double.toString` **parsed** rather than
    matched.

    The reference writes every `double` through `Double.toString`, which is the shortest
    decimal that round-trips — and Python's `repr` is a different shortest decimal for the
    same 64 bits (`1.0E7` against `10000000.0`). So a numeric cell is compared as a number
    and a string cell as a string, and which it is depends on what PyFiji put there: a label
    is a `str`, a `start` is a `float`.
    """
    if got is MISSING:
        return False
    if isinstance(got, str):
        return got == want
    try:
        target = float(want)
    except ValueError:
        return False
    value = float(got)
    if math.isnan(target) or math.isnan(value):
        return math.isnan(target) and math.isnan(value)
    return value == target


def compare() -> int:
    """Diff PyFiji against every recorded cell, and say which field moved."""
    on_path()
    rows = read_reference()
    env = read_env()

    # The join, and it fails before a single answer is diffed: the specimen recipes and the
    # two options lists are mirrored between two files and nothing else ties them together.
    for row in rows:
        name = row["specimen"]
        if name == "-":
            continue
        if name not in SPECIMENS:
            print(f"specimen {name} is in the reference and not in this file — the recipe "
                  f"mirror is broken", file=sys.stderr)
            return 1
        w, h, n, depth, _c, _z, _t = SPECIMENS[name]
        mine = (str(w), str(h), str(n), str(depth))
        theirs = (row["w"], row["h"], row["n"], row["depth"])
        if mine != theirs:
            print(f"specimen {name}: this file says {mine}, the reference measured "
                  f"{theirs} — the join is broken", file=sys.stderr)
            return 1
    for label, mirrored in (("macroCases", MACRO_OPTIONS),
                            ("listenerCases", LISTENER_OPTIONS)):
        if env.get(label) != str(len(mirrored)):
            print(f"{label}: the oracle drove {env.get(label)} and this file mirrors "
                  f"{len(mirrored)} options strings — the mirror is broken", file=sys.stderr)
            return 1

    counts: dict[str, int] = {}
    gated: dict[str, int] = {}
    reasons: dict[str, int] = {}
    differ = []
    for row in rows:
        counts[row["group"]] = counts.get(row["group"], 0) + 1
        answers = case_answers(row)
        # Three levels, widest first: a whole group, then the fields of *this case* a drive
        # declared it could not answer, then a field gated for every case of its group. The
        # middle one arrived with #571 and is what lets `listener` `opt=9` be graded on the
        # fifteen fields it answers and held on the three it cannot — where a case-wide gate
        # would have thrown away eighteen agreements to hide three absences.
        reason = (answers.get("gated")
                  or answers.get("gated_fields", {}).get(row["field"])
                  or GATED_FIELDS.get(f'{row["group"]}.{row["field"]}'))
        if reason:
            gated[row["group"]] = gated.get(row["group"], 0) + 1
            reasons[reason] = reasons.get(reason, 0) + 1
            continue
        if answers["outcome"] != row["outcome"]:
            differ.append((row, f"outcome {answers['outcome']}", row["outcome"]))
            continue
        if row["outcome"] not in ("OK", "RAISED"):
            continue
        got = answers.get(row["field"], MISSING)
        if agrees(unescape(row["value"]), got):
            continue
        differ.append((row, got, unescape(row["value"])))

    total = len(rows)
    compared = total - sum(gated.values())
    print(f"{total} reference cells over {len(_CASES)} cases: {compared} compared, "
          f"{compared - len(differ)} agree, {len(differ)} disagree, "
          f"{sum(gated.values())} gated")
    for reason in sorted(reasons):
        print(f"    gated on {reason}: {reasons[reason]} cell(s)")
    for group in sorted(counts):
        bad = sum(1 for r, _g, _w in differ if r["group"] == group)
        note = f", {gated[group]} gated" if group in gated else ""
        print(f"    {group:10s} {counts[group]:5d} cells, {bad} disagree{note}")
    for r, got, want in differ[:30]:
        print(f'  {r["group"]:9s} {r["specimen"]:7s} {r["door"]:18s} {r["state"][:34]:34s} '
              f'{r["field"]}: want {want!r} got {got!r}')
    if len(differ) > 30:
        print(f"  ... and {len(differ) - 30} more")
    return 1 if differ else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--measure", action="store_true",
                    help="run tools/stack_labeler_reference.js under jjs")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the recorded reference, cell by cell")
    args = ap.parse_args(argv)
    if args.measure:
        return measure()
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
