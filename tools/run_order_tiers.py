"""Which measured tiers are not about the specimens — #163, re-pointed by #185.

[ADR 0014](../docs/adr/0014-evidence-tiers.md) makes a command's evidence tier **measured**:
drive the row against two deliberately-disagreeing specimens and ask whether the observable
differs. `docs/wayfinder/command-effects.tsv` is that measurement, and the tier decides what a
ticket owes — a `specimen-dependent` row owes a purpose-built reference, an `invariant` one's
evidence is the reference itself.

THE CONFOUND THIS WAS BUILT FOR IS GONE, AND THAT IS WHY THE MODULE STILL EXISTS
--------------------------------------------------------------------------------
#163 found it: `command_effects.js` drove pass a then pass b **in one JVM**, so pass a was a row's
*first* invocation there and pass b its *second*. A row whose observable included a first-time-only
effect — a singleton dialog opened, a preference key created, a static cache filled — differed
between the passes for a reason that had nothing to do with the specimens, and ADR 0014 charged the
row a purpose-built reference on the strength of it. Ten rows read that way.

[#185](https://github.com/aseeber/PyFiji/issues/185) re-took the reference **one specimen per
launch**, so every pass is now its row's first invocation by construction. **Nine of the ten came
out licensed**; `SETTLED` names them and `findings()` fires if one comes back. What is left in
`KNOWN` is one flaky row and one that arrived.

**So this module is no longer a screen for a known confound. It is the standing ceiling:** which
`specimen-dependent` tiers are not licensed by the specimens, whatever the cause. That job did not
change and the census did — twice over, because the re-take both retired causes and exposed a new
one. Two rows were also **re-attributed** on the way: #163 read `Channels Tool...` and
`Color Picker...` as the singleton dialog and the first re-take run measured them as the dismisser's
poll, before the second run licensed both. A census corrected by driving it rather than by
re-reading it.

THE 2x2, AND THE CELL THAT HAS NOW BEEN MEASURED
-------------------------------------------------
The two axes were the specimen and the invocation count, and #163 could only fill three cells:

                     first invocation      second invocation
    specimen a       `after_a`             `again_after`  (#155, four rows)
    specimen b       ** MISSING **         `after_b`

`after_a` against `after_b` moved along *both* axes, which was the confound; `again_after` against
`after_b` held the invocation count still, but at *second*, a state a click on a fresh Fiji never
has. **So the control proved the cause and could not supply the tier.** #163 therefore refused to
say what the corrected tier was, and #185 measured the missing cell — `after_b` is now (specimen b,
first invocation) — which makes that refusal checkable. It was right: of the nine tiers #163 called
unlicensed, **eight corrected to `invariant`** and one did not -- and the one that did not,
`Color Balance...`, corrected on the *first* of the re-take's two runs and not on the second, which
is a stronger result than either verdict alone: the row is a coin toss, not a measurement. A module
that had guessed the corrected tier would have been wrong about it in both directions.

The refusal therefore stands as a rule and not as a phase. This module still reports that a tier is
**not licensed by the specimens** and never that the corrected tier is `invariant`, because a cause
named is not a measurement taken. Where both passes moved something, `would_agree` does the
arithmetic — strike the `a_only` terms and see whether the two cells agree — and it is labelled
arithmetic on contaminated cells. For much of the census not even that is available: `would_agree`
is `None` where one pass moved nothing at all, because striking a term from a cell the command never
wrote is a fiction.

THE FLOOR AND THE CEILING
--------------------------
`command_survey.pane_tier` already carries a floor: a row that rewrote the same image's pixels
cannot be invariant, so the check can promote a row to `specimen-dependent` and never demote one.
This is the **ceiling** on the same axis: it can say a `specimen-dependent` tier is unlicensed and
never that an `invariant` one is wrong. Two predicates over the same observable, pushing from
opposite sides, and neither needs a launch.

THE PRECONDITION, HARVESTED FROM THE TABLE, AND THE HARVEST IS ITS OWN ORACLE
-----------------------------------------------------------------------------
Telling an `a_only` term from a real effect needs the precondition's value for each field,
per specimen — and the reference does not carry one. It carries something better: two independent
witnesses of it in every row.

* A pass whose `obs` is `-` moved nothing, so every after-value it reports is the precondition's.
* For a pass that did move a field, `obs`'s `field=before>after` gives the before-side, which is the
  precondition's value for that specimen.

Every field is read tens of times over the 424 rows and the readings must agree; `precondition()`
raises when they do not, so the harvest is an assertion rather than a convenience. It fired twice
while being written, and both were real:

* `img.fi` disagreed because the redaction token `<tmp>` **contains a `>`**, so splitting
  `field=before>after` on the first `>` truncated it. The four tokens are guarded across the split.
* `prefs` disagreed because the two columns speak two vocabularies: `obs` carries the digest pair
  and `afterSide` carries the *delta* (`command_effects.js:1156-1157`). Its after-space precondition
  is `-`, spelled out rather than harvested.

WHY THE UNION RE-ADMITS THE PRECONDITION, WHICH IS WHY THIS IS NOT A ONE-LINE CHECK
-----------------------------------------------------------------------------------
`afterSide` compares the after-value of every field *either* pass touched, and the union is the
right choice: it stops "did not move" and "moved to the value it already held" from reading as a
difference (`command_effects.js:1142-1147`). But a field enters the union because **some** pass
moved it, and its after-value is read on a pass that did not. On the three `ContrastAdjuster` rows
pass a clears the threshold and pass b does nothing at all, so the union holds `img.thr` and the two
after-values are `51-199` against `61259-62009` — each specimen's own precondition, on a field
neither of the compared passes wrote. The header's own rule (*"a before-value belongs to the
precondition, not to the effect"*, `:105`) is being broken by the machinery built to keep it,
because the union comes from a pass that is not one of the two being read.

So the test is on the **pass**, not the field: a pass whose whole observable is `-` moved nothing,
which makes every after-value it reports the precondition's, and nothing it disagrees about is
evidence about the specimens. Where both passes moved something, every differing term that is not a
`a_only` one is a real effect difference and the tier stands — which is how `Make Composite`
keeps its tier while its cell carries the Channels singleton. It is also why the filter rows that
move pixels on one specimen and nothing on the other keep theirs: an inert pass costs a row its
residual, but with no `a_only` term there is nothing to make the tier unlicensed, and a
filter that is a no-op on one specimen is exactly what ADR 0014 wants the tier to catch. `residual`
is that set, and a tier is unlicensed when the residual is empty and one differing term is an
`a_only` one.

WHAT COUNTS AS A FIRST-INVOCATION TERM, AND THE DIRECTION IS THE DISCRIMINATOR
------------------------------------------------------------------------------
`wins`, `prefs` and `dlg` name a window, a preference key and a dialog. None of them can carry a
pixel, a dimension or a range, so a disagreement in one of them is not about the specimens by
construction. That alone is not enough: `Salt and Pepper` and `Swap Quadrants` disagree on `wins`
because pass **b** opened the Log window with an error the 16-bit specimen earned, which is the tier
working exactly as ADR 0014 intends.

**The direction settles it, and since #185 it settles something else.** `a_side_extra` tests
whether a window, key or dialog is present on the a side and absent on the b side, and that test is
unchanged. What changed is what it *licenses*.

Before [#185](https://github.com/aseeber/PyFiji/issues/185) the reference drove both specimens in
one JVM, so pass a was the row's first invocation and pass b its second: an a-side extra was a thing
the first invocation created and the second found already there, and that was the whole
discrimination. **The reference is now two launches, one specimen each, so both passes are first
invocations and that warrant is gone.** An a-side extra is now simply an *asymmetry between two
launches*, which is why the field is called `a_only` and not `first_invocation` -- a name that
asserts a cause the measurement no longer supports is #159's dead pointer with a different spelling.

It still discriminates, because a structural field still cannot carry a pixel, and it still cannot
fire on `Salt and Pepper` or `Swap Quadrants`, whose extra is on the b side because the 16-bit
specimen earned an error. But the causes are now three different things, and `CAUSES` names them.

THE THREE MECHANISMS, WHICH ARE NOT ONE
----------------------------------------
`CAUSES` names them because the fix differs per cause and a census that merged them would price the
repair wrong:

1. **`the singleton dialog`.** `closeEverything` tests `w instanceof PlugInFrame`
   (`command_effects.js:1311`), and every one of these classes extends **`PlugInDialog extends
   java.awt.Dialog`** (`ij/plugin/frame/PlugInDialog.java:9`) — so they take the `else` branch and
   are `dispose()`d without ij1's own `close()` ever running. `PlugInDialog.windowClosed` is empty
   (`:56`) and only `windowClosing` calls `close()` (`:32-38`), which `dispose()` does not fire. The
   class's `close()` is the only writer of `instance = null` (`ContrastAdjuster.java:1160-1162`,
   `Channels.java:303-305`), so the singleton static survives the precondition and the next
   invocation takes `instance.toFront(); return;` (`ContrastAdjuster.java:83-84`,
   `Channels.java:54-56`) and moves nothing. **This is one missing branch in the harness, not a
   limit on what a precondition can know** — calling ij1's own `close()` is what clears the static,
   so nothing has to know which statics exist. Two details fall out of the same source and both are
   measured in the table: `Brightness/Contrast...`, `Window/Level...` and `Color Balance...` are
   three *modes* of one singleton, each opening only because the
   `!instance.getTitle().equals(getTitle())` arm closes the stale one first (`:78-82`); and
   `Channels` reopens across rows because ij1 itself
   tears it down when the channel count changes (`Channels.java:132-143`).
2. **`the static preference cache`.** `restorePrefs` removes every key the startup snapshot does not
   hold and rewrites the ones it does (`command_effects.js:765-779`), so the preference *map* is
   restored — but ij1's static copies of those values are not, which
   `docs/wayfinder/command-effects-env.tsv` already says out loud. `Point Tool...` writes
   `.point.size` and `.point.type` on its first invocation and, on the second, finds its own statics
   already holding what the dialog would set. **No bounded change to the precondition reaches this
   one**: there is no general way to reset every plugin's cached copy of a preference.
3. **`the dismisser's poll`.** The dismisser sweeps every 120 ms (`command_effects.js:696-701`), so
   a dialog that opens and closes inside one interval is recorded on one pass and not the other.
   `Measure...` threw the same `Macro canceled` on both passes and only pass a's folder chooser was
   caught. Not about the specimens either, and not about run order — the same reason
   `recorded_defaults.CONTROL_MISSES` gives for `Brightness/Contrast...`'s `dlg` term.

WHAT `--check` RATCHETS, IN BOTH DIRECTIONS
--------------------------------------------
`KNOWN` is a census beside a bound, `claim_audit.TRIAGE_ADMITS`' shape: `--check` fails on a row
that newly reads unlicensed, **and equally on a census entry that no longer holds**, because a list
nobody must edit when the reference changes is the original defect one level up. The `cause` is part
of the entry, so a row that changes mechanism is a finding too.

**The census is the figure.** No count is written into this docstring — read them off `len()`, which
is `CONTEXT.md`'s hundred-and-first caution and the rule
[#152](https://github.com/aseeber/PyFiji/issues/152) landed. The one thing worth saying in prose is
what the census is *not*: it is every row the committed reference can be caught on, and that
reference covers 424 rows with **one** invocation order, on each of two launches. A row whose
first-invocation effect was already spent by an *earlier* row is invisible here, because both its
passes then agree and the tier reads `invariant`. #185's re-take did not close that and was never
going to: two symmetric launches make the contamination cancel *in the tier*, which is what a tier
needs, and leave the cell exactly as understated. `recorded_defaults.CONTROL_MISSES`'s four
`GelAnalyzer` rows are the measured instances, and in the re-take they stopped returning at all —
all four on one sweep and one of them on the other, with identical cells, 300 s each, and no tier.
That is a different way of being unmeasured rather than a fix, and
`tools/cell_reproducibility.py` holds the three whose outcome is a coin.

**AND A TIER IS NOT THE ONLY THING A STATIC CAN GET WRONG.** This module is a ceiling on the
*tier*: it fires where a comparison of two cells does not license the verdict.
[#189](https://github.com/aseeber/PyFiji/issues/189) measured a case where the tier is fine and
the **cell** is not. `Edit ▸ Options ▸ Conversions...` runs fifteen rows before `Image ▸ Type ▸
8-bit`, and the harness's arm unticks its *Scale when converting* box -- writing
`ImageConverter.doScaling`, a `private static` nothing persists and nothing resets. Both halves
inherit it, so the difference cancels in the comparison and the tier stands correctly over a cell
that records the *unscaled* conversion of the 16-bit specimen. `the static preference cache` was
retired from `CAUSES` because it had no row left; the mechanism it named is alive one level down,
and `tools/static_writers.py` is where it lives now.

    python tools/run_order_tiers.py            # the report
    python tools/run_order_tiers.py --check    # exit 1 on a census that no longer holds
    python tools/run_order_tiers.py --verbose  # the harvested precondition, per specimen
"""
from __future__ import annotations

