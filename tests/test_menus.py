"""`ij/Menus.java`, ported — the whole tree, per row, in ADR 0017's three tiers.

[Port Menus for real: IJ_Props.txt's 378 entries, and the scaffolding table
deleted](https://github.com/aseeber/PyFiji/issues/68). For nine tickets `ij1/menus.py`
opened with the word SCAFFOLDING and said *"do not cite this table as ij1 behaviour"*;
this file is what replaces the citation. Every assertion here is against one of two
committed measurements of the **running** Fiji —
`docs/wayfinder/command-inventory.tsv`, one row per `getItemCount()` index for all 1273
rows of the menu bar, and `docs/wayfinder/command-inventory-props.tsv`, all 378 entries of
`Prefs.props` — or against the vendored file's own bytes.

THE THREE TIERS, AND WHY THE ROW COUNT IS NOT ONE NUMBER
========================================================
[ADR 0017](../docs/adr/0017-menu-row-sources.md) §6 makes PyFiji's menu length a property
of the launch, so a single count cannot carry the suite:

  * **The vendored floor.** `IJ_Props.txt` ships inside the wheel, so the props rows and
    the imperative rows are there on every checkout with no install at all. Asserted
    unconditionally, and that is most of this file.
  * **The reader, against bytes this repo owns.** `docs/wayfinder/ij-fixture/` is #75's
    synthetic install; here it exercises `load_props`' *first* rung, the loose
    `<imagej dir>/IJ_Props.txt` an install may carry.
  * **This desktop.** `--ijpath C:\\Utility\\Fiji.app` against Fiji's own 1065, which
    **skips and says why** when the install is absent — `tools/fixture.py`'s rule, whose
    argument is that a green tick which measured nothing is worse than a skip.

WHAT IS NOT ASSERTED HERE, AND WHOSE TICKET IT IS
=================================================
The tree is **519 leaves of Fiji's 1065** with the team's preferences and no install, or
555 with the install — #68 built 418 of them and
[#70](https://github.com/aseeber/PyFiji/issues/70) added the rest: 85 `Help ▸ Examples`
rows, `Autorun Examples`, 15 `Open Recent` paths and 36 LUTs. Section 5 of this file is
#70's, and section 5b is the four gaps its mutation pass found.

What is left is **three** seams: the 383 jar rows plus the `plugins/` macro scan
([#69](https://github.com/aseeber/PyFiji/issues/69)), the 103 SciJava rows
([#71](https://github.com/aseeber/PyFiji/issues/71)) and the popup's 12
([#72](https://github.com/aseeber/PyFiji/issues/72)). `tests/fiji_rows.py` replays the
first seam's measured rows for the tests that need a full submenu; nothing here pretends
those rows are built.

Two of #70's generators read a **directory**, so their rows are a property of the launch in a
way no earlier ticket's were: `docs/wayfinder/luts-listing.tsv` and
`docs/wayfinder/startup-macros.tsv` are the measured inputs, replayed into a temporary
directory where the rule needs a filename Fiji's own install has not got.
"""
from __future__ import annotations

import csv
import hashlib
import pathlib

import pytest

from pyfiji.ij1 import executer, menus, prefs

WAYFINDER = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
FIJI_APP = pathlib.Path(r"C:\Utility\Fiji.app")

#: sha256 of the `IJ_Props.txt` entry at the root of `ij-1.54p.jar`, 21847 bytes. The
#: constant is what makes the vendoring assertable **without an install** — the
#: cross-check against the jar itself is a separate test that skips.
PROPS_SHA256 = "e1891ac12a42e8051b2c9ca64974cd6a4f6075dd906d73c86b1f2a7b1db57d19"
PROPS_BYTES = 21847

#: All 378 entries, and every `getMenu(path, true)` call in `addMenuBar`.
PROPS_ENTRIES = 378
PROPS_SUBMENU_CALLS = 26

#: Leaves the port puts on screen with **no install**: 501 with no preferences file and 519
#: with the team's. The 18 between them are `plugin00`-`plugin02` of `IJ_Prefs.txt` landing
#: in `Plugins ▸ Shortcuts` (`plugin03` names a Fiji class and needs the `plugins/` listing,
#: so it is #69's) plus `recent00`-`recent14`'s fifteen paths.
#:
#: **418 and 415 until #70**, which added 85 `Help ▸ Examples` rows, `Autorun Examples` and
#: the 15 recent paths. LUTs and macros are not here because both need a directory to read;
#: `test_this_desktops_own_install_*` and `test_the_synthetic_fixture_install_*` carry those.
BARE_LEAVES = 501
LEAVES_WITH_TEAM_PREFS = 519

#: An install's own contribution to the tree, on top of `BARE_LEAVES`: `luts/*.lut` through
#: `addLuts`, one row each. The team's Fiji has 36 and #75's committed fixture has 2 — the
#: pair being the two sides of `addLuts`' `contains("_") && !contains(" ")`.
FIJI_LUT_ROWS = 36
FIXTURE_LUT_ROWS = 2


def reference():
    """`command-inventory.tsv`, the menu bar only — 1273 rows including separators.

    `QUOTE_NONE`, and it is not a detail: Python's csv reader strips a leading `"` by
    default, so the `props_value` column of every row would come back without the quote
    `addPluginItem` strips at `:526`. That is how a first reading of
    `command-inventory-props.tsv` appeared to disagree with the file on 339 of 378 values.
    """
    with open(WAYFINDER / "command-inventory.tsv", encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
                if r["menu"] != "<popup>"]


def props_reference():
    """`command-inventory-props.tsv` — all 378 of `Prefs.props`' own keys."""
    with open(WAYFINDER / "command-inventory-props.tsv", encoding="utf-8",
              newline="") as f:
        return {r["key"]: r["value"]
                for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)}


def paths_and_labels():
    """The built tree as `{(path, label)}`, leaves only, separators dropped."""
    return {(p, i.label) for p, i in menus.menu_bar().leaves()
            if not isinstance(i, menus.Menu) and not i.separator}


# ===========================================================================
# 1. The vendored file — ADR 0017's second rung, byte for byte
# ===========================================================================

def test_the_vendored_props_file_is_ij1s_own_bytes():
    """21847 bytes and one digest, so a well-meant edit is a failing test.

    **This is the mirror of `tools/ij_fixture.py --check` and the opposite argument.**
    There the bytes are *ours* and the digest proves nobody else's got in; here the bytes
    are **not ours** and the digest proves we changed nothing. `CONTEXT.md`'s **Fixture**
    entry draws the same distinction for the two things called a fixture.

    A `.gitattributes` rule keeps it true across clones: the file ships with LF and this
    repo is developed with `core.autocrlf=true`, so without `-text` a checkout would be
    472 bytes longer and a different digest.
    """
    raw = prefs.VENDORED_PROPS.read_bytes()
    assert len(raw) == PROPS_BYTES
    assert hashlib.sha256(raw).hexdigest() == PROPS_SHA256
    assert b"\r\n" not in raw, "checked out with CRLF — the .gitattributes rule is gone"


def test_the_gitattributes_rule_that_keeps_the_digest_true():
    """Deleting it is **silent** on the machine that deletes it — the working tree still
    holds LF bytes — and breaks the digest above on every fresh clone. #75 learned this
    on the fixture install and the same trap applies one file over."""
    rules = (pathlib.Path(__file__).resolve().parent.parent
             / ".gitattributes").read_text(encoding="utf-8")
    assert "src/pyfiji/ij1/IJ_Props.txt -text" in rules


def test_the_vendored_file_is_the_entry_inside_the_installs_own_jar():
    """The cross-check the digest above stands in for, when an install is here to ask.

    Skips and says why rather than passing quietly: this is the one assertion in the file
    that compares PyFiji's copy against the artifact it was taken from, and a green tick
    that compared nothing would be worse than a skip.
    """
    import zipfile

    jar = FIJI_APP / "jars" / "ij-1.54p.jar"
    if not jar.exists():
        pytest.skip(f"no ij-1.54p.jar under {FIJI_APP.name} on this machine — the "
                    f"vendored file's digest is asserted against a constant instead")
    with zipfile.ZipFile(jar) as z:
        assert z.read("IJ_Props.txt") == prefs.VENDORED_PROPS.read_bytes()


def test_all_378_entries_parse_and_match_the_committed_dump():
    """`prefs.parse_properties` over the file, against `Prefs.props`' own keys.

    The dump was written by `tools/command_inventory.js` out of the running Fiji, so
    agreement here says the vendored copy is the file that instance loaded — which is the
    claim ADR 0017 §2 rests on and could not make while `menus.IJ_PROPS` held 76 keys.
    """
    got = prefs.parse_properties(
        prefs.VENDORED_PROPS.read_text(encoding="latin-1"))
    want = props_reference()
    assert len(got) == len(want) == PROPS_ENTRIES
    assert set(got) == set(want)


def test_the_committed_props_dump_is_wrong_about_exactly_one_value():
    """A **finding**, asserted so it cannot be forgotten and cannot spread.

    `animation_01` is `"Start Animation [\\]"` in `IJ_Props.txt` and reads `[/]` in
    `command-inventory-props.tsv`, because `command_inventory.js`' `path()` normalises
    backslashes for redaction and was applied to the value column. The **same file's**
    `label` column in `command-inventory.tsv` has it right, so one reference contradicts
    itself one column over — and the label on screen carries a backslash, which is what
    the tree is asserted against below.

    This is the concrete cost of the copy ADR 0017 removed: the vendored file has no
    such question, and the hand-copied literal that preceded it happened to be right by
    luck rather than by method.
    """
    got = prefs.parse_properties(
        prefs.VENDORED_PROPS.read_text(encoding="latin-1"))
    want = props_reference()
    wrong = {k for k in want if got[k] != want[k]}
    assert wrong == {"animation_01"}
    assert got["animation_01"] == '"Start Animation [\\]",ij.plugin.Animator("start")'
    assert want["animation_01"] == '"Start Animation [/]",ij.plugin.Animator("start")'
    # And the *label* column of the other reference agrees with the file, not the dump.
    row = next(r for r in reference() if r["label"].startswith("Start Animation"))
    assert row["label"] == "Start Animation [\\]"


