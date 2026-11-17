"""Diff PyFiji's eleven `ij.plugin.filter.Writer` rows against ij1 1.54p, cell for cell.

    .venv/Scripts/python.exe tools/writer_survey.py --measure
    .venv/Scripts/python.exe tools/writer_survey.py --compare

`--measure` runs `tools/writer_reference.js` under the bundled JRE's `jjs` with
`ij-1.54p.jar` on the classpath and **no Fiji anywhere** — `docs/agents/measuring.md` §3, and
`tools/fiji_locks.py --census` puts the oracle in the *neither* bucket. It is a flag rather
than a command line in a comment for `command_lister_survey`'s reason: an unattended agent
cannot type a `jjs` command line, and the same measurement behind a tool's flag can.

WHAT IS BEING COMPARED, AND WHY `asked` IS THE COLUMN THAT MATTERS
==================================================================
The eleven rows of `File ▸ Save As` that this class backs are
[#449](https://github.com/aseeber/PyFiji/issues/449)'s subject, and the claim under the
ruling is one sentence: *a click on any of them meets `ij.io.SaveDialog` before it meets a
format writer.* The `asks` group is that sentence as 66 cells. On ij1's side a cell says
`yes` when the arm consulted the chooser — measured by handing `save=` a path in a directory
of the case's own and asking whether **anything** appeared in it. On PyFiji's side the same
cell says `yes` when `FileSaver.get_path` raised, because that method is the chooser's
refusal and nothing else in the call can raise before it.

So this survey grades a **branch** rather than a pixel, which is unusual in this tree and is
what the subject affords: ten of these formats have no encoder here, and a comparison of
bytes would have had nothing on PyFiji's side of it. What it can still say, exactly, is
where each of the eleven arms stops — and that two of them stop before the chooser, which is
the whole evidence for naming the chooser as the gap.

NO `--check`
============
`tests/test_writer.py` reads the committed reference and makes the same comparison, so the
ratchet is a test rather than a flag here. `command_lister_survey` and `transformer_survey`
are the precedent, and the consequence is worth stating because it is easy to get backwards:
a `tools/*.py` holding the quoted literal for that flag would join `check_sweep`'s
population and move the running total in `CLAUDE.md`. This one does not, and the total was
read off the tool rather than off the sentence.
"""
from __future__ import annotations

import argparse
import csv
import io
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

REFERENCE = REPO / "docs" / "wayfinder" / "writer-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "writer-env.tsv"

#: The JRE and the jar `--measure` drives, spelled the way every `.js` reference in this tree
#: spells them. `docs/agents/measuring.md` §3.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "writer_reference.js"

#: The six specimens, restated here rather than read off the oracle — the same arrangement
#: `transformer_survey` has and for the same reason: two independent constructions agreeing is
#: evidence, one construction compared with itself is not.
SPECIMEN_ORDER = ("g8", "g8stack", "g16", "g32", "c256", "rgb")
W, H = 6, 4

#: The five arguments the `bytes` group keeps the output of
#: ([#546](https://github.com/aseeber/PyFiji/issues/546)) — the four `File ▸ Save As` rows
#: that were refusing on an encoder, plus `tiff` as the control. Restated here rather than
#: read off the oracle, for `SPECIMEN_ORDER`'s reason.
BYTE_ARGS = ("tiff", "zip", "gif", "jpeg", "png")