import argparse
import collections
import csv
import dataclasses
import io
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
EFFECTS = ROOT / "docs" / "wayfinder" / "command-effects.tsv"

#: The redaction tokens are the only values that hold a `>`, so they are protected across the
#: `field=before>after` split. Found by the precondition harvest disagreeing with itself.
GUARDED = ("<tmp>", "<repo>", "<fiji>", "<home>")

#: The pseudo-fields `compare` appends after the state ones (`command_effects.js:1109`). They are
#: written `key=value`, not `key=before>after`, so the harvest must not read a before-side off them.
PSEUDO = frozenset({"threw", "dlg", "stopped"})

#: Fields whose value names a window, a preference key or a dialog. A disagreement in one of these
#: cannot be about the specimens, because none of them can hold a pixel, a dimension or a range.
STRUCTURAL = frozenset({"wins", "prefs", "dlg"})

#: The two rows of the reference that are not commands, spelled as `command_survey` spells them.
CONTROLS = ("<no command>", "<unrecognised command>")

#: The one snapshot field whose precondition the harness does not control, so the harvest cannot
#: cross-check it and must not pretend to.
#:
#: `sysclip` digests the **OS clipboard**. `reset()` clears ij1's internal clipboard
#: (`ImagePlus.resetClipboard()`) and there is nothing it can do about Windows', so the field's
#: before-value is whatever the desktop last put there -- and on #185's re-take it read two ways for
#: specimen b: `image:16x16:3cbc0a77`, which launch **a** left via `Edit > Copy to System`, and a
#: text digest something outside this repository wrote mid-run.
#:
#: **The harvest raising on that was correct and is why this constant exists.** #163 built
#: `precondition()` to refuse rather than pick a winner, and the first thing it refused on the new
#: reference is the sharpest evidence for #185's own finding: the two launches leak an out-of-JVM
#: channel into one another, one way, and nothing re-establishes the precondition between them. So
#: the field is *named* here rather than silently dropped, and the fact it would have asserted is
#: carried by `tools/cell_reproducibility.py`'s census and by `CAUSES`'s
#: `a channel outside the JVM` -- both of which hold it as a measurement instead of an assumption.
#:
#: **A population of one, and #186 measured that it is the whole population.** This set was
#: authored: one field, named because the harvest raised on it. `tools/interlaunch.py` derives it
#: instead -- 45 witnessed fields at each launch's control row, 13 differing, 12 of them predicted
#: or cited to the specimen and the thirteenth this one -- and asserts the two agree, so neither
#: may drift alone. Five other channels outlive a JVM and every one of them fails a conjunct a
#: hazard needs; the table is `docs/wayfinder/interlaunch.tsv`.
UNCONTROLLED = frozenset({"sysclip"})

