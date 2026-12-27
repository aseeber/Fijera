"""Eager, faithful, or frozen -- what PyFiji's system clipboard does, and it is EAGER (#211).

    python tools/clipboard_fidelity.py            # the report
    python tools/clipboard_fidelity.py --write    # write docs/wayfinder/clipboard-fidelity.tsv
    python tools/clipboard_fidelity.py --check    # the ruling still holds
    python tools/clipboard_fidelity.py --toolkit  # the two Qt measurements, run live
    python tools/clipboard_fidelity.py --sites    # ij1's nine setContents sites, split

`ij.plugin.Clipboard` **is** the `Transferable` it publishes (`Clipboard.java:106` hands
`setContents` `this`), and its `getTransferData` (`:157-173`) renders at *read* time from `gImp`,
cropping by whatever ROI that image carries then. Close the image and `ImagePlus.flush()` nulls its
processor, so `getImage()` returns null and the read hands back an image flavour with no image --
which is how ij1's own `File > New > System Clipboard` reaches
*"Unable to convert image on system clipboard"* (`:121-124`) after ij1's own `Edit > Copy to
System`. [#211](https://github.com/aseeber/PyFiji/issues/211) asked which of three behaviours
PyFiji should have. This module is the ruling, and every column of the table but three is derived.

THE RULING, IN ONE SENTENCE
===========================
**PyFiji is eager: `Edit > Copy to System` renders the crop-and-flatten once, at copy time, and
publishes fixed bytes, so every later reader -- PyFiji's own included -- gets the image the row
copied.** The ticket's option (b), *lazy and faithful*, is refused; its option (c), *lazy but
ROI-frozen*, is refused as unfalsifiable.

EAGER IS NOT THE DIVERGENCE FROM ij1 THE TICKET COSTED, AND THE COUNT IS 7 OF 9
==============================================================================
The ticket puts (a) against (b) as *what a user would call correct* against *what ij1 does*, which
prices the ruling as a fidelity divergence bought with a preference. Measured over the pinned tree,
that framing is wrong about ij1: **ij1 publishes to the system clipboard from nine call sites and
seven of them are eager.** The seven hand `setContents` a `StringSelection`, which holds its
`String` by value; the two that are lazy are both `ij.plugin.Clipboard`'s, and they are the two
overloads of one method -- `copyToSystem(ImagePlus)` at `:42-49` and `copyToSystem()` at `:102-110`,
handing `setContents` `cplugin` at `:47` and `this` at `:106`. So the lazy pair is one decision
counted twice, not two. And the committed class table says the same thing from the other side:
of ij1's 469 classes **exactly one implements `java.awt.datatransfer.Transferable`**, and it is
this one (`docs/wayfinder/ij1-1.54p-classes.tsv`).

So (a) is not a divergence from ij1's clipboard behaviour. It is a divergence from **one class's
shortcut** -- a way of not materialising a `BufferedImage` -- which the rest of the same program
does not take. That is what moves this from a preference to a reading, and it is the argument the
ticket did not have.

QT IS EAGER BY CONSTRUCTION, MEASURED RATHER THAN READ
======================================================
`QMimeData.setImageData` takes a **value copy**. A 16x16 gradient set into a `QMimeData`, then
overwritten in place the way `flush()` overwrites the `ImagePlus` behind `gImp`, reads back as what
was set:

    digest at set        f286dc31
    digest of the source 2a717e56      <- the source, mutated after the copy
    digest read back     f286dc31      <- what a reader gets

No `QGuiApplication`, no platform plugin, and **the operator's own system clipboard is neither read
nor written** -- #156's refusal of a harness that writes it stands, and this measurement does not
need it. `--toolkit` runs both halves live and `check()` fails if either stops holding.

So option (b) is not *transcribe what ij1 does*; it is *build a lazy `QMimeData` on purpose*, hold
a strong reference to the `ImagePlus` inside it, and then arrange for that reference to go stale
when the window closes -- which is a leak wearing the costume of fidelity. What it would reproduce
is not `ij.plugin.Clipboard`'s logic either: **on this platform ij1's own published bytes are
already eager**, and the reference proves it against itself. Launch b of the committed reference
read `image:16x16:3cbc0a77` at its **control row, before any command ran**, in a different process
with launch a's JVM dead -- the digest launch a published at row 93. The bytes outlived the object.
What is lazy is only what a JVM sees when it asks *itself* for a clipboard it still owns, and that
is `sun.awt`'s ownership shortcut rather than anything `Clipboard.java` decides.
`tools/unreset_channel.py` measured that; this module reuses it and checks it against the six rows
rather than re-deriving it.

TWO ANSWERS FROM ONE CLIPBOARD, AND THE DIVERGENCE IS THE SECOND ANSWER ONLY
============================================================================
The ticket's fourth question -- whether crop-at-read-time matters elsewhere -- has a two-part
answer. `getTransferData` is called at least twice per copy: once when the native publish renders
it, and again on every in-JVM read while this JVM owns the clipboard. So in ij1 the bytes another
application receives are the ROI **at copy** and the bytes ij1 itself receives are the ROI **at
read**. The reference records the second answer going wrong for the rest of a launch: 329 readings
in half a and 97 in half b of `image:null`, from the row after `Copy to System` onward.

*Twice* is an inference from two measurements and not a read of `sun.awt`: a later process got real
bytes after the publishing JVM had died, and the publishing JVM itself got null once the image was
flushed. Both are committed cells. Where the first render happens, and how many more there are, is
not measured here and nothing in this ruling turns on it -- what turns on it is that the two
answers can differ, which the two cells show directly.

PyFiji collapses the two answers into one. That is the whole of the divergence, it is named
`render-once` and `roi-at-copy` below, and it reaches **one row**: `Edit > Copy to System`. The
other five rows of the class are untouched -- four of them never leave the JVM at all.

THE ERROR DIALOG IS TRANSCRIBED, AND THE TICKET'S PREMISE ABOUT IT IS FALSE
==========================================================================
The ticket says that if PyFiji is eager *"the case never arises and the branch is unreachable --
which is a refusal to transcribe a branch"*. **It is reachable, and the measurement is in
`--toolkit`.** A `QMimeData` that offers `application/x-qt-image` and carries bytes that are not an
image answers `hasImage()` **true** and hands back a `QByteArray` rather than a `QImage` -- which is
exactly `Clipboard.java:117-124`'s shape, `imageSupported` true and `img==null`. Any application
can leave the clipboard in that state, and nothing about PyFiji's own writes closes it.

So `Clipboard.java:121-124` is transcribed, and no refusal class is owed for it. What eagerness
closes is one **route** to that branch: ij1's own, where the row's own program flushed the image
its clipboard was still pointing at. That is the `no-self-null` divergence, and it is a divergence
in the direction of the row working.

WHAT A BUILD TICKET ASSERTS, PER ROW
====================================
`Edit > Copy to System` already has a discharge and it is not this module's to invent:
[#188](https://github.com/aseeber/PyFiji/issues/188) ruled it `the after-value` --
*"assert the after-value -- `image:16x16:3cbc0a77`, identical on both runs -- and never the term"*.
**The ticket's own body contradicts that**, saying of both rows *"their committed cells are not
assertion targets"* with a justification -- *"the reader row's input is the operator's clipboard"*
-- that is true of `showsys` and false of `scopy`. The reader row's cell is not a target; the
writer row's after-value is, and it is corroborated: #156 predicted both digests from source before
either was measured. Corrected here rather than carried, and `asserts` on the two rows says which.

WHAT THIS DOES NOT RULE
=======================
* **The internal clipboard.** `copy`, `cut`, `paste` and `show` use `ImagePlus.clipboard`, a static
  PyFiji has never had -- `simple_commands.reset_clipboard` refuses in its name today. Eagerness is
  not a question there: an in-process buffer holding an `ImagePlus` is what ij1 has. Their rows
  keep their own cells.
* **When the copy happens.** Eager says the render is not repeated; it does not say the render runs
  on the click's thread rather than off it. ADR 0009 owns that and no row here measures it.
* **The text arm.** `Clipboard.java:134-141` opens an `Editor` for a text clipboard, and PyFiji has
  no script editor -- `executer.LADDER_GAPS` names that gap for other rows and it is the same gap.
  Whether `showsys` refuses through it or shows the text some other way is the build ticket's, and
  the eagerness ruling does not touch it.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import unreset_channel

ROOT = HERE.parent
WAYFINDER = ROOT / "docs" / "wayfinder"

#: The population's source. It already carries the door, the crossing and the tier for all six
#: rows, so this module needs one table and one join rather than three.
DOORS = WAYFINDER / "outside-the-jvm.tsv"

#: The interface census, committed and tracked -- which is what lets the *sole Transferable*
#: half of the argument hold on a checkout with no ij1 source tree.
CLASSES = WAYFINDER / "ij1-1.54p-classes.tsv"

ASSET = WAYFINDER / "clipboard-fidelity.tsv"

#: The pinned ij1 source. Gitignored, so three derivations here decline without it -- the
#: `setContents` split, the six arms and the error branch.
TREE = ROOT / "build" / "ij1src" / "ImageJ-1.54p"

#: `tools/check_sweep.py` reads this (#228).
DECLINES = (
    "premises: the three derivations over ij1's own source -- the setContents split, the six "
    "arms and the error branch -- unpack build/ij1src/ij154p.tar.gz",
)

KLASS = "ij.plugin.Clipboard"

TRANSFERABLE = "java.awt.datatransfer.Transferable"

COLUMNS = ("label", "arg", "reaches", "tier", "pyfiji", "diverges", "asserts")

#: What PyFiji does with the row, in a closed vocabulary. Three values, and the split is by
#: **which clipboard the row touches** rather than by what the row is called.
BEHAVIOURS = (
    "eager write",         # renders once, at copy time, and publishes fixed bytes
    "live read",           # reads whatever is on the OS clipboard at the moment of the click
    "internal clipboard",  # never leaves the process; ij1's own `ImagePlus.clipboard`
)

#: Every way this ruling makes PyFiji answer differently from ij1, named so a row can carry the
#: tags rather than a paragraph, and so `dead` can ask whether any of them has stopped applying.
DIVERGENCES = {
    "render-once": "ij1 re-renders getTransferData on every read (Clipboard.java:157-173); "
                   "PyFiji renders once, at copy",
    "roi-at-copy": "ij1 crops by the ROI the image carries at READ time (:163-167); PyFiji "
                   "crops by the ROI at copy time",
    "no-self-null": "ij1's own reader can meet img==null because its own program flushed the "
                    "image (:121-124); PyFiji's cannot. The branch is transcribed; the route "
                    "is closed",
}

#: Per arg: `(behaviour, divergence tags, what a build ticket asserts)`. **The only authored
#: thing in this file**, and authored for the reason `sampled_cells.RULINGS` is: no query over
#: these tables can tell a fidelity ruling from a preference. `--check` holds the vocabulary
#: closed, the tags resolvable and every other column recomputed.
RULINGS = {
    "scopy": (
        "eager write", ("render-once", "roi-at-copy"),
        "the published image, which is #188's `the after-value` discharge for this row: the "
        "crop-and-flatten of the specimen taken at copy time, `image:16x16:3cbc0a77` on "
        "specimen a. NOT the `sysclip` term, whose before side is the desktop. The test sets "
        "its own clipboard and reads its own write back; that the read equals the write is the "
        "assertion the ruling adds, and in ij1 it does not hold.",
    ),
    "showsys": (
        "live read", ("no-self-null",),
        "the three arms against a clipboard the test set itself -- an image it published, a "
        "text value, and bytes that offer the image format and do not decode. The committed "
        "cell is not a target in either half: its input is the operator's desktop and #178 "
        "ruled the harness must not normalise it. The third arm is `Clipboard.java:121-124` "
        "and it is transcribed, so it is asserted rather than refused.",
    ),
    "copy": (
        "internal clipboard", (),
        "its own cell, which is `invariant` and empty -- `empty-cells.tsv` files it as an "
        "identity arm (`Clipboard.java:27-28,51-54`). What it fills is `ImagePlus.clipboard`, "
        "which `command_effects.js` watches as `clip` and this reference resets per row.",
    ),
    "cut": (
        "internal clipboard", (),
        "its own cell: `img.px` moves and nothing else, because the copy is the same call as "
        "`copy` plus a clear of the ROI's bounds and `imp.changes = true`.",
    ),
    "paste": (
        "internal clipboard", (),
        "its own cell, which is `invariant` and empty -- an identity arm in `empty-cells.tsv` "
        "(`Clipboard.java:84-89`), because the harness's reset() refills the clipboard with "
        "imp.copy(false) of the very selection it leaves on the image, so :2979 blits "
        "identical bytes back to the rectangle they came from. #527 corrected this sentence: "
        "it read \"the paste is a floating ROI the snapshot does not read\", which names the "
        "arm the recorded run did NOT take -- ImagePlus.java:2970 forks on IJ.isMacro() and "
        "every row here is driven through IJ.run, so what was measured is the macro arm's "
        "copyBits. A cell can be empty because nothing happened or because what happened was "
        "the identity, and only the second is assertable; this row is the second.",
    ),
    "show": (
        "internal clipboard", (),
        "its own cell, which opens a `Clipboard` window from `ImagePlus.getClipboard()` and "
        "never touches the OS. It is `specimen-dependent` on the pixels it shows, not on the "
        "desktop.",
    ),
}

#: The counts the ruling stands on, pinned so a re-run that moved one fails loudly rather than
#: reporting a different number in the same sentence.
PINS = {
    "rows": 6,
    "reaches": 2,
    "diverging_rows": 2,
    "transferable_classes": 1,
    "classes": 469,
    "sysclip_rows": 4,
    "sysclip_ours": 1,
}

#: Pinned only where `build/ij1src` is unpacked. `publishes_self` is the two `Clipboard.java`
#: sites; `eager_sites` is the seven that hand `setContents` a `StringSelection`.
TREE_PINS = {
    "set_contents_sites": 9,
    "publishes_self": 2,
    "eager_sites": 7,
}

#: ij1's own sentence on the branch this ruling keeps, quoted so a rewording upstream is a
#: finding rather than a silent drift in what PyFiji promised to transcribe.
ERROR_MESSAGE = "Unable to convert image on system clipboard"

#: The size and content of the specimen the toolkit measurement uses. 16x16 because that is the
#: crop the reference published, so the digest below is comparable to a reading in it by eye --
#: it is NOT the same image and is not meant to reproduce `3cbc0a77`.
PROBE_SIDE = 16

#: What `--toolkit` must come back with. `set` and `read_back` equal is the value copy; `source`
#: different is what makes that a measurement rather than a tautology.
EAGER = {"set": "f286dc31", "source": "2a717e56", "read_back": "f286dc31"}

#: The other half: a mime payload that OFFERS the image format and does not decode. This is the
#: state that keeps `Clipboard.java:121-124` reachable, so it is pinned as tightly as the digests.
NULL_ROUTE = {"has_image": True, "type": "QByteArray"}

_ARM = re.compile(r'arg\s*\.\s*equals\s*\(\s*"([a-z]+)"\s*\)')
_SET_CONTENTS = re.compile(r"(\w+)\s*\.\s*setContents\s*\(\s*([A-Za-z_]\w*)\s*,")


# ------------------------------------------------------------------------------- the population

def _read(path: pathlib.Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def rows() -> list[dict[str, str]]:
    """The class's rows, in the order the reference drove them."""
    return [r for r in _read(DOORS) if r["klass"] == KLASS]


