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

    python tools/join_keys.py                 # the enumeration, one line per group
    python tools/join_keys.py --check         # the ratchet
    python tools/join_keys.py --tool command_survey
"""
from __future__ import annotations

import argparse
import ast
import collections
import csv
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

    __slots__ = ("tool", "func", "cols", "source", "where", "shape", "line")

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

    __slots__ = ("tool", "func", "cols", "source", "where", "spec", "note")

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

    __slots__ = ("tool", "func", "cols", "reads", "keys", "rows", "agree", "why")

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

    __slots__ = ("spec", "cols", "reads", "keys", "rows", "agree", "why")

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
    "sites": 91,
    "groups": 66,
    "files": 30,
    "accumulators": 5,
    "measured": 61,
    "tables": 62,
    "colliding": 1,
}

KEYED = (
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
    Keyed('convert32_survey', 'read_env', ('key',), "csv.DictReader(fh, delimiter='\\t')", '',
          'asset:convert32-env.tsv'),
    Keyed('dialogpos_survey', 'pane_residual', ('case', 'what'),
          "read_tsv('stackwin-geometry.tsv')", '', 'asset:stackwin-geometry.tsv'),
    Keyed('empty_cells', 'check', ('label',), '_read_tsv(EFFECTS)', '',
          'asset:command-effects.tsv'),
    Keyed('empty_cells', 'popup_join', ('label',), '_read_tsv(path)', "r['kind'] == 'item'",
          'asset:roi-popup.tsv|item'),
    Keyed('image_census', 'envs', ('what',), "_read(f'image-census-env.{k}.tsv')", '',
          'asset:image-census-env.*.tsv'),
    Keyed('image_census', 'findings', ('label',), "T[f'armed.{spec}']", '',
          'asset:image-census.armed.*.tsv'),
    Keyed('image_census', 'findings', ('label',), "T[f'pristine.{spec}']", '',
          'asset:image-census.pristine.*.tsv'),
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
    Keyed('native_filedialog', 'check', ('case',), 'parsed[1]', '', 'asset:open-dialog-arm.tsv'),
    Keyed('native_filedialog', 'check', ('key',), 'parsed[1]', '', 'asset:open-dialog-env.tsv'),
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
    Keyed('pfr_survey', 'compare', ('group', 'case'), 'rows(REFERENCE)', '',
          'asset:pfr-reference.tsv'),
    Keyed('pfr_survey', 'measurer', ('case',), 'rows(REFERENCE)', "r['group'] == 'advance'",
          'asset:pfr-reference.tsv|advance'),
    Keyed('qt_origins', 'check', ('why', 'key'), 'read()', '', 'asset:qt-menu-origins.tsv'),
    Keyed('qt_origins', 'predict', ('key',), 'subjects', '', 'live',
          "built from PyFiji's own QMenus, keyed on the index path the model assigns ",
          'and never on a label -- the rule, applied'),
    Keyed('recorded_defaults', 'check', ('label',), 'mfk.load()', '', 'asset:macro-fork.tsv'),
    Keyed('recorded_defaults', 'effects_by_label', ('label',), '_read_tsv(path)', '',
          'asset:command-effects.tsv'),
    Keyed('roi_bounds_survey', 'pane_overlay', ('label',), 'cs.effects()', '',
          'asset:command-effects.tsv'),
    Keyed('sampled_cells', '_read', ('label',), "csv.DictReader(handle, delimiter='\\t')", '',
          'asset:command-effects.tsv'),
    Keyed('sampled_cells', 'census', ('label',), 'census_mod.load()', "e['reproduces'] == 'no'",
          'asset:cell-reproducibility.tsv|unreproduced'),
    Keyed('settle_and_sweep', 'env', ('key',), '_read(ENV)', '',
          'asset:settle-and-sweep-env.tsv'),
    Keyed('smfret_reference', 'compare', ('key',), "_tsv(OUT / 'traces-header.tsv')", '',
          'asset:smfret-reference/traces-header.tsv'),
    Keyed('smfret_reference', 'compare', ('suffix',), "_tsv(OUT / 'output-manifest.tsv')", '',
          'asset:smfret-reference/output-manifest.tsv'),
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


def _scan(src: str, tool: str) -> tuple[list[Site], list[Site]]:
    """(lossy sites, accumulators) in one module's source, in line order."""
    tree = ast.parse(src)
    owner: dict[int, str] = {}
    for fn in ast.walk(tree):
        if isinstance(fn, ast.FunctionDef):
            for sub in ast.walk(fn):
                owner[id(sub)] = fn.name
    lossy: list[Site] = []
    accum: list[Site] = []
    for node in ast.walk(tree):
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
                lossy.append(Site(tool, owner.get(id(node), ""), cols,
                                  ast.unparse(gen.iter),
                                  " and ".join(ast.unparse(i) for g in node.generators
                                               for i in g.ifs),
                                  "comp", node.lineno))
                break
        # `dict((r["k"], v) for r in T)` -- the same lossy build spelled as a call. **Zero in
        # this tree today**, and read for anyway: a shape that is absent is not a shape that
        # cannot arrive, and the whole point of deriving the population is that the next one
        # shows up without anybody remembering #192.
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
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
                lossy.append(Site(tool, owner.get(id(node), ""), cols,
                                  ast.unparse(gen.iter),
                                  " and ".join(ast.unparse(i) for g in inner.generators
                                               for i in g.ifs),
                                  "dict()", node.lineno))
                break
        if isinstance(node, ast.For) and isinstance(node.target, ast.Name):
            for sub in ast.walk(node):
                if not (isinstance(sub, ast.Assign) and len(sub.targets) == 1
                        and isinstance(sub.targets[0], ast.Subscript)):
                    continue
                got = _chain(sub.targets[0], node.target.id)
                if got is None:
                    continue
                name, cols = got
                site = Site(tool, owner.get(id(sub), ""), cols, ast.unparse(node.iter),
                            "", "loop", sub.lineno)
                (accum if _accumulates(sub.value, name) else lossy).append(site)
    return sorted(lossy, key=lambda s: s.line), sorted(accum, key=lambda s: s.line)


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


