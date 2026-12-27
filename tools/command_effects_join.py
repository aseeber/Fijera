"""Join the two per-specimen halves of the effect reference into one table, and check the join.

`tools/command_effects.js` used to drive specimen a and then specimen b for each row **in one
JVM**. Since #185 it drives one specimen per launch, so nothing inside Fiji ever sees both
halves of a row -- and the tier, which is a comparison of the two, moved here.

    python tools/fiji_locks.py --launch tools/command_effects.js --env PYFIJI_CEF_SPECIMEN=a
    python tools/fiji_locks.py --launch tools/command_effects.js --env PYFIJI_CEF_SPECIMEN=b
    python tools/command_effects_join.py --from build/runs/... --write     # after a re-take
    python tools/command_effects_join.py --check                          # offline, always

WHY THE SECOND LAUNCH IS THE WHOLE POINT
----------------------------------------
A comparison is a reading of the variable you meant only if the two sides differ in nothing
else, and "nothing else" includes **how many times the code has already run**. Driving a then b
in one JVM made pass a the row's first invocation there and pass b its second, so any row with a
first-invocation-only effect -- a singleton dialog already open, a preference key already
created, a static cache already filled -- was tiered on the invocation count. #163 screened the
committed table and found **nine such tiers plus one contaminated cell**, and `run_order_tiers.py`
is the standing screen. Two launches with an identical row order make every pass a first
invocation by construction; cross-row contamination then lands the same way on both and cancels.

WHAT THIS MODULE OWES, AND WHAT IT REFUSES TO DO
------------------------------------------------
It writes `docs/wayfinder/command-effects.tsv` with the **same 17 columns in the same order and
the same encoding** the instrument used to write itself. That is deliberate and it is the reason
#185's diff is readable: every reader in this repo -- `command_survey`, `run_order_tiers`,
`empty_cells`, `claim_audit`, `jdk_decoders`, `canvas_pixels_survey` -- keeps reading the file it
already knows, and `git diff` on that one path is the measurement and nothing else.

It refuses to *derive* anything the instrument could have measured. `after_a` is `afterSide`'s
own string restricted to the union, computed from what each launch recorded; the tier is that
comparison; nothing is inferred from a precondition or filled in from the other specimen.

THREE WITNESSES TO ONE MEASUREMENT
----------------------------------
#185 asked whether the JS should keep a copy of the tier logic as a cross-check on this port. It
should not -- the two would compute different strings, because the JS cannot see the union any
more -- so the cross-check is a different and better shape. Each launch writes three independent
readings of one snapshot pair, and `verify_pass` asserts they agree:

    obs        `field=before>after; ...` -- the human-readable diff, one term per moved field
    changed    the moved field names, comma-joined, straight off `compare`'s own list
    after_all  the after-value of EVERY field, in `afterSide`'s encoding

`changed` is spelled out rather than recovered from `obs` because a `prefs` delta contains both
`=` and `,`, and #163 was bitten by exactly that: `obs` is prose, and a parser that leans on it
is reading a sentence. Here `changed` gives the ordered key list, which makes the parse of `obs`
fully determined rather than a guess about separators -- and `parse_terms` re-encodes what it
parsed and refuses on any mismatch, so an ambiguous value is a failure and never a silent
misread.

The witness pair also runs *across* the two launches: same labels in the same order, and the same
`paths`, `klass`, `arg` and `note` per label. Those come from the menu walk, so a disagreement
means the two launches did not see the same menu bar -- which would invalidate the comparison
before any cell is read, and is the one failure a single-JVM reference could not have.

WHAT `--check` RATCHETS
-----------------------
That the committed joined table is exactly what the committed halves produce. It needs no launch
and no Fiji: it re-derives all 424 rows from `command-effects.a.tsv` and `command-effects.b.tsv`
and compares the result to `command-effects.tsv` line by line. So the derived file cannot drift
from its evidence, by hand-edit or by a change here, without going red -- which is the property
the reference did not have when the tier was computed inside a JVM and the inputs were discarded
with the run.

WHAT IT CANNOT SEE
------------------
The halves themselves. If a launch measured the wrong thing, this agrees with it precisely. The
screen for that is `run_order_tiers.py` on the joined table, `command_survey.py --pane tier`'s
pixel-writer floor, and the two control rows -- whose two halves now come from two JVMs, which
makes them the cheapest check in the reference that the two launches agreed about the
precondition.
"""
from __future__ import annotations

import argparse
import csv
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"