def crossing() -> list[str]:
    """The args whose cell reaches the OS clipboard, per `outside_jvm`'s own column."""
    return sorted(r["arg"] for r in rows() if r["reaches"] == "yes")


def transferable_classes() -> list[str]:
    """Every ij1 class implementing `Transferable`, off the committed interface census.

    One, and it is the subject. This is the half of the *seven of nine* argument that survives
    on a checkout with no source tree, which is why the census is read here rather than the
    tree's own `implements` clauses.
    """
    out = []
    for row in _read(CLASSES):
        if TRANSFERABLE in [i.strip() for i in row["interfaces"].split(",")]:
            out.append(row["class"])
    return sorted(out)


def class_count() -> int:
    return len(_read(CLASSES))


# ------------------------------------------------------------ ij1's own source, when it is here

def _source(rel: str) -> str:
    with open(TREE / rel, encoding="utf-8", newline="") as _fh:
        return _fh.read()


def arms() -> list[str]:
    """The args `Clipboard.run` branches on (`Clipboard.java:20-39`), in source order.

    `scopy` and `spaste` are also reached from `:22-25` when alt is down, which is why this
    reads every `arg.equals` in the file rather than only the ladder: the ladder's own six are
    what the menu rows send, and a seventh appearing is a finding either way.
    """
    seen, out = set(), []
    for arm in _ARM.findall(_source("ij/plugin/Clipboard.java")):
        if arm not in seen:
            seen.add(arm)
            out.append(arm)
    return out


