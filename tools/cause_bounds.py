"""What bounds each irreproducibility cause from ABOVE -- #220, and no launch.

    python tools/cause_bounds.py            # the report
    python tools/cause_bounds.py --write    # write docs/wayfinder/cause-bounds.tsv
    python tools/cause_bounds.py --loose    # the predicates this module refuses, with their counts

`cell_reproducibility` measured which cells of `docs/wayfinder/command-effects.tsv` cannot be
measured twice -- 406 rows reproducing, 18 not -- classed each difference into eight causes, and
ended on a floor: *two runs bound the population from below and nothing bounds it from above.*
`sampled_cells` ruled what a build ticket asserts for the 18 and repeated the floor.
[#220](https://github.com/aseeber/PyFiji/issues/220) asked for the ceiling: for each cause, the
population a *table that already exists* can derive, the predicate separating a candidate from a
row actually at risk, and the rows two runs missed.

**Something bounds seven of the eight now, and the eighth says why it cannot.** The headline is
not the ceiling, though. It is what the ticket's own candidate table did.

THE TICKET NAMED FOUR TABLES AND TWO OF THEM MEASURE SOMETHING ELSE
===================================================================
#220 proposed four derivations and costed them at 55, 24, 19 and 7 candidate rows. Two are right
and **two name a table that shares a word with the cause and measures a different thing**, which
is why the ceiling is one and two orders of magnitude below what the ticket feared:

| cause | #220's table | what that table measures | derived here |
| --- | --- | --- | --- |
| `the desktop` | `outside-the-jvm.tsv`, `door=desktop`, 24 rows | `java.awt.Desktop.open` -- *starting a file browser* | the `ScreenGrabber` rows, from the tree |
| `a channel outside the JVM` | `outside-the-jvm.tsv`, `door=clipboard`, 7 rows | which rows can *write* the clipboard | every snapshotting row; the witness is on all of them |

`the desktop` in `cell_reproducibility.CLASSES` is *"the row digests whatever was on the screen"* --
`java.awt.Robot.createScreenCapture`, one class in the whole of `ij/`. Neither of the two rows the
census caught under that cause (`Capture Screen`, `Capture Delayed...`, both
`ij.plugin.ScreenGrabber`) appears anywhere in the 24. The population is that class's three rows,
and the predicate keeps all three -- **which this module got wrong first and the tree refused**;
`SCREEN_CLASS` carries the correction and it is the reason `Capture Image` is a missed row.

`a channel outside the JVM` is the mirror image. The seven `door=clipboard` rows are the rows that
can *reach* the clipboard; the rows *at risk* from it are every row the harness probes -- `sysclip`
is in the snapshot map, so it is read on all 420 snapshotting rows of each half. Sizing that cause
at 7 asks who can write and answers who can be contaminated.

THE PREDICATE THE TICKET POINTED AT SCORES BOTH KNOWN ANSWERS `no`
==================================================================
`outside-the-jvm.tsv` carries a committed per-arm narrowing -- the `reaches` column, 93 candidate
rows to 16 -- and it is the obvious thing to reach for as #220's step 2. **It is refused here, by
its own control.** Both rows the census caught under `the network` are `reaches=no`:

    Cache Sample Images    door=network   reaches=no
    URL...                 door=network   reaches=no

Neither reading is wrong. `outside_jvm` greps five named APIs **inside the row's own class**, and
`URLOpener`'s network exit is one call out, in `ij.io.Opener.openURL` -- its `why` column says so in
as many words (*"a door this scan sees only at depth one"*). So the column is sound about the door
it names and is not this ticket's predicate, and a bound that scores both measured rows as
unreachable is not a bound. #223 refused a bound for the same reason on a different table, filed
the same day and landed hours earlier; that this recurs on an unrelated census is the general shape
rather than one tool's slip,
and it is `CONTEXT.md`'s hundred-and-forty-eighth caution -- **a bound made of derived parts looks
derived**, so score it against the answers you already have before writing anything else.
`reaches` **is** taken here for the three classes whose door is at depth zero -- `LutLoader`,
`PluginInstaller`, `ImageJ_Updater` -- where it is right and derived. `NETWORK_DEPTH_ZERO` is that
list, and `check()` asserts the two rows it must not cover are the two the census caught.

**The control is two clauses and it was one until the mutation pass.** `control` asks whether each
caught row is in its cause's candidate *population*; `keeps` asks whether the *predicate* keeps it.
A mutant that made `bound_network`'s cache arm match nothing dropped `Cache Sample Images ` from
the answer and left the population untouched, so the first clause could not see it -- and the
strongest sentence in this file, that a predicate returns exactly the rows the census caught, was
the thing nothing checked. That is #157's finding restated: the proxy scores `check()` and a defect
in a *derivation* is a different animal.

**And neither clause catches the case that actually shipped.** `keeps` scores a predicate against
rows the census already caught, so a predicate that wrongly drops a row the census *never* caught
is invisible to it -- which is exactly how `Capture Image` was lost. What caught that was a reading
of the pinned tree by somebody who had not written the reading, and the `sites` clause is the part
of it a machine can keep: `robot_classes()` counted CLASSES and passed while the per-arm split
under it was wrong.

THE ANSWER, AND FOUR CAUSES COME BACK EMPTY
===========================================
Read the figures off the report and `PINS`; what follows is what each derivation *is*. Three of
the eight predicates keep exactly the rows the census already caught and nothing else, and the
whole in-scope answer to *what two runs missed* is **four rows**.

  * **`the network`.** `Opener.openURL` calls `openCachedImage` **before** it opens a URL
    (`Opener.java:442-447, :526-535`), and `docs/wayfinder/samples-cache.tsv` is the committed
    reading of that cache -- 36 files, 66,067,704 bytes, byte-identical at all three of
    `interlaunch`'s snapshots. Every one of the 36 sample rows' URL basenames is in it, so every
    one of them short-circuits. The two that do not are `Cache Sample Images `, which calls
    `PluginInstaller.download` with no cache check at all, and `URL...`, whose dialog default is
    `clown.gif` -- and the cache holds `clown.jpg`. Those are the two the census caught. Nothing
    missed.
  * **`the desktop`.** One class in `ij/` and every one of its three arms, because both of its
    `new Robot()` sites are reachable. `Capture Image` is missed -- it grabs the screen rectangle
    its own window occupies, which is this cause verbatim.
  * **`unseeded pseudo-randomness`.** `ip.noise()` and one field initialiser, per arm. Nothing
    missed, and `NewImage`'s fourth path is refused by a measurement rather than by a reading.
  * **`a file this row wrote`.** Three mechanisms, three rows -- and this is the one to distrust;
    see the next section. Nothing missed at the tight end, fifteen at the loose one.
  * **`a race in the harness`.** `Stack to Images` is missed, and the class holds a second race
    this cannot see.
  * **`the row does not terminate`.** `Select Next Lane` is missed. The predicate drops nothing,
    which is the point: a row that times out has no cell to reproduce.
  * **`a channel outside the JVM`.** `docs/wayfinder/unreset-channel.tsv` has carried the answer
    since #178: `sysclip` moved inside the measured window of `Neuron (5 channels)` and
    `Start Animation [\\]`, in half **b**, with the class holding no clipboard door either time.
    The census compares two runs of specimen **a**, so half b is outside its reach by
    construction. `Neuron (5 channels)` is missed outright; `Start Animation [\\]` the census does
    hold, under a different cause, which is what the `cross_labels` column is for. Neither needed
    a third sweep or a new predicate -- only the join nobody had made.
  * **`a modal the dismisser may not see`.** Handed to #187 and #209, which own it, narrowed once
    so they get a number rather than a hand-wave.

WHY THE WRITER PREDICATE IS THE WEAK ONE, STATED BEFORE ANYBODY QUOTES IT
=========================================================================
Six of the eight predicates were derived from a mechanism the tree states in one place, and their
answers were then checked against the census. The writer predicate ran the other way: three rows
were known and the mechanism was found for each. **A predicate fitted to its own control is worth
less than one that survived it**, and this one returns exactly its three training rows.

Two things keep it from being circular, and neither makes it strong:

  * each of the three mechanisms is grepped **tree-wide**, not row-wise, and each returns a small
    complete set of sites in `ij/`. All three scans are in `MECHANISM_SCANS` and the `scan` clause
    runs each -- two of them had no caller at all until this was reviewed, so *"grepped tree-wide"*
    described how the mechanisms were found and not anything the module did. The set is a
    **superset**, and the spare is measured rather
    than argued: `ZipEntry` without `setTime` hits `RoiManager.java:976,980` as well as
    `FileSaver.java:323`, `ij.plugin.frame.RoiManager` **does** back a reference row
    (`Analyze > Tools > ROI Manager...`), and that row wrote **zero bytes** in `write-census.tsv`
    -- its arm opens the manager and `save()` needs a click the walk never makes. So the scan
    returns a class the walk cannot reach through, which is exactly what a scan narrowed until
    only the answer remained would not have.
  * the loose predicate #220 itself proposed -- *does the row's own write land in a term the tier
    reads* -- is computed too, by `loose_writers()`, and it keeps 18 of the 19. So the two bracket
    the answer at **0 to 15 missed rows**, and this module publishes the tight end while saying
    the bracket is what it actually knows.

The honest limit is `outside_jvm`'s own: three mechanisms are three things somebody thought of, and
a fourth -- a locale-dependent number format, a hash-ordered listing -- is invisible to all three.

WHAT IS UNDERIVABLE, AND IT IS NOT THE CAUSE NOBODY EXPECTED
============================================================
`a race in the harness` is **two races wearing one name**, and only one of them has a table:

    Orthogonal Views   front=XZ 32 against YZ 32     which of two new windows led
    *Tile              undo absent against undo=1>0  whether Undo had been cleared

The first is derived: the snapshot's 22 `img.*` terms are read off `WindowManager.getCurrentImage`,
so a row that opens **more than one** window leaves which one it reads to the window order.
Exactly two rows of the reference do (`Delta n >= 2` on `nimg`), and the second is `Stack to Images`,
which opens 16 and which two runs did not catch. The second race has no query: the `undo` term
*appeared* in one run and not the other, which is a fact about when the snapshot was taken and not
about any state a table records. It is recorded as underivable with that reason rather than folded
into the first, because a cause that fuses two mechanisms is how `the desktop` above got sized at
24.

The second underivable thing is smaller and worth knowing before anybody looks for it: **the
harness counts its own lost clipboard races and the committed env table does not carry the count.**
`command_effects.js` emits *"OS clipboard reads that lost a race"* and *"settle: what waiting for
quiet cost this launch"*; `command-effects-env.a.tsv` has 26 of the instrument's 28 `env()` lines
and neither of those two. Both were added on 2026-08-22 and the halves were taken on 2026-08-20, so
this is the instrument being two days ahead of its table rather than a silent drop -- and it means
the one *measured* bound on the clipboard cause arrives with #209's re-drive and not before.

WHAT THE MUTATION PASS FOUND, BECAUSE THE PROXY CANNOT SEE A DERIVATION
=======================================================================
`check_clauses` scores `check()` and is blind to a defect in the thing that produces the cells --
#157 measured that at 14 of 14 on clauses and **0 of 5** everywhere else. So this module's
derivation got a hand pass, `build/mutate220.py`.

The first run planted 16 and killed 11, and **two of the five survivors were a real gap that no
count-shaped test could have shown**: breaking either exceptional `URLOpener` arm still produced
the right answer, because `basename("cache")` and `basename("")` are not filenames either, so each
row fell through to the membership test and came out kept for the wrong reason.
`NOT_A_SAMPLE_NAME` is the fix -- one definition the derivation branches on and the `cached` clause
asserts. The two were then re-targeted at it as four, so the harness now plants 18 and kills 15.
Read the tally off the harness rather than from this paragraph.

Two clauses came out of the same pass. `keeps` is the important one: `control` asks whether a
caught row is in its cause's candidate *population*, and nothing asked whether the *predicate*
keeps it, which is the claim this whole file rests on. It fired the moment it existed, on this
module's own first channel predicate -- see `CHANNEL_IN_WINDOW`.

The survivors are **equivalent by measurement** and each is recorded at its line rather than
pretended killed: the cache snapshot (all three are byte-identical) and `loose_writers`' `and`
(all 18 move `files` in both halves). A third, `flatten`, went with the constant it targeted when
the desktop reading was corrected.

**And the pass has a ceiling of its own that is worth stating, because this module hit it.** One
of the original desktop mutants planted `kept = [r["label"] for r in rows]` -- the CORRECT
derivation -- and the harness scored it KILLED. A mutation pass measures whether the tests can tell
the code from a change to it; it cannot tell you the code was wrong to begin with. Only a reading
of the pinned tree by somebody who had not written the reading found that, which is why
`docs/agents/testing-instruments.md` calls mutation a practice rather than a gate.

WHAT THIS DOES NOT DO
=====================
Certify a row stable. A predicate that drops a row says *this row cannot reach the cause through
the mechanism named here*; it does not say the cell is a state. The floor is still two runs, the
ceiling is now eight predicates, and a cause nobody has named is outside both.
"""
from __future__ import annotations

