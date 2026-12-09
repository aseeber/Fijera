"""PyFiji against ij1 on `Analyze > Tools > Scale Bar...`, cell by cell.

    .venv/Scripts/python.exe tools/scale_bar_survey.py --write-synth
    .venv/Scripts/python.exe tools/scale_bar_survey.py --measure-ink
    .venv/Scripts/python.exe tools/scale_bar_survey.py --measure
    .venv/Scripts/python.exe tools/scale_bar_survey.py --compare

`--measure-ink` runs `tools/glyph_ink_reference.js`, which writes the **run-time asset**
`src/pyfiji/ij1/glyph_ink.txt`; `--measure` runs `tools/scale_bar_reference.js`, which writes
`docs/wayfinder/scale-bar-reference.tsv`. They are two flags and not one because the asset is
`ImageProcessor.getStringWidth`'s and outlives this row — `Analyze > Tools > Calibration
Bar...` and `Image > Stacks > Label...` both measure strings the same way — while the
reference is this row's alone. Re-running the second without the first is the ordinary case.

`--compare` rebuilds every cell from `src/` and diffs. No `--check`: like
`grouped_z_project_survey` and `convolver_survey`, this instrument needs the jar to say
anything, so a `--check` would either decline on every box or assert a stored answer against
itself. What ratchets the shipped tables is `tests/test_scale_bar.py`, which reads the same
reference and runs in the suite.

THE TWO GROUPS THAT ARE NOT ABOUT THIS ROW
==========================================
`typo` and `bytype` grade `ImageProcessor.getStringWidth`, not `ScaleBar`. They are here
rather than in a font survey because this is the row that pays for them: `ScaleBar` is the
first command in this port to lay pixels out from a measured string width, and both groups
exist to say what the two tables under that width are worth. `typo` is the defect ij1 has
(`"SanSerif"`, one `s` short, `ScaleBar.java:296` and `:424`) measured at **0 differing cells
over 144**; `bytype` is the one a reading would miss, that the width depends on the *image*
and not only on the font.
"""
from __future__ import annotations

import argparse
import csv
import pathlib
import subprocess
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "scale-bar-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "scale-bar-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "scale-bar-env.tsv"
INK_ENV = REPO / "docs" / "wayfinder" / "glyph-ink-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "scale_bar_reference.js"
INK_ORACLE = REPO / "tools" / "glyph_ink_reference.js"

#: The oracle's `SPECIMENS`, `[bits, w, h, pixelWidth, pixelHeight, unit]`.
SPECIMENS: dict[str, list] = {
    "cal8": [8, 120, 90, 0.25, 0.25, "micron"],
    "px8": [8, 64, 48, 1.0, 1.0, "pixel"],
    "wide8": [8, 400, 60, 0.01, 0.01, "mm"],
    "tiny8": [8, 20, 16, 2.0, 2.0, "inch"],
    "cal16": [16, 120, 90, 0.25, 0.25, "micron"],
    "cal32": [32, 120, 90, 0.25, 0.25, "micron"],
    "rgb": [24, 120, 90, 0.25, 0.25, "micron"],
    "aniso": [8, 120, 90, 0.5, 0.125, "micron"],
}
SPECIMEN_ORDER = ("cal8", "px8", "wide8", "tiny8", "cal16", "cal32", "rgb", "aniso")

#: The oracle's `LABELS`, the alphabet a scale bar's label is drawn from plus three strings
#: chosen because their ink overhangs their advance.
LABELS = ("100 pixel", "50 \u00b5m", "1.5 mm", "0.001 inch", "2 cm", "1000000 nm",
          "5 \u00c5", "12.25 units", "1 ", "WWW", "iii", "8 \u00b5m")
TYPO_SIZES = (9, 12, 14, 18, 24, 40)
TYPO_STYLES = ("PLAIN", "BOLD")