def set_contents_sites() -> list[tuple[str, int, str, bool]]:
    """Every `setContents` in ij1: `(path, line, what is published, is it eager)`.

    Eager here means *the published object holds its payload by value*, and the only two shapes
    in the tree are a `StringSelection` built one or two lines above the call and the plugin
    handing over `this`. So the test is whether the published name is bound to a
    `new StringSelection(...)` anywhere in the same file -- a name, not a line number, so
    reordering the two statements cannot flip the verdict.
    """
    out = []
    for path in sorted(TREE.rglob("*.java")):
        with open(path, encoding="utf-8", newline="", errors="replace") as _fh:
            text = _fh.read()
        if "setContents(" not in text:
            continue
        rel = path.relative_to(TREE).as_posix()
        for number, line in enumerate(text.splitlines(), 1):
            hit = _SET_CONTENTS.search(line)
            if not hit:
                continue
            published = hit.group(2)
            eager = re.search(rf"\b{re.escape(published)}\s*=\s*new\s+StringSelection\b",
                              text) is not None
            out.append((rel, number, published, eager))
    return sorted(out)


def error_branch() -> tuple[bool, bool]:
    """`(the null test is there, ij1's sentence is still the pinned one)` -- `:117-124`.

    The branch this ruling transcribes rather than refuses. Both halves are asked because they
    fail differently: the test going away makes the branch unreachable in ij1 too, and the
    sentence changing makes PyFiji's transcription quote a string ij1 no longer says.
    """
    text = _source("ij/plugin/Clipboard.java")
    return ("if (img==null)" in text.replace("\t", ""), ERROR_MESSAGE in text)


