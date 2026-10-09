"""Compare PyFiji's `Process ▸ FFT ▸ Make Circular Selection...` against ij1's own answer.

Two commands, in this order:

    .venv/Scripts/python.exe tools/circular_roi_maker_survey.py --measure
    .venv/Scripts/python.exe tools/circular_roi_maker_survey.py --compare

The first one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is `rotator_survey`'s and
`translator_survey`'s shape: an unattended session cannot type a `jjs` command line, and the
same measurement behind a tool's flag can. **No `--write-synth`**, because this row never
reads a pixel: a specimen here is a width, a height and a calibration, and the recipe is
four lines mirrored between this file and `tools/circular_roi_maker_reference.js`. Findings
in `docs/wayfinder/circular-roi-maker-rows.md`
([#355](https://github.com/aseeber/PyFiji/issues/355)).

THE ROW REFUSES AND NOTHING HERE IS GATED
=========================================

`GATED` is empty, and that is not the same claim as *the row runs*. Every case drives a door
**below** the one statement that stops the row — `CircularRoiMaker.run`, `draw_roi` and
`show_radius` with an image already in hand — and a click stops at `showDialog:38`'s
`addSlider`, which `circular_roi_maker.MENU_GAPS` names and which `executer` answers with
`NeedsMechanism` before it builds the class. So what this reference grades is the whole of
the row except the widget, and the `run` group grades it *through* the same `showDialog`
that refuses here: under macro options ij1's own dialog disposes without showing, so ij1
reaches `:39-46` and PyFiji does not. The two agree on every observable either produces.

WHY `save.after` IS A COLUMN AND NOT A CONSTANT
===============================================

`saveRadius` is the class's one static and `run:29-30` writes it only when
`Macro.getOptions()` is null. Every drive here sets options — it has to, or the dialog
shows — so the whole `run` group is one arm of that fork, and the column exists to say so
with a measurement rather than with a sentence: `save.before` is `0.0` on one half of the
group and `7.5` on the other, and `save.after` is the same value on every row of both.
"""
from __future__ import annotations

import argparse
import csv
import math
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
REFERENCE = REPO / "docs" / "wayfinder" / "circular-roi-maker-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "circular-roi-maker-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "circular_roi_maker_reference.js"

MISSING = "<absent>"

#: Empty, and `compare` prints the fact rather than the absence — a gate that is not printed
#: is a gate nobody re-examines. See the module docstring on why an empty `GATED` is not the
#: same claim as *the row runs*.
GATED: dict[str, str] = {}