#: The mechanisms, each with the fix its cause implies. Keyed by a census entry's `cause`.
#:
#: **TWO OF THE ORIGINAL THREE ARE RETIRED, AND THAT IS #185's RESULT.** `the singleton dialog`
#: named eight rows and `the static preference cache` named one; the re-take fixed all nine, so
#: neither cause has a row and both are gone from here rather than kept as history -- `SETTLED`
#: below is where the history lives, and it is checked. What remains is the one mechanism that was
#: never about run order plus the two the re-take exposed by removing the confound that hid them.
CAUSES = {
    "the dismisser's poll":
        "the dismisser sweeps every 120 ms (command_effects.js:696-701), so a dialog opened and "
        "closed inside one interval is seen on one launch and not the other. FIX: not a run-order "
        "problem at all -- the `dlg` pseudo-field is a sample, not a state, which is what the "
        "original entry predicted and what the two re-take runs then demonstrated: "
        "`Color Balance...` corrected on the first run and did not on the second, with nothing "
        "changed in between.",
    "a channel outside the JVM":
        "the two launches run one after the other on one desktop and nothing re-establishes the "
        "precondition between them, so anything that outlives a JVM carries launch a's leavings "
        "into launch b -- one way only, because a can never see b. Measured on the OS clipboard: "
        "launch b's `System Clipboard` opened the image launch a's `Copy to System` had just left, "
        "and the harvest in this module raised on the same field before any tier was read. "
        "FIX: a READER, not a reset -- the value was in `after_all` on every snapshotting row "
        "of both halves and nothing queried it. `tools/unreset_channel.py` is that reader and "
        "`docs/wayfinder/the-unreset-channel.md` the record. **#178 REFUTED THE FIX THIS ENTRY "
        "USED TO GIVE**, which was to have the precondition normalise the channels it cannot "
        "clear and pay for another re-take: a normalisation is a value you establish and then "
        "rely on, and this channel was replaced from outside the JVM twice INSIDE a measured "
        "window, on rows whose classes hold no clipboard door, plus once locked against a read "
        "by a foreign process. So a launch-start normalisation does not survive to the row, and "
        "a per-row one writes the operator's clipboard 424 times a launch for one cell -- which "
        "#156 already put to the human, who refused it. `UNCONTROLLED` above stands, and it is "
        "the right answer rather than an interim one. **#186 THEN ENUMERATED THE REST OF THIS "
        "CAUSE'S POPULATION AND IT IS EMPTY**: six channels outlive a JVM here and a channel can "
        "only move a cell if it survives, can be NAMED by the next launch, is written by a ROW, "
        "and actually DIFFERED between the launches. The clipboard is the only one that does all "
        "four. The sample cache is at a fixed point before the walk, the temp files cannot be "
        "named, the instance stub and the run directory are written by the launcher and the "
        "harness rather than by a row, and `IJ_Prefs.txt` is closed at the writer -- "
        "`Prefs.savePreferences()` has two call sites in the tree and every row reaching one is "
        "`excluded()`. So the general answer is not a reset either: a channel is made harmless by "
        "being closed at the writer or recorded at the reader, and where the record lives follows "
        "the channel's grain -- per row for one a row can write, once per launch for one only a "
        "launch can leave. `tools/interlaunch.py`.",
}