def publishes_self() -> list[tuple[str, int]]:
    """The `setContents` sites that hand over the plugin instead of a value -- the lazy pair."""
    return [(rel, number) for rel, number, _, eager in set_contents_sites() if not eager]


# ---------------------------------------------------------------- the toolkit, measured live

def _digest(image) -> str:
    from PySide6.QtGui import QImage
    image = image.convertToFormat(QImage.Format_RGB32)
    out = hashlib.sha256()
    for y in range(image.height()):
        for x in range(image.width()):
            out.update(image.pixel(x, y).to_bytes(4, "little"))
    return out.hexdigest()[:8]


def toolkit_eager() -> dict[str, str]:
    """Set an image into a `QMimeData`, overwrite the source, read it back.

    The overwrite stands in for `ImagePlus.flush()`: in ij1 that is what makes the later read
    return null, and here it is what a value copy has to survive. Nothing touches
    `QGuiApplication.clipboard()`, so the operator's own clipboard is not a party to this.
    """
    from PySide6.QtCore import QMimeData
    from PySide6.QtGui import QImage, qRgb

    source = QImage(PROBE_SIDE, PROBE_SIDE, QImage.Format_RGB32)
    for y in range(PROBE_SIDE):
        for x in range(PROBE_SIDE):
            source.setPixel(x, y, qRgb(x * 8, y * 8, 0))
    at_set = _digest(source)

    mime = QMimeData()
    mime.setImageData(source)
    for y in range(PROBE_SIDE):
        for x in range(PROBE_SIDE):
            source.setPixel(x, y, qRgb(255, 0, 255))

    return {"set": at_set, "source": _digest(source),
            "read_back": _digest(QImage(mime.imageData()))}


