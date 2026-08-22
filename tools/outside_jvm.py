"""Which menu rows hand their work to the machine, derived rather than listed (#156).

`tools/command_effects.js` publishes a fifth outcome, `NO INSTRUMENT`, for a row whose effect
the reference cannot see, and it decides membership with a hand-written predicate over two
class names (`noInstrument`, command_effects.js:319-324). ADR 0014:117-123 called that *"the one
place a tier is still assigned by reading"*; ADR 0014:675 then found it **short by two** and drew
the general lesson:

    a flag assigned by reading is short by however many rows the reader did not think of --
    so the flag needs a query beside it, not a re-read.

This is the query. It does not re-read the rows; it reads **ij1**, for the calls through which a
JVM can reach the machine at all, and asks which rows' classes contain one.

WHAT THE QUERY ANSWERS, AND WHAT IT CANNOT
------------------------------------------
Four doors are greppable, because each is one named API:

    process   Runtime.getRuntime().exec / new ProcessBuilder
    desktop   java.awt.Desktop.getDesktop().open / browse / edit / print / mail
    clipboard Toolkit.getSystemClipboard / getSystemSelection
    printer   PrinterJob / Toolkit.getPrintJob
    network   URL.openStream / openConnection / new Socket / HttpURLConnection

A **fifth door is not greppable and is declared out of reach here rather than left implied**: a
write to a file *outside* the harness's working directory. Every writer in ij1 looks like every
other writer; what differs is the destination, which is a runtime value. The standing instance is
`File > Open Samples > Cache Sample Images `, which downloads every sample into
`IJ.getDirectory("imagej")+"samples"` (URLOpener.java:156,169-175) and recorded `OK` with an empty
observable. `empty_cells.py` has it and this file cannot, and `check()` pins that disagreement by
name so it is a measured limit and not a silent cap.

**THAT PARAGRAPH IS WRONG AND [#176](https://github.com/aseeber/PyFiji/issues/176) MEASURED IT,
TWICE. It is kept rather than corrected in place, because a refusal that closed a question for four
months is worth reading beside what re-opened it.** Both of its sentences are true and neither
conclusion follows.

  * A destination is a runtime value; **the expression that produces it is not**. `IJ.getDirectory`
    has fourteen literal keys, and a class holding a writer AND one of them is a greppable
    conjunction -- 14 classes over the same 352 files, 6 of which back a row, 45 candidate rows
    narrowing to `Cache Sample Images ` and nothing else. `tools/write_census.py --scan`.
  * `SecurityManager.checkWrite(String)` **is handed the path**. The refusal above generalised from
    `checkExec`, which gets a command line because that is all a command line is; ADR 0014's #156
    addendum states it as *"the JVM's only hook names the door and never the destination"* and
    the counter-example was one method along in the same class. `CONTEXT.md`'s
    hundred-and-twenty-second caution is that shape.

`docs/wayfinder/write-census.tsv` is the measured population and it disagrees with the conjunction
in both directions, exactly as this file's two queries do: `AVI... ` writes 51 times into
`java.io.tmpdir` through `javax.imageio`, which no scan over `ij/` can see, and
`Process > Batch > Measure...` reaches `java.io.File.canWrite` outside `W` through the
`DirectoryChooser` its first line opens **without writing a byte**, which is why a `checkWrite`
count is a count of gates. `READING_ONLY` below is unchanged: this file's own doors still cannot
see either row, and that is now a measured statement rather than an assumed one.

THE TWO PASSES, AND WHY BOTH ARE KEPT
-------------------------------------
The scan is an **upper bound**: a class containing an exit is not a row reaching it. #150 measured
three ways a per-class name scan miscounts and they do not cancel, so the scan is narrowed by a
recorded per-arm ruling -- one per candidate class, keyed on the `arg` column, with the line that
decides. Measured: **93 candidate rows over 9 classes narrow to 16, of which 2 are `excluded()`,
leaving 14.**

**The query and the reading disagree in both directions, and each caught what the other missed.**

    `File > New > System Clipboard`   the query has it, no reader ever flagged it
    `Cache Sample Images `           the reading has it, the query's doors cannot see it

That is the whole argument for keeping both, and it is the reason ADR 0014:675's demand is
satisfied by a query *beside* the authored ruling rather than in place of it.

THE ROW THE QUERY FOUND, AND WHY BOTH EXISTING AUDITS WERE BLIND
----------------------------------------------------------------
`File > New > System Clipboard` (`Clipboard` at `arg=showsys`) **reads the operating system's
clipboard** (Clipboard.java:99,112-133). `reset()` calls `ImagePlus.resetClipboard()`
(command_effects.js:1288) -- ij1's *internal* clipboard -- and cannot clear Windows'. So the row's
input is set by no specimen, and `Edit > Copy to System` (`arg=scopy`, Clipboard.java:102-110)
*writes* that same clipboard: one row of the run feeds another through a channel outside the JVM
that the harness neither watches nor resets.

Both cells record `img.px=...>ef51ed10`, a digest that appears **nowhere else in the 424 rows**.
Reproducing `Clipboard.getTransferData` (:157-173) through `showSystemClipboard`'s
`TYPE_INT_RGB` path (:126-133) and the harness's own `stackDigest`, with the system clipboard
neither read nor written:

    target (both showsys cells)         ef51ed10
    A crop 16x16 -> RGB                 3cbc0a77
    B (range 60000..65535) -> RGB       ef51ed10   <-- exact match

**Specimen A's cell holds specimen B's pixels.** The model reproduces B's committed reading bit
for bit, which is the control that makes A's predicted `3cbc0a77` a reading rather than a guess.
The row is tiered `invariant` *because of* the contamination -- and `invariant` means, in ADR
0014's own words, that no new measurement is needed and the evidence is already committed. So a
correct PyFiji would fail this assertion. Corrected, the row is **specimen-dependent**.

Neither existing audit could see it. `empty_cells.py`'s population is rows with an *empty* cell
and this cell is **full**; `noInstrument` names two classes by hand and `Clipboard` is not one of
them. A populated cell is what an audit trusts, which is what makes this the sharpest instance of
`CONTEXT.md`'s fifteenth caution the reference has produced.

`check()` therefore carries a **ratchet that is expected to go red**: it asserts the reference
still records `showsys` as `invariant` with `ef51ed10` on both arms, so the correction stays live
while the wrong cell is committed and fails the moment the re-drive lands and retires it.

RE-DERIVING `EXIT_SITES`
------------------------
The sites are committed rather than scanned at check time, because ij1's tree is not in this repo
(`docs/agents/measuring.md` technique 2). To re-derive, fetch the tree at the pinned tag and grep
it for the five patterns above:

    curl -sL -o ij.tar.gz https://codeload.github.com/imagej/ImageJ/tar.gz/refs/tags/v1.54p
    tar xzf ij.tar.gz && python tools/outside_jvm.py --scan ImageJ-1.54p

`--scan` prints an `EXIT_SITES` literal to diff against the one below. 352 java files under `ij/`
carry 22 classes with a door; 9 of those back rows.

WHAT THIS DOES NOT DECIDE
-------------------------
- **Whether a `reaches` ruling is right.** It is a reading of one `else if` chain, exactly as
  `empty_cells.py`'s `kind` is, and `--check` prints so on every run. The narrowing is 93 -> 16
  and the whole of it is authored.
- **The argument the row hands over.** Measured and refused: see ADR 0014's #156 addendum. A
  `SecurityManager` sees `checkExec(cmd=rundll32)` and `AWTPermission showWindowWithoutWarning`
  `Banner` -- the door, never the destination.
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import os
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
EFFECTS = ROOT / "docs" / "wayfinder" / "command-effects.tsv"
EMPTY = ROOT / "docs" / "wayfinder" / "empty-cells.tsv"
ASSET = ROOT / "docs" / "wayfinder" / "outside-the-jvm.tsv"

#: Pins the asset, so an edit by hand to either the table or a ruling goes red.
DIGEST = "ae9b92c566d584c709fa34e5adde8d8c6fc3732d7dc0ba0857312dd2c5f093d6"

#: The four device doors plus the network, as the regexes `--scan` uses. The fifth door -- a
#: write outside the harness's working directory -- has no pattern and is declared in the
#: docstring instead; `FIFTH_DOOR` below is its standing instance.
DOORS: dict[str, str] = {
    "process": r"Runtime\s*\.\s*getRuntime\s*\(\s*\)\s*\.\s*exec|new\s+ProcessBuilder",
    "desktop": r"\bDesktop\s*\.\s*(getDesktop|isDesktopSupported)"
               r"|desktop\s*\.\s*(open|browse|edit|print|mail)\s*\(",
    "clipboard": r"getSystemClipboard|getSystemSelection",
    "printer": r"PrinterJob|getPrintJob\s*\(",
    "network": r"openConnection\s*\(|openStream\s*\(|new\s+Socket\s*\(|HttpURLConnection",
}

#: The row `empty_cells.py` has and this query cannot see, because its door is a filesystem
#: destination rather than an API: `cacheSampleImages` writes under
#: `IJ.getDirectory("imagej")+"samples"` (`URLOpener.java:169-175`) and no regex separates that
#: writer from any other. Named so the disagreement is measured, not silent.
#:
#: **AND `tools/write_census.py` IS THE QUERY THIS COMMENT SAYS CANNOT EXIST (#176).** No regex
#: separates that writer from any other and one does separate the *destination*: the conjunction of
#: a writer with a literal `IJ.getDirectory` key finds this row and 44 others, and narrows to this
#: one. The row is still `READING_ONLY` for this file, because none of the five doors here is a
#: filesystem one -- which is now the reason rather than the excuse.
#:
#: **THE WITNESS IS FRAGILE, AND #185 SHOWED IT BY LOSING IT.** The authored side of this comparison
#: is `empty-cells.tsv`, whose population is *cells that are empty on both specimens*. On the first
#: of #185's two re-take runs `imagej.net` was unreachable, this row's cell filled with a connect
#: failure, the row left that table, and this pin had nothing to sit on -- while the door itself was
#: exactly as ungreppable as before. The second run got the cell back and the pin with it. So the
#: fact does not depend on the row, and the *record* of it does: keep that in mind before treating a
#: green check here as evidence the fifth door is covered.
FIFTH_DOOR = "Cache Sample Images "

#: A SIXTH DOOR, and #172 measured it rather than reading it. `Window > Main Window [enter]`'s whole
#: effect is `ij.toFront()` (`WindowOrganizer.java:165-169`), and every in-JVM reading of the result
#: is blind: `KeyboardFocusManager.getActiveWindow()`, `getFocusedWindow()`, per-window
#: `isActive`/`isFocused`, and the `getWindows()` array's length *and order* all read identically
#: before and after the call, in both arms of `docs/wayfinder/window-census.order.tsv`
#: and `.reset.tsv`. The array is creation order, not z-order -- over 22 windows no index permuted.
#: So a `Window.toFront()` is a request to the **native window manager** whose answer the JVM has no
#: accessor for, and `empty_cells.py` moved the row from `unwatched channel` to `outside the JVM`.
#:
#: It is not a door here, and that is a scope decision rather than an oversight. `toFront` IS a
#: greppable named API, so a sixth `DOORS` entry is buildable -- but it would admit every ij1 class
#: that raises a window, and most of those rows have a cell already (`Cascade` and `Tile` move
#: `img.win`). The population that would gain something is the handful of `Window` rows whose whole
#: effect is a raise. That is [#204](https://github.com/aseeber/PyFiji/issues/204).
MAIN_WINDOW = "Main Window [enter]"

#: The rows the authored ruling has and this query's doors cannot reach, each with its own reason
#: above: the fifth door (a write whose destination is a runtime value) and the sixth (a native
#: window-manager request). Pinned as a tuple rather than widened into a count, because a count
#: would let a third one arrive unnoticed -- which is the whole difference between a measured limit
#: and a cap.
READING_ONLY = (FIFTH_DOOR, MAIN_WINDOW)

#: The rows this query has and the authored ruling does not, and #185 grew the list from one to
#: three. All three reach the OS clipboard, and each is here because its cell stopped being empty:
#: `Copy to System` because the re-take gave it a clipboard it had not already written (its old cell
#: was empty *because* the clipboard already held what it was about to write); `System Clipboard`
#: because it reads whatever the previous launch left; and `Home` because `sysclip` came back
#: `ERR:IllegalStateException` on one run, reading the Windows clipboard having lost a race.
#:
#: The entries say the same thing about the comparison itself: one side is a **source scan** over
#: every candidate row and the other is a table of *empty cells*, so the two populations are not the
#: same kind of thing and a row crosses between them whenever its cell fills or empties. Pinned by
#: name in both directions so that movement is a finding.
QUERY_FOUND = ("Copy to System", "Home", "System Clipboard")

#: Every class under `ij/` in v1.54p that contains one of `DOORS`, with the door and the lines.
#: Committed rather than scanned; `--scan` re-derives it. A class entering the row set that is
#: absent here is invisible to the narrowing, so `check()` holds the row set to this table.
EXIT_SITES: dict[str, dict[str, tuple[int, ...]]] = {
    "ij.IJ": {"network": (2018, 2022)},
    "ij.OtherInstance": {"process": (115,)},
    "ij.gui.HistogramWindow": {"clipboard": (533,)},
    "ij.gui.PlotWindow": {"clipboard": (719,)},
    "ij.io.FileOpener": {"network": (523,)},
    "ij.io.ImageReader": {"network": (940,)},
    "ij.io.Opener": {"network": (457, 468, 601, 684, 1018, 1443)},
    "ij.macro.Functions": {"clipboard": (5062, 5069), "process": (5210,)},
    "ij.plugin.BrowserLauncher": {"process": (95, 114, 120)},
    "ij.plugin.Clipboard": {"clipboard": (99,)},
    "ij.plugin.DICOM": {"network": (530,)},
    "ij.plugin.GIF_Reader": {"network": (221,)},
    "ij.plugin.ImageJ_Updater": {"network": (106, 123, 163)},
    "ij.plugin.LutLoader": {"network": (366,)},
    "ij.plugin.PluginInstaller": {"network": (163,)},
    "ij.plugin.SimpleCommands": {"process": (249,), "desktop": (256, 257)},
    "ij.plugin.URLOpener": {"network": (128,)},
    "ij.plugin.filter.Printer": {"printer": (70,)},
    "ij.plugin.frame.Editor": {"printer": (655,), "clipboard": (760, 798)},
    "ij.plugin.frame.Fitter": {"clipboard": (291, 312)},
    "ij.plugin.tool.PixelInspectionTool": {"clipboard": (503,)},
    "ij.text.TextPanel": {"clipboard": (802,)},
}

#: 352 `.java` files under `ij/` were scanned to produce `EXIT_SITES`. Pinned so a partial
#: re-scan -- one directory, a shallow copy -- cannot quietly agree.
SCANNED_FILES = 352

REACHES = ("yes", "no")


class Arm:
    """One class's narrowing: which of its rows reach the door, and the line that decides."""

    def __init__(self, door: str, reaches, citation: str, why: str) -> None:
        self.door = door
        self._reaches = reaches
        self.citation = citation
        self.why = why

    def reaches(self, arg: str) -> str:
        return "yes" if self._reaches(arg) else "no"


