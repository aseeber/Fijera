"""What the harness owes a channel it cannot reset (#178), derived from the committed halves.

    .venv/Scripts/python.exe tools/unreset_channel.py            # the report
    .venv/Scripts/python.exe tools/unreset_channel.py --check    # the ratchets
    .venv/Scripts/python.exe tools/unreset_channel.py --trace    # every row's reading
    .venv/Scripts/python.exe tools/unreset_channel.py --run DIR  # another pair of halves
    .venv/Scripts/python.exe tools/unreset_channel.py --write    # re-derive the asset

Zero launches. Every number below comes out of `docs/wayfinder/command-effects.a.tsv` and `.b.tsv`,
which have carried the answer all along in a column nothing was reading. Row numbers are 1-based
and include the two control rows, which is `settle_and_sweep.corpus_index`'s convention; `check()`
asserts the two modules agree on a shared row rather than leaving that to be noticed.

THE QUESTION, AND THE ANSWER
----------------------------
[#178](https://github.com/aseeber/PyFiji/issues/178) asked what the harness owes a channel it
cannot reset. `reset()` clears ij1's *internal* clipboard (`ImagePlus.resetClipboard()`,
`command_effects.js:1948`) and cannot clear Windows'.
[#156](https://github.com/aseeber/PyFiji/issues/156) found one row of the reference recording
another specimen's pixels through it and put the obvious remedy to the human, who refused it:
setting a known value would destroy whatever the operator had copied, on every run, on the one
Windows desktop. `run_order_tiers.py` then wrote the next remedy down as its FIX -- *normalise the
channels you cannot clear, and pay for another re-take*.

**That prescription is refuted here, and the refutation is what four launches did to one key.**
A normalisation is a value you establish and then rely on; this channel does not hold still long
enough to be relied on, and it does not fail the same way twice:

    launch          inherited at row 1        foreign writes   races   ownership flips
    run 1, a        text:df8a414f                          0       0                 0
    run 1, b        image:16x16:3cbc0a77                   0       0                 1
    committed, a    text:404dd7b1                          0       1                 0
    committed, b    image:16x16:3cbc0a77                   2       0                 0

Four launches of one design, four different desktops. Both b launches inherited the a launch's
16x16 crop **before running a command**, which is the contamination reproduced rather than
observed once. And what the harness owes is three things, none of them a reset:

1. **A witness on every row** -- which it already writes and which nothing read. `sysclip` is in
   `after_all` on all 420 snapshotting rows of each half. The *joined* table drops it on 420 of
   424, because `afterSide`'s union is *what a row moved*, and a row that only ever **reads** the
   channel is by construction the row that cannot show it. So the whole trajectory was measured
   and unqueryable: `CONTEXT.md`'s hundred-and-twenty-third caution one turn on, where the missing
   half is not the witness but the reader.
2. **An honest witness**, which this one was not. Half of every launch's readings were a value the
   next launch proves wrong -- see below.
3. **A name on the cell whose input it is**, so a build ticket asserts against a clipboard its own
   test sets rather than against a cell the desktop authored. That name already exists and already
   fires; see WHAT A PORT SEES.

WHAT NO ROW EXPLAINS
--------------------
`sysclip` moved inside the measured window of five rows across the two committed halves. Two are
`Edit > Copy to System`, whose class holds the clipboard door and whose arm reaches it -- derived
from `outside_jvm.EXIT_SITES` and `outside_jvm.ARMS` rather than listed here. The other three:

    half a  row  65  Home                  -> ERR:IllegalStateException   SimpleCommands
    half b  row  32  Neuron (5 channels)   -> text:25f7407c               URLOpener
    half b  row 192  Start Animation [\\]  -> text:74bde607               Animator

None of those classes contains any of `outside_jvm.DOORS["clipboard"]`, and ij1's nine
`setContents` sites are all behind a window's own Copy action or a macro function, none of them on
a path either row can take. `Home` reads cleanly in the other half, so the lock is the instant and
not the row; that it is one of eight rows whose whole effect is to start a foreign process
(`Desktop.open`) is a reading of *why* that instant, not a measurement of it. The
`IllegalStateException` is the load-bearing one: a read of a clipboard this JVM owns never opens
the native one, so a lock means a **foreign process** had it open.

THE WITNESS LIES WHILE YOU OWN IT, AND THE OTHER LAUNCH IS THE PROOF
-------------------------------------------------------------------
`ij.plugin.Clipboard` is itself the `Transferable` it puts on the clipboard, and its
`getTransferData` (`Clipboard.java:157-173`) is **lazy and live**: it renders from `gImp`, the
`ImagePlus` that was current when `copyToSystem` ran (`:103`), cropping by whatever ROI that image
carries *at read time*. The harness's own `reset()` closes every image, `ImagePlus.flush()`
(`:2486-2502`) nulls both `ip` and `img`, and `getImage()` (`:597-601`) then returns null. So one
row after the door row, and for the rest of the launch:

    half a  row  93  Copy to System   text:404dd7b1 -> image:16x16:3cbc0a77   the row's own write
    half a  row  94  Paste            image:16x16:3cbc0a77 -> image:null       the reset's flush
    half a  rows 94..424                                     image:null       329 readings

**That value is wrong, and the next launch measured it.** Launch b's control row -- before any
command ran, in a different process, with launch a's JVM dead -- read `image:16x16:3cbc0a77`, the
digest launch a had published at row 93. The bytes were in the OS clipboard the whole time. So
`image:null` is not a state of the channel; it is what a JVM sees when it asks *itself* for a
clipboard it still owns and the object behind it has been flushed. **426 of the 840 readings in
the committed reference are that value.**

And the flip is reversible **without the content changing**, which is the sharpest form of the
finding. In the first run's b launch the value went back from `image:null` to the exact digest that
launch had published, between two rows, with no row responsible and no content change possible --
the digest is identical. The only thing that changed is *which object answered the read*: Java
drops its local transferable when it loses ownership, and then reads its own published bytes off
the native clipboard and gets the right answer. **A witness you own is a witness of your own
object, not of the channel.**

The row it happened on is `Process > Batch > Measure...`, corpus **340** -- the same row where
[#177](https://github.com/aseeber/PyFiji/issues/177) measured the dialog dismisser parking itself
for the rest of the launch. One row, two always-on components, and neither failure visible at the
row. That the row opens a Swing `JFileChooser` through the Windows shell is a plausible cause for
both and is a reading; what is measured is that the reader changed there.

Two consequences worth keeping apart. For **another application** nothing is wrong: the bytes
survived the death of the owning JVM, which is a measurement and not a reading of `sun.awt`. For
**the harness** the reading was unsound in exactly the interesting place, so the getter now names
the object that returned null instead of asserting a state (`command_effects.js`, `sysclip`).

WHY NOT SAVE THE CLIPBOARD AND PUT IT BACK -- AND THE OBJECTION THAT DID NOT SURVIVE
-----------------------------------------------------------------------------------
The strongest design that is *not* a normalisation is save / set / run / restore, per row. The
obvious objection is that the restore is lossy, and **that objection was measured and it failed**:
a plain-text clipboard on this desktop offers **28** flavours and Java's own `SystemFlavorMap`
names a native for **all 28** (read-only probe, nothing written). So the reason to refuse is not
that the restore would lose formats. It is three other things:

  * the human refused a harness that writes the operator's clipboard at all (#156), and that
    decision is not this module's to overturn;
  * the read that must come *first* throws while a foreign process holds the clipboard -- measured
    once in 424 rows -- and a save that fails is a clipboard destroyed rather than a reading lost;
  * it buys one row's cell, and PyFiji's own test can set its own clipboard for free.

The 28 is one clipboard at one moment; a clipboard from a spreadsheet or a browser is unmeasured,
which is worth saying because that count is the *reason the objection failed* rather than a general
fact about clipboards.

WHAT THIS SETTLES ABOUT THE TWO ROWS
------------------------------------
`File > New > System Clipboard` (`arg=showsys`, corpus row 7) has no input the harness chose, and
the halves show it directly:

    half a  the clipboard held text left from before the launch, so the row opened an `Editor`
            (`Clipboard.java:134-141`) and moved one field: `wins=Results>Results|Clipboard`
    half b  the clipboard held launch a's 16x16 crop, so the row opened it as an image
            (`:119-133`) and moved 22 fields

**Specimen b's arm records specimen a's pixels, and the reference now proves it against itself:**
`img.px=95e1f19c>3cbc0a77` on that row's b arm, and `sysclip=text:404dd7b1>image:16x16:3cbc0a77`
on `Copy to System`'s a arm -- one equality between two committed cells, where #156 needed a source
model to predict the digest. So the tier `specimen-dependent` stands over a cell whose two arms
differ because the *desktop* differed. `run_order_tiers.KNOWN` owns that, under the cause
`a channel outside the JVM`, and this module is the reader that entry now points at.

`Edit > Copy to System` (`arg=scopy`, corpus row 93) is **not** `excluded()`, and #178 asked
whether it should be. Three measured reasons:

  * it is the only row in the reference that evidences the write door at all, and both of its
    digests were predicted from source by #156 *before* either was measured -- the strongest
    control this reference owns;
  * excluding it cannot make the reader row reproducible, because launch b's clipboard was already
    launch a's crop **at row 1**, before any row ran. Whatever a launch inherits, it inherits from
    outside itself, and both b launches inherited the same thing;
  * its own cell is correct and reproduces: the image half of it is `3cbc0a77` and `ef51ed10` in
    both runs. Only the *pre*-value moved between runs, and the pre-value is the desktop.

Run order is therefore enough, and what was missing was never an exclusion -- it was a reader.

WHAT A PORT SEES, AND IT IS ALREADY LIVE
----------------------------------------
`command_survey.PRODUCED` does not answer `sysclip`, so `observable` raises `Unmeasured` rather
than comparing 20 fields out of 21. That valve was built by #156 against a day when some row would
carry the key -- and **four committed rows carry it now**: `Neuron (5 channels)`, `Home`,
`Copy to System` and `Start Animation [\\]`. The comment saying no row carries it yet was already
wrong when this ticket opened, so a build ticket meeting any of those four gets a refusal today.

That is the right refusal and the wrong shape of answer, because the cell's *input* is the desktop:
producing the key in PyFiji would mean asserting against the operator's clipboard. What a build
ticket should assert on those four rows instead is
[#188](https://github.com/aseeber/PyFiji/issues/188)'s question, and the four rows are named on it.
`check()` fails if `sysclip` ever joins `PRODUCED`, because that turns a refusal into a comparison
against the desktop without anyone deciding to.

WHAT THIS DOES NOT SETTLE
-------------------------
* **~~Whether PyFiji should reproduce the lazy transferable.~~ SETTLED by
  [#211](https://github.com/aseeber/PyFiji/issues/211): it should not.** ij1's clipboard image dies
  with its `ImagePlus` for any in-JVM reader, so ij1 itself answers
  `File > New > System Clipboard` with *"Unable to convert image on system clipboard"*
  (`Clipboard.java:122`) after its own `Copy to System` if the copied image has closed since. Qt's
  clipboard is eager, and the ruling is that **PyFiji is too**: the render happens once, at copy
  time. The reading this module left open was that the choice was fidelity against convenience;
  what settled it is a count neither ticket had taken -- ij1 publishes to the system clipboard from
  **nine** sites and **seven of them are eager**, and the two that are not are both
  `ij.plugin.Clipboard`'s. `tools/clipboard_fidelity.py` is the ruling, and the module above is one
  of its premises rather than one of its open questions.
* **The re-take.** The `sysclip` getter changed, so the cells carrying the key change with it, and
  the halves are not re-driven here for the reason #177 gave and
  [#209](https://github.com/aseeber/PyFiji/issues/209) owns. Two predictions are on that ticket,
  and one of them is the class name in `image:null@...`: it should read `ij.plugin.Clipboard`,
  which is derived from `Clipboard.java:106` passing `this` and is the one detail of this ruling
  that no committed byte measures.
* **The other channels that outlive a JVM.** This module's population is one key.
  [#186](https://github.com/aseeber/PyFiji/issues/186) owns the question of what else does.
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import outside_jvm  # noqa: E402

ROOT = HERE.parent
WAYFINDER = ROOT / "docs" / "wayfinder"
ASSET = WAYFINDER / "unreset-channel.tsv"

#: Pins the asset, so an edit by hand to the table goes red rather than quiet.
DIGEST = "2a99c48c9badb8ce4172b71f3e2836a102f0b77030ee33e41928f793b0baf603"

#: The one key this module reads. `command_effects.js`'s `KEYS` has it; #156 added it read-only.
KEY = "sysclip"

COLUMNS = ("half", "row", "label", "klass", "arg", "kind", "in_changed", "from", "to", "why")

#: The rows per half, and the four `NOT RUN` rows that never took a snapshot. A census over 848
#: cells with 8 of them absent has a different denominator from one over 840, and this is the kind
#: of arithmetic that gets quoted years later.
ROWS_PER_HALF = 424
NO_SNAPSHOT_PER_HALF = 4
READINGS = (ROWS_PER_HALF - NO_SNAPSHOT_PER_HALF) * 2

#: The two rows the ruling is about, 1-based in either half.
READER = ("System Clipboard", 7)
DOOR = ("Copy to System", 93)

#: The row on which `reset()` -- not a command -- moves the channel, in every launch measured. It
#: is the row after the door row, and `sysclip` is absent from its `changed` list, which is what
#: says the move happened between the rows rather than inside one.
RESET_ROW = 94

#: `settle_and_sweep`'s chooser row, and the row where the first run's b launch changed hands.
#: Cross-checked against that module so two readings of one table cannot count rows differently.
CHOOSER = ("Measure...", 340)

#: What each launch inherited before it ran a command -- the control row's reading. Launch a's is
#: text nobody in this repo wrote; launch b's is launch a's crop, which is the contamination
#: measured at the earliest point it can be seen.
CARRY = {"a": "text:404dd7b1", "b": "image:16x16:3cbc0a77"}

#: Each specimen's 16x16 crop as `Copy to System` publishes it. #156 derived both from source
#: before either was measured; two runs have now carried them.
CROP = {"a": "3cbc0a77", "b": "ef51ed10"}

#: The value an in-JVM read returns once `reset()` has flushed the `ImagePlus` the clipboard's
#: transferable renders from, and how many readings of each half are it. Half the reference.
OWNED_VALUE = "image:null"
OWNED = {"a": 329, "b": 97}

#: The committed pair's events that no row's arm explains: two value replacements inside a measured
#: window, and one read that lost a race to a foreign process. Counted apart because a failed
#: reading is not a movement, and neither is a change of reader.
UNATTRIBUTABLE = 2
RACES = 1
OWNERSHIP = 0

#: Every text value the channel held that nothing in this repo wrote. Named rather than counted so
#: a fourth one arriving is a finding rather than a bigger number.
FOREIGN_TEXT = ("text:404dd7b1", "text:25f7407c", "text:74bde607")

#: THE FIRST OF #185's TWO RUNS, WHICH IS THE CONTROL THIS RULING WOULD OTHERWISE NOT HAVE.
#: Its halves were never committed -- the second run's are what `docs/wayfinder` carries -- so this
#: cannot be a ratchet on tracked bytes, and `check()` says so out loud when the directory is gone
#: rather than passing over it. While it is there, the two runs disagree on the *pre*-value of the
#: door row's cell in both launches and agree on everything the specimen decides, which is the whole
#: claim of this module in one comparison.
FIRST_RUN_DIR = ROOT / "build" / "cef185" / "cef"
FIRST_RUN = {
    "a": {"carry": "text:df8a414f",
          "door": 1, "reset": 1, "unattributable": 0, "race": 0, "ownership": 0},
    "b": {"carry": "image:16x16:3cbc0a77",
          "door": 1, "reset": 1, "unattributable": 0, "race": 0, "ownership": 1},
}

#: The objection to save-and-restore that was measured and did not survive: a plain-text clipboard
#: on this desktop offers 28 flavours and Java's `SystemFlavorMap` names a native for all 28. One
#: clipboard at one moment, read-only, and it is the reason the objection failed rather than a
#: general fact about clipboards.
FLAVOURS = 28
FLAVOURS_NAMEABLE = 28

#: `run_order_tiers` prescribed a fix this module refutes, and the correction is pinned from both
#: sides: the live form of the prescription must be gone, and the entry must name this module.
#:
#: **The negative pin is on the PREFIXED form on purpose.** The corrected entry quotes what it used
#: to say -- that is how this repo retires a claim rather than deleting it -- so a detector matching
#: the bare sentence fires on the correction itself. Same trap #177 solved by stripping comments
#: before searching harness source: a document about a defect contains the defect, and a ratchet has
#: to match the live form and not the quoted one.
REFUTED_FIX = "FIX: the precondition must NORMALISE the channels it cannot clear"
REFUTED_BY = "unreset_channel"

KINDS = ("carry", "door", "unattributable", "reset", "race", "recovered", "ownership")


# ---------------------------------------------------------------- reading a pair of halves
def half(name: str, base: pathlib.Path = WAYFINDER) -> list[dict[str, str]]:
    with (base / ("command-effects.%s.tsv" % name)).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def reading(row: dict[str, str], key: str = KEY) -> str | None:
    """The row's after-value for `key`, or None for a pass that took no snapshot.

    `after_all` is `afterSide` over every field, so an unchanged key is present here and absent
    from the joined table's `after_a`/`after_b`. That difference is the whole reason this exists.
    """
    blob = row["after_all"]
    if blob == "<no snapshot>":
        return None
    for part in blob.split("; "):
        k, _, v = part.partition("=")
        if k == key:
            return v
    return None


def moved_in_row(row: dict[str, str], key: str = KEY) -> bool:
    """Whether the row's own measured window moved the key, off the `changed` column."""
    return key in (row["changed"] or "").split(",")