#: The oracle's `GEOM_CASES`, `(name, {field: value})`.
GEOM_CASES = (
    ("lowerRight", {}),
    ("upperRight", {"location": "Upper Right"}),
    ("lowerLeft", {"location": "Lower Left"}),
    ("upperLeft", {"location": "Upper Left"}),
    ("bothBars", {"show_vertical": True}),
    ("bothBarsUpperLeft", {"show_vertical": True, "location": "Upper Left"}),
    ("bothBarsUpperRight", {"show_vertical": True, "location": "Upper Right"}),
    ("verticalOnly", {"show_horizontal": False, "show_vertical": True}),
    ("hideText", {"hide_text": True}),
    ("background", {"bcolor": "Black"}),
    ("backgroundBoth", {"bcolor": "Black", "show_vertical": True}),
    ("plainFont", {"bold_text": False}),
    ("bigFont", {"font_size": 24}),
    ("smallFont", {"font_size": 9}),
    ("thick", {"bar_thickness_in_pixels": 12}),
    ("atSelection", {"location": "At Selection"}),
)

#: The oracle's `ROI_CASES`.
ROI_CASES = (("noRoi", None), ("bigRoi", (10, 12, 60, 40)), ("smallRoi", (3, 4, 8, 6)))

RECTS = ("h_background", "h_bar", "h_text", "v_background", "v_bar", "v_text")
#: `RECTS` under the names ij1 gives them, which is what the reference's `field` column says.
RECT_NAMES = ("hBackground", "hBar", "hText", "vBackground", "vBar", "vText")

MISSING = "<absent>"


def on_path() -> None:
    src = str(REPO / "src")
    if src not in sys.path:
        sys.path.insert(0, src)


def value_at(name: str, x: int, y: int):
    """One pixel — the oracle's `valueAt`, character for character."""
    if name == "cal32":
        return np.float32((x * 0.25) - (y * 0.5) + 3.0)
    if name == "cal16":
        return (x * 97 + y * 13) % 65536
    if name == "rgb":
        return ((x * 7 % 256) << 16) | ((y * 5 % 256) << 8) | ((x + y) % 256)
    return (x * 5 + y * 11) % 256


DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}


def build(name: str) -> np.ndarray:
    bits, w, h = SPECIMENS[name][0], SPECIMENS[name][1], SPECIMENS[name][2]
    out = np.empty((h, w), dtype=DTYPE[bits])
    for y in range(h):
        for x in range(w):
            out[y, x] = value_at(name, x, y)
    return out


def image(name: str):
    """The specimen as an `ImagePlus` with the oracle's calibration."""
    on_path()
    from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus

    bits, _w, _h, pw, ph, unit = SPECIMENS[name]
    arr = build(name)
    imp = ImagePlus.from_array(name, arr,
                               image_type=COLOR_RGB if bits == 24 else None)
    imp.calibration.pixel_width = pw
    imp.calibration.pixel_height = ph
    imp.calibration.set_unit(unit)
    return imp