#: What the re-take settled, and this is a **regression guard rather than a memorial**. Each of
#: these read `specimen-dependent` on a tier the specimens did not license, under the old
#: one-JVM reference; each reads a licensed tier now. `findings()` fires if one comes back, which
#: is the only way to notice that the `PlugInDialog` branch or the two-launch structure regressed.
#: A dict that nothing checks would be decoration, which is the trap #163's own mutation pass
#: caught in this file once already.
SETTLED = {
    "Brightness/Contrast...": "the singleton dialog; now invariant",
    "Window/Level...": "the singleton dialog; now invariant",
    "New Hyperstack...": "the singleton dialog; now invariant, and it is the one row whose "
                         "corrected tier was independently measured first -- "
                         "`recorded-defaults.tsv` re-tiered it `invariant` and the reference "
                         "now agrees",
    "Channels Tool...": "read as the singleton dialog and measured as the dismisser's poll; "
                        "now invariant",
    "Color Picker...": "read as the singleton dialog and measured as the dismisser's poll; "
                       "now invariant",
    "Threshold...": "the singleton dialog, with `img.thr` as a residual the union re-admitted; "
                    "now invariant, and its verdict moved twice on the way -- #163 called it "
                    "unlicensed, the first re-take run called the tier standing, and the second "
                    "licensed it",
    "Measure...": "the dismisser's poll did not recur; now invariant",
    "Point Tool...": "the static preference cache; now invariant, which is the row #163 priced "
                     "as having no bounded fix and which one specimen per launch fixed anyway",
    "Make Composite": "the tier always stood; its cell no longer carries the Channels singleton",
}

