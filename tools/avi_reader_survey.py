"""Compare PyFiji's `ij.plugin.AVI_Reader` against ij1's own answers, file by file.

Four commands, two pairs, each pair in this order:

    .venv/Scripts/python.exe tools/avi_reader_survey.py --measure
    .venv/Scripts/python.exe tools/avi_reader_survey.py --compare
    .venv/Scripts/python.exe tools/avi_reader_survey.py --measure-run
    .venv/Scripts/python.exe tools/avi_reader_survey.py --compare-run

**The second pair grades a different method over the same files** and was added by
[#643](https://github.com/aseeber/PyFiji/issues/643): `--compare` is `makeStack`, and
`--compare-run` is `AVI_Reader.run` driven exactly as `Opener.openImage`'s `case AVI:`
drives it (`Opener.java:367-371`). It writes no specimen, so `--measure-run` depends on
`--measure` having run once and never the other way round.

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
same derivation. `--compare` is the ratchet; `tests/test_avi_reader.py` is what runs it. The
rule holds for the second pair too, and it is the reason `--compare-run` is a flag here
rather than a tool of its own: two comparisons in one file are one entry in that population,
and splitting them would have made the count move for no new question.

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

#: The second table and its oracle, added by
#: [#643](https://github.com/aseeber/PyFiji/issues/643). `REFERENCE` grades `makeStack`;
#: this one grades the five statements `Opener.openImage`'s `case AVI:` wraps around it
#: (`Opener.java:367-371`), which is everything `run:331-345` builds **after** the stack —
#: the title, the 16-bit display range, the frame rate and the `FileInfo`. Two tables rather
#: than more columns on one, because the second drives a different method over the same
#: specimens and twice per specimen.
RUN_REFERENCE = REPO / "docs" / "wayfinder" / "avi-reader-run.tsv"
RUN_ENV = REPO / "docs" / "wayfinder" / "avi-reader-run-env.tsv"
ORACLE_RUN = REPO / "tools" / "avi_reader_run_reference.js"

#: The columns `--compare` diffs on an ungated row. `error` is graded separately — see the
#: module docstring — and `file`, `filemd5`, `group`, `case` and `options` are the key.
ANSWERS = ("outcome", "w", "h", "bits", "slices", "fps", "labels", "px", "cm",
           "biBitCount", "biCompression", "biWidth", "biHeight", "biClrUsed",
           "scanLineSize", "dataCompression", "dataTopDown", "variableLength",
           "isPlanarFormat", "dwTotalFrames", "dwMicroSecPerFrame", "dwFlags",
           "streamNumber", "frameInfos")

#: `gated` -> the `avi_reader.ARM_GAPS` key PyFiji must raise for.
#: Batch 36 (`B36-7`) transcribed both `javax.imageio` compressed frames and the YUV
#: layouts (`ARM_GAPS["imageio"]` and `ARM_GAPS["yuv"]` retired), so all measured
#: specimens now decode and compare directly against `ij-1.54p.jar`.
GATED_ARMS: dict[str, str] = {}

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


def read_run_reference() -> list[dict[str, str]]:
    if not RUN_REFERENCE.exists():
        raise SystemExit(f"no reference at {RUN_REFERENCE} — run --measure-run first")
    with RUN_REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def read_run_env() -> dict[str, str]:
    with RUN_ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def measure_run() -> int:
    """Run the `run` oracle under `jjs` and check that nothing was drawn.

    **The window count is the instrument and the exit status is not.** The oracle records a
    failed case into an `outcome` cell and keeps going, exactly as `measure` above does, so
    the three things checked here are the three a truncated or a *drawing* run would show:
    `cases.threw`, `windows.max` against `windows.before`, and `images.open`. The second of
    those is the acceptance criterion of
    [#643](https://github.com/aseeber/PyFiji/issues/643) made into a number.

    It writes no specimen — see the oracle's header — so unlike `--measure` this is a pure
    read of the 64 files #637 committed, and re-taking it cannot change them.
    """
    for p in (IJ_JAR, ORACLE_RUN, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"absent: {p}", file=sys.stderr)
            return 1
    if not SPECIMENS.is_dir():
        print(f"absent: {SPECIMENS} — run --measure first", file=sys.stderr)
        return 1
    cmd = [str(JRE / "bin" / "jjs.exe"), "-cp", str(IJ_JAR), str(ORACLE_RUN)]
    print(" ".join(cmd))
    status = subprocess.call(cmd, cwd=str(REPO))
    if status != 0:
        return status
    if not RUN_ENV.exists():
        print(f"{RUN_ENV.name} was not written — the oracle did not reach its writer",
              file=sys.stderr)
        return 1
    env = read_run_env()
    if env.get("cases.threw") != "0":
        print(f"the oracle recorded {env.get('cases.threw')} cases its own driver could not "
              f"run; see the `errorText` column of {RUN_REFERENCE.name}", file=sys.stderr)
        return 1
    if env.get("windows.max") != env.get("windows.before"):
        print(f"a window appeared while measuring: {env.get('windows.before')} before, "
              f"{env.get('windows.max')} at most — the table is not usable", file=sys.stderr)
        return 1
    if env.get("images.open") != "0":
        print(f"the oracle left {env.get('images.open')} images open, so something called "
              f"ImagePlus.show", file=sys.stderr)
        return 1
    if env.get("prefs.loaded") != "false":
        print("the JVM loaded this machine's IJ_Prefs.txt, so the measurement is not ij1's "
              "field initialisers (#89) — the reference is not usable", file=sys.stderr)
        return 1
    if env.get("prefs.written", "-") != "-":
        print(f"the oracle left {env.get('prefs.written')} in the preference table",
              file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows over {env.get('specimens')} specimens: "
          f"{env.get('driven')} driven, {env.get('skipped')} skipped")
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


#: The eighteen columns `--compare-run` diffs on a driven, ungated row. `group`, `case`,
#: `file`, `filemd5`, `virtual`, `gated`, `outcome` and `skipped` are the key and the gate.
#: Fourteen of the eighteen are produced by statements `makeStack` never reaches, which is
#: the whole reason this table exists beside the other one.
RUN_ANSWERS = ("title", "w", "h", "bits", "slices", "stackVirtual", "fps", "frameInterval",
               "dispMin", "dispMax", "fiFileName", "fiDirectory", "labels", "px", "cm",
               "errorText", "aborting", "shown")


def drive_run(path: pathlib.Path, virtual: bool) -> dict[str, str]:
    """`Opener.java:367-371`'s five statements through PyFiji, answering the run table.

    The five are spelled here rather than called through `opener.open_image` on purpose:
    this function is the *oracle's* side of the comparison, and `open_image` adds a byte
    sniff and a `TRANSCRIBED_TYPES` test that have nothing to do with what `run` returns.
    The door itself is driven over the same table by
    `tests/test_avi_reader.py::test_file_open_on_an_avi_is_the_run_tables_virtual_row`,
    which takes the `virtual=true` half because `Opener.java:368` is unconditional.
    """
    from pyfiji.ij1 import avi_reader, virtual_stack

    reader = avi_reader.AVI_Reader()                          # Opener.java:367
    reader.set_virtual(virtual)                               # :368
    reader.display_dialog_(False)                             # :369, !IJ.macroRunning()
    reader.run(str(path))                                     # :370
    imp = reader.get_image_plus()                             # :371
    cells = {c: "-" for c in RUN_ANSWERS}
    err = reader.get_error_text()
    cells["errorText"] = "-" if err is None else escape(err)
    cells["aborting"] = "true" if reader.aborting else "false"
    if imp is None:
        cells["outcome"] = "NULL-IMP"
        return cells
    cells["outcome"] = "OK"
    cells["title"] = escape(imp.title)
    cells["w"] = str(imp.width)
    cells["h"] = str(imp.height)
    bits = imp.bit_depth()
    cells["bits"] = str(bits)
    n = imp.stack_size()
    cells["slices"] = str(n)
    cells["stackVirtual"] = ("true" if isinstance(imp.planes, virtual_stack.VirtualStack)
                             else "false")
    cells["fps"] = _java_double(imp.calibration.fps)
    cells["frameInterval"] = _java_double(imp.calibration.frame_interval)
    low, high = imp.display_range()
    cells["dispMin"] = _java_double(low)
    cells["dispMax"] = _java_double(high)
    fi = imp.original_file_info()
    if fi is not None:
        cells["fiFileName"] = escape(fi.file_name) if fi.file_name else "-"
        cells["fiDirectory"] = escape(fi.directory) if fi.directory else "-"
    labels = imp.slice_labels or [None] * n
    cells["labels"] = escape("|".join(str(x) for x in labels))
    planes = [imp.plane(z=i) for i in range(1, n + 1)]
    cells["px"] = pixel_digest(planes, bits)
    cells["cm"] = color_model_digest(_palette_of(imp))
    cells["shown"] = "true" if imp.win is not None else "false"
    return cells


def _palette_of(imp):
    """The `IndexColorModel` ij1 reads back off `imp.getStack().getColorModel()`.

    **This is not the same quantity as the `makeStack` table's `cm`, and the difference is a
    statement of ij1's that runs in between.** `ImagePlus.getStack`
    (`ImagePlus.java:1769-1797`) calls `s.update(ip)` on the way out — `:1796` on the
    ordinary branch and `:1782` on the one-slice one — and `ImageStack.update`
    (`ImageStack.java:204-211`) assigns `cm = ip.getColorModel()` at `:209`. So by the time
    the door's caller asks the image for its stack, the stack's colour model has been
    *overwritten* with the current processor's, and a `ByteProcessor`, `ShortProcessor` or
    `FloatProcessor` that nobody gave one to still answers the default 256-entry grayscale
    ramp. `docs/wayfinder/avi-reader-reference.tsv` reads the stack `makeStack` returned and
    records `-` for `y800`, `y8`, `grey`, `y16` and `mil`; `avi-reader-run.tsv` reads the
    image and records the ramp for all five. Both are right about their own question.

    So the PyFiji side is the *image's* LUT and not the reader's `cm`: `None` only for
    `COLOR_RGB`, where ij1's processor hands back a `DirectColorModel` and
    `colorModelDigest` falls to `-` (`ColorProcessor.java:61`). Every other type carries one,
    which is ADR 0007's one `Plane` agreeing with ij1 for once rather than diverging from it.

    **The ramp is why reading the image rather than the reader is not a free pass.** 36 of
    the 54 compared rows carry ij1's grayscale ramp, whose digest is byte for byte the digest
    of PyFiji's default LUT, so on those a dropped palette would be invisible; 12 more are
    RGB and read `-` on both sides. That leaves **six rows over three cases** doing the
    separating — `inv8-none` (an inverting ramp), `map8-none` (16 entries) and `pal4`
    (`biClrUsed` of 4), each driven at both `setVirtual` values — and they are what caught
    `_image_plus_for`'s virtual arm dropping the palette altogether.
    """
    from pyfiji.ij1 import image_plus

    if imp.image_type == image_plus.COLOR_RGB:
        return None
    lut = imp.luts[0] if getattr(imp, "luts", None) else None
    return None if lut is None else lut.palette


def _skip_verdict(path: pathlib.Path, virtual: bool) -> str | None:
    """PyFiji's side of the oracle's `whyNotDrivable` — `run:318` and `:329`'s four tests.

    Returns `None` when `run` may be driven. The *reason strings* are not compared across
    the two sides: a `SKIPPED` row asserts that both readers refuse the file, not that they
    phrase the refusal alike, because the oracle's reason quotes ij1's `errorText` and
    `avi_reader.JAVA_FRAMES_ABSENT` already records that those cannot agree whole.
    """
    from pyfiji.ij1 import avi_reader

    probe = avi_reader.AVI_Reader()
    stack = probe.make_stack(str(path), 1, 0, virtual, False, False)
    if stack is None:
        return "make_stack returned None"
    if stack.size() == 0:
        return "make_stack returned an empty stack"
    if stack.get_processor(1) is None:
        return "frame 1 is None"
    err = probe.get_error_text()
    if err is not None:
        return f"error_text: {err}"
    return None


def compare_run() -> int:
    """Diff PyFiji's `AVI_Reader.run` against the committed run reference.

    **Three questions, not one.** A driven ungated row is compared on all eighteen
    `RUN_ANSWERS`; a gated one must *raise* `NotTranscribed` naming the arm, exactly as
    `compare` requires of the `makeStack` table; and a `SKIPPED` row is an assertion in its
    own right — PyFiji must refuse to drive the same file for the same four reasons, because
    a port that sailed past `run:318` where ij1 stopped would be a port that calls
    `IJ.error` where ij1 calls it and then goes on to build an image out of nothing.

    **The specimens are cross-checked against the other table rather than trusted.** Every
    row's `filemd5` and `gated` are compared with `avi-reader-reference.tsv`'s for the same
    file, so a re-taken specimen that drifted, or a gating that the two oracles derived
    differently, fails here instead of quietly grading the wrong bytes.

    **One branch below is unreached today and is kept rather than removed**: a `SKIPPED` row
    that PyFiji refuses by an `ARM_GAPS` name. It cannot happen on this table because the 14
    skipped rows are all `e-` specimens, which are ungated — ij1 fails on them for the same
    reason PyFiji does. It would happen the day somebody adds a specimen that is both
    malformed *and* PNG-compressed, and dropping the arm would turn that into a `FAIL` with
    a misleading message rather than a gated row.
    """
    from pyfiji.ij1 import avi_reader
    from pyfiji.ij1.shortfall import NotTranscribed

    rows = read_run_reference()
    by_file: dict[str, dict[str, str]] = {}
    for row in read_reference():
        by_file.setdefault(row["file"], row)
    disagreeing = 0
    gated = 0
    skipped = 0
    compared = 0
    for row in rows:
        case = f"{row['case']}/{row['virtual']}"
        path = SPECIMENS / row["file"]
        twin = by_file.get(row["file"])
        if twin is None:
            print(f"FAIL {row['group']:8s} {case:26s} {row['file']} is not a specimen of "
                  f"{REFERENCE.name}")
            disagreeing += 1
            continue
        if twin["filemd5"] != row["filemd5"]:
            print(f"FAIL {row['group']:8s} {case:26s} filemd5 disagrees with "
                  f"{REFERENCE.name}: {twin['filemd5']} vs {row['filemd5']}")
            disagreeing += 1
            continue
        if twin["gated"] != row["gated"]:
            print(f"FAIL {row['group']:8s} {case:26s} gated disagrees with "
                  f"{REFERENCE.name}: {twin['gated']!r} vs {row['gated']!r}")
            disagreeing += 1
            continue
        arm = GATED_ARMS.get(row["gated"])
        virtual = row["virtual"] == "true"
        if row["outcome"] == "SKIPPED":
            try:
                verdict = _skip_verdict(path, virtual)
            except NotTranscribed as e:
                if arm is not None and avi_reader.ARM_GAPS[arm] in str(e):
                    gated += 1
                    continue
                print(f"FAIL {row['group']:8s} {case:26s} PyFiji refused where ij1's own "
                      f"probe reached a verdict: {e}")
                disagreeing += 1
                continue
            if verdict is None:
                print(f"FAIL {row['group']:8s} {case:26s} PyFiji would drive `run` where "
                      f"ij1 stops at run:318/:329 ({row['skipped']})")
                disagreeing += 1
            else:
                skipped += 1
            continue
        try:
            cells = drive_run(path, virtual)
        except NotTranscribed as e:
            if arm is not None and avi_reader.ARM_GAPS[arm] in str(e):
                gated += 1
                continue
            print(f"FAIL {row['group']:8s} {case:26s} PyFiji refused where ij1 ran: {e}")
            disagreeing += 1
            continue
        if arm is not None:
            print(f"FAIL {row['group']:8s} {case:26s} PyFiji produced an image where ij1's "
                  f"own answer came from {row['gated']}")
            disagreeing += 1
            continue
        bad = [c for c in RUN_ANSWERS if cells[c] != row[c]]
        if cells["outcome"] != row["outcome"]:
            bad.append("outcome")
        compared += 1
        for c in bad:
            print(f"FAIL {row['group']:8s} {case:26s} {c}: ij1={row[c][:70]!r} "
                  f"pyfiji={cells[c][:70]!r}")
        if bad:
            disagreeing += 1
    print(f"\n{len(rows)} rows: {compared} compared, {gated} gated and refused, "
          f"{skipped} skipped on both sides, {disagreeing} disagreeing")
    return 1 if disagreeing else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--measure", action="store_true",
                    help="run tools/avi_reader_reference.js under jjs")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the committed reference")
    ap.add_argument("--measure-run", action="store_true",
                    help="run tools/avi_reader_run_reference.js under jjs")
    ap.add_argument("--compare-run", action="store_true",
                    help="diff PyFiji's AVI_Reader.run against the committed run reference")
    args = ap.parse_args(argv)
    if args.measure:
        return measure()
    if args.compare:
        return compare()
    if args.measure_run:
        return measure_run()
    if args.compare_run:
        return compare_run()
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
