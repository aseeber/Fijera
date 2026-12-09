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

A SIXTH DOOR, PRICED AND DECLINED
---------------------------------
`Window > Main Window [enter]`'s whole effect is `ij.toFront()`, a request to the **native window
manager** whose answer no in-JVM accessor carries -- #172 measured that rather than reading it, and
`empty_cells.py` files the row under `outside the JVM` on the strength of it. `toFront` is a named
API, so a sixth `DOORS` entry is buildable, and
[#204](https://github.com/aseeber/PyFiji/issues/204) built the scan before deciding.

**It admits 41 rows to buy 1, and the one it buys is already ruled correctly.** Ten of the 41 have
a cell that is empty on both arms; nine of those ten are empty for a cause `empty-cells.tsv`
already names and a raise has nothing to do with. Give the door the best narrowing source can
defend (`RAISE_ARMS`) and the two pins this module exists to publish move together:
`READING_ONLY` 2 -> 1, `QUERY_FOUND` 3 -> 9. The six arrivals are rows whose cells are **full**, so
the query would be claiming their work left the JVM while the reference reads it back -- a list of
known false positives where there was a list of findings. `--raises` prints the whole price and
`docs/wayfinder/the-sixth-door.tsv` is the population, row by row.

What to build instead is a **native reading**, and it is a second table rather than a key: #176's
shape, where `Cache Sample Images ` keeps its empty cell and `docs/wayfinder/samples-cache.tsv`
carries the measurement beside it. A z-order term promoted into `command_effects.js`'s `KEYS`
would tier all 424 rows on the desktop's state and would cost #202's three launches on top of the
`desktop` lock; a four-row table costs one launch and reaches `Main Window [enter]`, `Show All`,
`Cascade` and `Tile` at once. The oracle already exists --
`tools/native_filedialog.py`'s `top_level_windows` returns a process's top-level windows in
`EnumWindows` order and records that order as a column.

RE-DERIVING `EXIT_SITES`
------------------------
The sites are committed rather than scanned at check time, because ij1's tree is not in this repo
(`docs/agents/measuring.md` technique 2). To re-derive, fetch the tree at the pinned tag and grep
it for the five patterns above:

    curl -sL -o ij.tar.gz https://codeload.github.com/imagej/ImageJ/tar.gz/refs/tags/v1.54p
    tar xzf ij.tar.gz && python tools/outside_jvm.py --scan ImageJ-1.54p

`--scan` prints an `EXIT_SITES` literal to diff against the one below, then a `RAISE_SITES` one
and the per-spelling class and site counts. 352 java files under `ij/` carry 22 classes with a
door and 26 with a raise; 9 of the first and 13 of the second back rows, and no class backing a
row is in both.

WHAT THIS DOES NOT DECIDE
-------------------------
- **Whether a `reaches` ruling is right.** It is a reading of one `else if` chain, exactly as
  `empty_cells.py`'s `kind` is, and `--check` prints so on every run. The narrowing is 93 -> 16
  and the whole of it is authored.
- **The argument the row hands over.** Measured and refused: see ADR 0014's #156 addendum. A
  `SecurityManager` sees `checkExec(cmd=rundll32)` and `AWTPermission showWindowWithoutWarning`
  `Banner` -- the door, never the destination.
- **What the window manager did with a raise.** #204 declined the door, not the question. Nothing
  here reads a z-order, and the four `Window` rows whose cells a native reading would fill are
  still filled by nothing. The refusal is priced rather than assumed, which is the only part of it
  this file can hold.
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
#: effect is a raise.
#:
#: **[#204](https://github.com/aseeber/PyFiji/issues/204) COUNTED BOTH AND DECLINED THE DOOR**, and
#: the numbers are below rather than here: `RAISE_SITES`, `RAISE_ARMS` and `RAISE_TRADE` are the
#: measurement, `--raises` prints it and `docs/wayfinder/the-sixth-door.tsv` is the population it
#: would have admitted, row by row. The short of it is that "the handful of `Window` rows" is
#: **one row**, this one, and buying it costs six names in `QUERY_FOUND`.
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


# ------------------------------------------------- the sixth door, priced and declined (#204)
#
# #172 left `MAIN_WINDOW` in `READING_ONLY` as a scope decision and named the open question: a
# sixth door for the native window manager is buildable, so what would it admit? #204 built the
# scan, joined it to the reference and read the answer off the join rather than off the source.
#
# **THE RULING: no sixth door.** The population is measured below and the arithmetic is
# `RAISE_TRADE`. Two things decide it and neither is an opinion about window managers.
#
#   * **The useful set is one row and it is already ruled correctly.** 41 candidate rows over 13
#     classes; 10 of them have a cell that is empty on both arms; **one** of those 10 is empty
#     because of the raise. The other nine are empty for reasons a raise has nothing to do with,
#     and `empty-cells.tsv` already says which reason for each. So the door's entire product is
#     that the query would agree with the reading on `Main Window [enter]`.
#   * **Agreement on that row costs six disagreements that are not findings.** `QUERY_FOUND` and
#     `READING_ONLY` are this module's output -- the rows one side has and the other cannot see --
#     and they are worth pinning because every entry is a *finding*. Land the door with the most
#     generous narrowing source can defend and `READING_ONLY` goes 2 -> 1 while `QUERY_FOUND` goes
#     3 -> 9, and the six arrivals are rows whose cells are **full**: the query would be saying
#     their work left the JVM while the reference is reading it back. A pin that names known false
#     positives is not the same object as a pin that names findings.
#
# What #204 measured that the ticket did not ask for: **the door has no single spelling.** Each of
# the five doors above is one named API. A raise is at least four -- `w.toFront()`,
# `WindowManager.toFront(w)` (WindowManager.java:640-644), a bare `toFront()` on `this`
# (ContrastAdjuster.java:1209) and `requestFocus()` -- and the candidate count moves 41 -> 49 -> 52
# across the three that `--scan` can spell, while the useful set stays at one in all three. The
# instance that makes it concrete is `Window > Put Behind [tab]`: `Commands.java:38-40`'s raise is
# on the `"ij"` arm, which **no reference row carries**, and the `tab` arm raises through
# `WindowManager.putBehind()` at :592, which the narrow spelling cannot see. So the narrow spelling
# admits this class for an arm nothing drives and misses the arm that actually raises.

#: The three readings of *"ask the native window manager"* that `--scan` can spell, widening left
#: to right. `narrow` is what `RAISE_SITES` below is derived from; the other two are here so the
#: sensitivity is re-derivable rather than asserted.
RAISE_SPELLINGS: dict[str, str] = {
    "narrow": r"\.\s*toFront\s*\(\s*\)",
    "wrapped": r"\.\s*toFront\s*\(",
    "focus": r"\.\s*toFront\s*\(|\brequestFocus(InWindow)?\s*\(",
}

#: `(classes, sites, classes that back a reference row, candidate rows, useful rows)` per
#: spelling, over the same `SCANNED_FILES` tree. Committed rather than scanned, for `EXIT_SITES`'
#: reason -- and the `narrow` row's last two entries are re-derived by `check()` out of the
#: reference, so the one row a reader is asked to trust is the one nothing has to trust.
#:
#: The shape is the argument: the first four columns move by a quarter across the three readings
#: and the fifth does not move at all.
RAISE_SPELLING_COUNTS: dict[str, tuple[int, int, int, int, int]] = {
    "narrow": (26, 37, 13, 41, 1),
    "wrapped": (35, 49, 21, 49, 1),
    "focus": (41, 67, 23, 52, 1),
}

#: Every class under `ij/` in v1.54p containing `RAISE_SPELLINGS["narrow"]`, with the lines.
#: `--scan` re-derives it beside `EXIT_SITES`. Committed whole rather than narrowed to the 13 that
#: back a row, so a class entering the row set cannot enter the query unnoticed.
RAISE_SITES: dict[str, tuple[int, ...]] = {
    "ij.IJ": (1594, 1620, 1648, 1651),
    "ij.ImagePlus": (3438,),
    "ij.WindowManager": (575, 637, 644),
    "ij.macro.FunctionFinder": (87, 145),
    "ij.macro.Functions": (7455,),
    "ij.macro.Interpreter": (1436, 2484),
    "ij.measure.ResultsTable": (1103,),
    "ij.plugin.ArrowToolOptions": (14,),
    "ij.plugin.CommandFinder": (629,),
    "ij.plugin.Commands": (40,),
    "ij.plugin.Orthogonal_Views": (74, 341),
    "ij.plugin.OverlayCommands": (286,),
    "ij.plugin.PointToolOptions": (39,),
    "ij.plugin.RectToolOptions": (15,),
    "ij.plugin.ScreenGrabber": (65,),
    "ij.plugin.Text": (25,),
    "ij.plugin.WindowOrganizer": (116, 157, 168, 185),
    "ij.plugin.frame.Channels": (55,),
    "ij.plugin.frame.ColorPicker": (27,),
    "ij.plugin.frame.ContrastAdjuster": (83,),
    "ij.plugin.frame.Editor": (1799,),
    "ij.plugin.frame.PlugInDialog": (16,),
    "ij.plugin.frame.ThresholdAdjuster": (89,),
    "ij.plugin.tool.BrushTool": (246,),
    "ij.plugin.tool.OverlayBrushTool": (173,),
    "ij.text.TextPanel": (362,),
}

#: The narrowing a raise door would ship with, authored from source exactly as `ARMS` is and
#: keyed on `arg`. It is written out rather than described because `RAISE_TRADE` is computed from
#: it: the cost of the door is only honest if the door is given its best case.
#:
#: **Nine of the thirteen read `no` on every row they back, and seven of the nine for one
#: reason**: the raise is a singleton window's second-invocation early return, and the walk
#: drives every row once. That is `run_order_tiers`' tier-2 pattern seen from the other side, and
#: it is why a scan over class names is so much larger than the population that reaches anything.
#: The other two are `Commands`, whose raise is on an arm no row carries, and `OverlayCommands`,
#: whose raise is behind `!IJ.isMacro()` and the harness drives through the macro door.
RAISE_ARMS: dict[str, Arm] = {
    "ij.plugin.WindowOrganizer": Arm(
        "raise",
        lambda arg: arg in ("show", "imagej", "cascade", "tile"),
        "WindowOrganizer.java:116 (in tileWindows), :157 (in cascadeWindows), :168 (in "
        "showImageJ), :185 (in showAll)",
        "All four of the class's rows raise, and only one of the four is *only* a raise. "
        "`imagej` reaches `ij.toFront()` at :168 with nothing else in the method (:165-169); "
        "`show` walks every image and non-image window through WindowManager.toFront before "
        ":185. `cascade` and `tile` call setLocation first (:156 and :112), which is the "
        "`img.win` their cells already carry.",
    ),
    "ij.plugin.Commands": Arm(
        "raise",
        lambda arg: arg == "ij",
        "Commands.java:38-40 (the `ij` arm), :41-42 (the `tab` arm); "
        "WindowManager.java:592 (putBehind), :640-644 (toFront)",
        "None of the class's ten rows reach :40, because the arm is `cmd.equals(\"ij\")` and no "
        "reference row carries that argument. `Window > Put Behind [tab]` takes :42 into "
        "WindowManager.putBehind, which raises through the wrapper at :592 -- a raise this "
        "spelling cannot see, in the one class where the spelling admits an arm nothing drives.",
    ),
    "ij.plugin.OverlayCommands": Arm(
        "raise",
        lambda arg: False,
        "OverlayCommands.java:280-288 (show), the raise at :286 behind `!IJ.isMacro()`",
        "None of the class's thirteen rows reach it. :286 needs an open RoiManager with more "
        "than one roi AND `!IJ.isMacro()`, and the harness drives every row through the macro "
        "door, so the guard is shut on the arm the reference measures.",
    ),
    "ij.plugin.ScreenGrabber": Arm(
        "raise",
        lambda arg: arg in ("image", "flatten"),
        "ScreenGrabber.java:16-17 (the arm), :65 (win.toFront in captureImage)",
        "One of the class's three rows reaches it. `Capture Image` at arg=image routes to "
        "captureImage and raises the active window before the Robot reads the screen; "
        "`Capture Screen` and `Capture Delayed...` take captureScreen and captureDelayed, "
        "neither of which raises anything.",
    ),
    "ij.plugin.Orthogonal_Views": Arm(
        "raise",
        lambda arg: True,
        "Orthogonal_Views.java:74 (the non-stack second-invocation return), :341 (the firstTime "
        "arm of update)",
        "The one row reaches :341: the specimen is a stack on a first invocation, so :74's "
        "branch is not taken and the raise happens after the YZ and XZ windows exist. Its cell "
        "records those two windows, so the raise is the last thing the row does and the least "
        "of it.",
    ),
    "ij.plugin.CommandFinder": Arm(
        "raise",
        lambda arg: True,
        "CommandFinder.java:627-629 (setLocation, setVisible, toFront at the end of the show)",
        "The one row reaches it, on the click arm and not on a second invocation: :629 follows "
        "`frame.setVisible(true)` in the same method, so a window that has just been created "
        "raises itself. The cell reads `wins=Results|Command Finder` -- the creation is watched "
        "and the raise rides along.",
    ),
    "ij.plugin.frame.ContrastAdjuster": Arm(
        "raise",
        lambda arg: False,
        "ContrastAdjuster.java:77-85 (the constructor's instance guard, toFront at :83)",
        "None of the class's three rows reach it. :83 needs a live instance whose title equals "
        "the one being asked for, and the three rows ask for three different titles (B&C, "
        "Color, W&L), so the second and third take :78-81 and close the old window instead.",
    ),
    "ij.plugin.frame.Channels": Arm(
        "raise",
        lambda arg: False,
        "Channels.java:52-57 (the constructor's instance guard, toFront at :55)",
        "The one row does not reach it: :55 is the singleton's second-invocation return and the "
        "walk drives the row once, so `instance` is null and the window is built instead.",
    ),
    "ij.plugin.frame.ColorPicker": Arm(
        "raise",
        lambda arg: False,
        "ColorPicker.java:24-29 (the constructor's instance guard, toFront at :27)",
        "The one row does not reach it, for Channels' reason: a singleton's second invocation, "
        "and the walk drives it once.",
    ),
    "ij.plugin.frame.ThresholdAdjuster": Arm(
        "raise",
        lambda arg: False,
        "ThresholdAdjuster.java:87-91 (the instance guard, toFront at :89)",
        "The one row does not reach it, for Channels' reason. Note :89 is followed by setup and "
        "updateScrollBars, so even on a second invocation the raise would not be the whole "
        "effect here.",
    ),
    "ij.plugin.ArrowToolOptions": Arm(
        "raise",
        lambda arg: False,
        "ArrowToolOptions.java:13-16 (the `gd!=null && gd.isVisible()` return, toFront at :14)",
        "The one row does not reach it: the static dialog is null on a first invocation, so the "
        "row takes the else at :16 and builds one.",
    ),
    "ij.plugin.PointToolOptions": Arm(
        "raise",
        lambda arg: False,
        "PointToolOptions.java:38-41 (the guard, toFront at :39)",
        "The one row does not reach it, and it is doubly shut: the static dialog is null on a "
        "first invocation, and the guard also requires `!IJ.isMacro()`, which the harness's own "
        "door makes false.",
    ),
    "ij.plugin.RectToolOptions": Arm(
        "raise",
        lambda arg: False,
        "RectToolOptions.java:14-17 (the `gd!=null && gd.isVisible()` return, toFront at :15)",
        "The one row does not reach it, for ArrowToolOptions' reason -- and its cell is empty "
        "for a reason measured elsewhere: #173 read `stroke` and `sw` moving on a widened "
        "`img.roi`, which is an unwatched channel and not a raise.",
    ),
}

#: The four verdicts a candidate row can carry. Closed, and `check()` says so.
RAISE_VERDICTS = (
    "the raise is the whole cell",     # the useful set: reached, cell empty, ruled outside the JVM
    "the raise is incidental",         # reached, and the reference reads the row's work anyway
    "empty for another reason",        # cell empty, and `empty-cells.tsv` names a different one
    "not reached on the click arm",    # the narrowing's own answer
)

#: `check()` pins the join, so a new row in a raise class, a re-drive that empties a cell, or an
#: edit to `RAISE_ARMS` moves a number rather than a paragraph. The first two are read out of
#: `RAISE_SPELLING_COUNTS` rather than typed again: a second copy of a number is a second thing
#: to keep right, and the sensitivity table is where a reader compares them.
RAISE_ROW_CLASSES = RAISE_SPELLING_COUNTS["narrow"][2]
RAISE_CANDIDATES = RAISE_SPELLING_COUNTS["narrow"][3]
RAISE_CROSSES = 7
RAISE_BLANK = 10

#: The rows a sixth door would actually buy: a candidate whose cell is empty on both arms **and**
#: which `empty-cells.tsv` files under `outside the JVM`. Pinned as a tuple rather than a count,
#: for `READING_ONLY`'s reason -- and this is the clause that re-opens #204. A re-drive that
#: leaves a second `Window` row empty for the same cause makes the door worth pricing again, and
#: the price is then two rows rather than one.
RAISE_USEFUL = (MAIN_WINDOW,)

#: `(query_only, reading_only)` today, and under the sixth door with `RAISE_ARMS` narrowing it.
#: The whole ruling is these two pairs beside each other. Derived by `raise_trade()`.
RAISE_TRADE = {"today": (3, 2), "with the door": (9, 1)}

#: The two scans meet in **four** classes -- `ij.IJ`, `ij.macro.Functions`,
#: `ij.plugin.frame.Editor` and `ij.text.TextPanel` -- and in **none** that backs a reference row.
#: The second number is the one the ruling uses: a sixth door adds 41 candidates to the 93 rather
#: than refining them, so nothing `ARMS` already narrows gets a better answer out of it.
#:
#: The first number is pinned too, because it was wrong in the first draft of this ruling. The
#: overlap was measured over the row-backing classes, generalised to the site tables, and the
#: clause below caught it on its first run: four classes contain both and it does not matter, and
#: *it does not matter* is a different statement from *there are none*.
RAISE_OVERLAP = 4
RAISE_ROW_OVERLAP = 0

#: The sixth door's population, row by row, with the verdict on each.
RAISE_ASSET = ROOT / "docs" / "wayfinder" / "the-sixth-door.tsv"
RAISE_DIGEST = "21fa8610cf3ca0567be6f1c852d07257698d6eaed5d754a8e6ed9d834dfd5ba7"
RAISE_COLUMNS = ("label", "paths", "klass", "arg", "outcome", "lines", "cell", "reaches",
                 "kind", "sub", "verdict", "citation", "why")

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


def arm_for(klass: str) -> Arm:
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


def empty_rulings(path: pathlib.Path = EMPTY) -> dict[str, dict[str, str]]:
    """`empty-cells.tsv` keyed by label, so a candidate can be asked why its cell is empty."""
    return {r["label"]: r for r in _read_tsv(path)}


def blank(rows: list[dict[str, str]] | None = None) -> set[str]:
    """The labels whose committed cell is empty on **both** arms.

    `-` is what the harness writes for an observable that did not move and `""` is what a row it
    never ran leaves; either way nothing was seen, which is the property the sixth door would be
    claiming a cause for.
    """
    rows = effects() if rows is None else rows
    return {r["label"] for r in rows
            if r["after_a"] in ("-", "") and r["after_b"] in ("-", "")}


# ---------------------------------------------------------------- the sixth door (#204)
def raise_candidates(rows: list[dict[str, str]] | None = None) -> list[dict[str, str]]:
    """Every reference row whose class contains a raise. The sixth door's upper bound."""
    rows = effects() if rows is None else rows
    return [r for r in rows if r["klass"] in RAISE_SITES]


def raise_verdict(reached: bool, is_blank: bool, sub: str) -> str:
    """One candidate's verdict, from the narrowing, the cell and the authored reading.

    The cell is asked before the narrowing, deliberately. A row that is empty for a reason
    `empty-cells.tsv` already names is not the door's business whether or not control reaches a
    raise, and collapsing those nine into *not reached* would hide the number the ruling rests
    on. The first verdict needs all three -- reached, empty, and the reading agreeing -- so a row
    that loses any one of them leaves the useful set and `raise-useful` says so.
    """
    if reached and is_blank and sub == "outside the JVM":
        return RAISE_VERDICTS[0]
    if reached and not is_blank:
        return RAISE_VERDICTS[1]
    if is_blank:
        return RAISE_VERDICTS[2]
    return RAISE_VERDICTS[3]


def raise_build(rows: list[dict[str, str]] | None = None) -> list[dict[str, str]]:
    rows = effects() if rows is None else rows
    empties = empty_rulings()
    blanks = blank(rows)
    out = []
    for r in raise_candidates(rows):
        arm = RAISE_ARMS.get(r["klass"])
        reached = arm is not None and arm.reaches(r["arg"]) == "yes"
        e = empties.get(r["label"], {})
        out.append({
            "label": r["label"], "paths": r["paths"], "klass": r["klass"], "arg": r["arg"],
            "outcome": r["outcome"],
            "lines": ",".join(str(n) for n in RAISE_SITES[r["klass"]]),
            "cell": "empty" if r["label"] in blanks else "full",
            "reaches": "yes" if reached else ("no" if arm is not None else "?"),
            "kind": e.get("kind", ""), "sub": e.get("sub", ""),
            "verdict": raise_verdict(reached, r["label"] in blanks, e.get("sub", "")),
            "citation": arm.citation if arm is not None else "",
            "why": arm.why if arm is not None else "",
        })
    return out


def raise_useful(rows: list[dict[str, str]] | None = None) -> list[str]:
    """The rows a sixth door would buy: reached, empty, and ruled `outside the JVM` already."""
    return [r["label"] for r in raise_build(rows) if r["verdict"] == RAISE_VERDICTS[0]]


def raise_trade(rows: list[dict[str, str]] | None = None) -> dict[str, tuple[int, int]]:
    """`(query_only, reading_only)` with the five doors, and with a sixth added to them.

    The ruling is this function's two values beside each other. The sixth door's contribution is
    every candidate its `RAISE_ARMS` narrowing reaches and `excluded()` does not remove, unioned
    into the five doors' live crosses before the same two set differences `findings()` takes.
    """
    rows = effects() if rows is None else rows
    five = {r["label"] for r in build(rows)
            if r["reaches"] == "yes" and r["excluded"] == "no"}
    by_label = {r["label"]: r for r in rows}
    six = {r["label"] for r in raise_build(rows)
           if r["reaches"] == "yes" and not excluded(by_label[r["label"]])}
    theirs = set(authored())
    return {"today": (len(five - theirs), len(theirs - five)),
            "with the door": (len((five | six) - theirs), len(theirs - (five | six)))}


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


def render(rows: list[dict[str, str]], columns: tuple[str, ...] = COLUMNS) -> str:
    lines = ["\t".join(columns)]
    for r in rows:
        lines.append("\t".join(str(r[c]).replace("\t", " ") for c in columns))
    return "\n".join(lines) + "\n"


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _write(path: pathlib.Path, text: str) -> None:
    """`newline=""` because this box writes CRLF into a file whose blob is LF.

    `Path.write_text` translates on Windows, so `--write` on an unchanged tree presented as the
    whole table rewritten and `git status` said only *modified*. The digest above is over the
    `\\n` form, so a translated file cannot re-derive its own pin either.
    """
    with path.open("w", encoding="utf-8", newline="") as fh:
        fh.write(text)


# ---------------------------------------------------------------- --scan
def scan(tree: str, patterns: dict[str, str] | None = None
         ) -> dict[str, dict[str, tuple[int, ...]]]:
    """Re-derive `EXIT_SITES` from a v1.54p tree. Prints a literal to diff, never writes.

    `patterns` defaults to the five doors; `--scan` passes `RAISE_SPELLINGS` a second and third
    time to re-derive `RAISE_SITES` and the spelling sensitivity beside them.
    """
    compiled = {name: re.compile(rx) for name, rx in (patterns or DOORS).items()}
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


def raise_report(rows: list[dict[str, str]] | None = None) -> str:
    """The sixth door, priced. What it would admit, what it would buy, what it would cost."""
    built = raise_build(rows)
    by_verdict = collections.Counter(r["verdict"] for r in built)
    trade = raise_trade(rows)
    out = ["== the sixth door: the native window manager, priced and declined (#204) ==",
           f"  {len(built)} candidate rows over "
           f"{len({r['klass'] for r in built})} classes that back a row, out of "
           f"{len(RAISE_SITES)} classes containing a raise",
           ""]
    out.append("        rows  verdict")
    for verdict in RAISE_VERDICTS:
        out.append(f"        {by_verdict[verdict]:>4}  {verdict}")
    out.append("")
    out.append("  the spelling the door is read as moves the population and not the product:")
    out.append(f"        {'spelling':<9} {'cls':>4} {'site':>5} {'rowcls':>7} {'cand':>5}"
               f"  {'useful':>6}")
    for name, (cls, sites, rowcls, cand, useful) in RAISE_SPELLING_COUNTS.items():
        tail = "  <- re-derived below" if name == "narrow" else ""
        out.append(f"        {name:<9} {cls:>4} {sites:>5} {rowcls:>7} {cand:>5} "
                   f"{useful:>6}{tail}")
    out.append(f"        derived from the reference, for `narrow`: {len(built)} candidates over "
               f"{len({r['klass'] for r in built})} classes, "
               f"{len(raise_useful(rows))} useful")
    out.append("")
    out.append("  the trade, which is the whole ruling:")
    for when, (q, r) in trade.items():
        out.append(f"        {when:<15} QUERY_FOUND {q:>2}   READING_ONLY {r:>2}")
    out.append("")
    out.append("  the rows it would buy, and every row it would have to keep right to buy them:")
    for r in built:
        if r["reaches"] != "yes":
            continue
        out.append(f"        {r['cell']:<6} {r['verdict']:<28} {r['paths']}")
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

    # 7. THE SIXTH DOOR, DECLINED (#204). Every number the ruling rests on, derived. A refusal
    #    with no ratchet under it is a paragraph, and this one has to survive re-drives of the
    #    reference it was measured against.
    six = raise_build()
    if len(six) != RAISE_CANDIDATES:
        bad.append(f"raise-population: {len(six)} candidate rows for a raise door, "
                   f"pinned at {RAISE_CANDIDATES}")
    if len({r["klass"] for r in six}) != RAISE_ROW_CLASSES:
        bad.append(f"raise-classes: {len({r['klass'] for r in six})} raise classes back a row, "
                   f"pinned at {RAISE_ROW_CLASSES}")
    six_missing = sorted({r["klass"] for r in six} - set(RAISE_ARMS))
    if six_missing:
        bad.append(f"raise-unruled: raise classes backing a row with no arm ruling: "
                   f"{six_missing}")
    six_spare = sorted(set(RAISE_ARMS) - {r["klass"] for r in six})
    if six_spare:
        bad.append(f"raise-spare: raise arm rulings for classes that back no row: {six_spare}")
    crossing = [r for r in six if r["reaches"] == "yes"]
    if len(crossing) != RAISE_CROSSES:
        bad.append(f"raise-cross: {len(crossing)} candidates reach a raise on the click arm, "
                   f"pinned at {RAISE_CROSSES}")
    empties = [r for r in six if r["cell"] == "empty"]
    if len(empties) != RAISE_BLANK:
        bad.append(f"raise-blank: {len(empties)} candidates have an empty cell, "
                   f"pinned at {RAISE_BLANK}")
    for r in six:
        if r["verdict"] not in RAISE_VERDICTS:
            bad.append(f"raise-verdict: {r['label']!r} has verdict={r['verdict']!r}, outside "
                       f"the vocabulary")
    # The clause that re-opens #204: a second row bought means the door is worth pricing again.
    if tuple(raise_useful()) != tuple(RAISE_USEFUL):
        bad.append(f"raise-useful: a raise door would buy {raise_useful()}, pinned at "
                   f"{list(RAISE_USEFUL)} -- the ruling was priced on one row")
    if len(set(RAISE_SITES) & set(EXIT_SITES)) != RAISE_OVERLAP:
        bad.append(f"raise-overlap: {len(set(RAISE_SITES) & set(EXIT_SITES))} classes hold both "
                   f"a raise and one of the five doors, pinned at {RAISE_OVERLAP}")
    shared = {r["klass"] for r in six} & {r["klass"] for r in rows}
    if len(shared) != RAISE_ROW_OVERLAP:
        bad.append(f"raise-disjoint: {sorted(shared)} back a row through BOTH scans, pinned at "
                   f"{RAISE_ROW_OVERLAP} -- the sixth door adds candidates rather than "
                   f"refining the 93")
    trade = raise_trade()
    if trade != {k: tuple(v) for k, v in RAISE_TRADE.items()}:
        bad.append(f"raise-trade: the door's price is {trade}, pinned at {RAISE_TRADE} -- "
                   f"the ruling is the two pairs beside each other")
    # The sensitivity, which is the half of the ruling that is about the door and not about the
    # rows: a wider reading of "ask the window manager" must admit at least as much...
    previous = None
    for name, counts in RAISE_SPELLING_COUNTS.items():
        if previous is not None and any(a < b for a, b in zip(counts[:4], previous[1][:4], strict=False)):
            bad.append(f"raise-spelling: {name!r} is a wider reading than {previous[0]!r} and "
                       f"admits less: {counts} against {previous[1]}")
        previous = (name, counts)
    # ...and must buy exactly the same thing, which is what makes the population meaningless.
    if len({counts[4] for counts in RAISE_SPELLING_COUNTS.values()} | {len(RAISE_USEFUL)}) != 1:
        bad.append(f"raise-product: the useful set moves with the spelling -- "
                   f"{[(n, c[4]) for n, c in RAISE_SPELLING_COUNTS.items()]} against "
                   f"{len(RAISE_USEFUL)} derived, so the door's product is a reading after all")
    six_text = render(six, RAISE_COLUMNS)
    if RAISE_DIGEST and digest(six_text) != RAISE_DIGEST:
        bad.append(f"raise-digest: {RAISE_ASSET.name} does not re-derive: {digest(six_text)} "
                   f"against {RAISE_DIGEST}")
    if RAISE_ASSET.exists() and RAISE_ASSET.read_text(encoding="utf-8") != six_text:
        bad.append(f"raise-ondisk: {RAISE_ASSET.name} differs from what this file derives "
                   f"(--write)")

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
        print(f"    the sixth -- a raise handed to the native window manager -- IS greppable and "
              f"is declined rather than missing: it would admit {RAISE_CANDIDATES} rows to buy "
              f"{len(RAISE_USEFUL)}, at {RAISE_TRADE['with the door'][0]} query-only pins "
              f"against today's {RAISE_TRADE['today'][0]}. --raises prints the price; #204 "
              f"took the decision and its clauses re-open it.")
        for line in bad:
            print(f"  FAIL  {line}")
        if not bad:
            print("  ok    population derived, vocabulary closed, both disagreements pinned, "
                  "contamination ratchet live, both assets re-derive, the sixth door's price "
                  "is what #204 declined it at")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="assert the population and the pins")
    ap.add_argument("--write", action="store_true", help="re-derive both assets")
    ap.add_argument("--scan", metavar="TREE", help="re-derive EXIT_SITES and RAISE_SITES "
                                                   "from a v1.54p tree")
    ap.add_argument("--raises", action="store_true", help="the sixth door, priced (#204)")
    args = ap.parse_args(argv)
    if args.scan:
        found = scan(args.scan)
        print("EXIT_SITES = {")
        for klass, doors in found.items():
            print(f'    "{klass}": {doors!r},')
        print("}")
        narrow = scan(args.scan, {"raise": RAISE_SPELLINGS["narrow"]})
        print("RAISE_SITES = {")
        for klass, doors in narrow.items():
            print(f'    "{klass}": {doors["raise"]!r},')
        print("}")
        print("# RAISE_SPELLING_COUNTS' first two columns, per spelling:")
        for name, rx in RAISE_SPELLINGS.items():
            hits = scan(args.scan, {"raise": rx})
            print(f"#   {name:<9} {len(hits):>4} classes "
                  f"{sum(len(d['raise']) for d in hits.values()):>4} sites")
        return 0
    if args.write:
        text = render(build())
        _write(ASSET, text)
        print(f"wrote {ASSET} ({len(text.splitlines()) - 1} rows), digest {digest(text)}")
        six = render(raise_build(), RAISE_COLUMNS)
        _write(RAISE_ASSET, six)
        print(f"wrote {RAISE_ASSET} ({len(six.splitlines()) - 1} rows), digest {digest(six)}")
        return 0
    if args.raises:
        print(raise_report())
        return 0
    if args.check:
        return check()
    print(report(build()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