def clipboard_classes() -> set[str]:
    """The classes under `ij/` with a clipboard door, derived from `outside_jvm.EXIT_SITES`."""
    return {k for k, doors in outside_jvm.EXIT_SITES.items() if "clipboard" in doors}


def reaches_door(row: dict[str, str]) -> bool:
    """Whether this row's arm reaches the clipboard door -- `outside_jvm`'s own narrowing."""
    if row["klass"] not in clipboard_classes():
        return False
    return outside_jvm.arm_for(row["klass"]).reaches(row["arg"]) == "yes"


# ---------------------------------------------------------------- the trajectory
def moves(name: str, base: pathlib.Path = WAYFINDER) -> list[dict[str, str]]:
    """Every movement of the channel across one launch, classified into `KINDS`.

    Three of the seven kinds are not movements of the channel at all, and folding them in would
    report a channel that changed when nothing did: a `race` is a read that threw, a `recovered` is
    the next read succeeding, and an `ownership` flip is the same bytes answered by a different
    object. Keeping them apart is what makes `unattributable` mean something.
    """
    rows = half(name, base)
    out: list[dict[str, str]] = []
    prev: str | None = None
    published: str | None = None
    for i, row in enumerate(rows, 1):
        v = reading(row)
        if v is None or v == prev:
            continue
        if prev is None:
            kind, why = "carry", ("what the launch inherited before it ran a command; no row and "
                                  "no reset can have produced it")
        elif v.startswith("ERR:"):
            kind, why = "race", ("the read threw, so a foreign process had the native clipboard "
                                 "open; a read of a clipboard this JVM owns never opens it")
        elif prev.startswith("ERR:"):
            kind, why = "recovered", ("the next read succeeded and returned what stood before the "
                                      "race, so the race cost a reading and not a value")
        elif prev == OWNED_VALUE and v == published:
            kind, why = "ownership", ("back to the digest this launch published, between rows, "
                                      "with no content change possible -- the JVM lost ownership "
                                      "and now reads its own published bytes off the native "
                                      "clipboard instead of its own flushed object")
        elif not moved_in_row(row):
            kind, why = "reset", ("`sysclip` is not in this row's `changed`, so the move happened "
                                  "between the rows -- in `reset()`, which flushed the ImagePlus "
                                  "the clipboard's transferable renders from")
        elif reaches_door(row):
            kind, why = "door", ("the row's own arm reaches the clipboard door, per "
                                 "outside_jvm.ARMS")
            published = v
        else:
            kind, why = "unattributable", ("the class holds no clipboard door, so the write came "
                                           "from outside anything this row can call")
        out.append({"half": name, "row": str(i), "label": row["label"], "klass": row["klass"],
                    "arg": row["arg"], "kind": kind,
                    "in_changed": "yes" if moved_in_row(row) else "no",
                    "from": "" if prev is None else prev, "to": v, "why": why})
        prev = v
    return out