def toolkit_null_route() -> dict[str, object]:
    """A mime payload that offers the image format and carries bytes that are not an image.

    ij1 reaches `:122` when `isDataFlavorSupported(imageFlavor)` is true and the render comes
    back null. This is that state in Qt's vocabulary, and it is why the branch stays
    transcribed rather than becoming a refusal.
    """
    from PySide6.QtCore import QMimeData
    liar = QMimeData()
    liar.setData("application/x-qt-image", b"not an image")
    held = liar.imageData()
    return {"has_image": liar.hasImage(), "type": type(held).__name__}


# ----------------------------------------------------------- what the reference already measured

def published() -> dict[str, str]:
    """`{half: the digest that half's `Copy to System` published}`, from `unreset_channel`.

    Reused rather than re-derived, and checked against **this** module's population by
    `findings()`: every `door` row of that module's trajectory has to be one of the six rows
    here, or the two modules are talking about different things (#227).
    """
    return dict(unreset_channel.CROP)


def door_rows() -> list[str]:
    """The labels `unreset_channel` classes as reaching the door, deduplicated."""
    return sorted({r["label"] for r in unreset_channel.trajectory() if r["kind"] == "door"})


def carry_is_the_previous_launch() -> bool:
    """Launch b started holding what launch a published -- the bytes outlived the object.

    This is the whole of the eager-native half of the argument, and it is one equality between
    two committed cells rather than a reading of `sun.awt`.
    """
    return unreset_channel.CARRY["b"] == f"image:16x16:{unreset_channel.CROP['a']}"


