"""Two rows that rebuild the menu bar and the toolbar, fourteen terms, and the branch a click takes.

[#175](https://github.com/aseeber/PyFiji/issues/175). `tools/menu_census.js` is the instrument
and its header owns the ruling; `tools/menu_census.py --check` holds the four committed tables to
it. This module is the part a `--check` cannot be: it plants the ways the ruling could rot.

FIVE TIERS
==========
1. **The ruling holds.** One call to `menu_census.findings()` -- every claim the four tables are
   supposed to carry -- and it must come back empty.
2. **The answer to the ticket's first question is falsifiable.** The claim is that the label-path
   digest is a pure Java read needing neither Win32 nor `menutree.py`'s pass, and the evidence is
   that the Java-side top-level labels equal the eight `tools/native_menubar.py` measured off the
   real `HMENU`. So the join is asserted in both directions: the instrument must not import a
   Win32 binding, and its labels must equal `pyfiji.fiji_menubar`'s -- which is what makes a
   drift in either a failure rather than a silence.
3. **The run-order answer is arithmetic off the corpus, not a sentence.** `Refresh Menus` reaches
   2 downstream cells and `Magic Montage Tools` reaches 225, both re-derived from
   `command-effects.a.tsv`; and the claim that `Refresh Menus` is the other row's partial repair
   is asserted from the `mr` order rather than from the source.
4. **The repair is asserted against the control and its in-place half is asserted to exist.**
   Three residues in this repo have now been a reference restored over an object mutated in
   place, so the test refuses a `restoreStatics()` that only writes references.
5. **The three predictions are held individually**, including the one that turned out half right,
   so a future re-drive that agrees with the *discharge* rather than with the measurement fails.
"""
from __future__ import annotations

import copy
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import menu_census as mc

REPO = pathlib.Path(__file__).resolve().parent.parent
INSTRUMENT = REPO / "tools" / "menu_census.js"
HARNESS = REPO / "tools" / "command_effects.js"


def js() -> str:
    return open(INSTRUMENT, encoding="utf-8").read()


# ---------------------------------------------------------------- 1. the ruling holds
def test_the_committed_tables_say_what_the_ruling_says_they_say():
    bad = mc.findings()
    assert bad == [], "\n".join(bad)


def test_four_launches_two_orders_two_specimens_and_seven_positions_each():
    T = mc.tables()
    assert sorted(T) == sorted(mc.LAUNCHES)
    assert len(mc.LAUNCHES) == 4
    for key, rows in T.items():
        assert tuple(r["pos"] for r in rows) == mc.POSITIONS
        assert {r["run"] for r in rows} == {key.split(".")[0]}
        assert {r["spec"] for r in rows} == {key.split(".")[1]}


def test_the_two_orders_are_genuinely_different_readings():
    """If `rm` and `mr` agreed on what leaks, the order axis would be buying nothing."""
    assert set(mc.LEAKS["rm"]) != set(mc.LEAKS["mr"])
    assert set(mc.LEAKS["mr"]) < set(mc.LEAKS["rm"])
    assert len(mc.LEAKS["rm"]) - len(mc.LEAKS["mr"]) == len(mc.REFRESH_REPAIRS)


# ------------------------------------- 2. the native/Java join, in both directions
def test_the_menubar_read_is_java_and_the_instrument_reaches_for_no_win32():
    src = js()
    nl = chr(10)
    code = nl.join(ln for ln in src.split(nl) if not ln.lstrip().startswith("//"))
    # The bindings, not the name: `MN_GETHMENU` appears in the env table this instrument writes,
    # deliberately, because the table has to say which read it did and which it did not.
    for forbidden in ("user32", "WinDLL", "GetMenuItemRect", "SendMessageW",
                      "ctypes", "jna", "JNA", "menutree"):
        assert forbidden not in code, f"the instrument reaches for {forbidden}"
    assert "MN_GETHMENU" in src, "the answer to the ticket's first question is undocumented"
    assert "Menus.getMenuBar()" in code
    assert "getMenuCount()" in code


