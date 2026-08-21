"""What seven empty cells record once the statics join the snapshot -- #174's reader.

    python tools/options_census.py --check
    python tools/options_census.py --rows
    python tools/options_census.py --terms

`tools/options_census.js` is the instrument and `docs/agents/measuring.md` technique 1 is how it
runs. Four launches -- two arms crossed with two specimens -- and this reader is what says the
four tables mean one thing.

THE RULING, IN ONE SENTENCE
---------------------------
The digest #174 proposed answers **one** of the seven rows in the reference's own arm and three in
the other, because six of the ten terms live outside `Prefs` entirely and three more are `Prefs`
statics `saveOptions` omits; every term the rows move leaks past `reset()`, which is 1,034 cells
across the five that leak in the reference's arm against #173's 178; and the repair is one
reflective call to ij1's own `Prefs.loadOptions()` for 41 of the fields plus **thirteen** writes
nothing in ij1 will ever do for you -- measured, not proposed, by a `<reset+restore>` row that
brings all four launches back to their control's reading exactly.

WHAT WAS MEASURED THAT COULD NOT BE READ
----------------------------------------
* **A `Prefs.saveOptions` digest is blind to four of the seven rows and partial on the other
  three.** In the `pristine` arm -- the reference's own -- `opts` moves for `Misc...` alone. It
  never moves for `Page Setup...`, `Set Measurements...` or `Remove Shortcut...`, whose products
  are not `Prefs` fields at all, and it moves for `Conversions...` and `DICOM...` only in the
  `armed` arm. Even there it is partial: `Conversions...` also writes `ImageConverter.doScaling`,
  three `ColorProcessor` weights, `Prefs.calibrateConversions` and
  `Prefs.fullRange16bitInversions`, and `DICOM...` also writes `Prefs.openDicomsAsFloat`. So the
  answer to the ticket's first question is not "coarse" -- it is "does not reach".
* **`Prefs.saveOptions` is not even a complete reading of `Prefs`.** `calibrateConversions` is
  commented out of both `loadOptions` and `saveOptions` while its bit constant
  (`CALIBRATE_CONVERSIONS = 1<<14`) is still declared; `fullRange16bitInversions` and
  `openDicomsAsFloat` appear in neither list. Three public statics on the class, written by two
  of these rows, invisible to the class's own serialiser.
* **`Startup...` writes the file when the file is absent, and the reference records `-`.** The
  ruling prescribed exactly this re-drive and the `armed` arm is it: with
  `<fiji>/macros/RunAtStartup.ijm` deleted the row recreates it at 0 bytes and `startup` reads
  `->0b`; with the file present at 0 bytes the guard at `Startup.java:35` holds and nothing
  moves. So #148's `identity arm` is right for the committed cell **and** the gap is real for the
  other arm -- both halves, and they are not in conflict.
* **`Remove Shortcut...` removes the alphabetically first shortcut, not the first entry.** Its
  ruling says the removal happens because `getNextChoice()` returns `""` and `contains("")` is
  true of the first element of `Menus.pluginsPrefs`. Measured, `getNextChoice()` returns the
  Choice's *selected item* -- `java.awt.Choice.select("")` is a no-op for an absent item, so the
  selection stays at index 0 of `getShortcuts()`, which `Arrays.sort(CASE_INSENSITIVE_ORDER)`
  put there. On this desktop that is `*PNG...`, and `plugin02` is what goes. Same count, different
  entry, and only the measured mechanism predicts which.
* **`Menus.pluginsPrefs` holds four entries, not three.** The ruling cites
  `docs/wayfinder/ij-prefs-audit.md:31-33` and reads three of the four lines that table has:
  `plugin03` is `h,"*recent commands[9]",fiji.util.Recent_Commands`. A count taken from a citation
  one line short.
* **`isRedirectImage()` is a one-bit view of `redirectTarget`** (`Analyzer.java:313-315`), not a
  question about windows, and `redirect=second` moves it `0>1`. Worth recording because the first
  draft of the instrument's own comment had it inert on every drivable arm.
* **Every term the rows move leaks past `reset()`, and one of them is put back by something that
  is neither the row nor the reset.** In the `armed` arm `IJ.debugMode` survives one reset and is
  false by the next row's before-value, while `IJ.hideProcessStackDialog` -- set by the same
  statement of the same row -- survives to the sentinel. The only writer of `IJ.debugMode` in the
  whole v1.54p tree is `IJ.setDebugMode`, and its three live callers are `Options.java:86` (this
  row), `Functions.java:4725` (`setOption("DebugMode", ...)`) and `Functions.java:2970`
  (`restoreSettings()`). Which of the three ran is not measured here and is not guessed at; what
  IS measured is that a `debug` column would move for a reason no row owns and be restored for a
  reason no reset owns, which is a worse defect than a leak.
* **ij1 already has a partial answer and it is worth knowing how partial.**
  `ij.macro.Functions.restoreSettings()` -- the macro language's own `restoreSettings()` -- puts
  back 7 of the 15 products named below and 9 of the 41 booleans `saveOptions` packs. It also
  carries an asymmetry against its own capture: `saveSettings()` reads
  `Prefs.requireControlKey` and `Prefs.pointAutoMeasure` and `restoreSettings()` never writes
  either back -- and `Misc...` writes the first of those two.
"""
from __future__ import annotations