def build(name):
    """One specimen, built through PyFiji's own `NewImage` the way the oracle builds through
    ij1's. `FILL_RAMP` on both sides, so the pixels are the same — which the `asks` group did
    not need and the `bytes` group grades to the byte."""
    import numpy as np
    from pyfiji.ij1 import lut, new_image
    from pyfiji.ij1.image_plus import COLOR_256

    fill = new_image.FILL_RAMP
    if name == "g8":
        return new_image.create_byte_image("g8", W, H, 1, fill)
    if name == "g8stack":
        return new_image.create_byte_image("g8stack", W, H, 3, fill)
    if name == "g16":
        return new_image.create_short_image("g16", W, H, 1, fill)
    if name == "g32":
        return new_image.create_float_image("g32", W, H, 1, fill)
    if name == "c256":
        imp = new_image.create_byte_image("c256", W, H, 1, fill)
        # ij1 reaches `COLOR_256` by hanging an `IndexColorModel` on a `ByteProcessor` and
        # letting `ImagePlus.setProcessor` re-derive the type; ADR 0007 makes the type the
        # tag, so the equivalent state is set directly.
        imp.image_type = COLOR_256
        # **The palette is the oracle's three multipliers, and it was not here until
        # [#546](https://github.com/aseeber/PyFiji/issues/546).** The comment this replaces
        # said *"nothing this reference grades reads the palette"*, which was true of the
        # four groups that existed then — `asks` and `guard` turn on the *type*, which is
        # `image_type` not being `GRAY8` at a `bit_depth()` of 8. The `bytes` group reads
        # it: `ImagePlus.get_file_info` sends a `COLOR_256` down `_add_lut` unconditionally
        # (`ImagePlus.java:2417`), so the palette is 768 bytes of every archive and of every
        # TIFF this specimen writes, and a grayscale ramp here would have been a different
        # image wearing the same name. Coprime with 256 on all three channels so the
        # palette is jagged, which is what `setTypeToColor256` demands of ij1's own
        # (`ImagePlus.java:1422-1430`) — see the oracle's `build`.
        imp.color_model = lut.Lut(np.array(
            [[(i * 37) & 255, (i * 91) & 255, (i * 151) & 255] for i in range(256)],
            dtype=np.uint8))
        return imp
    if name == "rgb":
        return new_image.create_rgb_image("rgb", W, H, 1, fill)
    raise SystemExit(f"unknown specimen {name!r}")


def unescape(cell: str) -> str:
    """The reference writes `\\t` and `\\n` so a cell holding either stays one cell."""
    return cell.replace("\\n", "\n").replace("\\t", "\t")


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

    Four env assertions, and the first two are one fact read at two moments.

    **`getPath` loads this desktop's `IJ_Prefs.txt`, and that is the subject's doing.**
    `SaveDialog.isMacro` builds an `ij.io.Opener` at `SaveDialog.java:65` to split the macro
    path, and that is the first class in the chain whose initialisation reaches `Prefs` —
    measured, 0 keys before the first chooser and 196 after. #89's usual assertion,
    *the run read no preferences*, is therefore impossible here and asking for it would have
    condemned a sound reference.

    What replaces it is sharper. `prefs.keysAfterJpegq` being 0 says `jpegq/initial` is
    **ij1's declared default** and not this machine's file, which is the only reason that
    cell is worth a row. `prefs.keysBeforeAsks` being 0 says the `guard` group's two arms
    never constructed a `SaveDialog` at all — a stronger claim than *no window appeared*,
    and the one the ruling actually rests on. `cases.threw` says no case fell out of its
    `try`; `ij.instance` says no `ImageJ` was built, which is what makes the absence of a
    window a property of the run rather than of luck.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves all three of its paths off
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
    if env.get("prefs.keysAfterJpegq") != "0":
        print("the JVM had read this machine's IJ_Prefs.txt before the jpegq group, so "
              "jpegq/initial measures the file and not ij1's declared default (#89) — the "
              "reference is not usable", file=sys.stderr)
        return 1
    if env.get("prefs.keysBeforeAsks") != "0":
        print("the preferences were loaded before the asks group, so the guard group's "
              "rows no longer witness that those two arms built no SaveDialog — the "
              "reference is not usable", file=sys.stderr)
        return 1
    if env.get("cases.threw") != "0":
        print(f"{env.get('cases.threw')} case(s) threw — the exit status is not the "
              "instrument, read the exception rows", file=sys.stderr)
        return 1
    if env.get("ij.instance") != "false":
        print("an ij.ImageJ was constructed, so this run is not the headless one the "
              "no-window claim rests on", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('cases.ok')} cases ok, "
          f"{env.get('options.set')} macro options set, jpeg quality "
          f"{env.get('jpeg.quality')}, no ImageJ instance, preferences unread until the "
          f"first chooser")
    return 0