#: `[w, h, unit, pixel_width, fht]`, mirrored from `tools/circular_roi_maker_reference.js`.
#: The pixels are never read by this row, so a specimen is a shape and a calibration; the
#: join back to the oracle is the `w`/`h`/`unit`/`pw`/`fht` columns themselves rather than a
#: digest, because there is no array to digest.
SPECIMENS: dict[str, tuple] = {
    "a": (64, 64, None, 1.0, False),
    "b": (96, 64, None, 1.0, False),
    "odd": (101, 51, None, 1.0, False),
    "flat": (64, 20, None, 1.0, False),
    "tiny": (2, 2, None, 1.0, False),
    "span": (11, 11, None, 1.0, False),
    "mm": (64, 64, "mm", 0.25, False),
    "unit": (64, 64, "mm", 1.0, False),
    "fht": (64, 64, None, 1.0, True),
    "fhtmm": (64, 64, "mm", 0.25, True),
    "fhtunit": (64, 64, "mm", 1.0, True),
    "fhttiny": (4, 4, None, 1.0, True),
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

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`.

    `windows.open` is checked as well as `prefs.loaded`, because this oracle constructs ten
    `GenericDialog`s and a dialog that reached `showDialog()` would be a modal window on
    somebody's desktop. It never calls it; the assertion is what says so afterwards.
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
    if env.get("ij.instance") != "false" or env.get("windows.open") != "0":
        print(f"the run had an ImageJ instance ({env.get('ij.instance')}) or "
              f"{env.get('windows.open')} window(s) open — it took the desktop",
              file=sys.stderr)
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
    """One specimen, built the way the oracle builds it — shape, calibration, property."""
    on_path()
    import numpy as np

    from pyfiji.ij1 import fht as fht_module
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.image_plus import GRAY8, GRAY32, ImagePlus
    from pyfiji.ij1.image_processor import Plane

    w, h, unit, pw, fht = SPECIMENS[name]
    imp = ImagePlus(name, np.zeros((1, 1, 1, h, w), dtype=np.uint8), GRAY8)
    if unit is not None:
        cal = Calibration()
        cal.set_unit(unit)
        cal.pixel_width = pw
        cal.pixel_height = pw
        imp.calibration = cal
    if fht:
        # `FFT.doForwardTransform:290` is the only writer of this key in ij1, and
        # `showRadius:68` asks only whether it is null.
        imp.set_property("FHT", fht_module.FHT(
            Plane(np.zeros((h, w), dtype=np.float32), GRAY32)))
    return imp


def _roi_fields(imp) -> dict:
    roi = imp.roi
    if roi is None:
        return {"roi.box": "null"}
    x, y, w, h = roi.bounds_rect()
    bx, by, bw, bh = roi.bounds
    return {"roi.type": str(roi.type),
            "roi.class": "ij.gui.OvalRoi",
            "roi.box": f"{x},{y},{w},{h}",
            "roi.float": f"{bx},{by},{bw},{bh}",
            "roi.subpixel": str(roi.sub_pixel).lower()}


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
    if group == "statics":
        return _drive_statics()
    if group in ("run", "divisions"):
        return _drive_run(row)
    if group == "draw":
        return _drive_draw(row)
    if group == "status":
        return _drive_status(row)
    if group == "slider":
        return _drive_slider(row)
    raise SystemExit(f"unknown group {group!r} in {REFERENCE.name}")


def _drive_statics() -> dict:
    on_path()
    from pyfiji.ij1 import circular_roi_maker

    fresh = circular_roi_maker.CircularRoiMaker()
    return {"outcome": "OK",
            "saveRadius": circular_roi_maker.save_radius,
            "xcenter.initial": fresh.xcenter,
            "ycenter.initial": fresh.ycenter,
            "radius.initial": fresh.radius,
            "bAbort.initial": str(fresh.b_abort).lower(),
            "imp.initial": "null" if fresh.imp is None else "?",
            "cal.initial": "null" if fresh.cal is None else "?"}


def _drive_run(row: dict[str, str]) -> dict:
    """`run("")` on the macro arm, the way the oracle drove it.

    The options string names no key any of this dialog's labels would match, so
    `get_next_number` reads the slider's own printed text back.

    ~~*"except that PyFiji never gets a slider. The drive therefore stops at `add_slider`,
    and the answers are the state at that moment"*~~ —
    [#545](https://github.com/aseeber/PyFiji/issues/545) built it, so the drive runs the
    whole method and the answers are the state at `run`'s **return**. The sentence above
    was describing a stopping point that no longer exists; the `if refused is None: return
    THREW` guard under it was the live form of the same claim and is deleted with it.

    **The cells did not move, and that is the point worth recording.** Every one of the 405
    `run` and `divisions` cells compared green before the landing and compares green after,
    against a reference taken from ij1 running the row end to end — because the three
    fields `run` computes and the selection `:36` draws are all set *above* the slider, and
    the macro arm's `getNextNumber` reads back the same radius the field was built with
    (`GenericDialog.java:1329-1334`). So this survey had been grading the whole row all
    along and the refusal was never visible in its answers, which is the opposite of
    `rotator_survey`'s 304 gated cells one module over.
    """
    on_path()
    import threading

    from pyfiji.ij1 import circular_roi_maker, macro, window_manager

    before = 0.0 if row["group"] == "divisions" else float(row["state"].split("=")[1])
    imp = _image(row["specimen"])
    saved_name = threading.current_thread().name
    circular_roi_maker.save_radius = before
    threading.current_thread().name = "Run$_circular_roi_maker"
    macro.set_options("pyfiji-suppresses-the-dialog")
    window_manager.WindowManager.set_temp_current_image(imp)
    plugin = circular_roi_maker.CircularRoiMaker()
    try:
        plugin.run("")
    finally:
        window_manager.WindowManager.set_temp_current_image(None)
        macro.set_options(None)
        threading.current_thread().name = saved_name
        after = circular_roi_maker.save_radius
        circular_roi_maker.save_radius = 0.0
    w, h, _unit, _pw, _fht = SPECIMENS[row["specimen"]]
    answers = {"outcome": "OK",
               "xcenter": plugin.xcenter,
               "ycenter": plugin.ycenter,
               "radius": plugin.radius,
               "bAbort": str(plugin.b_abort).lower(),
               "save.after": after,
               "width/2": plugin.xcenter,
               "height/2": plugin.ycenter,
               "exact.width/2": w / 2,
               "exact.height/2": h / 2,
               "exact.width/4": w / 4,
               "heightClampFired": str(plugin.radius < w // 4).lower()}
    answers.update(_roi_fields(imp))
    return answers


def _drive_draw(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import circular_roi_maker

    radius = float(row["state"].split("=")[1])
    imp = _image(row["specimen"])
    w, h, _unit, _pw, _fht = SPECIMENS[row["specimen"]]
    plugin = circular_roi_maker.CircularRoiMaker()
    plugin.imp = imp
    plugin.cal = imp.calibration
    plugin.xcenter = float(w // 2)
    plugin.ycenter = float(h // 2)
    plugin.radius = radius
    plugin.draw_roi()
    answers = {"outcome": "OK"}
    answers.update(_roi_fields(imp))
    return answers


def _drive_status(row: dict[str, str]) -> dict:
    """`show_radius` alone, with the radius the case names, read off `IJ.statuses`.

    PyFiji's `IJ.show_status` appends to a list where ij1's hands the string to a window and
    keeps no copy, so **this side of the comparison has the whole string and the reference
    side has its terms**. That asymmetry is the reason the `status` cell exists at all; the
    rows doc §6 says what stands in for the concatenation ij1 would not give up.
    """
    on_path()
    from pyfiji.ij1 import circular_roi_maker
    from pyfiji.ij1.ij import IJ, d2s

    radius = float(row["state"].split("=")[1])
    imp = _image(row["specimen"])
    cal = imp.calibration
    plugin = circular_roi_maker.CircularRoiMaker()
    plugin.imp = imp
    plugin.cal = cal
    plugin.radius = radius
    before = len(IJ.statuses)
    plugin.show_radius()
    status = IJ.statuses[-1] if len(IJ.statuses) > before else MISSING
    digits = 0 if cal.pixel_width == 1.0 else 2
    per_cycle = math.inf if radius == 0.0 else imp.width / radius
    is_fht = imp.get_property("FHT") is not None
    if not is_fht:
        arm = "plain"
    elif radius < 1.0:
        arm = "infinity"
    elif cal.scaled():
        arm = "scaled/c"
    else:
        arm = "p/c"
    return {"outcome": "OK",
            "units": cal.get_units(),
            "scaled": str(cal.scaled()).lower(),
            "pixelWidth": cal.pixel_width,
            "fhtProperty": str(is_fht).lower(),
            "digits": str(digits),
            "d2s.plain": d2s(radius * cal.pixel_width, digits),
            "d2s.perCycle": d2s(per_cycle, 2),
            "d2s.perCycleScaled": d2s(per_cycle * cal.pixel_width, 2),
            "arm": arm,
            "status": status}


def _drive_slider(row: dict[str, str]) -> dict:
    """`slider_parameters` with `step_size=None` — `addSlider`'s four-argument overload.

    The widget is the refusal and the arithmetic is not, so this drives the function
    `generic_dialog.add_slider` would have used and never the method itself.
    """
    on_path()
    from pyfiji.ij1 import generic_dialog

    parts = dict(p.split("=") for p in row["state"].split("|"))
    max_value = float(parts["max"])
    default = float(parts["def"])
    (_min, _max, _default, scale, digits,
     default_text) = generic_dialog.slider_parameters("Radius:", 0, max_value, default)
    return {"outcome": "OK",
            "defaultText": default_text,
            "scale": scale,
            "digits": str(digits)}


# --------------------------------------------------------------------- the diff
def unescape(value: str) -> str:
    return value.replace("\\t", "\t").replace("\\n", "\n")


def agrees(want: str, got) -> bool:
    """Whether PyFiji's answer is ij1's, with `Double.toString` **parsed** rather than
    matched.

    The reference writes every `double` through `Double.toString`, which is the shortest
    decimal that round-trips — and Python's `repr` is a different shortest decimal for the
    same 64 bits (`1.0E7` against `10000000.0`). So a numeric cell is compared as a number
    and a string cell as a string, and which it is depends on what PyFiji put there: a
    status line is a `str`, a radius is a `float`.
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

    # The join, and it fails before a single answer is diffed: the specimen recipes are
    # mirrored between two files and nothing else ties them together.
    for row in rows:
        name = row["specimen"]
        if name == "-":
            continue
        if name not in SPECIMENS:
            print(f"specimen {name} is in the reference and not in this file — the recipe "
                  f"mirror is broken", file=sys.stderr)
            return 1
        w, h, unit, pw, fht = SPECIMENS[name]
        mine = (str(w), str(h), "-" if unit is None else unit, repr(float(pw)),
                str(fht).lower())
        theirs = (row["w"], row["h"], row["unit"], row["pw"], row["fht"])
        if mine[:3] != theirs[:3] or float(mine[3]) != float(theirs[3]) \
                or mine[4] != theirs[4]:
            print(f"specimen {name}: this file says {mine}, the reference measured "
                  f"{theirs} — the join is broken", file=sys.stderr)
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
        print(f"    {group:11s} {counts[group]:5d} cells, {bad} disagree{note}")
    for r, got, want in differ[:30]:
        print(f'  {r["group"]:10s} {r["specimen"]:8s} {r["door"]:12s} {r["state"]:18s} '
              f'{r["field"]}: want {want!r} got {got!r}')
    if len(differ) > 30:
        print(f"  ... and {len(differ) - 30} more")
    return 1 if differ else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--measure", action="store_true",
                    help="run tools/circular_roi_maker_reference.js under jjs")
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