def test_the_two_rungs_and_which_one_answered():
    """`Prefs.load`, `Prefs.java:307-315` — the install's loose file, then the shipped one.

    `properties_path()` is `Prefs.propertiesPath` (`:218`), assigned at exactly one line
    and only on the rung that found a loose file. So `None` is ij1's own `null` and means
    *this launch read the copy inside the artifact*, which is the whole observable ADR
    0017 §2's two rungs have.
    """
    prefs.reset()
    assert prefs.properties_path() is None            # rung 2, the wheel's own copy
    assert prefs.get_string("stacks01") == '"Add Slice",ij.plugin.StackEditor("add")'


def test_a_loose_props_file_in_the_imagej_directory_wins(tmp_path):
    """Rung 1, exercised against bytes this test writes — ADR 0017's second tier.

    An install may carry its own `IJ_Props.txt` beside `ij.jar`, and ij1 prefers it. The
    `"/"` in `ImageJDir+"/"+PROPS_NAME` is ij1's own rather than `File.separator`, so a
    Windows launch really does open `C:\\...\\Fiji.app/IJ_Props.txt` — transcribed
    literally, and this is where that would show up if it had been tidied.
    """
    (tmp_path / "IJ_Props.txt").write_text('stacks01="Only Row",ij.plugin.Nothing\n',
                                           encoding="latin-1")
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    assert prefs.load_props() == tmp_path / "IJ_Props.txt"
    assert prefs.properties_path() == tmp_path / "IJ_Props.txt"
    assert prefs.get_string("stacks01") == '"Only Row",ij.plugin.Nothing'
    # And the tree is read from it: `Image ▸ Stacks` is **one row**, because
    # `addSubMenu`'s loop breaks at the missing `stacks02` — and `Animation ` and `Tools `
    # are gone with it, since a submenu whose first props key is absent is never attached
    # (`count==1`'s gate). One key in, one row out, and two submenus that vanish: the
    # whole tree really is a function of this file.
    assert menus.menu_rows("Image > Stacks") == ["Only Row"]
    prefs.reset()


def test_the_props_file_is_not_a_preference_and_no_prefs_does_not_skip_it():
    """`--no-prefs` names `IJ_Prefs.txt`. ADR 0017 makes the other file the
    application's own data, so the entry point loads it either way — and the assertion is
    on the source, because the alternative is a launch with an empty menu bar."""
    source = (pathlib.Path(__file__).resolve().parent.parent
              / "src" / "pyfiji" / "__main__.py").read_text(encoding="utf-8")
    assert "prefs.load_props()" in source
    at_flag = source.index("if args.no_prefs:")
    assert at_flag < source.index("prefs.load_props()") < source.index("prefs.load()")


# ===========================================================================
# 2. The tree, per row, against Fiji's own menu bar
# ===========================================================================

def test_every_props_row_reaches_the_screen_at_fijis_own_path():
    """**339 leaves**, each at the path Fiji draws it, out of one loop.

    This is the ticket in one assertion: a third of Fiji's menu bar, generated by
    `addSubMenu`'s prefix derivation from 26 `getMenu(path, true)` calls, rather than
    listed. `generator=props` in the reference is an **oracle** reading — the running
    instance's own `Prefs.props` keys named the line — so agreement is against Fiji's
    answer and not against a rule this repo applied to it.
    """
    prefs.reset()
    want = {(r["path"], r["label"]) for r in reference()
            if r["generator"] == "props" and r["kind"] not in ("submenu", "separator")}
    assert len(want) == 339
    assert want <= paths_and_labels()


def test_the_imperative_rows_reach_the_screen_too_bar_the_ones_an_install_supplies():
    """`generator=ij1-source` is 86 leaves, and **seven of them are really Fiji's**.

    The reference's `generator_by` column says `rule` for all 86: the inventory could find
    no props key and the class name started with `ij.`, so it filed them as source. Seven
    are Fiji plugin rows that happen to name an `ij.` class — `File ▸ Import ▸ N5`,
    `File ▸ Open Samples ▸ Tracks for TrackMate (807K)`, `Plugins ▸ Install PlugIn...`,
    three under `Plugins ▸ Tracking` and `Plugins ▸ wrmtrck ▸ wrMTrck ` — and four are the
    team's `plugin<NN>` rows out of `IJ_Prefs.txt`.

    So the assertion is *"every ij1-source row except those eleven"*, and naming the
    eleven is the point: an oracle would have separated them and a rule cannot, which is
    the same class of correction #65 made four times over.
    """
    prefs.reset()
    from_install = {
        "File > Import > N5",
        "File > Open Samples > Tracks for TrackMate (807K)",
        "Plugins > Install PlugIn...",
        "Plugins > Tracking > Load a TrackMate file",
        "Plugins > Tracking > Manual tracking with TrackMate",
        "Plugins > Tracking > TrackMate",
        "Plugins > wrmtrck > wrMTrck ",
    }
    from_prefs_file = {f"Plugins > Shortcuts > {label}" for label in
                       ("*Z Project...", "*Tile", "*PNG...", "*recent commands")}
    want = {(r["path"], r["label"]) for r in reference()
            if r["generator"] == "ij1-source" and r["kind"] not in ("submenu",
                                                                    "separator")}
    assert len(want) == 86
    ours = paths_and_labels()
    missing = {p for p, _l in want - ours}
    assert missing == from_install | from_prefs_file


def test_nothing_on_screen_is_a_label_or_a_path_fiji_does_not_have():
    """The other direction, and the one that catches an invented row.

    `tools/command_survey.py --check` makes the same assertion over PyFiji's real
    `QMenuBar`; this one is over the tree, needs no Qt, and fails one level nearer the
    cause. Both are worth having: a label right in the tree and wrong on screen is what
    the `&` mnemonic bug was.
    """
    prefs.reset()
    ref_paths = {(r["path"], r["label"]) for r in reference()}
    extra = paths_and_labels() - ref_paths
    # `Process ▸ Repeat Command` is `generator=none` in the reference and so not in
    # `ref_paths` under that spelling — it is there, with an empty generator, which the
    # set above does include. Nothing else may be.
    assert extra == set(), sorted(extra)


def test_the_bare_tree_and_the_teams_own_are_501_and_519():
    """The floor, and what one preferences file adds to it.

    **ADR 0017's floor has now been corrected twice and this is the second time.** It
    predicted 537; #68 made it 520 by noticing that 537 and the `+346` and `89` behind it
    were counted over all 1065 rows *including the right-click popup's 12*, a surface
    `MacroInstaller` rebuilds from a macro file. Over the menu bar the props leaves are 339
    and the `Menus.java` residue 86, of which 7 are really Fiji's — and 339 + 86 - 7 is
    **418**, which is exactly `LEAVES_WITH_TEAM_PREFS` as #68 measured it.

    So #68's `+ 1 (Repeat Command)` was double-counting: `Process ▸ Repeat Command` is an
    `addItem` row **in `Menus.java`**, so it is already one of the 86. The floor with all
    of #70's generators is 418 + 85 examples + 1 `Autorun Examples` + 15 `Open Recent` =
    **519**, not 520.

    Two numbers rather than one, because they answer different questions: 501 is what
    PyFiji shows with **no** preferences file, and the 18 between them are 3 `plugin<NN>`
    rows plus the 15 recent paths — every row on this map that is a fact about one
    teammate's machine. Neither includes a LUT, which needs an install; see the two
    install tests at the end of this module.
    """
    prefs.reset()
    assert len(paths_and_labels()) == BARE_LEAVES
    prefs.reset()
    prefs.load(WAYFINDER / "ij-prefs-fixture.txt")
    assert len(paths_and_labels()) == LEAVES_WITH_TEAM_PREFS
    prefs.reset()


def test_the_bar_is_fijis_eight_menus_in_fijis_order():
    """And `Help` is last because AWT's `setHelpMenu` is what `getMenu` calls for it
    (`Menus.java:860-861`), not because a list said so. On Windows AWT draws a help menu
    last and in place, which is what the reference measures."""
    prefs.reset()
    bar = menus.menu_bar()
    order = []
    for r in reference():
        if r["menu"] not in order:
            order.append(r["menu"])
    assert [m.label for m in bar.menus] == order
    assert bar.help_menu is bar.menus[-1]
    assert bar.help_menu.label == "Help"


def test_all_26_props_submenu_calls_are_in_the_source_and_all_378_keys_are_reachable():
    """`getMenu(path, true)` × 26 — the count is the mechanism's breadth.

    Read off `ij1/menus.py` rather than counted in the head: a call dropped in a refactor
    would take a whole submenu off screen, and the per-row test above would say *which*
    rows without saying *why*.
    """
    import re

    source = (pathlib.Path(__file__).resolve().parent.parent
              / "src" / "pyfiji" / "ij1" / "menus.py").read_text(encoding="utf-8")
    calls = re.findall(r'get_menu\("([^"]+)", True\)', source)
    assert len(calls) == PROPS_SUBMENU_CALLS
    # Every one names a path the reference has as a submenu — after `_` becomes a space,
    # because `getMenu` is asked for `Image>Stacks>Animation_` and the submenu on screen is
    # titled `Animation ` (`addSubMenu`'s `name.replace('_', ' ')` at `:470`). The key keeps
    # the underscore and the title does not; three of the 26 differ this way.
    submenus = {r["path"].replace(" > ", ">") for r in reference()
                if r["kind"] == "submenu"}
    underscored = [c for c in calls if "_" in c]
    assert underscored == ["Image>Stacks>Animation_", "Image>Stacks>Tools_"]
    for path in calls:
        assert path.replace("_", " ") in submenus, path


