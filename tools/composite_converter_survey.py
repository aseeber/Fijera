"""Compare PyFiji's `Image ▸ Color ▸ Make Composite` against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/composite_converter_survey.py --write-synth
    .venv/Scripts/python.exe tools/composite_converter_survey.py --measure
    .venv/Scripts/python.exe tools/composite_converter_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is the shape `stack_reducer_survey` gave
the pair: an unattended session cannot type a `jjs` command line, and the same measurement
behind a tool's flag can. Findings in `docs/wayfinder/composite-converter-rows.md`
([#357](https://github.com/aseeber/PyFiji/issues/357)).

WHAT A CASE IS, AND WHAT IS GRADED
==================================

A case is a **group**, a specimen, a door and an argument. Three groups:

* `dispatch` — the five predicates `run` reads before it commits to an arm, on a specimen
  nothing has touched. Twelve cells a specimen, and no call is made at all.
* `run` — the row, driven whole, twice per specimen: `plain` and `running` differ in
  `IJ.macroRunning()` and in nothing else. Four times for each of the two RGB specimens,
  which are the only ones `:40`'s argument can reach. Thirty cells a case: four about the
  call and thirteen each about the source and about whatever the call left current.
* `statics` — `makeComposite` and the private behind it, which #90 already built and which
  `run:32` reaches. Three cells, plus the returned image's thirteen for the two specimens
  that get one — so 3 or 16 a case, on the same eleven specimens, and the row's table says
  what the statics answer rather than leaving a reader to join two tickets' references on a
  shape.

**Four cells are gated and they are named where they are excused**, which is `GATED` below:
one field on one specimen, four times over, and it is an ADR 0007 consequence rather than a
gap in this row. A gate that is not printed is a gate nobody re-examines, so `--compare`
prints the count on every run whether or not there is one.

WHAT THE `run` GROUP CANNOT REACH, AND WHY THE ANSWER IS NOT A GATE
====================================================================

Three of `run`'s four arms end in `ImagePlus.show()`, and `ImagePlus.java:496` sends that to
the headless arm only under `(IJ.isMacro() && ij==null) || Interpreter.isBatchMode()`. The
`plain` door sets `macroRunning` false, so without the second disjunct it would construct a
real `ij.gui.ImageWindow` on somebody's desktop. The oracle therefore sets
`Interpreter.batchMode` true for every drive, and `env.windows.open` is the post-condition
`--measure` refuses on.

That falsifies exactly one conjunct of one statement — `:45-46`'s
`IJ.isMacro() && !Interpreter.isBatchMode()`, the 500 ms wait on the 24-bit arm — so the
`waited` cell reads `0` on every 24-bit case and `ge250` on the composite arm's macro door,
which has no such conjunct (`:74-75`). PyFiji's side computes the same cell from
`IJ.waits`, so the two agree on the statement that is reachable and neither claims the one
that is not. It is a **coverage** note and not a gate: no cell is excused, and the arm that
is out of reach is out of reach for ij1 too, under the same flag.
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
SYNTH = REPO / "build" / "composite-converter-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "composite-converter-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "composite-converter-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "composite_converter_reference.js"

MISSING = "<absent>"

#: `(specimen, field) -> why`. Printed, always, and with the reason beside it — a gate that
#: is not printed is a gate nobody re-examines.
#:
#: **One entry, four cells, and it is an ADR 0007 consequence rather than a gap in this
#: row.** `convertRGBToComposite:104` deletes every slice of its argument, and ij1 then
#: answers `getNChannels()/getNSlices()/getNFrames()` off `verifyDimensions`
#: (`ImagePlus.java:1351-1364`), which reads `getImageStackSize()` — `0` floored to `1`
#: (`:1249-1257`) — and repairs the triple to `1,1,1`. PyFiji's three are the plane source's
#: shape (ADR 0007), the deletion is on the `Stack` view, and the source still holds three
#: planes: `1,3,1`.
#:
#: `stack` and `rawstack` are **not** gated and both agree — `ImagePlus.stack_size` already
#: carries #90's `slices<=0 -> 1` floor — so what is missing is one rule in three properties
#: and not a missing measurement. Closing it means letting an emptied stack cache override
#: the plane source in `n_channels`/`n_slices`/`n_frames`, which is a change to the data
#: model's centre and owes its own ticket; `docs/wayfinder/composite-converter-rows.md` §7
#: says so where a reader of the row will find it.
GATED: dict[tuple[str, str], str] = {
    ("rgb3", "src.dims"):
        "ImagePlus.verifyDimensions repairs the triple off an emptied stack "
        "(ImagePlus.java:1351-1364); ADR 0007's three dimensions are the plane source's",
}

W = 6
H = 4

# --------------------------------------------------------------------- the specimens
#
# Mirrored, not shared: `tools/composite_converter_reference.js` spells the same arithmetic
# in JavaScript and builds its own `ImageProcessor`s from it. `env.pixels.<name>` is the
# assertion that the two rules agree, diffed by `mirror_check` before a single graded cell —
# #429's rule, and the only assertion in this tool that is about the instrument rather than
# about the row.
#
# `kind, planes, dims, composite-mode`. A `dims` of `None` is ij1's own default for a stack
# of that size, which is `1, n, 1` — and the difference between that default and an explicit
# `(1, 1, n)` is `g8z3` against `g8t3`, which is the whole of §2 in the rows doc.
SPECIMENS: dict[str, tuple] = {
    "rgb1": ("rgb", 1, None, None),
    "rgb3": ("rgb", 3, None, None),
    "g8one": ("8", 1, None, None),
    "g8z2": ("8", 2, None, None),
    "g8z3": ("8", 3, None, None),
    "g8t3": ("8", 3, (1, 1, 3), None),
    "g8c2": ("8", 2, (2, 1, 1), None),
    "g8z17": ("8", 17, None, None),
    "g16z16": ("16", 16, None, None),
    "cmp2col": ("8", 2, (2, 1, 1), 2),
    "cmp2comp": ("8", 2, (2, 1, 1), 1),
}
SPECIMEN_ORDER = list(SPECIMENS)

#: `run`'s two doors. The pair is the reading `docs/wayfinder/macro-fork.tsv:172` asked for
#: and recorded as `unread`: `CompositeConverter.java:47` is `IJ.macroRunning()`, the
#: `private static boolean` only `IJ.run`, `IJ.open`, `IJ.openImage` and `IJ.newImage` write.
DOORS = ("plain", "running")

#: `run(String)`'s argument, and it is read at **one** statement — `:40`'s
#: `arg!=null && arg.equals("color")`, inside the 24-bit arm's `z*t!=1` branch. So only the
#: two RGB specimens can tell the two spellings apart, and `rgb1` is in the list to show that
#: the single-plane one cannot: it takes `:36`'s `z*t==1` branch, where the argument is never
#: looked at.
ARGS: dict[str, tuple[str, ...]] = {"rgb1": ("", "color"), "rgb3": ("", "color")}


def value(seed: int, x: int, y: int) -> int:
    """`value(seed, x, y)` — one arithmetic rule for all three pixel types.

    The same expression as the oracle's, in the same order, so that a specimen that lands one
    plane over reads as a mirror failure rather than as a disagreement about the row.
    """
    return seed * 101 + x * 7 + y * 13


def plane(kind: str, seed: int) -> np.ndarray:
    grid = np.fromfunction(lambda y, x: value(seed, x, y), (H, W), dtype=np.int64)
    if kind == "8":
        return (grid & 255).astype(np.uint8)
    if kind == "16":
        return ((grid * 37) & 65535).astype(np.uint16)
    r = grid & 255
    g = (grid * 3) & 255
    b = (grid * 7) & 255
    return ((r << 16) | (g << 8) | b).astype(np.uint32)


def build(name: str) -> np.ndarray:
    """The specimen's planes, in slice order, as a `(n, H, W)` array."""
    kind, n, _dims, _mode = SPECIMENS[name]
    return np.stack([plane(kind, i + 1) for i in range(n)])