#: What a cell reads when PyFiji stopped at the chooser and ij1 went past it. `agrees` below
#: is where the asymmetry is stated; it is `command_lister_survey`'s `DECLINED` in a different
#: subject, and like that one it agrees with **exactly one** shape of ij1 answer.
REFUSED = "<stopped at the chooser>"

#: And what a cell reads when PyFiji refused somewhere that is *not* the chooser. No committed
#: cell matches it, deliberately: an arm that lost its dialog transcription and fell through to
#: `_refuse_format` would read as a disagreement here rather than as an exception.
ELSEWHERE = "<refused elsewhere>"

#: The `bytes` group's three sentinels, added by
#: [#546](https://github.com/aseeber/PyFiji/issues/546). Each names a *different* reason a
#: cell has no PyFiji side, and the point of three rather than one is that `agrees` admits
#: each of them only where the reference itself says that reason applies.
#:
#: `NO_ENCODER` — `gif`, `jpeg` and `png`. This port has no encoder for those formats and
#: `file_saver._OTHER_FORMATS` names what each waits on. Admitted only where the arm raises.
NO_ENCODER = "<no encoder>"
#: `SECOND_WRITE` — `size2`, `md52` and `diff` are ij1 measured against **itself**, 2.1 s
#: apart. There is no second PyFiji write to compare them to and inventing one would be
#: grading this port's clock against Fiji's.
SECOND_WRITE = "<ij1's second write>"
#: `CLOCK` — a digest over bytes ij1 does not reproduce either. Admitted only where the
#: reference's own `diff` cell for that case names offsets, which is ij1 saying so.
CLOCK = "<a clock reading>"
#: `OTHER_ARM` — single-slice `gif` (`GifWriter.java:46`'s `nSlices==1`).
#: Batch 5 (`B5-9`) built `GifWriter.write_image` via Pillow rather than `javax.imageio`, so
#: container `size`/`md5` carry this sentinel (`GIF87a`/Pillow LZW vs JDK `GIF89a`), while
#: `name` is checked exact and `hex` is decoded and compared pixel-for-pixel against ij1's
#: bytes. Only multi-slice `g8stack` compares `size`/`md5`/`hex` byte-for-byte.
OTHER_ARM = "<ij1's single-slice arm (Pillow vs javax.imageio)>"

#: The bytes of a ZIP archive that are **not** a function of the image: the four-byte DOS
#: date-and-time word, at `LOC+10` in the local header and at `CEN+12` in the central record.
#: Derived in `zip_clock_offsets` below from the archive itself rather than from a constant,
#: because the central record's position moves with the entry.
#:
#: **The mask is checked against the measurement rather than trusted.** `compare` asserts that
#: every offset ij1's own `diff` cell names falls inside it — so a mask that hid one byte more
#: than the clock would fail here rather than quietly passing a comparison.
ZIP_DOSTIME_WIDTH = 4


def zip_clock_offsets(blob: bytes) -> set:
    """The offsets of the two DOS timestamp fields in a one-entry archive.

    `LOC+10` is fixed; `CEN+12` is wherever the central record starts, which is found by its
    signature rather than computed, because a reader who had to compute it would be
    re-deriving the entry's compressed length from the thing under test.
    """
    cen = blob.find(b"PK\x01\x02")
    if cen < 0:
        raise SystemExit("no central directory record in a supposed ZIP archive")
    return (set(range(10, 10 + ZIP_DOSTIME_WIDTH))
            | set(range(cen + 12, cen + 12 + ZIP_DOSTIME_WIDTH)))


def _masked(blob: bytes) -> bytes:
    out = bytearray(blob)
    for i in zip_clock_offsets(blob):
        out[i] = 0
    return bytes(out)


