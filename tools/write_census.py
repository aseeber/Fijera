"""The fifth door, and it was greppable all along -- #176.

    python tools/write_census.py                      # the report
    python tools/write_census.py --check              # the population and the pins
    python tools/write_census.py --scan build/ij1src/ImageJ-1.54p    # re-derive CONJUNCTION
    python tools/write_census.py --write-env RUN/command-effects-env.a.tsv

`tools/outside_jvm.py` derives the rows whose effect leaves the JVM from five named APIs and then
declares a **fifth door out of reach**:

    A fifth door is not greppable and is declared out of reach here rather than left implied: a
    write to a file *outside* the harness's working directory. Every writer in ij1 looks like
    every other writer; what differs is the destination, which is a runtime value.

Both sentences are true and the conclusion does not follow, because the query was aimed at the
writer. This module aims it at the **destination**, twice -- once statically and once at run time --
and the two disagree in both directions, which is the same shape and the same argument
`outside_jvm.py` itself ends on.

THE STATIC HALF: A CONJUNCTION, NOT A PATTERN
---------------------------------------------
A destination is a runtime value; the **expression that produces it** is not.
`IJ.getDirectory(key)` (`IJ.java:1865-1913`) has **fourteen literal keys** and every one names a
fixed place, `IJ.getDir` is its alias, and `Prefs.getImageJDir`/`getPrefsDir`/`getHomeDir`,
`Menus.getPlugInsPath`/`getMacrosPath` and `System.getProperty` of `user.home`/`java.io.tmpdir`/
`user.dir` are the same thing spelled shorter. A key that is *not* a literal is a
`DirectoryChooser` (`IJ.java:1905-1910`) -- a place the user names, which under this harness is the
`path=` option and therefore inside `W` and already watched by the `files` key.

So the query is: **a class that contains a writer AND a fixed-destination accessor.** Over the
pinned 1.54p tree that is 34 classes with a writer, 36 with a fixed destination, and **14 in
both** -- of which **6 back a reference row, for 45 candidate rows**. What makes it worth having
rather than merely clever is where it lands: `ij.plugin.URLOpener` is in it, and `URLOpener` at
`arg=cache` is `File > Open Samples > Cache Sample Images `, the standing instance
`outside_jvm.FIFTH_DOOR` names as the row no query can see.

The 45 narrow to **1** by a recorded per-arm ruling, exactly as `outside_jvm.py`'s 93 narrow to 16,
and the surviving row is that one. Two of the six classes are in the conjunction because of a
**false positive that is worth keeping**: `new PrintWriter(log)` in `ij.plugin.Compiler` wraps a
`StringWriter` and writes to no file at all, and all three of `ij.plugin.AVI_Reader`'s
`RandomAccessFile`s are opened `"r"`. A scan that had been narrowed until those disappeared would
have been narrowed by the answer.

THE RUNTIME HALF: THE JVM KNOWS WHERE THE BYTES WENT
-----------------------------------------------------
`tools/command_effects.js` under `PYFIJI_CEF_WRITES=1` installs a `SecurityManager` whose
`checkWrite(String)` and `checkDelete(String)` record the path and the calling thread, arms it for
the command and its settle, and disarms it before the reset -- so the attribution is per row and
per thread. `docs/wayfinder/write-census.tsv` is one row per reference row. That module's own
header carries what it took to install one; the two failures are the interesting part.

#156 refused this capture and generalised from the wrong door: *"the JVM's only hook names the
door and never the destination"*. `checkExec` gets a command line because that is all a command
line is. **`checkWrite` gets a path**, and the generalisation is exactly backwards for the one door
`outside_jvm.py` could not see.

A GATE IS NOT A WRITE, AND THE FIRST LAUNCH TAUGHT THAT TOO
-----------------------------------------------------------
`checkWrite` fires whenever something **asks** to write. `java.io.File.canWrite()` asks;
`createTempFile`, `setWritable` and `setReadOnly` ask. So the recorder names its own caller out of
`getClassContext()` and the `via` column splits the population: a `java.io.FileOutputStream`, a
`java.io.RandomAccessFile` or a `sun.nio.fs.*` frame is bytes going to disk, and a bare
`java.io.File` frame is that class being asked a question or told to change a path. The residue --
`canWrite()` against `mkdir()` -- is not separable here and is left stated rather than closed.

WHAT THE TWO HALVES DISAGREE ABOUT
----------------------------------
| | the static conjunction | the running JVM |
| `File > Open Samples > Cache Sample Images ` | **has it** | wrote bytes |
| `File > Save As > AVI... ` | cannot see it | **wrote bytes** |
| `Edit > Copy to System` | cannot see it | **wrote bytes** |
| `Process > Batch > Measure...` | cannot see it | **asked only** |

**Two of the four write through a library that is not ij1.** `ij.plugin.filter.AVI_Writer` and
`ij.plugin.Clipboard` write nothing themselves: `javax.imageio` calls `File.createTempFile` while
encoding, so 51 and 6 temp files go to `java.io.tmpdir` and the destination is chosen **outside the
tree the scan reads**. So the static half's blind spot is not the one #156 named -- it is not the
*destination* being a runtime value, it is the destination being chosen somewhere no depth of scan
over `ij/` reaches. Nothing in ij1's source mentions those files.

`Edit > Copy to System` is the tidiest thing in this module: `outside_jvm.QUERY_FOUND` **already
names that row**, for the *clipboard* door. So it is one row through two doors, found by two
queries neither of which can see the other's, which is the whole argument for keeping both.

`ij.plugin.BatchMeasure` is the other direction and the sharper one. It is thirty lines with no
writer in it at all, and it asks about a path outside `W` because its first statement is
`IJ.getDirectory("Choose a Folder")` -- `getDirectory`'s **fifteenth** case, the one the static
half deliberately excludes as *the user naming a place*. The exclusion is right about the
destination and wrong about the footprint: a `DirectoryChooser` is a Swing `JFileChooser`, and a
chooser calls `canWrite()` on what it lists. So a row can reach outside `W` **through the dialog
rather than through its own code**, which no scan over ij1 can predict and no reading of
`BatchMeasure` would have suggested.

WHAT NEITHER HALF SEES
----------------------
* A write by **native code or a child process**. Neither goes through `java.io`, so neither trips
  `checkWrite`; that population is `outside_jvm.py`'s `process` and `desktop` doors, and the two
  modules are complementary rather than nested.
* A row that writes **sometimes**. `tools/cell_reproducibility.py` says 18 of the 424 rows do not
  reproduce at all, and a write census is one run: a row absent from the population here is not
  certified to write nothing, it is merely not caught.
* **Where a `<home>` or `<elsewhere>` write went.** The bucket is recorded and the leaf is not, on
  purpose: `command_effects.js`'s redaction header is about what a leaf under a person's home says.

THE ROW ITSELF, AND WHETHER RE-DRIVING IT IS ACCEPTABLE
-------------------------------------------------------
`docs/wayfinder/samples-cache.tsv` is the instrument #176 asks for by name: per-file name, length
and digest of `IJ.getDirectory("imagej")+"samples"`, three times -- before the walk, straight after
the row, and at the end -- beside `URLOpener.getSampleImageNames()`'s own list. The answer to
whether the row may be driven is **measured rather than argued**, and it is three facts:

1. The destination is **not part of Fiji's install**. The updater keeps two manifests --
   `.checksums`, 1,556 lines each carrying a path, and `db.xml.gz`, 9,631 `filename=` entries --
   and **neither names anything under `samples/`**, so the directory is not something the install
   shipped and not something the updater tracks. `cacheSampleImages` creates it
   (`URLOpener.java:157-164`). `--manifests` re-derives both.
2. The write is **idempotent in content**, and that is what `--check` asserts: the before and after
   snapshots agree file for file, digest for digest. A disagreement would name the file. Three more
   readings of the same thing were already committed and one of them was behind an unpassed flag:
   `tools/samples_survey.py --check --fiji-dir C:/Utility/Fiji.app` answers **36/36 identical**
   against a table fetched from `imagej.net` on 2026-07-29, which its own header already records as
   corroborated against what the row left in this install on 2026-07-28. Its unflagged output says
   *"not run -- pass --fiji-dir to compare (an omission, not a pass)"*, and nobody had.
3. It is **not new**: the directory's own timestamp predates this ticket, because the reference
   drive and #185's re-take both ran the row already.

So the rule, stated as one: **a row may be re-driven into the Fiji install when the destination is
absent from `.checksums` and the content is idempotent, and both halves are measured in the same
run rather than assumed.** The cost that remains is bandwidth -- 66 MB over 36 files -- and it is a
cost rather than a hazard.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import io
import os
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"
EFFECTS = WAYFINDER / "command-effects.tsv"
CENSUS = WAYFINDER / "write-census.tsv"
SAMPLES = WAYFINDER / "samples-cache.tsv"
ENV = WAYFINDER / "write-census-env.tsv"

#: The three committed tables are **measured**, not derived, so what `--check` can pin is their
#: bytes. An edit by hand to any of them goes red here rather than surviving as evidence.
DIGESTS = {
    "write-census.tsv": "2bffed2bfa54de8c4490826903e3cc70529385797ab9d85ea3edadd15505e1cf",
    "samples-cache.tsv": "902f5dbfbefdcb9a406b1ac709bd66624f72299ca9cddcfe2e9727b32fb85c14",
    "write-census-env.tsv": "794b5c84abe1c6774b1cdba512e365a262deee88557be59ad5d6011da594ec3c",
}

# ---------------------------------------------------------------- the static half
#: A filesystem *mutation* in `java.io`/`java.nio`, as the regexes `--scan` uses. Deliberately
#: wider than the answer: see the docstring on the two false positives that are kept.
WRITERS: dict[str, str] = {
    "stream": r"new\s+FileOutputStream\s*\(|new\s+FileWriter\s*\(|new\s+PrintWriter\s*\(|"
              r"new\s+RandomAccessFile\s*\(",
    "nio": r"Files\s*\.\s*(write|newOutputStream|newBufferedWriter|copy|move|"
           r"createDirector\w+|createFile|delete\w*)\s*\(",
    "mutate": r"\.\s*(mkdirs?|renameTo|createNewFile|setLastModified|setWritable|setReadOnly)"
              r"\s*\(|\.\s*delete\s*\(\s*\)",
}

#: `IJ.getDirectory`'s whole switch (`IJ.java:1867-1906`). The fifteenth case is the `else` that
#: opens a `DirectoryChooser`, which is the user naming a place and is therefore not a fixed
#: destination -- it is the case that makes the literal-key requirement the discriminating half of
#: the conjunction rather than a convenience.
DIR_KEYS = ("imagej", "startup", "plugins", "macros", "luts", "preferences", "home",
            "downloads", "temp", "cwd", "current", "default", "image", "file")

#: An expression that names a fixed place. `getDir` is `getDirectory`'s alias and is spelled here
#: because `AVI_Reader:513` and `RoiManager:1344` use it and nothing else in this repo greps for it.
DESTINATIONS: dict[str, str] = {
    "getDirectory": r"getDir(?:ectory)?\s*\(\s*\"(?:" + "|".join(DIR_KEYS) + r")\"\s*\)",
    "prefs": r"Prefs\s*\.\s*get(?:ImageJDir|HomeDir|PrefsDir)\s*\(",
    "menus": r"Menus\s*\.\s*get(?:PlugInsPath|MacrosPath)\s*\(",
    "property": r"getProperty\s*\(\s*\"(?:user\.home|java\.io\.tmpdir|user\.dir)\"",
}

#: Every class under `ij/` in v1.54p holding **both** halves, with the lines of each. Committed
#: rather than scanned at check time, because ij1's tree is not in this repo
#: (`docs/agents/measuring.md` technique 2); `--scan` re-derives it.
CONJUNCTION: dict[str, dict[str, dict[str, tuple[int, ...]]]] = {
    "ij.Executer": {"writers": {"stream": (86,)},
                    "dests": {"getDirectory": (150, 212, 215, 219, 224, 228)}},
    "ij.IJ": {"writers": {"stream": (2210, 2500)},
              "dests": {"menus": (1869, 1871, 2422, 2425),
                        "prefs": (1873, 1883, 1885, 1889),
                        "property": (1879, 1881, 1891, 1903)}},
    "ij.ImageJ": {"writers": {"stream": (931,)}, "dests": {"prefs": (252,)}},
    "ij.OtherInstance": {"writers": {"mutate": (165,), "stream": (185,)},
                         "dests": {"prefs": (241,), "property": (80, 133)}},
    "ij.Prefs": {"writers": {"mutate": (474, 525, 531), "stream": (684,)},
                 "dests": {"property": (305, 388, 414, 432, 471)}},
    "ij.plugin.AVI_Reader": {"writers": {"stream": (444, 563, 633)},
                             "dests": {"getDirectory": (513,)}},
    "ij.plugin.Compiler": {"writers": {"stream": (387, 412, 420)},
                           "dests": {"getDirectory": (218,), "menus": (172,), "prefs": (81,)}},
    "ij.plugin.ImageJ_Updater": {"writers": {"mutate": (81,), "stream": (151,)},
                                 "dests": {"getDirectory": (81,)}},
    "ij.plugin.Memory": {"writers": {"stream": (70, 71)}, "dests": {"prefs": (126,)}},
    "ij.plugin.PluginInstaller": {"writers": {"mutate": (67, 76), "stream": (142,)},
                                  "dests": {"menus": (64, 69, 73, 86)}},
    "ij.plugin.URLOpener": {"writers": {"mutate": (159,), "stream": (173,)},
                            "dests": {"getDirectory": (156,)}},
    "ij.plugin.frame.Editor": {"writers": {"stream": (457,)},
                               "dests": {"menus": (534, 536, 1318, 1323, 1325)}},
    "ij.plugin.frame.RoiManager": {"writers": {"stream": (965,)},
                                   "dests": {"getDirectory": (1344,)}},
    "ij.text.TextPanel": {"writers": {"mutate": (1164,), "stream": (1049, 1051)},
                          "dests": {"getDirectory": (1155,)}},
}

#: Pinned so a partial re-scan -- one directory, a shallow copy -- cannot quietly agree.
SCANNED_FILES = 352
WRITER_CLASSES = 34
DEST_CLASSES = 36


class Arm:
    """One class's narrowing: which of its rows reach a write, and the line that decides."""

    def __init__(self, reaches, citation: str, why: str) -> None:
        self._reaches = reaches
        self.citation = citation
        self.why = why

    def reaches(self, arg: str) -> str:
        return "yes" if self._reaches(arg) else "no"