def digest(name: str) -> str:
    """`env.pixels.<name>`, spelled as the oracle spells it: four big-endian bytes per pixel,
    in slice then row then column order, with RGB masked to 24 bits."""
    planes = build(name)
    values = planes.astype(np.int64)
    if SPECIMENS[name][0] == "rgb":
        values = values & 0xFFFFFF
    md5 = hashlib.md5()
    md5.update(values.astype(">u4").tobytes())
    return md5.hexdigest()


def write_synth() -> int:
    """Build the specimens under `build/composite-converter-synth` and print a digest each.

    A **listing**, not an input: nothing downstream reads the files — both sides build from
    the rule, and `mirror_check` is what says the two rules agree. It is here because a
    specimen set whose only spelling is two pieces of code is a specimen set nobody can look
    at, and the shapes `docs/wayfinder/composite-converter-rows.md` §1 and §2 tabulate are
    read off this output — including the one the whole of §2 turns on, that `g8z3` and
    `g8t3` print the same digest beside different dimensions.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        kind, n, dims, mode = SPECIMENS[name]
        planes = build(name)
        path = SYNTH / f"{name}.npy"
        np.save(path, planes)
        shape = f"{dims[0]},{dims[1]},{dims[2]}" if dims else f"1,{n},1"
        print(f"{name:9s} {kind:3s} {n:2d} plane(s) dims={shape:8s} "
              f"composite={mode if mode else '-'} {digest(name)}")
    print(f"{len(SPECIMEN_ORDER)} specimens under {SYNTH}")
    return 0


# --------------------------------------------------------------------- the reference
def read_env() -> dict[str, str]:
    if not ENV.exists():
        raise SystemExit(f"no env table at {ENV} — run --measure first")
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
    `rows.threw` is the tell.

    `windows.open` is the other, and for this row it is the one that matters most: three of
    the four arms call `ImagePlus.show()`, so a run that left a window open is a run that put
    a frame on somebody's desktop. `batchMode` is read back beside it because it is the flag
    that stops that from happening, and a reference taken with it false would be a reference
    taken on a screen.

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
        print(f"{env.get('rows.threw')} case(s) threw something the table did not ask for",
              file=sys.stderr)
        return 1
    if env.get("windows.open") != "0":
        print(f"the oracle left {env.get('windows.open')} window(s) showing — "
              f"batchMode={env.get('batchMode')}, and show() built a real ImageWindow",
              file=sys.stderr)
        return 1
    if env.get("batchMode") != "true":
        print("the oracle ran with Interpreter.batchMode false, which is the flag that "
              "keeps ImagePlus.show off the screen", file=sys.stderr)
        return 1
    if env.get("prefs.loaded") != "false" or env.get("prefs.keysBefore") != "0":
        print(f"the oracle loaded preferences ({env.get('prefs.keysBefore')} key(s) before, "
              f"{env.get('prefs.keysAfter')} after) — it measured this machine, not ij1",
              file=sys.stderr)
        return 1
    if env.get("ij.instance") != "false":
        print("the oracle found an ImageJ instance — a Fiji is running", file=sys.stderr)
        return 1
    reference = read_reference()
    bad = [f"{r['group']}/{r['specimen']}/{r['door']}" for r in reference
           if r["outcome"] not in ("OK", "RAISED")]
    if bad:
        print(f"{len(bad)} row(s) neither OK nor RAISED: {', '.join(sorted(set(bad)))}",
              file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('driven')} drives, "
          f"{env.get('rows.raised')} raised on purpose, 0 windows, "
          f"macroRunning.final={env.get('macroRunning.final')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def _on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


on_path = _on_path


def _reset() -> None:
    """Every singleton a drive touches, back to where it started.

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
    # `macro.reset()` empties the options table and clears batch mode; the abort flag is a
    # separate global with a separate clear, and it is **sticky** — the oracle resets
    # `Macro.abort` between cases by reflection for the same reason. Without this the
    # `aborted` cell reads `true` for every case after the first one that errored.
    macro.reset_abort()
    IJ.logs.clear()
    IJ.waits.clear()
    IJ.last_error_message = None
    IJ.set_macro_running(False)


