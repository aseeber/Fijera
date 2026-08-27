r"""`tools/scijava_index.py` — the install's own annotation index as an oracle for the 52
`command:` bridge rows.

Three tiers, ADR 0017 §6's, and they answer different questions:

  * **the reader**, against **synthetic** installs this file builds — a zip holding known
    index bytes. No third-party binary committed, and every clause of `check()` planted
    here, one fault per clause, because a test that asserts a non-zero exit cannot tell one
    clause from another (`docs/agents/testing-instruments.md`).
  * **the rule**, against `org.scijava.MenuPath`'s own transcribed behaviour.
  * **this desktop**, `C:\Utility\Fiji.app`, which **skips and says why** when absent —
    `tools/fixture.py`'s rule, that a green tick which measured nothing is worse than a skip.

[#199](https://github.com/aseeber/PyFiji/issues/199) is the ticket;
[#170](https://github.com/aseeber/PyFiji/issues/170) is the three weeks that bought it.
"""
from __future__ import annotations

import io
import json
import pathlib
import sys
import zipfile

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import scijava_index as si                                          # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIJI_APP = pathlib.Path(r"C:\Utility\Fiji.app")
INVENTORY = ROOT / "docs" / "wayfinder" / "command-inventory.tsv"


def needs_install():
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — the annotation index ships inside the "
                    f"install, so with no install there is no index to read")


# ===========================================================================
# the fixtures: a synthetic install, and a planted inventory beside it
# ===========================================================================

def make_install(tmp_path, jars, name="fixture"):
    """An install whose `plugins/` holds the given `{jar name: index bytes or None}`.

    `None` writes a jar carrying no index at all. A `str` is written as the index member
    verbatim, so a test can plant bytes that are not JSON.
    """
    app = tmp_path / name
    (app / "plugins").mkdir(parents=True, exist_ok=True)
    (app / "jars").mkdir(exist_ok=True)
    for jar, raw in jars.items():
        with zipfile.ZipFile(app / "plugins" / jar, "w") as z:
            z.writestr("Anything.class", b"\xca\xfe\xba\xbe")
            if raw is not None:
                z.writestr(si.INDEX_KEY, raw)
    return app


def index_bytes(*entries):
    """Concatenated JSON objects, which is what the index is — not an array."""
    return "\n".join(json.dumps(e) for e in entries)


def flat(klass, path):
    return {"class": klass, "values": {"menuPath": path, "priority": 0.0}}


def array(klass, *labels):
    return {"class": klass,
            "values": {"menu": [{"label": lab, "weight": i}
                                for i, lab in enumerate(labels)]}}


def make_inventory(tmp_path, rows, name="command-inventory.tsv"):
    """A planted inventory carrying the given `{path: class}` as `command:` rows.

    The **real** header, read off the committed file, so the reader under test meets the
    columns it meets in production rather than a hand-typed subset.
    """
    with io.open(INVENTORY, encoding="utf-8", newline="") as f:
        header = f.readline().rstrip("\n").split("\t")
    out = ["\t".join(header)]
    for i, (path, klass) in enumerate(rows.items()):
        row = dict.fromkeys(header, "")
        row.update({"menu": path.split(" > ")[0], "path": path, "idx": str(i),
                    "depth": str(path.count(" > ")), "label": path.rsplit(" > ", 1)[-1],
                    "kind": "item", "generator": "scijava", "entry": "command:" + klass})
        out.append("\t".join(row[c] for c in header))
    planted = tmp_path / name
    planted.write_text("\n".join(out) + "\n", encoding="utf-8")
    return planted


def tags(*args, **kw):
    """The tag of every finding — what a clause test asserts, never the exit code."""
    return {f.split(":", 1)[0] for f in si.findings(*args, **kw)}


def one_row(tmp_path, declared, measured, klass="org.fix.One", spelling=flat):
    """A fixture whose whole population is one class, declared and measured once.

    The spelling census and the disambiguation population are injected to match, so a
    clause test plants **one** fault. See `si.findings`' docstring on why they are
    injectable at all: both are absolute counts over the team's install.
    """
    entry = spelling(klass, declared) if spelling is flat else spelling(klass, *declared)
    app = make_install(tmp_path, {"Fixture_-1.0.0.jar": index_bytes(entry)})
    inv = make_inventory(tmp_path, {measured: klass})
    census = {"menuPath" if spelling is flat else "menu": 1}
    return app, inv, census


