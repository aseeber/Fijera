"""Compare PyFiji's `ij.plugin.AVI_Reader` against ij1's own answers, file by file.

Two commands, in this order:

    .venv/Scripts/python.exe tools/avi_reader_survey.py --measure
    .venv/Scripts/python.exe tools/avi_reader_survey.py --compare

The first is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md` §3 —
and `--measure` is the door that runs it, which is the shape `avi_writer_survey` and
`jpeg_survey` gave the pair: an unattended session cannot type a `jjs` command line, and the
same measurement behind a tool's flag can. It writes the 55 AVI files under
`docs/wayfinder/avi-reader-specimens/` as well as the table, so a re-take re-makes its own
specimens. Findings in `docs/wayfinder/avi-reader-rows.md`
([#637](https://github.com/aseeber/PyFiji/issues/637)).

**No `--check`.** `png_survey`'s rule and `jpeg_survey`'s after it: a tool whose question is
*does PyFiji agree with a measured reference* already has one answer and one exit status, and
adding a `--check` that re-asks it puts a second entry in `check_sweep`'s population for the
same derivation. `--compare` is the ratchet; `tests/test_avi_reader.py` is what runs it.

WHAT A ROW IS GRADED ON, AND WHY THE ERROR COLUMN IS GRADED TWICE
==================================================================
`ANSWERS` is the fifteen columns both sides can produce: the outcome, the stack's shape and
type, the frame rate, the slice labels, a digest of every pixel, a digest of the palette, and
**eight private fields of the reader read back by reflection on ij1's side**. The eight are
what make a compensating pair of errors fail: `scanLineSize` and `dataTopDown` decide the
pixels together, and a transcription that had both wrong in matching directions would pass a
pixel digest alone.

`error` is the sixteenth and it does not have one rule, because `exceptionMessage:1481-1484`
does not: a *home-built* `new Exception("...")` shows its message and is reproduced character
for character, and anything else shows `Throwable.toString()` **plus two frames of the JDK's
own stack**, which nothing transcribed in Python can produce. So each `error` cell is
classified — `exact` or `declared` — and a `declared` one is graded on the part the two sides
share and recorded as a divergence on the part they cannot. `avi_reader.JAVA_FRAMES_ABSENT`
is the sentence; `docs/wayfinder/command-effects.tsv:58` is the cell that made it matter.

WHY A GATED ROW IS AN ASSERTION AND NOT A SKIP
==============================================
22 of the 39 `written` rows are PNG- or JPEG-compressed, so each frame is `javax.imageio`'s
decoder output rather than ij1's arithmetic. PyFiji refuses them by name
(`avi_reader.ARM_GAPS["imageio"]`) and `--compare` checks that it **raises** on exactly those
rows — a row that silently produced pixels would be a port claiming a decoder it has not got,
and a row that raised where ij1 decoded would be a refusal nobody had noticed went stale.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import pathlib
import subprocess
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

REFERENCE = REPO / "docs" / "wayfinder" / "avi-reader-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "avi-reader-env.tsv"
SPECIMENS = REPO / "docs" / "wayfinder" / "avi-reader-specimens"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "avi_reader_reference.js"

#: The columns `--compare` diffs on an ungated row. `error` is graded separately — see the
#: module docstring — and `file`, `filemd5`, `group`, `case` and `options` are the key.
ANSWERS = ("outcome", "w", "h", "bits", "slices", "fps", "labels", "px", "cm",
           "biBitCount", "biCompression", "biWidth", "biHeight", "biClrUsed",
           "scanLineSize", "dataCompression", "dataTopDown", "variableLength",
           "isPlanarFormat", "dwTotalFrames", "dwMicroSecPerFrame", "dwFlags",
           "streamNumber", "frameInfos")

#: `gated` -> the `avi_reader.ARM_GAPS` key PyFiji must raise for. The oracle fills the
#: column (`gatedFor`), so a specimen added there joins the right side with no edit here and
#: a row whose `gated` value is not a key in `ARM_GAPS` is a failure rather than a skip.
GATED_ARMS = {"javax.imageio": "imageio", "yuv": "yuv"}

MISSING = "<absent>"


def unescape(cell: str) -> str:
    """The inverse of the oracle's `cell()` — see `tools/avi_reader_reference.js`.

    Order matters and it is the reverse of the escaper's: `\\xNN` and the three named
    escapes first, the doubled backslash last, or a message containing a literal `\\n` two
    characters long would come back as a newline.
    """
    out: list[str] = []
    i = 0
    while i < len(cell):
        c = cell[i]
        if c == "\\" and i + 1 < len(cell):
            nxt = cell[i + 1]
            if nxt == "n":
                out.append("\n")
                i += 2
                continue
            if nxt == "t":
                out.append("\t")
                i += 2
                continue
            if nxt == "r":
                out.append("\r")
                i += 2
                continue
            if nxt == "\\":
                out.append("\\")
                i += 2
                continue
            if nxt == "x" and i + 3 < len(cell):
                out.append(chr(int(cell[i + 2:i + 4], 16)))
                i += 4
                continue
        out.append(c)
        i += 1
    return "".join(out)


def escape(text: str) -> str:
    """The oracle's `cell()`, for putting PyFiji's own answer beside ij1's in a report."""
    text = text.replace(str(REPO), "<repo>").replace(str(REPO).replace("/", "\\"), "<repo>")
    text = (text.replace("\\", "\\\\").replace("\t", "\\t")
                .replace("\r", "\\r").replace("\n", "\\n"))
    return "".join(ch if (0x20 <= ord(ch) < 0x7F) else f"\\x{ord(ch):02x}"
                   for ch in text)