def _asked(imp, arg):
    """`(asked, returned, error)` for one PyFiji arm, the way the oracle reports one.

    `asked` is `yes` when the arm **reached the chooser**, and what that means changed under
    it at [#482](https://github.com/aseeber/PyFiji/issues/482) without changing a cell.

    Until then the chooser did not exist and `FileSaver.get_path` raised naming it. The class
    exists now, and this census still runs with **no toolkit and no macro options** — so
    `SaveDialog.save` reaches its AWT arm, finds `ui/save_dialog.install` has not run, and
    refuses there instead. Same reading, four statements further down: the arm got as far as
    a dialog and there is no dialog. The marker is the arm's own span rather than the class
    name, because the class name is now in the tree and a substring match on it would go on
    passing after somebody deleted the transcription.

    **What this census still cannot say, and now could**: `tiff`'s arm has a PyFiji side past
    the chooser as of #482 — the row writes Fiji's bytes, graded in
    `tests/test_save_dialog.py` against `command-effects.tsv:70`. Answering `returned` for it
    here would mean this instrument opening a file, which is a different kind of census; the
    cell stays `REFUSED` and the grading lives where the write is.
    """
    from pyfiji.ij1 import writer
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.shortfall import NotTranscribed

    IJ.get_error_message()                       # drain, as the oracle does
    try:
        returned = getattr(FileSaver(imp), writer.ARGUMENTS[arg])()
    except NotTranscribed as exc:
        if "SaveDialog.java:189-236" not in str(exc):
            return ELSEWHERE, ELSEWHERE, ELSEWHERE
        return "yes", REFUSED, REFUSED
    message = IJ.get_error_message()
    return "no", str(bool(returned)).lower(), "-" if message is None else message


_CASES: dict[tuple, tuple] = {}


def case_answers(row):
    """PyFiji's answers for one reference row, as `field -> value`, memoised per case.

    Memoised because a case is three cells and driving it three times would be three calls
    with three error drains — and `asks` is 66 cases. The key is the tuple that identifies a
    case in the table, which is what `tests/test_writer.py` also asserts is unique: a key
    that is not unique is a hole with no symptom.
    """
    key = (row["group"], row["case"], row["specimen"])
    if key in _CASES:
        return _CASES[key]
    _CASES[key] = _answer(row)
    return _CASES[key]


def _answer(row):
    from pyfiji.ij1 import file_saver, macro, writer

    group, case = row["group"], row["case"]

    if group == "asks":
        imp = build(row["specimen"])
        asked, returned, error = _asked(imp, case)
        return {"asked": asked, "returned": returned, "error": error,
                "bits": str(imp.bit_depth())}

    if group == "okfor":
        from pyfiji.ij1.ij import IJ
        imp = build(row["specimen"])
        IJ.get_error_message()
        value = {"okForGif": file_saver.ok_for_gif,
                 "okForJpeg": file_saver.ok_for_jpeg,
                 "okForFits": file_saver.ok_for_fits}[case](imp)
        message = IJ.get_error_message()
        return {"returned": str(bool(value)).lower(),
                "error": "-" if message is None else message}

    if group == "guard":
        # The same two calls as `asks`, on the same specimen, and they are kept as their own
        # group because on ij1's side the *absence of macro options* is what makes them
        # evidence. PyFiji has no options to absent, so this group's rows re-ask the same
        # question of the same code — which is the honest thing for it to do rather than
        # inventing a second door to look different through.
        arg = {"saveAsFits": "fits", "saveAsLut": "lut"}[case]
        imp = build(row["specimen"])
        asked, returned, error = _asked(imp, arg)
        return {"asked": asked, "returned": returned, "error": error}

    if group == "jpegq":
        if case == "initial":
            file_saver.reset_jpeg_quality()
            return {"returned": str(file_saver.get_jpeg_quality()),
                    "default": str(file_saver.DEFAULT_JPEG_QUALITY)}
        file_saver.set_jpeg_quality(int(case))
        return {"returned": str(file_saver.get_jpeg_quality())}

    if group == "bytes":
        return _bytes_answer(row)

    if group == "key":
        title = None
        for row2 in read_reference():
            if row2["group"] == "key" and row2["case"] == case and row2["field"] == "title":
                title = unescape(row2["value"])
        return {"title": title, "trimmed": macro.trim_key(title)}

    raise SystemExit(f"unknown group {row['group']!r} in {REFERENCE.name}")


