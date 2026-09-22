"""Compare PyFiji's `Image ▸ Stacks ▸ Tools ▸ Grouped Z Project...` against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/grouped_z_project_survey.py --write-synth
    .venv/Scripts/python.exe tools/grouped_z_project_survey.py --measure
    .venv/Scripts/python.exe tools/grouped_z_project_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is the shape `writer_survey` gave the
pair: an unattended session cannot type a `jjs` command line, and the same measurement behind
a tool's flag can. Findings in `docs/wayfinder/grouped-z-project-rows.md`
([#368](https://github.com/aseeber/PyFiji/issues/368)).

WHAT THIS GRADES THAT `zproject-reference.tsv` CANNOT
====================================================

`Z Project...`'s own reference is eight projections of one imported folder, taken by driving
a **running Fiji** (#35). It measures the arithmetic and it cannot measure this row, for two
reasons that are both structural: it never reaches `doHyperStackProjection`, which is the
only method `GroupedZProjector` calls, and its specimen is 16-bit, so no committed cell of
this engine has ever carried a NaN, an infinity or a negative zero. The `f32` specimen here
is where `MaxIntensity`'s and `MinIntensity`'s float arms are graded for the first time, and
it is what found them wrong — `np.maximum` propagates a NaN that `if (v>f)` skips, and
resolves a `±0.0` tie the other way. See `ij1/z_projector.MaxIntensity`.

NOTHING IS OPENED, BECAUSE `ij.io.Opener` LOADS THE PREFERENCES
==============================================================

#89's rule, and this row is one where it decides a cell rather than being hygiene:
`ZProjector`'s method field is `(int)Prefs.get("zproject.method", AVG_METHOD)` read per
instance, so a side that had loaded a real `IJ_Prefs.txt` would answer a different default
from one that had not. Both sides build every specimen from the **rule** in `value_at`,
`in_md5` is the join, and `prefs.loaded` in the env table is what says the oracle stayed
clean. PyFiji's side resets `prefs` for the same reason.

THE FOUR GROUPS
===============

    statics    the class's whole mutable state — one `private static int` and one
               uninitialised instance field — plus what `new ZProjector(imp)` leaves behind,
               which is the claim `isHyperstack` stays **false** on an object handed a
               hyperstack.
    group      `groupZProject(imp, method, groupSize)` over four specimens, sixteen group
               sizes and all six methods, with the input's dimensions and digest read back
               **after** the call so the restore at `:45` is measured and not assumed.
    dialog     `showDialog(imp)` under macro options: the outcome, the two values it writes,
               and three widget facts nothing downstream reads — including the `Valid
               factors:` message, whose ten-entry cap is a finding with no other observable.
    run        the click path end to end, with `ImagePlus.show()` sent down its
               `setTempCurrentImage` arm so no window is built on either side.

WHY THE `dialog` GROUP CAPTURES A LOCAL ON BOTH SIDES, DIFFERENTLY
==================================================================

`showDialog` builds its dialog as a local and disposes it (`GroupedZProjector.java:62`,
`GenericDialog.java:1510`), so neither side has a field to read. The oracle recovers it from
`java.awt.Window.getWindows()`, AWT's own register; PyFiji has no such register, so this
driver installs a recording subclass of `generic_dialog.GenericDialog` for the length of the
call. Both are *"capture the object the method built"* and neither changes what the method
does — the asymmetry is in the language and not in the measurement, which is
`unsharp_mask_survey`'s `runner` argument with the sides swapped.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import math
import pathlib
import subprocess
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "grouped-z-project-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "grouped-z-project-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "grouped-z-project-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "grouped_z_project_reference.js"

DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32}

#: The oracle's `SPECIMENS`, `[bits, slices, h, w, nc, nz, nt]`.
SPECIMENS: dict[str, list] = {
    "z17": [8, 17, 9, 12, 1, 17, 1],
    "z12": [16, 12, 8, 10, 1, 12, 1],
    "f32": [32, 6, 6, 8, 1, 6, 1],
    "t6": [8, 6, 5, 7, 1, 1, 6],
    "z60": [8, 60, 3, 4, 1, 60, 1],
    "one": [8, 1, 6, 6, 1, 1, 1],
    "hyper": [8, 8, 5, 6, 2, 2, 2],
}
SPECIMEN_ORDER = ("z17", "z12", "f32", "t6", "z60", "one", "hyper")

#: The oracle's `F32_SPECIALS`, keyed `"slice,x,y"` and spelled as raw bits — a NaN payload
#: and a negative zero have no decimal form that survives either language's parser.
F32_SPECIALS = {
    "1,0,0": 0x7FC0DEAD,
    "2,1,0": 0x7F800000,
    "3,2,0": 0xFF800000,
    "4,3,0": 0x80000000,
}

METHOD_NAMES = ("AVG", "MAX", "MIN", "SUM", "SD", "MEDIAN")
METHOD_INDEX = {name: i for i, name in enumerate(METHOD_NAMES)}

MISSING = "<absent>"

#: The one absence this row can reach on a specimen the table carries: a 32-bit input under
#: `AVG_METHOD` goes to `doAverageFloatProjection`, which `ij1/z_projector.py` names and does
#: not have. Reported as its own count so a gated cell is never read as an agreement.
FLOAT_AVG_GATE = "ZProjector.doAverageFloatProjection"


def value_at(name: str, s: int, x: int, y: int):
    """One pixel of one slice — the oracle's `valueAt`, character for character.

    A **rule** rather than a fill-rectangle list, which is the second shape
    `fractal_box_counter_survey` established: a stack wants a value per plane, and a
    rectangle list per slice would be seventeen of them for one specimen.
    """
    if name == "f32":
        key = f"{s},{x},{y}"
        if key in F32_SPECIALS:
            return np.uint32(F32_SPECIALS[key]).view(np.float32)
        if s == 4 and x == 4 and y == 0:
            return np.float32(0.0)
        return np.float32((s * 3) + (x * 0.25) - (y * 0.5))
    if name == "z12":
        return (s * 5419 + x * 97 + y * 13) % 65536
    if name == "z17":
        return (s * 37 + x * 5 + y * 11) % 256
    if name == "t6":
        return (s * 13 + x * 3 + y * 7) % 256
    if name == "z60":
        return (s + x * 2 + y * 3) % 256
    if name == "one":
        return (x * 7 + y * 3) % 256
    return (s * 29 + x * 3 + y * 5) % 256                      # hyper


def build(name: str) -> np.ndarray:
    """One specimen as ADR 0007's canonical `(nT, nZ, nC, H, W)` array.

    The slices are filled in ij1's **flat stack order** and then reshaped, which is the whole
    of the mapping: `getStackIndex` is `(t-1)*nC*nZ + (z-1)*nC + c`, and that is the C order
    of `(nT, nZ, nC)` plus one. So a reshape is the relabelling and nothing moves.
    """
    bits, n, h, w, nc, nz, nt = SPECIMENS[name]
    flat = np.empty((n, h, w), dtype=DTYPE[bits])
    for k in range(1, n + 1):
        for y in range(h):
            for x in range(w):
                flat[k - 1, y, x] = value_at(name, k, x, y)
    return flat.reshape(nt, nz, nc, h, w)


def digest(arr: np.ndarray) -> str:
    """Every plane in stack order, as one digest — **big-endian** raw bytes in C order.

    The oracle fills a `ByteBuffer` at `ByteOrder.BIG_ENDIAN`, which is Java's own order and
    not this machine's. An 8-bit specimen has no order to get wrong and is the control that
    says the rest of the pipeline is right when a 16-bit one disagrees.
    """
    a = np.ascontiguousarray(arr)
    if a.dtype == np.uint8:
        return hashlib.md5(a.tobytes()).hexdigest()
    return hashlib.md5(a.astype(a.dtype.newbyteorder(">")).tobytes()).hexdigest()


def image(name: str):
    """The specimen as an `ImagePlus` with the specimen's own `nc/nz/nt`."""
    on_path()
    from pyfiji.ij1.image_plus import ImagePlus

    _bits, _n, _h, _w, nc, nz, nt = SPECIMENS[name]
    imp = ImagePlus.from_array(name, build(name))
    imp.set_dimensions(nc, nz, nt)
    return imp


