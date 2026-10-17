"""Grade PyFiji's macro language against ij1's own, token for token and value for value.

`--measure` runs `tools/macro_reference.js` under the bundled JRE's `jjs` with
`ij-1.54p.jar` on the classpath, writing `docs/wayfinder/macro-reference.tsv` and its env
table. `--compare` needs neither: it reads the committed reference and drives this port.

`plot_survey` gave the pair and its reason holds here: an unattended session cannot type a
`jjs` command line, and the same measurement behind a tool's flag can.

**NO `--check`, AND THAT IS DELIBERATE.** A reference grader of this shape is gated by the
**suite** rather than by the sweep -- `tests/test_macro_language.py` re-derives every
comparison this file makes on every `pytest` run, where a `--check` would run it twice and
the same assertions would have two owners. `plot_survey:10-19`, `glyph_pixels_survey`,
`circular_roi_maker_survey`, `composite_converter_survey` and `avi_writer_survey` are the
precedent, and `background_subtracter_survey:7` writes the flag's name only to say it has
none.

Written down because an absent flag is indistinguishable from an oversight, and because the
population is a *derived* number: `check_sweep` reads it off the tree and it is unmoved by
this landing, so `CLAUDE.md`'s running total needed no correction.

[#578](https://github.com/aseeber/PyFiji/issues/578). Findings in
`docs/wayfinder/macro-language.md`.
"""
from __future__ import annotations

import argparse
import csv
import math
import pathlib
import struct
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

#: Spelled the way every `.js` reference in this tree spells them --
#: `docs/agents/measuring.md` section 3. One jar, because `jjs -cp "a;b"` dies with
#: `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = ROOT / "tools" / "macro_reference.js"
REFERENCE = ROOT / "docs" / "wayfinder" / "macro-reference.tsv"
ENV = ROOT / "docs" / "wayfinder" / "macro-env.tsv"

#: `ImageMath.java:235`, and `image_math.PC_START` is the port's copy. Here so `--compare`
#: can drive the oracle's own harness without importing a plugin to do arithmetic.
PC_START = 23

#: The oracle's `EXPRS` bindings, by case key. Written out twice -- in ES5 there and in
#: Python here -- for `surface_plotter_survey.specimen_pixels`' reason: a reference taken
#: on ij1 is only reproducible if the *input* is a recipe rather than a file.
BINDINGS = {
    "sin_cell": {"d": 22.627416997969522},
    "var_plus": {"v": 41},
    "var_bound": {"x": 6, "y": 7},
    "var_cell": {"v": 18, "d": 22.627416997969522},
    "getpixel_expr": {"x": 2, "y": 2},
}

#: The variables each `pgm` case reads out, mirroring the oracle's third column.
PGM_READS = {
    "swap": ("a", "b", "t"),
    "fib": ("a", "b", "i"),
    "gcd": ("a", "b"),
    "scope": ("m", "r"),
    "globalvar": ("g", "r"),
    "accum": ("s", "n"),
    "nestedbreak": ("c", "i", "j"),
    "cellloop": ("s", "q"),
}

#: Cases `--compare` withholds, by `group:case`. **Empty, and kept rather than deleted** --
#: the reference was built and paid in one ticket, so nothing was ever put in escrow. It is
#: declared and printed anyway for `histogram_survey.GATED`'s reason (#569): `--compare`
#: prints both censuses, and a gate that is not printed is a gate nobody re-examines.
GATED: dict[str, str] = {}


def on_path() -> None:
    for p in (ROOT / "src",):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))


def unescape(value: str) -> str:
    """The inverse of `macro_reference.js`'s `escape`.

    The reference escapes the **value** column and nothing else, because a macro source
    and a string constant can each hold a tab. A reader that skipped this would get
    `tab\\there` back as the four characters `tab` and no error, which is how it was
    found: the port's answer was longer than the reference's and the reference was wrong.
    """
    out: list[str] = []
    i = 0
    while i < len(value):
        if value[i] == "\\" and i + 1 < len(value):
            nxt = value[i + 1]
            if nxt in _UNESCAPE:
                out.append(_UNESCAPE[nxt])
                i += 2
                continue
        out.append(value[i])
        i += 1
    return "".join(out)


_UNESCAPE = {"n": "\n", "r": "\r", "t": "\t", "\\": "\\"}