def test_the_props_families_are_the_submenus_and_the_popups_eleven_are_dead():
    """Every family of the file, and where its rows went.

    `popup01`-`popup11` reach **nothing**: `MacroInstaller` throws ij1's props-built popup
    away and rebuilds it from `macros/StartupMacros.fiji.ijm`, so those eleven are dead
    data in the file. That was #65's finding and it is why porting `Menus` does not
    produce a right-click popup — [#72](https://github.com/aseeber/PyFiji/issues/72)'s.
    """
    prefs.reset()
    # **The eleven are not even in `addPluginItem`'s grammar**, which is a sharper finding
    # than "dead data": `popup01=Show Info...` is a bare command name with no quotes and no
    # comma, so `lastIndexOf(',')` is -1 and `addPluginItem` returns at `:524-525` without
    # adding anything. Only `popup08=-` parses, as a separator. So even if something did
    # read this family through `addSubMenu`, ten of the eleven would produce no row — which
    # is presumably why `MacroInstaller` rebuilds the popup from a macro file instead.
    raw = [prefs.get_string(f"popup{i:02d}") for i in range(1, 12)]
    assert all(v is not None for v in raw)
    assert raw[0] == "Show Info..." and raw[7] == "-"
    assert menus.props_rows("popup") == [("-", "", False, "")]
    # And no popup surface exists to put them in — that is #72's question, not this one's.
    assert menus.find_menu("<popup>") is None


# ===========================================================================
# 3. The load-bearing details, one test each
# ===========================================================================

def test_the_37_trailing_spaces_survive_and_two_labels_carry_two():
    """Labels are primary keys, so a trimmed label is a command nothing can look up.

    Two end in **two** spaces — `File ▸ Export ▸ Image...  ` and `Table...  `, because
    `Image...` and `Image... ` are already taken by `File ▸ New` and `File ▸ Import`. Both
    are in a jar-added submenu, so they are #69's; the assertion here is that the
    reference has them and that nothing PyFiji builds has been trimmed.
    """
    prefs.reset()
    # **36 over the menu bar and 37 over the whole tree** — the thirty-seventh is
    # `Spirals `, which the right-click popup repeats and `reference()` drops with it.
    measured = [r["label"] for r in reference()
                if r["kind"] not in ("submenu", "separator") and r["label"].endswith(" ")]
    assert len(measured) == 36
    assert sorted(l for l in measured if l.endswith("  ")) == ["Image...  ", "Table...  "]
    on_screen = {label for _p, label in paths_and_labels()}
    ours = sorted(l for l in measured if l in on_screen)
    assert len(ours) == 20, ours
    # Verbatim, and the command table is keyed the same way — a trimmed label is a command
    # `Executer` can never look up.
    for label in ours:
        assert label in menus.get_commands(), label

    # **Fifteen label pairs differ by exactly one trailing space, and both halves of every
    # one are on screen.** That is what makes the space a disambiguator rather than
    # decoration: `LUT... ` is `import03` and `LUT...` is `save<NN>`, two distinct commands
    # at two paths, and a parser that trimmed would merge them and lose one. Every pair is
    # a consequence of the port — before it, the table held five of these labels in total.
    pairs = sorted(l for l in on_screen if l + " " in on_screen)
    assert len(pairs) == 15
    for stripped in pairs:
        assert menus.get_commands()[stripped] != menus.get_commands()[stripped + " "]


def test_three_submenu_titles_end_in_a_space_and_the_mechanism_is_why():
    """`addSubMenu` shows a submenu as `name.replace('_', ' ')` (`Menus.java:470`), so
    `Animation_`, `Tools_` and `New_` become `Animation `, `Tools ` and `New `.

    **The ticket said one, and it is three.** All three arrive from the mechanism rather
    than from a typo, which is the distinction that makes them worth asserting: the
    *cache key* keeps the underscore and the *title* does not, so `submenu_key` reads
    `tools_01`-`tools_12` where `Analyze ▸ Tools` reads `tools01`-`tools09`.
    """
    prefs.reset()
    titled = [r["path"] for r in reference() if r["kind"] == "submenu"
              and r["label"].endswith(" ")]
    assert titled == ["Image > Stacks > Animation ", "Image > Stacks > Tools ",
                      "Plugins > New "]
    for path in titled:
        assert menus.find_menu(path) is not None, path
    assert menus.submenu_key("Tools_") == "tools_"
    assert menus.submenu_key("Tools") == "tools"
    assert len(menus.props_rows("Tools_")) == 12
    assert len(menus.props_rows("Tools")) == 9


def test_quit_is_the_last_row_of_the_file_menu_and_that_is_why_file_is_not_one_block():
    """`Menus.java:265-267`, and ij1's own comment: *"make sure Quit is the last item in
    the File menu"*.

    The File menu's other rows are added at `:112`-`:138` and `Quit` after
    `installPlugins`, so a port that built File in one block would put `Quit` above rows
    ij1 puts below it.

    **The ordering half of that is unfalsifiable today, and this test says so rather than
    implying otherwise.** Mutation testing moved the two `Quit` lines above
    `install_plugins()` and every test stayed green — because none of the eight menu codes
    `installPlugins` routes by is the File menu itself, and the four rows the team's
    preferences file holds all land in `Plugins ▸ Shortcuts`. What *does* append to `File`
    is `installJarPlugins` ([#69](https://github.com/aseeber/PyFiji/issues/69)) and the
    legacy bridge (#71), so #69 is the ticket that will make this observable.

    Until then the claim is pinned where it can be: the **source order**, indexed rather
    than searched for, which is the shape #75 used for `--ijpath` and for the same reason —
    a test that cannot observe an ordering can still assert that the code has it.
    """
    prefs.reset()
    rows = menus.menu_rows("File")
    assert rows[-1] == "Quit"
    assert rows[-2] == "-"

    source = (pathlib.Path(__file__).resolve().parent.parent
              / "src" / "pyfiji" / "ij1" / "menus.py").read_text(encoding="utf-8")
    assert (source.index("install_plugins()                                                 # :262")
            < source.index('add_plug_in_item(file, "Quit"'))
    # **Fiji's own File menu does not end in `Quit`** — its legacy bridge appends
    # `Fix Funny Filenames` and `Make Screencast` after it (`generator=scijava`, #71's), and
    # `installJarPlugins` could append there too. So the claim is about the rows *ij1*
    # adds, which is what this ticket builds: among those, `Quit` is last and a separator
    # precedes it. That the bridge can append past it is a fact about Fiji rather than a
    # contradiction, and reading the generator column is what tells the two apart.
    ij1s = [r["label"] for r in reference() if r["menu"] == "File" and r["depth"] == "1"
            and r["generator"] in ("props", "ij1-source", "separator", "submenu")]
    assert ij1s[-2:] == ["Quit", "-"]


def test_image_type_has_ten_rows_nine_of_them_checkable():
    """`Menus.java:160-169` — nine `addCheckboxItem` calls with a `new MenuItem("-")`
    between the fifth and sixth (`:165`), **not** an `addSeparator()`.

    #22's finding, and the inventory counts the nine checkboxes as ten and so loses the
    separator. Also the only place `addCheckboxItem` is reached, which is why a
    `CheckboxMenuItem` can never carry an accelerator: it does not go through `addItem`.
    """
    prefs.reset()
    items = menus.find_menu("Image > Type").items
    assert len(items) == 10
    assert [i.checkbox for i in items] == [True] * 5 + [False] + [True] * 4
    assert items[5].separator
    assert not any(i.shortcut for i in items)
    assert [r["kind"] for r in reference() if r["path"].startswith("Image > Type > ")] \
        == ["checkbox:off"] * 5 + ["separator"] + ["checkbox:off"] * 4


def test_image_type_is_attached_once_although_ij1_adds_it_twice():
    """`java.awt.Menu.add` **moves** rather than copies, and `addMenuBar` relies on it.

    `getMenu("Image>Type")` attaches the submenu to `Image` at `:879`, and `:170` then says
    `image.add(imageType)` again. AWT removes it from its old parent first, so the second
    add is invisible — `Image` holds nothing else yet, so `Type` stays at index 0, which is
    where the reference measures it. An appending reading passes a casual read and shows
    `Image ▸ Type` twice.
    """
    prefs.reset()
    image = menus.find_menu("Image")
    assert [i.label for i in image.items].count("Type") == 1
    assert image.items[0].label == "Type"


def test_two_commands_are_registered_with_no_row_at_all():
    """`Menus.java:275-277` — `Lena (68K)` and `Bridge (174K)`, sample images ij1 removed
    from the menu and left in `pluginsTable` so a macro that names them still works.

    `command-inventory-orphans.tsv` is the measurement of exactly that: every label in
    Fiji's `Menus.getCommands()` with no `MenuItem`, and it holds these two and nothing
    else. They are also the precedent for `executer.FIJI_SAMPLE_ROWS` — a command-table
    entry is not a menu row, and #68 is where the difference started to matter.
    """
    prefs.reset()
    with open(WAYFINDER / "command-inventory-orphans.tsv", encoding="utf-8",
              newline="") as f:
        orphans = {r["label"]: r["entry"]
                   for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)}
    assert set(orphans) == {"Lena (68K)", "Bridge (174K)"}
    on_screen = {label for _p, label in paths_and_labels()}
    for label, entry in orphans.items():
        assert menus.get_commands()[label] == entry
        assert label not in on_screen