def owned_readings() -> int:
    """How many readings in the committed reference are the bogus `image:null`."""
    return sum(unreset_channel.OWNED.values())


def sysclip_rows() -> list[str]:
    """The reference's rows whose cell carries the key at all -- four, and one is ours."""
    return sorted({label for label, _ in unreset_channel.cells_carrying_key()})


# ------------------------------------------------------------------------------- the asset

def build() -> list[dict[str, str]]:
    out = []
    for row in rows():
        behaviour, tags, asserts = RULINGS.get(row["arg"], ("UNRULED", (), ""))
        out.append({
            "label": row["label"],
            "arg": row["arg"],
            "reaches": row["reaches"],
            "tier": row["tier"],
            "pyfiji": behaviour,
            "diverges": ",".join(tags) or "-",
            "asserts": asserts,
        })
    return out


def render(built: list[dict[str, str]]) -> str:
    lines = ["\t".join(COLUMNS)]
    lines.extend("\t".join(str(r[c]) for c in COLUMNS) for r in built)
    return "\n".join(lines) + "\n"


def committed() -> str:
    if not ASSET.exists():
        return ""
    with open(ASSET, encoding="utf-8", newline="") as _fh:
        return _fh.read()


def write() -> str:
    text = render(build())
    with open(ASSET, "w", encoding="utf-8", newline="\n") as _fh:
        _fh.write(text)
    return text


# ------------------------------------------------------------------------------- the report

def counts() -> dict[str, int]:
    return {
        "rows": len(rows()),
        "reaches": len(crossing()),
        "diverging_rows": sum(1 for r in build() if r["diverges"] != "-"),
        "transferable_classes": len(transferable_classes()),
        "classes": class_count(),
        "sysclip_rows": len(sysclip_rows()),
        "sysclip_ours": len([lab for lab in sysclip_rows()
                             if lab in {r["label"] for r in rows()}]),
    }


def report() -> str:
    got, built = counts(), build()
    out = [f"clipboard-fidelity: PyFiji's system clipboard is EAGER. {got['rows']} rows of "
           f"{KLASS}, {got['reaches']} of them across the door, {got['diverging_rows']} carrying "
           f"a divergence this ruling takes on purpose.", ""]
    for behaviour in BEHAVIOURS:
        mine = [r for r in built if r["pyfiji"] == behaviour]
        out.append(f"  {behaviour}  ({len(mine)})")
        for row in mine:
            out.append(f"      {row['label']:<20} {row['arg']:<9} {row['tier']:<19} "
                       f"{row['diverges']}")
        out.append("")
    for tag, why in DIVERGENCES.items():
        out.append(f"  {tag:<13} {why}")
    out.append("")
    out.append(f"  {KLASS} is {len(transferable_classes())} of {got['classes']} ij1 classes "
               f"implementing Transferable, so the lazy render is one class's and not a pattern.")
    if TREE.exists():
        sites = set_contents_sites()
        eager = [s for s in sites if s[3]]
        out.append(f"  ij1 publishes to the system clipboard from {len(sites)} sites and "
                   f"{len(eager)} of them are eager; the {len(sites) - len(eager)} that are not "
                   f"are both this class's.")
    else:
        out.append("  (the setContents split needs build/ij1src and did not run)")
    out.append("")
    out.append(f"  the reference's own two answers: launch b carried "
               f"{unreset_channel.CARRY['b']} at its control row, which is what launch a "
               f"published at row {unreset_channel.DOOR[1]}, while the same launch's own reader "
               f"saw {unreset_channel.OWNED_VALUE} for {owned_readings()} readings.")
    out.append(f"  rows of the reference carrying `{unreset_channel.KEY}`: "
               f"{got['sysclip_rows']}, of which {got['sysclip_ours']} is this class's.")
    return "\n".join(out)