#: Every row of the committed reference whose measured tier is not licensed by the specimens, with
#: the mechanism and what it costs. `stands` marks the row whose tier is *right* and whose cell
#: nonetheless carries a term a transcription would try to reproduce.
#:
#: **TEN ROWS BEFORE #185's RE-TAKE AND TWO AFTER, AND ONLY ONE OF THE TWO IS AN OLD ONE.** Nine of
#: the ten came out licensed and are in `SETTLED`, where a regression brings them back. What is left
#: is one row that is *flaky* rather than wrong, and one that arrived -- an asymmetry between the two
#: **launches**, which is a confound the old reference could not have had and which the re-take
#: installed in exchange for the one it removed.
KNOWN = {
    "Color Balance...": {
        "cause": "the dismisser's poll",
        "why": "the third mode of the `ContrastAdjuster` singleton, and the only row of #163's "
               "census the re-take did not settle -- because it is not stable enough to settle. "
               "The first of the two re-take runs licensed it and the second did not, with nothing "
               "changed between them: the only field the launches disagree on is `dlg`, and "
               "whether a 120 ms sweep catches a dialog is a coin. So this entry is evidence that "
               "the poll is a *sample*, which is what the cause said it was.",
        "stands": False,
    },
    "System Clipboard": {
        "cause": "a channel outside the JVM",
        "why": "launch a found text on the OS clipboard and opened an empty Clipboard window; "
               "launch b found the 16x16 image launch a's `Copy to System` had left and opened "
               "it. So the two halves differ by a whole image and the tier stands over a cell "
               "that is a reading of the desktop. The old reference read `invariant` because both "
               "passes saw the same stale image -- one wrong tier traded for another, in the "
               "opposite direction. #156's own row, and `UNCONTROLLED` is the same finding "
               "arriving through the precondition harvest instead of through a tier.",
        "stands": True,
    },
}


def _guard(text):
    for i, token in enumerate(GUARDED):
        text = text.replace(token, chr(1 + i))
    return text