import argparse
import collections
import functools
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import cell_reproducibility as census_mod
import interlaunch
import outside_jvm
import sampled_cells as sc
import settle_and_sweep
import unreset_channel
import write_census

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"
ASSET = WAYFINDER / "cause-bounds.tsv"

#: The pinned ij1 source. Absent in a sandbox, which is why every clause that reads it is guarded
#: and a NOTE fires instead -- `sampled_cells` has the same shape for the same reason.
TREE = ROOT / "build" / "ij1src" / "ImageJ-1.54p"
#: The vendored tree is immutable; reads under it are memoised, any other `TREE` is read fresh.
_DEFAULT_TREE = TREE

COLUMNS = ("cause", "candidates", "source", "keeps", "drops", "caught", "missed",
           "missed_labels", "cross_labels", "underivable", "predicate")

#: `URLOpener`'s dialog default (`URLOpener.java:18`), which is what `URL...` fetches under the
#: macro door: the options string carries no `url=`, so `getNextString` returns the default. The
#: committed cell corroborates it -- `URL...`'s `img.title` after-value IS this basename -- and
#: `check()` asserts that rather than trusting the reading.
URL_DIALOG_DEFAULT = "clown.gif"

#: The two `URLOpener` args that are not a sample filename, mapped to **what that arm actually
#: fetches**. `None` means *unconditionally, whatever the cache holds*.
#:
#: One definition with two readers, and the second is a check: `bound_network` branches on it and
#: the `cached` clause asserts these are the only two arms of the class that are not sample names.
#: It was two independent readings until #220's mutation pass, and that is exactly what let two
#: mutants survive -- breaking either arm still produced the right answer, because `basename` of
#: `cache` and of the empty string are not filenames either, so each row fell through to the
#: membership test and came out kept for the wrong reason.
NOT_A_SAMPLE_NAME: dict[str, str | None] = {
    # `cacheSampleImages` calls `PluginInstaller.download` per name (URLOpener.java:169) with no
    # cache check at all, so this arm fetches 66 MB however warm the directory is.
    "cache": None,
    # `URL...`'s dialog default (URLOpener.java:18), which the options string does not override.
    # The cache holds `clown.jpg`; this is `clown.gif`, and that one letter is the whole reason
    # this row is in the census.
    "": URL_DIALOG_DEFAULT,
}

