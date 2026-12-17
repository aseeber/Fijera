"""What one launch hands the next (#186), derived rather than listed. Zero launches.

    .venv/Scripts/python.exe tools/interlaunch.py            # the report
    .venv/Scripts/python.exe tools/interlaunch.py --check     # the ratchets
    .venv/Scripts/python.exe tools/interlaunch.py --diff      # both preconditions, field by field
    .venv/Scripts/python.exe tools/interlaunch.py --probe     # what is still on this machine
    .venv/Scripts/python.exe tools/interlaunch.py --write     # re-derive the asset

THE QUESTION
------------
[#185](https://github.com/aseeber/PyFiji/issues/185) gave each specimen its own launch, which
removed the intra-JVM confound [#163](https://github.com/aseeber/PyFiji/issues/163) found and
installed an inter-launch one in its place: `reset()` re-establishes the precondition between
rows and nothing re-establishes it between launches, so anything that outlives a JVM carries
launch a's leavings into launch b -- one way only, because a can never see b.
[#186](https://github.com/aseeber/PyFiji/issues/186) asked which channels those are and what the
precondition owes each. `tools/unreset_channel.py` answered it for one key and said so in its own
last paragraph; this module is the population that paragraph pointed at.

THE ANSWER, AND THE FLOOR IS THE REFERENCE ITSELF
-------------------------------------------------
**The two halves already contain the two launches' whole preconditions, at row 1, before either
ran a command.** Diffing them is the measurement, it costs no launch, and it is where this module
starts:

    45 witnessed fields, 13 differ, 12 of the 13 are the specimen, and the thirteenth is
    `sysclip`.

Seven of the twelve are not asserted to be the specimen, they are **predicted from it**: the env
table records `specimen a  64x64x17 8-bit  sha256/8=249b9eb4`, and that line alone fixes `img.w`,
`img.n`, `img.bd`, `img.dims`, `img.dmax`, `clip`'s bit depth and `files`' digest in both halves.
`img.h` is the control that makes those seven worth having -- it is predicted too, the specimens
agree on it, and it is therefore absent from the diff. The remaining five are digests and
statistics of the specimen's own pixels, and each carries the line of `buildSpecimenA`/`B` that
decides it.

So **within the witness the leak population is one, and it is the key #178 already ruled**. That
is the floor. The ceiling is everything the witness cannot see, and the two disagree -- which is
the same shape `outside_jvm.py` ends on and the same argument `write_census.py` makes for keeping
both halves of a question.

THE WITNESS'S REACH IS THE LIMIT, AND IT FAILS IN TWO SHAPES
------------------------------------------------------------
A control-row diff can only find a channel the witness records **absolutely**. Two of the 45
fields are not recorded that way, and both failures are structural rather than unlucky:

  * **`prefs` is a delta.** `restorePrefs()` puts the startup snapshot back before every row and
    the column reports what moved since (`command_effects.js`, the `pdelta` branch), so it reads
    `-` at both control rows *by construction*. **A delta cannot witness the baseline it is a
    delta from.** Two launches whose `IJ_Prefs.txt` differed by a value would agree here.
  * **`props` is a count.** `props=378` in both halves; two different property sets of the same
    size read as identical. [#219](https://github.com/aseeber/PyFiji/issues/219) asked what to do
    about that and the answer is *nothing to the column* -- see the last section, which is the
    derivation that earns the word "nothing".

The env table had the same shape one level up: it recorded `196 keys snapshotted at startup` -- a
count, again. #186 added the digest beside it (`prefsDigest`, `command_effects.js`), and that costs
nothing new to read because `command_effects_join.join_env` already renders a disagreement between
the halves as `a: X | b: Y`. **The joined env table is the differ for launch-level facts and the
preferences baseline simply was not one of them.**

THE PREDICATE IS SHORT BY TWO CLAUSES
-------------------------------------
#186 states the predicate as *"survives a JVM and a row can write it"*. Measured against the six
channels below it selects three things that cannot move a cell, so it wants two more conjuncts:

    survives   the value is still there when the next JVM starts
    named      the next launch can NAME it -- a stable path, a singleton, a well-known key
    written    a row of the walk can write it, as opposed to the harness or the launcher
    differed   the two launches actually saw different values

`named` is the one nobody writes down. `javax.imageio` leaves 17 temp files per `AVI... ` and each
is a fresh `File.createTempFile` name: **even a survivor cannot be read, because nothing in the
next launch can name it.** That is a disk leak and not a channel, and it is the second reason the
row is out -- the first being that none of the recorded names is on this machine now.

`differed` is the one that decides a *tier*. A channel both launches inherit unchanged from before
either started is symmetric, and a symmetric channel cancels in the comparison the tier is. The
single-instance stub and the sample cache are both in that position, for different reasons.

THE SIX CHANNELS, AND ONLY ONE IS A HAZARD
------------------------------------------
| channel | survives | named | written | differed | verdict |
| --- | --- | --- | --- | --- | --- |
| the OS clipboard | yes | yes | yes | **yes** | the hazard; #178 owns it |
| the sample cache | yes | yes | yes | no | at a fixed point |
| `java.io.tmpdir` | no | **no** | yes | -- | not a channel, twice over |
| the instance stub | yes | yes | **no** | no | the launcher's, and symmetric |
| `IJ_Prefs.txt` | yes | yes | **no** | no | closed at the writer |
| the shared run dir | yes | yes | **no** | no | the harness's, and recorded |

**The sample cache has a fixed point, and the row's own write is the normalisation.**
`docs/wayfinder/samples-cache.tsv` snapshots the directory three times -- before the walk, straight
after the row, and at the end -- and all three are byte-identical across 36 files and 66,067,704
bytes. The `before` snapshot is the load-bearing one: the cache was already complete *before any
row ran*, so `Cache Sample Images `'s empty observable and its `invariant` tier are readings of a
warm cache rather than of a download. It writes all 36 files anyway (36 `FileOutputStream` events
in `write-census.tsv`, and their mtimes move), so the channel is idempotent in **content** and not
in metadata -- a survival test by timestamp would call this a leak and be wrong. The launch at risk
is the *first* one on a cold machine, where the row downloads 66 MB and its cell is a different
cell; that launch is named here rather than prevented, because preventing it would mean the
harness shipping a cache.

**`IJ_Prefs.txt` is closed at the writer, which is a stronger guarantee than a witness.**
`Prefs.savePreferences()` -- the only thing that writes the file -- has exactly two call sites in
the whole 1.54p tree (`ij/ImageJ.java`, `ij/plugin/ImageJ_Updater.java`) and
`Prefs.resetPreferences()` one (`ij/plugin/Options.java`). Every row that reaches one is already
`excluded()`: `Quit`, `Update ImageJ...` and `Reset... ` are `NOT RUN` in both halves, and the exit
is `Runtime.getRuntime().halt(0)`, which no shutdown hook and no quit path survives. `check()`
derives the call sites from the tree and asserts each one's row is excluded, so **un-excluding a
row opens this channel and goes red in the same commit**.

**The stub is a channel the harness does not own.** `%TEMP%\\ImageJ-<user>-<n>.stub` is a
serialized RMI reference to `net.imagej.legacy.SingleInstance$ImageJInstance`; every launch tries
to hand its arguments to whatever it points at, which is #160's connect error and #162's
measurement that an interactive Fiji never registers one. Two things make it symmetric rather than
safe: it is written by the launcher and not by any row, and the file on this desktop **predates
both halves**, so both launches read the same one. What guards the case where it would matter --
two `--run` launches, one live -- is the `fiji-session` pid lock, not this module.

**The harness's own inter-launch channel is the specimen, and it is the model for the rest.**
#185's two halves shared one run directory, so `pristine/a.tif`, `b.tif` and `o.tif` were written
by launch a and *reused* by launch b: `writeSpecimens()` skips a specimen file that already exists
and digests what it found instead. That is a channel carrying the variable under test, and it is
harmless for one reason only -- **the value it carries is recorded**, in both env tables, and the
two agree. `W` is the counter-example inside the same directory: `reset()` deletes and repopulates
it before every row, so a file one row wrote is never another's input, and the control rows agree
on `o.tif:224:ff14f723` byte for byte.

WHAT THE PRECONDITION OWES A CHANNEL
------------------------------------
Not a reset. #178 measured why for the clipboard -- the value does not hold still long enough to
be relied on -- and the general form is that there are **two** ways to make an inter-launch channel
harmless and a reset is neither of them:

    closed at the writer     nothing the walk drives can write it (IJ_Prefs.txt)
    recorded at the reader   the value is in the table, so a difference is a finding
                             (the specimens, the clipboard)

Both are cheap and neither touches the operator's machine, which is the thing #156's refusal was
about. **Where the record lives follows the channel's grain**: a channel a *row* can write is
recorded per row (`sysclip`, in `after_all`); one only a *launch* can leave is recorded once per
launch (the specimen digests and now the preferences baseline, in the env table). Putting a
launch-level value in `reset()` would run it 424 times to learn one fact.

WHETHER THIS COSTS A THIRD RE-TAKE
----------------------------------
No, and that is derived rather than hoped: the only thing #186 changed in the harness is one env
row's text, and no cell reads the env table. The committed halves therefore stand. The two rows
whose cells *are* readings of a channel keep them -- see the next section -- and the re-drive they
are waiting on is [#209](https://github.com/aseeber/PyFiji/issues/209)'s, which will fill the
baseline digest for free.

WHAT IS NOT FIXED, AND IT IS NOT FIXABLE HERE
---------------------------------------------
#186's second acceptance criterion asks that `System Clipboard` and `Copy to System` both carry a
cell that is *a reading of the specimens*. **They cannot, and the reason is a decision already
made.** `System Clipboard` has no input the harness chose; the only way to give it one is to write
a known value to the operator's clipboard, which #156 put to the human and the human refused, and
which #178 then measured as unreliable even if it were allowed. So the cell stays a reading of the
desktop, the tier stays `specimen-dependent`, and `run_order_tiers.KNOWN` is where a reader meets
that -- with `UNCONTROLLED` now a **measured** population of one rather than an assumed one, which
is this module's contribution to that ratchet. What a build ticket should assert on the four rows
carrying the key instead is [#188](https://github.com/aseeber/PyFiji/issues/188).

`Copy to System`'s cell is already a reading of the specimens on both arms -- `3cbc0a77` and
`ef51ed10`, both predicted from source by #156 before either was measured -- and #186's own table
records its launch-b pre-value as launch a's crop. **The committed half says `text:25f7407c`
there**, which is one of the three foreign writes `unreset_channel` names: the crop is what launch
b inherited at *row 1*, and by row 93 a foreign process had replaced it. The ticket's table
described the carry and labelled it the door row.

THE `props` COLUMN STAYS A SIZE, AND HERE IS WHAT PAID FOR THE WORD "STAYS"
---------------------------------------------------------------------------
[#219](https://github.com/aseeber/PyFiji/issues/219) put three options -- a digest beside the
size, a delta like `prefs`, or leave it and say why -- and made the third conditional on one
measurement: **which rows can move `ij.Prefs.props` at all?** The population is **empty**, it is
derived rather than argued, and the chain is four links (`--props` prints all of it):

1. **52 writes of a simple name `props` over the pinned tree, and 3 of them are the field.** The
   other 49 are somebody else's table, and `PROPS_RULINGS` says whose for each of the 14 files
   rather than dropping them -- the trap #219 named, and the sharp case is `ij/ImageJ.java`, which
   writes six bare `props.put` lines *inside package `ij` itself* and still means
   `System.getProperties()`. The scope column is Java's rule and not a guess: `props` is `static`
   with default access, so a simple name reaches it from nowhere but `ij/Prefs.java`, and the two
   spellings that would defeat that -- a qualified `Prefs.props`, a `import static ij.Prefs.` --
   are scanned for separately and are both empty.
2. **All 3 writes are `IJ_Props.txt` arriving.** `ij/Prefs.java:208` is the declaration, which runs
   at class initialisation; `:324` and `:352` are `Properties.load`, inside `Prefs.load` and inside
   the applet path it delegates to. There is no `put`, no `remove` and no `clear` anywhere.
3. **`Prefs.load` has three call sites and none of them is behind a row.** `ij/ImageJ.java:160` is
   the constructor. `ij/ImageJ.java:766` passes `null` for `ij`, and `:324` sits inside
   `if (ij!=null)`, so that arm reaches no write at all. `ij/IJ.java:424` is `IJ.init()` -- which
   *is* reachable from `IJ.run`, the harness's own driver -- and its four call sites every one
   carry `INIT_GUARD`, whose second conjunct the committed env tables falsify outright:
   `Menus.getCommands().size()` reads 917 in both halves, so the table was built and `init()` was
   unreachable at row 1 and at row 424.
4. **No row's class is either file.** `props_rows()` asks `PREFS_WRITERS`' narrowing of the other
   field and lands on the empty set; 422 of the reference's 424 rows dispatch to an `ij.*` class
   and the other two are the controls, so the corpus and the population are very nearly the same
   set.

And the observation agrees with the derivation, which is the part neither half can supply alone:
the column reads one value, `378`, on every row of both halves. `PROPS_CELL` pins it, so a
re-drive against a changed `IJ_Props.txt` is a finding rather than a shrug.

**The argument that lost is the digest, and it is not a weak one.** The reference's subject is a
running *Fiji*, and Fiji is bigger than the tree this derives over: its legacy layer rewrites ij1
bytecode, its `Executer.CommandListener` demonstrably runs inside every row (the `PREFS_SKIP`
comment in `command_effects.js` is that measurement), and reflection ignores the access modifier
the whole scoping proof rests on -- `staticField("ij.Prefs", "props")`, the line that *reads* the
cell, is itself the proof that a class outside package `ij` can reach the field. One `dstr()` over
the sorted table would cost a function and catch all of that.

It loses on the order of operations. A digest is a tripwire for a population nobody has measured,
and the ticket's own answer to an empty population is that the column is honest; adding apparatus
first and measuring afterwards is how a cell comes to carry a fact nobody can say the meaning of.
`measuring.md`'s rule -- *no specimen exercises the branch, so it is decoration* -- applies
straight here, and #212's refinement does not rescue it, because that one distinguishes a branch
with 200 specimens and no failing one from a branch with **none**, and this is none. What the
digest wants first is the install-side half: scan `C:/Utility/Fiji.app`'s jars for a class whose
constant pool holds both `ij/Prefs` and `props`, the way `scijava_index.index_jars` scans for the
annotation index. If that finds a candidate the digest becomes a measured need; until it does, the
honest record is the size plus this section. **The delta loses harder**: it names what moved,
which is worth paying for only where something moves, and it would inherit the baseline defect
#186 recorded for a channel that has no baseline problem.

So the column keeps its size, `command_effects.js` gains the citation and no cell moves, and the
ten `props-*` clauses below are what make the emptiness a standing measurement instead of a
paragraph. That count is checked rather than written down --
`tests/test_interlaunch.py::test_the_ten_clauses_are_what_three_documents_say_they_are` reads it
off this file and holds the two documents quoting it to the same number.
"""