#: The committed halves, and the joined table every other reader in this repo opens.
RAW_A = WAYFINDER / "command-effects.a.tsv"
RAW_B = WAYFINDER / "command-effects.b.tsv"
JOINED = WAYFINDER / "command-effects.tsv"
RAW_ENV_A = WAYFINDER / "command-effects-env.a.tsv"
RAW_ENV_B = WAYFINDER / "command-effects-env.b.tsv"
JOINED_ENV = WAYFINDER / "command-effects-env.tsv"

#: The instrument's own snapshot field list, in the order `afterSide` emits it: `KEYS` then
#: `EXTRA_KEYS`. Spelled here because the parse of `after_all` is anchored on it -- a value may
#: itself contain `"; "`, so splitting on the separator alone is a guess and this list is what
#: turns it into a determination.
#:
#: TWO DEFINITIONS, ONE VERIFIED AGAINST THE OTHER. This is a copy of
#: `tools/command_effects.js`'s `KEYS`/`EXTRA_KEYS`, and #159's ruling on identifiers applies:
#: every use must resolve to one definition. So `keys_in_instrument()` reads them back out of the
#: JS and `--check` asserts they agree, which makes the JS the owner and this the reader rather
#: than two independent lists that drift.
KEYS = (
    "nimg", "titles", "front", "nwin", "wins", "log", "rtn", "rthead", "rt",
    "clip", "sysclip", "fg", "bg", "tool", "undo", "roiman", "prefs", "props", "files",
    "img.w", "img.h", "img.bd", "img.n", "img.dims", "img.slice", "img.pos",
    "img.title", "img.chg", "img.lock", "img.dmin", "img.dmax", "img.lut",
    "img.px", "img.labels", "img.roi", "img.ovl", "img.thr", "img.cal",
    "img.prop", "img.fi", "img.mag", "img.win",
)
EXTRA_KEYS = ("threw", "dlg", "stopped")
ALL_KEYS = KEYS + EXTRA_KEYS

#: `compare` writes a pseudo-field's value straight through -- there is no before-state to move
#: from -- so `obs` and `after_all` hold the *same* string for these, where a real field's `obs`
#: term is `before>after` and only its tail is the after-value.
PSEUDO = frozenset(EXTRA_KEYS)

#: A pass that took no snapshot at all, so there is no after-side and `afterSide` answers with
#: `obs`. The instrument writes this token instead of a field map, because a parser cannot tell a
#: sentence from a badly-formed one. Two shapes reach it: an **excluded** row, which never ran on
#: either specimen, and a row whose `reset` threw -- which no row of either committed half did.
NO_SNAPSHOT = "<no snapshot>"

#: `worst`, ported. `CONTROL` and anything else unranked scores 0, and `>=` keeps the first
#: argument -- which is how a control row, whose two halves are both `CONTROL`, comes out
#: `CONTROL` in the joined table with no special case for it anywhere here.
RANK = {"TIMED OUT": 5, "NOT RUN": 4, "THREW": 3, "NO INSTRUMENT": 2, "OK": 1}

#: A tier is only computed where both halves measured something. `NOT RUN` -- an excluded row --
#: never ran, so it carries an empty tier, which is what the reference has always done and what
#: `command_survey`'s tier pane counts on.
MEASURED = frozenset({"OK", "THREW", "NO INSTRUMENT"})

#: **A control IS tiered, and the instrument did it outside `measured()`.** The old sweep wrote a
#: control's tier from the same comparison as every other row, and `command_survey.pane_tier`
#: reads it: *"control: the harness's own footprint is the same on both specimens"* is the
#: assertion `harness["tier"] == "invariant"`. Computing the tier from `MEASURED` alone drops it
#: and turns that check green-by-absence, which is how the first draft of this joiner broke a
#: check while every row of the table still looked right.
TIERED = MEASURED | frozenset({"CONTROL"})

RAW_HEADER = ["label", "paths", "klass", "arg", "outcome",
              "pre", "ms", "obs", "changed", "after_all", "note"]
JOINED_HEADER = ["label", "paths", "klass", "arg", "outcome", "tier",
                 "pre_a", "outcome_a", "ms_a", "after_a", "obs_a",
                 "pre_b", "outcome_b", "ms_b", "after_b", "obs_b", "note"]

#: The four columns the menu walk produces, so both launches must agree on them for the same
#: label. A disagreement is not a measurement difference -- it means the two JVMs did not see
#: the same menu bar.
WALK_COLUMNS = ("paths", "klass", "arg", "note")