def image(name: str):
    """The specimen as an `ImagePlus`, with its dimensions and its composite wrap.

    The RGB planes go in as packed `uint32` with the top byte zero, which is what
    `ColorProcessor.set:306-308` stores — see the oracle's `pixelDigest`, which masks the
    same byte out of both sides rather than asserting either one's opinion of it.
    """
    _on_path()
    from pyfiji.ij1 import composite_image
    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, ImagePlus

    kind, n, dims, mode = SPECIMENS[name]
    planes = build(name)
    image_type = {"8": GRAY8, "16": GRAY16, "rgb": COLOR_RGB}[kind]
    volume = planes.reshape(1, n, 1, H, W)
    imp = ImagePlus(name, volume, image_type)
    if dims is not None:
        imp.set_dimensions(*dims)
    if mode is not None:
        imp = composite_image.wrap(imp, mode)
    return imp


def _pixel_digest(imp) -> str:
    """`*.px`, spelled as the oracle spells it — the first eight hex digits of the md5 over
    every plane's values in slice order, RGB masked to 24 bits."""
    _on_path()
    from pyfiji.ij1 import image_stack

    stack = image_stack.stack_of(imp)
    # **No early return for an empty stack.** `MessageDigest` over nothing is
    # `d41d8cd98f00b204e9800998ecf8427e`, which is the oracle's answer for the RGB stack
    # `convertRGBToComposite` consumed, and a `-` here would read as a cell nobody took.
    values = []
    for i in range(1, stack.size() + 1):
        arr = np.asarray(stack.get_processor(i).pixels).astype(np.int64)
        if imp.bit_depth() == 24:
            arr = arr & 0xFFFFFF
        values.append(arr)
    md5 = hashlib.md5()
    if values:
        md5.update(np.stack(values).astype(">u4").tobytes())
    return md5.hexdigest()[:8]