def toolkit_text() -> str:
    eager, route = toolkit_eager(), toolkit_null_route()
    out = ["QMimeData.setImageData takes a value copy -- the eager half:", ""]
    for key in ("set", "source", "read_back"):
        out.append(f"    {key:<10} {eager[key]}   (pinned {EAGER[key]})")
    out.append("")
    out.append("a payload offering the image format that does not decode -- the null route:")
    out.append("")
    for key in ("has_image", "type"):
        out.append(f"    {key:<10} {route[key]}   (pinned {NULL_ROUTE[key]})")
    out.append("")
    out.append("Neither half reads or writes the system clipboard.")
    return "\n".join(out)


def sites_text() -> str:
    if not TREE.exists():
        return f"no pinned tree at {TREE.relative_to(ROOT).as_posix()}"
    out = [f"{'site':<52} {'publishes':<12} eager", "-" * 76]
    for rel, number, published_name, eager in set_contents_sites():
        out.append(f"{rel + ':' + str(number):<52} {published_name:<12} "
                   f"{'yes' if eager else 'NO -- the plugin itself'}")
    return "\n".join(out)


# ------------------------------------------------------------------------------- the findings

def findings(built: list[dict[str, str]] | None = None) -> list[str]:
    built = build() if built is None else built
    out: list[str] = []

    for row in built:
        if row["pyfiji"] == "UNRULED":
            out.append(f"unruled: arg {row['arg']!r} is a row of {KLASS} and RULINGS gives it no "
                       f"behaviour. Rule it, or the ruling is a subset of the class.")
        elif row["pyfiji"] not in BEHAVIOURS:
            out.append(f"vocabulary: arg {row['arg']!r} carries behaviour {row['pyfiji']!r}, "
                       f"which is not in BEHAVIOURS")
        if row["pyfiji"] != "UNRULED" and not row["asserts"]:
            out.append(f"asserts: arg {row['arg']!r} has a behaviour and no prose saying what a "
                       f"build ticket asserts -- a behaviour with no `asserts` is a label")
        for tag in [t for t in row["diverges"].split(",") if t != "-"]:
            if tag not in DIVERGENCES:
                out.append(f"tag: arg {row['arg']!r} claims divergence {tag!r}, which "
                           f"DIVERGENCES does not name")

    for arg in sorted(set(RULINGS) - {r["arg"] for r in built}):
        out.append(f"spare: RULINGS rules arg {arg!r} and no row of the door table sends it. If "
                   f"a re-drive earned that, delete the entry and say which.")

    for behaviour in BEHAVIOURS:
        if not any(r["pyfiji"] == behaviour for r in built):
            out.append(f"dead: BEHAVIOURS names {behaviour!r} and no row claims it")
    for tag in DIVERGENCES:
        if not any(tag in r["diverges"].split(",") for r in built):
            out.append(f"dead: DIVERGENCES names {tag!r} and no row carries it")

    sole = transferable_classes()
    if sole != [KLASS]:
        out.append(f"sole: the committed class census makes Transferable's implementors {sole}, "
                   f"and the ruling's argument is that {KLASS} is the only one")

    if not any(r["reaches"] == "yes" and r["pyfiji"] == "eager write" for r in built):
        out.append("write: no row is both across the door and an `eager write`, so the ruling "
                   "has no subject -- the whole of it is about the row that publishes")

    if not carry_is_the_previous_launch():
        out.append(f"published: launch b carried {unreset_channel.CARRY['b']!r} and launch a "
                   f"published {unreset_channel.CROP['a']!r}. The eager-native half of this "
                   f"ruling is that equality, so say what moved.")
    mine = {r["label"] for r in rows()}
    for label in door_rows():
        if label not in mine:
            out.append(f"population: unreset_channel classes {label!r} as reaching the clipboard "
                       f"door and it is not a row of {KLASS}, so the reused derivation and this "
                       f"one are over different populations")
    if owned_readings() <= 0:
        out.append("owned: the reference records no `image:null` readings, so the second of "
                   "ij1's two answers is no longer measured and the divergence is unevidenced")

    for name, want in {**PINS}.items():
        got = counts()[name]
        if got != want:
            out.append(f"pin: {name} is {got} and PINS says {want}. Say what moved.")

    eager = toolkit_eager()
    if eager != EAGER:
        out.append(f"eager: the toolkit measurement came back {eager} and EAGER pins {EAGER}. "
                   f"If `read_back` no longer equals `set`, Qt has stopped taking a value copy "
                   f"and the ruling's cheapest premise is gone.")
    route = toolkit_null_route()
    if route != NULL_ROUTE:
        out.append(f"route: the null-route measurement came back {route} and NULL_ROUTE pins "
                   f"{NULL_ROUTE}. If a payload can no longer offer the image format without "
                   f"decoding, Clipboard.java:121-124 is unreachable after all and the ruling "
                   f"owes a refusal instead of a transcription.")

    if TREE.exists():
        # Joined to the committed table's args and NOT to `RULINGS`, which `unruled` and
        # `spare` already hold from both sides. A clause reading the authored dict would fire
        # beside every plant into it and so could not be told from those two.
        got_arms = sorted(set(arms()))
        want_arms = sorted({r["arg"] for r in built})
        if got_arms != want_arms:
            out.append(f"arms: Clipboard.run branches on {got_arms} and the door table's rows "
                       f"send {want_arms}")
        sites = set_contents_sites()
        tree_got = {"set_contents_sites": len(sites),
                    "publishes_self": len(publishes_self()),
                    "eager_sites": sum(1 for s in sites if s[3])}
        for name, want in TREE_PINS.items():
            if tree_got[name] != want:
                out.append(f"sites: {name} is {tree_got[name]} and TREE_PINS says {want}. The "
                           f"*seven of nine* argument is made of these three numbers.")
        for rel, number in publishes_self():
            if not rel.endswith("plugin/Clipboard.java"):
                out.append(f"lazy: {rel}:{number} publishes an object rather than a value and is "
                           f"not this class's, so the lazy render is no longer one class's")
        has_test, has_message = error_branch()
        if not has_test:
            out.append("branch: Clipboard.java no longer tests `img==null`, so the branch this "
                       "ruling transcribes rather than refuses has gone")
        if not has_message:
            out.append(f"message: Clipboard.java no longer says {ERROR_MESSAGE!r}, and PyFiji's "
                       f"transcription of :122 quotes it")
    else:
        out.append(f"NOTE no pinned tree at {TREE.relative_to(ROOT).as_posix()}, so the arms, "
                   f"the setContents split and the error branch were not "
                   f"re-derived")  # unfireable: a NOTE, not a complaint

    if committed() != render(built):
        out.append("asset: docs/wayfinder/clipboard-fidelity.tsv is not what this module "
                   "derives. Run --write and say what moved.")
    return out