import argparse
import csv
import io
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
DOCS = REPO / "docs" / "wayfinder"
IJ_SRC = REPO / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

#: The four launches, keyed the way the tables are named. Two arms crossed with two specimens,
#: and neither factor may be read off the other -- #185's rule, see the instrument's header.
ARMS = ("pristine", "armed")
SPECIMENS = ("a", "b")
LAUNCHES = tuple(f"{arm}.{spec}" for arm in ARMS for spec in SPECIMENS)

#: The ten term columns, in the order the instrument emits them, with the owner of each. `opts`
#: is the digest #174 proposed, kept as ij1's own two integers rather than a hash so the delta
#: can be named; the nine after it are what that digest cannot reach.
TERMS = ("opts", "prefsx", "conv", "ijx", "divzero", "meas", "printer", "shortcuts", "startup",
         "drawlab")
OWNER = {
    "opts": "ij.Prefs, via saveOptions(Properties) -- 41 booleans as two ints",
    "prefsx": "ij.Prefs -- the three public statics saveOptions omits",
    "conv": "ij.process.ImageConverter.doScaling + ColorProcessor's three weights",
    "ijx": "ij.IJ.debugMode + hideProcessStackDialog",
    "divzero": "ij.process.FloatBlitter.divideByZeroValue",
    "meas": "ij.plugin.filter.Analyzer.systemMeasurements/precision/redirectTarget/redirectTitle",
    "printer": "ij.plugin.filter.Printer -- seven private statics",
    "shortcuts": "ij.Menus.pluginsPrefs -- a private static Vector",
    "startup": "the filesystem -- <fiji>/macros/RunAtStartup.ijm",
    "drawlab": "ij.plugin.filter.Analyzer.drawLabels -- #173's term, carried for the restore",
}

#: The seven labels with their `docs/wayfinder/command-effects.tsv` row index. All seven are
#: tiered `invariant` there and all seven read `obs_a = obs_b = -`.
EXPECTED = (
    (86, "Page Setup..."),
    (129, "Conversions..."),
    (130, "DICOM..."),
    (134, "Misc..."),
    (140, "Startup..."),
    (351, "Set Measurements..."),
    (381, "Remove Shortcut..."),
)
SEVEN = tuple(label for _, label in EXPECTED)

#: What each row moves, per arm, as measured in all four launches. `()` is a finding rather than
#: a miss: under that precondition the row really does write back what was already there.
MOVED = {
    "pristine": {
        "Page Setup...": ("printer",),
        "Conversions...": ("conv",),
        "DICOM...": (),
        "Misc...": ("opts",),
        "Startup...": (),
        "Set Measurements...": ("meas",),
        "Remove Shortcut...": ("shortcuts",),
    },
    "armed": {
        "Page Setup...": ("printer",),
        "Conversions...": ("opts", "prefsx", "conv"),
        "DICOM...": ("opts", "prefsx"),
        "Misc...": ("opts", "ijx", "divzero"),
        "Startup...": ("startup",),
        "Set Measurements...": ("meas",),
        "Remove Shortcut...": ("shortcuts",),
    },
}

#: THE ANSWER TO THE TICKET'S FIRST QUESTION, as a set rather than a paragraph: the rows for which the
#: proposed `Prefs.saveOptions` digest moves at all. One of seven in the reference's own arm.
DIGEST_COVERS = {
    "pristine": ("Misc...",),
    "armed": ("Conversions...", "DICOM...", "Misc..."),
}
#: And the rows the digest can never see, because their whole product is outside `Prefs`.
DIGEST_BLIND = ("Page Setup...", "Set Measurements...", "Remove Shortcut...", "Startup...")

