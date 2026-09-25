"""Compare PyFiji's `Image ▸ Stacks ▸ Tools  ▸ Reduce...` against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/stack_reducer_survey.py --write-synth
    .venv/Scripts/python.exe tools/stack_reducer_survey.py --measure
    .venv/Scripts/python.exe tools/stack_reducer_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is the shape `writer_survey` gave the
pair: an unattended session cannot type a `jjs` command line, and the same measurement behind
a tool's flag can. Findings in `docs/wayfinder/stack-reducer-rows.md`
([#390](https://github.com/aseeber/PyFiji/issues/390)).

WHAT A CASE IS, AND WHAT IS GRADED
==================================

A case is a **door**, a specimen, a reduction factor, an axis and — for the row — a macro
options string. Three doors: `reduceStack` and `reduceHyperstack`, both public and driven
straight, and `run`, which is the click and reaches the dialog.

What the reference records is the image the call left behind: the stack size, the CZT triple,
the slice labels, one probe per output slice, an md5 of every plane, the whole calibration,
`Calibration.scaled()`, the title, the current slice, the Log and the sequence of
`IJ.showProgress` fractions — plus `factor.after`, the `private static int` a click leaves in
the class. Thirteen cells a case, 43 cases.

**Nothing is gated.** Every cell is an agreement and none is excused. The one column that is
*not* graded is `note`, which carries the Java exception text for the two cases that raise on
purpose: `java.lang.ArithmeticException: / by zero` has no Python spelling, and `outcome`
already says a case raised. `stack_combiner_survey` keeps its `note` out of `ANSWERS` for the
same reason.

THE ORDER OF THE CASES IS PART OF THE MEASUREMENT
=================================================

`StackReducer.factor` is a `private static int` (`:11`) and nothing resets it between clicks,
so `memory2` — which carries **no `reduction=` key at all** — reduces by whatever `memory1`
left behind. The oracle never resets it either; that is what makes the pair a reading rather
than an assumption.

So this side cannot answer one case in isolation, and `all_answers` is the shape that follows:
one ordered pass over the reference, `stack_reducer.reset()` once at the front and never
again, memoised so `--compare` and `tests/test_stack_reducer.py`'s per-case parametrisation
read the *same* pass. A survey that reset the static per case would agree with itself on both
halves of the pair and measure nothing.

THE LOG COLUMN IS `lastErrorMessage`, AND THAT IS NOT A CONVENIENCE
===================================================================

ij1 with no `ImageJ` instance sends `IJ.error` to stdout through
`showMessage(title2, msg)`'s `else System.out.println(msg)` (`IJ.java:816-817`) — the
**message**, never the title. `IJ.java:844`'s `lastErrorMessage = msg` stores exactly that
string, one statement earlier, for both shapes of the call: the one-argument overload passes
`null` for the title so `title2` is `"ImageJ"` and `msg` is the sentence, and `noImage`
passes both.

`ij1/ij.py` keeps the same field, so `IJ.last_error_message` is the one channel here whose
contents are the string ij1 printed. `IJ.logs` is PyFiji's own accumulating channel and
carries a `<<error>>` prefix and, for the two-argument form, the title as well — comparable
only through a transcription of `showMessage`, which would be a second spelling of `:844`.
It is a single slot, so `case_answers` refuses a case that logged twice rather than quietly
reporting the last one.
"""
from __future__ import annotations

import argparse
import csv
import functools
import hashlib
import pathlib
import subprocess
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "stack-reducer-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "stack-reducer-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "stack-reducer-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "stack_reducer_reference.js"

MISSING = "<absent>"

#: `PrintWriter.println`'s separator on the desktop the reference was taken on, which
#: `env.line.separator` carries and `--compare` checks before it grades a cell.
CRLF = "\r\n"

# --------------------------------------------------------------------- the specimens
#
# Mirrored, not shared: `tools/stack_reducer_reference.js` spells the same arithmetic in
# JavaScript and builds its own `ImageProcessor`s from it. `env.pixels.<name>` is the
# assertion that the two rules agree, diffed by `mirror_check` before a single graded cell —
# #429's rule, and the only assertion in this tool that is about the instrument rather than
# about the row.
#
# **Every recipe's `(0,0)` pixel is a function of the flat slice index alone**, so the
# `probes` column reads back as the list of source slices a reduction kept.

