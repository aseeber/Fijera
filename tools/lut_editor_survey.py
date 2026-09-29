"""Diff PyFiji's one `ij.plugin.LUT_Editor` row against ij1 1.54p, cell for cell.

    .venv/Scripts/python.exe tools/lut_editor_survey.py --measure
    .venv/Scripts/python.exe tools/lut_editor_survey.py --compare

`--measure` runs `tools/lut_editor_reference.js` under the bundled JRE's `jjs` with
`ij-1.54p.jar` on the classpath and **no Fiji anywhere** — `docs/agents/measuring.md` §3, and
`tools/fiji_locks.py --census` puts the oracle in the *neither* bucket. It is a flag rather
than a command line in a comment for `convolver_survey`'s reason: an unattended agent cannot
type a `jjs` command line, and the same measurement behind a tool's flag can.

WHAT THE `row` GROUP GRADES, AND WHAT THE COMMITTED CELL COULD NOT SEE
======================================================================
`docs/wayfinder/command-effects.tsv:175` is this row driven by a running Fiji months earlier.
Its after-side carries three fields — `img.dmin`, `img.dmax`, `img.thr` — and **not** `img.lut`,
which is in `command_effects.js`' `KEYS` and was sampled on both passes. That absence is the
row's own doing rather than the harness's: `applyLUT` (`:428-430`) builds a *new*
`IndexColorModel` out of the *same* three byte arrays, so `lutStr` digests identical bytes and
the field does not move. The only trace the recorded click left is the threshold, cleared as a
side effect of `ImageProcessor.setColorModel` (`:196`).

So this survey grades the row on four terms where that cell has three, and
`tests/test_lut_editor.py` joins the two: the three the running Fiji saw must agree with it, and
`post.lut` must equal `pre.lut` — which is the assertion that says why the cell is short.

JAVA'S DOUBLE DIVISION, WHICH PYTHON'S IS NOT
==============================================
`SplineFitter.evalSpline` divides by `x[rs]-x[ls]`, and `scaleUsingSplineFitting` can hand it
repeated knots: `xValues[i] = (int)(i*newSize/(mapSize-1))` collides whenever `newSize<mapSize`.
Java answers `Infinity`/`NaN` and carries on; Python raises `ZeroDivisionError`. `jdiv` below is
the four-line bridge, and `docs/wayfinder/lut-editor-rows.md` §6 is why the arm is unreachable
through `scale` and measured anyway.

NO `--check`
============
`tests/test_lut_editor.py` reads the committed reference and makes the same comparison, so the
ratchet is a test rather than a flag here. `command_lister_survey` and `convolver_survey` are the
precedent, and the consequence is worth stating because it is easy to get backwards: a
`tools/*.py` holding the double-quoted literal for that flag would join `check_sweep`'s
population and move the running total in `CLAUDE.md`. This one does not, and the total was read
off the tool rather than off the sentence.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

REFERENCE = REPO / "docs" / "wayfinder" / "lut-editor-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "lut-editor-env.tsv"
EFFECTS = REPO / "docs" / "wayfinder" / "command-effects.tsv"

#: The JRE and the jar `--measure` drives, spelled the way every `.js` reference in this tree
#: spells them. `docs/agents/measuring.md` §3.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "lut_editor_reference.js"

#: The label this survey is about, and its row in `command-effects.tsv`.
LABEL = "Edit LUT..."


def unescape(cell: str) -> str:
    """The reference writes `\\t` and `\\n` so a cell holding either stays one cell.

    One cell needs it today — `literal/buttons`, which is the four button labels joined by
    tabs — and it is here rather than at that one call site because a table whose writer
    escapes and whose reader does not is wrong in a way that shows up as a *value* mismatch.
    """
    return cell.replace("\\n", "\n").replace("\\t", "\t")


def read_reference() -> list[dict[str, str]]:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run --measure first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def read_env() -> dict[str, str]:
    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def effects_row() -> dict[str, str]:
    """`command-effects.tsv`'s one row for this label — the running Fiji's own cell."""
    with EFFECTS.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["label"] == LABEL:
                return r
    raise SystemExit(f"{EFFECTS.name} has no row labelled {LABEL!r}")


def cells(after: str) -> dict[str, str]:
    """`afterSide`'s `k=v; k=v` encoding, `command_effects.js:1841-1854`."""
    out = {}
    for part in after.split(";"):
        part = part.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            out[k] = v
    return out