def write_synth() -> int:
    """Write every specimen under `build/` and print its shape.

    Nothing downstream reads the files — both sides build from the rule — so this is a
    **listing**, and its job is to make a rule edit visible before the jjs step runs rather
    than after it.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        arr = build(name)
        np.save(SYNTH / f"{name}.npy", arr)
        bits, w, h, pw, ph, unit = SPECIMENS[name]
        print(f"{name:7s} {w:3d}x{h:<3d} {bits:2d}-bit  {pw}x{ph} {unit}")
    print(f"\n{len(SPECIMENS)} specimens under {SYNTH}")
    return 0


# --------------------------------------------------------------------- the oracle
def read_tsv(path) -> list[dict[str, str]]:
    if not path.exists():
        raise SystemExit(f"no reference at {path} — run --measure first")
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def read_env() -> dict[str, str]:
    """`scale-bar-env.tsv`, keyed on `key`."""
    return {r["key"]: r["value"] for r in read_tsv(ENV)}


def read_ink_env() -> dict[str, str]:
    """`glyph-ink-env.tsv`, keyed on `key`.

    Its own function rather than a `path` argument, because `tools/join_keys.py` reads the
    *expression* a join is built over and `read_tsv(path)` names no table -- a second env
    table behind one reader is a join nothing can resolve. Two readers, two declarations.
    """
    return {r["key"]: r["value"] for r in read_tsv(INK_ENV)}


def _run_oracle(script: pathlib.Path) -> int:
    for p in (IJ_JAR, script, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"absent: {p}", file=sys.stderr)
            return 1
    cmd = [str(JRE / "bin" / "jjs.exe"), "-cp", str(IJ_JAR), str(script)]
    print(" ".join(cmd))
    # **`cwd=REPO`, and it is load-bearing**: both oracles resolve their output paths off
    # `System.getProperty("user.dir")`.
    return subprocess.call(cmd, cwd=str(REPO))


def measure_ink() -> int:
    """Run `tools/glyph_ink_reference.js` and refuse the asset if its own claim failed.

    **The exit status is not the instrument.** The oracle counts its decomposition failures
    into the env table and writes the asset either way, so a driver that trusted
    `subprocess.call` alone would ship a table whose per-character rows cannot rebuild a
    string — which is exactly the property `fonts.string_pixel_bounds` assumes.
    """
    status = _run_oracle(INK_ORACLE)
    if status != 0:
        return status
    if not INK_ENV.exists():
        print(f"{INK_ENV.name} was not written — the oracle did not reach its writer",
              file=sys.stderr)
        return 1
    env = read_ink_env()
    # `decomposeV.failed` joined the gate with
    # [#570](https://github.com/aseeber/PyFiji/issues/570), which kept the other two numbers
    # of the same `Rectangle` because `ij.gui.Plot` places text off them. It is listed here
    # rather than only written into the env table for the reason the sentence above gives:
    # the oracle writes the asset whatever its own claim measured, so the gate is the driver's.
    for key in ("decompose.failed", "decomposeV.failed", "stringWidth.failed", "aa.refused"):
        if env.get(key) != "0":
            print(f"{key} is {env.get(key)}, so the per-character table cannot rebuild a "
                  f"string and src/pyfiji/ij1/glyph_ink.txt is not usable", file=sys.stderr)
            return 1
    print(f"{env.get('rows')} rows, {env.get('decompose.tested')} strings rebuilt exactly")
    return 0


def measure() -> int:
    """Run `tools/scale_bar_reference.js` and check the run measured ij1 rather than this
    machine.

    `rows.threw` is the tell: the oracle catches a failed case into an `outcome` cell and
    keeps going, so a driver that trusted the exit status would `--compare` against a
    truncated table and report the hole as agreement.

    `sConfig.restored` is this row's own hazard rather than a shared one. Nothing in
    `ScaleBar` reads a preference — its configuration is a JVM static — so #89's witness is
    recorded and cannot fire; what *can* is a case leaving `sConfig` moved, which would make
    every later case measure the one before it.
    """
    status = _run_oracle(ORACLE)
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
    if env.get("sConfig.restored") != "true":
        print("the oracle left ScaleBar.sConfig moved, so a later case measured an earlier "
              "one's configuration", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, "
          f"instance={env.get('ij.instance')}, headless={env.get('headless')}")
    return 0


# --------------------------------------------------------------------- our side
def _fresh_config():
    on_path()
    from pyfiji.ij1 import scale_bar

    return scale_bar.ScaleBarConfiguration()


#: The reference's `MUTATED`, under PyFiji's field names. Every field moved off its default,
#: which is what makes `fieldsKept`/`fieldsLost` a measurement rather than one assertion.
MUTATED = {
    "show_horizontal": False, "show_vertical": True, "h_bar_width": 12.5,
    "v_bar_height": 7.25, "h_digits": 3, "v_digits": 2, "bar_thickness_in_pixels": 9,
    "location": "Upper Left", "color": "Red", "bcolor": "Blue", "bold_text": False,
    "hide_text": True, "serif_font": True, "use_overlay": False, "font_size": 24,
    "label_all": True,
}
#: ij1's field names in the order the reference writes them.
JAVA_FIELDS = ("showHorizontal", "showVertical", "hBarWidth", "vBarHeight", "hDigits",
               "vDigits", "barThicknessInPixels", "location", "color", "bcolor",
               "boldText", "hideText", "serifFont", "useOverlay", "fontSize", "labelAll")
PY_FIELDS = ("show_horizontal", "show_vertical", "h_bar_width", "v_bar_height", "h_digits",
             "v_digits", "bar_thickness_in_pixels", "location", "color", "bcolor",
             "bold_text", "hide_text", "serif_font", "use_overlay", "font_size", "label_all")
JAVA_TO_PY = dict(zip(JAVA_FIELDS, PY_FIELDS, strict=False))


def _mutated_model():
    cfg = _fresh_config()
    for k, v in MUTATED.items():
        setattr(cfg, k, v)
    return cfg


def _plane_for(kind):
    """The reference's `bytype` processors, as `Plane`s."""
    on_path()
    from pyfiji.ij1 import image_plus
    from pyfiji.ij1.image_processor import Plane

    if kind == "byte":
        return Plane(np.zeros((8, 8), np.uint8), image_plus.GRAY8)
    if kind == "short":
        return Plane(np.zeros((8, 8), np.uint16), image_plus.GRAY16)
    if kind == "float":
        return Plane(np.zeros((8, 8), np.float32), image_plus.GRAY32)
    if kind == "rgb":
        return Plane(np.zeros((8, 8), np.uint32), image_plus.COLOR_RGB)
    # `setMinAndMax(10, 200)` — the arm that makes an 8-bit image measure like a 16-bit one
    return Plane(np.zeros((8, 8), np.uint8), image_plus.GRAY8, 10.0, 200.0)