def trajectory(base: pathlib.Path = WAYFINDER) -> list[dict[str, str]]:
    return moves("a", base) + moves("b", base)


def census(name: str, base: pathlib.Path = WAYFINDER) -> collections.Counter:
    """How many readings of one half fall in each bucket. See READINGS for the denominator."""
    out: collections.Counter = collections.Counter()
    for row in half(name, base):
        v = reading(row)
        if v is None:
            out["no snapshot"] += 1
        elif v.startswith("ERR:"):
            out["threw"] += 1
        elif v == OWNED_VALUE:
            out["owned, rendered null"] += 1
        elif v.startswith("image:"):
            out["an image"] += 1
        else:
            out["text"] += 1
    return out


def cells_carrying_key() -> list[tuple[str, str]]:
    """The joined table's rows whose committed cell carries the key at all -- 4 of 424.

    The joined `after_a`/`after_b` is restricted to the union of what either launch moved, so a row
    is here only if some launch's *command* moved the channel while it ran.
    """
    with (WAYFINDER / "command-effects.tsv").open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    return [(r["label"], r["klass"]) for r in rows
            if KEY + "=" in (r["after_a"] or "") + " " + (r["after_b"] or "")]


def published_bytes() -> list[tuple[str, str]]:
    """The cross-process proof that `image:null` is the witness and not the channel."""
    a, b = half("a"), half("b")
    return [("a published at row %d" % DOOR[1], reading(a[DOOR[1] - 1]) or ""),
            ("a read at its last row", reading(a[-1]) or ""),
            ("b read at row 1, before any command", reading(b[0]) or "")]


