"""The 106 rows Fiji's legacy bridge adds, and the derivation that keeps them honest.

[The 103 rows no ij1 mechanism generates, as a measured table that says
so](https://github.com/aseeber/PyFiji/issues/71).

WHAT THESE TESTS CAN AND CANNOT PROVE, WHICH IS THE WHOLE POINT OF THE TICKET
============================================================================
`pyfiji/fiji_bridge_rows.tsv` is measured from **one install on one day** — see
`pyfiji/fiji_bridge`'s docstring on why that is the weakest of the three measured things
in this repo rather than the strongest. So a test that only compared the table against
itself would pass forever and mean nothing, and the interesting failure #71 named is the
one where the table and PyFiji agree while both disagree with the install.

Three tiers, and only the third can see that failure:

  * **against the committed measurement** (`docs/wayfinder/command-inventory.tsv`) — the
    counts, the split, the order, the contiguity. Runs on every checkout.
  * **against the tree PyFiji builds** — every row at the path Fiji has it, every row
    answering a click, the ratchet unmoved. Needs the install; skips and says why.
  * **against the install's own files** — the derivation: all 54 script rows name a file,
    and the file's location implies the row's menu path. This is the tier that goes red
    when the updater runs, and the reason `tools/bridge_rows.py --check` takes an
    `--ijpath`. It read *53 of the 54* until
    [#238](https://github.com/aseeber/PyFiji/issues/238), the 54th living inside a jar in
    `jars/` behind a trade priced at 1323 ms — which was `zipfile`'s price and not the
    question's, and a `bytes.find` pre-test answers it over both jar roots in about 240 ms.
"""
from __future__ import annotations

import collections
import copy
import csv
import pathlib
import sys
import zipfile

import pytest

from pyfiji import fiji_bridge
from pyfiji.ij1 import executer, menus, prefs
from pyfiji.ij1.shortfall import NotTranscribed

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import bridge_rows
import scijava_index

# For `drifted_rows` — #105's install-vs-measurement allowance, which belongs beside the
# tier-3 constants it guards rather than being written out a second time here.
import test_menus

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIJI_APP = pathlib.Path(r"C:\Utility\Fiji.app")

#: The install's own manifest of SciJava plugins -- one JSON object per plugin, with
#: the class and its menu path. The second opinion this repo said the `command:` rows
#: did not have; see
#: `test_the_52_command_rows_are_named_by_the_installs_own_annotation_index`.
INDEX = "META-INF/json/org.scijava.plugin.Plugin"

#: Leaves before and after the bridge, on the team's install. 923 is
#: [#69](https://github.com/aseeber/PyFiji/issues/69)'s number — 501 bare + 36 LUTs + 386
#: from the jar scan — and 105 is the 106 measured rows less the one ij1 already builds.
#:
#: **922 until [#105](https://github.com/aseeber/PyFiji/issues/105)**, which is the ticket
#: for what these two numbers are: the first is a fact about somebody's `plugins/` folder and
#: the second is a fact about the bridge's own committed TSV. Only one of them can go stale
#: when a plugin is installed, and `drifted_rows` in `tests/test_menus.py` is which.
LEAVES_WITH_INSTALL = 923
BRIDGE_LEAVES = 105
LEAVES_WITH_BRIDGE = LEAVES_WITH_INSTALL + BRIDGE_LEAVES


#: **The registry, the menu tree and the ImageJ directory are all put back by
#: `conftest._fresh_menu_bar`**, which this ticket extended from one to three. There is no
#: fixture in this file: a module-local one was written first and then deleted, because the
#: leak it papered over was not this module's — any test that builds a `MainWindow` against
#: an install now registers the bridge's rows, so the reset belongs where the other two
#: already were. 12 tests in four files, then 7 in two, before it was in one place.


#: The two jar scans -- `jar_candidates` (`bytes.find` over every class-path jar for the scripts
#: root) and `scijava_index.index_jars` (the same trick for the annotation index) -- read ~530
#: jars of the live install and were re-run by almost every test, 33 times in all. They are served
#: from a memo only for the **live install**, only while each input they read is still the
#: original object, and only while the class-path jars' own paths, mtimes and sizes are what they
#: were. A fixture install under `tmp_path`, a moved `JAR_SCRIPT_ROOT`, a replaced
#: `class_path`/`jar_scripts`, or a test that needs the scan's own cost (`no_scan_memo`) all
#: bypass it, and a hit is always a copy.
_ORIGINAL_JAR_CANDIDATES = bridge_rows.jar_candidates
_ORIGINAL_INDEX_JARS = scijava_index.index_jars
_ORIGINAL_JAR_INPUTS = (
    (bridge_rows, "JAR_SCRIPT_ROOT", bridge_rows.JAR_SCRIPT_ROOT),
    (bridge_rows, "class_path_jars", bridge_rows.class_path_jars),
    (scijava_index, "class_path", scijava_index.class_path),
    (scijava_index, "INDEX_KEY", scijava_index.INDEX_KEY),
)
_ORIGINAL_CLASS_PATH = scijava_index.class_path
_SCAN_MEMO_ON = [True]


def _memoised_scan(original):
    cache: dict[tuple, object] = {}

    def wrapper(ijpath):
        live = (_SCAN_MEMO_ON[0] and pathlib.Path(ijpath) == FIJI_APP
                and all(getattr(mod, name) is obj for mod, name, obj in _ORIGINAL_JAR_INPUTS))
        if not live:
            return original(ijpath)
        stamps = []
        for jar in _ORIGINAL_CLASS_PATH(ijpath):
            try:
                stat = jar.stat()
            except OSError:
                return original(ijpath)
            stamps.append((str(jar), stat.st_mtime_ns, stat.st_size))
        key = tuple(stamps)
        if key not in cache:
            cache[key] = original(ijpath)
        return copy.deepcopy(cache[key])

    return wrapper