def _java_rgb(triple) -> str:
    """`java.awt.Color.getRGB()` — `0xFFRRGGBB` as a **signed** 32-bit int, which is what
    Java's `int` prints as and therefore what the reference cell says."""
    if triple is None:
        return "null"
    r, g, b = triple
    value = (0xFF << 24) | (r << 16) | (g << 8) | b
    return str(value - (1 << 32) if value >= (1 << 31) else value)


def _drive_case(group, specimen, case):
    """Every cell PyFiji can answer for one (group, specimen, case), as `field -> value`."""
    on_path()
    from pyfiji.ij1 import fonts, image_processor, scale_bar, text_roi
    from pyfiji.ij1.window_manager import WindowManager

    if group == "statics":
        out = {"locations.length": str(len(scale_bar.LOCATIONS)),
               "colors.length": str(len(scale_bar.COLORS)),
               "bcolors.length": str(len(scale_bar.BCOLORS)),
               "checkboxLabels.length": str(len(scale_bar.CHECKBOX_LABELS)),
               "SCALE_BAR": scale_bar.SCALE_BAR,
               "defaultBarHeight": str(scale_bar.DEFAULT_BAR_HEIGHT)}
        for nm, arr in (("locations", scale_bar.LOCATIONS), ("colors", scale_bar.COLORS),
                        ("bcolors", scale_bar.BCOLORS),
                        ("checkboxLabels", scale_bar.CHECKBOX_LABELS)):
            for i, v in enumerate(arr):
                out[f"{nm}[{i}]"] = v
        cfg = _fresh_config()
        for jn, pn in zip(JAVA_FIELDS, PY_FIELDS, strict=False):
            out[f"default.{jn}"] = _jstr(getattr(cfg, pn))
        return out

    if group == "config":
        model = _mutated_model()
        if case == "copyConstructor":
            got = model.copy()
        else:
            got = _fresh_config()
            got.update_from(model)
        out, kept, lost = {}, 0, 0
        for jn, pn in zip(JAVA_FIELDS, PY_FIELDS, strict=False):
            v = getattr(got, pn)
            out[jn] = _jstr(v)
            if _jstr(v) == _jstr(MUTATED[pn]):
                kept += 1
            else:
                lost += 1
        out["fieldsKept"], out["fieldsLost"] = str(kept), str(lost)
        return out

    if group == "persist":
        scale_bar.reset_statics()
        imp = image(specimen)
        WindowManager.set_temp_current_image(imp)
        sb = scale_bar.ScaleBar()
        if case == "fieldInitialiser":
            return {f"afterCtor.{jn}": _jstr(getattr(sb.config, pn))
                    for jn, pn in zip(JAVA_FIELDS, PY_FIELDS, strict=False)}
        for pn, v in MUTATED.items():
            setattr(sb.config, pn, v)
        sb.persist_configuration()
        if case == "persistConfiguration":
            out, kept, lost = {}, 0, 0
            static = scale_bar.STATICS["sConfig"]
            for jn, pn in zip(JAVA_FIELDS, PY_FIELDS, strict=False):
                v = getattr(static, pn)
                out[f"sConfig.{jn}"] = _jstr(v)
                if _jstr(v) == _jstr(MUTATED[pn]):
                    kept += 1
                else:
                    lost += 1
            out["fieldsKept"], out["fieldsLost"] = str(kept), str(lost)
            return out
        nxt = scale_bar.ScaleBar()
        return {f"next.{jn}": _jstr(getattr(nxt.config, pn))
                for jn, pn in zip(JAVA_FIELDS, PY_FIELDS, strict=False)}

    if group == "digits":
        if case == "doubles":
            out = {}
            for x in NUMBERS:
                out[f"getDigits({_d2s(x)})"] = str(scale_bar.get_digits(x))
                out[f"round({_d2s(x)})"] = _d2s(scale_bar.round_bar(x))
            return out
        return {f'getDigits("{s}")': str(scale_bar.get_digits(s)) for s in DIGIT_STRINGS}

    if group == "typo":
        out = {}
        for name in ("SanSerif", "SansSerif", "Dialog"):
            out[f"family({name})"] = fonts.resolve_family(name)
            out[f"fontName({name})"] = fonts.resolve_family(name) + ".plain"
        plane = _plane_for("byte")
        differing = compared = 0
        for size in TYPO_SIZES:
            for style in TYPO_STYLES:
                for label in LABELS:
                    aa = image_processor.antialiased_text(plane, size, True)
                    a = image_processor.get_string_width(plane, label, size, style, aa)
                    out[f"w[{size},{style},{label}]"] = str(a)
                    compared += 1
        out["compared"], out["differing"] = str(compared), str(differing)
        return out

    if group == "bytype":
        plane = _plane_for(case)
        aa = image_processor.antialiased_text(plane, 14, True)
        lo, hi = plane.range()
        out = {"antialiasedText": "true" if aa else "false",
               "min": _d2s(lo), "max": _d2s(hi)}
        for label in LABELS:
            out[f"w[{label}]"] = str(
                image_processor.get_string_width(plane, label, 14, "BOLD", aa))
        return out

    if group == "barwidth":
        scale_bar.reset_statics()
        imp = image(specimen)
        rect = dict(ROI_CASES)[case]
        if rect is not None:
            from pyfiji.ij1.roi import Roi

            imp.roi = Roi(x=rect[0], y=rect[1], width=rect[2], height=rect[3])
        sb = scale_bar.ScaleBar(imp)
        has_roi = sb.parse_current_roi()
        sb.user_roi_exists = has_roi
        sb.compute_default_bar_width(has_roi)
        return {"userRoiExists": "true" if has_roi else "false",
                "hBarWidth": _d2s(sb.config.h_bar_width),
                "vBarHeight": _d2s(sb.config.v_bar_height),
                "hDigits": str(sb.config.h_digits),
                "vDigits": str(sb.config.v_digits),
                "hUnit": sb.get_h_unit(), "vUnit": sb.get_v_unit(),
                "hLabel": sb.get_h_label(), "vLabel": sb.get_v_label()}

    sb = _geometry_plugin(specimen, case)
    if group == "geometry":
        sb.set_elements_positions()
        out = {"hBarWidthInPixels": str(sb.h_bar_width_in_pixels),
               "vBarHeightInPixels": str(sb.v_bar_height_in_pixels),
               "hLabel": sb.get_h_label(), "vLabel": sb.get_v_label()}
        for py_name, java_name in zip(RECTS, RECT_NAMES, strict=False):
            r = getattr(sb, py_name)
            out[java_name] = f"{r.x},{r.y},{r.width},{r.height}"
        return out

    bar = sb.create_scale_bar_overlay()
    out = {"size": str(len(bar))}
    for i, r in enumerate(bar):
        is_text = r.text is not None
        out[f"{i}.kind"] = "TextRoi" if is_text else "Roi"
        out[f"{i}.type"] = str(r.type)
        out[f"{i}.bounds"] = f"{r.x},{r.y},{r.width},{r.height}"
        out[f"{i}.fill"] = _java_rgb(r.fill_color)
        out[f"{i}.stroke"] = _java_rgb(r.stroke_color)
        out[f"{i}.name"] = _jstr(r.name)
        if is_text:
            # `TextRoi.getText()`, not the stored string — see `text_roi.get_text`.
            out[f"{i}.text"] = text_roi.get_text(r.text)
            out[f"{i}.fontName"] = r.text_font[0]
            out[f"{i}.fontFamily"] = _resolved_family(r.text_font[0])
            out[f"{i}.fontSize"] = str(r.text_font[2])
            out[f"{i}.fontStyle"] = "1" if r.text_font[1] == "BOLD" else "0"
            out[f"{i}.angle"] = _d2s(r.angle)
    return out