def _unguard(text):
    for i, token in enumerate(GUARDED):
        text = text.replace(chr(1 + i), token)
    return text


def terms(cell):
    """The `; `-separated terms of an `obs` or `after` cell, or nothing for an empty one."""
    return [] if cell in ("-", "") else cell.split("; ")


def fields(cell):
    """An `after` cell as `{field: value}`. The field list is the union, so it is shared."""
    out = {}
    for part in terms(cell):
        key, _, value = part.partition("=")
        out[key] = value
    return out


def read_rows(path=EFFECTS):
    with io.open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def precondition(rows):
    """The precondition's value per field per specimen, harvested two ways and cross-checked.

    Raises on any field two readings disagree on, because a harvest nothing can contradict is a
    guess. See the module docstring for the two disagreements this raised while it was written.
    """
    seen = {"a": collections.defaultdict(collections.Counter),
            "b": collections.defaultdict(collections.Counter)}
    for row in rows:
        for which in ("a", "b"):
            if row["outcome_" + which] != "OK":
                continue
            if row["obs_" + which] == "-":
                for key, value in fields(row["after_" + which]).items():
                    if key in UNCONTROLLED:
                        continue
                    seen[which][key][value] += 1
                continue
            for part in _guard(row["obs_" + which]).split("; "):
                key, _, value = part.partition("=")
                if key in PSEUDO or key == "prefs" or key in UNCONTROLLED:
                    continue
                if ">" not in value:
                    continue
                seen[which][key][_unguard(value.partition(">")[0])] += 1
    out = {}
    for which in ("a", "b"):
        split = {k: dict(c) for k, c in seen[which].items() if len(c) > 1}
        if split:
            raise AssertionError(
                f"the precondition for specimen {which} reads two ways on {sorted(split)}: {split}")
        out[which] = {k: c.most_common(1)[0][0] for k, c in seen[which].items()}
        # `afterSide` writes the *delta*, and no delta is `-`; `obs` writes the digest pair. Two
        # vocabularies for one field, so this one is spelled rather than harvested.
        out[which]["prefs"] = "-"
        # Spelled, not harvested, and for a different reason from `prefs`: the harness does not own
        # the value. `UNCONTROLLED` says which field and why.
        for key in sorted(UNCONTROLLED):
            out[which][key] = "<not ours to hold still>"
    return out, {w: {k: sum(c.values()) for k, c in seen[w].items()} for w in ("a", "b")}


def a_side_extra(key, va, vb):
    """Does the *first* invocation hold a window, key or dialog the second does not?

    The direction is the discrimination, and since #185 what it discriminates is an asymmetry
    between the two *launches* rather than between a first and a second invocation -- see the
    module docstring. The test is unchanged; its warrant is not. An extra on the
    b side cannot be that -- it is `Salt and Pepper`'s error Log, which the specimen earned.

    **The `STRUCTURAL` test is here and nowhere else, on purpose.** It was duplicated in `classify`,
    and #163's mutation pass showed that made the set inert: widening it to a field with no branch
    below moved no number, so the name and the behaviour could drift apart silently. One gate, and
    `test_structural_and_a_side_extra_agree_on_their_keys` holds the two together.
    """
    if key not in STRUCTURAL:
        return False
    if key == "wins":
        sa = set(va.split("|")) - {"-"}
        sb = set(vb.split("|")) - {"-"}
        return bool(sa - sb) and not (sb - sa)
    if key in ("prefs", "dlg"):
        return va != "-" and vb == "-"
    # Unreachable while `tests/test_run_order_tiers.A_SIDE_PROBES` holds, which is exactly the
    # assertion that every member of `STRUCTURAL` has a branch above. #163's mutation pass reports
    # it as a survivor for that reason, not because nothing checks it -- `CONTEXT.md`'s twelfth
    # caution. It stays: a structural field added without a branch must read False, not crash.
    return False


@dataclasses.dataclass(frozen=True)
class Verdict:
    """One row of the reference, read for whether its tier is about the specimens."""
    label: str
    klass: str
    tier: str
    differ: tuple
    a_only: tuple
    residual: tuple
    #: The differing fields whose value, on the pass that moved nothing, is that specimen's own
    #: precondition. This is the union hole made per-row and legible instead of argued in prose --
    #: the reader can see that `img.thr` reads `51-199` against `61259-62009` because neither
    #: compared pass wrote it. Empty where both passes moved something.
    precondition_terms: tuple
    #: True/False where the arithmetic can be done, `None` where there is nothing to do it on.
    would_agree: object

    @property
    def licensed(self):
        """Is the `specimen-dependent` tier licensed by the specimens?

        False when at least one differing term is an `a_only` one and nothing else the two
        passes disagree on is evidence about the specimens.
        """
        return not (self.a_only and not self.residual)