#: One entry per conjunction class that backs a reference row, keyed on the `arg` column because
#: that is what `Executer` hands the class. Authored from ij1's source, and `--check` prints so.
ARMS: dict[str, Arm] = {
    "ij.plugin.URLOpener": Arm(
        lambda arg: arg == "cache",
        "URLOpener.java:28-29 (the arm), :152-183 (cacheSampleImages), getDirectory at :156, "
        "mkdir at :159, FileOutputStream at :173, getSampleImageNames at :185-204",
        "One of the 38 rows reaches it. `cache` is the only argument `run()` sends to "
        "`cacheSampleImages`; the other 37 are sample names and open an image through "
        "`ij.io.Opener`, whose effect is a window the harness already watches. The destination is "
        "`IJ.getDirectory(\"imagej\")+\"samples\"` and the file name is the URL's last segment, "
        "so neither is a value a user supplies.",
    ),
    "ij.plugin.ImageJ_Updater": Arm(
        lambda arg: arg == "",
        "ImageJ_Updater.java:81 (getDirectory + mkdir), :151 (FileOutputStream); "
        "command_effects.js excluded() -- see its four-row list",
        "One of the two rows reaches it, and that row is already excluded from the reference for "
        "overwriting the running jar. `Refresh Menus` at arg=menus takes the updateMenus() early "
        "return and writes nothing -- which #175 measured from the other side: the row rebuilds "
        "the menu bar and loses 105 commands without touching the disk.",
    ),
    "ij.plugin.Compiler": Arm(
        lambda arg: False,
        "Compiler.java:387,412,420 (new PrintWriter(log), where log is a StringWriter), "
        ":218 (getDirectory(\"plugins\") as an OpenDialog default), :81 (Prefs)",
        "Neither row reaches a file. All three `PrintWriter`s wrap the `StringWriter` the "
        "compiler's diagnostics go into, so the class is in the conjunction for a writer that "
        "writes to memory. The real destination is the `.class` file javac emits, and "
        "`ToolProvider.getSystemJavaCompiler()` at :394 answers null on this install because the "
        "bundled Java is a JRE.",
    ),
    "ij.plugin.AVI_Reader": Arm(
        lambda arg: False,
        "AVI_Reader.java:444,563,633 (new RandomAccessFile(..., \"r\")), "
        ":513 (IJ.getDir(\"downloads\") as the dialog's default path)",
        "The one row does not reach a write. Every `RandomAccessFile` here is opened in mode "
        "`\"r\"`, which calls `checkRead` and never `checkWrite`, so the runtime oracle agrees "
        "with the reading for once by construction. `:513` is a *default* offered to a dialog, "
        "not a destination written to.",
    ),
    "ij.plugin.PluginInstaller": Arm(
        lambda arg: False,
        "PluginInstaller.java:67,76 (mkdir under Menus.getPlugInsPath()), :142 "
        "(FileOutputStream in savePlugin), :55-58 (the filename check that decides)",
        "The one row does not reach it, and for the reason outside_jvm.py already recorded about "
        "the same class: it THREW on the filename check, which produced the logged `File name "
        "must end in \".txt\", \".ijm\", ...` and happens before any directory is created.",
    ),
    "ij.plugin.frame.RoiManager": Arm(
        lambda arg: False,
        "RoiManager.java:965 (FileOutputStream(path) inside saveMultiple), "
        ":1344 (IJ.getDir(\"downloads\") as Multi Crop's default directory)",
        "The one row does not reach it. Both sites belong to the window's own actions -- Save and "
        "Multi Crop -- and the row's arm is the one that opens the window; the same shape as "
        "outside_jvm.py's ruling on `Fitter`, where :291 is the Copy button and not the click "
        "that shows the plot.",
    ),
}