#: The three `door=network` classes whose exit `outside_jvm` greps at depth zero, where its
#: `reaches` column IS this module's predicate and is taken as it stands. `URLOpener` is not one:
#: its exit is one call out, in `ij.io.Opener.openURL`, and `reaches` scores both of the rows the
#: census measured `no`. That control is asserted by the `depth` clause.
NETWORK_DEPTH_ZERO = ("ij.plugin.LutLoader", "ij.plugin.PluginInstaller",
                      "ij.plugin.ImageJ_Updater")

#: The one class in `ij/` that reaches a screen capture, and **every arm of it does**.
#:
#: THIS SAID THE OPPOSITE AND THE PINNED TREE REFUTED IT, which is worth keeping rather than
#: quietly correcting. The first version of this module dropped `Capture Image` on the reading
#: that `run` sends `image`/`flatten` to `captureImage()`, *"which reads `IJ.getImage()` and never
#: constructs a `Robot`"*. `captureImage()` spans `ScreenGrabber.java:57-87` and does
#: `Robot robot = new Robot()` at `:78` and `createScreenCapture(r)` at `:79`, over the rectangle
#: the active image window's canvas occupies (`:67-72`). The cited `:56-60` is the javadoc, the
#: signature, `IJ.getImage()` and the null check -- it stops eighteen lines short of the Robot,
#: and the reading generalised from where it stopped.
#:
#: The class has exactly two `new Robot()` sites, `:48` in `captureScreen()` and `:78` in
#: `captureImage()`, and the three arms reach one or the other: `` and `delay` the first, `image`
#: the second. So there is no non-capturing arm, `SCREEN_ROBOT_SITES` is derived from the tree
#: rather than read off it, and the `robot` clause asserts the count.
SCREEN_CLASS = "ij.plugin.ScreenGrabber"
SCREEN_ROBOT_SITES = 2

#: Three mechanisms by which a written file's bytes or name move with no pixel changing, each one
#: greppable in the pinned tree and each stated with the site that decides it. Keyed by the
#: `(klass, arg)` of the reference row whose arm reaches it -- the same per-arm shape as
#: `outside_jvm.ARMS`, and authored for the same reason: no query over these tables tells a
#: writer that embeds a clock from one that does not.
WRITE_MECHANISMS: dict[tuple[str, str], tuple[str, str]] = {
    ("ij.plugin.filter.Writer", "zip"): (
        "a clock in the bytes",
        "FileSaver.java:321-323 puts `new ZipEntry(name)` on a `ZipOutputStream` and never calls "
        "`setTime`, so `putNextEntry` stamps `System.currentTimeMillis()` into the local header. "
        "Measured: the two runs agree on the name and the length (`o.tif.zip:2330`) and differ on "
        "the digest."),
    ("ij.plugin.filter.Writer", "jpeg"): (
        "a name the snapshot can catch mid-rename",
        "JpegWriter.java:69 appends `.temp` to the path and :130 renames it back, so the "
        "directory has two different shapes depending on when it is read. Measured: run one saw "
        "`o.tif:224` beside `o.tif.temp:1953` and run two saw `o.tif:1953` alone."),
    ("ij.plugin.filter.Writer", "fits"): (
        "an append behind an unchecked delete",
        "FITS_Writer.java:48 does `if (f.exists()) f.delete()` without reading the result and "
        ":158/:176/:188/:200 then open the same path in APPEND mode. Measured: the two runs' "
        "lengths are 8864 and 8640, and the difference is 224 -- exactly the size of the `o.tif` "
        "that was already there."),
}

#: Reference classes that reach an unseeded `Random`, and the arms of each that do. `Filters`
#: reaches it only through `ip.noise()` at Filters.java:65 (arg=add) and :83 (arg=noise);
#: `SaltAndPepper` has `Random r = new Random()` as a field initialiser and one arm.
RANDOM_ARMS: dict[str, tuple[str, ...]] = {
    "ij.plugin.filter.Filters": ("add", "noise"),
    "ij.plugin.filter.SaltAndPepper": ("",),
}

#: The other reference-reachable path into `NewImage`'s unseeded fill, refused **by measurement**
#: rather than by reading the dialog's default: a noise fill cannot give two independently launched
#: JVMs the same pixel digest, and these rows do.
NEW_IMAGE_ROWS = ("Image...", "Hyperstack...")

#: The files of the pinned tree that hold or call an unseeded draw, which is what `RANDOM_ARMS`'
#: `source` line claims to be derived from. Held against the tree by the `random` clause rather
#: than left as prose: the arms are authored -- no query tells a reachable `new Random()` from an
#: unreachable one -- but the FILE SET they were read out of is a grep, and a file appearing or
#: leaving is a finding either way. `Benchmark` is deliberately absent: it seeds 12345 and is
#: `sampled_cells`' standing counter-example.
RANDOM_FILES = (
    "ij/gui/NewImage.java",              # FILL_NOISE, refused by measurement -- NEW_IMAGE_ROWS
    "ij/gui/PointRoi.java",              # a counter index past the ten named colours
    "ij/macro/Functions.java",           # the macro `random()` function
    "ij/plugin/filter/SaltAndPepper.java",
    "ij/process/ByteProcessor.java",     # `noise()`, which Filters reaches
    "ij/process/FloatProcessor.java",
    "ij/process/ShortProcessor.java",
)

#: `unreset-channel.tsv`'s own column for *the move happened inside THIS row's measured window*,
#: which is what puts the channel's state into the row's fingerprint. A move between rows -- the
#: launch's `carry`, the harness's `reset`, a `recovered` race -- is not in any row's `changed` and
#: cannot reach a cell.
#:
#: **This replaced a screen on `kind`, and the `keeps` clause is what refused it.** Reading `kind`
#: for `race` and `unattributable` -- the moves that are not the row doing its job -- looks right
#: and drops `Copy to System`, whose `kind` is `door` and which the census MEASURED under this
#: cause. Its own write is the row doing its job; what moved its fingerprint is the `before` it
#: read, and `in_changed` sees that where `kind` cannot. The committed column was the answer and
#: the reading was one step behind it.
CHANNEL_IN_WINDOW = "yes"

#: The modal family is #187's and #209's, so this module derives its population, narrows it once
#: and stops. The doors are the two the census's own class description names as UNCOVERED --
#: *"`IJ.showMessage` is modal and `IJ.redirectErrorMessages` does not cover it"*. `IJ.error` is
#: deliberately NOT here: it is precisely what the redirect does cover, and including it takes the
#: narrowing from a third of the population to two thirds while adding nothing.
MODAL_OWNERS = "#187 and #209"
MODAL_DOORS = ("IJ.showMessage", "new MessageDialog")

#: Rows the census MEASURED under a cause that this module's predicate cannot reach, each with the
#: reason it cannot. Declared rather than quietly missing, because the `control` clause below reads
#: a caught row outside its cause's candidate population as the population being sized against the
#: wrong question -- which is how #220's own table sized `the desktop` at 24. A declaration here
#: says *the population is right and the mechanism is a second one*, and `stale` fires the moment a
#: predicate grows to cover one, so the exemption cannot outlive its reason.
UNDERIVABLE: dict[str, dict[str, str]] = {
    "a race in the harness": {
        "*Tile": "the UNDO race, which is a second mechanism wearing this class's name. The "
                 "difference is the `undo` term APPEARING in one run and absent in the other "
                 "(`undo=1>0` against nothing), so what moved is when the snapshot was taken "
                 "relative to work the row started -- and no committed table records that. The "
                 "window race beside it is derived; folding the two together would size this "
                 "cause the way #220 sized `the desktop`.",
    },
}