def summarise(base: pathlib.Path) -> dict[str, dict[str, object]]:
    """One launch pair's carry value and per-kind counts -- the shape `FIRST_RUN` pins."""
    out: dict[str, dict[str, object]] = {}
    for name in ("a", "b"):
        ms = moves(name, base)
        counts = collections.Counter(m["kind"] for m in ms)
        out[name] = {"carry": next(m["to"] for m in ms if m["kind"] == "carry")}
        for kind in ("door", "reset", "unattributable", "race", "ownership"):
            out[name][kind] = counts[kind]
    return out


# ---------------------------------------------------------------- the asset
def table() -> list[dict[str, str]]:
    return trajectory()


def write() -> pathlib.Path:
    with ASSET.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(COLUMNS), delimiter="\t", lineterminator="\n")
        w.writeheader()
        for r in table():
            w.writerow(r)
    return ASSET


def digest_of(path: pathlib.Path = ASSET) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_asset() -> list[dict[str, str]]:
    with ASSET.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


# ---------------------------------------------------------------- the report
def _four_launches() -> list[str]:
    out = []
    for tag, base in (("run 1", FIRST_RUN_DIR), ("committed", WAYFINDER)):
        if not (base / "command-effects.a.tsv").exists():
            out.append("  %-14s halves absent from disk -- see FIRST_RUN" % tag)
            continue
        s = summarise(base)
        for name in ("a", "b"):
            r = s[name]
            out.append("  %-14s %-24s %5d %6d %10d"
                       % ("%s, %s" % (tag, name), r["carry"], r["unattributable"], r["race"],
                          r["ownership"]))
    return out