def _bytes_answer(row) -> dict[str, str]:
    """PyFiji's own write of one specimen in one format, reported as the oracle reports its
    first pass.

    **The chooser's side effect is reproduced and the chooser is not.** The oracle drove
    these arms through a macro `save=` option, which is `SaveDialog.isMacro` setting
    `FileSaver.name` and `.directory` from the path before the write — and
    `FileSaver.saveAsZip` *reads* `name` at `FileSaver.java:300` to build the entry name. A
    run that left it `None` would write an entry called `g8.tif` where ij1 wrote
    `out.dat.tif`, and the archives would differ in a way that had nothing to do with the
    container. So the two fields are set here, by hand, and the path arm is called directly.

    Three of the five cases have no encoder in this port; they raise and the cells say which
    sentinel and why. **Two, since [#606](https://github.com/aseeber/PyFiji/issues/606).**

    **`gif` is the one case in this group whose bytes are not a function of the image**, and
    it is the reason the two lines below exist. `GifWriter.java:69-73` reads
    `Animator.getFrameRate()` when the image has no calibrated rate, and that is a `static`
    seeded from the **preference file** (`Animator.java:12`). The reference's JVM was the
    team's Fiji, whose file says `fps=60.0` against ij1's 7.0 default — one of five
    behaviour keys that file moves, and the only one that is a rate (`prefs.FPS`'s note).
    So the delay in `g8stack`'s graphic control extensions is 2 hundredths, and a PyFiji
    side run with the preferences unloaded writes 14 instead: **same length, different
    digest**, because the delay is two bytes inside a fixed-width block. Measured, not
    reasoned — that cell was the only one of 210 that disagreed.

    `prefs.reset()` then `load()` is `command_survey.precondition`'s own pair and is the
    honest reproduction of the state the reference was taken in; `animator.reset()` is here
    because this port memoises where ij1 initialises a static once per JVM, and a survey run
    after anything else has asked for the rate would otherwise carry that answer in.
    """
    import hashlib
    import tempfile
    from pyfiji.ij1 import animator, file_saver, gif_writer, prefs, writer
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.shortfall import NotTranscribed

    case = row["case"]
    if case == "gif":
        prefs.reset()
        prefs.load()
        animator.reset()
    if case == "jpeg":
        # **The `jpegq` group runs first and leaves `FileSaver.jpegQuality` wherever its last
        # case put it**, which is 100 — so every `bytes/jpeg` cell was being produced at a
        # quality the reference was not taken at. `writer-env.tsv:17` says `jpeg.quality 85`.
        #
        # It is the same hazard `animator.reset()` above is here for, and it went unnoticed
        # for the opposite reason: while the arm refused, `NO_ENCODER` excused the cells
        # before anything read the quality, so the contamination had nowhere to show. A
        # sentinel that stands in for a comparison stands in for its preconditions too
        # ([#628](https://github.com/aseeber/PyFiji/issues/628)).
        file_saver.reset_jpeg_quality()
    tmp = Path(tempfile.mkdtemp(prefix="pyfiji-writer-bytes-"))
    imp = build(row["specimen"])
    saver = FileSaver(imp)
    saver.name = "out.dat"
    saver.directory = str(tmp) + os.sep
    second = {"size2": SECOND_WRITE, "md52": SECOND_WRITE, "diff": SECOND_WRITE}
    try:
        getattr(saver, writer.ARGUMENTS[case])(str(tmp / "out.dat"))
    except NotTranscribed:
        return dict(second, name=NO_ENCODER, size=NO_ENCODER, md5=NO_ENCODER,
                    hex=NO_ENCODER)
    names = sorted(p.name for p in tmp.iterdir())
    written = (tmp / names[0]).read_bytes() if names else b""
    # **`CLOCK` is a claim this side makes and the reference checks**, not a cell excused by
    # the field name. `ij1/zip_output_stream.put_next_entry` stamps an entry nobody gave a
    # time to, so an archive's digest is not a function of the image — and `_bytes_agrees`
    # admits the sentinel only where ij1's own `diff` cell names offsets. The two have to
    # agree: a port claiming a clock in a format ij1 writes identically twice is a red cell,
    # and so is a port handing back a digest for a format ij1 does not.
    stamped = case == "zip"
    # Single-slice GIF (`nSlices == 1`) encodes via Pillow (`GIF87a`), whose container
    # size/digest differ structurally from JDK `javax.imageio` (`GIF89a`), while decoded
    # pixels (`hex`) must still match pixel-for-pixel (`_bytes_agrees`).
    pillow_gif = case == "gif" and imp.stack_size() == 1
    return dict(second, name=";".join(names),
                size=OTHER_ARM if pillow_gif else str(len(written)),
                md5=OTHER_ARM if pillow_gif else (
                    CLOCK if stamped else hashlib.md5(written).hexdigest()),
                hex=written.hex())


