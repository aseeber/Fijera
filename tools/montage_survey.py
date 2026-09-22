"""Compare PyFiji's `Image ▸ Stacks ▸ Make Montage...` against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/montage_survey.py --write-synth
    .venv/Scripts/python.exe tools/montage_survey.py --measure
    .venv/Scripts/python.exe tools/montage_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is the shape `writer_survey` gave the
pair: an unattended session cannot type a `jjs` command line, and the same measurement behind
a tool's flag can. Findings in `docs/wayfinder/montage-rows.md`
([#374](https://github.com/aseeber/PyFiji/issues/374)).

WHAT THIS GRADES THAT `command-effects.tsv` CANNOT
==================================================

`docs/wayfinder/command-effects.tsv:184` is the row's only committed cell and it is **one
click on each of two specimens**, taken by driving a running Fiji (#76). It fixes the output's
width, height and pixel digest and it cannot reach anything the default click does not: no
border, no label, no scale but 1.0, no float stack, no RGB stack, and no image short enough to
clip `:179`'s twelve-row ROI. Every arm below the first two rows of `PARAM_SETS` is measured
here for the first time.

THE COLOURS ARE A MEASUREMENT AND THE TOOLBAR IS AN INPUT
=========================================================

`makeMontage2` fills the whole montage before it pastes anything and fills the border bars
after, and which two values those fills write is decided by four toolbar statics and by a
`MODE` histogram of the source's bottom twelve rows (`MontageMaker.java:173-199`). That makes
`Toolbar.foregroundColor` an **input to a pixel digest**, and `Toolbar.foregroundColor` is
`Prefs.getColor(Prefs.FCOLOR, Color.white)` at its declaration — so #89's rule about not
loading this machine's `IJ_Prefs.txt` decides cells here rather than being hygiene. The oracle
records what it started with in `toolbar.foreground`/`toolbar.background`; this side resets
`prefs` and never loads.

THE FOUR GROUPS
===============

    statics    the class's whole mutable state — ten `private static`s, one `static final`
               and the one instance flag `run` writes — plus the four toolbar fields the
               pixel loop reads.
    montage    `makeMontage2(...)` over seven specimens, twenty-seven parameter sets and five
               toolbar states, with the **source** read back after the call so `:179-181`'s
               set-and-reset of a ROI on the input's own processor is measured and not
               assumed.
    hyper      `makeHyperstackMontage`, which is `ChannelSplitter.split` then one montage per
               channel then `RGBStackMerge.mergeHyperstacks` — so a multi-channel input comes
               back with its channel axis intact and the z axis turned into the grid.
    dialog     `makeMontage(imp)` under macro options: the outcome, the twelve statics it
               writes, and the image it shows.
    run        the click path end to end, with `ImagePlus.show()` sent down its
               `setTempCurrentImage` arm so no window is built on either side.

WHAT PYFIJI GATES, AND IT IS ONE MECHANISM
==========================================

`drawLabel` (`:267-280`) is `getStringWidth` and `drawString`, and `ImageProcessor.drawString`
is the mechanism [#335](https://github.com/aseeber/PyFiji/issues/335) named and seven refusals
already end at. Every cell of a `labels=true` case is reported as **gated**, never as an
agreement — `LABEL_GATE` is the reason string and `--compare` counts it separately.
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
SYNTH = REPO / "build" / "montage-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "montage-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "montage-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "montage_reference.js"

DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: The oracle's `SPECIMENS`, `[bits, slices, h, w, nc, nz, nt, invertedLut]`.
SPECIMENS: dict[str, list] = {
    "s17": [8, 17, 9, 12, 1, 17, 1, False],
    "s16": [16, 16, 8, 10, 1, 16, 1, False],
    "f6": [32, 6, 6, 8, 1, 6, 1, False],
    "rgb4": [24, 4, 5, 7, 1, 4, 1, False],
    "tall8": [8, 5, 16, 6, 1, 5, 1, False],
    "inv8": [8, 5, 16, 6, 1, 5, 1, True],
    "one": [8, 1, 6, 6, 1, 1, 1, False],
    "hyperc": [8, 6, 5, 6, 2, 3, 1, False],
    "hyper5": [8, 8, 5, 6, 2, 2, 2, False],
    "cal8": [8, 6, 6, 8, 1, 6, 1, False],
}
SPECIMEN_ORDER = ("s17", "s16", "f6", "rgb4", "tall8", "inv8", "one", "hyperc", "hyper5",
                  "cal8")

#: The oracle's `CALIBRATED` — `pixelWidth, pixelHeight, pixelDepth, unit` for the one
#: calibrated specimen, which is the only one that makes `Calibration.scaled()` true and so the
#: only one that reaches `MontageMaker.java:240-242`.
CALIBRATED = {"cal8": (0.5, 0.25, 2.0, "micron")}

#: The oracle's `F32_SPECIALS`, keyed `"slice,x,y"` and spelled as raw bits — a NaN payload and
#: a negative zero have no decimal form that survives either language's parser.
F32_SPECIALS = {
    "1,0,0": 0x7FC0DEAD,
    "2,1,0": 0x7F800000,
    "3,2,0": 0xFF800000,
    "4,3,0": 0x80000000,
}

MISSING = "<absent>"

#: The one absence this row reaches, and it is a mechanism rather than a gap in this class:
#: `drawLabel` is `getStringWidth` and `drawString` and nothing else. Reported as its own count
#: so a gated cell is never read as an agreement.
LABEL_GATE = "ImageProcessor.drawString"


def value_at(name: str, s: int, x: int, y: int):
    """One pixel of one slice — the oracle's `valueAt`, character for character."""
    if name == "f6":
        key = f"{s},{x},{y}"
        if key in F32_SPECIALS:
            return np.uint32(F32_SPECIALS[key]).view(np.float32)
        if s == 4 and x == 4 and y == 0:
            return np.float32(0.0)
        return np.float32((s * 3) + (x * 0.25) - (y * 0.5))
    if name == "s16":
        return (s * 5419 + x * 97 + y * 13) % 65536
    if name == "rgb4":
        r, g, b = (s * 53 + x * 11) % 256, (s * 29 + y * 17) % 256, (x * 37 + y * 23) % 256
        return np.uint32(0xFF000000 | (r << 16) | (g << 8) | b)
    if name in ("tall8", "inv8"):
        if y >= 4:
            return 210
        return (s * 17 + x * 3 + y * 5) % 190
    if name == "s17":
        return (s * 37 + x * 5 + y * 11) % 256
    if name == "cal8":
        return (s * 23 + x * 9 + y * 3) % 256
    if name == "one":
        return (x * 7 + y * 3) % 256
    return (s * 29 + x * 3 + y * 5) % 256                      # hyperc, hyper5