#: One entry per class that backs a row and contains a door. **Authored from ij1's source**, keyed
#: on the `arg` column because that is what `Executer` hands the class. Every entry names the line
#: that decides, so the narrowing is auditable at the point a reader disagrees with it.
ARMS: dict[str, Arm] = {
    "ij.plugin.SimpleCommands": Arm(
        "desktop",
        lambda arg: arg.startswith("showdir"),
        "SimpleCommands.java:55-56 (the arm), :220-264 (showDirectory), Desktop.open at :257; "
        "IJ.java:1865-1913 (getDirectory, which resolves the argument)",
        "Seven of the class's 24 rows take the `showdir` arm at :55-56. The other door in this "
        "class is dead on the fidelity target: the Runtime.exec at :249 sits inside "
        "`if (IJ.isLinux())` at :247, so on Windows every one of the seven leaves through "
        "Desktop.open at :257 instead. Desktop.open returns void, so nothing in the JVM holds "
        "the child.",
    ),
    "ij.plugin.BrowserLauncher": Arm(
        "process",
        lambda arg: True,
        "BrowserLauncher.java:60-66 (run), :87-104 (openURL), Runtime.exec at :95, "
        "process.waitFor at :99",
        "All five rows are one method. :91-95 builds "
        '`\"rundll32 url.dll,FileProtocolHandler \" + url` and hands it to Runtime.exec as a '
        "single String, so the JVM tokenises it and the Process is discarded after :99-100. "
        "The :114 and :120 exec calls are the Linux branch at :104-124 and are dead here.",
    ),
    "ij.plugin.Clipboard": Arm(
        "clipboard",
        lambda arg: arg in ("scopy", "showsys"),
        "Clipboard.java:33-36 (the arms), :97-100 (setup, getSystemClipboard at :99), "
        ":102-110 (copyToSystem, setContents at :106), :112-133 (showSystemClipboard, "
        "getContents at :116), :157-173 (getTransferData)",
        "Two of the class's six rows cross, in opposite directions, and they are the pair that "
        "contaminated the reference. `scopy` writes the OS clipboard at :106 with every Throwable "
        "swallowed at :107; `showsys` reads it back at :116 and shows the result as a new image "
        "at :133. `copy`, `cut`, `paste` and `show` use ij1's internal clipboard only, which is "
        "the watched `clip` key and is reset per row at command_effects.js:1288.",
    ),
    "ij.plugin.URLOpener": Arm(
        "network",
        lambda arg: False,
        "URLOpener.java:124-140 (openTextFile, openStream at :128), :100-122 (isText, which "
        "decides), :28-29 and :152-183 (cacheSampleImages)",
        "None of the 38 rows reach :128. The 37 sample rows open an *image* -- through "
        "ij.io.Opener, a door this scan sees only at depth one -- and their effect is a new "
        "window, which the harness watches. :128 needs a URL with no image extension (:100-122). "
        "`cache` does leave, by writing files under IJ.getDirectory(\"imagej\")+\"samples\" at "
        ":169-175, and that is the fifth door this query cannot grep for.",
    ),
    "ij.plugin.LutLoader": Arm(
        "network",
        lambda arg: False,
        "LutLoader.java:363-372 (openBinaryLut, openStream at :366 guarded by isURL at :365)",
        "None of the 14 rows reach it. Each names a built-in generator, and even the file arm "
        "takes the FileInputStream at :367; :366 needs isURL, which only a URL-sourced LUT sets.",
    ),
    "ij.plugin.ImageJ_Updater": Arm(
        "network",
        lambda arg: arg == "",
        "ImageJ_Updater.java:106,123,163 (the downloads); command_effects.js:352-354 (excluded)",
        "One of the two rows reaches it -- `Update ImageJ...` at the empty argument -- and that "
        "row is already `excluded()` for overwriting the running jar. `Refresh Menus` at "
        "arg=menus takes the updateMenus() early return and never downloads.",
    ),
    "ij.plugin.filter.Printer": Arm(
        "printer",
        lambda arg: arg == "print",
        "Printer.java:63-66 (the guard), :70 (PrinterJob.getPrinterJob), :73 "
        "(IJ.macroRunning() bypasses the dialog); command_effects.js:363-366 (excluded)",
        "One of the two rows reaches it, and it is `excluded()`. `Page Setup...` at arg=setup "
        "reaches print(imp) only when `!gd.wasOKed()` at :63, and the macro door OKs the dialog, "
        "so the printer is never touched on the measured arm.",
    ),
    "ij.plugin.PluginInstaller": Arm(
        "network",
        lambda arg: False,
        "PluginInstaller.java:155-172 (download, openConnection at :163)",
        "The one row does not reach it: it THREW first, on the filename check that produced the "
        'recorded log line `File name must end in \".txt\", \".ijm\", ...`, which is before any '
        "URL is opened.",
    ),
    "ij.plugin.frame.Fitter": Arm(
        "clipboard",
        lambda arg: False,
        "Fitter.java:289-297 (copy, getSystemClipboard at :291)",
        "The one row does not reach it. :291 is behind the Curve Fitter window's own Copy "
        "action, not the click arm that opens the window -- the row's recorded cell is "
        "`wins=Results>Results|Curve Fitter` and stops there.",
    ),
}