from __future__ import annotations

import argparse
import csv
import functools
import pathlib
import re
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import run_order_tiers

ROOT = HERE.parent
WAYFINDER = ROOT / "docs" / "wayfinder"
ASSET = WAYFINDER / "interlaunch.tsv"
HARNESS = HERE / "command_effects.js"
TREE = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

#: The install whose samples directory is one of the channels, and the run directory #185's two
#: halves shared. Both are absent on a machine with no Fiji, and every clause reading them says so
#: rather than passing over it -- #161 measured that only 3 of 25 Fiji-side instruments reproduce
#: their table without the install.
FIJI = pathlib.Path("C:/Utility/Fiji.app")
SAMPLES_DIR = FIJI / "samples"
RUN_DIR = ROOT / "build" / "cef185b" / "cef"

#: `%TEMP%` as this process sees it, which is the same directory `java.io.tmpdir` names.
TEMP = pathlib.Path(tempfile.gettempdir())
STUB_GLOB = "ImageJ-*.stub"

#: The control row of each half: `<no command>`, whose `after_all` is the precondition and nothing
#: else. Selected **by label** rather than by index, because the row after it is also a control and
#: its snapshot is taken *after* a command ran -- a mutation pass moved the index by one and
#: nothing noticed, since the two rows happen to differ on the same field set.
CONTROL_LABEL = "<no command>"

