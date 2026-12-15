"""Reads back what Fiji recorded about `File ▸ Import ▸ Image Sequence…` (#41).

    .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/import_reference.js
    python tools/import_survey.py --check

`tools/import_reference.js` records the submenu's 53 rows, `getFilteredList`'s three
arms, the slice-label chain and ten (start, step, count, filter) imports. This parses
the five TSVs it writes and, with `--check`, verifies PyFiji against them.

Needs Fiji *once*, to write the reference. After that the five TSVs are committed under
`docs/wayfinder/` and everything here runs anywhere — except the four checks that need
the team's own folder, which say so and skip.

WHAT `--check` ADDS OVER THE TEST SUITE
=====================================
`tests/test_import_sequence.py` asserts the same files, so this is not the gate — it is
the thing you run *while* changing the import, because it prints the whole table side by
side instead of stopping at the first mismatch. Four panes:

  menu      ij1's twelve against `IJ_Props.txt`, and Fiji's 41 counted rather than
            shown, so "Fiji injected this row" stays a subtraction
  filter    eleven filter cases, with the legacy fall-through that is the finding
  labels    the label chain link by link, quoted and with lengths, because a `""`, a
            `None` and a dropped column print identically
  sequence  ten imports, and the Log beside the slice count — the only column that
            separates the two ways of reaching seventeen slices

`--pane` limits it. Exit status is 0 when every comparable row agrees.

ONE PREDICATE FOR BUILT-OR-REFUSED, AND THE FLOOR FOR THE ROW COUNT
==================================================================
Both halves of `pane_menu` were wrong at once, for different reasons and on different
dates, and nothing in the suite runs this tool so neither was seen for three weeks
([#168](https://github.com/aseeber/PyFiji/issues/168)).

The split was hand-rolled here as `COMMANDS[label][0] is not NotBuilt`, so a row refusing
with `NeedsMechanism` counted as **built** — [#141](https://github.com/aseeber/PyFiji/issues/141)'s
finding recurring in a second tool. It calls `command_survey.is_built` now, which is not
housekeeping: `URL...` is answered by that function's **per-arm** rung
(`url_opener.BUILT_LABELS`, `url_opener` registering 38 labels through two doors), so a
local class-level predicate agrees on one of these twelve by coincidence rather than by
asking the right question -- and would call a `url_opener` arm built the day one is
registered before it is built.

The two expectations it compared against were **progress figures typed into a fidelity
instrument**, which go stale when the work lands rather than when something breaks:
`URL...` was built by #56 and never added to them, and #147 moved `Results... ` and
`Table... ` onto `NeedsMechanism`. So the partition of the twelve is **printed here and
asserted nowhere** — `CONTEXT.md`'s thirty-second caution, applied to a tool instead of a
paragraph. What is asserted is what the reference can adjudicate.

`row count` compared the live menu against all 53 and went red at **#68**, on 2026-07-30:
before it, `menus.submenu_items` read a hand-listed `FIJI_SUBMENU_ITEMS` holding all 53
rows, and `add_menu_bar` builds the **vendored floor** instead — ij1's twelve (ADR 0017
§4), with the 41 arriving from an install. So the comparison is against the reference's
first twelve, and that they are a contiguous prefix is now asserted rather than assumed,
which is the guard `tests/fiji_rows.py` states and this tool never did.

**The 53-row form was the weaker check, not the stronger one — and then it stopped being
weak.** `tests/fiji_rows.install` used to replay those 41 rows out of the very file they
were then compared against, so 41 of the 53 comparisons were the reference against itself
and only the twelve ever compared PyFiji to Fiji.
[#236](https://github.com/aseeber/PyFiji/issues/236) deleted the replay: the rows come from
the install's own jars through a `MainWindow` build now, so
`tests/test_import_sequence.py`'s 53 are 53 comparisons. This pane stays at twelve anyway,
and for a reason that has nothing to do with strength — it must run on a bare checkout,
where ij1's twelve are all there are (ADR 0017 §4), and a tool importing a helper out of
`tests/` would invert the direction those two trees depend in.

THE ONE ROW THAT CANNOT BE REPLAYED, AND WHY IT IS STILL CHECKED
==============================================================
`bitdepth=32` reached Fiji through `FolderOpener.open(path, options)`, whose
`setOptions` reads a key the dialog does not have (`FolderOpener.java:93` against
`:581,612-613`). PyFiji drives the *dialog*, so the equivalent request is
`type=32-bit` — and it raises, because ij1's answer is a stack that reports 32-bit over
unconverted 16-bit pixels (`stack.setBitDepth` is advisory; `ImageStack.getProcessor`
dispatches on the pixel array's runtime type). So the row is checked as a **refusal
naming the measured outcome** rather than as a match, and it is printed as `REFUSED`
rather than skipped — an unreplayable row that vanishes from the table is how a
divergence becomes invisible.
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fixture

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"
BUILD = ROOT / "build" / "import-reference"

#: The team's own folder, which no checkout carries: `PYFIJI_FIXTURE_DIR` or
#: `fixture.local` says where it is, and is `None` when neither does. The four panes
#: that need it skip and say so, which is what the module docstring promises.
FOLDER = fixture.folder()

#: The reference's options strings respelled for the macro door. See the module
#: docstring on the one that is absent.
SWEEP = {
    "filter only": "filter=green_cam0 sort",
    "start=3": "filter=green_cam0 start=3 sort",
    "start=2": "filter=green_cam0 start=2 sort",
    "step=2": "filter=green_cam0 step=2 sort",
    "count=5": "filter=green_cam0 count=5 sort",
    "start=2 count=3 step=2": "filter=green_cam0 start=2 count=3 step=2 sort",
    "start=999": "filter=green_cam0 start=999 sort",
    "no filter": "sort",
    "regex .pgm suffix": "filter=(green_cam0\\.pgm$) sort",
    "bitdepth=32": None,                      # see the module docstring
}


def read_tsv(name):
    """One reference TSV, preferring the committed copy over a fresh `build/` one."""
    for base in (WAYFINDER, BUILD):
        path = base / name
        if path.exists():
            lines = path.read_text(encoding="utf-8").splitlines()
            header = lines[0].split("\t")
            return [dict(zip(header, line.split("\t"), strict=False)) for line in lines[1:]]
    raise SystemExit(f"{name} is in neither {WAYFINDER} nor {BUILD}; run the .js first")


def quoted(value):
    """The reference's own `[text] len=N` form, so a comparison is on both halves."""
    return f"[{value}] len={len(value)}"


