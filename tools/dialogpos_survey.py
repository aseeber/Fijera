"""Reads back where Fiji puts a `GenericDialog` (#42).

    .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/dialog_position_reference.js
    python tools/dialogpos_survey.py --check

`tools/dialog_position_reference.js` pushes 40 window sizes through `GUI.center`
itself, measures five real dialogs as shown, and records the two screens and the flag
`showDialog` tests. This parses the four TSVs it writes and, with `--check`, verifies
PyFiji against them.

Needs Fiji *once*. After that the TSVs are committed under `docs/wayfinder/` and
everything here runs anywhere — the `screens` and `residual` panes ask the local Qt for
its own numbers and say so when the machine is not the one measured.

WHAT `--check` ADDS OVER THE TEST SUITE
=====================================
`tests/test_dialog_position.py` asserts the same files, so this is not the gate — it is
what you run *while* changing the placement, because it prints the whole table instead
of stopping at the first mismatch. Four panes:

  screens   the work areas, Java's against Qt's. The seam's premise: if the two
            toolkits disagree about the taskbar, every position is wrong for a reason
            no arithmetic can show
  center    all 40 sweep rows, with the two clamps and the early return called out —
            the rows no ij1 command can produce and the reason the rule is settled
            rather than fitted
  shown     the five real dialogs, and the residual each would land at
  residual  Fiji's client against PyFiji's, for both title-bar heights Qt reports

`--pane` limits it. Exit status is 0 when every comparable row agrees.

THE ROW THAT IS A LIMIT RATHER THAN A RESULT
===========================================
`bounds.y +` has no specimen. Both monitors here sit at y=0 and the taskbar is at the
bottom, so nothing this script can do produces a work area whose origin is not zero —
the term is carried on the source read alone. It is printed as `NO SPECIMEN` rather
than omitted, because a term that vanishes from the table reads as a term that was
checked.
"""
from __future__ import annotations

import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"


def read_tsv(name):
    lines = (WAYFINDER / name).read_text(encoding="utf-8").splitlines()
    header = lines[0].split("\t")
    return [dict(zip(header, line.split("\t"), strict=False)) for line in lines[1:]]


def parse_rect(text):
    origin, size = text.split(" ")
    x, y = (int(v) for v in origin.split(","))
    w, h = (int(v) for v in size.split("x"))
    return x, y, w, h


def env(case, what):
    for row in read_tsv("dialogpos-env.tsv"):
        if row["case"] == case and row["what"] == what:
            return row["value"]
    raise KeyError((case, what))


class Report:
    def __init__(self, *, quiet: bool = False):
        self.failures = 0
        self.quiet = quiet
        self.mismatches: list[tuple[str, object, object]] = []

    def row(self, label, got, want, note=""):
        ok = got == want
        if not ok:
            self.failures += 1
            self.mismatches.append((label, got, want))
        if self.quiet:
            return
        mark = "  ok " if ok else "FAIL"
        print(f"  {mark}  {label:<40} {got!r}")
        if not ok:
            print(f"        {'':<40} want {want!r}")
        elif note:
            print(f"        {'':<40} {note}")

    def note(self, text):
        if self.quiet:
            return
        print(f"        {text}")


def pane_screens(report):
    print("\n== screens: getMaxWindowBounds against QScreen.availableGeometry ==")
    java = {}
    for i in (0, 1):
        java[env(f"screen{i}", "device")] = parse_rect(env(f"screen{i}", "maxWindowBounds"))
        report.note(f"{env(f'screen{i}', 'device')}: bounds "
                    f"{env(f'screen{i}', 'bounds')}  insets "
                    f"{env(f'screen{i}', 'insets (top,left,bottom,right)')}")
    report.row("default screen device", env("env", "default screen device"), "\\Display1",
               "the monitor at the desktop origin -- device 1, not device 0")
    report.row("bounds.y over every sweep row",
               sorted({parse_rect(r["bounds"])[1] for r in read_tsv("dialogpos-center.tsv")}),
               [0], "NO SPECIMEN for the `bounds.y +` term: see the module docstring")
    try:
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtWidgets import QApplication
    except ImportError:
        report.note("PySide6 absent: cannot compare Qt's work area")
        return
    QApplication.instance() or QApplication([])
    qt = set()
    for screen in QGuiApplication.screens():
        a = screen.availableGeometry()
        qt.add((a.x(), a.y(), a.width(), a.height()))
    if len(qt) != len(java):
        report.note(f"this machine has {len(qt)} screen(s), the reference has "
                    f"{len(java)}: not comparable")
        return
    report.row("Qt work areas == Java's", sorted(qt), sorted(java.values()),
               "the seam's premise holds on this machine")