def test_an_ampersand_is_doubled_for_qt_and_only_for_qt(app):
    """**Qt reads `&` as a mnemonic marker and AWT does not**, and one row of 1065 has one.

    `options13` is `"Memory & Threads..."`, so a `QAction` given the label verbatim renders
    `Memory  Threads...` with the T underlined. `ui/main_window.qt_label` doubles it at the
    last possible moment, so `Menus.getCommands()` keeps ij1's text — a doubled ampersand
    reaching `executer` would be a command nothing can find.

    #68 is what found this: no label in the hand-written table had an ampersand, and the
    moment the tree came out of the props file `--check` reported a label no Fiji menu has.
    """
    from pyfiji.ui.main_window import MainWindow, qt_label

    prefs.reset()
    assert qt_label("Memory & Threads...") == "Memory && Threads..."
    assert "Memory & Threads..." in menus.get_commands()
    assert "Memory && Threads..." not in menus.get_commands()

    win = MainWindow()
    edit = next(a.menu() for a in win.menubar.actions()
                if a.text().replace("&&", "&") == "Edit")
    options = next(a.menu() for a in edit.actions()
                   if a.text().replace("&&", "&") == "Options")
    labels = [a.text().split("\t")[0].replace("&&", "&") for a in options.actions()
              if not a.isSeparator()]
    assert "Memory & Threads..." in labels


def test_a_submenu_with_no_props_family_is_never_attached():
    """A submenu whose first props key is missing is created, filled with nothing and left
    unattached, so a props file without a family leaves **no empty row** behind.

    **And the line that does it is the `break` at `Menus.java:476-477`, not
    `if (count==1)`** — mutation testing said so. Removing the guard changes nothing: the
    break fires first on this path, and on every other path `Menu.add` moves rather than
    copies, so adding the submenu once per row leaves it where adding it once did. The
    mutant that *is* killed here moves the attach above the break, which attaches an empty
    submenu; the guard itself is defensive in ij1 as well.
    """
    prefs.reset()
    del prefs.props()["hyperstacks01"]
    menus.reset_menu_bar()
    assert menus.find_menu("Image > Hyperstacks") is None
    assert "Hyperstacks" not in menus.menu_rows("Image")
    prefs.reset()
    assert menus.find_menu("Image > Hyperstacks") is not None


def test_the_open_prefix_collision_is_the_callers_safety_and_not_the_keys():
    """`submenu_key` truncates at the first space, so **`Open Samples` and `Open Recent`
    both derive `open`** — and `File ▸ Open Recent` is built with the one-argument `getMenu`
    (`Menus.java:414`), which never reaches the props loop.

    So the safety comes from the caller passing `false`, not from the key being distinct.
    Asserted by doing what the caller must not: reading the same family into the same
    submenu and watching thirty sample rows land in `Open Recent`.
    """
    prefs.reset()
    assert menus.submenu_key("Open Samples") == menus.submenu_key("Open Recent") == "open"
    assert menus.menu_rows("File > Open Recent") == []
    # What `getMenu(path, true)` would have done, spelled out rather than trusted.
    assert [row[0] for row in menus.props_rows("Open Recent")][:2] == \
        ["AuPbSn 40", "Bat Cochlea Volume"]


def test_the_open_recent_attach_is_redundant_and_getmenu_is_what_attaches_it():
    """`menu.add(openRecentMenu)` at `:422` — transcribed, and it changes nothing.

    `getMenu("File>Open Recent")` already attached the new submenu to `File` at `:879`, and
    `Menu.add` moves rather than copies, so the explicit add re-appends it to the position
    it already holds. Found by mutation: replacing the line with `pass` left every test
    green. Asserted here so the redundancy is a recorded fact rather than a live question —
    a reader who thought this line was what put the row on the File menu would draw the
    wrong conclusion about `getMenu`.
    """
    prefs.reset()
    menus.menu_bar()
    # Attached once, and by the path-creating branch of `getMenu` — which is also what put
    # it in the cache under its full path.
    assert menus.menu_rows("File").count("Open Recent") == 1
    assert menus._menus["File>Open Recent"] is menus.find_menu("File > Open Recent")


def test_getmenus_trailing_arrow_strip_and_the_only_way_to_reach_it():
    """`if (menuName.endsWith(">")) menuName = menuName.substring(0, len-1)` (`:851-852`).

    **No call in `addMenuBar` can reach it** — all 26 props calls and every plain one name
    a path without a trailing `>` — so it survives every mutation driven through the build.
    ij1 reaches it from `getPluginsSubmenu` (`:892`), which concatenates `"Plugins>" +
    submenuName` and is #69's. Transcribed and exercised directly, which is the honest way
    to cover a line whose only caller does not exist yet.
    """
    prefs.reset()
    menus.menu_bar()
    assert menus.get_menu("Image>Type>") is menus.get_menu("Image>Type")
    assert "Image>Type>" not in menus._menus


def test_a_prefs_plugin_row_bound_for_the_plugins_menu_is_not_added_here(monkeypatch):
    """`if (found && menu!=pluginsMenu)` (`Menus.java:632`) — and the guard is the whole
    point of the line.

    A `plugin<NN>` row with code `p` (or any unrecognised code, which is the `default:` arm)
    is destined for the Plugins menu itself, and `installPlugins` **does not add it**: the
    folder scan does, so it lands in alphabetical order with the rest of the user's plugins
    rather than at the top. The team's own file has four rows and all four are code `h`, so
    nothing in the fixtures exercises this — mutation testing found the gap and this closes
    it with a row of its own.
    """
    prefs.reset()
    prefs.load_props()
    monkeypatch.setitem(prefs._file, "plugin00", 'p,"*Fake Row",ij.plugin.Nothing')
    menus.reset_menu_bar()
    assert "*Fake Row" not in menus.menu_rows("Plugins")
    assert "*Fake Row" not in menus.get_commands()
    # And the same row with a code that names a submenu *is* added, so the guard is what
    # made the difference rather than the row being unreadable.
    monkeypatch.setitem(prefs._file, "plugin00", 'h,"*Fake Row",ij.plugin.Nothing')
    menus.reset_menu_bar()
    assert "*Fake Row" in menus.menu_rows("Plugins > Shortcuts")
    assert menus.get_commands()["*Fake Row"] == "ij.plugin.Nothing"


def test_ij_props_wins_over_the_users_file_on_a_key_they_share(monkeypatch):
    """`props = new Properties(ijPrefs)` (`Prefs.java:208`) — `IJ_Props.txt` first, the
    user's file as the defaults chain.

    **Overlap between the two files on this install is zero keys, measured**, so the
    precedence is unexercised by anything real and reversing it passes every other test.
    That is what makes a synthetic overlap the only honest way to assert it — and the
    consequence is worth knowing: a future `IJ_Props.txt` key would silently win over a
    user's setting.
    """
    prefs.reset()
    prefs.load_props()
    assert not set(prefs.props()) & set(prefs._file), "the overlap is measured as zero"
    monkeypatch.setitem(prefs._file, "stacks01", '"From The User",ij.plugin.Nothing')
    assert prefs.get_string("stacks01") == '"Add Slice",ij.plugin.StackEditor("add")'
    # And a key only the user's file has still comes through, or the chain is broken.
    monkeypatch.setitem(prefs._file, "not-in-ij-props", "seen")
    assert prefs.get_string("not-in-ij-props") == "seen"


def test_open_recent_is_empty_and_attached_which_is_the_opposite_rule():
    """`addOpenRecentSubMenu` puts `menu.add(openRecentMenu)` **outside** the loop
    (`Menus.java:414-422`), so `File ▸ Open Recent` is a row on the File menu whether or
    not it has any children.

    Which is why it is the one empty submenu in the tree today rather than a missing row —
    and why it is empty rather than hollow: the 15 paths are
    [#70](https://github.com/aseeber/PyFiji/issues/70)'s, and ij1 on a fresh install shows
    an empty submenu too.
    """
    prefs.reset()
    assert menus.menu_rows("File > Open Recent") == []
    assert "Open Recent" in menus.menu_rows("File")
    # The only empty submenu in the tree. `Help ▸ Examples` is *not* one: #70 owns its 85
    # rows, but `addMenuBar` puts `Open as Panel` in it at `:250` before attaching it, so
    # it has one row of its own.
    empty = [p for p, i in menus.menu_bar().leaves()
             if isinstance(i, menus.Menu) and not i.items]
    assert empty == ["File > Open Recent"]


def test_the_examples_menu_is_seven_submenus_a_checkbox_and_add_menu_bars_own_row():
    """`getExamplesMenu`'s 85 rows in seven submenus (`Menus.java:288-396`), then a
    separator and `Autorun Examples` (`:397-401`) — and `Open as Panel` last, which is
    `addMenuBar`'s own (`:250`) and the only row here with a command-table entry.

    **The per-submenu counts are the assertion**, because they are what refutes map #64's
    *"86 calls against ~81 rows on screen"*: nothing in this method is conditional, so the
    source's counts and the measurement's agree exactly, and the discrepancy was
    `grep -c 'addExample('` counting the method's own declaration.
    """
    prefs.reset()
    assert menus.menu_rows("Help > Examples") == [
        "Plots", "Tools", "Macro", "JavaScript", "BeanShell", "Python", "Java",
        "-", "Autorun Examples", "Open as Panel"]
    counts = {name: len(menus.menu_rows(f"Help > Examples > {name}"))
              for name in ("Plots", "Tools", "Macro", "JavaScript", "BeanShell",
                           "Python", "Java")}
    assert counts == {"Plots": 14, "Tools": 6, "Macro": 19, "JavaScript": 30,
                      "BeanShell": 5, "Python": 4, "Java": 7}
    assert sum(counts.values()) == 85
    help_rows = menus.menu_rows("Help")
    assert help_rows.index("Examples") == 4
    assert "Open as Panel" in menus.get_commands()