SPECIMENS: dict[str, dict] = {
    "s8": {"kind": "8", "w": 5, "h": 4, "c": 1, "z": 7, "t": 1},
    "s16": {"kind": "16", "w": 4, "h": 3, "c": 1, "z": 6, "t": 1},
    "f32": {"kind": "32", "w": 4, "h": 3, "c": 1, "z": 5, "t": 1},
    "srgb": {"kind": "rgb", "w": 4, "h": 3, "c": 1, "z": 4, "t": 1},
    "cal8": {"kind": "8", "w": 5, "h": 4, "c": 1, "z": 6, "t": 1,
             "cal": {"pw": 0.5, "ph": 0.5, "pd": 2.0, "unit": "micron"}},
    "tcal8": {"kind": "8", "w": 5, "h": 4, "c": 1, "z": 1, "t": 6,
              "cal": {"fi": 0.5, "tu": "sec"}},
    "one8": {"kind": "8", "w": 5, "h": 4, "c": 1, "z": 1, "t": 1},
    "hz": {"kind": "8", "w": 5, "h": 4, "c": 2, "z": 5, "t": 1},
    "ht": {"kind": "8", "w": 5, "h": 4, "c": 2, "z": 1, "t": 5},
    "hzt": {"kind": "8", "w": 5, "h": 4, "c": 2, "z": 3, "t": 4},
    "hzt16": {"kind": "16", "w": 4, "h": 3, "c": 3, "z": 4, "t": 3},
    "hcal": {"kind": "8", "w": 5, "h": 4, "c": 2, "z": 3, "t": 4,
             "cal": {"pw": 0.5, "ph": 0.5, "pd": 2.0, "unit": "micron",
                     "fi": 0.5, "tu": "sec"}},
    "hcomp": {"kind": "8", "w": 5, "h": 4, "c": 3, "z": 1, "t": 1, "composite": True},
}

SPECIMEN_ORDER = ("s8", "s16", "f32", "srgb", "cal8", "tcal8", "one8",
                  "hz", "ht", "hzt", "hzt16", "hcal", "hcomp")

#: The columns `--compare` grades, in the order the reference writes them. `case`, `door`,
#: `specimen`, `factor`, `reduce.slices` and `options` are the key and are not graded — they
#: are what the case *is*. `note` is the Java exception text and has no Python spelling.
ANSWERS = ("outcome", "size", "dims", "labels", "probes", "pixels", "cal", "scaled",
           "progress", "title", "current", "log", "factor.after")


def plane_count(spec: dict) -> int:
    return spec["c"] * spec["z"] * spec["t"]


def value_at(kind: str, x: int, y: int, idx: int):
    """One pixel of one plane — the oracle's `valueAt`, character for character."""
    if kind == "8":
        return (x * 3 + y * 5 + idx * 17) % 251
    if kind == "16":
        return (x * 7 + y * 11 + idx * 1009) % 4001
    if kind == "32":
        return x * 0.25 + y * 0.5 + idx * 3.5
    return ((x * 31 + idx * 5) & 0xFF, (y * 41 + idx * 9) & 0xFF,
            ((x + y) * 17 + idx * 13) & 0xFF)


def build(name: str) -> np.ndarray:
    """One specimen as a `(planes, h, w)` array in the dtype `ImagePlus.from_array` wants."""
    spec = SPECIMENS[name]
    w, h, n = spec["w"], spec["h"], plane_count(spec)
    dtype = {"8": np.uint8, "16": np.uint16, "32": np.float32, "rgb": np.uint32}[spec["kind"]]
    out = np.zeros((n, h, w), dtype=dtype)
    for idx in range(n):
        for y in range(h):
            for x in range(w):
                v = value_at(spec["kind"], x, y, idx)
                if spec["kind"] == "rgb":
                    out[idx, y, x] = (v[0] << 16) | (v[1] << 8) | v[2]
                else:
                    out[idx, y, x] = v
    return out


def value_spelling(kind: str, v) -> str:
    """One value, spelled so two languages can agree on the string without agreeing on
    bytes — the oracle's `valueSpelling`."""
    _on_path()
    from pyfiji.ij1.image_plus import java_double_string

    if kind == "rgb":
        return f"{v[0]},{v[1]},{v[2]}"
    if kind == "32":
        return java_double_string(float(np.float32(v)))
    return str(int(v))