#: The leak, per arm: terms whose post-walk sentinel reading differs from the pre-walk control's.
#: `startup` never leaks because the armed arm's own row puts the file back at 0 bytes, and
#: `drawlab` never leaks because none of these seven rows writes it -- it is #173's row that does.
LEAKS = {
    "pristine": ("opts", "conv", "meas", "printer", "shortcuts"),
    "armed": ("opts", "prefsx", "conv", "ijx", "divzero", "meas", "printer", "shortcuts"),
}
#: The repair, measured: after `restoreStatics()` every term is back at the control's reading in
#: every launch. An empty residue is the claim `--check` refuses on.
RESTORE_RESIDUE: tuple = ()
#: `restoreStatics()`'s own tally, from the env table. 24 = one `Prefs.loadOptions()` call for 41
#: booleans, thirteen enumerated static writes, `Menus.pluginsPrefs`, and the startup file. The
#: SPLIT is the finding: 41 fields for one call, and thirteen that nothing in ij1 restores.
RESTORE_TALLY = "24 restored, 0 failed"
LOADOPTIONS_FIELDS = 41
ENUMERATED_WRITES = 13

#: The corpus, and the reach of each leak: a term written at row `i` is wrong for every row after
#: it, which is `CORPUS_ROWS - 1 - i`. #173 priced one term at 178 rows; these five come to
#: 1,034 between them, and `--check` re-derives both figures off the committed reference rather
#: than trusting the arithmetic here.
CORPUS = "command-effects.tsv"
CORPUS_ROWS = 424
LEAK_REACH = 1034

#: The blast radius of a single whole-digest key, counted off the corpus: rows whose class
#: assigns one of the 41 booleans somewhere. An UPPER BOUND, because a class is not a row -- 20
#: of the 59 are `ij.plugin.Selection` rows and only some of its arms write `blackBackground`.
#: Stated as a bound on purpose; #170's rule is that an absence owes a count of what was read.
DIGEST_WRITER_FILES = 19
DIGEST_WRITER_FIELDS = 39
DIGEST_BLAST_ROWS = 59

#: `ij.macro.Functions.restoreSettings()` is ij1's own list of the statics it thinks a caller
#: must be able to put back -- the closest thing to an authoritative answer, and it is partial.
IJ1_RESTORE_COVERS = 7
IJ1_RESTORE_TOTAL = 15
IJ1_RESTORE_OF_41 = 9
#: And it does not restore two fields its own `saveSettings()` captures. `Misc...` writes the
#: first of the two, which is what makes the asymmetry this ticket's business and not a curio.
IJ1_SAVE_NOT_RESTORED = ("requireControlKey", "pointAutoMeasure")

#: `Menus.pluginsPrefs` on this desktop, and the entry the bare arm removes. Four, not the three
#: the ruling took from a citation one line short of the table it names.
SHORTCUTS_AT_START = 4
SHORTCUT_REMOVED = "*PNG...[0]"


class Refusal(RuntimeError):
    """A committed table does not say what this reader says it says."""