def read_tsv(path: pathlib.Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def reference_cases() -> dict[tuple[str, str], dict[str, str]]:
    """`(group, case) -> {field: unescaped value}`."""
    out: dict[tuple[str, str], dict[str, str]] = {}
    for r in read_tsv(REFERENCE):
        out.setdefault((r["group"], r["case"]), {})[r["field"]] = unescape(r["value"])
    return out


def read_env() -> dict[str, str]:
    return {r["key"]: r["value"] for r in read_tsv(ENV)}


def _run_oracle() -> int:
    for p in (IJ_JAR, ORACLE, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"missing: {p}", file=sys.stderr)
            return 1
    cmd = [str(JRE / "bin" / "jjs.exe"), "-cp", str(IJ_JAR), str(ORACLE)]
    print(" ".join(cmd))
    # **`cwd=ROOT`, and it is load-bearing**: the oracle resolves its output paths off
    # `System.getProperty("user.dir")`.
    return subprocess.call(cmd, cwd=str(ROOT))


def measure() -> int:
    """Run the oracle, then refuse the reference if its own witness says it measured this
    desktop rather than ij1.

    **The exit status is not the instrument.** The oracle catches a failed case into an
    `outcome` cell and keeps going, so a driver that trusted `subprocess.call` alone would
    `--compare` against a truncated table and read the hole as agreement.

    `headless` is this reference's own witness and it guards something `plot_survey`'s
    does not: `Interpreter.error` ends in a modal `GenericDialog` (`:1410-1429`), and a
    JVM that is not headless would put it on somebody's desktop rather than throwing.
    `prefs.after` is *expected* to be one more than `prefs.before`, because the `cell`
    group runs `ImageMath.applyMacro` and `:257` writes `MACRO_KEY` -- so #89's witness is
    read here as *exactly one key arrived*, not as *none did*.
    """
    status = _run_oracle()
    if status != 0:
        return status
    if not ENV.exists():
        print(f"{ENV.name} was not written -- the oracle did not reach its writer",
              file=sys.stderr)
        return 1
    env = read_env()
    if env.get("headless") != "true":
        print("the oracle ran with a display, so a macro error would have shown a dialog "
              "on this desktop rather than throwing; see the script's header", file=sys.stderr)
        return 1
    if env.get("rows.threw") != "0":
        print(f"the oracle recorded {env.get('rows.threw')} failed cases; see the "
              f"`outcome` field of {REFERENCE.name}", file=sys.stderr)
        return 1
    before, after = int(env.get("prefs.before", -1)), int(env.get("prefs.after", -1))
    if (before, after) != (0, 1):
        print(f"preference keys went {before} -> {after}; the `cell` group writes exactly "
              f"one (.math.macro) and nothing else may (#89)", file=sys.stderr)
        return 1
    print(f"{env.get('cases.tok')} token sources, {env.get('cases.expr')} expressions, "
          f"{env.get('cases.str')} string cases, {env.get('cases.pgm')} programs, "
          f"{env.get('rows')} rows")
    return 0


# -- the port side -----------------------------------------------------------------------

def _temp_image():
    """The 8x8 ramp the oracle installs as the temp current image, in numpy.

    `ImageMath.applyMacro:233-234` installs one for every run, and `getPixel` is the
    built-in that reads it. Written out twice for `BINDINGS`' reason.
    """
    import numpy as np

    from pyfiji.ij1.image_plus import ImagePlus

    return ImagePlus.from_array("t", np.arange(64, dtype=np.uint8).reshape(1, 8, 8))


def run_body(body: str, bindings: dict):
    """The oracle's `runBody`, and deliberately the **same** shape rather than a tidier one.

    `ImageMath.applyMacro`'s arrangement: wrap, `run(code, null)` once, `setVariable` the
    bindings, `run(PC_START)`. A comparison that evaluated the expression some other way
    would grade a path no row takes.
    """
    from pyfiji.ij1.interpreter import Interpreter
    from pyfiji.ij1.window_manager import WindowManager

    code = f"var v,x,y,z,w,h,d,a;\nfunction dummy() {{}}\n{body};\n"
    interp = Interpreter()
    saved = WindowManager.temp_current_image
    WindowManager.set_temp_current_image(_temp_image())
    try:
        interp.run_with_argument(code, None)
        if interp.was_error():
            return None
        interp.set_variable("v", float(bindings.get("v", 0.0)))
        for key in ("x", "y", "z", "w", "h", "d", "a"):
            if key in bindings:
                interp.set_variable(key, float(bindings[key]))
        interp.run(PC_START)
        return interp
    finally:
        WindowManager.set_temp_current_image(saved)


def bits(value: float) -> int:
    """`Double.doubleToRawLongBits`, as a signed 64-bit int — the oracle's `bits` cell."""
    return struct.unpack("<q", struct.pack("<d", value))[0]


#: Cases whose only disagreement is the **sign bit of a NaN**, counted apart rather than
#: hidden. See `_agree` for what they are and why they are not a defect.
NAN_SIGN: list[str] = []


def _agree(got: float, want_bits: str) -> bool:
    """Do the port and ij1 hold the same double?

    Bit-for-bit, with one exception counted separately: **a NaN ij1 *generated* carries
    the sign bit and Python's does not.** `0/0`, `sqrt(-1)`, `log(-1)`, `asin(2)`,
    `acos(2)`, `pow(-8,1/3)` and the two `minOf`/`maxOf` rows that propagate one come back
    `0xFFF8000000000000` from this JVM, where `Double.NaN` the constant, `Math.abs` of a
    NaN and `10%0` are all `0x7FF8000000000000`.

    **It is not reproduced, and the reason is that it cannot be observed from inside the
    language.** The macro language can look at a double four ways -- arithmetic, a
    comparison, an `(int)` cast and a string conversion -- and all four are blind to a
    NaN's sign: every comparison with a NaN is false, `(int)NaN` is 0, and `toString`
    writes `NaN`. There is no `doubleToRawLongBits` built-in, so the only thing in this
    repository that can see the difference is this reference.

    **And it was not fitted.** The eight signed rows and the three unsigned ones do not
    separate on any rule the eleven of them support: `0/0` and `sqrt(-1)` come from SSE
    and carry the sign, `10%0` comes from the runtime's `fmod` and does not, and
    `Math.log`, `Math.asin` and `Math.pow` are library calls that carry it anyway. Three
    plausible rules, eleven samples, no agreement -- which is
    `docs/agents/measuring.md` section 2's warning about fitting, met from the inside. So
    the sign is recorded and declared rather than guessed at.
    """
    want = int(want_bits)
    if bits(got) == want:
        return True
    return math.isnan(got) and math.isnan(struct.unpack("<d", struct.pack("<q", want))[0])


def compare_tokens(cases, report) -> None:
    """The `tok` group — every packed `int` of ij1's `code[]`, its line, and its symbols."""
    from pyfiji.ij1 import program as program_module
    from pyfiji.ij1.tokenizer import Tokenizer

    sys_loc = len(program_module.system_table()) - 1
    for (group, case), fields in sorted(cases.items()):
        if group != "tok" or fields.get("outcome") != "OK":
            continue
        pgm = Tokenizer().tokenize(fields["src"])
        got = {
            "n": str(pgm.get_size() + 1),
            "stLoc": str(pgm.stLoc),
            "sysLoc": str(sys_loc),
            "hasVars": "true" if pgm.hasVars else "false",
            "hasFunctions": "true" if pgm.hasFunctions else "false",
            "macroCount": str(pgm.macroCount),
        }
        for i in range(pgm.get_size() + 1):
            got[f"t{i:03d}"] = (f"{pgm.code[i]} {pgm.lineNumbers[i]} "
                                f"{pgm.decode_token(pgm.code[i])}")
        for j in range(sys_loc + 1, pgm.stLoc + 1):
            got[f"s{j:03d}"] = repr(pgm.table[j])
        for field, want in sorted(fields.items()):
            if field in ("src", "outcome"):
                continue
            report(f"tok:{case}:{field}", got.get(field, "<missing>"), want)


def compare_values(cases, report) -> None:
    """The `expr`, `str` and `pgm` groups — what ij1 left in a variable."""
    for (group, case), fields in sorted(cases.items()):
        if group not in ("expr", "str", "pgm") or fields.get("outcome") != "OK":
            continue
        interp = run_body(fields["src"], BINDINGS.get(case, {}))
        if interp is None:
            report(f"{group}:{case}", "ERROR", "OK")
            continue
        if group == "expr":
            got = interp.get_variable("v")
            if _agree(got, fields["bits"]):
                if str(bits(got)) != fields["bits"]:
                    NAN_SIGN.append(f"expr:{case}")
                report(f"expr:{case}:bits", fields["bits"], fields["bits"])
            else:
                report(f"expr:{case}:bits", str(bits(got)), fields["bits"])
        elif group == "str":
            got_str = interp.get_string_variable("s")
            report(f"str:{case}:s", "<null>" if got_str is None else got_str, fields["s"])
        else:
            for name in PGM_READS[case]:
                got = interp.get_variable2(name)
                field = f"{name}.bits"
                if _agree(got, fields[field]):
                    report(f"pgm:{case}:{field}", fields[field], fields[field])
                else:
                    report(f"pgm:{case}:{field}", str(bits(got)), fields[field])


def compare_cell(cases, report) -> None:
    """The `cell` group — ADR 0014's two specimens through `ImageMath`'s macro arm.

    Each specimen's **own** digest is checked before the arm's, which is
    `tools/plot_reference.js`' rule (#570): a rebuild that is wrong makes the result wrong
    for a reason that has nothing to do with the mechanism.
    """
    import hashlib

    import numpy as np

    sys.path.insert(0, str(ROOT / "tools"))
    import surface_plotter_survey as sp

    from pyfiji.ij1 import image_math, image_plus
    from pyfiji.ij1 import roi as roi_module

    def digest(imp):
        md = hashlib.sha256()
        planes = imp.planes.array
        for z in range(planes.shape[0]):
            plane = planes[z]
            if plane.dtype == np.uint8:
                md.update(np.ascontiguousarray(plane).tobytes())
            elif plane.dtype == np.uint16:
                md.update(np.ascontiguousarray(plane).astype(">u2").tobytes())
            elif plane.dtype == np.float32:
                md.update(np.ascontiguousarray(plane).astype(">f4").tobytes())
            else:
                md.update(np.ascontiguousarray(plane).astype(">u4").tobytes())
        return md.hexdigest()[:8]

    for (group, case), fields in sorted(cases.items()):
        if group != "cell" or fields.get("outcome") != "OK":
            continue
        pixels = sp.specimen_pixels(case).copy()
        n, h, w = pixels.shape
        image_type = image_plus.GRAY8 if case == "a" else image_plus.GRAY16
        was = int(pixels[0, 1, 0])
        pixels[0, 1, 0] = (was + 1) % (256 if case == "a" else 65536)
        imp = image_plus.ImagePlus("s.tif", pixels.reshape(1, n, 1, h, w), image_type)
        imp.roi = roi_module.Roi(32, 32, 16, 16)
        if case == "b":
            imp.set_display_range(60000, 65535)
        report(f"cell:{case}:pre", digest(imp), fields["pre"])

        plane = imp.processor()
        out = image_math.ImageMath.apply_macro(
            plane, "v=v+50*sin(d/10)", False, roi=(32, 32, 16, 16), slice_number=1)
        imp.plane()[...] = out.pixels
        report(f"cell:{case}:post", digest(imp), fields["post"])
        imp.reset_min_and_max()
        low, high = imp.display_range()
        report(f"cell:{case}:dmin", _js_number(low), fields["dmin"])
        report(f"cell:{case}:dmax", _js_number(high), fields["dmax"])


def _js_number(value: float) -> str:
    """Nashorn's `String(aDouble)`, which drops the point on an integral value.

    `docs/agents/measuring.md` section 1's rule, and the `dmin`/`dmax` cells are written by
    string concatenation in the oracle, so `255.0` is spelled `255` there.
    """
    return str(int(value)) if float(value).is_integer() else repr(float(value))


def compare() -> int:
    on_path()
    if not REFERENCE.exists():
        print(f"no reference at {REFERENCE}", file=sys.stderr)
        return 2
    cases = reference_cases()
    compared = agreed = differed = 0
    failures: list[str] = []

    def report(key, got, want):
        nonlocal compared, agreed, differed
        compared += 1
        if got == want:
            agreed += 1
        else:
            differed += 1
            if len(failures) < 40:
                failures.append(f"  {key}: got {got!r}, ij1 {want!r}")

    compare_tokens(cases, report)
    compare_values(cases, report)
    compare_cell(cases, report)

    for line in failures:
        print(line)
    print(f"\n{compared} compared, {agreed} agree, {differed} differ, "
          f"{len(GATED)} gated")
    if NAN_SIGN:
        print(f"{len(NAN_SIGN)} agree only as NaN, not bit for bit -- the sign bit of a "
              f"generated NaN, which no macro can observe. See `_agree`:")
        print("  " + ", ".join(sorted(NAN_SIGN)))
    for key, why in sorted(GATED.items()):
        print(f"GATED {key}: {why}")
    return 1 if differed else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--measure", action="store_true",
                    help="run tools/macro_reference.js under jjs and rewrite the reference")
    ap.add_argument("--compare", action="store_true",
                    help="drive this port against the committed reference")
    args = ap.parse_args(argv)
    if args.measure:
        return measure()
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