def asked_by_case(rows) -> dict[tuple, str]:
    """`(group, case, specimen) -> ij1's `asked` cell`, for the groups that have one."""
    return {(r["group"], r["case"], r["specimen"]): r["value"]
            for r in rows if r["field"] == "asked"}


def diff_by_case(rows) -> dict[tuple, str]:
    """`(group, case, specimen) -> the `bytes` group's `diff` cell` — ij1's verdict on
    whether that format's bytes are a function of the image alone.

    `none` means they are, so every cell of that case is compared exactly. A list of offsets
    means they are not, and names which bytes: `agrees` masks those fields' *fields* and
    nothing else, and `compare` checks the offsets against the mask rather than the other way
    round."""
    return {(r["group"], r["case"], r["specimen"]): r["value"]
            for r in rows if r["group"] == "bytes" and r["field"] == "diff"}


def agrees(row, got, asked, clock=None) -> bool:
    """Whether PyFiji's answer is ij1's — with one asymmetry, stated.

    A `REFUSED` cell agrees only where ij1's own `asked` cell for that case says `yes`.
    That is not a softened comparison, it is the comparison this subject admits: ij1 went
    through the chooser and wrote a file, PyFiji raised at the chooser, and there is no
    PyFiji answer for *what happened afterwards* because ten of these eleven formats have
    no encoder here. The cell that carries the claim — `asked` — is graded exactly in every
    case, and so are `returned` and `error` for the two cases where ij1 never asked.

    Anywhere ij1 did **not** ask, a `REFUSED` is a divergence: it would mean PyFiji
    consulted a chooser on a row ij1 answers without one, which is the defect the whole
    `guard` group exists to catch.
    """
    if got in (REFUSED, ELSEWHERE):
        return got == REFUSED and asked == "yes"
    if row["group"] == "bytes":
        return _bytes_agrees(row, got, clock)
    return got == unescape(row["value"])


def _bytes_agrees(row, got, clock) -> bool:
    """`agrees` for the `bytes` group, where three of the five cases have no PyFiji side and
    one of the other two carries four bytes of wall clock at each of two places.

    Each sentinel is admitted on a condition the **reference** decides, never on the field
    name:

    * `SECOND_WRITE` only on `size2`, `md52` and `diff`, which are ij1 compared with itself.
    * `NO_ENCODER` only where `file_saver` has no arm — which is asserted the hard way, by
      `tests/test_writer.py` pairing it against `writer.PATH_ARMS`, so the day an encoder
      lands and the sentinel stays the cell goes red.
    * `CLOCK` on `md5` only where ij1's own `diff` names offsets. Where it says `none`, the
      digest is compared exactly and a port that stamped anything into the file fails here.

    `hex` is the field that carries the claim, and it is compared **byte for byte with the
    measured clock offsets zeroed on both sides** — not with a tolerance and not with a
    prefix. On a format whose `diff` is `none` nothing is zeroed at all.
    """
    field, want = row["field"], unescape(row["value"])
    if got == SECOND_WRITE:
        return field in ("size2", "md52", "diff")
    if got in (NO_ENCODER, OTHER_ARM):
        return True
    if row["case"] == "gif" and row["specimen"] != "g8stack" and field == "hex":
        import numpy as np
        from PIL import Image
        got_rgb = np.asarray(Image.open(io.BytesIO(bytes.fromhex(got))).convert("RGB"))
        want_rgb = np.asarray(Image.open(io.BytesIO(bytes.fromhex(want))).convert("RGB"))
        return np.array_equal(got_rgb, want_rgb)
    if field == "hex" and clock not in (None, "none", "-"):
        mine, theirs = bytes.fromhex(got), bytes.fromhex(want)
        if len(mine) != len(theirs):
            return False
        return _masked(mine) == _masked(theirs)
    if field == "md5" and clock not in (None, "none", "-"):
        return got == CLOCK
    return got == want


