"""Which of this repo's joins key on a column that is actually a key (#192).

A tool here builds a lookup out of a committed table 91 times, and the shape is nearly always
the same: `{r["label"]: r for r in <table>}`. A duplicate key in that shape does not raise and does
not warn -- **the dict keeps whichever row loaded last** and the join quietly answers with another
row's cells. [#165](https://github.com/aseeber/PyFiji/issues/165) found one:
`command_survey.backlog_rows` joined both of its references on the label, which is a key in
`command-effects.tsv` (424 labels, 424 rows, because that file measures a *command* and carries its
paths as a column) and is **not** a key in `command-inventory.tsv` beside it. It cost three rows a
tier of `(no reference row)` and twelve more a class borrowed from the other row of a label pair.
`CONTEXT.md`'s hundred-and-eleventh caution is the rule; this is the standing reading of it.

WHAT THE POPULATION IS, AND IT IS FOUR TIMES THE TICKET'S FIGURE
---------------------------------------------------------------
#192 called the population *"23 sites of the shape `{r["<column>"]: ... for r in <table>}` across
15 tools"*, greppable and bounded. Derived by walking the AST instead of grepping the text, the
same shape is **91 sites in 30 files**, and they collapse to **66 groups** once sites that differ
only by line are joined -- a group being one `(tool, function, key columns, iterable, row filter)`.
The four-fold difference is what a one-line grep cannot see: a comprehension whose `{` and whose
`for` are on different lines, and the `for row in rows: d[row["x"]] = row` spelling of the same
lossy build. The count is *derived here on purpose*, so a join added tomorrow shows up in it
without anybody remembering this ticket.

THE SHAPE OVER-COUNTS TOO, AND THE EXCLUSION IS THE INTERESTING HALF
-------------------------------------------------------------------
`d[row["tier"]] = d.get(row["tier"], 0) + 1` has the shape and none of the hazard: it is a
**counter**, and a duplicate key is the whole point of it. Five sites in five tools are that, and
they are excluded by reading the assigned expression rather than by name -- if the value reads the
dict it is writing, the build accumulates and cannot lose a row. `setdefault(...).append(...)`
and `defaultdict(list)` are the same story and never had the shape. So the predicate is not "keyed
on a column" but **"keyed on a column and lossy"**, and `accumulators()` names the five so the
exclusion is visible rather than assumed.

UNIQUENESS IS A PROPERTY OF (FILE, COLUMN, ROW FILTER), AND THERE IS A FOURTH TERM
---------------------------------------------------------------------------------
The same column is a key in one file and not in the one beside it, and a key under one filter and
not under none. Measured over `command-inventory.tsv`, whose two candidate keys disagree in
opposite directions:

    label, whole file          1278 rows  1115 distinct   51 colliding keys
    path,  whole file          1278 rows  1223 distinct   30 colliding keys
    label, via `leaves()`      1069 rows  1027 distinct   32 colliding keys
    path,  via `leaves()`      1069 rows  1069 distinct    0

**The path is a key over the leaves and is not one over the file**: 29 of its 30 raw collisions are
separator paths (`File > New > -` and friends), which `leaves()` drops. The thirtieth is
`Plugins > Utilities`, twice, as a submenu title -- the one non-separator path collision in the
tree, and the hazard `CONTEXT.md`'s seventy-sixth caution already records.

And a fourth term the ticket's triple cannot express: **where in the function the build runs.**
`menupopup.drive_fiji_dropdowns` keys `sizes` on `menu` over `rows`, and `menu` is unique there
only because the comprehension runs *before* two `rows.extend(...)` calls. Move it three lines down
and two keys collide, measurably, in the very table that round writes. That site is resolved
`line:` rather than to a table, because no (file, column, filter) triple is true of it.

TWO COLLISIONS, INERT FOR OPPOSITE REASONS, AND ONLY ONE OF THEM IS SAFE
-----------------------------------------------------------------------
Of the 64 groups, **60** resolve to a committed table and four say why they cannot. Two of the 60
keyed on a column that is not a key, and neither was doing visible harm when this ticket was
written:

  * `command_survey.pane_tier`'s `iface_of` is label-keyed over the ij1 leaves: 10 labels at more
    than one path, 20 rows, and **all 10 agree** on `iface` and on `klass` -- the columns the
    caller reads. That is a non-unique key answering a question about what the duplicates *share*,
    which is correct, and it is kept with the reason at the line.
  * `command_survey.pane_pyfiji`'s `by_label` was label-keyed over `reference_leaves()`: 36 labels
    at more than one path, 83 rows, and **all 36 disagree** on `path`, which is the only column it
    was read for. It was inert because the branch that reads it -- one row per *misplaced* PyFiji
    row -- has nothing to read today. So it was not safe, it was unexercised, and #192 fixed it:
    `paths_by_label` answers with every path Fiji has for the label.

A count of the harm today cannot tell those two apart, and that is `CONTEXT.md`'s
hundred-and-forty-sixth caution. `COLLIDES` therefore pins **both halves** for the one that stays:
that the keys still collide, and that the colliding rows still agree on every column the caller
reads. A collision that stops colliding is a finding too -- an exemption nothing revokes outlives
its reason.

FOUR SITES ALREADY CARRY THE RULE AT THE LINE, WHICH IS WHERE IT BELONGS
-----------------------------------------------------------------------
`command_survey.effects_by_path`, `command_survey.backlog_rows`, `mechanism_reach.check` and
`qt_origins.predict` each say in their own docstring why they key the way they do -- the fourth
is the strongest, because it keys on an index path it assigns rather than on any label at all.
The rule was written down three times before #165 and applied none of them; the answer is not a
fifth sentence but a reading that fails.

A UNIQUE KEY IS NOT ENOUGH, BECAUSE A JOIN THAT MISSES WRITES A DEFAULT (#227)
-----------------------------------------------------------------------------
Everything above is about the **build** side: whether the dict lost a row. `NOT_A_KEY`'s second
entry already says that is not the whole of it -- #165's three visibly wrong rows were wrong
because the lookup *found nothing at all*, and a uniqueness check cannot see a miss.
[#227](https://github.com/aseeber/PyFiji/issues/227) is the read side, and it is three shapes:

                                                           as #227     after the one
                                                           found it    removal below
    d[k]              a miss RAISES                        92          92   -- the safe spelling
    d.get(k)          a miss becomes a BRANCH              24          25
    d.get(k, <d>)     a miss becomes a VALUE, and a value  13 / 12     12 / 11
                      printed or written is a CLAIM        groups      groups

`READS` pins the right-hand column, because that is the tree. The left-hand one is here because a
ticket's own opening figure is the thing most likely to be quoted later, and #227's was 181/21/8
over 19 tools -- a *grep*. Derived, it is smaller on the safe shape and bigger on both dangerous
ones, which is the opposite direction from #192's 88-against-23 and worth saying out loud: this
tree's `d[k]` reads were over-counted and its `.get`s under-counted. No relaxation of this
derivation reproduces 181 (name-only matching gives 108, counting writes as reads 101, both 117),
so the grep was reading something wider than "a dict a lossy build produced" and the residue is
not accounted for here.

The ruling is that **the unit is the site, not the pair**. #192 declined the pair because "the
site names one iterable and the keys come from somewhere else entirely", and that is true of the
*general* read: of the 37 `.get` reads, 23 key on a local whose origin is dataflow. It is not
true of the ones that can lie. **Six** of the twelve defaults key on a **literal**, where the
"set difference in both directions" degenerates to one membership question -- cheaper than a
difference and strictly stronger, because it names the row. **Two** join two committed tables,
and **four** have no committed table on the joined side at all, which is a `run`/`line` answer
`KEYED` was already giving.
So `MISSES` names each default at its identity and inherits its joined side from `KEYED` rather
than restating it: **every one of the 129 reads' builds resolves to a `KEYED` group**, so there
is no second table here that can drift from the first, only a second column on it.

ONE HOP, AND THE HOP IS WHERE THE TICKET'S OWN TABLE AND ITS OWN QUERY DISAGREED
-------------------------------------------------------------------------------
#227's method sentence says a dict *"passed as a parameter"* is outside its lower bound, and its
table then lists `menupopup.py:2215, :2254, :2281` as three of its eight defaults -- which are
reached exactly that way: `sizes` is built in `drive_fiji_dropdowns` and passed to three
siblings. The table was read by eye and the count by query, and they were not the same
population. So `reads()` follows a lossily-built dict **one hop**, through a call argument into
the callee's parameter, which recovers all three.

One hop is not a depth chosen for convenience, it is the tree's actual depth: of the 11 lossy
dicts handed to a call this module does not define, **all 11 go to `set`, `sorted` or `len`** and
none to a user-defined function. `escapes()` derives that residue so a second hop arriving
tomorrow is a finding rather than a silence.

WHICH DEFAULTS ARE CLAIMS: SIX OF TWELVE, AND `fires` IS NOT THE SAME AS SAFE
----------------------------------------------------------------------------
`MISS_KINDS` is the closed vocabulary, and it borrows `empty_cells`' line -- *absent rather than
empty* -- for a lookup instead of a cell:

  * `fires`  the miss cannot be silent, because a clause in the same seam complains about it.
             Five, and each entry names WHICH clause, per #237: a miss caught by the assertion
             next door is caught, and crediting the site for it is how an oracle gets pointed
             one subject over without anybody noticing.
  * `named`  the default is a distinct value carried into the output *as* a miss, so a reader
             cannot mistake it for a measurement. One: `(not in the inventory)`.
  * `claim`  the default is indistinguishable from a measured answer. **Six of the twelve**, and
             five are still there: `zproject_survey`'s is fixed and moves to `REMOVED`, which
             keeps its measurement so the reading outlives the site the way `NOT_A_KEY` does.

The five that stay are named rather than fixed, and the reason is the same for all of them: three
are in `menupopup`, which holds the `desktop` lock, and two are in `mechanism_reach`, where the
fix is a new clause in *that* tool's seam and therefore a plant in *that* tool's test module.
Naming plus a pin is what #227's third acceptance criterion asks for, and it buys the thing that
matters -- a claim nothing could see is now something `--check` goes red about.

The one `named` entry is the one worth reading twice. `pane_tier`'s
`iface_of.get(r["label"], "(not in the inventory)")` is honest about every row it touches and
says nothing at all about the **rate**: if the join broke entirely, the pane would print a full
column of `(not in the inventory)` and stay green. It misses **2 of 424** today and both are the
harness's own controls (`<no command>`, `<unrecognised command>`), so that pair is pinned. *A
default that names itself is honest about one row and silent about how often it is taken.*

    python tools/join_keys.py                 # the enumeration, one line per group
    python tools/join_keys.py --check         # the ratchet
    python tools/join_keys.py --tool command_survey
    python tools/join_keys.py --reads         # the read side: the three shapes and the defaults
"""
from __future__ import annotations

import argparse
import ast
import collections
import copy
import csv
import functools
import io
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
WAYFINDER = ROOT / "docs" / "wayfinder"

# `command_survey`'s own, and a clause asserts the two still agree rather than trusting the copy.
STRUCTURAL = ("submenu", "separator")


class Site:
    """One lossy column-keyed build, as the AST reads it."""

    __slots__ = ("cols", "func", "line", "shape", "source", "tool", "where")

    def __init__(self, tool, func, cols, source, where, shape, line):
        self.tool = tool
        self.func = func
        self.cols = tuple(cols)
        self.source = source
        self.where = where
        self.shape = shape
        self.line = line

    @property
    def group(self) -> tuple:
        """The site's identity, without its line number, so an edit elsewhere cannot move it.

        The **row filter is part of it**: narrowing a comprehension's `if` changes which rows are
        keyed, so a resolution taken under the old filter has to be re-taken rather than inherited.
        """
        return (self.tool, self.func, self.cols, self.source, self.where)

    def __repr__(self) -> str:
        return f"<{self.tool}.{self.func}:{self.line} {'.'.join(self.cols)} <- {self.source}>"


class Keyed:
    """One group, resolved: which table it keys over, or why there is no table to check."""

    __slots__ = ("cols", "func", "note", "source", "spec", "tool", "where")

    def __init__(self, tool, func, cols, source, where, spec, *note):
        self.tool = tool
        self.func = func
        self.cols = tuple(cols)
        self.source = source
        self.where = where
        self.spec = spec
        # `*note` rather than one string: a reason worth writing is usually longer than a line,
        # and adjacent chunks keep the table inside the column limit without a backslash.
        self.note = "".join(note)

    @property
    def group(self) -> tuple:
        return (self.tool, self.func, self.cols, self.source, self.where)

    @property
    def kind(self) -> str:
        """The spec's leading word -- through `parse_spec`, so a filter or a grouping cannot
        change what kind of source this is."""
        return parse_spec(self.spec)[0]


# The spec kinds that resolve to something readable. The other three -- `live`, `run`, `line` --
# are the honest answer that there is no committed table to hold this key to, and #192's last
# acceptance criterion asks for exactly that rather than for a guess.
_MEASURED = ("asset", "old", "leaves", "reference_leaves")


class Collision:
    """A group whose key is not a key, kept with its reason -- and both halves of the reason."""

    __slots__ = ("agree", "cols", "func", "keys", "reads", "rows", "tool", "why")

    def __init__(self, tool, func, cols, reads, keys, rows, agree, why):
        self.tool = tool
        self.func = func
        self.cols = tuple(cols)
        self.reads = tuple(reads)
        self.keys = keys
        self.rows = rows
        self.agree = agree
        self.why = why


# The row filters the sites impose, by the name a `Keyed` spec calls them. A filter here is a
# **copy** of the site's own `if`, which is why the site's filter expression is part of its
# identity: change the `if` and the group is new, so the copy cannot silently stop matching.
FILTERS = {
    "": lambda r: True,
    "nonstructural": lambda r: r["kind"] not in STRUCTURAL,
    "item": lambda r: r["kind"] == "item",
    "advance": lambda r: r["group"] == "advance",
    "noncomment": lambda r: not r["case"].startswith("#"),
    "unreproduced": lambda r: r["reproduces"] == "no",
    "planemd5": lambda r: bool(r.get("planeMd5")),
    "propsvalue": lambda r: bool(r["props_value"]),
    "driven": lambda r: r["outcome"] != "CONTROL",
    "message": lambda r: r["by"] == "message",
    "ij1kind": lambda r: _cs().kind_of(r) in _cs().IJ1_KINDS,
    # [#449](https://github.com/aseeber/PyFiji/issues/449)'s, and the **first filter here
    # that selects a `field` rather than a kind of row**. `writer-reference.tsv` is one
    # cell per row — `(group, case, specimen, field)` — so its cases are only a key once a
    # field is fixed, and `asked` is the one `writer_survey.asked_by_case` builds its map
    # over. Without this the reading would find every case three times and report a
    # collision that is the table's shape rather than a defect.
    "asked": lambda r: r["field"] == "asked",
    # The same table's second, from [#546](https://github.com/aseeber/PyFiji/issues/546), and
    # the **first filter here that fixes a group as well as a field**. `diff` is a field name
    # only the `bytes` group has, so `r["field"] == "diff"` alone would already be exact
    # today — the group test is written anyway, because the day another group gains a column
    # of that name the reading would start finding two cases under one key and report the
    # collision as a defect in the survey rather than as a widened table.
    "diff": lambda r: r["group"] == "bytes" and r["field"] == "diff",
}

# The `reads` half of an inert collision: the columns the caller actually takes off the joined
# row. `agree` is only meaningful against a list of columns, and "every column" is the wrong
# list -- two rows of one command at two paths differ on `path` by construction.
COLLIDES = (
    Collision("command_survey", "pane_tier", ("label",), ("iface", "klass"),
              keys=10, rows=20, agree=10,
              why="`iface_of` asks what a command's interface is, and a command has one however "
                  "many paths it sits at -- so the duplicates agreeing IS the answer. Both "
                  "halves pinned: 10 labels still collide, and all 10 still agree."),
)

class NotAKey:
    """A key this tree must NOT be joined on, and the measurement that says so.

    `COLLIDES` records a collision that was kept; this records one that was **removed**, so the
    reading survives the site. Without it, fixing a join deletes the only evidence that the column
    was not a key -- and the next author writes the same comprehension against the same table with
    nothing to trip over. `CONTEXT.md`'s hundred-and-forty-fifth caution, in the other direction:
    pin what you changed away from as well as what you declined.
    """

    __slots__ = ("agree", "cols", "keys", "reads", "rows", "spec", "why")

    def __init__(self, spec, cols, reads, keys, rows, agree, why):
        self.spec = spec
        self.cols = tuple(cols)
        self.reads = tuple(reads)
        self.keys = keys
        self.rows = rows
        self.agree = agree
        self.why = why


NOT_A_KEY = (
    NotAKey("reference_leaves", ("label",), ("path",), keys=36, rows=83, agree=0,
            why="`command_survey.pane_pyfiji`'s `by_label` was here until #192, and it is the "
                "mirror of `iface_of`: every one of the 36 collisions disagrees on `path`, the "
                "only column it was read for. `paths_by_label` answers with all of them now."),
    NotAKey("leaves", ("label",), ("klass", "arg", "iface"), keys=32, rows=74, agree=32,
            why="#165's own defect, and the useful half of it is that `agree` is 32 of 32: the "
                "collision itself cost nothing, because the twelve rows that took a class off "
                "the other row of a label pair took the RIGHT one. What cost three rows a tier "
                "was a MISS -- a popup label that is not its command's label, so the lookup "
                "found nothing at all. A unique key is necessary and is not sufficient: this "
                "join was wrong about which two tables to join. `backlog_rows` keys on `path` "
                "now, which is a key over the leaves and not over the file."),
)


# --------------------------------------------------------------------------- the read side (#227)

class Read:
    """One read of a lossily-built dict, and what a miss at it becomes."""

    __slots__ = ("build", "default", "func", "hop", "key", "kind", "line", "name", "tool")

    def __init__(self, tool, func, name, key, default, kind, line, build, hop):
        self.tool = tool
        self.func = func
        self.name = name
        self.key = key
        self.default = default
        self.kind = kind
        self.line = line
        # The build's `Site.group`, so the joined side is INHERITED from `KEYED` rather than
        # restated in a second table that could drift from the first.
        self.build = build
        self.hop = hop

    @property
    def group(self) -> tuple:
        """A default's identity. **The key expression is part of it**, because three of
        `mechanism_reach`'s defaults differ by nothing else -- `by_reading.get("class", {})`,
        `("partial", {})` and `("guarded", {})` are one line apart on one dict, and two of the
        three are claims while the first is not."""
        return (self.tool, self.func, self.name, self.key, self.default)

    def __repr__(self) -> str:
        return f"<{self.tool}.{self.func}:{self.line} {self.name}.get({self.key})>"


# The closed vocabulary for what a miss at a default becomes. Closed, and checked, for the reason
# `empty_cells.SUBS` is: it is what stops the verdict becoming free text.
MISS_KINDS = {
    "fires": "the miss cannot be silent -- a clause in the same seam complains about it, and "
             "`why` names WHICH one",
    "named": "the default is a distinct value carried into the output AS a miss, so no reader "
             "can take it for a measurement",
    "claim": "the default is indistinguishable from a measured answer: the shape #227 is about",
}


class Miss:
    """One default, ruled. The joined side is not here -- it comes from `KEYED` via the build.

    `probe` says how the miss is measured, and its three spellings are the three cases the
    population actually holds:

      ``                          no committed table on the joined side, so there is nothing to
                                  read without a run. `misses` and `of` must both be None and
                                  `why` must say what the run would have to be.
      `row:<col>=<value>,...`     the read keys on a LITERAL, so the question is membership of
                                  one row, which names the row rather than counting a gap.
      `pair:<spec>#<cols>`        the read keys on a row of another committed table, so the
                                  question is a set difference and both sides are on disk.
    """

    __slots__ = ("default", "func", "key", "kind", "misses", "name", "of", "probe", "tool", "why")

    def __init__(self, tool, func, name, key, default, kind, probe, misses, of, *why):
        self.tool = tool
        self.func = func
        self.name = name
        self.key = key
        self.default = default
        self.kind = kind
        self.probe = probe
        self.misses = misses
        self.of = of
        self.why = "".join(why)

    @property
    def group(self) -> tuple:
        return (self.tool, self.func, self.name, self.key, self.default)