#: The eight causes, in the order the report groups them: derived-and-empty first, then the two
#: that found something, then the one handed on.
ORDER = ("the network", "the desktop", "unseeded pseudo-randomness", "a file this row wrote",
         "a race in the harness", "the row does not terminate", "a channel outside the JVM",
         "a modal the dismisser may not see")

#: Pinned by #220, derived here. A figure that MOVES is the finding in either direction -- a
#: candidate population that shrinks means a table lost rows, and one that grows means a cause
#: reaches further than the ceiling says.
PINS = {
    "causes": 8,
    "candidates": 592,
    "keeps": 45,
    "caught": 18,
    "missed": 26,
    "rows_missed": 25,
    "rows_missed_in_scope": 4,
    "loose_writers": 18,
}


# ---------------------------------------------------------------- reading
def caught() -> dict[str, list[str]]:
    """`{cause: [labels]}` -- what two runs actually caught, off the census's own column."""
    out = collections.defaultdict(list)
    for label, cause in census_mod.CENSUS.items():
        out[cause].append(label)
    return {k: sorted(v) for k, v in out.items()}


def sample_cache() -> dict[str, int]:
    """`{basename: bytes}` from `samples-cache.tsv`'s `before` snapshot -- the state of the cache
    **before any row ran**, which is the one that decides what the sample rows short-circuited on.

    EQUIVALENT MUTANT, recorded rather than pretended killed (#220's pass): reading `after` or
    `end` here changes nothing, because `interlaunch.cache_is_terminal()` proves all three
    snapshots byte-identical over 36 files. `before` is still the right one to name -- it is the
    only one that is true of the rows that ran *before* corpus row 40 -- and the `fixedpoint`
    clause is what goes red if the three ever stop agreeing.
    """
    for row in interlaunch.samples_snapshots():
        if row["when"] != "before":
            continue
        out = {}
        for item in row["cache"].split(";"):
            name, size, _digest = item.rsplit(":", 2)
            out[name] = int(size)
        return out
    return {}


def basename(url_or_name: str) -> str:
    """What `Opener.openCachedImage` looks up: everything after the last slash (`Opener.java:532-533`)."""
    return url_or_name.rsplit("/", 1)[-1]


@functools.lru_cache(maxsize=64)
def _cached_text(path: str, errors: str) -> str:
    return pathlib.Path(path).read_text(encoding="utf-8", errors=errors)


def _read_java(path: pathlib.Path, errors: str = "replace") -> str:
    """`path`'s text; memoised only while `TREE` is the vendored tree, so a test's tree is never stale."""
    if TREE == _DEFAULT_TREE:
        return _cached_text(str(path), errors)
    return path.read_text(encoding="utf-8", errors=errors)


@functools.lru_cache(maxsize=8)
def _vendored_java_files(where: str) -> tuple[tuple[str, str], ...]:
    return tuple((p.relative_to(_DEFAULT_TREE).as_posix(),
                  p.read_text(encoding="utf-8", errors="replace"))
                 for p in sorted((_DEFAULT_TREE / where).rglob("*.java")))


@functools.lru_cache(maxsize=64)
def _vendored_grep(pattern: str, where: str) -> tuple[str, ...]:
    rx = re.compile(pattern)
    return tuple(rel for rel, text in _vendored_java_files(where) if rx.search(text))


def grep_tree(pattern: str, where: str = "ij") -> list[str]:
    """Files of the pinned tree matching a regex, as posix paths relative to it."""
    if not TREE.exists():
        return []
    if TREE == _DEFAULT_TREE:
        return list(_vendored_grep(pattern, where))
    rx = re.compile(pattern)
    out = []
    for path in sorted((TREE / where).rglob("*.java")):
        if rx.search(path.read_text(encoding="utf-8", errors="replace")):
            out.append(path.relative_to(TREE).as_posix())
    return out


def robot_classes() -> list[str]:
    """The classes of the pinned tree that can capture the screen -- derived, not listed."""
    return grep_tree(r"createScreenCapture|java\.awt\.Robot")


def robot_sites() -> list[int]:
    """The 1-based lines of `ScreenGrabber`'s `new Robot()` calls.

    A count of CLASSES was not enough and the first version of this module proved it: the class
    list was right, the per-arm split under it was wrong, and the `robot` clause could not see the
    difference. This is the finer grain -- two sites, one per method, and the desktop predicate's
    *"there is no non-capturing arm"* is true because both of them are reachable.
    """
    path = TREE / "ij" / "plugin" / "ScreenGrabber.java"
    if not path.exists():
        return []
    return [n for n, line in enumerate(_read_java(path, "strict").splitlines(), 1)
            if "new Robot()" in line]


def zip_entry_sites() -> list[str]:
    """Files putting a `ZipEntry` on a stream with no `setTime` beside it. A SUPERSET on purpose:
    it holds `RoiManager.java`, which backs a reference row that wrote nothing, and that spare is
    the evidence the scan was not narrowed until only the answer was left."""
    return [p for p in grep_tree(r"new ZipEntry\(")
            if "setTime" not in _read_java(TREE / p)]


def rename_sites() -> list[str]:
    """Files that write through a temp name and rename it back -- the `Jpeg...` mechanism."""
    return grep_tree(r'\+= "\.temp"|renameTo')


def append_sites() -> list[str]:
    """Files that reopen a path in APPEND mode -- the `FITS...` mechanism."""
    return grep_tree(r"new File(?:Writer|OutputStream)\([^)]*,\s*true\)")


#: The three writer mechanisms and the scan that finds each, so that *"each grepped tree-wide"* is
#: a thing this module RUNS rather than a thing its header says it once did. The second and third
#: had no caller until #220's review found the claim unbacked; the `scan` clause now asserts each
#: returns the file the mechanism was read out of, and nothing narrower.
MECHANISM_SCANS = {
    "a clock in the bytes": (zip_entry_sites, "ij/io/FileSaver.java"),
    "a name the snapshot can catch mid-rename": (rename_sites, "ij/plugin/JpegWriter.java"),
    "an append behind an unchecked delete": (append_sites, "ij/plugin/FITS_Writer.java"),
}


# ---------------------------------------------------------------- the eight derivations
class Bound:
    """One cause: where its candidates come from, what the predicate keeps, and what it missed."""

    __slots__ = ("candidates", "cause", "kept", "note", "predicate", "source")

    def __init__(self, cause, source, predicate, candidates, kept, note=""):
        self.cause = cause
        self.source = source
        self.predicate = predicate
        self.candidates = sorted(candidates)
        self.kept = sorted(kept)
        self.note = note

    @property
    def missed(self) -> list[str]:
        """What the predicate keeps and two runs did not catch -- the census's 18 subtracted."""
        return sorted(set(self.kept) - set(census_mod.CENSUS))

    @property
    def cross(self) -> list[str]:
        """Kept here, caught by the census, and classed there under a DIFFERENT cause.

        Not a miss -- two runs did move this row's fingerprint -- and not a fault. It is the one
        thing a one-class-per-row column cannot say: that a row reached two causes. `CENSUS` gives
        each row one class because a fingerprint over a tuple cannot say which member moved, which
        is `CONTEXT.md`'s hundred-and-fortieth caution; this column is the same seam from the other
        side, where the two causes are known and the column has room for one.
        """
        return sorted(label for label in self.kept
                      if census_mod.CENSUS.get(label, self.cause) != self.cause)