#: `--check` pins the narrowing so a re-scan, a new row or a re-drive cannot move it quietly.
CANDIDATES = 45
CROSSES = 2
CROSSES_LIVE = 1

#: The population the running JVM found: every reference row that asked to write outside `W`.
#: Pinned as a tuple rather than a count, because a count would let a fourth arrive unnoticed --
#: which is the difference between a measured limit and a cap (`outside_jvm.READING_ONLY`'s reason).
POPULATION = ("AVI... ", "Cache Sample Images ", "Copy to System", "Measure...")

#: The population split by `via`, which is the split this module exists to make. `WROTE_BYTES` is
#: the fifth door; `ASKED_ONLY` is a row that reached `java.io.File` and left the disk alone.
WROTE_BYTES = ("AVI... ", "Cache Sample Images ", "Copy to System")
ASKED_ONLY = ("Measure...",)

#: Which buckets each of them reached. The row the static half finds writes into the Fiji install;
#: the row it cannot see writes into the JVM's temp directory through a library that is not ij1;
#: and the third one only asks, about a directory a chooser is showing.
BUCKETS = {
    "Cache Sample Images ": ("<samples>",),
    "AVI... ": ("<temp>",),
    "Copy to System": ("<temp>",),
    "Measure...": ("<home>",),
}