MISSES = (
    Miss("check_sweep", "findings", "seen", "mine", "{}", "fires", "", None, None,
         "The miss has its own test on the same line: `... not in ('green', None) or mine not ",
         "in seen`, and :495 prints the outcome as 'absent'. The `None` in that tuple is why ",
         "the `or` is needed and is not redundant. Not measurable off a committed table -- ",
         "`KEYED` resolves this build `run`, because a committed table of the sweep's own ",
         "output is the staleness `check_sweep` exists to prevent (#196). A run measures it."),
    Miss("command_survey", "pane_tier", "iface_of", "r['label']", "'(not in the inventory)'",
         "named", "pair:asset:command-effects.tsv#label", 2, 424,
         "The default names itself, so no row is misread -- and the RATE is what nothing was ",
         "watching: a join that broke entirely would print a full column of it and stay green. ",
         "The 2 are the harness's own controls, `<no command>` and `<unrecognised command>`, ",
         "which have no inventory label by construction. Pinning 2-of-424 is what makes the ",
         "silence about the rate stop being a silence."),
    Miss("mechanism_reach", "findings", "by_reading", "'class'", "{}", "fires",
         "row:reading=class", 1, 1,
         "Wait-list check for `set(by_reading.get('class', {}).values()) - {0}`: PR #660 ",
         "(#652) retired the final mechanism so `mechanism-reach.tsv` is now empty (`0` rows; ",
         "`1 of 1` miss)."),
    Miss("mechanism_reach", "findings", "by_reading", "'partial'", "{}", "claim",
         "row:reading=partial", 1, 1,
         "A miss empties `worse`, so the clause at :1288 goes QUIET and the run reads as ",
         "'the partial reading still rules out more than guarded' when the truth is that the ",
         "reading is gone. PR #660 (#652) retired the final mechanism so `mechanism-reach.tsv` ",
         "is now empty (`0` rows; `1 of 1` miss). ",
         "Note honestly what the pin covers: `mechanism-reach.tsv` is the COMMITTED calibration ",
         "and the site reads the fresh `calibrate(...)`, so this measures the same question ",
         "against the same vocabulary and not against the same object."),
    Miss("mechanism_reach", "findings", "by_reading", "'guarded'", "{}", "claim",
         "row:reading=guarded", 1, 1,
         "The other half of :1286's comparison and the same silence: a missing `guarded` makes ",
         "`guarded.get(m, 0)` answer 0 for every mechanism, so nothing is ever `<=` it and ",
         "`worse` is empty for the second possible reason. PR #660 (#652) retired the final ",
         "mechanism so `mechanism-reach.tsv` is now empty (`0` rows; `1 of 1` miss)."),
    Miss("menupopup", "_drive_third_branch", "sizes", "label", "(0, 0)", "claim", "", None, None,
         "`h = 0` fails `h <= (height - BAND_HEIGHT) // 2`, so the menu is SKIPPED and the ",
         "function prints 'no menu on this install is tall enough to reach it'. A missing ",
         "measurement becomes a statement about the install -- `mechanism_reach`'s own words ",
         "for it are 'a filter in the walk has become a silence in the output'. Not measurable ",
         "here: `KEYED` resolves this build `line`, the one site in the tree whose key is ",
         "unique only because the comprehension runs before two `rows.extend` calls, and the ",
         "rows are a driven Fiji's. Reached one hop, through `drive_fiji_dropdowns`."),
    Miss("menupopup", "_drive_clamps", "sizes", "BAR_LABELS[index]", "(0, 0)", "claim", "",
         None, None,
         "The worst of the three, because the default becomes a CELL rather than a skip: ",
         "`width = 0` is written straight into `row['unclamped']` as a zero-width interval and ",
         "recorded. A reader of that row cannot tell a clamp that measured zero from a size ",
         "the lookup never had."),
    Miss("menupopup", "_drive_below_boundary", "sizes", "label", "(0, 0)", "claim", "",
         None, None,
         "`h = 0` is caught by the guard on the next line (`if not h or off is None: continue`) ",
         "so no wrong row is written -- the claim is by OMISSION instead: the census comes back ",
         "shorter and nothing anywhere says a size was missing. A guard that turns a bad cell ",
         "into an absent row has moved the defect, not removed it."),
    Miss("native_filedialog", "findings", "arms", "'forced-true'", "{}", "fires",
         "row:case=forced-true", 0, 1,
         "Fires twice, which is why it is the clearest `fires` in the table: the loop at ",
         ":427-433 already complains 'the arm table has no forced-true case', and :439's own ",
         "`{}.get('multi_select')` is None, which is not 'true', so the second complaint lands ",
         "as well."),
    Miss("window_census", "findings", "first", "(label, '1')", "{}", "fires",
         "row:label=Startup Macros...,pass=1", 0, 1,
         "`live_cell` becomes '' and `alive not in ''` is True, so :308 fires. Worth naming ",
         "what that rests on: it fires because `CONTAMINATION[1]` is a NON-EMPTY string. Empty ",
         "the ruling's own term and the same miss goes silent -- #192's distinction between a ",
         "site that is safe and a site that is unexercised, one layer along."),
    Miss("window_census", "findings", "clean", "(label, '1')", "{}", "fires",
         "row:label=Startup Macros...,pass=1", 0, 1,
         "The `reset` arm's half, firing at :310 on `disposed not in ''` and resting on the ",
         "same non-emptiness. Note that :314's `alive in dead_cell` is False on a miss and so ",
         "stays quiet -- one of the three assertions over this pair cannot see it."),
)


# A default this tree ANSWERED with and must not again, and the measurement that says why --
# `NOT_A_KEY`'s shape one column over. Without it, fixing the site deletes the only evidence that
# the default was a claim, and the reading has to be re-taken from scratch by whoever writes the
# next `.get(d, "?")` over the same pair. `CONTEXT.md`'s hundred-and-forty-fifth caution: pin what
# you changed away from as well as what you declined.
REMOVED = (
    Miss("zproject_survey", "check", "by_digest", "d", "'?'", "claim",
         "pair:asset:zproject-source.tsv#planeMd5", 0, 17,
         "Removed by #227. `by_digest.get(d, '?')` made a miss into a '?', which never equals a ",
         "filename -- so a plane `slice-reference.tsv` does not hold lowered the printed `agree` ",
         "by exactly as much as a plane it names DIFFERENTLY, and 'names N/17 slices ",
         "identically (cross-check, neither reference judging the other)' read as two ",
         "references disagreeing when the truth was that the join found nothing. It reads ",
         "`.get(d)` now and counts the Nones apart, so the miss is named in the same sentence. ",
         "**It missed 0 of 17 the day it was removed**, which is the whole reason it needed ",
         "removing by reading: the default had never once been taken, so no run could have gone ",
         "wrong and shown it. Unexercised rather than safe -- #192's own distinction, and the ",
         "measurement is kept here because a pair that starts missing tomorrow makes this a ",
         "live defect again at a line that no longer looks like one."),
)


# Derived by this tool over `tools/*.py`, pinned here (#227). `defaults` is the group count and
# `default_sites` the site count; they differ because `check_sweep` reads `seen.get(mine, {})` on
# two lines. `escapes` is the residue the ONE hop does not follow, and every one of them today is
# a builtin -- so a growth in it is a second hop arriving, which is a finding.
#
# **130 -> 133 and 12 -> 15 with [#305](https://github.com/aseeber/PyFiji/issues/305), and
# `defaults` does not move.** All three new sites are `mechanism_reach.findings` reading
# `by_reading.get('guarded', {})` and `by_reading.get('partial', {})` at two more clauses -- the
# same two identities `MISSES` already rules, spelled again on new lines. So the ticket added
# three reads and no ruling, which is the one shape the gap between `default` and `defaults`
# exists to make visible: a site count rising while a group count holds means an existing hazard
# was *repeated*, not that a new one appeared. Both of the new clauses inherit the silence the
# two rulings describe, and the `partial` one's wording covers it exactly -- a miss makes the
# clause go quiet rather than fire.
# **133 -> 131 and 25 -> 23 with Batch AO (`batch/desktop-dx-tier2`, Wave 110)**: splitting
# `native_filedialog.check()` into `findings()` moved the two summary-print `env.get(...)` calls
# out of the checked seam into `check()`'s formatter (`env_map`), leaving every clause read intact.
READS = {
    "reads": 131,
    "index": 93,
    "branch": 23,
    "default": 15,
    "defaults": 11,
    "files": 22,
    "hops": 3,
    "escapes": 11,
}