def read_asset(path: pathlib.Path) -> list[dict[str, str]]:
    return parse_tsv(io.open(path, encoding="utf-8", newline="").read())


def read_old(relative: str) -> list[dict[str, str]]:
    import subprocess
    ref = _old_ref()
    proc = subprocess.run(["git", "show", f"{ref}:{relative}"], cwd=str(ROOT),
                          capture_output=True, encoding="utf-8")
    if proc.returncode or not proc.stdout:
        raise OSError(f"{relative} is not readable at {ref}: {(proc.stderr or '')[:120]}")
    return parse_tsv(proc.stdout)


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

    __slots__ = ("table", "cols", "where", "group", "rows", "distinct", "colliding", "in_rows",
                 "worst")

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


def findings(found: list[Site] | None = None) -> list[str]:
    """Every complaint, tagged, so a test can assert WHICH one fired."""
    bad: list[str] = []
    found = sites() if found is None else found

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
    for keyed, members in seen["matched"]:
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
    return bad


def report(found: list[Site] | None = None, whole: bool = True) -> str:
    found = sites() if found is None else found
    rows = enumeration(found)
    out = ["JOIN KEYS: which lookups key on a column that is actually a key (#192)", ""]
    out.append("  A lossy column-keyed build keeps whichever row loaded LAST. This is every one")
    out.append("  of them in tools/, derived from the AST, with its table's key measured.")
    out.append("")
    out.append("  %-40s %-16s %-38s %6s %6s %5s"
               % ("site", "key", "table", "rows", "uniq", "coll"))
    for site, lines, cols, spec, table, n, uniq, coll in [r[:8] for r in rows]:
        out.append("  %-40s %-16s %-38s %6s %6s %5s%s"
                   % (f"{site}:{lines}"[:40], cols[:16],
                      (table or parse_spec(spec)[0] + ": no committed table")[:38],
                      n or "-", uniq or "-", coll or "-", "  <-- collides" if coll else ""))
    seen = resolve(found)
    out.append("")
    # Filtered only when the report itself is filtered. Two of the five counters live in tools
    # that hold no lossy build at all, so narrowing by the tools present in `found` dropped them
    # from the WHOLE-tree report and it read "3 counter(s)" where the population clause counted
    # five. Found by reading the report rather than by the mutation pass, which is the gap
    # `docs/agents/testing-instruments.md` names: a figure no test asserts.
    shown = {s.tool for s in found}
    excluded = accumulators() if whole else [s for s in accumulators() if s.tool in shown]
    out.append("  %d sites in %d file(s), %d groups, %d measured against %d table(s)"
               % (len(found), len({s.tool for s in found}), len(groups(found)),
                  sum(1 for k, _ in seen["matched"] if k.kind in _MEASURED),
                  len({r[4] for r in rows if r[4]})))
    out.append("  %d counter(s) excluded: the shape without the hazard --" % len(excluded))
    for site in excluded:
        out.append("    %s.%s:%d keyed on %s" % (site.tool, site.func, site.line,
                                                 ".".join(site.cols)))
    for ruled in (NOT_A_KEY if whole else ()):
        out.append("  NOT a key, and pinned so the reading outlives the fix: %s over %s -- "
                   "%d colliding key(s) over %d row(s), %d agreeing on %s"
                   % (".".join(ruled.cols), ruled.spec, ruled.keys, ruled.rows, ruled.agree,
                      ",".join(ruled.reads)))
    for keyed, members in seen["matched"]:
        if keyed.kind in _MEASURED:
            continue
        out.append("  %s.%s:%s -- %s: %s"
                   % (keyed.tool, keyed.func, ",".join(str(s.line) for s in members),
                      keyed.kind, keyed.note))
    return "\n".join(out)


def check(quiet: bool = False) -> int:
    found = sites()
    bad = findings(found)
    if not quiet:
        print(report(found))
        print()
        for line in bad:
            print(f"  FAIL  {line}")
        if not bad:
            print("  ok    every join resolved, every key measured, both halves of the one "
                  "excused collision still true")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="ratchet on POPULATION and COLLIDES")
    ap.add_argument("--tool", help="one tool's joins, with every line named")
    args = ap.parse_args(argv)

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