def sections() -> list[tuple[str, list[str]]]:
    """The report, in titled groups. **Not** the complaint list -- that is `findings()`.

    This was called `findings()` until [#213](https://github.com/aseeber/PyFiji/issues/213), and
    the name had to move: every other instrument here spells its complaint list `findings()`, and
    `check_clauses.SEAM` looks for exactly that name, so the one tool whose `findings()` returned
    prose was also the tool whose 18 clauses were all still inline in `check()`.
    """
    tr = trajectory()
    by_kind = collections.Counter(m["kind"] for m in tr)
    groups: list[tuple[str, list[str]]] = []

    groups.append(("the trajectory of the committed pair", [
        "%d movements over %d readings, in %d kinds" % (len(tr), READINGS, len(by_kind)),
        *["  %-16s %d" % (k, by_kind[k]) for k in KINDS if by_kind[k]],
    ]))

    groups.append(("what no row explains", [
        "%d value replacements inside a measured window whose class holds no clipboard door,"
        % UNATTRIBUTABLE,
        "and %d read that threw because a foreign process held the native clipboard open." % RACES,
        *["  %s row %3s  %-22s %-26s -> %s"
          % (m["half"], m["row"], m["label"][:22], m["klass"].split(".")[-1], m["to"])
          for m in tr if m["kind"] in ("unattributable", "race")],
        "a normalisation established at launch start does not survive that, which is what retires",
        "run_order_tiers' FIX rather than this module's own reading of it.",
    ]))

    groups.append(("the witness lies while the JVM owns the clipboard", [
        "%d of %d readings are %r" % (sum(OWNED.values()), READINGS, OWNED_VALUE),
        *["  half %s: %d" % (k, v) for k, v in sorted(OWNED.items())],
        "and the next launch reads the bytes back, in another process, before running a command:",
        *["  %-38s %s" % kv for kv in published_bytes()],
    ]))

    groups.append(("four launches of one design, four different desktops", [
        "%-14s %-24s %s" % ("launch", "inherited at row 1", "foreign  races  ownership"),
        *_four_launches(),
        "both b launches inherited the a launch's crop before running a command; the door row's",
        "image half is the same in both runs and only its pre-value moved.",
    ]))

    groups.append(("the two rows", [
        "%r (corpus %d) has no input the harness chose: half a found text left from before the"
        % (READER[0], READER[1]),
        "launch and opened an Editor; half b found launch a's crop and opened it as an image.",
        "  specimen b's arm records specimen a's pixels, and the reference proves it against",
        "  itself: img.px=...>%s there, and sysclip=...>image:16x16:%s on %r's a arm."
        % (CROP["a"], CROP["a"], DOOR[0]),
        "%r (corpus %d) stays in the walk: the only row evidencing the write door, excluding it"
        % (DOOR[0], DOOR[1]),
        "cannot change what launch b inherited at row 1, and its own cell reproduces.",
    ]))

    cells = cells_carrying_key()
    groups.append(("the witness had no reader, and the port's refusal already fires", [
        "the key is in `after_all` on every snapshotting row of both halves, and on %d of %d rows"
        % (len(cells), ROWS_PER_HALF),
        "of the joined table, because the joined union is what a row MOVED:",
        *["  %-24s %s" % (lab, kl) for lab, kl in cells],
        "the row that only READS the channel is by construction the row that cannot show it --",
        "and `command_survey.PRODUCED` does not answer the key, so a port meeting any of those",
        "four already gets `Unmeasured`. That is the right refusal; what to assert instead is #188.",
    ]))

    return groups