def build(name: str) -> np.ndarray:
    """One specimen as ADR 0007's canonical `(nT, nZ, nC, H, W)` array.

    The slices are filled in ij1's **flat stack order** and then reshaped, which is the whole
    of the mapping: `getStackIndex` is `(t-1)*nC*nZ + (z-1)*nC + c`, and that is the C order
    of `(nT, nZ, nC)` plus one. So a reshape is the relabelling and nothing moves.
    """
    bits, n, h, w, nc, nz, nt, _inv = SPECIMENS[name]
    flat = np.empty((n, h, w), dtype=DTYPE[bits])
    for k in range(1, n + 1):
        for y in range(h):
            for x in range(w):
                flat[k - 1, y, x] = value_at(name, k, x, y)
    return flat.reshape(nt, nz, nc, h, w)


def inverting_palette() -> np.ndarray:
    """The oracle's `invertingLut()` — a descending grey ramp, which is what
    `ImagePlus.isInvertedLut` tests for (`getRed(0)>getRed(255)`)."""
    ramp = np.arange(255, -1, -1, dtype=np.uint8)
    return np.stack([ramp, ramp, ramp], axis=1)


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
    """The specimen as an `ImagePlus` with the specimen's own `nc/nz/nt` and its LUT."""
    on_path()
    from pyfiji.ij1.image_plus import ImagePlus, Lut

    _bits, _n, _h, _w, nc, nz, nt, inv = SPECIMENS[name]
    kw = {"luts": [Lut(inverting_palette())]} if inv else {}
    imp = ImagePlus.from_array(name, build(name), **kw)
    imp.set_dimensions(nc, nz, nt)
    if name in CALIBRATED:
        width, height, depth, unit = CALIBRATED[name]
        cal = imp.calibration
        cal.pixel_width, cal.pixel_height, cal.pixel_depth = width, height, depth
        cal.set_unit(unit)
        imp.set_calibration(cal)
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
        bits, n, h, w, nc, nz, nt, inv = SPECIMENS[name]
        print(f"{name:7s} {w:2d}x{h:<2d} x{n:<3d} {bits:2d}-bit  "
              f"{nc},{nz},{nt}  {'inv' if inv else '   '}  {digest(a)}")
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
        # #89's rule, and on this row it decides pixels: `Toolbar.foregroundColor` is
        # `Prefs.getColor(Prefs.FCOLOR, Color.white)`, so a loaded file would have put this
        # machine's toolbar into every `out_md5` of the table.
        print("the JVM loaded this machine's IJ_Prefs.txt, so the toolbar colours in every "
              "fill are this machine's and not ij1's (#89) — the reference is not usable",
              file=sys.stderr)
        return 1
    if env.get("prefs.written", "-") != "-":
        print(f"the oracle left {env.get('prefs.written')} in the preference table",
              file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, "
          f"{env.get('rows.raised')} raised, instance={env.get('ij.instance')}, "
          f"toolbar={env.get('toolbar.foreground')}/{env.get('toolbar.background')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def _reset():
    """Every singleton a drive touches, back to where it started.

    Six of them, and forgetting any one makes a later case read an earlier one's leavings: the
    window list, the session preference dict, the thread-keyed macro options, the module
    statics this class keeps its whole dialog state in, the four toolbar constants the pixel
    loop reads, and `IJ.last_error_message` — which `IJ.get_error_message` *clears on read*, so
    a case that raised no error otherwise reports whatever the previous **test file** left
    there. The oracle clears the same field by reflection between cases, so this is the
    symmetric half rather than a workaround.

    **`prefs.reset()` and no `load`.** `prefs.load(None)` runs ij1's own search and finds the
    install's real `IJ_Prefs.txt`, whose foreground and background colours are whatever the
    team last set — and those two are inputs to every pixel of a montage's ground.
    """
    on_path()
    from pyfiji.ij1 import image_plus, macro, montage_maker, prefs, toolbar
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    WindowManager.reset()
    prefs.reset()
    macro.reset()
    montage_maker.reset()
    image_plus.show_listener = None
    IJ.set_macro_running(False)
    toolbar.FOREGROUND_COLOR = (255, 255, 255)          # Prefs.getColor(FCOLOR, white)
    toolbar.BACKGROUND_COLOR = (0, 0, 0)                # Prefs.getColor(BCOLOR, black)
    toolbar.FOREGROUND_VALUE = float("nan")
    toolbar.BACKGROUND_VALUE = float("nan")
    IJ.last_error_message = None


def _apply_toolbar(which: str) -> None:
    """The oracle's `applyToolbar`, field for field."""
    on_path()
    from pyfiji.ij1 import toolbar

    if which == "-":
        return
    if which == "fg":
        toolbar.FOREGROUND_COLOR = (200, 30, 30)
        toolbar.BACKGROUND_COLOR = (20, 20, 90)
        return
    if which == "bgv":
        toolbar.BACKGROUND_VALUE = 7.0
        return
    toolbar.FOREGROUND_VALUE = 251.0                    # "both"
    toolbar.BACKGROUND_VALUE = 7.0


def _dims(imp) -> str:
    return f"{imp.n_channels},{imp.n_slices},{imp.n_frames}"


def _d2s(value) -> str:
    return repr(float(value))


def _jstr(value) -> str:
    """Java's `"" + x`, where a null prints `null` and Python's `str(None)` prints `None`."""
    return "null" if value is None else str(value)


def _sample(plane, x: int, y: int, bits: int) -> str:
    """One probe, in the oracle's spelling for the type.

    `ImageProcessor.get` is unsigned for 8- and 16-bit, the **raw signed int** for RGB
    (`ColorProcessor.java:302-304`, no `&0xffffff`), and `probes` uses `floatToRawIntBits` for
    32-bit so a NaN payload survives.
    """
    v = plane[y, x]
    if bits == 32:
        return str(int(np.float32(v).view(np.int32)))
    if bits == 24:
        # `.view(np.int32)` and not an arithmetic wrap: the opaque alpha makes every packed
        # pixel exceed `Integer.MAX_VALUE`, and Java's `int` is the same 32 bits read signed.
        return str(int(np.uint32(v).view(np.int32)))
    return str(int(v))


def _probe(arr: np.ndarray, bits: int) -> str:
    """The nine probes the oracle records off the **first** plane of the montage."""
    plane = arr[0]
    h, w = plane.shape
    cx, cy = w // 2, h // 2
    points = ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (cx, cy),
              (cx, 0), (0, cy), (w - 1, cy), (cx, h - 1))
    return ",".join(_sample(plane, x, y, bits) for x, y in points)