def _lut_digest(imp) -> str:
    """`*.lut1`, the first eight hex digits of the md5 over channel 1's 768 palette bytes.

    `IndexColorModel.getReds/getGreens/getBlues` fill three 256-byte arrays in that order and
    the oracle digests them in that order; `Lut.palette` here is `(256, 3)`, so the transpose
    is the same three runs.
    """
    if not imp.composite:
        return "-"
    _on_path()
    from pyfiji.ij1 import composite_image

    palette = np.asarray(composite_image.get_channel_lut(imp, 1).palette, dtype=np.uint8)
    md5 = hashlib.md5()
    md5.update(palette[:, 0].tobytes())
    md5.update(palette[:, 1].tobytes())
    md5.update(palette[:, 2].tobytes())
    return md5.hexdigest()[:8]


def _cell(value) -> str:
    """One graded value, escaped the way the oracle's `row()` escapes it: `None` and the
    empty string are `-`, a tab is `\\t` and a newline is `\\n`."""
    if value is None or value == "":
        return "-"
    return str(value).replace("\t", "\\t").replace("\n", "\\n")


def _raw_stack_size(imp) -> int:
    """`imp.getStack().getSize()` — the stack's own count, with no `<=0 -> 1` floor."""
    _on_path()
    from pyfiji.ij1 import image_stack

    return image_stack.stack_of(imp).size()


def _labels(imp) -> str:
    _on_path()
    from pyfiji.ij1 import image_stack

    stack = image_stack.stack_of(imp)
    labels = [stack.get_slice_label(i) for i in range(1, stack.size() + 1)]
    if all(lab is None for lab in labels):
        return "-"
    return "|".join("-" if lab is None else str(lab) for lab in labels)


def _mode(imp) -> str:
    if not imp.composite:
        return "-"
    return str(imp.display_mode)