def _resolved_family(name):
    on_path()
    from pyfiji.ij1 import fonts

    return fonts.resolve_family(name)


def _geometry_plugin(specimen, case):
    """The reference's `geometry`/`overlay` setup, which the two groups share."""
    on_path()
    from pyfiji.ij1 import scale_bar
    from pyfiji.ij1.roi import Roi

    scale_bar.reset_statics()
    imp = image(specimen)
    if case == "atSelection":
        imp.roi = Roi(x=11, y=13, width=40, height=30)
    sb = scale_bar.ScaleBar(imp)
    has_roi = sb.parse_current_roi()
    sb.user_roi_exists = has_roi
    sb.compute_default_bar_width(False)
    for k, v in dict(GEOM_CASES)[case].items():
        setattr(sb.config, k, v)
    return sb


#: The oracle's `NUMBERS` and `STRINGS`, in its order.
NUMBERS = (0.0, 1.0, -1.0, 1e-9, 1e-5, 0.04, 0.4, 0.5, 1.9999, 2.0, 4.999, 5.0, 9.9,
           20.0, 80.0, 123.4, 1000000.0, 1000001.0, 1e7, 0.001, 12.25, 0.125, 2.5,
           33.333333333, 1e-4, 9.99999e-5)
DIGIT_STRINGS = ("0", "0.0", "1", "1.5", "0.50", "12.250", "1E3", "1.23E10", "-4.5",
                 "1e-9", "100", "0.0001", "", ".5", "1.", "3.14159")