def md5_of(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------- the oracle
def read_reference() -> list[dict[str, str]]:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run --measure first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def read_env() -> dict[str, str]:
    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def measure() -> int:
    """Run the oracle under `jjs` and check the run measured ij1 rather than this machine.

    **The exit status is not the instrument**: the oracle records a failed call into an
    `outcome` cell and keeps going, so a driver that trusted `subprocess.call` alone would go
    on to `--compare` against a truncated table and report the hole as agreement.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves all four of its paths off
    `System.getProperty("user.dir")`, and the specimen directory is one of them.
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
    if env.get("cases.threw") != "0":
        print(f"the oracle recorded {env.get('cases.threw')} cases its own driver could not "
              f"run; see the `error` column of {REFERENCE.name}", file=sys.stderr)
        return 1
    if env.get("prefs.loaded") != "false":
        print("the JVM loaded this machine's IJ_Prefs.txt, so the specimens were written "
              "with the team's saved frame rate and not ij1's field initialiser (#89) — "
              "the reference is not usable", file=sys.stderr)
        return 1
    if env.get("prefs.written", "-") != "-":
        print(f"the oracle left {env.get('prefs.written')} in the preference table",
              file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('written')} written + {env.get('synth')} "
          f"synthetic + {env.get('errors')} error specimens")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def pixel_digest(planes: list[np.ndarray], bits: int) -> str:
    """The oracle's `pixelDigest`, serialised character for character.

    One `,`-joined decimal row per slice in row-major order, slices joined by `;`, MD5 of
    the UTF-8. **The 32-bit arm has no specimen** — `AVI_Reader` never builds a
    `FloatProcessor`, because `readFixedLengthFrame:1210-1219` chooses between `byte[]`,
    `short[]` and `int[]` and nothing else — so the float branch of the oracle's own helper
    is unreachable from this table and is not mirrored here.
    """
    parts = []
    for plane in planes:
        if bits == 24:
            vals = (np.asarray(plane, dtype=np.uint32) & 0xFFFFFF).ravel()
        else:
            vals = np.asarray(plane).ravel()
        parts.append(",".join(str(int(v)) for v in vals))
    return md5_of(";".join(parts))


def color_model_digest(palette) -> str:
    """The oracle's `colorModelDigest`: `mapSize:md5` over `r,g,b` triples, or `-`."""
    if palette is None:
        return "-"
    table = np.asarray(palette, dtype=np.uint8)
    vals = [f"{int(r)},{int(g)},{int(b)}" for r, g, b in table]
    return f"{len(vals)}:{md5_of(';'.join(vals))}"


def drive(path: pathlib.Path, options: str) -> dict[str, str]:
    """One case through PyFiji, answering the oracle's columns or raising `NotTranscribed`.

    The three option words are `AVI_Reader.open(String, String)`'s own (`:366-368`), so a
    row's `options` cell drives the two sides identically.
    """
    from pyfiji.ij1 import avi_reader, image_plus

    virtual = "virtual" in options
    gray = "convert" in options
    flip = "flip" in options
    reader = avi_reader.AVI_Reader()
    cells = {c: "-" for c in ANSWERS}
    cells["error"] = "-"
    stack = reader.make_stack(str(path), 1, 0, virtual, gray, flip)
    err = reader.get_error_text()
    cells["error"] = "-" if err is None else escape(err)
    if stack is None:
        cells["outcome"] = "NULL"
    else:
        cells["outcome"] = "OK"
        n = stack.size()
        cells["slices"] = str(n)
        if virtual:
            cells["w"] = str(stack.get_width())
            cells["h"] = str(stack.get_height())
            planes = [stack.get_processor(i).pixels for i in range(1, n + 1)]
            labels = [stack.get_slice_label(i) for i in range(1, n + 1)]
            palette = reader.cm
            image_type = (avi_reader._image_type_of(planes[0]) if planes else None)
        else:
            cells["w"] = str(stack.width)
            cells["h"] = str(stack.height)
            planes = list(stack.slices)
            labels = list(stack.labels)
            palette = stack.palette
            image_type = stack.image_type
        cells["cm"] = color_model_digest(palette)
        if n > 0:
            bits = image_plus.BIT_DEPTH[image_type]
            cells["bits"] = str(bits)
            cells["labels"] = escape("|".join(str(x) for x in labels))
            cells["px"] = pixel_digest(planes, bits)
            imp = avi_reader._image_plus_for(path.stem, stack)
            reader.set_frames_per_second(imp)
            cells["fps"] = _java_double(imp.calibration.fps)
    for name, attr in _STATE_COLUMNS.items():
        value = getattr(reader, attr)
        if name in ("biCompression", "dataCompression"):
            cells[name] = "0x" + format(value & 0xFFFFFFFF, "x")
        elif isinstance(value, bool):
            cells[name] = "true" if value else "false"
        else:
            cells[name] = str(value)
    if reader.frame_infos is None:
        cells["frameInfos"] = "-"
    elif len(reader.frame_infos) == 0:
        cells["frameInfos"] = "<empty>"
    else:
        cells["frameInfos"] = " ".join(f"{a}/{b}/{c}" for a, b, c in reader.frame_infos)
    return cells


#: The eight reader fields the oracle reads by reflection, and the attribute each is here.
#: Spelled once; `tests/test_avi_reader.py` requires every one to be a real attribute, so a
#: rename on either side is a failure rather than a silent `-`.
_STATE_COLUMNS = {
    "biBitCount": "bi_bit_count",
    "biCompression": "bi_compression",
    "biWidth": "bi_width",
    "biHeight": "bi_height",
    "biClrUsed": "bi_clr_used",
    "scanLineSize": "scan_line_size",
    "dataCompression": "data_compression",
    "dataTopDown": "data_top_down",
    "variableLength": "variable_length",
    "isPlanarFormat": "is_planar_format",
    "dwTotalFrames": "dw_total_frames",
    "dwMicroSecPerFrame": "dw_micro_sec_per_frame",
    "dwFlags": "dw_flags",
    "streamNumber": "stream_number",
}


def _java_double(value: float) -> str:
    """`"" + double` in Java, for the one float column this table carries.

    Java prints the shortest decimal that round-trips and always keeps a fractional digit;
    Python's `repr` prints the shortest decimal that round-trips and drops the `.0`. So the
    two agree on every value this table holds except a whole number, which is the `fps` of
    ten of the sixteen `synth` rows — hence the one special case, rather than a `float()`
    comparison that would hide a genuine difference of one unit in the last place.
    """
    if value == int(value) and abs(value) < 1e7:
        return str(int(value))
    return repr(float(value))


# --------------------------------------------------------------------- the comparison
def classify_error(reference_cell: str) -> str:
    """`exact` for a home-built `Exception`, `declared` for a JDK one, `none` for no error.

    The test is the reference's own text: everything after `exceptionMessage`'s prefix is
    either a sentence ij1 wrote or `Throwable.toString()`, and only the second begins with a
    package name. Read off the measured string rather than off a list of cases, so an arm
    nobody has driven yet classifies itself the first time it is.
    """
    if reference_cell == "-":
        return "none"
    text = unescape(reference_cell)
    prefix = "An error occurred reading the AVI file.\n \n"
    if not text.startswith(prefix):
        return "exact"                      # `:683`'s damaged-file log, not exceptionMessage
    body = text[len(prefix):]
    return "declared" if body.split("\n", 1)[0].startswith("java.") else "exact"


def _before_os_text(line: str) -> str:
    """`Throwable.toString()` without the operating system's own sentence.

    `java.io.FileNotFoundException`'s message is `<path> (<os text>)`, and the two runtimes
    read that text from different layers — `avi_reader.OS_TEXT_DIVERGES`. Everything to the
    left of the last ` (` is the class name and the path, which both sides do produce; a
    line with no parenthesis at all, which is every other `declared` row, comes back whole.
    """
    if line.endswith(")") and " (" in line:
        return line[:line.rindex(" (")]
    return line


def compare() -> int:
    from pyfiji.ij1.shortfall import NotTranscribed

    rows = read_reference()
    disagreeing = 0
    gated = 0
    declared = 0
    compared = 0
    for row in rows:
        from pyfiji.ij1 import avi_reader

        case = row["case"]
        path = SPECIMENS / row["file"]
        arm = GATED_ARMS.get(row["gated"])
        try:
            cells = drive(path, row["options"])
        except NotTranscribed as e:
            if arm is not None and avi_reader.ARM_GAPS[arm] in str(e):
                gated += 1
                continue
            print(f"FAIL {row['group']:8s} {case:22s} PyFiji refused where ij1 read: {e}")
            disagreeing += 1
            continue
        if arm is not None:
            print(f"FAIL {row['group']:8s} {case:22s} PyFiji produced pixels where ij1's "
                  f"own answer came from {row['gated']}")
            disagreeing += 1
            continue
        bad = [c for c in ANSWERS if cells[c] != row[c]]
        kind = classify_error(row["error"])
        if kind == "exact":
            if cells["error"] != row["error"]:
                bad.append("error")
        elif kind == "declared":
            declared += 1
            want = unescape(row["error"]).split("\n")
            got = unescape(cells["error"]).split("\n")
            # **Two divergences, both named in `ij1/avi_reader.py`, and the grading stops at
            # each.** `JAVA_FRAMES_ABSENT` is why PyFiji produces three lines where ij1
            # produces five, and `OS_TEXT_DIVERGES` is why the third of those three ends in
            # a different parenthesis for the same missing file. So the part compared is
            # the two prefix lines plus `Throwable.toString()` up to its last " (" — which
            # on the rows with no parenthesis is the whole line.
            if len(got) != 3 or got[:2] != want[:2]:
                bad.append("error")
            elif _before_os_text(got[2]) != _before_os_text(want[2]):
                bad.append("error")
        compared += 1
        for c in bad:
            print(f"FAIL {row['group']:8s} {case:22s} {c}: ij1={row[c][:70]!r} "
                  f"pyfiji={cells[c][:70]!r}")
        if bad:
            disagreeing += 1
    print(f"\n{len(rows)} rows: {compared} compared, {gated} gated and refused, "
          f"{declared} with a declared stack-trace divergence, {disagreeing} disagreeing")
    return 1 if disagreeing else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--measure", action="store_true",
                    help="run tools/avi_reader_reference.js under jjs")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the committed reference")
    args = ap.parse_args(argv)
    if args.measure:
        return measure()
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