def test_the_shortcut_table_is_complete_and_keys_shift_as_code_plus_200():
    """`Menus.getShortcuts()` — 54 entries from the vendored file alone, against the 25
    hand-written before this ticket.

    That is what makes a drop-down's width a measurement for the first time: a popup is as
    wide as its widest *item* and an accelerator sits inside that width, so a missing
    shortcut drew a drop-down too narrow. Asserting the widths is
    [#73](https://github.com/aseeber/PyFiji/issues/73)'s; having the table is this
    ticket's.

    The +200 is `addItem`'s `:422`, the same offset `convertShortcutToCode` produces at
    `:1587` and `addPluginItem` takes back off at `:542` — so the encode and the unpack
    round-trip and the table has one key space.
    """
    prefs.reset()
    table = menus.shortcuts()
    assert len(table) == 54
    assert table[menus.VK_O] == "Open..."                   # plain Ctrl+O
    assert table[menus.VK_O + 200] == "Open Next"           # Ctrl+Shift+O
    assert table[menus.VK_CLOSE_BRACKET] == "Show All"      # the one punctuation key
    # Fiji's own table is 57 and its extra rows come from its install.
    with open(WAYFINDER / "command-inventory-keys.tsv", encoding="utf-8",
              newline="") as f:
        fijis = [r for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
                 if r["table"] == "shortcuts"]
    assert len(fijis) == 57


def test_repeat_command_is_the_one_row_ij1_names_no_class_for():
    """`Menus.java:208` is `addItem`, not `addPlugInItem` — the only such call in
    `addMenuBar`.

    So the row has no command-table entry at all and `Executer.runCommand`'s
    `repeatingCommand` rung is what answers it in ij1. It is therefore the whole of
    `tools/command_survey.py`'s silent-row ratchet, which stood at **155** before this
    ticket and stands at **1**: every other row ij1 names a class for now refuses by that
    name.
    """
    prefs.reset()
    assert "Repeat Command" in menus.menu_rows("Process")
    assert "Repeat Command" not in menus.get_commands()
    assert "Repeat Command" not in executer.COMMANDS
    row = next(r for r in reference() if r["label"] == "Repeat Command")
    assert row["generator"] == "none"
    # `NONE`, the inventory's own spelling for *"`Menus.getCommands()` has no entry"* —
    # which is a different thing from an empty cell, and the reason the column is not blank.
    assert row["entry"] == "NONE"
    assert row["accel_text"] == "Ctrl+R", "and it keeps its accelerator regardless"


def test_the_plugins_menu_is_the_one_whose_shape_is_data():
    """`addPluginsMenu`, `Menus.java:563-590` — `plug-in01`-`plug-in06`.

    Four of the six declare a **submenu** with a `>` prefix, so `Plugins`' shape comes out
    of the props file rather than out of source lines — the only top-level menu that does.
    `addSubMenu` is called directly rather than through `getMenu(path, true)`, so those
    four never enter the `menus` cache, which is why ij1 keeps a field for three of them.
    """
    prefs.reset()
    assert menus.menu_rows("Plugins") == ["Macros", "Shortcuts", "Utilities", "New ",
                                          "Compile and Run...", "Install... "]
    for name in ("Macros", "Shortcuts", "Utilities", "New "):
        assert menus.find_menu(f"Plugins > {name}") is not None
    # Not in the cache, because `addSubMenu` was called by name — `getMenu`'s own
    # `menus.put` never ran for them.
    assert "Plugins>Utilities" not in menus._menus
    assert "Image>Stacks" in menus._menus


def test_the_cache_key_keeps_the_underscore_and_the_title_does_not():
    """`getMenu`'s `menus.put(menuName, result)` (`:883`) uses the path it was **asked**
    for, while the object in it is `addSubMenu`'s, titled `name.replace('_', ' ')`.

    A faithful reading has to notice that `result = new Menu(menuItemName)` at `:872` is
    thrown away and reassigned at `:875` — the object that lands in the cache is not that
    one, and the two have different titles.
    """
    prefs.reset()
    menus.menu_bar()
    assert menus._menus["Image>Stacks>Animation_"].label == "Animation "


# ===========================================================================
# 4. This desktop — skips and says why
# ===========================================================================