class Refusal(Exception):
    """The join found something it will not paper over. Every message names the row."""


# ---------------------------------------------------------------------------------------
# Encoding: `afterSide`'s own shape, parsed by anchoring on a known key list
# ---------------------------------------------------------------------------------------

def encode_terms(pairs) -> str:
    """`afterSide`'s encoding: `k=v` joined by `"; "`, and `-` for nothing at all."""
    out = "; ".join(f"{k}={v}" for k, v in pairs)
    return out if out else "-"


def _decompose(cell: str, keys: list, where: str, first: bool) -> dict:
    """One decomposition of `cell`, cutting each value at the next key's marker.

    `first=True` takes the earliest marker, `first=False` the latest. Both are checked by
    re-encoding, so either raises rather than returning something that is not `cell`.
    """
    out = {}
    rest = cell
    for i, key in enumerate(keys):
        head = key + "="
        if not rest.startswith(head):
            raise Refusal(f"{where}: expected {head!r} at {rest[:60]!r}")
        rest = rest[len(head):]
        if i + 1 == len(keys):
            out[key] = rest
            break
        marker = "; " + keys[i + 1] + "="
        cut = rest.find(marker) if first else rest.rfind(marker)
        if cut < 0:
            raise Refusal(f"{where}: {key}'s value is not followed by {marker!r}")
        out[key] = rest[:cut]
        rest = rest[cut + 2:]
    if encode_terms((k, out[k]) for k in keys) != cell:
        raise Refusal(f"{where}: the parse does not re-encode to what was read")
    return out


def parse_terms(cell: str, keys, where: str) -> dict:
    """`cell` as `{key: value}`, anchored on `keys` and proved unambiguous.

    Splitting on `"; "` alone is a guess: a window title, an exception message or a
    preferences delta may contain the separator, and #163's harvest raised on a redaction
    token holding a `>` for the same family of reason. `keys` is the ordered list the writer
    used, so each value runs from its own `key=` to the *next* key's marker.

    Re-encoding proves the decomposition is *a* valid reading of the cell. It does not prove it
    is the only one: a value that itself holds `"; <somefield>="` admits two readings that both
    re-encode, and picking silently between them would put the wrong string in a field. So the
    cell is decomposed **twice**, cutting at the earliest marker and at the latest, and a
    disagreement is a refusal. That covers the whole ambiguity class -- the two readings bracket
    every decomposition between them -- and it costs one more pass over 424 rows.
    """
    keys = list(keys)
    if not keys:
        if cell not in ("-", ""):
            raise Refusal(f"{where}: no fields expected, but the cell holds {cell[:80]!r}")
        return {}
    lo = _decompose(cell, keys, where, first=True)
    hi = _decompose(cell, keys, where, first=False)
    if lo != hi:
        moved = sorted(k for k in keys if lo[k] != hi[k])
        raise Refusal(f"{where}: the field separator is ambiguous on {moved} -- a value holds "
                      f"another field's marker, so two readings of this cell are both valid")
    return lo


def changed_of(row: dict, where: str) -> list:
    """The `changed` column as an ordered key list, checked against `ALL_KEYS`.

    `compare` walks `KEYS` and then `EXTRA_KEYS`, so the order is not incidental -- it is what
    makes the anchored parse of `obs` determined. A name that is not a field, or a field out of
    order, is a writer this reader does not understand.
    """
    raw = row["changed"]
    if raw == "":
        return []
    names = raw.split(",")
    unknown = [n for n in names if n not in ALL_KEYS]
    if unknown:
        raise Refusal(f"{where}: `changed` names {unknown}, which are not snapshot fields")
    if len(set(names)) != len(names):
        raise Refusal(f"{where}: `changed` names a field twice: {raw}")
    order = [ALL_KEYS.index(n) for n in names]
    if order != sorted(order):
        raise Refusal(f"{where}: `changed` is out of KEYS order: {raw}")
    return names


def after_map(row: dict, where: str) -> dict | None:
    """The pass's full after-side as `{field: value}`, or None where it took no snapshot."""
    if row["after_all"] == NO_SNAPSHOT:
        return None
    return parse_terms(row["after_all"], ALL_KEYS, f"{where} after_all")