def _output_fields(out) -> dict:
    """The oracle's `outputFields`, cell for cell."""
    lo, hi = out.display_range()
    cal = out.calibration
    return {"title": out.title,
            "bitDepth": str(out.bit_depth()),
            "w": str(out.width),
            "h": str(out.height),
            "dims": _dims(out),
            "stackSize": str(out.stack_size()),
            "dispMin": _d2s(lo),
            "dispMax": _d2s(hi),
            "isInvertedLut": str(out.is_inverted_lut()).lower(),
            "out_md5": digest(planes_of(out)),
            "probe": _probe(planes_of(out), out.bit_depth()),
            "calWidth": _d2s(cal.pixel_width),
            "calHeight": _d2s(cal.pixel_height),
            "calDepth": _d2s(cal.pixel_depth),
            "calUnit": _jstr(cal.unit),
            # `get_property` and **not** `get_prop`: `:244`'s `setProperty(String,Object)`
            # writes the `properties` map and `get_prop` reads `imageProperties`, the separate
            # string store. The oracle's first run read the second one and answered `null` for
            # a key the class had just written; this side made the same mistake independently.
            "info": _jstr(out.get_property("Info"))}


def _statics_fields() -> dict:
    """The twelve statics in the oracle's spelling.

    Three shapes: a `boolean` prints `true`/`false` where Python prints `True`/`False`, a
    `double` goes through `Double.toString` (which `agrees` parses), and `saveID` is the one
    the oracle reports as a **predicate** — its value is an allocator's counter and grading
    PyFiji's against ij1's would disagree on every case that made an image.
    """
    on_path()
    from pyfiji.ij1 import montage_maker as mm

    out = {}
    for name, attr in mm.STATIC_NAMES.items():
        value = getattr(mm, attr)
        if name == "saveID":
            out[name] = "0" if value == 0 else "nonzero"
        elif isinstance(value, bool):
            out[name] = str(value).lower()
        elif isinstance(value, float):
            out[name] = _d2s(value)
        else:
            out[name] = str(value)
    return out