# Pinned by #192, derived by this tool. `sites` is the shape; `groups` is the shape without line
# numbers; `accumulators` is the shape that is not the hazard. A count that MOVES is the finding
# in either direction -- a join that disappeared was either fixed or renamed, and the second one
# takes its resolution with it.
#
# 89 -> 90 with [#220](https://github.com/aseeber/PyFiji/issues/220), and this one moves every
# figure rather than only `sites`: `cause_bounds.report` keys on `cause` over a table no other
# join reads, so it is a new group, in a new file, resolving to a new asset.
POPULATION = {
    # Two tickets added a join between one reading of this dict and the next, and each of them
    # incremented from 89, so **neither branch's figures are the merged ones** and the resolution
    # is derived rather than chosen:
    #
    #   [#223](https://github.com/aseeber/PyFiji/issues/223) a second `{label: row}` over
    #     `command-effects.tsv` inside `static_writers.findings` -- the same table on the same key
    #     as a site already declared below, so it moves `sites` and nothing else;
    #   [#220](https://github.com/aseeber/PyFiji/issues/220) `cause_bounds.report` keying on
    #     `cause` over a table no other join reads -- a new group, in a new file, resolving to a
    #     new asset, so it moves every figure.
    #
    # Read off `python tools/join_keys.py` at the merge, not added up by hand.
    #
    # 91 -> 93 with [#204](https://github.com/aseeber/PyFiji/issues/204), two joins in
    # `outside_jvm` that price a sixth door: `empty_rulings` keys `empty-cells.tsv` by label so a
    # candidate row can be asked why its cell is empty, and `raise_trade` keys
    # `command-effects.tsv` by label so a crossing row can be tested for `excluded()`. Two new
    # groups, one new table (`empty-cells.tsv` was read here but never keyed), and `files` does
    # not move because both sit in a file that already had a join.
    # 93 -> 94 with [#307](https://github.com/aseeber/PyFiji/issues/307), and it moves every
    # figure but `accumulators` and `colliding` for #220's reason: `image_math_survey.read_env`
    # keys `image-math-env.tsv` on `key`, which is a new group, in a file that had no join, over
    # a table nothing else reads. The join exists because that reference grew a `--measure`
    # flag and a run that rewrites a committed asset has to be able to refuse to: `rows.threw`
    # and `prefs.loaded` are the two cells that say whether the measurement is committable.
    #
    # Read off `python tools/join_keys.py` after the flag landed, not added up by hand.
    # 94 -> 95 with [#328](https://github.com/aseeber/PyFiji/issues/328), and it moves the same
    # three figures as #307's line above and for the same reason, one `--measure` flag later:
    # `rank_filters_survey.read_env` keys `rank-filters-env.tsv` on `key`, a new group in a file
    # that had no join over a table nothing else reads. **Two tickets in a row have moved these
    # three by exactly one each, and both were a reference growing a flag** — which is what a
    # population pin is for: the shape is now predictable enough to say what the next one will
    # cost before it is written.
    #
    # Read off `python tools/join_keys.py` after the flag landed, not added up by hand.
    # 95 -> 96 with [#358](https://github.com/aseeber/PyFiji/issues/358), which is the same
    # five figures as #328's line above moving by exactly one each, one `--measure` flag
    # later: `contrast_enhancer_survey.read_env` keys `contrast-enhancer-env.tsv` on `key`,
    # a new group in a file that had no join over a table nothing else reads.
    #
    # **The prediction above held, and that is the reading.** #328's entry said the shape
    # was *"now predictable enough to say what the next one will cost before it is
    # written"*, and this is the next one: three tickets in a row, each a reference growing
    # a flag, each +1 on `sites`/`groups`/`files` and +1 on `measured`/`tables` when the env
    # table is new to the tree. So the pin has stopped being a ratchet against surprise here
    # and become a ratchet against a flag landing *without* its env table — which is the
    # failure it would now catch, and #307's was the last one it could not have predicted.
    #
    # 96 -> 97 with [#433](https://github.com/aseeber/PyFiji/issues/433), a **fourth**
    # consecutive ticket of the same shape: `shadows_survey.read_env` keys
    # `shadows-env.tsv` on `key`, a new group in a file that had no join over a table
    # nothing else reads, because that reference grew a `--measure` flag too. Four in a row
    # is past prediction and into habit, and the honest reading of the run is the one #358's
    # entry gave: this pin now catches a `--measure` flag that lands *without* an env table,
    # and nothing about a fourth confirmation makes the number itself more trustworthy than
    # `python tools/join_keys.py` reading it off the tree.
    #
    # 97 -> 98 with [#427](https://github.com/aseeber/PyFiji/issues/427), a **fifth**
    # consecutive ticket of the same shape: `filters_survey.read_env` keys
    # `filters-env.tsv` on `key`. Five in a row is no longer worth calling a prediction; the
    # entry worth reading is the `Keyed` below, which records the one thing this env table
    # does that the four before it did not — its `macro.options` cell is a **precondition of
    # the measurement** rather than a note about the JVM, because this reference has a
    # dialog inside `run` and every row of it was taken with that dialog suppressed.
    #
    # 98 -> 99 with [#426](https://github.com/aseeber/PyFiji/issues/426), a **sixth**
    # consecutive ticket of the same shape: `filler_survey.read_env` keys `filler-env.tsv`
    # on `key`. The `Keyed` below is where the one new thing is, and it is not the join —
    # it is `quoting=csv.QUOTE_NONE`, the first reader here that had to be told not to
    # rewrite the table it was handed. Six identical increments is worth saying plainly:
    # this pin is now a ratchet against a `--measure` flag landing with no env table, and
    # reading it off `python tools/join_keys.py` is still the only way to know the number.
    #
    # 99 -> 100 with [#413](https://github.com/aseeber/PyFiji/issues/413) and 100 -> 101 with
    # [#432](https://github.com/aseeber/PyFiji/issues/432), a **seventh** and an **eighth** of
    # the same shape: `convolver_survey.read_env` and `salt_and_pepper_survey.read_env`, each
    # keying its own `-env.tsv` on `key`. Eight consecutive increments by one is what a
    # convention looks like, and the only thing that would make the number here worth
    # trusting is reading it off the tool.
    #
    # 101 -> 102 with [#338](https://github.com/aseeber/PyFiji/issues/338), a **ninth** of the
    # same shape — `command_lister_survey.read_env` over `command-lister-env.tsv` — and the
    # first of the nine to move `accumulators` as well. That second move is the one worth
    # reading: `compare` tallies its rows per group with `counts.get(g, 0) + 1`, which
    # `_accumulates` sees as a counter rather than a join because the expression reads the
    # dict it writes. Eight tickets running, this pin has only ever moved on the join side;
    # a survey that starts counting something is the other way it can move, and the two
    # numbers are pinned separately so that one moving alone is legible.
    # #379 is the tenth and moves `sites`, `groups` and `files` by one each and
    # `accumulators` not at all: `scaler_survey.compare` tallies with three bare `+= 1`
    # counters over locals rather than with a `counts.get(g, 0) + 1`, so `_accumulates` has
    # nothing to see. Ten tickets running and the join side has moved on all ten.
    #
    # 103 -> 104 with [#392](https://github.com/aseeber/PyFiji/issues/392), an **eleventh**
    # of the same shape: `stack_statistics_survey.read_env` over `stack-statistics-env.tsv`,
    # keyed on `key`. `accumulators` moves too, for #338's reason rather than #379's —
    # `compare` tallies its groups with `counts.get(g, 0) + 1`, the expression that reads the
    # dict it writes — so this is the second ticket of the eleven to move both numbers, and
    # the pin being two numbers rather than one is what makes that legible.
    #
    # 104 -> 105 with [#366](https://github.com/aseeber/PyFiji/issues/366), a **twelfth** of
    # the same shape: `gaussian_blur_3d_survey.read_env` over `gaussian-blur-3d-env.tsv`,
    # keyed on `key`. `accumulators` moves with it -- `compare` tallies its groups with
    # `counts.get(row["group"], 0) + 1` -- so this is the **third** of the twelve to move
    # both, after #338 and #392, and the two numbers being separate pins is what lets that
    # be read off rather than argued.
    #
    # 105 -> 106 with [#431](https://github.com/aseeber/PyFiji/issues/431), a **thirteenth**:
    # `rotator_survey.read_env` over `rotator-env.tsv`, keyed on `key`. `accumulators` moves
    # with it for the same reason #366's did — `compare` tallies its groups with
    # `counts.get(row["group"], 0) + 1` — and this one adds a **second** accumulator in the
    # same function, `gated`, which counts the cells that survey has no driver for, per
    # group. (The gate was `GenericDialog.addSlider` until #545 built it; `_drive_row` is a
    # stub and the counter outlived the refusal.) So this is the first of the thirteen to
    # move `accumulators` by two, and the reason is that a survey which cannot answer part
    # of its own table has two tallies to keep rather than one.
    #
    # 106 -> 107 with [#411](https://github.com/aseeber/PyFiji/issues/411), a
    # **fourteenth**: `background_subtracter_survey.read_env` over
    # `background-subtracter-env.tsv`, keyed on `key`. `accumulators` moves with it for
    # #366's reason -- `compare` tallies its groups with `counts.get(row["group"], 0) + 1`
    # -- and by **one** where #431's moved it by two, because this survey's row does not
    # refuse and so has no second tally to keep. Fourteen consecutive increments of one
    # shape, and the only number worth trusting is the one the tool prints.
    # [#446](https://github.com/aseeber/PyFiji/issues/446)'s `transformer-env.tsv` is the
    # **fifteenth** consecutive `read_env`, and its `accumulators` increment is #411's
    # single rather than #431's double for the same reason: `compare` tallies its eight
    # groups with one `groups.get(...) + 1` and has no refusing row to keep a second count
    # of. The shape has now repeated so often that the only thing worth reading off this
    # comment is where to read the numbers instead, which is the tool.
    # 107 -> 110 with [#449](https://github.com/aseeber/PyFiji/issues/449), and it is the
    # first landing since this pin existed to move `sites` by **three** and `groups` by
    # **two**. `writer_survey.read_env` over `writer-env.tsv` is the sixteenth consecutive
    # `read_env`; the second group is `asked_by_case`, keyed on three columns of the
    # reference, and the third site is `compare` reading that same map. `accumulators`
    # moves by one for #411's reason rather than #431's — `compare` keeps one `counts`
    # tally — even though this survey's rows *do* refuse, because what the second tally
    # would have counted is printed straight off `agrees` instead.
    # 110 -> 111 with [#448](https://github.com/aseeber/PyFiji/issues/448), the
    # **seventeenth** consecutive `read_env` and the first whose `measure` reads the
    # reference *back* rather than only the env table: five of its rows are ij1 throwing on
    # purpose, so the gate is *no throw outside the two groups where a throw is the finding*
    # instead of `rows.threw == 0`. That reads `read_reference`, which already has a site of
    # its own, so `sites` moves by one and not by two. `accumulators` holds at 13 for the
    # first time on a `read_env` landing since #328: `compare` here tallies nothing per
    # group — it prints `agree`/`disagree`/`refused`/`excused` off four plain counters that
    # are not keyed by anything, which is what an accumulator is not.
    # 111 -> 112 with [#447](https://github.com/aseeber/PyFiji/issues/447), the
    # **eighteenth** consecutive `read_env`. `accumulators` moves by **two**, which has
    # happened once before (#431) and for a different reason: there the second counter was a
    # second tally over the same groups, and here it is a tally over a different *vocabulary*
    # — `translator_survey.compare` counts gated cells per group **and** per gate, because
    # this is the first survey in the tree with two gates. `rotator_survey`'s single `gated`
    # total could not have said that 488 of its cells wait on a scrollbar and 19 on
    # `Roi.setLocation(double,double)`; one number would have let either absence hide inside
    # the other's.
    # 112 -> 113 with [#428](https://github.com/aseeber/PyFiji/issues/428) and 113 -> 114 with
    # [#414](https://github.com/aseeber/PyFiji/issues/414), the **twentieth** consecutive
    # `read_env` and the tenth in a row of the plainest shape there is: one new survey, one
    # new env table, one site, one group, one file. `accumulators` holds at 15 for #448's
    # reason — `fft_filter_survey.compare` prints `agree`/`disagree`/`refused` off three
    # counters keyed by nothing, and the refusals it counts are forty rows of one pixel type.
    # [#368](https://github.com/aseeber/PyFiji/issues/368), the **twenty-first** consecutive
    # `read_env` and the eleventh in a row of the plainest shape. It is the first to move
    # `accumulators` since #448 held it, and by **two**: `grouped_z_project_survey.compare`
    # counts cells per group, gated cells per group and gated cells per *reason*, and the
    # third of those is a counter keyed on a refusal sentence rather than on a column — the
    # only one in this population whose key is prose. All three read the dict they write, so
    # a duplicate key is the whole point of them and the exclusion holds.
    # [#374](https://github.com/aseeber/PyFiji/issues/374), the **twenty-second** consecutive
    # `read_env` and the twelfth in a row of the plainest shape. It moves `accumulators` by
    # **two** for #368's reason and with one difference worth the line: `montage_survey.compare`
    # counts cells per group, gated cells per group and gated cells per *reason*, and the third
    # of those has the same prose key #368 introduced -- so what was *"the only one in this
    # population whose key is prose"* is now two, and both of them count the same thing, a cell
    # a row was not allowed to answer. A key that was a one-off is a convention at two.
    # [#386](https://github.com/aseeber/PyFiji/issues/386), the **twenty-fourth** consecutive
    # `read_env`, and it moves `accumulators` by **two** where every gated survey since #368
    # has -- from a survey with **no gate at all**. `slicer_survey.compare` keys a per-group
    # counter, a per-group gated counter and a per-*reason* one, and the second and third of
    # them count zero on every run because `ij1/slicer.py`'s one raise is behind a guard
    # `run:437-438` never lets a macro-driven click past. So the shape of the dict is what
    # this population counts and not what it holds: a counter that is written nowhere is
    # still a join, and the survey keeps both because a `compare` that could not report a
    # gate would be asserting its own result.
    # [#376](https://github.com/aseeber/PyFiji/issues/376), the **twenty-fifth** consecutive
    # `read_env`, and it moves `accumulators` by **two** the way every survey since #368 has —
    # from a survey whose two gated counters are the **only** ones in this population that
    # count a two-name reason. `projector_survey.compare` keys a per-group counter, a per-group
    # gated counter and a per-*reason* one, and the third holds two sentences at once: the
    # three-argument `IJ.run` and `HyperStackConverter.toHyperStack`, 36 cells each. #368's
    # entry called a prose key a one-off and #374's called it a convention at two; this is the
    # first time the prose key has had to tell two refusals apart rather than count one.
    # [#387](https://github.com/aseeber/PyFiji/issues/387), the **twenty-sixth** consecutive
    # `read_env` and the thirteenth in a row of the plainest shape: one new survey, one new env
    # table, one site, one group, one file. It is the **first since #368 not to move
    # `accumulators`**, and the reason is worth the line rather than the exception: every gated
    # survey since then has keyed a per-group counter and a per-*reason* one, and this
    # comparison has no gate to count — the table is one row per call and one column per
    # answer, so `compare` keeps a single `by_column` tally and nothing keyed on a refusal
    # sentence. A row whose port refuses nothing is a row with no prose key.
    # [#410](https://github.com/aseeber/PyFiji/issues/410), the **twenty-seventh**
    # consecutive `read_env` and the fourteenth in a row of the plainest shape: one new
    # survey, one new env table, one site, one group, one file. It holds `accumulators` at
    # 25 for #387's reason from the other side — `avi_writer_survey.compare` *does* have a
    # gate, twenty-three calls of it, and still keeps no counter keyed on the refusal,
    # because the gate there is an **assertion** rather than an excused cell: a gated row
    # either refuses as recorded or it is a failure, so there is nothing to tally per
    # reason. Every gated survey since #368 has kept a prose key; this is the first whose
    # gate makes one unnecessary.
    #
    # **#429 moves three of the four by one and holds `accumulators` at 25 for a third
    # reason**, which is worth the line because the first two were about gates: that survey
    # has **no** gate at all — the row's only absence is `ij.gui.Plot` and every number
    # below it is returned — so there is neither a per-group counter nor a per-reason one to
    # keep. #387 held it with a gate that was an assertion; #410 held it the same way; this
    # holds it by having nothing to excuse.
    #
    # **#408 moves the same three by one and holds `accumulators` at 25 for a fourth
    # reason**, and the fourth is not the third: that survey *does* have an excused
    # population — the three `env.float.*` bit patterns Java 8's `Float.toString` spells
    # differently from the shortest round-trip — but it is not an **accumulator**, because
    # nothing counts up as the comparison runs. `xy_coordinates_survey.FLOAT_RESIDUE` is a
    # dict written down in full, keyed by the bit pattern and carrying the reason, and
    # `float_check` fails on any disagreement *outside* it. So the excused set is a closed
    # literal rather than a running total, which is the shape this pin is for: a counter can
    # drift and a named table cannot.
    #
    # **#390 moves the same three by one and holds `accumulators` at 25 for a fifth reason**,
    # and the fifth is the plainest of the five: `stack_reducer_survey.compare` counts
    # disagreements by column into `per_column` and nothing else counts up, because nothing
    # in that table is excused. There is no residue dict to keep and no gated cell to tally
    # -- 572 of 572 agree -- so the counter a prose pin would have to watch does not exist.
    #
    # **#450 moves the same three by one and holds `accumulators` at 25 for a sixth reason**,
    # and this one is #408's fourth reason with a gate added rather than a new shape:
    # `xy_writer_survey` has *both* an excused population and a gated row — `D2S_RESIDUE`, one
    # value of eighteen, and `GATED`/`POLY_GATED`, one reference row and two env cells — and
    # all three are **closed literals with their reason beside them**, so `compare` counts
    # `gated` by arithmetic off `len(GATED)` and never accumulates one. The five reasons above
    # are *no gate*, *a gate that is an assertion*, *nothing to excuse*, *a residue that is a
    # literal* and *nothing counting up*; this is the first survey to hold the pin while
    # carrying two kinds of excuse at once, and it holds it because neither kind is a counter.
    #
    # **#430 moves the same three by one and holds `accumulators` at 25 for a seventh
    # reason**, and this one is the plainest of the seven: `roi_writer_survey` has a `GATED`
    # dict of two rows, and `compare` reports `gated` as `len(GATED) * len(GRADED)` —
    # arithmetic over two closed literals, computed once, incremented never. The six reasons
    # above are *no gate*, *a gate that is an assertion*, *nothing to excuse*, *a residue that
    # is a literal*, *nothing counting up* and *two kinds of excuse, neither a counter*; this
    # is the first where the excused figure is a **product** rather than a length, which is
    # worth one line because a product is the shape a reader is likeliest to mistake for a
    # tally.
    #
    # **#373 moves the same three by one and holds `accumulators` at 25 for an eighth
    # reason**, and it is the first of the eight where the excuse is **empty**:
    # `measurements_writer_survey.GATED` is `{}`, `compare` reports `len(GATED) * len(GRADED)`
    # as zero, and not one of the 35 cases is waiting on a mechanism. The seven reasons above
    # are *no gate*, *a gate that is an assertion*, *nothing to excuse*, *a residue that is a
    # literal*, *nothing counting up*, *two kinds of excuse neither a counter* and *a product
    # rather than a length*; this is the first where the dict exists, is read, is printed and
    # is empty — which is worth a line because an empty table is not evidence it will stay
    # empty, and a survey that had deleted the dict rather than emptying it would have put a
    # future gate outside the arithmetic instead of inside it. `live_refusals`' own paragraph
    # makes the same argument about `OPEN_SAMPLES_GAPS`.
    #
    # **#355 moves the same three by one and is the first landing since #409 to move
    # `accumulators`** — 25 -> 27, and by two rather than one. `compare` keys a per-group
    # counter *and* a per-group gated counter, and both are visible here where
    # `measurements_writer_survey`'s equivalent pair contributed one: the difference is that
    # this survey reads `row["group"]` in both, so the walk sees two sites keyed on the same
    # column rather than one keyed on a column and one keyed on a local. The eight reasons
    # above were all reasons the number **held**; this is the first entry that says out loud
    # what moves it, which is a shape and not a gate: *two counters keyed on a reference
    # column*. #409's +2 was a gate with three reasons and this one's `GATED` is empty, so
    # the two landings that moved this figure moved it for opposite causes.
    #
    # **#357 moves the same three by one and holds `accumulators` at 27**, which is the
    # first hold since #355 moved it — and the reason is the one #355's entry named from the
    # other side. That survey keys *two* counters on `row["group"]`, so the walk sees two
    # sites on one column; `composite_converter_survey.compare` keys **one**, `per_field` on
    # `row["field"]`, and reports `gated` off a bare `gated += 1` over a local, which is not
    # an accumulator. So a survey with a gate can move this figure by two or not at all, and
    # what decides it is whether the gate is tallied per key or counted in a local.
    #
    # **#367 moves the three by one and `accumulators` by two**, which is #355's shape
    # exactly and the first repeat of it: `grid_survey.compare` keys `counts` and `gated`
    # both on `row["group"]`, so the walk sees two sites on one column, and `reasons` is
    # keyed on a local sentence and is not one of them. Two landings have now moved this
    # figure and both moved it for the same cause, which is what the entry above said would
    # decide it — *whether the gate is tallied per key or counted in a local* — arriving as
    # a prediction that held rather than as a reading taken once.
    #
    # **#389 moves the three by one and `accumulators` by two a third time**, and it is the
    # first of the three whose `GATED` is *not* empty: `stack_plotter_survey.compare` gates
    # two whole groups, and it still keys `counts` and `gated` on `row["group"]` and tallies
    # `reasons` on a local sentence. So all three landings that moved this figure moved it
    # by the same two sites, and the presence or absence of a gate has now been shown, from
    # both sides, to decide nothing here — which retires the question #355's entry opened
    # and #357's answered halfway.
    #
    # **#445 moves the three by one and `accumulators` by two a fourth time, and its gate is
    # the first that is not keyed by group at all.** `stack_labeler_survey.compare` keys
    # `counts` and `gated` both on `row["group"]` — the two sites, the shape #355 named and
    # #367 and #389 repeated — and `reasons` is keyed on a local sentence and is not one of
    # them. What is new is *what the gate is made of*: 1,305 cells over four reasons, three
    # of which withhold **single fields** rather than whole groups, where #389 gated two
    # whole groups and #367 gated nothing. The figure moved by exactly the same two. So the
    # question #355's entry opened has now been answered from all three sides — empty,
    # whole-group and per-field — and the answer is unchanged: what decides this figure is
    # *whether the gate is tallied per key or counted in a local*, and nothing whatever about
    # how much is gated or at what granularity.
    #
    # **#369 moves the three by one and `accumulators` by nothing**, which is the first hold
    # on that figure since #357's and the first one whose cause is neither of the two the
    # entries above have been arguing between. `histogram_survey.compare` **does** have a
    # gate — 975 of 4,093 cells, over six reasons — and it tallies that gate in
    # `gated[reason] = gated.get(reason, 0) + 1`, keyed on a **local sentence** rather than
    # on any column of the reference, which `_accumulates` reads as a counter and the walk
    # does not count as a site at all. So the rule #389 retired stands unchanged and the
    # third possibility it had not seen is now on the record: a gate can be tallied per key,
    # counted in a local, *or* keyed on something that is not a key of the table — and only
    # the first of the three moves this figure.
    # **#378 moves four of these five and leaves `accumulators` where it found it**, which
    # no entry above has managed, and the reason is that it brings **two** env tables in one
    # file: `scale-bar-env.tsv` is this row's, and `glyph-ink-env.tsv` belongs to
    # `src/pyfiji/ij1/glyph_ink.txt` — a **run-time asset**, the second in this package after
    # `font_advances.txt`, whose env table says whether the per-character rows it ships can
    # still rebuild a string. Both readers live in `tools/scale_bar_survey.py`, so `files`
    # moves by one where `sites` and `groups` move by two.
    #
    # `accumulators` not moving is the finding, and it answers from a fourth side what
    # #355's entry first asked. `scale_bar_survey.compare` tallies its gate in a local
    # `dict` that no key reaches — the same shape `stack_labeler_survey` was read for above —
    # so a ticket can add two whole reference tables, 4,985 graded cells and a second run-time
    # asset and still move this figure by nothing at all. What decides it remains *whether the
    # gate is tallied per key*, and it is now known to be independent of how many tables a
    # landing brings as well as of how much those tables gate.
    # **#407 moves three of these four by one and `accumulators` by two**, which is the
    # shape #355 first asked about and #389 retired as a rule — and this one lands on the
    # side those entries said it would. `surface_plotter_survey.compare` keys `counts` and
    # `gated` on `row["group"]` and `reasons` on a local sentence; the first two are
    # `+= 1` tallies, so `_accumulates` claims them and the walk counts neither as a site.
    # The one site is `read_env` over `surface-plotter-env.tsv`, the **twenty-ninth**
    # consecutive `read_env` and the plainest shape there is: one new survey, one new env
    # table, one site, one group, one file.
    #
    # What is new is the *reason* the two accumulators exist rather than one, and it is
    # this row's own arithmetic: the gate is three whole cases out of fifteen and two
    # single fields, so `gated` has to be keyed the same way `counts` is or the per-group
    # line would report a group's cells without its exclusions. #445's entry above gated
    # three single fields and a whole group and moved this figure by the same two, so the
    # pair is now known to move together whenever a survey prints a per-group census with
    # a gate in it — whatever the gate is made of.
    # **#371 moves three of these four by one and `accumulators` by one**, which is a shape
    # none of the entries above has: every landing since #355 that moved that figure moved it
    # by **two**, because `compare` keyed a per-group counter *and* a per-group gated counter
    # on `row["group"]`. `lut_editor_survey.compare` keys **one** — `counts` — and has no
    # gate at all to key the second on, because the row is built and every one of its 427
    # cells is answered. So the rule #389 retired and #445 confirmed from three sides holds
    # here too and yields an odd increment for the first time: what decides this figure is
    # whether a gate is tallied per key, and a survey with **no** gate contributes the one
    # counter it does have.
    # **#375 moves three of these four by one and `accumulators` by nothing**, which is a
    # fifth side of the same question and the first where the survey *does* print a per-group
    # census with a gate in it and still contributes no accumulator. `#407`'s entry above says
    # the pair *"is now known to move together whenever a survey prints a per-group census
    # with a gate in it -- whatever the gate is made of"*; that sentence is **corrected here,
    # and the correction is about the spelling rather than about the census**.
    # `orthogonal_views_survey.compare` keys one `per_group` dict on `row["group"]` whose
    # value is a three-slot list and tallies `bucket[0] += 1`, so `_accumulates` -- which
    # reads `d[k] = d.get(k, 0) + 1` -- does not claim it and the walk does not see a
    # counter at all. Three counters, one key, zero accumulators.
    #
    # So the rule stands as #389 left it (*what decides it is whether a gate is tallied per
    # key*) with one word sharpened: **per key and recognisably**, because a counter reached
    # through an indexed list is keyed just as firmly and is invisible to this reading.
    # That is a limit of the instrument rather than of the rule, and it is written down here
    # rather than fixed, because widening `_accumulates` would move a figure whose whole
    # value is that every past increment was explained.
    # **#494 moves three of these four by one and `accumulators` by nothing**, which is the
    # entry above's shape a second time and for a second reason. There the survey printed a
    # per-group census through an indexed list, which `_accumulates` cannot see. Here
    # `plain_writers_survey.grade` really does write `per_column[column] =
    # per_column.get(column, 0) + 1` — the exact expression `_accumulates` claims — and it
    # still contributes nothing, because that counter is keyed on a **column name** and the
    # walk had already counted this tool's one `read_env` join. So the two figures can hold
    # while `sites`, `groups` and `files` each move by one, and the reason is the ordinary
    # one rather than a blind spot: a new file with one keyed read and one accumulator whose
    # identity is already in the set.
    # **#526 moves four of these by one**, and the one it does *not* move is the pair's own
    # blind spot read the other way round. `flatten_survey` is a new file whose only keyed
    # read is the `read_env` idiom thirty other surveys already use, so `sites`, `groups`
    # and `files` each gain one and `measured`/`tables` gain one with them — the `asset:`
    # resolution names a table nothing else reads. What stays flat is `accumulators`:
    # `_histogram`'s `counts[key] = counts.get(key, 0) + 1` is the exact expression
    # `_accumulates` claims, and it contributes nothing because the identity is already in
    # the set. Two entries above record that pair holding while the trio moved; this is the
    # first where `measured` and `tables` move **with** the trio and the pair still does
    # not, which separates the two readings that had always travelled together.
    # **#546 moves `sites`, `groups` and `measured` by one and leaves `files`, `tables` and
    # `accumulators` flat — the first entry here where `measured` and `tables` come apart.**
    # `writer_survey.diff_by_case` is a new keyed read in a file this population already
    # counts, over an asset it already counts, so `files` and `tables` cannot move; and
    # `accumulators` does not either, for the reason two entries above give twice — the
    # counter in `compare` is the one that was already there. `measured` moves because it
    # counts **joins this walk can re-derive**, not the assets they land in, and this is a
    # second measurable join over `writer-reference.tsv` rather than a second file.
    #
    # Every entry before this moved `files` with `sites` and `groups`, because every new join
    # had happened to arrive in a new file. This one separates the readings: the trio counts
    # **joins**, and a tool can gain one without gaining a module or a table.
    #
    # **#570 is a FIFTH reference growing a `--measure` flag, and it moves exactly what
    # #358's entry predicted a flag would**: `plot_survey.read_env` keys `plot-env.tsv` on
    # `key`, a new group in a file that had no join over a table nothing else reads, so the
    # trio goes +1 and `measured`/`tables` go +1 with it. That is the fourth consecutive
    # time the prediction has held and the first time it has held across a *gap* -- #433 was
    # the fourth flag and this is the fifth, with 137 tickets between them. A pin that can
    # still say what the next landing costs after a year of landings is one that has stopped
    # being about surprise, which is the reading #358's entry opened.
    #
    # **#578 is a SIXTH reference growing a `--measure` flag and the prediction holds a
    # fifth consecutive time**: `macro_survey.read_env` keys `macro-env.tsv` on `key`, a
    # new group in a file that had no join over a table nothing else reads, so the trio
    # goes +1 and `measured`/`tables` go +1 with it. `accumulators` is **flat for a sixth
    # time**, which is `#429`'s reason rather than `#410`'s: `compare` keeps four plain
    # counters and a `GATED` dict that is empty, so there is no per-group tally and no
    # per-reason one.
    #
    # The one thing this entry adds is what the env table is *for* here, because it is
    # the first in the population whose gate is about **the desktop** rather than about
    # the measurement. Every other `read_env` checks `rows.threw` and `prefs.loaded`;
    # this one additionally refuses unless `headless` is `true`, because
    # `ij.macro.Interpreter`'s error path ends in a modal dialog. So a join that exists to
    # let a measurement refuse itself is here also what stops a reference run putting a
    # window on somebody's screen.
    #
    # **#637 is a SEVENTH reference growing a `--measure` flag and the prediction holds a
    # sixth consecutive time**: `avi_reader_survey.read_env` keys `avi-reader-env.tsv` on
    # `key`, a new group in a file that had no join over a table nothing else reads, so the
    # trio goes +1 and `measured`/`tables` go +1 with it. `accumulators` is **flat for a
    # seventh time**, and for #429's reason again: `compare` keeps four plain counters and
    # no per-group tally.
    #
    # What this one adds is the inverse of #578's. That entry was the first whose env gate
    # was about the desktop -- it refuses unless `headless` is true. This one's oracle runs
    # on a JVM that is **not** headless and says so in the table, because what keeps it out
    # of the `desktop` bucket is not the JVM's mode but a choice of entry point:
    # `AVI_Reader.makeStack` reaches the same `exceptionMessage` as `run` and puts up no
    # dialog. So an env row that reads `headless false` is, here, part of the evidence that
    # the instrument is safe rather than a reason to refuse. `docs/wayfinder/fiji-locks.md`
    # has it as that bucket's eighth reason.
    #
    # **#643 is the first landing to add a `read_env` to a file that ALREADY HAD ONE**, and
    # it is why `files` is flat where `sites` and `groups` are not.
    # `avi_reader_survey.read_run_env` keys `avi-reader-run-env.tsv` on `key`, the
    # twenty-ninth consecutive `read_env` shape — but the tool is `avi_reader_survey`, whose
    # `read_env` has been in this population since #637, so the third figure of the trio
    # does not move. Twenty-eight landings in a row made `sites`, `groups` and `files` agree
    # by each adding a new survey; this one shows which of the three was carrying the
    # agreement. `accumulators` is **flat for an eighth time**, and for #429's reason an
    # eighth time: `compare_run` keeps four plain counters and no per-group tally, the same
    # four `compare` keeps beside it.
    "sites": 145,
    "groups": 120,
    "files": 78,
    "accumulators": 36,
    # `measured` and `tables` move with #328 too, where #307's flag left them alone: that
    # ticket's `image-math-env.tsv` was already a table this population counted, and
    # `rank-filters-env.tsv` is new to the tree. #358's `contrast-enhancer-env.tsv` is new
    # as well, so both move again — and so is #433's `shadows-env.tsv`, a fourth time, and
    # #427's `filters-env.tsv` a fifth. #432's `salt-and-pepper-env.tsv` is a sixth, and
    # #338's `command-lister-env.tsv` a seventh, #379's `scaler-env.tsv` an eighth, and
    # #392's `stack-statistics-env.tsv` a ninth, #366's `gaussian-blur-3d-env.tsv` a tenth,
    # #431's `rotator-env.tsv` an eleventh, #411's `background-subtracter-env.tsv` a
    # twelfth and #446's `transformer-env.tsv` the latest; every one of them moves these two
    # for the same reason: the table is new to the tree, so a `read_env` that resolves to it
    # is a join this population had not counted.
    #
    # **These two move only once the `Keyed` below resolves the join**, which is worth
    # writing down because it makes the order of a landing's edits observable: with the
    # site in the tree and no resolution for it, `sites`/`groups`/`files` move and these
    # two do not, and the tool prints `unclassified` beside them. Read them off
    # `python tools/join_keys.py`, after the resolution and not before.
    # **#449 moves these two by two, where every landing since #328 moved them by one.**
    # Both of its groups resolve to a committed asset and both assets are new to the tree —
    # `writer-env.tsv` the sixteenth consecutive `read_env`, and `writer-reference.tsv` the
    # first reference table any landing has keyed from a function that is not a `read_*`.
    # The paragraph above says these move only once the `Keyed` resolves the join, and this
    # one is the first chance to watch that happen twice on one commit.
    # **#448 moves them by one again**, back to the shape of the fifteen before #449:
    # `unsharp_mask_survey.read_env` resolves to `unsharp-mask-env.tsv`, an asset new to the
    # tree, and the survey's other two readers key on nothing — `read_reference` hands back
    # a list in the table's own order, as `convolver_survey`'s and `scaler_survey`'s do.
    # **#447 moves them by one**, the eighteenth of that shape: `translator-env.tsv` is new
    # and `translator_survey.read_reference` keys on nothing, for the same reason.
    # **#428 moves them by one**, the nineteenth: `fractal-box-count-env.tsv` is new and
    # `fractal_box_counter_survey.read_reference` keys on nothing, the same shape again.
    # **#414 moves them by one**, the twentieth: `fft-filter-env.tsv` is new and
    # `fft_filter_survey.read_reference` keys on nothing, the same shape a tenth time running.
    # **#368 moves them by one**, the twenty-first: `grouped-z-project-env.tsv` is new and
    # `grouped_z_project_survey.read_reference` keys on nothing, the same shape an eleventh
    # time running.
    # **#374 moves them by one**, the twenty-second: `montage-env.tsv` is new and
    # `montage_survey.read_reference` keys on nothing, the same shape a twelfth time running.
    # **#409 moves them by one**, the twenty-third: `z-axis-profile-env.tsv` is new and
    # `z_axis_profiler_survey.read_reference` keys on nothing, the same shape a thirteenth time
    # running. `accumulators` moves by **two** rather than one, which since #374 is the shape a
    # survey with a gate has: `compare` keys a per-group counter and a per-*reason* one, and
    # this row has three reasons where #374 had one -- `ResultsTable.setDefaultHeadings`,
    # `ij.gui.ProfilePlot` and the cTable, in the order a click meets them.
    # **#386 moves them by one**, the twenty-fourth: `reslice-env.tsv` is new and
    # `slicer_survey.read_reference` keys on nothing, the same shape a fourteenth time running.
    # **#376 moves them by one**, the twenty-fifth: `projector-env.tsv` is new and
    # `projector_survey.read_reference` keys on nothing, the same shape a fifteenth time
    # running.
    # **#387 moves them by one**, the twenty-sixth: `stack-combiner-env.tsv` is new and
    # `stack_combiner_survey.read_reference` keys on nothing, the same shape a sixteenth time
    # running.
    # **#410 moves them by one**, the twenty-seventh: `avi-writer-env.tsv` is new and
    # `avi_writer_survey.read_reference` keys on nothing, the same shape a seventeenth time
    # running.
    # **#429 moves them by one**, the twenty-eighth: `line-graph-env.tsv` is new and
    # `line_graph_survey.read_reference` keys on nothing, the same shape an eighteenth time
    # running.
    # **#408 moves them by one**, the twenty-ninth: `xy-coordinates-env.tsv` is new and
    # `xy_coordinates_survey.read_reference` keys on nothing, the same shape a nineteenth
    # time running.
    # **#390 moves them by one**, the thirtieth: `stack-reducer-env.tsv` is new and
    # `stack_reducer_survey.read_reference` keys on nothing, the same shape a twentieth time
    # running.
    # **#450 moves them by one**, the thirty-first: `xy-writer-env.tsv` is new and
    # `xy_writer_survey.read_reference` keys on nothing, the same shape a twenty-first time
    # running.
    # **#430 moves them by one**, the thirty-second: `roi-writer-env.tsv` is new and
    # `roi_writer_survey.read_reference` keys on nothing, the same shape a twenty-second time
    # running.
    # **#373 moves them by one**, the thirty-third: `measurements-writer-env.tsv` is new and
    # `measurements_writer_survey.read_reference` keys on nothing, the same shape a
    # twenty-third time running.
    # **#355 moves them by one**, the thirty-fourth: `circular-roi-maker-env.tsv` is new and
    # `circular_roi_maker_survey.read_reference` keys on nothing, the same shape a
    # twenty-fourth time running.
    # **#357 moves them by one**, the thirty-fifth: `composite-converter-env.tsv` is new and
    # `composite_converter_survey.read_reference` keys on nothing, the same shape a
    # twenty-fifth time running.
    # **#367 moves them by one**, the thirty-sixth: `grid-env.tsv` is new and
    # `grid_survey.read_reference` keys on nothing, the same shape a twenty-sixth time
    # running.
    # **#389 moves them by one**, the thirty-seventh: `stack-plotter-env.tsv` is new and
    # `stack_plotter_survey.read_reference` keys on nothing, the same shape a twenty-seventh
    # time running.
    # **#445 moves them by one**, the thirty-eighth: `stack-labeler-env.tsv` is new and
    # `stack_labeler_survey.read_reference` keys on nothing, the same shape a twenty-eighth
    # time running.
    # **#369 moves them by one**, the thirty-ninth: `histogram-env.tsv` is new and
    # `histogram_survey.read_reference` keys on nothing, the same shape a twenty-ninth time
    # running.
    # **#378 moves them by two**, the fortieth and forty-first, and it is the first landing
    # to move this pair by anything but one: `scale-bar-env.tsv` and `glyph-ink-env.tsv` are
    # both new to the tree and `scale_bar_survey` reads both, so one survey answers for two
    # tables. Each still keys on nothing, the same shape a thirtieth time running — the
    # shape is what has been constant here, not the increment, and this is the landing that
    # separates the two.
    # **#407 moves them by one**, the forty-second, and the reference it brings keys on
    # nothing the same way a thirty-first time running: `surface_plotter_survey.
    # read_reference` is a bare `list(csv.DictReader(...))`, because the join back to a
    # case is `(group, specimen, roi, case, field)` and the comparison walks the rows in
    # file order rather than looking any of them up.
    # **#371 moves them by one**, the forty-third, and the reference it brings keys on
    # nothing the same way a thirty-second time running: `lut_editor_survey.read_reference`
    # is a bare `list(csv.DictReader(...))`, because `port_answer` dispatches on
    # `(group, case, field)` as it walks and looks nothing up.
    # **#375 moves them by one**, the forty-fourth, and it is the first of the run whose
    # reference reader is *not* the reason: `orthogonal_views_survey.read_reference` is a
    # bare `list(csv.DictReader(...))` like its thirty-two predecessors, but `compare` then
    # **does** key it — `keyed.setdefault((group, specimen, arm, point, slice), [])` — so
    # that one call to PyFiji answers a whole case's worth of fields. The walk reads that as
    # a grouping rather than as a lookup, which is the honest reading: nothing is ever
    # fetched by key, the dict only decides how many times the port is driven.
    # **#494 moves them by one, the forty-fifth — and it brings *two* new tables.**
    # `plain-writers-env.tsv` is counted and `plain-writers-reference.tsv` is not, and the
    # difference is the whole of what this population measures: `plain_writers_survey.
    # read_env` builds `{row["key"]: row["value"]}` and `grade` fetches out of it, so it is a
    # join; `read_reference` is a bare `list(csv.DictReader(...))` — the thirty-third time
    # running — and `compare` walks its 62 rows in file order, driving PyFiji once per row
    # and looking nothing up. A committed table is not a join until something reaches into
    # it by key, which is the distinction the entry above sharpened from the other side and
    # this is the first entry where the two tables of **one survey** land on opposite sides
    # of it.
    # **#578 moves them by one, over `macro-env.tsv`** — and its sibling
    # `macro-reference.tsv` is **not** counted, for #494's reason exactly: `read_env`
    # builds `{row["key"]: row["value"]}` and `measure` fetches `headless`,
    # `rows.threw`, `prefs.before` and `prefs.after` out of it, so it is a join;
    # `reference_cases` builds `{(group, case): {field: value}}` and every reader walks
    # the whole dict rather than reaching into it, which the walk reads as a grouping.
    # Two tables, one survey, opposite sides of the line — the second time that has
    # happened and the first where the grouping is two levels deep.
    # **#643 moves them by one, over `avi-reader-run-env.tsv`** — and its sibling
    # `avi-reader-run.tsv` is **not** counted, which is #494's and #578's distinction a
    # third time and the first time it has landed in a survey that was already on **both**
    # sides of it. `avi_reader_survey` now holds four readers of four committed tables:
    # `read_env` and `read_run_env` build `{key: value}` and their gates fetch out of them,
    # so both are joins; `read_reference` and `read_run_reference` hand back a list in the
    # table's own order and their comparisons walk it row by row, driving PyFiji once per
    # row. Four tables, one survey, two on each side — so the line this population draws is
    # about what a *reader* does and not about which table it reads.
    "measured": 115,
    "tables": 114,
    "colliding": 1,
}

