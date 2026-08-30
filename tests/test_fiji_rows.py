"""`tests/fiji_rows.py` — the helper three modules build their submenu against.

**Why a helper has its own tests now.** Until
[#236](https://github.com/aseeber/PyFiji/issues/236) it replayed rows out of a TSV and had
none, which was defensible: eight call sites exercised it and #197 measured that reversing
its append order failed ten of them and dropping its command-table write failed thirteen.
Both of those properties belong to the product now — the order is what
`against_the_install` compares and the entries are what an install's own `plugins.config`
lines put in `menus.get_commands()` — so this module is where they are said out loud rather
than inferred from thirteen distant failures.

What is genuinely new and needs its own oracle is the rest: an ordering hazard in `build`
that is silent when you get it wrong, and an allowance that must be narrow enough not to
wave a real defect through.
"""
from __future__ import annotations

import pathlib

import pytest

import fiji_rows

from pyfiji.ij1 import executer, menus, prefs


def needs_install():
    fiji_rows.needs_install()


# ---------------------------------------------------------------------------
# 1. The build
# ---------------------------------------------------------------------------

def test_the_build_draws_every_row_of_all_three_submenus(app):
    """45 / 53 / 27, which is the whole of what the replay was standing in for.

    Asserted here as counts and asserted row for row in the three modules that own each
    submenu — this is the one place all three are in view at once, so a mechanism that went
    missing in a way that happened to leave one submenu right is visible.
    """
    needs_install()
    fiji_rows.build()
    got = {path: len(menus.menu_rows(path)) for path in fiji_rows.SUBMENUS}
    assert got == {"File > Open Samples": 45, "File > Import": 53, "Image > Stacks": 27}


def test_the_bare_tree_is_the_floor_the_table_names(app):
    """The other half of the same fact: with no install, ij1's own count and no more.

    `SUBMENUS`' second column is read out of ij1's source — 30 props rows plus the
    separator and `Cache Sample Images `, twelve `import` rows, seventeen `stacks` rows plus
    two submenus — and this is what makes it a claim rather than a note. It was a pre-append
    guard inside `install` until #236 and had no assertion of its own.
    """
    prefs.reset()
    menus.reset_menu_bar()
    for path, (_name, floor) in fiji_rows.SUBMENUS.items():
        assert len(menus.menu_rows(path)) == floor, path


def test_building_after_a_bare_bar_still_reads_the_install(app):
    """**The ordering hazard, and it is silent when you get it wrong.**

    `pyfiji.ij1.executer` calls `register_menu_rows()` at import, which asks
    `menus.get_commands()`, which builds the bar from whatever `prefs` says at that moment.
    `MainWindow._build_menus` then calls `menus.menu_bar()`, which returns the bar that
    already exists. So a `MainWindow` constructed after a bare build, with the home
    directory pointed at an install, draws the **bare** tree while filling a 900-row command
    table — twelve `File ▸ Import` rows and no error anywhere. #236 met it in a probe and
    bisected it to that import.

    `fiji_rows.build` closes it by resetting the bar as its last statement before
    constructing, and this is the test that would notice if that line moved.
    """
    needs_install()
    menus.add_menu_bar()
    assert len(menus.menu_rows("File > Import")) == 12, "the bare floor, as a precondition"
    fiji_rows.build()
    assert len(menus.menu_rows("File > Import")) == 53


def test_the_entries_are_the_installs_own_rather_than_the_measurements(app):
    """`install`'s command-table write, whose home is now the install itself.

    The replay copied the measurement's `entry` column into `menus.get_commands()` for the
    rows that had one, and dropping that write failed thirteen tests through
    `url_opener.sample_image_rows`. Nothing copies anything now: `install_jar_plugins` reads
    each row's class out of the jar that declares it, so the entry and the row have one
    source and a typo in the measurement cannot reach the command table at all.
    """
    needs_install()
    fiji_rows.build()
    commands = menus.get_commands()
    # A jar row, an annotation row, a `fiji_hooks` row and a `script:` row — one per
    # mechanism that puts a row into these three submenus.
    assert commands["Malaria Sporozoites (9.2MB)"].startswith("ij.plugin.URLOpener(")
    assert commands["BigDataViewer..."].startswith("command:")
    assert commands["N5"] == "org.janelia.saalfeldlab.n5.ij.N5Importer"
    assert commands["Spirals "] == "script:File/Open_Samples/Spirals_.ijm"
    # And they reach the registry, which is what a click reads.
    assert executer.COMMANDS["Spirals "][0] is executer.NeedsMechanism