def report() -> str:
    out = ["== the channel the harness cannot reset (#178) =="]
    for title, lines in sections():
        out.append("")
        out.append("  " + title)
        out.extend("    " + line for line in lines)
    return "\n".join(out)


def trace(base: pathlib.Path = WAYFINDER) -> str:
    out = []
    for name in ("a", "b"):
        out.append("== half %s ==" % name)
        prev = None
        for i, row in enumerate(half(name, base), 1):
            v = reading(row)
            out.append("  %s %3d  %-30s %-18s %s"
                       % (" " if v == prev else "*", i, row["label"][:30], row["arg"][:18],
                          "<no snapshot>" if v is None else v))
            prev = v
        out.append("  census: "
                   + ", ".join("%s=%d" % kv for kv in sorted(census(name, base).items())))
    return "\n".join(out)


# ---------------------------------------------------------------- the ratchets
def findings() -> list[str]:
    """Every complaint a query can raise against the ruling above. Empty list is the pass.

    **Each one opens with a short tag**, because [#180](https://github.com/aseeber/PyFiji/issues/180)
    measured all 18 of them as clauses no test could tell from being deleted: the only thing
    asserting them was `check() == ([], ...)`, which trips *a* clause and names none.
    [#213](https://github.com/aseeber/PyFiji/issues/213) split the list out of `check()` and gave
    each clause a test that plants a fault only it catches -- `tests/test_unreset_channel.py`'s
    `tags()` splits on the first colon, so a tag may not contain one.
    """
    out: list[str] = []
    tr = trajectory()
    by_kind = collections.Counter(m["kind"] for m in tr)

    for kind, want in (("unattributable", UNATTRIBUTABLE), ("race", RACES),
                       ("ownership", OWNERSHIP), ("door", 2), ("reset", 2), ("carry", 2)):
        if by_kind[kind] != want:
            out.append(f"moves: {kind.upper()} MOVES {by_kind[kind]}, pinned {want}. Either a row "
                       f"gained a door, or the desktop was quieter, or the halves were re-driven "
                       f"-- all three are findings.")

    for name, want in CARRY.items():
        got = reading(half(name)[0])
        if got != want:
            out.append(f"carry: CHANGED on half {name}: {got!r}, pinned {want!r}. This is what "
                       f"the launch inherited; if it moved, the halves were re-driven.")
    for m in tr:
        if m["kind"] == "reset" and int(m["row"]) != RESET_ROW:
            out.append(f"reset-row: a reset move is not at row {RESET_ROW}: half {m['half']} row "
                       f"{m['row']} -- the flush is supposed to follow the door row.")
        if m["kind"] == "door" and m["label"] != DOOR[0]:
            out.append(f"second-door: A SECOND ROW REACHES THE DOOR: {m['label']!r} on half "
                       f"{m['half']}. outside_jvm.ARMS said one.")

    for name in ("a", "b"):
        c = census(name)
        if c["owned, rendered null"] != OWNED[name]:
            out.append(f"owned: OWNED READINGS on half {name}: {c['owned, rendered null']}, "
                       f"pinned {OWNED[name]}.")
        if c["no snapshot"] != NO_SNAPSHOT_PER_HALF:
            out.append(f"no-snapshot: NO-SNAPSHOT ROWS on half {name}: {c['no snapshot']}, pinned "
                       f"{NO_SNAPSHOT_PER_HALF} -- the denominator of every count here.")
        rows = half(name)
        if len(rows) != ROWS_PER_HALF:
            out.append(f"half-rows: HALF {name} IS {len(rows)} ROWS, pinned {ROWS_PER_HALF}.")
        for label, idx in (READER, DOOR, CHOOSER):
            if rows[idx - 1]["label"] != label:
                out.append(f"row-label: ROW {idx} OF HALF {name} IS "
                           f"{rows[idx - 1]['label']!r}, not {label!r} -- the corpus moved.")

    texts = {m["to"] for m in tr} | {m["from"] for m in tr}
    unknown = sorted(t for t in texts if t.startswith("text:") and t not in FOREIGN_TEXT)
    if unknown:
        out.append(f"unknown-text: A TEXT VALUE NOBODY NAMED: {unknown}. FOREIGN_TEXT is a list "
                   f"rather than a count so this is a finding.")

    src = (HERE / "run_order_tiers.py").read_text(encoding="utf-8")
    if REFUTED_FIX in src:
        out.append(f"refuted-live: run_order_tiers STILL PRESCRIBES THE REFUTED FIX "
                   f"({REFUTED_FIX!r}).")
    import run_order_tiers
    if REFUTED_BY not in run_order_tiers.CAUSES.get("a channel outside the JVM", ""):
        out.append(f"refuted-correction: run_order_tiers' `a channel outside the JVM` no longer "
                   f"names {REFUTED_BY!r}. The negative pin only says the old prescription is "
                   f"gone; this one says the correction is still there.")

    import command_survey
    if KEY in command_survey.PRODUCED:
        out.append(f"produced: {KEY!r} JOINED command_survey.PRODUCED, which turns four rows' "
                   f"refusal into a comparison against the operator's clipboard. #188 owns what "
                   f"to assert instead.")
    if READER[0] in [lab for lab, _ in cells_carrying_key()]:
        out.append("reader-carries: THE READER ROW NOW CARRIES THE KEY IN THE JOINED TABLE, which "
                   "would mean its own command moved the channel. It reads; it does not write.")

    import settle_and_sweep
    if settle_and_sweep.CHOOSER_INDEX != CHOOSER[1]:
        out.append(f"index: CONVENTIONS DIVERGED: settle_and_sweep puts {CHOOSER[0]!r} at "
                   f"{settle_and_sweep.CHOOSER_INDEX} and this module at {CHOOSER[1]}. Two "
                   f"readings of one table must not count rows differently.")

    # The same condition `unchecked()` tests, spelled twice on purpose: which half of the answer a
    # missing `build/cef185` produces is the whole of #180's worktree finding, and a shared helper
    # would hide that this clause is the one that reads differently off a fresh clone.
    if (FIRST_RUN_DIR / "command-effects.a.tsv").exists():
        got = summarise(FIRST_RUN_DIR)
        for name in ("a", "b"):
            for k, want in FIRST_RUN[name].items():
                if got[name][k] != want:
                    out.append(f"first-run: half {name} {k}: {got[name][k]!r}, pinned {want!r}.")

    if not ASSET.exists():
        out.append(f"asset-missing: {ASSET.name} -- run --write.")
    else:
        got_d = digest_of()
        if got_d != DIGEST:
            out.append(f"asset-digest: {got_d[:16]}, pinned {DIGEST[:16]}. Re-derive with --write "
                       f"and re-pin, or the table was edited by hand.")
        if [dict(r) for r in _read_asset()] != [dict(r) for r in table()]:
            out.append("asset-rederive: the asset DOES NOT RE-DERIVE from the committed halves.")
    return out