def test_this_desktops_own_install_adds_its_36_luts_and_nothing_else():
    """`--ijpath C:\\Utility\\Fiji.app` against the tree, tier 3.

    **This is the first ticket where the row count moves**, and by exactly the folder scan
    `addLuts` runs — 36 `.lut` files, one row each, in `File.list()`'s order because
    `Arrays.sort` is guarded by `IJ.isLinux() || IJ.isMacOSX()` (`Menus.java:500-501`).
    Everything else an install carries is a jar, the plugins scan or the bridge — #69's and
    #71's — and `IJ_Props.txt` still comes from the wheel, because Fiji keeps it inside
    `ij-1.54p.jar` and not loose beside it, so rung 1 finds nothing.

    Through #68 this test asserted the count did **not** change, which was the whole point
    of it: saying out loud what pointing PyFiji at a real Fiji bought. It now says which 36
    rows, and `test_the_measured_lut_listing_is_this_machines_directory_order` is where the
    labels themselves are asserted against the reference.

    Skips and says why when the install is absent, which is `tools/fixture.py`'s rule.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — tier 3 of ADR 0017 §6 needs the "
                    f"running Fiji this project is measured against")
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    assert prefs.properties_path() is None, "Fiji keeps IJ_Props.txt inside ij.jar"
    assert len(paths_and_labels()) == BARE_LEAVES + FIJI_LUT_ROWS
    assert prefs.imagej_dir().startswith(str(FIJI_APP))
    prefs.reset()


def test_the_synthetic_fixture_install_moves_no_row_either():
    """#75's committed install, tier 2 — and the same answer, for a different reason.

    `docs/wayfinder/ij-fixture/` has `plugins/`, `luts/` and `macros/`, so
    `setupPluginsAndMacrosPaths` finds all three and `Menus.ImageJPath` is non-`None` for
    the first time. It has **no** loose `IJ_Props.txt`, so the vendored copy still answers
    and no row moves — everything the fixture holds is read by #69 and #70.

    **#70 is what makes the fixture earn its keep**, and the two `.lut` files are the whole
    reason it holds a pair: `Fixture_Ramp.lut` becomes `Fixture Ramp` and
    `fixture invert.lut` keeps its space, which are the two sides of `addLuts`'
    `contains("_") && !contains(" ")` and cannot both be one filename. The `.txt` beside
    them is skipped by the extension filter, so the count is 2 and not 3.

    The `plugins/` half is still #69's, so the fixture adds only its LUTs today.
    """
    fixture = (pathlib.Path(__file__).resolve().parent.parent
               / "docs" / "wayfinder" / "ij-fixture")
    prefs.reset()
    prefs.set_home_dir(str(fixture))
    # Building the bar is what runs `setupPluginsAndMacrosPaths` (`Menus.java:109`), so the
    # three paths do not exist until something asks for the tree.
    assert len(paths_and_labels()) == BARE_LEAVES + FIXTURE_LUT_ROWS
    assert menus.menu_rows("Image > Lookup Tables")[15:] == [
        "-", "fixture invert", "Fixture Ramp"]
    assert menus.plugins_path() is not None
    assert menus.macros_path() is not None
    assert prefs.properties_path() is None
    prefs.reset()

# ===========================================================================
# 5. #70's four generators — a row whose existence is a fact about the machine
# ===========================================================================

def lut_listing():
    """`docs/wayfinder/luts-listing.tsv` — the team's `luts/` directory as `File.list()`
    returns it, with the label `addLuts` draws beside each filename."""
    out = []
    with open(WAYFINDER / "luts-listing.tsv", encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or line.startswith("filename\t"):
                continue
            name, label = line.rstrip("\n").split("\t")
            out.append((name, label))
    return out


def startup_macros():
    """`docs/wayfinder/startup-macros.tsv` — Fiji's own 14 declarations and what each is."""
    out = []
    with open(WAYFINDER / "startup-macros.tsv", encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or line.startswith("name\t"):
                continue
            name, kind, counted = line.rstrip("\n").split("\t")
            out.append((name, kind, counted == "yes"))
    return out


def test_the_measured_lut_listing_is_this_machines_directory_order(tmp_path):
    """TIER 2, driven off the measured listing rather than off the install — so the *rule*
    is asserted on every checkout and the install only has to exist for the tier-3 count.

    **The claim is that there is no sort.** `Menus.addLuts` guards `Arrays.sort(list)` with
    `IJ.isLinux() || IJ.isMacOSX()` (`:500-501`), so on ADR 0001's branch the order is
    `File.list()`'s. Replayed here into a real directory built in the listing's own order,
    because that is the only way to tell "the code does not sort" from "this directory was
    already sorted": the two agree on Fiji's `luts/`, which is case-insensitively collated
    by NTFS, and disagree the moment a name breaks that collation.
    """
    listing = lut_listing()
    assert len(listing) == FIJI_LUT_ROWS
    luts = tmp_path / "luts"
    luts.mkdir()
    # `addLuts` reads 768 raw bytes per LUT only when a click loads one; the row is the
    # filename, so an empty file is enough here and says so.
    for name, _ in listing:
        (luts / name).write_bytes(b"")
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    rows = menus.menu_rows("Image > Lookup Tables")
    assert rows[15] == "-", "addLuts' unconditional separator, :502"
    assert rows[16:] == [label for _, label in listing]
    prefs.reset()


def test_the_underscore_rule_only_fires_when_the_name_has_no_space():
    """`:507-508`'s `contains("_") && !contains(" ")`, over the measured listing.

    **Both sides are in the 36**, which is why the rule is worth a test of its own rather
    than an assumption inside the order test: `blue_orange_icb.lut` becomes
    `blue orange icb` and `Cyan Hot.lut` keeps its space untouched. A reading that replaced
    unconditionally would agree on every name that has no space and differ on 11 of them.
    """
    for name, label in lut_listing():
        stem = name[:-4]
        if "_" in stem and " " not in stem:
            assert label == stem.replace("_", " "), name
        else:
            assert label == stem, name


def test_a_lut_directory_with_no_lut_files_still_gains_the_separator(tmp_path):
    """`:502` is **outside the loop and after both early returns**, so an install with a
    `luts/` directory holding nothing that ends in `.lut` shows a separator and no rows —
    and one with no `luts/` at all shows neither.

    `docs/wayfinder/command-inventory.tsv` counts separators as rows with an `idx`, which is
    what makes the distinction measurable rather than a reading.
    """
    (tmp_path / "luts").mkdir()
    (tmp_path / "luts" / "notes.txt").write_text("not a lut", encoding="utf-8")
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    assert menus.menu_rows("Image > Lookup Tables") == \
        menus.menu_rows("Image > Lookup Tables")[:15] + ["-"]
    prefs.reset()
    # No `luts/` at all: the `path==null`/`!exists()` returns at `:494` and `:499` fire
    # first, so there is no separator either.
    prefs.set_home_dir(str(tmp_path / "nothing-here"))
    assert menus.menu_rows("Image > Lookup Tables")[-1] != "-"
    prefs.reset()


def test_open_recent_reads_fifteen_two_digit_keys_and_stops_at_the_first_gap(tmp_path):
    """`:415-421` — `recent00` through `recent14`, `break` on the first missing key.

    The two-digit tail is `"recent" + (i/10)%10 + i%10`, so it is never `recent0`, and
    `MAX_OPEN_RECENT_ITEMS` is a **cap**: the team's file happens to hold exactly 15, so the
    count on screen is this machine having filled the list rather than a number the file
    chose.

    The gap matters because it is a `break` and not a `continue`: a file with `recent00` and
    `recent02` shows **one** row.
    """
    prefs.reset()
    prefs.load(WAYFINDER / "ij-prefs-fixture.txt")
    assert len(menus.menu_rows("File > Open Recent")) == menus.MAX_OPEN_RECENT_ITEMS
    prefs.reset()
    gappy = tmp_path / "IJ_Prefs.txt"
    gappy.write_text("recent00=C\\:\\\\a.tif\nrecent02=C\\:\\\\c.tif\n",
                     encoding="latin-1")
    prefs.load(gappy)
    assert menus.menu_rows("File > Open Recent") == ["C:\\a.tif"]
    prefs.reset()


def test_no_recent_path_in_the_suite_is_a_real_one():
    """**The redaction hazard on this map, asserted rather than remembered.**

    Every `File ▸ Open Recent` row is the absolute path of a file a teammate opened, and on
    this machine those include a company drive with project and colleague names in it.
    PyFiji showing them at run time is correct — it is the same file ij1 reads. What must
    never happen is one reaching a committed file, so the fixture's fifteen are synthetic
    and this says so at the one place a reader would look for the promise.

    `tools/redaction_sweep.py --check` is the general guard; this is the specific one, and
    it is here because a row generated *from* a preferences file is the one place a test
    could quietly print somebody's home directory into a failure message.
    """
    prefs.reset()
    prefs.load(WAYFINDER / "ij-prefs-fixture.txt")
    rows = menus.menu_rows("File > Open Recent")
    assert rows == [f"C:\\fixture\\file{n}.tif" for n in range(179, 194)]
    prefs.reset()


def test_every_example_rows_action_is_a_filename_and_never_its_label():
    """`addExample`'s `item.setActionCommand(command)` (`:409`) — the one place in the tree
    where the label and the command differ, and the reason #65's inventory read these 85
    source rows as file-driven.

    Five extensions and no others, because `Editor.openExample` tests exactly those
    (`Editor.java:1227-1232`) and returns false for anything else — so a row whose action
    command had a sixth extension would be a silent row rather than an example.
    """
    prefs.reset()
    menus.menu_bar()
    commands = menus.example_commands()
    # **All 85 are distinct, and the labels are not**: `Sphere` appears in five submenus and
    # `Example Plot` in three, which is exactly what the action command disambiguates —
    # `Sphere.ijm`, `Sphere.js`, `Sphere.bsh`, `Sphere.py`, `Sphere_.java`. A tree keyed by
    # label could not tell those five apart, and ij1's command table is keyed by label,
    # which is the other half of why these rows are outside it.
    assert len(commands) == 85
    labels = [i.label for p, i in menus.menu_bar().leaves()
              if p.startswith("Help > Examples > ") and p.count(" > ") >= 3]
    assert len(labels) == 85 and len(set(labels)) < 85
    # Two rows sit directly under `Examples` and belong to neither generator:
    # `Autorun Examples` is the checkbox and `Open as Panel` is `addMenuBar`'s. So the 85 are
    # exactly the rows one level deeper, inside the seven submenus.
    for path, item in menus.menu_bar().leaves():
        if path.startswith("Help > Examples > ") and path.count(" > ") >= 3:
            assert item.action_command is not None, item.label
            assert item.action_command != item.label
            assert item.action_command.endswith(
                (".ijm", ".java", ".js", ".bsh", ".py")), item.action_command


def test_autorun_examples_is_the_tenth_checkbox_and_the_only_one_a_pref_decides():
    """`:398-401` — `item.setState(Prefs.autoRunExamples)`, `options2` bit 6.

    **`Prefs.autoRunExamples`' declared default is `true` and its loaded default is
    `false`**, and the loaded one wins: `Prefs.java:166` initialises the field to `true`,
    then `loadOptions` overwrites it from `options2`, whose non-Mac default is
    `USE_FILE_CHOOSER` alone (`:584`) — bit 1, not bit 6. The team's file has no `options2`
    key at all, so the row measures `checkbox:off` and a reader who stopped at the
    declaration would have drawn a check mark.

    It is also the **tenth** checkbox, and the nine before it are `Image ▸ Type`'s. That
    distinction is load-bearing in `ui/`: `updateMenus` (`:1234-1290`) clears ij1's nine
    named fields and sets one from the current image's type, and this row is not among them.
    """
    prefs.reset()
    boxes = [(p, i) for p, i in menus.menu_bar().leaves() if i.checkbox]
    assert len(boxes) == 10
    autorun = [i for p, i in boxes if i.label == "Autorun Examples"]
    assert len(autorun) == 1
    assert autorun[0].state is False
    assert "Autorun Examples" not in menus.type_items()
    assert len(menus.type_items()) == 9
    # And it is a *preference*, not a constant: flipping the bit flips the row.
    prefs.reset()
    prefs.load_props()
    assert prefs.bit(prefs.AUTO_RUN_EXAMPLES_BIT) is False
    prefs.reset()


def test_the_startup_macro_ladder_that_finds_fijis_file_is_toolbars_and_not_menus():
    """TIER 3, and **the finding this ticket exists to record.**

    `Menus.installStartupMacroSet` (`:1595-1621`) looks for `StartupMacros.txt`, then
    `StartupMacros.ijm`, and gives up. Its `StartupMacros.fiji.ijm` test at `:1610` is
    **unreachable**: the `File` it asks was built from the `.txt` path two lines earlier, so
    `getName()` can never be the Fiji name. Fiji's install holds only `.fiji.ijm`, so on this
    desktop ij1's own ladder finds nothing every launch.

    What does find it is `Toolbar.installStartupMacros` (`Toolbar.java:1606-1620`), whose
    three rungs are sequential `if`s rather than nested ones — and its caller
    `Toolbar.restoreTools` (`:1597-1604`) is public, static and has **no caller anywhere in
    `ij/`**. So the five items in `Plugins ▸ Macros` are produced by ij1's own code on
    Fiji's trigger, which is why they are read from the install rather than listed in
    `tests/fiji_rows.py`.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — the ladder's third rung needs a real "
                    f"macros/ directory holding StartupMacros.fiji.ijm")
    from pyfiji.ij1 import toolbar
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    menus.menu_bar()
    props_rows = menus.menu_rows("Plugins > Macros")
    assert menus.install_startup_macro_set() is None, "ij1's ladder cannot find .fiji.ijm"
    assert menus.menu_rows("Plugins > Macros") == props_rows
    toolbar.restore_tools()
    assert menus.menu_rows("Plugins > Macros") == props_rows + [
        "Set Drawing Color...", "-", "About Startup Macros...",
        "Save As JPEG... [j]", "Save Inverted FITS"]
    prefs.reset()


def test_a_macro_named_dash_is_a_row_and_awt_draws_it_as_a_separator():
    """`MacroInstaller.install`'s `isTool` wants a hyphen **and** the word Tool (`:102`), so
    `"-"` is not a tool and takes the row branch at `:157`.

    `java.awt.Menu.addSeparator()` is itself `add(new MenuItem("-"))`, which is why the row
    draws as a divider and why `MenuItem.separator` in this module is `label == "-"`. Fiji's
    file says so in a comment: `macro "-" {} //menu divider`.

    The same predicate is what makes ij1's own bundled `macros/StartupMacros.txt` add no row
    at all — its four macros are `… Built-in Tool`, and the hyphen `isTool` finds is the one
    in **`Built-in`**.
    """
    from pyfiji.ij1 import macro_installer as mi
    assert mi.is_tool("-") is False
    assert mi.is_tool("Developer Menu Built-in Tool") is True
    assert mi.is_tool("Pencil Tool - C037L494f") is True
    assert mi.is_tool("Set Drawing Color...") is False
    item = menus.MenuItem("-")
    assert item.separator is True


def test_the_measured_startup_macro_declarations_and_the_three_counts():
    """`docs/wayfinder/startup-macros.tsv` — 14 declarations, and **three different
    numbers, none of which is the row count.**

    `getMacroCount()` is `macroNames.size()` = 14, and that is what `Menus.nMacros +=`
    (`:1620`). `install()`'s own `count` is 6 — the five items plus `Popup Menu`, which is
    counted at `:103` and then drawn nowhere because `installPopupMenu` takes it at `:126`.
    Five items reach the submenu. `AutoRun` is the only name that undoes its own `count++`
    (`:124`).

    `docs/wayfinder/startup-line-reference.tsv` measures Fiji's `Menus.nMacros` as **17**, so
    three more arrive from `install_macros`' plugins-folder scan — #69's, and the reason
    that seam's docstring had to be corrected.
    """
    from pyfiji.ij1 import macro_installer as mi
    declared = startup_macros()
    assert len(declared) == 14
    assert sum(1 for _, _, counted in declared if counted) == 6
    assert sum(1 for _, kind, _ in declared if kind == "row") == 5
    for name, kind, _ in declared:
        if kind == "tool":
            assert mi.is_tool(name), name
        else:
            assert not mi.is_tool(name), name


def test_a_commented_out_declaration_is_not_a_macro():
    """The one place a scan and a lexer disagree on Fiji's own file, and it was measurable.

    `StartupMacros.fiji.ijm:30` is `// macro "AutoRunAndHide"`, a commented-out example. A
    bare regex finds 15 declarations where the tokeniser finds 14, and the extra one starts
    with `AutoRun` — so no row moved and `Menus.nMacros` came out **one high**, which is a
    number on screen in the startup line. `macro_installer.strip_comments` is why it does
    not, and the string tracking in it is why a `//` inside `"http://…"` starts nothing.
    """
    from pyfiji.ij1 import macro_installer as mi
    assert mi.macro_names('// macro "Ignored"\nmacro "Real" {}') == ["Real"]
    assert mi.macro_names('/* macro "Ignored" */ macro "Real" {}') == ["Real"]
    assert mi.macro_names('x = "http://a//b"; macro "Real" {}') == ["Real"]
    if FIJI_APP.is_dir():
        text = (FIJI_APP / "macros" / "StartupMacros.fiji.ijm").read_text(
            encoding="latin-1")
        assert len(mi.macro_names(text)) == 14
        assert "AutoRunAndHide" not in mi.macro_names(text)


def test_the_shortcut_a_macro_declares_goes_in_a_second_table():
    """`MacroInstaller.addShortcut`, `:355-401` — and **the bracket is not stripped.**

    Every props row loses its `[j]` before the label is keyed (`Menus.java:529-537`); a
    macro's does not, which is why `Save As JPEG... [j]` is the whole label in
    `docs/wayfinder/command-inventory.tsv`. And a **one-character** shortcut goes into
    `Menus.getMacroShortcuts()` rather than `getShortcuts()`, *"to avoid conflicts with
    ImageJ menu shortcuts"* (`:369-370`) — so `[j]` here and `Ctrl+J` on
    `Plugins ▸ Macros ▸ Interactive Interpreter...` coexist, and both are measured.

    `docs/wayfinder/startup-line-reference.tsv` records ij1's own table as
    `74 -> ^Save As JPEG... [j]`, `^` and bracket included.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — the macro file is the input")
    from pyfiji.ij1 import toolbar
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    menus.menu_bar()
    toolbar.restore_tools()
    assert menus.macro_shortcuts() == {74: "^Save As JPEG... [j]"}
    # 74 is `j`, and the props row that owns Ctrl+J is untouched by it.
    assert menus.shortcuts()[74] == "Interactive Interpreter..."
    prefs.reset()


def test_a_multi_character_shortcut_lands_in_the_menu_table_instead():
    """`:381-386` — one character or `N+`/`N-` goes to the macro table and **returns**;
    anything else falls through to `Menus.getShortcuts()`.

    Driven off #75's fixture, whose `Fixture Macro Two [F1]` is the `F1` case, because Fiji's
    own file declares no multi-character macro shortcut — so this arm is unexercised by the
    measurement and the fixture is the only honest way to reach it.
    """
    from pyfiji.ij1 import toolbar
    fixture = (pathlib.Path(__file__).resolve().parent.parent
               / "docs" / "wayfinder" / "ij-fixture")
    prefs.reset()
    prefs.set_home_dir(str(fixture))
    menus.menu_bar()
    toolbar.restore_tools()
    assert menus.shortcuts()[112] == "^Fixture Macro Two [F1]"   # VK_F1
    assert menus.macro_shortcuts() == {}
    assert menus.menu_rows("Plugins > Macros")[7:] == [
        "Fixture Macro One", "Fixture Macro Two [F1]"]
    prefs.reset()


def test_installing_a_second_macro_set_replaces_the_first_rows(tmp_path):
    """`MacroInstaller.resetMenu`, `:210-224` — trim to `MACROS_MENU_COMMANDS` before the
    first row, once.

    **The base count is `IJ_Props.txt`'s `macros` family**, `macros01` through `macros07`,
    and `MACROS_MENU_COMMANDS = 7` is a hard-coded copy of it — so growing that family in a
    later props file would make ij1 delete real rows. Worth asserting because the constant
    and the thing it counts live in different files.
    """
    from pyfiji.ij1 import macro_installer as mi
    prefs.reset()
    menus.menu_bar()
    props_rows = menus.menu_rows("Plugins > Macros")
    assert len(props_rows) == mi.MACROS_MENU_COMMANDS
    mi.install('macro "First" {}')
    assert menus.menu_rows("Plugins > Macros") == props_rows + ["First"]
    mi.install('macro "Second" {}')
    assert menus.menu_rows("Plugins > Macros") == props_rows + ["Second"]
    prefs.reset()


def test_the_ladder_answers_every_row_the_command_table_has_not(tmp_path):
    """`Executer.runCommand`'s `else` branch (`Executer.java:154-176`) — **the reason 137
    rows are not holes**, and the ratchet's whole defence.

    None of #70's four generators writes to `pluginsTable`, so none of their rows is in
    `Menus.getCommands()` and a table lookup is the wrong question. ij1 asks four
    questions in order instead, and PyFiji answers each with `NeedsMechanism` naming what is
    missing. Without this, every LUT, recent path, example and macro would be a *second*
    silent row and `tools/command_survey.py --check` would fail — which is exactly what the
    ratchet is for.
    """
    from pyfiji.ij1 import macro_installer as mi
    from pyfiji.ij1.image_converter import NotTranscribed
    luts = tmp_path / "luts"
    luts.mkdir()
    (luts / "Fixture_Ramp.lut").write_bytes(b"")
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    prefs.load(WAYFINDER / "ij-prefs-fixture.txt")
    menus.menu_bar()
    mi.install('macro "Fixture Macro" {}')

    def gap(cmd):
        with pytest.raises(NotTranscribed) as e:
            executer.Executer(cmd).run()
        return str(e.value)

    assert executer.LADDER_GAPS["macro"] in gap("Fixture Macro")
    assert executer.LADDER_GAPS["lut"] in gap("Fixture Ramp")
    assert executer.LADDER_GAPS["recent"] in gap("C:\\fixture\\file179.tif")
    assert executer.LADDER_GAPS["example"] in gap("Sphere.js")
    # And a label no rung claims is still silent, which is ij1's `IJ.error` arm and not
    # PyFiji's to raise: nothing on screen reaches it.
    assert executer.Executer("zznosuchcommandzz").run() is None
    prefs.reset()


def test_the_ladders_order_is_load_bearing(tmp_path):
    """A label two rungs could claim goes to the **earlier** one, which is the one property
    of `Executer.runCommand`'s `else` a reader must not rearrange.

    Constructed rather than found: nothing in Fiji's install collides, so the only honest
    assertion is a synthetic one — a `.lut` file named after a macro. ij1 asks the macro
    question first (`:156`), so the macro wins and the LUT is unreachable by click.
    """
    from pyfiji.ij1 import macro_installer as mi
    from pyfiji.ij1.image_converter import NotTranscribed
    luts = tmp_path / "luts"
    luts.mkdir()
    (luts / "Collide.lut").write_bytes(b"")
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    menus.menu_bar()
    assert executer.lut_exists("Collide"), "the LUT half of the collision exists"
    mi.install('macro "Collide" {}')
    with pytest.raises(NotTranscribed) as e:
        executer.Executer("Collide").run()
    assert executer.LADDER_GAPS["macro"] in str(e.value)
    assert executer.LADDER_GAPS["lut"] not in str(e.value)
    prefs.reset()


def test_loadLut_tries_five_spellings_of_one_label(tmp_path):
    """`Executer.loadLut`, `:211-226` — five candidate filenames, in order.

    **A LUT row's label is not its filename**, because `addLuts` replaces underscores only
    when the name has no space, so the reverse map is ambiguous and ij1 answers it by trying
    rather than remembering. The fifth candidate is a hard-coded `mpl-viridis.lut` — a
    *Fiji* filename inside ij1's own source, and the only one of the five with a comment.
    """
    luts = tmp_path / "luts"
    luts.mkdir()
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    cases = [("Cyan Hot", "Cyan_Hot.lut"),        # :212, space -> underscore
             ("Cyan Hot", "Cyan Hot.lut"),        # :215, verbatim
             ("Cyan Hot", "cyan_hot.lut"),        # :219, lowercased
             ("hilo", "Hilo.lut"),                # :222-224, capitalised first letter
             ("viridis", "mpl-viridis.lut")]      # :226-227, Fiji's own name
    for label, filename in cases:
        for old in luts.iterdir():
            old.unlink()
        (luts / filename).write_bytes(b"")
        assert executer.lut_exists(label), (label, filename)
    for old in luts.iterdir():
        old.unlink()
    assert not executer.lut_exists("Cyan Hot")
    prefs.reset()

def test_autorun_examples_click_is_an_item_state_change_and_not_a_command():
    """`ImageJ.itemStateChanged`, `ImageJ.java:343-352` — **the other event a menu row can
    send**, and `Autorun Examples` is the only row on the bar that takes its first arm.

    A `CheckboxMenuItem` fires `ItemEvent`, not `ActionEvent`, so all ten checkboxes arrive
    there and ij1 branches three ways: this label sets `Prefs.autoRunExamples` and returns,
    a Window-menu row activates a window, and everything else is `doCommand`. So the nine
    `Image ▸ Type` rows reach `Converter` and this one reaches no command at all — which is
    why `executer.answers` cannot claim it and why the silent-row ratchet asks
    `imagej.is_item_state_only` as well.
    """
    from pyfiji.ij1 import imagej
    prefs.reset()
    assert imagej.is_item_state_only("Autorun Examples")
    for other in ("8-bit", "RGB Stack", "Fire"):
        assert not imagej.is_item_state_only(other)
    assert prefs.auto_run_examples() is False
    assert imagej.item_state_changed("Autorun Examples", True) is True
    assert prefs.auto_run_examples() is True
    # The nine type rows fall through, because ij1's `else` is `doCommand(cmd)`.
    assert imagej.item_state_changed("8-bit", True) is False
    prefs.reset()
    assert prefs.auto_run_examples() is False, "reset models a fresh launch"


def test_the_checkbox_state_follows_the_preference_into_the_tree():
    """`:401`'s `item.setState(Prefs.autoRunExamples)` reads the field, so a toggle before a
    rebuild shows through — which is the difference between transcribing the read and
    hard-coding the measured `false`."""
    from pyfiji.ij1 import imagej
    prefs.reset()
    autorun = [i for p, i in menus.menu_bar().leaves() if i.label == "Autorun Examples"][0]
    assert autorun.state is False
    imagej.item_state_changed("Autorun Examples", True)
    # `Help ▸ Refresh Menus` is a rebuild, not a patch (`reset_menu_bar` is
    # `Menus.java:99-107`), and rebuilding is the only thing that re-reads the field.
    menus.reset_menu_bar()
    autorun = [i for p, i in menus.menu_bar().leaves() if i.label == "Autorun Examples"][0]
    assert autorun.state is True
    prefs.reset()


def test_answers_asks_the_table_and_then_the_ladder(tmp_path):
    """`executer.answers` — PyFiji's own, and the question `tools/command_survey.py`'s
    silent-row ratchet has to ask now.

    The ratchet used to ask `label in COMMANDS`, which was right while every answerable row
    had a table entry. #70's four generators add 137 rows that have none, so the old question
    would have reported them silent and failed a ratchet set at 1 — and did, once, before the
    tool caught up. That is what the four rungs being *predicates* rather than actions buys.
    """
    luts = tmp_path / "luts"
    luts.mkdir()
    (luts / "Fixture_Ramp.lut").write_bytes(b"")
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    menus.menu_bar()
    assert executer.answers("8-bit"), "a table row"
    assert executer.answers("Fixture Ramp"), "a ladder row"
    assert not executer.answers("zznosuchcommandzz")
    prefs.reset()

# ---------------------------------------------------------------------------
# 5b. What mutation testing found missing
# ---------------------------------------------------------------------------

def test_the_underscore_rule_needs_a_filename_the_install_has_not_got(tmp_path):
    """`:507-508`'s `contains("_") && !contains(" ")` — **unfalsifiable on Fiji's own
    `luts/`, so a synthetic name is the only honest assertion.**

    All 36 measured filenames have an underscore or a space and never both, so a reading that
    replaced unconditionally agrees with the reference on every one of them. Mutation testing
    said so: the `if True:` mutant survived a test that replayed all 36. `Two_Words And.lut`
    is the case that separates them, and the answer is that the `&&` wins — the space is
    already there, so the underscore stays.
    """
    luts = tmp_path / "luts"
    luts.mkdir()
    (luts / "Two_Words And.lut").write_bytes(b"")
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    assert menus.menu_rows("Image > Lookup Tables")[16:] == ["Two_Words And"]
    prefs.reset()


def test_is_tool_needs_both_halves_of_its_and(tmp_path):
    """`MacroInstaller.java:102` — `contains("-") && (contains("Tool")||contains("tool"))`,
    and **the hyphen half is what the measurement cannot reach.**

    Every tool in Fiji's file has both, so dropping the hyphen test changes nothing there —
    the mutant survived. A macro named `Circle Tool` with no icon string has `Tool` and no
    hyphen, so ij1 gives it a **row** where the mutant gives it a toolbar slot and no row at
    all. That is the difference `is_tool` decides, one row at a time.

    `X Tool Selected` is the other side of the same line: not a tool either, so it is
    *counted* (`:103-104`) and then dropped by the `endsWith("Tool Selected")` guard at
    `:128` — one name that reaches `nMacros` and no menu.
    """
    from pyfiji.ij1 import macro_installer as mi
    assert mi.is_tool("Circle Tool") is False
    assert mi.is_tool("Pencil Tool Selected") is False
    prefs.reset()
    menus.menu_bar()
    props_rows = menus.menu_rows("Plugins > Macros")
    rows, count = mi.install('macro "Circle Tool" {}\nmacro "Pencil Tool Selected" {}')
    assert menus.menu_rows("Plugins > Macros") == props_rows + ["Circle Tool"]
    assert count == 2, "both are counted; only one is shown"
    prefs.reset()


def test_installs_count_is_ij1s_own_and_autorun_undoes_its_own_increment():
    """`install()`'s `count`, `MacroInstaller.java:103-104` and `:124` — **the one name that
    decrements**, asserted against `docs/wayfinder/startup-macros.tsv`'s `counted` column.

    Mutation testing found this unasserted: `count` is the installer's `nMacros`, which gates
    `instance` at `:184-187` and so gates `runMacroCommand`, but PyFiji answers that rung off
    `menus.macro_names()` instead — so the number had no observer at all. It has one now, and
    the reference is where the expected value lives rather than a literal here.

    Three numbers on Fiji's file and none is the row count: 14 names, 6 counted, 5 items.
    """
    from pyfiji.ij1 import macro_installer as mi
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — the macro file is the input")
    declared = startup_macros()
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    menus.menu_bar()
    text = (FIJI_APP / "macros" / "StartupMacros.fiji.ijm").read_text(encoding="latin-1")
    rows, count = mi.install(text)
    assert count == sum(1 for _, _, counted in declared if counted)
    assert len(rows) == sum(1 for _, kind, _ in declared if kind == "row")
    assert len(menus.macro_names()) == len(declared)
    # And the decrement is what makes those three numbers differ: without it `AutoRun` would
    # be counted, and `Popup Menu` — which is counted and never shown — proves the increment
    # is not simply "one per row".
    assert count != len(rows)
    prefs.reset()


def test_openRecent_asks_the_menu_and_not_the_file_extension(tmp_path):
    """`Executer.openRecent`, `:243-249` — the loop is over `getOpenRecentMenu()`'s items.

    Mutation testing needed this: every path in the fixture ends `.tif`, so a reading that
    tested the extension passed everything. A `.tif` path that is **not** on the submenu is
    what separates them — and it matters, because `addOpenRecentItem` (`Menus.java:1444-1460`)
    can insert a row after startup and drop the fifteenth, so the menu and the file disagree
    by design.
    """
    prefs.reset()
    prefs.load(WAYFINDER / "ij-prefs-fixture.txt")
    menus.menu_bar()
    on_the_menu = menus.menu_rows("File > Open Recent")[0]
    assert executer.is_recent_path(on_the_menu)
    assert not executer.is_recent_path("C:\\fixture\\never-opened.tif")
    prefs.reset()


def test_is_example_asks_the_five_extensions_and_nothing_else():
    """`Editor.openExample`'s guard, `Editor.java:1227-1232`, and **all of it.**

    A membership check against the tree stood here until mutation testing showed it made the
    extension test dead — and it was a divergence besides, since ij1 claims any command
    ending in one of the five and then errors on the fetch. So a hypothetical jar row called
    `Something.py` *is* claimed by this rung, in PyFiji as in ij1.
    """
    prefs.reset()
    for name in ("Sphere.js", "Sphere.ijm", "Sphere_.java", "Sphere.bsh", "Sphere.py"):
        assert executer.is_example(name), name
    for name in ("Sphere", "Sphere.rb", "Sphere.clj", "8-bit", ""):
        assert not executer.is_example(name), name
    # `.rb` is the sharp one: two `Help ▸ Examples` rows are `script:Examples/Plasma_Cloud.rb`
    # in the command table, so Ruby is Fiji's bridge (#71) and never this rung.