#: `check()` pins these so a re-scan, a new row or a re-drive cannot move them quietly.
CANDIDATES = 93
CROSSES = 16
CROSSES_LIVE = 14

#: **THE CORRECTION LANDED, AND BOTH DIGESTS #156 DERIVED BY READING SOURCE ARE NOW MEASURED.**
#: This used to be `CONTAMINATED`, a live claim that the reference carried the wrong tier and a
#: cell holding the other specimen's pixels, with a ratchet written to go red the moment a re-drive
#: proved it. [#185](https://github.com/aseeber/PyFiji/issues/185)'s re-take is that re-drive, the
#: ratchet fired exactly as designed, and the correction is retired into a record of what it
#: predicted -- kept rather than deleted, because a prediction that came true is the strongest
#: evidence this module has and deleting it would leave the derivation unwitnessed.
#:
#: What #156 got right: the corrected tier is `specimen-dependent`, specimen a's 16x16 crop is
#: `3cbc0a77`, and specimen b's is `ef51ed10`. All three now measured.
#:
#: What it did not predict, and could not have: **which row would carry them.** The digests belong
#: to `Edit > Copy to System`, whose old cell was empty *because the clipboard already held what it
#: was about to write*. `File > New > System Clipboard` never had a cell of its own to correct --
#: it reads whatever is there.
#:
#: And the contamination itself is **not** fixed, only moved one launch closer. The old reference
#: showed `ef51ed10` on both of `System Clipboard`'s arms, left by an earlier run; the re-take shows
#: `3cbc0a77` on its b arm, left by launch **a** of the same re-take, because the two launches run
#: in sequence and nothing re-establishes the precondition between them. `run_order_tiers.KNOWN`
#: owns that row now, under the cause `a channel outside the JVM`.
LANDED = {
    "label": "System Clipboard",
    "writer": "Copy to System",
    "predicted_tier": "specimen-dependent",
    "px_a": "3cbc0a77",
    "px_b": "ef51ed10",
}

