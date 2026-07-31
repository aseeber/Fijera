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
The tree this ticket builds is **418 leaves of Fiji's 1065**, and the remainder is four
named seams: the 383 jar rows ([#69](https://github.com/aseeber/PyFiji/issues/69)), the
36 LUTs, 4 macros, 15 `Open Recent` and 85 `Help ▸ Examples` rows
([#70](https://github.com/aseeber/PyFiji/issues/70)), the 103 SciJava rows
([#71](https://github.com/aseeber/PyFiji/issues/71)) and the popup's 12
([#72](https://github.com/aseeber/PyFiji/issues/72)). `tests/fiji_rows.py` replays the
first seam's measured rows for the tests that need a full submenu; nothing here pretends
those rows are built.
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

#: Leaves the port puts on screen: **415** with no preferences file and **418** with the
#: team's, the three being `plugin00`-`plugin02` of `IJ_Prefs.txt` landing in
#: `Plugins ▸ Shortcuts`. `plugin03` names a Fiji class and needs the `plugins/` listing,
#: so it is #69's — see `menus.install_plugins`.
BARE_LEAVES = 415
LEAVES_WITH_TEAM_PREFS = 418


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


def test_the_bare_tree_and_the_teams_own_are_415_and_418():
    """The floor, and what one preferences file adds to it.

    ADR 0017 predicted **537** and the number needs a correction: that count was taken
    over all 1065 rows including the right-click popup's, which `MacroInstaller` rebuilds
    from a macro file so porting `Menus` does not supply it (7 props rows and 3
    source rows sit there). Over the **menu bar** the props leaves are 339 rather than
    346 and the source leaves 86 rather than 89, so the honest floor is
    339 + 86 - 7 (really Fiji's) + 1 (`Repeat Command`) = **419** once #70 has added
    `Open Recent`, `Help ▸ Examples` and `Autorun Examples`, and **520** with all three.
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


def test_the_examples_menu_holds_only_the_row_add_menu_bar_puts_there():
    """`getExamplesMenu` is #70's 85 rows; `Open as Panel` is `addMenuBar`'s own
    (`Menus.java:250`), added to the menu before `help.add(examplesMenu)` at `:251`.

    So the *placement* is this ticket's and the contents are not, which is what a seam
    looks like when it is left rather than stubbed.
    """
    prefs.reset()
    assert menus.menu_rows("Help > Examples") == ["Open as Panel"]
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

def test_this_desktops_own_install_moves_no_row_yet():
    """`--ijpath C:\\Utility\\Fiji.app` against the tree, tier 3.

    **The row count does not change**, and that is the assertion rather than a shortfall:
    Fiji ships `IJ_Props.txt` inside `ij-1.54p.jar` and not loose beside it, so rung 1
    finds nothing and the vendored copy answers — and everything an install *does* add is
    a jar, a folder scan or the bridge, all of which are later tickets. So this test says
    what pointing PyFiji at a real Fiji buys today: the same 415 rows, and
    `IJ.getDirectory("imagej")` naming the install.

    Skips and says why when the install is absent, which is `tools/fixture.py`'s rule.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — tier 3 of ADR 0017 §6 needs the "
                    f"running Fiji this project is measured against")
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    assert prefs.properties_path() is None, "Fiji keeps IJ_Props.txt inside ij.jar"
    assert len(paths_and_labels()) == BARE_LEAVES
    assert prefs.imagej_dir().startswith(str(FIJI_APP))
    prefs.reset()


def test_the_synthetic_fixture_install_moves_no_row_either():
    """#75's committed install, tier 2 — and the same answer, for a different reason.

    `docs/wayfinder/ij-fixture/` has `plugins/`, `luts/` and `macros/`, so
    `setupPluginsAndMacrosPaths` finds all three and `Menus.ImageJPath` is non-`None` for
    the first time. It has **no** loose `IJ_Props.txt`, so the vendored copy still answers
    and no row moves — everything the fixture holds is read by #69 and #70.

    Worth asserting rather than assuming: the fixture exists so that *those* tickets have
    bytes to read, and this says out loud that it changes nothing until they do.
    """
    fixture = (pathlib.Path(__file__).resolve().parent.parent
               / "docs" / "wayfinder" / "ij-fixture")
    prefs.reset()
    prefs.set_home_dir(str(fixture))
    # Building the bar is what runs `setupPluginsAndMacrosPaths` (`Menus.java:109`), so the
    # three paths do not exist until something asks for the tree.
    assert len(paths_and_labels()) == BARE_LEAVES
    assert menus.plugins_path() is not None
    assert menus.macros_path() is not None
    assert prefs.properties_path() is None
    prefs.reset()