#: The four conjuncts a channel must satisfy to be able to move a cell. #186 stated the first and
#: the third; the second and the fourth are this module's, and each is a measurement below.
CONJUNCTS = ("survives", "named", "written", "differed")

#: The one channel that satisfies all four. Pinned so that a fifth conjunct failing -- or a new
#: channel passing -- is a finding rather than a longer table.
HAZARDS = ("clipboard",)

#: The witnessed field each hazard moves. Asserted equal to `run_order_tiers.UNCONTROLLED`, whose
#: population of one was authored; this is the derivation that earns it.
HAZARD_KEYS = ("sysclip",)

#: The specimen line each half's env table carries, as a pattern. `64x64x17 8-bit  sha256/8=...`.
SPECIMEN_LINE = re.compile(r"^(\d+)x(\d+)x(\d+)\s+(\d+)-bit\s+sha256/8=([0-9a-f]{8})")

#: `Prefs.savePreferences()` and `Prefs.resetPreferences()` call sites, and the row each one is
#: reachable from. Derived by `prefs_writers()` from the pinned tree; the map from site to row is
#: the authored half, exactly as `outside_jvm.ARMS` narrows a scan.
#:
#: The rows are named by the label the reference uses, trailing space included where ij1 has one.
PREFS_WRITERS = {
    "ij/ImageJ.java": "Quit",
    "ij/plugin/ImageJ_Updater.java": "Update ImageJ...",
    "ij/plugin/Options.java": "Reset... ",
}

#: The witness `prefsDigest` installs, asserted present in the harness rather than assumed: the
#: whole ruling on `IJ_Prefs.txt` rests on the baseline being recorded from now on.
BASELINE_WITNESS = "prefsDigest(PREFS_BASE)"

#: `writeSpecimens()`'s skip. The specimens are the variable under test and launch b reused launch
#: a's files, so the line that makes that safe -- digesting what it found -- is pinned by text.
SKIP_LINE = "if (new File(p.file).exists()) { p.digest = dfile(new File(p.file)); continue; }"

#: ------------------------------------------------------------------ ij.Prefs.props (#219)
#: The mutators a `java.util.Properties` changes through. `putAll` and `loadFromXML` fire on
#: nothing in the pinned tree and are asked anyway: what this derives is an **empty** population,
#: and a population that is empty because the query was short is a different finding.
PROPS_MUTATORS = ("put", "putAll", "setProperty", "remove", "clear", "load", "loadFromXML")

#: The one file whose simple name `props` **is** `ij.Prefs.props`. Java resolves a simple name to
#: a local, a parameter or a field of the enclosing class; a `static` field with default access is
#: in scope unqualified nowhere else, and there is no inheritance path because nothing extends
#: `Prefs`. So this is a scoping *proof* rather than a heuristic -- provided both escapes below
#: stay empty, which is what the `props-escape` clause is for.
PROPS_HOME = "ij/Prefs.java"

#: Every write to `ij.Prefs.props` in the pinned tree, and what each one is. `:208` is the
#: declaration, which runs at class initialisation; the other two are `Properties.load` of
#: `IJ_Props.txt`, one in `Prefs.load` and one in the applet path `Prefs.load` delegates to.
#: **There is no third**, and that is the whole of this ticket's first half.
PROPS_WRITES = {"ij/Prefs.java": [208, 324, 352]}

#: One ruling per file that mutates something else spelled `props`, naming what the identifier is
#: there. [#212](https://github.com/aseeber/PyFiji/issues/212)'s rule: derive the population as a
#: list with a ruling per member before pinning its size, because a count cannot say that its
#: members are two different things. 49 of the 52 sites are somebody else's table and this is
#: where each one says whose. `ij/ImageJ.java` is the sharp one -- a bare `props.put` inside
#: package `ij` itself, which is the only place the scoping proof has to do any work.
PROPS_RULINGS = {
    "ij/ImageJ.java": "System.getProperties(), bound at :279 -- six `props.put` lines writing the "
                      "JVM's proxy settings, in package `ij` and still not the field",
    "ij/ImagePlus.java": "the VirtualStack's slice properties, bound at :1989",
    "ij/gui/Roi.java": "the Roi's own property table, the private field at :122",
    "ij/gui/RoiProperties.java": "a String, not a Properties at all: `roi.getProperties()` at :416",
    "ij/io/FileOpener.java": "the TIFF description string's table, bound at :395 and again at :612",
    "ij/io/RoiDecoder.java": "a String at :227 and :374 and a char[] at :536; none is a Properties",
    "ij/macro/Functions.java": "three of them and none is ours: the macro `List.*` table (the "
                               "field at :47), System.getProperties() (:4919), and a Properties "
                               "parameter (:8284)",
    "ij/plugin/FITS_Writer.java": "the image's own properties, bound at :226 and :236",
    "ij/plugin/FileInfoVirtualStack.java": "the description string's table, bound at :119",
    "ij/plugin/FolderOpener.java": "the VirtualStack's slice properties, bound at :396",
    "ij/plugin/ImageInfo.java": "a String[], not a Properties: `getPropertiesAsArray()` at :538",
    "ij/plugin/JavaProperties.java": "System.getProperties(), bound at :184",
    "ij/plugin/ProxySettings.java": "System.getProperties(), the private field at :14",
    "ij/plugin/StackWriter.java": "the image's own properties, bound at :132",
}

#: Every call site of `Prefs.load`, with the ruling that keeps it away from a row. Derived by
#: `props_loaders()`; the map from site to reason is the authored half, exactly as `PREFS_WRITERS`
#: above narrows a scan. Only the first two can reach `:324` at all -- `:766` passes `null` for
#: `ij`, and `:324` is inside `if (ij!=null)`.
PROPS_LOADERS = {
    "ij/ImageJ.java:160": "the ImageJ constructor, which finishes before the first row",
    "ij/ImageJ.java:766": "`batchMode && noGUI`, and it passes null for `ij`, so the branch "
                          "holding the load is not entered",
    "ij/IJ.java:424": "IJ.init(), whose four call sites all carry INIT_GUARD",
}

#: The guard every `IJ.init()` call site carries, pinned by text. `IJ.run` is how the harness
#: drives a row, and this line is the reason driving one cannot re-enter `Prefs.load`.
INIT_GUARD = "if (ij==null && Menus.getCommands()==null)"

#: The env row that falsifies `INIT_GUARD` for every row of both halves -- read off the committed
#: reference rather than argued. A launch that answers a size here had a command table, so the
#: guard's second conjunct was false at row 1 and at row 424.
COMMANDS_ROW = "Menus.getCommands().size()"

#: The citation the `props` column costs, asserted present in the harness rather than assumed --
#: the same move `BASELINE_WITNESS` makes below. A ruling nothing checks is what #219 was raised
#: about, and a comment saying *why this is a size* is the only thing standing between the next
#: reader and re-deriving all of it.
PROPS_WITNESS = "tools/interlaunch.py --props"

#: What the `props` column reads on every row of both halves. Pinned because the derivation says
#: no row can move it and this is the observation that none did: the two check each other, and
#: either alone is weaker. It moves on a re-drive against an install with a different
#: `IJ_Props.txt`, which is a finding and not noise.
PROPS_CELL = "378"

#: What the machine still holds, measured 2026-08-23 with every launch in the reference long dead.
#: `samples` is the survival of a channel; `temp` is the survival of one that is not a channel, and
#: 0 is the claim rather than a tidiness figure.
PROBED = {"samples_files": 36, "samples_bytes": 66067704, "temp_present": 0}

COLUMNS = ("channel", "what", "named_by", "writer", "witness", "survives", "named", "written",
           "differed", "verdict", "how")