COLUMNS = ("label", "paths", "klass", "arg", "outcome", "tier",
           "door", "reaches", "excluded", "citation", "why")


# ---------------------------------------------------------------- reading the references
def _read_tsv(path: pathlib.Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def effects(path: pathlib.Path = EFFECTS) -> list[dict[str, str]]:
    return _read_tsv(path)


def excluded(row: dict[str, str]) -> bool:
    """`command_effects.js`'s four irreducible rows read back as an empty tier and `NOT RUN`."""
    return row["outcome"] == "NOT RUN" and row["tier"] == ""


def candidates(rows: list[dict[str, str]] | None = None) -> list[dict[str, str]]:
    """Every reference row whose class contains a door. The derived upper bound."""
    rows = effects() if rows is None else rows
    return [r for r in rows if r["klass"] in EXIT_SITES]


#: A class that backs a row, has a door and has no ruling. `build()` must **not** raise on it:
#: a traceback is a worse answer than a finding, because a finding says which class and a
#: traceback says only that something is wrong. Its `reaches` is outside `REACHES` on purpose,
#: so the vocabulary clause names it too.
UNRULED = None


def arm_for(klass: str) -> "Arm":
    """The ruling for a class, or a placeholder that `check()` reports rather than crashes on."""
    global UNRULED
    if klass in ARMS:
        return ARMS[klass]
    if UNRULED is None:
        UNRULED = Arm("?", lambda arg: False, "", "")
        UNRULED.reaches = lambda arg: "?"                      # type: ignore[method-assign]
    return UNRULED


def crosses(rows: list[dict[str, str]] | None = None) -> list[dict[str, str]]:
    """The narrowing: candidates whose `arg` reaches the door on the click arm."""
    return [r for r in candidates(rows) if arm_for(r["klass"]).reaches(r["arg"]) == "yes"]


def authored(path: pathlib.Path = EMPTY) -> list[str]:
    """`empty-cells.tsv`'s own `outside the JVM` rulings, by label."""
    return [r["label"] for r in _read_tsv(path) if r["sub"] == "outside the JVM"]


# ---------------------------------------------------------------- the asset
def build(rows: list[dict[str, str]] | None = None) -> list[dict[str, str]]:
    out = []
    for r in candidates(rows):
        arm = arm_for(r["klass"])
        out.append({
            "label": r["label"], "paths": r["paths"], "klass": r["klass"], "arg": r["arg"],
            "outcome": r["outcome"], "tier": r["tier"],
            "door": arm.door, "reaches": arm.reaches(r["arg"]),
            "excluded": "yes" if excluded(r) else "no",
            "citation": arm.citation, "why": arm.why,
        })
    return out


def render(rows: list[dict[str, str]]) -> str:
    lines = ["\t".join(COLUMNS)]
    for r in rows:
        lines.append("\t".join(str(r[c]).replace("\t", " ") for c in COLUMNS))
    return "\n".join(lines) + "\n"


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- --scan
def scan(tree: str) -> dict[str, dict[str, tuple[int, ...]]]:
    """Re-derive `EXIT_SITES` from a v1.54p tree. Prints a literal to diff, never writes."""
    compiled = {name: re.compile(rx) for name, rx in DOORS.items()}
    hits: dict[str, dict[str, list[int]]] = collections.defaultdict(
        lambda: collections.defaultdict(list))
    files = 0
    for root, _dirs, names in os.walk(os.path.join(tree, "ij")):
        for name in names:
            if not name.endswith(".java"):
                continue
            files += 1
            path = os.path.join(root, name)
            fq = os.path.relpath(path, tree).replace("\\", "/")[:-5].replace("/", ".")
            with open(path, encoding="utf-8", errors="replace") as fh:
                for i, line in enumerate(fh, 1):
                    stripped = line.lstrip()
                    if stripped.startswith("//") or stripped.startswith("*"):
                        continue
                    for door, rx in compiled.items():
                        if rx.search(line):
                            hits[fq][door].append(i)
    print(f"# scanned {files} .java files under {tree}/ij (committed: {SCANNED_FILES})")
    if files != SCANNED_FILES:
        print(f"# WARNING: file count differs from the committed {SCANNED_FILES} -- "
              "a partial tree cannot agree with EXIT_SITES for the right reason")
    return {k: {d: tuple(v) for d, v in sorted(hits[k].items())} for k in sorted(hits)}


# ---------------------------------------------------------------- report
def report(rows: list[dict[str, str]]) -> str:
    live = [r for r in rows if r["reaches"] == "yes" and r["excluded"] == "no"]
    by_class = collections.Counter(r["klass"] for r in rows)
    reach_by_class = collections.Counter(r["klass"] for r in rows if r["reaches"] == "yes")
    out = ["== outside the JVM: the population, derived (#156) ==",
           f"  {len(rows)} candidate rows over {len(by_class)} classes narrow to "
           f"{sum(reach_by_class.values())}, of which "
           f"{sum(1 for r in rows if r['reaches'] == 'yes' and r['excluded'] == 'yes')} "
           f"are excluded(), leaving {len(live)}",
           ""]
    out.append(f"        {'rows':>5} {'cross':>5}  door       class")
    for klass, n in by_class.most_common():
        out.append(f"        {n:>5} {reach_by_class[klass]:>5}  "
                   f"{arm_for(klass).door:<10} {klass}")
    out.append("")
    out.append("  the rows that cross, and how each is evidenced:")
    for r in rows:
        if r["reaches"] != "yes":
            continue
        tail = "  (excluded)" if r["excluded"] == "yes" else ""
        out.append(f"        {r['door']:<10} {r['outcome']:<14} {r['paths']}{tail}")
    return "\n".join(out)


def findings() -> list[str]:
    """Every clause's complaint, tagged, so a test can assert *which* one fired.

    Split out of `check()` because #156's mutation pass killed only 13 of 28: a test that
    asserts a non-zero exit cannot tell one clause from another, so eleven clauses could be
    deleted with the suite still green. Each string starts with its tag.
    """
    bad: list[str] = []
    rows = build()
    live = [r for r in rows if r["reaches"] == "yes" and r["excluded"] == "no"]

    # 1. the population is derived from the reference and this table, not typed
    if len(rows) != CANDIDATES:
        bad.append(f"population: {len(rows)} candidate rows, pinned at {CANDIDATES}")
    if sum(1 for r in rows if r["reaches"] == "yes") != CROSSES:
        bad.append(f"crosses: {sum(1 for r in rows if r['reaches'] == 'yes')} cross, "
                   f"pinned at {CROSSES}")
    if len(live) != CROSSES_LIVE:
        bad.append(f"live: {len(live)} cross and are not excluded, pinned at {CROSSES_LIVE}")

    # 2. every class backing a candidate has an arm ruling, so a new class goes red
    missing = sorted({r["klass"] for r in rows} - set(ARMS))
    if missing:
        bad.append(f"unruled: candidate classes with no arm ruling: {missing}")
    spare = sorted(set(ARMS) - {r["klass"] for r in rows})
    if spare:
        bad.append(f"spare: arm rulings for classes that back no row: {spare}")

    # 3. the vocabulary is closed
    for r in rows:
        if r["reaches"] not in REACHES:
            bad.append(f"reaches: {r['label']!r} has reaches={r['reaches']!r}, outside {REACHES}")
        if r["door"] not in DOORS:
            bad.append(f"door: {r['label']!r} has door={r['door']!r}, outside the vocabulary")
        if r["door"] not in EXIT_SITES.get(r["klass"], {}):
            bad.append(f"site: {r['label']!r} -- {r['klass']} has no {r['door']} site "
                       f"in EXIT_SITES")

    # 4. the two disagreements with the authored ruling, pinned by name in both directions
    mine = {r["label"] for r in live}
    theirs = set(authored())
    only_query = mine - theirs
    only_reading = theirs - mine
    if only_query != set(QUERY_FOUND):
        bad.append(f"query-only: the query alone has {sorted(only_query)}, "
                   f"pinned at {sorted(QUERY_FOUND)}")
    if only_reading != set(READING_ONLY):
        bad.append(f"reading-only: the reading alone has {sorted(only_reading)}, "
                   f"pinned at {sorted(READING_ONLY)}")

    # 5. the ratchet, now asserting the LANDED state rather than the correction it replaced.
    #    Four clauses, each a measurement: the tier #156 predicted, both digests it derived, and
    #    the fact that the contamination persists in a new form. A retired correction that left
    #    nothing behind would be a check deleted rather than a check earned.
    by_label = {r["label"]: r for r in effects()}
    row = by_label.get(LANDED["label"])
    writer = by_label.get(LANDED["writer"])
    if row is None or writer is None:
        bad.append(f"ratchet: the reference is missing {LANDED['label']!r} or "
                   f"{LANDED['writer']!r}")
    else:
        if row["tier"] != LANDED["predicted_tier"]:
            bad.append(f"ratchet-tier: {LANDED['label']!r} reads tier={row['tier']!r} and #156 "
                       f"predicted {LANDED['predicted_tier']!r}; a prediction that landed has "
                       f"come undone")
        if LANDED["px_a"] not in writer["after_a"]:
            bad.append(f"ratchet-writer-a: {LANDED['writer']!r} after_a no longer carries "
                       f"{LANDED['px_a']}, which is specimen a's own crop")
        if LANDED["px_b"] not in writer["after_b"]:
            bad.append(f"ratchet-writer-b: {LANDED['writer']!r} after_b no longer carries "
                       f"{LANDED['px_b']}, which is specimen b's own crop")
        # The leak, asserted so that fixing it is a finding rather than a silent improvement.
        # `after_b` carrying launch a's crop IS the inter-launch leak; when the precondition
        # starts normalising the clipboard this clause fails, and the answer then is to retire it
        # together with run_order_tiers' entry.
        if LANDED["px_a"] not in row["after_b"]:
            bad.append(f"ratchet-leak: {LANDED['label']!r} after_b no longer carries "
                       f"{LANDED['px_a']} -- launch b has stopped inheriting launch a's "
                       f"clipboard, so the precondition now normalises it and this clause "
                       f"retires")

    # 6. the asset re-derives
    text = render(rows)
    if DIGEST and digest(text) != DIGEST:
        bad.append(f"digest: {ASSET.name} does not re-derive: {digest(text)} against {DIGEST}")
    if ASSET.exists() and ASSET.read_text(encoding="utf-8") != text:
        bad.append(f"ondisk: {ASSET.name} differs from what this file derives (--write)")

    return bad


def check(quiet: bool = False) -> int:
    bad = findings()
    if not quiet:
        print(report(build()))
        print()
        print("  WHAT THIS CANNOT ASSERT, and it is half the narrowing:")
        print("    a `reaches` ruling is a reading of one else-if chain, and 93 -> "
              f"{CROSSES} is authored. --check holds the population, the vocabulary and the "
              "two pinned disagreements; it cannot hold a ruling to being right.")
        print(f"    the fifth door -- a write outside the working directory -- is not reachable "
              f"by THESE five doors, so {FIFTH_DOOR!r} is READING_ONLY here; it is not "
              f"unqueryable, which is what this line used to say. tools/write_census.py has "
              f"both queries and #176's ruling.")
        for line in bad:
            print(f"  FAIL  {line}")
        if not bad:
            print("  ok    population derived, vocabulary closed, both disagreements pinned, "
                  "contamination ratchet live, asset re-derives")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="assert the population and the pins")
    ap.add_argument("--write", action="store_true", help="re-derive the asset")
    ap.add_argument("--scan", metavar="TREE", help="re-derive EXIT_SITES from a v1.54p tree")
    args = ap.parse_args(argv)
    if args.scan:
        found = scan(args.scan)
        print("EXIT_SITES = {")
        for klass, doors in found.items():
            print(f'    "{klass}": {doors!r},')
        print("}")
        return 0
    if args.write:
        text = render(build())
        ASSET.write_text(text, encoding="utf-8")
        print(f"wrote {ASSET} ({len(text.splitlines()) - 1} rows), digest {digest(text)}")
        return 0
    if args.check:
        return check()
    print(report(build()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