_CASES: dict[tuple, dict] = {}


def case_key(row: dict[str, str]) -> tuple:
    return (row["group"], row["specimen"], row["door"], row["params"], row["toolbar"],
            row["state"], row["options"])


def case_answers(row: dict[str, str]) -> dict:
    """Every field PyFiji answers for one reference case, computed once and cached.

    A case is a drive, not a cell: the reference spends twenty rows on one `makeMontage2` and
    this would otherwise build the montage twenty times.
    """
    key = case_key(row)
    if key not in _CASES:
        _CASES[key] = _drive(row)
    return _CASES[key]


def _parse_params(s: str):
    p = s.split(",")
    return (int(p[0]), int(p[1]), float(p[2]), int(p[3]), int(p[4]), int(p[5]), int(p[6]),
            p[7] == "true")


def _drive(row: dict[str, str]) -> dict:
    group = row["group"]
    if group == "statics":
        return _drive_statics(row)
    if group == "montage":
        return _drive_montage(row)
    if group == "hyper":
        return _drive_hyper(row)
    if group == "dialog":
        return _drive_dialog(row)
    if group == "run":
        return _drive_run(row)
    raise SystemExit(f"unknown group {group!r} in {REFERENCE.name}")


def _drive_statics(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import montage_maker as mm
    from pyfiji.ij1 import toolbar

    _reset()
    out = {"outcome": "OK"}
    out.update(_statics_fields())
    out["defaultFontSize"] = str(mm.DEFAULT_FONT_SIZE)
    out["hyperstack.initial"] = _jstr(mm.MontageMaker().hyperstack).lower()
    out["Toolbar.foregroundColor"] = _awt_color(toolbar.FOREGROUND_COLOR)
    out["Toolbar.backgroundColor"] = _awt_color(toolbar.BACKGROUND_COLOR)
    out["Toolbar.foregroundValue"] = _d2s(toolbar.FOREGROUND_VALUE)
    out["Toolbar.backgroundValue"] = _d2s(toolbar.BACKGROUND_VALUE)
    return out


def _awt_color(rgb) -> str:
    """`java.awt.Color.toString`, which is what `jstr` prints for the two toolbar colours."""
    r, g, b = (int(v) for v in rgb)
    return f"java.awt.Color[r={r},g={g},b={b}]"


def _drive_montage(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import montage_maker as mm
    from pyfiji.ij1.shortfall import NotTranscribed

    _reset()
    use_fg, tb = row["toolbar"].split("/")
    mm.USE_FOREGROUND_COLOR = use_fg == "true"
    _apply_toolbar(tb)
    params = _parse_params(row["params"])
    imp = image(row["specimen"])
    try:
        out = mm.MontageMaker().make_montage2(imp, *params)
    except NotTranscribed:
        return {"gated": LABEL_GATE}
    answers = {"outcome": "OK"}
    answers.update(_output_fields(out))
    answers["srcDims"] = _dims(imp)
    answers["src_md5"] = digest(planes_of(imp))
    answers["srcCalWidth"] = _d2s(imp.calibration.pixel_width)
    # `getProcessor().getRoi()` on a `Plane` that has no ROI field: ADR 0007 makes the
    # rectangle a parameter, so `:181`'s `resetRoi` is not a statement PyFiji can leave out —
    # there was never a ROI to reset. The cell is the whole plane either way.
    answers["srcRoi"] = f"java.awt.Rectangle[x=0,y=0,width={imp.width},height={imp.height}]"
    return answers


def _drive_hyper(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import montage_maker as mm

    _reset()
    p = row["params"].split(",")
    imp = image(row["specimen"])
    maker = mm.MontageMaker()
    maker.hyperstack = True
    out = maker.make_hyperstack_montage(imp, int(p[0]), int(p[1]), float(p[2]), int(p[3]),
                                        int(p[4]), p[5] == "true")
    answers = {"outcome": "OK"}
    answers.update(_output_fields(out))
    answers["srcDims"] = _dims(imp)
    answers["src_md5"] = digest(planes_of(imp))
    return answers


def _show_into_the_manager():
    """The seam the two sides meet at, and they reach it by different conditions.

    ij1's `show()` takes its `setTempCurrentImage` arm because `IJ.isMacro()` is true and
    there is no ImageJ instance (`ImagePlus.java:496-502`); PyFiji's has only the
    `Interpreter.isBatchMode()` half of that disjunction, so it would ask `show_listener` for a
    window. Installing a listener that registers the image and builds nothing is what
    `grouped_z_project_survey` settled on, and `tests/test_zproject.py` drives the same seam —
    both sides end with the montage as the current image and no frame anywhere.
    """
    on_path()
    from pyfiji.ij1 import image_plus
    from pyfiji.ij1.window_manager import WindowManager

    image_plus.show_listener = lambda i: (WindowManager.set_current_image(i), "shown")[1]


def _front():
    on_path()
    from pyfiji.ij1.window_manager import WindowManager

    return WindowManager.current_image


def _drive_dialog(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import macro, montage_maker as mm
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.shortfall import NotTranscribed
    from pyfiji.ij1.window_manager import WindowManager

    _reset()
    options = "" if row["options"] == "(empty)" else row["options"]
    imp = image(row["specimen"])
    IJ.set_macro_running(True)
    _show_into_the_manager()
    # The **two-argument** form, because the oracle's `setOptions` is
    # `Macro.setOptions(Thread.currentThread(), s)` and the two overloads disagree
    # about the empty string: the one-argument form treats `""` as *no macro* and
    # this one stores it, so `(empty)` is a macro with no keys rather than a click
    # (`ij1/macro.set_options`, #411).
    macro.set_options(options, macro.threading.current_thread())
    WindowManager.set_current_image(None)
    try:
        mm.MontageMaker().make_montage(imp)
    except NotTranscribed:
        return {"gated": LABEL_GATE}
    finally:
        macro.set_options(None, macro.threading.current_thread())
        IJ.set_macro_running(False)
    front = _front()
    answers = {"outcome": "OK",
               "error": _jstr(IJ.get_error_message()),
               "front": "null" if front is None else front.title}
    for name, value in _statics_fields().items():
        answers["static." + name] = value
    if front is not None:
        answers.update(_output_fields(front))
    answers["srcDims"] = _dims(imp)
    answers["src_md5"] = digest(planes_of(imp))
    return answers


def _drive_run(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import macro, montage_maker as mm
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.shortfall import NotTranscribed
    from pyfiji.ij1.window_manager import WindowManager

    _reset()
    options = "" if row["options"] == "(empty)" else row["options"]
    imp = image(row["specimen"])
    IJ.set_macro_running(True)
    _show_into_the_manager()
    WindowManager.set_current_image(imp)
    # The **two-argument** form, because the oracle's `setOptions` is
    # `Macro.setOptions(Thread.currentThread(), s)` and the two overloads disagree
    # about the empty string: the one-argument form treats `""` as *no macro* and
    # this one stores it, so `(empty)` is a macro with no keys rather than a click
    # (`ij1/macro.set_options`, #411).
    macro.set_options(options, macro.threading.current_thread())
    try:
        mm.MontageMaker().run("")
    except NotTranscribed:
        return {"gated": LABEL_GATE}
    finally:
        macro.set_options(None, macro.threading.current_thread())
        IJ.set_macro_running(False)
    front = _front()
    answers = {"outcome": "OK",
               "error": _jstr(IJ.get_error_message()),
               "front": "null" if front is None else front.title,
               "frontIsSource": str(front is imp).lower(),
               # `:62`'s `saveID = imp.getID()` as the **predicate** `:74` uses it as. The raw
               # number is an allocator's counter on both sides and would disagree on every
               # case that made an image; what the field is for is this comparison.
               "saveIDIsSource": str(mm.SAVE_ID == imp.id).lower()}
    for name, value in _statics_fields().items():
        answers["static." + name] = value
    if front is not None and front is not imp:
        answers.update(_output_fields(front))
    answers["srcDims"] = _dims(imp)
    answers["src_md5"] = digest(planes_of(imp))
    return answers


def unescape(value: str) -> str:
    return value.replace("\\t", "\t").replace("\\n", "\n")


def agrees(want: str, got) -> bool:
    """Whether PyFiji's answer is ij1's, with `Double.toString` **parsed** rather than matched.

    The reference writes every `double` through `Double.toString`, which is the shortest
    decimal that round-trips — and Python's `repr` is a different shortest decimal for the same
    64 bits (`1.0E7` against `10000000.0`). So a cell that parses as a number on both sides is
    compared as a number and everything else as a string.

    `NaN` compares equal to `NaN`, because a value that is undefined on both sides is an
    agreement and `==` says otherwise. It is reachable: `f6`'s display range.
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
        print(f'  {r["group"]:7s} {r["specimen"]:6s} {r["door"]:22s} {r["params"]:24s} '
              f'{r["toolbar"]:10s} {r["options"]:34s} {r["field"]}: want {want!r} got {got!r}')
    if len(differ) > 30:
        print(f"  ... and {len(differ) - 30} more")
    return 1 if differ else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/montage-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/montage_reference.js under jjs")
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