def classify(row, pre):
    """Read one row against the harvested precondition."""
    fa, fb = fields(row["after_a"]), fields(row["after_b"])
    differ = tuple(k for k in fa if k in fb and fa[k] != fb[k])
    first = tuple(k for k in differ if a_side_extra(k, fa[k], fb[k]))
    # **A pass whose whole observable is `-` is not evidence about anything.** It moved nothing, so
    # every after-value it reports is the precondition's, and a disagreement it takes part in is the
    # two specimens' own preconditions rather than two effects -- which is the hole the union opens
    # (see the docstring). Where both passes moved something, every differing term that is not a
    # `a_only` one is a real effect difference and the tier stands.
    inert = row["obs_a"] == "-" or row["obs_b"] == "-"
    rest = () if inert else tuple(k for k in differ if k not in first)
    # The harvested precondition earns its keep here: name the differing fields whose value on the
    # inert pass IS that specimen's precondition, so the union hole is shown per row rather than
    # asserted in a paragraph. `prefs` is in the harvest as `-` for exactly this comparison.
    leak = []
    for key in differ:
        if key in first:
            continue
        if row["obs_a"] == "-" and fa[key] == pre["a"].get(key):
            leak.append(key)
        elif row["obs_b"] == "-" and fb[key] == pre["b"].get(key):
            leak.append(key)
    # And where one pass is inert there is no counterfactual either: striking a term from a cell the
    # command never wrote is a fiction, not arithmetic. `None` says so rather than guessing.
    if inert:
        agree = None
    else:
        agree = ({k: v for k, v in fa.items() if k not in first}
                 == {k: v for k, v in fb.items() if k not in first})
    return Verdict(row["label"], row["klass"], row["tier"], differ, first, rest,
                   tuple(leak), agree)


@dataclasses.dataclass(frozen=True)
class Audit:
    verdicts: tuple
    #: `(precondition, readings)` -- the harvest and how many agreeing readings each field got.
    harvest: tuple
    rows: int

    @property
    def unlicensed(self):
        """Rows whose `specimen-dependent` tier is not licensed by the specimens."""
        return tuple(v for v in self.verdicts if not v.licensed)

    @property
    def contaminated_cell(self):
        """Rows whose tier stands and whose *cell* still carries an `a_only` term."""
        return tuple(v for v in self.verdicts if v.licensed and v.a_only)

    @property
    def flagged(self):
        return {v.label: v for v in self.unlicensed + self.contaminated_cell}


def audit(rows=None):
    rows = read_rows() if rows is None else rows
    harvest = precondition(rows)
    graded = tuple(classify(r, harvest[0]) for r in rows
                   if r["tier"] == "specimen-dependent" and r["label"] not in CONTROLS)
    return Audit(graded, harvest, len(rows))


def findings(a):
    """Everything `--check` fails on. Both directions: a new row, and a census entry gone stale."""
    out = []
    flagged = a.flagged
    # `SETTLED` is subtracted here so a regressed row produces ONE finding and the specific one.
    # Reporting it as a row nobody has named would be false -- it is named, in the dict that says
    # the re-take licensed it -- and two findings for one condition is what makes a --check report
    # unreadable.
    for label in sorted(set(flagged) - set(KNOWN) - set(SETTLED)):
        v = flagged[label]
        out.append(f"NEW UNLICENSED TIER: {label!r} ({v.klass}) is tiered {v.tier} and disagrees "
                   f"only on {list(v.a_only)}, which one launch saw and the other did not. "
                   f"Add it to KNOWN with its cause, or the reference has changed.")
    for label in sorted(set(KNOWN) - set(flagged)):
        out.append(f"DEAD CENSUS ENTRY: KNOWN names {label!r} and the reference no longer reads "
                   f"that way. If the reference was re-taken this is the win -- delete the entry "
                   f"and the sentence that quotes it.")
    # The regression guard, and the reason `SETTLED` is not a memorial. Each of these was
    # unlicensed under the one-JVM reference and licensed after #185's re-take. One coming back
    # means the fix regressed -- the `PlugInDialog` branch reverted, or a launch driving both
    # specimens again -- and that is a different finding from a row nobody has seen before, so it
    # gets its own line rather than arriving as a NEW UNLICENSED TIER.
    for label in sorted(set(SETTLED) & set(flagged)):
        out.append(f"SETTLED ROW IS BACK: {label!r} was licensed by #185's re-take "
                   f"({SETTLED[label]}) and reads unlicensed again. The two-launch structure or "
                   f"the `PlugInDialog` branch has regressed; do not add it to KNOWN without "
                   f"saying which.")
    overlap = sorted(set(SETTLED) & set(KNOWN))
    if overlap:
        out.append(f"SETTLED AND KNOWN BOTH NAME {overlap}: a row is either settled or a live "
                   f"census entry and cannot be both.")
    for label in sorted(set(KNOWN) & set(flagged)):
        want, got = KNOWN[label], flagged[label]
        if want["cause"] not in CAUSES:
            out.append(f"UNNAMED CAUSE: {label!r} claims cause {want['cause']!r}, which CAUSES "
                       f"does not name.")
        if want["stands"] != got.licensed:
            out.append(f"VERDICT MOVED: {label!r} is recorded as "
                       f"{'tier stands' if want['stands'] else 'tier unlicensed'} and now reads "
                       f"{'tier stands' if got.licensed else 'tier unlicensed'}.")
    return out