#: The one the static conjunction has and the JVM did not see it write, and the reason is that the
#: reference does not run it: `Update ImageJ...` is `command_effects.js`'s `excluded()`.
STATIC_ONLY: tuple[str, ...] = ()

#: The two the JVM has and the static conjunction cannot see, and they share a mechanism that is
#: not ij1's: `javax.imageio` calls `File.createTempFile` while encoding, so the destination is
#: chosen outside the tree `--scan` reads. `ij.plugin.filter.AVI_Writer` writes nothing itself, and
#: neither does `ij.plugin.Clipboard` -- **which `outside_jvm.QUERY_FOUND` already names, for the
#: CLIPBOARD door.** `Edit > Copy to System` is therefore one row through two doors, found by two
#: different queries neither of which can see the other's, and that is the tidiest argument in this
#: repo for keeping both. Pinned by name in both directions so a third is a finding.
RUNTIME_ONLY = ("AVI... ", "Copy to System")

#: A write on `main` during the armed window would mean the harness wrote something and attributed
#: it to the row: `runCommand` blocks `main` in `th.join` for the whole command, so it cannot.
FORBIDDEN_THREAD = "main"

#: The buckets whose leaf names are recorded, and the buckets whose are not. `<image>` and `<file>`
#: are `OpenDialog`'s remembered directories, which is the last thing this person opened.
NAMED_BUCKETS = ("<tmp>", "<harness>", "<repo>", "<samples>", "<plugins>", "<macros>", "<luts>",
                 "<prefs>", "<fiji>", "<temp>", "<cwd>")
UNNAMED_BUCKETS = ("<downloads>", "<image>", "<file>", "<current>", "<default>", "<home>",
                   "<elsewhere>")

#: **`checkWrite` IS THE PERMISSION GATE AND NOT THE WRITE**, which the first launch of this census
#: found the hard way: `ij.plugin.BatchMeasure` recorded three events and wrote no bytes, because
#: `IJ.getDirectory("Choose a Folder")` is `getDirectory`'s *fifteenth* case -- a `DirectoryChooser`
#: -- and Swing's chooser calls `java.io.File.canWrite()` on what it lists. `canWrite`,
#: `createTempFile`, `setWritable` and `setReadOnly` all go through `checkWrite` too.
#:
#: So the recorder names its own caller, from `getClassContext()`, and the `via` column separates
#: two things a count of events cannot. A frame in `VIA_BYTES` is a stream opened for writing;
#: `java.io.File` is that class being **asked a question or told to change a path**, and nothing
#: here separates `canWrite()` from `mkdir()`. That residue is stated rather than closed: the
#: population it affects is small enough to settle per row, and for both rows that matter a second
#: instrument already does -- `samples-cache.tsv` for one and the `imageio*.tmp` names for the other.
#:
#: Measured on rung 3, and one of the readings is an arm ruling arriving as a measurement: a
#: `RandomAccessFile` opened `"rw"` names itself and one opened `"r"` **produces no event at all**,
#: which is exactly what `ARMS["ij.plugin.AVI_Reader"]` says by reading.
VIA_BYTES = ("java.io.FileOutputStream", "java.io.RandomAccessFile", "sun.nio.fs.")
VIA_FILE = "java.io.File"

#: **WHY THE ROW MAY BE DRIVEN, measured over both of Fiji's manifests rather than one.** The
#: updater keeps two: `.checksums`, a per-file cache whose last-but-one field is the path
#: (1,556 lines, 446 of them under `jars/`), and `db.xml.gz`, the file database proper
#: (9,631 `filename=` entries). **Neither names anything under `samples/`** -- so the directory is
#: not something the install shipped and not something the updater will notice, which is the
#: difference between writing into the Fiji tree and writing into a *tracked* part of it.
#: Re-derive with `--manifests C:/Utility/Fiji.app`; `--check` does not, because the install is not
#: in this repo and a check that skips when it is absent is a check that reads green on a box that
#: has nothing to say.
CHECKSUMS_LINES = 1556
CHECKSUMS_JARS_ENTRIES = 446
CHECKSUMS_SAMPLES_ENTRIES = 0
DB_XML_ENTRIES = 9631
DB_XML_SAMPLES = 0

#: The env rows the census owns, extracted from the launch's `command-effects-env.a.tsv` by
#: `--write-env`. The reference's env table is not committed by this ticket -- this launch's copy
#: of it is a third run of #185's design, not the reference -- so the census's own rows are lifted
#: out rather than the whole table being replaced.
ENV_ROWS = (
    "PYFIJI_CEF_WRITES",
    "the manager, before installing",
    "the recorder",
    "the manager, after installing",
    "the roots, derived from IJ.getDirectory's fourteen keys",
    "IJ.getDirectory keys that answered null",
    "write census rows",
    "write and delete events recorded",
    "checkWrite is the permission gate and not the write",
    "what the census cannot see",
)

#: The transparency control, in one line: the two `windowControl()` readings either side of the
#: install must be identical, or AWT has added a warning banner and every geometry reference in
#: this repo is measuring a different window.
CONTROL_BEFORE = "the manager, before installing"
CONTROL_AFTER = "the manager, after installing"

#: Which of `IJ.getDirectory`'s fourteen keys answered null on this install. **One**, and the
#: committed env row's trailing prose says *"which for all four is <home> or <tmp>"* -- a stale
#: plural from the draft, written when four were expected. The measured part of that row is the key
#: list and it is pinned here; the harness now computes the count instead of spelling it, so a later
#: launch's row will not carry the same sentence. Left rather than hand-corrected: a measured table
#: is not edited, and a count in prose that outlived its measurement is this repo's own
#: eighty-second-caution shape arriving in text I wrote.
NULL_DIR_KEYS = ("image",)
NULL_KEYS_ROW = "IJ.getDirectory keys that answered null"