KEYED = (
    # [#411](https://github.com/aseeber/PyFiji/issues/411)'s, and the **first `read_env`
    # whose `prefs.keysAfter` cell is a claim about the measurement rather than about the
    # desktop**. Every env table here records it as *nothing of this machine was read*;
    # `BackgroundSubtracter.showDialog:119` is `Prefs.set("bs.background", ...)` on the
    # arm where a `GenericDialog` also shows a window, so a zero here is additionally the
    # witness that all seventy-seven `row` cases ran under macro options and none of them
    # put a dialog on somebody's screen.
    Keyed('background_subtracter_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:background-subtracter-env.tsv'),
    # [#526](https://github.com/aseeber/PyFiji/issues/526)'s, and the **first `read_env`
    # whose post-conditions are about a `java.awt.Component` rather than about a dialog**.
    # `ImageCanvas` extends `Canvas`, so `tools/flatten_reference.js` constructs eighty of
    # them; `windows.open` is checked for the same reason `circular_roi_maker_survey` checks
    # it — a peer is one missing statement away — and `prefs.loaded` is **not**, because this
    # oracle names no class on #89's list of preference-loading initialisers.
    Keyed('flatten_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:flatten-env.tsv'),
    # [#578](https://github.com/aseeber/PyFiji/issues/578)'s, and the **first `read_env`
    # whose gate is about the desktop rather than about the measurement**. The usual two
    # cells are here — `rows.threw` and the `prefs` pair, read as *exactly one key
    # arrived* because `ImageMath.applyMacro:257` writes one — and the third is
    # `headless`, because `ij.macro.Interpreter.error:1410-1429` shows a modal
    # `GenericDialog` before it throws. `tools/macro_reference.js` sets
    # `java.awt.headless` before the first AWT class loads and this table is where it says
    # whether the JVM agreed.
    Keyed('macro_survey', 'read_env', ('key',),
          'read_tsv(ENV)', '', 'asset:macro-env.tsv'),
    Keyed('cause_bounds', 'report', ('cause',), 'rows', '', 'asset:cause-bounds.tsv'),
    Keyed('cell_reproducibility', 'read', ('label',), "csv.DictReader(handle, delimiter='\\t')",
          '', 'asset:command-effects.a.tsv'),
    Keyed('check_sweep', 'findings', ('tool',), 'rows', '', 'run',
          "the sweep's own live output, not committed -- and unique by construction: one ",
          "row per path out of `population()`, which is a sorted glob. A committed table ",
          "here would be the staleness that instrument exists to prevent (#196)"),
    Keyed('command_survey', 'backlog_rows', ('path',), 'leaves()', '', 'leaves'),
    Keyed('command_survey', 'pane_tier', ('label',), 'ij1', '', 'leaves|ij1kind',
          "kept: `iface_of` asks what a command's interface is, and a command has one ",
          'however many paths it sits at'),
    Keyed('command_survey', 'pane_tier', ('label',), 'rows', '', 'asset:command-effects.tsv'),
    Keyed('command_survey', 'popup_at_path', ('path',), "read_tsv('roi-popup.tsv')",
          "r['kind'] not in STRUCTURAL", 'asset:roi-popup.tsv|nonstructural'),
    # [#358](https://github.com/aseeber/PyFiji/issues/358)'s reference is #328's shape a
    # fourth time, and one cell of the env table decides more here than in any of the three:
    # `analyzer.measurements`. `ij.plugin.filter.Analyzer`'s field initialiser is
    # `Prefs.getInt("measurements", AREA+MEAN+MIN_MAX)` (`Analyzer.java:40`) and its `LIMIT`
    # bit is what makes all three `StackStatistics` methods restrict themselves to a
    # threshold, so a JVM that had loaded `IJ_Prefs.txt` would have measured the team's
    # measurement word into every `stackstats` row. `prefs.loaded` and `rows.threw` are the
    # two `measure` refuses on; this third one is joined to PyFiji's own default by
    # `tests/test_contrast_enhancer.py` rather than only recorded.
    Keyed('contrast_enhancer_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:contrast-enhancer-env.tsv'),
    Keyed('convert32_survey', 'read_env', ('key',), "csv.DictReader(fh, delimiter='\\t')", '',
          'asset:convert32-env.tsv'),
    Keyed('dialogpos_survey', 'pane_residual', ('case', 'what'),
          "read_tsv('stackwin-geometry.tsv')", '', 'asset:stackwin-geometry.tsv'),
    Keyed('empty_cells', 'check', ('label',), '_read_tsv(EFFECTS)', '',
          'asset:command-effects.tsv'),
    Keyed('empty_cells', 'popup_join', ('label',), '_read_tsv(path)', "r['kind'] == 'item'",
          'asset:roi-popup.tsv|item'),
    # [#427](https://github.com/aseeber/PyFiji/issues/427)'s is the same shape a fifth time,
    # and one cell of its env table is load-bearing in a way none of the four before it
    # was: `macro.options`. Every other reference here installs an options string around one
    # group; this one has it in force from the first row to the last, because
    # `ij.plugin.filter.Filters` builds a `GenericDialog` inside `run` and a run without the
    # string would have shown it. So `filters-env.tsv`'s `macro.options` is not provenance —
    # it is the precondition every `noise` row in the table was measured under, and
    # `filters_survey.MACRO_OPTIONS` reproduces it character for character, trailing space
    # included.
    Keyed('filters_survey', 'read_env', ('key',), "csv.DictReader(fh, delimiter='\\t')", '',
          'asset:filters-env.tsv'),
    # [#366](https://github.com/aseeber/PyFiji/issues/366)'s is the **eighth** consecutive
    # ticket of this shape, and what it adds is a key no other env table has had a use for:
    # `thread`. `scaler_survey`'s entry above explains why an oracle that drives a
    # `GenericDialog` under macro options has to rename its thread -- `Macro.getOptions`
    # gates on the name (`Macro.java:86-95`) -- and this is the first table where the same
    # claim is also a claim about two *other* groups, because `row` and `composite` reach
    # `showDialog` through `run("")` rather than by reflection. `rows.raised` is the other
    # cell only this one carries: an out-of-bounds `getVoxels` throws on purpose, so the
    # `rows.threw` gate every one of the eight reads would have refused a usable table
    # without a second counter to send the predicted throws to.
    Keyed('gaussian_blur_3d_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:gaussian-blur-3d-env.tsv'),
    # [#431](https://github.com/aseeber/PyFiji/issues/431)'s, and the **first `read_env`
    # whose table carries a claim about the JVM rather than about ij1**: alongside the
    # `prefs.*` and `rows.*` cells every one of these has, `rotator-env.tsv` records
    # `headless`, because the `slider` group constructs a real `GenericDialog` and a run
    # that had been headless would have measured a different `addSlider` (the
    # `addNumericField` arm) without saying so.
    Keyed('rotator_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:rotator-env.tsv'),
    # [#426](https://github.com/aseeber/PyFiji/issues/426)'s is the sixth of this shape and
    # the **first whose reader differs from the other five**: `quoting=csv.QUOTE_NONE`.
    # Every `read_env`/`read_reference` above takes `csv.DictReader`'s default `quotechar`
    # of `"`, and every oracle writes cells that `cell()` has stripped of tabs and newlines
    # and of nothing else — so a cell that *starts* with a double quote is silently unquoted
    # on the way back in. `Filler.clearOutside:212` is `IJ.error("\\"Clear Outside\\" does
    # not work with line selections.")`, quotes and all, and the first run of that survey
    # reported eight disagreements where PyFiji had the string exactly right and the reader
    # had eaten ij1's first and last characters. The key is `key` either way, which is why
    # this is a note on the entry rather than a different entry: what moved is not the join,
    # it is whether the table survives being read.
    Keyed('filler_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t', quoting=csv.QUOTE_NONE)", '',
          'asset:filler-env.tsv'),
    # [#413](https://github.com/aseeber/PyFiji/issues/413)'s is the **seventh** consecutive
    # ticket of this shape, and the one thing it adds is about the *other* reader in the same
    # file. `convolver_survey.read_env` is the five-argument `DictReader` again, back off
    # #426's `QUOTE_NONE` because this oracle's two error messages carry no double quote —
    # `decodeKernel:126` and `:132` are plain sentences with a newline in the middle, and the
    # newline is scrubbed by `cell()` at both ends.
    #
    # What is worth the entry is that `read_reference` beside it keys on **nothing**, and it
    # has to: `convolver-reference.tsv` has 235 rows and no unique column or tuple of columns
    # among them, because the `scale` group's thirteen rows share `specimen`, `state` and
    # `roi` as `-` and differ only in `kernel`, while the `guard` group's four differ only in
    # `specimen` and `kernel`. So the table is keyed by *position* and `--compare` iterates
    # it in order rather than joining on it. This tool counts the `read_env` join and is
    # right not to count the other, and that is the distinction the pin above would hide if
    # nobody wrote it down: an unkeyed reader of a committed table is not an unresolved join,
    # it is a table that was never a map.
    Keyed('convolver_survey', 'read_env', ('key',), "csv.DictReader(fh, delimiter='\\t')",
          '', 'asset:convolver-env.tsv'),
    # [#432](https://github.com/aseeber/PyFiji/issues/432)'s is the **eighth** consecutive
    # ticket of this shape, and what it adds is about the *other* cell every one of the seven
    # before it refused on. `measure` has read `rows.threw` and required **0** since #307;
    # here nine rows of the table are refusals ij1 makes — six `IllegalArgumentException`s
    # from `Random.nextInt(0)` and three `ClassCastException`s from `(byte[])ip.getPixels()`
    # — so `rows.threw == 0` would have refused a correct reference. The check is
    # `salt_and_pepper_survey.EXPECTED_THREW_GROUPS` instead: a `THREW` inside the three
    # groups whose finding *is* a refusal is the measurement, and one anywhere else is the
    # oracle having broken. Same env table, same key, and a cell that stopped being a
    # yes-or-no and became a question about *where*.
    #
    # `read_reference` beside it keys on nothing, as `convolver_survey`'s does and for a
    # softer reason: the seven-column tuple would be unique, and `--compare` iterates the
    # table in order anyway because every row is answered by driving PyFiji rather than by
    # being looked up. An unkeyed reader of a committed table is not an unresolved join.
    Keyed('salt_and_pepper_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:salt-and-pepper-env.tsv'),
    # [#338](https://github.com/aseeber/PyFiji/issues/338)'s is the **ninth**, and its env
    # table is read for a cell none of the eight before it had: `menus.loaded`, which says
    # the oracle never initialised `ij.Menus` and therefore never read this install's
    # shortcut tables. `prefs.loaded` is the #89 check every one of them makes; this one adds
    # a second negative about a *different* piece of ambient state, and `measure` refuses the
    # reference on either. `install_tables` beside it reads `command-inventory-keys.tsv` and
    # is keyed on `code` rather than joined — the two tables it splits that file into are the
    # two `Menus` maps, and a `Hashtable` cannot hold two labels at one code either.
    Keyed('command_lister_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:command-lister-env.tsv'),
    Keyed('image_census', 'envs', ('what',), "_read(f'image-census-env.{k}.tsv')", '',
          'asset:image-census-env.*.tsv'),
    Keyed('image_census', 'findings', ('label',), "T[f'armed.{spec}']", '',
          'asset:image-census.armed.*.tsv'),
    Keyed('image_census', 'findings', ('label',), "T[f'pristine.{spec}']", '',
          'asset:image-census.pristine.*.tsv'),
    # [#307](https://github.com/aseeber/PyFiji/issues/307) gave this reference a `--measure`
    # flag, and `measure` has to read back the env table it just wrote to decide whether the
    # run is committable — `rows.threw` and `prefs.loaded`. Same shape as `convert32_survey`'s
    # entry above, down to the reader: one committed two-column table, keyed on `key`.
    Keyed('image_math_survey', 'read_env', ('key',), "csv.DictReader(fh, delimiter='\\t')", '',
          'asset:image-math-env.tsv'),
    Keyed('import_survey', 'pane_labels', ('link',), "read_tsv('import-labels.tsv')", '',
          'asset:import-labels.tsv'),
    Keyed('import_survey', 'pane_menu', ('label',), 'ij1_rows', '',
          'asset:import-menu.tsv|propsvalue'),
    Keyed('import_survey', 'pane_sequence', ('case',), "read_tsv('import-sequence.tsv')", '',
          'asset:import-sequence.tsv'),
    Keyed('interlaunch', 'cache_is_terminal', ('when',), 'rows', '', 'asset:samples-cache.tsv'),
    Keyed('interlaunch', 'env', ('what',), "csv.DictReader(fh, delimiter='\\t')", '',
          'asset:command-effects-env.?.tsv'),
    Keyed('macro_fork', 'load_arms', ('case',), '_read_tsv(path)',
          "not r['case'].startswith('#')", 'asset:macro-fork-arms.tsv|noncomment'),
    Keyed('mechanism_reach', 'findings', ('label',), 'population', '', 'asset:command-effects.tsv'),
    Keyed('mechanism_reach', 'findings', ('reading', 'mechanism'), 'calibration', '',
          'asset:mechanism-reach.tsv'),
    Keyed('mechanism_reach', 'report', ('mechanism', 'reading'), 'calibration', '',
          'asset:mechanism-reach.tsv'),
    Keyed('menu_census', 'by_pos', ('pos',), 'rows', '', 'asset:menu-census.??.?.tsv'),
    Keyed('menu_census', 'envs', ('what',), "read(f'menu-census-env.{k}.tsv')", '',
          'asset:menu-census-env.*.tsv'),
    Keyed('menupopup', 'clicked_park_verdict', ('menu',), 'controls', '',
          'asset:menubar-fiji-dropdown-clicked-park.tsv|message@park'),
    Keyed('menupopup', 'drive_fiji_dropdowns', ('menu',), 'rows', "r['popup']", 'line',
          'unique only because the comprehension runs BEFORE two rows.extend calls; 2 ',
          'keys collide among the rows those add, in the table this round writes'),
    Keyed('menupopup', 'report_origin', ('case',), 'reader', '', 'asset:menupopup-origin.tsv'),
    Keyed('native_filedialog', 'findings', ('case',), 'parsed[1]', '', 'asset:open-dialog-arm.tsv'),
    Keyed('native_filedialog', 'findings', ('key',), 'parsed[1]', '', 'asset:open-dialog-env.tsv'),
    Keyed('new_image_survey', 'read_env', ('key',), "csv.DictReader(fh, delimiter='\\t')", '',
          'asset:new-image-env.tsv'),
    Keyed('options_census', '_rows', ('label',), "T[f'{arm}.{spec}']", '',
          'asset:options-census.*.tsv'),
    Keyed('options_census', 'envs', ('what',), "_read(f'options-census-env.{k}.tsv')", '',
          'asset:options-census-env.*.tsv'),
    Keyed('options_census', 'findings', ('label',), "T[f'armed.{spec}']", '',
          'asset:options-census.armed.*.tsv'),
    Keyed('options_census', 'findings', ('label',), "T[f'pristine.{spec}']", '',
          'asset:options-census.pristine.*.tsv'),
    Keyed('outside_jvm', 'findings', ('label',), 'effects()', '', 'asset:command-effects.tsv'),
    Keyed('outside_jvm', 'empty_rulings', ('label',), '_read_tsv(path)', '',
          'asset:empty-cells.tsv'),
    Keyed('outside_jvm', 'raise_trade', ('label',), 'rows', '', 'asset:command-effects.tsv'),
    # [#375](https://github.com/aseeber/PyFiji/issues/375)'s, and the **first `read_env`
    # whose table carries a cell the oracle deliberately *set* and had to put back**.
    # `orthogonal-views-env.tsv` records `ij.macroRunning` before and after the sweep,
    # because `tools/orthogonal_views_reference.js` sets that private static true for its
    # length so `ImagePlus.show:496` takes ij1's own no-window arm rather than opening
    # sixty-four windows on somebody's desktop. Every other entry in this table reports
    # ambient state it only read; these two cells are the one place an oracle here reports a
    # state it caused, and `--measure` refuses the reference when the pair disagrees.
    #
    # `windows.open` is the cell that makes the claim checkable from the other side, and it
    # is why the pair is provenance rather than a note: a run that had opened a window would
    # have a non-zero count there whatever it says about the static.
    Keyed('orthogonal_views_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:orthogonal-views-env.tsv'),
    Keyed('pfr_survey', 'compare', ('group', 'case'), 'rows(REFERENCE)', '',
          'asset:pfr-reference.tsv'),
    Keyed('pfr_survey', 'measurer', ('case',), 'rows(REFERENCE)', "r['group'] == 'advance'",
          'asset:pfr-reference.tsv|advance'),
    Keyed('qt_origins', 'check', ('why', 'key'), 'read()', '', 'asset:qt-menu-origins.tsv'),
    Keyed('qt_origins', 'predict', ('key',), 'subjects', '', 'live',
          "built from PyFiji's own QMenus, keyed on the index path the model assigns ",
          'and never on a label -- the rule, applied'),
    # [#328](https://github.com/aseeber/PyFiji/issues/328)'s reference has a `--measure` flag
    # for the reason #307's does, and `measure` reads back the env table it has just written to
    # decide whether the run is committable. Two cells decide it and both are this class's:
    # `rows.threw`, and `prefs.loaded` — which matters more here than anywhere, because
    # `RankFilters` reads *two* preferences at field-initialisation time and a JVM that had
    # loaded `IJ_Prefs.txt` would have measured this machine's thread count and background
    # polarity into every digest. Third instance of `convert32_survey`'s shape.
    Keyed('rank_filters_survey', 'read_env', ('key',), "csv.DictReader(fh, delimiter='\\t')",
          '', 'asset:rank-filters-env.tsv'),
    Keyed('recorded_defaults', 'check', ('label',), 'mfk.load()', '', 'asset:macro-fork.tsv'),
    Keyed('recorded_defaults', 'effects_by_label', ('label',), '_read_tsv(path)', '',
          'asset:command-effects.tsv'),
    Keyed('roi_bounds_survey', 'pane_overlay', ('label',), 'cs.effects()', '',
          'asset:command-effects.tsv'),
    Keyed('sampled_cells', '_read', ('label',), "csv.DictReader(handle, delimiter='\\t')", '',
          'asset:command-effects.tsv'),
    # [#378](https://github.com/aseeber/PyFiji/issues/378) is the first ticket here to bring
    # **two** env tables, and the reason they are two functions is this tool. One reader with
    # a `path` argument keys over `read_tsv(path)`, an expression that names no table, so the
    # join would have arrived unclassifiable — which is exactly the report it produced before
    # the split. The two tables are not interchangeable either: `scale-bar-env.tsv` is this
    # row's and `glyph-ink-env.tsv` belongs to a **run-time asset**
    # (`src/pyfiji/ij1/glyph_ink.txt`) that outlives the row, and its `decompose.failed` cell
    # is what says the shipped per-character table can still rebuild a string.
    # [#570](https://github.com/aseeber/PyFiji/issues/570)'s, and it is the first `read_env`
    # in this table whose env witness is about a **flag on a third class**:
    # `plot-env.tsv`'s `defaultFontSize` is what says the 112 reference plots were drawn at
    # the size `command-effects.tsv:357` draws at, and `guiScale` is ADR 0001's pin read back
    # off the JVM the measurement ran in. `prefs.loaded` is the usual #89 witness and
    # `rows.threw` the usual committability one.
    Keyed('plot_survey', 'read_env', ('key',), 'read_tsv(ENV)', '',
          'asset:plot-env.tsv'),
    Keyed('scale_bar_survey', 'read_env', ('key',), 'read_tsv(ENV)', '',
          'asset:scale-bar-env.tsv'),
    Keyed('scale_bar_survey', 'read_ink_env', ('key',), 'read_tsv(INK_ENV)', '',
          'asset:glyph-ink-env.tsv'),
    Keyed('sampled_cells', 'census', ('label',), 'census_mod.load()', "e['reproduces'] == 'no'",
          'asset:cell-reproducibility.tsv|unreproduced'),
    # [#379](https://github.com/aseeber/PyFiji/issues/379)'s is the **tenth** consecutive
    # ticket of this shape, and what it adds is the cell that made the check *stricter* than
    # `prefs.loaded` could be. #426 had already replaced the size test with a key-set test —
    # `ij.gui.PointRoi`'s static initialiser writes two keys into `ijPrefs` without reading
    # the file, so a non-empty table is not a loaded one — and this env table carries
    # `prefs.foreign` as the difference, with `compare` refusing outright when it is not `-`.
    # The key that is only this one's is `thread.name`: `Macro.getOptions` gates on the
    # thread's name (`Macro.java:86-95`), so an oracle that drives a `GenericDialog` under
    # macro options without renaming its thread blocks inside a real modal `setVisible(true)`
    # until it is killed. Recording the name is how the committed table says the run took the
    # suppressed arm rather than the one that puts a window on somebody's desktop — a lock
    # claim, like `shadows_survey`'s `ij.instance` above, and for a sharper reason.
    #
    # `read_reference` beside it keys on nothing, as `convolver_survey`'s and
    # `salt_and_pepper_survey`'s do: 420 rows answered by driving PyFiji in the table's own
    # order, so it is a list and never a map.
    Keyed('scaler_survey', 'read_env', ('key',), "csv.DictReader(fh, delimiter='\\t')", '',
          'asset:scaler-env.tsv'),
    Keyed('settle_and_sweep', 'env', ('key',), '_read(ENV)', '',
          'asset:settle-and-sweep-env.tsv'),
    # Fourth instance of `convert32_survey`'s shape, and the fourth consecutive ticket to
    # land it: a reference grows a `--measure` flag and `measure` has to decide whether the
    # run is committable before `--compare` diffs anything against it. `rows.threw` and
    # `prefs.loaded` are the two cells every one of the four reads. The cell that is only
    # this one's is `ij.instance` — whether `IJ.getInstance()` was null — because that is
    # what turns `IJ.error` into a `System.out.println` instead of a modal dialog
    # (`IJ.java:805`, `:816-817`), and it is the entire reason `Shadows Demo`'s refusal
    # could be measured rather than transcribed. A run in a JVM that *had* an ImageJ
    # instance would have put a window on somebody's screen, so this key is a lock claim as
    # well as a provenance one.
    Keyed('shadows_survey', 'read_env', ('key',), "csv.DictReader(fh, delimiter='\\t')", '',
          'asset:shadows-env.tsv'),
    Keyed('smfret_reference', 'compare', ('key',), "_tsv(OUT / 'traces-header.tsv')", '',
          'asset:smfret-reference/traces-header.tsv'),
    Keyed('smfret_reference', 'compare', ('suffix',), "_tsv(OUT / 'output-manifest.tsv')", '',
          'asset:smfret-reference/output-manifest.tsv'),
    Keyed('stack_statistics_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:stack-statistics-env.tsv'),
    Keyed('stackwindow_survey', 'geometry', ('case', 'what'), 'rows', '',
          'asset:stackwin-geometry.tsv'),
    Keyed('static_writers', 'arm_report', ('label',), 'rows()', '', 'asset:command-effects.tsv'),
    Keyed('static_writers', 'env', ('what',), "csv.DictReader(handle, delimiter='\\t')", '',
          'asset:command-effects-env*.tsv'),
    Keyed('static_writers', 'findings', ('label',), 'old_rows()', '',
          'old:docs/wayfinder/command-effects.tsv'),
    Keyed('static_writers', 'findings', ('label',), 'rows()', '', 'asset:command-effects.tsv'),
    Keyed('static_writers', 'old_env', ('what',),
          "csv.DictReader(io.StringIO(text), delimiter='\\t')", '',
          'old:docs/wayfinder/command-effects-env.tsv'),
    # [#446](https://github.com/aseeber/PyFiji/issues/446)'s. Keyed on `key` like every env
    # table here, and its `thread` cell reads **`main`** -- which is the one row of it worth
    # a sentence, because the oracle spends three of its eight groups renamed
    # `Run$_transformer` so that `Macro.getOptions` answers and `IJ.setupDialog:1271` never
    # reaches its `YesNoCancelDialog`. The rename is scoped to those groups and restored
    # before the writer runs, so this cell records that the suppression was **not** left on
    # globally; the claims that the run took no desktop are `ij.instance` and `headless`
    # beside it, and `prefs.keysAfter` that it read no preference.
    Keyed('transformer_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:transformer-env.tsv'),
    # [#448](https://github.com/aseeber/PyFiji/issues/448)'s, the **seventeenth** consecutive
    # `read_env` and the first whose `measure` gate does **not** require `rows.threw` to be
    # zero. Five of its 126 rows are ij1 throwing on purpose — the `nosnap` group and one arm
    # of `roi`, which is how the table says `PlugInFilter.SNAPSHOT` is load-bearing rather
    # than decorative. So the driver asks the sharper question the other sixteen did not have
    # to: it reads the reference back and refuses only if a throw appears *outside* those two
    # groups. `prefs.loaded` and `ij.instance` are the two cells it shares with all of them;
    # the cell that is only this one's is `threads`, because everything under the row reaches
    # `GaussianBlur.blur1Direction`, which reads `Prefs.getThreads()` at
    # `GaussianBlur.java:277` — so the count is recorded beside the claim that it came from
    # ij1's default and not from this desktop's file.
    Keyed('unsharp_mask_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:unsharp-mask-env.tsv'),
    # [#447](https://github.com/aseeber/PyFiji/issues/447)'s, the **eighteenth** consecutive
    # `read_env` and the first whose env table carries a claim about *Nashorn* rather than
    # about ij1 or about this desktop. `xOffset.initial` reads `15.0`, and it read `15`
    # until the oracle stopped stringifying a reflected `java.lang.Double` with `"" + it`:
    # Nashorn converts a boxed Double through a **JS** number, which prints `15`, where
    # `java.util.Objects.toString` dispatches to Java's own and prints `15.0`. Three of
    # these five cells go through that helper now, so the table says what ij1 says.
    #
    # The `translate` sweep's own claim is an **equality** rather than a difference, which
    # is unusual for a table this population counts: eighteen triples of `unset`/`0`/`200`
    # must each be one digest, because `ImageProcessor.java:2402` overwrites the duplicate's
    # background before any read consults it. `prefs.loaded` and `ij.instance` are the two
    # cells it shares with all seventeen before it.
    Keyed('translator_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:translator-env.tsv'),
    # [#428](https://github.com/aseeber/PyFiji/issues/428)'s, and the **nineteenth**
    # consecutive `read_env`. Its cell that no earlier one has is `statics.unmoved`, and it is
    # a claim about the *instrument* rather than about ij1 or about this desktop:
    # `FractalBoxCounter.sizes` and `.blackBackground` are `static` (`:33-34`), `run:60` and
    # `:68` assign them, and nothing in the oracle is allowed to call `run` — so the cell is
    # what says the table's later groups measured the same remembered defaults its `statics`
    # group read. `prefs.loaded` and `ij.instance` are the two it shares with all eighteen
    # before it, and `prefs.loaded` is load-bearing for a subtler reason than usual: no
    # statement of this row reads a preference, but `ResultsTable`'s class load reaches
    # `Analyzer.getPrecision()`, so a run that had loaded `IJ_Prefs.txt` would have written
    # this team's decimal places into the `rt` group's cells.
    Keyed('fractal_box_counter_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:fractal-box-count-env.tsv'),
    # [#414](https://github.com/aseeber/PyFiji/issues/414)'s, and the **twentieth**
    # consecutive `read_env`. Its cell that no earlier one has is `displayFilter.set`, and it
    # is a claim about what the instrument *refused to do*: `FFTFilter.filterLargeSmall:400-404`
    # ends `new ImagePlus("Filter", f).show()` when that static is true, which is a window on
    # somebody's desktop, and the oracle would leave `fiji-locks.md`'s *neither* bucket the
    # moment the branch ran. So `--measure` refuses a table whose `displayFilter.set` is
    # anything but `false`, which makes the cell a **gate** rather than a record — the second
    # of that kind in this population after `statics.unmoved` directly above, and the first
    # where what is gated is the lock the run is claiming rather than the defaults it read.
    # `prefs.loaded` and `ij.instance` are the two it shares with all nineteen before it.
    Keyed('fft_filter_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:fft-filter-env.tsv'),
    # [#368](https://github.com/aseeber/PyFiji/issues/368)'s, and the **twenty-first**
    # consecutive `read_env`. Its cell that no earlier one has is `prefs.written`, and it
    # splits a question every table before it asked as one. `prefs.loaded` has always been
    # `keysAfter > 0`, which works only for an oracle that never *writes* a preference — and
    # this one does: `ZProjector.run2:174` is `Prefs.set("zproject.method", method)` and
    # `GroupedZProjector:20-22` hands a hyperstack to `run2`. So `prefs.loaded` is `keysBefore
    # > 0` here, *did this JVM read the machine's file*, and `prefs.written` is the second
    # question, *did a case leave a key for the next one to read* — a gate like #414's
    # `displayFilter.set` and, like it, about what the instrument does rather than what it
    # found.
    Keyed('grouped_z_project_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:grouped-z-project-env.tsv'),
    # [#374](https://github.com/aseeber/PyFiji/issues/374)'s, and the **second `read_env` in a
    # row whose table splits `prefs` into two questions** -- but for the opposite half of the
    # pair. #368 needed `prefs.written` because one arm of its row *writes* a key; this row
    # writes none, and needs `prefs.loaded` because `Toolbar.foregroundColor` is
    # `Prefs.getColor(Prefs.FCOLOR, Color.white)` at its declaration (`Toolbar.java:102-103`)
    # and both toolbar colours are filled into the ground of every montage in the table. So the
    # cell that is hygiene in twenty other env tables is, here, the witness that 1,080 pixel
    # digests are ij1's and not this machine's.
    Keyed('montage_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:montage-env.tsv'),
    # [#409](https://github.com/aseeber/PyFiji/issues/409)'s, the **twenty-third** consecutive
    # `read_env`, and a third reading of the same `prefs.loaded` cell. #368 needed
    # `prefs.written` because its row writes a key; #374 needed `prefs.loaded` because two
    # toolbar colours end up in a pixel digest; this one needs it because
    # `Analyzer.getMeasurements()` is `Prefs.getInt(MEASUREMENTS, AREA+MEAN+MIN_MAX)` and
    # `ZAxisProfiler.getZAxisProfile:223` hands that word to every `ImageStatistics` call on
    # the path. So the witness is an **option word** rather than a colour or a key, and
    # `analyzer.measurements` is in the table beside it at 19 — the value the cell claims, said
    # out loud, which is what stops `prefs.loaded=false` from being a claim nobody can use.
    Keyed('z_axis_profiler_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:z-axis-profile-env.tsv'),
    # [#386](https://github.com/aseeber/PyFiji/issues/386)'s, the **twenty-fourth** consecutive
    # `read_env`, and a fourth reading of `prefs.loaded` — this time the cell says the run
    # measured *the wrong side of a fork on purpose*. `Prefs.avoidResliceInterpolation` is bit
    # 29 of `prefs.options`, it is in ij1's own `defaultOptions`, and the static is written
    # only by `loadOptions` — so an unloaded JVM answers `false` where the shipped word says
    # `true`. `avoidResliceInterpolation.unloaded` sits beside `prefs.loaded` in the table for
    # `analyzer.measurements`' reason: it is the value the cell implies, said out loud, so
    # that the two sides' disagreement is a recorded number rather than an argument. The
    # oracle plants the static per case instead of reading it.
    Keyed('slicer_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:reslice-env.tsv'),
    # [#376](https://github.com/aseeber/PyFiji/issues/376)'s, the **twenty-fifth** consecutive
    # `read_env`, and the first whose table carries a count of the driven clicks that **raised**
    # as a key of its own. `cases.threw` sits beside `rows.threw` and they ask opposite
    # questions: one is a finding — ij1's own depth cue divides by zero for a one-slice volume
    # about the Z axis — and the other is the oracle failing, which is what `measure()` refuses
    # on. A table that had only the second would have had to call the first a broken run.
    Keyed('projector_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:projector-env.tsv'),
    # [#387](https://github.com/aseeber/PyFiji/issues/387)'s, the **twenty-sixth** consecutive
    # `read_env`, and the first whose table carries a *colour* as a key — twice, and the pair is
    # the point. `toolbar.background.unloaded` and `toolbar.background.restored` bracket a
    # reflection plant: the oracle writes white into `Toolbar.backgroundColor` for half its
    # cases, because on the JVM's own black the fill under test writes what
    # `createProcessor` has already written. Every other env table here records the machine
    # it refused to read; this one records a value it deliberately changed and put back, and
    # `measure()` refuses when the two cells disagree.
    Keyed('stack_combiner_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:stack-combiner-env.tsv'),
    # [#410](https://github.com/aseeber/PyFiji/issues/410)'s, the **twenty-seventh**
    # consecutive `read_env`, and the first whose table carries the *before* and *after* of a
    # static the subject writes on every call. `jpegQuality.before` and `jpegQuality.after`
    # bracket `AVI_Writer.writeImage:146`, which clamps its argument into
    # `private static int jpegQuality` — so a second call inherits the first's quality, and a
    # table that recorded only the end state could not have said which call put it there.
    # Every other env table here brackets something the oracle deliberately changed and put
    # back (#387's `Toolbar.backgroundColor`); this one brackets something the **subject**
    # changes and does not.
    Keyed('avi_writer_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:avi-writer-env.tsv'),
    # [#429](https://github.com/aseeber/PyFiji/issues/429)'s, the **twenty-eighth**
    # consecutive `read_env`, and the first whose table is read by two different assertions
    # about two different things. `measure()` asks it the usual question -- did this run
    # measure ij1 rather than this machine -- and adds `frames.up`, which no other env table
    # here carries because no other oracle *shows* its subject's output: `analyze` calls
    # `plot.show()` with no seam above it, so a zero there is the whole of the claim that
    # this instrument is in the *neither* bucket. `mirror_check()` then reads the same table
    # for its twenty `pixels.<name>` rows, which are a digest of the specimen each side
    # built -- an assertion about the **instrument** and not about the row.
    Keyed('line_graph_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:line-graph-env.tsv'),
    # [#408](https://github.com/aseeber/PyFiji/issues/408)'s, the **twenty-ninth**
    # consecutive `read_env`, and the first whose table is read by *three* assertions about
    # three different things. `measure()` asks the usual question; `mirror_check()` reads the
    # eight `pixels.<name>` rows, the same mirror check #429 added a ticket earlier; and
    # `float_check()` reads the twenty-four `float.<bits>` rows, which is a question about
    # neither the run nor the specimens but about a **printer** — `Float.toString`, the
    # conversion `XYCoordinates.java:118` makes on every pixel of a 32-bit image.
    #
    # That third group is the one worth the line. Its rows are not a property of any case:
    # they are ij1's own answer for bit patterns chosen to straddle the two boundaries Java's
    # format turns on and the two ends of the type, so that `image_plus.java_float_string` is
    # graded where it is *hardest* rather than only where the specimens happen to land. Three
    # of the twenty-four disagree and `xy_coordinates_survey.FLOAT_RESIDUE` names each; the
    # 260 graded cells of the reference itself have none, because no value any specimen
    # writes reaches the divergence. An env table has carried a guard and a mirror before;
    # this is the first to carry a **calibration of a function**.
    Keyed('xy_coordinates_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:xy-coordinates-env.tsv'),
    # [#390](https://github.com/aseeber/PyFiji/issues/390)'s, the **thirtieth** consecutive
    # `read_env`, and the first whose table is narrower than the one before it **on purpose**.
    # #408's carries `windows.constructed` beside `windows.open`; this one does not, and the
    # absence is the reading: `java.awt.Window.getWindows()` holds a disposed dialog until it
    # is collected, so four runs of one unchanged script answered 12, 9, 11 and 6 over the
    # same twelve `GenericDialog`s. `windows.open` is the `isShowing()` count and is 0 on all
    # four. A key whose value is the garbage collector's belongs in a comment, so that is
    # where it went — and `measure()` therefore reads two guard rows here where #408's reads
    # three.
    #
    # The rest of the table is the usual shape: `measure()` asks whether this run measured
    # ij1 rather than this machine, `mirror_check()` reads the thirteen `pixels.<name>` rows,
    # and one row is neither — `factor.static.initial`, the field initialiser of
    # `StackReducer.java:11`'s `private static int factor`, which `tests/test_stack_reducer.py`
    # pins against `stack_reducer._factor` so the two sides start a pass from the same memory.
    Keyed('stack_reducer_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:stack-reducer-env.tsv'),
    # [#450](https://github.com/aseeber/PyFiji/issues/450)'s, the **thirty-first** consecutive
    # `read_env`, and the first whose table has **no `pixels.<name>` group at all** —
    # `XYWriter.saveXYCoordinates` reads a selection, a title and a calibration off the image
    # and never a pixel, so the mirror this key has carried since #429 has nothing to digest.
    # What stands in its place is two groups of recipes, `cal.<name>` and `roi.<kind>`, and
    # `mirror_check()` reads both: a calibration and a selection are what a specimen *is* for
    # this row.
    #
    # It also carries a **second** calibration-of-a-function group beside #408's, which is the
    # line worth having. `d2s.<value>` is `IJ.d2s(n,4)` at eighteen doubles, sampled where
    # `DecimalFormat` and Python's `format` can part company rather than where the four
    # calibrations happen to land — and one of the eighteen does, which
    # `xy_writer_survey.D2S_RESIDUE` names. #408's group calibrates a *printer* that every
    # 32-bit pixel reaches; this one calibrates a *rounder* that every coordinate in every
    # file reaches, and neither is a property of any case in its own reference.
    #
    # And a third group that is neither guard, mirror nor calibration: `poly.<kind>` and
    # `fpoly.<kind>`, the two outlines of all eleven selections, read by `polygon_check()`.
    # They are not this row's subject at all — they are `ij.gui.Roi`'s two accessors, recorded
    # here because `:49` and `:53` reach four overrides between them and no twenty-four files
    # can grade more than the arms they happen to take.
    Keyed('xy_writer_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:xy-writer-env.tsv'),
    # [#430](https://github.com/aseeber/PyFiji/issues/430)'s, the **thirty-second**
    # consecutive `read_env`, and the second in a row with no `pixels.<name>` group —
    # `RoiWriter.saveRoi` reads a selection and a title off the image and never a pixel. Where
    # #450 replaced the mirror with two groups, this one replaces it with two *halves of one*:
    # `roi.<kind>` is the geometry and `attrs.<kind>` is the thirteen fields `RoiEncoder` reads
    # that are not the outline. The split is not tidiness — everything below this row's chooser
    # is the encoder, so a specimen differing only in its `scaleStrokeWidth` produces a blob
    # differing only in bit 8192 of one word, and a mirror that carried geometry alone would
    # wave it through.
    #
    # Its third group is one no table here has had: `sdname.<fname>`, read by `name_check()`,
    # which is `ij.io.SaveDialog.getFileName()` measured for five basenames. That is a group
    # about **the mechanism the row refuses at** — the one thing every `ij.io.SaveDialog` entry
    # in the queue has in common and none of them has ever recorded — and what it grades on the
    # PyFiji side is one expression, `pathlib.PurePath(f).name`. A key whose joined side is a
    # standard-library call is still a key, and saying so here is cheaper than discovering it
    # the day the chooser lands.
    Keyed('roi_writer_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:roi-writer-env.tsv'),
    # [#373](https://github.com/aseeber/PyFiji/issues/373)'s, the **thirty-third** consecutive
    # `read_env`, and the third in a row with no `pixels.<name>` group — `MeasurementsWriter`
    # never opens an image at all, so this one's specimens are `ResultsTable`s and its mirror
    # is `table.<recipe>`, eleven cells of ten facts each read by `mirror_check()`.
    #
    # Ten facts and not two, and the reason is the same one #430 gave for splitting geometry
    # from attributes, arrived at from the other end: **six of the ten are private fields with
    # no getter**, so a mirror built from the public API would have been size, headings and
    # rows — and a specimen whose `precision` or `saveColumnHeaders` had moved writes a
    # different file while agreeing on all three. The oracle opens them with
    # `Field.setAccessible(true)` and records that it did in `reflect.<field>`, which is the
    # first group in this table that is **about the instrument's own reach** rather than about
    # a specimen or a mechanism.
    #
    # Its other novel group is `front.window`/`is.results.window`/`frame.results`, read by
    # `window_check()`. Where #430's `sdname.<fname>` recorded what the mechanism the row
    # refuses at *answers*, these three record what the three tests the transcription **walks
    # past** answered on the JVM the reference ran on — a negative fact, joined against two
    # `WindowManager` reads and one literal `True`. `--measure` refuses the run outright if
    # any of the three came back otherwise, so the key is checked twice by two tools with
    # different verdicts.
    Keyed('measurements_writer_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:measurements-writer-env.tsv'),
    # [#355](https://github.com/aseeber/PyFiji/issues/355)'s, the **twenty-fourth**
    # consecutive `read_env` — and the first env table in this population whose keys are
    # checked by `--measure` for a hazard that is neither a preference nor a lock.
    #
    # `windows.open` is the key, and it is there because this oracle constructs ten
    # `java.awt.Dialog`s on purpose: `GenericDialog` extends `Dialog`, and the `slider` group
    # has to build one per case to reach `addSlider`'s four-argument overload. A peer is
    # realised only by `setVisible`, which nothing here calls, and the distance between *a
    # dialog exists* and *a dialog is on somebody's screen* is one statement. Every other
    # entry in this table can assert `ij.instance` and `prefs.loaded` and be done; this one
    # asserts a third key, and `docs/wayfinder/fiji-locks.md` is where the same fact is
    # recorded from the census's side.
    Keyed('circular_roi_maker_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:circular-roi-maker-env.tsv'),
    # [#357](https://github.com/aseeber/PyFiji/issues/357)'s, the **twenty-fifth**
    # consecutive `read_env`, and the entry above is its nearest relative rather than its
    # shape: #355's third asserted key is `windows.open`, a hazard, and this one asserts
    # `batchMode` as well — the **flag that produced** the zero beside it.
    #
    # `Image ▸ Color ▸ Make Composite` ends three of its four arms in `ImagePlus.show()`,
    # and one of the oracle's two doors sets `IJ.macroRunning` false on purpose because that
    # is the fork the row dispatches on. `ImagePlus.java:496` would then have built a real
    # `ij.gui.ImageWindow` for thirteen of the twenty-six drives, so
    # `Interpreter.batchMode = true` is a statement the measurement depends on and not a
    # convenience. A `windows.open` of 0 with the flag false would mean the windows were
    # closed again; with the flag true it means none was built. Two keys, because one of
    # them cannot distinguish those.
    Keyed('composite_converter_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:composite-converter-env.tsv'),
    # [#367](https://github.com/aseeber/PyFiji/issues/367)'s, the **twenty-sixth**
    # consecutive `read_env`, and the first of the twenty-six whose oracle reads its
    # preference witness at **entry** rather than at exit.
    #
    # Every other env table here answers `prefs.loaded` off the key set the JVM holds when
    # the run finishes, which is #89's check: a non-empty table means this machine's
    # `IJ_Prefs.txt` arrived and the reference measured the machine. `Grid.saveSettings` is
    # `Prefs.set("grid.options", …)` and driving it is one of the seven groups, so an
    # exit-time reading would have fired on the oracle's own write. `prefs.keysBefore` is
    # the question that check was always asking, and `prefs.foreign` is the second half —
    # each case removes the key it wrote in its own `finally`, and a run that left one is
    # refused. Two keys, because one of them cannot distinguish those.
    Keyed('grid_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:grid-env.tsv'),
    # [#389](https://github.com/aseeber/PyFiji/issues/389)'s, and the **seventeenth**
    # consecutive `read_env` — which by now is a shape rather than a coincidence and is said
    # here as one. What this table is asked afterwards is new, though: `measure` reads
    # `batch.mode` back, because this is the first oracle in the tree that turns batch mode
    # *on* (`Interpreter.setBatchMode`, so `ImagePlus.show()` takes `ImagePlus.java:496-503`
    # instead of building a `StackWindow`). A run that left it on would make the next
    # instrument in a shared JVM silently stop showing windows, which is a hazard whose
    # symptom is success.
    Keyed('stack_plotter_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:stack-plotter-env.tsv'),
    # [#449](https://github.com/aseeber/PyFiji/issues/449)'s two, and the **sixteenth**
    # consecutive `read_env` is the less interesting of them.
    Keyed('writer_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:writer-env.tsv'),
    # [#445](https://github.com/aseeber/PyFiji/issues/445)'s one, the **seventeenth**
    # consecutive `read_env` — and the second in a row whose oracle has a `Prefs.set` in the
    # class it drives, which is what decides the two keys this table cares about.
    # `StackLabeler.java:14` *reads* `.label.format` at class load and
    # `dialogItemChanged:164` *writes* it, so `prefs.loaded` is read off `prefs.keysBefore`
    # and `prefs.foreign` is the second half. `grid_survey` above is the precedent and the
    # note there is the argument.
    Keyed('stack_labeler_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:stack-labeler-env.tsv'),
    # [#407](https://github.com/aseeber/PyFiji/issues/407)'s one, the **twenty-ninth**
    # consecutive `read_env` — and the first whose oracle drives a class with **no**
    # `Prefs` reference anywhere in it. `SurfacePlotter.java` names neither `Prefs` nor
    # `IJ_Prefs`, so `prefs.loaded` here is a witness about the *JVM* rather than about the
    # class: `--measure` refuses the table when it is true, because a script that names
    # `ij.ImagePlus` is one `new ImagePlus(String)` away from loading the file (#84).
    Keyed('surface_plotter_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:surface-plotter-env.tsv'),
    # [#371](https://github.com/aseeber/PyFiji/issues/371)'s one, the **thirtieth**
    # consecutive `read_env` — and the first whose `prefs` witness is a **key set** rather
    # than a size. `lut-editor-env.tsv` carries `prefs.keysBefore`, `prefs.keysAfter` and
    # `prefs.gained`, which is #426's correction to #89's test: `ij.gui.PointRoi`'s static
    # initialiser writes two defaults back into an empty `ijPrefs` without reading anything,
    # so a non-zero size is not the same claim as *this run loaded the file*, and a run that
    # can name every key it gained can tell the two apart. `--measure` refuses the table when
    # `prefs.loaded` is true, for `surface_plotter_survey`'s reason one entry up.
    Keyed('lut_editor_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:lut-editor-env.tsv'),
    # The other is the first join in this table whose key is **three** columns of a
    # reference and whose reader is not a `read_*`. `asked_by_case` builds
    # `(group, case, specimen) -> the asked cell` so that `agrees` can ask, of a cell
    # recorded past the chooser, whether its own case reached one — which is the asymmetry
    # that survey's docstring states. Every other three-column key here is a window
    # census's `(label, pass)` plus nothing; this one is three because the reference has
    # five groups over six specimens — six since
    # [#546](https://github.com/aseeber/PyFiji/issues/546) — and a case is only identified by
    # all three.
    #
    # It resolves to the same asset the comparison reads, which is the shape that makes it
    # checkable: a duplicate `(group, case, specimen, field)` would make one case grade
    # another's answers silently, and `tests/test_writer.py` asserts the four-column key is
    # unique for the same reason this row exists.
    Keyed('writer_survey', 'asked_by_case', ('group', 'case', 'specimen'), 'rows',
          "r['field'] == 'asked'", 'asset:writer-reference.tsv|asked'),
    # **A second one beside it, on the same three columns of the same table, from
    # [#546](https://github.com/aseeber/PyFiji/issues/546)** — and the pair is the clearest
    # specimen this table has of why a `Keyed` row names the *filter* as well as the key.
    # `diff_by_case` builds `(group, case, specimen) -> the bytes group's diff cell`, which is
    # ij1's verdict on whether that format's bytes are a function of the image alone; `agrees`
    # reads it to decide whether to zero the four clock bytes before comparing an archive, and
    # to decide whether a `md5` cell may answer with the `CLOCK` sentinel at all.
    #
    # Same tool, same function family, same reference, same three columns — and a **different
    # row set**, because the two filters select different `field` values out of one table. A
    # census that collapsed these two would be saying the comparison consults one thing where
    # it consults two, and the second is the one that decides what gets excused.
    #
    # It also makes this the first asset in this table read on the same key by two joins whose
    # *groups* differ: `asked` lives in `asks`/`guard` and `diff` only in `bytes`, so neither
    # join can ever see the other's rows.
    Keyed('writer_survey', 'diff_by_case', ('group', 'case', 'specimen'), 'rows',
          "r['group'] == 'bytes' and r['field'] == 'diff'",
          'asset:writer-reference.tsv|diff'),
    Keyed('window_census', 'findings', ('label', 'pass'), "driven(read('order'))", '',
          'asset:window-census.order.tsv|driven'),
    Keyed('window_census', 'findings', ('label', 'pass'), "driven(read('reset'))", '',
          'asset:window-census.reset.tsv|driven'),
    Keyed('window_census', 'read_env', ('what',), "csv.DictReader(handle, delimiter='\\t')", '',
          'asset:window-census-env.*.tsv'),
    Keyed('write_census', 'control', ('label',),
          "_read_tsv(WAYFINDER / 'command-effects.a.tsv')", '', 'asset:command-effects.a.tsv'),
    Keyed('write_census', 'control', ('label',), '_read_tsv(run_table)', '', 'run',
          "the run's own 424-row table, not committed -- the function's own docstring ",
          'says why it is not part of --check'),
    Keyed('write_census', 'envs', ('what',), '_read_tsv(ENV)', '', 'asset:write-census-env.tsv'),
    Keyed('write_census', 'findings', ('label',), 'rows', '', 'asset:write-census.tsv'),
    Keyed('write_census', 'findings', ('when',), 'samples()', '', 'asset:samples-cache.tsv'),
    Keyed('write_census', 'samples_idempotent', ('when',), 'samples()', '',
          'asset:samples-cache.tsv'),
    Keyed('write_census', 'write_env', ('what',), '_read_tsv(run_env)', '', 'run',
          "the run's own env table, not committed"),
    Keyed('zproject_survey', 'check', ('planeMd5',), '_rows(other)', "r.get('planeMd5')",
          'asset:slice-reference.tsv|planemd5'),
    Keyed('zproject_survey', 'read_reference', ('case',), 'rows', '',
          'asset:zproject-reference.tsv'),
    # [#369](https://github.com/aseeber/PyFiji/issues/369)'s one, the **eighteenth**
    # consecutive `read_env` — and the first whose env table is read back by `compare` as a
    # *mirror check* rather than only by `measure` as a precondition.
    # `histogram_survey.compare` asks `histogram-env.tsv` for `setupOptions`, `seedOptions`,
    # `doorStates`, `rangeDepths` and `specimens` — five lengths — and refuses before it
    # diffs a single cell if any of them disagrees with the list mirrored in the Python.
    # That is what this key protects: the reference's `state` column is `opt=3`, an *index*
    # into a list that lives in two files, so a mirror that drifted by one would line every
    # `setuparm` row up against the wrong option string and report the misalignment as a
    # disagreement about ij1. Every other entry here keys an env table that is read once and
    # asserted; this one keys a table that is read to decide whether the comparison is
    # meaningful at all.
    Keyed('histogram_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:histogram-env.tsv'),
    # [#494](https://github.com/aseeber/PyFiji/issues/494)'s one, the **nineteenth**
    # consecutive `read_env`, and the second after #369's that `compare` reads rather than
    # only `measure`. What it asks the table for is narrower and load-bearing in a different
    # way: a single cell, `line.separator`, which `grade` needs *before* it can drive a row
    # at all, because `TextEncoder` ends every line with the platform's separator and the
    # text cases' bytes are therefore a property of the JVM that wrote them.
    #
    # **The key is doing work the surrounding `.get` hides**, which is this tool's own
    # subject: `grade` reads it as `read_env().get("line.separator", "\\\\r\\\\n")`, so a table
    # that had lost the key would grade against that default, agree, and say nothing.
    # `tests/test_plain_writers.py` asserts the key is present for exactly that reason —
    # the ruling here is that the default is a `MISSES`-shaped hazard whose miss is closed
    # by a test rather than by the expression.
    Keyed('plain_writers_survey', 'read_env', ('key',),
          "csv.DictReader(handle, delimiter='\\t')", '', 'asset:plain-writers-env.tsv'),
    # [#637](https://github.com/aseeber/PyFiji/issues/637)'s, and the **first `read_env`
    # whose own instrument also writes the specimens the table is about**. Every other env
    # table here is the witness that a probe measured ij1 rather than the machine it ran on;
    # this one is that *and* the count of the evidence —`written`, `synth`, `errors` and
    # `rows` — because `tools/avi_reader_reference.js` makes its 64 AVI files on the same run
    # that reads them, and `--measure` refuses to go on to `--compare` if `cases.threw` is
    # not zero.
    #
    # The key is one column for the same reason all 30 before it are: an env table is a
    # `key`/`value` pair list and the join is a lookup, not a merge.
    Keyed('avi_reader_survey', 'read_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:avi-reader-env.tsv'),

    # [#643](https://github.com/aseeber/PyFiji/issues/643) — the entry above's twin over the
    # second table, and the first `read_env` in this population to arrive in a tool that
    # already had one.
    #
    # What its gate checks is different from every other `read_env` here, and it is the
    # reason this one is worth reading rather than counting. The others ask *did the
    # measurement run* — `cases.threw`, `prefs.loaded`, `prefs.written`. This one asks those
    # and then asks **whether anything was drawn**: `windows.max` against `windows.before`,
    # and `images.open`. `measure_run` refuses the whole table on either, so a `jjs` run that
    # put a modal `MessageDialog` on somebody's desktop could not be committed as evidence
    # even if every row in it were correct.
    #
    # #578's entry was the first whose env gate was about the desktop and it refused unless
    # `headless` was true; #637's was the inverse, reading `headless false` as part of the
    # evidence that the entry point was safe. This is the third shape: the JVM is still not
    # headless, the entry point is now `run` rather than `makeStack`, and what stands in for
    # both is a **count of windows taken before and after each of 128 rows**. A gate on an
    # ambient property replaced by a gate on an observed one.
    Keyed('avi_reader_survey', 'read_run_env', ('key',),
          "csv.DictReader(fh, delimiter='\\t')", '', 'asset:avi-reader-run-env.tsv'),
)