def report(a, verbose=False):
    pre, counts = a.harvest
    print(f"{a.rows} rows in the reference; "
          f"{len(a.verdicts)} of them tiered specimen-dependent")
    print(f"  {len(a.unlicensed)} tier(s) not licensed by the specimens")
    print(f"  {len(a.contaminated_cell)} tier(s) that stand over a cell carrying a "
          f"term only one launch saw")
    print()
    for v in a.unlicensed + a.contaminated_cell:
        known = KNOWN.get(v.label)
        cause = known["cause"] if known else "NOT IN THE CENSUS"
        print(f"  {v.label!r}")
        print(f"      {v.klass}  --  {cause}")
        print(f"      disagrees on {list(v.differ)}")
        print(f"      seen only on launch a {list(v.a_only)}"
              f"   residual {list(v.residual)}")
        if v.precondition_terms:
            print(f"      and {list(v.precondition_terms)} differ(s) only because the inert pass "
                  f"reports the precondition it was handed")
        if v.licensed:
            print("      the tier stands; the cell is what carries the term")
        elif v.would_agree is None:
            print("      no counterfactual: one pass moved nothing at all, so there is no cell to "
                  "strike a term from")
        else:
            print(f"      strike those terms and the two cells "
                  f"{'agree' if v.would_agree else 'still differ'}"
                  f"  -- arithmetic on contaminated cells, not a measurement")
        if known:
            print(f"      {known['why']}")
        print()
    print("the mechanisms, and the fix each one implies:")
    for name in sorted(CAUSES):
        rows = sorted(l for l, e in KNOWN.items() if e["cause"] == name)
        print(f"  {name}  ({len(rows)} row(s))")
        print(f"      {CAUSES[name]}")
        print(f"      {', '.join(repr(r) for r in rows)}")
    print()
    print("what this cannot see: a row whose first-invocation effect an EARLIER row had already")
    print("spent reads invariant, because both launches then agree. One invocation order is one")
    print("reading, and #185's re-take made the order symmetric rather than removing it.")
    print("and what it can no longer tell you: an `a_only` term used to mean a first invocation,")
    print("because pass a was one. Both launches are first invocations now, so it means an")
    print("asymmetry between them -- read CAUSES for the three things that can be.")
    if verbose:
        print()
        for which in ("a", "b"):
            print(f"the precondition harvested for specimen {which}:")
            for key in sorted(pre[which]):
                n = counts[which].get(key, 0)
                how = f"{n} agreeing reading(s)" if n else "spelled, not harvested"
                print(f"  {key:12} = {pre[which][key]!r:44} ({how})")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="exit 1 on a new unlicensed tier or a census entry that no longer holds")
    ap.add_argument("--verbose", action="store_true",
                    help="also print the harvested precondition, per specimen")
    args = ap.parse_args(argv)
    try:
        a = audit()
    except AssertionError as exc:
        # The harvest is an oracle, so its refusal is a *result*. A traceback would read as the
        # tool being broken when what it has found is that the reference is inconsistent.
        print("REFUSING: the reference's own precondition reads two ways.")
        print(f"  {exc}")
        print("Two readings of one field mean the harness did not hold it still. Either name the "
              "field in UNCONTROLLED with the reason, or find what moved it.")
        return 1
    bad = findings(a)
    if args.check:
        for line in bad:
            print(line)
        print(f"{len(a.unlicensed)} unlicensed tier(s), "
              f"{len(a.contaminated_cell)} contaminated cell(s), {len(bad)} finding(s)")
        return 1 if bad else 0
    report(a, verbose=args.verbose)
    for line in bad:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