# ---------------------------------------------------------------- the halves
def _read_half(path: pathlib.Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


@functools.lru_cache(maxsize=8)
def _committed_half(name: str) -> tuple[dict[str, str], ...]:
    return tuple(_read_half(WAYFINDER / f"command-effects.{name}.tsv"))


def half(name: str, base: pathlib.Path | None = None) -> list[dict[str, str]]:
    # only the committed halves are cached; a caller's own `base` is always read fresh
    if base is None:
        return [dict(r) for r in _committed_half(name)]
    return _read_half(base / f"command-effects.{name}.tsv")


def fields(cell: str) -> dict[str, str]:
    """An `after_all` cell as `{field: value}`. `afterSide` over every field, so nothing is
    missing because it did not move -- which is the whole reason a control row can be diffed."""
    out: dict[str, str] = {}
    for part in cell.split("; "):
        key, sep, value = part.partition("=")
        if sep:
            out[key.strip()] = value
    return out


def control_row(name: str, base: pathlib.Path | None = None) -> dict[str, str]:
    """The `<no command>` row of one half, found by its label and asserted unique."""
    rows = [r for r in half(name, base) if r["label"] == CONTROL_LABEL]
    if len(rows) != 1:
        raise ValueError(f"half {name} has {len(rows)} rows labelled {CONTROL_LABEL!r}; the precondition is whichever one of "
                         f"them ran no command, so there must be exactly one")
    row = rows[0]
    # Both control rows read `outcome=CONTROL`, so the outcome cannot tell them apart. What can is
    # that this one moved nothing: the other control sends an unrecognised command, which opens the
    # Log window and throws, and its snapshot is therefore taken after something happened.
    if row["outcome"] != "CONTROL" or row["obs"] not in ("", "-") or row["changed"]:
        raise ValueError(f"half {name}'s {CONTROL_LABEL!r} row reads outcome={row['outcome']!r} obs={row['obs']!r} changed={row['changed']!r}; a row that moved "
                         f"something is not a precondition")
    return row


def precondition(name: str, base: pathlib.Path | None = None) -> dict[str, str]:
    """One launch's precondition: the control row's `after_all`, before any command ran."""
    return fields(control_row(name, base)["after_all"])


def control_diff(base: pathlib.Path | None = None) -> dict[str, tuple[str, str]]:
    """Every field on which the two launches' preconditions disagree. 13 of 45."""
    a, b = precondition("a", base), precondition("b", base)
    return {k: (a.get(k, ""), b.get(k, "")) for k in sorted(set(a) | set(b))
            if a.get(k) != b.get(k)}


def env(name: str, base: pathlib.Path | None = None) -> dict[str, str]:
    path = (base or WAYFINDER) / (f"command-effects-env.{name}.tsv")
    with path.open(encoding="utf-8", newline="") as fh:
        return {r["what"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def specimen(name: str, base: pathlib.Path | None = None) -> dict[str, object]:
    """The specimen this launch drove, off its own env table's one line about it."""
    row = env(name, base)[f"specimen {name}"]
    m = SPECIMEN_LINE.match(row)
    if m is None:
        raise ValueError(f"env table's {name!r} line is not a specimen: {row!r}")
    w, h, n, bd, digest = m.groups()
    return {"w": int(w), "h": int(h), "n": int(n), "bd": int(bd), "digest": digest}


def predictions(name: str, base: pathlib.Path | None = None) -> dict[str, str]:
    """The control-row values the env table's specimen line alone fixes, exactly.

    Six of them, five in the diff. `img.h` is the sixth and is the control: it is predicted the
    same way, the specimens agree on it, and so it must be ABSENT from the diff. A prediction that
    only ever lands on fields that differ cannot tell a derivation from a coincidence.
    """
    s = specimen(name, base)
    bd, n = int(s["bd"]), int(s["n"])
    return {
        "img.w": str(s["w"]),
        "img.h": str(s["h"]),
        "img.n": str(n),
        "img.bd": str(bd),
        "img.dims": f"1,{n},1",
        "img.dmax": str(2 ** bd - 1),
    }


def predicted(name: str, base: pathlib.Path | None = None) -> dict[str, tuple[str, str, bool]]:
    """Each prediction against the control row: (expected, actual, holds).

    Eight fields: the six exact ones, plus two the specimen line fixes only in part -- the 16x16
    crop carries the specimen's bit depth and nothing else of it, and `files` carries the specimen
    file's own digest because `reset()` copies `SPEC[which].file` to `W/s.tif`.
    """
    got = precondition(name, base)
    s = specimen(name, base)
    out: dict[str, tuple[str, str, bool]] = {}
    for key, want in predictions(name, base).items():
        actual = got.get(key, "")
        out[key] = (want, actual, actual == want)
    clip, prefix = got.get("clip", ""), f"16x16:{int(s['bd'])}:"
    out["clip"] = (prefix + "...", clip, clip.startswith(prefix))
    files, suffix = got.get("files", ""), f":{s['digest']}"
    out["files"] = ("s.tif:*" + suffix, files, "s.tif:" in files and files.endswith(suffix))
    return out


#: One ruling per field the two preconditions disagree on: what makes it differ, and the thing
#: that decides. `predicted` means the env table's specimen line alone fixes the value and
#: `check()` asserts the equality; `source` means it is a digest or a statistic of the specimen's
#: own pixels, with the line that produces it. `channel` is the answer to #186.
RULING = {
    "img.w": ("the specimen, predicted", "64 against 96, off the env table's specimen line"),
    "img.n": ("the specimen, predicted", "17 slices against 16"),
    "img.bd": ("the specimen, predicted", "8-bit against 16-bit"),
    "img.dims": ("the specimen, predicted", "`1,n,1` for the specimen's own slice count"),
    "img.dmax": ("the specimen, predicted", "2**bd - 1: 255 against 65535"),
    "clip": ("the specimen, predicted", "the 16x16 crop carries the specimen's bit depth"),
    "files": ("the specimen, predicted",
              "`reset()` copies SPEC[which].file to W/s.tif, so the digest is the env table's"),
    "img.px": ("the specimen, from source",
               "the pixels themselves -- buildSpecimenA fills 8-bit ramps, buildSpecimenB fills "
               "61000..62999 on slice 1"),
    "img.labels": ("the specimen, from source", "slice labels A1..A17 against B1..B16"),
    "img.thr": ("the specimen, from source",
                "the threshold is set from the specimen's own value range: 51-199 against "
                "61259-62009"),
    "img.dmin": ("the specimen, from source",
                 "buildSpecimenB calls setDisplayRange(60000, 65535); specimen a's floor is 0"),
    "img.win": ("the specimen, from source",
                "the window's size follows the image's through ij1's own initial magnification, "
                "which this repo does not re-implement"),
    "sysclip": ("a channel", "the OS clipboard -- the one field neither specimen explains, and "
                             "#178's whole subject (tools/unreset_channel.py)"),
}


# ---------------------------------------------------------------- the machine
def probe() -> dict[str, object]:
    """What is still on this machine. Every JVM in the reference is dead, so a file that is here
    outlived one -- which is the survival test, and it costs nothing."""
    out: dict[str, object] = {}
    if SAMPLES_DIR.is_dir():
        files = sorted(p for p in SAMPLES_DIR.iterdir() if p.is_file())
        out["samples_files"] = len(files)
        out["samples_bytes"] = sum(p.stat().st_size for p in files)
    out["temp_names"] = temp_names()
    out["temp_present"] = sorted(n for n in temp_names() if (TEMP / n).exists())
    out["stubs"] = sorted(p.name for p in TEMP.glob(STUB_GLOB))
    return out


def temp_names() -> list[str]:
    """The temp files the write census recorded by name, out of its own `destinations` column.

    The census truncates a long list, so this is the six `AVI... ` names and the two
    `Copy to System` names rather than all 19 -- named files are what a survival test needs and a
    count would not do."""
    path = WAYFINDER / "write-census.tsv"
    names: list[str] = []
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            cell = row["destinations"]
            if not cell.startswith("<temp>="):
                continue
            body = cell.split(":", 1)[1]
            names += [n for n in body.split(",") if n.endswith(".tmp")]
    return sorted(set(names))


def samples_snapshots() -> list[dict[str, str]]:
    path = WAYFINDER / "samples-cache.tsv"
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def cache_is_terminal() -> tuple[bool, str]:
    """Whether the sample cache was already at its fixed point before the walk.

    Three snapshots -- before the walk, straight after the row, at the end -- and if all three
    agree on every file's name, length and digest then the row's write returned the directory to
    the value it already had. That is what makes the channel symmetric between launches: not luck,
    a fixed point.
    """
    rows = samples_snapshots()
    when = {r["when"]: r for r in rows}
    if set(when) != {"before", "after", "end"}:
        return False, f"samples-cache.tsv has snapshots {sorted(when)}, not before/after/end"
    keys = ("files", "bytes", "cache")
    first = tuple(when["before"][k] for k in keys)
    for stage in ("after", "end"):
        if tuple(when[stage][k] for k in keys) != first:
            return False, f"the {stage!r} snapshot differs from `before`"
    return True, f"all three snapshots identical: {when['before']['files']} files, {when['before']['bytes']} bytes"


def prefs_writers() -> dict[str, list[int]]:
    """Every call site of the two methods that write `IJ_Prefs.txt`, out of the pinned tree.

    `Prefs.savePreferences()` writes the file and `Prefs.resetPreferences()` arms its deletion.
    Derived rather than listed, so a third call site appearing in a future ij1 is a finding.
    """
    out: dict[str, list[int]] = {}
    if not TREE.exists():
        return out
    pattern = re.compile(r"Prefs\s*\.\s*(?:save|reset)Preferences\s*\(\s*\)")
    for path, lines in _java_lines():
        hits = [i for i, line in enumerate(lines, 1) if pattern.search(line)]
        if hits:
            rel = "ij/" + path.relative_to(TREE).as_posix()
            out[rel] = hits
    return out


# ------------------------------------------------------------- ij.Prefs.props (#219)
#: A simple name `props` being written: through one of the mutators, or by assignment (which is
#: also how a declaration with an initialiser reads). The lookbehind drops `imp.props` and
#: `myprops`, and dropping a **qualified** `x.props` is deliberate rather than convenient -- the
#: qualified spelling of this field is `Prefs.props`, and `props_escapes()` is the scan for it, so
#: the two together read every form. `=(?!=)` keeps `props ==` and `props !=` out.
_PROPS_WRITE = re.compile(rf"(?<![.\w$])props\s*(?:\.\s*(?:{'|'.join(PROPS_MUTATORS)})\s*\(|=(?!=))")

#: The two ways a class that is not `ij/Prefs.java` could name the field despite the scoping
#: proof: spell it out, or import it. Both scanned over the whole tree, both expected empty.
_PROPS_QUALIFIED = re.compile(r"\bPrefs\s*\.\s*props\b")
_PROPS_IMPORT = re.compile(r"^\s*import\s+static\s+ij\s*\.\s*Prefs\s*\.")


def _tree_lines(path: pathlib.Path) -> list[str]:
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


#: The vendored tree is immutable, so its lines are read once. Any other `TREE`, or a patched
#: `_tree_lines`, takes the live path below and is never served from this cache.
_DEFAULT_TREE = TREE
_DEFAULT_TREE_LINES = _tree_lines


def _vendored() -> bool:
    return TREE == _DEFAULT_TREE and _tree_lines is _DEFAULT_TREE_LINES


@functools.lru_cache(maxsize=1)
def _vendored_java_lines() -> tuple[tuple[pathlib.Path, tuple[str, ...]], ...]:
    return tuple((p, tuple(_DEFAULT_TREE_LINES(p))) for p in sorted(_DEFAULT_TREE.rglob("*.java")))


def _java_lines():
    """`(path, lines)` for every `.java` file under `TREE`, sorted."""
    if _vendored():
        return _vendored_java_lines()
    return [(p, _tree_lines(p)) for p in sorted(TREE.rglob("*.java"))]


def _file_lines(path: pathlib.Path):
    if _vendored():
        for p, lines in _vendored_java_lines():
            if p == path:
                return lines
    return _tree_lines(path)


def props_sites() -> list[dict[str, object]]:
    """Every site in the pinned tree that writes a simple name `props`, with whose table it is.

    `scope` is derived, not authored: a site is `ij.Prefs.props` exactly when it is in
    `PROPS_HOME`, because the field is `static` with default access and a simple name reaches such
    a field from nowhere else. Everything else is `foreign` and owes a `PROPS_RULINGS` entry --
    named rather than silently dropped, which is the difference between a derivation and a grep
    somebody tuned until it returned what they expected.
    """
    out: list[dict[str, object]] = []
    if not TREE.exists():
        return out
    for path, lines in _java_lines():
        rel = "ij/" + path.relative_to(TREE).as_posix()
        for n, line in enumerate(lines, 1):
            if _PROPS_WRITE.search(line):
                # equivalent mutant: `PROPS_HOME in rel` reads the same over any tree, because a
                # path can contain `ij/Prefs.java` only by being it -- every rel ends in the file
                # name and no directory is called that. Recorded rather than fixtured, since no
                # input distinguishes them (#157's rule).
                out.append({"file": rel, "line": n, "text": line.strip(),
                            "scope": "ij.Prefs.props" if rel == PROPS_HOME else "foreign"})
    return out


def props_writes() -> dict[str, list[int]]:
    """The `ij.Prefs.props` writes alone, in `prefs_writers()`'s shape."""
    out: dict[str, list[int]] = {}
    for site in props_sites():
        if site["scope"] == "ij.Prefs.props":
            out.setdefault(str(site["file"]), []).append(int(site["line"]))
    return out


def props_escapes() -> dict[str, list[str]]:
    """The two spellings that would defeat the scoping proof, wherever they appear.

    A qualified `Prefs.props` outside `PROPS_HOME` reaches the field from any class in package
    `ij`; a static import reaches it from anywhere. Both are empty in 1.54p, and that emptiness is
    load-bearing -- without it `props_sites()`' `scope` column would be a guess.
    """
    out: dict[str, list[str]] = {"qualified": [], "static-import": []}
    if not TREE.exists():
        return out
    for path, lines in _java_lines():
        rel = "ij/" + path.relative_to(TREE).as_posix()
        for n, line in enumerate(lines, 1):
            if rel != PROPS_HOME and _PROPS_QUALIFIED.search(line):
                out["qualified"].append(f"{rel}:{n}")
            if _PROPS_IMPORT.search(line):
                out["static-import"].append(f"{rel}:{n}")
    return out


def props_loaders() -> list[str]:
    """Every `Prefs.load(...)` call site in the tree, as `file:line`.

    The two writes at `PROPS_HOME:324` and `:352` are both inside `Prefs.load`, so the reachability
    question is this list and nothing else: a row that cannot call `Prefs.load` cannot move the
    table.
    """
    out: list[str] = []
    if not TREE.exists():
        return out
    pattern = re.compile(r"\bPrefs\s*\.\s*load\s*\(")
    for path, lines in _java_lines():
        rel = "ij/" + path.relative_to(TREE).as_posix()
        for n, line in enumerate(lines, 1):
            if pattern.search(line):
                out.append(f"{rel}:{n}")
    return out


def init_guards() -> list[tuple[int, bool]]:
    """Every `init()` call site in `ij/IJ.java`, and whether the line above it is `INIT_GUARD`.

    `IJ.run` is the harness's driver, and `init()` is the only way a *row* gets anywhere near
    `Prefs.load`. Each call site is guarded; this reads the guard rather than repeating it.
    """
    path = TREE / "IJ.java"
    if not path.exists():
        return []
    lines = _file_lines(path)
    out: list[tuple[int, bool]] = []
    for n, line in enumerate(lines, 1):
        if re.search(r"(?<![.\w])init\s*\(\s*\)\s*;", line):
            prev = lines[n - 2].strip() if n >= 2 else ""
            out.append((n, prev == INIT_GUARD))
    return out


def _positive(value: str | None) -> bool:
    """Whether an env cell reads a count above zero. A missing row and a `0` say the same thing
    here -- that nothing recorded a command table -- and both have to fire the same clause."""
    try:
        return int(str(value).strip()) > 0
    except (TypeError, ValueError):
        return False


def klass_file(klass: str) -> str:
    """A row's `klass` column as a path into the pinned tree. `-` for the control rows."""
    return "" if not klass or klass == "-" else klass.replace(".", "/") + ".java"


def props_rows(base: pathlib.Path | None = None) -> list[str]:
    """The rows whose own class holds a `Prefs.load` call site. Empty, and derived to be.

    This is `PREFS_WRITERS`' narrowing asked of the other field: `prefs_writers()` finds three
    files and three rows reach them; `props_loaders()` finds two files and **no row's class is
    either of them**, so the population the ticket asked for is empty before reachability inside a
    row is even a question.
    """
    files = {site.rsplit(":", 1)[0] for site in props_loaders()}
    out: set[str] = set()
    for name in ("a", "b"):
        for row in half(name, base):
            if klass_file(row["klass"]) in files:
                out.add(row["label"])
    return sorted(out)


def props_cells(base: pathlib.Path | None = None) -> dict[str, list[str]]:
    """`{half: the distinct `props` values its rows read}`. The observation half of the answer.

    The derivation says no row can move the table. This says none did, 840 times, and it is the
    only part of the argument that is a measurement of the running install rather than of its
    source.
    """
    out: dict[str, list[str]] = {}
    for name in ("a", "b"):
        seen = {v for row in half(name, base)
                for v in [fields(row["after_all"]).get("props")] if v is not None}
        out[name] = sorted(seen)
    return out


def excluded_rows(base: pathlib.Path | None = None) -> set[str]:
    """The labels the reference refused to drive, off both halves rather than off the env prose."""
    out: set[str] = set()
    for name in ("a", "b"):
        out |= {r["label"] for r in half(name, base) if r["outcome"] == "NOT RUN"}
    return out


def specimens_agree(base: pathlib.Path | None = None) -> tuple[bool, str]:
    """Whether the two halves' env tables record the same specimen digests.

    They shared a run directory, so launch b did not rebuild the specimens -- `writeSpecimens()`
    skipped both files and digested what launch a had left. This equality is the entire reason
    that reuse is harmless, and it is why the whole ruling is *record the value* rather than
    *prevent the sharing*.
    """
    a, b = env("a", base), env("b", base)
    rows = ["specimen a", "specimen b"]
    bad = [r for r in rows if a.get(r) != b.get(r)]
    if bad:
        return False, f"the halves' env tables disagree on {bad}"
    return True, "; ".join(f"{r} = {a[r]}" for r in rows)


# ---------------------------------------------------------------- the channels
def channels() -> list[dict[str, str]]:
    """One row per channel that could carry a value from one launch into the next.

    The conjuncts are measured where a measurement exists and cited where the deciding fact is a
    line of source. The verdict is *derived* from the conjuncts -- a channel is a hazard exactly
    when it fails none of them -- so a row cannot be talked out of being one.
    """
    diff = control_diff()
    terminal, terminal_how = cache_is_terminal()
    agree, agree_how = specimens_agree()
    got = probe()
    writers = prefs_writers()
    excluded = excluded_rows()
    unexcluded = sorted(row for path, row in PREFS_WRITERS.items()
                        if path in writers and row not in excluded)

    rows = [
        {
            "channel": "clipboard",
            "what": "the Windows system clipboard",
            "named_by": "the one system clipboard; there is nothing to name",
            "writer": "a row: Edit > Copy to System reaches the clipboard door",
            "witness": "absolute: `sysclip`, on every snapshotting row of both halves",
            "survives": "yes", "named": "yes", "written": "yes",
            "differed": "yes" if "sysclip" in diff else "no",
            "how": f"the control rows read {diff.get('sysclip', ('-', '-'))[0]} against {diff.get('sysclip', ('-', '-'))[1]}, before either launch ran a command",
        },
        {
            "channel": "samples",
            "what": 'IJ.getDirectory("imagej")+samples, written by Cache Sample Images ',
            "named_by": "URLOpener.getSampleImageNames(), a fixed list of 36",
            "writer": "a row: 36 FileOutputStream events in write-census.tsv",
            "witness": "none: the `files` key lists W and nothing else",
            "survives": "yes", "named": "yes", "written": "yes",
            "differed": "no" if terminal else "yes",
            "how": f"{terminal_how} -- and the `before` snapshot is taken before the walk, so the row's own "
                   f"write returns the directory to the value it already had. Content idempotent, "
                   f"mtime not. {_live_samples(got)}",
        },
        {
            "channel": "temp",
            "what": "java.io.tmpdir: imageio*.tmp left by AVI...  and Copy to System",
            "named_by": "nothing -- File.createTempFile picks a fresh name per call",
            "writer": "a row, through javax.imageio rather than through ij1",
            "witness": "none",
            "survives": "no", "named": "no", "written": "yes",
            "differed": "n/a",
            "how": f"{len(got.get('temp_present', []))} of the {len(got.get('temp_names', []))} names the census records are on this machine now; and a survivor "
                   f"could not be read anyway, because nothing in the next launch can name it",
        },
        {
            "channel": "stub",
            "what": "%TEMP%/ImageJ-<user>-<n>.stub, an RMI reference to "
                    "net.imagej.legacy.SingleInstance$ImageJInstance",
            "named_by": "the launcher, from the user name and a counter",
            "writer": "the launcher, not a row",
            "witness": "none",
            "survives": "yes", "named": "yes", "written": "no",
            "differed": "no",
            "how": f"{_live_stub(got)}; every launch tries to hand its arguments to whatever it points at (#160's "
                   f"connect error, #162's measurement that an interactive Fiji registers none), "
                   f"and the file predates both halves, so both read the same one. The pair that "
                   f"would matter is serialised by the fiji-session pid lock. {_stub_age(got)}",
        },
        {
            "channel": "prefs",
            "what": "IJ_Prefs.txt, the file the whole precondition is a delta from",
            "named_by": "Prefs.getPrefsDir(), which a working directory can choose (#149)",
            "writer": "no row: Prefs.savePreferences has two call sites and "
                      "Prefs.resetPreferences one, and every row reaching them is excluded",
            "witness": "delta only (`prefs` reports what moved), plus a count in the env table -- "
                       "and a digest beside it since #186",
            "survives": "yes", "named": "yes", "written": "no",
            "differed": "no",
            "how": f"{_live_writers(writers)}; the rows are {sorted(PREFS_WRITERS.values())} and all of them are NOT RUN in both halves{('' if not unexcluded else f' EXCEPT {unexcluded}')}; the exit is "
                   f"halt(0), which no quit path survives",
        },
        {
            "channel": "rundir",
            "what": "the run directory #185's two halves shared: pristine/{a,b,o}.tif and the log",
            "named_by": "PYFIJI_RUN_DIR, the same value in both env tables",
            "writer": "the harness, not a row: writeSpecimens() skips a file that exists",
            "witness": "absolute, in the env table: each specimen's dimensions and digest",
            "survives": "yes", "named": "yes", "written": "no",
            "differed": "no" if agree else "yes",
            "how": f"{agree_how}. W is the counter-example in the same directory: reset() deletes and "
                   f"repopulates it before every row, and the control rows agree on "
                   f"o.tif:224:ff14f723",
        },
    ]
    for row in rows:
        hazard = all(row[c] == "yes" for c in CONJUNCTS)
        row["verdict"] = ("HAZARD" if hazard else "not a hazard: fails " +
                          ", ".join(c for c in CONJUNCTS if row[c] not in ("yes",)))
    return rows


def _live_samples(got: dict[str, object]) -> str:
    if "samples_files" not in got:
        return "the install is absent, so the survival half is not measured here"
    return (f"{got['samples_files']} files and {got['samples_bytes']} bytes are on disk now, with every JVM that wrote them dead")


def _live_stub(got: dict[str, object]) -> str:
    stubs = got.get("stubs") or []
    return f"{len(stubs)} stub(s) in %TEMP% now" if stubs else "no stub in %TEMP% now"


def _stub_age(got: dict[str, object]) -> str:
    stubs = got.get("stubs") or []
    table = RUN_DIR / "command-effects-env.a.tsv"
    if not stubs or not table.exists():
        return ""
    newest = max((TEMP / n).stat().st_mtime for n in stubs)
    return (f"the newest stub is {('OLDER than' if newest < table.stat().st_mtime else 'NEWER than')} the a-half's env table")


def hazards() -> list[str]:
    return [r["channel"] for r in channels() if r["verdict"] == "HAZARD"]


# ---------------------------------------------------------------- the asset
def table() -> list[dict[str, str]]:
    return [{c: r[c] for c in COLUMNS} for r in channels()]


def write() -> pathlib.Path:
    with ASSET.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(COLUMNS), delimiter="\t", lineterminator="\n")
        w.writeheader()
        for row in table():
            w.writerow(row)
    return ASSET


def committed() -> list[dict[str, str]]:
    with ASSET.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


# ---------------------------------------------------------------- the ratchets
def findings() -> list[str]:
    """Every clause's complaint, tagged, so a test can assert *which* one fired.

    `docs/agents/testing-instruments.md`: a test asserting a non-zero exit cannot tell one clause
    from another, so each string opens with its own tag and each tag has a test that plants a
    fault only it catches.
    """
    bad: list[str] = []

    # 1. the floor: the diff itself, and a ruling for every field in it
    diff = control_diff()
    if set(diff) != set(RULING):
        unruled = sorted(set(diff) - set(RULING))
        spare = sorted(set(RULING) - set(diff))
        if unruled:
            bad.append(f"unruled: the two preconditions now differ on {unruled}, which RULING "
                       f"does not explain -- a field entering this diff is a channel until "
                       f"something says otherwise")
        if spare:
            bad.append(f"spare: RULING explains {spare}, on which the preconditions now agree; "
                       f"a ruling whose field stopped differing is a claim about nothing")
    channel_fields = sorted(k for k, (kind, _) in RULING.items() if kind == "a channel")
    if channel_fields != sorted(HAZARD_KEYS):
        bad.append(f"keys: RULING calls {channel_fields} a channel and HAZARD_KEYS pins "
                   f"{sorted(HAZARD_KEYS)}")

    # 2. the seven predictions, plus `img.h` as the control that keeps them honest
    for name in ("a", "b"):
        for key, (want, actual, holds) in sorted(predicted(name).items()):
            if not holds:
                bad.append(f"predicted: half {name}'s {key} reads {actual!r} and the env table's "
                           f"specimen line predicts {want!r}, so this field is no longer a "
                           f"reading of the specimen")
    if "img.h" in diff:
        bad.append("control: `img.h` is predicted from the specimen line and the specimens agree "
                   "on it, so it must be absent from the diff; it is in it")

    # 3. the derived verdicts
    got = hazards()
    if got != list(HAZARDS):
        bad.append(f"hazards: {got} fail none of the four conjuncts and HAZARDS pins "
                   f"{list(HAZARDS)}")
    for row in channels():
        for c in CONJUNCTS:
            if row[c] not in ("yes", "no", "n/a"):
                bad.append(f"conjunct: {row['channel']!r} reads {c}={row[c]!r}, outside the "
                           f"vocabulary")

    # 4. the cross-module contract: `UNCONTROLLED` was authored, this derives it
    if set(run_order_tiers.UNCONTROLLED) != set(HAZARD_KEYS):
        bad.append(f"uncontrolled: run_order_tiers.UNCONTROLLED is "
                   f"{sorted(run_order_tiers.UNCONTROLLED)} and the derived hazard keys are "
                   f"{sorted(HAZARD_KEYS)}; one of the two is wrong and neither may drift alone")

    # 5. the sample cache's fixed point, which is what makes it symmetric
    terminal, how = cache_is_terminal()
    if not terminal:
        bad.append(f"terminal: the sample cache is no longer at a fixed point -- {how}. Cache "
                   f"Sample Images 's empty observable and invariant tier were readings of a "
                   f"warm cache, so both need re-measuring")

    # 6. the preferences channel, closed at the writer and asserted so
    writers = prefs_writers()
    if not TREE.exists():
        # unfireable: a NOTE, and `hard` below keeps it out of the exit code. Every test that
        # reaches findings() runs where the tree is present, which is where the clause matters.
        bad.append(f"NOTE no ij1 source at {TREE.relative_to(ROOT).as_posix()}; the preferences "
                   f"writers are not derived on this machine")
    else:
        if set(writers) != set(PREFS_WRITERS):
            bad.append(f"writers: the tree's Prefs.save/resetPreferences call sites are "
                       f"{sorted(writers)} and PREFS_WRITERS names {sorted(PREFS_WRITERS)}")
        excluded = excluded_rows()
        for path, row in sorted(PREFS_WRITERS.items()):
            if path in writers and row not in excluded:
                bad.append(f"not-excluded: {row!r} reaches {path}, which writes IJ_Prefs.txt, and "
                           f"the reference no longer excludes it -- the preferences channel is "
                           f"open and this module's ruling on it is void")
    if BASELINE_WITNESS not in HARNESS.read_text(encoding="utf-8"):
        bad.append(f"baseline: {HARNESS.name} no longer records the preferences baseline's value "
                   f"({BASELINE_WITNESS} is gone), so the env table is back to a count and the "
                   f"channel is unwitnessed again")
    if SKIP_LINE not in HARNESS.read_text(encoding="utf-8"):
        bad.append(f"skip: {HARNESS.name} no longer digests a specimen file it found rather than "
                   f"rebuilding it, so the run directory's reuse is no longer recorded")

    # 7. `ij.Prefs.props`: the column is a size, and the population that could move it is empty
    if TREE.exists():
        if props_writes() != PROPS_WRITES:
            bad.append(f"props-sites: the tree writes ij.Prefs.props at {props_writes()} and "
                       f"PROPS_WRITES pins {PROPS_WRITES}; a write outside Prefs.load is a row's "
                       f"way in and the size column's ruling is void")
        foreign = {str(s["file"]) for s in props_sites() if s["scope"] == "foreign"}
        unruled = sorted(foreign - set(PROPS_RULINGS))
        if unruled:
            bad.append(f"props-unruled: {unruled} write something spelled `props` and no ruling "
                       f"says whose table it is; an unruled member is a reading nobody has done")
        spare = sorted(set(PROPS_RULINGS) - foreign)
        if spare:
            bad.append(f"props-spare: PROPS_RULINGS rules {spare}, which write no `props` now; a "
                       f"ruling about a line nobody can find is worse than none")
        escapes = {k: v for k, v in props_escapes().items() if v}
        if escapes:
            bad.append(f"props-escape: {escapes} -- a class outside {PROPS_HOME} can now name the "
                       f"field, so `scope` in props_sites() is a guess rather than Java's rule")
        if props_loaders() != sorted(PROPS_LOADERS):
            bad.append(f"props-loaders: Prefs.load is called at {props_loaders()} and "
                       f"PROPS_LOADERS rules {sorted(PROPS_LOADERS)}; an unruled call site is a "
                       f"path to the two writes")
        unguarded = [n for n, ok in init_guards() if not ok]
        if unguarded or not init_guards():
            bad.append(f"props-guard: IJ.java calls init() at {unguarded or 'nowhere'} without "
                       f"{INIT_GUARD!r} above it, so IJ.run can re-enter Prefs.load with a live "
                       f"instance and a row can reach the table")
        reaching = props_rows()
        if reaching:
            bad.append(f"props-row: {reaching} dispatch to a class that calls Prefs.load, so the "
                       f"population #219 measured empty is not empty and the size column has to "
                       f"be re-argued from a digest")
    else:
        # unfireable: a NOTE, and `hard` keeps it out of the exit code, like the writers clause
        # above. Every test that reaches findings() runs where the tree is present.
        bad.append(f"NOTE no ij1 source at {TREE.relative_to(ROOT).as_posix()}; the ij.Prefs.props "
                   f"population is not derived on this machine")
    blind = sorted(n for n in ("a", "b") if not _positive(env(n).get(COMMANDS_ROW)))
    if blind:
        bad.append(f"props-commands: half(s) {blind} record no {COMMANDS_ROW}, so nothing says "
                   f"their launches had a command table -- and that is what falsifies INIT_GUARD "
                   f"for every row")
    if PROPS_WITNESS not in HARNESS.read_text(encoding="utf-8"):
        bad.append(f"props-witness: {HARNESS.name} no longer cites {PROPS_WITNESS} beside the "
                   f"`props` column, so the one line #219 cost is gone and the column is back to "
                   f"being a size nobody ruled")
    cells = props_cells()
    off = {n: v for n, v in cells.items() if v != [PROPS_CELL]}
    if off:
        bad.append(f"props-cell: the `props` column reads {off} and the derivation says no row can "
                   f"move it; either the install's IJ_Props.txt changed under a re-drive or the "
                   f"derivation is wrong, and the two are told apart by re-running --props")

    # 8. the machine, where it is here to be asked
    if SAMPLES_DIR.is_dir():
        live = probe()
        for key in ("samples_files", "samples_bytes"):
            if live[key] != PROBED[key]:
                bad.append(f"samples: the install holds {key}={live[key]} and the census "
                           f"recorded {PROBED[key]}; the channel's fixed point moved")
    else:
        # unfireable: a NOTE. #161 measured that a Fiji-side reading without the install is not a
        # reading, so the absence is stated rather than passed over.
        bad.append(f"NOTE no install at {FIJI}; the samples channel's survival is not measured")
    present = probe()["temp_present"]
    if present:
        bad.append(f"temp: {present} survived every JVM that wrote them, so the temp channel's "
                   f"first conjunct is wrong; it still fails `named`, and that is now the only "
                   f"reason it is out")

    # 9. the asset is the derivation
    if ASSET.exists():
        if committed() != table():
            bad.append(f"asset: {ASSET.name} is not what this module derives; re-run --write")
    else:
        bad.append(f"asset: {ASSET.name} is missing")

    return bad


def hard(bad: list[str]) -> list[str]:
    """The complaints that fail the run. A NOTE states a limit of this machine, not a defect."""
    return [b for b in bad if not b.startswith("NOTE ")]


# ---------------------------------------------------------------- the report
def report() -> str:
    out = ["== what one launch hands the next (#186) ==", ""]
    diff = control_diff()
    a = precondition("a")
    out.append("  the floor: the two preconditions, at row 1, before either ran a command")
    out.append(f"    {len(a)} witnessed fields, {len(diff)} differ, {sum(1 for k in diff if RULING.get(k, ('', ''))[0] != 'a channel')} of them the specimen and {sum(1 for k in diff if RULING.get(k, ('', ''))[0] == 'a channel')} a channel")
    for key, (va, vb) in diff.items():
        kind, _why = RULING.get(key, ("UNRULED", "nothing explains this field"))
        out.append(f"    {key!s:<12} {va[:22]!s:<22} {vb[:22]!s:<22} {kind}")
    out.append("")
    out.append("  the predictions the env table's specimen line alone makes")
    for name in ("a", "b"):
        for key, (want, actual, holds) in sorted(predicted(name).items()):
            out.append(f"    half {name}  {key!s:<10} {want!s:<14} {('==' if holds else '!=')} {actual[:26]}")
    out.append("")
    out.append("  the ceiling: the channels, and the four conjuncts a hazard needs")
    out.append("    {:<10} {:<9} {:<6} {:<8} {:<9} {}"
               .format("channel", *CONJUNCTS, "verdict"))
    for row in channels():
        out.append(f"    {row['channel']!s:<10} {row['survives']!s:<9} {row['named']!s:<6} {row['written']!s:<8} {row['differed']!s:<9} {row['verdict']}")
    out.append("")
    out.append("  what the precondition owes each")
    for row in channels():
        out.append(f"    {row['channel']!s:<10} {row['how']}")
    out.append("")
    sites = props_sites()
    out.append("  the `props` column is a size, and the population that could move it (#219)")
    out.append(f"    {'the field'!s:<14} {len(sites)} write(s) of a simple name `props`, {sum(1 for s in sites if s['scope'] == 'ij.Prefs.props')} of them ij.Prefs.props, {sum(1 for s in sites if s['scope'] == 'foreign')} "
               f"ruled foreign")
    rows_cell = props_rows() or "none: no row's class holds a Prefs.load call site"
    out.append(f"    {'the rows'!s:<14} {rows_cell} -- see --props")
    out.append(f"    {'what it read'!s:<14} {props_cells()}")
    return "\n".join(out)


def props_text() -> str:
    """The `props` column's whole answer, as a list with a ruling per member (#219)."""
    sites = props_sites()
    ours = [s for s in sites if s["scope"] == "ij.Prefs.props"]
    foreign = [s for s in sites if s["scope"] == "foreign"]
    out = ["== what can move ij.Prefs.props, and therefore the `props` column (#219) =="]
    if not sites:
        out.append("  the ij1 source tree is absent, so nothing below is derived here")
        return "\n".join(out)
    out.append("")
    out.append(f"  the field: {len(sites)} write(s) of a simple name `props` over the tree, {len(ours)} of them ours")
    for s in ours:
        out.append(f"    {s['file']!s:<24} {s['line']:5d}  {s['text'][:52]}")
    out.append("")
    out.append(f"  the {len(foreign)} foreign writes, by file, with what the identifier is there")
    for f in sorted({str(s["file"]) for s in foreign}):
        lines = [int(s["line"]) for s in foreign if s["file"] == f]
        out.append(f"    {f!s:<36} {','.join(str(n) for n in lines)}")
        out.append(f"    {''!s:<36} {PROPS_RULINGS.get(f, 'UNRULED')}")
    out.append("")
    esc = props_escapes()
    out.append("  the two escapes the scoping proof needs empty")
    for kind in ("qualified", "static-import"):
        out.append(f"    {kind!s:<14} {esc[kind] or 'none'}")
    out.append("")
    out.append("  reachability: the writes are in Prefs.load, so the call sites are the question")
    for site in props_loaders():
        out.append(f"    {site!s:<22} {PROPS_LOADERS.get(site, 'UNRULED')}")
    out.append(f"    {'IJ.init() guards'!s:<22} {f'{sum(1 for _, ok in init_guards() if ok)} of {len(init_guards())} call sites carry the guard'}")
    second_half = "the guard's second half"
    out.append(f"    {second_half!s:<22} "
               f"{COMMANDS_ROW} = {env('a').get(COMMANDS_ROW)} in both halves' env tables")
    out.append(f"    {'rows whose class holds one'!s:<22} {props_rows() or 'none'}")
    out.append("")
    out.append("  the observation: what the column actually read")
    for name, values in sorted(props_cells().items()):
        out.append(f"    half {name}  {values}")
    return "\n".join(out)


def diff_text() -> str:
    out = []
    a, b = precondition("a"), precondition("b")
    for key in sorted(set(a) | set(b)):
        same = a.get(key) == b.get(key)
        out.append(f"  {(' ' if same else '*')} {key!s:<12} a={(a.get(key) or '')[:28]!s:<28} b={(b.get(key) or '')[:28]}")
    return "\n".join(out)


def probe_text() -> str:
    got = probe()
    out = ["== what is still on this machine, every reference JVM dead =="]
    out.append(f"  samples   {_live_samples(got)}")
    out.append(f"  temp      {len(got['temp_present'])} of {len(got['temp_names'])} recorded names present: {got['temp_present'] or 'none'}")
    out.append(f"  stubs     {got['stubs'] or 'none'}  {_stub_age(got)}")
    out.append(f"  prefs     {_live_writers(prefs_writers())}")
    return "\n".join(out)


def _live_writers(writers: dict[str, list[int]]) -> str:
    if not writers:
        return "the ij1 source tree is absent, so the call sites are not derived here"
    return ", ".join(f"{p}:{','.join(str(n) for n in ls)}" for p, ls in sorted(
        writers.items()))


def check(quiet: bool = False) -> int:
    bad = findings()
    if not quiet:
        print(report())
        print()
        for line in bad:
            print(f"  {('note' if line.startswith('NOTE ') else 'FAIL')}  {line}")
        if not hard(bad):
            print("  ok    one hazard, ruled; the other five fail a conjunct and say which")
    return 1 if hard(bad) else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="the ratchets")
    ap.add_argument("--diff", action="store_true", help="the two preconditions, field by field")
    ap.add_argument("--probe", action="store_true", help="what is still on this machine")
    ap.add_argument("--props", action="store_true",
                    help="what can move ij.Prefs.props, site by site (#219)")
    ap.add_argument("--write", action="store_true", help="re-derive the asset")
    args = ap.parse_args(argv)

    if args.diff:
        print(diff_text())
        return 0
    if args.probe:
        print(probe_text())
        return 0
    if args.props:
        print(props_text())
        return 0
    if args.write:
        path = write()
        print(f"wrote {path.relative_to(ROOT).as_posix()} ({len(table())} channels)")
        return 0
    if args.check:
        return check()
    print(report())
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    raise SystemExit(main())