def digest(name: str) -> str:
    """`env.pixels.<name>`, spelled exactly as `specimenDigest` in the oracle spells it."""
    spec = SPECIMENS[name]
    parts = []
    for idx in range(plane_count(spec)):
        for y in range(spec["h"]):
            for x in range(spec["w"]):
                parts.append(value_spelling(spec["kind"], value_at(spec["kind"], x, y, idx)))
    return hashlib.md5(";".join(parts).encode("utf-8")).hexdigest()


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads the files — both sides build from the rule — so this is a
    **listing**, and its job is to make a rule edit visible as a changed digest before the
    jjs step runs rather than after it. `line_graph_survey.write_synth`'s wording and its
    reason.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        spec = SPECIMENS[name]
        np.save(SYNTH / f"{name}.npy", build(name))
        kind = "rgb" if spec["kind"] == "rgb" else f"{spec['kind']}-bit"
        print(f"{name:6s} {spec['w']}x{spec['h']} "
              f"c{spec['c']}z{spec['z']}t{spec['t']:<2d} {kind:>6s}  {digest(name)}")
    print(f"\n{len(SPECIMENS)} specimens under {SYNTH}")
    return 0


# --------------------------------------------------------------------- the cases
#
# Keyed by name, so there is no `join_keys` site to declare — `xy_coordinates_survey.CASES`'
# shape. The order is the reference's own and is load-bearing; see the module docstring.

def _case(door, specimen, factor=None, reduce_slices=None, options=None) -> dict:
    return {"door": door, "specimen": specimen, "factor": factor,
            "reduce_slices": reduce_slices, "options": options}