# ===========================================================================
# 1. the reader, and the two annotation spellings
# ===========================================================================

def test_the_index_is_concatenated_objects_and_not_an_array(tmp_path):
    """`json.load` raises on the second object, which is why `objects` uses `raw_decode`."""
    raw = index_bytes(flat("a.A", "Plugins > One"), flat("b.B", "Plugins > Two"))
    with pytest.raises(ValueError):
        json.loads(raw)
    assert [o["class"] for o in si.objects(raw)] == ["a.A", "b.B"]


def test_both_annotation_spellings_reach_the_same_path(tmp_path):
    """37 of the 52 are flat and 15 are an array; a reader handling one looks correct.

    The array spelling is joined with `PATH_SEPARATOR`, which is
    `org.scijava.MenuPath.PATH_SEPARATOR` — the flat spelling is split on `>` and trimmed,
    and the two land on the identical string.
    """
    app = make_install(tmp_path, {"Both_-1.0.0.jar": index_bytes(
        flat("a.Flat", "Plugins > Fixture > Row..."),
        array("b.Array", "Plugins", "Fixture", "Row..."))})
    got = si.menu_paths(str(app))
    assert got == {"a.Flat": "Plugins > Fixture > Row...",
                   "b.Array": "Plugins > Fixture > Row..."}
    assert {e.spelling for e in si.declarations(str(app))} == {"menuPath", "menu"}


def test_the_path_rule_is_menupaths_own_split_and_trim(tmp_path):
    """`split`, `>`, `trim` and `" > "` — the four strings in `MenuPath`'s constant pool.

    TrackMate's real bytes are the irregular case: `Edit >  Options > ...`, a double space
    after the first separator, absorbed with no special case. Splitting on the *rendered*
    `" > "` instead would keep the stray space as part of the next component, so this is
    the assertion that `FLAT_SEPARATOR` is `>` and not `PATH_SEPARATOR`.
    """
    app = make_install(tmp_path, {"Ragged_-1.0.0.jar": index_bytes(
        flat("a.Trackmate", "Edit >  Options > Configure TrackMate display settings..."),
        flat("b.Padded", "  Plugins  >  Fixture  >  Row  "),
        array("c.Array", " Plugins ", " Fixture ", " Row "))})
    got = si.menu_paths(str(app))
    assert got["a.Trackmate"] == "Edit > Options > Configure TrackMate display settings..."
    assert got["b.Padded"] == "Plugins > Fixture > Row"
    assert got["c.Array"] == "Plugins > Fixture > Row"


def test_an_entry_declaring_no_path_is_not_a_row(tmp_path):
    """Three shapes that are not a menu path, and the third is the one a join would eat.

    `">".join(["", ""])` is `">"`, which is truthy — so an entry whose every component is
    empty would have entered the table as a row with no label. `components` tests
    `any(parts)` for exactly that.
    """
    app = make_install(tmp_path, {"Empty_-1.0.0.jar": index_bytes(
        {"class": "a.NoValues", "values": {}},
        {"class": "b.NotAList", "values": {"menu": "Plugins > Row"}},
        array("c.AllEmpty", "", ""),
        flat("d.Real", "Plugins > Row"))})
    assert si.menu_paths(str(app)) == {"d.Real": "Plugins > Row"}


def test_the_class_path_is_jars_and_plugins_and_not_the_bundled_jre(tmp_path):
    """ADR 0017 #76's population. `rglob` would add the JRE's jars, which Fiji never loads."""
    app = make_install(tmp_path, {"A_-1.0.0.jar": None})
    (app / "java" / "win64" / "jre" / "lib" / "ext").mkdir(parents=True)
    with zipfile.ZipFile(app / "java" / "win64" / "jre" / "lib" / "ext" / "jce.jar", "w") as z:
        z.writestr(si.INDEX_KEY, index_bytes(flat("jre.Nope", "Plugins > Nope")))
    with zipfile.ZipFile(app / "jars" / "core-1.0.0.jar", "w") as z:
        z.writestr(si.INDEX_KEY, index_bytes(flat("core.Yes", "Plugins > Yes")))
    assert [p.name for p in si.class_path(str(app))] == ["core-1.0.0.jar", "A_-1.0.0.jar"]
    assert si.menu_paths(str(app)) == {"core.Yes": "Plugins > Yes"}