def _read(name: str) -> list:
    p = DOCS / name
    if not p.exists():
        raise Refusal(f"missing committed table: {p}")
    with io.open(p, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def tables() -> dict:
    """The four census tables, keyed `<arm>.<specimen>`."""
    return {k: _read(f"options-census.{k}.tsv") for k in LAUNCHES}


def envs() -> dict:
    """The four env tables, as `{launch: {what: value}}`."""
    return {k: {r["what"]: r["value"] for r in _read(f"options-census-env.{k}.tsv")}
            for k in LAUNCHES}


def _moved_set(row: dict) -> tuple:
    raw = row["moved"]
    return () if raw == "-" else tuple(raw.split(","))


def _before(cell: str) -> str:
    return cell.partition(">")[0]


def _after(cell: str) -> str:
    return cell.partition(">")[2]


#: ij1's own bit names, read out of `Prefs.java` rather than retyped, so a decoded delta cannot
#: drift from the jar. `None` means the source is not present (a worktree without `build/ij1src`),
#: and the decoder then prints the integers alone rather than refusing -- the decode is a
#: convenience for `--rows`, never a thing `--check` rests on.
def bit_names() -> tuple:
    src = IJ_SRC / "Prefs.java"
    if not src.exists():
        return ({}, {})
    text = io.open(src, encoding="utf-8").read()

    def block(first: str) -> dict:
        i = text.index(f"{first}=1<<0")
        chunk = text[text.rindex("\n", 0, i):]
        chunk = chunk[:chunk.index(";")]
        out = {}
        for name, shift in re.findall(r"([A-Z_0-9]+)\s*=\s*1<<(\d+)", chunk):
            out[1 << int(shift)] = name
        return out

    return (block("USE_POINTER"), block("USE_SYSTEM_PROXIES"))


def decode_opts(cell: str) -> str:
    """`549601296/2>545406992/2` -> the bit names that moved, or the integers if unknown."""
    o1, o2 = bit_names()
    if not o1:
        return cell
    before, after = _before(cell), _after(cell)
    if not after:
        return cell
    out = []
    for names, idx in ((o1, 0), (o2, 1)):
        try:
            b = int(before.split("/")[idx])
            a = int(after.split("/")[idx])
        except (ValueError, IndexError):
            return cell
        for mask, name in sorted(names.items()):
            if (b & mask) != (a & mask):
                out.append(f"{name} {'0>1' if a & mask else '1>0'}")
    return ", ".join(out) if out else "-"


def findings() -> list:
    """Everything `--check` refuses on. Empty means the tables say what the docstring says."""
    bad = []
    T = tables()

    # ---- shape: a control, the seven, a sentinel, and a restore probe
    want_rows = len(SEVEN) + 3
    for k, rows in T.items():
        arm, spec = k.split(".")
        if len(rows) != want_rows:
            bad.append(f"{k}: {len(rows)} rows, expected {want_rows} (the seven, plus a "
                       f"control, a sentinel and a restore probe)")
            continue
        if rows[0]["outcome"] != "CONTROL" or rows[0]["label"] != "<no command>":
            bad.append(f"{k}: the first row is not the control")
        if rows[-2]["outcome"] != "SENTINEL" or rows[-2]["label"] != "<reset only>":
            bad.append(f"{k}: row -2 is not the sentinel, so nothing can see a leak")
        if rows[-1]["outcome"] != "RESTORE" or rows[-1]["label"] != "<reset+restore>":
            bad.append(f"{k}: row -1 is not the restore probe, so nothing can see the repair")
        for r in rows:
            if r["arm"] != arm or r["spec"] != spec:
                bad.append(f"{k}: a row is labelled arm={r['arm']!r} spec={r['spec']!r}")
                break
    if bad:
        return bad

    # ---- the seven, in the corpus's own row order
    order = sorted(EXPECTED)
    for k, rows in T.items():
        got = [(int(r["order"]), r["label"]) for r in rows[1:-2]]
        if got != order:
            bad.append(f"{k}: the seven rows are {got!r}, expected {order!r}")
        for r in rows[1:-2]:
            if r["outcome"] != "OK":
                bad.append(f"{k}: {r['label']!r} came back {r['outcome']!r}, not OK")

    # ---- the control moved nothing, in all four launches
    for k, rows in T.items():
        if _moved_set(rows[0]):
            bad.append(f"{k}: the control moved {rows[0]['moved']!r} -- that is this "
                       f"instrument's own footprint, not a row's")

    # ---- every specimen pair agrees on every column but `spec` and `ms`
    for arm in ARMS:
        A, B = T[f"{arm}.a"], T[f"{arm}.b"]
        for ra, rb in zip(A, B):
            for col in ra:
                if col in ("spec", "ms"):
                    continue
                if ra[col] != rb[col]:
                    bad.append(f"{arm}: {ra['label']!r} differs between specimens on {col}: "
                               f"a={ra[col]!r} b={rb[col]!r} -- the cell is not invariant and "
                               f"the ruling says every one of them is")

    # ---- what each row moved, per arm, exactly
    for k, rows in T.items():
        arm = k.split(".")[0]
        for r in rows[1:-2]:
            want = MOVED[arm][r["label"]]
            got = _moved_set(r)
            if got != want:
                bad.append(f"{k}: {r['label']!r} moved {got!r}, the ruling says {want!r}")

    # ---- THE DIGEST QUESTION, which is what #174 asked
    for k, rows in T.items():
        arm = k.split(".")[0]
        covered = tuple(r["label"] for r in rows[1:-2] if "opts" in _moved_set(r))
        if covered != DIGEST_COVERS[arm]:
            bad.append(f"{k}: the proposed digest moves for {covered!r}; the ruling says "
                       f"{DIGEST_COVERS[arm]!r} -- that count IS the answer to #174")
        for label in DIGEST_BLIND:
            row = next(r for r in rows[1:-2] if r["label"] == label)
            if "opts" in _moved_set(row):
                bad.append(f"{k}: {label!r} moved the digest, so its product is not outside "
                           f"Prefs after all and DIGEST_BLIND is wrong")
    # And for the three rows the digest DOES see, it is partial: each also moves a term the
    # digest cannot reach. Without this the answer would be "coarse" rather than "does not
    # reach", which is a different ruling.
    for spec in SPECIMENS:
        rows = {r["label"]: r for r in T[f"armed.{spec}"]}
        for label, extra in (("Conversions...", ("prefsx", "conv")),
                             ("DICOM...", ("prefsx",)),
                             ("Misc...", ("ijx", "divzero"))):
            got = _moved_set(rows[label])
            missing = [t for t in extra if t not in got]
            if missing:
                bad.append(f"armed.{spec}: {label!r} must also move {extra!r} -- the digest is "
                           f"partial even where it moves; it did not move {missing!r}")

    # ---- Page Setup: one static on a bare arm, six on the other, and `center` is the pair
    for spec in SPECIMENS:
        p = {r["label"]: r for r in T[f"pristine.{spec}"]}["Page Setup..."]
        a = {r["label"]: r for r in T[f"armed.{spec}"]}["Page Setup..."]
        if "/ct=1" not in _before(p["printer"]) or "/ct=0" not in _after(p["printer"]):
            bad.append(f"pristine.{spec}: Page Setup...'s bare arm must flip `center` 1>0 "
                       f"(Printer.java:55 over the :15 initialiser); it reads {p['printer']!r}")
        for want in ("sc=50", "bd=1", "lb=1", "ps=1", "rt=1", "as=1"):
            if want not in _after(a["printer"]):
                bad.append(f"armed.{spec}: Page Setup...'s other arm must set {want}; the cell "
                           f"reads {a['printer']!r}")
        if "/ct=1" not in _after(a["printer"]):
            bad.append(f"armed.{spec}: with `center` in the options string it must NOT move -- "
                       f"that is the one field the two arms disagree about; {a['printer']!r}")

    # ---- Conversions: the row the digest is blindest to, and why
    for spec in SPECIMENS:
        p = {r["label"]: r for r in T[f"pristine.{spec}"]}["Conversions..."]
        if _before(p["conv"]).split("/")[0] != "scale=1" \
                or _after(p["conv"]).split("/")[0] != "scale=0":
            bad.append(f"pristine.{spec}: Conversions... must flip ImageConverter.doScaling 1>0 "
                       f"(Options.java:186 over the ImageConverter.java:15 initialiser); it "
                       f"reads {p['conv']!r}")
        a = {r["label"]: r for r in T[f"armed.{spec}"]}["Conversions..."]
        if "w=0.299,0.587,0.114" not in _after(a["conv"]):
            bad.append(f"armed.{spec}: the weighted arm must set ColorProcessor's weights to "
                       f"0.299/0.587/0.114 (Options.java:195); it reads {a['conv']!r}")
        if "calib=1" not in _after(a["prefsx"]) or "full=1" not in _after(a["prefsx"]):
            bad.append(f"armed.{spec}: the other arm must set calibrateConversions and "
                       f"fullRange16bitInversions, NEITHER of which saveOptions packs; it reads "
                       f"{a['prefsx']!r}")

    # ---- DICOM: an identity arm in the reference and all five fields in the other
    for spec in SPECIMENS:
        p = {r["label"]: r for r in T[f"pristine.{spec}"]}["DICOM..."]
        if _moved_set(p):
            bad.append(f"pristine.{spec}: DICOM... must move NOTHING -- all five writes are "
                       f"false over false, which is what makes #148's `identity arm` right; it "
                       f"moved {p['moved']!r}")
        a = {r["label"]: r for r in T[f"armed.{spec}"]}["DICOM..."]
        if "dcmf=1" not in _after(a["prefsx"]):
            bad.append(f"armed.{spec}: openDicomsAsFloat must go 0>1, and it is in no "
                       f"preference key at all (Prefs.java:122); it reads {a['prefsx']!r}")
        named = decode_opts(a["opts"])
        for want in ("ROTATE_YZ", "FLIP_XZ", "IGNORE_RESCALE_SLOPE", "FIXED_DICOM_SCALING"):
            if want not in named:
                bad.append(f"armed.{spec}: DICOM...'s other arm must set {want}; the decoded "
                           f"delta is {named!r}")

    # ---- Misc: one bit on a bare arm, and it is the one the ruling named
    for spec in SPECIMENS:
        p = {r["label"]: r for r in T[f"pristine.{spec}"]}["Misc..."]
        named = decode_opts(p["opts"])
        if named != "RUN_SOCKET_LISTENER 1>0":
            bad.append(f"pristine.{spec}: Misc...'s bare arm must move RUN_SOCKET_LISTENER 1>0 "
                       f"and nothing else; the decoded delta is {named!r}")
        a = {r["label"]: r for r in T[f"armed.{spec}"]}["Misc..."]
        if _after(a["ijx"]) != "debug=1/hideps=1":
            bad.append(f"armed.{spec}: the other arm must set both IJ statics; it reads "
                       f"{a['ijx']!r}")
        if _after(a["divzero"]) != "0":
            bad.append(f"armed.{spec}: divide=0 must reach FloatBlitter.divideByZeroValue; it "
                       f"reads {a['divzero']!r}")

    # ---- Startup: the ruling's own prescribed re-drive, both halves
    for spec in SPECIMENS:
        p = {r["label"]: r for r in T[f"pristine.{spec}"]}["Startup..."]
        if _moved_set(p) or p["startup"] != "0b>0b":
            bad.append(f"pristine.{spec}: with the file present at 0 bytes Startup... must move "
                       f"nothing -- that is #148's identity arm; it reads {p['startup']!r} and "
                       f"moved {p['moved']!r}")
        a = {r["label"]: r for r in T[f"armed.{spec}"]}["Startup..."]
        if a["startup"] != "->0b":
            bad.append(f"armed.{spec}: with the file DELETED the row must write it back at 0 "
                       f"bytes, which is the gap the ruling asked to be proved; it reads "
                       f"{a['startup']!r}")
        if "deleted" not in a["armed_how"]:
            bad.append(f"armed.{spec}: the armed_how column must say the file was deleted, or "
                       f"the reading cannot be attributed; it says {a['armed_how']!r}")

    # ---- Set Measurements: the row whose own ruling says a no-op port passes
    for spec in SPECIMENS:
        p = {r["label"]: r for r in T[f"pristine.{spec}"]}["Set Measurements..."]
        if not _before(p["meas"]).startswith("m=19/") or not _after(p["meas"]).startswith("m=0/"):
            bad.append(f"pristine.{spec}: systemMeasurements must go 19>0 -- AREA|MEAN|MIN_MAX "
                       f"to nothing, every checkbox false under macro options; it reads "
                       f"{p['meas']!r}")
        if "/rt=None" not in _after(p["meas"]):
            bad.append(f"pristine.{spec}: redirectTitle must go empty>None, which is a SECOND "
                       f"field moving on the bare arm; it reads {p['meas']!r}")
        a = {r["label"]: r for r in T[f"armed.{spec}"]}["Set Measurements..."]
        for want in ("m=147", "p=5", "ri=1", "rt=second"):
            if want not in _after(a["meas"]):
                bad.append(f"armed.{spec}: the other arm must reach {want}; it reads "
                           f"{a['meas']!r}")

    # ---- Remove Shortcut: four entries, and WHICH one goes
    for spec in SPECIMENS:
        ctl = T[f"pristine.{spec}"][0]
        if not _before(ctl["shortcuts"]).startswith(f"n={SHORTCUTS_AT_START}/"):
            bad.append(f"pristine.{spec}: Menus.pluginsPrefs must hold "
                       f"{SHORTCUTS_AT_START} entries at the control -- the ruling says three, "
                       f"from a citation one line short of ij-prefs-audit.md's table; it reads "
                       f"{_before(ctl['shortcuts'])[:60]!r}")
        p = {r["label"]: r for r in T[f"pristine.{spec}"]}["Remove Shortcut..."]
        if not _after(p["shortcuts"]).startswith(f"n={SHORTCUTS_AT_START - 1}/"):
            bad.append(f"pristine.{spec}: the bare arm must remove exactly one; it reads "
                       f"{p['shortcuts']!r}")
        if SHORTCUT_REMOVED not in _before(p["shortcuts"]) \
                or SHORTCUT_REMOVED in _after(p["shortcuts"]):
            bad.append(f"pristine.{spec}: the entry removed must be {SHORTCUT_REMOVED!r} -- the "
                       f"alphabetically first `*` command, not the first element of the Vector, "
                       f"and that is the ruling's mechanism corrected")
        a = {r["label"]: r for r in T[f"armed.{spec}"]}["Remove Shortcut..."]
        if _after(a["shortcuts"]) != "n=0":
            bad.append(f"armed.{spec}: `remove ` must empty the Vector; it reads "
                       f"{a['shortcuts']!r}")

    # ---- THE LEAK, in all four launches, term by term
    for k, rows in T.items():
        arm = k.split(".")[0]
        ctl, sen = rows[0], rows[-2]
        leaked = tuple(t for t in TERMS if ctl[t] != sen[t])
        if leaked != LEAKS[arm]:
            bad.append(f"{k}: the terms that leak past reset() are {leaked!r}; the ruling says "
                       f"{LEAKS[arm]!r} -- the sentinel's BEFORE value against the control's is "
                       f"the only reading that can see this")
        if _moved_set(sen):
            bad.append(f"{k}: the sentinel drove nothing and moved {sen['moved']!r}")
        # Every term a row moved in this arm must be in the leak set, and that is the whole
        # point: nothing in `reset()` puts any of them back.
        moved_any = {t for label in SEVEN for t in MOVED[arm][label]}
        for t in sorted(moved_any - set(LEAKS[arm]) - {"startup"}):
            bad.append(f"{k}: {t} is moved by a row and is not in the leak set, so something "
                       f"restores it and the ruling does not say what")

    # ---- THE REPAIR, measured in the same launch as the leak
    for k, rows in T.items():
        ctl, res = rows[0], rows[-1]
        residue = tuple(t for t in TERMS if ctl[t] != res[t])
        if residue != RESTORE_RESIDUE:
            bad.append(f"{k}: after restoreStatics() the terms still differing from the control "
                       f"are {residue!r}; the ruling says {RESTORE_RESIDUE!r}")
        if _moved_set(res):
            bad.append(f"{k}: the restore probe drove nothing and moved {res['moved']!r}")
        if RESTORE_TALLY not in res["note"]:
            bad.append(f"{k}: the restore probe's note must carry {RESTORE_TALLY!r}; it reads "
                       f"{res['note']!r}")

    # ---- the debug anomaly: measured, named, and not explained away
    for spec in SPECIMENS:
        rows = {r["label"]: r for r in T[f"armed.{spec}"]}
        if _after(rows["Startup..."]["ijx"]) != "debug=1/hideps=1":
            bad.append(f"armed.{spec}: IJ.debugMode must still be set on the Startup... row -- "
                       f"it survives one reset; it reads {rows['Startup...']['ijx']!r}")
        if _before(rows["Set Measurements..."]["ijx"]) != "debug=0/hideps=1":
            bad.append(f"armed.{spec}: by the next row IJ.debugMode is false while "
                       f"hideProcessStackDialog -- set by the same statement of the same row -- "
                       f"is not. That asymmetry is the finding; it reads "
                       f"{rows['Set Measurements...']['ijx']!r}")

    # ---- the committed reference, tied to this reader rather than quoted at it
    corpus = _read(CORPUS)
    if len(corpus) != CORPUS_ROWS:
        bad.append(f"{CORPUS} has {len(corpus)} rows, this reader is pinned at {CORPUS_ROWS}")
    else:
        for want_i, label in EXPECTED:
            got = corpus[want_i]["label"]
            if got != label:
                bad.append(f"{CORPUS} row {want_i} is {got!r}, this reader expects {label!r}")
        for _, label in EXPECTED:
            row = next((r for r in corpus if r["label"] == label), None)
            if row is None:
                bad.append(f"{CORPUS} has no row labelled {label!r}")
                continue
            if row["obs_a"] != "-" or row["obs_b"] != "-":
                bad.append(f"{CORPUS}: {label!r} is no longer an empty cell "
                           f"(obs_a={row['obs_a'][:40]!r}) -- either it was re-taken or this "
                           f"reader is measuring a row that already has an observable")
            if row["tier"] != "invariant":
                bad.append(f"{CORPUS}: {label!r} is tiered {row['tier']!r}; all seven are "
                           f"`invariant` and the specimen-invariance above is why")
        # The reach of the leak, re-derived off the corpus rather than trusted.
        reach = 0
        for i, label in EXPECTED:
            if set(MOVED["pristine"][label]) & set(LEAKS["pristine"]):
                reach += len(corpus) - 1 - i
        if reach != LEAK_REACH:
            bad.append(f"the five terms that leak in the reference's arm reach {reach} rows; "
                       f"this reader is pinned at {LEAK_REACH}")

    # ---- ij1's own restore list, read out of the jar's source when it is present
    src = IJ_SRC / "macro" / "Functions.java"
    if src.exists():
        text = io.open(src, encoding="utf-8").read()
        body = text[text.index("\tvoid restoreSettings()"):]
        body = body[:body.index("\n\t}")]
        cap = text[text.index("\tvoid saveSettings()"):]
        cap = cap[:cap.index("\n\t}")]
        for field in IJ1_SAVE_NOT_RESTORED:
            if not re.search(r"\b" + field + r"\b", cap):
                bad.append(f"saveSettings() no longer captures {field!r}, so the asymmetry this "
                           f"reader records is gone")
            if re.search(r"Prefs\." + field + r"\s*=", body):
                bad.append(f"restoreSettings() now restores {field!r}; the asymmetry this "
                           f"reader records has been fixed upstream")
        for must in ("ImageConverter.setDoScaling", "IJ.setDebugMode",
                     "Analyzer.setMeasurements", "FloatBlitter.divideByZeroValue"):
            if must not in body:
                bad.append(f"restoreSettings() no longer contains {must!r}, so the coverage "
                           f"figure {IJ1_RESTORE_COVERS}/{IJ1_RESTORE_TOTAL} is stale")
        for must_not in ("Printer", "pluginsPrefs", "RunAtStartup", "drawLabels"):
            if must_not in body:
                bad.append(f"restoreSettings() now mentions {must_not!r}; the coverage figure "
                           f"is stale in the other direction")

    # ---- the env tables say which arm, which specimen, and what the repair did
    E = envs()
    for k, e in E.items():
        arm, spec = k.split(".")
        if not e.get("arm", "").startswith(arm):
            bad.append(f"{k}: the env table's `arm` reads {e.get('arm')!r}")
        if not e.get("specimen", "").startswith(spec):
            bad.append(f"{k}: the env table's `specimen` reads {e.get('specimen')!r}")
        if e.get("restoreStatics()") != RESTORE_TALLY:
            bad.append(f"{k}: restoreStatics() reports {e.get('restoreStatics()')!r}, expected "
                       f"{RESTORE_TALLY!r}")
        if e.get("startup macro restored") != "yes":
            bad.append(f"{k}: the launch deleted a file in the Fiji install and the env table "
                       f"does not say it was put back: {e.get('startup macro restored')!r}")
        leak = e.get("terms that leak past reset()", "")
        if not leak.startswith(", ".join(LEAKS[arm])):
            bad.append(f"{k}: the env table's leak line reads {leak!r}")

    return bad


def _rows() -> None:
    T = tables()
    w = max(len(label) for label in SEVEN)
    print(f"{'row':>4}  {'label'.ljust(w)}  {'pristine':<12}  {'armed':<22}  digest sees it")
    for order, label in sorted(EXPECTED):
        p = ",".join(MOVED["pristine"][label]) or "-"
        a = ",".join(MOVED["armed"][label]) or "-"
        sees = []
        for arm in ARMS:
            if label in DIGEST_COVERS[arm]:
                sees.append(arm)
        print(f"{order:>4}  {label.ljust(w)}  {p:<12}  {a:<22}  {','.join(sees) or 'never'}")
    print()
    for spec in SPECIMENS:
        for arm in ARMS:
            rows = {r["label"]: r for r in T[f"{arm}.{spec}"]}
            for label in ("Conversions...", "DICOM...", "Misc..."):
                named = decode_opts(rows[label]["opts"])
                if named != "-":
                    print(f"  {arm}.{spec} {label:<20} {named}")
        break
    print()
    for k in LAUNCHES:
        rows = T[k]
        arm = k.split(".")[0]
        n = sum(1 for r in rows[1:-2] if r["moved"] != "-")
        print(f"  {k:<12} {n} of {len(SEVEN)} rows moved something; "
              f"{len(LEAKS[arm])} of {len(TERMS)} terms leak past reset(); "
              f"restore residue {len(RESTORE_RESIDUE)}")


def _terms() -> None:
    print("ten terms, and the owner of each -- six of them are not `Prefs` at all:")
    for t in TERMS:
        print(f"  {t:<10} {OWNER[t]}")
    print()
    print(f"the digest #174 proposed (`opts`) moves for {len(DIGEST_COVERS['pristine'])} of "
          f"{len(SEVEN)} rows in the reference's own arm and "
          f"{len(DIGEST_COVERS['armed'])} in the other, and is partial on every one of those:")
    print(f"  blind to {', '.join(DIGEST_BLIND)}")
    print()
    print(f"as a single key it would also be a column up to {DIGEST_BLAST_ROWS} of "
          f"{CORPUS_ROWS} corpus rows can move ({DIGEST_WRITER_FIELDS} of "
          f"{LOADOPTIONS_FIELDS} booleans are assigned outside Prefs.java, over "
          f"{DIGEST_WRITER_FILES} files) -- an upper bound, since a class is not a row.")
    print()
    print(f"the repair: one reflective `Prefs.loadOptions()` for {LOADOPTIONS_FIELDS} booleans, "
          f"then {ENUMERATED_WRITES} enumerated writes plus a Vector and a file.")
    print(f"ij1's own `Functions.restoreSettings()` reaches {IJ1_RESTORE_COVERS} of "
          f"{IJ1_RESTORE_TOTAL} of these products and {IJ1_RESTORE_OF_41} of "
          f"{LOADOPTIONS_FIELDS} booleans, and never puts back "
          f"{' or '.join(IJ1_SAVE_NOT_RESTORED)}, which its own saveSettings() captures.")
    print()
    print(f"without that reset() change the five terms that leak in the reference's arm publish "
          f"{LEAK_REACH} cells that are the walk's history rather than any row's.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="refuse if the committed tables do not say what this reader says")
    ap.add_argument("--rows", action="store_true", help="what each of the seven moved, per arm")
    ap.add_argument("--terms", action="store_true", help="the ten terms, and what they cost")
    args = ap.parse_args(argv)
    if not (args.check or args.rows or args.terms):
        args.check = True
    if args.rows:
        _rows()
    if args.terms:
        _terms()
    if args.check:
        try:
            bad = findings()
        except Refusal as exc:
            print(f"REFUSED: {exc}")
            return 1
        if bad:
            print(f"REFUSED ({len(bad)}):")
            for b in bad:
                print(f"  - {b}")
            return 1
        print(f"OK: {len(LAUNCHES)} launches, {len(SEVEN)} rows, {len(TERMS)} terms; every cell "
              f"invariant across specimens; the digest answers "
              f"{len(DIGEST_COVERS['pristine'])} of {len(SEVEN)} rows; "
              f"{len(LEAKS['pristine'])} terms leak into {LEAK_REACH} cells and "
              f"restoreStatics() puts all of them back")
    return 0


if __name__ == "__main__":
    sys.exit(main())