# --------------------------------------------------------------------------- the shape, derived

def _cols_of(node: ast.AST, var: str) -> list[str] | None:
    """`r["a"]` -> ["a"], `(r["a"], r["b"])` -> ["a", "b"], anything else -> None."""
    parts = node.elts if isinstance(node, ast.Tuple) else [node]
    out = []
    for part in parts:
        if (isinstance(part, ast.Subscript) and isinstance(part.value, ast.Name)
                and part.value.id == var and isinstance(part.slice, ast.Constant)
                and isinstance(part.slice.value, str)):
            out.append(part.slice.value)
        else:
            return None
    return out


def _chain(target: ast.AST, var: str) -> tuple[str, list[str]] | None:
    """`d[r["a"]][r["b"]]` -> ("d", ["a", "b"]).

    Nested rather than one level, because `per[row["mechanism"]][row["reading"]] = ...` loses a
    row exactly as the flat spelling does -- `mechanism_reach` has two of them, keyed on the same
    pair in opposite orders.
    """
    keys, node = [], target
    while isinstance(node, ast.Subscript):
        got = _cols_of(node.slice, var)
        if got is None:
            return None
        keys[:0] = got
        node = node.value
    return (node.id, keys) if isinstance(node, ast.Name) else None


def _accumulates(value: ast.AST, name: str) -> bool:
    """Does the assigned expression READ the dict it is writing?

    That is the whole test for "counter, not join": `d[k] = d.get(k, 0) + 1` cannot lose a row
    because the row it would have overwritten is in the value. Read off the expression rather
    than off the accumulator's name, because `tiers`, `groups`, `classes`, `tally` and `by_reading`
    are five names for it in five tools and a sixth would slip through a list.
    """
    for node in ast.walk(value):
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) \
                and node.value.id == name:
            return True
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) \
                and node.value.id == name and node.attr in ("get", "setdefault"):
            return True
    return False