class Report:
    def __init__(self):
        self.failures = 0
        self.pane = ""
        self.failed: list[tuple[str, str]] = []

    def row(self, label, got, want, note=""):
        ok = got == want
        if not ok:
            self.failures += 1
            self.failed.append((self.pane, label))
        mark = "  ok " if ok else "FAIL"
        print(f"  {mark}  {label:<34} {got!r}")
        if not ok:
            print(f"        {'':<34} want {want!r}")
        elif note:
            print(f"        {'':<34} {note}")

    def note(self, text):
        print(f"        {text}")


def pane_menu(report):
    # The sibling tool's predicate rather than one of ours -- see the module docstring.
    # Imported here and not at the top because it pulls in numpy and `run_order_tiers`,
    # and because it reads `sys.argv` for `--ijpath` at import time: an option this tool
    # does not have, and must not grow one that means something else.
    import command_survey

    from pyfiji.ij1 import executer, menus

    print("\n== menu: File > Import, ij1's twelve of Fiji's 53 ==")
    measured = read_tsv("import-menu.tsv")

    # ij1's twelve carry a props value and can be refused by class; Fiji's 41 carry
    # none, so nothing in *ij1* names them. What names them is their own jar's
    # `plugins.config`, which is a thing only an install has — see #236, where the
    # "registered against nothing" reading turned out to be a property of the replay.
    ij1_rows = [r for r in measured if r["props_value"]]
    fiji_rows = [r for r in measured if not r["props_value"]]

    # And they are a contiguous *prefix*, which is the whole of why a bare checkout's
    # twelve are comparable to Fiji's first twelve at all. `tests/fiji_rows.SUBMENUS`
    # carries the same twelve as the count ij1 itself supplies; this pane compared against
    # 53 without it.
    report.row("ij1's rows are the first twelve",
               measured[:len(ij1_rows)] == ij1_rows, True)

    want = []
    for row in ij1_rows:
        if row["kind"] == "separator":
            want.append("-")
        elif row["kind"] == "submenu":
            want.append(row["label"] + ">")
        else:
            want.append(row["label"])
    got = menus.menu_rows("File > Import")
    report.row("row count", len(got), len(want))
    for i, (g, w) in enumerate(zip(got, want, strict=False), 1):
        if g != w:
            report.row(f"row {i}", g, w)
    if got == want:
        print(f"  ok    all {len(want)} vendored rows identical, in order")

    report.row("rows IJ_Props.txt names", len(ij1_rows), 12)
    report.row("rows only Fiji names", len(fiji_rows), 41)

    # How each of the twelve answers a click. `runs` is `is_built`, which asks the class
    # and then the module's `BUILT_LABELS`; everything else is the refusal's own class
    # name, so `NeedsMechanism` reads as itself instead of as built.
    answer = {}
    for row in ij1_rows:
        entry = executer.COMMANDS.get(row["label"])
        if entry is None:
            answer[row["label"]] = "unregistered"
        elif command_survey.is_built(entry[0], row["label"]):
            answer[row["label"]] = "runs"
        else:
            answer[row["label"]] = entry[0].__name__
    kinds = ("runs", *command_survey.REFUSALS)
    report.row("the twelve, every one answered",
               sorted(l for l, a in answer.items() if a not in kinds), [])
    for kind in kinds:
        labels = [l for l, a in answer.items() if a == kind]
        if labels:
            report.note(f"{kind:<15}{len(labels):>3}  "
                        + " ".join(repr(l) for l in labels))
    report.note("printed, not asserted: a build ticket moves these and breaks nothing")

    registered = [r["label"] for r in fiji_rows
                  if r["kind"] == "item" and r["label"] in executer.COMMANDS]
    report.row("Fiji rows registered", registered, [])