def measure() -> int:
    """Run the oracle under `jjs` and check the run measured ij1 rather than this machine.

    One env assertion, and it is #426's sharper form of #89's: `prefs.gained` names every key
    the run put into `Prefs.ijPrefs`, so a table built after this JVM read the desktop's
    `IJ_Prefs.txt` is refused rather than committed. `LUT_Editor.java` names `Prefs` nowhere,
    but the oracle resolves `ij.ImagePlus` and `new ImagePlus(String)` is one statement from
    `ij.io.Opener` (#84) — so the witness is taken rather than argued.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`.
    """
    for p in (IJ_JAR, ORACLE, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"absent: {p}", file=sys.stderr)
            return 1
    # One jar, because `jjs -cp "a;b"` dies with `Illegal char <:>` — Nashorn hands the whole
    # string to `Paths.get` rather than splitting on `File.pathSeparator`.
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
    if env.get("prefs.loaded") != "false":
        print("the JVM loaded this machine's IJ_Prefs.txt, so the run measured this machine "
              f"and not ij1 (#89) — keys gained: {env.get('prefs.gained')}", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows over {env.get('specimens')}, preferences not read")
    return 0


# ---------------------------------------------------------------------------
# PyFiji's side


def port_answer(row: dict[str, str]):
    """PyFiji's answer for one reference row.

    One function rather than a branch per group at the call site, so `--compare` and
    `tests/test_lut_editor.py` cannot drift into asking two different questions of the same
    table.
    """
    from pyfiji.ij1 import lut_editor as le

    group, case, field = row["group"], row["case"], row["field"]

    if group == "literal":
        return _literal(le, case)
    if group == "row":
        return _row(le, case, field)
    if group == "zone":
        x, y = (int(v) for v in case.split(","))
        return str(le.get_mouse_zone(x, y))
    if group == "ramp":
        return _ramp(le, case, field)
    if group == "invert":
        return _invert(le, case, field)
    if group == "scale":
        return _scale(le, case, field)
    if group == "spline":
        return _spline(case)
    if group == "index":
        return _index(le, case)
    if group == "apply":
        return _apply(le, case, field)
    if group == "cancel":
        return _cancel(le, case, field)
    if group == "updatelut":
        return _updatelut(le, case, field)
    raise SystemExit(f"unknown group {group!r} in {REFERENCE.name}")


def triple_digest(reds, greens, blues, n: int) -> str:
    """`lutStr`'s digest over three byte sequences — `command_effects.js:1226-1236`."""
    md = hashlib.sha256()
    md.update(bytes(int(v) & 255 for v in reds[:n]))
    md.update(bytes(int(v) & 255 for v in greens[:n]))
    md.update(bytes(int(v) & 255 for v in blues[:n]))
    return f"{n}:{md.hexdigest()[:8]}"


def lut_str(imp) -> str:
    """`command_effects.js`' `img.lut` for a PyFiji image."""
    palette = imp.color_model.palette
    return triple_digest(palette[:, 0], palette[:, 1], palette[:, 2], len(palette))


def thr_str(imp) -> str:
    """`command_effects.js:1753-1757` for a PyFiji image."""
    from pyfiji.ij1.image_plus import NO_THRESHOLD

    if imp.min_threshold == NO_THRESHOLD:
        return "none"
    return f"{_num(imp.min_threshold)}-{_num(imp.max_threshold)}"


def _num(v) -> str:
    """Nashorn prints a Java `double` as a JavaScript number — `docs/agents/measuring.md` §1."""
    f = float(v)
    return str(int(f)) if f == int(f) else repr(f)


def sample(reds, greens, blues, idx) -> str:
    return " ".join(f"{k}:{int(reds[k]) & 255},{int(greens[k]) & 255},{int(blues[k]) & 255}"
                    for k in idx)


def _literal(le, case: str) -> str:
    table = {
        "entryWidth": str(le.ENTRY_WIDTH),
        "entryHeight": str(le.ENTRY_HEIGHT),
        "rows": str(le.ROWS),
        "columns": str(le.COLUMNS),
        "preferredSize": "{}x{}".format(*le.preferred_size()),
        "minimumSize": "{}x{}".format(*le.minimum_size()),
        "choices[0]": le.CHOICES[0],
        "choices[1]": le.CHOICES[1],
        "choices[2]": le.CHOICES[2],
        "scaleMethod": le.default_scale_method(),
        "title": le.TITLE,
        "buttons": "\t".join(le.BUTTONS),
        "buttonGrid": le.BUTTON_GRID,
        "panelInsets": le.PANEL_INSETS,
        "msg.noImage": le.NO_IMAGES,
        "msg.rgb": le.RGB_MESSAGE,
        "msg.mapSize": le.MAP_SIZE_MESSAGE,
        "editedSuffix": le.EDITED_SUFFIX,
        "nameKey": le.NAME_KEY,
        "resize.numeric": le.RESIZE_NUMERIC,
        "resize.choice": le.RESIZE_CHOICE,
    }
    return table[case]


def specimen(name: str):
    """The reference's five specimens, rebuilt in Python.

    `a` and `b` are ADR 0014's, out of `command_effects.js:1922-1955` — the same arithmetic
    `tools/surface_plotter_reference.js` copied, so the two ports agree by construction rather
    than by coincidence.
    """
    import numpy as np

    from pyfiji.ij1 import image_plus as ip_mod
    from pyfiji.ij1 import lut as lut_module
    from pyfiji.ij1.image_processor import NO_LUT_UPDATE

    def grey():
        i = np.arange(256, dtype=np.uint8)
        return np.stack([i, i, i], axis=1)

    def fire():
        i = np.arange(256)
        return np.stack([i, i // 2, 255 - i], axis=1).astype(np.uint8)

    def short_palette():
        i = np.arange(40)
        return np.stack([(i * 6) & 255, (255 - i * 6) & 255, (i * 13) % 256],
                        axis=1).astype(np.uint8)

    if name == "a":
        z, y, x = np.mgrid[1:18, 0:64, 0:64]
        planes = ((x * 4 + y * 7 + z * 11) % 256).astype(np.uint8)
        planes[0, 0, 0] = 0
        planes[0, 0, 1] = 255
        planes[0, 0, 2] = 127
        planes[0, 0, 3] = 128
        imp = ip_mod.ImagePlus("s", planes, luts=[lut_module.Lut(grey())])
        imp.set_threshold(51, 199, NO_LUT_UPDATE)
        return imp
    if name == "b":
        z, y, x = np.mgrid[1:17, 0:64, 0:96]
        first = 61000 + ((x * 5 + y * 13) % 2000)
        rest = 60000 + ((x * 5 + y * 13 + z * 29) % 5536)
        planes = np.where(z == 1, first, rest).astype(np.uint16)
        planes[1, 0, 0] = 65535
        planes[1, 0, 1] = 60000
        imp = ip_mod.ImagePlus("s", planes)
        imp.set_display_range(60000, 65535)
        imp.set_threshold(61259, 62009, NO_LUT_UPDATE)
        return imp
    y, x = np.mgrid[0:40, 0:48]
    if name == "cal":
        from pyfiji.ij1 import calibration as cal_mod

        plane = (1000 + ((x * 5 + y * 13) % 3000)).astype(np.uint16)
        imp = ip_mod.ImagePlus("s", plane)
        cal = cal_mod.Calibration(imp)
        cal.set_function(cal_mod.STRAIGHT_LINE, [10.0, 0.25], "OD")
        imp.calibration = cal
        imp.set_display_range(1000, 3999)
        return imp
    plane = ((x * 4 + y * 7 + 11) % 256).astype(np.uint8)
    palette = fire() if name == "fire" else short_palette()
    imp = ip_mod.ImagePlus("s", plane, luts=[lut_module.Lut(palette)])
    if name == "fire":
        imp.set_threshold(10, 20, NO_LUT_UPDATE)
    return imp


def _row(le, case: str, field: str) -> str:
    imp = specimen(case)
    stage, name = field.split(".", 1) if "." in field else ("", field)
    if stage == "pre":
        return _row_field(imp, name)
    if imp.bit_depth() != 8:
        imp.reset_min_and_max()                                       # :31
        imp.update_and_draw()                                         # :32
    if stage == "reset":
        return _row_field(imp, name)
    panel = le.ColorPanel(imp)                                        # :35
    if field == "mapSize":
        return str(panel.get_map_size())
    if panel.get_map_size() != 256:                                   # :36-39
        if field == "verdict":
            return "refused"
        return _row_field(imp, name)
    panel.apply_lut()                                                 # :66
    lut_name = imp.get_prop(le.NAME_KEY)                              # :67
    if lut_name is not None and not lut_name.endswith(le.EDITED_SUFFIX):   # :68
        imp.set_prop(le.NAME_KEY, lut_name + le.EDITED_SUFFIX)        # :69
    if field == "verdict":
        return "applied"
    return _row_field(imp, name)


def _row_field(imp, name: str) -> str:
    from pyfiji.ij1 import lut_editor as le

    lo, hi = imp.display_range()
    if name == "bitDepth":
        return str(imp.bit_depth())
    if name == "dmin":
        return _num(lo)
    if name == "dmax":
        return _num(hi)
    if name == "thr":
        return thr_str(imp)
    if name == "lut":
        return lut_str(imp)
    if name == "prop":
        value = imp.get_prop(le.NAME_KEY)
        return "null" if value is None else str(value)
    raise SystemExit(f"unknown row field {name!r}")


def _ramp(le, case: str, field: str) -> str:
    cases = {
        "up": (0, 255, (0, 0, 0), (255, 255, 255)),
        "down": (255, 0, (255, 255, 255), (0, 0, 0)),
        "single": (77, 77, (10, 200, 30), (10, 200, 30)),
        "short": (10, 13, (0, 0, 0), (255, 128, 64)),
        "adjacent": (10, 11, (255, 0, 0), (0, 0, 255)),
        "truncating": (0, 2, (0, 0, 0), (1, 1, 1)),
        "descending": (64, 128, (200, 200, 200), (8, 8, 8)),
    }
    initial, final, c_initial, c_final = cases[case]
    panel = le.ColorPanel(specimen("a"))
    panel.colors[initial] = c_initial
    panel.colors[final] = c_final
    panel.initial_c = initial
    panel.final_c = final
    panel.color_ramp()
    lo, hi = min(initial, final), max(initial, final)
    if field == "digest":
        return triple_digest(panel.reds, panel.greens, panel.blues, 256)
    if field == "ends":
        return sample(panel.reds, panel.greens, panel.blues, [lo, hi])
    if field == "middle":
        return sample(panel.reds, panel.greens, panel.blues,
                      [lo + (hi - lo) // 4, lo + (hi - lo) // 2])
    if field == "initialC":
        return str(panel.initial_c)
    if field == "finalC":
        return str(panel.final_c)
    raise SystemExit(f"unknown ramp field {field!r}")


def _invert(le, case: str, field: str) -> str:
    sizes = {"full": 256, "short": 40, "two": 2}
    n = sizes[case]
    imp = specimen("fire")
    panel = le.ColorPanel(imp)
    panel.map_size = n
    panel.invert()
    if field == "digest":
        return triple_digest(panel.reds, panel.greens, panel.blues, n)
    if field == "head":
        return sample(panel.reds, panel.greens, panel.blues, [0, 1])
    if field == "tail":
        return sample(panel.reds, panel.greens, panel.blues, [n - 2, n - 1])
    if field == "image":
        return lut_str(imp)
    raise SystemExit(f"unknown invert field {field!r}")


def seed_bytes():
    """The reference's `seedBytes`, three 256-long arrays with structure in every channel."""
    i = list(range(256))
    return ([(v * 7) % 256 for v in i],
            [(255 - v * 3) & 255 for v in i],
            [(v * v) % 251 for v in i])


def _scale(le, case: str, field: str) -> str:
    method, sizes = case.split("/")
    map_size, new_size = (int(v) for v in sizes.split("->"))
    by_name = {"Replication": le.scale_using_replication,
               "Interpolation": le.scale_using_interpolation,
               "SplineFitting": le.scale_using_spline_fitting}
    reds, greens, blues = seed_bytes()
    dispatch = field.startswith("dispatch")
    try:
        if dispatch:
            le.scale(reds, greens, blues, new_size, map_size,
                     le.CHOICES[{"Replication": 0, "Interpolation": 1,
                                 "SplineFitting": 2}[method]])
        else:
            by_name[method](reds, greens, blues, new_size, map_size)
    except Exception as exc:                                    # noqa: BLE001
        return f"THREW:{type(exc).__name__}"
    if field in ("outcome", "dispatch.outcome"):
        return "OK"
    if field in ("digest", "dispatch.digest"):
        return triple_digest(reds, greens, blues, new_size)
    if field == "head":
        return sample(reds, greens, blues, [0, 1, 2])
    if field == "mid":
        return sample(reds, greens, blues, [new_size // 2])
    if field == "tail":
        return sample(reds, greens, blues, [new_size - 2, new_size - 1])
    raise SystemExit(f"unknown scale field {field!r}")


def _spline(case: str) -> str:
    from pyfiji.ij1 import spline_fitter

    knots = [([0, 1, 2, 3], [0, 10, 20, 30]),
             ([0, 2, 4, 6], [0, 100, 0, 100]),
             ([0, 1, 3, 7, 15], [5, 5, 5, 5, 5]),
             ([0, 10, 20], [0, 255, 0]),
             ([0, 1], [0, 255])]
    index, xp = case.split("@")
    xs, ys = knots[int(index)]
    fitter = spline_fitter.SplineFitter(xs, ys, len(xs))
    return _jdouble(fitter.eval_spline(xs, ys, len(xs), float(xp)))


def _jdouble(v: float) -> str:
    """`Double.toString`, which is not `repr` — an integral double prints `1.0` in both, and
    Java writes `Infinity`/`NaN` where Python writes `inf`/`nan`."""
    if v != v:
        return "NaN"
    if v == float("inf"):
        return "Infinity"
    if v == float("-inf"):
        return "-Infinity"
    return repr(float(v))


def _index(le, case: str) -> str:
    name, at = case.split("@")
    if name == "narrow":
        import numpy as np

        from pyfiji.ij1 import image_plus as ip_mod

        y, x = np.mgrid[0:16, 0:16]
        imp = ip_mod.ImagePlus("s", (1000 + ((x * 5 + y * 13) % 3000)).astype(np.uint16))
        imp.set_display_range(1000, 1050)
    else:
        imp = specimen(name)
        if imp.bit_depth() != 8:
            imp.reset_min_and_max()
    return le.ColorPanel(imp).get_index(int(at))


def _apply(le, case: str, field: str) -> str:
    method, size = case.split("@")
    imp = specimen("fire")
    panel = le.ColorPanel(imp)
    panel.map_size = int(size)
    panel.scale_method = le.CHOICES[{"Replication": 0, "Interpolation": 1,
                                     "SplineFitting": 2}[method]]
    try:
        panel.apply_lut()
    except Exception as exc:                                    # noqa: BLE001
        return f"THREW:{type(exc).__name__}"
    if field == "outcome":
        return "OK"
    if field == "lut":
        return lut_str(imp)
    if field == "thr":
        return thr_str(imp)
    if field == "dmin":
        return _num(imp.display_range()[0])
    raise SystemExit(f"unknown apply field {field!r}")


def _cancel(le, case: str, field: str) -> str:
    imp = specimen("fire")
    before = lut_str(imp)
    if field == "before":
        return before
    panel = le.ColorPanel(imp)
    if case == "afterInvert":
        panel.invert()
    if case == "shortMap":
        panel.map_size = 40
    if field == "midway":
        return lut_str(imp)
    panel.cancel_lut()
    if field == "after":
        return lut_str(imp)
    if field == "mapSize":
        return str(panel.get_map_size())
    if field == "restored":
        return str(lut_str(imp) == before).lower()
    raise SystemExit(f"unknown cancel field {field!r}")


def _updatelut(le, case: str, field: str) -> str:
    import numpy as np

    from pyfiji.ij1 import image_processor
    from pyfiji.ij1 import lut as lut_module

    imp = specimen("fire")
    panel = le.ColorPanel(imp)
    if case == "before":
        return triple_digest(panel.reds, panel.greens, panel.blues, 256)
    i = np.arange(256, dtype=np.uint8)
    image_processor.set_color_model(imp, lut_module.Lut(np.stack([i, i, i], axis=1)))
    if case == "stale":
        return triple_digest(panel.reds, panel.greens, panel.blues, 256)
    panel.update_lut()
    if field == "digest":
        return triple_digest(panel.reds, panel.greens, panel.blues, 256)
    return lut_str(imp)


# ---------------------------------------------------------------------------


def compare() -> int:
    rows = read_reference()
    differ = []
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["group"]] = counts.get(row["group"], 0) + 1
        try:
            port = port_answer(row)
        except SystemExit:
            raise
        except Exception as exc:                                # noqa: BLE001
            port = f"RAISED:{type(exc).__name__}: {exc}"
        if port != unescape(row["value"]):
            differ.append((row, port))
    print(f"{len(rows)} rows, {len(counts)} groups: "
          + ", ".join(f"{g} {n}" for g, n in sorted(counts.items())))
    for row, port in differ:
        print(f"  {row['group']}/{row['case']}/{row['field']}: "
              f"ij1 {unescape(row['value'])!r} != pyfiji {port!r}")
    print(f"{len(differ)} differ" if differ else "all agreeing")
    return 1 if differ else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--measure", action="store_true",
                        help="run tools/lut_editor_reference.js under jjs")
    parser.add_argument("--compare", action="store_true",
                        help="diff PyFiji against the committed reference")
    args = parser.parse_args(argv)
    if args.measure:
        status = measure()
        if status or not args.compare:
            return status
    if args.compare:
        return compare()
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    raise SystemExit(main())