#: **THE SECOND HALF OF THE TRANSPARENCY CONTROL, AND THE STRONGER HALF.** The census's launch is a
#: THIRD run of #185's design, so its 424-row `command-effects.a.tsv` can be compared against the
#: committed half: if a `SecurityManager` changed how a row behaves, that comparison is where it
#: shows. It is not committed (470 KB, and its only job is to answer one question), so what is
#: pinned is the answer -- the same trade `tools/cell_reproducibility.py` makes for its own run one.
#: `--control RUN_TABLE.tsv` re-derives it against any 424-row table.
#:
#: **17 of 424 rows differ, 10 of them already in `cell_reproducibility.CENSUS`, and 8 of that
#: census's 18 reproduced.** Churn in both directions is what makes this evidence rather than a
#: number: a manager that changed behaviour would push rows one way.
#:
#: The 7 that differ and are NOT in the census are #176's own contribution to that module's stated
#: limit -- *"a row absent from this census is not certified stable, it is merely not caught yet"* --
#: and six of the seven fall into classes it already names:
#:
#:   System Clipboard        a channel outside the JVM: THREW `Unable to find an image on the
#:                           system clipboard`, which is the row reading whatever the last process
#:                           left. `run_order_tiers.KNOWN` already owns it under that cause.
#:   Fonts...                a modal the dismisser may not see: gained dlg=NonBlockingGenericDialog
#:   Channels Tool...        the same, the other way: LOST its dlg=Channels
#:   Refresh Menus           the same: TIMED OUT where the reference is OK -- and #187 already has
#:                           this row disagreeing with itself about a modal box, so this is a third
#:                           reading of it
#:   About This Submenu...   the same: TIMED OUT
#:   Select Next Lane        the Gel family, and the reference's own cell is TIMED OUT while this
#:                           run's is OK -- the census's three Gel rows are the same shape
#:
#: **The seventh is the only one with no class**: `Add Slice` recorded one EXTRA field,
#: `img.pos=1,1,1>1,2,1`, beside the `img.slice=1>2` both runs have. So `getPosition()` had caught
#: up with the slice change here and had not there, which is a settle-time race in the harness and
#: not a difference in what the row did. Named rather than folded in, because a single extra field
#: is exactly the shape a real behavioural change would take.
CONTROL_ROWS = 424
CONTROL_DIFFERS = 17
CONTROL_IN_CENSUS = 10
CONTROL_CENSUS_REPRODUCED = 8
CONTROL_NEW = ("About This Submenu...", "Add Slice", "Channels Tool...", "Fonts...",
               "Refresh Menus", "Select Next Lane", "System Clipboard")

COLUMNS = ("label", "paths", "klass", "arg", "outcome", "events", "inside_w",
           "outside_w", "relative", "threads", "via", "destinations")


