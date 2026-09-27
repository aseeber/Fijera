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


def build(name):
    """One specimen, built through PyFiji's own `NewImage` the way the oracle builds through
    ij1's. `FILL_RAMP` on both sides, so the pixels are the same and nothing here depends on
    that — the `asks` group turns on the image's *type*, never on its values."""
    from pyfiji.ij1 import new_image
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
        # tag, so the equivalent state is set directly. Nothing this reference grades reads
        # the palette — what the cells turn on is that `image_type` is not `GRAY8` while
        # `bit_depth()` is still 8, which is the pair `saveAsLut` and `okForFits` disagree
        # about how to ask.
        imp.image_type = COLOR_256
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

    if group == "key":
        title = None
        for row2 in read_reference():
            if row2["group"] == "key" and row2["case"] == case and row2["field"] == "title":
                title = unescape(row2["value"])
        return {"title": title, "trimmed": macro.trim_key(title)}

    raise SystemExit(f"unknown group {row['group']!r} in {REFERENCE.name}")


def asked_by_case(rows) -> dict[tuple, str]:
    """`(group, case, specimen) -> ij1's `asked` cell`, for the groups that have one."""
    return {(r["group"], r["case"], r["specimen"]): r["value"]
            for r in rows if r["field"] == "asked"}


def agrees(row, got, asked) -> bool:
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
    return got == unescape(row["value"])


def compare() -> int:
    rows = read_reference()
    _CASES.clear()
    asked_at = asked_by_case(rows)
    differ = []
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["group"]] = counts.get(row["group"], 0) + 1
        got = case_answers(row).get(row["field"])
        if not agrees(row, got,
                      asked_at.get((row["group"], row["case"], row["specimen"]))):
            differ.append((row, got))
    # The split is printed rather than left to be inferred: *all agreeing* over 275 cells
    # would otherwise read as 275 exact comparisons, and it is not — the cells beyond the
    # chooser have no PyFiji side and `agrees` says so. A reader deciding how much this
    # reference is worth needs the first number, not the total.
    beyond = sum(1 for r in rows
                 if case_answers(r).get(r["field"]) == REFUSED)
    print(f"{len(rows)} cells, {len(counts)} groups: "
          + ", ".join(f"{g} {n}" for g, n in sorted(counts.items())))
    print(f"  {len(rows) - beyond} compared cell for cell, {beyond} recorded past the "
          f"chooser with no PyFiji side")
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