def pane_center(report):
    from pyfiji.ij1 import gui

    print("\n== center: 40 sizes through GUI.center itself ==")
    unreachable = 0
    for row in read_tsv("dialogpos-center.tsv"):
        size = (int(row["got_w"]), int(row["got_h"]))
        got = gui.center(size, parse_rect(row["bounds"]))
        if row["pred_x"] == "<no move>":
            report.row(f"{row['case']} {size[0]}x{size[1]}", got, None,
                       "width==0: left where it was, not moved to the origin")
            unreachable += 1
            continue
        want = (int(row["x"]), int(row["y"]))
        if row["case"] in ("wider than screen", "taller than screen",
                           "bigger both ways"):
            report.row(f"{row['case']} {size[0]}x{size[1]}", got, want,
                       "Math.max(0, ...) -- no ij1 command opens a window this big")
            unreachable += 1
        elif got != want:
            report.row(f"{row['case']} {size[0]}x{size[1]}", got, want)
    print(f"  ok    {len(read_tsv('dialogpos-center.tsv'))} rows, "
          f"{unreachable} of them unreachable from any dialog")


def pane_shown(report):
    from pyfiji.ij1 import gui

    print("\n== shown: five real dialogs, as Fiji showed them ==")
    for row in read_tsv("dialogpos-shown.tsv"):
        frame = (int(row["frame_w"]), int(row["frame_h"]))
        got = gui.center(frame, parse_rect(row["bounds"]))
        report.row(f"{row['case']} {frame[0]}x{frame[1]}", got,
                   (int(row["x"]), int(row["y"])),
                   f"client {row['client_w']}x{row['client_h']}, insets {row['insets']}")


def pane_residual(report):
    from pyfiji.ij1 import gui

    print("\n== residual: Fiji's client against PyFiji's ==")
    geo = {(r["case"], r["what"]): r["value"] for r in read_tsv("stackwin-geometry.tsv")}
    fx, fy, fw, fh = parse_rect(geo[("zprojection", "dialog bounds")])
    top, left, bottom, right = (int(v) for v in
                                geo[("zprojection", "dialog insets")].split(","))
    cw, ch = (int(v) for v in geo[("zprojection", "client size")].split("x"))
    bounds = (0, 0, 2560, 1392)

    report.row("Fiji frame", (fx, fy), gui.center((fw, fh), bounds),
               "the rule reproduces #36's own measurement")
    fiji_client = (fx + left, fy + top)
    report.note(f"Fiji client at {fiji_client}, AWT decoration {top}/{left}/{bottom}/{right}")
    for margin in (31, 30):
        x, y = gui.center((cw, ch + margin), bounds)
        ours = (x, y + margin)
        report.row(f"PyFiji client, Qt title bar {margin}", ours,
                   (fiji_client[0], fiji_client[1] - (3 if margin == 31 else 4)),
                   f"x exact, y {fiji_client[1] - ours[1]} px high"
                   + ("  <- the parented dialog, which is the application's"
                      if margin == 31 else "  <- a parentless probe"))


PANES = {"screens": pane_screens, "center": pane_center, "shown": pane_shown,
         "residual": pane_residual}


def findings(panes: list[str] | None = None) -> list[str]:
    """Compare PyFiji against the committed dialog-position tables; empty means clean."""
    src = str(ROOT / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    bad: list[str] = []
    for name in (panes or list(PANES)):
        report = Report(quiet=True)
        PANES[name](report)
        for label, got, want in report.mismatches:
            if name == "screens":
                bad.append(f"screens: {label}: got {got!r}, want {want!r}")
            elif name == "center":
                bad.append(f"center: {label}: got {got!r}, want {want!r}")
            elif name == "shown":
                bad.append(f"shown: {label}: got {got!r}, want {want!r}")
            elif name == "residual":
                bad.append(f"residual: {label}: got {got!r}, want {want!r}")
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="compare PyFiji against the reference and set the exit status")
    ap.add_argument("--pane", choices=sorted(PANES), action="append",
                    help="run only these panes (repeatable)")
    args = ap.parse_args(argv)

    sys.path.insert(0, str(ROOT / "src"))
    report = Report()
    for name in (args.pane or list(PANES)):
        PANES[name](report)
    print()
    if report.failures:
        print(f"{report.failures} mismatch(es) against the reference")
        return 1
    print("every comparable row agrees with Fiji")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