def describe(prefix: str, imp) -> dict[str, str]:
    """The thirteen cells the oracle's `describe` writes, for one image."""
    _on_path()
    from pyfiji.ij1.image_plus import java_double_string

    if imp is None:
        return {f"{prefix}.present": "null"}
    lo, hi = imp.display_range()
    return {
        f"{prefix}.title": str(imp.title),
        f"{prefix}.bd": str(imp.bit_depth()),
        f"{prefix}.dims": f"{imp.n_channels},{imp.n_slices},{imp.n_frames}",
        f"{prefix}.stack": str(imp.stack_size()),
        # **Not the same number** — `ImagePlus.stack_size` floors an empty stack at 1 and
        # `_convert_rgb_to_composite` deletes every slice of its argument, so the pair is
        # what says which of the two 24-bit arms consumed the image it was handed.
        f"{prefix}.rawstack": str(_raw_stack_size(imp)),
        f"{prefix}.labels": _labels(imp),
        f"{prefix}.composite": "true" if imp.composite else "false",
        f"{prefix}.mode": _mode(imp),
        f"{prefix}.hyper": "true" if imp.open_as_hyperstack else "false",
        f"{prefix}.changes": "true" if imp.changes else "false",
        f"{prefix}.range": f"{java_double_string(lo)},{java_double_string(hi)}",
        f"{prefix}.lut1": _lut_digest(imp),
        f"{prefix}.px": _pixel_digest(imp),
    }


def dispatch_answers(name: str) -> dict[str, str]:
    """The `dispatch` group: the five predicates, read off an untouched specimen."""
    _reset()
    imp = image(name)
    c, z, t = imp.n_channels, imp.n_slices, imp.n_frames
    return {
        "isComposite": "true" if imp.composite else "false",
        "mode": _mode(imp),
        "c": str(c),
        "z": str(z),
        "t": str(t),
        "stackSize": str(imp.stack_size()),
        "threeSliceStack": "true" if (imp.stack_size() == 3 and z == 3) else "false",
        "bitDepth": str(imp.bit_depth()),
        "cGE2": "true" if c >= 2 else "false",
        "zt": str(z * t),
        "defaultMode": "Grayscale" if (c == 1 and z * t > 7) else "Composite",
        "pixels": _pixel_digest(imp),
    }


def run_answers(name: str, door: str, arg: str) -> dict[str, str]:
    """The `run` group: the row, driven whole, on a fresh specimen.

    `macro.set_options` is set on every drive for the oracle's reason — it is what stops
    `GenericDialog.show_dialog` from wanting a screen — and the *fork* is
    `IJ.set_macro_running`, which is `CompositeConverter.java:47`'s predicate and the only
    thing the two doors differ in.
    """
    _on_path()
    from pyfiji.ij1 import composite_converter, macro
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.shortfall import NotTranscribed
    from pyfiji.ij1.window_manager import WindowManager

    _reset()
    # `Interpreter.batchMode = true`, which the oracle sets for the same reason: three of
    # the four arms end in `ImagePlus.show()`, and `image_plus.show:3600` raises without a
    # `show_listener` where ij1 would have built a window on somebody's desktop. Both sides
    # therefore take `ImagePlus.java:496`'s headless arm, and `env.batchMode` is the
    # post-condition `--measure` refuses on.
    macro.batch_mode = True
    imp = image(name)
    WindowManager.set_temp_current_image(imp)
    macro.set_options("display=Composite ")
    IJ.set_macro_running(door == "running")
    try:
        composite_converter.CompositeConverter().run(arg)
    except NotTranscribed as exc:                       # pragma: no cover - see GATED
        IJ.set_macro_running(False)
        return {"exception": type(exc).__name__}
    IJ.set_macro_running(False)
    current = WindowManager.current_image
    out = {
        # Escaped the way the oracle escapes a cell (`row()` in the `.js`), because
        # `:77-78`'s sentence has a newline in it and a TSV cannot carry one.
        "error": _cell(IJ.last_error_message),
        "aborted": "true" if macro.aborted() else "false",
        "waited": "ge250" if sum(IJ.waits) >= 200 else "0",
        "cur.same": "true" if current is imp else "false",
    }
    out.update(describe("src", imp))
    out.update(describe("cur", current))
    return out