def test_the_java_side_labels_equal_the_native_reading_this_repo_already_owns():
    """#111's lesson: a reference you already own is cheaper than a launch. If either side moves,
    this fails -- which is the whole point of joining them."""
    assert mc.native_tops() == mc.NATIVE_TOPS
    T = mc.tables()
    for key, rows in T.items():
        for r in rows:
            for side in mc.halves(r["barlabels"]):
                added, _, labels = side.partition(":")
                assert tuple(labels.split("|")) == mc.NATIVE_TOPS, f"{key}/{r['pos']}"
                assert added == "8+0", (
                    f"{key}/{r['pos']}: barlabels is `{added}`. A non-zero second figure means "
                    f"AWT's setHelpMenu stopped adding the menu to the bar, so the walk needs "
                    f"getHelpMenu() after all -- and then the digest is over nine tops, not "
                    f"eight, and every committed cell here is a different reading.")


def test_the_help_menu_is_reached_by_the_plain_walk_and_not_counted_twice():
    """The instrument's own trap, kept live. `setHelpMenu` calls `add`, so `getHelpMenu()` is
    walked only when the loop above it did not already reach the same object."""
    src = js()
    assert "getHelpMenu()" in src
    assert "acc.extra = (help !== null && !already) ? 1 : 0;" in src, (
        "the guard that stops the help menu being walked twice is gone")