_STR_SUBSCRIPT = re.compile(r"\[\s*[rRuU]*['\"]")


def _parse(src: str) -> ast.AST:
    """`ast.parse`, deliberately NOT cached: a cached `ast.Module` is hundreds of thousands of
    GC-tracked nodes held for the life of the process, and every later `gc.collect()` pays for them.
    Both callers cache their own `__slots__` results, which hold no AST node."""
    return ast.parse(src)


def _children(node: ast.AST) -> list[ast.AST]:
    """`list(ast.iter_child_nodes(node))` -- same order (field order, list items in order) -- read
    off `node._fields` directly, without the generator and the `iter_fields` tuples."""
    out: list[ast.AST] = []
    for field in node._fields:
        value = getattr(node, field, None)
        if isinstance(value, list):
            out += [item for item in value if isinstance(item, ast.AST)]
        elif isinstance(value, ast.AST):
            out.append(value)
    return out


@functools.lru_cache(maxsize=2048)
def _scan_cached(src: str, tool: str) -> tuple[tuple[Site, ...], tuple[Site, ...]]:
    """Immutable `(lossy sites, accumulators)` for `(src, tool)`, computed in one O(N) pass."""
    if "[" not in src or "for" not in src or _STR_SUBSCRIPT.search(src) is None:
        return (), ()
    tree = _parse(src)
    lossy: list[Site] = []
    accum: list[Site] = []
    # Single top-down descent tracking the innermost enclosing `FunctionDef` name and active
    # `for <name> in ...` loops -- avoids building per-node `own`/`parent` dicts on every file.
    stack: list[tuple[ast.AST, str, tuple[tuple[str, ast.For], ...]]] = [(tree, "", ())]
    while stack:
        node, fn_name, loops = stack.pop()
        cur_fn = (node.name if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                  else fn_name)
        if isinstance(node, ast.DictComp):
            # **Every** generator and not the first. `{r["k"]: v for group in groups for r in
            # group}` keys on the LAST target, and reading `generators[0]` would have called that
            # comprehension keyless -- #192's mutation pass caught the shortcut by flipping it to
            # `[-1]` and finding no test that could tell. Measured: this tree holds one
            # multi-generator dict comprehension and **none** keyed on a later target, so the fix
            # moves nothing today. The iterable recorded is the matching generator's, because the
            # rows come from that one and the outer loop is not the table.
            for gen in node.generators:
                if not isinstance(gen.target, ast.Name):
                    continue
                cols = _cols_of(node.key, gen.target.id)
                if not cols:
                    continue
                lossy.append(Site(tool, cur_fn, cols,
                                  ast.unparse(gen.iter),
                                  " and ".join(ast.unparse(i) for g in node.generators
                                               for i in g.ifs),
                                  "comp", node.lineno))
                break
        # `dict((r["k"], v) for r in T)` -- the same lossy build spelled as a call. **Zero in
        # this tree today**, and read for anyway: a shape that is absent is not a shape that
        # cannot arrive, and the whole point of deriving the population is that the next one
        # shows up without anybody remembering #192.
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "dict" and len(node.args) == 1 and not node.keywords
                and isinstance(node.args[0], (ast.GeneratorExp, ast.ListComp))):
            inner = node.args[0]
            for gen in inner.generators:
                if not (isinstance(gen.target, ast.Name) and isinstance(inner.elt, ast.Tuple)
                        and len(inner.elt.elts) == 2):
                    continue
                cols = _cols_of(inner.elt.elts[0], gen.target.id)
                if not cols:
                    continue
                lossy.append(Site(tool, cur_fn, cols,
                                  ast.unparse(gen.iter),
                                  " and ".join(ast.unparse(i) for g in inner.generators
                                               for i in g.ifs),
                                  "dict()", node.lineno))
                break
        elif (loops and isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Subscript)):
            for target_name, for_node in loops:
                got = _chain(node.targets[0], target_name)
                if got is None:
                    continue
                name, cols = got
                site = Site(tool, cur_fn, cols, ast.unparse(for_node.iter),
                            "", "loop", node.lineno)
                (accum if _accumulates(node.value, name) else lossy).append(site)
        next_loops = ((*loops, (node.target.id, node))
                      if isinstance(node, ast.For) and isinstance(node.target, ast.Name)
                      else loops)
        for child in reversed(_children(node)):
            stack.append((child, cur_fn, next_loops))
    return (tuple(sorted(lossy, key=lambda s: s.line)),
            tuple(sorted(accum, key=lambda s: s.line)))