@pytest.fixture(scope="module", autouse=True)
def _memoised_jar_scans():
    """Read the live install's jars once per module rather than once per test that asks."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(bridge_rows, "jar_candidates", _memoised_scan(_ORIGINAL_JAR_CANDIDATES))
        mp.setattr(scijava_index, "index_jars", _memoised_scan(_ORIGINAL_INDEX_JARS))
        yield


@pytest.fixture()
def no_scan_memo():
    """For the one test whose subject is what a scan costs: it must pay for the scan."""
    _SCAN_MEMO_ON[0] = False
    yield
    _SCAN_MEMO_ON[0] = True


def reference():
    with open(ROOT / "docs" / "wayfinder" / "command-inventory.tsv",
                 encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
                if r["menu"] != "<popup>"]


def with_install():
    """Build the tree the way `ui/main_window._build_menus` does, bridge included."""
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    menus.menu_bar()
    added = fiji_bridge.install(menus)
    executer.register_menu_rows()
    return added


def script_files_by_root():
    """The install's qualifying script files, split by the root whose rule names them:
    `plugins/Scripts/`, `plugins/<Dir>/`, and inside a class-path jar under `scripts/`.

    A jar's file belongs to the **jar** root wherever the jar lives, which is the whole
    point of `test_the_three_roots_are_15_37_and_2_files_not_38_15_and_1`.
    """
    def qualifies(base):
        return base.endswith(bridge_rows.SCRIPT_EXTENSIONS) and "_" in base

    scripts_root = FIJI_APP / "plugins" / "Scripts"
    under_scripts = [p for p in scripts_root.rglob("*") if p.is_file() and qualifies(p.name)]
    under_plugins = [p for p in (FIJI_APP / "plugins").rglob("*")
                     if p.is_file() and qualifies(p.name)
                     and scripts_root not in p.parents]
    in_jars = [n[len(bridge_rows.JAR_SCRIPT_ROOT):]
               for names in bridge_rows.jar_scripts(str(FIJI_APP)).values()
               for n in names if qualifies(n.rsplit("/", 1)[-1])]
    return under_scripts, under_plugins, in_jars


def needs_install():
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — the bridge ships inside the install, "
                    f"so with no install there are no bridge rows to check")


# ===========================================================================
# 1. The table, against the committed measurement
# ===========================================================================

def test_the_committed_table_is_the_measurements_own():
    """139 lines, and every count `tools/bridge_rows.EXPECTED` names.

    The tool's `--check` asserts this too; the test exists so a checkout with no install
    still fails on a hand-edit, and so the numbers are readable from the suite.
    """
    table = bridge_rows.rows()
    assert bridge_rows.counts(table) == bridge_rows.EXPECTED
    with open(bridge_rows.TABLE, encoding="utf-8", newline="") as _fh:
        assert bridge_rows.render(table) == _fh.read()


def test_the_106_split_into_two_refusal_classes_by_the_entrys_shape():
    """**52 `command:` and 54 `script:`**, which is
    [ADR 0018](../docs/adr/0018-refusal-classes.md)'s partition arriving with rows.

    The count that needs saying out loud is the one that looks like a discrepancy:
    `command-inventory.tsv` holds **56** entries beginning `script:` over these 54 rows,
    because `Help ▸ Examples ▸ JavaScript ▸ Plasma Cloud` and its `Java` sibling are two
    of #70's `addExample` rows and `Menus.getCommands()` is keyed by **label**, which
    `Plugins ▸ Examples ▸ Plasma Cloud` shares. So one entry serves three rows.
    [#67](https://github.com/aseeber/PyFiji/issues/67) predicted exactly this.
    """
    table = [r for r in fiji_bridge.rows() if r["kind"] == "item"]
    assert len(table) == 106
    assert sum(1 for r in table if r["entry"].startswith("command:")) == 52
    assert sum(1 for r in table if r["entry"].startswith("script:")) == 54

    entries = [r["entry"] for r in reference() if r["entry"].startswith("script:")]
    assert len(entries) == 56, "56 entries over 54 rows -- two labels are shared"
    dupes = [e for e, n in collections.Counter(entries).items() if n > 1]
    assert dupes == ["script:Examples/Plasma_Cloud.rb"]


def test_the_language_census_counts_files_and_prints_rows_beside_them():
    """[#169](https://github.com/aseeber/PyFiji/issues/169) — which denominator, and both printed.

    A **language** count answers *"what mechanisms are owed"*, and one file is one interpreter's
    work, so it counts files: 54, of which 44 want a foreign engine. The **row** count answers
    *"how many rows a user can click"* and is 56. They differ on `.rb` alone, by two, and the
    two are the `Help ▸ Examples ▸ … ▸ Plasma Cloud` siblings of the test above — `addExample`
    rows whose label collides, not bridge rows.

    Both are asserted here and both are printed by `--check`, so neither can be quoted as the
    other. Map #140's five counts were the file figures with `.rb` read off the rows.
    """
    census = bridge_rows.language_census(fiji_bridge.rows(), reference())
    assert census == {
        ".py": (16, 16), ".bsh": (10, 10), ".ijm": (9, 9), ".js": (7, 7),
        ".clj": (6, 6), ".rb": (5, 7), ".java": (1, 1),
    }
    files = sum(f for f, _r in census.values())
    rows_ = sum(r for _f, r in census.values())
    assert (files, rows_) == (54, 56)
    foreign = sum(f for e, (f, _r) in census.items()
                  if e not in bridge_rows.NOT_A_FOREIGN_ENGINE)
    assert foreign == 44

    # The gap is `.rb` and nothing else, and it is those two rows by name.
    assert [e for e, (f, r) in census.items() if f != r] == [".rb"]
    borrowed = [r["path"] for r in reference()
                if r["entry"] == "script:Examples/Plasma_Cloud.rb"
                and r["generator"] == "examples"]
    assert borrowed == ["Help > Examples > JavaScript > Plasma Cloud",
                        "Help > Examples > Java > Plasma Cloud"]

    # `--check` asserts the same table, so a language arriving on an update site fails the
    # tool as well as this file rather than only widening a number nobody reads.
    assert bridge_rows.LANGUAGE_FILES == {e: f for e, (f, _r) in census.items()}
    assert bridge_rows.LANGUAGE_ROWS == {e: r for e, (_f, r) in census.items()}
    assert bridge_rows.render_census(census)[-1].startswith("  44 foreign-engine files")


def test_every_bridge_block_is_a_contiguous_suffix_of_its_submenu():
    """Why `fiji_bridge.install` may **append** rather than insert at an index.

    The bridge runs after `Menus.addMenuBar` has finished, so its rows are always last.
    Asserted per parent rather than assumed, because PyFiji's indices are *lower* than
    Fiji's — six rows that sit before these blocks are still absent — and appending is
    only faithful if nothing of Fiji's comes after them.
    """
    inv = reference()
    kids = collections.defaultdict(list)
    for r in inv:
        kids[r["path"].rsplit(" > ", 1)[0]].append(r)
    # **The bridge's own submenu titles count too**, and asking the `generator` column
    # would miss them: `Plugins ▸ BigDataViewer ▸ Deprecated` is `generator=submenu` like
    # every other submenu, and it sits at index 7 in the middle of that block. So the test
    # asks the table, which is where the two kinds are already told apart.
    #
    # **And the one exception is the one row the bridge does not add**, which is what makes
    # the property exact rather than nearly true. `Plugins ▸ wrmtrck ▸ Stack Deflicker` is
    # at index **0** of a two-row submenu, a prefix and not a suffix — because ij1's own
    # `installUserPlugin` put it there and the bridge only replaced its entry. So the rule
    # is *"every row the bridge adds is in a suffix"*, and `ij1=yes` is excluded here for
    # the same reason `install` skips it.
    mine_paths = {r["parent"] + " > " + r["label"] for r in fiji_bridge.rows()
                  if r["kind"] != "separator" and not r["ij1"]}
    parents = {r["parent"] for r in fiji_bridge.rows() if not r["ij1"]}
    assert len(parents) == 37, "38 parents, less the one whose only row is ij1's"
    for parent in parents:
        rows = sorted(kids[parent], key=lambda r: int(r["idx"]))
        mine = [i for i, r in enumerate(rows) if r["path"] in mine_paths]
        if not mine:
            continue                     # a parent holding only bridge submenus
        assert mine == list(range(mine[0], len(rows))), (
            f"{parent}: the bridge's rows are not a suffix")


def test_the_order_within_a_block_is_not_derivable_which_is_why_there_is_a_table():
    """**17 of 21 blocks are in `String.compareTo` order and 4 are not.**

    This is the measurement that decided the ticket. 54 of the 106 rows have their label
    and path derivable from a file in the install (see section 3), so a generator was the
    obvious answer — but four counterexamples kill the ordering rule, and a generator that
    got 54 labels right and put them in the wrong places would be worse than a table,
    because it would *look* generated.
    """
    inv = reference()
    blocks = collections.defaultdict(list)
    for r in inv:
        if r["generator"] == "scijava":
            blocks[r["path"].rsplit(" > ", 1)[0]].append(r["label"])
    multi = {p: labs for p, labs in blocks.items() if len(labs) > 1}
    unsorted_ = {p for p, labs in multi.items() if labs != sorted(labs)}
    assert len(multi) == 21
    assert len(unsorted_) == 4
    assert unsorted_ == {"File > Import", "Edit > Options", "Plugins > Utilities",
                         "Plugins > Sandbox"}


def test_the_block_opening_separator_is_only_emitted_when_there_is_one():
    """The one guard mutation testing could not kill from the real measurement.

    All 24 blocks that have a preceding row have a **separator** before them, so no real
    input distinguishes `if prev and prev[0]["kind"] == "separator"` from `if prev`. That
    makes the line untested rather than unreachable — a different install could put a real
    row there — so this feeds `rows()` a synthetic inventory with both shapes and checks
    the separator appears in one and not the other.
    """
    def inv(prev_kind):
        return [
            {"path": "Edit > Thing", "idx": "0", "kind": prev_kind, "label": "Thing",
             "entry": "ij.plugin.Thing", "generator": "props"},
            {"path": "Edit > Bridged", "idx": "1", "kind": "item", "label": "Bridged",
             "entry": "command:org.scijava.Bridged", "generator": "scijava"},
        ]
    with_sep = bridge_rows.rows(inv("separator"))
    assert [r["kind"] for r in with_sep] == ["separator", "item"]
    without = bridge_rows.rows(inv("item"))
    assert [r["kind"] for r in without] == ["item"]


def test_a_trailing_space_in_a_label_survives_the_read():
    """Three labels end in a space, and stripping any of them invents a row.

    `Spirals_.ijm` is `Spirals ` on Fiji's bar, `chess_.py` is `chess ` and
    `downsample_.js` is `downsample `, because SciJava does **not** trim where
    `Menus.installMacro` does. #69 reported the last two as *"on Fiji's bar nowhere"* for
    exactly this reason — it was looking for the trimmed label.
    """
    labels = {r["label"] for r in fiji_bridge.rows()}
    for lab in ("Spirals ", "chess ", "downsample "):
        assert lab in labels
        assert lab.strip() not in labels


def test_the_gitattributes_rule_exists():
    """The table's bytes are compared, so `core.autocrlf` must not touch it.

    Same argument as `IJ_Props.txt`'s rule and one more of its own: the trailing spaces
    above are content, not whitespace to tidy.
    """
    text = (ROOT / ".gitattributes").read_text(encoding="utf-8")
    assert "src/pyfiji/fiji_bridge_rows.tsv -text" in text


# ===========================================================================
# 2. The tree, against the reference — needs the install
# ===========================================================================

def test_the_bridge_adds_105_leaves_of_its_106_rows():
    """923 leaves become 1028, and the missing one is the row ij1 already builds.

    The **added** count is the assertion; the floor it starts from is a fact about this
    desktop's `plugins/` folder, so it carries #105's per-row allowance. That split is the
    point: a bridge that added 101 rows fails here whatever anybody installs.
    """
    needs_install()
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    before = {p for p, i in menus.menu_bar().leaves()
              if not isinstance(i, menus.Menu) and not i.separator}
    gained = test_menus.drifted_rows().gained
    assert len(before) == LEAVES_WITH_INSTALL + len(gained), (
        f"{len(gained)} row(s) arrived after the walk: {[r.label for r in gained]}")
    added = fiji_bridge.install(menus)
    after = {p for p, i in menus.menu_bar().leaves()
             if not isinstance(i, menus.Menu) and not i.separator}
    assert added == BRIDGE_LEAVES
    assert len(after) == LEAVES_WITH_BRIDGE + len(gained)
    prefs.reset()


def test_the_one_row_ij1_also_generates_is_not_added_twice():
    """`Plugins ▸ wrmtrck ▸ Stack Deflicker` — the ticket's title is false for this row.

    `Menus.installUserPlugin` builds it out of `plugins/wrmtrck/Stack_Deflicker.class`,
    one of #69's two loose-class rows, so it is on the bar **before** the bridge runs.
    Fiji's bridge then overwrites its command-table entry with the sibling `.java` path,
    and `install` reproduces that: the entry moves, the row does not double.
    """
    needs_install()
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    path = bridge_rows.ALSO_IJ1[0]
    assert path == "Plugins > wrmtrck > Stack Deflicker"
    before = [p for p, _i in menus.menu_bar().leaves() if p == path]
    assert len(before) == 1, "ij1's own scan should already have built it"
    assert menus.get_commands()["Stack Deflicker"] == "wrmtrck.Stack_Deflicker"
    fiji_bridge.install(menus)
    after = [p for p, _i in menus.menu_bar().leaves() if p == path]
    assert len(after) == 1, "the bridge must not add a second one"
    assert menus.get_commands()["Stack Deflicker"] == \
        "script:wrmtrck/Stack_Deflicker.java", "but the entry is the bridge's"
    prefs.reset()


def test_every_bridge_row_lands_where_fiji_has_it_with_the_entry_fiji_has():
    """All 103, per row, against `command-inventory.tsv` — path, label and entry."""
    needs_install()
    with_install()
    shown = {p for p, _i in menus.menu_bar().leaves()}
    ref = {r["path"]: r for r in reference()}
    commands = menus.get_commands()
    for r in fiji_bridge.rows():
        if r["kind"] == "separator":
            continue
        path = r["parent"] + " > " + r["label"]
        assert path in shown, f"{path} is not on the built tree"
        assert path in ref, f"{path} is not a row Fiji has"
        if r["kind"] == "submenu":
            # A submenu title has no command-table entry, in Fiji either — 12 of the 139
            # lines are the submenus the bridge creates, and `Image ▸ Axes` is one whole
            # drop-down that exists for a single row.
            assert r["entry"] == ref[path]["entry"] == ""
            continue
        assert commands[r["label"]] == r["entry"] == ref[path]["entry"]
    prefs.reset()


def test_the_bridge_invents_nothing_and_what_is_left_has_an_owner():
    """No path PyFiji shows that Fiji does not — and the 7 still absent are named.

    Five come from a `plugins.config` inside a jar in **`jars/`**, which
    `Menus.getPlugins()` never lists (its underscore test excludes both jars anyway);
    `Plugins ▸ Install PlugIn...` is declared in no config anywhere; and
    `Plugins ▸ Shortcuts ▸ *recent commands` is `IJ_Prefs.txt`'s `plugin03`, which names a
    class the preferences reader cannot resolve. See `docs/wayfinder/bridge-rows.md`.

    Two families are excluded rather than listed, and neither is the bridge's:
    `Plugins ▸ Macros`' four rows come from `installStartupMacroSet`, which
    `ui/main_window` calls and this tier does not, and `Plugins ▸ Shortcuts`' three `*`
    rows come from the **team's** `IJ_Prefs.txt`, which the suite deliberately does not
    load (`BARE_LEAVES` 501 against `LEAVES_WITH_TEAM_PREFS` 519 in `test_menus.py`).
    """
    needs_install()
    with_install()
    shown = {p for p, i in menus.menu_bar().leaves() if not i.separator}
    ref = {r["path"] for r in reference() if r["kind"] != "separator"}
    # **A row the install gained after the walk is the reference being stale, not PyFiji
    # inventing anything** (#105). Subtracted by its own label, so a row PyFiji makes up out
    # of nothing — which appears in neither the measurement nor the install — still fails.
    drifted = {r.label for r in test_menus.drifted_rows().gained}
    invented = {p for p in shown if p not in ref and " > " in p
                and not p.startswith("File > Open Recent")
                and p.rsplit(" > ", 1)[-1] not in drifted}
    assert invented == set(), f"PyFiji shows rows Fiji does not: {sorted(invented)}"
    missing = {p for p in ref if p not in shown
               and not p.startswith("File > Open Recent")
               and not p.startswith("Plugins > Macros > ")
               and not p.startswith("Plugins > Shortcuts > *Z")
               and not p.startswith("Plugins > Shortcuts > *T")
               and not p.startswith("Plugins > Shortcuts > *P")}
    assert missing == {
        "File > Import > N5",
        "File > Open Samples > Tracks for TrackMate (807K)",
        "Plugins > Tracking > TrackMate",
        "Plugins > Tracking > Load a TrackMate file",
        "Plugins > Tracking > Manual tracking with TrackMate",
        "Plugins > Install PlugIn...",
        "Plugins > Shortcuts > *recent commands",
    }
    prefs.reset()


def test_a_bridge_row_whose_submenu_the_install_lacks_is_simply_absent():
    """ADR 0017's **middle** tier, and the branch that nearly got deleted.

    #75's synthetic fixture install has a `plugins/` folder — so the bridge's gate opens —
    but not the jars whose `plugins.config` creates `Plugins ▸ BigDataViewer`,
    `Plugins ▸ Analyze` and the rest. Those rows have no parent to hang from, and skipping
    them is what ADR 0017 §4 asks: a row an install does not supply is absent, not
    invented.

    This tier exists because a mutant that removed `install`'s `parent is None` branch
    survived every test in this file and then failed the full suite in `test_ij_path.py`.
    A surviving mutant can mean the tests are thin rather than the line dead.
    """
    fixture = ROOT / "docs" / "wayfinder" / "ij-fixture"
    assert (fixture / "plugins").is_dir(), "the committed fixture is this tier's install"
    prefs.reset()
    prefs.set_home_dir(str(fixture))
    menus.menu_bar()
    assert menus.get_plugins() is not None, "the gate opens, so the bridge runs"
    added = fiji_bridge.install(menus)
    # Fewer than the 102 the team's install takes, and every one that landed is at a path
    # the fixture really has — the assertion is that nothing was invented, not the count.
    assert 0 < added < BRIDGE_LEAVES
    shown = {p for p, _i in menus.menu_bar().leaves()}
    for r in fiji_bridge.rows():
        if r["kind"] != "item" or r["ij1"]:
            continue
        path = r["parent"] + " > " + r["label"]
        if path in shown:
            assert r["parent"] in shown or " > " not in r["parent"]
    assert "Plugins > BigDataViewer > Open XML/HDF5" not in shown
    assert "Edit > Options > ImageJ2..." in shown, "an ij1 submenu's rows still land"
    prefs.reset()


def test_no_install_means_no_bridge_rows(tmp_path):
    """ADR 0017 §4: a row an install supplies is **absent** with no install.

    The bridge is `imagej-legacy`, which ships inside the install, so
    `ui/main_window._build_menus` gates the call on `menus.get_plugins()`. Without that
    gate a bare checkout would show `Edit ▸ Options ▸ ImageJ2...` with no Fiji present —
    a row PyFiji invents, which is the one thing `command_survey --check` exists to catch.
    """
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    menus.menu_bar()
    assert menus.get_plugins() is None, "no plugins/ means no scan and no bridge"
    # The `Window` menu is the clearest case, and the one three files here got wrong: bare,
    # it is ij1's five rows and the trailing separator — the six `WINDOW_MENU_ITEMS` counts
    # — and `Console` is absent because the bridge that supplies it ships in the install.
    # That is ij1's behaviour with no install, not a shortfall, and not a missing runtime
    # mechanism. `tests/test_menu_popup_vs_fiji.py` reads this shorter menu; the install
    # tier below reads all eight rows.
    assert [i.label for i in menus.find_menu("Window").items] == \
        ["Show All", "Main Window [enter]", "Put Behind [tab]", "Cascade", "Tile", "-"]
    prefs.reset()


# ===========================================================================
# 3. The derivation — the tier that can see the install
# ===========================================================================

def test_all_54_script_rows_are_the_installs_own_files():
    """**The check the ticket asked for**, and the only one that sees the third state.

    A `script:` entry is a path, and the file's own location implies the row's menu path
    from one of three roots. Run forward over the install it reproduces **all 54** rows
    exactly and invents nothing.

    **The name of this test carried a 53 until
    [#238](https://github.com/aseeber/PyFiji/issues/238)**, and the missing row was
    `Image ▸ Adjust ▸ Manual Threshold...` inside `jars/imagej-legacy-1.2.0.jar`, held out
    of reach by a trade priced at 1323 ms. The price was `zipfile`'s and not the question's:
    a `bytes.find` pre-test answers the same question over both class-path jar roots in
    about 240 ms, so the exemption is gone and so is the number in this name.
    """
    needs_install()
    derived = bridge_rows.derive(str(FIJI_APP))
    want = {r["parent"] + " > " + r["label"]: r["entry"]
            for r in fiji_bridge.rows() if r["entry"].startswith("script:")}
    assert len(want) == 54
    assert set(derived) - set(want) == set(), "the derivation invents no row"
    assert set(want) - set(derived) == set(), "and misses none of them"
    for path, entry in derived.items():
        assert want[path] == entry


def test_the_three_roots_are_15_37_and_2_files_not_38_15_and_1():
    """**A correction, and it is a classification error rather than a count error.**

    `pyfiji/fiji_bridge`'s docstring read *"38 under `plugins/<Dir>/`, 15 under
    `plugins/Scripts/<menu path>/`, and one inside a jar at `scripts/<menu path>/`"* until
    #238 corrected it; the tuple below is in this helper's order, `Scripts` first. The
    total was right and the split was not: `plugins/Correct_3D_Drift-1.0.6.jar` sits under
    `plugins/`, but the *file* it contributes lives inside the archive at
    `scripts/Plugins/Registration/Correct_3D_drift.py`, and its menu path comes from the
    jar's own `scripts/` prefix rather than from the directory the jar happens to be in.

    Counting it as a directory file is what made the jar root look like it held exactly one
    file, which is what made a one-row exemption look cheap.
    """
    needs_install()
    a, b, c = script_files_by_root()
    assert (len(a), len(b), len(c)) == (15, 37, 2)
    assert len(a) + len(b) + len(c) == 54 == bridge_rows.EXPECTED["script_rows"]
    assert sorted(c) == ["Image/Adjust/Manual_Threshold....js",
                         "Plugins/Registration/Correct_3D_drift.py"]


def test_no_menu_path_is_produced_by_two_roots_so_the_overwrite_never_chooses():
    """`derive` writes `found[path] = entry`, so a path two roots both produce is decided
    by walk order — the directories, then `jars/`, then `plugins/`.

    **Nothing on this install exercises that**, and it is measured rather than assumed for
    the same reason `rows()` feeds its separator guard a synthetic inventory: a rule no
    input reaches is a rule nobody has read. 15 + 37 + 2 qualifying **files** produce 54
    distinct **paths**, so the last-writer-wins line has never had to choose — and the day
    it does, the two numbers part company here before a row silently changes its target.
    """
    needs_install()
    a, b, c = script_files_by_root()
    derived = bridge_rows.derive(str(FIJI_APP))
    assert len(a) + len(b) + len(c) == len(derived) == 54


def test_the_bytes_pre_test_does_not_change_the_answer(tmp_path):
    """`jar_candidates` tests each class-path jar's bytes for `JAR_SCRIPT_ROOT` before
    opening any zip, and `jar_scripts` anchors the same string with `startswith`.

    The false positive that gap produces must cost nothing but the zip open that disproves
    it. **The witness here is planted from the shape the real install actually has**:
    `plugins/bigwarp_fiji-7.0.7.jar` carries a directory member named `bigwarp/scripts/`,
    whose bytes answer the substring test and whose name is not a prefix match. The
    fixture spells the same shape so this reading is checked on a checkout with no install.
    """
    app = tmp_path / "Fiji.app"
    (app / "jars").mkdir(parents=True)
    (app / "plugins").mkdir(parents=True)
    with zipfile.ZipFile(app / "jars" / "real-1.0.0.jar", "w") as z:
        z.writestr(bridge_rows.JAR_SCRIPT_ROOT + "Image/Adjust/Manual_Threshold....js", "//")
    with zipfile.ZipFile(app / "plugins" / "liar-1.0.0.jar", "w") as z:
        z.writestr("nested/" + bridge_rows.JAR_SCRIPT_ROOT, b"")
        z.writestr("nested/" + bridge_rows.JAR_SCRIPT_ROOT + "Not_A_Row.py", "#")
    with zipfile.ZipFile(app / "plugins" / "quiet-1.0.0.jar", "w") as z:
        z.writestr("only/classes/Thing.class", b"\xca\xfe\xba\xbe")
    # **A candidate whose bytes lie past any bounded read.** The pre-test must read the whole
    # jar: every real jar on this install answers within its first few kilobytes, so a
    # `fh.read(4096)` is individually deletable with the module green — #238's mutant 1, the
    # shape `docs/agents/testing-instruments.md` calls *a narrowing the corpus holds no near
    # miss for*. This member sits behind 64 KB of stored padding, so the bounded read misses
    # it and drops a row, which is the pre-test's one fatal failure.
    with zipfile.ZipFile(app / "jars" / "padded-1.0.0.jar", "w") as z:
        z.writestr("aaa/padding.bin", b"\x00" * 65536, zipfile.ZIP_STORED)
        z.writestr(bridge_rows.JAR_SCRIPT_ROOT + "Analyze/Late_Row.py", "#")
    # **A candidate the zip open disproves by failing.** Its bytes carry the needle and it is
    # not an archive at all, so `jar_scripts` skips it — and skipping is not the same as
    # recording it with no members, which is #238's mutant 9.
    (app / "plugins" / "corrupt-1.0.0.jar").write_bytes(
        b"this is not a zip, but it does say " + bridge_rows.JAR_SCRIPT_ROOT.encode())

    def names(js):
        return sorted(pathlib.Path(j).name for j in js)

    assert names(bridge_rows.jar_candidates(str(app))) == [
        "corrupt-1.0.0.jar", "liar-1.0.0.jar", "padded-1.0.0.jar", "real-1.0.0.jar"]
    assert names(bridge_rows.jar_scripts(str(app))) == [
        "padded-1.0.0.jar", "real-1.0.0.jar"]
    assert bridge_rows.derive(str(app)) == {
        "Image > Adjust > Manual Threshold...":
            "script:Image/Adjust/Manual_Threshold....js",
        "Analyze > Late Row": "script:Analyze/Late_Row.py"}


def test_all_three_jar_readings_are_the_one_constant(tmp_path, monkeypatch):
    """**The pre-test's one fatal failure is a false negative, and this is what forbids it.**

    A jar's member names are stored literally in its bytes, so a needle no stricter than the
    prefix `jar_scripts` anchors cannot miss a jar. Narrow just the needle — `b"/scripts/"`,
    a zip local-header prefix — and the sweep starts losing rows *silently*, which is the one
    thing the old one-row exemption at least made visible.

    So this moves `JAR_SCRIPT_ROOT` instead of reading the source for it: three readings
    depend on it — the needle, the `startswith`, and the slice that strips it — and a literal
    left behind in any one of them puts the three out of step, which is exactly what a mutant
    would do. Behavioural, because a source-text assertion cannot tell a literal from a
    constant when the two happen to be equal.
    """
    assert bridge_rows.JAR_SCRIPT_ROOT == "scripts/"
    monkeypatch.setattr(bridge_rows, "JAR_SCRIPT_ROOT", "elsewhere/")
    app = tmp_path / "Fiji.app"
    (app / "jars").mkdir(parents=True)
    (app / "plugins").mkdir(parents=True)
    with zipfile.ZipFile(app / "jars" / "moved-1.0.0.jar", "w") as z:
        z.writestr("elsewhere/Image/Adjust/Manual_Threshold....js", "//")
    with zipfile.ZipFile(app / "plugins" / "old-1.0.0.jar", "w") as z:
        z.writestr("scripts/Plugins/Was_A_Row.py", "#")

    assert [pathlib.Path(j).name for j in bridge_rows.jar_scripts(str(app))] \
        == ["moved-1.0.0.jar"], "a literal in either reader would keep the old jar"
    assert bridge_rows.derive(str(app)) == {
        "Image > Adjust > Manual Threshold...":
            "script:Image/Adjust/Manual_Threshold....js"}, "and the slice strips the new one"


def test_the_pre_test_and_the_naive_sweep_name_the_same_jars_on_the_real_install(no_scan_memo):
    """The equivalence the trade rests on, taken against the install rather than a fixture.

    `--jar-sweep` is the flag that re-takes it, and its `ok` is this assertion: the two
    readers must agree jar for jar and member for member. The timings in `derive`'s
    docstring are facts about a disk on a day and cannot have an oracle; **this** is the
    half that can, and it is what makes the trade checkable rather than remembered.
    """
    needs_install()
    lines, ok = bridge_rows.jar_sweep_report(str(FIJI_APP), repeats=1)
    assert ok, "\n".join(lines)
    assert "the two readers agree: yes" in [ln.strip() for ln in lines]
    carrying = bridge_rows.jar_scripts(str(FIJI_APP))
    candidates = bridge_rows.jar_candidates(str(FIJI_APP))
    assert set(carrying) <= set(candidates), "the confirm never adds a jar the pre-test missed"
    assert len(candidates) - len(carrying) == 1, "one live false positive, and it costs a zip open"

    # **Every duration it prints is a duration**, which the first draft's was not: the confirm
    # step was reported as `both - pre`, two independent minima, and it printed -10.3 ms. A
    # number that can be negative is not a measurement, and nothing but this would have said so.
    times = [float(ln.split(" ms ")[0].split()[-1]) for ln in lines if " ms " in ln]
    assert len(times) == 4 and all(t > 0 for t in times), lines


def test_the_check_says_106_of_106_out_loud(capsys):
    """**The coverage sentence is the whole output of this half, so it is asserted.**

    A `--check --ijpath` that compared everything and a `--check --ijpath` that compared
    three rows are the same exit code; #199 wrote the coverage figure into the line for
    exactly that reason, and until #238 nothing read the line back. A mutation pass makes
    the gap plain — `scripts = len(want) - 1` restores the old under-report and every test
    in this file stayed green.
    """
    needs_install()
    assert bridge_rows.main(["--check", "--ijpath", str(FIJI_APP)]) == 0
    out = capsys.readouterr().out
    assert "all 106 of its 106 leaves are the install's own" in out
    assert "54 script rows from its directories and jars" in out
    assert "52 command rows from its annotation index" in out


def test_the_jar_sweep_reports_a_disagreement_and_exits_nonzero(tmp_path, monkeypatch,
                                                                capsys):
    """`--jar-sweep`'s `ok` is the only part of the trade that is not a timing, so it is the
    only part that can be checked — and a comparison nothing exercises is a comparison
    hardwired to `True` for all anybody can tell (#238's mutants 17, 18 and 20).

    Two disagreements, because `ok` has two halves and each survives the other's absence:
    a jar the pre-test loses (the **keys** differ), and a jar whose members the two readers
    read differently (the keys agree and the **values** do not, which is what a divergence
    between `jar_scripts`' predicate and the report's own would look like).
    """
    app = tmp_path / "Fiji.app"
    (app / "jars").mkdir(parents=True)
    (app / "plugins").mkdir(parents=True)
    with zipfile.ZipFile(app / "jars" / "real-1.0.0.jar", "w") as z:
        z.writestr(bridge_rows.JAR_SCRIPT_ROOT + "Image/Adjust/Manual_Threshold....js", "//")

    real = bridge_rows.jar_scripts(str(app))
    lines, ok = bridge_rows.jar_sweep_report(str(app), repeats=1)
    assert ok, "\n".join(lines)

    # the keys differ: a jar the pre-test half never names
    monkeypatch.setattr(bridge_rows, "jar_scripts", lambda _p: {})
    lines, ok = bridge_rows.jar_sweep_report(str(app), repeats=1)
    assert not ok and "the two readers agree: NO" in [ln.strip() for ln in lines]
    assert any("lost a jar" in ln for ln in lines)
    assert bridge_rows.main(["--jar-sweep", "--ijpath", str(app)]) == 1
    assert "the two readers agree: NO" in capsys.readouterr().out

    # the values differ: the same jars, read to different members
    monkeypatch.setattr(bridge_rows, "jar_scripts",
                        lambda _p, _r=real: {j: [*n, "scripts/ghost.py"]
                                             for j, n in _r.items()})
    lines, ok = bridge_rows.jar_sweep_report(str(app), repeats=1)
    assert not ok, "same jars, different members, and that is still a disagreement"


def test_leaves_is_script_rows_plus_command_rows_which_is_why_there_is_no_residue():
    """**The identity that made `main`'s residue block unreachable, held where it belongs.**

    That block named the rows `--check --ijpath` could not speak for. With `OUT_OF_REACH`
    empty it could not fire: every leaf is a `script:` row or a `command:` row, the script
    half is compared row for row and the command half returns 1 through `command_bad` the
    moment it covers fewer than 52. So the block went (#238) and the arithmetic it rested on
    lives here, where a **third** entry shape — the one thing that would make a residue real
    again — breaks a test instead of quietly re-enabling dead code.
    """
    e = bridge_rows.EXPECTED
    assert e["script_rows"] + e["command_rows"] == e["leaves"]
    table = bridge_rows.rows()
    shapes = {r["entry"].split(":", 1)[0] for r in table if r["kind"] == "item"}
    assert shapes == {"script", "command"}, "a third entry shape would give the residue a member"
    # the filter itself is gone from `main`, which the prose above it is still free to name
    assert "OUT_OF_REACH" not in bridge_rows.main.__code__.co_varnames


def test_the_derivations_label_rule_is_not_installmacros():
    """Two differences, both load-bearing, both measured on real rows.

    `Menus.installMacro` (`:685-692`) takes **three** characters off a `.js`/`.py` and
    four off anything else, then trims. SciJava strips the *real* extension and does not
    trim. Either difference alone would put wrong labels on the bar.
    """
    assert bridge_rows.label_of("Blobs_Demo_in_Ruby.rb") == "Blobs Demo in Ruby"
    assert bridge_rows.label_of("Stack_Deflicker.java") == "Stack Deflicker"
    assert bridge_rows.label_of("Spirals_.ijm") == "Spirals "
    assert bridge_rows.label_of("chess_.py") == "chess "
    assert bridge_rows.label_of("downsample_.js") == "downsample "


def test_the_52_command_rows_are_named_by_the_installs_own_annotation_index():
    r"""**The sweep that said otherwise could not read a `class` key, and 0 of 2421 did.**

    Map #64 called this route *"measurably dead"* and the test here agreed on a sweep 100x
    larger: *"131 annotation index files and 2418 entries, and not one of the 49 classes
    appears in any of them."* Both readings are wrong, and the fault is one character class.
    A SciJava index entry is `{"class": ..., "values": {...}}` -- **nested** -- and the sweep
    matched `\{[^{}]*\}`, which cannot span an inner brace. So every one of its 2421
    matches was an inner `values` object, none of which has a `"class"` key, and its
    `assert cm is None or ...` never once evaluated the half that was the claim. It counted
    files and entries, both large, and neither number was about what it asserted.

    **The reader is no longer here.** This module carried a private `_annotation_index` while
    the claim was a finding; [#199](https://github.com/aseeber/PyFiji/issues/199) built
    `tools/scijava_index.py`, which owns it, and `tests/test_scijava_index.py` is where the
    rule and its clauses are asserted. One owner per fact. What stays here is the planted
    defect and the bridge table's own stake in the answer.
    """
    needs_install()
    import re
    import zipfile

    sys.path.insert(0, str(ROOT / "tools"))
    import scijava_index

    want = {r["entry"][len("command:"):] for r in fiji_bridge.rows()
            if r["entry"].startswith("command:")}
    assert len(want) == 52

    # The old sweep, kept as the planted defect: a non-nested brace matcher over nested
    # objects sees no `class` key at all, so the assertion it carried was unreachable.
    files = matches = with_class = 0
    for jar in FIJI_APP.rglob("*.jar"):
        try:
            z = zipfile.ZipFile(jar)
        except Exception:
            continue
        with z:
            for n in z.namelist():
                if not n.startswith("META-INF/json/"):
                    continue
                files += 1
                text = z.read(n).decode("utf-8", "replace")
                for m in re.finditer(r"\{[^{}]*\}", text):
                    matches += 1
                    with_class += bool(re.search(r'"class"\s*:\s*"', m.group(0)))
    assert files > 100 and matches > 2000, (files, matches)
    assert with_class == 0, "the old sweep would have worked, so this test is now the wrong shape"

    # And the same files, parsed -- through the tool that owns the reading.
    index = scijava_index.menu_paths(str(FIJI_APP))
    assert want <= set(index), sorted(want - set(index))


def test_the_command_halfs_derivation_covers_all_52_and_names_its_residue():
    """**49 exact, 3 ij1's doing, 0 needing a whitespace rule** -- and #199 costed it as nine.

    That ticket said *"43 of 52 paths match character for character; all 52 match once runs
    of whitespace are collapsed"* and asked for a normalisation with its nine rows listed.
    The nine were an artifact of the measurement's own `path.replace(">", " > ")` applied to
    a flat `menuPath` that **already** writes `" > "` -- `'Window > Console'` became
    `'Window  >  Console'` and read as a disagreement. Under `org.scijava.MenuPath`'s own
    rule (`split` on `>`, `trim` each component, join with `" > "`, all four strings read off
    its constant pool) the population needing anything is **zero** and 49 match exactly.

    The residue is 3, it is not whitespace, and it must not be trimmed: `Menus.getCommands()`
    is one flat table keyed by exact menu text, so a row wanting a label already taken gets a
    space appended. `Image...` is `File > New`'s, `Image... ` is `File > Import`'s, and
    `File > Export` gets two. The annotation is the *input* to that mechanism and cannot
    carry its output. `command-inventory.md`'s trap: trimming merges five commands into two.
    """
    needs_install()
    sys.path.insert(0, str(ROOT / "tools"))
    import scijava_index

    table = bridge_rows.rows()
    covered, findings = bridge_rows.command_derivation(str(FIJI_APP), table)
    assert findings == []
    assert covered == 52, "every command: row spoken for by the install's own index"

    index = scijava_index.menu_paths(str(FIJI_APP))
    want = {r["entry"][len("command:"):]: r["parent"] + " > " + r["label"]
            for r in table if r["entry"].startswith("command:")}
    exact = {k for k in want if index[k] == want[k]}
    assert len(exact) == 49
    assert {index[k]: want[k] for k in set(want) - exact} == scijava_index.DISAMBIGUATED
    # each is the bar carrying a trailing space the annotation has not, never the reverse
    for annotated, on_the_bar in scijava_index.DISAMBIGUATED.items():
        assert on_the_bar.startswith(annotated) and on_the_bar != annotated
        assert on_the_bar.strip() == annotated.strip()


def test_a_txt_file_in_plugins_is_never_a_bridge_row():
    """`.txt` is a macro extension to ij1 and not a language to SciJava.

    Nine `.txt` files sit under `plugins/` and none is a row; `plugins/JRuby/imagej.rb` is
    the one non-`.txt` script file that is not one either, and it is the only script file
    in the install whose basename has no `_`. Both exclusions are in the derivation, so a
    change to either would start inventing rows.
    """
    needs_install()
    derived = bridge_rows.derive(str(FIJI_APP))
    assert not any(e.endswith(".txt") for e in derived.values())
    assert not any(e.endswith("imagej.rb") for e in derived.values())
    assert ".txt" not in bridge_rows.SCRIPT_EXTENSIONS
    files = list((FIJI_APP / "plugins").rglob("*.txt"))
    assert len(files) >= 9, "the exclusion is load-bearing for real files"


# ===========================================================================
# 4. What a click says
# ===========================================================================

def test_every_bridge_row_answers_a_click():
    """106 rows, 52 `NotIj1` and 54 `NeedsMechanism`, and **none silent**.

    The silent-row ratchet in `tools/command_survey.py` is checked in both directions, so
    a bridge row that answered nothing would break it — which is why
    `register_menu_rows` is callable a second time at all. The bridge installs *after*
    `executer` is imported, so without that second call all 103 would be silent.
    """
    needs_install()
    with_install()
    kinds = collections.Counter()
    for r in fiji_bridge.rows():
        if r["kind"] != "item":
            continue
        assert executer.answers(r["label"]), f"{r['label']} answers nothing"
        kinds[executer.COMMANDS[r["label"]][0].__name__] += 1
    assert kinds == {"NotIj1": 52, "NeedsMechanism": 54}
    prefs.reset()


def test_a_command_row_names_the_scijava_class_and_no_jar():
    """*"PyFiji does not build org.scijava…"* — the target alone.

    ADR 0018 §4 anticipated this shape: `Menus.getJarFileForMenuEntry` returns null for
    all 49, because none of them came through a `plugins.config`. A message ending
    *"which Fiji answers this row from None"* is the bug this branch exists to prevent.
    """
    needs_install()
    with_install()
    with pytest.raises(NotTranscribed) as e:
        executer.run("Look and Feel...")
    assert str(e.value) == ("PyFiji does not build "
                            "org.scijava.ui.swing.laf.OptionsLookAndFeel")
    assert "None" not in str(e.value)
    prefs.reset()


def test_a_script_row_names_the_language_and_the_path():
    """One gap per language, seven of them, and the `.ijm` wording is `LADDER_GAPS`'.

    #70 established that a mechanism refusal names its **source** rather than sharing one
    sentence. These are seven languages, so *"a macro interpreter"* for all 54 would name
    the wrong gap on 45 of them. The path is safe to print where a jar's would not be: a
    `script:` entry is already relative to the install, so it carries no home directory.
    """
    assert executer.SCRIPT_LANGUAGES[".ijm"] == executer.LADDER_GAPS["macro"]
    assert len(executer.SCRIPT_LANGUAGES) == len(bridge_rows.SCRIPT_EXTENSIONS)
    assert set(executer.SCRIPT_LANGUAGES) == set(bridge_rows.SCRIPT_EXTENSIONS)
    assert (executer.script_gap("Examples/Blobs_Demo_in_Ruby.rb")
            == "Ruby (JRuby) interpreter for Examples/Blobs_Demo_in_Ruby.rb")
    # An extension nobody has taught it names no language rather than the wrong one.
    assert executer.script_gap("A/b.groovy") == "interpreter for A/b.groovy"
    assert executer.script_gap("A/b") == "interpreter for A/b"

    needs_install()
    with_install()
    with pytest.raises(NotTranscribed) as e:
        executer.run("Blobs Demo in Ruby")
    assert str(e.value) == ("PyFiji has no Ruby (JRuby) interpreter for "
                            "Examples/Blobs_Demo_in_Ruby.rb yet")
    prefs.reset()


def test_the_call_site_puts_the_rows_on_the_real_menu_bar(app):
    """**The wiring, not the function** — and it was found by mutation, not by design.

    Every other test here calls `fiji_bridge.install` directly, so turning
    `ui/main_window._build_menus`' call into `if False:` left all of them green while 102
    rows vanished from the application. This one builds a `MainWindow` against the install
    and walks the `QMenu` tree, so the call site is asserted rather than the callee.

    Nothing is shown; the window is constructed and dropped, which is this suite's rule.
    """
    needs_install()
    from pyfiji.ui.main_window import MainWindow
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    win = MainWindow()
    seen = set()

    def walk(qmenu, prefix):
        for act in qmenu.actions():
            label = act.text().replace("&&", "&")
            sub = act.menu()
            if sub is not None:
                walk(sub, f"{prefix} > {label}")
            elif not act.isSeparator():
                seen.add(f"{prefix} > {label}")

    for act in win.menubar.actions():
        if act.menu() is not None:
            walk(act.menu(), act.text().replace("&&", "&"))

    wanted = {r["parent"] + " > " + r["label"] for r in fiji_bridge.rows()
              if r["kind"] == "item"}
    assert wanted <= seen, f"missing from the window: {sorted(wanted - seen)[:5]}"
    # And they answer through the same door a click uses, `QAction.data()`.
    assert executer.answers("Look and Feel...")
    prefs.reset()


def test_fijis_window_drop_down_is_five_ij1_rows_and_the_bridges_two(app):
    """The row three files here called a runtime window list, and it never was one.

    `menus.py`, `ui/menu.py` and `tests/test_menu_popup_vs_fiji.py` all said `Window`'s
    `Console` row and the separator before it were **runtime** entries — a window list
    rather than rows of a definition — and map #64 carried the same sentence as the reason
    its `Window` patch *"cannot be decided until the tree is generated"*. The inventory has
    said otherwise since it was measured: `Window > Console` is `generator=scijava` with
    `command:org.scijava.ui.swing.console.ShowConsole`, so it is one of the bridge's 103 and
    #71 built it along with the other 101.

    So the drop-down is two mechanisms, and neither is a window list: five `addPlugInItem`
    calls and a trailing separator (`Menus.java:234-240` — the six `WINDOW_MENU_ITEMS`
    counts), then the bridge's block appended after them. **Asserted with the separators
    in**, because the separator is the half that was wrong. Fiji's two adjacent etches are
    ij1's trailing one and the bridge's block-opening one; had `Console` really arrived
    through `insertWindowMenuItem`, the reading would be the row *first* and its separator
    after it (`Menus.java:1369-1376`, and `Menu.insertSeparator` appends when the index is
    the item count), which is not what the running window shows.

    The runtime list is real, is `Menus`' own at `:1362-1440`, and is unbuilt — PyFiji has
    no window to list until the commands that open one run.
    """
    needs_install()
    from pyfiji.ui.main_window import MainWindow
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    win = MainWindow()

    shown = None
    for act in win.menubar.actions():
        if act.text().replace("&&", "&").replace("&", "") == "Window":
            shown = ["-" if a.isSeparator() else a.text().split("\t")[0]
                     for a in act.menu().actions()]
    measured = [r["label"] for r in reference() if r["menu"] == "Window"]
    assert shown == measured == ["Show All", "Main Window [enter]", "Put Behind [tab]",
                                 "Cascade", "Tile", "-", "-", "Console"]

    # And which mechanism owns which row: the bridge's table is the last two, exactly.
    assert [(r["kind"], r["label"]) for r in fiji_bridge.rows()
            if r["parent"] == "Window"] == [("separator", "-"), ("item", "Console")]
    assert executer.answers("Console"), "the bridge row answers a click like the other 101"
    prefs.reset()


def test_registering_the_menu_rows_twice_changes_nothing():
    """`register_menu_rows` is called once at import and once after the bridge installs.

    Every branch in it is guarded by `label in COMMANDS`, so the second call may only
    fill gaps. Asserted rather than reasoned, because the failure would be silent: a
    second registration that *overwrote* would replace `URLOpener` on the four
    `File ▸ Open Samples` rows PyFiji runs with a refusal naming their class.
    """
    needs_install()
    with_install()
    before = dict(executer.COMMANDS)
    executer.register_menu_rows()
    executer.register_menu_rows()
    assert executer.COMMANDS == before
    assert executer.COMMANDS["Blobs"][0].__name__ == "URLOpener"
    prefs.reset()


# ---------------------------------------------------------------------------
# #214: the `--check` seam, one planted fault per tag
#
# `check_clauses` grades a clause by whether its `bad.append(...)` RUNS while this module
# runs, so a clause only reachable through the committed table is a clause no test can
# tell from being deleted. Every pinned population is an argument to `findings()` for that
# reason, which is the lesson `scijava_index` records.
# ---------------------------------------------------------------------------

def test_findings_is_silent_over_the_committed_table():
    """The real tree trips nothing -- which is what makes a planted fault readable."""
    table = bridge_rows.rows()
    assert bridge_rows.findings(bridge_rows.counts(table),
                                bridge_rows.language_census(table)) == []


def test_findings_names_a_count_that_moved():
    bad = bridge_rows.findings({"rows": 3}, {}, expected={"rows": 4},
                               language_files={}, language_rows={})
    assert [b.split(":")[0] for b in bad] == ["counts"]
    assert "3 against 4" in bad[0]


def test_findings_names_a_language_whose_file_and_row_counts_moved():
    bad = bridge_rows.findings({}, {".py": (1, 2)}, expected={},
                               language_files={".py": 9}, language_rows={".py": 2})
    assert [b.split(":")[0] for b in bad] == ["language"]
    assert "1 file(s) over 2 row(s)" in bad[0]


def test_findings_names_a_language_no_script_row_carries_any_more():
    bad = bridge_rows.findings({}, {}, expected={},
                               language_files={".bsh": 1}, language_rows={".bsh": 1})
    assert [b.split(":")[0] for b in bad] == ["vanished"]
    assert ".bsh" in bad[0]


def test_findings_names_a_committed_table_that_is_not_the_measurement():
    bad = bridge_rows.findings({}, {}, committed="a\n", measured="b\n", expected={},
                               language_files={}, language_rows={})
    assert [b.split(":")[0] for b in bad] == ["table"]