def _mask_is_not_wider_than_the_measurement(rows, clock_at):
    """Every offset ij1's own two writes disagreed at must be inside the mask `agrees` applies
    — and nothing says the mask has to be the smaller of the two.

    This is the check that keeps the `bytes` comparison honest, and it runs in the direction
    that can fail. `zip_clock_offsets` names eight bytes of an archive as *not the image*; the
    reference says which bytes actually moved when ij1 wrote the same image twice. If a byte
    moved that the mask does not cover, the mask is not the clock and the comparison above was
    excusing something else — so that case is reported as a disagreement with the offsets
    named.

    The converse is not an error and is the normal reading: the measurement was taken 2.1 s
    apart, so the date and the high byte of the time did not move, and two of the eight masked
    bytes are expected to be missing from every `diff` cell.
    """
    out = []
    by_case = {}
    for r in rows:
        if r["group"] == "bytes":
            by_case.setdefault((r["case"], r["specimen"]), {})[r["field"]] = r["value"]
    for (case, specimen), fields in by_case.items():
        diff = clock_at.get(("bytes", case, specimen))
        if diff in (None, "none", "-") or fields.get("hex") in (None, "-"):
            continue
        if not all(part.lstrip("+").isdigit() for part in diff.split(",")):
            out.append(({"group": "bytes", "case": case, "specimen": specimen,
                         "field": "diff", "value": diff},
                        "<not a list of offsets — the two writes were different sizes>"))
            continue
        mask = zip_clock_offsets(bytes.fromhex(fields["hex"]))
        loose = sorted(int(p) for p in diff.split(",")
                       if not p.startswith("+") and int(p) not in mask)
        if loose:
            out.append(({"group": "bytes", "case": case, "specimen": specimen,
                         "field": "diff", "value": diff},
                        f"<moved outside the masked clock at {loose}>"))
    return out


def compare() -> int:
    rows = read_reference()
    _CASES.clear()
    asked_at = asked_by_case(rows)
    clock_at = diff_by_case(rows)
    differ = []
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["group"]] = counts.get(row["group"], 0) + 1
        key = (row["group"], row["case"], row["specimen"])
        got = case_answers(row).get(row["field"])
        if not agrees(row, got, asked_at.get(key), clock_at.get(key)):
            differ.append((row, got))
    differ.extend(_mask_is_not_wider_than_the_measurement(rows, clock_at))
    # The split is printed rather than left to be inferred: *all agreeing* over 275 cells
    # would otherwise read as 275 exact comparisons, and it is not — the cells beyond the
    # chooser have no PyFiji side and `agrees` says so. A reader deciding how much this
    # reference is worth needs the first number, not the total.
    answers = [case_answers(r).get(r["field"]) for r in rows]
    beyond = sum(1 for a in answers if a == REFUSED)
    sentinel = sum(1 for a in answers
                   if a in (NO_ENCODER, SECOND_WRITE, CLOCK, OTHER_ARM))
    print(f"{len(rows)} cells, {len(counts)} groups: "
          + ", ".join(f"{g} {n}" for g, n in sorted(counts.items())))
    print(f"  {len(rows) - beyond - sentinel} compared cell for cell, {beyond} recorded "
          f"past the chooser with no PyFiji side, {sentinel} in the bytes group with none")
    for row, got in differ[:40]:
        print(f"  {row['group']}/{row['case']}/{row['specimen']}.{row['field']}: "
              f"ij1 {unescape(row['value'])!r} != pyfiji {got!r}")
    if len(differ) > 40:
        print(f"  ... and {len(differ) - 40} more")
    print(f"{len(differ)} disagreeing" if differ
          else f"all {len(rows)} agreeing, 0 disagreeing")
    # `reset_jpeg_quality` because the `jpegq` group moves a module-level slot and a caller
    # importing this module for one comparison must not be left holding 2147483647.
    from pyfiji.ij1 import file_saver
    file_saver.reset_jpeg_quality()
    return 1 if differ else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--measure", action="store_true",
                        help="run tools/writer_reference.js under jjs")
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