def check(quiet: bool = False) -> int:
    built = build()
    every = findings(built)
    # A `NOTE` is an omission this run can name, which is what `DECLINED` is the line for -- so
    # it is printed and does not turn the exit red. #228's ruling: a green exit and a green exit
    # that compared nothing are the same statement unless the run says which.
    bad = [f for f in every if not f.startswith("NOTE")]
    if not quiet:
        if not TREE.exists():
            # The tag is spelled here as a literal and not interpolated out of `DECLINES`:
            # `check_sweep`'s `unprintable:` clause asks whether the tool CAN write the marker,
            # by reading its source, and an f-string hides it from that reading.
            print("DECLINED premises: the three derivations over ij1's own source -- the "
                  "setContents split, the six arms and the error branch -- unpack "
                  "build/ij1src/ij154p.tar.gz")
        for line in every:
            print(f"  {line}" if line.startswith("NOTE") else f"  FAIL  {line}")
        print(f"\n{len(bad)} finding(s)")
        print("NOT checked: whether EAGER is the right ruling. A table can hold the vocabulary "
              "closed and every premise re-derived and still be wrong about what a user wants, "
              "which is why `pyfiji` and `asserts` are authored -- the same seam, and the same "
              "admission, as `sampled_cells.RULINGS`.")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help="write the ruling table")
    parser.add_argument("--check", action="store_true", help="the ruling still holds")
    parser.add_argument("--toolkit", action="store_true", help="the two Qt measurements")
    parser.add_argument("--sites", action="store_true", help="ij1's setContents sites, split")
    args = parser.parse_args(argv)

    if args.write:
        write()
        print(f"wrote {ASSET.relative_to(ROOT).as_posix()}  ({len(build())} rows)")
        return 0
    if args.toolkit:
        print(toolkit_text())
        return 0
    if args.sites:
        print(sites_text())
        return 0
    print(report())
    if args.check:
        print()
        return check()
    return 0


if __name__ == "__main__":
    sys.exit(main())