def unchecked() -> list[str]:
    """What this module deliberately cannot settle, said out loud rather than passed over."""
    out: list[str] = []
    if not (FIRST_RUN_DIR / "command-effects.a.tsv").exists():
        out.append("the first run's halves are gone from %s, so FIRST_RUN is a record and "
                   "not a ratchet. They were never committed; that is why this is said "
                   "rather than passed over." % FIRST_RUN_DIR.as_posix())
    out.append("whether a re-take reproduces any of it: the halves were driven with the old "
               "getter, so this instrument is ahead of its table (#209).")
    out.append("the class name in `image:null@...`. It is derived from Clipboard.java:106 "
               "passing `this`, and no committed byte measures it.")
    out.append("whether a save-and-restore would be faithful for a clipboard that is not "
               "plain text: %d of %d flavours nameable is one clipboard at one moment."
               % (FLAVOURS_NAMEABLE, FLAVOURS))
    return out


def check() -> tuple[list[str], list[str]]:
    """Findings, and the things this module deliberately cannot check."""
    return findings(), unchecked()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="the ratchets")
    ap.add_argument("--trace", action="store_true", help="every row's reading, both halves")
    ap.add_argument("--run", metavar="DIR", help="trace another pair of halves")
    ap.add_argument("--write", action="store_true", help="re-derive the asset")
    args = ap.parse_args(argv)

    if args.run:
        base = pathlib.Path(args.run)
        print("== %s ==" % base.as_posix())
        for name, r in sorted(summarise(base).items()):
            print("  half %s  %s" % (name, r))
        for m in trajectory(base):
            print("  %s %3s  %-26s %-14s %s -> %s"
                  % (m["half"], m["row"], m["label"][:26], m["kind"], m["from"] or "-", m["to"]))
        return 0
    if args.write:
        print("wrote %s (%d rows)" % (write().name, len(table())))
        print("digest %s" % digest_of())
        return 0
    if args.trace:
        print(trace())
        return 0
    print(report())
    if args.check:
        found, unchecked = check()
        print()
        for f in found:
            print("  FINDING  " + f)
        for u in unchecked:
            print("  NOT checked: " + u)
        if found:
            return 1
        print("  ok    a channel with no owner, a witness with no reader, and a normalisation "
              "that could not have held")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