def test_the_bytes_pre_test_does_not_change_the_answer(tmp_path):
    """`index_jars` tests each jar's bytes for the key name before opening any zip.

    A jar whose bytes contain the name but whose archive has no such member is the false
    positive the pre-test can produce, and it must cost nothing but the zip open that
    disproves it — not a phantom entry.
    """
    app = make_install(tmp_path, {"Real_-1.0.0.jar": index_bytes(flat("a.A", "Plugins > A"))})
    with zipfile.ZipFile(app / "plugins" / "Liar_-1.0.0.jar", "w") as z:
        z.writestr("mentions.txt", si.INDEX_KEY.encode("utf-8"))
    assert [pathlib.Path(j).name for j, _raw in si.index_jars(str(app))] \
        == ["Real_-1.0.0.jar"]
    assert si.menu_paths(str(app)) == {"a.A": "Plugins > A"}


def test_the_first_declaration_wins_and_the_duplicate_is_still_reported(tmp_path):
    """`menu_paths` dedupes; `declarations` does not — and that split is load-bearing.

    The first draft deduplicated in `declarations`, which made `collides:` **impossible to
    fire**: a `Counter` over an already-unique list cannot exceed 1. #156's
    unreachable-clause defect, inside the clause written to guard against it.
    """
    app = make_install(tmp_path, {
        "A_-1.0.0.jar": index_bytes(flat("dup.Klass", "Plugins > First")),
        "B_-1.0.0.jar": index_bytes(flat("dup.Klass", "Plugins > Second"))})
    assert si.menu_paths(str(app)) == {"dup.Klass": "Plugins > First"}
    assert [e.path for e in si.declarations(str(app))] \
        == ["Plugins > First", "Plugins > Second"]


# ===========================================================================
# 2. every clause of check(), planted one at a time
# ===========================================================================

def test_blind_fires_when_nothing_on_the_class_path_carries_the_key(tmp_path):
    """The clause that pays `measuring.md`'s *a sweep asserting an absence owes a count*.

    A renamed key, or an install with no SciJava plugins, and this module reads zero
    entries and reports nothing wrong — which is #170's three weeks exactly. It returns
    early, because every clause below would otherwise fire off the same emptiness.
    """
    app = make_install(tmp_path, {"Bare_-1.0.0.jar": None})
    found = si.findings(str(app), inventory=str(make_inventory(tmp_path, {})))
    assert tags(str(app), inventory=str(make_inventory(tmp_path, {}))) == {"blind"}
    assert "1 jar(s) read" in found[0], found     # the count of what it read, #170's debt
    assert len(found) == 1, "blind returns early: the rest would fire off one emptiness"


def test_unreadable_fires_for_a_jar_naming_the_key_it_cannot_open(tmp_path):
    """An unreadable index is not an absent one — `install_drift`'s rule for a bad config."""
    app = make_install(tmp_path, {"Good_-1.0.0.jar": index_bytes(flat("a.A", "Plugins > A"))})
    (app / "plugins" / "Broken_-1.0.0.jar").write_bytes(
        b"not a zip, but it names " + si.INDEX_KEY.encode("utf-8"))
    inv = make_inventory(tmp_path, {"Plugins > A": "a.A"})
    assert tags(str(app), inventory=str(inv), spellings={"menuPath": 1},
                disambiguated={}) == {"unreadable"}


def test_truncated_fires_for_an_index_that_yields_no_object(tmp_path):
    """A jar carries the key and it parses to nothing — a format change, not an absence."""
    app = make_install(tmp_path, {
        "Good_-1.0.0.jar": index_bytes(flat("a.A", "Plugins > A")),
        "Cut_-1.0.0.jar": "<?xml version='1.0'?><plugins/>"})
    inv = make_inventory(tmp_path, {"Plugins > A": "a.A"})
    found = si.findings(str(app), inventory=str(inv), spellings={"menuPath": 1},
                        disambiguated={})
    assert tags(str(app), inventory=str(inv), spellings={"menuPath": 1},
                disambiguated={}) == {"truncated"}
    assert "31 character(s) read" in found[0], found