def planes_of(imp) -> np.ndarray:
    """An image's planes as the flat stack `digest` takes, whatever its axes say."""
    return imp.planes.array.reshape(-1, imp.height, imp.width)


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads the files — both sides build from the rule — so this is a
    **listing**, and its job is to make a rule edit visible as a changed digest before the
    jjs step runs rather than after it.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        bits, n, h, w, nc, nz, nt = SPECIMENS[name]
        print(f"{name:6s} {w:2d}x{h:<2d} x{n:<3d} {bits:2d}-bit  "
              f"{nc},{nz},{nt}  {digest(a)}")
    print(f"\n{len(SPECIMENS)} specimens under {SYNTH}")
    return 0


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
    if env.get("rows.threw") != "0":
        print(f"the oracle recorded {env.get('rows.threw')} THREW rows; see the `value` "
              f"column of {REFERENCE.name}", file=sys.stderr)
        return 1
    if env.get("prefs.loaded") != "false":
        print("the JVM loaded this machine's IJ_Prefs.txt, so the run measured this machine "
              "and not ij1 (#89) — the reference is not usable", file=sys.stderr)
        return 1
    # **A second preference question, and this row is the first to need it.** `#89`'s rule is
    # about *reading* the machine's file; `ZProjector.run2:174` **writes** a key, and the
    # `run` group reaches it through `:20-22`'s delegation. A run that left one behind has
    # cases measuring the cases before them, so the oracle clears them between cases and this
    # is the assertion that the clearing worked.
    if env.get("prefs.written", "-") != "-":
        print(f"the oracle left {env.get('prefs.written')} in the preference table, so a "
              f"later case read an earlier case's method", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, "
          f"{env.get('rows.raised')} raised, instance={env.get('ij.instance')}, "
          f"headless={env.get('headless')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def _reset():
    """Every singleton a drive touches, back to where it started.

    Four of them, and forgetting any one makes a later case read an earlier one's leavings:
    the window list (which `makeUniqueName` counts), the session preference dict (which
    `ZProjector`'s method is read out of), the thread-keyed macro options, and the module
    static this class keeps its own method in.

    **`prefs.reset()` and no `load`**, which is where #89's rule reaches *this* side of the
    comparison. `prefs.load(None)` runs ij1's own search and finds the install's real
    `IJ_Prefs.txt`, whose `.zproject.method` is **1** on the team's machine — so a driver that
    loaded it would have `ZProjector`'s method field answering `1` against an oracle whose
    table is empty and whose answer is the `0` in the source. Two cells of the `statics` group
    said exactly that before this line lost its second half. `tests/test_zproject.py` loads on
    purpose, because asserting the team's file *is* one of its jobs; a reference comparison
    must not.
    """
    on_path()
    from pyfiji.ij1 import grouped_z_projector, image_plus, macro, prefs
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    WindowManager.reset()
    prefs.reset()
    macro.reset()
    image_plus.show_listener = None
    grouped_z_projector.METHOD = 0             # `:10`, and `showDialog` writes it
    # **Five, and the fifth is what a full-suite run taught this driver.** `IJ.getErrorMessage`
    # hands back `lastErrorMessage` and clears it, so a case that raised no error reports
    # whatever the *previous caller* left there — and under `pytest tests/` the previous caller
    # is another test file. The `dialog/(empty)` case failed in the suite and passed alone,
    # which is the signature. The oracle clears the same field by reflection between cases
    # (`resetErrors()`), so this is the symmetric half rather than a workaround.
    IJ.last_error_message = None


def _dims(imp) -> str:
    return f"{imp.n_channels},{imp.n_slices},{imp.n_frames}"


def _d2s(value) -> str:
    return repr(float(value))


def _jstr(value) -> str:
    """Java's `"" + x`, where a null prints `null` and Python's `str(None)` prints `None`.

    Twelve cells of the first comparison run disagreed on nothing else — every `error` cell
    of a case that raised none.
    """
    return "null" if value is None else str(value)


def _probe(arr: np.ndarray, bits: int) -> str:
    """The five probes the oracle records off the **first** projected plane.

    `.view(np.int32)` is `Float.floatToRawIntBits` — the raw form, so a NaN that arrived by a
    different route can be told from the payload the `f32` specimen planted.
    """
    plane = arr[0]
    h, w = plane.shape
    points = ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, h // 2))
    out = []
    for x, y in points:
        v = plane[y, x]
        out.append(str(int(np.float32(v).view(np.int32))) if bits == 32 else str(int(v)))
    return ",".join(out)


_CASES: dict[tuple, dict] = {}


def case_key(row: dict[str, str]) -> tuple:
    return (row["group"], row["specimen"], row["door"], row["state"], row["method"],
            row["groupsize"], row["options"])


def case_answers(row: dict[str, str]) -> dict:
    """Every field PyFiji answers for one reference case, computed once and cached.

    A case is a drive, not a cell: the reference spends fifteen rows on one `groupZProject`
    and this would otherwise project the stack fifteen times.
    """
    key = case_key(row)
    if key not in _CASES:
        _CASES[key] = _drive(row)
    return _CASES[key]


def _drive(row: dict[str, str]) -> dict:
    group = row["group"]
    if group == "statics":
        return _drive_statics(row)
    if group == "group":
        return _drive_group(row)
    if group == "dialog":
        return _drive_dialog(row)
    if group == "run":
        return _drive_run(row)
    raise SystemExit(f"unknown group {group!r} in {REFERENCE.name}")


def _drive_statics(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import grouped_z_projector as gz
    from pyfiji.ij1 import z_projector as zp

    _reset()
    if row["door"] == "fields":
        out = {"outcome": "OK",
               "method.initial": str(gz.METHOD),
               "groupSize.initial": str(gz.GroupedZProjector().group_size),
               "ZProjector.METHODS.length": str(len(zp.METHODS)),
               "ZProjector.AVG_METHOD": str(zp.AVG_METHOD),
               "ZProjector.MEDIAN_METHOD": str(zp.MEDIAN_METHOD)}
        for i, name in enumerate(zp.METHODS):
            out[f"ZProjector.METHODS[{i}]"] = name
        return out
    imp = image(row["specimen"])
    p = zp.ZProjector(imp)
    return {"outcome": "OK",
            "imp.isHyperStack": str(imp.is_hyperstack()).lower(),
            "isHyperstack": str(p.is_hyperstack).lower(),
            "startSlice": str(p.start_slice),
            "stopSlice": str(p.stop_slice),
            "method": str(p.method),
            "increment": str(p.increment),
            "allTimeFrames": str(p.all_time_frames).lower(),
            "simpleComposite": str(p.simple_composite).lower()}


def _drive_group(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import grouped_z_projector as gz
    from pyfiji.ij1.shortfall import NotTranscribed

    _reset()
    name = row["specimen"]
    method = METHOD_INDEX.get(row["method"], None)
    if method is None:
        method = int(row["method"])                # the out-of-range guard's cases
    imp = image(name)
    try:
        out = gz.GroupedZProjector().group_z_project(imp, method, int(row["groupsize"]))
    except NotTranscribed:
        return {"gated": FLOAT_AVG_GATE}
    if out is None:
        return {"outcome": "OK", "projection": "null",
                "srcDims": _dims(imp), "src_md5": digest(planes_of(imp))}
    lo, hi = out.display_range()
    return {"outcome": "OK",
            "title": out.title,
            "bitDepth": str(out.bit_depth()),
            "w": str(out.width),
            "h": str(out.height),
            "dims": _dims(out),
            "stackSize": str(out.stack_size()),
            "dispMin": _d2s(lo),
            "dispMax": _d2s(hi),
            "isComposite": str(bool(out.composite)).lower(),
            "isHyperStack": str(out.is_hyperstack()).lower(),
            "openAsHyperStack": str(bool(out.open_as_hyperstack)).lower(),
            "out_md5": digest(planes_of(out)),
            "probe": _probe(planes_of(out), out.bit_depth()),
            "calDepth": _d2s(out.calibration.pixel_depth),
            "srcDims": _dims(imp),
            "srcStackSize": str(imp.stack_size()),
            "src_md5": digest(planes_of(imp))}


class _Recorded:
    """The last `GenericDialog` a call built, which neither language hands back.

    A subclass installed over `generic_dialog.GenericDialog` for the length of one
    `show_dialog` call and removed afterwards. It overrides nothing and adds no behaviour —
    the constructor records `self` and returns — so the dialog under measurement is the one
    the method would have built either way. See the module docstring on why the two sides
    capture it differently.
    """

    last = None


def _drive_dialog(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import generic_dialog, macro
    from pyfiji.ij1 import grouped_z_projector as gz
    from pyfiji.ij1.ij import IJ

    _reset()
    imp = image(row["specimen"])
    options = "" if row["options"] == "(empty)" else row["options"]

    real = generic_dialog.GenericDialog

    class Recording(real):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            _Recorded.last = self

    _Recorded.last = None
    generic_dialog.GenericDialog = Recording
    try:
        macro.set_options(options, macro.threading.current_thread())
        instance = gz.GroupedZProjector()
        accepted = instance.show_dialog(imp)
    finally:
        generic_dialog.GenericDialog = real
    gd = _Recorded.last
    answers = {"outcome": "OK",
               "accepted": str(bool(accepted)).lower(),
               "method": str(gz.METHOD),
               "groupSize": str(instance.group_size),
               "error": _jstr(IJ.get_error_message())}
    if gd is None:
        answers["dialog"] = "NOT FOUND"
        return answers
    answers["message"] = gd.get_message().text
    choice = gd.choice[0] if gd.choice else None
    answers["choiceItems"] = "null" if choice is None else str(len(choice.items))
    answers["choiceSelected"] = ("null" if choice is None
                                 else choice.items[choice.selected])
    answers["numericDefault"] = (gd.default_text[0] if gd.default_text else "null")
    return answers


def _drive_run(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import image_plus, macro
    from pyfiji.ij1 import grouped_z_projector as gz
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.shortfall import NotTranscribed
    from pyfiji.ij1.window_manager import WindowManager

    _reset()
    imp = image(row["specimen"])
    options = "" if row["options"] == "(empty)" else row["options"]
    WindowManager.set_current_image(imp)
    # ij1 reaches `setTempCurrentImage` from `ImagePlus.show()` because `macroRunning` is set
    # and there is no ImageJ instance; PyFiji's `show` has no window either and hands the
    # image to the listener, which is the same seam `tests/test_zproject.py` drives it
    # through. Both end with the projection as the current image and no frame anywhere.
    image_plus.show_listener = lambda i: (WindowManager.set_current_image(i), "shown")[1]
    macro.set_options(options, macro.threading.current_thread())
    try:
        gz.GroupedZProjector().run("")
    except NotTranscribed as exc:
        return {"gated": str(exc).split(" (")[0]}
    front = WindowManager.current_image
    made = front is not None and front is not imp
    answers = {"outcome": "OK",
               "shown": str(made).lower(),
               "error": _jstr(IJ.get_error_message()),
               "srcDims": _dims(imp),
               "src_md5": digest(planes_of(imp))}
    if not made:
        return answers
    lo, hi = front.display_range()
    answers.update({"title": front.title,
                    "bitDepth": str(front.bit_depth()),
                    "dims": _dims(front),
                    "stackSize": str(front.stack_size()),
                    "isComposite": str(bool(front.composite)).lower(),
                    "openAsHyperStack": str(bool(front.open_as_hyperstack)).lower(),
                    "dispMin": _d2s(lo),
                    "dispMax": _d2s(hi),
                    "out_md5": digest(planes_of(front)),
                    "probe": _probe(planes_of(front), front.bit_depth()),
                    "calWidth": _d2s(front.calibration.pixel_width),
                    "calDepth": _d2s(front.calibration.pixel_depth),
                    "srcCalDepth": _d2s(imp.calibration.pixel_depth)})
    return answers


def unescape(value: str) -> str:
    return value.replace("\\t", "\t").replace("\\n", "\n")


def agrees(want: str, got) -> bool:
    """Whether PyFiji's answer is ij1's, with `Double.toString` **parsed** rather than matched.

    The reference writes every `double` through `Double.toString`, which is the shortest
    decimal that round-trips — and Python's `repr` is a different shortest decimal for the
    same 64 bits (`1.0E7` against `10000000.0`). So a cell that parses as a number on both
    sides is compared as a number and everything else as a string.

    `NaN` compares equal to `NaN`, because a value that is undefined on both sides is an
    agreement and `==` says otherwise. It is reachable: `f32`'s display range.
    """
    if got is MISSING:
        return False
    if str(got) == want:
        return True
    try:
        target, value = float(want), float(got)
    except (TypeError, ValueError):
        return False
    if math.isnan(target) or math.isnan(value):
        return math.isnan(target) and math.isnan(value)
    return value == target


def compare() -> int:
    """Diff PyFiji against every recorded cell, and say which field moved."""
    on_path()
    rows = read_reference()

    # The join, and it fails before a single answer is diffed.
    for name in SPECIMEN_ORDER:
        want = {r["in_md5"] for r in rows if r["specimen"] == name} - {"-"}
        have = digest(build(name))
        if want and want != {have}:
            print(f"specimen {name}: the rule now makes {have}, the reference measured "
                  f"{'/'.join(sorted(want))} — the join is broken", file=sys.stderr)
            return 1

    counts: dict[str, int] = {}
    gated: dict[str, int] = {}
    reasons: dict[str, int] = {}
    differ = []
    for row in rows:
        counts[row["group"]] = counts.get(row["group"], 0) + 1
        answers = case_answers(row)
        if answers.get("gated"):
            gated[row["group"]] = gated.get(row["group"], 0) + 1
            reasons[answers["gated"]] = reasons.get(answers["gated"], 0) + 1
            continue
        if answers["outcome"] != row["outcome"]:
            differ.append((row, f"outcome {answers['outcome']}", row["outcome"]))
            continue
        if row["outcome"] != "OK":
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
        print(f"    {group:9s} {counts[group]:5d} cells, {bad} disagree{note}")
    for r, got, want in differ[:30]:
        print(f'  {r["group"]:7s} {r["specimen"]:6s} {r["door"]:18s} {r["state"]:28s} '
              f'{r["field"]}: want {want!r} got {got!r}')
    if len(differ) > 30:
        print(f"  ... and {len(differ) - 30} more")
    return 1 if differ else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/grouped-z-project-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/grouped_z_project_reference.js under jjs")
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
    sys.exit(main())
