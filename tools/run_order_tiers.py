"""Which measured tiers are not about the specimens — #163.

[ADR 0014](../docs/adr/0014-evidence-tiers.md) makes a command's evidence tier **measured**:
drive the row against two deliberately-disagreeing specimens and ask whether the observable
differs. `docs/wayfinder/command-effects.tsv` is that measurement, and the tier decides what a
ticket owes — a `specimen-dependent` row owes a purpose-built reference, an `invariant` one's
evidence is the reference itself.

**The reference's two passes are not two specimens. They are two specimens and two invocation
counts.** `command_effects.js` drives pass a then pass b in one JVM, so pass a is a row's *first*
invocation there and pass b is its *second*. A row whose observable includes a first-time-only
effect — a singleton dialog opened, a preference key created — therefore differs between the passes
for a reason that has nothing to do with the specimens, and the tier reads
`specimen-dependent` off it. [#155](https://github.com/aseeber/PyFiji/issues/155) found that on four
rows by re-driving specimen a a second time; this module finds it on the whole table without a
launch, and the census below is the population.

THE 2x2, AND THE CELL NOBODY HAS MEASURED
------------------------------------------
The two axes are the specimen and the invocation count, and three of the four cells exist:

                     first invocation      second invocation
    specimen a       `after_a`             `again_after`  (#155, four rows)
    specimen b       ** MISSING **         `after_b`

`after_a` against `after_b` moves along *both* axes, which is the confound. `again_after` against
`after_b` holds the invocation count still — but at *second*, and a second invocation is a state a
click on a fresh Fiji never has. **So the control proves the cause and cannot supply the tier**;
that needs (specimen b, first invocation), which no launch has ever taken.

Hence this module reports that a tier is **not licensed by the specimens** and never that the
corrected tier is `invariant`. Where both passes ran, `would_agree` does the arithmetic — strike the
first-invocation terms and see whether the two cells agree — and it is labelled arithmetic on
contaminated cells, not a measurement. For most of the census not even that is available:
`would_agree` is `None` where one pass moved nothing at all, because striking a term from a cell the
command never wrote is a fiction. **The one row with a measured corrected tier is
`New Hyperstack...`, and the measurement was already committed** in
`docs/wayfinder/recorded-defaults.tsv`, whose re-drive re-tiers it `invariant` in a JVM where
nothing had opened the Channels tool. Nobody had read that cell.

THE FLOOR AND THE CEILING
--------------------------
`command_survey.pane_tier` already carries a floor: a row that rewrote the same image's pixels
cannot be invariant, so the check can promote a row to `specimen-dependent` and never demote one.
This is the **ceiling** on the same axis: it can say a `specimen-dependent` tier is unlicensed and
never that an `invariant` one is wrong. Two predicates over the same observable, pushing from
opposite sides, and neither needs a launch.

THE PRECONDITION, HARVESTED FROM THE TABLE, AND THE HARVEST IS ITS OWN ORACLE
-----------------------------------------------------------------------------
Telling a first-invocation term from a real effect needs the precondition's value for each field,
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
first-invocation one is a real effect difference and the tier stands — which is how `Make Composite`
keeps its tier while its cell carries the Channels singleton. It is also why the filter rows that
move pixels on one specimen and nothing on the other keep theirs: an inert pass costs a row its
residual, but with no first-invocation term there is nothing to make the tier unlicensed, and a
filter that is a no-op on one specimen is exactly what ADR 0014 wants the tier to catch. `residual`
is that set, and a tier is unlicensed when the residual is empty and one differing term is a
first-invocation one.

WHAT COUNTS AS A FIRST-INVOCATION TERM, AND THE DIRECTION IS THE DISCRIMINATOR
------------------------------------------------------------------------------
`wins`, `prefs` and `dlg` name a window, a preference key and a dialog. None of them can carry a
pixel, a dimension or a range, so a disagreement in one of them is not about the specimens by
construction. That alone is not enough: `Salt and Pepper` and `Swap Quadrants` disagree on `wins`
because pass **b** opened the Log window with an error the 16-bit specimen earned, which is the tier
working exactly as ADR 0014 intends.

**The direction settles it.** Pass a is the first invocation, so a window, key or dialog present on
the a side and absent on the b side is a thing the first invocation created and the second one found
already there. One present on the *b* side cannot be that, whatever it is. `a_side_extra` is that
test and it is the whole of the discrimination.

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
reference covers 424 rows with **one** invocation order. A row whose first-invocation effect was
already spent by an *earlier* row is invisible here, because both its passes then agree and the tier
reads `invariant` — that is the direction this module cannot see, and
[#185](https://github.com/aseeber/PyFiji/issues/185) is where it goes.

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

#: The three mechanisms, each with the fix its cause implies. Keyed by a census entry's `cause`.
CAUSES = {
    "the singleton dialog":
        "`closeEverything` tests `w instanceof PlugInFrame` (command_effects.js:1311) and these "
        "classes extend `PlugInDialog extends java.awt.Dialog` (PlugInDialog.java:9), so they are "
        "disposed without ij1's `close()` -- the only writer of `instance = null`. FIX: one "
        "branch, "
        "calling the class's own `close()`. Needs no knowledge of any plugin's statics.",
    "the static preference cache":
        "`restorePrefs` restores the preference *map* and not ij1's static copies of it "
        "(command-effects-env.tsv says so). FIX: none that is bounded -- there is no general way "
        "to reset every plugin's cached copy of a preference.",
    "the dismisser's poll":
        "the dismisser sweeps every 120 ms (command_effects.js:696-701), so a dialog opened and "
        "closed inside one interval is seen on one pass and not the other. FIX: not a run-order "
        "problem at all; the `dlg` pseudo-field is a sample, not a state.",
}

#: Every row of the committed reference whose measured tier is not licensed by the specimens, with
#: the mechanism and what it costs. `stands` marks the row whose tier is *right* and whose cell
#: nonetheless carries a first-invocation term a transcription would try to reproduce.
#:
#: #155 named the first four, and it named them because its re-drive's scope was 92 of the 424 rows.
#: The other five sit outside that scope, which is the whole of why the number was four.
KNOWN = {
    "Point Tool...": {
        "cause": "the static preference cache",
        "why": "creates `.point.size` and `.point.type` on its first invocation; on the second its "
               "own statics already hold what the dialog would set, so the delta is empty.",
        "stands": False,
    },
    "Brightness/Contrast...": {
        "cause": "the singleton dialog",
        "why": "opens the B&C mode of `ContrastAdjuster`; the second invocation finds "
               "`instance` set with the same title and returns at `:83-84`.",
        "stands": False,
    },
    "Window/Level...": {
        "cause": "the singleton dialog",
        "why": "as `Brightness/Contrast...`, in the W&L mode. It opens at all only because the "
               "`!getTitle().equals(...)` arm closes the stale B&C instance first (`:78-82`).",
        "stands": False,
    },
    "Color Balance...": {
        "cause": "the singleton dialog",
        "why": "as `Window/Level...`, in the Color mode -- the third mode of one singleton.",
        "stands": False,
    },
    "Threshold...": {
        "cause": "the singleton dialog",
        "why": "`ThresholdAdjuster` is a `PlugInDialog` too, and its cell leaks `img.thr` the same "
               "way: pass a clears the threshold, pass b never runs, and the union then reads each "
               "specimen's own precondition. Outside #155's 92-row scope.",
        "stands": False,
    },
    "Channels Tool...": {
        "cause": "the singleton dialog",
        "why": "`Channels` guards in its *constructor* (`:54-56`), so a second `new Channels()` "
               "returns a dialog that is never shown or registered. Outside #155's scope.",
        "stands": False,
    },
    "Color Picker...": {
        "cause": "the singleton dialog",
        "why": "`ColorPicker` is a `PlugInDialog`. Outside #155's scope.",
        "stands": False,
    },
    "New Hyperstack...": {
        "cause": "the singleton dialog",
        "why": "opens the Channels tool as a side effect, so its `wins` and `dlg` terms are that "
               "singleton and everything else in the two cells agrees exactly. **The committed "
               "re-drive already re-tiers this row `invariant`** "
               "(`docs/wayfinder/recorded-defaults.tsv`), which is the one measured confirmation "
               "this module has and it was sitting unread.",
        "stands": False,
    },
    "Measure...": {
        "cause": "the dismisser's poll",
        "why": "both passes threw the same `Macro canceled` and only pass a's "
               "`JDialog[Choose a Folder]` was caught by the 120 ms sweep. Outside #155's scope.",
        "stands": False,
    },
    "Make Composite": {
        "cause": "the singleton dialog",
        "why": "genuinely specimen-dependent -- the composite conversion moves the display range "
               "on the 16-bit specimen and not the 8-bit one -- and its cell *also* carries the "
               "Channels singleton. The tier stands, the cell is dirty. Outside #155's scope.",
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
                    seen[which][key][value] += 1
                continue
            for part in _guard(row["obs_" + which]).split("; "):
                key, _, value = part.partition("=")
                if key in PSEUDO or key == "prefs" or ">" not in value:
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
    return out, {w: {k: sum(c.values()) for k, c in seen[w].items()} for w in ("a", "b")}


def a_side_extra(key, va, vb):
    """Does the *first* invocation hold a window, key or dialog the second does not?

    The direction is the discrimination: pass a is the first invocation, so an extra window on the
    a side is one the first invocation created and the second found already open. An extra on the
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
    first_invocation: tuple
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

        False when at least one differing term is a first-invocation one and nothing else the two
        passes disagree on is evidence about the specimens.
        """
        return not (self.first_invocation and not self.residual)


def classify(row, pre):
    """Read one row against the harvested precondition."""
    fa, fb = fields(row["after_a"]), fields(row["after_b"])
    differ = tuple(k for k in fa if k in fb and fa[k] != fb[k])
    first = tuple(k for k in differ if a_side_extra(k, fa[k], fb[k]))
    # **A pass whose whole observable is `-` is not evidence about anything.** It moved nothing, so
    # every after-value it reports is the precondition's, and a disagreement it takes part in is the
    # two specimens' own preconditions rather than two effects -- which is the hole the union opens
    # (see the docstring). Where both passes moved something, every differing term that is not a
    # first-invocation one is a real effect difference and the tier stands.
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
        """Rows whose tier stands and whose *cell* still carries a first-invocation term."""
        return tuple(v for v in self.verdicts if v.licensed and v.first_invocation)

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
    for label in sorted(set(flagged) - set(KNOWN)):
        v = flagged[label]
        out.append(f"NEW UNLICENSED TIER: {label!r} ({v.klass}) is tiered {v.tier} and disagrees "
                   f"only on {list(v.first_invocation)}, which only a first invocation can make. "
                   f"Add it to KNOWN with its cause, or the reference has changed.")
    for label in sorted(set(KNOWN) - set(flagged)):
        out.append(f"DEAD CENSUS ENTRY: KNOWN names {label!r} and the reference no longer reads "
                   f"that way. If the reference was re-taken this is the win -- delete the entry "
                   f"and the sentence that quotes it.")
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
          f"first-invocation term")
    print()
    for v in a.unlicensed + a.contaminated_cell:
        known = KNOWN.get(v.label)
        cause = known["cause"] if known else "NOT IN THE CENSUS"
        print(f"  {v.label!r}")
        print(f"      {v.klass}  --  {cause}")
        print(f"      disagrees on {list(v.differ)}")
        print(f"      first invocation {list(v.first_invocation)}"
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
    print("spent reads invariant, because both its passes then agree. One invocation order is one")
    print("reading. #185.")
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
    a = audit()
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