# ---------------------------------------------------------------- reading
def _read_tsv(path: pathlib.Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def effects() -> list[dict[str, str]]:
    return _read_tsv(EFFECTS)


def census() -> list[dict[str, str]]:
    return _read_tsv(CENSUS)


def samples() -> list[dict[str, str]]:
    return _read_tsv(SAMPLES)


def envs() -> dict[str, str]:
    return {r["what"]: r["value"] for r in _read_tsv(ENV)}


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def outside(rows: list[dict[str, str]] | None = None) -> list[dict[str, str]]:
    """The measured population: every row that wrote anywhere but `W`."""
    rows = census() if rows is None else rows
    return [r for r in rows if int(r["outside_w"] or 0) > 0]


def buckets_of(row: dict[str, str]) -> tuple[str, ...]:
    if row["destinations"] in ("", "-"):
        return ()
    return tuple(sorted(part.split("=", 1)[0] for part in row["destinations"].split(";")))


def vias_of(row: dict[str, str]) -> dict[str, int]:
    """The `via` column: the first stack frame outside the recorder, per outside-W event."""
    if row["via"] in ("", "-"):
        return {}
    out = {}
    for part in row["via"].split(";"):
        name, _, n = part.partition("=")
        out[name] = int(n or 0)
    return out


def wrote_bytes(row: dict[str, str]) -> bool:
    """Did any of this row's outside-W events open a stream, as opposed to asking about a path?"""
    return any(any(v.startswith(p) for p in VIA_BYTES) for v in vias_of(row))


def leaves_of(row: dict[str, str]) -> dict[str, str]:
    """bucket -> the names half of its entry, or "" where none was spelled."""
    out: dict[str, str] = {}
    if row["destinations"] in ("", "-"):
        return out
    for part in row["destinations"].split(";"):
        head, _, rest = part.partition("=")
        _, _, names = rest.partition(":")
        out[head] = names
    return out


# ---------------------------------------------------------------- the static narrowing
def candidates() -> list[dict[str, str]]:
    return [r for r in effects() if r["klass"] in CONJUNCTION]


def crosses() -> list[dict[str, str]]:
    out = []
    for r in candidates():
        arm = ARMS.get(r["klass"])
        if arm is not None and arm.reaches(r["arg"]) == "yes":
            out.append(r)
    return out


def excluded(row: dict[str, str]) -> bool:
    return row["outcome"] == "NOT RUN" and row["tier"] == ""


# ---------------------------------------------------------------- the sample cache
def samples_files(row: dict[str, str]) -> dict[str, str]:
    """name -> "bytes:digest" for one snapshot."""
    if row["cache"] in ("", "-"):
        return {}
    out = {}
    for part in row["cache"].split(";"):
        name, _, rest = part.partition(":")
        out[name] = rest
    return out


def samples_idempotent() -> tuple[bool, list[str]]:
    """Did driving the row leave every file's bytes where they were?"""
    rows = {r["when"]: r for r in samples()}
    if "before" not in rows or "after" not in rows:
        return False, ["one of the three snapshots is missing"]
    a, b = samples_files(rows["before"]), samples_files(rows["after"])
    moved = []
    for name in sorted(set(a) | set(b)):
        if name not in a:
            moved.append(f"{name}: absent before, {b[name]} after")
        elif name not in b:
            moved.append(f"{name}: {a[name]} before, absent after")
        elif a[name] != b[name]:
            moved.append(f"{name}: {a[name]} -> {b[name]}")
    return not moved, moved


def control(run_table: pathlib.Path) -> dict[str, object]:
    """Compare a 424-row run against the committed half: the manager's transparency, measured.

    Not part of `--check`: the run's table is not committed, and a check that silently skips when
    its input is absent is a check that reads green on a box with nothing to say.
    """
    import cell_reproducibility as cr

    ref = {r["label"]: r for r in _read_tsv(WAYFINDER / "command-effects.a.tsv")}
    new = {r["label"]: r for r in _read_tsv(run_table)}
    if set(ref) != set(new):
        raise SystemExit(f"{run_table} covers {len(new)} labels against the reference's {len(ref)}")
    differ = sorted(l for l in ref
                    if (ref[l]["outcome"], ref[l]["obs"]) != (new[l]["outcome"], new[l]["obs"]))
    known = set(cr.CENSUS)
    return {"rows": len(ref), "differ": differ,
            "in_census": sorted(set(differ) & known),
            "new": sorted(set(differ) - known),
            "census_reproduced": sorted(known - set(differ))}


def manifests(ijpath: pathlib.Path) -> tuple[dict[str, int], dict[str, int]]:
    """What the install's two manifests say about `samples/`. Read-only, and the whole argument.

    `.checksums` is `<digest(s)> <timestamp> <path>`, three whitespace fields with the path
    **last** -- and the first draft of this took the last-but-one, which reported 0 lines under
    `jars/` where a grep finds 446 and 0 under `samples/` for the wrong reason. A parser that
    agrees with the answer by failing is the shape #170's sweep failed in, so the `jars/` count is
    pinned beside the `samples/` one: it is the clause that proves the field was found.

    `db.xml.gz` is the updater's file database and carries a `filename=` attribute per file.
    Counting both is the point: one is a cache and the other is the record, and a claim resting on
    the cache alone would rest on something the updater rebuilds.
    """
    import gzip

    checks = {"lines": 0, "jars": 0, "samples": 0}
    path = ijpath / ".checksums"
    if path.exists():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            checks["lines"] += 1
            fields = line.split()
            name = fields[-1] if fields else ""
            if name.startswith("jars/"):
                checks["jars"] += 1
            if name == "samples" or name.startswith("samples/"):
                checks["samples"] += 1
    db = {"entries": 0, "samples": 0}
    dbpath = ijpath / "db.xml.gz"
    if dbpath.exists():
        with gzip.open(dbpath, "rt", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        for name in re.findall(r'filename="([^"]+)"', text):
            db["entries"] += 1
            if name == "samples" or name.startswith("samples/") or "/samples/" in name:
                db["samples"] += 1
    return checks, db


def scan(tree: str, groups: dict[str, str]) -> tuple[int, dict[str, dict[str, tuple[int, ...]]]]:
    compiled = {k: re.compile(v) for k, v in groups.items()}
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
            with io.open(path, encoding="utf-8", errors="replace") as fh:
                for i, line in enumerate(fh, 1):
                    stripped = line.lstrip()
                    if stripped.startswith("//") or stripped.startswith("*"):
                        continue
                    for group, rx in compiled.items():
                        if rx.search(line):
                            hits[fq][group].append(i)
    return files, {k: {g: tuple(v) for g, v in sorted(hits[k].items())} for k in sorted(hits)}


# ---------------------------------------------------------------- --write-env
def write_env(run_env: pathlib.Path) -> str:
    got = {r["what"]: r["value"] for r in _read_tsv(run_env)}
    missing = [k for k in ENV_ROWS if k not in got]
    if missing:
        raise SystemExit(f"{run_env} has no row for {missing} -- was PYFIJI_CEF_WRITES=1 set?")
    lines = ["\t".join(("what", "value"))]
    for k in ENV_ROWS:
        lines.append("\t".join((k, got[k].replace("\t", " "))))
    text = "\n".join(lines) + "\n"
    ENV.write_text(text, encoding="utf-8", newline="\n")
    return text


# ---------------------------------------------------------------- report
def report() -> str:
    rows = census()
    live = outside(rows)
    out = ["== the fifth door: a write outside the working directory (#176) ==",
           f"  static:  {len(CONJUNCTION)} of {SCANNED_FILES} classes hold a writer AND a fixed "
           f"destination; {len(ARMS)} back a row, {CANDIDATES} candidate rows narrow to "
           f"{CROSSES}, of which {CROSSES - CROSSES_LIVE} are excluded(), leaving {CROSSES_LIVE}",
           f"  runtime: {len(rows)} rows driven under a recording SecurityManager, "
           f"{len(live)} wrote outside W",
           ""]
    out.append(f"        {'events':>7} {'in W':>5} {'out':>5} {'rel':>4}  via            label")
    for r in live:
        out.append(f"        {r['events']:>7} {r['inside_w']:>5} {r['outside_w']:>5} "
                   f"{r['relative']:>4}  {'BYTES' if wrote_bytes(r) else 'asked':<14} "
                   f"{r['label']!r}  {r['destinations'][:60]}")
    out.append("")
    out.append(f"  wrote bytes outside W: {list(WROTE_BYTES)}")
    out.append(f"  asked only:            {list(ASKED_ONLY)}  "
               f"(java.io.File.canWrite through a DirectoryChooser)")
    out.append("")
    out.append("  the two halves disagree in both directions, which is the useful result:")
    out.append(f"        the static conjunction alone: {list(STATIC_ONLY)}")
    out.append(f"        the running JVM alone:        {list(RUNTIME_ONLY)}")
    ok, moved = samples_idempotent()
    out.append("")
    out.append(f"  the sample cache: {'idempotent' if ok else 'MOVED'} across the drive"
               + ("" if ok else f" -- {moved}"))
    return "\n".join(out)


def findings() -> list[str]:
    """Every clause's complaint, tagged, so a test can assert *which* one fired."""
    bad: list[str] = []
    rows = census()
    by_label = {r["label"]: r for r in rows}

    # 1. the census covers the reference, row for row, plus its two controls
    ref = {r["label"] for r in effects()}
    mine = {r["label"] for r in rows}
    controls = {"<no command>", "<unrecognised command>"}
    if not ref <= mine:
        bad.append(f"coverage: {len(ref - mine)} reference rows have no census row: "
                   f"{sorted(ref - mine)[:5]}")
    extra = mine - ref - controls
    if extra:
        bad.append(f"extra: census rows the reference does not have: {sorted(extra)[:5]}")
    if not controls <= mine:
        bad.append(f"controls: the census is missing {sorted(controls - mine)}")

    # 2. the arithmetic of each row, which is what makes `outside_w` a reading and not a label
    for r in rows:
        ev, ins, outs = (int(r["events"] or 0), int(r["inside_w"] or 0), int(r["outside_w"] or 0))
        if ev != ins + outs:
            bad.append(f"arithmetic: {r['label']!r} has events={ev} against "
                       f"inside_w+outside_w={ins + outs}")
        if outs > 0 and r["destinations"] in ("", "-"):
            bad.append(f"silent: {r['label']!r} wrote {outs} time(s) outside W with no "
                       f"destination recorded")
        if outs == 0 and r["destinations"] not in ("", "-"):
            bad.append(f"phantom: {r['label']!r} records destinations with outside_w=0")
        if sum(vias_of(r).values()) != outs:
            bad.append(f"via-arithmetic: {r['label']!r} has outside_w={outs} against "
                       f"{sum(vias_of(r).values())} via entries")
        if int(r["relative"] or 0) > ev:
            bad.append(f"relative: {r['label']!r} reports relative={r['relative']} over "
                       f"events={ev}")

    # 3. the population, pinned by name
    live = sorted(r["label"] for r in outside(rows))
    if live != sorted(POPULATION):
        bad.append(f"population: the rows that write outside W are {live}, pinned at "
                   f"{sorted(POPULATION)}")
    for label, want in BUCKETS.items():
        row = by_label.get(label)
        if row is None:
            bad.append(f"buckets: the census has no row for {label!r}")
        elif buckets_of(row) != tuple(sorted(want)):
            bad.append(f"buckets: {label!r} reached {buckets_of(row)}, pinned at "
                       f"{tuple(sorted(want))}")

    # 3b. the split that answers the question: which of them put bytes on the disk
    wrote = sorted(r["label"] for r in outside(rows) if wrote_bytes(r))
    asked = sorted(r["label"] for r in outside(rows) if not wrote_bytes(r))
    if wrote != sorted(WROTE_BYTES):
        bad.append(f"wrote-bytes: {wrote} opened a stream outside W, pinned at "
                   f"{sorted(WROTE_BYTES)}")
    if asked != sorted(ASKED_ONLY):
        bad.append(f"asked-only: {asked} asked about a path outside W without opening a stream, "
                   f"pinned at {sorted(ASKED_ONLY)}")
    for r in outside(rows):
        for v in vias_of(r):
            if not v.startswith(VIA_FILE) and not any(v.startswith(p) for p in VIA_BYTES):
                bad.append(f"via-vocabulary: {r['label']!r} reached {v!r}, which is in neither "
                           f"VIA_BYTES nor {VIA_FILE}")

    # 4. the two halves' disagreement, in both directions
    static_live = {r["label"] for r in crosses() if not excluded(r)}
    runtime_live = {r["label"] for r in outside(rows) if wrote_bytes(r)}
    if static_live - runtime_live != set(STATIC_ONLY):
        bad.append(f"static-only: the conjunction alone has "
                   f"{sorted(static_live - runtime_live)}, pinned at {sorted(STATIC_ONLY)}")
    if runtime_live - static_live != set(RUNTIME_ONLY):
        bad.append(f"runtime-only: the JVM alone has {sorted(runtime_live - static_live)}, "
                   f"pinned at {sorted(RUNTIME_ONLY)}")

    # 5. the static narrowing, derived off the reference rather than typed
    if len(candidates()) != CANDIDATES:
        bad.append(f"candidates: {len(candidates())} candidate rows, pinned at {CANDIDATES}")
    if len(crosses()) != CROSSES:
        bad.append(f"crosses: {len(crosses())} cross, pinned at {CROSSES}")
    live_static = [r for r in crosses() if not excluded(r)]
    if len(live_static) != CROSSES_LIVE:
        bad.append(f"crosses-live: {len(live_static)} cross and are not excluded, pinned at "
                   f"{CROSSES_LIVE}")
    unruled = sorted({r["klass"] for r in candidates()} - set(ARMS))
    if unruled:
        bad.append(f"unruled: conjunction classes backing a row with no arm ruling: {unruled}")
    spare = sorted(set(ARMS) - {r["klass"] for r in candidates()})
    if spare:
        bad.append(f"spare: arm rulings for classes that back no row: {spare}")

    # 6. attribution: nothing was written by the harness inside a row's armed window
    for r in rows:
        names = [t for t in r["threads"].split(",") if t not in ("", "-")]
        if FORBIDDEN_THREAD in names:
            bad.append(f"attribution: {r['label']!r} recorded a write on "
                       f"{FORBIDDEN_THREAD!r}, which runCommand blocks for the whole command")

    # 7. redaction: a bucket that must not spell a leaf did not
    for r in rows:
        for bucket, names in leaves_of(r).items():
            if bucket not in NAMED_BUCKETS and bucket not in UNNAMED_BUCKETS:
                bad.append(f"vocabulary: {r['label']!r} used bucket {bucket!r}, which is in "
                           f"neither list")
            elif bucket in UNNAMED_BUCKETS and names:
                bad.append(f"redaction: {r['label']!r} spelled {names!r} under {bucket}, whose "
                           f"leaves are this person's rather than ij1's")

    # 8. the sample cache: the instrument #176 asked for, and the idempotence that licenses it
    snaps = {r["when"] for r in samples()}
    if snaps != {"before", "after", "end"}:
        bad.append(f"snapshots: the sample cache has {sorted(snaps)}, wanted before/after/end")
    ok, moved = samples_idempotent()
    if not ok:
        bad.append(f"idempotence: driving the row moved {len(moved)} file(s): {moved[:3]}")
    rows_by_when = {r["when"]: r for r in samples()}
    if "after" in rows_by_when:
        listed = [x for x in rows_by_when["after"]["listed"].split(";") if x]
        cache = samples_files(rows_by_when["after"])
        if len(listed) != len(cache):
            bad.append(f"listed: getSampleImageNames() gave {len(listed)} names and the cache "
                       f"holds {len(cache)} files")
        cache_row = by_label.get("Cache Sample Images ")
        if cache_row is not None and int(cache_row["outside_w"]) != len(cache):
            bad.append(f"writes: the row made {cache_row['outside_w']} writes outside W and the "
                       f"cache holds {len(cache)} files")

    # 9. the transparency control: the manager moved no geometry
    e = envs()
    for k in ENV_ROWS:
        if k not in e:
            bad.append(f"env: the census env table has no row {k!r}")
    before, after = e.get(CONTROL_BEFORE, "?"), e.get(CONTROL_AFTER, "??")
    if not after.startswith(before):
        bad.append(f"control: the main window measured {before!r} before the manager and "
                   f"{after!r} after -- AWT has added a warning banner")
    if "warningString=null" not in before:
        bad.append(f"control-warning: {CONTROL_BEFORE!r} does not read warningString=null")
    nulls = tuple(e.get(NULL_KEYS_ROW, "").split(" ")[0].split(","))
    if nulls != NULL_DIR_KEYS:
        bad.append(f"null-keys: {NULL_KEYS_ROW!r} names {nulls}, pinned at {NULL_DIR_KEYS}")

    # 10. every bucket the table uses is one the roots line names
    roots = e.get("the roots, derived from IJ.getDirectory's fourteen keys", "")
    used = {b for r in rows for b in buckets_of(r)}
    for b in sorted(used):
        if b not in roots and b not in ("<relative>", "<elsewhere>"):
            bad.append(f"roots: bucket {b} is used in the table and absent from the roots line")

    # 11. the assets are the bytes they were measured as
    for name, want in DIGESTS.items():
        path = WAYFINDER / name
        if not want:
            continue
        if not path.exists():
            bad.append(f"missing: {name}")
        else:
            got = digest(path.read_text(encoding="utf-8"))
            if got != want:
                bad.append(f"digest: {name} reads {got} against {want}")

    return bad


def check(quiet: bool = False) -> int:
    bad = findings()
    if not quiet:
        print(report())
        print()
        print("  WHAT THIS CANNOT ASSERT:")
        print("    an arm ruling is a reading of one else-if chain, and 45 -> "
              f"{CROSSES} is authored -- the same admission outside_jvm.py makes about 93 -> 16.")
        print("    a row that writes SOMETIMES reads here as a row that does not: this is one "
              "run, and cell_reproducibility.py counts 18 of 424 rows that do not reproduce.")
        print("    a write by native code or a child process, which never enters java.io.")
        for line in bad:
            print(f"  FAIL  {line}")
        if not bad:
            print("  ok    census covers the reference, population pinned both ways, the manager "
                  "moved no geometry, the sample cache is idempotent")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="the population and the pins")
    ap.add_argument("--scan", metavar="TREE", help="re-derive CONJUNCTION from a v1.54p tree")
    ap.add_argument("--write-env", metavar="ENVTSV",
                    help="lift the census's own rows out of a launch's env table")
    ap.add_argument("--manifests", metavar="IJPATH",
                    help="re-derive what the install's two manifests say about samples/")
    ap.add_argument("--control", metavar="RUNTABLE",
                    help="re-derive the transparency control against a 424-row run table")
    args = ap.parse_args(argv)
    if args.control:
        got = control(pathlib.Path(args.control))
        print(f"{got['rows']} rows; {len(got['differ'])} differ from the committed half "
              f"(pinned {CONTROL_DIFFERS})")
        print(f"  {len(got['in_census'])} already in cell_reproducibility.CENSUS "
              f"(pinned {CONTROL_IN_CENSUS})")
        print(f"  {len(got['census_reproduced'])} of that census's rows REPRODUCED "
              f"(pinned {CONTROL_CENSUS_REPRODUCED}) -- churn in both directions")
        print(f"  {len(got['new'])} differ and are not in it:")
        for label in got["new"]:
            print(f"        {label!r}{'' if label in CONTROL_NEW else '   <-- NOT PINNED'}")
        ok = (len(got["differ"]) == CONTROL_DIFFERS
              and len(got["in_census"]) == CONTROL_IN_CENSUS
              and tuple(got["new"]) == CONTROL_NEW)
        print("ok   the manager moved nothing a third run would not have moved" if ok
              else "FAIL the comparison has moved; read the new list before re-pinning")
        return 0 if ok else 1
    if args.manifests:
        checks, db = manifests(pathlib.Path(args.manifests))
        print(f".checksums   {checks['lines']} lines (committed {CHECKSUMS_LINES}), "
              f"{checks['jars']} under jars/ (committed {CHECKSUMS_JARS_ENTRIES}), "
              f"{checks['samples']} under samples/ (committed {CHECKSUMS_SAMPLES_ENTRIES})")
        print(f"db.xml.gz    {db['entries']} filename= entries (committed {DB_XML_ENTRIES}), "
              f"{db['samples']} under samples/ (committed {DB_XML_SAMPLES})")
        ok = (checks["samples"] == CHECKSUMS_SAMPLES_ENTRIES
              and db["samples"] == DB_XML_SAMPLES and db["entries"] >= 9000)
        print("ok   samples/ is tracked by neither manifest" if ok
              else "FAIL samples/ has entered a manifest, or one of them was not read")
        return 0 if ok else 1
    if args.scan:
        nw, w = scan(args.scan, WRITERS)
        nd, d = scan(args.scan, DESTINATIONS)
        print(f"# scanned {nw} .java files under {args.scan}/ij (committed: {SCANNED_FILES})")
        if nw != SCANNED_FILES:
            print(f"# WARNING: file count differs from the committed {SCANNED_FILES} -- "
                  "a partial tree cannot agree with CONJUNCTION for the right reason")
        print(f"# {len(w)} classes hold a writer (committed: {WRITER_CLASSES}), "
              f"{len(d)} a fixed destination (committed: {DEST_CLASSES})")
        print("CONJUNCTION = {")
        for klass in sorted(set(w) & set(d)):
            print(f'    "{klass}": {{"writers": {w[klass]!r}, "dests": {d[klass]!r}}},')
        print("}")
        return 0
    if args.write_env:
        text = write_env(pathlib.Path(args.write_env))
        print(f"wrote {ENV} ({len(text.splitlines()) - 1} rows), digest {digest(text)}")
        return 0
    if args.check:
        return check()
    print(report())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