def _scan(src: str, tool: str) -> tuple[list[Site], list[Site]]:
    """(lossy sites, accumulators) in one module's source, in line order."""
    lossy, accum = _scan_cached(src, tool)
    return list(lossy), list(accum)


def sites() -> list[Site]:
    """Every lossy column-keyed build in `tools/`, derived rather than listed."""
    out: list[Site] = []
    for path in sorted(TOOLS.glob("*.py")):
        out += _scan(path.read_text(encoding="utf-8"), path.stem)[0]
    return out


def accumulators() -> list[Site]:
    """The shape that is not the hazard, named so the exclusion is visible."""
    out: list[Site] = []
    for path in sorted(TOOLS.glob("*.py")):
        out += _scan(path.read_text(encoding="utf-8"), path.stem)[1]
    return out


# --------------------------------------------------------------- the read side, derived (#227)

_FUNC = (ast.FunctionDef, ast.AsyncFunctionDef)


def _owners(tree: ast.AST) -> dict[int, ast.AST]:
    """id(node) -> its INNERMOST enclosing function, or the module.

    Innermost, and by descent rather than by `ast.walk` per scope: walking each function
    separately visits the nested ones too, so every read inside a closure is counted once for its
    own function and again for the one around it. The first draft of #227's probe did exactly
    that and reported 271 reads where there are 129.
    """
    out: dict[int, ast.AST] = {id(tree): tree}

    def walk(node, scope):
        for child in ast.iter_child_nodes(node):
            out[id(child)] = scope
            walk(child, child if isinstance(child, _FUNC) else scope)

    walk(tree, tree)
    return out


def _index(tree: ast.AST) -> tuple[list[ast.AST], dict[int, ast.AST], dict[int, ast.AST]]:
    """(every node in `ast.walk` order, `_owners(tree)`, id(node) -> its parent), in ONE pass.

    The read-side scan used to walk the tree five times over and re-walk every `for` body; this is
    the single breadth-first walk those share. A child's scope is its parent when that is a
    function and the parent's own scope otherwise -- `_owners`' recursion, read off the queue.
    """
    nodes: list[ast.AST] = []
    own: dict[int, ast.AST] = {id(tree): tree}
    parent: dict[int, ast.AST] = {}
    queue = collections.deque([tree])
    while queue:
        node = queue.popleft()
        nodes.append(node)
        scope = node if isinstance(node, _FUNC) else own[id(node)]
        for child in _children(node):
            own[id(child)] = scope
            parent[id(child)] = node
            queue.append(child)
    return nodes, own, parent


def _loop_assigns(nodes, parent) -> dict[int, list[ast.Assign]]:
    """id(`for` node with a plain-name target) -> the `x[...] = v` assignments inside it, in the
    order `ast.walk(that node)` yields them (a subtree's breadth-first order is the whole tree's,
    restricted), found once per assignment by climbing rather than once per loop by descending."""
    out: dict[int, list[ast.Assign]] = collections.defaultdict(list)
    for sub in nodes:
        if not (isinstance(sub, ast.Assign) and len(sub.targets) == 1
                and isinstance(sub.targets[0], ast.Subscript)):
            continue
        up = parent.get(id(sub))
        while up is not None:
            if isinstance(up, ast.For) and isinstance(up.target, ast.Name):
                out[id(up)].append(sub)
            up = parent.get(id(up))
    return out


def _scope_name(scope) -> str:
    return getattr(scope, "name", "")


def _enclosing(node, own, tree) -> list[str]:
    """The scope names around a node, innermost first, ending at the module's `""`."""
    out, scope = [], own.get(id(node), tree)
    while True:
        out.append(_scope_name(scope))
        if scope is tree:
            return out
        scope = own.get(id(scope), tree)


def _named_builds(tree: ast.AST, own, tool: str, index=None) -> dict[tuple, tuple]:
    """{(scope, dict name): the build's `Site.group`}, for builds bound to a name.

    The same two spellings `_scan` reads, and the same `_accumulates` exclusion, because a
    counter's reads are not joins either.
    """
    nodes, _, parent = index if index is not None else _index(tree)
    loops = _loop_assigns(nodes, parent)
    target = {id(n.value): n.targets[0].id for n in nodes
              if isinstance(n, ast.Assign) and len(n.targets) == 1
              and isinstance(n.targets[0], ast.Name)}
    out: dict[tuple, tuple] = {}
    for node in nodes:
        inner = None
        if isinstance(node, ast.DictComp):
            inner = node
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "dict" and len(node.args) == 1 and not node.keywords
                and isinstance(node.args[0], (ast.GeneratorExp, ast.ListComp))):
            inner = node.args[0]
        if inner is not None:
            scope = _scope_name(own.get(id(node), tree))
            name = target.get(id(node))
            for gen in inner.generators:
                if not isinstance(gen.target, ast.Name):
                    continue
                key = inner.key if isinstance(inner, ast.DictComp) else (
                    inner.elt.elts[0] if isinstance(inner.elt, ast.Tuple)
                    and len(inner.elt.elts) == 2 else None)
                cols = _cols_of(key, gen.target.id) if key is not None else None
                if not cols:
                    continue
                where = " and ".join(ast.unparse(i) for g in inner.generators for i in g.ifs)
                if name:
                    out[(scope, name)] = (tool, scope, tuple(cols),
                                          ast.unparse(gen.iter), where)
                break
        if isinstance(node, ast.For) and isinstance(node.target, ast.Name):
            for sub in loops.get(id(node), ()):
                got = _chain(sub.targets[0], node.target.id)
                if got is None:
                    continue
                name, cols = got
                if _accumulates(sub.value, name):
                    continue
                here = _scope_name(own.get(id(sub), tree))
                out.setdefault((here, name), (tool, here, tuple(cols),
                                              ast.unparse(node.iter), ""))
    return out


def _hop(tree, own, builds, nodes=None) -> tuple[dict[tuple, tuple], list[tuple]]:
    """One hop: a lossy dict handed to a call becomes that callee's parameter.

    Returns the hopped bindings and the residue -- arguments whose callee this module does not
    define, which is where a SECOND hop would be needed. The residue is reported rather than
    swallowed: today every member of it is a builtin, and that is the evidence that one hop is
    the tree's depth rather than a limit chosen to make a number work.
    """
    nodes = list(ast.walk(tree)) if nodes is None else nodes
    funcs = {n.name: n for n in nodes if isinstance(n, _FUNC)}
    out: dict[tuple, tuple] = {}
    escaped: list[tuple] = []

    def bound(node, name):
        for scope in _enclosing(node, own, tree):
            if (scope, name) in builds:
                return builds[(scope, name)]
        return None

    for node in nodes:
        if not isinstance(node, ast.Call):
            continue
        callee = node.func.id if isinstance(node.func, ast.Name) else None
        handed = [(pos, None, a) for pos, a in enumerate(node.args)
                  if isinstance(a, ast.Name)]
        handed += [(None, kw.arg, kw.value) for kw in node.keywords
                   if kw.arg and isinstance(kw.value, ast.Name)]
        for pos, kwname, arg in handed:
            build = bound(node, arg.id)
            if build is None:
                continue
            fn = funcs.get(callee) if callee else None
            if fn is None:
                escaped.append((callee or ast.unparse(node.func), arg.id, node.lineno))
                continue
            if kwname is not None:
                out[(fn.name, kwname)] = build
                continue
            names = [a.arg for a in fn.args.args]
            if pos < len(names):
                out[(fn.name, names[pos])] = build
    return out, escaped


def _scan_reads(src: str, tool: str) -> tuple[list[Read], list[tuple]]:
    """(reads, escaped arguments) in one module's source, in line order.

    Memoised on the exact `(src, tool)` and nothing about the file -- a path, an mtime or a size
    could name a stale answer, and the text cannot. A test that rewrites one tool re-derives that
    one and answers the other fifty-odd from here. The cache holds tuples, and each call hands
    back fresh `Read` copies, so no caller can taint a later one through a result.
    """
    reads_, escaped = _scan_reads_of(src, tool)
    return [copy.copy(r) for r in reads_], list(escaped)


@functools.lru_cache(maxsize=4096)
def _scan_reads_of(src: str, tool: str) -> tuple[tuple[Read, ...], tuple[tuple, ...]]:
    # Every build `_named_builds` binds is a lossy site `_scan_cached` already found (same comp /
    # `dict()` / non-accumulating loop-assign tests), and each needs a `[` and a `for`: a source
    # without one, or with no lossy site, holds no read worth walking, so skip the index.
    if "[" not in src or "for" not in src or not _scan_cached(src, tool)[0]:
        return (), ()
    tree = _parse(src)
    index = _index(tree)
    nodes, own, _ = index
    builds = _named_builds(tree, own, tool, index)
    if not builds:
        # Nothing is bound to a lossy build, so nothing is handed on (`_hop` only follows a
        # name `builds` holds) and nothing is read from one: the walk below cannot find a read.
        return (), ()
    hopped, escaped = _hop(tree, own, builds, nodes)

    out: list[Read] = []
    for node in nodes:
        if (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name)
                and isinstance(node.ctx, ast.Load)):
            kind, name, key, default = "index", node.value.id, ast.unparse(node.slice), ""
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name) and node.func.attr == "get"
                and len(node.args) in (1, 2)):
            kind = "branch" if len(node.args) == 1 else "default"
            name = node.func.value.id
            key = ast.unparse(node.args[0])
            default = "" if len(node.args) == 1 else ast.unparse(node.args[1])
        else:
            continue
        for scope in _enclosing(node, own, tree):
            if (scope, name) in builds:
                out.append(Read(tool, scope, name, key, default, kind, node.lineno,
                                builds[(scope, name)], ""))
                break
            if (scope, name) in hopped:
                out.append(Read(tool, scope, name, key, default, kind, node.lineno,
                                hopped[(scope, name)], hopped[(scope, name)][1]))
                break
    return tuple(sorted(out, key=lambda r: r.line)), tuple((tool, *e) for e in escaped)