def bound_network() -> Bound:
    """Every `door=network` row, narrowed by `Opener.openCachedImage` and a committed cache.

    Every `door=network` row is a candidate. Three of the four classes are narrowed by
    `outside_jvm`'s own per-arm ruling, which greps their door at depth zero and is right about it.
    `URLOpener`'s is one call out, so it is narrowed here: `Opener.openURL` (`Opener.java:442-447`)
    returns `openCachedImage(url)` before it constructs a `URL`, and that lookup is
    `<imagej>/samples/<basename>` -- which `samples-cache.tsv` reads back, complete, before the
    walk began.
    """
    rows = [r for r in outside_jvm.build() if r["door"] == "network"]
    cache = sample_cache()
    kept = []
    for row in rows:
        if row["klass"] in NETWORK_DEPTH_ZERO:
            # `reaches` is the predicate here and `excluded()` rows never ran, so have no cell.
            if row["reaches"] == "yes" and row["excluded"] != "yes":
                kept.append(row["label"])
            continue
        arg = row["arg"]
        if arg in NOT_A_SAMPLE_NAME:
            fetched = NOT_A_SAMPLE_NAME[arg]
            if fetched is None or basename(fetched) not in cache:
                kept.append(row["label"])
        elif basename(arg) not in cache:
            kept.append(row["label"])
    return Bound(
        "the network",
        "outside-the-jvm.tsv door=network, narrowed by samples-cache.tsv",
        "the arm reaches a fetch no cache short-circuits: `Opener.openCachedImage` returns before "
        "any URL is opened when `<imagej>/samples/<basename>` exists, and all 36 sample rows' "
        "basenames are in the committed cache",
        [r["label"] for r in rows], kept,
        "the cache is a state of the INSTALL, not of the row: `interlaunch` names the cold "
        "machine as the launch at risk, and 30 of the 36 sample rows run BEFORE `Cache Sample "
        "Images ` at corpus row 40, so they lean on a cache no row of the walk had refreshed")


def uncached_sample_arms() -> list[str]:
    """The `URLOpener` args whose basename `samples-cache.tsv` does NOT hold.

    The whole network narrowing is *every one of the 36 sample rows short-circuits*, and until
    #220's mutation pass nothing checked it. Two mutants survived on that gap: breaking the
    `cache` arm and breaking the `URL...` arm both left `bound_network` answering correctly,
    because `basename("cache")` and `basename("")` are not filenames either, so each row fell
    through to the membership test and came out kept for the wrong reason. The output was right
    and the derivation was not, which is the shape a count-shaped test cannot see.

    So the claim is derived here and asserted by the `cached` clause: this list must be exactly
    the two arms that are not sample names.
    """
    cache = sample_cache()
    return sorted(r["arg"] for r in outside_jvm.build()
                  if r["klass"] == "ij.plugin.URLOpener" and basename(r["arg"]) not in cache)


def bound_desktop() -> Bound:
    """The `ScreenGrabber` rows -- and the predicate drops none of them, which was found the hard
    way. #220's 24 measure a different door entirely; see `SCREEN_CLASS`."""
    rows = [r for r in sc.half_a().values() if r["klass"] == SCREEN_CLASS]
    kept = [r["label"] for r in rows]
    return Bound(
        "the desktop",
        "the pinned tree: the classes reaching java.awt.Robot.createScreenCapture",
        "the arm reaches one of the class's two `new Robot()` sites -- `captureScreen()` at "
        "ScreenGrabber.java:48 for `` and `delay`, `captureImage()` at :78 for `image`. There is "
        "no non-capturing arm, and the predicate drops nothing",
        [r["label"] for r in rows], kept,
        "#220 costed this at 24 rows off `outside-the-jvm.tsv` door=desktop, which is "
        "`java.awt.Desktop.open` -- starting a file browser. Neither caught row is among them. "
        "`Capture Image` is missed: it grabs the screen rectangle its own window occupies, which "
        "is this cause verbatim, and two runs did not catch it")


def bound_random() -> Bound:
    """The `Filters` and `SaltAndPepper` rows, narrowed per arm, with the fourth path refused by
    measurement rather than by reading the dialog's default."""
    rows = [r for r in sc.half_a().values() if r["klass"] in RANDOM_ARMS]
    kept = [r["label"] for r in rows if r["arg"] in RANDOM_ARMS[r["klass"]]]
    return Bound(
        "unseeded pseudo-randomness",
        "the pinned tree: classes holding or calling an unseeded Random",
        f"the arm reaches `ip.noise()` (Filters.java:65,83) or `SaltAndPepper`'s field-initialised "
        f"`new Random()`. `NewImage`'s unseeded fill is the fourth path and is refused BY "
        f"MEASUREMENT: {', '.join(repr(r) for r in NEW_IMAGE_ROWS)} carry one pixel digest across two independently launched JVMs, which a "
        f"noise fill cannot do",
        [r["label"] for r in rows], kept,
        "`Benchmark` is the counter-example `sampled_cells` already rests on: pseudo-random, "
        "seeded 12345 by ij1 itself, `invariant`, and absent from the census")


def loose_writers() -> list[str]:
    """#220's own predicate for the writer cause, computed so the refusal is a count.

    *Does the row's own write land in a term the tier reads?* It keeps 18 of the 19 and drops one
    -- `Process > Batch > Measure...`, whose single inside-the-directory event is a
    `java.io.File` frame, which `write_census` already separates as a **gate** rather than a write.
    A predicate that drops one row of nineteen is a bracket, not a bound, and the report prints
    both ends.
    """
    joined = sc.joined_rows()
    out = []
    for row in write_census.census():
        if int(row["inside_w"]) <= 0:
            continue
        label = row["label"]
        both = joined[label]
        # EQUIVALENT MUTANT (#220's pass): `and` reads the same as `or` over this reference,
        # because all 18 rows that move `files` move it in BOTH halves. `and` is the honest
        # spelling of #220's own wording -- the row's write lands in a term the tier reads, and
        # the tier reads both halves.
        if "files" in sc.terms(both["obs_a"], label) and "files" in sc.terms(both["obs_b"], label):
            out.append(label)
    return sorted(out)


def bound_writers() -> Bound:
    """The rows that write inside the working directory -- and this is the predicate to distrust;
    the header says why."""
    rows = [r for r in write_census.census() if int(r["inside_w"]) > 0]
    kept = [r["label"] for r in rows if (r["klass"], r["arg"]) in WRITE_MECHANISMS]
    return Bound(
        "a file this row wrote",
        "write-census.tsv, rows writing inside the working directory",
        "the writer's own bytes or name move with no pixel changing: a clock in the container, a "
        "temp name it renames, or an append behind an unchecked delete -- three mechanisms, each "
        "grepped tree-wide, each returning a superset of the rows that reach it",
        [r["label"] for r in rows], kept,
        f"FITTED TO ITS CONTROL and worth less for it: the three mechanisms were found FROM the "
        f"three caught rows. #220's own looser predicate keeps {len(loose_writers())} of the 19, so what this module "
        f"actually knows is a bracket -- 0 to 15 rows missed -- and it publishes the tight end")


def window_openers() -> list[str]:
    """Rows whose own effect leaves more than one new window for the snapshot to choose between.

    The snapshot's 22 `img.*` terms are read off `WindowManager.getCurrentImage()`. A row that
    opens one window decides which one that is; a row that opens two leaves it to the window order,
    which is not a state of the row.
    """
    out = []
    for label, row in sc.half_a().items():
        moved = sc.terms(row["obs"], label).get("nimg")
        if not moved or ">" not in moved:
            continue
        before, after = moved.split(">", 1)
        try:
            if int(after) - int(before) >= 2:
                out.append(label)
        except ValueError:
            continue
    return sorted(out)