def statics_answers(name: str) -> dict[str, str]:
    """The `statics` group: `makeComposite`, which #90 built and `run:32` reaches."""
    _on_path()
    from pyfiji.ij1 import composite_converter

    _reset()
    imp = image(name)
    out_imp = composite_converter.make_composite(imp)
    answers = {
        "returned": "null" if out_imp is None else "ImagePlus",
        "srcsize": str(imp.stack_size()),
        "srcraw": str(_raw_stack_size(imp)),
    }
    if out_imp is not None:
        answers.update(describe("out", out_imp))
    return answers


@functools.lru_cache(maxsize=None)
def all_answers() -> dict[tuple[str, str, str, str], dict[str, str]]:
    """Every case's answers, keyed the way the reference's four key columns key it.

    Memoised so `--compare` and `tests/test_composite_converter.py`'s per-case
    parametrisation read the same pass rather than two.
    """
    out: dict[tuple[str, str, str, str], dict[str, str]] = {}
    for name in SPECIMEN_ORDER:
        out[("dispatch", name, "-", "-")] = dispatch_answers(name)
        out[("statics", name, "-", "-")] = statics_answers(name)
        for arg in ARGS.get(name, ("",)):
            for door in DOORS:
                key = ("run", name, door, arg if arg else "-")
                out[key] = run_answers(name, door, arg)
    return out


def grade(reference=None):
    """`(cells, diffs, per_field)` — the comparison, without printing any of it.

    Split out of `compare` so a mutation pass can read the number of cells a one-decision
    change moves **off the shipped derivation** rather than off a scratch script. #195's
    rule, and #338's restatement of it.
    """
    reference = read_reference() if reference is None else reference
    all_answers.cache_clear()
    mine = all_answers()
    cells = 0
    gated = 0
    diffs: list[str] = []
    per_field: dict[str, int] = {}
    for row in reference:
        key = (row["group"], row["specimen"], row["door"], row["arg"])
        field = row["field"]
        if (row["specimen"], field) in GATED:
            gated += 1
            continue
        cells += 1
        want = row["value"]
        got = mine.get(key, {}).get(field, MISSING)
        if got == want:
            continue
        per_field[field] = per_field.get(field, 0) + 1
        diffs.append(f"{'/'.join(key):34s} {field:14s} ij1={want!r} pyfiji={got!r}")
    return cells, diffs, per_field, gated


def mirror_check() -> list[str]:
    """The specimens the two sides did **not** build identically, as lines.

    `build` here and `build` there are two spellings of one recipe, and a reference that
    graded only the row would report a plane landing one slice over as a disagreement about
    the row. The oracle digests each specimen's own values into `pixels.<name>`; this digests
    the same rule the same way.
    """
    env = read_env()
    bad = []
    if env.get("width") != str(W) or env.get("height") != str(H):
        bad.append(f"geometry: ij1 built {env.get('width')}x{env.get('height')}, "
                   f"this side builds {W}x{H}")
    for name in SPECIMEN_ORDER:
        want = env.get(f"pixels.{name}", MISSING)
        got = digest(name)
        if want != got:
            bad.append(f"{name}: ij1 built {want}, this side built {got}")
    return bad


def compare() -> int:
    """Diff PyFiji against the recorded reference, cell by cell."""
    reference = read_reference()
    mirrored = mirror_check()
    cells, diffs, per_field, gated = grade(reference)
    cases = len({(r["group"], r["specimen"], r["door"], r["arg"]) for r in reference})
    print(f"{len(SPECIMENS)} specimens, {len(SPECIMENS) - len(mirrored)} built the same "
          f"pixels on both sides")
    for line in mirrored:
        print("  " + line)
    print(f"{cells} cells over {cases} cases: {cells - len(diffs)} agree, "
          f"{len(diffs)} differ, {gated} gated")
    if per_field:
        print("  by field: " + ", ".join(f"{k}={v}" for k, v in sorted(per_field.items())))
    for line in diffs[:30]:
        print("  " + line)
    if len(diffs) > 30:
        print(f"  ... and {len(diffs) - 30} more")
    return 1 if diffs or mirrored else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/composite-converter-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/composite_converter_reference.js under jjs")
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