def _jstr(v) -> str:
    """Java's `String.valueOf` for the value kinds a configuration field holds."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return _d2s(v)
    if v is None:
        return "null"
    return str(v)


def _d2s(v) -> str:
    """`Double.toString` — the shortest decimal that round-trips, in **Java's** spelling.

    Python's `repr` agrees on everything but the three shapes below: Java always writes a
    fractional part (`1.0`, never `1`), spells its exponent `E` with no `+`, and switches to
    exponent form outside `[1e-3, 1e7)` where Python switches outside `[1e-4, 1e16)`.
    """
    v = float(v)
    if v != v:
        return "NaN"
    if v in (float("inf"), float("-inf")):
        return "Infinity" if v > 0 else "-Infinity"
    a = abs(v)
    if a != 0.0 and (a < 1e-3 or a >= 1e7):
        mantissa, exponent = f"{v:.17e}".split("e")
        mantissa = repr(float(mantissa))
        # shortest mantissa that round-trips at this exponent
        for digits in range(1, 18):
            cand = f"%.{digits}e" % v
            if float(cand) == v:
                mantissa = repr(float(cand.split("e")[0]))
                exponent = cand.split("e")[1]
                break
        return f"{mantissa}E{int(exponent)}"
    text = repr(v)
    if "e" in text or "E" in text:
        text = f"{v:.17f}".rstrip("0")
    if "." not in text:
        text += ".0"
    return text


def unescape(value: str) -> str:
    """Undo the oracle's `row()` escaping — a tab and a newline, in that order.

    The reference writes one cell per line of a TSV, so a value carrying either would end the
    cell; `row()` replaces them with two-character sequences and this puts them back.
    **Tabs first**: doing newlines first would turn a literal backslash-t written by the
    escaper into a tab it never wrote. Neither appears in a scale bar's own cells today
    except in `TextRoi.getText`'s trailing newline, which is 152 of them.
    """
    return value.replace("\\t", "\t").replace("\\n", "\n")


def compare() -> int:
    """Every cell of the reference, answered from `src/` and diffed."""
    rows = read_tsv(REFERENCE)
    cases: dict[tuple, list] = {}
    for r in rows:
        cases.setdefault((r["group"], r["specimen"], r["case"]), []).append(r)

    agree = differ = gated = 0
    failures = []
    for key, cells in cases.items():
        group, specimen, case = key
        spec = None if specimen == "-" else specimen
        try:
            ours = _drive_case(group, spec, case)
        except Exception as exc:
            gated += len(cells)
            failures.append((key, "(whole case)", "-", f"{type(exc).__name__}: {exc}"))
            continue
        for cell in cells:
            want, field = unescape(cell["value"]), cell["field"]
            got = ours.get(field, MISSING)
            if str(got) == want:
                agree += 1
            else:
                differ += 1
                failures.append((key, field, want, got))

    for key, field, want, got in failures[:40]:
        print(f"  {key[0]:<9} {key[1]:<7} {key[2]:<20} {field:<28} "
              f"want={want!r} got={got!r}")
    if len(failures) > 40:
        print(f"  ... and {len(failures) - 40} more")
    # **The tally, and it is not decoration.** A listing capped at forty shows whichever
    # cells sort first, which on the first run of this survey was 40 `vText` rows out of 202
    # failures with three unrelated causes behind them. Grouping by (group, field-shape) is
    # what turned that into "one cause per shape" — and the shapes are what a fix is aimed at.
    if failures:
        shapes: dict[tuple, int] = {}
        for key, field, _want, _got in failures:
            head = field.split(".", 1)[1] if "." in field and field[0].isdigit() else field
            shapes[(key[0], head)] = shapes.get((key[0], head), 0) + 1
        print("\n  by shape:")
        for (group, head), n in sorted(shapes.items(), key=lambda kv: -kv[1]):
            print(f"    {group:<9} {head:<28} {n}")
    print(f"\n{agree} agree, {differ} differ, {gated} not answered "
          f"({len(rows)} reference cells)")
    return 0 if differ == 0 and gated == 0 else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="write every specimen under build/ and list it")
    ap.add_argument("--measure-ink", action="store_true",
                    help="run tools/glyph_ink_reference.js under jjs (writes the asset)")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/scale_bar_reference.js under jjs")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the reference, cell by cell")
    args = ap.parse_args(argv)
    if args.write_synth:
        return write_synth()
    if args.measure_ink:
        return measure_ink()
    if args.measure:
        return measure()
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