def bound_race() -> Bound:
    """Two races under one name. The window race is derived; the undo race has no query."""
    kept = window_openers()
    return Bound(
        "a race in the harness",
        "command-effects.a.tsv: the rows whose own `nimg` term rises by two or more",
        "the row opens MORE THAN ONE window, so which one the snapshot reads is decided by the "
        "window order rather than by the row",
        kept, kept,
        "UNDERIVABLE, one half: this class holds two mechanisms. `Orthogonal Views` is the window "
        "race and is covered; `*Tile`'s difference is the `undo` term APPEARING in one run and "
        "not the other, which is a fact about when the snapshot was taken and about no state a "
        "table records")


def bound_forever() -> Bound:
    """The reference's own `TIMED OUT` rows, and the predicate is the outcome.

    RUN ONE'S timeouts are deliberately not candidates, and the reason is the census's own classing
    rather than an oversight. `sampled_cells.run_one_outcome` inverts the digest and recovers four
    more rows that read `TIMED OUT` on the first run -- `Cache Sample Images ` and the three
    `GelAnalyzer` rows -- and every one of the four is classed somewhere else: the first timed out
    on connect timeouts (`the network`) and the three on a modal nothing answered
    (`a modal the dismisser may not see`). A row that times out because something outside it did
    not answer is not a row that does not terminate, so folding them in here would size this cause
    the way #220 sized `the desktop`.
    """
    rows = [label for label, row in sc.joined_rows().items() if row["outcome"] == "TIMED OUT"]
    return Bound(
        "the row does not terminate",
        "command-effects.tsv: the rows whose committed outcome is TIMED OUT",
        "the row runs until the per-command timeout stops it, so its cell records how far it got "
        "-- and how far that is cannot be a state",
        rows, rows,
        "the predicate drops nothing, which is the point: a row that times out has no cell to "
        "reproduce, so membership IS the risk")


def bound_channel() -> Bound:
    """Every snapshotting row, off a table that has held two of the answers since #178."""
    rows = unreset_channel.table()
    snapshotting = [label for label, row in sc.half_a().items()
                    if row["after_all"] != sc.join.NO_SNAPSHOT]
    kept = sorted({r["label"] for r in rows if r["in_changed"] == CHANNEL_IN_WINDOW})
    return Bound(
        "a channel outside the JVM",
        "unreset-channel.tsv over every snapshotting row: `sysclip` is in the snapshot map, so "
        "the witness is on all of them",
        "the row's `sysclip` reading moved inside its OWN measured window -- `in_changed`, which "
        "is what puts the channel's state into this row's fingerprint rather than into the gap "
        "between two rows",
        snapshotting, kept,
        "both missed rows are in half **b**, which the census cannot see: it compares two runs of "
        "specimen a. They needed no third sweep and no new predicate, only this join. AND THIS "
        "PREDICATE IS AN OBSERVATION RATHER THAN A PROPERTY, which makes it the weakest ceiling "
        "here after the writers': `in_changed` says the channel moved in these four launches, not "
        "that this row can move it, so its drops are a floor one level up. A property would be "
        "*which rows can reach a clipboard write* -- `outside_jvm`'s seven -- and that is refuted "
        "by the two rows kept here whose class holds no clipboard door at all. The cause resists "
        "a property because the writer is outside the JVM")


def opens_a_modal(klass: str) -> bool:
    """Whether a reference row's own class holds one of the doors the dismisser cannot see.

    Asked of the class's file directly rather than of a grep's file list, so a nested class and a
    class whose file is named for a sibling both resolve the way `klass` means them to.
    """
    if not klass or klass == "-" or not TREE.exists():
        return False
    path = TREE / (klass.replace(".", "/") + ".java")
    if not path.exists():
        return False
    source = _read_java(path)
    return any(door in source for door in MODAL_DOORS)


def bound_modal() -> Bound:
    """The rows taken after the dismisser parked, narrowed once and handed on: #187 and #209 own
    the three the census caught."""
    downstream = settle_and_sweep.downstream_labels()
    a = sc.half_a()
    kept = ([label for label in downstream if opens_a_modal(a[label]["klass"])]
            if TREE.exists() else list(downstream))
    return Bound(
        "a modal the dismisser may not see",
        f"settle_and_sweep.downstream_labels(): the rows taken after the sweep thread parked at "
        f"corpus row {settle_and_sweep.CHOOSER_INDEX}",
        f"the row's class can put a modal up at all -- one of {', '.join(MODAL_DOORS)} in the pinned tree",
        downstream, kept,
        f"handed to {MODAL_OWNERS}, which own it. The population is the contribution here: #220 recorded this "
        f"cause's candidate count as unknown and `settle_and_sweep` has derived it since #177")


BOUNDS = (bound_network, bound_desktop, bound_random, bound_writers,
          bound_race, bound_forever, bound_channel, bound_modal)


# ---------------------------------------------------------------- the asset
def bounds() -> list[Bound]:
    """Every derivation, run once. `build` and `findings` share this rather than each calling the
    eight functions again -- a `Bound` is eight table reads and the check wants them side by side.
    """
    return [fn() for fn in BOUNDS]


def build(bs: list[Bound] | None = None) -> list[dict[str, str]]:
    got = caught()
    out = []
    for b in (bounds() if bs is None else bs):
        hits = got.get(b.cause, [])
        out.append({
            "cause": b.cause,
            "candidates": str(len(b.candidates)),
            "source": b.source,
            "keeps": str(len(b.kept)),
            "drops": str(len(b.candidates) - len(b.kept)),
            "caught": str(len(hits)),
            "missed": str(len(b.missed)),
            "missed_labels": ";".join(b.missed) or "-",
            "cross_labels": ";".join(b.cross) or "-",
            "underivable": ";".join(sorted(UNDERIVABLE.get(b.cause, {}))) or "-",
            "predicate": b.predicate,
        })
    return out


def render(rows: list[dict[str, str]]) -> str:
    lines = ["\t".join(COLUMNS)]
    lines.extend("\t".join(r[c] for c in COLUMNS) for r in rows)
    return "\n".join(lines) + "\n"


def committed() -> str:
    """The asset as content, NOT as bytes -- `read_text` translates newlines on the way in.

    This repo is developed with `core.autocrlf=true` and `.gitattributes` opts only three paths out
    of it, so a fresh clone checks this file out CRLF while `--write` writes it LF. Comparing with
    `newline=""` would then read red on somebody else's machine and green here, which is the
    failure `.gitattributes`' own first comment block was written about. `outside_jvm` reads its
    asset this way; `sampled_cells` and `cell_reproducibility` do not, and that is theirs to fix.
    """
    return ASSET.read_text(encoding="utf-8") if ASSET.exists() else ""


def missed_rows(rows: list[dict[str, str]] | None = None,
                in_scope: bool = False) -> list[str]:
    """The distinct labels a predicate keeps and two runs did not catch.

    DISTINCT, because the per-cause figures are `(cause, row)` pairs and a row can reach two
    causes -- `Select Next Lane` is both a row that does not terminate and a row taken after the
    dismisser parked. Summing the columns counts it twice, which is the arithmetic every table in
    this repo gets wrong once.

    `in_scope` drops the modal family, which #220 puts out of scope and %s own: including its 22
    in a figure headed *what two runs missed* would read as this ticket's finding and is somebody
    else's.
    """
    rows = build() if rows is None else rows
    out = set()
    for r in rows:
        if in_scope and r["cause"] == "a modal the dismisser may not see":
            continue
        if r["missed_labels"] != "-":
            out.update(r["missed_labels"].split(";"))
    return sorted(out)


missed_rows.__doc__ = missed_rows.__doc__ % MODAL_OWNERS