def test_collides_fires_when_two_jars_declare_one_class(tmp_path):
    """Never fired on the team's install — 220 classes, 220 distinct — and reachable.

    Reachable is the whole point: see
    `test_the_first_declaration_wins_and_the_duplicate_is_still_reported`.
    """
    app = make_install(tmp_path, {
        "A_-1.0.0.jar": index_bytes(flat("dup.Klass", "Plugins > Row")),
        "B_-1.0.0.jar": index_bytes(flat("dup.Klass", "Plugins > Row"))})
    inv = make_inventory(tmp_path, {"Plugins > Row": "dup.Klass"})
    assert tags(str(app), inventory=str(inv), spellings={"menuPath": 2},
                disambiguated={}) == {"collides"}


def test_unnamed_fires_for_a_command_row_no_index_declares(tmp_path):
    """The measurement has a row and no jar claims it — the `lost` direction's own half."""
    app = make_install(tmp_path, {"A_-1.0.0.jar": index_bytes(flat("a.A", "Plugins > A"))})
    inv = make_inventory(tmp_path, {"Plugins > A": "a.A",
                                    "Plugins > Gone": "b.Departed"})
    assert tags(str(app), inventory=str(inv), spellings={"menuPath": 1},
                disambiguated={}) == {"unnamed"}


def test_spelling_fires_when_the_census_moves(tmp_path):
    """Both spellings are load-bearing, and a reader handling one still finds 37 of 52."""
    app, inv, census = one_row(tmp_path, "Plugins > Row", "Plugins > Row")
    assert tags(str(app), inventory=str(inv), spellings=census, disambiguated={}) == set()
    assert tags(str(app), inventory=str(inv), spellings={"menu": 1},
                disambiguated={}) == {"spelling"}


def test_path_fires_when_the_annotation_and_the_bar_disagree(tmp_path):
    """A class declared at one path and measured at another. Not drift — a disagreement."""
    app, inv, census = one_row(tmp_path, "Plugins > Declared", "Plugins > Measured")
    assert tags(str(app), inventory=str(inv), spellings=census,
                disambiguated={}) == {"path"}


def test_disambiguated_fires_when_the_trailing_space_population_moves(tmp_path):
    """The three rows are named rather than trimmed, so a fourth or a third is a finding."""
    app, inv, census = one_row(tmp_path, "File > Export > Image...",
                               "File > Export > Image...  ")
    allowed = {"File > Export > Image...": "File > Export > Image...  "}
    # with the allowance, the row agrees and nothing fires
    assert tags(str(app), inventory=str(inv), spellings=census,
                disambiguated=allowed) == set()
    # and a row the allowance names that is no longer there is its own finding
    gone = dict(allowed, **{"File > Export > Table...": "File > Export > Table...  "})
    assert tags(str(app), inventory=str(inv), spellings=census,
                disambiguated=gone) == {"disambiguated"}


def test_the_popup_surface_is_excluded_and_a_synthetic_inventory_is_why(tmp_path):
    """`menu != "<popup>"` guards a **different install**, so a real one cannot test it.

    The right-click popup holds 13 rows on this install and **0** are `command:` -- it is
    rebuilt by `MacroInstaller` from `macros/StartupMacros.fiji.ijm` (ADR 0017 3) and the
    bridge writes into the menu bar, not into it. So no real input can tell
    `if row["menu"] != "<popup>" and ...` from `if ...`, and a mutation pass scored exactly
    that as a survivor.

    **It is not an equivalent mutant, because `Menus.getCommands()` is keyed by label.** A
    popup row sharing a label with a bridge row is handed the bridge's *entry* -- the
    `Plasma Cloud` mechanism `bridge_rows.is_bridge` exists for, where two `script:` entries
    belong to `addExample` rows and not to the bridge. The same collision would put a
    `command:` entry on a popup row and invent a 53rd bridge row out of a surface the bridge
    never touched.

    So this is fed a **synthetic** inventory, which is what `bridge_rows.rows` does for its
    own block-opening separator guard, and for the reason stated there: the difference
    between a line that cannot matter and a line nothing had tested.
    """
    with io.open(INVENTORY, encoding="utf-8", newline="") as f:
        header = f.readline().rstrip("\n").split("\t")

    def row(menu, path, klass):
        r = dict.fromkeys(header, "")
        r.update({"menu": menu, "path": path, "label": path.rsplit(" > ", 1)[-1],
                  "kind": "item", "generator": "scijava", "entry": "command:" + klass})
        return "\t".join(r[c] for c in header)

    planted = tmp_path / "command-inventory.tsv"
    planted.write_text("\n".join([
        "\t".join(header),
        row("Image", "Image > Duplicate...", "net.imagej.Duplicate"),
        # the collision: the popup repeats a menu row's label, so the flat command table
        # hands it the same entry. A bridge row it is not.
        row("<popup>", "Duplicate...", "net.imagej.Duplicate"),
    ]) + "\n", encoding="utf-8")

    got = si.measured_command_rows(str(planted))
    assert got == {"net.imagej.Duplicate": "Image > Duplicate..."},         "the popup row must not be the measured path for this class"