def pane_filter(report):
    from pyfiji.ij1 import folder_opener as fo

    print("\n== filter: getFilteredList's three arms ==")
    why = fixture.absent(FOLDER)
    if why:
        print(f"  skip  {why}")
        return
    names = fo.trim_file_list(fo._listing(FOLDER))
    for row in read_tsv("import-filter.tsv"):
        text = None if row["filter"] == "<null>" else \
            row["filter"][1:row["filter"].rindex("]")]
        title = None if row["title"] == "<null>" else row["title"]
        got = fo.get_filtered_list(list(names), text, title)
        if row["kept"] == "null":
            report.row(row["case"], None if got is None else len(got), None)
            continue
        report.row(row["case"], len(got) if got is not None else None,
                   int(row["kept"]))
        if got is not None and got != row["names"].split(","):
            report.row(row["case"] + " (names)", got[:3], row["names"].split(",")[:3])


def pane_labels(report):
    from pyfiji.ij1 import folder_opener as fo, opener

    print("\n== labels: the chain, link by link ==")
    why = fixture.absent(FOLDER)
    if why:
        print(f"  skip  {why}")
        return
    link = {r["link"]: r["value"] for r in read_tsv("import-labels.tsv")}
    imp = opener.open_temp_image(str(FOLDER), "z35000_green_cam0.pgm")
    report.row("openTempImage getTitle()", quoted(imp.title),
               link["openTempImage getTitle()"])
    report.row("getStackSize()", quoted(str(imp.stack_size())),
               link["getStackSize()"])
    report.row("getProperty(Info)",
               "<null>" if imp.info is None else quoted(imp.info),
               link["getProperty(Info)"])
    report.row("getProp(Slice_Label)",
               "<null>" if imp.slice_label_prop is None
               else quoted(imp.slice_label_prop),
               link["getProp(Slice_Label)"])
    label = fo._slice_label(imp, 1)
    report.row("getSliceLabel(1)",
               "<null>" if label is None else quoted(label),
               link["getStack().getSliceLabel(1)"],
               "the empty string PGM_Reader writes, not null")
    report.row("useInfo(getSliceLabel(1))", quoted(str(fo.use_info(label)).lower()),
               link["useInfo(getSliceLabel(1))"],
               "true, which is what discards the file name")
    report.row('useInfo("")', quoted(str(fo.use_info("")).lower()),
               link['useInfo("")'])
    report.row("useInfo(null)", quoted(str(fo.use_info(None)).lower()),
               link["useInfo(null)"])
    report.row('useInfo("Software x")',
               quoted(str(fo.use_info("Software x")).lower()),
               link['useInfo("Software x")'])