def _read_scan() -> tuple[list[Read], list[tuple]]:
    """The whole tree's reads and escapes, parsed once.

    Memoised on the tools' contents rather than on nothing, so a test that rewrites a tool still
    gets a fresh answer. `findings()` asks for both halves and `check()` asks again for the
    report; without this the tree is parsed four times per run and the test module's twenty
    `findings()` calls each paid for two more full walks of 57 files.
    """
    paths = sorted(TOOLS.glob("*.py"))
    stamp = tuple((p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in paths)
    if _read_scan.stamp != stamp:
        found: list[Read] = []
        escaped: list[tuple] = []
        for path in paths:
            one, two = _scan_reads(path.read_text(encoding="utf-8"), path.stem)
            found += one
            escaped += two
        _read_scan.value = (found, escaped)
        _read_scan.stamp = stamp
    return _read_scan.value


_read_scan.stamp = None
_read_scan.value = ([], [])


def reads() -> list[Read]:
    """Every read of a lossily-built dict in `tools/`, derived rather than listed."""
    return list(_read_scan()[0])


def escapes() -> list[tuple]:
    """(tool, callee, argument, line) the one hop does not follow. All builtins today."""
    return list(_read_scan()[1])


def defaults(read: list[Read] | None = None) -> dict[tuple, list[Read]]:
    """The `d.get(k, <default>)` reads, joined on identity -- two lines are one group."""
    out: dict[tuple, list[Read]] = collections.OrderedDict()
    for one in (reads() if read is None else read):
        if one.kind == "default":
            out.setdefault(one.group, []).append(one)
    return out


def groups(found: list[Site] | None = None) -> dict[tuple, list[Site]]:
    """The sites, joined on identity -- two lines building the same join are one group."""
    out: dict[tuple, list[Site]] = collections.OrderedDict()
    for site in (found if found is not None else sites()):
        out.setdefault(site.group, []).append(site)
    return out


# --------------------------------------------------------------------------- reading the tables

def _cs():
    """`command_survey`, imported late.

    Three specs go through its own `leaves()` and `reference_leaves()` rather than through a copy
    of their filters, because a copy is a second answer to the same question and #165's whole
    finding is what happens when two answers drift. The import costs a quarter of a second and
    `tests/test_menus.py` already pays it.
    """
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    import command_survey
    return command_survey


def _old_ref() -> str:
    """`static_writers.OLD_REF` -- the revision its replaced-reference experiment reads."""
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    import static_writers
    return static_writers.OLD_REF


def parse_tsv(text: str) -> list[dict[str, str]]:
    """One committed table's rows.

    `QUOTE_NONE`, because this tree spells the same read two ways -- `csv.DictReader` in a dozen
    tools and a hand split in `command_survey.read_tsv` -- and `QUOTE_NONE` is the reading the two
    agree on. Measured: no key cell in any joined table contains a quote today, so the choice
    moves nothing; it is here so that the day one does, this tool sees what the sites see.
    """
    return list(csv.DictReader(io.StringIO(text), delimiter="\t", quoting=csv.QUOTE_NONE))


@functools.lru_cache(maxsize=256)
def _read_asset_cached(path_str: str, mtime_ns: int, size: int) -> tuple[dict[str, str], ...]:
    with open(path_str, encoding="utf-8", newline="") as fh:
        return tuple(parse_tsv(fh.read()))


def read_asset(path: pathlib.Path) -> list[dict[str, str]]:
    st = path.stat()
    return list(_read_asset_cached(str(path), st.st_mtime_ns, st.st_size))


@functools.lru_cache(maxsize=64)
def _read_old_cached(root_str: str, ref: str, relative: str) -> tuple[dict[str, str], ...]:
    import subprocess
    proc = subprocess.run(["git", "show", f"{ref}:{relative}"], cwd=root_str,
                          capture_output=True, encoding="utf-8")
    if proc.returncode or not proc.stdout:
        raise OSError(f"{relative} is not readable at {ref}: {(proc.stderr or '')[:120]}")
    return tuple(parse_tsv(proc.stdout))


def read_old(relative: str) -> list[dict[str, str]]:
    return list(_read_old_cached(str(ROOT), _old_ref(), relative))


def parse_spec(spec: str) -> tuple[str, str, str, tuple[str, ...]]:
    """`kind:arg|filter@group,cols` -> (kind, arg, filter, group columns).

    `|` and not `/` for the filter, because one argument is a path with a slash in it
    (`smfret-reference/traces-header.tsv`) and a grammar that cannot spell its own inputs is a
    grammar that gets a special case instead.
    """
    rest, _, group = spec.partition("@")
    rest, _, where = rest.partition("|")
    kind, _, arg = rest.partition(":")
    cols = tuple(c for c in group.split(",") if c)
    return kind, arg, where, cols


def tables(spec: str) -> list[tuple[str, list[dict[str, str]]]]:
    """The (name, rows) pairs a spec resolves to. `[]` where there is no table to read."""
    kind, arg, _, _ = parse_spec(spec)
    if kind == "asset":
        found = sorted(WAYFINDER.glob(arg))
        if not found:
            raise OSError(f"no committed table matches {arg!r}")
        return [(p.relative_to(WAYFINDER).as_posix(), read_asset(p)) for p in found]
    if kind == "old":
        return [(f"{_old_ref()}:{arg.rsplit('/', 1)[-1]}", read_old(arg))]
    if kind == "leaves":
        return [("leaves()", _cs().leaves())]
    if kind == "reference_leaves":
        return [("reference_leaves()", _cs().reference_leaves())]
    return []


class Reading:
    """One (table, key, filter) measured: rows kept, distinct keys, keys that collide."""

    __slots__ = (
        "colliding",
        "cols",
        "distinct",
        "group",
        "in_rows",
        "rows",
        "table",
        "where",
        "worst",
    )

    def __init__(self, table, cols, where, group, rows, distinct, colliding, in_rows, worst):
        self.table = table
        self.cols = cols
        self.where = where
        self.group = group
        self.rows = rows
        self.distinct = distinct
        self.colliding = colliding
        self.in_rows = in_rows
        self.worst = worst


def measure(spec: str, cols: tuple[str, ...]) -> list[Reading]:
    """`(rows, distinct, colliding)` per table the spec names, under its filter and grouping.

    Grouping is the third term of the ticket's triple made explicit: `menu` is not a key over
    `menubar-fiji-dropdown-clicked-park.tsv`, which holds three parks, and IS a key within one
    park -- which is the only scope the site ever holds. A spec with `@park` is measured per park
    and reports the worst, so a fourth park that broke it would fail rather than average out.
    """
    _, _, where, by = parse_spec(spec)
    keep = FILTERS[where]
    out = []
    for name, rows in tables(spec):
        kept = [r for r in rows if keep(r)]
        buckets: dict[tuple, list[dict]] = collections.OrderedDict()
        for row in kept:
            buckets.setdefault(tuple(row.get(c, "") for c in by), []).append(row)
        worst = None
        total = distinct = colliding = in_rows = 0
        for members in buckets.values():
            keys = [tuple(r.get(c, "") for c in cols) for r in members]
            counted = collections.Counter(keys)
            dupes = {k: n for k, n in counted.items() if n > 1}
            total += len(keys)
            distinct += len(counted)
            colliding += len(dupes)
            in_rows += sum(dupes.values())
            for key, n in dupes.items():
                if worst is None or n > worst[1]:
                    worst = (key, n)
        out.append(Reading(name, cols, where, by, total, distinct, colliding, in_rows, worst))
    return out


def agreement(spec: str, cols: tuple[str, ...], reads: tuple[str, ...]) -> tuple[int, int]:
    """(colliding keys, of those, how many whose rows agree on every column in `reads`).

    The second half of an inert collision, and the half a count cannot hold: `iface_of`'s ten
    duplicates are harmless *because they agree*, and a duplicate that starts disagreeing is a
    new defect at an old line.
    """
    _, _, where, _ = parse_spec(spec)
    keep = FILTERS[where]
    total = agree = 0
    for _name, rows in tables(spec):
        buckets: dict[tuple, list[dict]] = collections.OrderedDict()
        for row in (r for r in rows if keep(r)):
            buckets.setdefault(tuple(row.get(c, "") for c in cols), []).append(row)
        for members in buckets.values():
            if len(members) < 2:
                continue
            total += 1
            if all(len({r.get(c, "") for r in members}) == 1 for c in reads):
                agree += 1
    return total, agree


def joined_keys(keyed: Keyed, cols: tuple[str, ...]) -> set[tuple]:
    """The key set the joined side actually holds, under the site's own filter.

    `cols` is a PROJECTION of `keyed.cols`, because a read does not always take the whole key:
    `mechanism_reach` builds `by_reading[reading][mechanism]` on two columns and reads the first
    level on one, so the membership question is about `reading` alone.
    """
    _, _, where, _ = parse_spec(keyed.spec)
    keep = FILTERS[where]
    out: set[tuple] = set()
    for _name, rows in tables(keyed.spec):
        for row in rows:
            if keep(row):
                out.add(tuple(row.get(c, "") for c in cols))
    return out


def miss_measure(miss: Miss, keyed: Keyed) -> tuple[int, int] | None:
    """(misses, of) for one default, off committed tables only. `None` where the probe is empty.

    Two probes and two questions. `row:` asks whether ONE named row is on the joined side, so
    `of` is 1 and `misses` is 0 or 1 -- and a reader learns which row rather than how many.
    `pair:` asks the set difference in the direction that can hurt: keys the READING side holds
    that the joined side does not, which is the only direction in which a lookup misses. The
    other direction is reported by `report()` because it is free and it is not a defect.
    """
    kind, _, arg = miss.probe.partition(":")
    if not kind:
        return None
    if kind == "row":
        pairs = [p.split("=", 1) for p in arg.split(",")]
        cols = tuple(c for c, _ in pairs)
        want = tuple(v for _, v in pairs)
        held = joined_keys(keyed, cols)
        return (0 if want in held else 1), 1
    if kind == "pair":
        spec, _, colspec = arg.partition("#")
        cols = tuple(c for c in colspec.split(",") if c)
        _, _, where, _ = parse_spec(spec)
        keep = FILTERS[where]
        mine: list[tuple] = []
        for _name, rows in tables(spec):
            mine += [tuple(r.get(c, "") for c in cols) for r in rows if keep(r)]
        held = joined_keys(keyed, keyed.cols)
        return sum(1 for k in mine if k not in held), len(mine)
    raise ValueError(f"{miss.probe!r} is not a probe this tool can read")


def _keyed_for(miss: Miss, read: list[Read]) -> Keyed | None:
    """The `KEYED` entry the default's own build resolves to, inherited rather than restated.

    A `REMOVED` entry has no read left to inherit from, so it falls back to matching `KEYED` on
    the dict's build by function -- which is the one place this file names a joined side twice,
    and it is unavoidable: the site whose build it was is gone.
    """
    by_build = {k.group: k for k in KEYED}
    for one in read:
        if one.group == miss.group:
            return by_build.get(one.build)
    for one in read:
        if (one.tool, one.func, one.name) == (miss.tool, miss.func, miss.name):
            return by_build.get(one.build)
    return None


def miss_rows(read: list[Read] | None = None, table=None) -> list[tuple]:
    """One row per ruled default: the ruling, its joined side, the miss measured, and whether
    the site is still in the tree. The deliverable."""
    read = reads() if read is None else read
    seen = defaults(read)
    out = []
    for miss in (MISSES if table is None else table):
        keyed = _keyed_for(miss, read)
        got = miss_measure(miss, keyed) if (keyed and miss.probe) else None
        out.append((miss, keyed, got, miss.group in seen))
    return out


# --------------------------------------------------------------------------- the join of the two

def resolve(found: list[Site] | None = None) -> dict[str, list]:
    """The derived population against the typed resolution: matched, unclassified, stale."""
    by_group = groups(found)
    pinned = {k.group: k for k in KEYED}
    matched = [(pinned[g], members) for g, members in by_group.items() if g in pinned]
    unclassified = [members for g, members in by_group.items() if g not in pinned]
    stale = [k for g, k in pinned.items() if g not in by_group]
    return {"matched": matched, "unclassified": unclassified, "stale": stale}


def enumeration(found: list[Site] | None = None) -> list[tuple]:
    """One row per group: the site, its key, the table, and the measurement. The deliverable.

    `(tool.func, key, filter, table, rows, distinct, colliding, note)`, with the table and the
    three figures empty where the spec resolves to no committed table -- and the note saying why,
    which is the only place a reader has to take a word for it.
    """
    out = []
    for keyed, members in resolve(found)["matched"]:
        site = f"{keyed.tool}.{keyed.func}"
        lines = ",".join(str(s.line) for s in members)
        readings = measure(keyed.spec, keyed.cols) if keyed.kind in _MEASURED else []
        if not readings:
            out.append((site, lines, ".".join(keyed.cols), keyed.spec, "", 0, 0, 0, keyed.note))
            continue
        for reading in readings:
            out.append((site, lines, ".".join(keyed.cols), keyed.spec, reading.table,
                        reading.rows, reading.distinct, reading.colliding, keyed.note))
    return out


def findings(found: list[Site] | None = None, read: list[Read] | None = None) -> list[str]:
    """Every complaint, tagged, so a test can assert WHICH one fired."""
    bad: list[str] = []
    found = sites() if found is None else found
    read = reads() if read is None else read

    # 1. `command_survey` first, and a hard return, because three specs read its own two
    #    population readers -- so without it every figure below would be a guess and the
    #    measuring clauses would raise rather than complain. And its `STRUCTURAL` is copied
    #    here, so the copy is held to the original: a proxy is worth keeping only while it is
    #    checked, which is `command_survey`'s own sentence about its own proxy.
    try:
        theirs = tuple(_cs().STRUCTURAL)
    except Exception as problem:
        bad.append(f"structural: command_survey is not importable, so neither the "
                   f"`nonstructural` filter nor `leaves()` can be read: {problem}")
        return bad
    if theirs != STRUCTURAL:
        bad.append(f"structural: command_survey.STRUCTURAL is {theirs} and this tool's copy is "
                   f"{STRUCTURAL}, so the `nonstructural` filter no longer means what the site's "
                   f"own `if` means")

    # 2. the population, derived, against its pins -- in both directions
    seen = resolve(found)
    rows = enumeration(found)
    got = {
        "sites": len(found),
        "groups": len(groups(found)),
        "files": len({s.tool for s in found}),
        "accumulators": len(accumulators()),
        "measured": sum(1 for k, _ in seen["matched"] if k.kind in _MEASURED),
        "tables": len({r[4] for r in rows if r[4]}),
    }
    # every pin but `colliding`, which has its own clause below because its complaint
    # names the table rather than the count.
    for name in sorted(set(POPULATION) - {"colliding"}):
        if got[name] != POPULATION[name]:
            bad.append(f"population: {got[name]} {name}, pinned at {POPULATION[name]} -- a join "
                       f"that appeared needs resolving and one that vanished needs its "
                       f"resolution retired")

    # 3. every derived group is resolved, and every resolution still has a group
    for members in seen["unclassified"]:
        site = members[0]
        bad.append(f"unclassified: {site.tool}.{site.func}:{site.line} keys on "
                   f"{'.'.join(site.cols)} over `{site.source}` and KEYED does not say which "
                   f"table that is -- resolve it or say why there is none")
    for keyed in seen["stale"]:
        bad.append(f"stale: KEYED resolves {keyed.tool}.{keyed.func} keyed on "
                   f"{'.'.join(keyed.cols)} over `{keyed.source}`, and no such join is in the "
                   f"tree now -- the site moved, was re-keyed, or its row filter changed")

    # 4. every measured site's key is a key, unless COLLIDES says why not
    excused = {(c.tool, c.func, c.cols): c for c in COLLIDES}
    hit = 0
    for keyed, _members in seen["matched"]:
        if keyed.kind not in _MEASURED:
            continue
        for reading in measure(keyed.spec, keyed.cols):
            if not reading.colliding:
                continue
            hit += 1
            if (keyed.tool, keyed.func, keyed.cols) in excused:
                continue
            bad.append(f"collides: {keyed.tool}.{keyed.func} keys on "
                       f"{'.'.join(keyed.cols)} over {reading.table}, where "
                       f"{reading.colliding} key(s) cover {reading.in_rows} rows -- worst "
                       f"{reading.worst!r}. The join keeps whichever row loaded last")
    if hit != POPULATION["colliding"]:
        bad.append(f"colliding: {hit} measured site(s) key on a column that is not a key, pinned "
                   f"at {POPULATION['colliding']}")

    # 5. both halves of every excused collision: that it still collides, and that the colliding
    #    rows still agree on the columns the caller reads. A count alone cannot see a collision
    #    turning harmful, which is the whole of the hundred-and-forty-sixth caution.
    for collision in COLLIDES:
        keyed = next((k for k in KEYED if (k.tool, k.func, k.cols)
                      == (collision.tool, collision.func, collision.cols)), None)
        if keyed is None:
            bad.append(f"unexcused: COLLIDES excuses {collision.tool}.{collision.func} and KEYED "
                       f"has no such join -- the site went away and took the exemption's subject")
            continue
        keys, agree = agreement(keyed.spec, keyed.cols, collision.reads)
        if keys != collision.keys:
            bad.append(f"excused-moved: {collision.tool}.{collision.func} has {keys} colliding "
                       f"key(s), pinned at {collision.keys}; a collision that stopped colliding "
                       f"is a finding too")
        if agree != collision.agree:
            bad.append(f"disagrees: {collision.tool}.{collision.func}'s colliding rows agree on "
                       f"{collision.reads} for {agree} of {keys} key(s), pinned at "
                       f"{collision.agree} -- the reason the collision was harmless has expired")
    # 6. the keys this tree was joined on and must not be again: the reading outlives the site,
    #    so fixing a join does not delete the evidence that its column was never a key.
    for ruled in NOT_A_KEY:
        readings = measure(ruled.spec, ruled.cols)
        keys = sum(r.colliding for r in readings)
        rows = sum(r.in_rows for r in readings)
        if not keys:
            bad.append(f"not-a-key: {'.'.join(ruled.cols)} over {ruled.spec} is a key now -- "
                       f"{ruled.why} Re-read the ruling before joining on it: a column that "
                       f"became unique can stop being unique again")
        elif (keys, rows) != (ruled.keys, ruled.rows):
            bad.append(f"ruled-moved: {'.'.join(ruled.cols)} over {ruled.spec} collides on "
                       f"{keys} key(s) over {rows} row(s), pinned at {ruled.keys}/{ruled.rows}")
        _, agree = agreement(ruled.spec, ruled.cols, ruled.reads)
        if agree != ruled.agree:
            bad.append(f"ruled-agrees: {'.'.join(ruled.cols)} over {ruled.spec} now has {agree} "
                       f"of {keys} colliding key(s) agreeing on {ruled.reads}, pinned at "
                       f"{ruled.agree}")

    # 7. the READ side (#227): the three shapes, derived, against their pins. #192 asked whether
    #    a build lost a row; this asks whether a lookup found none, and no uniqueness check can
    #    see that.
    _by_build = {k.group: k for k in KEYED}
    seen_defaults = defaults(read)
    got_reads = {
        "reads": len(read),
        "index": sum(1 for r in read if r.kind == "index"),
        "branch": sum(1 for r in read if r.kind == "branch"),
        "default": sum(1 for r in read if r.kind == "default"),
        "defaults": len(seen_defaults),
        "files": len({r.tool for r in read}),
        "hops": sum(1 for r in read if r.hop),
        "escapes": len(escapes()),
    }
    for name in sorted(READS):
        if got_reads[name] != READS[name]:
            bad.append(f"read-population: {got_reads[name]} {name}, pinned at {READS[name]} -- "
                       f"a read that appeared needs ruling and one that vanished needs its "
                       f"ruling retired")

    # 8. every derived default is ruled, and every ruling still has a default. Both directions,
    #    because a ruling naming a line nobody can find is a reading nobody can check.
    ruled_defaults = {m.group: m for m in MISSES}
    for group, members in seen_defaults.items():
        if group in ruled_defaults:
            continue
        one = members[0]
        bad.append(f"unnamed-default: {one.tool}.{one.func}:{one.line} answers "
                   f"{one.default} for a missing {one.key} and MISSES does not say whether that "
                   f"default is a claim -- rule it or remove it")
    for miss in MISSES:
        if miss.group not in seen_defaults:
            bad.append(f"stale-default: MISSES rules {miss.tool}.{miss.func}'s "
                       f"{miss.name}.get({miss.key}, {miss.default}) and no such default is in "
                       f"the tree now -- it was fixed, re-keyed or renamed")

    # 9. the vocabulary is closed, and a ruling that pins nothing says nothing. `empty_cells.SUBS`
    #    is the same move: a closed list is what stops a verdict becoming free text.
    for miss in MISSES + REMOVED:
        if miss.kind not in MISS_KINDS:
            bad.append(f"miss-kind: {miss.tool}.{miss.func}'s {miss.name}.get({miss.key}) is "
                       f"ruled {miss.kind!r}, which is not one of {sorted(MISS_KINDS)}")
        if not miss.why:
            bad.append(f"miss-shape: {miss.tool}.{miss.func}'s {miss.name}.get({miss.key}) is "
                       f"ruled {miss.kind!r} with no reason, and a kind with no reason is a "
                       f"label")
        elif bool(miss.probe) != (miss.misses is not None and miss.of is not None):
            bad.append(f"miss-shape: {miss.tool}.{miss.func}'s {miss.name}.get({miss.key}) "
                       f"has probe {miss.probe!r} and pins {miss.misses}/{miss.of} -- a probe "
                       f"owes two figures and an empty probe owes none")

    # 10. the measurement itself, in the direction a lookup can miss. #192 pinned BOTH halves of
    #     an excused collision because a count cannot see a collision turning harmful; the same
    #     applies here, and harder: `pane_tier`'s default names itself honestly for every row it
    #     touches and would say nothing at all if the join broke entirely.
    for miss, keyed, got, present in miss_rows(read):
        if not present or keyed is None or not miss.probe:
            continue
        if got != (miss.misses, miss.of):
            bad.append(f"miss-moved: {miss.tool}.{miss.func}'s {miss.name}.get({miss.key}) "
                       f"misses {got[0]} of {got[1]} against {keyed.spec}, pinned at "
                       f"{miss.misses} of {miss.of} -- {miss.why[:90]}")

    # 11. and the defaults #227 took OUT: the reading outlives the site, so re-writing one does
    #     not first have to re-take its measurement. Both halves, as `NOT_A_KEY` does: that the
    #     default is still gone, and that the pair it was wrong about still reads the same.
    for miss, keyed, got, present in miss_rows(read, REMOVED):
        if present:
            bad.append(f"revived: {miss.tool}.{miss.func} answers {miss.default} for a missing "
                       f"{miss.key} again, and #227 removed exactly that default -- "
                       f"{miss.why[:110]}")
            continue
        if keyed is not None and miss.probe and got != (miss.misses, miss.of):
            bad.append(f"miss-moved: the pair {miss.tool}.{miss.func} was fixed over now misses "
                       f"{got[0]} of {got[1]}, pinned at {miss.misses} of {miss.of} -- the "
                       f"removed default would be a LIVE defect at that rate, not a dormant one")
    return bad


def report(found: list[Site] | None = None, whole: bool = True) -> str:
    found = sites() if found is None else found
    rows = enumeration(found)
    out = ["JOIN KEYS: which lookups key on a column that is actually a key (#192)", ""]
    out.append("  A lossy column-keyed build keeps whichever row loaded LAST. This is every one")
    out.append("  of them in tools/, derived from the AST, with its table's key measured.")
    out.append("")
    out.append(f"  {'site'!s:<40} {'key'!s:<16} {'table'!s:<38} {'rows'!s:6} {'uniq'!s:6} {'coll'!s:5}")
    for site, lines, cols, spec, table, n, uniq, coll in [r[:8] for r in rows]:
        out.append(f"  {f'{site}:{lines}'[:40]!s:<40} {cols[:16]!s:<16} {(table or parse_spec(spec)[0] + ': no committed table')[:38]!s:<38} {n or '-'!s:6} {uniq or '-'!s:6} {coll or '-'!s:5}{(' <-- collides' if coll else '')}")
    seen = resolve(found)
    out.append("")
    # Filtered only when the report itself is filtered. Two of the five counters live in tools
    # that hold no lossy build at all, so narrowing by the tools present in `found` dropped them
    # from the WHOLE-tree report and it read "3 counter(s)" where the population clause counted
    # five. Found by reading the report rather than by the mutation pass, which is the gap
    # `docs/agents/testing-instruments.md` names: a figure no test asserts.
    shown = {s.tool for s in found}
    excluded = accumulators() if whole else [s for s in accumulators() if s.tool in shown]
    out.append(f"  {len(found)} sites in {len({s.tool for s in found})} file(s), {len(groups(found))} groups, {sum(1 for k, _ in seen['matched'] if k.kind in _MEASURED)} measured against {len({r[4] for r in rows if r[4]})} table(s)")
    out.append(f"  {len(excluded)} counter(s) excluded: the shape without the hazard --")
    for site in excluded:
        out.append(f"    {site.tool}.{site.func}:{site.line} keyed on {'.'.join(site.cols)}")
    for ruled in (NOT_A_KEY if whole else ()):
        out.append(f"  NOT a key, and pinned so the reading outlives the fix: {'.'.join(ruled.cols)} over {ruled.spec} -- "
                   f"{ruled.keys} colliding key(s) over {ruled.rows} row(s), {ruled.agree} agreeing on {','.join(ruled.reads)}")
    for keyed, members in seen["matched"]:
        if keyed.kind in _MEASURED:
            continue
        out.append(f"  {keyed.tool}.{keyed.func}:{','.join(str(s.line) for s in members)} -- {keyed.kind}: {keyed.note}")
    return "\n".join(out)


def read_report(read: list[Read] | None = None) -> str:
    """The read side (#227): the three shapes, and every default with its miss measured."""
    read = reads() if read is None else read
    out = ["", "  THE READ SIDE (#227): what a miss at each of these becomes", ""]
    out.append(f"    {'shape'!s:<14} {'reads'!s:5}   {'a miss becomes'}")
    for kind, spelling, what in (
            ("index", "d[k]", "a KeyError, which is the safe spelling"),
            ("branch", "d.get(k)", "None, and a branch"),
            ("default", "d.get(k, x)", "a value -- and a value printed or written is a claim")):
        out.append(f"    {spelling!s:<14} {sum(1 for r in read if r.kind == kind):5d}   {what}")
    out.append(f"    {len(read)} read(s) in {len({r.tool for r in read})} tool(s); {sum(1 for r in read if r.hop)} reached one hop, through a parameter")
    esc = escapes()
    out.append(f"    {len(esc)} lossy dict(s) handed to a call this module does not define: {', '.join(sorted({e[1] for e in esc})) or 'none'}")
    out.append("")
    out.append(f"  {'default'!s:<46} {'kind'!s:<7} {'joined side'!s:<30} {'misses'}")
    for miss, keyed, got, present in miss_rows(read):
        site = f"{miss.tool}.{miss.func}"
        out.append(f"  {f'{site}: {miss.name}.get({miss.key})'[:46]!s:<46} {miss.kind!s:<7} {(keyed.spec if keyed else '?')[:30]!s:<30} {('-- no committed table' if got is None else f'{got[0]} of {got[1]}')}{('' if present else ' <-- NOT IN THE TREE')}")
    kinds = collections.Counter(m.kind for m in MISSES)
    out.append("")
    out.append(f"  {len(MISSES)} default(s) ruled: {', '.join(f'{n} {k}' for k, n in sorted(kinds.items()))}")
    for miss, _keyed, got, _present in miss_rows(read, REMOVED):
        out.append(f"  REMOVED, and pinned so the reading outlives the fix: {miss.tool}.{miss.func}'s "
                   f"{miss.name}.get({miss.key}, {miss.default}) was a {miss.kind} -- the pair it answered over misses {('unmeasurable' if got is None else f'{got[0]} of {got[1]}')}")
    return "\n".join(out)


def check(quiet: bool = False) -> int:
    found = sites()
    read = reads()
    bad = findings(found, read)
    if not quiet:
        print(report(found))
        print(read_report(read))
        print()
        for line in bad:
            print(f"  FAIL  {line}")
        if not bad:
            print("  ok    every join resolved, every key measured, both halves of the one "
                  "excused collision still true,")
            print("        and every default ruled with its miss measured where a table can "
                  "say")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="ratchet on POPULATION and COLLIDES")
    ap.add_argument("--tool", help="one tool's joins, with every line named")
    ap.add_argument("--reads", action="store_true",
                    help="the read side (#227): the three shapes and every default ruled")
    args = ap.parse_args(argv)

    if args.reads:
        print(read_report())
        return 0
    if args.tool:
        found = [s for s in sites() if s.tool == args.tool]
        if not found:
            print(f"{args.tool} builds no lossy column-keyed lookup")
            return 0
        print(report(found, whole=False))
        return 0
    if args.check:
        return check()
    print(report())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