def test_a_trailing_space_is_never_trimmed_off_the_measurement(tmp_path):
    """`agrees` is not an `rstrip`, and this is the assertion that says so.

    `command-inventory.md`'s trap: 37 labels end in a space and two end in two, so a
    comparison that trimmed would merge five distinct commands into two. The allowance is
    per-row and one-directional.
    """
    assert si.agrees("File > Export > Image...", "File > Export > Image...  ")
    assert not si.agrees("File > Export > Image...", "File > Export > Image... ")
    assert not si.agrees("File > New > Image...", "File > New > Image... ")
    assert not si.agrees("Plugins > Row", "Plugins > Row ", disambiguated={})


# ===========================================================================
# 3. this desktop
# ===========================================================================

def test_this_installs_index_names_all_52_command_rows():
    """Tier 3. The claim #170 overturned, now standing as a check rather than a finding."""
    needs_install()
    assert si.findings(str(FIJI_APP)) == []
    declared = si.menu_paths(str(FIJI_APP))
    measured = si.measured_command_rows()
    assert len(measured) == 52
    assert set(measured) <= set(declared), sorted(set(measured) - set(declared))


def test_49_of_the_52_match_character_for_character_and_3_are_ij1s_doing():
    """The real population of the disagreement, and #199 costed it as nine.

    All nine were the measurement's own `replace(">", " > ")` over a flat `menuPath` that
    already writes `" > "`. Under `MenuPath`'s rule the residue is three, and every one is
    ij1's flat command table appending a space to a label already taken.
    """
    needs_install()
    declared, measured = si.menu_paths(str(FIJI_APP)), si.measured_command_rows()
    exact = {k for k in measured if declared[k] == measured[k]}
    assert len(exact) == 49
    residue = {declared[k]: measured[k] for k in set(measured) - exact}
    assert residue == si.DISAMBIGUATED
    # and each is the annotation missing a space the bar has, never the other way round
    for annotated, on_the_bar in residue.items():
        assert on_the_bar.rstrip() == annotated.rstrip()
        assert len(on_the_bar) > len(annotated)


def test_the_index_declares_far_more_than_the_bridge_draws():
    """220 classes, 52 rows — the reason `install_drift` scopes its diff to `plugins/`.

    Diffing all 220 against the 52 would report 168 phantom gains every run, which is the
    fault the raw jar listing has at twenty-eight times the size.
    """
    needs_install()
    declared = si.menu_paths(str(FIJI_APP))
    assert len(declared) == 220
    assert len(si.measured_command_rows()) == 52
    assert len(si.declarations(str(FIJI_APP))) == 220, "no class is declared twice"


def test_the_key_is_one_key_and_the_others_are_not_menus():
    """61 jars carry it; the only other `META-INF/json/` keys are n5 and spim I/O.

    So a glob over the directory would be a wider claim than this module makes.
    """
    needs_install()
    others = set()
    for jar in si.class_path(str(FIJI_APP)):
        try:
            z = zipfile.ZipFile(jar)
        except Exception:
            continue
        with z:
            others |= {n for n in z.namelist()
                       if n.startswith("META-INF/json/") and n != si.INDEX_KEY
                       and not n.endswith("/")}
    assert len(si.index_jars(str(FIJI_APP))) == 61
    assert not any("scijava" in n for n in others), sorted(others)


def test_main_refuses_a_bare_check_the_way_it_declared():
    """`BARE_CHECK` says `needs:`, so a bare `--check` must refuse without a traceback."""
    assert si.BARE_CHECK.startswith("needs:")
    with pytest.raises(SystemExit) as exc:
        si.main(["--check"])
    assert exc.value.code == 2