CASES: dict[str, dict] = {
    # -- reduceStack ------------------------------------------------------------
    "s8.f2": _case("stack", "s8", 2),
    "s8.f3": _case("stack", "s8", 3),
    "s8.f1": _case("stack", "s8", 1),
    "s8.f7": _case("stack", "s8", 7),
    "s8.f10": _case("stack", "s8", 10),
    "s16.f2": _case("stack", "s16", 2),
    "s16.f3": _case("stack", "s16", 3),
    "f32.f2": _case("stack", "f32", 2),
    "srgb.f2": _case("stack", "srgb", 2),
    "cal8.f2": _case("stack", "cal8", 2),
    "cal8.f3": _case("stack", "cal8", 3),
    "tcal8.f2": _case("stack", "tcal8", 2),
    "one8.f2": _case("stack", "one8", 2),
    # -- reduceHyperstack -------------------------------------------------------
    "hzt.z2": _case("hyper", "hzt", 2, True),
    "hzt.t2": _case("hyper", "hzt", 2, False),
    "hzt.z3": _case("hyper", "hzt", 3, True),
    "hzt.t3": _case("hyper", "hzt", 3, False),
    "hzt.z1": _case("hyper", "hzt", 1, True),
    "hzt.t5": _case("hyper", "hzt", 5, False),
    "hzt16.z2": _case("hyper", "hzt16", 2, True),
    "hzt16.t2": _case("hyper", "hzt16", 2, False),
    "hz.z2": _case("hyper", "hz", 2, True),
    "ht.t2": _case("hyper", "ht", 2, False),
    "hcal.z2": _case("hyper", "hcal", 2, True),
    "hcal.t2": _case("hyper", "hcal", 2, False),
    "hzt.f0z": _case("hyper", "hzt", 0, True),
    "hzt.f0t": _case("hyper", "hzt", 0, False),
    "s8.hyper2": _case("hyper", "s8", 2, True),
    # -- run, the row -----------------------------------------------------------
    "run.s8": _case("run", "s8", options="reduction=2"),
    "run.s8f3": _case("run", "s8", options="reduction=3"),
    "run.cal8": _case("run", "cal8", options="reduction=2"),
    "run.tcal8": _case("run", "tcal8", options="reduction=2"),
    "run.hzt.t": _case("run", "hzt", options="reduction=2"),
    "run.hzt.z": _case("run", "hzt", options="reduction=2 reduce"),
    "run.hz": _case("run", "hz", options="reduction=2"),
    "run.ht": _case("run", "ht", options="reduction=2"),
    "run.hcal.t": _case("run", "hcal", options="reduction=2"),
    "run.hcal.z": _case("run", "hcal", options="reduction=2 reduce"),
    "run.hzt.nan": _case("run", "hzt", options="reduction=abc reduce"),
    "run.one8": _case("run", "one8", options="reduction=2"),
    "run.hcomp": _case("run", "hcomp", options="reduction=2"),
    "run.noimage": _case("run.noimage", "s8", options="reduction=2"),
    "memory1": _case("run", "s16", options="reduction=3"),
    "memory2": _case("run", "s16", options="suppress"),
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
    on to `--compare` against a table with a hole in it and report the hole as agreement.
    `rows.threw` is the tell — and it is **not** `cases.threw`, which counts the two calls
    that raise on purpose and is a finding rather than a failure.

    `windows.open` and `threads.timed.out` are the other two: a non-zero in either means a
    modal dialog reached somebody's desktop, which is the one thing this instrument is built
    not to do. There is deliberately no check on the *constructed* window count — see the
    comment at that count in the oracle; it is the garbage collector's number, measured at 12,
    9, 11 and 6 on four runs of one script.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`.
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
    if env.get("threads.timed.out") != "0":
        print(f"the oracle timed out on {env.get('threads.timed.out')} case(s), which means "
              f"a thread was sitting in a modal setVisible(true)", file=sys.stderr)
        return 1
    if env.get("windows.open") != "0" or env.get("frames.up") != "0":
        print(f"the oracle left {env.get('windows.open')} window(s) showing and "
              f"{env.get('frames.up')} AWT frame(s) — the macro arm of GenericDialog was not "
              f"taken", file=sys.stderr)
        return 1
    if env.get("prefs.loaded") != "false" or env.get("prefs.keysBefore") != "0":
        print(f"the oracle loaded preferences ({env.get('prefs.keysBefore')} key(s) before, "
              f"{env.get('prefs.keysAfter')} after) — it measured this machine, not ij1",
              file=sys.stderr)
        return 1
    reference = read_reference()
    bad = [r["case"] for r in reference if r["outcome"] not in ("OK", "THREW")]
    if bad or len(reference) != len(CASES):
        print(f"{len(reference)} of {len(CASES)} case(s) recorded, "
              f"{len(bad)} neither OK nor THREW: {', '.join(bad) or '-'}", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('cases.threw')} raised on purpose, "
          f"0 showing, separator={env.get('line.separator')!r}, "
          f"encoding={env.get('file.encoding')}, "
          f"factor.static.initial={env.get('factor.static.initial')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def _on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


on_path = _on_path


def _reset() -> None:
    """Every singleton a drive touches, back to where it started — **except the static**.

    `stack_reducer._factor` is `StackReducer.java:11`'s `private static int factor` and the
    oracle never resets it between cases, so neither does this. `all_answers` resets it once
    at the head of the pass, which is the only place ij1's JVM had one too.

    **`prefs.reset()` and no `load`** — #89's rule: `prefs.load(None)` runs ij1's own search
    and finds the install's real `IJ_Prefs.txt`. The oracle records `prefs.keysBefore` and
    `prefs.keysAfter` so the pair is checkable, and `--measure` refuses a run that moved them.
    """
    _on_path()
    from pyfiji.ij1 import macro, prefs
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    WindowManager.reset()
    prefs.reset()
    macro.reset()
    IJ.logs.clear()
    IJ.progress.clear()
    IJ.last_error_message = None


def image(name: str):
    """The specimen as an `ImagePlus`, with its dimensions, labels and calibration.

    The labels are real so that a surviving slice's label is a reading rather than an
    absence, which is `reduceStack:63`'s and `reduceHyperstack:94`'s whole `getSliceLabel`
    call. They are written onto `ImagePlus.slice_labels`, which is the field
    `image_stack.stack_of` reads them off (`image_stack.py:991`) — the same bridge
    `set_stack` writes back through.
    """
    _on_path()
    from pyfiji.ij1 import composite_image
    from pyfiji.ij1.image_plus import ImagePlus

    spec = SPECIMENS[name]
    imp = ImagePlus.from_array(name, build(name))
    imp.set_dimensions(spec["c"], spec["z"], spec["t"])
    imp.slice_labels = [f"src-{i + 1}" for i in range(plane_count(spec))]
    cal = imp.calibration
    for key, attr in (("pw", "pixel_width"), ("ph", "pixel_height"),
                      ("pd", "pixel_depth"), ("fi", "frame_interval")):
        if key in spec.get("cal", {}):
            setattr(cal, attr, spec["cal"][key])
    if "unit" in spec.get("cal", {}):
        cal.set_unit(spec["cal"]["unit"])
    if "tu" in spec.get("cal", {}):
        cal.set_time_unit(spec["cal"]["tu"])
    if spec.get("composite"):
        # `new CompositeImage(imp, CompositeImage.COMPOSITE)`, which is the only way
        # `ImagePlus.isComposite()` can answer true and therefore the only way `run:20`'s
        # second refusal is reachable.
        imp = composite_image.wrap(imp, composite_image.COMPOSITE)
    imp.set_slice(1)
    return imp


def _probes(imp) -> str:
    """`probes` — one `(0,0)` per output slice, in slice order, spelled as the oracle spells
    it: the raw index for 8- and 16-bit, `Double.toString` of `getPixelValue` for 32-bit, and
    the packed RGB masked to 24 bits."""
    _on_path()
    from pyfiji.ij1 import image_stack
    from pyfiji.ij1.image_plus import java_double_string

    stack = image_stack.stack_of(imp)
    bits = imp.bit_depth()
    out = []
    for i in range(1, stack.size() + 1):
        pixels = stack.get_pixels(i)
        if bits == 24:
            out.append(f"{i}={int(pixels[0, 0]) & 0xFFFFFF}")
        elif bits == 32:
            out.append(f"{i}={java_double_string(float(pixels[0, 0]))}")
        else:
            out.append(f"{i}={int(pixels[0, 0])}")
    return " ".join(out)


def _pixels(imp) -> str:
    """`pixels` — an md5 over every plane the image now holds, in slice order."""
    _on_path()
    from pyfiji.ij1 import image_stack
    from pyfiji.ij1.image_plus import java_double_string

    stack = image_stack.stack_of(imp)
    bits = imp.bit_depth()
    parts = []
    for i in range(1, stack.size() + 1):
        plane = stack.get_pixels(i)
        for y in range(plane.shape[0]):
            for x in range(plane.shape[1]):
                if bits == 24:
                    parts.append(str(int(plane[y, x]) & 0xFFFFFF))
                elif bits == 32:
                    parts.append(java_double_string(float(plane[y, x])))
                else:
                    parts.append(str(int(plane[y, x])))
    return hashlib.md5(";".join(parts).encode("utf-8")).hexdigest()


def _labels(imp) -> str:
    _on_path()
    from pyfiji.ij1 import image_stack

    stack = image_stack.stack_of(imp)
    return "|".join("null" if stack.get_slice_label(i) is None
                    else str(stack.get_slice_label(i))
                    for i in range(1, stack.size() + 1))


def _cal(imp) -> str:
    _on_path()
    from pyfiji.ij1.image_plus import java_double_string

    cal = imp.calibration
    return ",".join([java_double_string(cal.pixel_width),
                     java_double_string(cal.pixel_height),
                     java_double_string(cal.pixel_depth),
                     cal.get_unit(),
                     java_double_string(cal.frame_interval),
                     cal.get_time_unit()])


def _progress_text(calls) -> str:
    """The `IJ.showProgress` sequence, spelled as the oracle's `ProgressBar` subclass spells
    it: `java.util.ArrayList.toString` over `Double.toString` of each fraction.

    Both sides funnel `showProgress(int,int)` into the same fraction before recording — ij1
    at `ProgressBar.java:118-126`, PyFiji at `ij1/ij.py:581-607` — so this is one flat list
    on both and the index pair is not a second spelling.
    """
    _on_path()
    from pyfiji.ij1.image_plus import java_double_string

    return "[" + ", ".join(java_double_string(v) for v in calls) + "]"


def _cell(value: str) -> str:
    """One TSV cell, escaped as the oracle escapes it."""
    if value == "":
        return "<empty>"
    return value.replace("\t", "\\t").replace("\r", "\\r").replace("\n", "\\n")


def case_answers(name: str, case: dict) -> dict[str, str]:
    """PyFiji's whole answer for one case, keyed the way the reference's columns are.

    **Not for calling on its own** unless the pass before it has run: see the module
    docstring on `StackReducer.factor`. `all_answers` is the door.
    """
    _on_path()
    from pyfiji.ij1 import macro, stack_reducer
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    _reset()
    imp = image(case["specimen"])
    row = {"outcome": "OK"}
    try:
        if case["door"] == "stack":
            stack_reducer.StackReducer().reduce_stack(imp, case["factor"])
        elif case["door"] == "hyper":
            stack_reducer.StackReducer().reduce_hyperstack(
                imp, case["factor"], case["reduce_slices"])
        else:
            if case["door"] != "run.noimage":
                WindowManager.set_temp_current_image(imp)
            macro.set_options(case["options"])
            stack_reducer.StackReducer().run("")
    except Exception as e:                                          # noqa: BLE001
        row["outcome"] = "THREW"
        row["note"] = f"{type(e).__name__}: {e}"
    finally:
        macro.set_options(None)
        WindowManager.set_temp_current_image(None)
    if len(IJ.logs) > 1:
        raise SystemExit(f"{name}: {len(IJ.logs)} log lines, and `log` is one slot: "
                         f"{IJ.logs!r}")
    row["size"] = str(_stack_size(imp))
    row["dims"] = f"{imp.n_channels},{imp.n_slices},{imp.n_frames}"
    row["labels"] = _labels(imp)
    row["probes"] = _probes(imp)
    row["pixels"] = _pixels(imp)
    row["cal"] = _cal(imp)
    row["scaled"] = "true" if imp.calibration.scaled() else "false"
    row["progress"] = _progress_text(IJ.progress)
    row["title"] = imp.title
    row["current"] = str(imp.current_slice)
    row["log"] = (_cell(IJ.last_error_message + CRLF)
                  if IJ.last_error_message is not None else "<empty>")
    row["factor.after"] = str(stack_reducer._factor)
    return row


def _stack_size(imp) -> int:
    _on_path()
    from pyfiji.ij1 import image_stack

    return image_stack.stack_of(imp).size()


@functools.lru_cache(maxsize=1)
def all_answers() -> dict:
    """One ordered pass over the reference, with the static reset **once** at the front.

    Memoised, so `--compare` and the suite's per-case parametrisation read the same pass
    rather than two — which is the only way `memory2` can be graded at all, and the only way
    a green suite and a green `--compare` cannot disagree about what was asked.
    """
    _on_path()
    from pyfiji.ij1 import stack_reducer

    stack_reducer.reset()
    out = {}
    for row in read_reference():
        name = row["case"]
        out[name] = case_answers(name, CASES[name])
    return out


def grade(reference=None):
    """`(cells, diffs, per_column)` — the comparison, without printing any of it.

    Split out of `compare` so a mutation pass can read the number of cells a one-decision
    change moves **off the shipped derivation** rather than off a scratch script. #195's
    rule, and #338's restatement of it.
    """
    reference = read_reference() if reference is None else reference
    all_answers.cache_clear()
    mine = all_answers()
    cells = 0
    diffs: list[str] = []
    per_column: dict[str, int] = {}
    for row in reference:
        name = row["case"]
        for column in ANSWERS:
            cells += 1
            want = row[column]
            got = mine[name].get(column, MISSING)
            if got == want:
                continue
            per_column[column] = per_column.get(column, 0) + 1
            diffs.append(f"{name:12s} {column:12s} ij1={want!r} pyfiji={got!r}")
    return cells, diffs, per_column


def mirror_check() -> list[str]:
    """The specimens the two sides did **not** build identically, as lines.

    `build` here and `buildSpecimen` there are two spellings of one recipe, and a reference
    that graded only the reducer would report a plane landing one slice over as a
    disagreement about the reducer. The oracle digests each specimen's own values into
    `pixels.<name>`; this digests the same rule the same way.
    """
    env = read_env()
    bad = []
    for name in SPECIMEN_ORDER:
        want = env.get(f"pixels.{name}", MISSING)
        got = digest(name)
        if want != got:
            bad.append(f"{name}: ij1 built {want}, this side built {got}")
    return bad


def compare() -> int:
    """Diff PyFiji against the recorded reference, cell by cell."""
    env = read_env()
    if env.get("line.separator") != "\\r\\n":
        print(f"the reference was taken on a JVM whose line.separator is "
              f"{env.get('line.separator')!r}; this tool passes CRLF", file=sys.stderr)
        return 1
    reference = read_reference()
    mirrored = mirror_check()
    cells, diffs, per_column = grade(reference)
    print(f"{len(SPECIMENS)} specimens, {len(SPECIMENS) - len(mirrored)} built the same "
          f"pixels on both sides")
    for line in mirrored:
        print("  " + line)
    print(f"{cells} cells over {len(reference)} calls: {cells - len(diffs)} agree, "
          f"{len(diffs)} differ, 0 gated")
    if per_column:
        print("  by column: " + ", ".join(f"{k}={v}" for k, v in sorted(per_column.items())))
    for line in diffs[:30]:
        print("  " + line)
    if len(diffs) > 30:
        print(f"  ... and {len(diffs) - 30} more")
    return 1 if diffs or mirrored else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/stack-reducer-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/stack_reducer_reference.js under jjs")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the recorded reference, cell by cell")
    args = ap.parse_args(argv)
    if args.write_synth:
        return write_synth()
    if args.measure:
        return measure()
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