def test_every_row_the_measurement_gives_an_entry_agrees_with_the_built_one(app):
    """The join the replay made vacuous, over all three submenus at once.

    While the entry was copied out of the measurement, comparing the two was comparing a
    column with itself. They are independent now — one side is
    `docs/wayfinder/*-menu.tsv` and the other is a jar's `plugins.config` — so every row the
    measurement recorded an entry for is a real agreement.
    """
    needs_install()
    fiji_rows.build()
    commands = menus.get_commands()
    checked = 0
    for path in fiji_rows.SUBMENUS:
        for label, entry in fiji_rows.measured(path):
            if not entry or label == "-":
                continue
            assert commands.get(label) == entry, (path, label)
            checked += 1
    assert checked >= 40, f"only {checked} rows carry a measured entry"


# ---------------------------------------------------------------------------
# 2. The allowance
# ---------------------------------------------------------------------------

def test_the_two_manifests_reconcile_to_nothing_on_this_install(app):
    """State 2's precondition: the allowance is empty when nothing has drifted.

    A classifier that reports a gain every run is one nobody reads — `install_drift`'s own
    lesson about the raw jar listing's six phantom gains and the unscoped index's 168.
    """
    needs_install()
    for path in fiji_rows.SUBMENUS:
        drift = fiji_rows.allowance(path)
        assert not drift, (path, drift.report())


def test_the_allowance_removes_the_drifted_row_from_the_side_that_has_it(app,
                                                                        monkeypatch):
    """A **planted** drift, because an allowance that never fires allows nothing.

    Both directions, and they come off different sides: a row the install gained is dropped
    from the live list, and a row it lost is dropped from the measurement's. Everything else
    stays, in order — which is the property that keeps a genuine disagreement red.
    """
    needs_install()
    fiji_rows.build()
    import install_drift

    real = menus.menu_rows("File > Import")
    monkeypatch.setattr(fiji_rows, "allowance", lambda _path: install_drift.Drift(
        (install_drift.Row("jar", "Arrived_-1.0.jar", "HDF5..."),),
        (install_drift.Row("jar", "Departed_-1.0.jar", "LSM..."),)))
    live, want = fiji_rows.against_the_install("File > Import")
    assert "HDF5..." in real and "HDF5..." not in live
    assert "LSM..." in live, "a lost row comes off the measurement, not off the tree"
    assert "LSM..." not in want and "HDF5..." in want
    assert len(live) == len(real) - 1 and len(want) == 52


def test_a_row_pyfiji_invents_is_in_neither_manifest_and_still_fails(app):
    """The property that makes this a classifier and not a licence.

    `install_drift`'s argument one scope down: both sides of the allowance are manifests of
    somebody else's names, so a row PyFiji puts on the bar out of nothing appears in neither
    and the comparison stays red. Planted on the built tree rather than argued.
    """
    needs_install()
    fiji_rows.build()
    menus.find_menu("File > Import").add(menus.MenuItem("Invented Reader..."))
    live, want = fiji_rows.against_the_install("File > Import")
    assert live != want
    assert "Invented Reader..." in live and "Invented Reader..." not in want


def test_the_drift_row_this_replaces_could_not_have_named_a_submenu():
    """Why `install_drift.drift` was not reused, asserted rather than asserted-about.

    #197 gave three measured reasons and this is the structural one: `Row` is
    `(where, source, label)`, so no drifted row it returns can be attributed to the submenu
    it landed in. The other two are that the three submenu TSVs have no `jar` column at all,
    and that the rows which disagree when they disagree have an empty one.
    """
    import install_drift

    assert install_drift.Row._fields == ("where", "source", "label")
    header = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
              / "import-menu.tsv").read_text(encoding="utf-8").splitlines()[0]
    assert "jar" not in header.split("\t")


# ---------------------------------------------------------------------------
# 3. The first state
# ---------------------------------------------------------------------------

def test_no_install_skips_and_says_which_tier(monkeypatch, tmp_path):
    """State 1. A skip, never a green tick over a measurement nobody made.

    `tools/fixture.py`'s rule, and ADR 0017 §6's third tier by name — the message has to
    say which tier, because a reader of a skipped suite is being told what this machine
    cannot answer rather than what is broken.
    """
    monkeypatch.setattr(fiji_rows, "FIJI_APP", tmp_path / "no-such-install")
    # `pytest.skip` raises `Skipped`, which derives from `BaseException` and **not** from
    # `Exception` — so a `pytest.raises(Exception)` here would let it through and skip this
    # test instead of asserting it, which is exactly the silent green the function exists to
    # prevent. Caught by hand for that reason.
    caught = None
    try:
        fiji_rows.needs_install()
    except BaseException as e:                                     # noqa: BLE001
        caught = e
    assert caught is not None, "an absent install has to stop the test"
    assert type(caught).__name__ == "Skipped"
    assert "tier 3 of ADR 0017" in str(caught)
    # And it does nothing at all when the install is there, which is the other arm.
    monkeypatch.setattr(fiji_rows, "FIJI_APP", pathlib.Path(__file__).resolve().parent)
    assert fiji_rows.needs_install() is None
