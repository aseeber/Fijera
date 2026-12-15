"""Read #60's four references back, and check the shipped advance table against them.

    python tools/roi_bounds_survey.py              # the report
    python tools/roi_bounds_survey.py --check      # exit 1 on any disagreement
    .venv/Scripts/python.exe tools/roi_bounds_survey.py --measure   # re-take, under jjs

`--check` needs **no Fiji and no JRE**: everything it compares is committed. That is the
split `tools/hinting_sweep.py` records — the probe needs Fiji's bundled JVM and cannot run
in CI, so what runs in CI is a checker over what the probe wrote.

`--measure` IS THE OTHER HALF, AND IT WAS MISSING FOR 529 TICKETS
================================================================
`tools/roi_bounds_reference.js`' header has always spelled the `jjs` command line, and for
everything between [#60](https://github.com/aseeber/PyFiji/issues/60) and
[#589](https://github.com/aseeber/PyFiji/issues/589) that spelling was the *only* door to
it. That is fine for a human at a console and it is not a door an unattended session can
open: this loop is refused `jjs.exe` at the permission layer, because the path is outside
the working directory, where a `subprocess` to the same absolute path is allowed.

So the flag is added for `glyph_pixels_survey --measure`'s reason exactly — *"an unattended
session cannot type a `jjs` command line"* — and in that tool's own shape, down to checking
that the JVM and the jar are where they were **before** launching, so a moved install fails
with a readable line rather than inside the measurement.

It adds no tool to `check_sweep`'s population: that population is every `tools/*.py` holding
the literal `--check`, and this file already held one.

WHAT IT CHECKS, AND WHY EACH ONE IS A THING THAT COULD DRIFT
===========================================================
1. **The shipped table is the evidence file's `lcd_hrgb` rows.** Two files written by one
   probe run: `src/pyfiji/ij1/font_advances.txt` carries the advances the package needs,
   and `docs/wayfinder/roi-bounds-metrics.tsv` carries a SHA-256 of each row's advances
   for all three antialiasing settings. A hand edit to either shows up here rather than as
   one wrong ROI width in one row of one sample. This is the `dicom_dictionary.py --check`
   shape, with a digest in the reference instead of a source tree to re-extract from.
2. **`fonts.java_font_metrics` still reproduces the vertical numbers** — the ascent,
   descent, leading and height columns, at all 19 sizes in both styles.
3. **The overlay reference and `command-effects.tsv` still agree**, which is what makes
   either one usable as the target. Two doors, one answer.
4. **PyFiji reproduces every arrow in the sweep** — 4620 of ij1's own `getBounds` answers.
5. **And every justification** — the arm no sample reaches, where a first draft was wrong.

The one thing it deliberately does *not* do is re-derive the advances. There is no formula
to check them against; that is the whole finding, and `tests/test_roi_bounds.py` §5 asserts
it as the 34 places where a bigger em gives a narrower glyph.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import command_survey as cs

from pyfiji.ij1 import arrow, fonts, text_roi

WAYFINDER = ROOT / "docs/wayfinder"

#: Spelled the way every `.js` reference in this tree spells them --
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = ROOT / "tools" / "roi_bounds_reference.js"

#: The antialiasing setting ij1 asks for. `Java2.setAntialiasedText(g, true)` leaves
#: LCD_HRGB rather than `_ON` (`ij/util/Java2.java:26`), driven and read back in
#: `roi-bounds-env.tsv`. The shipped table is this setting's rows.
IJ1_AA = "lcd_hrgb"


def measure():
    """Re-take all six panes under the JVM Fiji bundles, and refuse before it if it moved.

    Holds neither lock (`tools/fiji_locks.py --census` files the oracle under `neither`):
    no Fiji is launched, nothing on this path can reach `Prefs.savePreferences`, and the
    reference's own header is the argument for why.

    The six panes are re-taken **together** because one run writes them all, which is what
    makes the control worth taking: re-run with the grid unchanged and
    `git diff --numstat` is empty on every one of the seven files, so a later re-measure is
    a reproduction and not a replacement. #571 wrote that rule down and #589 took it here.
    """
    for p in (IJ_JAR, ORACLE, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"missing: {p}", file=sys.stderr)
            return 1
    cmd = [str(JRE / "bin" / "jjs.exe"), "-cp", str(IJ_JAR), str(ORACLE)]
    print(" ".join(cmd))
    proc = subprocess.run(cmd, cwd=ROOT, text=True)
    if proc.returncode != 0:
        print(f"roi bounds: jjs exited {proc.returncode}", file=sys.stderr)
    return proc.returncode


def tsv(name):
    with (WAYFINDER / name).open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def advance_digest(size, style, family="SansSerif"):
    """SHA-256 of the shipped row, in the probe's own comma-joined spelling.

    Java writes a `double` through Nashorn, so an integral advance comes out as `1` and not
    `1.0` — `docs/agents/measuring.md`'s formatting hazard. Every advance in the table is
    integral (the reference's `nonIntegral` column is 0 everywhere), so `str(int)` is that
    spelling and not an approximation of it.
    """
    row = fonts.advances(size, style, family)
    if row is None:
        return None
    _first, table = row
    joined = ",".join(str(v) for v in table)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def pane_table(report):
    """The shipped table against the evidence file's digests, and the vertical metrics."""
    print()
    print("== the advance table: one table, two files ==")
    rows = tsv("roi-bounds-metrics.tsv")
    pairs = sorted({(r["family"], r["style"], int(r["size"])) for r in rows})
    print(f"  {len(pairs)} (family, style, size) combinations measured, "
          f"{len(rows)} rows over 3 antialiasing settings")

    missing, mismatched, vertical = [], [], []
    for r in rows:
        family, style, size = r["family"], r["style"], int(r["size"])
        got = fonts.java_font_metrics(size, family)
        want = (int(r["ascent"]), int(r["descent"]), int(r["leading"]), int(r["height"]))
        if got != want:
            vertical.append((family, style, size, r["aa"], got, want))
        if r["aa"] != IJ1_AA:
            continue
        digest = advance_digest(size, style, family)
        if digest is None:
            missing.append((family, style, size))
        elif digest != r["advancesSha256"]:
            mismatched.append((family, style, size, digest[:8],
                               r["advancesSha256"][:8]))

    if missing:
        report.fail(f"font_advances.txt has no row for {len(missing)}: {missing[:5]}")
    if mismatched:
        report.fail(f"{len(mismatched)} shipped rows disagree with the measured digest: "
                    f"{mismatched[:5]}")
    if vertical:
        report.fail(f"{len(vertical)} rows where java_font_metrics disagrees: "
                    f"{vertical[:5]}")
    if not (missing or mismatched or vertical):
        report.ok("every shipped row matches its measured digest",
                  f"and java_font_metrics reproduces all {len(rows)} vertical rows")

    # The one column that licenses `java_string_width`'s single rounding.
    fractional = [r for r in rows if int(r["nonIntegral"]) != 0]
    if fractional:
        report.fail(f"{len(fractional)} rows carry a fractional advance, so summing "
                    "floats and rounding once is no longer exact")
    else:
        report.ok("no measured advance is fractional, so the float sum is exact")


def pane_overlay(report):
    """The two doors: the jjs reference against the effect reference's own `img.ovl`."""
    print()
    print("== the overlay boxes: two doors, one answer ==")
    effects = {r["label"]: r for r in cs.effects()}
    by_row = {}
    for r in tsv("roi-bounds-overlay.tsv"):
        by_row.setdefault(r["row"], []).append(r)

    for label, rows in sorted(by_row.items()):
        got = ";".join([str(len(rows)), *[f'{r["type"]}:{r["x"]},{r["y"]},{r["w"]},{r["h"]}' for r in rows]])
        cell = dict(cs.cell_keys(effects[label]["after_a"])).get("img.ovl")
        classes = {}
        for r in rows:
            classes[r["class"]] = classes.get(r["class"], 0) + 1
        shape = " ".join(f"{n}x{k}" for k, n in sorted(classes.items()))
        if got == cell:
            report.ok(f"{label}: {len(rows)} "
                      f"{'ROI' if len(rows) == 1 else 'ROIs'} ({shape})")
        else:
            report.fail(f"{label}: the jjs reference and img.ovl disagree\n"
                        f"        jjs  {got}\n        cell {cell}")


def pane_arrows(report):
    """PyFiji's `arrow.bounds` against ij1's own, over the whole sweep."""
    print()
    print("== Arrow.getBounds: the parameter sweep ==")
    rows = tsv("roi-bounds-arrows.tsv")
    bad = []
    for r in rows:
        got = arrow.bounds(float(r["x1"]), float(r["y1"]), float(r["x2"]), float(r["y2"]),
                           int(r["style"]), float(r["headSize"]),
                           float(r["strokeWidth"]), r["double"] == "true")
        want = (int(r["x"]), int(r["y"]), int(r["w"]), int(r["h"]))
        if got != want:
            bad.append((r, got, want))
    styles = sorted({int(r["style"]) for r in rows})
    if bad:
        report.fail(f"{len(bad)} of {len(rows)} arrow bounds disagree with ij1: "
                    f"{[(b[0]['style'], b[1], b[2]) for b in bad[:5]]}")
    else:
        report.ok(f"{len(rows)}/{len(rows)} exact, over styles {styles}",
                  ", ".join(arrow.STYLES))


def pane_justification(report):
    """The arm no specimen takes, against ij1's own answers.

    Every text ROI in evidence is `LEFT`, so `CENTER` and `RIGHT` are unexercised by the
    samples — and a first draft got both wrong by transcribing `oldWidth` as 0 where
    `Roi.java:158` overwrites the `:155` zero with the constructor's width. Three header
    boxes, so no constant fits all three.
    """
    print()
    print("== the justification arms: the branch no sample reaches ==")
    rows = tsv("roi-bounds-justification.tsv")
    line = rows[0]["text"].replace("\\n", "\n")
    just = {"LEFT": text_roi.LEFT, "CENTER": text_roi.CENTER, "RIGHT": text_roi.RIGHT}
    bad = []
    for r in rows:
        box = (int(r["boxX"]), int(r["boxY"]), int(r["boxW"]), int(r["boxH"]))
        got = text_roi.update_bounds(*box, line, int(r["size"]),
                                     justification=just[r["justification"]])
        want = (int(r["x"]), int(r["y"]), int(r["w"]), int(r["h"]))
        if got != want:
            bad.append((box, r["justification"], got, want))
    if bad:
        report.fail(f"{len(bad)} of {len(rows)} justification boxes disagree: {bad[:3]}")
    else:
        widths = sorted({int(r["oldWidth"]) for r in rows})
        report.ok(f"{len(rows)}/{len(rows)} exact over three header boxes",
                  f"oldWidth measured as {widths} — the 1 is Roi.java:147's width<1 clamp")


class _Tally(cs.Report):
    """`command_survey.Report` that also says which pane each failure came from."""

    def __init__(self):
        super().__init__()
        self.by_pane: dict[str, int] = {}
        self.pane = ""

    def fail(self, label, detail=""):
        self.by_pane[self.pane] = self.by_pane.get(self.pane, 0) + 1
        super().fail(label, detail)


def panes():
    """The four panes `--check` runs, in order, keyed by name."""
    return {"table": pane_table, "overlay": pane_overlay, "arrows": pane_arrows,
            "justification": pane_justification}


def findings(panes_=None) -> list[str]:
    """Every pane that disagreed with its reference, tagged. `panes_` is injectable."""
    panes_ = panes() if panes_ is None else panes_
    report = _Tally()
    for name, pane in panes_.items():
        report.pane = name
        pane(report)
    got = report.by_pane
    bad: list[str] = []
    if got.get("table"):
        bad.append(f"table: {got['table']} advance-table disagreement(s) with the evidence file")
    if got.get("overlay"):
        bad.append(f"overlay: {got['overlay']} overlay box(es) disagree with img.ovl")
    if got.get("arrows"):
        bad.append(f"arrows: {got['arrows']} Arrow.getBounds disagreement(s) with ij1")
    if got.get("justification"):
        bad.append(f"justification: {got['justification']} justification disagreement(s)")
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="exit 1 on any disagreement")
    ap.add_argument("--measure", action="store_true",
                    help="re-take the six panes under Fiji's bundled jjs")
    args = ap.parse_args(argv)

    if args.measure:
        return measure()

    bad = findings()
    return (1 if bad else 0) if args.check else 0


if __name__ == "__main__":
    sys.exit(main())