def counts(rows: list[dict[str, str]] | None = None) -> dict[str, int]:
    rows = build() if rows is None else rows
    return {
        "causes": len(rows),
        "candidates": sum(int(r["candidates"]) for r in rows),
        "keeps": sum(int(r["keeps"]) for r in rows),
        "caught": sum(int(r["caught"]) for r in rows),
        "missed": sum(int(r["missed"]) for r in rows),
        "rows_missed": len(missed_rows(rows)),
        "rows_missed_in_scope": len(missed_rows(rows, in_scope=True)),
        "loose_writers": len(loose_writers()),
    }


# ---------------------------------------------------------------- the report
def report(rows: list[dict[str, str]] | None = None) -> str:
    rows = build() if rows is None else rows
    by = {r["cause"]: r for r in rows}
    got = counts(rows)
    out = [f"cause-bounds: {got['causes']} causes; {got['candidates']} (cause, row) candidate "
           f"pairs derived from committed tables and the pinned tree, {got['keeps']} kept by a "
           f"predicate.",
           f"  {got['rows_missed_in_scope']} DISTINCT rows two runs did not catch, in scope; "
           f"{got['rows_missed'] - got['rows_missed_in_scope']} more handed to {MODAL_OWNERS}.",
           "  The per-cause columns below are pairs and a row can reach two causes, so they sum "
           "to more than that.", ""]
    for cause in ORDER:
        r = by[cause]
        out.append(f"  {cause}")
        out.append(f"      {r['candidates']:>4} candidates   {r['source']}")
        out.append(f"      {r['keeps']:>4} kept  {r['drops']:>4} dropped  "
                   f"{r['caught']:>3} caught by two runs  {r['missed']:>3} missed")
        if r["missed_labels"] != "-":
            for label in r["missed_labels"].split(";"):
                out.append(f"           MISSED  {label}")
        if r["cross_labels"] != "-":
            for label in r["cross_labels"].split(";"):
                out.append(f"           ALSO    {label}  (the census has it under "
                           f"{census_mod.CENSUS[label]!r})")
        for label, why in sorted(UNDERIVABLE.get(cause, {}).items()):
            out.append(f"           NO QUERY  {label}  {why.split('.')[0]}.")
        out.append("")
    out.append("a predicate that drops a row says the row cannot reach the cause through the")
    out.append("mechanism named here. It does not say the cell is a state.")
    return "\n".join(out)


def throughput() -> tuple[float, list[tuple[float, str]], list[tuple[float, str]]]:
    """`(aggregate, above, below)` -- the timing corroboration, and it only reaches part way.

    `Cache Sample Images ` fetches all 36 sample files, so its own committed `ms` and
    `samples-cache.tsv`'s byte total are this box's measured rate for exactly these bytes. Divide
    each sample row's file size by its own `ms` and a row implying MORE than that did not fetch.

    Latency alone was tried first and is refused: a row's floor is the window-open and settle cost,
    ~80 ms whatever the size, so `Nile Bend` reads longer off a cached 2 MB JPEG than `URL...`
    reads off a real fetch. The corroboration is bytes per ms, it covers the large rows only, and
    it is a SECOND witness -- `openCachedImage` is the mechanism and this is the arithmetic that
    agrees with it.
    """
    cache, a = sample_cache(), sc.half_a()
    total = sum(cache.values())
    ms = int(a["Cache Sample Images "]["ms"])
    aggregate = total / ms / 1000.0
    above, below = [], []
    for row in outside_jvm.build():
        if row["klass"] != "ij.plugin.URLOpener" or row["arg"] in ("cache", ""):
            continue
        size = cache.get(basename(row["arg"]))
        if size is None:
            continue
        rate = size / int(a[row["label"]]["ms"]) / 1000.0
        (above if rate > aggregate else below).append((rate, row["label"]))
    return aggregate, sorted(above, reverse=True), sorted(below, reverse=True)


def loose_text() -> str:
    loose = loose_writers()
    tight = bound_writers()
    out = ["the predicates this module refuses, and the count that refuses each:", "",
           "  #220's writer predicate -- does the row's own write land in `files`?",
           f"      keeps {len(loose)} of 19 and drops 1 ({sorted(set(x['label'] for x in write_census.census() if int(x['inside_w']) > 0) - set(loose))}),",
           "      so it is a bracket rather than a bound. The mechanism predicate keeps "
           f"{len(tight.kept)}.", ""]
    rows = [r for r in outside_jvm.build() if r["door"] == "network"]
    scored = [r["label"] for r in rows if r["reaches"] == "no"
              and r["label"] in census_mod.CENSUS]
    out.append("  `outside-the-jvm.tsv`'s `reaches` column as the network predicate")
    out.append(f"      scores {len(scored)} of the {len(scored)} network rows the census MEASURED "
               f"as unreachable: {scored}.")
    out.append("      Sound about the door it names, at depth zero, and not this question.")
    out.append("")
    a = sc.half_a()
    aggregate, above, below = throughput()
    slowest = max((int(a[l]["ms"]), l) for _r, l in above + below)
    out.append("  the row's committed `ms` alone as a fetch detector")
    out.append(f"      refused: {slowest[1]!r} reads {slowest[0]} ms off a CACHED file and "
               f"`URL...` reads {a['URL...']['ms']} ms off a real fetch,")
    out.append("      so latency alone does not separate them -- a row's floor is the "
               "window-open and settle cost.")
    out.append("")
    out.append("  bytes per ms, which is the one that survives, and only part way")
    out.append(f"      `Cache Sample Images ` fetched all {len(sample_cache())} files in "
               f"{a['Cache Sample Images ']['ms']} ms, so this box's measured rate for exactly "
               f"these bytes is {aggregate:.1f} MB/s.")
    out.append(f"      {len(above)} of the {len(above) + len(below)} sample rows imply MORE than "
               f"that and so cannot have fetched; it is silent on the other {len(below)}.")
    for rate, label in above:
        out.append(f"        {rate:8.1f} MB/s  {label}")
    return "\n".join(out)