def pane_sequence(report, digests=False):
    from pyfiji.ij1 import folder_opener as fo, image_plus, macro
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.shortfall import NotTranscribed

    print("\n== sequence: ten imports, with the Log ==")
    why = fixture.absent(FOLDER)
    if why:
        print(f"  skip  {why}")
        return
    image_plus.show_listener = lambda imp: object()
    want_rows = {r["case"]: r for r in read_tsv("import-sequence.tsv")}
    for case, options in SWEEP.items():
        want = want_rows[case]
        IJ.logs.clear()
        if options is None:
            macro.set_options(
                f"dir=[{FOLDER.as_posix()}] filter=green_cam0 type=32-bit sort")
            try:
                fo.FolderOpener().run("")
            except NotTranscribed as e:
                print(f"  ok    {case:<24} REFUSED  ({str(e)[:60]}…)")
                report.note(f"Fiji gave {want['slices']} slices at "
                            f"{want['bitDepth']}-bit over unconverted 16-bit planes")
            else:
                report.row(case, "no refusal", "REFUSED")
            finally:
                macro.set_options(None)
            continue
        macro.set_options(f"dir=[{FOLDER.as_posix()}] {options}")
        try:
            imp = fo.FolderOpener().run("")
        finally:
            macro.set_options(None)
        lo, hi = imp.display_range()
        got = (imp.stack_size(), imp.width, imp.height, imp.bit_depth(), lo, hi,
               imp.title, quoted(imp.slice_labels[0]),
               quoted(imp.slice_labels[-1]))
        exp = (int(want["slices"]), int(want["w"]), int(want["h"]),
               int(want["bitDepth"]), float(want["dispMin"]), float(want["dispMax"]),
               want["title"], want["label1"], want["labelLast"])
        report.row(case, got, exp)
        want_log = [] if want["log"].strip() in ("", "(empty)") else [
            s.strip() for s in want["log"].split("|") if s.strip()]
        report.row(case + " (Log)", IJ.logs, want_log,
                   f"{len(want_log)} line(s) — the only column that separates "
                   "the two routes to 17" if case in ("filter only",
                                                      "regex .pgm suffix") else "")
        if digests and case == "filter only":
            want_md5 = [r["planeMd5"] for r in read_tsv("zproject-source.tsv")]
            got_md5 = [hashlib.md5(imp.planes.plane(0, z, 0).tobytes()).hexdigest()
                       for z in range(imp.n_slices)]
            report.row("17 source digests (#35)", got_md5 == want_md5, True,
                       "the only asset that can catch a wrong slice order")


PANES = {"menu": pane_menu, "filter": pane_filter, "labels": pane_labels,
         "sequence": pane_sequence}


def findings(report=None) -> list[str]:
    """One tagged complaint per pane with a failed row. `report` is injectable."""
    if report is None:
        report = Report()
        for name, pane in PANES.items():
            report.pane = name
            pane(report)
    got: dict[str, list[str]] = {}
    for pane, label in report.failed:
        got.setdefault(pane, []).append(label)
    bad: list[str] = []
    if got.get("menu"):
        bad.append(f"menu: {len(got['menu'])} menu row(s) disagree: {got['menu'][:3]}")
    if got.get("filter"):
        bad.append(f"filter: {len(got['filter'])} filter row(s) disagree: {got['filter'][:3]}")
    if got.get("labels"):
        bad.append(f"labels: {len(got['labels'])} label row(s) disagree: {got['labels'][:3]}")
    if got.get("sequence"):
        bad.append(f"sequence: {len(got['sequence'])} sequence row(s) disagree: "
                   f"{got['sequence'][:3]}")
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="compare PyFiji against the reference and set the exit status")
    ap.add_argument("--pane", choices=sorted(PANES), action="append",
                    help="run only these panes (repeatable)")
    ap.add_argument("--digests", action="store_true",
                    help="also digest the 17 source planes against #35's reference")
    args = ap.parse_args(argv)

    sys.path.insert(0, str(ROOT / "src"))
    report = Report()
    for name in (args.pane or list(PANES)):
        report.pane = name
        if name == "sequence":
            PANES[name](report, digests=args.digests)
        else:
            PANES[name](report)
    print()
    if findings(report):
        print(f"{report.failures} mismatch(es) against the reference")
        return 1
    print("every comparable row agrees with Fiji")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