def verify_pass(row: dict, where: str) -> dict | None:
    """The three witnesses agree. Returns the parsed after-side, or None for no snapshot.

    This is the check that replaces a second implementation of the tier. Each of `obs`,
    `changed` and `after_all` is a reading of the same snapshot pair by a different route, so
    a defect in the writer or in this parser shows up here rather than in a tier.
    """
    names = changed_of(row, where)
    after = after_map(row, where)

    # A pass with no snapshot -- an excluded row, or one whose `reset` threw -- has an `obs`
    # that is a sentence rather than a field map, so it is not parsed. Tested before `obs` for
    # exactly that reason: parsing it first is what made the first draft refuse both shapes.
    if after is None:
        if names:
            raise Refusal(f"{where}: no snapshot, but `changed` names {names}")
        return None

    obs = parse_terms(row["obs"], names, f"{where} obs")
    for key in names:
        seen, moved = after[key], obs[key]
        if key in PSEUDO:
            # No before-state to move from, so the two are the same string.
            if seen != moved:
                raise Refusal(f"{where}: {key} reads {moved[:60]!r} in `obs` and "
                              f"{seen[:60]!r} in `after_all`")
        elif key == "prefs":
            # `after_all` carries the *delta* and `obs` the digest pair with the delta
            # appended, so the one is a suffix of the other -- and `-` means the digest
            # moved with no key in the dump changing, which `prefsDelta` writes as empty.
            if seen != "-" and not moved.endswith(seen):
                raise Refusal(f"{where}: the prefs delta {seen[:60]!r} does not end `obs`")
        elif not moved.endswith(">" + seen):
            # A value may itself contain `>` -- `<tmp>` does -- so this tests the tail
            # rather than splitting, which is #163's guard in a different tool.
            raise Refusal(f"{where}: {key} ends {moved[-40:]!r} in `obs` and `after_all` "
                          f"says {seen[:40]!r}")
    return after


# ---------------------------------------------------------------------------------------
# The join
# ---------------------------------------------------------------------------------------