# ------------------------------------- 3. the run order, as arithmetic off the corpus
def test_the_two_indices_are_the_corpus_rows_own_positions():
    import csv
    p = REPO / "docs" / "wayfinder" / "command-effects.a.tsv"
    with open(p, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    assert len(rows) == mc.CORPUS_ROWS
    for label, idx in mc.INDEX.items():
        assert rows[idx]["label"] == label, f"{label} is no longer corpus row {idx}"


def test_the_reach_is_derived_and_the_asymmetry_is_the_run_order_answer():
    total, per = mc.leak_reach()
    assert per["cmds"] == mc.CORPUS_ROWS - 1 - mc.INDEX[mc.REFRESH] == 2
    assert per["tools"] == mc.CORPUS_ROWS - 1 - mc.INDEX[mc.MAGIC] == 225
    assert total == 1806
    # The comparison the ruling makes: bigger than #174's 1034 and #173's 178.
    assert total > 1034 > 178


def test_refresh_menus_repairs_four_of_the_other_rows_surfaces_and_leaves_one_orphan():
    """Measured from the `mr` order, not read off `Menus.java:1710`."""
    for spec in mc.SPECIMENS:
        rows = mc.by_pos(mc.tables()[f"mr.{spec}"])
        ctrl = {t: mc.halves(rows["control"][t])[0] for t in mc.TERMS}
        sent = {t: mc.halves(rows["sentinel"][t])[0] for t in mc.TERMS}
        for term in mc.REFRESH_REPAIRS:
            assert ctrl[term] == sent[term], f"mr.{spec}: {term} did not come back"
            # and it really was moved first, or "came back" is vacuous
            assert term in mc.MOVES[mc.MAGIC]
        orphan = mc.REFRESH_LEAVES_ORPHAN
        assert sent[orphan] != ctrl[orphan]
        assert sent[orphan].startswith(ctrl[orphan])


def test_the_repair_arrives_too_late_to_be_the_repair():
    """The reason `Magic Montage Tools` still needs `restoreStatics()`: the row that would fix it
    is 223 rows further down the walk."""
    gap = mc.INDEX[mc.REFRESH] - mc.INDEX[mc.MAGIC] - 1
    assert gap == 222 or gap == 223, gap
    assert mc.INDEX[mc.MAGIC] < mc.INDEX[mc.REFRESH]


# ------------------------------------- 4. the repair, and its in-place half
def test_the_leak_is_measured_against_the_control_and_is_not_empty():
    for key, rows in mc.tables().items():
        d = mc.by_pos(rows)
        ctrl = {t: mc.halves(d["control"][t])[0] for t in mc.TERMS}
        sent = {t: mc.halves(d["sentinel"][t])[0] for t in mc.TERMS}
        leaked = [t for t in mc.TERMS if ctrl[t] != sent[t]]
        assert leaked, f"{key}: nothing leaked, so the repair below repairs nothing"
        assert tuple(leaked) == mc.LEAKS[key.split(".")[0]]


def test_the_repair_returns_every_term_to_the_controls_reading():
    assert mc.RESTORE_RESIDUE == ()
    for key, rows in mc.tables().items():
        d = mc.by_pos(rows)
        for term in mc.TERMS:
            ctrl = mc.halves(d["control"][term])[0]
            rest = mc.halves(d["restore"][term])[0]
            assert ctrl == rest, f"{key}: {term} is {rest}, the control read {ctrl}"


def test_the_restore_row_is_not_merely_agreeing_with_the_sentinel():
    """A restore that did nothing would agree with the sentinel on every term and still pass a
    per-term equality against a hand-written table."""
    for key, rows in mc.tables().items():
        d = mc.by_pos(rows)
        differ = [t for t in mc.TERMS
                  if mc.halves(d["restore"][t])[0] != mc.halves(d["sentinel"][t])[0]]
        assert differ, f"{key}: the restore changed nothing the sentinel had not already"


def test_the_restore_refills_in_place_as_well_as_writing_references():
    """Three residues in this repo have been a reference restored over an object mutated in
    place: #174's `Menus.pluginsPrefs`, this file's `Menus.getShortcuts()`, and
    `Toolbar.menus[i]`. A `restoreStatics()` that only assigns is a repair that will pass every
    per-term check on the day the next in-place mutation lands."""
    src = js()
    assert "s.v.clear(); s.v.putAll(s.map)" in src, "the map refill is gone"
    assert "s.v.clear(); s.v.addAll(s.coll)" in src, "the collection refill is gone"
    assert "toolMenus" in src, "the tool-menu popups are no longer refilled"
    assert "function refill(saved)" in src
    for key, env in mc.envs().items():
        tally = env["restoreStatics()"]
        assert "0 failed" in tally, f"{key}: {tally}"
        n = int(re.search(r"(\d+) refilled in place", tally).group(1))
        assert n >= 5, f"{key}: only {n} objects refilled in place"


def test_the_statics_the_restore_covers_are_enumerated_by_reflection_not_by_hand():
    src = js()
    assert 'var STATIC_OWNERS = ["ij.Menus", "ij.plugin.MacroInstaller"];' in src
    assert "getDeclaredFields()" in src
    assert "Modifier.isStatic" in src and "Modifier.isFinal" in src


# ------------------------------------- 5. the three predictions, individually
def test_the_popup_prediction_was_exact():
    row = mc.tables()["mr.a"][1]
    before, after = mc.halves(row["popup"])
    assert before.startswith("13:")
    assert after.startswith("25:")
    labels = after.split(":", 1)[1].split("|")
    assert labels[:5] == ["Copy", "Paste", "-", "Scale Bar...", "Brightness_Contrast..."]
    assert labels.count("-") == 7, "one item per `-` in the macro set's own `commands` array"
    assert len(labels) - labels.count("-") == 18
    assert len(labels) == 25


def test_the_tool_prediction_was_confirmed_and_the_toolbar_never_grew():
    row = mc.tables()["mr.a"][1]
    for term in ("tool", "frame"):
        before, after = mc.halves(row[term])
        assert before == after, f"{term} moved {before}>{after}"
    before, after = mc.halves(row["tools"])
    assert before.split("/")[1] == after.split("/")[1] == "x0", (
        "nExtraTools moved, so `addTool` called IJ.getInstance().pack() and `frame` should have "
        "moved with it")


def test_the_seven_tool_slots_prediction_was_half_right_and_the_half_is_pinned():
    """Seven tools go in, but `resetTools()` takes the startup set's six out first, so the filled
    count goes 7 to 8 and only slot 21 is new. A re-drive that agreed with the DISCHARGE rather
    than with the measurement fails here."""
    row = mc.tables()["mr.a"][1]
    before, after = mc.halves(row["tools"])
    assert before.split("/")[0] == "n7"
    assert after.split("/")[0] == "n8", "the prediction of seven ADDED slots would read n14"
    was = {s.split(":")[0] for s in before.split("/")[3].split("|")}
    now = {s.split(":")[0] for s in after.split("/")[3].split("|")}
    assert now - was == {"21"}, f"slots gained: {now - was}"
    assert was - now == set(), f"slots lost: {was - now}"
    assert before.split("/")[3].split("|")[-1] == after.split("/")[3].split("|")[-1], (
        "`More Tools` at slot 22 must survive: resetTools loops i < getNumTools()-1")


@pytest.mark.parametrize("term,why", sorted(mc.MAGIC_UNNAMED.items()))
def test_each_surface_the_discharge_did_not_name_actually_moves(term, why):
    row = mc.tables()["mr.a"][1]
    before, after = mc.halves(row[term])
    assert before != after, f"{term} does not move, so the ruling should not claim it does: {why}"
    assert term in mc.MOVES[mc.MAGIC]


def test_refresh_menus_makes_the_install_smaller_and_that_is_the_point_of_the_key():
    row = mc.tables()["rm.a"][1]
    assert row["label"] == mc.REFRESH
    before, after = mc.halves(row["cmds"])
    assert int(before) - int(after) == 105
    b, a = mc.halves(row["menubar"])
    assert int(b.split("/")[2]) - int(a.split("/")[2]) == 126
    assert int(b.split("/")[1]) - int(a.split("/")[1]) == 13
    assert mc.POSTREFRESH_IMPLEMENTORS == 0, (
        "if a jar now implements LegacyPostRefreshMenus, something re-adds the lost rows and "
        "these three figures are stale")


def test_the_click_path_arms_what_the_command_layer_does_not():
    """The finding with the widest reach: every one of the 424 reference rows was driven with
    `IJ.macroRunning` true, and a menu click sets it false."""
    for key, rows in mc.tables().items():
        d = mc.by_pos(rows)
        assert d["click"]["label"] == mc.REFRESH
        assert "ARMED" in mc.halves(d["click"]["macroinst"])[1], key
        via_run = d["first" if key.startswith("rm") else "second"]
        assert via_run["label"] == mc.REFRESH
        assert "ARMED" not in mc.halves(via_run["macroinst"])[1], key
    src = js()
    assert "new Executer(label).run()" in src
    assert "IJ.macroRunning" in src, "the mechanism must be named where the arm is driven"


def test_the_population_of_that_branch_is_derived_from_the_pinned_source():
    if not mc.IJ_SRC.is_dir():
        pytest.skip("the pinned ij1 source is not unpacked")
    files, sites = mc.flag_readers()
    assert len(files) == mc.MACRO_FLAG_READERS_FILES
    assert sites == mc.MACRO_FLAG_READERS_SITES
    assert "ij/IJ.java" not in files, "IJ.java owns the flag; its own reads are not forks"
    assert len(mc.corpus_rows_backed_by(files)) == mc.MACRO_FLAG_CORPUS_ROWS


# ------------------------------------- the instrument's own hygiene
def test_both_environment_variables_are_required_and_neither_is_defaulted():
    src = js()
    for var, values in (("PYFIJI_MC_RUN", ("rm", "mr")),
                        ("PYFIJI_MC_SPECIMEN", ("a", "b"))):
        assert f'System.getenv("{var}")' in src
        assert f"{var} must be" in src, f"{var} has no refusal"
        for v in values:
            assert f'"{v}"' in src


def test_the_table_names_are_spelled_out_so_the_witness_can_attribute_them():
    src = js()
    for key in mc.LAUNCHES:
        assert f'"menu-census.{key}.tsv"' in src
        assert f'"menu-census-env.{key}.tsv"' in src
    for key in mc.LAUNCHES:
        assert (REPO / "docs" / "wayfinder" / f"menu-census.{key}.tsv").is_file()
        assert (REPO / "docs" / "wayfinder" / f"menu-census-env.{key}.tsv").is_file()


def test_the_free_text_terms_cannot_spell_a_separator_or_the_next_keys_marker():
    """Menu labels are the freest text in this repo -- they include `[F1]`, `"More Tools"` and
    `Brightness/Contrast...`. `|` and `/` are this instrument's own separators and `;`/`=` are
    `command_effects_join.parse_terms`' markers."""
    src = js()
    assert 'replace(/[;=|]/g, "_")' in src
    assert 'replace(/\\//g, "_")' in src
    for key, rows in mc.tables().items():
        for r in rows:
            for term in ("macros", "popup", "tools", "winmenu"):
                for side in mc.halves(r[term]):
                    body = side.split(":", 1)[-1] if ":" in side else side
                    assert ";" not in body and "=" not in body, f"{key}/{r['pos']}/{term}"
    # `Brightness/Contrast...` proves the slash strip fires on real data rather than in theory.
    popup = mc.halves(mc.tables()["mr.a"][1]["popup"])[1]
    assert "Brightness_Contrast..." in popup


def test_the_open_recent_submenu_is_counted_and_never_spelled():
    """Fifteen absolute paths, which is both a redaction leak and a reading of the operator."""
    src = js()
    assert 'if (lab === "Open Recent")' in src
    assert "paths]" in src
    for key, rows in mc.tables().items():
        for r in rows:
            for side in mc.halves(r["menubar"]):
                assert re.search(r"/recent\d+/", side), f"{key}/{r['pos']}: {side}"
        blob = "\t".join("\t".join(r.values()) for r in rows)
        assert ":/" not in blob and ":\\" not in blob, f"{key}: an absolute path reached the table"


def test_the_invariant_digest_exists_because_the_whole_bar_one_is_not():
    """The pair is the finding: `menubar` moves across specimens and `menubarx` does not, because
    ij1 writes each open image's size into its Window-menu label."""
    assert "menubar" in mc.TERMS and "menubarx" in mc.TERMS
    for run in mc.RUNS:
        A, B = mc.tables()[f"{run}.a"], mc.tables()[f"{run}.b"]
        cols = [c for c in A[0] if c not in ("spec", "ms")]
        differ = sorted({c for x, y in zip(A, B, strict=False) for c in cols if x[c] != y[c]})
        assert differ == ["menubar", "winmenu"], differ
    src = js()
    assert 'var isWindow = lab === "Window";' in src


def test_the_fourteen_new_terms_are_not_yet_keys_in_the_harness():
    """#202 owns the three-launch re-take a 43rd key costs. Until then `KEYS` is the anchor
    `command_effects_join`'s parse depends on, and this census is a separate table."""
    src = open(HARNESS, encoding="utf-8").read()
    keys = re.search(r"var KEYS = \[(.*?)\];", src, re.S).group(1)
    # `tool` is the exception and it is the point: it is ALREADY one of the 42, which is why
    # "the row does not move `tool`" is a statement about the committed reference rather than
    # about this table.
    assert '"tool"' in keys
    for term in mc.TERMS:
        if term == "tool":
            continue
        assert f'"{term}"' not in keys, f"{term} became a key without going through #202"
    assert len(re.findall(r'"[a-z0-9.]+"', keys)) == 42


# ------------------------------------- 6. every complaint `findings()` can make, planted
# `findings()` is the clause list and `test_the_committed_tables_say_what_the_ruling_says_they_say`
# only ever sees it empty, so a clause deleted from it would change nothing the suite observes.
# Each case below corrupts one cell of a deep copy of the committed tables (never the cache) and
# holds `findings()` to the specific complaint, named by a substring of its own text.
class _HiddenColumn(dict):
    """A row that still answers `row[term]` but denies `term in row`, so the shape clause fires
    without the later clauses dying on a KeyError."""

    def __contains__(self, key):
        return key != "winmenu" and super().__contains__(key)


def _cell(T, key, pos, term, old, new):
    row = mc.by_pos(T[key])[pos]
    assert old in row[term], f"{key}/{pos}/{term}: `{old}` not in `{row[term]}`"
    row[term] = row[term].replace(old, new, 1)


def _set(T, key, pos, term, value):
    mc.by_pos(T[key])[pos][term] = value


def _drop_arm(T, E, mp):
    T["rm.a"] = [r for r in T["rm.a"] if r["pos"] != "arm"]


def _rename_arm(T, E, mp):
    _set(T, "rm.a", "arm", "pos", "arm2")


def _hide_column(T, E, mp):
    T["rm.a"][0] = _HiddenColumn(T["rm.a"][0])


def _leak_reach(total, per):
    def edit(T, E, mp):
        mp.setattr(mc, "leak_reach", lambda: (total, per))
    return edit


def _leaks_with_tool(T, E, mp):
    mp.setattr(mc, "LEAKS", dict(mc.LEAKS, rm=mc.LEAKS["rm"] + ("tool",)))


def _tops(T, E, mp):
    mp.setattr(mc, "native_tops", lambda: mc.NATIVE_TOPS[::-1])


def _restore_is_sentinel(T, E, mp):
    for term in mc.TERMS:
        _set(T, "rm.a", "restore", term, mc.by_pos(T["rm.a"])["sentinel"][term])


def _env(value):
    def edit(T, E, mp):
        E["rm.a"]["restoreStatics()"] = value
    return edit


def _cell_edit(key, pos, term, old, new):
    return lambda T, E, mp: _cell(T, key, pos, term, old, new)


def _set_edit(key, pos, term, value):
    return lambda T, E, mp: _set(T, key, pos, term, value)


def _orphan_comes_back_clean(T, E, mp):
    _set(T, "mr.a", "sentinel", mc.REFRESH_LEAVES_ORPHAN,
         mc.by_pos(T["mr.a"])["control"][mc.REFRESH_LEAVES_ORPHAN])


def _slot22_not_last(T, E, mp):
    row = mc.by_pos(T["mr.a"])["first"]
    head, sep, tail = row["tools"].rpartition("|22:")
    assert sep
    row["tools"] = head + "|23:" + tail


_MAGIC_FIRST = ("mr.a", "first")
_PLANTED = [
    ("shape-row-count", _drop_arm, "rm.a: 6 rows, expected 7"),
    ("shape-positions", _rename_arm, "rm.a: positions"),
    ("shape-column", _hide_column, "rm.a: no `winmenu` column"),
    ("shape-outcome", _set_edit("rm.a", "arm", "outcome", "BOGUS"), "rm.a/arm: outcome BOGUS"),
    ("control-moved", _set_edit("rm.a", "control", "moved", "menubar"), "rm.a: the control moved"),
    ("invariance-columns", _cell_edit("rm.b", "control", "cmds", "917", "918"),
     "rm: columns differing across specimens"),
    ("invariance-menubarx", _set_edit("rm.b", "control", "menubarx", "x>x"),
     "`menubarx` is supposed to be the invariant form"),
    ("pristine-label", _set_edit("rm.a", "first", "label", "Nope"),
     "expected Refresh Menus first in its order, found Nope"),
    ("pristine-idx", _set_edit("rm.a", "first", "idx", "5"), "Refresh Menus: idx 5, expected 421"),
    ("pristine-moved", _set_edit("rm.a", "first", "moved", "menubar"),
     "Refresh Menus from pristine moved"),
    ("refresh-subs", _cell_edit("rm.a", "first", "menubar", "8/108/", "8/109/"),
     "Refresh Menus: menubar subs 109>95"),
    ("refresh-leaves", _cell_edit("rm.a", "first", "menubar", "/1144/", "/1145/"),
     "Refresh Menus: menubar leaves 1145>1018"),
    ("refresh-cmds", _cell_edit("rm.a", "first", "cmds", "917>", "918>"),
     "Refresh Menus: cmds 918>812"),
    ("refresh-winmenu", _cell_edit("rm.a", "first", "winmenu", "10:Show", "11:Show"),
     "Refresh Menus: winmenu items 11>6"),
    ("refresh-mbgen-new-object", _cell_edit("rm.a", "first", "mbgen", ">gen2", ">gen1"),
     "the rebuild must produce a NEW MenuBar object"),
    ("refresh-mbgen-worn", _cell_edit("rm.a", "first", "mbgen", "gen1/worn>gen2/worn",
                                      "gen1/bare>gen2/bare"),
     "the frame must be wearing the bar both sides"),
    ("refresh-dlg", _set_edit("rm.a", "first", "dlg", "-"), "dlg is `-`"),
    ("magic-filled-slots", _cell_edit(*_MAGIC_FIRST, "tools", ">n8/", ">n9/"),
     "Magic Montage Tools: filled tool slots n7>n9"),
    ("magic-extra-tools", _cell_edit(*_MAGIC_FIRST, "tools", ">n8/x0", ">n8/x1"),
     "nExtraTools moved (x0>x1)"),
    ("magic-montage-names", _cell_edit(*_MAGIC_FIRST, "tools", "Annotation Tool", "Zzz Tool"),
     "6 montage-named tool slots, expected 7"),
    ("magic-slot-22", _slot22_not_last, "slot 22 is not the last filled one"),
    ("magic-popup-count", _cell_edit(*_MAGIC_FIRST, "popup", ">25:", ">24:"),
     "popup items 13>24, expected 13>25"),
    ("magic-popup-head", _cell_edit(*_MAGIC_FIRST, "popup", ">25:Copy|", ">25:Xopy|"),
     "the popup does not begin with the macro set's own command list"),
    ("magic-macros", _cell_edit(*_MAGIC_FIRST, "macros", ">16:Install", ">17:Install"),
     "Plugins>Macros items 12>17, expected 12>16"),
    ("magic-shortcuts", _cell_edit(*_MAGIC_FIRST, "shortcuts", ">62/0", ">62/1"),
     "Magic Montage Tools: shortcuts 57/1/74>62/1"),
    ("magic-tool-moved", _set_edit("mr.a", "first", "tool", "0:rectangle>1:pencil"),
     "`tool` moved 0:rectangle>1:pencil"),
    ("magic-frame-moved", _set_edit("mr.a", "first", "frame", "625x116>625x200"),
     "`frame` moved 625x116>625x200"),
    ("leaks-per-cell", _cell_edit("rm.a", "sentinel", "frame", "625x116>", "1x1>"),
     "rm.a: leaks"),
    ("leaks-stable-terms", _leaks_with_tool, "terms that never leak are"),
    ("reach-total", _leak_reach(1807, {"tools": 225, "cmds": 2}),
     "leak reach re-derives to 1807 cells"),
    ("reach-per-term", _leak_reach(1806, {"tools": 224, "cmds": 2}),
     "per-term reach wrong: tools=224"),
    ("reach-vs-174", _leak_reach(1034, {"tools": 225, "cmds": 2}),
     "the reach 1034 is not larger than #174's 1034"),
    ("repairs-exactly", _set_edit("mr.a", "sentinel", "tools", "zzz>zzz"),
     "mr.a: `tools` was supposed to come back exactly"),
    ("orphan-clean", _orphan_comes_back_clean, "`menutool` came back clean"),
    ("orphan-not-prefix", _set_edit("mr.a", "sentinel", "menutool", "zzz>zzz"),
     "expected the control's reading plus an orphan slot"),
    ("restore-residue", _set_edit("rm.a", "restore", "frame", "1x1>1x1"),
     "rm.a: restore residue ('frame',)"),
    ("restore-measures-nothing", _restore_is_sentinel, "so it is measuring nothing"),
    ("restore-failed", _env("68 restored, 9 refilled in place, 1 failed"),
     "rm.a: restoreStatics() reports `68 restored, 9 refilled in place, 1 failed`"),
    ("restore-no-refill", _env("68 restored, 0 failed"), "no longer refills anything in place"),
    ("click-label", _set_edit("rm.a", "click", "label", "Nope"),
     "rm.a: the click row drives Nope"),
    ("click-unarmed", _set_edit("rm.a", "click", "macroinst",
                                "gen1/unarmed/AutoRun>gen4/unarmed/AutoRun"),
     "the click path left macroinst `gen4/unarmed/AutoRun`"),
    ("run-path-armed", _set_edit("rm.a", "first", "macroinst",
                                 "gen1/unarmed/AutoRun>gen2/ARMED/AutoRun"),
     "the IJ.run path left macroinst `gen2/ARMED/AutoRun`"),
    ("native-tops", _tops, "pyfiji.fiji_menubar.LABEL_WIDTHS is now"),
    ("barlabels-order", _cell_edit("rm.a", "control", "barlabels", "File|Edit", "Edit|File"),
     "rm.a/control: top-level labels Edit|File|Image"),
    ("barlabels-count", _cell_edit("rm.a", "control", "barlabels", "8+0:", "8+1:"),
     "rm.a/control: barlabels counts `8+1`"),
]


@pytest.mark.parametrize("name,edit,complaint", _PLANTED, ids=[p[0] for p in _PLANTED])
def test_findings_names_each_planted_fault(monkeypatch, tmp_path, name, edit, complaint):
    T, E = copy.deepcopy(mc.tables()), copy.deepcopy(mc.envs())
    monkeypatch.setattr(mc, "IJ_SRC", tmp_path / "absent")
    edit(T, E, monkeypatch)
    monkeypatch.setattr(mc, "tables", lambda: T)
    monkeypatch.setattr(mc, "envs", lambda: E)
    bad = mc.findings()
    assert any(complaint in b for b in bad), f"{complaint!r} not in {bad}"


def _plant_source(monkeypatch, tmp_path, readers, backed):
    root = tmp_path / "ImageJ-1.54p"
    root.mkdir()
    monkeypatch.setattr(mc, "IJ_SRC", root)
    monkeypatch.setattr(mc, "flag_readers", lambda: readers)
    monkeypatch.setattr(mc, "corpus_rows_backed_by", lambda files: backed)


def test_a_drifted_flag_reader_population_is_named(monkeypatch, tmp_path):
    _plant_source(monkeypatch, tmp_path, (set(), 0), [{}] * mc.MACRO_FLAG_CORPUS_ROWS)
    bad = mc.findings()
    assert any("IJ.isMacro()/macroRunning() readers are now 0 files / 0 sites" in b for b in bad)
    assert not any("corpus rows are backed" in b for b in bad)


def test_a_drifted_backed_row_count_is_named(monkeypatch, tmp_path):
    readers = ({f"ij/F{i}.java" for i in range(mc.MACRO_FLAG_READERS_FILES)},
               mc.MACRO_FLAG_READERS_SITES)
    _plant_source(monkeypatch, tmp_path, readers, [])
    bad = mc.findings()
    assert any("0 corpus rows are backed by a class that reads the flag" in b for b in bad)
    assert not any("readers are now" in b for b in bad)


def test_flag_readers_works_pure_python(tmp_path, monkeypatch):
    import subprocess

    def _no_shell(*a, **k):
        raise AssertionError("must not shell out to grep")
    monkeypatch.setattr(subprocess, "run", _no_shell)
    for rel, body in (("ij/IJ.java", "isMacro()\n"),
                      ("ij/a/One.java", "x isMacro()\ny isMacro() && macroRunning()\nz\n"),
                      ("ij/b/None.java", "nothing\n")):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    monkeypatch.setattr(mc, "IJ_SRC", tmp_path)
    assert mc.flag_readers() == ({"ij/a/One.java"}, 2)