# ---------------------------------------------------------------- the check
def findings(rows: list[dict[str, str]] | None = None,
             bs: list[Bound] | None = None) -> list[str]:
    bs = bounds() if bs is None else bs
    rows = build(bs) if rows is None else rows
    by_cause = {b.cause: b for b in bs}
    out = []
    seen = {r["cause"] for r in rows}

    for cause in census_mod.CLASSES:
        if cause not in seen:
            out.append(f"uncovered: {cause!r} is a cause of the census and no bound derives its "
                       f"population. Derive it, or record it underivable with the reason.")
    for cause in sorted(seen - set(census_mod.CLASSES)):
        out.append(f"spare: this module bounds {cause!r} and `cell_reproducibility.CLASSES` does "
                   f"not name it -- the vocabulary has one owner and it is not this file")
    if set(ORDER) != seen:
        out.append(f"order: ORDER names {sorted(set(ORDER) ^ seen)} and the derivations do not")

    got = caught()
    for r in rows:
        hits = set(got.get(r["cause"], []))
        b = by_cause[r["cause"]]
        declared = UNDERIVABLE.get(r["cause"], {})
        stray = sorted(hits - set(b.candidates) - set(declared))
        if stray:
            out.append(f"control: {r['cause']!r} was measured on {stray} and this module's "
                       f"candidate population does not hold them. A population that misses a row "
                       f"the census caught is sized against the wrong question.")
        dropped = sorted((hits & set(b.candidates)) - set(b.kept) - set(declared))
        if dropped:
            out.append(f"keeps: {r['cause']!r}'s predicate DROPS {dropped}, which two runs "
                       f"measured as irreproducible through exactly this cause. A predicate that "
                       f"drops its own control is refuted by it -- narrow it differently, or "
                       f"declare the row in UNDERIVABLE with the mechanism it cannot reach.")
        for label, why in sorted(declared.items()):
            if label in b.kept:
                out.append(f"stale: UNDERIVABLE exempts {label!r} from {r['cause']!r} and the "
                           f"predicate now keeps it. Delete the exemption -- it says {why[:60]}...")
            elif label not in hits:
                out.append(f"unmeasured: UNDERIVABLE exempts {label!r} from {r['cause']!r} and "
                           f"the census does not hold it under that cause, so there is nothing "
                           f"for the exemption to be about")

    # The refusal the header turns on, asserted rather than written: `outside_jvm.reaches` scores
    # both measured network rows unreachable, which is why it is not the network predicate.
    network = [r for r in outside_jvm.build() if r["door"] == "network"]
    measured = [r for r in network if r["label"] in census_mod.CENSUS]
    if not measured or any(r["reaches"] != "no" for r in measured):
        out.append("depth: `outside_jvm.reaches` no longer scores every measured network row "
                   "`no`, so the refusal this module's network predicate rests on has gone. "
                   "Re-read it before quoting the header.")

    cache = sample_cache()
    if len(cache) != int(interlaunch.PROBED["samples_files"]):
        out.append(f"cache: samples-cache.tsv's `before` snapshot holds {len(cache)} files and "
                   f"`interlaunch.PROBED` says {interlaunch.PROBED['samples_files']}")
    if uncached_sample_arms() != sorted(NOT_A_SAMPLE_NAME):
        out.append(f"cached: the `URLOpener` arms whose basename the sample cache does NOT hold "
                   f"are {uncached_sample_arms()}, and the network narrowing rests on their being "
                   f"exactly {sorted(NOT_A_SAMPLE_NAME)} -- every other arm is a filename in the "
                   f"committed cache and therefore short-circuits before any URL is opened")
    terminal, why = interlaunch.cache_is_terminal()
    if not terminal:
        out.append(f"fixedpoint: the sample cache is no longer at a fixed point ({why}), so the "
                   f"network predicate's input moved and its 36 drops are unsound")
    url = sc.half_a().get("URL...")
    if url is not None:
        title = sc.terms(url["after_all"], "URL...").get("img.title")
        if title != URL_DIALOG_DEFAULT:
            out.append(f"dialog: `URL...` opened {title!r} and URL_DIALOG_DEFAULT says "
                       f"{URL_DIALOG_DEFAULT!r} -- the one row whose fetch is the dialog's own "
                       f"default, and the reading of URLOpener.java:18 rests on it")

    if TREE.exists():
        robots = robot_classes()
        if robots != ["ij/plugin/ScreenGrabber.java"]:
            out.append(f"robot: the pinned tree's screen-capture classes are {robots} and the "
                       f"desktop cause is sized on there being exactly one")
        # A count of CLASSES passed while the per-arm reading under it was wrong, which is how
        # `Capture Image` was dropped. This is the finer grain the class count could not see.
        if len(robot_sites()) != SCREEN_ROBOT_SITES:
            out.append(f"sites: ScreenGrabber has {len(robot_sites())} `new Robot()` sites at "
                       f"{robot_sites()} and the desktop predicate rests on there being "
                       f"{SCREEN_ROBOT_SITES}, one per method, both reachable -- which is why it "
                       f"drops no arm")
        drawn = grep_tree(r"new Random\(\)|Math\.random\(\)")
        if sorted(drawn) != sorted(RANDOM_FILES):
            out.append(f"random: the pinned tree's unseeded-draw files are {sorted(drawn)} and "
                       f"`RANDOM_FILES` -- which is what the randomness cause's `source` line "
                       f"says its population was read out of -- holds {sorted(RANDOM_FILES)}")
        for name, (scan, expect) in MECHANISM_SCANS.items():
            hits = scan()
            if expect not in hits:
                out.append(f"scan: the tree-wide scan for {name!r} no longer returns {expect}, "
                           f"which is the file the mechanism was read out of. It returns {hits}.")
        spare = [r for r in write_census.census()
                 if r["klass"] == "ij.plugin.frame.RoiManager" and int(r["events"]) == 0]
        if "ij/plugin/frame/RoiManager.java" not in zip_entry_sites() or not spare:
            out.append("superset: the ZipEntry scan's spare has gone -- it returns "
                       "RoiManager.java, whose row backs a reference command and wrote zero "
                       "bytes, and that pair is what shows the scan was not narrowed until only "
                       "the answer remained")
        for (klass, arg), (_name, _why) in WRITE_MECHANISMS.items():
            if not any(r["klass"] == klass and r["arg"] == arg
                       for r in write_census.census()):
                out.append(f"mechanism: WRITE_MECHANISMS rules ({klass}, {arg}) and no row of "
                           f"write-census.tsv has that arm")
        for label in NEW_IMAGE_ROWS:
            row = sc.joined_rows().get(label)
            if row is None:
                out.append(f"newimage: {label!r} is the measurement that refuses NewImage's "
                           f"unseeded fill and the reference no longer holds it")
                continue
            px_a = sc.terms(row["after_a"], label).get("img.px")
            px_b = sc.terms(row["after_b"], label).get("img.px")
            if px_a is None or px_a != px_b:
                out.append(f"newimage: {label!r} carries {px_a} and {px_b} across the two halves, "
                           f"so the measurement refusing NewImage's noise fill has gone")
    else:
        # unfireable: a NOTE. Every test that reaches check() runs where the tree is present, and
        # the three clauses above are skipped exactly where this one fires.
        out.append(f"NOTE no pinned tree at {TREE.relative_to(ROOT).as_posix()}; the desktop, "
                   f"writer and randomness derivations did not read it")

    park = settle_and_sweep.CHOOSER_INDEX
    if len(settle_and_sweep.downstream_labels()) != settle_and_sweep.DOWNSTREAM:
        out.append(f"downstream: the rows after corpus {park} are "
                   f"{len(settle_and_sweep.downstream_labels())} and `settle_and_sweep.DOWNSTREAM` "
                   f"says {settle_and_sweep.DOWNSTREAM}")

    got_counts = counts(rows)
    for name, want in PINS.items():
        if got_counts[name] != want:
            out.append(f"pin: {name} is {got_counts[name]} and PINS says {want}. Say what moved.")

    if committed() != render(rows):
        out.append("asset: docs/wayfinder/cause-bounds.tsv is not what this module derives. "
                   "Run --write and say what moved.")
    return out


def check(quiet: bool = False) -> int:
    bs = bounds()
    bad = findings(build(bs), bs)
    if not quiet:
        for line in bad:
            print(f"  FAIL  {line}")
        print(f"\n{len(bad)} finding(s)")
        print("NOT checked, and not checkable by any query over these tables: whether a PREDICATE "
              "is right. A predicate is a mechanism somebody named, and it is short by however "
              "many mechanisms nobody did -- which is `outside_jvm`'s own admission, one level up.")
    return 1 if bad else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help="write the bounds table")
    parser.add_argument("--check", action="store_true", help="the bounds still hold")
    parser.add_argument("--loose", action="store_true",
                        help="the predicates this module refuses, with their counts")
    args = parser.parse_args(argv)

    if args.loose:
        print(loose_text())
        return 0

    rows = build(bounds())
    if args.write:
        with open(ASSET, "w", encoding="utf-8", newline="\n") as _fh:
            _fh.write(render(rows))
        print(f"wrote {ASSET.relative_to(ROOT).as_posix()}  ({len(rows)} rows)")
        return 0

    print(report(rows))
    if args.check:
        return check()
    return 0


if __name__ == "__main__":
    sys.exit(main())