def read_raw(path: pathlib.Path) -> list:
    """One launch's half, with its header asserted -- a shape change must not read as data."""
    with open(path, encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if reader.fieldnames != RAW_HEADER:
            raise Refusal(f"{path.name}: header is {reader.fieldnames}, expected {RAW_HEADER}")
        return list(reader)


def join(rows_a: list, rows_b: list) -> list:
    """The 17-column joined rows, in the a-half's order.

    Every column is either copied from one half, agreed between the two, or the comparison
    itself. Nothing is inferred.
    """
    labels_a = [r["label"] for r in rows_a]
    labels_b = [r["label"] for r in rows_b]
    if labels_a != labels_b:
        only_a = [x for x in labels_a if x not in set(labels_b)]
        only_b = [x for x in labels_b if x not in set(labels_a)]
        if only_a or only_b:
            raise Refusal(f"the two halves cover different labels: only in a {only_a[:6]}, "
                          f"only in b {only_b[:6]}")
        raise Refusal("the two halves hold the same labels in a different order, so the row "
                      "order was not identical across the launches -- and an identical row "
                      "order is what makes every pass a first invocation")

    out = []
    for row_a, row_b in zip(rows_a, rows_b, strict=False):
        label = row_a["label"]
        for column in WALK_COLUMNS:
            if row_a[column] != row_b[column]:
                raise Refusal(f"{label}: the launches disagree on `{column}` -- "
                              f"a={row_a[column][:60]!r} b={row_b[column][:60]!r}. That is the "
                              f"menu walk, not a measurement.")

        after_a = verify_pass(row_a, f"{label} [a]")
        after_b = verify_pass(row_b, f"{label} [b]")
        names_a = changed_of(row_a, f"{label} [a]")
        names_b = changed_of(row_b, f"{label} [b]")

        # The union, in KEYS order, exactly as `unionOf` built it inside the JVM.
        union = [k for k in ALL_KEYS if k in set(names_a) | set(names_b)]

        # `afterSide` returns `obs` for a pass with no after-side, so reproduce that rather
        # than invent a field map for it.
        cell_a = row_a["obs"] if after_a is None else \
            encode_terms((k, after_a[k]) for k in union)
        cell_b = row_b["obs"] if after_b is None else \
            encode_terms((k, after_b[k]) for k in union)

        outcome_a, outcome_b = row_a["outcome"], row_b["outcome"]
        outcome = outcome_a if RANK.get(outcome_a, 0) >= RANK.get(outcome_b, 0) else outcome_b
        tier = ""
        if outcome_a in TIERED and outcome_b in TIERED:
            tier = "invariant" if cell_a == cell_b else "specimen-dependent"

        out.append({
            "label": label, "paths": row_a["paths"], "klass": row_a["klass"],
            "arg": row_a["arg"], "outcome": outcome, "tier": tier,
            "pre_a": row_a["pre"], "outcome_a": outcome_a, "ms_a": row_a["ms"],
            "after_a": cell_a, "obs_a": row_a["obs"],
            "pre_b": row_b["pre"], "outcome_b": outcome_b, "ms_b": row_b["ms"],
            "after_b": cell_b, "obs_b": row_b["obs"],
            "note": row_a["note"],
        })
    return out


def render(rows: list, header: list) -> str:
    """The TSV text, with the trailing newline the instrument writes."""
    lines = ["\t".join(header)]
    lines.extend("\t".join(str(row[column]) for column in header) for row in rows)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------------------
# The env tables
# ---------------------------------------------------------------------------------------

def join_env(env_a: list, env_b: list) -> list:
    """One env table from the two launches', keeping every `what` key intact.

    `command_survey`'s tier pane selects rows by what the key *starts with*, so a merged key
    like `specimen a: options string` would silently stop being read. The key is therefore
    untouched and the disagreement goes in the **value**, as `a: X | b: Y` -- which makes the
    table itself the record of where the two JVMs differed.
    """
    by_key = {}
    order = []
    for which, rows in (("a", env_a), ("b", env_b)):
        for row in rows:
            key = row["what"]
            if key not in by_key:
                by_key[key] = {}
                order.append(key)
            by_key[key][which] = row["value"]
    out = []
    for key in order:
        got = by_key[key]
        if got.get("a") == got.get("b"):
            value = got["a"]
        else:
            parts = [f"{which}: {got[which]}" for which in ("a", "b") if which in got]
            value = " | ".join(parts)
        out.append({"what": key, "value": value})
    return out


def read_env(path: pathlib.Path) -> list:
    with open(path, encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if reader.fieldnames != ["what", "value"]:
            raise Refusal(f"{path.name}: header is {reader.fieldnames}")
        return list(reader)


# ---------------------------------------------------------------------------------------
# The instrument's own key list, read back
# ---------------------------------------------------------------------------------------

def keys_in_instrument(source: str | None = None):
    """`(KEYS, EXTRA_KEYS)` as `tools/command_effects.js` declares them.

    The anchored parse above is only as good as its key list, and a list copied by hand into a
    second file is #159's dead pointer waiting to happen. So read the owner's own declaration
    and let `--check` compare -- which is cheaper than either generating this module or trusting
    the copy.
    """
    if source is None:
        source = (ROOT / "tools" / "command_effects.js").read_text(encoding="utf-8")
    found = []
    for name in ("KEYS", "EXTRA_KEYS"):
        match = re.search(r"^var " + name + r" = (\[.*?\]);", source, re.M | re.S)
        if match is None:
            raise Refusal(f"command_effects.js declares no `var {name} = [...]`")
        found.append(tuple(re.findall(r'"([^"]+)"', match.group(1))))
    return found[0], found[1]


# ---------------------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------------------

def summarise(rows: list) -> list:
    """The lines a human reads first: the counts, and the two controls."""
    tiers = {}
    for row in rows:
        tiers[row["tier"]] = tiers.get(row["tier"], 0) + 1
    lines = [f"{len(rows)} rows joined from two launches",
             f"  invariant           {tiers.get('invariant', 0)}",
             f"  specimen-dependent  {tiers.get('specimen-dependent', 0)}",
             f"  no tier             {tiers.get('', 0)}  (excluded rows and the two controls)"]
    for row in rows:
        if row["outcome"] != "CONTROL":
            continue
        agree = "AGREE" if row["after_a"] == row["after_b"] else "DIFFER"
        lines.append(f"  control {row['label']:<24} the two launches {agree}")
    return lines


def findings(committed: str, joined: str, env_committed: str | None = None,
             env_joined: str | None = None, keys: tuple | None = None) -> list[str]:
    """What `--check` fails on, tagged so a test can say *which* clause fired (#214).

    Every input is an argument: the two texts, the two env texts, and the instrument's own
    key list -- which is read off `command_effects.js` when `keys` is None, the way
    `--check` does. That is `scijava_index`'s lesson in this tool: a figure taken over the
    committed tree trips on any synthetic fixture, so a clause that cannot be planted alone
    is a clause no test can tell from being deleted.
    """
    bad: list[str] = []
    if keys is None:
        try:
            keys = keys_in_instrument()
        except Refusal as refusal:
            bad.append(f"unreadable: {refusal}")
            keys = (KEYS, EXTRA_KEYS)
    js_keys, js_extra = keys
    if js_keys != KEYS or js_extra != EXTRA_KEYS:
        bad.append("keys: the key list here no longer matches command_effects.js's; the "
                   "anchored parse of `after_all` is reading a shape that moved")
    if committed != joined:
        want = committed.split("\n")
        got = joined.split("\n")
        if len(want) != len(got):
            bad.append(f"lines: the joined table has {len(want)} lines and the join "
                       f"produces {len(got)}")
        shown = 0
        for i, (x, y) in enumerate(zip(want, got, strict=False)):
            if x != y:
                bad.append(f"differs: line {i + 1}: committed {x[:70]!r} vs joined {y[:70]!r}")
                shown += 1
                if shown >= 5:
                    break
    if env_joined is not None and env_committed is not None and env_committed != env_joined:
        bad.append("env: command-effects-env.tsv is not the merge of the two halves' env "
                   "tables")
    return bad


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--from", dest="src", metavar="DIR",
                        help="join a fresh run's output directory instead of the committed "
                             "halves; expects command-effects.a.tsv and .b.tsv in it")
    parser.add_argument("--write", action="store_true",
                        help="write the joined table and env table into docs/wayfinder")
    parser.add_argument("--check", action="store_true",
                        help="the committed joined table is exactly what the committed halves "
                             "produce, and the key list still matches the instrument's")
    args = parser.parse_args(argv)

    if args.check and args.src:
        # `--check` means one thing: the committed table is the join of the committed halves.
        # Pointing it at a build directory would compare a committed file to evidence it was
        # not derived from, and report the difference as a failure of the wrong thing.
        parser.error("--check reads the committed halves; drop --from")

    src = pathlib.Path(args.src) if args.src else WAYFINDER
    raw_a = src / RAW_A.name
    raw_b = src / RAW_B.name
    for path in (raw_a, raw_b):
        if not path.exists():
            print(f"REFUSING: {path} does not exist. Both halves are needed: "
                  f"`fiji_locks.py --launch tools/command_effects.js "
                  f"--env PYFIJI_CEF_SPECIMEN=a`, then the same with `=b`.")
            return 1

    try:
        rows = join(read_raw(raw_a), read_raw(raw_b))
    except Refusal as refusal:
        print(f"REFUSING: {refusal}")
        return 1

    text = render(rows, JOINED_HEADER)
    for line in summarise(rows):
        print(line)

    env_text = None
    env_a, env_b = src / RAW_ENV_A.name, src / RAW_ENV_B.name
    if env_a.exists() and env_b.exists():
        try:
            env_text = render(join_env(read_env(env_a), read_env(env_b)), ["what", "value"])
        except Refusal as refusal:
            print(f"REFUSING (env): {refusal}")
            return 1
    elif args.write:
        print(f"REFUSING: {env_a.name} and {env_b.name} must both exist to write the env table")
        return 1

    if args.check:
        with open(JOINED, encoding="utf-8", newline="") as _fh:
            committed = _fh.read()
        if env_text is not None and JOINED_ENV.exists():
            with open(JOINED_ENV, encoding="utf-8", newline="") as _fh:
                env_committed = _fh.read()
        else:
            env_committed = None
        bad = findings(committed, text, env_committed, env_text)
        for line in bad:
            print(f"  FAIL  {line}")
        if bad:
            print("\nthe joined table is derived: re-run with --write rather than editing it.")
            return 1
        print("\nthe committed joined table is exactly what the committed halves produce.")
        return 0

    if args.write:
        with open(JOINED, "w", encoding="utf-8", newline="") as _fh:
            _fh.write(text)
        print(f"wrote {JOINED.relative_to(ROOT)}  ({len(text):,} bytes)")
        if env_text is not None:
            with open(JOINED_ENV, "w", encoding="utf-8", newline="") as _fh:
                _fh.write(env_text)
            print(f"wrote {JOINED_ENV.relative_to(ROOT)}")
        if args.src:
            for name in (RAW_A.name, RAW_B.name, RAW_ENV_A.name, RAW_ENV_B.name):
                candidate = src / name
                if candidate.exists():
                    with open(candidate, encoding="utf-8", newline="") as _src_fh:
                        raw_bytes = _src_fh.read()
                    with open(WAYFINDER / name, "w", encoding="utf-8", newline="") as _dst_fh:
                        _dst_fh.write(raw_bytes)
                    print(f"copied {name} into docs/wayfinder")
    return 0


if __name__ == "__main__":
    sys.exit(main())
